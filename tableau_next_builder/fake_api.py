"""Simulatore in memoria delle API Salesforce / Data Cloud / Tableau Next.

Ha la stessa interfaccia del modulo `requests` (get/post/put/patch/delete),
quindi si sostituisce al vero HTTP senza toccare il codice del builder.
Usi:
  - `build_demo.py --dry-run`: esegue tutta la build senza org, salva i payload
  - test di non regressione: confronta i payload con quelli degli script originali
Registra ogni chiamata in `self.calls`.
"""
import json
import re
from urllib.parse import urlparse


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text if text is not None else json.dumps(self._payload)

    @property
    def ok(self):
        return 200 <= self.status_code < 300

    def json(self):
        return self._payload

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text}")


def _sdo_api(label):
    return re.sub(r"\W+", "_", label).strip("_") + "_sdo"


def _field_api(dlo_field):
    return dlo_field.replace("__c", "") + "_fld"


class FakeSalesforce:
    INSTANCE = "https://fake-org.my.salesforce.com"
    DC_DOMAIN = "fake-tenant.c360a.salesforce.com"

    def __init__(self):
        self.calls = []
        self.schemas = []
        self.streams = {}        # nome stream → oggetto
        self.jobs = {}           # job id → oggetto
        self.uploads = {}        # oggetto → CSV
        self.workspaces = {}
        self.models = {}
        self.metrics = {}        # model → lista metriche

    # ── interfaccia requests ────────────────────────────────────────────────
    def get(self, url, **kw):
        return self._handle("GET", url, **kw)

    def post(self, url, **kw):
        return self._handle("POST", url, **kw)

    def put(self, url, **kw):
        return self._handle("PUT", url, **kw)

    def patch(self, url, **kw):
        return self._handle("PATCH", url, **kw)

    def delete(self, url, **kw):
        return self._handle("DELETE", url, **kw)

    # ── routing ─────────────────────────────────────────────────────────────
    def _handle(self, method, url, headers=None, json=None, data=None, params=None, **_):
        path = urlparse(url).path
        path = re.sub(r"^/services/data/v\d+\.\d+", "", path)
        self.calls.append({"method": method, "path": path, "json": json,
                           "data": data, "params": params})
        for pattern, meth, handler in self._routes():
            m = re.fullmatch(pattern, path)
            if m and meth == method:
                return handler(*m.groups(), json=json, data=data, params=params or {})
        return FakeResponse(404, {"error": f"fake: route non gestita {method} {path}"})

    def _routes(self):
        return [
            (r"/services/oauth2/token", "POST", self._sf_token),
            (r"/services/a360/token", "POST", self._dc_token),
            (r"/ssot/connections/([^/]+)/schema", "GET", self._get_schema),
            (r"/ssot/connections/([^/]+)/schema", "PUT", self._put_schema),
            (r"/ssot/data-streams", "GET", self._list_streams),
            (r"/ssot/data-streams", "POST", self._create_stream),
            (r"/ssot/data-streams/([^/]+)", "GET", self._get_stream),
            (r"/ssot/data-streams/([^/]+)", "DELETE", self._delete_stream),
            (r"/api/v1/ingest/jobs", "GET", lambda **k: FakeResponse(200, {"data": []})),
            (r"/api/v1/ingest/jobs", "POST", self._create_job),
            (r"/api/v1/ingest/jobs/([^/]+)/batches", "PUT", self._upload),
            (r"/api/v1/ingest/jobs/([^/]+)", "PATCH", lambda j, **k: FakeResponse(200, {"id": j})),
            (r"/api/v1/ingest/jobs/([^/]+)", "GET", lambda j, **k: FakeResponse(200, {"id": j, "state": "JobComplete"})),
            (r"/tableau/workspaces", "GET", self._list_workspaces),
            (r"/tableau/workspaces", "POST", self._create_workspace),
            (r"/tableau/workspaces/([^/]+)", "DELETE", self._delete_workspace),
            (r"/tableau/workspaces/([^/]+)/assets", "POST", lambda w, **k: FakeResponse(201, {})),
            (r"/ssot/semantic/models", "POST", self._create_model),
            (r"/ssot/semantic/models/([^/]+)", "GET", self._get_model),
            (r"/ssot/semantic/models/([^/]+)", "DELETE", self._delete_model),
            (r"/ssot/semantic/models/([^/]+)", "PATCH", lambda m, **k: FakeResponse(200, {})),
            (r"/ssot/semantic/models/([^/]+)/relationships", "POST", self._echo),
            (r"/ssot/semantic/models/([^/]+)/calculated-dimensions", "POST", self._echo),
            (r"/ssot/semantic/models/([^/]+)/calculated-measurements", "POST", self._echo),
            (r"/ssot/semantic/models/([^/]+)/metrics", "POST", self._create_metric),
            (r"/ssot/semantic/models/([^/]+)/metrics", "GET", self._list_metrics),
            (r"/ssot/semantic/models/([^/]+)/validate", "GET", lambda m, **k: FakeResponse(200, {"isValid": True})),
            (r"/ssot/semantic/models/([^/]+)/sub-metrics", "POST", self._echo),
            (r"/ssot/semantic/models/([^/]+)/sub-metrics/([^/]+)/goals", "POST",
             lambda m, sub, json=None, **k: FakeResponse(201, {"items": json["goals"]})),
            (r"/tableau/visualizations", "POST", self._create_viz),
            (r"/tableau/dashboards", "POST", self._create_dashboard),
        ]

    # ── handler ─────────────────────────────────────────────────────────────
    def _sf_token(self, **k):
        return FakeResponse(200, {"access_token": "fake_sf_token", "instance_url": self.INSTANCE})

    def _dc_token(self, **k):
        return FakeResponse(200, {"access_token": "fake_dc_token", "instance_url": self.DC_DOMAIN})

    def _get_schema(self, conn, **k):
        return FakeResponse(200, {"schemas": self.schemas})

    def _put_schema(self, conn, json=None, **k):
        self.schemas = json["schemas"]
        return FakeResponse(200, {})

    def _list_streams(self, **k):
        return FakeResponse(200, {"dataStreams": [{"name": n} for n in self.streams]})

    def _create_stream(self, json=None, **k):
        obj = json["connectorInfo"]["connectorDetails"]["events"][0]
        # Come l'API reale, il nome restituito può avere un suffisso: lo rendiamo univoco
        name = f"{json['name']}_{obj}" if json["name"] in self.streams or len(json["name"]) <= 10 else json["name"]
        self.streams[name] = obj
        return FakeResponse(201, {"name": name})

    def _get_stream(self, name, **k):
        obj = self.streams.get(name)
        if not obj:
            return FakeResponse(404, {})
        return FakeResponse(200, {"dataLakeObjectInfo": {"status": "ACTIVE", "name": f"{obj}__dll"}})

    def _delete_stream(self, name, **k):
        self.streams.pop(name, None)
        return FakeResponse(200, {})

    def _create_job(self, json=None, **k):
        job_id = f"job_{json['object']}"
        self.jobs[job_id] = json["object"]
        return FakeResponse(201, {"id": job_id})

    def _upload(self, job_id, data=None, **k):
        self.uploads[self.jobs[job_id]] = data.decode("utf-8") if isinstance(data, bytes) else data
        return FakeResponse(201, {})

    def _list_workspaces(self, **k):
        return FakeResponse(200, {"workspaces": [{"name": n, "id": i} for n, i in self.workspaces.items()]})

    def _create_workspace(self, json=None, **k):
        name = json["label"]
        self.workspaces[name] = f"ws_{name}"
        return FakeResponse(201, {"name": name, "id": f"ws_{name}"})

    def _delete_workspace(self, name, **k):
        self.workspaces.pop(name, None)
        return FakeResponse(204, {}, text="")

    def _create_model(self, json=None, **k):
        api = json["apiName"]
        self.models[api] = json
        self.metrics[api] = []
        return FakeResponse(201, {
            "apiName": api, "id": f"0FK_{api}",
            "semanticDataObjects": [{"label": s["label"], "apiName": _sdo_api(s["label"])}
                                    for s in json["semanticDataObjects"]]})

    def _get_model(self, api, params=None, **k):
        model = self.models.get(api)
        if not model:
            return FakeResponse(404, {"error": "not found"})
        if not params.get("includeModelContent"):
            return FakeResponse(200, {"apiName": api, "id": f"0FK_{api}"})
        sdos = []
        for s in model["semanticDataObjects"]:
            sdos.append({
                "apiName": _sdo_api(s["label"]), "label": s["label"],
                "semanticDimensions": [dict(d, apiName=_field_api(d["dataObjectFieldName"]))
                                       for d in s["semanticDimensions"]],
                "semanticMeasurements": [dict(m, apiName=_field_api(m["dataObjectFieldName"]))
                                         for m in s["semanticMeasurements"]],
            })
        return FakeResponse(200, {"apiName": api, "id": f"0FK_{api}", "semanticDataObjects": sdos})

    def _delete_model(self, api, **k):
        self.models.pop(api, None)
        return FakeResponse(204, {}, text="")

    def _echo(self, model, json=None, **k):
        return FakeResponse(201, json)

    def _create_metric(self, model, json=None, **k):
        self.metrics.setdefault(model, []).append(json)
        return FakeResponse(201, json)

    def _list_metrics(self, model, **k):
        return FakeResponse(200, {"metrics": [{"label": m["label"], "apiName": m["apiName"],
                                               "id": f"mid_{m['apiName']}"}
                                              for m in self.metrics.get(model, [])]})

    def _create_viz(self, json=None, **k):
        return FakeResponse(201, {"id": f"viz_{json['name']}", "name": json["name"], "fields": json.get("fields", {})})

    def _create_dashboard(self, json=None, **k):
        return FakeResponse(201, {"id": f"dash_{json['name']}", "name": json["name"]})

    # ── utilità per i test ──────────────────────────────────────────────────
    def payloads(self, method, path_regex):
        return [c["json"] for c in self.calls
                if c["method"] == method and re.fullmatch(path_regex, c["path"])]
