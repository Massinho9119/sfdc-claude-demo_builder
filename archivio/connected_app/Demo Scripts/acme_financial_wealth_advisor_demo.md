# Acme Financial — Wealth Advisor Demo

**Industry:** Financial Services  
**Persona:** Wealth Advisor  
**Story:** Client churn rising in high-value segment, wallet share declining  
**Script:** `acme_financial_wealth_advisor_next_demo.py`  
**Runtime:** 8-15 minutes  
**Status:** ✅ Production-ready, comprehensive reference

---

## What Gets Built

### Data
- **4,800 fact rows**: 24 months of client activity across 200 clients
- **200 client rows**: Client master data (name, segment, tier, region)
- **15 advisor rows**: Wealth advisor master data (name, region, team, tenure)
- **Engineered signal**: HNW client churn increased from 2% to 8% over 6 months, wallet share declined from 45% to 35%

### Semantic Data Model
- **Workspace:** `acme_wealth_advisor`
- **3 tables:** Client_Activity (fact), Dim_Client (dimension), Dim_Advisor (dimension)
- **Relationships:** 
  - Client_Activity → Dim_Client (via client_id)
  - Client_Activity → Dim_Advisor (via advisor_id)
- **6 calculated measurements:** Total_AUM_clc, Active_Client_Count_clc, Total_Net_New_Assets_clc, Churn_Rate_clc, Avg_Wallet_Share_clc, Total_Revenue_clc
- **1 calculated dimension:** Activity_Date_clc (date-shifted to current month)

### Metrics
1. **Total AUM** - Total assets under management (snapped metric, point-in-time)
2. **Active Client Count** - Number of active clients (snapped metric, point-in-time)
3. **Net New Assets** - Net inflows/outflows (flow metric)
4. **Client Churn Rate** - Percentage of clients who churned (rate metric)
5. **Wallet Share** - Percentage of client total wealth at firm (rate metric)
6. **Revenue per Client** - Average revenue per client (rate metric)

All metrics include:
- Full insightsSettings (8 insight types)
- Identifying dimension: Client Name or Advisor Name
- Time grains: Month, Quarter, Year
- Proper sentiment indicators
- insightsDimensionsReferences for AI-driven explanations

### Visualizations
1. **AUM Trend** - Line chart showing AUM over past 24 months
2. **Churn Rate by Segment** - Bar chart comparing HNW vs Mass Affluent
3. **Wallet Share by Region** - Bar chart showing wallet share across regions
4. **Net New Assets Trend** - Line chart showing NNA flow over time

### Dashboard
- **Name:** `acme_wealth_advisor_dashboard`
- **Layout:** 6 metric cards + 4 visualizations
- **Filters:** Region, Segment, Tier
- **Grid:** 72-column responsive layout

### Data Cloud
- **3 streams:** `demo_acme_fact_client_activity`, `demo_acme_dim_client`, `demo_acme_dim_advisor`
- **3 DLOs:** Auto-activated and ingested
- **Cleanup:** Automatically removes orphaned streams from previous runs

---

## Running the Demo

```bash
source .venv/bin/activate
python3 "Demo Scripts/acme_financial_wealth_advisor_next_demo.py"
```

**Progress:**
```
🔐 Authenticating...
📊 Phase 1: Generating synthetic data...
🗂️  Phase 2: Registering Data Cloud schema + streams...
   🧹 Cleaning up orphaned streams...
⚙️  Phase 3: Waiting for DLO ACTIVE...
📤 Phase 4: Ingesting data...
⏳ Phase 5: Waiting for Data Cloud to process (5–10 min — normal)...
🏗️  Phase 6: Creating workspace...
🧠 Phase 7: Building Semantic Data Model...
📐 Phase 8: Calculated fields + metrics...
📊 Phase 9: Creating visualizations...
📋 Phase 10: Building dashboard...
📝 Phase 11: Writing demo guide...
✅ DEMO BUILD COMPLETE
```

**Expected duration:** 8-15 minutes (data ingestion is 5-10 minutes)

---

## Accessing the Demo

### Workspace URL
```
https://[your-instance].my.salesforce.com/lightning/n/tableau__Workspace?c__name=acme_wealth_advisor
```

### Concierge Questions
1. "What is our total AUM?"
2. "How has client churn changed over the past 6 months?"
3. "Show me wallet share by region"
4. "Which clients have the highest AUM?"
5. "Compare churn rates between HNW and Mass Affluent segments"
6. "Show me net new assets trends for the Northeast region"
7. "What's driving the increase in churn?"
8. "Which advisors have the highest revenue per client?"

---

## Demo Storyline

**Setup:** You're a Wealth Advisor reviewing Q1 performance across your client book.

**Act 1: Discovery** (2 minutes)
- Open workspace, show 6 metric cards at top
- Point out: Total AUM $4.8B stable, but active client count declining
- Ask Concierge: "What is our total AUM?"
- Result shows $4.8B, but drill into churn: "How has client churn changed over the past 6 months?"
- Insight: Churn rose from 2% to 8% in HNW segment

**Act 2: Investigation** (3 minutes)
- Ask: "Compare churn rates between HNW and Mass Affluent segments"
- Bar chart shows HNW at 8% vs Mass Affluent at 2%
- Ask: "Show me wallet share by region"
- Wallet share declining in Northeast (from 45% to 35% for HNW clients)
- Cross-reference: "Which clients have the highest AUM?"
- Top contributors are HNW Northeast clients

**Act 3: Root Cause** (2 minutes)
- Ask: "Show me net new assets trends for the Northeast region"
- NNA negative for HNW segment (outflows of $2M/month)
- Insight: Competitor launched aggressive private banking offering in Q3
- HNW clients moving assets out while maintaining relationship (wallet share declining)

**Act 4: Action Plan** (1 minute)
- Strategy: Re-engage HNW Northeast clients with enhanced services
- Tactical: Assign senior advisors for relationship reviews
- Metric to watch: Wallet share recovery + NNA turning positive
- Show dashboard with all metrics + visualizations for executive summary

---

## Technical Details

### Engineered Signal
- **Baseline (months 1-18):** Churn 2%, wallet share 45%, AUM growing steadily
- **Signal onset (month 19):** HNW churn begins climbing, wallet share declining
- **Current state (month 24):** HNW churn 8% (+300%), wallet share 35% (-22%)
- **Pattern:** Exponential degradation with regional variation (Northeast most affected)

### Data Schema

**Fact Table: Client_Activity**
- `record_id` (PK)
- `date` (Date)
- `month_key` (Number)
- `year` (Number)
- `quarter` (Number)
- `month_name` (Text)
- `client_id` (FK)
- `advisor_id` (FK)
- `segment` (Text: HNW/Mass Affluent)
- `tier` (Text: Platinum/Gold/Silver)
- `region` (Text: Northeast/Southeast/Midwest/West)
- `aum` (Currency - point-in-time balance)
- `net_new_assets` (Currency - monthly flow)
- `revenue` (Currency - monthly flow)
- `wallet_share` (Percentage - 0 to 1)
- `churn_flag` (Number - binary 0 or 1)

**Dimension Table: Dim_Client**
- `client_id` (PK)
- `client_name` (Text)
- `segment` (Text: HNW/Mass Affluent)
- `tier` (Text: Platinum/Gold/Silver)
- `region` (Text: Northeast/Southeast/Midwest/West)

**Dimension Table: Dim_Advisor**
- `advisor_id` (PK)
- `advisor_name` (Text)
- `region` (Text: Northeast/Southeast/Midwest/West)
- `team` (Text: Team A/B/C)
- `tenure_years` (Number)

### Calculated Measurements

**Snapped Metrics** (point-in-time balances):
1. **Total_AUM_clc**
   - Expression: LOD with `{EXCLUDE :max([date])}` to get most recent month
   - Aggregation: Sum (at Row level, LOD excludes all dims to get latest snapshot)
   - Sentiment: SentimentTypeUpIsGood (higher is better)
   - Pattern: `if [date] = {EXCLUDE :max([date])} then [aum] end`

2. **Active_Client_Count_clc**
   - Expression: LOD counting clients at most recent month
   - Aggregation: Sum (counts 1 per active client at latest date)
   - Sentiment: SentimentTypeUpIsGood

**Flow Metrics** (measure activity over period):
3. **Total_Net_New_Assets_clc**
   - Expression: Direct sum of `net_new_assets` field
   - Aggregation: Sum (at Row level)
   - Sentiment: SentimentTypeUpIsGood

4. **Total_Revenue_clc**
   - Expression: Direct sum of `revenue` field
   - Aggregation: Sum (at Row level)
   - Sentiment: SentimentTypeUpIsGood

**Rate Metrics** (averages/percentages):
5. **Churn_Rate_clc**
   - Expression: `AVG([churn_flag])`
   - Aggregation: UserAgg (at AggregateFunction level)
   - Sentiment: SentimentTypeUpIsBad (higher is worse)
   - **Critical:** Binary flag `churn_flag` must have `decimalPlace: 4` or AVG rounds to 0

6. **Avg_Wallet_Share_clc**
   - Expression: `AVG([wallet_share])`
   - Aggregation: UserAgg (at AggregateFunction level)
   - Sentiment: SentimentTypeUpIsGood (higher is better)

### Visualization Patterns

**Rule:** UserAgg calc measurements (AggregateFunction level) don't work in visualizations. Use raw fields with aggregation applied at viz time.

**WRONG** ❌:
```python
fields_dict={"F1": calc_measure("Churn_Rate_clc", "Churn Rate", function="Avg")}
# Breaks: UserAgg calcs are pre-aggregated, can't be re-aggregated in viz
```

**CORRECT** ✅:
```python
fields_dict={"F1": raw_measure(fld(fact_sdo, "churn_flag__c"), fact_sdo, func="Avg", label="Churn Rate")}
# Works: Raw field aggregated at viz time, Concierge can still query it
```

### Dashboard Grid System
- **Total width:** 72 columns
- **Row height:** 16px units
- **Metric cards:** 12 columns wide × 6 rows high (6 cards = 72 columns)
- **Visualizations:** 36 columns wide × 15 rows high (2 per row)

---

## Teardown

To delete the demo:
```bash
python3 next_teardown.py
```

Select: **Acme Financial — Wealth Advisor**

This will delete:
- Workspace and SDM
- Metrics and calculated fields
- Data Cloud streams and DLOs
- All ingested data

---

## Troubleshooting

### Stream creation fails
- Script auto-cleans orphaned streams from previous runs
- If cleanup fails, manually delete streams via Salesforce UI: Setup → Data Cloud → Data Streams
- Look for streams with `demo_acme_` prefix

### DLO not activating
- Script waits up to 5 minutes for DLO ACTIVE status
- Check: Setup → Data Cloud → Data Lake Objects
- Status should show "ACTIVE" (not "DRAFT" or "PENDING")
- If stuck in DRAFT, wait 10 minutes and re-run script (cleanup will handle it)

### Metrics showing errors in UI
- Verify insightsSettings were created (should have 8 insight types)
- Check that calculated measurements exist before metrics
- Sentiment must be SentimentTypeUpIsGood or SentimentTypeUpIsBad (not Neutral)
- identifyingDimension must also appear in additionalDimensions

### Visualizations showing zero values
- Check binary flag fields (churn_flag, conversion_flag) have `decimalPlace: 4` minimum
- If decimalPlace: 0, AVG() rounds to 0 — silent failure, no API error
- Fix: Re-run script with corrected decimal places in schema registration

### Concierge not understanding questions
- Field descriptions must be under 255 characters (API hard limit)
- Avoid abbreviations — spell out all terms in full
- identifyingDimension should be a *name* field, not an ID field
- insightsDimensionsReferences must include identifying dimension

---

## Key Learnings

### What Works
✅ **Snapped metrics** — LOD expressions with `{EXCLUDE :max([date])}` for point-in-time balances  
✅ **Flow metrics** — Direct sum of activity fields for period-based measures  
✅ **Rate metrics** — UserAgg with AVG() for percentages and rates  
✅ **Date-shifting** — DATEADD/DATEDIFF to align demo data to current month  
✅ **Deterministic stream naming** — Prevents duplicates across reruns  
✅ **Auto-cleanup** — Orphaned stream removal before creating new ones  
✅ **Raw fields in visualizations** — Apply aggregation at viz time, not pre-aggregated calcs  

### Common Errors Fixed
❌ `insightTypes: ["CurrentTrend", ...]` → ✅ `[{"enabled": True, "type": "CurrentTrend"}, ...]`  
❌ `measurementReference: {fieldApiName: ...}` → ✅ `{calculatedFieldApiName: ...}`  
❌ Metrics with `aggregationType: "Average"` → ✅ Must match calc measurement's `aggregationType: "UserAgg"`  
❌ Binary flag with `decimalPlace: 0` → ✅ Must use `decimalPlace: 4` for AVG() to work  
❌ UserAgg calcs in visualizations → ✅ Use raw fields with `func="Avg"` at viz time  
❌ Missing `shouldDeleteDataLakeObject` → ✅ Required parameter for stream deletion  
❌ Fixed wait times for stream deletion → ✅ Polling verification (5s intervals, 60s max)  

### Design Patterns

**Snapped metrics** (AUM, balances, headcount):
- Use LOD expression to filter to most recent date
- Aggregation: Sum at Row level
- LOD excludes all dimensions to get global max date
- Critical: SDO prefix in BOTH field references: `[{sdo}].[{fld(...)}]`

**Rate metrics** (churn, conversion, satisfaction):
- Binary flag field with `decimalPlace: 4` minimum
- Calculated measurement with `aggregationType: "UserAgg"` and `level: "AggregateFunction"`
- Metric must match: `aggregationType: "UserAgg"`
- Visualizations must use raw field with `func="Avg"`, NOT the calc measurement

**Flow metrics** (revenue, transactions, originations):
- Direct field reference, no LOD needed
- Aggregation: Sum at Row level
- Time period determines what gets aggregated

---

## Reference

**Use this demo as reference for:**
- Complete metric patterns (Sum, UserAgg, snapped LOD expressions)
- Full insightsSettings structure with all insight types
- Dashboard creation with filters and responsive grid layout
- Complex calculated measurements (snapped, flow, rate)
- Visualization API patterns (raw measures vs calc measures)
- Multi-table SDM with relationships

**Created:** April 14, 2026  
**Last tested:** April 16, 2026  
**Status:** ✅ Production-ready, comprehensive reference  
**Used by:** build-next-demo skill as primary pattern source
