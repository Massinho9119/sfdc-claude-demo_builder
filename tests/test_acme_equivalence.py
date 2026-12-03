#!/usr/bin/env python3
"""Test di non regressione: la nuova libreria deve produrre gli STESSI payload
dello script originale acme_financial_wealth_advisor_next_demo.py.

Entrambi girano contro il simulatore FakeSalesforce (nessuna org necessaria);
si confrontano tutte le chiamate API: schema, CSV caricati, modello, campi
calcolati, metriche, viz, dashboard.

Uso:  python3 tests/test_acme_equivalence.py
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import contextlib
import io
import json
import os
import re
import runpy
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tableau_next_builder.builder import Builder  # noqa: E402
from tableau_next_builder.fake_api import FakeSalesforce  # noqa: E402
from tableau_next_builder.spec import Spec  # noqa: E402
import yaml  # noqa: E402

ORIGINAL = ROOT / "tests" / "fixtures" / "acme_original_script.py"   # script Acme originale, pre-libreria
PACK = ROOT / "tests" / "fixtures" / "wealth_advisor_pack"
# demo.yaml di Acme com'era quando equivaleva allo script originale (layout "grid", niente goal né
# modelli di viz): il pacchetto vero è andato avanti, il confronto resta sul nucleo della libreria.
LEGACY_YAML = ROOT / "tests" / "fixtures" / "acme_wealth_advisor_legacy.yaml"
CONFIG = {"sf_login_url": "https://login.salesforce.com", "client_id": "x", "client_secret": "x",
          "refresh_token": "x", "connector_sf_id": "0CONN", "connector_uuid_name": "tableau_next_demo_uuid",
          "ingestion_connector_name": "tableau_next_demo"}


def run_original():
    fake = FakeSalesforce()
    tmp = Path(tempfile.mkdtemp())
    (tmp / "Demo Scripts").mkdir()
    shutil.copy(ORIGINAL, tmp / "Demo Scripts" / ORIGINAL.name)
    (tmp / "next_config.json").write_text(json.dumps(CONFIG), encoding="utf-8")
    saved_requests, saved_sleep, cwd = sys.modules.get("requests"), time.sleep, os.getcwd()
    sys.modules["requests"] = fake
    time.sleep = lambda s: None
    os.chdir(tmp)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(tmp / "Demo Scripts" / ORIGINAL.name), run_name="__main__")
    finally:
        sys.modules["requests"] = saved_requests
        time.sleep = saved_sleep
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return fake


def run_new():
    fake = FakeSalesforce()
    tmp = Path(tempfile.mkdtemp())
    try:
        spec = Spec(yaml.safe_load(LEGACY_YAML.read_text(encoding="utf-8")), PACK)
        with contextlib.redirect_stdout(io.StringIO()):
            Builder(spec, CONFIG, tmp, http=fake, sleep=lambda s: None, output_dir=tmp).run()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return fake


# ── Normalizzazione delle differenze puramente formali ──────────────────────
def norm_model(m):
    m = json.loads(json.dumps(m))
    for sdo in m["semanticDataObjects"]:
        for k in ("semanticDimensions", "semanticMeasurements"):
            sdo[k] = sorted(sdo[k], key=lambda f: f["dataObjectFieldName"])
    return m


def norm_dashboard(d):
    """I nomi dei widget e l'UUID della pagina sono arbitrari: si confronta la struttura."""
    d = json.loads(json.dumps(d))
    rename = {}
    for name, w in d["widgets"].items():
        src = w.get("source", {}).get("name") or w.get("parameters", {}).get("content", [{}])[0].get("insert")
        rename[name] = f"{w['type']}:{src}"
    d["widgets"] = {rename[n]: dict(w, name=rename[n]) for n, w in d["widgets"].items()}
    for layout in d["layouts"]:
        for page in layout["pages"]:
            page["name"] = "<uuid>"
            page["widgets"] = sorted((dict(c, name=rename[c["name"]]) for c in page["widgets"]),
                                     key=lambda c: c["name"])
    return d


DAY_SHIFT = re.compile(r"DATEADD\('day', DATEDIFF\('day', \{MAX\((.+?)\)\}, DATETRUNC\('month', TODAY\(\)\)\), (.+)\)$")


def norm_date_dim(xs):
    """Differenza voluta: lo spostamento della data è in mesi, non in giorni (trendline spezzate)."""
    out = json.loads(json.dumps(xs))
    for x in out:
        x["expression"] = DAY_SHIFT.sub(r"DATEADD('month', DATEDIFF('month', {MAX(\1)}, TODAY()), \2)",
                                        x["expression"])
    return out


def first_diff(a, b, path="$"):
    if type(a) is not type(b):
        return f"{path}: tipo {type(a).__name__} ≠ {type(b).__name__}"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: presente solo in {'originale' if k in a else 'nuovo'}"
            d = first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: {len(a)} elementi ≠ {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    return None if a == b else f"{path}: {a!r} ≠ {b!r}"


def main():
    old, new = run_original(), run_new()
    M = r"/ssot/semantic/models"
    checks = [
        ("Schema Data Cloud (PUT)", "PUT", r"/ssot/connections/[^/]+/schema", None),
        ("Workspace", "POST", r"/tableau/workspaces", None),
        ("Semantic model", "POST", M, lambda xs: [norm_model(x) for x in xs]),
        ("Relazioni", "POST", M + r"/[^/]+/relationships", None),
        ("Dimensione data", "POST", M + r"/[^/]+/calculated-dimensions", None),  # vedi norm_date_dim
        ("Campi calcolati", "POST", M + r"/[^/]+/calculated-measurements", None),
        ("Metriche", "POST", M + r"/[^/]+/metrics", None),
        ("Business preferences", "PATCH", M + r"/[^/]+", None),
        ("Collegamento workspace", "POST", r"/tableau/workspaces/[^/]+/assets", None),
        ("Visualizzazioni", "POST", r"/tableau/visualizations", None),
        ("Dashboard", "POST", r"/tableau/dashboards", lambda xs: [norm_dashboard(x) for x in xs]),
    ]
    failed = 0
    print(f"\n  Confronto payload: originale vs libreria ({PACK.relative_to(ROOT)})\n")
    for label, method, path, normalize in checks:
        a, b = old.payloads(method, path), new.payloads(method, path)
        if label == "Dimensione data":
            a = norm_date_dim(a)
        if normalize:
            a, b = normalize(a), normalize(b)
        diff = first_diff(a, b)
        status = "✅" if not diff else "❌"
        failed += bool(diff)
        print(f"  {status} {label:<26} {len(a)} chiamate" + (f"\n      {diff}" if diff else ""))

    same_csv = old.uploads == new.uploads
    failed += not same_csv
    rows = sum(c.count("\n") - 1 for c in new.uploads.values())
    print(f"  {'✅' if same_csv else '❌'} {'Dati CSV caricati':<26} {len(new.uploads)} tabelle, {rows} righe identiche")

    a = [p["name"] for p in old.payloads("POST", r"/ssot/data-streams")]
    b = [p["name"] for p in new.payloads("POST", r"/ssot/data-streams")]
    print(f"\n  ℹ️  Nomi stream (differenza voluta, bug [:10] corretto):\n      originale {a}\n      nuovo     {b}")
    print("  ℹ️  Dimensione data (differenza voluta): spostamento in mesi invece che in giorni")
    print(f"\n  {'✅ TUTTO EQUIVALENTE' if not failed else f'❌ {failed} differenze'}\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
