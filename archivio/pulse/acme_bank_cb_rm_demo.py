#!/usr/bin/env python3
"""
Acme Bank — Commercial Banking Relationship Manager Pulse Demo
Story: Small business loan originations declining due to rising interest rates
Signal: 6 months ago → today, 30% decline
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import os, sys, json, tempfile, zipfile, shutil
from datetime import date, timedelta, datetime
from pathlib import Path
import pandas as pd
import numpy as np
import tableauserverclient as TSC
from tableauhyperapi import HyperProcess, Connection, TableDefinition, SqlType, Inserter, CreateMode, TableName
import requests
import xml.etree.ElementTree as ET

# ── CONFIGURATION ──────────────────────────────────────────────────────────────
_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(_DIR)  # Go up one level to project root
CONFIG_FILE = os.path.join(ROOT_DIR, "tableau_config.json")

def load_credentials():
    if not os.path.exists(CONFIG_FILE):
        print("\n  No credentials found. Ask Claude to run setup.")
        sys.exit(1)
    with open(CONFIG_FILE, encoding="utf-8") as f:
        config = json.load(f)
    return config["server_url"], config["site_name"], "Claude Code", config["pat_secret"]

SERVER_URL, SITE_NAME, PAT_NAME, PAT_SECRET = load_credentials()

TODAY = date.today()
START_DATE = date(TODAY.year - 2, TODAY.month, 1)
SIGNAL_ONSET = -6  # months ago

COMPANY = "Acme Bank"
INDUSTRY = "FINS"
USE_CASE = "Commercial Banking"
GROUP_NAME = f"Pulse Demo | {INDUSTRY} | {USE_CASE}"
PROJECT_NAME = GROUP_NAME
HYPER_FILE = "acme_bank_commercial_banking.hyper"
DATASOURCE_NAME = "Acme Bank Commercial Banking"

print("\n" + "="*70)
print(f"  {COMPANY} — Commercial Banking RM Pulse Demo")
print(f"  Story: Small business loan originations declining (rising rates)")
print("="*70 + "\n")

# ── STEP 1: GENERATE DATA ──────────────────────────────────────────────────────
print("[1/10] Generating synthetic data...")

np.random.seed(42)

def signal_ramp(d, onset=SIGNAL_ONSET, duration=6):
    """Returns 0.0 at onset, ramping to 1.0 at current month"""
    mft = (d.year - TODAY.year) * 12 + (d.month - TODAY.month)
    if mft <= onset:
        return 0.0
    return min(1.0, (mft - onset) / duration)

# Dimensions
regions = ["Northeast", "Southeast", "Midwest", "West", "Southwest"]
industries = ["Retail", "Manufacturing", "Healthcare", "Technology", "Professional Services"]
experience_levels = ["Junior", "Mid-Level", "Senior", "Principal"]
rm_names = [f"RM {i:02d}" for i in range(1, 26)]

# Generate monthly rows
rows = []
for rm in rm_names:
    region = np.random.choice(regions)
    industry = np.random.choice(industries)
    exp_level = np.random.choice(experience_levels)

    # Base performance by experience
    exp_multiplier = {"Junior": 0.7, "Mid-Level": 1.0, "Senior": 1.3, "Principal": 1.6}[exp_level]

    current_date = START_DATE
    while current_date <= TODAY:
        ramp = signal_ramp(current_date)

        # Loan Originations (Flow) - declining by 30%
        base_originations = np.random.poisson(8 * exp_multiplier)
        originations = int(base_originations * (1 - 0.3 * ramp))

        # Approval Rate (Rate) - tightening from 75% to 60%
        approval_rate = 0.75 - (0.15 * ramp) + np.random.normal(0, 0.03)
        approval_rate = max(0.4, min(0.95, approval_rate))

        # Pipeline Value (Snapped) - declining by 25%
        base_pipeline = np.random.normal(2500000 * exp_multiplier, 400000)
        pipeline_value = base_pipeline * (1 - 0.25 * ramp)
        pipeline_value = max(500000, pipeline_value)

        # Average Loan Size (Rate) - declining slightly (10%)
        base_loan_size = np.random.normal(350000, 50000)
        avg_loan_size = base_loan_size * (1 - 0.1 * ramp)
        avg_loan_size = max(100000, avg_loan_size)

        # Client Satisfaction (Rate) - declining from 8.5 to 7.2
        client_satisfaction = 8.5 - (1.3 * ramp) + np.random.normal(0, 0.3)
        client_satisfaction = max(5.0, min(10.0, client_satisfaction))

        rows.append({
            "Date": current_date,
            "Month Key": int(current_date.strftime("%Y%m")),
            "Year": current_date.year,
            "Quarter": (current_date.month - 1) // 3 + 1,
            "Month": current_date.strftime("%B"),
            "RM Name": rm,
            "Region": region,
            "Industry Segment": industry,
            "Experience Level": exp_level,
            "Loan Originations": originations,
            "Approval Rate": approval_rate,
            "Pipeline Value": pipeline_value,
            "Average Loan Size": avg_loan_size,
            "Client Satisfaction": client_satisfaction
        })

        # Next month
        if current_date.month == 12:
            current_date = date(current_date.year + 1, 1, 1)
        else:
            current_date = date(current_date.year, current_date.month + 1, 1)

df = pd.DataFrame(rows)
print(f"  ✅ Generated {len(df)} rows ({len(rm_names)} RMs × {len(df) // len(rm_names)} months)")

# ── STEP 2: WRITE HYPER FILE ──────────────────────────────────────────────────
print("[2/10] Writing Hyper file...")

TABLE_DEF = TableDefinition(
    table_name=TableName("Extract", "Extract"),
    columns=[
        TableDefinition.Column("Date", SqlType.date()),
        TableDefinition.Column("Month Key", SqlType.int()),
        TableDefinition.Column("Year", SqlType.int()),
        TableDefinition.Column("Quarter", SqlType.int()),
        TableDefinition.Column("Month", SqlType.text()),
        TableDefinition.Column("RM Name", SqlType.text()),
        TableDefinition.Column("Region", SqlType.text()),
        TableDefinition.Column("Industry Segment", SqlType.text()),
        TableDefinition.Column("Experience Level", SqlType.text()),
        TableDefinition.Column("Loan Originations", SqlType.int()),
        TableDefinition.Column("Approval Rate", SqlType.double()),
        TableDefinition.Column("Pipeline Value", SqlType.double()),
        TableDefinition.Column("Average Loan Size", SqlType.double()),
        TableDefinition.Column("Client Satisfaction", SqlType.double())
    ]
)

hyper_path = os.path.join(_DIR, HYPER_FILE)
with HyperProcess(telemetry='off') as hyper:
    with Connection(hyper.endpoint, hyper_path, CreateMode.CREATE_AND_REPLACE) as conn:
        conn.catalog.create_schema('Extract')
        conn.catalog.create_table(TABLE_DEF)

        col_names = [c.name.unescaped for c in TABLE_DEF.columns]
        with Inserter(conn, TABLE_DEF) as inserter:
            inserter.add_rows(df[col_names].values.tolist())
            inserter.execute()

print(f"  ✅ Hyper file: {HYPER_FILE}")

# ── STEP 3: CONNECT TO TABLEAU CLOUD ──────────────────────────────────────────
print("[3/10] Connecting to Tableau Cloud...")

tableau_auth = TSC.PersonalAccessTokenAuth(PAT_NAME, PAT_SECRET, SITE_NAME)
server = TSC.Server(SERVER_URL, use_server_version=True)
server.auth.sign_in(tableau_auth)

print(f"  ✅ Connected: {SERVER_URL} (site: {SITE_NAME})")

# ── STEP 4: IDEMPOTENCY CHECK ─────────────────────────────────────────────────
print("[4/10] Checking for existing assets (with cleanup)...")

base_url = f"{SERVER_URL}/api/3.21/sites/{server.site_id}"
pulse_base = f"{SERVER_URL}/api/-/pulse"

# Delete existing metrics in this project
all_projects, _ = server.projects.get()
existing_project = [p for p in all_projects if p.name == PROJECT_NAME]
if existing_project:
    project_id = existing_project[0].id
    print(f"  🗑️  Found existing project, cleaning up...")

    # Find all datasources in project
    all_datasources, _ = server.datasources.get()
    project_datasources = [ds for ds in all_datasources if ds.project_id == project_id]

    for ds in project_datasources:
        # Find metrics using this datasource
        defs_resp = requests.get(f"{pulse_base}/definitions",
                                headers={"X-Tableau-Auth": server.auth_token})
        if defs_resp.ok:
            defs = defs_resp.json().get('definitions', [])
            for defn in defs:
                if defn.get('specification', {}).get('datasource', {}).get('id') == ds.id:
                    def_id = defn['metadata']['id']
                    requests.delete(f"{pulse_base}/definitions/{def_id}",
                                  headers={"X-Tableau-Auth": server.auth_token})
                    print(f"     • Deleted metric: {defn['metadata']['name']}")

        # Delete datasource
        server.datasources.delete(ds.id)
        print(f"     • Deleted datasource: {ds.name}")

    # Delete project
    server.projects.delete(project_id)
    print(f"     • Deleted project: {PROJECT_NAME}")

# Delete existing group
groups_resp = requests.get(f"{base_url}/groups",
                          headers={"X-Tableau-Auth": server.auth_token})
if groups_resp.ok:
    root = ET.fromstring(groups_resp.text)
    existing_groups = [g for g in root.findall('.//{http://tableau.com/api}group')
                      if g.get('name') == GROUP_NAME]
    for g in existing_groups:
        requests.delete(f"{base_url}/groups/{g.get('id')}",
                       headers={"X-Tableau-Auth": server.auth_token})
        print(f"  🗑️  Deleted existing group: {GROUP_NAME}")

print(f"  ✅ Ready to create new assets")

# ── STEP 5: CREATE PROJECT ────────────────────────────────────────────────────
print("[5/10] Creating project...")

project = TSC.ProjectItem(name=PROJECT_NAME, description="Commercial Banking RM Demo")
project = server.projects.create(project)
project_id = project.id

print(f"  ✅ Project: {PROJECT_NAME}")

# ── STEP 6: PUBLISH DATASOURCE ────────────────────────────────────────────────
print("[6/10] Publishing datasource...")

datasource = TSC.DatasourceItem(project_id, name=DATASOURCE_NAME)
datasource = server.datasources.publish(datasource, hyper_path, mode=TSC.Server.PublishMode.CreateNew)
datasource_id = datasource.id

print(f"  ✅ Datasource published: {DATASOURCE_NAME}")

# ── STEP 7: CREATE PULSE METRICS ──────────────────────────────────────────────
print("[7/10] Creating Pulse metrics...")

def_headers = {
    "X-Tableau-Auth": server.auth_token,
    "Content-Type": "application/vnd.tableau.metricqueryservice.v1.CreateDefinitionRequest+json"
}

metrics_config = [
    {
        "name": "Loan Originations",
        "field": "Loan Originations",
        "aggregation": "AGGREGATION_SUM",
        "format": "NUMBER_FORMAT_TYPE_NUMBER",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD"
    },
    {
        "name": "Approval Rate",
        "field": "Approval Rate",
        "aggregation": "AGGREGATION_AVERAGE",
        "format": "NUMBER_FORMAT_TYPE_PERCENT",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD"
    },
    {
        "name": "Pipeline Value",
        "field": "Pipeline Value",
        "aggregation": "AGGREGATION_SUM",
        "format": "NUMBER_FORMAT_TYPE_CURRENCY",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD"
    },
    {
        "name": "Average Loan Size",
        "field": "Average Loan Size",
        "aggregation": "AGGREGATION_AVERAGE",
        "format": "NUMBER_FORMAT_TYPE_CURRENCY",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD"
    },
    {
        "name": "Client Satisfaction",
        "field": "Client Satisfaction",
        "aggregation": "AGGREGATION_AVERAGE",
        "format": "NUMBER_FORMAT_TYPE_NUMBER",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD"
    }
]

created_metrics = []

for metric_cfg in metrics_config:
    payload = {
        "name": metric_cfg["name"],
        "specification": {
            "datasource": {"id": datasource_id},
            "basic_specification": {
                "measure": {"field": metric_cfg["field"], "aggregation": metric_cfg["aggregation"]},
                "time_dimension": {"field": "Date"},
                "filters": []
            },
            "is_running_total": False
        },
        "extension_options": {
            "allowed_dimensions": ["Region", "Industry Segment", "Experience Level"],
            "allowed_granularities": ["GRANULARITY_BY_MONTH", "GRANULARITY_BY_QUARTER", "GRANULARITY_BY_YEAR"],
            "offset_from_today": 1,
            "correlation_candidate_definition_ids": [],
            "use_dynamic_offset": False
        },
        "representation_options": {
            "type": metric_cfg["format"],
            "sentiment_type": metric_cfg["sentiment"]
        },
        "insights_options": {"show_insights": True},
        "comparisons": {
            "comparisons": [
                {"compare_config": {"comparison": "TIME_COMPARISON_PREVIOUS_PERIOD"}, "index": 0}
            ]
        },
        "certification": {"is_certified": False},
        "datasource_goals": [],
        "related_links": []
    }

    resp = requests.post(f"{pulse_base}/definitions", headers=def_headers, json=payload)
    if not resp.ok:
        print(f"  ❌ {metric_cfg['name']}: {resp.status_code}")
        print(f"     {resp.text[:500]}")
        continue

    resp_json = resp.json()
    def_id = resp_json["definition"]["metadata"]["id"]
    metric_id = resp_json["definition"]["metrics"][0]["id"]

    created_metrics.append({"name": metric_cfg["name"], "def_id": def_id, "metric_id": metric_id})
    print(f"  ✅ {metric_cfg['name']}")

# ── STEP 8: CREATE GROUP ──────────────────────────────────────────────────────
print("[8/10] Creating demo group...")

group_xml = (
    f'<?xml version="1.0" encoding="UTF-8"?>'
    f'<tsRequest><group name="{GROUP_NAME}"/></tsRequest>'
)
group_resp = requests.post(f"{base_url}/groups",
                          headers={"X-Tableau-Auth": server.auth_token,
                                  "Content-Type": "application/xml"},
                          data=group_xml)
group_resp.raise_for_status()

root = ET.fromstring(group_resp.text)
group_id = root.find('.//{http://tableau.com/api}group').get('id')

print(f"  ✅ Group: {GROUP_NAME}")

# ── STEP 9: SUBSCRIBE GROUP TO METRICS ────────────────────────────────────────
print("[9/10] Subscribing group to all metrics...")

sub_headers = {
    "X-Tableau-Auth": server.auth_token,
    "Content-Type": "application/json"
}

for metric in created_metrics:
    payload = {"metric_id": metric["metric_id"], "followers": [{"group_id": group_id}]}
    resp = requests.post(f"{pulse_base}/subscriptions:batchCreate",
                        headers=sub_headers, json=payload)
    print(f"  ✅ {metric['name']}")

# ── STEP 10: INJECT DISPLAY DATE FIELD ────────────────────────────────────────
print("[10/10] Injecting Display Date calculated field...")

try:
    temp_dir = tempfile.mkdtemp()
    downloaded_path = server.datasources.download(datasource_id, filepath=temp_dir, include_extract=True)

    tdsx_files = [f for f in os.listdir(temp_dir) if f.endswith('.tdsx')]
    if not tdsx_files:
        print(f"  ⚠️  Could not download TDSX - skipping Display Date field")
        print(f"     Demo is fully functional without it.")
    else:
        tdsx_path = os.path.join(temp_dir, tdsx_files[0])

        with zipfile.ZipFile(tdsx_path, 'r') as z:
            tds_file = [f for f in z.namelist() if f.endswith('.tds')][0]
            tds_xml = z.read(tds_file).decode('utf-8')

        formula = "DATEADD('day', DATEDIFF('day', {FIXED : MAX([Date])}, TODAY()), [Date])"
        calc_block = (
            f'  <column caption="Display Date" datatype="date" '
            f'name="[display_date]" role="dimension" type="ordinal">\n'
            f'    <calculation class="tableau" formula="{formula}" />\n'
            f'  </column>\n'
        )

        if '[display_date]' not in tds_xml:
            modified_tds = tds_xml.replace('</datasource>', calc_block + '</datasource>')

            modified_path = os.path.join(temp_dir, "modified.tdsx")
            with zipfile.ZipFile(modified_path, 'w') as z_out:
                with zipfile.ZipFile(tdsx_path, 'r') as z_in:
                    for item in z_in.namelist():
                        if item == tds_file:
                            z_out.writestr(item, modified_tds.encode('utf-8'))
                        else:
                            z_out.writestr(item, z_in.read(item))

            datasource_item = TSC.DatasourceItem(project_id, name=DATASOURCE_NAME)
            server.datasources.publish(datasource_item, modified_path, mode=TSC.Server.PublishMode.Overwrite)
            print(f"  ✅ Display Date calculated field added")
        else:
            print(f"  ℹ️  Display Date already exists")

    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir)

except Exception as e:
    print(f"  ⚠️  Could not add Display Date field: {str(e)}")
    print(f"     Demo is fully functional without it.")

# ── CLEANUP ────────────────────────────────────────────────────────────────────
server.auth.sign_out()

print("\n" + "="*70)
print(f"  ✅ PULSE DEMO COMPLETE — {COMPANY} — {USE_CASE}")
print(f"  Group: {GROUP_NAME}")
print(f"  Metrics: {len(created_metrics)}")
print("="*70 + "\n")

print("📋 Next Steps:")
print("1. Log into Tableau Pulse")
print("2. Find your group in the left sidebar")
print("3. Manually adjust time ranges for these metrics:")
print("   - Approval Rate → Last Month")
print("   - Pipeline Value → Last Month")
print("   - Average Loan Size → Last Month")
print("   - Client Satisfaction → Last Month")
print("\n⚠️  Warning: Changing time range may create duplicate cards.")
print("   Use the three-dot menu to unfollow unwanted versions.")
