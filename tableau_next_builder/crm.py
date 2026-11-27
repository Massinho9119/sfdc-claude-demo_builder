"""Ingestion via CRM: i dati entrano in Data Cloud passando da oggetti custom Salesforce.

Alternativa all'Ingestion API che funziona con il solo login della Salesforce CLI
(nessuna Connected App, nessun token Data Cloud). Flusso:
  1. oggetto custom per tabella (`<slug>_<Oggetto>__c`), campi `<campo>__c` → stessi nomi
     dei campi DLO dell'Ingestion API, quindi semantic model, viz e dashboard non cambiano
  2. permission set della demo (accesso completo) assegnato all'utente della CLI
  3. lettura degli oggetti concessa al connettore CRM di Data Cloud
  4. caricamento CSV con Bulk API 2.0 (upsert sulla chiave primaria → rilanciabile)
  5. data stream dal connettore SalesforceDotCom, attesa DLO ACTIVE e sincronizzazione

Regole codificate:
  - chiave primaria della tabella = campo External ID univoco (il nome record è un AutoNumber)
  - scala dei campi Number ricavata dai dati (max 6 decimali), precisione 18
  - permessi del connettore nel permission set standard `sfdc_a360_sfcrm_data_extract`
"""
import time
from pathlib import Path
from xml.sax.saxutils import escape

from . import crm_app, sfcli, ui
from .client import ApiError

CONNECTOR_PERMSET = "sfdc_a360_sfcrm_data_extract"
DLO_FIELD_SUFFIX = "_c__c"   # campo CRM `aum__c` → campo DLO `aum_c__c`
METADATA_API = "62.0"


# ── Nomi ─────────────────────────────────────────────────────────────────────
DEMO_TAG_FIELD = "TNB_Demo__c"   # etichetta della demo sui record degli oggetti standard


def object_api(spec, key):
    return spec.crm_object_api(key)


def is_standard(spec, key):
    return bool(spec.tables[key]["crm_object"])


def field_api(spec, key, fname):
    return spec.crm_field(key, fname)


def own_fields(spec, key):
    """Campi da creare nel CRM: tutti sugli oggetti della demo, solo i non standard sugli oggetti standard."""
    t = spec.tables[key]
    return [f for f in t["fields"] if f not in t["crm_fields"]]


def permset_name(spec):
    return f"TNB_{spec.workspace}"[:80]


def stream_name(spec, key):
    return f"{spec.stream_name(key)}_crm"[:80]


# ── Metadati (oggetti, campi, permission set) ───────────────────────────────
def _scale(series):
    """Decimali effettivamente presenti nei dati (0–6)."""
    best = 0
    for v in series.dropna().astype(float).head(5000):
        s = f"{v:.6f}".rstrip("0")
        best = max(best, len(s.split(".")[1]) if "." in s else 0)
    return best


def _field_xml(api, fname, ftype, is_pk, scale, description):
    label = fname.replace("_", " ").title()[:40]
    if ftype == "Text":
        body = "<type>Text</type>\n    <length>255</length>"
    elif ftype == "Number":
        body = f"<type>Number</type>\n    <precision>18</precision>\n    <scale>{scale}</scale>"
    else:
        body = "<type>Date</type>"
    if is_pk:
        body += "\n    <externalId>true</externalId>\n    <unique>true</unique>"
    desc = f"\n    <description>{escape(description[:1000])}</description>" if description else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomField xmlns="http://soap.sforce.com/2006/04/metadata">
    <fullName>{api}</fullName>
    <label>{escape(label)}</label>{desc}
    {body}
</CustomField>
"""


def _object_xml(spec, table):
    in_app = crm_app.enabled(spec) and table["key"] in spec.crm_app["tabs"]
    if in_app:   # nell'app l'oggetto si chiama come la tabella (es. "Client"), senza prefisso
        label, plural = escape(table["label_singular"][:40]), escape(table["label"][:40])
    else:
        label = plural = escape(f"{spec.slug} {table['label']}"[:40])
    name = table.get("name_field")
    if name:   # il record si chiama come il campo nome (es. "Client A1"), valorizzato al caricamento
        meta = table["fields"][name].get("dimension") or {}
        name_xml = f"""<nameField>
        <label>{escape((meta.get('label') or 'Name')[:40])}</label>
        <type>Text</type>
    </nameField>"""
    else:
        name_xml = """<nameField>
        <label>Record</label>
        <type>AutoNumber</type>
        <displayFormat>R-{0000000}</displayFormat>
    </nameField>"""
    compact = f"\n    <compactLayoutAssignment>{crm_app.COMPACT_LAYOUT}</compactLayoutAssignment>" if in_app else ""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomObject xmlns="http://soap.sforce.com/2006/04/metadata">{compact}
    <label>{label}</label>
    <pluralLabel>{plural}</pluralLabel>
    <description>{escape(f"Tableau Next demo ({spec.company}): {table['description']}"[:1000])}</description>
    {name_xml}
    <deploymentStatus>Deployed</deploymentStatus>
    <sharingModel>ReadWrite</sharingModel>
    <enableActivities>{'true' if table.get('activities') else 'false'}</enableActivities>
    <enableReports>true</enableReports>
    <enableSearch>{'true' if in_app else 'false'}</enableSearch>
</CustomObject>
"""


def _permset_xml(spec):
    objs, flds = [], []
    for key in spec.tables:
        obj = object_api(spec, key)
        if is_standard(spec, key):
            # oggetto dell'org: nessun permesso "vedi/modifica tutto", solo i campi della demo
            flds.append(_field_permission(f"{obj}.{DEMO_TAG_FIELD}"))
        else:
            objs.append(f"""    <objectPermissions>
        <allowCreate>true</allowCreate>
        <allowDelete>true</allowDelete>
        <allowEdit>true</allowEdit>
        <allowRead>true</allowRead>
        <modifyAllRecords>true</modifyAllRecords>
        <object>{obj}</object>
        <viewAllRecords>true</viewAllRecords>
    </objectPermissions>""")
        for fname in own_fields(spec, key):
            flds.append(_field_permission(f"{obj}.{field_api(spec, key, fname)}"))
    flds = list(dict.fromkeys(flds))
    flds += [_field_permission(f) for f in crm_app.lookup_field_permissions(spec)]
    apps, tabs = crm_app.permset_xml(spec)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<PermissionSet xmlns="http://soap.sforce.com/2006/04/metadata">
{apps}
    <description>Accesso agli oggetti CRM della demo {escape(spec.company)} ({escape(spec.use_case)}).</description>
{chr(10).join(flds)}
    <hasActivationRequired>false</hasActivationRequired>
    <label>{escape(f"Tableau Next Demo {spec.workspace}"[:80])}</label>
{chr(10).join(objs)}
{tabs}
</PermissionSet>
"""


def _tag_field_xml():
    """Campo condiviso da tutte le demo: dice a quale demo appartiene un record di un oggetto standard."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CustomField xmlns="http://soap.sforce.com/2006/04/metadata">
    <fullName>{DEMO_TAG_FIELD}</fullName>
    <label>Tableau Next Demo</label>
    <description>Workspace della demo Tableau Next che ha creato il record. La rimozione della demo cancella solo i record con questo valore.</description>
    <type>Text</type>
    <length>80</length>
</CustomField>
"""


def _field_permission(field):
    return f"""    <fieldPermissions>
        <editable>true</editable>
        <field>{field}</field>
        <readable>true</readable>
    </fieldPermissions>"""


def has_follow_up_flow(spec):
    t = spec.dashboard.get("table")
    return bool(t and t.get("button"))


def _flow_xml(spec):
    """Screen flow lanciato dal pulsante della tabella: crea un Task sul record selezionato.

    Input dal pulsante: recordId (Id CRM della riga) e recordName (nome mostrato nella finestra).
    L'oggetto del record deve avere enableActivities=true (lo imposta write_metadata).
    """
    b = spec.dashboard["table"]["button"]
    label = escape(b["text"][:80])

    def assign(field, value):
        return (f"        <inputAssignments><field>{field}</field><value>{value}</value></inputAssignments>")

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
    <apiVersion>{METADATA_API}</apiVersion>
    <description>Tableau Next demo ({escape(spec.company)}): creates a follow-up Task on the record selected in the dashboard table.</description>
    <environments>Default</environments>
    <interviewLabel>{label} {{!$Flow.CurrentDateTime}}</interviewLabel>
    <label>{escape(f"{spec.workspace} {b['text']}"[:80])}</label>
    <processMetadataValues>
        <name>BuilderType</name>
        <value><stringValue>LightningFlowBuilder</stringValue></value>
    </processMetadataValues>
    <processMetadataValues>
        <name>CanvasMode</name>
        <value><stringValue>AUTO_LAYOUT_CANVAS</stringValue></value>
    </processMetadataValues>
    <processType>Flow</processType>
    <recordCreates>
        <name>Create_Task</name>
        <label>Create Task</label>
        <locationX>176</locationX>
        <locationY>242</locationY>
        <connector><targetReference>Confirmation_Screen</targetReference></connector>
{assign("WhatId", "<elementReference>recordId</elementReference>")}
{assign("Subject", "<elementReference>Task_Subject</elementReference>")}
{assign("ActivityDate", "<elementReference>Due_Date</elementReference>")}
{assign("Description", "<elementReference>Task_Comments</elementReference>")}
{assign("Priority", "<stringValue>High</stringValue>")}
{assign("Status", "<stringValue>Not Started</stringValue>")}
{assign("OwnerId", "<elementReference>$User.Id</elementReference>")}
        <object>Task</object>
        <storeOutputAutomatically>true</storeOutputAutomatically>
    </recordCreates>
    <screens>
        <name>Task_Details</name>
        <label>Task Details</label>
        <locationX>176</locationX>
        <locationY>134</locationY>
        <allowBack>false</allowBack>
        <allowFinish>true</allowFinish>
        <allowPause>false</allowPause>
        <connector><targetReference>Create_Task</targetReference></connector>
        <fields>
            <name>Task_Subject</name>
            <dataType>String</dataType>
            <defaultValue><stringValue>Follow-up: {{!recordName}}</stringValue></defaultValue>
            <fieldText>Subject</fieldText>
            <fieldType>InputField</fieldType>
            <isRequired>true</isRequired>
        </fields>
        <fields>
            <name>Due_Date</name>
            <dataType>Date</dataType>
            <defaultValue><elementReference>$Flow.CurrentDate</elementReference></defaultValue>
            <fieldText>Due Date</fieldText>
            <fieldType>InputField</fieldType>
            <isRequired>true</isRequired>
        </fields>
        <fields>
            <name>Task_Comments</name>
            <fieldText>Comments</fieldText>
            <fieldType>LargeTextArea</fieldType>
            <isRequired>false</isRequired>
        </fields>
        <showFooter>true</showFooter>
        <showHeader>true</showHeader>
    </screens>
    <screens>
        <name>Confirmation_Screen</name>
        <label>Confirmation</label>
        <locationX>176</locationX>
        <locationY>350</locationY>
        <allowBack>false</allowBack>
        <allowFinish>true</allowFinish>
        <allowPause>false</allowPause>
        <fields>
            <name>Confirmation_Text</name>
            <fieldText>&lt;p&gt;&lt;b&gt;Task created&lt;/b&gt; for {{!recordName}}.&lt;/p&gt;</fieldText>
            <fieldType>DisplayText</fieldType>
        </fields>
        <showFooter>true</showFooter>
        <showHeader>true</showHeader>
    </screens>
    <start>
        <locationX>50</locationX>
        <locationY>0</locationY>
        <connector><targetReference>Task_Details</targetReference></connector>
    </start>
    <status>Active</status>
    <variables>
        <name>recordId</name>
        <dataType>String</dataType>
        <isCollection>false</isCollection>
        <isInput>true</isInput>
        <isOutput>false</isOutput>
    </variables>
    <variables>
        <name>recordName</name>
        <dataType>String</dataType>
        <isCollection>false</isCollection>
        <isInput>true</isInput>
        <isOutput>false</isOutput>
    </variables>
</Flow>
"""


def _asset_xml(name, file_name):
    """Immagine (logo) per il widget image della dashboard: visibile a tutta l'org."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<ContentAsset xmlns="http://soap.sforce.com/2006/04/metadata">
    <isVisibleByExternalUsers>true</isVisibleByExternalUsers>
    <language>en_US</language>
    <masterLabel>{escape(name)}</masterLabel>
    <relationships>
        <organization>
            <access>VIEWER</access>
        </organization>
    </relationships>
    <versions>
        <version>
            <number>1</number>
            <pathOnClient>{escape(file_name)}</pathOnClient>
        </version>
    </versions>
</ContentAsset>
"""


def _field_description(f):
    meta = f.get("dimension") or f.get("measure") or {}
    return meta.get("description", "")


def write_metadata(spec, frames, project_dir):
    """Genera un progetto sfdx con oggetti, campi e permission set della demo."""
    root = Path(project_dir)
    src = root / "force-app" / "main" / "default"
    root.mkdir(parents=True, exist_ok=True)
    (root / "sfdx-project.json").write_text(
        '{"packageDirectories":[{"path":"force-app","default":true}],'
        f'"sourceApiVersion":"{METADATA_API}"}}', encoding="utf-8")
    for key, t in spec.tables.items():
        obj = object_api(spec, key)
        odir = src / "objects" / obj
        (odir / "fields").mkdir(parents=True, exist_ok=True)
        if is_standard(spec, key):
            # oggetto dell'org: non si ridefinisce, si aggiungono solo i campi (e l'etichetta della demo)
            (odir / "fields" / f"{DEMO_TAG_FIELD}.field-meta.xml").write_text(_tag_field_xml(), encoding="utf-8")
        else:
            (odir / f"{obj}.object-meta.xml").write_text(_object_xml(spec, t), encoding="utf-8")
        pk = t["primary_key"]
        for fname in own_fields(spec, key):
            f = t["fields"][fname]
            scale = _scale(frames[key][fname]) if f["type"] == "Number" else 0
            api = field_api(spec, key, fname)
            (odir / "fields" / f"{api}.field-meta.xml").write_text(
                _field_xml(api, fname, f["type"], fname == pk, scale, _field_description(f)), encoding="utf-8")
    crm_app.write(spec, src)
    (src / "permissionsets").mkdir(parents=True, exist_ok=True)
    (src / "permissionsets" / f"{permset_name(spec)}.permissionset-meta.xml").write_text(
        _permset_xml(spec), encoding="utf-8")
    if has_follow_up_flow(spec):
        (src / "flows").mkdir(parents=True, exist_ok=True)
        (src / "flows" / f"{spec.flow_name}.flow-meta.xml").write_text(_flow_xml(spec), encoding="utf-8")
    logo = spec.dashboard.get("logo")
    if logo:
        adir = src / "contentassets"
        adir.mkdir(parents=True, exist_ok=True)
        name = spec.dashboard["logo_asset"]
        (adir / f"{name}.asset").write_bytes(Path(logo).read_bytes())
        (adir / f"{name}.asset-meta.xml").write_text(_asset_xml(name, Path(logo).name), encoding="utf-8")
    return root


def deploy_metadata(spec, frames, alias, project_dir):
    root = write_metadata(spec, frames, project_dir)
    out = sfcli.run(["project", "deploy", "start", "--source-dir", "force-app", "--wait", "30"],
                    alias, cwd=str(root), check=False)
    if out.get("status") != 0:
        failures = out.get("result", {}).get("details", {}).get("componentFailures", []) or out.get("data", {}).get("details", {}).get("componentFailures", [])
        if isinstance(failures, dict):
            failures = [failures]
        msgs = [f"{f.get('fullName')}: {f.get('problem')}" for f in failures] or [out.get("message", "errore")]
        raise ApiError("Deploy oggetti CRM fallito:\n    " + "\n    ".join(msgs[:10]))
    ui.ok(f"Oggetti CRM pronti: {', '.join(object_api(spec, k) for k in spec.tables)}")
    if crm_app.lookups(spec):
        ui.ok(f"Collegamenti tra oggetti: {len(crm_app.lookups(spec))} lookup")
    if crm_app.enabled(spec):
        ui.ok(f"App Lightning '{spec.crm_app['label']}' ({crm_app.app_name(spec)}) con "
              f"{len(spec.crm_app['tabs'])} schede e pagine record")
    if has_follow_up_flow(spec):
        ui.ok(f"Flow per il pulsante della dashboard: {spec.flow_name}")
    if spec.dashboard.get("logo"):
        ui.ok(f"Logo caricato come immagine: {spec.dashboard['logo_asset']}")

    out = sfcli.run(["org", "assign", "permset", "--name", permset_name(spec)], alias, check=False)
    if out.get("status") == 0 or "duplicate" in str(out).lower():
        ui.ok(f"Permission set assegnato: {permset_name(spec)}")
    else:
        raise ApiError(f"Assegnazione permission set fallita: {out.get('message')}")


# ── Accesso del connettore Data Cloud agli oggetti ──────────────────────────
def grant_connector_access(client, spec):
    q = client.must("GET", "dc_api", "/query", "Lettura permission set del connettore",
                    params={"q": f"SELECT Id FROM PermissionSet WHERE Name = '{CONNECTOR_PERMSET}'"})
    recs = q.json().get("records", [])
    if not recs:
        raise ApiError(f"Permission set '{CONNECTOR_PERMSET}' non trovato: Data Cloud è attivo nell'org?")
    parent = recs[0]["Id"]

    # Il permission set del connettore ha "View All Fields (Global)": basta il permesso
    # sull'oggetto con View All Fields; i FieldPermissions servono solo se manca il globale.
    existing = client.must("GET", "dc_api", "/query", "Lettura permessi connettore", params={
        "q": f"SELECT SobjectType FROM ObjectPermissions WHERE ParentId = '{parent}'"}).json().get("records", [])
    have = {r["SobjectType"] for r in existing}
    objects = [{"attributes": {"type": "ObjectPermissions"}, "ParentId": parent, "SobjectType": object_api(spec, k),
                "PermissionsRead": True, "PermissionsViewAllRecords": True, "PermissionsViewAllFields": True}
               for k in spec.tables if object_api(spec, k) not in have]
    names = {(object_api(spec, k), f"{object_api(spec, k)}.{field_api(spec, k, f)}")
             for k in spec.tables for f in own_fields(spec, k)}
    names |= {(object_api(spec, k), f"{object_api(spec, k)}.{DEMO_TAG_FIELD}") for k in spec.tables if is_standard(spec, k)}
    fields = [{"attributes": {"type": "FieldPermissions"}, "ParentId": parent, "SobjectType": obj,
               "Field": field, "PermissionsRead": True} for obj, field in sorted(names)]

    errors = []
    for batch in [objects[i:i + 200] for i in range(0, len(objects), 200)] + \
                 [fields[i:i + 200] for i in range(0, len(fields), 200)]:
        r = client.must("POST", "dc_api", "/composite/sobjects", "Permessi connettore Data Cloud",
                        json={"allOrNone": False, "records": batch})
        for res in r.json():
            for e in res.get("errors", []):
                msg = e.get("message", "")
                if e.get("statusCode") == "DUPLICATE_VALUE" or "View All Fields (Global)" in msg:
                    continue  # già concesso, oppure coperto dal permesso globale
                errors.append(f"{e.get('statusCode')}: {msg[:300]}")
    if errors:
        raise ApiError("Permessi al connettore Data Cloud non concessi:\n    " + "\n    ".join(errors[:5]))
    ui.ok(f"Connettore Data Cloud autorizzato a leggere {len(spec.tables)} oggetti")


# ── Caricamento dati ─────────────────────────────────────────────────────────
# Campi standard calcolati dalla piattaforma: non si caricano (Name di un Person Account = Nome + Cognome)
READ_ONLY_STANDARD = {"PersonAccount": {"Name"}}


def csv_frame(spec, key, df, record_type_id=None):
    """Colonne CRM: nome API di ogni campo, Name dal campo nome, lookup per chiave esterna
    (`<lookup>__r.<chiave>`); sugli oggetti standard anche etichetta della demo e record type."""
    t = spec.tables[key]
    skip = {f for f, api in t["crm_fields"].items() if api in READ_ONLY_STANDARD.get(t["crm_object"], set())}
    out = df.drop(columns=list(skip)).rename(columns={c: field_api(spec, key, c) for c in df.columns})
    if t.get("name_field") and not t["crm_object"]:
        out["Name"] = df[t["name_field"]].astype(str).str.slice(0, 80)
    if t["crm_object"]:
        out[DEMO_TAG_FIELD] = spec.workspace
    if record_type_id:
        out["RecordTypeId"] = record_type_id
    for lk in crm_app.lookup_columns(spec, key):
        out[f"{lk['api'][:-3]}__r.{field_api(spec, lk['parent'], lk['parent_key'])}"] = df[lk["field"]]
    return out


def _person_record_type(alias):
    out = sfcli.run(["data", "query", "--query",
                     "SELECT Id, DeveloperName FROM RecordType WHERE SobjectType = 'Account' "
                     "AND IsPersonType = true AND IsActive = true"], alias)
    recs = out["result"]["records"]
    if not recs:
        raise ApiError("Person Account non attivi nell'org: impossibile usare crm_object PersonAccount")
    return next((r["Id"] for r in recs if r["DeveloperName"] == "PersonAccount"), recs[0]["Id"])


def _count(alias, obj):
    return sfcli.run(["data", "query", "--query", f"SELECT COUNT() FROM {obj}"], alias)["result"]["totalSize"]


def load_data(spec, frames, alias, data_dir):
    """Restituisce {tabella: righe attese in Data Cloud}. Per un oggetto standard sono tutte le righe
    dell'oggetto (lo stream dell'org le porta tutte; il semantic model filtra quelle della demo)."""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for key in crm_app.load_order(spec):
        df = frames[key]
        t, obj = spec.tables[key], object_api(spec, key)
        rt = _person_record_type(alias) if t["crm_object"] == "PersonAccount" else None
        path = data_dir / f"{obj}_{key}.csv"
        csv_frame(spec, key, df, rt).to_csv(path, index=False, lineterminator="\n")
        out = sfcli.run(["data", "upsert", "bulk", "--sobject", obj, "--file", str(path),
                         "--external-id", field_api(spec, key, t["primary_key"]), "--line-ending", "LF",
                         "--wait", "15"], alias, check=False)
        res = out.get("result") or out.get("data") or {}
        failed = int(res.get("jobInfo", res).get("numberRecordsFailed", 0) or 0)
        processed = int(res.get("jobInfo", res).get("numberRecordsProcessed", len(df)) or 0)
        if out.get("status") != 0 or failed:
            raise ApiError(f"Caricamento {obj} fallito ({failed} righe in errore): {out.get('message', '')[:400]}")
        counts[key] = _count(alias, obj) if t["crm_object"] else len(df)
        ui.ok(f"Caricato {obj}: {processed} righe" + (f" (etichetta {DEMO_TAG_FIELD} = {spec.workspace})"
                                                       if t["crm_object"] else ""))
    return counts


# ── Data stream dal connettore CRM ───────────────────────────────────────────
def crm_connector(client):
    r = client.must("GET", "dc_api", "/ssot/connections", "Lettura connettore CRM",
                    params={"connectorType": "SalesforceDotCom", "limit": 50})
    conns = r.json().get("connections", [])
    home = [c for c in conns if c.get("alias") == "Home"] or conns
    if not home:
        raise ApiError("Nessun connettore Salesforce CRM in Data Cloud (Setup Data Cloud → Salesforce CRM)")
    return home[0]["name"]


def _stream_payload(spec, key, connector, name=None):
    """Il campo sorgente `aum__c` va dichiarato nel DLO come `aum_c` (Data Cloud non accetta
    `__c` nei nomi e aggiunge il proprio suffisso → nome API finale `aum_c__c`)."""
    t, obj = spec.tables[key], object_api(spec, key)
    name = name or stream_name(spec, key)
    # Sugli oggetti standard si dichiarano solo i campi aggiunti dalla demo: i campi standard sono già
    # nello stream dell'org, e dichiararli richiederebbe il loro tipo esatto (es. Phone → PHONE)
    apis = [(field_api(spec, key, n), t["fields"][n]["type"]) for n in own_fields(spec, key)]
    if t["crm_object"]:
        apis.append((DEMO_TAG_FIELD, "Text"))
    source = [{"name": "Id", "dataType": "Text"}, {"name": "SystemModstamp", "dataType": "DateTime"}]
    source += [{"name": api, "dataType": ftype} for api, ftype in apis]
    fields = [{"name": "Id", "label": "Record ID", "dataType": "Text", "isPrimaryKey": True},
              {"name": "SystemModstamp", "label": "System Modstamp", "dataType": "DateTime", "isPrimaryKey": False}]
    fields += [{"name": api.replace("__c", "_c"), "label": api, "dataType": ftype, "isPrimaryKey": False}
               for api, ftype in apis]
    return {
        "name": name,
        "label": name,
        "datastreamType": "SFDC",
        "connectorInfo": {"connectorType": "SalesforceDotCom",
                          "connectorDetails": {"name": connector, "sourceObject": obj}},
        "dataLakeObjectInfo": {
            "label": name, "category": "Profile" if t["crm_object"] else "Other",
            "dataspaceInfo": [{"name": "default"}],
            "dataLakeFieldInputRepresentations": fields,
            "recordModifiedFieldName": "SystemModstamp",
        },
        "sourceFields": source,
        "mappings": [],
    }


def create_streams(client, spec):
    """Restituisce {table_key: nome stream}. Riusa gli stream già esistenti.

    Data Cloud ammette UN solo stream per oggetto CRM: per un oggetto standard si usa quello dell'org
    (es. Account_Home). Il POST con il suo nome lo aggiorna con i campi della demo e lo attiva."""
    connector = crm_connector(client)
    r = client.call("GET", "dc_api", "/ssot/data-streams", params={"limit": 200})
    listed = r.json().get("dataStreams", []) if r.ok else []
    existing = {ds.get("name") for ds in listed}
    by_source = {((ds.get("connectorInfo") or {}).get("connectorDetails") or {}).get("sourceObject"): ds.get("name")
                 for ds in listed if (ds.get("connectorInfo") or {}).get("connectorType") == "SalesforceDotCom"}
    streams = {}
    for key in spec.tables:
        if is_standard(spec, key):
            obj = object_api(spec, key)
            name = by_source.get(obj) or f"{obj}_Home"
            r = client.call("POST", "dc_api", "/ssot/data-streams", json=_stream_payload(spec, key, connector, name))
            if not r.ok:
                raise ApiError(f"Aggiornamento dello stream {name} con i campi della demo fallito", r)
            streams[key] = name
            ui.ok(f"Stream dell'org riutilizzato: {name} (oggetto standard {obj}, aggiunti i campi della demo)")
            continue
        name = stream_name(spec, key)
        if name in existing:
            streams[key] = name
            ui.info(f"Stream esistente riutilizzato: {name}")
            continue
        r = client.call("POST", "dc_api", "/ssot/data-streams", json=_stream_payload(spec, key, connector))
        if not r.ok:
            raise ApiError(f"Creazione stream CRM per {object_api(spec, key)} fallita", r)
        streams[key] = r.json().get("name", name)
        ui.ok(f"Stream creato: {streams[key]}")
    return streams


def refresh_streams(client, streams):
    """Chiede una sincronizzazione immediata: senza, il primo caricamento resta in attesa."""
    for name in streams.values():
        r = client.call("POST", "dc_api", f"/ssot/data-streams/{name}/actions/run", json={})
        if r.ok:
            ui.ok(f"Sincronizzazione avviata: {name}")
        else:
            ui.info(f"Refresh manuale di {name} non disponibile ({r.status_code}): attendo il ciclo automatico")


def wait_synced(client, streams, expected, timeout=1500, interval=20, sleep=time.sleep):
    """Attende che ogni stream abbia almeno le righe attese. Restituisce {key: righe}."""
    pending, done = dict(streams), {}
    start = time.time()
    while pending and time.time() - start < timeout:
        for key, name in list(pending.items()):
            r = client.call("GET", "dc_api", f"/ssot/data-streams/{name}")
            if not r.ok:
                continue
            d = r.json()
            total = int(d.get("totalRecords") or 0)
            if total >= expected[key] and d.get("lastRunStatus") in ("SUCCESS", "Success", None):
                done[key] = total
                del pending[key]
                print()
                ui.ok(f"{name}: {total} righe in Data Cloud  ({int(time.time() - start)}s)")
        if pending:
            ui.progress(f"Data Cloud sincronizza {len(pending)} oggetto/i dal CRM "
                        f"({int(time.time() - start)}s — 5–15 min è normale)")
            sleep(interval)
    for key, name in pending.items():
        print()
        ui.warn(f"{name}: sincronizzazione non completata dopo {timeout}s. Proseguo; i dati arriveranno a breve.")
        done[key] = None
    return done
