#!/usr/bin/env python3
"""Tutti i controlli offline in un colpo solo (nessuna org, nessuna modifica).

  1. test della libreria (validatore, equivalenza con lo script originale, regole CRM)
  2. per ogni pacchetto in industries/: --validate e --dry-run

Uso:  .venv\\Scripts\\python tests\\run_all.py      (Windows)
      .venv/bin/python tests/run_all.py          (Mac/Linux)
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def run(label, args):
    start = time.time()
    p = subprocess.run([PY, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = p.returncode == 0
    print(f"  {'✅' if ok else '❌'} {label:<58} {time.time() - start:5.1f}s")
    if not ok:
        tail = (p.stdout + p.stderr).strip().splitlines()[-15:]
        print("      " + "\n      ".join(tail))
    return ok


def main():
    print("\n  Test della libreria")
    results = [
        run("Validatore intercetta gli errori noti", ["tests/test_validator.py"]),
        run("Libreria equivalente allo script originale Acme", ["tests/test_acme_equivalence.py"]),
        run("Regole del caricamento via CRM", ["tests/test_crm.py"]),
        run("Controllo dell'org e reset dei task di prova", ["tests/test_orgtools.py"]),
    ]
    packs = sorted(p.parent.relative_to(ROOT).as_posix() for p in (ROOT / "industries").glob("*/*/demo.yaml"))
    for pack in packs:
        print(f"\n  Pacchetto {pack}")
        story = (ROOT / pack / "story.md").exists()
        print(f"  {'✅' if story else '❌'} {'story.md presente':<58}")
        results.append(story)
        results.append(run("Validazione offline (--validate)", ["build_demo.py", pack, "--validate"]))
        results.append(run("Build simulata completa (--dry-run)", ["build_demo.py", pack, "--dry-run"]))
    shutil.rmtree(ROOT / "out", ignore_errors=True)  # output delle build simulate: non serve conservarlo

    failed = results.count(False)
    print(f"\n  {'✅ TUTTO OK' if not failed else f'❌ {failed} controllo/i falliti'}  ({len(results)} controlli)\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
