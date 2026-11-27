"""Versioni delle API Salesforce usate dal builder — UNICO punto da aggiornare.

Valori confermati funzionanti ad aprile 2026 negli script di riferimento.
"""
DATA_CLOUD = "v62.0"   # /ssot/connections, /ssot/data-streams
SEMANTIC   = "v65.0"   # /ssot/semantic/*, /tableau/workspaces
VIZ        = "v66.0"   # /tableau/visualizations, /tableau/dashboards
# Formato più recente (modelli di viz esportati dall'org, layout dashboard "sections", goal):
# confermato a ottobre 2026 con ?minorVersion=10
VIZ_NEXT   = "v67.0"
VIZ_NEXT_MINOR = "10"
