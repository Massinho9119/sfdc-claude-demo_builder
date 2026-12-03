"""Payload del Semantic Data Model (Tableau Semantics).

Funzioni pure: ricevono la Spec e un Resolver, restituiscono dict pronti per l'API.
Le regole note (errori comuni) sono codificate qui, non lasciate alla memoria:
  - le misure SDO di DLO IngestAPI usano sempre dataType "Number"
  - aggregationType "None" come stringa
  - metriche referenziano SEMPRE calculatedFieldApiName
  - kind=rate → UserAgg + AggregateFunction, e la metrica usa lo stesso UserAgg
  - LOD dei metric snapped con prefisso SDO in ogni riferimento
"""
import re

SENTIMENT = {"Up": "SentimentTypeUpIsGood", "Down": "SentimentTypeUpIsBad", None: "SentimentTypeNone"}

INSIGHT_TYPES = ["TopContributors", "ComparisonToExpectedRangeAlert", "TrendChangeAlert",
                 "BottomContributors", "TopDrivers", "TopDetractors", "CurrentTrend", "OutlierDetection"]

# kind → (aggregationType calc, level calc, aggregationType metrica)
KIND_RULES = {
    "snapped": ("Sum", "Row", "Sum"),
    "flow":    ("Sum", "Row", "Sum"),
    "average": ("Average", "Row", "Average"),
    "rate":    ("UserAgg", "AggregateFunction", "UserAgg"),
}


# Id Salesforce del record nel DLO di un oggetto CRM; nei modelli di viz si scrive tabella.@record_id
RECORD_ID_DLO_FIELD = "Id__c"
RECORD_ID_REF = "@record_id"
# Etichetta della demo sugli oggetti standard (campo CRM TNB_Demo__c → DLO TNB_Demo_c__c)
DEMO_TAG_FIELD = "TNB_Demo__c"
DEMO_TAG_DLO_FIELD = "TNB_Demo_c__c"
DEMO_TAG_SDM_FIELD = "TNB_Demo"


class Resolver:
    """Traduce 'tabella.campo' negli apiName generati dal server (SDO e campi)."""

    def __init__(self, spec, sdo_api_names, field_api):
        self.spec = spec
        self.sdo_api_names = sdo_api_names   # label SDO → apiName
        self.field_api = field_api           # apiName SDO → {dlo_field: apiName campo}

    def sdo(self, table_key):
        label = self.spec.tables[table_key]["label"]
        if label not in self.sdo_api_names:
            raise KeyError(f"SDO '{label}' non trovato nel modello")
        return self.sdo_api_names[label]

    def fld(self, ref):
        sdo = self.sdo(ref.table)
        dlo_field = RECORD_ID_DLO_FIELD if ref.field == RECORD_ID_REF else self.spec.dlo_field(ref.field, ref.table)
        name = self.field_api.get(sdo, {}).get(dlo_field)
        if not name:
            raise KeyError(f"Campo SDM non trovato: {ref} (è dichiarato come dimension/measure?)")
        return name

    def expr(self, ref):
        """Riferimento in formula: [SDO].[campo]."""
        return f"[{self.sdo(ref.table)}].[{self.fld(ref)}]"

    def dim_ref(self, ref):
        return {"tableFieldReference": {"fieldApiName": self.fld(ref), "tableApiName": self.sdo(ref.table)}}

    def expand(self, expression):
        """Sostituisce {tabella.campo} con [SDO].[campo] nelle espressioni libere."""
        from .spec import FieldRef
        return re.sub(r"\{(\w+)\.(\w+)\}",
                      lambda m: self.expr(FieldRef(f"{m.group(1)}.{m.group(2)}")), expression)


# ── Modello ──────────────────────────────────────────────────────────────────
def _sdo_payload(table, dlo_name, spec):
    dims, measures = [], []
    key = table["key"]
    for fname, f in table["fields"].items():
        if "dimension" in f:
            d = f["dimension"]
            dims.append({
                "dataObjectFieldName": spec.dlo_field(fname, key), "label": d["label"], "description": d["description"],
                "dataType": f["type"], "geoRole": d["geo_role"], "sortOrder": d["sort"],
                "displayCategory": d["display"], "isVisible": d["visible"],
            })
        elif "measure" in f:
            m = f["measure"]
            measures.append({
                "dataObjectFieldName": spec.dlo_field(fname, key), "label": m["label"], "description": m["description"],
                "dataType": "Number", "decimalPlace": m["decimals"], "aggregationType": "None",
                "directionality": m["direction"], "displayCategory": "Continuous", "sortOrder": "Ascending",
                "isVisible": m["visible"], "shouldTreatNullsAsZeros": m["nulls_as_zero"],
            })
    rid = table.get("record_id")
    if rid and spec.crm_mode:
        dims.append({
            "dataObjectFieldName": RECORD_ID_DLO_FIELD, "label": rid["label"], "description": rid["description"],
            "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete",
            "isVisible": True,
        })
    payload = {
        "label": table["label"], "description": table["description"],
        "dataObjectName": dlo_name, "dataObjectType": "Dlo", "shouldIncludeAllFields": False,
        "semanticDimensions": dims, "semanticMeasurements": measures,
    }
    if table.get("crm_object") and spec.crm_mode:
        # Oggetto standard condiviso con l'org: dimensione nascosta con l'etichetta della demo.
        # Il filtro (demo_filter) si aggiunge DOPO la creazione: deve referenziare un campo già esistente.
        dims.append({
            "apiName": DEMO_TAG_SDM_FIELD, "dataObjectFieldName": DEMO_TAG_DLO_FIELD, "label": DEMO_TAG_SDM_FIELD,
            "description": "Tableau Next demo that owns the record. Technical field used to filter demo records.",
            "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete",
            "isVisible": False,
        })
    return payload


def demo_filter(spec, sdo_api_name, field_api_name):
    """Filtro della tabella su oggetto standard: il modello vede solo i record della demo.
    Regole verificate sull'org: si applica con PUT della tabella DOPO la creazione del modello
    (in creazione → "Invalid calculated Field"), e fieldName è `<SDO>.<campo del modello>`."""
    return {"filters": [{"fieldName": f"{sdo_api_name}.{field_api_name}", "operator": "Equals",
                         "value": spec.workspace}],
            "filterLogic": "1"}


def model_payload(spec, dlo_names, workspace_name):
    return {
        "apiName": spec.model_api_name,
        "label": spec.model_label,
        "description": spec.model_description,
        "app": workspace_name,
        "categories": [],
        "dataspace": "default",
        "agentEnabled": True,
        "semanticDataObjects": [_sdo_payload(t, dlo_names[k], spec) for k, t in spec.tables.items()],
        "semanticRelationships": [],
        "semanticCalculatedMeasurements": [],
        "semanticCalculatedDimensions": [],
        "semanticLogicalTables": [],
        "semanticMetrics": [],
    }


def relationship_payloads(spec, res):
    return [{
        "leftSemanticDefinitionApiName": res.sdo(left.table),
        "rightSemanticDefinitionApiName": res.sdo(right.table),
        "joinType": "Auto",
        "criteria": [{
            "joinOperator": "EqualsIgnoreCase",
            "leftFieldType": "TableField",
            "leftSemanticFieldApiName": res.fld(left),
            "rightFieldType": "TableField",
            "rightSemanticFieldApiName": res.fld(right),
        }],
    } for left, right in spec.relationships]


def date_dimension_payload(spec, res):
    """Dimensione data 'spostata': l'ultimo mese dei dati coincide sempre con il mese corrente.

    Lo spostamento è in mesi interi: uno spostamento in giorni (es. +61) fa cadere due mesi nello
    stesso mese e lascia vuoto quello dopo, con trendline spezzate e valori mensili sommati due volte.
    """
    td = spec.time_dimension
    date_expr = res.expr(td["ref"])
    expression = (f"DATEADD('month', DATEDIFF('month', {{MAX({date_expr})}}, TODAY()), {date_expr})")
    return {
        "apiName": td["api_name"], "label": td["label"], "description": td["description"],
        "expression": expression, "dataType": "Date", "displayCategory": "Discrete",
        "level": "Row", "isVisible": True, "sortOrder": "None",
    }


def calc_expression(spec, metric, res):
    kind = metric["kind"]
    if kind == "snapped":
        date_expr = res.expr(spec.time_dimension["ref"])
        value = res.expr(metric["field"]) if metric["field"] else str(metric["value"])
        return f"if {date_expr} = {{EXCLUDE :max({date_expr})}} then {value} end"
    if metric["expression"]:
        return res.expand(metric["expression"])
    return res.expr(metric["field"])


def calc_measurement_payload(spec, metric, res):
    agg, level, _ = KIND_RULES[metric["kind"]]
    return {
        "apiName": metric["calc_api_name"],
        "label": metric["label"],
        "description": metric["calc_description"],
        "expression": calc_expression(spec, metric, res),
        "aggregationType": agg,
        "dataType": metric["data_type"],
        "decimalPlace": metric["decimals"],
        "directionality": metric["direction"],
        "displayCategory": "Continuous",
        "level": level,
        "isVisible": True,
        "shouldTreatNullsAsZeros": False,
        "sortOrder": "Ascending",
        "sentiment": SENTIMENT[metric["direction"]],
    }


def metric_payload(spec, metric, res):
    _, _, metric_agg = KIND_RULES[metric["kind"]]
    return {
        "apiName": metric["api_name"],
        "label": metric["label"],
        "description": metric["description"],
        "measurementReference": {"calculatedFieldApiName": metric["calc_api_name"]},
        "timeDimensionReference": {"calculatedFieldApiName": spec.time_dimension["api_name"]},
        "aggregationType": metric_agg,
        "isCumulative": False,
        "timeGrains": metric["time_grains"],
        "additionalDimensions": [res.dim_ref(r) for r in metric["additional_dimensions"]],
        "insightsSettings": {
            "identifyingDimension": {"identifierDimensionReference": res.dim_ref(metric["identifying_dimension"])},
            "insightTypes": [{"enabled": True, "type": t} for t in INSIGHT_TYPES],
            "insightsDimensionsReferences": [res.dim_ref(r) for r in metric["insights_dimensions"]],
            "singularNoun": metric["noun"][0],
            "pluralNoun": metric["noun"][1],
            "sentiment": SENTIMENT[metric["direction"]],
        },
    }


def business_preferences_text(spec):
    prefs = [p if p.startswith("#") else f"# {p}" for p in spec.business_preferences]
    return "\n\n".join(prefs)


# ── Goal e soglie ────────────────────────────────────────────────────────────
# Un goal sta su una sotto-metrica (metrica + filtri). Periodo: l'anno solare della build, perché i
# goal valgono solo su periodi di calendario (il filtro data della dashboard deve coincidere).
def sub_metric_payload(metric, api_name):
    return {"apiName": api_name, "label": f"{metric['label']} (all)",
            "semanticMetricDefinitionApiName": metric["api_name"], "filters": []}


def goal_payload(goal, sub_metric, year):
    conditions = [{"statusName": goal["name"], "value": str(goal["value"]), "operator": goal["operator"],
                   "color": goal["color"], "primary": True}]
    conditions += [{"statusName": t["name"], "value": str(t["value"]), "operator": t["operator"],
                    "color": t["color"], "primary": False} for t in goal["thresholds"]]
    return {"goals": [{"apiName": f"goal_{goal['metric']}_{year}", "label": f"{goal['metric']} {year}",
                       "subMetricDefinitionApiName": sub_metric,
                       "dateRange": {"startDate": f"{year}-01-01", "endDate": f"{year}-12-31"},
                       "forecasting": False, "statusConditions": conditions}]}
