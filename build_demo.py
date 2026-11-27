#!/usr/bin/env python3
"""Costruisce una demo Tableau Next da un pacchetto in industries/.

Esempi:
  python3 build_demo.py --list
  python3 build_demo.py industries/fins/wealth_advisor_fsc --validate
  python3 build_demo.py industries/fins/wealth_advisor_fsc --dry-run
  python3 build_demo.py industries/fins/wealth_advisor_fsc
  python3 build_demo.py industries/fins/wealth_advisor_fsc --company "Banca Rossi"
  python3 build_demo.py industries/fins/wealth_advisor_fsc --from-phase 7
  python3 build_demo.py --check --org ClaudeOrg                                   # org pronta?
  python3 build_demo.py industries/fins/wealth_advisor_fsc --check --org ClaudeOrg # + requisiti della demo
  python3 build_demo.py industries/fins/wealth_advisor_fsc --reset --org ClaudeOrg # cancella i task di prova
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from tableau_next_builder.builder import PHASES, Builder  # noqa: E402
from tableau_next_builder import orgtools, teardown  # noqa: E402
from tableau_next_builder.client import ApiError, Client  # noqa: E402
from tableau_next_builder.config import ConfigError, load_config  # noqa: E402
from tableau_next_builder.datagen import generate_data  # noqa: E402
from tableau_next_builder.fake_api import FakeSalesforce  # noqa: E402
from tableau_next_builder.spec import SpecError, load_spec  # noqa: E402
from tableau_next_builder.validate import validate_data, validate_spec  # noqa: E402

FAKE_CONFIG = {"sf_login_url": "https://login.salesforce.com", "client_id": "dry", "client_secret": "dry",
               "refresh_token": "dry", "connector_sf_id": "0dry", "connector_uuid_name": "dry_uuid",
               "ingestion_connector_name": "tableau_next_demo"}


def list_packs():
    packs = sorted(p.parent for p in (PROJECT_ROOT / "industries").glob("*/*/demo.yaml"))
    if not packs:
        print("Nessun pacchetto in industries/")
        return
    print(f"\n  {'PACCHETTO':<42} {'AZIENDA':<28} PERSONA")
    for p in packs:
        try:
            s = load_spec(p)
            print(f"  {str(p.relative_to(PROJECT_ROOT)):<42} {s.company:<28} {s.persona}")
        except SpecError as e:
            print(f"  {str(p.relative_to(PROJECT_ROOT)):<42} ⚠️  spec non valida: {e}")


def validate_only(spec):
    print(f"\n  Validazione: {spec.company} — {spec.use_case}")
    rep = validate_spec(spec)
    frames, ctx = generate_data(spec)
    validate_data(spec, frames, ctx, rep)
    for k, df in frames.items():
        print(f"    {k:<12} {len(df):>7} righe  {len(df.columns)} colonne")
    rep.print()
    return rep.ok


def dry_run(spec):
    """Build completa contro il simulatore: nessuna org necessaria. Salva i payload."""
    fake = FakeSalesforce()
    out = PROJECT_ROOT / "out" / spec.workspace
    builder = Builder(spec, FAKE_CONFIG, PROJECT_ROOT / "out", http=fake, sleep=lambda s: None, output_dir=out,
                      dry_run=True)
    builder.run()
    out.mkdir(parents=True, exist_ok=True)
    calls = [c for c in fake.calls if c["json"] is not None]
    (out / "payloads.json").write_text(json.dumps(calls, indent=2, default=str), encoding="utf-8")
    for obj, csv in fake.uploads.items():
        (out / f"{obj}.csv").write_text(csv, encoding="utf-8")
    print(f"\n  🧪 DRY-RUN completato: payload e CSV in {out.relative_to(PROJECT_ROOT)}/ (nessuna chiamata reale)")


def run_teardown(spec, config, args):
    client = Client(config)
    client.authenticate()
    found = teardown.discover(client, spec)
    teardown.print_plan(spec, found, args.purge_crm)
    if not args.yes and input("\n  Scrivi SI per eliminare, Invio per annullare: ").strip().upper() != "SI":
        print("  Annullato: nulla è stato eliminato.")
        return 0
    teardown.run(client, spec, args.purge_crm, PROJECT_ROOT / ".build_state" / "crm" / spec.workspace / "delete")
    (PROJECT_ROOT / ".build_state" / f"{spec.workspace}.json").unlink(missing_ok=True)
    reg = PROJECT_ROOT / "next_demos.json"
    if reg.exists():
        demos = [d for d in json.loads(reg.read_text(encoding="utf-8")) if d.get("workspace_name") != spec.workspace]
        reg.write_text(json.dumps(demos, indent=2), encoding="utf-8")
    print("\n  ✅ Teardown completato")
    return 0


def run_check(spec, config):
    """Controllo dell'org (sola lettura): prerequisiti comuni e, con un pacchetto, quelli della demo."""
    client = Client(config)
    client.authenticate()
    print(f"\n  Controllo dell'org {config.get('sf_alias', '')} ({client.sf_instance})")
    results = orgtools.check_org(client) + (orgtools.check_pack(client, spec) if spec else [])
    for level, label, detail in results:
        print(f"  {orgtools.ICON[level]} {label}" + (f": {detail}" if detail else ""))
    errors = sum(1 for r in results if r[0] == orgtools.ERR)
    warns = sum(1 for r in results if r[0] == orgtools.WARN)
    if errors:
        print(f"\n  ❌ {errors} problemi da risolvere prima di caricare una demo")
    elif warns:
        print(f"\n  ✅ L'org è pronta, con {warns} avvisi da controllare")
    else:
        print("\n  ✅ L'org è pronta")
    return 1 if errors else 0


def run_reset(spec, config, args):
    """Cancella i task creati dal pulsante della dashboard sui record della demo (le prove)."""
    if not orgtools.button_table(spec):
        print("\n  ℹ️  Questa demo non ha il pulsante che crea task: niente da azzerare.")
        return 0
    client = Client(config)
    client.authenticate()
    tasks = orgtools.find_tasks(client, spec)
    if not tasks:
        print(f"\n  ✅ Nessun task di prova sui record della demo {spec.workspace}: è già pulita.")
        return 0
    print(f"\n  Task di prova sui record della demo {spec.workspace}: {len(tasks)}")
    for t in tasks:
        print(f"    • {(t.get('What') or {}).get('Name', '?')}: {t.get('Subject')} (scadenza {t.get('ActivityDate')})")
    if not args.yes and input("\n  Scrivi SI per cancellarli, Invio per annullare: ").strip().upper() != "SI":
        print("  Annullato: nulla è stato cancellato.")
        return 0
    done = orgtools.delete_tasks(client, [t["Id"] for t in tasks])
    print(f"\n  ✅ Cancellati {done} task su {len(tasks)}")
    return 0 if done == len(tasks) else 1


def main():
    ap = argparse.ArgumentParser(description="Tableau Next Demo Builder")
    ap.add_argument("pack", nargs="?", help="cartella del pacchetto, es. industries/fins/wealth_advisor_fsc")
    ap.add_argument("--list", action="store_true", help="elenca i pacchetti disponibili")
    ap.add_argument("--validate", action="store_true", help="solo validazione offline")
    ap.add_argument("--dry-run", action="store_true", help="build simulata, salva i payload in out/")
    ap.add_argument("--org", help="nome dell'org in next_orgs.json")
    ap.add_argument("--company", help="sostituisce il nome azienda (riuso del pacchetto per un altro cliente)")
    ap.add_argument("--slug", help="prefisso breve per gli oggetti Data Cloud (max 15)")
    ap.add_argument("--from-phase", type=int, default=1, choices=range(1, len(PHASES) + 1),
                    help="riprende una build interrotta dalla fase indicata")
    ap.add_argument("--recreate-streams", action="store_true",
                    help="elimina e ricrea gli stream Data Cloud (se è cambiato lo schema)")
    ap.add_argument("--teardown", action="store_true",
                    help="rimuove la demo dall'org (dashboard, viz, modello, workspace, stream)")
    ap.add_argument("--purge-crm", action="store_true",
                    help="con --teardown elimina anche oggetti CRM e permission set (ingestion 'crm')")
    ap.add_argument("--check", action="store_true",
                    help="controlla l'org (sola lettura); con un pacchetto anche i requisiti della demo")
    ap.add_argument("--reset", action="store_true",
                    help="cancella i task di prova creati dal pulsante della dashboard sui record della demo")
    ap.add_argument("--yes", action="store_true", help="con --teardown o --reset non chiede conferma")
    args = ap.parse_args()

    if args.list:
        list_packs()
        return 0
    if not args.pack and not args.check:
        ap.print_help()
        return 1

    try:
        if args.check and not args.pack:
            return run_check(None, load_config(PROJECT_ROOT, args.org))
        spec = load_spec(Path(args.pack), {"company": args.company, "slug": args.slug})
        if args.check:
            return run_check(spec, load_config(PROJECT_ROOT, args.org))
        if args.reset:
            return run_reset(spec, load_config(PROJECT_ROOT, args.org), args)
        if args.validate:
            return 0 if validate_only(spec) else 1
        if args.dry_run:
            dry_run(spec)
            return 0
        config = load_config(PROJECT_ROOT, args.org)
        if args.teardown:
            return run_teardown(spec, config, args)
        Builder(spec, config, PROJECT_ROOT, recreate_streams=args.recreate_streams).run(args.from_phase)
        return 0
    except (SpecError, ConfigError) as e:
        print(f"\n  ❌ {e}")
    except ApiError as e:
        print(f"\n  ❌ {e}")
        print("  Suggerimento: correggi il problema e riprendi con --from-phase <fase fallita>")
    except KeyboardInterrupt:
        print("\n  Interrotto. Riprendi con --from-phase <fase>.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
