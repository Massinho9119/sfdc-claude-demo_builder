#!/usr/bin/env python3
"""Regole del canale ingestion 'crm', verificate offline (nessuna org).

Ogni regola qui sotto è stata scoperta su un'org reale: se il test fallisce, la build CRM si rompe.
Uso:  python tests/test_crm.py
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import json  # noqa: E402

from tableau_next_builder import crm, crm_app, dashboard, semantic, viz  # noqa: E402
from tableau_next_builder.datagen import generate_data  # noqa: E402
from tableau_next_builder.spec import load_spec  # noqa: E402

PACK = ROOT / "tests" / "fixtures" / "wealth_advisor_pack"


def main():
    spec = load_spec(PACK)
    frames, _ = generate_data(spec)
    checks = []

    def check(label, ok):
        checks.append(ok)
        print(f"  {'✅' if ok else '❌'} {label}")

    # Nomi CRM
    check("Oggetto CRM = <slug>_<Oggetto>__c", crm.object_api(spec, "fact") == "acme_Fact_Client_Activity__c")
    check("Permission set della demo", crm.permset_name(spec) == "TNB_acme_wealth_advisor")

    # Metadati
    with tempfile.TemporaryDirectory() as tmp:
        root = crm.write_metadata(spec, frames, tmp)
        fdir = root / "force-app/main/default/objects/acme_Fact_Client_Activity__c/fields"
        pk = (fdir / "record_id__c.field-meta.xml").read_text(encoding="utf-8")
        ws = (fdir / "wallet_share__c.field-meta.xml").read_text(encoding="utf-8")
        yr = (fdir / "year__c.field-meta.xml").read_text(encoding="utf-8")
        check("Chiave primaria = External ID univoco", "<externalId>true</externalId>" in pk and "<unique>true</unique>" in pk)
        check("Scala Number ricavata dai dati (wallet_share → 4)", "<scale>4</scale>" in ws)
        check("Interi senza decimali (year → 0)", "<scale>0</scale>" in yr)

    # Stream: i campi DLO si dichiarano <campo>_c, con sourceFields e dataType
    p = crm._stream_payload(spec, "fact", "SalesforceDotCom_Home")
    dlo = {f["name"] for f in p["dataLakeObjectInfo"]["dataLakeFieldInputRepresentations"]}
    check("Campo DLO dichiarato come aum_c (non aum__c)", "aum_c" in dlo and "aum__c" not in dlo)
    check("Id è la chiave primaria del DLO", any(f["name"] == "Id" and f["isPrimaryKey"]
                                                  for f in p["dataLakeObjectInfo"]["dataLakeFieldInputRepresentations"]))
    check("sourceFields con chiave 'dataType'", all(set(f) == {"name", "dataType"} for f in p["sourceFields"]))
    check("sourceFields con i nomi CRM (aum__c)", any(f["name"] == "aum__c" for f in p["sourceFields"]))

    # Semantic model: in modalità CRM i campi DLO sono <campo>_c__c
    spec.dlo_field_suffix = crm.DLO_FIELD_SUFFIX
    sdo = semantic._sdo_payload(spec.tables["fact"], "acme_Fact_Client_Activity_c_Home__dll", spec)
    names = {d["dataObjectFieldName"] for d in sdo["semanticDimensions"] + sdo["semanticMeasurements"]}
    check("SDO punta a aum_c__c", "aum_c__c" in names and "aum__c" not in names)

    # Id del record CRM come dimensione (link e pulsanti della tabella operativa)
    sdo = semantic._sdo_payload(spec.tables["clients"], "acme_Dim_Client_c_Home__dll", spec)
    check("Clients espone Id__c (record_id)", any(d["dataObjectFieldName"] == "Id__c" for d in sdo["semanticDimensions"]))

    # Pulsante "crea task": attività sull'oggetto, Flow e logo nello stesso deploy
    with tempfile.TemporaryDirectory() as tmp:
        root = crm.write_metadata(spec, frames, tmp)
        src = root / "force-app/main/default"
        obj = (src / "objects/acme_Dim_Client__c/acme_Dim_Client__c.object-meta.xml").read_text(encoding="utf-8")
        fact = (src / "objects/acme_Fact_Client_Activity__c/acme_Fact_Client_Activity__c.object-meta.xml").read_text(encoding="utf-8")
        flow = (src / f"flows/{spec.flow_name}.flow-meta.xml").read_text(encoding="utf-8")
        check("Attività abilitate solo sull'oggetto del pulsante",
              "<enableActivities>true</enableActivities>" in obj and "<enableActivities>false</enableActivities>" in fact)
        check("Flow con input recordId/recordName e Task.WhatId",
              "<name>recordId</name>" in flow and "<name>recordName</name>" in flow and "<field>WhatId</field>" in flow)
        check("Logo come ContentAsset", (src / "contentassets/acme_logo.asset").exists()
              and "<relationships>" in (src / "contentassets/acme_logo.asset-meta.xml").read_text(encoding="utf-8"))

    # App CRM: lookup dalle relazioni, nome record leggibile, pagine record e app
    lks = {(lk["child"], lk["parent"]): lk for lk in crm_app.lookups(spec)}
    check("Lookup dal fatto verso le anagrafiche", set(lks) == {("fact", "clients"), ("fact", "advisors")})
    order = crm_app.load_order(spec)
    check("Anagrafiche caricate prima del fatto", order.index("clients") < order.index("fact")
          and order.index("advisors") < order.index("fact"))
    csv = crm.csv_frame(spec, "fact", frames["fact"])
    check("CSV: lookup per chiave esterna (client_ref__r.client_id__c)", "client_ref__r.client_id__c" in csv.columns)
    csv = crm.csv_frame(spec, "clients", frames["clients"])
    check("CSV: Name valorizzato dal campo nome", (csv["Name"] == frames["clients"]["client_name"]).all())
    check("Schede = anagrafiche con un campo nome", spec.crm_app["tabs"] == ["clients", "advisors"])
    with tempfile.TemporaryDirectory() as tmp:
        src = crm.write_metadata(spec, frames, tmp) / "force-app/main/default"
        obj = (src / "objects/acme_Dim_Client__c/acme_Dim_Client__c.object-meta.xml").read_text(encoding="utf-8")
        page = (src / "flexipages/acme_Dim_Client_Record_Page.flexipage-meta.xml").read_text(encoding="utf-8")
        app = (src / "applications/TNB_acme_wealth_advisor.app-meta.xml").read_text(encoding="utf-8")
        perm = (src / f"permissionsets/{crm.permset_name(spec)}.permissionset-meta.xml").read_text(encoding="utf-8")
        lookup = (src / "objects/acme_Fact_Client_Activity__c/fields/client_ref__c.field-meta.xml").read_text(encoding="utf-8")
        check("Nome record Text (non AutoNumber) e compact layout",
              "<type>Text</type>" in obj.split("</nameField>")[0] and "<compactLayoutAssignment>" in obj)
        check("Lookup verso l'oggetto padre con relationshipName",
              "<referenceTo>acme_Dim_Client__c</referenceTo>" in lookup and "<relationshipName>" in lookup)
        check("Pagina con Dynamic Forms, senza l'Id tecnico, e attività",
              "Record.client_name__c" not in page and "Record.segment__c" in page
              and "Record.client_id__c" not in page and "activityPanel" in page)
        check("App con schede e pagina record come default",
              "<tabs>acme_Dim_Client__c</tabs>" in app and "<content>acme_Dim_Client_Record_Page</content>" in app)
        check("Permission set: app visibile e lookup leggibili",
              "<application>TNB_acme_wealth_advisor</application>" in perm
              and "acme_Fact_Client_Activity__c.client_ref__c" in perm)

    # Oggetti standard (Person Account) e scheda laterale: pacchetto Acme FSC
    fsc = load_spec(ROOT / "industries" / "fins" / "wealth_advisor_fsc")
    fsc.dlo_field_suffix = crm.DLO_FIELD_SUFFIX
    fsc_frames, _ = generate_data(fsc)
    check("Tabella su oggetto standard → Account", crm.object_api(fsc, "clients") == "Account")
    check("Campi: standard dove mappati, custom con prefisso altrimenti",
          fsc.crm_field("clients", "email") == "PersonEmail" and fsc.crm_field("clients", "segment") == "acme_segment__c")
    check("Nomi DLO: FirstName → FirstName__c, acme_segment__c → acme_segment_c__c",
          fsc.dlo_field("first_name", "clients") == "FirstName__c"
          and fsc.dlo_field("segment", "clients") == "acme_segment_c__c" and fsc.dlo_field("aum", "fact") == "aum_c__c")
    csv = crm.csv_frame(fsc, "clients", fsc_frames["clients"], "012PERSON")
    check("CSV Person Account: niente Name, etichetta della demo e record type",
          "Name" not in csv.columns and (csv[crm.DEMO_TAG_FIELD] == fsc.workspace).all()
          and (csv["RecordTypeId"] == "012PERSON").all() and "acme_client_id__c" in csv.columns)
    csv = crm.csv_frame(fsc, "accounts", fsc_frames["accounts"])
    check("Lookup verso Account con nome proprio (client_account_ref__r.acme_client_id__c)",
          "client_account_ref__r.acme_client_id__c" in csv.columns)
    sdo = semantic._sdo_payload(fsc.tables["clients"], "Account_Home__dll", fsc)
    check("Semantic model: etichetta della demo come dimensione nascosta, filtro dopo la creazione",
          "filters" not in sdo
          and any(d.get("apiName") == "TNB_Demo" and not d["isVisible"] for d in sdo["semanticDimensions"])
          and semantic.demo_filter(fsc, "Clients1", "TNB_Demo")["filters"][0]
          == {"fieldName": "Clients1.TNB_Demo", "operator": "Equals", "value": fsc.workspace})
    check("Stream sull'oggetto standard: nome dello stream dell'org ed etichetta inclusa",
          any(f["name"] == crm.DEMO_TAG_FIELD for f in crm._stream_payload(fsc, "clients", "c", "Account_Home")["sourceFields"]))
    with tempfile.TemporaryDirectory() as tmp:
        src = crm.write_metadata(fsc, fsc_frames, tmp) / "force-app/main/default"
        check("Oggetto standard non ridefinito, solo campi", not (src / "objects/Account/Account.object-meta.xml").exists()
              and (src / "objects/Account/fields/acme_segment__c.field-meta.xml").exists()
              and not (src / "objects/Account/fields/PersonEmail.field-meta.xml").exists())
        page = (src / f"flexipages/{crm_app.page_name(fsc, 'clients')}.flexipage-meta.xml").read_text(encoding="utf-8")
        card = crm_app.card_name(fsc)
        check("Pagina cliente con barra sinistra fissa e scheda laterale",
              "recordHomePinnedLeftSidebarTemplateDesktop" in page and f"<componentName>{card}</componentName>" in page)
        check("LWC della scheda con configurazione Account.<campo>",
              "Account.PersonEmail" in (src / f"lwc/{card}/config.js").read_text(encoding="utf-8"))
        check("Scheda: foto della cliente della storia, con ritorno alle iniziali",
              "Female2.png" in (src / f"lwc/{card}/config.js").read_text(encoding="utf-8")
              and "onerror={handlePhotoError}" in (src / f"lwc/{card}/{card}.html").read_text(encoding="utf-8"))
        app = (src / f"applications/{crm_app.app_name(fsc)}.app-meta.xml").read_text(encoding="utf-8")
        check("App: scheda standard-Account e pagina solo dentro l'app",
              "<tabs>standard-Account</tabs>" in app and "<pageOrSobjectType>Account</pageOrSobjectType>" in app)

    # Modelli di viz e dashboard a sezioni, risolti con nomi finti del semantic model
    sdo_names = {t["label"]: t["label"].replace(" ", "_") for t in spec.tables.values()}
    field_api = {t["label"].replace(" ", "_"): {**{spec.dlo_field(f): f.title() for f in t["fields"]},
                                                 semantic.RECORD_ID_DLO_FIELD: "CRM_Id"}
                 for t in spec.tables.values()}
    res = semantic.Resolver(spec, sdo_names, field_api)
    rendered = {v["key"]: viz.template_viz_payload(spec, v, res, spec.workspace, "https://x.lightning.force.com")
                for v in spec.visualizations if v["chart"] == "template"}
    check("Modelli di viz senza segnaposto residui", all("{{" not in json.dumps(p) for p in rendered.values()))
    table = json.dumps(rendered["client_table"]["interactions"])
    check("Link della tabella al record CRM, dentro l'app della demo",
          "https://x.lightning.force.com/lightning/app/c__TNB_acme_wealth_advisor/r/acme_Dim_Client__c/" in table
          and "CRM_Id" in table)
    viz_results = {k: {"id": f"id_{k}", "name": p["name"], "fields": p["fields"]} for k, p in rendered.items()}
    viz_results["aum_trend"] = {"id": "id_aum_trend", "name": "aum_trend"}
    metric_ids = {m["label"]: f"mid_{k}" for k, m in spec.metrics.items()}
    dash = dashboard.sections_dashboard_payload(spec, spec.workspace, "model_id", res, metric_ids, viz_results,
                                                goal_metrics=["churn_rate"], logo_ok=True, flow_ok=True)
    w = dash["widgets"]
    button = w.get("button_follow_up", {}).get("actions", [{}])[0].get("parameters", {})
    check("Pulsante lancia il Flow della demo con l'Id del record",
          button.get("flowName") == spec.flow_name and "CRM_Id" in button["attributes"]["recordId"]["inputData"]["widgetField"])
    check("La tabella non filtra metriche e grafici",
          w["metric_churn_rate"]["parameters"]["receiveFilterSource"]["publishers"] == [{"widgetId": "visualization_table"}])
    check("Goal visibili solo sui tile che li hanno",
          w["metric_churn_rate"]["parameters"]["metricOption"]["layout"]["componentVisibility"]["goals"]
          and not w["metric_total_aum"]["parameters"]["metricOption"]["layout"]["componentVisibility"]["goals"])
    check("Filtro data sul periodo di calendario dei goal",
          w["filter_date"]["initialValues"]["details"]["operator"] == "CurrentYearToDate")
    g = semantic.goal_payload(spec.goals[1], "sub_metric_churn_rate", 2026)["goals"][0]
    check("Goal annuale con soglia (payload {goals: [...]})", g["dateRange"] == {"startDate": "2026-01-01", "endDate": "2026-12-31"}
          and [c["primary"] for c in g["statusConditions"]] == [True, False])

    print(f"\n  {'✅ Regole CRM OK' if all(checks) else '❌ Regole CRM violate'}")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
