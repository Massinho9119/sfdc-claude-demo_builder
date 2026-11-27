"""App Lightning della demo (solo ingestion "crm"): i record vivono in un'app vera dell'org.

Per ogni demo, nello stesso deploy degli oggetti:
  - lookup tra gli oggetti, ricavati dalle relazioni del semantic model (fatto → anagrafica,
    conto → cliente, …): danno le liste correlate nelle pagine record
  - nome del record = campo `name_field` della tabella (non più l'AutoNumber "R-0000001")
  - compact layout per l'intestazione, scheda (tab) e pagina record per ogni tabella in `crm_app.tabs`
  - app Lightning `TNB_<workspace>` con le schede e le pagine record assegnate come default dell'app
  - (facoltativa) scheda laterale stile Customer 360 (`crm_app.profile_card`): un componente LWC
    generato per la demo, con la configurazione dentro, in una pagina con barra sinistra fissa
I link di Tableau Next aprono il record dentro l'app: /lightning/app/c__<app>/r/<oggetto>/<id>/view.

Regole codificate:
  - il lookup si crea solo se la relazione punta alla chiave primaria (External ID) della tabella
    padre: il caricamento Bulk lo valorizza con `<lookup>__r.<chiave>`, senza conoscere gli Id
  - un lookup verso un oggetto standard ha un nome diverso (`client_account_ref__c`): il target di un
    lookup esistente non si può cambiare, quindi passare una tabella a oggetto standard crea un campo nuovo
  - i campi sostituiti da un lookup (es. client_id) restano nell'oggetto per Data Cloud ma non
    compaiono nella pagina
  - pagine degli oggetti della demo con Dynamic Forms (flexipage:fieldSection); sugli oggetti standard
    il dettaglio è il page layout dell'org (force:detailPanel), e la pagina vale solo dentro l'app
  - liste correlate con Dynamic Related List (lst:dynamicRelatedList): nessun page layout da toccare
"""
import json
import re
from xml.sax.saxutils import escape

COMPACT_LAYOUT = "TNB_Compact"
LWC_API = "62.0"


# ── Nomi ─────────────────────────────────────────────────────────────────────
def enabled(spec):
    return spec.crm_app["enabled"]


def is_standard(spec, key):
    return bool(spec.tables[key]["crm_object"])


def app_name(spec):
    return f"TNB_{spec.workspace}"[:40]


def page_name(spec, key):
    t = spec.tables[key]
    if is_standard(spec, key):   # nome distinto: la pagina è di un oggetto diverso da quello della demo
        return f"{t['object']}_{spec.crm_object_api(key)}_Page"[:80]
    return f"{t['object']}_Record_Page"[:80]


def tab_name(spec, key):
    obj = spec.crm_object_api(key)
    return f"standard-{obj}" if is_standard(spec, key) else obj


def card_name(spec):
    """Componente LWC della scheda laterale: un nome camelCase per demo (es. tnbCardAcmeWealthAdvisorFsc)."""
    return "tnbCard" + "".join(w.capitalize() for w in re.split(r"[^a-zA-Z0-9]+", spec.workspace) if w)


def record_path(spec, key):
    """Percorso Lightning del record (senza Id): dentro l'app della demo se c'è."""
    obj = spec.crm_object_api(key)
    return f"/lightning/app/c__{app_name(spec)}/r/{obj}/" if enabled(spec) else f"/lightning/r/{obj}/"


# ── Lookup dalle relazioni ───────────────────────────────────────────────────
def lookups(spec):
    """[{child, field, parent, api, relationship, label, related_label, parent_key}] per le relazioni
    verso una chiave primaria."""
    out = []
    for left, right in spec.relationships:
        parent = spec.tables[right.table]
        if right.field != parent["primary_key"]:
            continue
        base = left.field[:-3] if left.field.endswith("_id") else left.field
        child = spec.tables[left.table]
        std = parent["crm_object"]
        suffix = f"_{spec.crm_object_api(right.table).lower()}" if std else ""
        prefix = f"{spec.slug}_" if child["crm_object"] else ""
        out.append({
            "child": left.table,
            "field": left.field,
            "parent": right.table,
            "api": f"{prefix}{base}{suffix}_ref__c",
            "relationship": f"{child['object']}_{base}{'_' + spec.crm_object_api(right.table) if std else ''}"[:40],
            "parent_key": parent["primary_key"],
            "label": parent["label_singular"][:40],
            "related_label": child["label"][:40],
        })
    return out


def lookup_columns(spec, key):
    """Lookup da valorizzare nel CSV di caricamento della tabella."""
    return [lk for lk in lookups(spec) if lk["child"] == key]


def load_order(spec):
    """Tabelle padre prima delle figlie: il lookup trova il record solo se esiste già."""
    deps = {k: {lk["parent"] for lk in lookups(spec) if lk["child"] == k and lk["parent"] != k} for k in spec.tables}
    order = []
    while deps:
        ready = [k for k, d in deps.items() if not d - set(order)]
        if not ready:            # ciclo: carica nell'ordine dichiarato
            ready = list(deps)
        for k in ready:
            order.append(k)
            deps.pop(k)
    return order


# ── Metadati ─────────────────────────────────────────────────────────────────
def lookup_field_xml(lk):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomField xmlns="http://soap.sforce.com/2006/04/metadata">
    <fullName>{lk['api']}</fullName>
    <label>{escape(lk['label'])}</label>
    <type>Lookup</type>
    <referenceTo>{lk['parent_object']}</referenceTo>
    <relationshipName>{lk['relationship']}</relationshipName>
    <relationshipLabel>{escape(lk['related_label'])}</relationshipLabel>
    <deleteConstraint>SetNull</deleteConstraint>
</CustomField>
"""


def page_fields(spec, key):
    """Campi mostrati nella pagina: lookup al posto degli Id, niente chiavi tecniche nascoste."""
    t = spec.tables[key]
    replaced = {lk["field"]: lk["api"] for lk in lookups(spec) if lk["child"] == key}
    out = []
    for fname, f in t["fields"].items():
        if fname == t["name_field"]:
            continue
        if fname in replaced:
            out.append(replaced[fname])
        elif fname != t["primary_key"] and (f.get("dimension") or f.get("measure") or {}).get("visible", True):
            out.append(spec.crm_field(key, fname))
    return out


def compact_layout_xml(spec, key):
    fields = "\n".join(f"    <fields>{f}</fields>" for f in ["Name", *page_fields(spec, key)[:4]])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CompactLayout xmlns="http://soap.sforce.com/2006/04/metadata">
    <fullName>{COMPACT_LAYOUT}</fullName>
{fields}
    <label>Tableau Next demo</label>
</CompactLayout>
"""


def tab_xml(spec, key):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomTab xmlns="http://soap.sforce.com/2006/04/metadata">
    <customObject>true</customObject>
    <motif>{escape(spec.tables[key]['icon'])}</motif>
</CustomTab>
"""


def _property(n, v):
    if isinstance(v, list):   # proprietà multivalore (es. colonne di una lista correlata)
        items = "".join(f"""
                        <valueListItems>
                            <value>{escape(str(x))}</value>
                        </valueListItems>""" for x in v)
        return f"""
                <componentInstanceProperties>
                    <name>{n}</name>
                    <valueList>{items}
                    </valueList>
                </componentInstanceProperties>"""
    return f"""
                <componentInstanceProperties>
                    <name>{n}</name>
                    <value>{escape(str(v))}</value>
                </componentInstanceProperties>"""


def _component(name, identifier, props=()):
    p = "".join(_property(n, v) for n, v in props)
    return f"""
        <itemInstances>
            <componentInstance>{p}
                <componentName>{name}</componentName>
                <identifier>{identifier}</identifier>
            </componentInstance>
        </itemInstances>"""


def _field_item(field):
    return f"""
        <itemInstances>
            <fieldInstance>
                <fieldInstanceProperties>
                    <name>uiBehavior</name>
                    <value>none</value>
                </fieldInstanceProperties>
                <fieldItem>Record.{field}</fieldItem>
                <identifier>Record{field.replace('_', '')}Field</identifier>
            </fieldInstance>
        </itemInstances>"""


def _region(name, items, kind="Region"):
    return f"""
    <flexiPageRegions>{''.join(items)}
        <name>{name}</name>
        <type>{kind}</type>
    </flexiPageRegions>"""


def _related_lists(spec, key):
    """Dynamic Related List per ogni tabella figlia nell'app: non dipende dal page layout e sceglie le colonne."""
    obj = spec.crm_object_api(key)
    related = [lk for lk in lookups(spec) if lk["parent"] == key and lk["child"] in spec.crm_app["tabs"]]
    out = []
    for i, lk in enumerate(related, 1):
        columns = ["NAME", *[f for f in page_fields(spec, lk["child"]) if f != lk["api"]][:4]]
        out.append(_component("lst:dynamicRelatedList", f"lst_dynamicRelatedList{i}", [
            ("adminFilters", []), ("maxRecordsToDisplay", 10),
            ("parentFieldApiName", f"{obj}.Id"), ("relatedListApiName", f"{lk['relationship']}__r"),
            ("relatedListDisplayType", "ADVGRID"), ("relatedListFieldAliases", columns),
            ("relatedListLabel", lk["related_label"]), ("showActionBar", "true"),
            ("sortFieldAlias", "__DEFAULT__"), ("sortFieldOrder", "Default")]))
    return out


def _details(spec, key, regions):
    """Dettagli del record: Dynamic Forms sugli oggetti della demo, page layout dell'org sugli standard."""
    t = spec.tables[key]
    if is_standard(spec, key):
        return [_component("force:detailPanel", "force_detailPanel")]
    fields = ["Name", *page_fields(spec, key)]
    for i, col in enumerate([fields[0::2], fields[1::2]], 1):
        regions.append(_region(f"Facet-col{i}", [_field_item(f) for f in col], "Facet"))
    regions.append(_region("Facet-columns", [
        _component("flexipage:column", f"flexipage_column{i}", [("body", f"Facet-col{i}")]) for i in (1, 2)], "Facet"))
    return [_component("flexipage:fieldSection", "flexipage_fieldSection",
                       [("columns", "Facet-columns"), ("horizontalAlignment", "false"),
                        ("label", f"{t['label_singular']} Information")])]


def _activities(spec, key):
    if not (spec.tables[key]["activities"] or is_standard(spec, key)):
        return []
    return [_component("runtime_sales_activities:activityPanel", "runtime_sales_activities_activityPanel",
                       [("showLegacyActivityComposer", "false")])]


def _flexipage(spec, key, regions, template):
    t = spec.tables[key]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<FlexiPage xmlns="http://soap.sforce.com/2006/04/metadata">{''.join(regions)}
    <masterLabel>{escape(f"{spec.crm_app['label']} {t['label_singular']} Page"[:80])}</masterLabel>
    <sobjectType>{spec.crm_object_api(key)}</sobjectType>
    <template>
        <name>{template}</name>
    </template>
    <type>RecordPage</type>
</FlexiPage>
"""


def flexipage_xml(spec, key):
    """Pagina record: intestazione · dettagli + liste correlate · attività a destra.
    Per la tabella della scheda laterale: barra sinistra fissa con la scheda, schede Overview/Details."""
    card = spec.crm_app.get("profile_card")
    if card and card["table"] == key:
        return _card_flexipage(spec, key)
    regions = [_region("header", [_component("force:highlightsPanel", "force_highlightsPanel",
                                             [("collapsed", "false"), ("numVisibleActions", 3)])])]
    main = _details(spec, key, regions) + _related_lists(spec, key)
    regions.append(_region("main", main))
    side = _activities(spec, key)
    if side:
        regions.append(_region("sidebar", side))
    return _flexipage(spec, key, regions, "flexipage:recordHomeTemplateDesktop")


def _card_flexipage(spec, key):
    regions = [_region("leftsidebar", [_component(card_name(spec), card_name(spec))])]
    regions.append(_region("Facet-overview", _related_lists(spec, key), "Facet"))
    regions.append(_region("Facet-details", _details(spec, key, regions), "Facet"))
    regions.append(_region("Facet-tabs", [
        _component("flexipage:tab", "tab_overview", [("active", "true"), ("body", "Facet-overview"), ("title", "Overview")]),
        _component("flexipage:tab", "tab_details", [("body", "Facet-details"), ("title", "Standard.Tab.detail")]),
    ], "Facet"))
    regions.append(_region("main", [
        _component("force:highlightsPanel", "force_highlightsPanel", [("collapsed", "false"), ("numVisibleActions", 3)]),
        _component("flexipage:tabset", "flexipage_tabset", [("tabs", "Facet-tabs")]),
    ]))
    side = _activities(spec, key)
    if side:
        regions.append(_region("rightsidebar", side))
    return _flexipage(spec, key, regions, "flexipage:recordHomePinnedLeftSidebarTemplateDesktop")


def app_xml(spec):
    a = spec.crm_app
    overrides = "".join(f"""
    <actionOverrides>
        <actionName>View</actionName>
        <content>{page_name(spec, k)}</content>
        <formFactor>Large</formFactor>
        <skipRecordTypeSelect>false</skipRecordTypeSelect>
        <type>Flexipage</type>
        <pageOrSobjectType>{spec.crm_object_api(k)}</pageOrSobjectType>
    </actionOverrides>""" for k in a["tabs"])
    tabs = "".join(f"\n    <tabs>{tab_name(spec, k)}</tabs>" for k in a["tabs"])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomApplication xmlns="http://soap.sforce.com/2006/04/metadata">{overrides}
    <brand>
        <headerColor>{escape(a['color'])}</headerColor>
        <shouldOverrideOrgTheme>false</shouldOverrideOrgTheme>
    </brand>
    <description>{escape(f"Tableau Next demo: {spec.company} — {spec.use_case}"[:255])}</description>
    <formFactors>Large</formFactors>
    <isNavAutoTempTabsDisabled>false</isNavAutoTempTabsDisabled>
    <isNavPersonalizationDisabled>false</isNavPersonalizationDisabled>
    <isNavTabPersistenceDisabled>false</isNavTabPersistenceDisabled>
    <label>{escape(a['label'][:255])}</label>
    <navType>Standard</navType>{tabs}
    <uiType>Lightning</uiType>
</CustomApplication>
"""


# ── Scheda laterale (LWC generato per la demo) ───────────────────────────────
def card_config(spec):
    """Configurazione della scheda: campi come <Oggetto>.<Campo> per lightning/uiRecordApi."""
    c = spec.crm_app["profile_card"]
    key = c["table"]
    obj = spec.crm_object_api(key)

    def api(fname):
        return f"{obj}.{spec.crm_field(key, fname)}"

    sections = [{"items": [{**x, "field": api(x["field"])} for x in s["items"]],
                 "bars": [{**x, "field": api(x["field"])} for x in s["bars"]]} for s in c["sections"]]
    fields = [api(c["title"]), *[api(f) for f in c["subtitle"]],
              *[x["field"] for s in sections for x in s["items"] + s["bars"]]]
    return {"color": spec.crm_app["color"], "title": api(c["title"]),
            "subtitle": [api(f) for f in c["subtitle"]], "sections": sections,
            "photos": c.get("photos") or {}, "fields": list(dict.fromkeys(fields))}


CARD_JS = """import { LightningElement, api, wire } from 'lwc';
import { getRecord } from 'lightning/uiRecordApi';
import CONFIG from './config';

// Scheda laterale stile Customer 360, generata dal Tableau Next Demo Builder.
// La configurazione (campi, etichette, icone, barre) sta in config.js.
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function parseDate(v) {
    const m = /^(\\d{4})-(\\d{2})-(\\d{2})/.exec(v || '');
    return m ? { y: +m[1], m: +m[2], d: +m[3] } : null;
}

function format(raw, display, fmt) {
    if (raw === null || raw === undefined || raw === '') return '—';
    if (fmt === 'currency') {
        return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', notation: 'compact',
            maximumFractionDigits: 1 }).format(raw);
    }
    if (fmt === 'percent') return `${Math.round(raw <= 1 ? raw * 100 : raw)}%`;
    if (fmt === 'date' || fmt === 'age') {
        const d = parseDate(raw);
        if (!d) return display;
        if (fmt === 'date') return `${MONTHS[d.m - 1]} ${d.d}, ${d.y}`;
        const now = new Date();
        let age = now.getFullYear() - d.y;
        if (now.getMonth() + 1 < d.m || (now.getMonth() + 1 === d.m && now.getDate() < d.d)) age -= 1;
        return `${age}`;
    }
    return display ?? `${raw}`;
}

export default class TnbCard extends LightningElement {
    @api recordId;
    record;
    error;
    photoFailed = false;
    fields = CONFIG.fields;

    handlePhotoError() {
        this.photoFailed = true;   // immagine non raggiungibile: si torna alle iniziali
    }

    @wire(getRecord, { recordId: '$recordId', optionalFields: '$fields' })
    wired({ data, error }) {
        this.record = data;
        this.error = error;
    }

    get cardStyle() {
        return `background:${CONFIG.color}`;
    }

    raw(api) {
        const f = this.record && this.record.fields[api.split('.')[1]];
        return f ? f.value : null;
    }

    display(api) {
        const f = this.record && this.record.fields[api.split('.')[1]];
        return f ? (f.displayValue ?? f.value) : null;
    }

    get view() {
        if (!this.record) return null;
        const title = this.display(CONFIG.title) || '';
        const initials = title.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
        const subtitle = CONFIG.subtitle.map((a) => this.display(a)).filter(Boolean).join(', ');
        const sections = CONFIG.sections.map((s, i) => ({
            key: `s${i}`,
            items: s.items.map((x, j) => ({
                key: `s${i}i${j}`, label: x.label, icon: `utility:${x.icon}`,
                value: format(this.raw(x.field), this.display(x.field), x.format)
            })),
            bars: s.bars.map((x, j) => {
                const v = Number(this.raw(x.field)) || 0;
                const pct = Math.max(0, Math.min(100, (v / (x.max || 100)) * 100));
                return { key: `s${i}b${j}`, label: x.label, value: format(v, `${v}`, x.format),
                    fill: `width:${pct}%` };
            })
        }));
        const photo = this.photoFailed ? null : ((CONFIG.photos || {})[title] || null);
        return { title, initials, photo, subtitle, sections };
    }
}
"""

CARD_HTML = """<template>
    <div class="card" style={cardStyle}>
        <template lwc:if={view}>
            <div class="head">
                <template lwc:if={view.photo}>
                    <img class="avatar photo" src={view.photo} alt={view.title} onerror={handlePhotoError} />
                </template>
                <template lwc:else>
                    <div class="avatar">{view.initials}</div>
                </template>
                <div>
                    <div class="title">{view.title}</div>
                    <div class="subtitle">{view.subtitle}</div>
                </div>
            </div>
            <template for:each={view.sections} for:item="s">
                <div key={s.key} class="section">
                    <template for:each={s.items} for:item="x">
                        <div key={x.key} class="item">
                            <lightning-icon icon-name={x.icon} size="xx-small" variant="inverse"></lightning-icon>
                            <span class="label">{x.label}:</span>
                            <span class="value">{x.value}</span>
                        </div>
                    </template>
                    <template for:each={s.bars} for:item="b">
                        <div key={b.key} class="bar">
                            <div class="bar-label"><span>{b.label}</span><span>{b.value}</span></div>
                            <div class="track"><div class="fill" style={b.fill}></div></div>
                        </div>
                    </template>
                </div>
            </template>
        </template>
        <template lwc:elseif={error}>
            <div class="section">Record not available.</div>
        </template>
    </div>
</template>
"""

CARD_CSS = """.card { color: #fff; border-radius: 0.5rem; padding: 1.25rem 1rem; min-height: 100%; }
.head { display: flex; align-items: center; gap: 0.875rem; padding-bottom: 1rem; }
.avatar { width: 4rem; height: 4rem; border-radius: 50%; background: rgba(255, 255, 255, 0.25);
    border: 2px solid #fff; display: flex; align-items: center; justify-content: center;
    font-size: 1.375rem; font-weight: 700; flex-shrink: 0; }
.photo { object-fit: cover; background: #fff; }
.title { font-size: 1.125rem; font-weight: 700; line-height: 1.3; }
.subtitle { font-size: 0.8125rem; opacity: 0.9; }
.section { border-top: 1px solid rgba(255, 255, 255, 0.35); padding: 0.75rem 0; }
.item { display: flex; align-items: center; gap: 0.375rem; font-size: 0.8125rem; padding: 0.2rem 0; }
.label { opacity: 0.85; }
.value { font-weight: 600; }
.bar { padding: 0.3rem 0; font-size: 0.8125rem; }
.bar-label { display: flex; justify-content: space-between; padding-bottom: 0.25rem; }
.track { height: 0.5rem; border-radius: 0.25rem; background: rgba(255, 255, 255, 0.3); overflow: hidden; }
.fill { height: 100%; background: #fff; border-radius: 0.25rem; }
"""


def card_meta_xml(spec):
    obj = spec.crm_object_api(spec.crm_app["profile_card"]["table"])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<LightningComponentBundle xmlns="http://soap.sforce.com/2006/04/metadata">
    <apiVersion>{LWC_API}</apiVersion>
    <isExposed>true</isExposed>
    <masterLabel>{escape(f"{spec.crm_app['label']} Profile Card"[:80])}</masterLabel>
    <targets>
        <target>lightning__RecordPage</target>
    </targets>
    <targetConfigs>
        <targetConfig targets="lightning__RecordPage">
            <objects>
                <object>{obj}</object>
            </objects>
        </targetConfig>
    </targetConfigs>
</LightningComponentBundle>
"""


def _write_card(spec, src):
    name = card_name(spec)
    d = src / "lwc" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.js").write_text(CARD_JS, encoding="utf-8")
    (d / f"{name}.html").write_text(CARD_HTML, encoding="utf-8")
    (d / f"{name}.css").write_text(CARD_CSS, encoding="utf-8")
    (d / "config.js").write_text("// Generato dal Tableau Next Demo Builder: non modificare a mano.\n"
                                 f"export default {json.dumps(card_config(spec), indent=4)};\n", encoding="utf-8")
    (d / f"{name}.js-meta.xml").write_text(card_meta_xml(spec), encoding="utf-8")


def permset_xml(spec):
    """Visibilità di app e schede da aggiungere al permission set della demo."""
    if not enabled(spec):
        return "", ""
    apps = f"""    <applicationVisibilities>
        <application>{app_name(spec)}</application>
        <visible>true</visible>
    </applicationVisibilities>"""
    tabs = "\n".join(f"""    <tabSettings>
        <tab>{tab_name(spec, k)}</tab>
        <visibility>Visible</visibility>
    </tabSettings>""" for k in spec.crm_app["tabs"])
    return apps, tabs


def lookup_field_permissions(spec):
    return [f"{spec.crm_object_api(lk['child'])}.{lk['api']}" for lk in lookups(spec)]


def write(spec, src):
    """Scrive nel progetto sfdx lookup, compact layout, schede, pagine, scheda laterale e app."""
    for lk in lookups(spec):
        lk = {**lk, "parent_object": spec.crm_object_api(lk["parent"])}
        obj = spec.crm_object_api(lk["child"])
        fdir = src / "objects" / obj / "fields"
        fdir.mkdir(parents=True, exist_ok=True)
        (fdir / f"{lk['api']}.field-meta.xml").write_text(lookup_field_xml(lk), encoding="utf-8")
    if not enabled(spec):
        return
    for d in ("tabs", "flexipages", "applications"):
        (src / d).mkdir(parents=True, exist_ok=True)
    for k in spec.crm_app["tabs"]:
        if not is_standard(spec, k):   # schede e compact layout degli oggetti standard sono dell'org
            obj = spec.crm_object_api(k)
            cdir = src / "objects" / obj / "compactLayouts"
            cdir.mkdir(parents=True, exist_ok=True)
            (cdir / f"{COMPACT_LAYOUT}.compactLayout-meta.xml").write_text(compact_layout_xml(spec, k), encoding="utf-8")
            (src / "tabs" / f"{obj}.tab-meta.xml").write_text(tab_xml(spec, k), encoding="utf-8")
        (src / "flexipages" / f"{page_name(spec, k)}.flexipage-meta.xml").write_text(
            flexipage_xml(spec, k), encoding="utf-8")
    if spec.crm_app.get("profile_card"):
        _write_card(spec, src)
    (src / "applications" / f"{app_name(spec)}.app-meta.xml").write_text(app_xml(spec), encoding="utf-8")


def teardown_metadata(spec):
    """Componenti da eliminare con --purge-crm, prima degli oggetti che li usano."""
    if not enabled(spec):
        return []
    out = ([f"CustomApplication:{app_name(spec)}"]
           + [f"FlexiPage:{page_name(spec, k)}" for k in spec.crm_app["tabs"]]
           + [f"CustomTab:{tab_name(spec, k)}" for k in spec.crm_app["tabs"] if not is_standard(spec, k)])
    if spec.crm_app.get("profile_card"):
        out.append(f"LightningComponentBundle:{card_name(spec)}")
    return out
