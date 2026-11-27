"""Data Cloud: registrazione schema, data stream, attesa DLO, ingestion bulk.

Regole codificate:
  - PUT dello schema è un FULL REPLACE → GET, pulizia campi read-only, merge, PUT
  - per campo solo name/label/dataType (isPrimaryKey va nello stream)
  - nomi stream deterministici `demo_<oggetto>` (max 80 caratteri)
  - stream già esistente → riuso (default) oppure ricreazione con recreate=True
  - token Data Cloud (non quello SF) per l'Ingestion API
  - tutti i job bulk inviati prima, poi un unico ciclo di attesa
"""
import io
import time

from . import ui
from .client import ApiError


def _clean_schema(s):
    clean = {k: s[k] for k in ("name", "label", "schemaType") if k in s}
    clean["fields"] = [{k: f[k] for k in ("name", "label", "dataType") if k in f}
                       for f in s.get("fields", [])]
    return clean


def schema_objects(spec):
    return [{
        "name": t["object"],
        "label": t["object"],
        "schemaType": "IngestApi",
        "fields": [{"name": n, "label": n, "dataType": f["type"]} for n, f in t["fields"].items()],
    } for t in spec.tables.values()]


def register_schema(client, spec):
    conn = client.config["connector_sf_id"]
    r = client.must("GET", "dc_api", f"/ssot/connections/{conn}/schema", "Lettura schema connettore")
    merged = {s["name"]: _clean_schema(s) for s in r.json().get("schemas", [])}
    new = schema_objects(spec)
    for s in new:
        merged[s["name"]] = s
    client.must("PUT", "dc_api", f"/ssot/connections/{conn}/schema", "Registrazione schema",
                json={"schemas": list(merged.values())})
    ui.ok(f"Schema registrato: {[s['name'] for s in new]}")


def _stream_payload(spec, table_key, client):
    t = spec.tables[table_key]
    name = spec.stream_name(table_key)
    label = name.replace("_", " ").title()
    pk = t["primary_key"]
    return {
        "name": name,
        "label": label,
        "datasource": client.config["ingestion_connector_name"],
        "datastreamType": "INGESTAPI",
        "connectorInfo": {"connectorType": "IngestApi",
                          "connectorDetails": {"name": client.config["connector_uuid_name"],
                                               "events": [t["object"]]}},
        "dataLakeObjectInfo": {
            "label": label, "category": "Other", "dataspaceInfo": [{"name": "default"}],
            "dataLakeFieldInputRepresentations": [
                {"name": pk, "label": pk, "dataType": t["fields"][pk]["type"], "isPrimaryKey": True}],
            "eventDateTimeFieldName": "", "recordModifiedFieldName": "",
        },
        "mappings": [],
    }


def _list_streams(client):
    conn = client.config["connector_sf_id"]
    r = client.call("GET", "dc_api", "/ssot/data-streams", params={"connectorId": conn, "limit": 100})
    return r.json().get("dataStreams", []) if r.ok else []


def _find_stream(streams, spec, table_key):
    """Cerca lo stream della tabella: prima per nome esatto, poi per prefisso
    (l'API può aggiungere un suffisso al nome inviato)."""
    base = spec.stream_name(table_key)
    names = [ds.get("name", "") for ds in streams]
    for name in names:
        if name.lower() == base:
            return name
    for name in names:
        if name.lower().startswith(base):
            return name
    return None


def create_streams(client, spec, recreate=False):
    """Restituisce {table_key: nome completo dello stream}."""
    existing = _list_streams(client)
    streams = {}

    if recreate:
        to_delete = [n for n in (_find_stream(existing, spec, k) for k in spec.tables) if n]
        for name in to_delete:
            client.call("DELETE", "dc_api", f"/ssot/data-streams/{name}",
                        params={"shouldDeleteDataLakeObject": "true"})
            ui.info(f"Stream eliminato: {name}")
        if to_delete:
            _wait_streams_deleted(client, to_delete)
        existing = []

    for key in spec.tables:
        found = _find_stream(existing, spec, key)
        if found:
            streams[key] = found
            ui.info(f"Stream esistente riutilizzato: {found}")
            continue
        payload = _stream_payload(spec, key, client)
        r = client.call("POST", "dc_api", "/ssot/data-streams", json=payload)
        if r.status_code in (200, 201):
            streams[key] = r.json().get("name", payload["name"])
            ui.ok(f"Stream creato: {streams[key]}")
        elif "already in use" in r.text.lower():
            found = _find_stream(_list_streams(client), spec, key)
            if not found:
                raise ApiError(f"Stream per {key} già esistente ma non trovato", r)
            streams[key] = found
            ui.info(f"Stream già esistente: {found}")
        else:
            raise ApiError(f"Creazione stream per {spec.tables[key]['object']} fallita", r)
    return streams


def _wait_streams_deleted(client, names, timeout=90, interval=5, sleep=time.sleep):
    deadline = time.time() + timeout
    while time.time() < deadline:
        current = {ds.get("name") for ds in _list_streams(client)}
        if not current.intersection(names):
            ui.ok("Eliminazione stream propagata")
            sleep(interval)
            return
        ui.progress("Attendo l'eliminazione degli stream")
        sleep(interval)
    print()
    ui.warn("Eliminazione stream non ancora confermata — proseguo")


def wait_dlo_active(client, stream_name, timeout=300, interval=10, sleep=time.sleep):
    start = time.time()
    while time.time() - start < timeout:
        r = client.call("GET", "dc_api", f"/ssot/data-streams/{stream_name}")
        if r.ok:
            dlo = r.json().get("dataLakeObjectInfo", {})
            if dlo.get("status", "").upper() == "ACTIVE" and dlo.get("name"):
                ui.ok(f"DLO ACTIVE: {dlo['name']}  ({int(time.time() - start)}s)")
                return dlo["name"]
        ui.progress(f"DLO in attivazione: {stream_name}  ({int(time.time() - start)}s)")
        sleep(interval)
    print()
    raise RuntimeError(f"Timeout in attesa del DLO ACTIVE per {stream_name}")


def submit_bulk_job(client, df, obj_name, max_retries=3, sleep=time.sleep):
    r = client.call("GET", "ingest", "/jobs")
    if r.ok:
        for job in r.json().get("data", []):
            if job.get("object") == obj_name and job.get("state") in ("Open", "UploadComplete", "InProgress"):
                ui.info(f"Job già attivo per {obj_name} ({job['state']}) — non ne invio un altro")
                return job["id"]

    for attempt in range(max_retries + 1):
        r = client.call("POST", "ingest", "/jobs", json={
            "object": obj_name, "sourceName": client.config["ingestion_connector_name"], "operation": "upsert"})
        if r.ok:
            break
        if r.status_code == 404 and attempt < max_retries:
            ui.info(f"Schema non ancora propagato per {obj_name} — riprovo tra 15s ({attempt + 1}/{max_retries})")
            sleep(15)
            continue
        raise ApiError(f"Creazione job di ingestion per {obj_name} fallita", r)
    job_id = r.json()["id"]

    buf = io.StringIO()
    df.to_csv(buf, index=False)
    client.must("PUT", "ingest", f"/jobs/{job_id}/batches", f"Upload CSV {obj_name}",
                headers=client.dc_csv_headers, data=buf.getvalue().encode("utf-8"))
    client.must("PATCH", "ingest", f"/jobs/{job_id}", f"Chiusura job {obj_name}",
                json={"state": "UploadComplete"})
    ui.ok(f"Job inviato: {obj_name}  ({len(df)} righe)  job_id={job_id}")
    return job_id


def wait_bulk_jobs(client, jobs, timeout=900, interval=15, sleep=time.sleep):
    """jobs: {obj_name: job_id}. Attende tutti i job insieme. Restituisce {obj: stato}."""
    pending = dict(jobs)
    states = {}
    start = time.time()
    while pending and time.time() - start < timeout:
        for obj, job_id in list(pending.items()):
            r = client.call("GET", "ingest", f"/jobs/{job_id}")
            state = r.json().get("state", "") if r.ok else ""
            if state in ("JobComplete", "Failed", "Aborted"):
                states[obj] = state
                del pending[obj]
                elapsed = int(time.time() - start)
                if state == "JobComplete":
                    print()
                    ui.ok(f"{obj} caricato  ({elapsed}s)")
                else:
                    print()
                    ui.warn(f"{obj}: job {state} — {r.text[:200]}")
        if pending:
            ui.progress(f"Data Cloud sta elaborando {len(pending)} tabella/e "
                        f"({int(time.time() - start)}s — 5–10 min è normale)")
            sleep(interval)
    for obj in pending:
        states[obj] = "Timeout"
        print()
        ui.warn(f"{obj}: ancora in elaborazione dopo {timeout}s. Proseguo; i dati arriveranno a breve.")
    return states
