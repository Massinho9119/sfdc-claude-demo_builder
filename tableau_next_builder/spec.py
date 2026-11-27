"""Caricamento della specifica demo.yaml e applicazione dei default.

La specifica normalizzata (classe Spec) è l'unica fonte di verità per tutte
le fasi: nomi degli oggetti Data Cloud, semantic model, metriche, viz, dashboard.
"""
import copy
import re
from pathlib import Path

import yaml

SLUG_MAX = 15
SLUG_SUFFIXES = ("_bank", "_financial", "_finance", "_corp", "_corporation", "_inc",
                 "_group", "_spa", "_srl", "_ltd", "_llc", "_holding", "_holdings")

METRIC_KINDS = ("snapped", "flow", "average", "rate")
VIZ_CHARTS = ("trend", "bar", "template")
DASHBOARD_LAYOUTS = ("grid", "sections")
GOAL_OPERATORS = ("GreaterThan", "LessThan")
FIELD_TYPES = ("Text", "Number", "Date")
DEFAULT_TAB_ICON = "Custom13: Box"   # valori validi: quelli del selettore "Tab Style" (es. "Custom16: Bank")
DEFAULT_APP_COLOR = "#0176D3"
# Oggetti standard utilizzabili per una tabella → oggetto CRM reale (PersonAccount = Account persona fisica)
STANDARD_CRM_OBJECTS = {"Account": "Account", "PersonAccount": "Account"}


class SpecError(ValueError):
    pass


def slugify(text, max_len=None):
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:max_len].rstrip("_") if max_len else s


GENERIC_WORDS = {"banca", "banco", "bank", "gruppo", "group", "the", "il", "la", "lo", "di", "del",
                 "della", "dei", "e", "and", "of", "societa", "compagnia", "company"}


def company_slug(company):
    """Prefisso breve per gli oggetti Data Cloud.

    'Acme Financial' → 'acme', 'Everlane Home & Lifestyle' → 'everlane',
    'Banca Popolare Lombarda' → 'popolare'. Si può sempre forzare con --slug.
    """
    s = slugify(company)
    for suffix in SLUG_SUFFIXES:
        if s.endswith(suffix) and len(s) > len(suffix):
            s = s[: -len(suffix)]
    if len(s) > SLUG_MAX:
        words = [w for w in s.split("_") if w not in GENERIC_WORDS] or s.split("_")
        joined = "_".join(words)
        if len(joined) <= SLUG_MAX:
            s = joined
        elif len(words[0]) >= 6:
            s = words[0]
        else:
            s = joined
    return s[:SLUG_MAX].rstrip("_")


def _singular(label):
    """'Financial Accounts' → 'Financial Account', 'Client Activity' resta com'è."""
    return label[:-1] if label.endswith("s") and not label.endswith("ss") else label


def default_calc_api_name(label):
    return re.sub(r"[^A-Za-z0-9]+", "_", label).strip("_") + "_clc"


class FieldRef:
    """Riferimento 'tabella.campo' usato in metriche, viz e relazioni."""

    def __init__(self, text):
        if not isinstance(text, str) or text.count(".") != 1:
            raise SpecError(f"Riferimento non valido '{text}': usa il formato tabella.campo")
        self.table, self.field = text.split(".")

    @property
    def dlo_field(self):
        return f"{self.field}__c"

    def __repr__(self):
        return f"{self.table}.{self.field}"

    def __eq__(self, other):
        return isinstance(other, FieldRef) and repr(self) == repr(other)

    def __hash__(self):
        return hash(repr(self))


class Spec:
    def __init__(self, raw, pack_dir, overrides=None):
        self.raw = copy.deepcopy(raw)
        self.pack_dir = Path(pack_dir)
        demo = dict(self.raw.get("demo", {}))
        demo.update({k: v for k, v in (overrides or {}).items() if v})
        if overrides and overrides.get("company") and not (overrides or {}).get("slug"):
            demo.pop("slug", None)  # nuovo cliente → ricalcola lo slug
        for key in ("company", "use_case", "persona", "story", "industry"):
            if not demo.get(key):
                raise SpecError(f"demo.{key} è obbligatorio")
        self.demo = demo
        self.company = demo["company"]
        self.use_case = demo["use_case"]
        self.persona = demo["persona"]
        self.story = demo["story"]
        self.industry = demo["industry"]
        self.seed = demo.get("seed", 42)
        self.history_months = demo.get("history_months", 24)
        signal = demo.get("signal", {})
        self.signal_onset = signal.get("onset_months", -6)
        self.signal_duration = signal.get("duration_months", 6)

        self.slug = demo.get("slug") or company_slug(self.company)
        self.workspace = f"{self.slug}_{slugify(self.use_case)}"
        self.model_api_name = self.workspace
        # Nome dei campi nel DLO: Ingestion API "aum" → "aum__c"; connettore CRM "aum__c" → "aum_c__c"
        self.dlo_field_suffix = "__c"

        self._load_tables()
        self._load_model()
        self._load_metrics()
        self._load_visualizations()
        self._load_dashboard()
        self._load_concierge()
        self._load_crm_app()

    # ── Testi con segnaposto {company}, {use_case}, {persona} ───────────────
    def text(self, s):
        if s is None:
            return None
        return (str(s).replace("{company}", self.company)
                .replace("{use_case}", self.use_case)
                .replace("{persona}", self.persona))

    # ── Tabelle ──────────────────────────────────────────────────────────────
    def _load_tables(self):
        tables = self.raw.get("tables") or {}
        if not tables:
            raise SpecError("Nessuna tabella definita in 'tables'")
        self.tables = {}
        for key, t in tables.items():
            if not t.get("object") or not t.get("label"):
                raise SpecError(f"tables.{key}: 'object' e 'label' sono obbligatori")
            fields = {}
            for fname, f in (t.get("fields") or {}).items():
                f = dict(f or {})
                f.setdefault("type", "Text")
                if f["type"] not in FIELD_TYPES:
                    raise SpecError(f"{key}.{fname}: type deve essere uno tra {FIELD_TYPES}")
                if "dimension" in f and "measure" in f:
                    raise SpecError(f"{key}.{fname}: un campo è dimension oppure measure, non entrambi")
                if "dimension" in f:
                    f["dimension"] = self._dimension_defaults(f["type"], f["dimension"] or {})
                if "measure" in f:
                    f["measure"] = self._measure_defaults(f["measure"] or {})
                fields[fname] = f
            if not fields:
                raise SpecError(f"tables.{key}: nessun campo")
            crm_object = t.get("crm_object")
            if crm_object and crm_object not in STANDARD_CRM_OBJECTS:
                raise SpecError(f"tables.{key}.crm_object deve essere uno tra {tuple(STANDARD_CRM_OBJECTS)}")
            crm_fields = dict(t.get("crm_fields") or {})
            for fname in crm_fields:
                if fname not in fields:
                    raise SpecError(f"tables.{key}.crm_fields: campo sconosciuto '{fname}'")
            if crm_fields and not crm_object:
                raise SpecError(f"tables.{key}.crm_fields vale solo con crm_object (oggetto standard)")
            name_field = t.get("name_field") or next(
                (n for n, f in fields.items() if n.endswith("_name") and f["type"] == "Text"), None)
            if name_field and name_field not in fields:
                raise SpecError(f"tables.{key}.name_field: campo sconosciuto '{name_field}'")
            self.tables[key] = {
                "key": key,
                "object": f"{self.slug}_{t['object']}",
                "label": t["label"],
                "description": self.text(t.get("description", "")),
                "fields": fields,
                "primary_key": next(iter(fields)),
                # Id Salesforce del record (solo ingestion "crm"): dimensione per link e pulsanti
                "record_id": self._record_id(key, t.get("record_id")),
                "activities": False,   # True se un pulsante della dashboard crea attività sul record
                # App CRM: campo mostrato come nome del record, etichetta singolare e icona della scheda
                "name_field": name_field,
                "label_singular": t.get("label_singular") or _singular(t["label"]),
                "icon": t.get("icon", DEFAULT_TAB_ICON),
                # Oggetto standard dell'org (solo ingestion "crm"): campi standard in crm_fields,
                # gli altri diventano campi custom <slug>_<campo>__c sull'oggetto standard
                "crm_object": crm_object,
                "crm_fields": crm_fields,
            }

    @staticmethod
    def _record_id(key, r):
        if not r:
            return None
        r = {"label": "CRM Id"} if r is True else dict(r)
        r.setdefault("label", "CRM Id")
        r.setdefault("description", "Salesforce record Id of this row in the CRM. Use to open the record.")
        return r

    @staticmethod
    def _dimension_defaults(ftype, d):
        return {
            "label": d.get("label"),
            "description": d.get("description", ""),
            "visible": d.get("visible", True),
            "sort": d.get("sort", "None" if ftype == "Text" else "Ascending"),
            "display": d.get("display", "Continuous" if ftype == "Date" else "Discrete"),
            "geo_role": d.get("geo_role"),
        }

    @staticmethod
    def _measure_defaults(m):
        return {
            "label": m.get("label"),
            "description": m.get("description", ""),
            "decimals": m.get("decimals", 2),
            "direction": m.get("direction"),
            "visible": m.get("visible", True),
            "nulls_as_zero": m.get("nulls_as_zero", False),
        }

    def field(self, ref):
        ref = ref if isinstance(ref, FieldRef) else FieldRef(ref)
        if ref.table not in self.tables:
            raise SpecError(f"Tabella sconosciuta in '{ref}'")
        if ref.field not in self.tables[ref.table]["fields"]:
            raise SpecError(f"Campo sconosciuto '{ref}'")
        return self.tables[ref.table]["fields"][ref.field]

    # ── Semantic model ──────────────────────────────────────────────────────
    def _load_model(self):
        m = self.raw.get("model") or {}
        self.model_label = self.text(m.get("label", "{company} — {use_case}"))
        self.model_description = self.text(m.get("description", ""))
        td = m.get("time_dimension") or {}
        if not td.get("field"):
            raise SpecError("model.time_dimension.field è obbligatorio (es. fact.date)")
        self.time_dimension = {
            "ref": FieldRef(td["field"]),
            "api_name": td.get("api_name", "Activity_Date_clc"),
            "label": td.get("label", "Activity Date"),
            "description": self.text(td.get("description",
                "Primary time dimension for all metrics. Dates are dynamically shifted so "
                "the most recent data always aligns with the current month.")),
        }
        self.relationships = [(FieldRef(a), FieldRef(b)) for a, b in (m.get("relationships") or [])]
        self.business_preferences = [self.text(p) for p in (m.get("business_preferences") or [])]

    # ── Metriche ─────────────────────────────────────────────────────────────
    def _load_metrics(self):
        defaults = self.raw.get("metric_defaults") or {}
        self.metrics = {}
        for key, m in (self.raw.get("metrics") or {}).items():
            m = dict(m)
            kind = m.get("kind")
            if kind not in METRIC_KINDS:
                raise SpecError(f"metrics.{key}.kind deve essere uno tra {METRIC_KINDS}")
            if not m.get("label"):
                raise SpecError(f"metrics.{key}.label è obbligatorio")
            noun = m.get("noun") or ["unit", "units"]
            self.metrics[key] = {
                "key": key,
                "kind": kind,
                "label": m["label"],
                "api_name": m.get("api_name", f"{key}_mtc"),
                "calc_api_name": m.get("calc_api_name", default_calc_api_name(m["label"])),
                "field": FieldRef(m["field"]) if m.get("field") else None,
                "value": m.get("value"),
                "expression": m.get("expression"),
                "data_type": m.get("data_type", "Number"),
                "decimals": m.get("decimals", 2),
                "direction": m.get("direction", "Up"),
                "calc_description": self.text(m.get("calc_description", m.get("description", ""))),
                "description": self.text(m.get("description", "")),
                "noun": noun,
                "time_grains": m.get("time_grains", defaults.get("time_grains", ["Month", "Quarter", "Year"])),
                "additional_dimensions": [FieldRef(r) for r in
                                          m.get("additional_dimensions", defaults.get("additional_dimensions", []))],
                "identifying_dimension": FieldRef(m.get("identifying_dimension",
                                                        defaults.get("identifying_dimension"))),
                "insights_dimensions": [FieldRef(r) for r in
                                        m.get("insights_dimensions", defaults.get("insights_dimensions", []))],
                "concierge_note": m.get("concierge_note", ""),
            }

    # ── Visualizzazioni ──────────────────────────────────────────────────────
    def _load_visualizations(self):
        self.visualizations = []
        for v in self.raw.get("visualizations") or []:
            v = dict(v)
            if v.get("chart") not in VIZ_CHARTS:
                raise SpecError(f"visualization {v.get('key')}: chart deve essere uno tra {VIZ_CHARTS}")
            if v["chart"] == "template" and not v.get("template"):
                raise SpecError(f"visualization {v.get('key')}: con chart 'template' serve 'template: <file.json>'")
            measure = v.get("measure")
            if measure:
                measure = dict(measure)
                measure["field"] = FieldRef(measure["field"])
                measure.setdefault("agg", "Sum")
            by = v.get("by")
            if by:
                by = dict(by)
                by["field"] = FieldRef(by["field"])
            self.visualizations.append({
                "key": v["key"],
                "label": v["label"],
                "chart": v["chart"],
                "metric": v.get("metric"),
                "measure": measure,
                "measure_label": v.get("measure_label"),
                "by": by,
                "axis_title": v.get("axis_title", ""),
                "decimals": v.get("decimals", 2),
                "number_format": v.get("number_format", "Number"),
                "talking_points": [self.text(t) for t in v.get("talking_points", [])],
                "template": self.pack_dir / v["template"] if v.get("template") else None,
            })

    # ── Dashboard ────────────────────────────────────────────────────────────
    def _load_dashboard(self):
        d = self.raw.get("dashboard") or {}
        df = d.get("date_filter", {})
        layout = d.get("layout", "grid")
        if layout not in DASHBOARD_LAYOUTS:
            raise SpecError(f"dashboard.layout deve essere uno tra {DASHBOARD_LAYOUTS}")
        self.dashboard = {
            "layout": layout,
            "title": self.text(d.get("title", "{company} — {use_case} Dashboard")),
            "label": self.text(d.get("label", "{company} — {use_case} Overview")),
            "date_filter": {"label": df.get("label", "Date Range"),
                            "default_days": df.get("default_days", 90),
                            # LastNDays (default) oppure un periodo di calendario (CurrentYearToDate, …)
                            "operator": df.get("operator", "LastNDays")},
            "tiles": d.get("tiles") or list(self.metrics)[:4],
            "visualizations": d.get("visualizations") or [v["key"] for v in self.visualizations],
        }
        if layout == "sections":
            self._load_sections_dashboard(d)
        self._load_goals()

    def _load_sections_dashboard(self, d):
        """Layout a sezioni: header (logo, titolo, welcome) → filtri → metriche → viz → tabella."""
        logo = d.get("logo")
        table = d.get("table")
        if table:
            table = dict(table)
            if not table.get("visualization"):
                raise SpecError("dashboard.table.visualization è obbligatorio")
            table["title"] = self.text(table.get("title", ""))
            table["hint"] = self.text(table.get("hint", ""))
            table.setdefault("height", 14)
            button = table.get("button")
            if button:
                button = {"text": button} if isinstance(button, str) else dict(button)
                if not button.get("table") or not button.get("name_field"):
                    raise SpecError("dashboard.table.button: servono 'table' e 'name_field' (es. clients.client_name)")
                button["name_field"] = FieldRef(button["name_field"])
                button.setdefault("text", "Create Follow-up Task")
                if button["table"] in self.tables:
                    self.tables[button["table"]]["activities"] = True
                table["button"] = button
        self.dashboard.update({
            "logo": self.pack_dir / logo if logo else None,
            "logo_asset": f"{self.slug}_logo" if logo else None,
            "welcome": self.text(d.get("welcome", "{persona}")),
            "filters": [{"field": FieldRef(f["field"]), "label": f.get("label")} for f in d.get("filters", [])],
            "tiles_title": self.text(d.get("tiles_title", "Key Metrics")),
            "tile_height": d.get("tile_height", 10),
            "visualizations_title": self.text(d.get("visualizations_title", "")),
            "viz_height": d.get("viz_height", 16),
            "table": table,
        })

    def _load_goals(self):
        """Goal e soglie delle metriche (periodo: anno solare della build)."""
        self.goals = []
        for g in self.raw.get("goals") or []:
            g = dict(g)
            if g.get("metric") not in self.metrics:
                raise SpecError(f"goals: metrica sconosciuta '{g.get('metric')}'")
            if g.get("operator", "GreaterThan") not in GOAL_OPERATORS:
                raise SpecError(f"goals.{g['metric']}.operator deve essere uno tra {GOAL_OPERATORS}")
            thresholds = []
            for t in g.get("thresholds") or []:
                if t.get("operator") not in GOAL_OPERATORS:
                    raise SpecError(f"goals.{g['metric']}.thresholds: operator deve essere uno tra {GOAL_OPERATORS}")
                thresholds.append({"name": t.get("name", "Alert"), "operator": t["operator"],
                                   "value": t["value"], "color": t.get("color", "Red")})
            self.goals.append({"metric": g["metric"], "value": g["value"],
                               "operator": g.get("operator", "GreaterThan"),
                               "name": g.get("name", "Target"), "color": g.get("color", "CloudBlue"),
                               "thresholds": thresholds})

    # ── Concierge / guida ────────────────────────────────────────────────────
    def _load_concierge(self):
        c = self.raw.get("concierge") or {}
        self.concierge_questions = [self.text(q) for q in c.get("questions", [])]
        self.bonus_question = self.text(c.get("bonus_question", ""))

    # ── App CRM (solo ingestion "crm") ───────────────────────────────────────
    def _load_crm_app(self):
        """App Lightning con schede e pagine record: per default una scheda per ogni tabella con un
        campo nome (le anagrafiche), escluso il fatto mensile."""
        a = self.raw.get("crm_app") or {}
        tabs = a.get("tabs") or [k for k, t in self.tables.items() if t["name_field"] and k != self.fact_key]
        for k in tabs:
            if k not in self.tables:
                raise SpecError(f"crm_app.tabs: tabella sconosciuta '{k}'")
        self.crm_app = {
            "enabled": a.get("enabled", True) and bool(tabs),
            "label": self.text(a.get("label", "{company}")),
            "color": a.get("color", DEFAULT_APP_COLOR),
            "tabs": tabs,
            "profile_card": self._profile_card(a.get("profile_card")),
        }

    def _profile_card(self, c):
        """Scheda laterale del record (stile Customer 360): titolo, sottotitolo, sezioni di campi e barre."""
        if not c:
            return None
        key = c.get("table")
        if key not in self.tables:
            raise SpecError(f"crm_app.profile_card.table: tabella sconosciuta '{key}'")
        fields = self.tables[key]["fields"]

        def check(fname, where):
            if fname not in fields:
                raise SpecError(f"crm_app.profile_card.{where}: campo sconosciuto '{key}.{fname}'")
            return fname

        sections = []
        for i, s in enumerate(c.get("sections") or []):
            items = [{"field": check(x["field"], f"sections[{i}]"), "label": x.get("label", ""),
                      "icon": x.get("icon", "info"), "format": x.get("format", "text")} for x in s.get("items") or []]
            bars = [{"field": check(x["field"], f"sections[{i}]"), "label": x.get("label", ""),
                     "max": x.get("max", 100), "format": x.get("format", "number")} for x in s.get("bars") or []]
            sections.append({"items": items, "bars": bars})
        title = c.get("title") or self.tables[key]["name_field"]
        # Foto al posto delle iniziali per i record indicati per nome (es. il cliente della storia):
        # {"Hannah Reyes": "/resource/<StaticResource>/<percorso>.png"}; gli altri restano con le iniziali.
        photos = c.get("photos") or {}
        if not isinstance(photos, dict):
            raise SpecError("crm_app.profile_card.photos: serve un elenco 'Nome: url'")
        for name, url in photos.items():
            if not (isinstance(url, str) and url.startswith(("/resource/", "https://"))):
                raise SpecError(f"crm_app.profile_card.photos['{name}']: url deve iniziare con /resource/ o https://")
        return {
            "table": key,
            "title": check(title, "title"),
            "subtitle": [check(f, "subtitle") for f in c.get("subtitle") or []],
            "sections": sections,
            "photos": {str(k): v for k, v in photos.items()},
        }

    # ── Nomi derivati ────────────────────────────────────────────────────────
    @property
    def crm_mode(self):
        """True se i dati arrivano da oggetti CRM (il builder imposta il suffisso dei campi DLO)."""
        return self.dlo_field_suffix == "_c__c"

    def crm_object_api(self, table_key):
        """Oggetto CRM della tabella: `acme_Client__c` (oggetto della demo) o `Account` (standard)."""
        t = self.tables[table_key]
        return STANDARD_CRM_OBJECTS[t["crm_object"]] if t["crm_object"] else f"{t['object']}__c"

    def crm_field(self, table_key, fname):
        """Nome API del campo nel CRM: `aum__c` (oggetto della demo), `acme_segment__c` o `FirstName`
        (oggetto standard)."""
        t = self.tables[table_key]
        if fname in t["crm_fields"]:
            return t["crm_fields"][fname]
        return f"{self.slug}_{fname}__c" if t["crm_object"] else f"{fname}__c"

    def dlo_field(self, fname, table_key=None):
        """Nome del campo nel DLO. Connettore CRM: il nome CRM con `__c` → `_c`, più `__c`
        (`aum__c` → `aum_c__c`, `FirstName` → `FirstName__c`). Ingestion API: `aum__c`."""
        if self.crm_mode and table_key:
            return self.crm_field(table_key, fname).replace("__c", "_c") + "__c"
        return f"{fname}{self.dlo_field_suffix}"

    def stream_name(self, table_key):
        return f"demo_{self.tables[table_key]['object'].lower()}"[:80]

    @property
    def flow_name(self):
        """Flow 'crea attività' lanciato dal pulsante della tabella (uno per demo)."""
        return f"TNB_{self.workspace}_Follow_Up"[:80]

    @property
    def fact_key(self):
        return self.time_dimension["ref"].table


def load_spec(pack_dir, overrides=None):
    pack_dir = Path(pack_dir)
    spec_file = pack_dir / "demo.yaml"
    if not spec_file.exists():
        raise SpecError(f"File non trovato: {spec_file}")
    raw = yaml.safe_load(spec_file.read_text(encoding="utf-8"))
    return Spec(raw, pack_dir, overrides)
