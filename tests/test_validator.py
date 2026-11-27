#!/usr/bin/env python3
"""Il validatore deve intercettare gli errori noti PRIMA di chiamare le API.

Ogni caso parte dalla spec Acme (valida) e introduce un singolo errore.
Uso:  python3 tests/test_validator.py
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import copy
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tableau_next_builder.datagen import generate_data  # noqa: E402
from tableau_next_builder.spec import Spec  # noqa: E402
from tableau_next_builder.validate import validate_data, validate_spec  # noqa: E402

PACK = ROOT / "tests" / "fixtures" / "wealth_advisor_pack"
BASE = yaml.safe_load((PACK / "demo.yaml").read_text(encoding="utf-8"))


def run(mutate, with_data=False):
    raw = copy.deepcopy(BASE)
    mutate(raw)
    spec = Spec(raw, PACK)
    rep = validate_spec(spec)
    if with_data:
        frames, ctx = generate_data(spec)
        validate_data(spec, frames, ctx, rep)
    return rep.errors


def viz(raw, key):
    return next(v for v in raw["visualizations"] if v["key"] == key)


CASES = [
    ("Spec di riferimento valida", lambda r: None, None),
    ("Modello di viz inesistente",
     lambda r: viz(r, "aum_region").update(template="visualizations/manca.json"), "modello non trovato"),
    ("Link al CRM senza record_id sulla tabella",
     lambda r: r["tables"]["clients"].pop("record_id"), "richiede 'record_id'"),
    ("Metrica rate usata in una viz (rompe viz e Concierge)",
     lambda r: viz(r, "aum_trend").update(metric="churn_rate", measure=None), "rate (UserAgg)"),
    ("Flag 0/1 con decimals 0 (AVG mostrato come 0)",
     lambda r: r["tables"]["fact"]["fields"]["churn_flag"]["measure"].update(decimals=0), "flag 0/1"),
    ("Dimensione insights non presente in additionalDimensions",
     lambda r: r["metrics"]["total_aum"].update(insights_dimensions=["fact.segment", "clients.tier",
                                                                     "advisors.advisor_name"]),
     "non in additional_dimensions"),
    ("Descrizione mancante",
     lambda r: r["tables"]["fact"]["fields"]["aum"]["measure"].update(description=""), "descrizione mancante"),
    ("Label tecnica con underscore",
     lambda r: r["tables"]["fact"]["fields"]["aum"]["measure"].update(label="aum_balance"), "leggibile"),
    ("Riferimento a campo inesistente",
     lambda r: r["metrics"]["net_new_assets"].update(field="fact.nna"), "Campo sconosciuto"),
    ("Campo non esposto nel semantic model",
     lambda r: r["metrics"]["net_new_assets"].update(field="fact.month_key"), "non è esposto"),
    ("Rate senza aggregazione",
     lambda r: r["metrics"]["wallet_share"].update(expression="{fact.wallet_share}"), "SUM/AVG"),
    ("Flow con aggregazione nell'espressione",
     lambda r: r["metrics"]["net_new_assets"].update(field=None, expression="SUM({fact.net_new_assets})"),
     "livello di riga"),
    ("Tile della dashboard su metrica inesistente",
     lambda r: r["dashboard"].update(tiles=["total_aum", "nps"]), "metrica sconosciuta"),
    ("Slug troppo lungo per Data Cloud",
     lambda r: r["demo"].update(slug="banca_popolare_lombarda"), "supera"),
    ("Descrizione troncata da una virgola YAML",
     lambda r: r["tables"]["fact"]["fields"]["month_name"]["dimension"].update(description="Name (e.g."),
     "troncata"),
]


def main():
    failed = 0
    print()
    for label, mutate, expected in CASES:
        errors = run(mutate, with_data=expected and "flag" in expected)
        if expected is None:
            ok = not errors
        else:
            ok = any(expected in e for e in errors)
        failed += not ok
        print(f"  {'✅' if ok else '❌'} {label}" + ("" if ok else f"\n      errori: {errors}"))
    print(f"\n  {'✅ Validatore OK' if not failed else f'❌ {failed} casi falliti'}\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
