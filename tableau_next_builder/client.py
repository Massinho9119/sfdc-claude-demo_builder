"""Client HTTP per Salesforce + Data Cloud.

`http` è il modulo `requests` in produzione, oppure il FakeSalesforce
(fake_api.py) per dry-run e test: hanno la stessa interfaccia.
"""
import requests

from . import api_versions, sfcli


class ApiError(RuntimeError):
    def __init__(self, message, response=None):
        detail = ""
        if response is not None:
            detail = f"\n  HTTP {response.status_code}: {response.text[:600]}"
        super().__init__(message + detail)
        self.response = response


class Client:
    def __init__(self, config, http=requests):
        self.config = config
        self.http = http
        self.sf_instance = None
        self.dc_domain = None

    # ── Auth: refresh token (o alias Salesforce CLI) → token SF → token Data Cloud ─
    @property
    def crm_ingestion(self):
        """True se i dati entrano in Data Cloud tramite oggetti CRM (nessun token Data Cloud)."""
        return self.config.get("ingestion") == "crm"

    def authenticate(self):
        c = self.config
        if c.get("sf_alias"):
            try:
                sf_token, self.sf_instance = sfcli.access_token(c["sf_alias"])
            except sfcli.SfCliError as e:
                raise ApiError(str(e))
        else:
            r = self.http.post(
                f"{c['sf_login_url']}/services/oauth2/token",
                data={"grant_type": "refresh_token", "refresh_token": c["refresh_token"],
                      "client_id": c["client_id"], "client_secret": c["client_secret"]},
            )
            if not r.ok:
                raise ApiError("Autenticazione Salesforce fallita (refresh token scaduto o non valido)", r)
            sf_token = r.json()["access_token"]
            self.sf_instance = r.json()["instance_url"]

        self.sf_headers = {"Authorization": f"Bearer {sf_token}", "Content-Type": "application/json"}
        self.base = {
            "dc_api": f"{self.sf_instance}/services/data/{api_versions.DATA_CLOUD}",
            "sem":    f"{self.sf_instance}/services/data/{api_versions.SEMANTIC}",
            "viz":    f"{self.sf_instance}/services/data/{api_versions.VIZ}",
            "viz_next": f"{self.sf_instance}/services/data/{api_versions.VIZ_NEXT}",
        }
        if self.crm_ingestion:
            return  # Ingestion API non usata: il token Data Cloud non serve

        r = self.http.post(
            f"{self.sf_instance}/services/a360/token",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={"grant_type": "urn:salesforce:grant-type:external:cdp",
                  "subject_token": sf_token,
                  "subject_token_type": "urn:ietf:params:oauth:token-type:access_token"},
        )
        if not r.ok:
            raise ApiError("Scambio token Data Cloud fallito (scope cdp_* mancanti nell'app?)", r)
        dc_token = r.json()["access_token"]
        self.dc_domain = r.json()["instance_url"].replace("https://", "")

        self.dc_headers = {"Authorization": f"Bearer {dc_token}", "Content-Type": "application/json"}
        self.dc_csv_headers = {"Authorization": f"Bearer {dc_token}", "Content-Type": "text/csv"}
        self.base["ingest"] = f"https://{self.dc_domain}/api/v1/ingest"

    # ── Chiamate ──────────────────────────────────────────────────────────────
    def call(self, method, api, path, headers=None, **kw):
        """api ∈ {dc_api, sem, viz, viz_next, ingest}. Restituisce la response senza sollevare."""
        if headers is None:
            headers = self.dc_headers if api == "ingest" else self.sf_headers
        if api == "viz_next":
            kw["params"] = {"minorVersion": api_versions.VIZ_NEXT_MINOR, **(kw.get("params") or {})}
        fn = getattr(self.http, method.lower())
        return fn(f"{self.base[api]}{path}", headers=headers, **kw)

    @property
    def lightning_url(self):
        """https://<dominio>.lightning.force.com: base dei link ai record CRM."""
        return (self.sf_instance or "").replace(".my.salesforce.com", ".lightning.force.com")

    def must(self, method, api, path, what, **kw):
        """Come call(), ma solleva ApiError con il testo della risposta se fallisce."""
        r = self.call(method, api, path, **kw)
        if not r.ok:
            raise ApiError(f"{what} fallito", r)
        return r
