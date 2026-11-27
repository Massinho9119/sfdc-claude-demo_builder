"""Ritocchi al payload generato da build.js che lo spec non sa esprimere.
Uso: python patch_payload.py payload.json"""
import json, sys

p = sys.argv[1]
d = json.load(open(p, encoding="utf-8"))
W = d["widgets"]
pos = {w["name"]: w for w in d["layouts"][0]["pages"][0]["widgets"]}
NAVY = "#002775"


def align(w, a):
    for r in w["parameters"]["content"]:
        if r["insert"] == "\n":
            r.setdefault("attributes", {})["align"] = a


# Header: logo a sinistra (default), titolo al centro, welcome a destra (default)
pos["text_title"].update(column=12, colspan=24)
pos["text_subtitle"].update(column=36, colspan=10)
align(W["text_title"], "center")

# Filtro data sul campo calcolato usato dalle metriche (build.js accetta solo Object.Field)
f = W["filter_1"]
f["parameters"]["filterOption"]["fieldName"] = "Activity_Date_clc"
f["parameters"]["filterOption"].pop("objectName", None)
f["initialValues"]["details"]["fieldName"] = "Activity_Date_clc"

# Blocco tabella nello stile Unipol: titolo + sottotitolo corsivo in un solo testo, pulsante arrotondato
title, hint = W["text_s3"], W.pop("text_s3_hint")
hint_text = "".join(r["insert"] for r in hint["parameters"]["content"]).strip()
title_text = "".join(r["insert"] for r in title["parameters"]["content"]).strip()
title["parameters"]["content"] = [
    {"attributes": {"bold": True, "color": NAVY, "size": "20px"}, "insert": title_text, "rules": []},
    {"insert": "\n", "rules": []},
    {"attributes": {"color": NAVY, "italic": True, "size": "16px"}, "insert": hint_text, "rules": []},
    {"insert": "\n", "rules": []}]
pages = d["layouts"][0]["pages"][0]
pages["widgets"] = [w for w in pages["widgets"] if w["name"] != "text_s3_hint"]
top = pos["text_s3"]["row"]
pos["text_s3"].update(rowspan=3, colspan=34)
pos["button_1"].update(row=top + 1, column=38, rowspan=2, colspan=8)
table = next(n for n, w in W.items() if w.get("source", {}).get("name") == "acme_wealth_advisor_client_table")
pos[table].update(row=top + 3, rowspan=pos[table]["rowspan"] - 1)
W["container_section_3"]["parameters"]["widgetStyle"].update(
    {"backgroundColor": "#ffffff", "borderColor": "#c9c9c9", "borderRadius": 16})
b = W["button_1"]["parameters"]["widgetStyle"]
b.update({"backgroundColor": NAVY, "fontColor": "#FFFFFF", "borderRadius": 32, "borderEdges": []})

json.dump(d, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("patched")
