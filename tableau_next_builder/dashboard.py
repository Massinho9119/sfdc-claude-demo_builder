"""Payload della dashboard Tableau Next (griglia 72 colonne, stile SLDS 2.0).

Layout standard ("grid"): titolo, filtro data, riga di metric tile, griglia 2×N di viz.
Layout "sections": vedi sections_dashboard_payload in fondo al file.
Regole codificate: `widgets` è un dict (non lista), i metric tile includono
sdmApiName/sdmId, workspaceIdOrApiName usa il NOME del workspace (non l'ID).
"""
import json
import uuid

SLDS_SURFACE = "#FFFFFF"
SLDS_PAGE_BG = "#F4F6F9"
SLDS_BORDER = "#DDDBDA"
SLDS_RADIUS = 4

CARD_STYLE = {"backgroundColor": SLDS_SURFACE, "borderColor": SLDS_BORDER,
              "borderEdges": ["all"], "borderRadius": SLDS_RADIUS, "borderWidth": 1}
FILTER_STYLE = dict(CARD_STYLE)

CONTENT_COL = 2       # colonna 1 e 72 restano margini vuoti
CONTENT_WIDTH = 68
VIZ_HEIGHT = 12
TILE_HEIGHT = 10


def dash_metric(name, metric_api_name, metric_id, sdm_name, sdm_id, show_chart=True):
    return {"actions": [], "name": name, "type": "metric",
            "parameters": {"metricOption": {"layout": {"componentVisibility": {
                "comparison": True, "insights": False, "details": True,
                "title": True, "value": True, "chart": show_chart}},
                "sdmApiName": sdm_name, "sdmId": sdm_id},
                "receiveFilterSource": {"filterMode": "all", "widgetIds": []},
                "widgetStyle": CARD_STYLE},
            "source": {"id": metric_id, "name": metric_api_name}}


def dash_viz(name, viz_api_name, viz_id):
    return {"actions": [], "name": name, "type": "visualization",
            "parameters": {"receiveFilterSource": {"filterMode": "all", "widgetIds": []},
                           "widgetStyle": CARD_STYLE},
            "source": {"id": viz_id, "name": viz_api_name}}


def dash_date_filter(name, label, calc_date_dim_api, sdm_name, sdm_id, default_days=90):
    return {"actions": [], "name": name, "type": "filter", "label": label,
            "initialValues": {"details": {"fieldName": calc_date_dim_api, "operator": "LastNDays",
                                          "values": [float(default_days)]}},
            "parameters": {"filterOption": {"dataType": "Date", "fieldName": calc_date_dim_api,
                                            "selectionType": "multiple"},
                           "isLabelHidden": False,
                           "receiveFilterSource": {"filterMode": "all", "widgetIds": []},
                           "viewType": "list", "widgetStyle": FILTER_STYLE},
            "source": {"id": sdm_id, "name": sdm_name}}


def dash_text(name, text, bold=True, size="24px", color="#181818"):
    return {"actions": [], "name": name, "type": "text",
            "parameters": {"conditionalFormattingRules": [],
                           "content": [{"attributes": {"bold": bold, "color": color, "size": size},
                                        "insert": text, "rules": []}, {"insert": "\n", "rules": []}],
                           "receiveFilterSource": {"filterMode": "all", "widgetIds": []}}}


def dash_pos(name, col, row, colspan, rowspan):
    return {"name": name, "column": col, "row": row, "colspan": colspan, "rowspan": rowspan}


def dashboard_payload(spec, workspace_name, model_id, metric_ids, viz_results):
    """metric_ids: label → id; viz_results: key viz → risposta API (con id e apiName/name)."""
    d = spec.dashboard
    model = spec.model_api_name
    widgets, cells = {}, []

    widgets["text_title"] = dash_text("text_title", d["title"], bold=True, size="28px")
    cells.append(dash_pos("text_title", CONTENT_COL, 1, CONTENT_WIDTH, 2))

    widgets["filter_date"] = dash_date_filter("filter_date", d["date_filter"]["label"],
                                              spec.time_dimension["api_name"], model, model_id,
                                              default_days=d["date_filter"]["default_days"])
    cells.append(dash_pos("filter_date", CONTENT_COL, 3, 20, 2))

    widgets["text_metrics"] = dash_text("text_metrics", "Key Metrics", bold=True, size="16px", color="#5c5c5c")
    cells.append(dash_pos("text_metrics", CONTENT_COL, 6, CONTENT_WIDTH, 1))

    tiles = d["tiles"]
    tile_width = CONTENT_WIDTH // max(len(tiles), 1)
    for i, key in enumerate(tiles):
        m = spec.metrics[key]
        mid = metric_ids.get(m["label"])
        if not mid:
            continue
        wname = f"metric_{key}"
        widgets[wname] = dash_metric(wname, m["api_name"], mid, model, model_id)
        cells.append(dash_pos(wname, CONTENT_COL + i * tile_width, 7, tile_width, TILE_HEIGHT))

    viz_top = 7 + TILE_HEIGHT + 1
    widgets["text_viz"] = dash_text("text_viz", "Trends & Analysis", bold=True, size="16px", color="#5c5c5c")
    cells.append(dash_pos("text_viz", CONTENT_COL, viz_top, CONTENT_WIDTH, 1))

    half = CONTENT_WIDTH // 2
    for i, key in enumerate(d["visualizations"]):
        result = viz_results.get(key)
        if not result or not result.get("id"):
            continue
        wname = f"viz_{key}"
        widgets[wname] = dash_viz(wname, result.get("apiName") or result.get("name"), result["id"])
        col = CONTENT_COL + (i % 2) * half
        row = viz_top + 1 + (i // 2) * VIZ_HEIGHT
        cells.append(dash_pos(wname, col, row, half, VIZ_HEIGHT))

    return {
        "label": d["label"],
        "name": f"{spec.workspace}_dashboard",
        "description": f"Auto-generated dashboard for {spec.company} {spec.use_case} demo.",
        "workspaceIdOrApiName": workspace_name,
        "style": {"widgetStyle": {"backgroundColor": SLDS_PAGE_BG, "borderColor": SLDS_BORDER,
                                  "borderEdges": [], "borderRadius": 0, "borderWidth": 1}},
        "widgets": widgets,
        "layouts": [{
            "name": "default", "columnCount": 72, "rowHeight": 16, "maxWidth": 1440,
            "pages": [{"name": str(uuid.uuid4()), "label": "Overview", "widgets": cells}],
            "style": {"backgroundColor": SLDS_PAGE_BG, "cellSpacingX": 16, "cellSpacingY": 16,
                      "gutterColor": SLDS_PAGE_BG},
        }],
    }


# ── Layout "sections" (dashboard.layout: sections) ───────────────────────────
# Griglia 48 colonne, riga 20 px. Dall'alto: header (logo · titolo · welcome) → filtri →
# metriche in una riga → viz affiancate (un clic filtra il resto) → tabella operativa con
# link al CRM e pulsante che lancia il Flow "crea attività". Stile della skill
# tableau-next-dashboard; tabella nello stile delle tabelle di dettaglio (titolo + istruzioni).
COLS, LEFT, INNER, GAP = 48, 2, 44, 1
THEME = {"page": "#f3f3f3", "header": "#ffffff", "header_border": "#014486", "filter_band": "#eef4ff",
         "section": "#ffffff", "card_border": "#C9C9C9", "radius": 16, "title_size": "20px",
         "title_color": "#2e2e2e", "accent": "#001e5b", "navy": "#002775"}
PARAMS = {"parameterMode": "all", "publishers": []}


def _style(bg, border=THEME["card_border"], edges=(), radius=0):
    return {"backgroundColor": bg, "borderColor": border, "borderEdges": list(edges),
            "borderRadius": radius, "borderWidth": 1}


def _card():
    return _style("#ffffff", edges=["all"], radius=THEME["radius"])


def _text(runs, align="left"):
    """runs: [(testo, attributi)]; "\n" va a capo."""
    content = [{**({"attributes": a} if a and t != "\n" else {}), "insert": t, "rules": []} for t, a in runs]
    return {"type": "text", "parameters": {
        "conditionalFormattingRules": [],
        "content": content + [{"attributes": {"align": align}, "insert": "\n", "rules": []}],
        "receiveFilterSource": {"filterMode": "all", "publishers": [], "widgetIds": []},
        "receiveParameterSource": PARAMS, "verticalAlignment": "center"}}


def _title(text, align="left"):
    return _text([(text, {"bold": True, "size": THEME["title_size"], "color": THEME["title_color"]})], align)


def _container(bg, **kw):
    return {"type": "container", "parameters": {"widgetStyle": _style(bg, **kw)}}


def _widths(n, total=INNER):
    avail = total - GAP * (n - 1)
    w = [avail // n] * n
    w[-1] += avail - sum(w)
    out, col = [], LEFT
    for x in w:
        out.append((col, x))
        col += x + GAP
    return out


def _viz_field(result, obj, field):
    """Campo della viz creata (con il suo id) per i pulsanti che leggono la selezione."""
    for f in (result.get("fields") or {}).values():
        if f.get("objectName") == obj and f.get("fieldName") == field:
            return f
    return {}


def sections_dashboard_payload(spec, workspace_name, model_id, res, metric_ids, viz_results,
                               goal_metrics=(), logo_ok=False, flow_ok=False):
    """metric_ids: label → id; viz_results: key viz → risposta API; goal_metrics: chiavi con goal."""
    from .spec import FieldRef
    d, model = spec.dashboard, spec.model_api_name
    W, P = {}, []

    def put(name, w, row, col, rowspan, colspan):
        W[name] = {"actions": [], "name": name, **w}
        P.append({"name": name, "row": row, "column": col, "rowspan": rowspan, "colspan": colspan})

    table = d.get("table")
    table_widget = "visualization_table" if table and viz_results.get(table["visualization"], {}).get("id") else None

    def receive(self_name):
        """La tabella serve a scegliere i record: un clic sulle sue righe non filtra il resto."""
        if table_widget and table_widget != self_name:
            return {"filterMode": "exclude", "publishers": [{"widgetId": table_widget}], "widgetIds": []}
        return {"filterMode": "all", "publishers": [], "widgetIds": []}

    # Header: logo a sinistra, titolo al centro, welcome a destra
    put("container_header", _container(THEME["header"], border=THEME["header_border"], edges=["bottom"]),
        0, 0, 4, COLS)
    if logo_ok and d.get("logo_asset"):
        put("image_logo", {"type": "image", "source": {"name": d["logo_asset"]}, "parameters": {
            "alignmentX": "center", "alignmentY": "center", "altText": "", "imageScale": "fitToWidth",
            "opacity": 100, "widgetStyle": _style("#ffffff", border="#5c5c5c")}}, 0, 0, 4, 4)
    put("text_title", _title(d["title"], align="center"), 0, 12, 4, 24)
    if d.get("welcome"):
        put("text_welcome", _text([("Welcome, ", {"size": THEME["title_size"]}),
                                   (d["welcome"], {"bold": True, "size": THEME["title_size"],
                                                   "color": THEME["accent"]})], align="right"), 0, 36, 4, 10)
    row = 4

    # Filtri: data (sulla dimensione temporale delle metriche) + dimensioni
    df, td = d["date_filter"], spec.time_dimension["api_name"]
    filters = [("filter_date", {"type": "filter", "label": df["label"], "source": {"id": model_id, "name": model},
                "initialValues": {"details": {"fieldName": td, "operator": df["operator"],
                                              "values": [float(df["default_days"])] if df["operator"] == "LastNDays" else []}},
                "parameters": {"filterOption": {"dataType": "Date", "fieldName": td, "selectionType": "multiple"}}})]
    for i, f in enumerate(d["filters"], 1):
        meta = spec.field(f["field"]).get("dimension") or {}
        filters.append((f"filter_{i}", {
            "type": "filter", "label": f["label"] or meta.get("label") or f["field"].field,
            "source": {"id": model_id, "name": model},
            "parameters": {"filterOption": {"dataType": "Text", "fieldName": res.fld(f["field"]),
                                            "objectName": res.sdo(f["field"].table), "selectionType": "multiple"}}}))
    put("container_filters", _container(THEME["filter_band"], border=THEME["header_border"], radius=THEME["radius"]),
        row, 0, 3, COLS)
    fw = min(10, (INNER - GAP * (len(filters) - 1)) // len(filters))
    for i, (name, w) in enumerate(filters):
        w["parameters"].update({"isLabelHidden": False, "receiveFilterSource": receive(name),
                                "receiveParameterSource": PARAMS, "viewType": "list",
                                "widgetStyle": _style(THEME["filter_band"], border="#5c5c5c")})
        col = LEFT if len(filters) == 1 else LEFT + round(i * (INNER - fw) / (len(filters) - 1))
        put(name, w, row, col, 3, fw)
    row += 3

    # Metriche in una riga: trendline sì, insight no, goal dove esistono
    tiles = [k for k in d["tiles"] if metric_ids.get(spec.metrics[k]["label"])]
    if tiles:
        h = d["tile_height"]
        put("container_metrics", _container(THEME["section"], radius=THEME["radius"]), row, 0, 2 + h + 1, COLS)
        put("text_metrics", _title(d["tiles_title"]), row, LEFT, 2, 30)
        for (col, span), key in zip(_widths(len(tiles)), tiles):
            m, name = spec.metrics[key], f"metric_{key}"
            show = {"comparison": True, "insights": False, "details": False, "title": True, "value": True,
                    "chart": True, "goals": key in goal_metrics}
            put(name, {"type": "metric", "source": {"id": metric_ids[m["label"]], "name": m["api_name"]},
                       "parameters": {"metricOption": {"layout": {"componentVisibility": show},
                                                       "sdmApiName": model, "sdmId": model_id},
                                      "receiveFilterSource": receive(name),
                                      "widgetStyle": {**_card(), "textColor": THEME["title_color"]}}},
                row + 2, col, h, span)
        row += 2 + h + 1

    # Viz affiancate, ognuna con il suo titolo
    keys = [k for k in d["visualizations"] if viz_results.get(k, {}).get("id")]
    labels = {v["key"]: v["label"] for v in spec.visualizations}
    if keys:
        h = d["viz_height"]
        put("container_viz", _container(THEME["section"], radius=THEME["radius"]), row, 0, 2 + h + 1, COLS)
        for (col, span), key in zip(_widths(len(keys)), keys):
            r, name = viz_results[key], f"viz_{key}"
            put(f"text_viz_{key}", _title(labels[key]), row, col, 2, span)
            put(name, {"type": "visualization", "source": {"id": r["id"], "name": r.get("apiName") or r.get("name")},
                       "parameters": {"legendPosition": "Right", "receiveFilterSource": receive(name),
                                      "receiveParameterSource": PARAMS, "widgetStyle": _card()}},
                row + 2, col, h, span)
        row += 2 + h + 1

    # Tabella operativa: titolo + istruzioni in corsivo, pulsante arrotondato in alto a destra
    if table_widget:
        r, h = viz_results[table["visualization"]], table["height"]
        put("container_table", _container("#ffffff", border="#c9c9c9", radius=THEME["radius"]),
            row, 0, 3 + h + 1, COLS)
        runs = [(table["title"], {"bold": True, "color": THEME["navy"], "size": "20px"})]
        if table["hint"]:
            runs += [("\n", None), (table["hint"], {"color": THEME["navy"], "italic": True, "size": "16px"})]
        put("text_table", _text(runs), row, LEFT, 3, 32)
        b = table.get("button")
        if b and flow_ok:
            inputs = {"recordId": FieldRef(f"{b['table']}.@record_id"), "recordName": b["name_field"]}
            attributes = {}
            for var, ref in inputs.items():
                obj, field = res.sdo(ref.table), res.fld(ref)
                vf = _viz_field(r, obj, field)
                wf = {"displayCategory": vf.get("displayCategory", "Discrete"), "fieldName": field,
                      **({"id": vf["id"]} if vf.get("id") else {}), "objectName": obj,
                      "role": vf.get("role", "Dimension"), "type": "Field", "disambiguationIndex": 0}
                attributes[var] = {"inputData": {"inputType": "dynamic", "selectionType": "selection",
                                                 "widgetField": json.dumps(wf, separators=(",", ":")),
                                                 "widgetId": table_widget}, "inputDataType": "String"}
            put("button_follow_up", {
                "type": "button",
                "actions": [{"actionType": "flow", "eventType": "click",
                             "parameters": {"attributes": attributes, "flowName": spec.flow_name, "showDialog": True}}],
                "parameters": {"alignmentX": "center", "alignmentY": "center", "fontSize": 14, "text": b["text"],
                               "widgetStyle": {**_style(THEME["navy"], border="#5C5C5C", radius=32),
                                               "fontColor": "#FFFFFF", "textStyle": ["bold"]}}},
                row + 1, 36, 2, 10)
        put(table_widget, {"type": "visualization",
                           "source": {"id": r["id"], "name": r.get("apiName") or r.get("name")},
                           "parameters": {"legendPosition": "Right", "receiveFilterSource": receive(table_widget),
                                          "receiveParameterSource": PARAMS, "widgetStyle": _card()}},
            row + 3, LEFT, h, INNER)

    return {
        "name": f"{spec.workspace}_dashboard", "label": d["label"], "workspaceIdOrApiName": workspace_name,
        "style": {"widgetStyle": _style("#ffffff", border="#cccccc")},
        "layouts": [{"name": "default", "columnCount": COLS, "maxWidth": 1200, "rowHeight": 20,
                     "style": {"backgroundColor": THEME["page"], "cellSpacingX": 4, "cellSpacingY": 4,
                               "gutterColor": THEME["page"]},
                     "pages": [{"label": "Overview", "name": "page_1", "widgets": P}]}],
        "widgets": W,
    }
