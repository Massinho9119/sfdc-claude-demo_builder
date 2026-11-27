# NorthStar Health Network — ED Operations Demo

**Industry:** Healthcare  
**Persona:** Hospital Operations Director  
**Story:** ED wait times rising, patient satisfaction falling over past 6 months  
**Script:** `northstar_health_network_ed_operations_next_demo.py`  
**Runtime:** 8-15 minutes  

---

## What Gets Built

### Data
- **5,968 fact rows**: 24 months of daily ED activity across 8 hospitals
- **8 dimension rows**: Hospital master data (name, region, type, bed count)
- **Engineered signal**: Wait times increased 30% over 6 months, satisfaction inversely declined

### Semantic Data Model
- **Workspace:** `nshn_ed_ops`
- **2 tables:** ED_Activity (fact), Hospital (dimension)
- **Relationship:** ED_Activity → Hospital (via hospital_id)
- **3 calculated measurements:** Avg_Wait_Time_clc, Avg_Satisfaction_clc, Avg_Bed_Turnover_clc
- **1 calculated dimension:** Activity_Date_clc

### Metrics
1. **Average ED Wait Time** - Wait time from arrival to provider (minutes)
2. **Patient Satisfaction Score** - Patient experience rating (1-5 scale)
3. **Bed Turnover Time** - Time to prepare bed for next patient (minutes)

All metrics include:
- Full insightsSettings (8 insight types)
- Identifying dimension: Hospital Name
- Time grains: Month, Quarter, Year
- Proper sentiment indicators

### Data Cloud
- **2 streams:** `demo_nshn_fact_ed_activity`, `demo_nshn_dim_hospital`
- **2 DLOs:** Auto-activated and ingested
- **Cleanup:** Automatically removes orphaned streams from previous runs

---

## Running the Demo

```bash
source .venv/bin/activate
python3 northstar_health_network_ed_operations_next_demo.py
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
📐 Phase 8: Creating relationships, calculated fields, and metrics...
📊 Phase 9-11: Finalizing demo...
✅ DEMO BUILD COMPLETE
```

**Expected duration:** 8-15 minutes (data ingestion is 5-10 minutes)

---

## Accessing the Demo

### Workspace URL
```
https://[your-instance].my.salesforce.com/lightning/n/tableau__Workspace?c__name=nshn_ed_ops
```

### Concierge Questions
1. "What is our current average ED wait time?"
2. "How has patient satisfaction changed over the past 6 months?"
3. "Show me ED visit volume by day of week"
4. "Which hospitals have the longest wait times?"
5. "Compare bed turnover time by region"
6. "Show me wait time trends for Memorial Hospital"
7. "What's driving the increase in wait times?"

---

## Demo Storyline

**Setup:** You're the Hospital Operations Director reviewing Q1 performance.

**Act 1: Discovery** (2 minutes)
- Open workspace, show 3 metric cards at top
- Point out: Wait time is up, satisfaction is down, bed turnover rising
- Ask Concierge: "What is our current average ED wait time?"
- Result shows 47 minutes (up from 35 six months ago)

**Act 2: Investigation** (3 minutes)
- Ask: "Show me wait time trends over the past 6 months"
- Line chart shows steady increase starting 6 months ago
- Ask: "Which hospitals have the longest wait times?"
- Top contributors: Memorial Hospital (Northeast), St. Joseph's (Central)

**Act 3: Root Cause** (2 minutes)
- Ask: "Compare bed turnover time by region"
- Northeast region showing longest turnaround (18 min vs 12 min baseline)
- Cross-reference with satisfaction: Northeast satisfaction down to 3.2 (was 4.1)

**Act 4: Action Plan** (1 minute)
- Insight: Housekeeping bottleneck in Northeast hospitals
- Recommendation: Increase housekeeping staff, streamline bed prep process
- Show dashboard with all metrics + visualizations for executive summary

---

## Technical Details

### Engineered Signal
- **Baseline (months 1-18):** Wait time ~35 min, satisfaction ~4.1
- **Signal onset (month 19):** Wait times begin climbing
- **Current state (month 24):** Wait time ~47 min (+34%), satisfaction ~3.2 (-22%)
- **Pattern:** Linear degradation with slight weekly seasonality (Monday/Friday peaks)

### Data Schema

**Fact Table: ED_Activity**
- `record_id` (PK)
- `date` (Date)
- `hospital_id` (FK)
- `wait_time_minutes` (Number)
- `satisfaction_score` (Number)
- `visit_count` (Number)
- `bed_turnover_minutes` (Number)
- `staff_hours` (Number)
- `day_of_week` (Text)
- `shift` (Text: Morning/Afternoon/Night)

**Dimension Table: Hospital**
- `hospital_id` (PK)
- `hospital_name` (Text)
- `region` (Text: Northeast/Central/West/South)
- `hospital_type` (Text: Academic/Community)
- `bed_count` (Number)

### Calculated Measurements
All use `aggregationType: "UserAgg"` with `level: "AggregateFunction"`:

1. **Avg_Wait_Time_clc**
   - Expression: `AVG([ED_Activity].[ED_Activity_wait_time_minutes__c])`
   - Sentiment: SentimentTypeUpIsBad (higher is worse)

2. **Avg_Satisfaction_clc**
   - Expression: `AVG([ED_Activity].[ED_Activity_satisfaction_score__c])`
   - Sentiment: SentimentTypeUpIsGood (higher is better)

3. **Avg_Bed_Turnover_clc**
   - Expression: `AVG([ED_Activity].[ED_Activity_bed_turnover_minutes__c])`
   - Sentiment: SentimentTypeUpIsBad (higher is worse)

---

## Teardown

To delete the demo:
```bash
python3 next_teardown.py
```

Select: **NorthStar Health Network — ED Operations**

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

### DLO not activating
- Script waits up to 5 minutes for DLO ACTIVE status
- Check: Setup → Data Cloud → Data Lake Objects
- Status should show "ACTIVE" (not "DRAFT" or "PENDING")

### Metrics showing errors in UI
- Verify insightsSettings were created (should have 8 insight types)
- Check that calculated measurements exist before metrics
- Sentiment must be SentimentTypeUpIsGood or SentimentTypeUpIsBad (not Neutral)

### Visualizations not working
- UserAgg calc measurements don't work directly in visualizations
- Use raw fields with `func="Avg"` instead
- Date trends: use calc dimension `Activity_Date_clc`, not raw `date__c`

---

## Key Learnings

### What Works
✅ UserAgg calculated measurements for rate-based metrics (averages, percentages)  
✅ Deterministic stream naming prevents duplicates  
✅ Auto-cleanup of orphaned streams  
✅ Calculated dimension for date fields in visualizations  
✅ insightTypes as objects: `[{"enabled": True, "type": "..."}]`  

### Common Errors Fixed
❌ Raw field references in metrics → ✅ Use calculated measurements  
❌ `insightTypes: ["CurrentTrend", ...]` → ✅ `[{"enabled": True, "type": "CurrentTrend"}, ...]`  
❌ `measurementReference: {fieldApiName: ...}` → ✅ `{calculatedFieldApiName: ...}`  
❌ `SentimentTypeNeutral` → ✅ Only UpIsGood or UpIsBad exist  
❌ Timestamp-based stream names → ✅ Deterministic names  

---

## Reference

**Based on working pattern:** `acme_financial_wealth_advisor_next_demo.py`  
**Created:** April 16, 2026  
**Last tested:** April 16, 2026  
**Status:** ✅ Working (all phases complete)
