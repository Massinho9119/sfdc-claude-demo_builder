#!/usr/bin/env python3
"""
Acme Retail — Store Manager Pulse Demo
Story: Foot traffic declining, impacting sales conversion
Signal: 6 months ago → today, 30% decline
"""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):  # Windows: output UTF-8 per le emoji
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
import os, sys, json, tempfile, zipfile
from datetime import date, timedelta, datetime
from pathlib import Path
import pandas as pd
import numpy as np
import tableauserverclient as TSC
from tableauhyperapi import HyperProcess, Connection, TableDefinition, SqlType, Inserter, CreateMode, TableName

# ── CONFIGURATION ──────────────────────────────────────────────────────────────
_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(_DIR)  # Go up one level to project root
CONFIG_FILE = os.path.join(ROOT_DIR, "tableau_config.json")

def load_credentials():
    if not os.path.exists(CONFIG_FILE):
        print("\n  No credentials found. Run: Tell Claude 'Set up Tableau Pulse credentials'")
        sys.exit(1)
    with open(CONFIG_FILE, encoding="utf-8") as f:
        config = json.load(f)
    return config["server_url"], config["site_name"], "Claude Code", config["pat_secret"]

SERVER_URL, SITE_NAME, PAT_NAME, PAT_SECRET = load_credentials()

TODAY = date.today()
START_DATE = date(TODAY.year - 2, TODAY.month, 1)
SIGNAL_ONSET = -6  # months ago

COMPANY = "Acme Retail"
INDUSTRY = "RETL"
USE_CASE = "Store Performance"
GROUP_NAME = f"Pulse Demo | {INDUSTRY} | {USE_CASE}"
PROJECT_NAME = GROUP_NAME
HYPER_FILE = "acme_retail_store_performance.hyper"
DATASOURCE_NAME = "Acme Retail Store Performance"

print("\n" + "="*70)
print(f"  {COMPANY} — Store Manager Pulse Demo")
print(f"  Story: Foot traffic declining → sales conversion impacted")
print("="*70 + "\n")

# ── STEP 1: GENERATE DATA ──────────────────────────────────────────────────────
print("[1/9] Generating synthetic data...")

np.random.seed(42)

def signal_ramp(d, onset=SIGNAL_ONSET, duration=6):
    """Returns 0.0 at onset, 1.0 at current month"""
    mft = (d.year - TODAY.year) * 12 + (d.month - TODAY.month)
    if mft <= onset: return 0.0
    return min(1.0, (mft - onset) / duration)

# Generate store dimension
stores = []
regions = ["Northeast", "Southeast", "Midwest", "West", "Southwest"]
formats = ["Mall", "Standalone", "Strip Center"]
for i in range(25):
    stores.append({
        "store_id": f"ST{i+1:03d}",
        "store_location": f"Store {chr(65 + i % 26)}{i // 26 + 1}",
        "region": regions[i % len(regions)],
        "store_format": formats[i % len(formats)],
    })

# Generate monthly fact table
dates = pd.date_range(START_DATE, TODAY, freq='MS')
rows = []

for d in dates:
    ramp = signal_ramp(d)

    for store in stores:
        # Foot traffic: baseline ~1500/day, declines 30%
        traffic_base = np.random.uniform(1400, 1600)
        foot_traffic = traffic_base * (1 - ramp * 0.30) * 30  # monthly total

        # Conversion rate: baseline 25%, declines to 17.5%
        conv_base = 0.25
        conversion_rate = conv_base - ramp * 0.075

        # Transactions = traffic * conversion
        transactions = foot_traffic * conversion_rate

        # Average transaction value: stable at $85
        avg_transaction_value = np.random.uniform(80, 90)

        # Sales revenue = transactions * avg value
        sales_revenue = transactions * avg_transaction_value

        # Inventory: increases as turnover slows (inverse of sales)
        inventory_base = 150000
        inventory_on_hand = inventory_base * (1 + ramp * 0.25)

        rows.append({
            "Store ID": store["store_id"],
            "Store Location": store["store_location"],
            "Region": store["region"],
            "Store Format": store["store_format"],
            "Date": d.date(),
            "Month Key": int(d.strftime("%Y%m")),
            "Year": d.year,
            "Quarter": ((d.month - 1) // 3) + 1,
            "Month": d.strftime("%B"),
            "Foot Traffic": round(foot_traffic),
            "Sales Revenue": round(sales_revenue, 2),
            "Transactions": round(transactions),
            "Conversion Rate": round(conversion_rate, 4),
            "Average Transaction Value": round(avg_transaction_value, 2),
            "Inventory on Hand": round(inventory_on_hand, 2),
        })

df = pd.DataFrame(rows)
print(f"  ✅ Generated {len(df)} rows ({len(stores)} stores × {len(dates)} months)")

# ── STEP 2: WRITE HYPER FILE ──────────────────────────────────────────────────
print("[2/9] Writing Hyper file...")

TABLE_DEF = TableDefinition(
    table_name=TableName("Extract", "Extract"),
    columns=[
        TableDefinition.Column("Store ID", SqlType.text()),
        TableDefinition.Column("Store Location", SqlType.text()),
        TableDefinition.Column("Region", SqlType.text()),
        TableDefinition.Column("Store Format", SqlType.text()),
        TableDefinition.Column("Date", SqlType.date()),
        TableDefinition.Column("Month Key", SqlType.int()),
        TableDefinition.Column("Year", SqlType.int()),
        TableDefinition.Column("Quarter", SqlType.int()),
        TableDefinition.Column("Month", SqlType.text()),
        TableDefinition.Column("Foot Traffic", SqlType.int()),
        TableDefinition.Column("Sales Revenue", SqlType.double()),
        TableDefinition.Column("Transactions", SqlType.int()),
        TableDefinition.Column("Conversion Rate", SqlType.double()),
        TableDefinition.Column("Average Transaction Value", SqlType.double()),
        TableDefinition.Column("Inventory on Hand", SqlType.double()),
    ]
)

hyper_path = os.path.join(_DIR, HYPER_FILE)
if os.path.exists(hyper_path):
    os.remove(hyper_path)

with HyperProcess(telemetry='off') as hyper:
    with Connection(hyper.endpoint, hyper_path, CreateMode.CREATE_AND_REPLACE) as conn:
        conn.catalog.create_schema('Extract')
        conn.catalog.create_table(TABLE_DEF)
        with Inserter(conn, TABLE_DEF) as inserter:
            inserter.add_rows(df.values.tolist())
            inserter.execute()

print(f"  ✅ Hyper file: {HYPER_FILE}")

# ── STEP 3: CONNECT TO TABLEAU CLOUD ──────────────────────────────────────────
print("[3/9] Connecting to Tableau Cloud...")

tableau_auth = TSC.PersonalAccessTokenAuth(PAT_NAME, PAT_SECRET, SITE_NAME)
server = TSC.Server(SERVER_URL, use_server_version=True)
server.auth.sign_in(tableau_auth)

print(f"  ✅ Connected: {SERVER_URL} (site: {SITE_NAME})")

# ── STEP 4: CREATE PROJECT (IDEMPOTENT) ──────────────────────────────────────
print("[4/9] Creating project (with cleanup)...")

import requests

site_luid = server.site_id
pulse_base = f"{SERVER_URL}/api/-/pulse"
headers = {"X-Tableau-Auth": server.auth_token, "Content-Type": "application/json"}

# Check if project already exists
existing_project_id = None
existing_datasource_id = None
for proj in TSC.Pager(server.projects):
    if proj.name == PROJECT_NAME:
        existing_project_id = proj.id
        # Find datasource in this project
        for ds in TSC.Pager(server.datasources):
            if ds.project_id == existing_project_id and ds.name == DATASOURCE_NAME:
                existing_datasource_id = ds.id
                break
        break

# If project exists, clean up in correct order
if existing_project_id:
    print(f"  🗑️  Found existing project, cleaning up...")

    # 1. Delete all metric definitions using this datasource
    if existing_datasource_id:
        definitions_resp = requests.get(f"{pulse_base}/definitions", headers=headers)
        if definitions_resp.ok:
            definitions = definitions_resp.json().get('definitions', [])
            for defn in definitions:
                if defn.get('specification', {}).get('datasource', {}).get('id') == existing_datasource_id:
                    def_id = defn['metadata']['id']
                    requests.delete(f"{pulse_base}/definitions/{def_id}", headers=headers)
                    print(f"     • Deleted metric: {defn['metadata']['name']}")

    # 2. Delete datasource (cascades to workbooks)
    if existing_datasource_id:
        server.datasources.delete(existing_datasource_id)
        print(f"     • Deleted datasource: {DATASOURCE_NAME}")

    # 3. Delete project
    server.projects.delete(existing_project_id)
    print(f"     • Deleted project: {PROJECT_NAME}")

project = TSC.ProjectItem(name=PROJECT_NAME, description=f"Pulse demo: {COMPANY} — {USE_CASE}")
project = server.projects.create(project)
project_id = project.id

print(f"  ✅ Project: {PROJECT_NAME}")

# ── STEP 5: PUBLISH DATASOURCE ────────────────────────────────────────────────
print("[5/9] Publishing datasource...")

datasource = TSC.DatasourceItem(project_id, name=DATASOURCE_NAME)
datasource = server.datasources.publish(datasource, hyper_path, mode=TSC.Server.PublishMode.CreateNew)
datasource_id = datasource.id

print(f"  ✅ Datasource published: {DATASOURCE_NAME}")

# ── STEP 6: CREATE PULSE METRICS ──────────────────────────────────────────────
print("[6/9] Creating Pulse metrics...")

# Reuse pulse_base and headers from Step 4
def_headers = {**headers, "Content-Type": "application/vnd.tableau.metricqueryservice.v1.CreateDefinitionRequest+json"}

metrics_config = [
    {
        "name": "Foot Traffic",
        "field": "Foot Traffic",
        "aggregation": "AGGREGATION_SUM",
        "format": "NUMBER_FORMAT_TYPE_NUMBER",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD",
    },
    {
        "name": "Sales Revenue",
        "field": "Sales Revenue",
        "aggregation": "AGGREGATION_SUM",
        "format": "NUMBER_FORMAT_TYPE_CURRENCY",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD",
    },
    {
        "name": "Transactions",
        "field": "Transactions",
        "aggregation": "AGGREGATION_SUM",
        "format": "NUMBER_FORMAT_TYPE_NUMBER",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD",
    },
    {
        "name": "Conversion Rate",
        "field": "Conversion Rate",
        "aggregation": "AGGREGATION_AVERAGE",
        "format": "NUMBER_FORMAT_TYPE_PERCENT",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD",
    },
    {
        "name": "Average Transaction Value",
        "field": "Average Transaction Value",
        "aggregation": "AGGREGATION_AVERAGE",
        "format": "NUMBER_FORMAT_TYPE_CURRENCY",
        "sentiment": "SENTIMENT_TYPE_UP_IS_GOOD",
    },
    {
        "name": "Inventory on Hand",
        "field": "Inventory on Hand",
        "aggregation": "AGGREGATION_SUM",
        "format": "NUMBER_FORMAT_TYPE_CURRENCY",
        "sentiment": "SENTIMENT_TYPE_DOWN_IS_GOOD",
    },
]

created_metrics = []

for m in metrics_config:
    payload = {
        "name": m["name"],
        "specification": {
            "datasource": {"id": datasource_id},
            "basic_specification": {
                "measure": {"field": m["field"], "aggregation": m["aggregation"]},
                "time_dimension": {"field": "Date"},
                "filters": []
            },
            "is_running_total": False
        },
        "extension_options": {
            "allowed_dimensions": ["Store Location", "Region", "Store Format"],
            "allowed_granularities": ["GRANULARITY_BY_MONTH", "GRANULARITY_BY_QUARTER", "GRANULARITY_BY_YEAR"],
            "offset_from_today": 1,
            "correlation_candidate_definition_ids": [],
            "use_dynamic_offset": False
        },
        "representation_options": {
            "type": m["format"],
            "sentiment_type": m["sentiment"]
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
        print(f"  ❌ {m['name']}: {resp.status_code}")
        print(f"     {resp.text[:500]}")
        continue

    resp_json = resp.json()

    # Extract definition ID from nested response
    def_id = resp_json["definition"]["metadata"]["id"]

    # Extract metric ID from the embedded metrics array
    metric_id = resp_json["definition"]["metrics"][0]["id"]

    created_metrics.append({"name": m["name"], "def_id": def_id, "metric_id": metric_id})
    print(f"  ✅ {m['name']}")

# ── STEP 7: CREATE GROUP (IDEMPOTENT) ────────────────────────────────────────
print("[7/9] Creating demo group...")

base_url = f"{SERVER_URL}/api/3.21/sites/{site_luid}"

# Check if group already exists, delete if found
import xml.etree.ElementTree as ET
groups_resp = requests.get(f"{base_url}/groups", headers={"X-Tableau-Auth": server.auth_token})
if groups_resp.ok:
    groups_root = ET.fromstring(groups_resp.text)
    for grp in groups_root.findall('.//{http://tableau.com/api}group'):
        if grp.get('name') == GROUP_NAME:
            existing_group_id = grp.get('id')
            requests.delete(f"{base_url}/groups/{existing_group_id}", headers={"X-Tableau-Auth": server.auth_token})
            print(f"  🗑️  Deleted existing group: {GROUP_NAME}")
            break

group_xml = f'<?xml version="1.0" encoding="UTF-8"?><tsRequest><group name="{GROUP_NAME}"/></tsRequest>'
group_resp = requests.post(f"{base_url}/groups",
                           headers={"X-Tableau-Auth": server.auth_token, "Content-Type": "application/xml"},
                           data=group_xml)
group_resp.raise_for_status()

# Parse XML response
root = ET.fromstring(group_resp.text)
group_id = root.find('.//{http://tableau.com/api}group').get('id')

print(f"  ✅ Group: {GROUP_NAME}")

# ── STEP 8: SUBSCRIBE GROUP TO METRICS ────────────────────────────────────────
print("[8/9] Subscribing group to all metrics...")

for m in created_metrics:
    sub_payload = {"metric_id": m["metric_id"], "followers": [{"group_id": group_id}]}
    sub_resp = requests.post(f"{pulse_base}/subscriptions:batchCreate", headers=headers, json=sub_payload)
    if sub_resp.ok:
        print(f"  ✅ {m['name']}")

# ── STEP 9: INJECT DISPLAY_DATE CALCULATED FIELD ──────────────────────────────
print("[9/9] Injecting Display Date calculated field...")

try:
    # Download TDSX - let the library choose the filename
    temp_dir = tempfile.mkdtemp()
    downloaded_path = server.datasources.download(datasource_id, filepath=temp_dir, include_extract=True)

    # Find the actual downloaded file
    tdsx_files = [f for f in os.listdir(temp_dir) if f.endswith('.tdsx')]
    if not tdsx_files:
        print(f"  ⚠️  Could not download TDSX - skipping Display Date field")
        print(f"     Demo is fully functional without it.")
    else:
        tdsx_path = os.path.join(temp_dir, tdsx_files[0])

        # Extract and modify TDS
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

            # Repackage TDSX
            modified_path = os.path.join(temp_dir, "modified.tdsx")
            with zipfile.ZipFile(modified_path, 'w') as z_out:
                with zipfile.ZipFile(tdsx_path, 'r') as z_in:
                    for item in z_in.namelist():
                        if item == tds_file:
                            z_out.writestr(item, modified_tds.encode('utf-8'))
                        else:
                            z_out.writestr(item, z_in.read(item))

            # Republish
            datasource_item = TSC.DatasourceItem(project_id, name=DATASOURCE_NAME)
            server.datasources.publish(datasource_item, modified_path, mode=TSC.Server.PublishMode.Overwrite)

            print(f"  ✅ Display Date calculated field added")
        else:
            print(f"  ℹ️  Display Date already exists")

    # Cleanup temp directory
    import shutil
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir)

except Exception as e:
    print(f"  ⚠️  Could not add Display Date field: {str(e)}")
    print(f"     Demo is fully functional without it.")

# ── CLEANUP & SUMMARY ──────────────────────────────────────────────────────────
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
print("   - Conversion Rate → Last Month")
print("   - Average Transaction Value → Last Month")
print("   - Inventory on Hand → Last Month")
print("\n⚠️  Warning: Changing time range may create duplicate cards.")
print("   Use the three-dot menu to unfollow unwanted versions.\n")
