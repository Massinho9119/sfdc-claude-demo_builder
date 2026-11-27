#!/usr/bin/env python3
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import json, sys, uuid, os, requests, subprocess, tempfile
import pandas as pd
import numpy as np
import time as _time
from datetime import date, datetime as _dt, timedelta
from pathlib import Path

# ── Demo parameters ──────────────────────────────────────────────────────────
BANK_NAME     = "Acme Financial"
USE_CASE      = "Wealth Advisor"
PERSONA       = "Wealth Advisor"
STORY         = "Client churn rising in high-value segment"
SIGNAL_ONSET  = -6

# Derived names
bank_slug      = BANK_NAME.lower().replace(" ", "_").replace(".", "")
for s in ("_bank", "_financial", "_corp", "_inc", "_group"):
    bank_slug = bank_slug.removesuffix(s)
use_case_slug  = USE_CASE.lower().replace(" ", "_").replace("/", "_")
WORKSPACE_NAME = f"{bank_slug}_{use_case_slug}"
SDM_NAME       = WORKSPACE_NAME
SCRIPT_BASE    = "acme_financial_wealth_advisor"  # Full script name without _next_demo.py
SCRIPT_NAME    = f"{SCRIPT_BASE}_next_demo.py"
DEMO_GUIDE     = f"{SCRIPT_BASE}_demo_guide.md"
TODAY          = date.today()
START_DATE     = date(TODAY.year - 2, TODAY.month, 1)

CONCIERGE_QUESTIONS = []
METRICS_META        = []
VIZ_META            = []

# ── Diagnostics ───────────────────────────────────────────────────────────────
_SCRIPT_START = _time.time()
_PHASE_TIMES  = {}

def _ts(): return _dt.now().strftime("%H:%M:%S")
def ok(m):   print(f"  [{_ts()}] ✅ {m}")
def info(m): print(f"  [{_ts()}] ℹ️  {m}")
def die(m, r=None):
    print(f"\n  ❌ FAILED: {m}")
    if r is not None: print(f"  HTTP {r.status_code}: {r.text[:400]}")
    sys.exit(1)

def phase(n, label):
    _PHASE_TIMES[str(n)] = (_time.time(), label)
    print(f"\n[{n}/11] {label}...")

def mac_notify(title, message):
    try:
        script = f'display notification "{message}" with title "{title}" sound name "Glass"'
        with tempfile.NamedTemporaryFile(mode="w", suffix=".applescript", delete=False) as f:
            f.write(script); fpath = f.name
        subprocess.run(["osascript", fpath], check=False, capture_output=True)
        os.unlink(fpath)
    except Exception:
        pass

# ── Config loader ─────────────────────────────────────────────────────────────
# Always look in project root (parent of Demo Scripts folder)
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_SCRIPT_DIR) if "Demo Scripts" in _SCRIPT_DIR else _SCRIPT_DIR

def load_config(org_name=None):
    orgs_file   = os.path.join(_PROJECT_ROOT, "next_orgs.json")
    config_file = os.path.join(_PROJECT_ROOT, "next_config.json")

    if os.path.exists(orgs_file):
        orgs = json.loads(Path(orgs_file).read_text(encoding="utf-8")).get("orgs", {})
        if not orgs:
            print("\n  next_orgs.json has no orgs. Ask Claude to run setup.")
            sys.exit(1)
        if org_name and org_name in orgs:
            return orgs[org_name]
        return next(iter(orgs.values()))
    elif os.path.exists(config_file):
        return json.loads(Path(config_file).read_text(encoding="utf-8"))
    else:
        print("\n  No credentials found. Ask Claude to run setup.")
        sys.exit(1)

# ── Auth ──────────────────────────────────────────────────────────────────────
def get_tokens(config):
    sf_resp = requests.post(
        f"{config['sf_login_url']}/services/oauth2/token",
        data={"grant_type": "refresh_token", "refresh_token": config["refresh_token"],
              "client_id": config["client_id"], "client_secret": config["client_secret"]}
    )
    sf_resp.raise_for_status()
    sf_token    = sf_resp.json()["access_token"]
    sf_instance = sf_resp.json()["instance_url"]

    dc_resp = requests.post(
        f"{sf_instance}/services/a360/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "urn:salesforce:grant-type:external:cdp",
              "subject_token": sf_token,
              "subject_token_type": "urn:ietf:params:oauth:token-type:access_token"}
    )
    dc_resp.raise_for_status()
    dc_token  = dc_resp.json()["access_token"]
    dc_domain = dc_resp.json()["instance_url"]
    return sf_token, sf_instance, dc_token, dc_domain

ORG_NAME = None
CONFIG   = load_config(ORG_NAME)
sf_token, sf_instance, dc_token, dc_domain = get_tokens(CONFIG)
SF_HDRS  = {"Authorization": f"Bearer {sf_token}", "Content-Type": "application/json"}
DC_HDRS  = {"Authorization": f"Bearer {dc_token}", "Content-Type": "application/json"}
BASE_SF  = f"{sf_instance}/services/data/v62.0"
BASE_SEM = f"{sf_instance}/services/data/v65.0"
BASE_VIZ = f"{sf_instance}/services/data/v66.0"

# ── Deployment plan ────────────────────────────────────────────────────────────
print(f"\n{'='*66}")
print(f"  DEPLOYMENT PLAN — {BANK_NAME} — {USE_CASE}")
print(f"  {'─'*62}")
print(f"  Phase 1   Generate synthetic data          ~5s")
print(f"  Phase 2   Register DC schema + streams     ~15s")
print(f"  Phase 3   Wait for DLO ACTIVE              ~30–120s")
print(f"  Phase 4   Submit bulk ingest jobs          ~30s")
print(f"  Phase 5   Wait for data to process         ~5–10 min")
print(f"  Phase 6   Create workspace                 ~5s")
print(f"  Phase 7   Build Semantic Data Model        ~30s")
print(f"  Phase 8   Calculated fields + metrics      ~30s")
print(f"  Phase 9   Create visualizations            ~20s")
print(f"  Phase 10  Build dashboard                  ~10s")
print(f"  Phase 11  Validate + write demo guide      ~10s")
print(f"  {'─'*62}")
print(f"  Total estimate: 8–15 minutes")
print(f"  TIP: Minimize this terminal and do other work.")
print(f"       A Mac notification will fire when the demo is ready.")
print(f"{'='*66}\n")

# ── PHASE 1: Generate synthetic data ──────────────────────────────────────────
phase(1, "Generating synthetic data")

np.random.seed(42)

def signal_ramp(d, onset=SIGNAL_ONSET, duration=6):
    mft = (d.year - TODAY.year) * 12 + (d.month - TODAY.month)
    if mft <= onset: return 0.0
    return min(1.0, (mft - onset) / duration)

dates = pd.date_range(START_DATE, TODAY, freq="MS")
n_clients = 150
n_advisors = 12

# Dim_Advisor
advisors = []
regions = ["Northeast", "Southeast", "Midwest", "West", "Southwest"]
for i in range(n_advisors):
    advisors.append({
        "advisor_id": f"ADV{i+1:03d}",
        "advisor_name": f"Advisor {chr(65+i%26)}{i//26+1}",
        "region": regions[i % len(regions)],
        "tenure_years": np.random.randint(2, 15),
        "book_size": np.random.randint(8, 20),
    })
df_advisors = pd.DataFrame(advisors)

# Dim_Client
clients = []
segments = ["Mass Affluent", "High Net Worth", "Ultra High Net Worth"]
tiers = ["Bronze", "Silver", "Gold", "Platinum"]
for i in range(n_clients):
    seg = np.random.choice(segments, p=[0.5, 0.35, 0.15])
    clients.append({
        "client_id": f"CLI{i+1:04d}",
        "client_name": f"Client {chr(65+i%26)}{i//26+1}",
        "segment": seg,
        "tier": np.random.choice(tiers),
        "region": np.random.choice(regions),
        "advisor_id": f"ADV{np.random.randint(1, n_advisors+1):03d}",
        "onboarding_year": np.random.randint(2018, 2024),
    })
df_clients = pd.DataFrame(clients)

# Fact_Client_Activity
rows = []
for d in dates:
    ramp = signal_ramp(d)
    for _, client in df_clients.iterrows():
        is_hnw = client["segment"] == "High Net Worth"

        # Base AUM
        if client["segment"] == "Mass Affluent":
            base_aum = np.random.uniform(200_000, 1_000_000)
        elif client["segment"] == "High Net Worth":
            base_aum = np.random.uniform(1_000_000, 5_000_000)
        else:
            base_aum = np.random.uniform(5_000_000, 25_000_000)

        # Signal: HNW AUM declines
        if is_hnw:
            aum = base_aum * (1 - ramp * 0.20)
        else:
            aum = base_aum * np.random.uniform(0.98, 1.08)

        # Net new assets
        nna_base = aum * 0.015
        if is_hnw:
            nna = nna_base * (1 - ramp * 2.5)  # declines for HNW
        else:
            nna = nna_base * np.random.uniform(0.9, 1.3)

        # Wallet share
        ws_base = 0.45 if is_hnw else 0.38
        if is_hnw:
            wallet_share = ws_base - ramp * 0.10  # drops from 45% to 35%
        else:
            wallet_share = ws_base * np.random.uniform(0.95, 1.05)

        # Churn flag (1 if churned this month)
        base_churn = 0.02
        if is_hnw:
            churn_prob = base_churn + ramp * 0.06  # rises to 8%
        else:
            churn_prob = base_churn
        churned = 1 if np.random.random() < churn_prob else 0

        # Revenue
        revenue = aum * 0.0075  # 75 bps annually / 12

        rows.append({
            "record_id": f"{client['client_id']}_{d.strftime('%Y%m')}",
            "date": d.date(),
            "month_key": int(d.strftime("%Y%m")),
            "year": d.year,
            "quarter": ((d.month - 1) // 3) + 1,
            "month_name": d.strftime("%B"),
            "client_id": client["client_id"],
            "advisor_id": client["advisor_id"],
            "segment": client["segment"],
            "tier": client["tier"],
            "region": client["region"],
            "aum": round(aum, 2),
            "net_new_assets": round(nna, 2),
            "revenue": round(revenue, 2),
            "wallet_share": round(wallet_share, 4),
            "churn_flag": churned,
        })

df_fact = pd.DataFrame(rows)

ok(f"Generated {len(df_fact)} fact rows, {len(df_clients)} clients, {len(df_advisors)} advisors")

# ── PHASE 2: Register DC schema + create streams ──────────────────────────────
phase(2, "Registering Data Cloud schema + streams")

CONN_SF_ID = CONFIG["connector_sf_id"]
CONN_UUID  = CONFIG["connector_uuid_name"]
CONN_SHORT = CONFIG["ingestion_connector_name"]

r = requests.get(f"{BASE_SF}/ssot/connections/{CONN_SF_ID}/schema", headers=SF_HDRS)
r.raise_for_status()
existing_schemas = r.json().get("schemas", [])

def clean_schema(s):
    clean = {k: s[k] for k in ("name", "label", "schemaType") if k in s}
    clean["fields"] = [
        {k: f[k] for k in ("name", "label", "dataType") if k in f}
        for f in s.get("fields", [])
    ]
    return clean

cleaned_existing = [clean_schema(s) for s in existing_schemas]

new_schemas = [
    {
        "name": f"{bank_slug}_Fact_Client_Activity",
        "label": f"{bank_slug}_Fact_Client_Activity",
        "schemaType": "IngestApi",
        "fields": [
            {"name": "record_id", "label": "record_id", "dataType": "Text"},
            {"name": "date", "label": "date", "dataType": "Date"},
            {"name": "month_key", "label": "month_key", "dataType": "Number"},
            {"name": "year", "label": "year", "dataType": "Number"},
            {"name": "quarter", "label": "quarter", "dataType": "Number"},
            {"name": "month_name", "label": "month_name", "dataType": "Text"},
            {"name": "client_id", "label": "client_id", "dataType": "Text"},
            {"name": "advisor_id", "label": "advisor_id", "dataType": "Text"},
            {"name": "segment", "label": "segment", "dataType": "Text"},
            {"name": "tier", "label": "tier", "dataType": "Text"},
            {"name": "region", "label": "region", "dataType": "Text"},
            {"name": "aum", "label": "aum", "dataType": "Number"},
            {"name": "net_new_assets", "label": "net_new_assets", "dataType": "Number"},
            {"name": "revenue", "label": "revenue", "dataType": "Number"},
            {"name": "wallet_share", "label": "wallet_share", "dataType": "Number"},
            {"name": "churn_flag", "label": "churn_flag", "dataType": "Number"},
        ]
    },
    {
        "name": f"{bank_slug}_Dim_Client",
        "label": f"{bank_slug}_Dim_Client",
        "schemaType": "IngestApi",
        "fields": [
            {"name": "client_id", "label": "client_id", "dataType": "Text"},
            {"name": "client_name", "label": "client_name", "dataType": "Text"},
            {"name": "segment", "label": "segment", "dataType": "Text"},
            {"name": "tier", "label": "tier", "dataType": "Text"},
            {"name": "region", "label": "region", "dataType": "Text"},
            {"name": "advisor_id", "label": "advisor_id", "dataType": "Text"},
            {"name": "onboarding_year", "label": "onboarding_year", "dataType": "Number"},
        ]
    },
    {
        "name": f"{bank_slug}_Dim_Advisor",
        "label": f"{bank_slug}_Dim_Advisor",
        "schemaType": "IngestApi",
        "fields": [
            {"name": "advisor_id", "label": "advisor_id", "dataType": "Text"},
            {"name": "advisor_name", "label": "advisor_name", "dataType": "Text"},
            {"name": "region", "label": "region", "dataType": "Text"},
            {"name": "tenure_years", "label": "tenure_years", "dataType": "Number"},
            {"name": "book_size", "label": "book_size", "dataType": "Number"},
        ]
    },
]

merged = {s["name"]: s for s in cleaned_existing}
for s in new_schemas:
    merged[s["name"]] = s

r = requests.put(f"{BASE_SF}/ssot/connections/{CONN_SF_ID}/schema",
                 headers=SF_HDRS, json={"schemas": list(merged.values())})
r.raise_for_status()
ok(f"Schema registered: {[s['name'] for s in new_schemas]}")

# Create streams
created_streams = {}
for schema in new_schemas:
    obj_name    = schema["name"]
    stream_name = f"demo_{obj_name.lower()}"[:10]

    payload = {
        "name":           stream_name,
        "label":          stream_name.replace("_", " ").title(),
        "datasource":     CONN_SHORT,
        "datastreamType": "INGESTAPI",
        "connectorInfo": {
            "connectorType":    "IngestApi",
            "connectorDetails": {
                "name":   CONN_UUID,
                "events": [obj_name]
            }
        },
        "dataLakeObjectInfo": {
            "label":    stream_name.replace("_", " ").title(),
            "category": "Other",
            "dataspaceInfo": [{"name": "default"}],
            "dataLakeFieldInputRepresentations": [
                {"name": schema["fields"][0]["name"], "label": schema["fields"][0]["name"],
                 "dataType": schema["fields"][0]["dataType"], "isPrimaryKey": True}
            ],
            "eventDateTimeFieldName": "",
            "recordModifiedFieldName": ""
        },
        "mappings": []
    }

    r = requests.post(f"{BASE_SF}/ssot/data-streams", headers=SF_HDRS, json=payload)
    if r.status_code in (200, 201):
        full_name = r.json().get("name", "unknown")
        created_streams[obj_name] = full_name
        ok(f"Stream created: {full_name}")
    elif "already in use" in r.text.lower():
        info(f"Stream already exists for {obj_name} — discovering name")
        r2 = requests.get(f"{BASE_SF}/ssot/data-streams",
                          headers=SF_HDRS, params={"connectorId": CONN_SF_ID, "limit": 100})
        for ds in r2.json().get("dataStreams", []):
            if obj_name in ds.get("name", ""):
                created_streams[obj_name] = ds["name"]
                break
    else:
        info(f"Stream creation (non-fatal): {obj_name}: {r.text[:200]}")

# ── PHASE 3: Wait for DLO ACTIVE ──────────────────────────────────────────────
phase(3, "Waiting for DLO ACTIVE")

def _dlo_active(stream_name, timeout=300, interval=10):
    deadline = _time.time() + timeout
    start    = _time.time()
    while _time.time() < deadline:
        r = requests.get(f"{BASE_SF}/ssot/data-streams/{stream_name}", headers=SF_HDRS)
        if r.ok:
            dlo_info = r.json().get("dataLakeObjectInfo", {})
            status   = dlo_info.get("status", "")
            dlo_name = dlo_info.get("name", "")
            if status.upper() == "ACTIVE" and dlo_name:
                elapsed = int(_time.time() - start)
                ok(f"DLO ACTIVE: {dlo_name}  ({elapsed}s)")
                return dlo_name
        elapsed = int(_time.time() - start)
        print(f"\r  ⏳ DLO ACTIVE: {stream_name}  ({elapsed}s)    ", end="", flush=True)
        _time.sleep(interval)
    print()
    raise RuntimeError(f"Timeout waiting for DLO ACTIVE: {stream_name}")

FACT_OBJ = f"{bank_slug}_Fact_Client_Activity"
DIM_CLI  = f"{bank_slug}_Dim_Client"
DIM_ADV  = f"{bank_slug}_Dim_Advisor"

FACT_DLO = _dlo_active(created_streams[FACT_OBJ])
CLI_DLO  = _dlo_active(created_streams[DIM_CLI])
ADV_DLO  = _dlo_active(created_streams[DIM_ADV])

# ── PHASE 4: Submit bulk ingest jobs ──────────────────────────────────────────
phase(4, "Submitting bulk ingest jobs")

import io

def bulk_ingest_submit(df, obj_name, retry_count=0, max_retries=3):
    hdrs_dc  = {"Authorization": f"Bearer {dc_token}", "Content-Type": "application/json"}
    hdrs_csv = {"Authorization": f"Bearer {dc_token}", "Content-Type": "text/csv"}
    base_dc  = f"https://{dc_domain}"

    r = requests.get(f"{base_dc}/api/v1/ingest/jobs", headers=hdrs_dc)
    if r.ok:
        for job in r.json().get("data", []):
            if job.get("object") == obj_name and job.get("state") in ("Open", "UploadComplete", "InProgress"):
                info(f"Active job for {obj_name} ({job['state']}) — skipping submit")
                return job["id"], len(df)

    r = requests.post(f"{base_dc}/api/v1/ingest/jobs", headers=hdrs_dc,
                      json={"object": obj_name, "sourceName": CONN_SHORT, "operation": "upsert"})
    if not r.ok:
        if r.status_code == 404 and retry_count < max_retries:
            info(f"Schema propagation delay for {obj_name} — retrying in 15s (attempt {retry_count+1}/{max_retries})")
            _time.sleep(15)
            return bulk_ingest_submit(df, obj_name, retry_count+1, max_retries)
        die(f"Job create failed for {obj_name}", r)
    job_id = r.json()["id"]

    csv_buf = io.StringIO()
    df.to_csv(csv_buf, index=False)
    r = requests.put(f"{base_dc}/api/v1/ingest/jobs/{job_id}/batches",
                     headers=hdrs_csv, data=csv_buf.getvalue().encode("utf-8"))
    if not r.ok: die(f"Batch upload failed for {obj_name}", r)

    r = requests.patch(f"{base_dc}/api/v1/ingest/jobs/{job_id}", headers=hdrs_dc,
                       json={"state": "UploadComplete"})
    if not r.ok: die(f"Job close failed for {obj_name}", r)

    ok(f"Bulk job submitted: {obj_name}  ({len(df)} rows)  job_id={job_id}")
    return job_id, len(df)

fact_job_id, _ = bulk_ingest_submit(df_fact, FACT_OBJ)
cli_job_id,  _ = bulk_ingest_submit(df_clients, DIM_CLI)
adv_job_id,  _ = bulk_ingest_submit(df_advisors, DIM_ADV)
ok("All jobs submitted — Data Cloud processing simultaneously")

# ── PHASE 5: Wait for Data Cloud to process ───────────────────────────────────
phase(5, "Waiting for Data Cloud to process (5–10 min — normal)")

def wait_for_bulk_job(job_id, obj_name, timeout=600, interval=15):
    hdrs_dc = {"Authorization": f"Bearer {dc_token}", "Content-Type": "application/json"}
    base_dc = f"https://{dc_domain}"
    deadline = _time.time() + timeout
    start    = _time.time()
    dots     = 0
    while _time.time() < deadline:
        r = requests.get(f"{base_dc}/api/v1/ingest/jobs/{job_id}", headers=hdrs_dc)
        if r.ok:
            state = r.json().get("state", "")
            if state == "JobComplete":
                elapsed = int(_time.time() - start)
                print(f"\r  ✅ {obj_name} ingested  ({elapsed}s)                 ")
                return True
            if state in ("Failed", "Aborted"):
                print(f"\r  ❌ {obj_name} bulk job {state}: {r.text[:200]}")
                return False
        dots += 1
        if dots % 4 == 0:
            elapsed = int(_time.time() - start)
            print(f"\r  ⏳ Waiting for {obj_name}  ({elapsed}s elapsed)    ", end="", flush=True)
        else:
            print(".", end="", flush=True)
        _time.sleep(interval)
    elapsed = int(_time.time() - start)
    print(f"\n\n  ⚠️  Data Cloud still processing {obj_name} after {elapsed}s.")
    print(f"  This is normal — DC async queue adds 5–10 min regardless of data size.")
    return False

wait_for_bulk_job(fact_job_id, FACT_OBJ)
wait_for_bulk_job(cli_job_id, DIM_CLI)
wait_for_bulk_job(adv_job_id, DIM_ADV)

# ── PHASE 6: Create workspace ─────────────────────────────────────────────────
phase(6, "Creating workspace")

r = requests.get(f"{BASE_SEM}/tableau/workspaces", headers=SF_HDRS)
existing = {w["name"]: w["id"] for w in r.json().get("workspaces", [])}
if WORKSPACE_NAME in existing:
    requests.delete(f"{BASE_SEM}/tableau/workspaces/{WORKSPACE_NAME}", headers=SF_HDRS)
r = requests.post(f"{BASE_SEM}/tableau/workspaces", headers=SF_HDRS,
                  json={"label": WORKSPACE_NAME, "description": f"Demo workspace for {BANK_NAME} {USE_CASE}."})
if not r.ok: die("Workspace creation failed", r)
workspace_name = r.json()["name"]
workspace_id   = r.json()["id"]
ok(f"Workspace created: {workspace_name}")

# ── PHASE 7: Build Semantic Data Model ────────────────────────────────────────
phase(7, "Building Semantic Data Model")

MODEL_API_NAME = SDM_NAME

r = requests.get(f"{BASE_SEM}/ssot/semantic/models/{MODEL_API_NAME}", headers=SF_HDRS)
if r.status_code == 200:
    requests.delete(f"{BASE_SEM}/ssot/semantic/models/{MODEL_API_NAME}", headers=SF_HDRS).raise_for_status()
    ok(f"Deleted existing model: {MODEL_API_NAME}")

model_payload = {
    "apiName":     MODEL_API_NAME,
    "label":       f"{BANK_NAME} — {USE_CASE}",
    "description": f"Wealth management analytics for {BANK_NAME}. Tracks AUM, client churn, wallet share, and advisor performance.",
    "app":         workspace_name,
    "categories":  [],
    "dataspace":   "default",
    "agentEnabled": True,
    "semanticDataObjects": [
        {
            "label":          "Client Activity",
            "description":    "Monthly client activity snapshot. One row per client per month. Tracks AUM balances, net new assets, revenue, wallet share, and churn events.",
            "dataObjectName": FACT_DLO,
            "dataObjectType": "Dlo",
            "shouldIncludeAllFields": False,
            "semanticDimensions": [
                {"dataObjectFieldName": "date__c", "label": "Date", "description": "First day of the reporting month.",
                 "dataType": "Date", "geoRole": None, "sortOrder": "Ascending", "displayCategory": "Continuous", "isVisible": True},
                {"dataObjectFieldName": "month_name__c", "label": "Month Name", "description": "Name of the month (e.g., January).",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "quarter__c", "label": "Quarter", "description": "Calendar quarter (1-4).",
                 "dataType": "Number", "geoRole": None, "sortOrder": "Ascending", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "year__c", "label": "Year", "description": "Calendar year.",
                 "dataType": "Number", "geoRole": None, "sortOrder": "Ascending", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "client_id__c", "label": "Client ID", "description": "Unique client identifier. Use to link to client dimension table.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": False},
                {"dataObjectFieldName": "advisor_id__c", "label": "Advisor ID", "description": "Unique advisor identifier. Use to link to advisor dimension table.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": False},
                {"dataObjectFieldName": "segment__c", "label": "Client Segment", "description": "Client wealth segment: Mass Affluent (under $1M), High Net Worth ($1M-$5M), or Ultra High Net Worth (over $5M).",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "tier__c", "label": "Client Tier", "description": "Service tier: Bronze, Silver, Gold, or Platinum. Reflects relationship depth and fee structure.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "region__c", "label": "Region", "description": "Geographic region where the client relationship is managed.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
            ],
            "semanticMeasurements": [
                {"dataObjectFieldName": "aum__c", "label": "AUM Balance", "description": "Assets under management as of month-end. Point-in-time snapshot balance.",
                 "dataType": "Number", "decimalPlace": 2, "aggregationType": "None", "directionality": "Up",
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
                {"dataObjectFieldName": "net_new_assets__c", "label": "Net New Assets", "description": "Net inflows (deposits minus withdrawals) for the month. Measures organic growth and client engagement.",
                 "dataType": "Number", "decimalPlace": 2, "aggregationType": "None", "directionality": "Up",
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
                {"dataObjectFieldName": "revenue__c", "label": "Monthly Revenue", "description": "Fee revenue generated from this client in the given month. Calculated as AUM times fee rate.",
                 "dataType": "Number", "decimalPlace": 2, "aggregationType": "None", "directionality": "Up",
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
                {"dataObjectFieldName": "wallet_share__c", "label": "Wallet Share", "description": "Percentage of client's total investable assets held at this firm. Measured as a decimal (0.45 = 45%). Higher values indicate stronger client relationships.",
                 "dataType": "Number", "decimalPlace": 4, "aggregationType": "None", "directionality": "Up",
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
                {"dataObjectFieldName": "churn_flag__c", "label": "Churn Flag", "description": "Binary indicator: 1 if the client churned this month, 0 otherwise. Use to calculate churn rate.",
                 "dataType": "Number", "decimalPlace": 4, "aggregationType": "None", "directionality": "Down",
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
            ],
        },
        {
            "label":          "Clients",
            "description":    "Client master dimension table. One row per client. Contains client name, segment, tier, region, and onboarding details.",
            "dataObjectName": CLI_DLO,
            "dataObjectType": "Dlo",
            "shouldIncludeAllFields": False,
            "semanticDimensions": [
                {"dataObjectFieldName": "client_id__c", "label": "Client ID", "description": "Unique client identifier.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": False},
                {"dataObjectFieldName": "client_name__c", "label": "Client Name", "description": "Full name of the client. Use for identifying specific clients in reports and insights.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "Ascending", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "segment__c", "label": "Client Segment", "description": "Client wealth segment: Mass Affluent, High Net Worth, or Ultra High Net Worth.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "tier__c", "label": "Client Tier", "description": "Service tier: Bronze, Silver, Gold, or Platinum.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "region__c", "label": "Region", "description": "Geographic region.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "advisor_id__c", "label": "Advisor ID", "description": "Unique advisor identifier.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": False},
            ],
            "semanticMeasurements": [
                {"dataObjectFieldName": "onboarding_year__c", "label": "Onboarding Year", "description": "Year the client relationship began.",
                 "dataType": "Number", "decimalPlace": 0, "aggregationType": "None", "directionality": None,
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
            ],
        },
        {
            "label":          "Advisors",
            "description":    "Advisor master dimension table. One row per wealth advisor. Contains advisor name, region, tenure, and book size.",
            "dataObjectName": ADV_DLO,
            "dataObjectType": "Dlo",
            "shouldIncludeAllFields": False,
            "semanticDimensions": [
                {"dataObjectFieldName": "advisor_id__c", "label": "Advisor ID", "description": "Unique advisor identifier.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": False},
                {"dataObjectFieldName": "advisor_name__c", "label": "Advisor Name", "description": "Full name of the wealth advisor. Use for identifying specific advisors in performance reports.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "Ascending", "displayCategory": "Discrete", "isVisible": True},
                {"dataObjectFieldName": "region__c", "label": "Region", "description": "Geographic region where the advisor operates.",
                 "dataType": "Text", "geoRole": None, "sortOrder": "None", "displayCategory": "Discrete", "isVisible": True},
            ],
            "semanticMeasurements": [
                {"dataObjectFieldName": "tenure_years__c", "label": "Tenure (Years)", "description": "Number of years the advisor has been with the firm.",
                 "dataType": "Number", "decimalPlace": 0, "aggregationType": "None", "directionality": None,
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
                {"dataObjectFieldName": "book_size__c", "label": "Book Size", "description": "Number of client relationships the advisor manages.",
                 "dataType": "Number", "decimalPlace": 0, "aggregationType": "None", "directionality": None,
                 "displayCategory": "Continuous", "sortOrder": "Ascending", "isVisible": True, "shouldTreatNullsAsZeros": False},
            ],
        },
    ],
    "semanticRelationships":          [],
    "semanticCalculatedMeasurements": [],
    "semanticCalculatedDimensions":   [],
    "semanticLogicalTables":          [],
    "semanticMetrics":                [],
}

resp = requests.post(f"{BASE_SEM}/ssot/semantic/models", headers=SF_HDRS, json=model_payload)
if not resp.ok: die("Model creation failed", resp)
model_data     = resp.json()
model_api_name = model_data["apiName"]
model_id       = model_data["id"]
sdo_api_names  = {sdo["label"]: sdo["apiName"] for sdo in model_data["semanticDataObjects"]}
ok(f"Model created: {model_api_name}")

# Get field apiNames
r = requests.get(f"{BASE_SEM}/ssot/semantic/models/{model_api_name}",
                 headers=SF_HDRS, params={"includeModelContent": True})
r.raise_for_status()
full_model = r.json()

field_api = {}
for sdo in full_model.get("semanticDataObjects", []):
    sdo_key = sdo["apiName"]
    field_api[sdo_key] = {}
    for f in sdo.get("semanticMeasurements", []) + sdo.get("semanticDimensions", []):
        field_api[sdo_key][f["dataObjectFieldName"]] = f["apiName"]

def fld(sdo_key, dlo_field):
    name = field_api.get(sdo_key, {}).get(dlo_field)
    if not name:
        raise ValueError(f"SDM field not found: {sdo_key}.{dlo_field}")
    return name

fact_sdo = sdo_api_names["Client Activity"]
cli_sdo  = sdo_api_names["Clients"]
adv_sdo  = sdo_api_names["Advisors"]

ok(f"SDO API names: {list(sdo_api_names.values())}")

# Relationships
resp = requests.post(
    f"{BASE_SEM}/ssot/semantic/models/{model_api_name}/relationships",
    headers=SF_HDRS,
    json={
        "leftSemanticDefinitionApiName":  fact_sdo,
        "rightSemanticDefinitionApiName": cli_sdo,
        "joinType": "Auto",
        "criteria": [{
            "joinOperator":             "EqualsIgnoreCase",
            "leftFieldType":            "TableField",
            "leftSemanticFieldApiName":  fld(fact_sdo, "client_id__c"),
            "rightFieldType":           "TableField",
            "rightSemanticFieldApiName": fld(cli_sdo, "client_id__c"),
        }]
    },
)
if not resp.ok: die("Relationship 1 failed", resp)
ok("Relationship: Fact → Dim_Client")

resp = requests.post(
    f"{BASE_SEM}/ssot/semantic/models/{model_api_name}/relationships",
    headers=SF_HDRS,
    json={
        "leftSemanticDefinitionApiName":  fact_sdo,
        "rightSemanticDefinitionApiName": adv_sdo,
        "joinType": "Auto",
        "criteria": [{
            "joinOperator":             "EqualsIgnoreCase",
            "leftFieldType":            "TableField",
            "leftSemanticFieldApiName":  fld(fact_sdo, "advisor_id__c"),
            "rightFieldType":           "TableField",
            "rightSemanticFieldApiName": fld(adv_sdo, "advisor_id__c"),
        }]
    },
)
if not resp.ok: die("Relationship 2 failed", resp)
ok("Relationship: Fact → Dim_Advisor")

# ── PHASE 8: Calculated fields + metrics ──────────────────────────────────────
phase(8, "Adding calculated fields + metrics")

# Date dimension (date-shift)
date_shift_expr = (
    f"DATEADD('day', "
    f"DATEDIFF('day', {{MAX([{fact_sdo}].[{fld(fact_sdo, 'date__c')}])}}, "
    f"DATETRUNC('month', TODAY())), "
    f"[{fact_sdo}].[{fld(fact_sdo, 'date__c')}])"
)

calc_dimensions = [{
    "apiName":         "Activity_Date_clc",
    "label":           "Activity Date",
    "description":     "Primary time dimension for all metrics. Dates are dynamically shifted so the most recent data always aligns with the current month.",
    "expression":      date_shift_expr,
    "dataType":        "Date",
    "displayCategory": "Discrete",
    "level":           "Row",
    "isVisible":       True,
    "sortOrder":       "None",
}]

for dim in calc_dimensions:
    resp = requests.post(
        f"{BASE_SEM}/ssot/semantic/models/{model_api_name}/calculated-dimensions",
        headers=SF_HDRS, json=dim,
    )
    if not resp.ok: die(f"Calc dimension '{dim['label']}' failed", resp)
    ok(f"Calc dimension: {dim['apiName']}")

# Calculated measurements
aum_lod_expr = f"if [{fact_sdo}].[{fld(fact_sdo, 'date__c')}] = {{EXCLUDE :max([{fact_sdo}].[{fld(fact_sdo, 'date__c')}])}} then [{fact_sdo}].[{fld(fact_sdo, 'aum__c')}] end"
client_count_lod_expr = f"if [{fact_sdo}].[{fld(fact_sdo, 'date__c')}] = {{EXCLUDE :max([{fact_sdo}].[{fld(fact_sdo, 'date__c')}])}} then 1 end"

calc_measurements = [
    {
        "apiName":         "Total_AUM_clc",
        "label":           "Total AUM",
        "description":     "Total assets under management as of the most recent month-end. Point-in-time balance metric.",
        "expression":      aum_lod_expr,
        "aggregationType": "Sum",
        "dataType":        "Currency",
        "decimalPlace":    0,
        "directionality":  "Up",
        "displayCategory": "Continuous",
        "level":           "Row",
        "isVisible":       True,
        "shouldTreatNullsAsZeros": False,
        "sortOrder":       "Ascending",
        "sentiment":       "SentimentTypeUpIsGood",
    },
    {
        "apiName":         "Active_Client_Count_clc",
        "label":           "Active Client Count",
        "description":     "Number of active clients as of the most recent month-end. Point-in-time count metric.",
        "expression":      client_count_lod_expr,
        "aggregationType": "Sum",
        "dataType":        "Number",
        "decimalPlace":    0,
        "directionality":  "Up",
        "displayCategory": "Continuous",
        "level":           "Row",
        "isVisible":       True,
        "shouldTreatNullsAsZeros": False,
        "sortOrder":       "Ascending",
        "sentiment":       "SentimentTypeUpIsGood",
    },
    {
        "apiName":         "Total_Net_New_Assets_clc",
        "label":           "Net New Assets",
        "description":     "Total net inflows (deposits minus withdrawals) in a given period. Measures organic growth and client engagement.",
        "expression":      f"[{fact_sdo}].[{fld(fact_sdo, 'net_new_assets__c')}]",
        "aggregationType": "Sum",
        "dataType":        "Currency",
        "decimalPlace":    0,
        "directionality":  "Up",
        "displayCategory": "Continuous",
        "level":           "Row",
        "isVisible":       True,
        "shouldTreatNullsAsZeros": False,
        "sortOrder":       "Ascending",
        "sentiment":       "SentimentTypeUpIsGood",
    },
    {
        "apiName":         "Churn_Rate_clc",
        "label":           "Client Churn Rate",
        "description":     "Percentage of clients who churned (closed accounts) in a given period. Calculated as churned clients divided by active clients.",
        "expression":      f"AVG([{fact_sdo}].[{fld(fact_sdo, 'churn_flag__c')}])",
        "aggregationType": "UserAgg",
        "dataType":        "Percentage",
        "decimalPlace":    2,
        "directionality":  "Down",
        "displayCategory": "Continuous",
        "level":           "AggregateFunction",
        "isVisible":       True,
        "shouldTreatNullsAsZeros": False,
        "sortOrder":       "Ascending",
        "sentiment":       "SentimentTypeUpIsBad",
    },
    {
        "apiName":         "Avg_Wallet_Share_clc",
        "label":           "Wallet Share",
        "description":     "Average percentage of client total wealth held at this firm. Higher values indicate stronger client relationships and retention.",
        "expression":      f"AVG([{fact_sdo}].[{fld(fact_sdo, 'wallet_share__c')}])",
        "aggregationType": "UserAgg",
        "dataType":        "Percentage",
        "decimalPlace":    1,
        "directionality":  "Up",
        "displayCategory": "Continuous",
        "level":           "AggregateFunction",
        "isVisible":       True,
        "shouldTreatNullsAsZeros": False,
        "sortOrder":       "Ascending",
        "sentiment":       "SentimentTypeUpIsGood",
    },
    {
        "apiName":         "Revenue_Per_Client_clc",
        "label":           "Revenue per Client",
        "description":     "Average monthly revenue generated per client. Calculated as total revenue divided by active client count.",
        "expression":      f"SUM([{fact_sdo}].[{fld(fact_sdo, 'revenue__c')}]) / COUNTD([{fact_sdo}].[{fld(fact_sdo, 'client_id__c')}])",
        "aggregationType": "UserAgg",
        "dataType":        "Currency",
        "decimalPlace":    0,
        "directionality":  "Up",
        "displayCategory": "Continuous",
        "level":           "AggregateFunction",
        "isVisible":       True,
        "shouldTreatNullsAsZeros": False,
        "sortOrder":       "Ascending",
        "sentiment":       "SentimentTypeUpIsGood",
    },
]

for calc in calc_measurements:
    resp = requests.post(
        f"{BASE_SEM}/ssot/semantic/models/{model_api_name}/calculated-measurements",
        headers=SF_HDRS, json=calc,
    )
    if not resp.ok: die(f"Calc measurement '{calc['label']}' failed", resp)
    ok(f"Calc measurement: {calc['apiName']}")

# Semantic Metrics
def dim_ref(sdo, dlo_field):
    return {"tableFieldReference": {"fieldApiName": fld(sdo, dlo_field), "tableApiName": sdo}}

def all_insight_types():
    return [{"enabled": True, "type": t} for t in [
        "TopContributors", "ComparisonToExpectedRangeAlert", "TrendChangeAlert",
        "BottomContributors", "TopDrivers", "TopDetractors", "CurrentTrend", "OutlierDetection",
    ]]

client_name_ref = dim_ref(cli_sdo, "client_name__c")
advisor_name_ref = dim_ref(adv_sdo, "advisor_name__c")

metric_dims_full = [
    dim_ref(fact_sdo, "segment__c"),
    dim_ref(fact_sdo, "tier__c"),
    dim_ref(fact_sdo, "region__c"),
    dim_ref(cli_sdo, "client_name__c"),
    dim_ref(adv_sdo, "advisor_name__c"),
]

insights_dims_shared = [
    dim_ref(fact_sdo, "segment__c"),
    dim_ref(fact_sdo, "region__c"),
    advisor_name_ref,
]

metrics = [
    {
        "apiName":     "total_aum_mtc",
        "label":       "Total AUM",
        "description": "Total assets under management as of month-end. Rising values indicate growing client balances and successful asset retention.",
        "measurementReference":   {"calculatedFieldApiName": "Total_AUM_clc"},
        "timeDimensionReference": {"calculatedFieldApiName": "Activity_Date_clc"},
        "aggregationType": "Sum",
        "isCumulative":    False,
        "timeGrains":      ["Month", "Quarter", "Year"],
        "additionalDimensions": metric_dims_full,
        "insightsSettings": {
            "identifyingDimension": {"identifierDimensionReference": advisor_name_ref},
            "insightTypes": all_insight_types(),
            "insightsDimensionsReferences": insights_dims_shared,
            "singularNoun": "dollar",
            "pluralNoun":   "dollars",
            "sentiment":    "SentimentTypeUpIsGood",
        },
    },
    {
        "apiName":     "active_client_count_mtc",
        "label":       "Active Client Count",
        "description": "Number of active clients as of month-end. Declining counts indicate churn risk or retention challenges.",
        "measurementReference":   {"calculatedFieldApiName": "Active_Client_Count_clc"},
        "timeDimensionReference": {"calculatedFieldApiName": "Activity_Date_clc"},
        "aggregationType": "Sum",
        "isCumulative":    False,
        "timeGrains":      ["Month", "Quarter", "Year"],
        "additionalDimensions": metric_dims_full,
        "insightsSettings": {
            "identifyingDimension": {"identifierDimensionReference": advisor_name_ref},
            "insightTypes": all_insight_types(),
            "insightsDimensionsReferences": insights_dims_shared,
            "singularNoun": "client",
            "pluralNoun":   "clients",
            "sentiment":    "SentimentTypeUpIsGood",
        },
    },
    {
        "apiName":     "net_new_assets_mtc",
        "label":       "Net New Assets",
        "description": "Net inflows (deposits minus withdrawals). Positive values indicate growing client engagement. Declining values suggest clients are reducing exposure.",
        "measurementReference":   {"calculatedFieldApiName": "Total_Net_New_Assets_clc"},
        "timeDimensionReference": {"calculatedFieldApiName": "Activity_Date_clc"},
        "aggregationType": "Sum",
        "isCumulative":    False,
        "timeGrains":      ["Month", "Quarter", "Year"],
        "additionalDimensions": metric_dims_full,
        "insightsSettings": {
            "identifyingDimension": {"identifierDimensionReference": advisor_name_ref},
            "insightTypes": all_insight_types(),
            "insightsDimensionsReferences": insights_dims_shared,
            "singularNoun": "dollar",
            "pluralNoun":   "dollars",
            "sentiment":    "SentimentTypeUpIsGood",
        },
    },
    {
        "apiName":     "churn_rate_mtc",
        "label":       "Client Churn Rate",
        "description": "Percentage of clients who churned. Rising churn indicates dissatisfaction, poor service quality, or competitive losses.",
        "measurementReference":   {"calculatedFieldApiName": "Churn_Rate_clc"},
        "timeDimensionReference": {"calculatedFieldApiName": "Activity_Date_clc"},
        "aggregationType": "UserAgg",
        "isCumulative":    False,
        "timeGrains":      ["Month", "Quarter", "Year"],
        "additionalDimensions": metric_dims_full,
        "insightsSettings": {
            "identifyingDimension": {"identifierDimensionReference": client_name_ref},  # Client-level metric
            "insightTypes": all_insight_types(),
            "insightsDimensionsReferences": [
                client_name_ref,  # Must include identifying dimension
                dim_ref(fact_sdo, "segment__c"),
                dim_ref(fact_sdo, "region__c"),
            ],
            "singularNoun": "basis point",
            "pluralNoun":   "basis points",
            "sentiment":    "SentimentTypeUpIsBad",
        },
    },
    {
        "apiName":     "wallet_share_mtc",
        "label":       "Wallet Share",
        "description": "Average percentage of client total wealth held at this firm. Declining wallet share indicates clients are diversifying away from the firm.",
        "measurementReference":   {"calculatedFieldApiName": "Avg_Wallet_Share_clc"},
        "timeDimensionReference": {"calculatedFieldApiName": "Activity_Date_clc"},
        "aggregationType": "UserAgg",
        "isCumulative":    False,
        "timeGrains":      ["Month", "Quarter", "Year"],
        "additionalDimensions": metric_dims_full,
        "insightsSettings": {
            "identifyingDimension": {"identifierDimensionReference": client_name_ref},  # Client-level metric
            "insightTypes": all_insight_types(),
            "insightsDimensionsReferences": [
                client_name_ref,  # Must include identifying dimension
                dim_ref(fact_sdo, "segment__c"),
                dim_ref(fact_sdo, "region__c"),
            ],
            "singularNoun": "basis point",
            "pluralNoun":   "basis points",
            "sentiment":    "SentimentTypeUpIsGood",
        },
    },
    {
        "apiName":     "revenue_per_client_mtc",
        "label":       "Revenue per Client",
        "description": "Average monthly revenue per active client. Tracks monetization effectiveness and fee realization per relationship.",
        "measurementReference":   {"calculatedFieldApiName": "Revenue_Per_Client_clc"},
        "timeDimensionReference": {"calculatedFieldApiName": "Activity_Date_clc"},
        "aggregationType": "UserAgg",
        "isCumulative":    False,
        "timeGrains":      ["Month", "Quarter", "Year"],
        "additionalDimensions": metric_dims_full,
        "insightsSettings": {
            "identifyingDimension": {"identifierDimensionReference": advisor_name_ref},
            "insightTypes": all_insight_types(),
            "insightsDimensionsReferences": insights_dims_shared,
            "singularNoun": "dollar",
            "pluralNoun":   "dollars",
            "sentiment":    "SentimentTypeUpIsGood",
        },
    },
]

for metric in metrics:
    resp = requests.post(
        f"{BASE_SEM}/ssot/semantic/models/{model_api_name}/metrics",
        headers=SF_HDRS, json=metric,
    )
    if not resp.ok: die(f"Metric '{metric['label']}' failed", resp)
    ok(f"Metric: {metric['apiName']}")

# Get metric IDs
r = requests.get(f"{BASE_SEM}/ssot/semantic/models/{model_api_name}/metrics", headers=SF_HDRS)
metric_ids = {m["label"]: m["id"] for m in r.json().get("metrics", [])}
ok(f"Retrieved {len(metric_ids)} metric IDs")

# Business preferences
BUSINESS_PREFERENCES = "\n\n".join([
    "# When users ask about AUM or assets under management, they mean the point-in-time balance as of the most recent month-end, not a sum across time",
    "# Client Count refers to the number of active client relationships as of month-end, not cumulative or historical counts",
    "# When users ask about 'churn' or 'attrition', they mean the Client Churn Rate metric, which measures the percentage of clients who closed accounts",
    "# Wallet Share measures the percentage of a client's total investable assets held at Acme Financial. Values below 30% indicate weak relationship depth",
    "# High Net Worth (HNW) refers to clients with $1M to $5M in assets. Ultra High Net Worth (UHNW) clients have over $5M. Mass Affluent clients have under $1M",
    "# When users ask about 'top advisors' or 'best performers', rank by Total AUM descending for the most recent quarter",
    "# Net New Assets measures organic growth from client deposits and withdrawals. Negative values indicate clients are reducing their holdings",
    "# When a user asks about trends without specifying a time period, compare the most recent 3 months to the prior 3 months",
])

resp = requests.patch(
    f"{BASE_SEM}/ssot/semantic/models/{model_api_name}",
    headers=SF_HDRS,
    json={"businessPreferences": BUSINESS_PREFERENCES},
)
if resp.ok:
    ok("Business preferences applied")
else:
    info(f"Business preferences (non-fatal): {resp.status_code}")

# Validate
resp = requests.get(f"{BASE_SEM}/ssot/semantic/models/{model_api_name}/validate", headers=SF_HDRS)
if resp.ok:
    ok(f"SDM validation: isValid={resp.json().get('isValid')}")

# Link SDM to workspace
resp = requests.post(
    f"{BASE_SEM}/tableau/workspaces/{workspace_name}/assets",
    headers=SF_HDRS,
    json={"assetId": model_id, "assetType": "SemanticModel", "assetUsageType": "Referenced"},
)
if resp.status_code == 201:
    ok(f"SDM linked to workspace")

# Populate metadata
METRICS_META = [
    {"name": "Total AUM", "type": "Snapped", "concierge_note": "Ask 'current AUM' or 'AUM this month'"},
    {"name": "Active Client Count", "type": "Snapped", "concierge_note": "Ask 'current client count'"},
    {"name": "Net New Assets", "type": "Flow", "concierge_note": "Any time period works"},
    {"name": "Client Churn Rate", "type": "Rate", "concierge_note": "Compare periods"},
    {"name": "Wallet Share", "type": "Rate", "concierge_note": "Use 'current' or compare periods"},
    {"name": "Revenue per Client", "type": "Rate", "concierge_note": "Any time period works"},
]

CONCIERGE_QUESTIONS = [
    "Which advisors have the highest churn rate this quarter?",
    "Show me AUM by client segment for the last 6 months",
    "What is the average wallet share for High Net Worth clients?",
    "Compare churn rate between regions",
    "Which clients have declining wallet share?",
    "Show me net new assets by advisor this year",
    "What is the revenue per client trend?",
    "Which segment has the lowest AUM growth?",
    "Which advisors are underperforming in client retention?",
    "Show me the top 5 clients by AUM",
]

# ── PHASE 9: Create visualizations ────────────────────────────────────────────
phase(9, "Creating visualizations")

# Style constants
VIZ_FONTS = {"actionableHeaders": {"color": "#0250D9", "size": 13},
             "axisTickLabels": {"color": "#2E2E2E", "size": 13},
             "fieldLabels": {"color": "#2E2E2E", "size": 13},
             "headers": {"color": "#2E2E2E", "size": 13},
             "legendLabels": {"color": "#2E2E2E", "size": 13},
             "markLabels": {"color": "#2E2E2E", "size": 13},
             "marks": {"color": "#2E2E2E", "size": 13}}
VIZ_LINES = {"axisLine": {"color": "#C9C9C9"}, "fieldLabelDividerLine": {"color": "#C9C9C9"},
             "separatorLine": {"color": "#C9C9C9"}, "zeroLine": {"color": "#C9C9C9"}}
VIZ_SHADING = {"backgroundColor": "#FFFFFF", "banding": {"rows": {"color": "#E5E5E5"}}}

def calc_measure(field_name, label=None, function="Sum"):
    f = {"type": "Field", "fieldName": field_name, "function": function,
         "role": "Measure", "displayCategory": "Continuous"}
    if label: f["label"] = label
    return f

def calc_dim(field_name, label=None, is_date=False):
    f = {"type": "Field", "fieldName": field_name, "role": "Dimension",
         "displayCategory": "Continuous" if is_date else "Discrete"}
    if label: f["label"] = label
    return f

def raw_dim(field_name, object_name, label=None):
    f = {"type": "Field", "fieldName": field_name, "objectName": object_name,
         "role": "Dimension", "displayCategory": "Discrete"}
    if label: f["label"] = label
    return f

def raw_measure(field_name, object_name, func="Sum", label=None):
    f = {"type": "Field", "fieldName": field_name, "objectName": object_name,
         "function": func, "role": "Measure", "displayCategory": "Continuous"}
    if label: f["label"] = label
    return f

def axis_number(field_key, title="", decimals=2):
    return {field_key: {"isVisible": True, "isZeroLineVisible": True,
                        "range": {"includeZero": True, "type": "Auto"},
                        "scale": {"format": {"numberFormatInfo": {"decimalPlaces": decimals, "displayUnits": "Auto",
                                                                  "includeThousandSeparator": True, "negativeValuesFormat": "Auto",
                                                                  "prefix": "", "suffix": "", "type": "NumberShort"}}},
                        "ticks": {"majorTicks": {"type": "Auto"}, "minorTicks": {"type": "Auto"}},
                        "titleText": title}}

def axis_date(field_key):
    return {field_key: {"isVisible": True, "isZeroLineVisible": False,
                        "range": {"includeZero": False, "type": "Auto"},
                        "scale": {"format": {"dateTemplate": ""}},
                        "ticks": {"majorTicks": {"type": "Auto"}, "minorTicks": {"type": "Auto"}}}}

def pane_format(field_key, decimals=2, fmt_type="Number"):
    return {field_key: {"defaults": {"format": {"numberFormatInfo": {"decimalPlaces": decimals, "displayUnits": "Auto",
                                                                      "includeThousandSeparator": True, "negativeValuesFormat": "Auto",
                                                                      "prefix": "", "suffix": "", "type": fmt_type}}}}}

def build_viz_style(axis_dict, pane_dict, reverse_range=False, dim_row_keys=None):
    fields_headers = {k: {"hiddenValues": [], "isVisible": True, "showMissingValues": False}
                      for k in (dim_row_keys or [])}
    return {
        "allHeaders": {"columns": {"mergeRepeatedCells": True, "showIndex": False},
                       "fields": fields_headers,
                       "rows": {"mergeRepeatedCells": True, "showIndex": False}},
        "axis": axis_dict,
        "fieldLabels": {"columns": {"showDividerLine": False, "showLabels": True},
                        "rows": {"showDividerLine": False, "showLabels": True}},
        "fit": "Standard",
        "fonts": VIZ_FONTS,
        "lines": VIZ_LINES,
        "marks": {"ALL": {"color": {"color": ""}, "isAutomaticSize": False,
                          "isStackingAxisCentered": False,
                          "label": {"canOverlapLabels": False, "marksToLabel": {"type": "All"}, "showMarkLabels": False},
                          "range": {"reverse": reverse_range},
                          "size": {"isAutomatic": False, "type": "Pixel", "value": 4}}},
        "panes": pane_dict,
        "referenceLines": {},
        "shading": VIZ_SHADING,
        "showDataPlaceholder": False,
        "title": {"isVisible": True},
    }

def create_visualization(label, name, sdm_name, workspace_name,
                         fields_dict, rows, columns,
                         mark_type="Bar", mark_auto=False,
                         color_encoding=None, stacked=False, style=None):
    encodings = [{"fieldKey": color_encoding, "type": "Color"}] if color_encoding else []
    payload = {
        "label": label, "name": name, "description": f"Auto-generated: {label}",
        "dataSource": {"name": sdm_name, "type": "SemanticModel"},
        "workspace":  {"name": workspace_name},
        "fields":     fields_dict,
        "interactions": [],
        "view": {"label": f"{label} View", "name": f"{name}_view",
                 "viewSpecification": {"filters": [], "sortOrders": {"columns": [], "fields": {}, "rows": []}}},
        "visualSpecification": {
            "columns": columns, "forecasts": {},
            "legends": ({color_encoding: {"isVisible": True, "position": "Right", "title": {"isVisible": True}}} if color_encoding else {}),
            "marks": {"ALL": {"encodings": encodings, "isAutomatic": mark_auto,
                              "stack": {"isAutomatic": stacked, "isStacked": stacked}, "type": mark_type}},
            "measureValues": [], "mode": "Visualization",
            "referenceLines": {}, "rows": rows, "style": style or {},
        },
    }
    resp = requests.post(f"{BASE_VIZ}/tableau/visualizations", headers=SF_HDRS, json=payload)
    if resp.ok:
        result = resp.json()
        ok(f"Visualization: {label}")
        return result
    else:
        info(f"Viz '{label}': {resp.text[:300]}")
        return None

# Create visualizations
viz_aum_trend = create_visualization(
    label="AUM Trend", name=f"{model_api_name}_aum_trend",
    sdm_name=model_api_name, workspace_name=workspace_name,
    fields_dict={"F1": calc_measure("Total_AUM_clc", "Total AUM"),
                 "F2": calc_dim("Activity_Date_clc", "Month", is_date=True)},
    rows=["F1"], columns=["F2"], mark_type="Line",
    style=build_viz_style(axis_dict={**axis_number("F1", "AUM", 0), **axis_date("F2")},
                          pane_dict=pane_format("F1", decimals=0, fmt_type="Currency"), reverse_range=False),
)

viz_churn_segment = create_visualization(
    label="Churn Rate by Segment", name=f"{model_api_name}_churn_segment",
    sdm_name=model_api_name, workspace_name=workspace_name,
    fields_dict={"F1": raw_measure(fld(fact_sdo, "churn_flag__c"), fact_sdo, func="Avg", label="Churn Rate"),
                 "F2": raw_dim(fld(fact_sdo, "segment__c"), fact_sdo, "Segment")},
    rows=["F2"], columns=["F1"], mark_type="Bar",
    style=build_viz_style(axis_dict=axis_number("F1", "Churn Rate", 2),
                          pane_dict=pane_format("F1", decimals=2, fmt_type="Number"),
                          reverse_range=True, dim_row_keys=["F2"]),
)

viz_wallet_share = create_visualization(
    label="Wallet Share by Region", name=f"{model_api_name}_wallet_region",
    sdm_name=model_api_name, workspace_name=workspace_name,
    fields_dict={"F1": raw_measure(fld(fact_sdo, "wallet_share__c"), fact_sdo, func="Avg", label="Wallet Share"),
                 "F2": raw_dim(fld(fact_sdo, "region__c"), fact_sdo, "Region")},
    rows=["F2"], columns=["F1"], mark_type="Bar",
    style=build_viz_style(axis_dict=axis_number("F1", "Wallet Share", 1),
                          pane_dict=pane_format("F1", decimals=1, fmt_type="Number"),
                          reverse_range=True, dim_row_keys=["F2"]),
)

viz_nna_trend = create_visualization(
    label="Net New Assets Trend", name=f"{model_api_name}_nna_trend",
    sdm_name=model_api_name, workspace_name=workspace_name,
    fields_dict={"F1": calc_measure("Total_Net_New_Assets_clc", "Net New Assets"),
                 "F2": calc_dim("Activity_Date_clc", "Month", is_date=True)},
    rows=["F1"], columns=["F2"], mark_type="Line",
    style=build_viz_style(axis_dict={**axis_number("F1", "Net New Assets", 0), **axis_date("F2")},
                          pane_dict=pane_format("F1", decimals=0, fmt_type="Currency"), reverse_range=False),
)

VIZ_META = [
    {"label": "AUM Trend", "type": "Line", "talking_points": ["Shows declining AUM in recent months", "HNW segment drives the decline"]},
    {"label": "Churn Rate by Segment", "type": "Bar", "talking_points": ["HNW churn spiked from 2% to 8%", "Other segments stable"]},
    {"label": "Wallet Share by Region", "type": "Bar", "talking_points": ["All regions affected", "Northeast shows steepest decline"]},
    {"label": "Net New Assets Trend", "type": "Line", "talking_points": ["Declining inflows", "Clients reducing exposure"]},
]

# ── PHASE 10: Build dashboard ─────────────────────────────────────────────────
phase(10, "Building dashboard")

_SLDS_BRAND    = "#0176D3"
_SLDS_SURFACE  = "#FFFFFF"
_SLDS_PAGE_BG  = "#F4F6F9"
_SLDS_BORDER   = "#DDDBDA"
_SLDS_RADIUS   = 4

CARD_STYLE   = {"backgroundColor": _SLDS_SURFACE, "borderColor": _SLDS_BORDER,
                "borderEdges": ["all"], "borderRadius": _SLDS_RADIUS, "borderWidth": 1}
FILTER_STYLE = {"backgroundColor": _SLDS_SURFACE, "borderColor": _SLDS_BORDER,
                "borderEdges": ["all"], "borderRadius": _SLDS_RADIUS, "borderWidth": 1}

def dash_metric(name, metric_api_name, metric_id, sdm_name, sdm_id, show_chart=True):
    return {"actions": [], "name": name, "type": "metric",
            "parameters": {"metricOption": {"layout": {"componentVisibility": {
                                "comparison": True, "insights": False, "details": True,
                                "title": True, "value": True, "chart": show_chart}},
                           "sdmApiName": sdm_name, "sdmId": sdm_id},
                           "receiveFilterSource": {"filterMode": "all", "widgetIds": []},
                           "widgetStyle": CARD_STYLE},
            "source": {"id": metric_id, "name": metric_api_name}}

def dash_viz(name, viz_api_name, viz_id):
    return {"actions": [], "name": name, "type": "visualization",
            "parameters": {"receiveFilterSource": {"filterMode": "all", "widgetIds": []},
                           "widgetStyle": CARD_STYLE},
            "source": {"id": viz_id, "name": viz_api_name}}

def dash_date_filter(name, label, calc_date_dim_api, sdm_name, sdm_id, default_days=90):
    return {"actions": [], "name": name, "type": "filter", "label": label,
            "initialValues": {"details": {"fieldName": calc_date_dim_api, "operator": "LastNDays", "values": [float(default_days)]}},
            "parameters": {"filterOption": {"dataType": "Date", "fieldName": calc_date_dim_api, "selectionType": "multiple"},
                           "isLabelHidden": False,
                           "receiveFilterSource": {"filterMode": "all", "widgetIds": []},
                           "viewType": "list", "widgetStyle": FILTER_STYLE},
            "source": {"id": sdm_id, "name": sdm_name}}

def dash_text(name, text, bold=True, size="24px", color="#181818"):
    return {"actions": [], "name": name, "type": "text",
            "parameters": {"conditionalFormattingRules": [],
                           "content": [{"attributes": {"bold": bold, "color": color, "size": size},
                                        "insert": text, "rules": []}, {"insert": "\n", "rules": []}],
                           "receiveFilterSource": {"filterMode": "all", "widgetIds": []}}}

def dash_pos(name, col, row, colspan, rowspan):
    return {"name": name, "column": col, "row": row, "colspan": colspan, "rowspan": rowspan}

widgets_dict = {}
page_cells   = []

# Title
widgets_dict["text_title"] = dash_text("text_title", f"{BANK_NAME} — Wealth Advisory Dashboard", bold=True, size="28px")
page_cells.append(dash_pos("text_title", 2, 1, 68, 2))

# Date filter
widgets_dict["filter_date"] = dash_date_filter("filter_date", "Date Range", "Activity_Date_clc", model_api_name, model_id, default_days=180)
page_cells.append(dash_pos("filter_date", 2, 3, 20, 2))

# Metrics row
widgets_dict["text_metrics"] = dash_text("text_metrics", "Key Metrics", bold=True, size="16px", color="#5c5c5c")
page_cells.append(dash_pos("text_metrics", 2, 6, 68, 1))

metrics_to_show = [
    ("metric_aum", "total_aum_mtc", metric_ids.get("Total AUM")),
    ("metric_clients", "active_client_count_mtc", metric_ids.get("Active Client Count")),
    ("metric_churn", "churn_rate_mtc", metric_ids.get("Client Churn Rate")),
    ("metric_wallet", "wallet_share_mtc", metric_ids.get("Wallet Share")),
]
metric_width = 17
for i, (mname, mapi, mid) in enumerate(metrics_to_show):
    if mid:
        widgets_dict[mname] = dash_metric(mname, mapi, mid, model_api_name, model_id)
        page_cells.append(dash_pos(mname, 2 + i * metric_width, 7, metric_width, 10))

# Visualizations section
widgets_dict["text_viz"] = dash_text("text_viz", "Trends & Analysis", bold=True, size="16px", color="#5c5c5c")
page_cells.append(dash_pos("text_viz", 2, 18, 68, 1))

viz_list = [
    ("viz_aum", viz_aum_trend, 2, 19, 34, 12),
    ("viz_churn", viz_churn_segment, 36, 19, 34, 12),
    ("viz_wallet", viz_wallet_share, 2, 31, 34, 12),
    ("viz_nna", viz_nna_trend, 36, 31, 34, 12),
]

for vname, viz_result, col, row, colspan, rowspan in viz_list:
    if viz_result:
        viz_api = viz_result.get("apiName") or viz_result.get("name")
        viz_id = viz_result.get("id")
        if viz_id:
            widgets_dict[vname] = dash_viz(vname, viz_api, viz_id)
            page_cells.append(dash_pos(vname, col, row, colspan, rowspan))

DASH_NAME = f"{WORKSPACE_NAME}_dashboard"
dash_payload = {
    "label": f"{BANK_NAME} — Wealth Advisory Overview",
    "name":  DASH_NAME,
    "description": f"Auto-generated dashboard for {BANK_NAME} {USE_CASE} demo.",
    "workspaceIdOrApiName": workspace_name,
    "style": {"widgetStyle": {"backgroundColor": _SLDS_PAGE_BG, "borderColor": _SLDS_BORDER,
                               "borderEdges": [], "borderRadius": 0, "borderWidth": 1}},
    "widgets": widgets_dict,
    "layouts": [{
        "name": "default", "columnCount": 72, "rowHeight": 16, "maxWidth": 1440,
        "pages": [{"name": str(uuid.uuid4()), "label": "Overview", "widgets": page_cells}],
        "style": {"backgroundColor": _SLDS_PAGE_BG, "cellSpacingX": 16, "cellSpacingY": 16, "gutterColor": _SLDS_PAGE_BG},
    }],
}

resp = requests.post(f"{BASE_VIZ}/tableau/dashboards", headers=SF_HDRS, json=dash_payload)
if resp.ok:
    ok(f"Dashboard created: {DASH_NAME}")
else:
    info(f"Dashboard (non-fatal): {resp.status_code} {resp.text[:300]}")

# ── PHASE 11: Validate + write demo guide ─────────────────────────────────────
phase(11, "Writing demo guide")

def build_demo_guide():
    today_str   = date.today().strftime("%B %d, %Y")
    metrics_rows = "\n".join(
        f"| {m['name']} | {m['type']} | {m.get('concierge_note', '')} |" for m in METRICS_META)
    metrics_table = "| Metric | Type | Concierge note |\n|---|---|---|\n" + metrics_rows

    viz_sections = []
    for i, v in enumerate(VIZ_META, 1):
        points = "\n".join(f"  - {p}" for p in v["talking_points"])
        viz_sections.append(f"**{i}. {v['label']}** ({v['type']})\n{points}")
    viz_walkthrough = "\n\n".join(viz_sections)

    q_lines = "\n".join(f'{i+1}. "{q}"' for i, q in enumerate(CONCIERGE_QUESTIONS))

    guide = f"""# {BANK_NAME} — {USE_CASE} Demo Guide

**Persona:** {PERSONA}
**Story:** {STORY}
**Signal onset:** 6 months ago, ramping to full effect today
**Built:** {today_str}

---

## Before You Demo

1. **Run the script** (if not already done): `python3 {SCRIPT_NAME}`
2. **Enable Analytics Agent Readiness**: Data 360 → Semantic Model → **{SDM_NAME}** → Settings → Analytics Agent Readiness → toggle ON
3. **Business Preferences** are applied automatically by the script
4. **Seed Q&A Calibration**: Data 360 → Semantic Model → {SDM_NAME} → Q&A Calibration → add questions below as Verified Questions

---

## Metrics in This Demo

{metrics_table}

---

## Suggested Demo Walk-Through

Open the **{workspace_name}** workspace in Tableau Next.

{viz_walkthrough}

**Switch to Concierge:**
> "Now let me show you what happens when your wealth advisor just types a question..."

---

## Concierge Questions to Ask Live

{q_lines}

**Bonus — semantic learning question (most impressive moment):**
> Ask "Which advisors are underperforming in retention?"
> Concierge: "How do you define underperforming?"
> You define it in natural language → Concierge creates a calculated field on the fly.

---

## Teardown

```
python3 next_teardown.py
```

Workspace: {workspace_name}
"""
    Path(DEMO_GUIDE).write_text(guide, encoding="utf-8")
    ok(f"Demo guide written: {DEMO_GUIDE}")

build_demo_guide()

# ── Done ──────────────────────────────────────────────────────────────────────
_total = int(_time.time() - _SCRIPT_START)
print(f"\n{'='*66}")
print(f"  ✅ DEMO BUILD COMPLETE — {BANK_NAME} — {USE_CASE}")
print(f"  Open: {sf_instance}/tableau/workspace/{workspace_name}")
print(f"  Guide: {DEMO_GUIDE}")
print(f"  Total: {_total//60}m {_total%60}s")
print(f"{'='*66}\n")
print("Concierge questions:")
for q in CONCIERGE_QUESTIONS:
    print(f'  • "{q}"')
print(f"\nTo tear down: python3 next_teardown.py  (workspace: {WORKSPACE_NAME})")

mac_notify("Tableau Demo Builder", f"{BANK_NAME} demo is ready!")

# Write to demo registry
_reg = os.path.join(_PROJECT_ROOT, "next_demos.json")
try:
    registry = json.loads(Path(_reg).read_text(encoding="utf-8")) if Path(_reg).exists() else []
    registry = [d for d in registry if d.get("workspace_name") != WORKSPACE_NAME]
    registry.append({"label": f"{BANK_NAME} — {USE_CASE}", "workspace_name": WORKSPACE_NAME,
                     "dc_prefix": bank_slug, "built_on": date.today().isoformat(), "script": SCRIPT_NAME})
    Path(_reg).write_text(json.dumps(registry, indent=2), encoding="utf-8")
except Exception:
    pass
