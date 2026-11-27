"""Rimozione di una demo costruita dal builder (funziona anche con login via Salesforce CLI).

Ordine sicuro: dashboard → visualizzazioni → semantic model (con sotto-metriche e goal) → workspace
→ data stream (+DLO) → (solo con purge_crm) oggetti CRM, permission set, Flow e logo della demo.

Gli oggetti CRM restano di default: la build successiva li riusa (upsert, nessun duplicato).
Un oggetto custom eliminato resta nel cestino 15 giorni e ne blocca il nome, quindi
cancellarli ha senso solo se la demo non verrà ricostruita a breve.
"""
from . import crm, crm_app, datacloud, sfcli, ui


def discover(client, spec):
    ws = spec.workspace
    found = {"dashboards": [], "viz": [], "model": False, "workspace": False, "streams": []}
    r = client.call("GET", "viz", "/tableau/dashboards")
    if r.ok:
        found["dashboards"] = [(d["id"], d.get("label", d["id"])) for d in r.json().get("dashboards", [])
                               if d.get("workspaceIdOrApiName") == ws]
    r = client.call("GET", "viz", "/tableau/visualizations")
    if r.ok:
        for v in r.json().get("visualizations", []):
            w = v.get("workspace", {})
            if isinstance(w, dict) and w.get("name") == ws:
                found["viz"].append((v["id"], v.get("label", v["id"])))
    found["model"] = client.call("GET", "sem", f"/ssot/semantic/models/{spec.model_api_name}").ok
    found["workspace"] = client.call("GET", "sem", f"/tableau/workspaces/{ws}").ok
    r = client.call("GET", "dc_api", "/ssot/data-streams", params={"limit": 200})
    if r.ok:
        names = {ds.get("name", "") for ds in r.json().get("dataStreams", [])}
        wanted = {crm.stream_name(spec, k) for k in spec.tables} | {spec.stream_name(k) for k in spec.tables}
        found["streams"] = sorted(n for n in names if n in wanted or any(n.startswith(w) for w in wanted))
    return found


def print_plan(spec, found, purge_crm):
    print(f"\n  Demo: {spec.company} — {spec.use_case}   (workspace {spec.workspace})")
    print(f"    Dashboard:        {len(found['dashboards'])}")
    print(f"    Visualizzazioni:  {len(found['viz'])}")
    print(f"    Semantic model:   {'sì' if found['model'] else 'no'}")
    print(f"    Workspace:        {'sì' if found['workspace'] else 'no'}")
    print(f"    Data stream+DLO:  {', '.join(found['streams']) or 'nessuno'}")
    if purge_crm:
        extra = ([spec.flow_name] if crm.has_follow_up_flow(spec) else []) +                 ([spec.dashboard["logo_asset"]] if spec.dashboard.get("logo_asset") else [])
        std = [crm.object_api(spec, k) for k in spec.tables if crm.is_standard(spec, k)]
        if std:
            print(f"    Oggetti standard: {', '.join(std)} → solo i record con {crm.DEMO_TAG_FIELD} = {spec.workspace}"
                  f" e i campi della demo (l'oggetto e gli altri record restano)")
        print(f"    Oggetti CRM:      {', '.join(crm.object_api(spec, k) for k in spec.tables if not crm.is_standard(spec, k))}"
              f" + {crm.permset_name(spec)}"
              + (f" + {', '.join(extra)}" if extra else ""))
    else:
        print("    Oggetti CRM:      mantenuti (riusati dalla prossima build; --purge-crm per eliminarli)")


def _empty_project(path):
    """`sf project delete source` va lanciato dentro un progetto sfdx: ne basta uno vuoto."""
    (path / "force-app").mkdir(parents=True, exist_ok=True)
    (path / "sfdx-project.json").write_text(
        '{"packageDirectories":[{"path":"force-app","default":true}],'
        f'"sourceApiVersion":"{crm.METADATA_API}"}}', encoding="utf-8")
    return path


def _delete_demo_records(spec, key, alias, work_dir):
    """Cancella dall'oggetto standard SOLO i record con l'etichetta di questa demo."""
    obj = crm.object_api(spec, key)
    out = sfcli.run(["data", "query", "--query",
                     f"SELECT Id FROM {obj} WHERE {crm.DEMO_TAG_FIELD} = '{spec.workspace}'"], alias, check=False)
    ids = [r["Id"] for r in (out.get("result") or {}).get("records", [])]
    if not ids:
        ui.info(f"{obj}: nessun record della demo da cancellare")
        return
    work_dir.mkdir(parents=True, exist_ok=True)
    path = work_dir / f"delete_{obj}_{key}.csv"
    path.write_text("Id\n" + "\n".join(ids) + "\n", encoding="utf-8")
    out = sfcli.run(["data", "delete", "bulk", "--sobject", obj, "--file", str(path), "--line-ending", "LF",
                     "--wait", "15"], alias, check=False)
    (ui.ok if out.get("status") == 0 else ui.warn)(
        f"{obj}: {len(ids)} record della demo eliminati (solo {crm.DEMO_TAG_FIELD} = {spec.workspace})"
        if out.get("status") == 0 else f"{obj}: eliminazione record non riuscita: {out.get('message', '')[:300]}")


def run(client, spec, purge_crm=False, work_dir=None):
    found = discover(client, spec)
    for did, label in found["dashboards"]:
        r = client.call("DELETE", "viz", f"/tableau/dashboards/{did}")
        (ui.ok if r.ok else ui.warn)(f"Dashboard {label}: {'eliminata' if r.ok else r.status_code}")
    for vid, label in found["viz"]:
        r = client.call("DELETE", "viz", f"/tableau/visualizations/{vid}")
        (ui.ok if r.ok else ui.warn)(f"Visualizzazione {label}: {'eliminata' if r.ok else r.status_code}")
    if found["model"]:
        r = client.call("DELETE", "sem", f"/ssot/semantic/models/{spec.model_api_name}")
        (ui.ok if r.ok else ui.warn)(f"Semantic model: {'eliminato' if r.ok else r.text[:200]}")
    if found["workspace"]:
        r = client.call("DELETE", "sem", f"/tableau/workspaces/{spec.workspace}")
        (ui.ok if r.ok else ui.warn)(f"Workspace: {'eliminato' if r.ok else r.text[:200]}")
    for name in found["streams"]:
        r = client.call("DELETE", "dc_api", f"/ssot/data-streams/{name}",
                        params={"shouldDeleteDataLakeObject": "true"})
        (ui.ok if r.ok else ui.warn)(f"Stream {name}: {'eliminato con il DLO' if r.ok else r.text[:200]}")
    if found["streams"]:
        datacloud._wait_streams_deleted(client, found["streams"])

    if purge_crm:
        alias = client.config.get("sf_alias")
        if not alias:
            ui.warn("Eliminazione oggetti CRM disponibile solo con 'sf_alias' configurato")
            return
        args = ["project", "delete", "source", "--no-prompt", "--wait", "30",
                "--metadata", f"PermissionSet:{crm.permset_name(spec)}"]
        for m in crm_app.teardown_metadata(spec):
            args += ["--metadata", m]
        for k in spec.tables:
            if crm.is_standard(spec, k):
                # oggetto dell'org: prima i record della demo, poi solo i campi aggiunti dalla demo
                _delete_demo_records(spec, k, alias, work_dir)
                obj = crm.object_api(spec, k)
                args += [a for f in crm.own_fields(spec, k)
                         for a in ("--metadata", f"CustomField:{obj}.{crm.field_api(spec, k, f)}")]
            else:
                args += ["--metadata", f"CustomObject:{crm.object_api(spec, k)}"]
        if crm.has_follow_up_flow(spec):
            args += ["--metadata", f"Flow:{spec.flow_name}"]
        if spec.dashboard.get("logo_asset"):
            args += ["--metadata", f"ContentAsset:{spec.dashboard['logo_asset']}"]
        out = sfcli.run(args, alias, cwd=str(_empty_project(work_dir)), check=False)
        (ui.ok if out.get("status") == 0 else ui.warn)(
            "Oggetti CRM e permission set eliminati" if out.get("status") == 0
            else f"Eliminazione oggetti CRM non riuscita: {out.get('message', '')[:300]}")
