"""Validazione offline di demo.yaml + dati generati, PRIMA di chiamare qualsiasi API.

Ogni regola corrisponde a un errore già incontrato nelle build reali
(lista "COMMON PITFALLS" della vecchia skill). ERROR blocca la build, WARN no.
"""
import re

import pandas as pd

from .spec import SLUG_MAX, FieldRef

ERROR, WARN = "ERROR", "WARN"
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
AGG_FUNCS = re.compile(r"\b(SUM|AVG|COUNT|COUNTD|MIN|MAX|MEDIAN)\s*\(", re.I)


class Report:
    def __init__(self):
        self.items = []

    def error(self, msg):
        self.items.append((ERROR, msg))

    def warn(self, msg):
        self.items.append((WARN, msg))

    @property
    def errors(self):
        return [m for lvl, m in self.items if lvl == ERROR]

    @property
    def warnings(self):
        return [m for lvl, m in self.items if lvl == WARN]

    @property
    def ok(self):
        return not self.errors

    def print(self):
        for m in self.errors:
            print(f"  ❌ {m}")
        for m in self.warnings:
            print(f"  ⚠️  {m}")
        for lvl, m in self.items:
            if lvl == "INFO":
                print(f"  ℹ️  {m}")
        if self.ok:
            print(f"  ✅ Validazione superata ({len(self.warnings)} avvisi)")
        else:
            print(f"\n  ❌ {len(self.errors)} errori — correggi demo.yaml/generator.py prima della build")


def _sdm_field(spec, ref):
    """Restituisce ('dimension'|'measure'|None, attributi) per un riferimento."""
    f = spec.field(ref)
    if "dimension" in f:
        return "dimension", f["dimension"]
    if "measure" in f:
        return "measure", f["measure"]
    return None, None


def _check_ref(spec, rep, ref, where, need=None):
    try:
        kind, _ = _sdm_field(spec, ref)
    except Exception as e:
        rep.error(f"{where}: {e}")
        return False
    if kind is None:
        rep.error(f"{where}: {ref} non è esposto nel semantic model (aggiungi 'dimension' o 'measure' in demo.yaml)")
        return False
    if need and kind != need:
        rep.error(f"{where}: {ref} deve essere una {need}, è una {kind}")
        return False
    return True


def _check_template(spec, rep, v, where):
    """Il file esiste e ogni segnaposto punta a una tabella/campo della spec."""
    from .viz import template_placeholders
    path = v["template"]
    if not path.exists():
        rep.error(f"{where}: modello non trovato {path}")
        return
    for kind, arg in template_placeholders(path):
        if kind in ("name", "label", "model", "workspace"):
            continue
        if kind in ("sdo", "record_url"):
            if arg not in spec.tables:
                rep.error(f"{where}: tabella sconosciuta '{arg}' nel segnaposto {kind}")
            elif kind == "record_url" and not spec.tables[arg]["record_id"]:
                rep.error(f"{where}: il link a '{arg}' richiede 'record_id' sulla tabella {arg}")
        elif kind == "fld":
            ref = FieldRef(arg)
            if ref.field == "@record_id":
                if ref.table not in spec.tables or not spec.tables[ref.table]["record_id"]:
                    rep.error(f"{where}: {arg} richiede 'record_id' sulla tabella {ref.table}")
            else:
                _check_ref(spec, rep, ref, where)
        else:
            rep.error(f"{where}: segnaposto sconosciuto {{{{{kind}}}}}")


def _check_sections_dashboard(spec, rep, viz_keys):
    d = spec.dashboard
    if d.get("logo") and not d["logo"].exists():
        rep.error(f"dashboard.logo: file non trovato {d['logo']}")
    for f in d["filters"]:
        _check_ref(spec, rep, f["field"], "dashboard.filters", need="dimension")
    if len(d["filters"]) > 3:
        rep.warn("dashboard.filters: oltre 3 filtri (più quello data) la barra diventa stretta")
    t = d.get("table")
    if t:
        if t["visualization"] not in viz_keys:
            rep.error(f"dashboard.table: viz sconosciuta '{t['visualization']}'")
        b = t.get("button")
        if b:
            if b["table"] not in spec.tables:
                rep.error(f"dashboard.table.button: tabella sconosciuta '{b['table']}'")
            elif not spec.tables[b["table"]]["record_id"]:
                rep.error(f"dashboard.table.button: la tabella {b['table']} deve avere 'record_id'")
            _check_ref(spec, rep, b["name_field"], "dashboard.table.button.name_field", need="dimension")


def validate_spec(spec):
    rep = Report()

    # ── Nomi e limiti Data Cloud ─────────────────────────────────────────────
    if len(spec.slug) > SLUG_MAX:
        rep.error(f"slug '{spec.slug}' supera {SLUG_MAX} caratteri (limiti nomi Data Cloud)")
    if not NAME_RE.match(spec.slug):
        rep.error(f"slug '{spec.slug}' deve contenere solo minuscole, cifre e _")
    for key, t in spec.tables.items():
        if len(t["object"]) > 60:
            rep.error(f"tables.{key}: nome oggetto '{t['object']}' troppo lungo (max 60 con prefisso)")
        for fname, f in t["fields"].items():
            if not NAME_RE.match(fname):
                rep.error(f"{key}.{fname}: i nomi colonna devono essere snake_case minuscolo")
            for kind in ("dimension", "measure"):
                if kind in f:
                    attrs = f[kind]
                    if not attrs["label"]:
                        rep.error(f"{key}.{fname}: label mancante")
                    elif "_" in attrs["label"]:
                        rep.error(f"{key}.{fname}: label '{attrs['label']}' deve essere leggibile (niente _)")
                    if not attrs["description"]:
                        rep.error(f"{key}.{fname}: descrizione mancante — Concierge peggiora molto senza")
                    elif attrs["description"].count("(") != attrs["description"].count(")"):
                        rep.error(f"{key}.{fname}: descrizione troncata '{attrs['description']}' — "
                                  f"in YAML metti tra virgolette i testi che contengono virgole")
            if "measure" in f and f["type"] != "Number":
                rep.error(f"{key}.{fname}: una measure deve avere type Number")
        if not t["description"]:
            rep.warn(f"tables.{key}: manca la descrizione della tabella")

    # ── Struttura del modello ────────────────────────────────────────────────
    if len(spec.tables) < 2:
        rep.error("Serve almeno una tabella di fatto + una dimensione (modello multi-tabella)")
    td = spec.time_dimension["ref"]
    if _check_ref(spec, rep, td, "model.time_dimension", need="dimension"):
        if spec.field(td)["type"] != "Date":
            rep.error(f"model.time_dimension: {td} deve essere di tipo Date")
    related = {spec.fact_key}
    for left, right in spec.relationships:
        _check_ref(spec, rep, left, f"relazione {left}→{right}")
        _check_ref(spec, rep, right, f"relazione {left}→{right}")
        related.update({left.table, right.table})
    for key in spec.tables:
        if key not in related:
            rep.error(f"tables.{key} non è collegata a nessuna relazione")

    # ── Metriche ─────────────────────────────────────────────────────────────
    if not 3 <= len(spec.metrics) <= 8:
        rep.warn(f"{len(spec.metrics)} metriche: per una demo efficace ne servono 4–6")
    calc_names = set()
    for key, m in spec.metrics.items():
        where = f"metrics.{key}"
        if m["calc_api_name"] in calc_names:
            rep.error(f"{where}: calc_api_name duplicato {m['calc_api_name']}")
        calc_names.add(m["calc_api_name"])
        if not m["calc_api_name"].endswith("_clc"):
            rep.error(f"{where}: calc_api_name deve finire con _clc")
        if not m["api_name"].endswith("_mtc"):
            rep.error(f"{where}: api_name deve finire con _mtc")
        if not m["description"]:
            rep.error(f"{where}: descrizione mancante")
        if m["direction"] not in ("Up", "Down"):
            rep.error(f"{where}: direction deve essere Up o Down")

        kind = m["kind"]
        if kind == "rate":
            if not m["expression"]:
                rep.error(f"{where}: una metrica 'rate' richiede 'expression' con aggregazione (es. AVG({{fact.flag}}))")
            elif not AGG_FUNCS.search(m["expression"]):
                rep.error(f"{where}: l'espressione di una 'rate' deve contenere SUM/AVG/COUNTD...")
        elif kind == "snapped":
            if not m["field"] and m["value"] is None:
                rep.error(f"{where}: 'snapped' richiede 'field' (es. fact.balance) oppure 'value: 1' per i conteggi")
        else:
            if not m["field"] and not m["expression"]:
                rep.error(f"{where}: '{kind}' richiede 'field' o 'expression'")
            if m["expression"] and AGG_FUNCS.search(m["expression"]):
                rep.error(f"{where}: '{kind}' è a livello di riga: niente SUM/AVG nell'espressione "
                          f"(usa kind: rate per i rapporti tra aggregati)")
        if m["field"]:
            _check_ref(spec, rep, m["field"], where, need="measure")
        for t, f in re.findall(r"\{(\w+)\.(\w+)\}", m["expression"] or ""):
            _check_ref(spec, rep, FieldRef(f"{t}.{f}"), where)

        add = m["additional_dimensions"]
        for r in add:
            _check_ref(spec, rep, r, f"{where}.additional_dimensions", need="dimension")
        for r in m["insights_dimensions"]:
            _check_ref(spec, rep, r, f"{where}.insights_dimensions", need="dimension")
            if r not in add:
                rep.error(f"{where}: {r} è in insights_dimensions ma non in additional_dimensions (errore 400)")
        ident = m["identifying_dimension"]
        _check_ref(spec, rep, ident, f"{where}.identifying_dimension", need="dimension")
        if ident not in m["insights_dimensions"]:
            rep.error(f"{where}: identifying_dimension {ident} deve comparire in insights_dimensions")
        if len(m["noun"]) != 2:
            rep.error(f"{where}: noun deve essere [singolare, plurale]")

    # ── Visualizzazioni ──────────────────────────────────────────────────────
    keys = set()
    for v in spec.visualizations:
        where = f"visualizations.{v['key']}"
        if v["key"] in keys:
            rep.error(f"{where}: key duplicata")
        keys.add(v["key"])
        if v["chart"] == "template":
            _check_template(spec, rep, v, where)
            continue
        if bool(v["metric"]) == bool(v["measure"]):
            rep.error(f"{where}: specifica 'metric' OPPURE 'measure'")
        if v["metric"]:
            m = spec.metrics.get(v["metric"])
            if not m:
                rep.error(f"{where}: metrica sconosciuta '{v['metric']}'")
            elif m["kind"] == "rate":
                rep.error(f"{where}: la metrica '{v['metric']}' è una rate (UserAgg) e rompe viz e Concierge — "
                          f"usa measure: {{field: ..., agg: Avg}}")
        if v["measure"]:
            _check_ref(spec, rep, v["measure"]["field"], where, need="measure")
            if v["measure"]["agg"] not in ("Sum", "Avg", "Min", "Max", "Count", "CountD"):
                rep.error(f"{where}: agg non valida '{v['measure']['agg']}'")
        if v["chart"] == "bar":
            if not v["by"]:
                rep.error(f"{where}: un grafico bar richiede 'by'")
            else:
                _check_ref(spec, rep, v["by"]["field"], where, need="dimension")
        if not v["talking_points"]:
            rep.warn(f"{where}: nessun talking point per la guida")

    # ── Dashboard ────────────────────────────────────────────────────────────
    d = spec.dashboard
    for k in d["tiles"]:
        if k not in spec.metrics:
            rep.error(f"dashboard.tiles: metrica sconosciuta '{k}'")
    if len(d["tiles"]) > 6:
        rep.warn("dashboard.tiles: più di 6 tile diventano illeggibili")
    for k in d["visualizations"]:
        if k not in keys:
            rep.error(f"dashboard.visualizations: viz sconosciuta '{k}'")
    if d["layout"] == "sections":
        _check_sections_dashboard(spec, rep, keys)

    # ── Goal ─────────────────────────────────────────────────────────────────
    for g in spec.goals:
        where = f"goals.{g['metric']}"
        for v in [g["value"]] + [t["value"] for t in g["thresholds"]]:
            if not isinstance(v, (int, float)):
                rep.error(f"{where}: i valori devono essere numeri grezzi (es. 0.02 per 2%), non '{v}'")
        if g["metric"] not in d["tiles"]:
            rep.warn(f"{where}: la metrica non è tra i tile della dashboard, il goal si vedrà solo nella metrica")
    if spec.goals and d["date_filter"]["operator"] == "LastNDays":
        rep.warn("goals: con il filtro data 'LastNDays' la dashboard non mostra i goal "
                 "(servono periodi di calendario, es. date_filter.operator: CurrentYearToDate)")

    # ── Concierge ────────────────────────────────────────────────────────────
    if len(spec.concierge_questions) < 5:
        rep.warn("concierge.questions: preparane almeno 5–8 per la demo dal vivo")
    if not spec.business_preferences:
        rep.warn("model.business_preferences vuote: sono il 'system prompt' di Concierge")
    return rep


def validate_data(spec, frames, ctx, rep=None):
    """Controlli sui DataFrame generati: tipi, chiavi, integrità referenziale, flag."""
    rep = rep or Report()
    for key, df in frames.items():
        t = spec.tables[key]
        if df.empty:
            rep.error(f"{key}: nessuna riga generata")
            continue
        pk = t["primary_key"]
        if df[pk].duplicated().any():
            rep.error(f"{key}: la chiave primaria '{pk}' ha {int(df[pk].duplicated().sum())} duplicati "
                      f"(l'upsert sovrascriverebbe le righe)")
        for fname, f in t["fields"].items():
            col = df[fname]
            if f["type"] == "Number" and not pd.api.types.is_numeric_dtype(col):
                rep.error(f"{key}.{fname}: dichiarato Number ma i dati non sono numerici")
            if f["type"] == "Date":
                parsed = pd.to_datetime(col, errors="coerce")
                if parsed.isna().any():
                    rep.error(f"{key}.{fname}: date non valide nei dati")
            if col.isna().all():
                rep.error(f"{key}.{fname}: colonna completamente vuota")
            # Flag binari: con decimalPlace 0 AVG() mostra 0 — errore silenzioso
            if "measure" in f and pd.api.types.is_numeric_dtype(col):
                values = set(col.dropna().unique())
                if values and values <= {0, 1} and f["measure"]["decimals"] < 2:
                    rep.error(f"{key}.{fname}: flag 0/1 con decimals={f['measure']['decimals']}: "
                              f"AVG() verrà mostrato come 0. Usa decimals: 4")
        if len(df) > 500_000:
            rep.warn(f"{key}: {len(df)} righe — l'ingestion sarà lenta")

    # Integrità referenziale lungo le relazioni (fatto → dimensione)
    for left, right in spec.relationships:
        lv = set(frames[left.table][left.field].dropna())
        rv = frames[right.table][right.field]
        if rv.duplicated().any():
            rep.error(f"Relazione {left}→{right}: {right} non è univoca nella tabella dimensione")
        orphans = lv - set(rv)
        if orphans:
            rep.error(f"Relazione {left}→{right}: {len(orphans)} valori senza corrispondenza "
                      f"(es. {sorted(orphans)[:3]})")

    # Il segnale c'è davvero? Confronto ultimi 3 mesi vs periodo pre-segnale
    fact = frames[spec.fact_key]
    date_col = spec.time_dimension["ref"].field
    dates = pd.to_datetime(fact[date_col])
    months_ago = (ctx.today.year - dates.dt.year) * 12 + (ctx.today.month - dates.dt.month)
    recent = months_ago < 3
    before = months_ago > abs(spec.signal_onset)
    if recent.any() and before.any():
        moved = []
        for fname, f in spec.tables[spec.fact_key]["fields"].items():
            if "measure" in f:
                a, b = fact.loc[before, fname].mean(), fact.loc[recent, fname].mean()
                if a and abs(b - a) / abs(a) >= 0.05:
                    moved.append(f"{f['measure']['label']} {(b - a) / abs(a):+.0%}")
        if moved:
            rep.items.append(("INFO", "Segnale rilevato (media ultimi 3 mesi vs pre-segnale): " + ", ".join(moved)))
        else:
            rep.warn("Nessuna misura del fatto cambia di più del 5% dopo l'inizio del segnale: "
                     "la storia potrebbe non emergere in demo")
    return rep
