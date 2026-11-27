"""Generazione della guida demo (markdown) a partire dalla Spec."""
from datetime import date

KIND_LABEL = {"snapped": "Snapped", "flow": "Flow", "average": "Average", "rate": "Rate"}
CHART_LABEL = {"trend": "Line", "bar": "Bar", "template": "Custom"}


def build_guide(spec, workspace_name, workspace_url=None, pack_path=None):
    metrics_rows = "\n".join(
        f"| {m['label']} | {KIND_LABEL[m['kind']]} | {m['concierge_note']} |" for m in spec.metrics.values())
    viz_sections = []
    for i, v in enumerate(spec.visualizations, 1):
        points = "\n".join(f"  - {p}" for p in v["talking_points"])
        viz_sections.append(f"**{i}. {v['label']}** ({CHART_LABEL[v['chart']]})\n{points}")
    goals = ""
    if spec.goals:
        sign = {"GreaterThan": "≥", "LessThan": "≤"}
        rows = "\n".join(
            f"| {spec.metrics[g['metric']]['label']} | {sign[g['operator']]} {g['value']} | "
            + (", ".join(f"{t['name']} {sign[t['operator']]} {t['value']}" for t in g["thresholds"]) or "—")
            + " |" for g in spec.goals)
        goals = (f"\n---\n\n## Goal e soglie (creati dallo script, anno {date.today().year})\n\n"
                 f"| Metrica | Goal | Soglie |\n|---|---|---|\n{rows}\n")
    questions = "\n".join(f'{i}. "{q}"' for i, q in enumerate(spec.concierge_questions, 1))
    onset = abs(spec.signal_onset)
    bonus = ""
    if spec.bonus_question:
        bonus = f"""
**Bonus — domanda di "semantic learning" (il momento più d'impatto):**
> Chiedi "{spec.bonus_question}"
> Concierge chiede come definire il concetto → lo definisci in linguaggio naturale
> e Concierge crea un campo calcolato al volo.
"""
    open_line = f"Apri il workspace **{workspace_name}** in Tableau Next."
    if workspace_url:
        open_line += f"\n{workspace_url}"
    pack = pack_path or "<pacchetto>"
    rebuild = f"`python build_demo.py {pack} --org <alias>`"

    return f"""# {spec.company} — {spec.use_case} · Guida demo

**Persona:** {spec.persona}
**Storia:** {spec.story}
**Segnale:** inizia {onset} mesi fa e raggiunge l'effetto pieno oggi
**Creata il:** {date.today().strftime('%d/%m/%Y')}

---

## Prima della demo

1. **Concierge pronto nell'org** (una volta sola per org, senza questi passi non risponde):
   - Tableau Next → Administration → Admin Home → toggle **Turn On AI Features** attivo
     (se è spento, ogni domanda risponde "unexpected error");
   - un agente attivo creato dal template **Analytics and Visualization V2** in Agentforce Builder,
     con un permission set che dà accesso all'agente, assegnato all'utente della demo;
   - Tableau Next → Agent Settings: semantic model **{spec.model_label}**.
2. **Nel pannello Agentforce della dashboard** scegli l'agente Concierge dal menu a tendina, ogni volta.
3. **Business Preferences**: già applicate dallo script.
4. **(Opzionale) Q&A Calibration**: aggiungi le domande qui sotto come Verified Questions.

---

## Metriche della demo

| Metrica | Tipo | Nota per Concierge |
|---|---|---|
{metrics_rows}
{goals}
---

## Percorso consigliato

{open_line}

{chr(10).join(chr(10).join([s, '']) for s in viz_sections).strip()}

**Passa a Concierge:**
> "Ora vediamo cosa succede quando il {spec.persona} fa semplicemente una domanda..."

---

## Domande da fare a Concierge dal vivo

{questions}
{bonus}
---

## Ricostruire o rimuovere la demo

- Ricostruire: {rebuild}
- Rimuovere: `python build_demo.py {pack} --org <alias> --teardown` (workspace: {workspace_name})
"""
