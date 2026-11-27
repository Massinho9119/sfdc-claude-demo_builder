"""Chiamate alla Salesforce CLI (`sf`), usata quando l'org è configurata con "sf_alias".

La CLI gestisce login e token: lo script non vede mai credenziali salvate su file.
"""
import json
import os
import subprocess


class SfCliError(RuntimeError):
    pass


def run(args, alias, cwd=None, check=True):
    """Esegue `sf <args> --target-org <alias> --json` e restituisce il JSON completo."""
    p = subprocess.run(["sf", *args, "--target-org", alias, "--json"], capture_output=True, text=True,
                       encoding="utf-8", cwd=cwd, shell=(os.name == "nt"))
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = {"status": p.returncode, "message": (p.stderr or p.stdout).strip()[:500]}
    if check and out.get("status") != 0:
        raise SfCliError(f"sf {' '.join(args[:3])}: {out.get('message') or out.get('name') or 'errore'}")
    return out


def access_token(alias):
    """Token di sessione e instance URL dell'org collegata alla CLI."""
    try:
        token = run(["org", "auth", "show-access-token"], alias)["result"]
        info = run(["org", "display"], alias)["result"]
    except SfCliError as e:
        raise SfCliError(f"{e}\n  Org '{alias}' non raggiungibile. Prova: sf org login web --alias {alias}")
    token = token.get("accessToken") if isinstance(token, dict) else token
    return token, info["instanceUrl"]
