"""Orchestrazione delle 11 fasi di build di una demo Tableau Next.

Lo stato (stream, DLO, workspace) viene salvato in .build_state/<workspace>.json
dopo ogni fase, così una build interrotta si può riprendere con --from-phase.
"""
import json
import time
from datetime import date
from pathlib import Path

from . import crm, dashboard, datacloud, semantic, ui, viz
from .client import ApiError, Client
from .datagen import generate_data
from .guide import build_guide
from .validate import validate_data, validate_spec

PHASES = [
    (1, "Generazione dati sintetici + validazione"),
    (2, "Registrazione schema Data Cloud + stream"),
    (3, "Attesa DLO ACTIVE"),
    (4, "Invio job di ingestion"),
    (5, "Attesa elaborazione Data Cloud (5–10 min è normale)"),
    (6, "Creazione workspace"),
    (7, "Semantic Data Model + relazioni"),
    (8, "Campi calcolati, metriche, business preferences"),
    (9, "Visualizzazioni"),
    (10, "Dashboard"),
    (11, "Validazione SDM + guida demo"),
]

# Con "ingestion": "crm" le fasi 2–5 passano da oggetti Salesforce invece che dall'Ingestion API
CRM_PHASE_LABELS = {
    2: "Oggetti CRM + permessi (deploy con la Salesforce CLI)",
    3: "Caricamento dati negli oggetti CRM (Bulk API)",
    4: "Data stream CRM → Data Cloud + attesa DLO ACTIVE",
    5: "Attesa sincronizzazione Data Cloud (5–15 min è normale)",
}


class Builder:
    def __init__(self, spec, config, project_root, http=None, recreate_streams=False,
                 sleep=time.sleep, output_dir=None, dry_run=False):
        self.spec = spec
        self.project_root = Path(project_root)
        self.client = Client(config, http) if http is not None else Client(config)
        self.recreate_streams = recreate_streams
        self.sleep = sleep
        self.output_dir = Path(output_dir) if output_dir else spec.pack_dir
        self.dry_run = dry_run
        self.state_file = self.project_root / ".build_state" / f"{spec.workspace}.json"
        self.state = {}
        self.frames = None
        self.ctx = None

    # ── Stato ────────────────────────────────────────────────────────────────
    def _load_state(self):
        if self.state_file.exists():
            self.state = json.loads(self.state_file.read_text(encoding="utf-8"))

    def _save_state(self, phase_done):
        self.state["last_phase"] = phase_done
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(self.state, indent=2), encoding="utf-8")

    def _require(self, *keys):
        missing = [k for k in keys if k not in self.state]
        if missing:
            raise RuntimeError(f"Stato mancante ({', '.join(missing)}): riparti da una fase precedente")

    # ── Esecuzione ───────────────────────────────────────────────────────────
    def run(self, from_phase=1):
        s = self.spec
        started = time.time()
        if from_phase > 1:
            self._load_state()
            ui.info(f"Ripresa dalla fase {from_phase} (stato: {self.state_file.name})")

        self._print_plan()
        self.client.authenticate()
        ui.ok(f"Connesso a {self.client.sf_instance}")

        steps = {1: self.phase_data, 2: self.phase_streams, 3: self.phase_dlo, 4: self.phase_ingest,
                 5: self.phase_wait_ingest, 6: self.phase_workspace, 7: self.phase_model,
                 8: self.phase_metrics, 9: self.phase_viz, 10: self.phase_dashboard, 11: self.phase_finish}
        crm_mode = self.client.crm_ingestion
        if crm_mode:
            s.dlo_field_suffix = crm.DLO_FIELD_SUFFIX
            steps.update({2: self.phase_crm_objects, 3: self.phase_crm_load,
                          4: self.phase_crm_streams, 5: self.phase_crm_wait})
        for n, label in PHASES:
            if n < from_phase:
                continue
            ui.phase(n, len(PHASES), CRM_PHASE_LABELS.get(n, label) if crm_mode else label)
            steps[n]()
            self._save_state(n)

        total = int(time.time() - started)
        if self.dry_run:
            return self.state
        url = f"{self.client.sf_instance}/tableau/workspace/{self.state['workspace_name']}"
        print(f"\n{'=' * 66}\n  ✅ DEMO PRONTA — {s.company} — {s.use_case}")
        print(f"  Apri:  {url}\n  Guida: {self.state.get('guide_path')}")
        print(f"  Tempo: {total // 60}m {total % 60}s\n{'=' * 66}")
        print("\n  ⚠️  Ultimo passo manuale: abilita Analytics Agent Readiness (vedi la guida).")
        ui.notify("Tableau Demo Builder", f"La demo {s.company} è pronta!")
        return self.state

    def _print_plan(self):
        s = self.spec
        print(f"\n{'=' * 66}\n  BUILD — {s.company} — {s.use_case}  ({s.industry})")
        print(f"  Workspace: {s.workspace}   Tabelle: {', '.join(t['object'] for t in s.tables.values())}")
        print(f"  Metriche: {len(s.metrics)}   Viz: {len(s.visualizations)}   Stima: 8–15 minuti\n{'=' * 66}")

    def _ensure_data(self):
        if self.frames is None:
            self.frames, self.ctx = generate_data(self.spec)

    # ── Fasi ─────────────────────────────────────────────────────────────────
    def phase_data(self):
        self._ensure_data()
        rep = validate_spec(self.spec)
        validate_data(self.spec, self.frames, self.ctx, rep)
        rep.print()
        if not rep.ok:
            raise SystemExit(1)
        rows = ", ".join(f"{k}={len(df)}" for k, df in self.frames.items())
        ui.ok(f"Dati generati: {rows}")

    def phase_streams(self):
        datacloud.register_schema(self.client, self.spec)
        self.state["streams"] = datacloud.create_streams(self.client, self.spec, self.recreate_streams)

    def phase_dlo(self):
        self._require("streams")
        self.state["dlo_names"] = {k: datacloud.wait_dlo_active(self.client, name, sleep=self.sleep)
                                   for k, name in self.state["streams"].items()}

    def phase_ingest(self):
        self._ensure_data()
        self.state["jobs"] = {self.spec.tables[k]["object"]:
                              datacloud.submit_bulk_job(self.client, df, self.spec.tables[k]["object"],
                                                        sleep=self.sleep)
                              for k, df in self.frames.items()}
        ui.ok("Tutti i job inviati — Data Cloud li elabora in parallelo")

    def phase_wait_ingest(self):
        self._require("jobs")
        self.state["ingest_states"] = datacloud.wait_bulk_jobs(self.client, self.state["jobs"], sleep=self.sleep)

    # ── Fasi 2–5 in modalità ingestion "crm" ────────────────────────────────
    def _crm_dir(self, sub):
        return self.project_root / ".build_state" / "crm" / self.spec.workspace / sub

    def phase_crm_objects(self):
        self._ensure_data()
        alias = self.client.config["sf_alias"]
        crm.deploy_metadata(self.spec, self.frames, alias, self._crm_dir("metadata"))
        crm.grant_connector_access(self.client, self.spec)

    def phase_crm_load(self):
        self._ensure_data()
        self.state["crm_rows"] = crm.load_data(self.spec, self.frames, self.client.config["sf_alias"],
                                               self._crm_dir("csv"))

    def phase_crm_streams(self):
        self.state["streams"] = crm.create_streams(self.client, self.spec)
        self.state["dlo_names"] = {k: datacloud.wait_dlo_active(self.client, name, sleep=self.sleep)
                                   for k, name in self.state["streams"].items()}
        crm.refresh_streams(self.client, self.state["streams"])  # la prima sync non parte da sola

    def phase_crm_wait(self):
        self._require("streams", "crm_rows")
        self.state["ingest_states"] = crm.wait_synced(self.client, self.state["streams"],
                                                      self.state["crm_rows"], sleep=self.sleep)

    def phase_workspace(self):
        s, c = self.spec, self.client
        r = c.must("GET", "sem", "/tableau/workspaces", "Lettura workspace")
        existing = {w["name"] for w in r.json().get("workspaces", [])}
        if s.workspace in existing:
            c.call("DELETE", "sem", f"/tableau/workspaces/{s.workspace}")
            ui.info(f"Workspace esistente eliminato: {s.workspace}")
        r = c.must("POST", "sem", "/tableau/workspaces", "Creazione workspace",
                   json={"label": s.workspace, "description": f"Demo workspace for {s.company} {s.use_case}."})
        self.state["workspace_name"] = r.json()["name"]
        self.state["workspace_id"] = r.json()["id"]
        ui.ok(f"Workspace creato: {self.state['workspace_name']}")

    def phase_model(self):
        self._require("dlo_names", "workspace_name")
        s, c = self.spec, self.client
        api = s.model_api_name
        if c.call("GET", "sem", f"/ssot/semantic/models/{api}").status_code == 200:
            c.must("DELETE", "sem", f"/ssot/semantic/models/{api}", "Eliminazione modello esistente")
            ui.info(f"Modello esistente eliminato: {api}")

        payload = semantic.model_payload(s, self.state["dlo_names"], self.state["workspace_name"])
        r = c.must("POST", "sem", "/ssot/semantic/models", "Creazione semantic model", json=payload)
        model = r.json()
        self.state["model_api_name"] = model["apiName"]
        self.state["model_id"] = model["id"]
        self.state["sdo_api_names"] = {o["label"]: o["apiName"] for o in model["semanticDataObjects"]}
        ui.ok(f"Modello creato: {model['apiName']}")
        self._load_field_api()

        res = self.resolver()
        for rel, (left, right) in zip(semantic.relationship_payloads(s, res), s.relationships):
            c.must("POST", "sem", f"/ssot/semantic/models/{model['apiName']}/relationships",
                   f"Relazione {left}→{right}", json=rel)
            ui.ok(f"Relazione: {left} → {right}")
        self._apply_demo_filters(model["apiName"])

    def _apply_demo_filters(self, api):
        """Tabelle su oggetti standard dell'org: il modello vede solo i record con l'etichetta della demo."""
        if not self.spec.crm_mode:
            return
        for key, t in self.spec.tables.items():
            if not t["crm_object"]:
                continue
            sdo = self.state["sdo_api_names"][t["label"]]
            field = self.state["field_api"][sdo][semantic.DEMO_TAG_DLO_FIELD]
            url = f"/ssot/semantic/models/{api}/data-objects/{sdo}"
            body = self.client.must("GET", "sem", url, f"Lettura tabella {t['label']}").json()
            body.update(semantic.demo_filter(self.spec, sdo, field))
            self.client.must("PUT", "sem", url, f"Filtro demo su {t['label']}", json=body)
            ui.ok(f"Filtro: {t['label']} mostra solo i record con {semantic.DEMO_TAG_FIELD} = {self.spec.workspace}")

    def _load_field_api(self):
        api = self.state["model_api_name"]
        r = self.client.must("GET", "sem", f"/ssot/semantic/models/{api}", "Lettura campi del modello",
                             params={"includeModelContent": True})
        self.state["field_api"] = {
            sdo["apiName"]: {f["dataObjectFieldName"]: f["apiName"]
                             for f in sdo.get("semanticMeasurements", []) + sdo.get("semanticDimensions", [])}
            for sdo in r.json().get("semanticDataObjects", [])}

    def resolver(self):
        return semantic.Resolver(self.spec, self.state["sdo_api_names"], self.state["field_api"])

    def phase_metrics(self):
        self._require("model_api_name", "field_api")
        s, c = self.spec, self.client
        api, res = self.state["model_api_name"], self.resolver()
        base = f"/ssot/semantic/models/{api}"

        dim = semantic.date_dimension_payload(s, res)
        c.must("POST", "sem", f"{base}/calculated-dimensions", f"Dimensione data {dim['apiName']}", json=dim)
        ui.ok(f"Dimensione data: {dim['apiName']}")

        for m in s.metrics.values():
            calc = semantic.calc_measurement_payload(s, m, res)
            c.must("POST", "sem", f"{base}/calculated-measurements", f"Campo calcolato {calc['apiName']}", json=calc)
            ui.ok(f"Campo calcolato: {calc['apiName']}")
        for m in s.metrics.values():
            c.must("POST", "sem", f"{base}/metrics", f"Metrica {m['api_name']}",
                   json=semantic.metric_payload(s, m, res))
            ui.ok(f"Metrica: {m['api_name']}")

        r = c.must("GET", "sem", f"{base}/metrics", "Lettura ID metriche")
        self.state["metric_ids"] = {m["label"]: m["id"] for m in r.json().get("metrics", [])}

        prefs = semantic.business_preferences_text(s)
        if prefs:
            r = c.call("PATCH", "sem", base, json={"businessPreferences": prefs})
            (ui.ok if r.ok else ui.warn)(f"Business preferences {'applicate' if r.ok else 'non applicate: ' + str(r.status_code)}")

        self._create_goals(base)

        r = c.call("POST", "sem", f"/tableau/workspaces/{self.state['workspace_name']}/assets",
                   json={"assetId": self.state["model_id"], "assetType": "SemanticModel",
                         "assetUsageType": "Referenced"})
        (ui.ok if r.ok else ui.warn)("Modello collegato al workspace" if r.ok
                                     else f"Collegamento modello-workspace fallito: {r.text[:200]}")

    def _create_goals(self, base):
        """Goal e soglie (dashboard e metriche li mostrano): sotto-metrica senza filtri → goal."""
        year = date.today().year
        done = []
        for g in self.spec.goals:
            m = self.spec.metrics[g["metric"]]
            sub = f"sub_metric_{g['metric']}"
            r = self.client.call("POST", "sem", f"{base}/sub-metrics", json=semantic.sub_metric_payload(m, sub))
            if not r.ok:
                ui.warn(f"Goal {m['label']} non creato (sotto-metrica): {r.text[:200]}")
                continue
            r = self.client.call("POST", "sem", f"{base}/sub-metrics/{sub}/goals",
                                 json=semantic.goal_payload(g, sub, year))
            if r.ok:
                done.append(g["metric"])
                ui.ok(f"Goal: {m['label']} {g['operator']} {g['value']}"
                      + (f" (+{len(g['thresholds'])} soglie)" if g["thresholds"] else ""))
            else:
                ui.warn(f"Goal {m['label']} non creato: {r.text[:200]}")
        self.state["goal_metrics"] = done

    def phase_viz(self):
        self._require("model_api_name", "field_api", "workspace_name")
        res, results = self.resolver(), {}
        for v in self.spec.visualizations:
            if v["chart"] == "template":
                if not self._template_viz_usable(v):
                    continue
                payload = viz.template_viz_payload(self.spec, v, res, self.state["workspace_name"],
                                                   self.client.lightning_url)
                r = self.client.call("POST", "viz_next", "/tableau/visualizations", json=payload)
            else:
                payload = viz.spec_visualization_payload(self.spec, v, res, self.state["workspace_name"])
                r = self.client.call("POST", "viz", "/tableau/visualizations", json=payload)
            if r.ok:
                results[v["key"]] = r.json()
                ui.ok(f"Visualizzazione: {v['label']}")
            else:
                ui.warn(f"Visualizzazione '{v['label']}' fallita: {r.text[:300]}")
        self.state["viz"] = results

    def _template_viz_usable(self, v):
        """I modelli con @record_id/record_url servono l'Id CRM: solo con ingestion 'crm'."""
        needs_crm = any(k == "record_url" or (a or "").endswith(".@record_id")
                        for k, a in viz.template_placeholders(v["template"]))
        if needs_crm and not self.spec.crm_mode:
            ui.warn(f"Visualizzazione '{v['label']}' saltata: usa l'Id dei record CRM (serve ingestion 'crm')")
            return False
        return True

    def phase_dashboard(self):
        self._require("model_id", "metric_ids", "viz")
        s = self.spec
        if s.dashboard["layout"] == "sections":
            # logo e Flow arrivano con il deploy CRM della fase 2
            crm_ok = self.client.crm_ingestion and bool(self.client.config.get("sf_alias"))
            if s.dashboard.get("logo") and not crm_ok:
                ui.warn("Logo non caricato: serve l'org collegata con la Salesforce CLI e ingestion 'crm'")
            payload = dashboard.sections_dashboard_payload(
                s, self.state["workspace_name"], self.state["model_id"], self.resolver(),
                self.state["metric_ids"], self.state["viz"], goal_metrics=self.state.get("goal_metrics", []),
                logo_ok=crm_ok, flow_ok=crm_ok)
            r = self.client.call("POST", "viz_next", "/tableau/dashboards", json=payload)
        else:
            payload = dashboard.dashboard_payload(s, self.state["workspace_name"], self.state["model_id"],
                                                  self.state["metric_ids"], self.state["viz"])
            r = self.client.call("POST", "viz", "/tableau/dashboards", json=payload)
        if r.ok:
            ui.ok(f"Dashboard creata: {payload['name']}")
        else:
            ui.warn(f"Dashboard fallita: {r.status_code} {r.text[:300]}")

    def phase_finish(self):
        api = self.state["model_api_name"]
        r = self.client.call("GET", "sem", f"/ssot/semantic/models/{api}/validate")
        if r.ok:
            valid = r.json().get("isValid")
            (ui.ok if valid else ui.warn)(f"Validazione SDM: isValid={valid}")

        url = f"{self.client.sf_instance}/tableau/workspace/{self.state['workspace_name']}"
        rel_pack = self._relative_pack()
        guide = build_guide(self.spec, self.state["workspace_name"], url, rel_pack)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / f"{self.spec.workspace}_demo_guide.md"
        path.write_text(guide, encoding="utf-8")
        self.state["guide_path"] = str(path)
        ui.ok(f"Guida scritta: {path}")
        self._register()

    def _relative_pack(self):
        try:
            return str(self.spec.pack_dir.resolve().relative_to(self.project_root.resolve()))
        except ValueError:
            return str(self.spec.pack_dir)

    def _register(self):
        """Registro locale delle demo costruite (aggiornato anche da --teardown)."""
        reg = self.project_root / "next_demos.json"
        try:
            demos = json.loads(reg.read_text(encoding="utf-8")) if reg.exists() else []
        except json.JSONDecodeError:
            demos = []
        demos = [d for d in demos if d.get("workspace_name") != self.spec.workspace]
        demos.append({"label": f"{self.spec.company} — {self.spec.use_case}",
                      "workspace_name": self.spec.workspace, "dc_prefix": self.spec.slug,
                      "built_on": date.today().isoformat(), "script": self._relative_pack()})
        reg.write_text(json.dumps(demos, indent=2), encoding="utf-8")


__all__ = ["Builder", "PHASES", "ApiError"]
