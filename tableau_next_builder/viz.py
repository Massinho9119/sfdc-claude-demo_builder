"""Payload delle visualizzazioni Tableau Next (API VIZ).

Regola chiave codificata: le metriche 'rate' (UserAgg) NON si usano nelle viz —
rompono sia il grafico sia Concierge. Le viz usano il campo grezzo con AVG/SUM.
Il validatore blocca la spec prima che si arrivi qui.
"""
import json
import re
from pathlib import Path

from . import crm_app

VIZ_FONTS = {"actionableHeaders": {"color": "#0250D9", "size": 13},
             "axisTickLabels": {"color": "#2E2E2E", "size": 13},
             "fieldLabels": {"color": "#2E2E2E", "size": 13},
             "headers": {"color": "#2E2E2E", "size": 13},
             "legendLabels": {"color": "#2E2E2E", "size": 13},
             "markLabels": {"color": "#2E2E2E", "size": 13},
             "marks": {"color": "#2E2E2E", "size": 13}}
VIZ_LINES = {"axisLine": {"color": "#C9C9C9"}, "fieldLabelDividerLine": {"color": "#C9C9C9"},
             "separatorLine": {"color": "#C9C9C9"}, "zeroLine": {"color": "#C9C9C9"}}
VIZ_SHADING = {"backgroundColor": "#FFFFFF", "banding": {"rows": {"color": "#E5E5E5"}}}


def calc_measure(field_name, label=None, function="Sum"):
    f = {"type": "Field", "fieldName": field_name, "function": function,
         "role": "Measure", "displayCategory": "Continuous"}
    if label:
        f["label"] = label
    return f


def calc_dim(field_name, label=None, is_date=False):
    f = {"type": "Field", "fieldName": field_name, "role": "Dimension",
         "displayCategory": "Continuous" if is_date else "Discrete"}
    if label:
        f["label"] = label
    return f


def raw_dim(field_name, object_name, label=None):
    f = {"type": "Field", "fieldName": field_name, "objectName": object_name,
         "role": "Dimension", "displayCategory": "Discrete"}
    if label:
        f["label"] = label
    return f


def raw_measure(field_name, object_name, func="Sum", label=None):
    f = {"type": "Field", "fieldName": field_name, "objectName": object_name,
         "function": func, "role": "Measure", "displayCategory": "Continuous"}
    if label:
        f["label"] = label
    return f


def _number_format(decimals, fmt_type):
    return {"numberFormatInfo": {"decimalPlaces": decimals, "displayUnits": "Auto",
                                 "includeThousandSeparator": True, "negativeValuesFormat": "Auto",
                                 "prefix": "", "suffix": "", "type": fmt_type}}


def axis_number(field_key, title="", decimals=2):
    return {field_key: {"isVisible": True, "isZeroLineVisible": True,
                        "range": {"includeZero": True, "type": "Auto"},
                        "scale": {"format": _number_format(decimals, "NumberShort")},
                        "ticks": {"majorTicks": {"type": "Auto"}, "minorTicks": {"type": "Auto"}},
                        "titleText": title}}


def axis_date(field_key):
    return {field_key: {"isVisible": True, "isZeroLineVisible": False,
                        "range": {"includeZero": False, "type": "Auto"},
                        "scale": {"format": {"dateTemplate": ""}},
                        "ticks": {"majorTicks": {"type": "Auto"}, "minorTicks": {"type": "Auto"}}}}


def pane_format(field_key, decimals=2, fmt_type="Number"):
    return {field_key: {"defaults": {"format": _number_format(decimals, fmt_type)}}}


def build_viz_style(axis_dict, pane_dict, reverse_range=False, dim_row_keys=None):
    fields_headers = {k: {"hiddenValues": [], "isVisible": True, "showMissingValues": False}
                      for k in (dim_row_keys or [])}
    return {
        "allHeaders": {"columns": {"mergeRepeatedCells": True, "showIndex": False},
                       "fields": fields_headers,
                       "rows": {"mergeRepeatedCells": True, "showIndex": False}},
        "axis": axis_dict,
        "fieldLabels": {"columns": {"showDividerLine": False, "showLabels": True},
                        "rows": {"showDividerLine": False, "showLabels": True}},
        "fit": "Standard",
        "fonts": VIZ_FONTS,
        "lines": VIZ_LINES,
        "marks": {"ALL": {"color": {"color": ""}, "isAutomaticSize": False,
                          "isStackingAxisCentered": False,
                          "label": {"canOverlapLabels": False, "marksToLabel": {"type": "All"},
                                    "showMarkLabels": False},
                          "range": {"reverse": reverse_range},
                          "size": {"isAutomatic": False, "type": "Pixel", "value": 4}}},
        "panes": pane_dict,
        "referenceLines": {},
        "shading": VIZ_SHADING,
        "showDataPlaceholder": False,
        "title": {"isVisible": True},
    }


def visualization_payload(label, name, sdm_name, workspace_name, fields_dict, rows, columns,
                          mark_type="Bar", mark_auto=False, color_encoding=None, stacked=False, style=None):
    encodings = [{"fieldKey": color_encoding, "type": "Color"}] if color_encoding else []
    return {
        "label": label, "name": name, "description": f"Auto-generated: {label}",
        "dataSource": {"name": sdm_name, "type": "SemanticModel"},
        "workspace": {"name": workspace_name},
        "fields": fields_dict,
        "interactions": [],
        "view": {"label": f"{label} View", "name": f"{name}_view",
                 "viewSpecification": {"filters": [], "sortOrders": {"columns": [], "fields": {}, "rows": []}}},
        "visualSpecification": {
            "columns": columns, "forecasts": {},
            "legends": ({color_encoding: {"isVisible": True, "position": "Right", "title": {"isVisible": True}}}
                        if color_encoding else {}),
            "marks": {"ALL": {"encodings": encodings, "isAutomatic": mark_auto,
                              "stack": {"isAutomatic": stacked, "isStacked": stacked}, "type": mark_type}},
            "measureValues": [], "mode": "Visualization",
            "referenceLines": {}, "rows": rows, "style": style or {},
        },
    }


def _measure_field(spec, v, res):
    if v["metric"]:
        m = spec.metrics[v["metric"]]
        return calc_measure(m["calc_api_name"], v["measure_label"] or m["label"])
    ms = v["measure"]
    ref = ms["field"]
    return raw_measure(res.fld(ref), res.sdo(ref.table), func=ms["agg"], label=ms.get("label"))


def spec_visualization_payload(spec, v, res, workspace_name):
    """Traduce una voce 'visualizations' di demo.yaml nel payload API."""
    name = f"{spec.model_api_name}_{v['key']}"
    measure = _measure_field(spec, v, res)
    if v["chart"] == "trend":
        td = spec.time_dimension
        fields = {"F1": measure, "F2": calc_dim(td["api_name"], "Month", is_date=True)}
        style = build_viz_style(
            axis_dict={**axis_number("F1", v["axis_title"], v["decimals"]), **axis_date("F2")},
            pane_dict=pane_format("F1", decimals=v["decimals"], fmt_type=v["number_format"]),
            reverse_range=False)
        return visualization_payload(v["label"], name, spec.model_api_name, workspace_name,
                                     fields, rows=["F1"], columns=["F2"], mark_type="Line", style=style)
    # bar: categoria sulle righe, misura sulle colonne
    by = v["by"]
    fields = {"F1": measure, "F2": raw_dim(res.fld(by["field"]), res.sdo(by["field"].table), by.get("label"))}
    style = build_viz_style(
        axis_dict=axis_number("F1", v["axis_title"], v["decimals"]),
        pane_dict=pane_format("F1", decimals=v["decimals"], fmt_type=v["number_format"]),
        reverse_range=True, dim_row_keys=["F2"])
    return visualization_payload(v["label"], name, spec.model_api_name, workspace_name,
                                 fields, rows=["F2"], columns=["F1"], mark_type="Bar", style=style)


# ── Modelli di viz esportati dall'org ────────────────────────────────────────
# Per i grafici rifiniti a mano nell'interfaccia (colori, etichette, ciambelle, tabelle con link):
# il pacchetto contiene il JSON della viz con segnaposto al posto dei nomi dell'org.
#   {{name}} {{label}} {{model}} {{workspace}}   nomi della viz e della demo
#   {{sdo:<tabella>}}                             apiName dell'oggetto nel semantic model
#   {{fld:<tabella>.<campo>}}                     apiName del campo (<campo> = @record_id per l'Id CRM)
#   {{record_url:<tabella>}}                      https://…lightning.force.com/lightning/app/c__<app>/r/<oggetto>/
#                                                 (senza app CRM: …/lightning/r/<oggetto>/)
# Le stringhe che contengono JSON (es. le interactions) vengono aperte e risolte anch'esse.
_PLACEHOLDER = re.compile(r"\{\{([a-z_]+)(?::([^}]+))?\}\}")


def template_viz_payload(spec, v, res, workspace_name, lightning_url):
    from .spec import FieldRef
    names = {"name": f"{spec.model_api_name}_{v['key']}", "label": v["label"],
             "model": spec.model_api_name, "workspace": workspace_name}

    def value(kind, arg):
        if kind in names:
            return names[kind]
        if kind == "sdo":
            return res.sdo(arg)
        if kind == "fld":
            return res.fld(FieldRef(arg))
        if kind == "record_url":
            return f"{lightning_url}{crm_app.record_path(spec, arg)}"
        raise KeyError(f"Segnaposto sconosciuto {{{{{kind}}}}} nel modello {v['template'].name}")

    def render(x):
        if isinstance(x, dict):
            return {k: render(val) for k, val in x.items()}
        if isinstance(x, list):
            return [render(val) for val in x]
        if isinstance(x, str):
            if x[:1] in "{[" and not x.startswith("{{"):
                try:
                    return json.dumps(render(json.loads(x)), separators=(",", ":"))
                except ValueError:
                    pass
            return _PLACEHOLDER.sub(lambda m: value(m.group(1), m.group(2)), x)
        return x

    return render(json.loads(v["template"].read_text(encoding="utf-8")))


def template_placeholders(path):
    """Segnaposto usati da un modello (per il validatore)."""
    return {(m.group(1), m.group(2)) for m in _PLACEHOLDER.finditer(Path(path).read_text(encoding="utf-8"))}
