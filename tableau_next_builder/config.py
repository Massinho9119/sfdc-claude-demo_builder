"""Lettura delle credenziali (next_orgs.json o next_config.json nella root del progetto)."""
import json
from pathlib import Path


class ConfigError(RuntimeError):
    pass


REQUIRED_KEYS = ("sf_login_url", "client_id", "client_secret", "refresh_token",
                 "connector_sf_id", "connector_uuid_name", "ingestion_connector_name")
CLI_REQUIRED_KEYS = ("sf_alias", "connector_sf_id", "connector_uuid_name", "ingestion_connector_name")


def load_config(project_root, org_name=None):
    root = Path(project_root)
    orgs_file = root / "next_orgs.json"
    config_file = root / "next_config.json"

    if orgs_file.exists():
        orgs = json.loads(orgs_file.read_text(encoding="utf-8")).get("orgs", {})
        if not orgs:
            raise ConfigError("next_orgs.json non contiene org. Collega l'org con: sf org login web --alias <NomeOrg> e aggiungi in next_orgs.json {\"orgs\": {\"<NomeOrg>\": {\"sf_alias\": \"<NomeOrg>\", \"ingestion\": \"crm\"}}}")
        if org_name:
            if org_name not in orgs:
                raise ConfigError(f"Org '{org_name}' non trovata. Disponibili: {', '.join(orgs)}")
            config = orgs[org_name]
        else:
            config = next(iter(orgs.values()))
    elif config_file.exists():
        config = json.loads(config_file.read_text(encoding="utf-8"))
    else:
        raise ConfigError("next_orgs.json mancante. Collega l'org con: sf org login web --alias <NomeOrg> e aggiungi in next_orgs.json {\"orgs\": {\"<NomeOrg>\": {\"sf_alias\": \"<NomeOrg>\", \"ingestion\": \"crm\"}}}")

    # Con "sf_alias" l'autenticazione passa dalla Salesforce CLI: niente Connected App.
    # Con "ingestion": "crm" i dati passano da oggetti Salesforce: niente connettore Ingestion API.
    if config.get("ingestion", "ingest_api") not in ("ingest_api", "crm"):
        raise ConfigError("'ingestion' deve essere 'ingest_api' oppure 'crm'")
    if config.get("ingestion") == "crm":
        if not config.get("sf_alias"):
            raise ConfigError("La modalità ingestion 'crm' richiede 'sf_alias' (org collegata alla Salesforce CLI)")
        required = ("sf_alias",)
    elif config.get("sf_alias"):
        required = CLI_REQUIRED_KEYS
    else:
        required = REQUIRED_KEYS
    missing = [k for k in required if not config.get(k)]
    if missing:
        raise ConfigError(f"Config incompleta, mancano: {', '.join(missing)}. Controlla next_orgs.json")
    return config
