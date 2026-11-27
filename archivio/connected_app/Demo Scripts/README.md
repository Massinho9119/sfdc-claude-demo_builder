# Demo Scripts

This folder contains working demo scripts for Tableau Next and Tableau Pulse.

## Tableau Next Demos

### Primary Reference: Acme Financial — Wealth Advisor
**File:** `acme_financial_wealth_advisor_next_demo.py`  
**Guide:** `acme_financial_wealth_advisor_demo.md` + `acme_financial_wealth_advisor_demo_guide.md`  
**Status:** ✅ Production-ready, comprehensive reference  
**Runtime:** 8-15 minutes  

**Features:**
- 6 metrics (Total AUM, Active Client Count, Net New Assets, Client Churn Rate, Wallet Share, Revenue per Client)
- 4 visualizations (AUM Trend, Churn Rate by Segment, Wallet Share by Region, Net New Assets Trend)
- 1 dashboard with metric cards + visualizations
- Engineered signal: HNW client churn increasing, wallet share declining
- Demonstrates: Snapped metrics (AUM), UserAgg metrics (churn rate, wallet share), flow metrics (revenue)

**Use as reference for:**
- Complete metric patterns (Sum, UserAgg, snapped LOD expressions)
- Full insightsSettings structure
- Dashboard creation with filters
- Complex calculated measurements

### Secondary Reference: NorthStar Health Network — ED Operations
**File:** `northstar_health_network_ed_operations_next_demo.py`  
**Guide:** `northstar_health_network_ed_operations_demo.md` + `northstar_health_network_ed_operations_demo_guide.md`  
**Status:** ✅ Production-ready, simpler example  
**Runtime:** 8-15 minutes  

**Features:**
- 3 metrics (Average ED Wait Time, Patient Satisfaction Score, Bed Turnover Time)
- 4 visualizations (Wait Time Trend, Satisfaction by Hospital, Visit Volume, Bed Turnover)
- 1 dashboard with metric cards + visualizations
- Engineered signal: Wait times rising, satisfaction falling over 6 months
- Demonstrates: UserAgg rate-based metrics, healthcare use case

**Use as reference for:**
- Healthcare industry patterns
- Simpler UserAgg examples (averages)
- Rate-based metrics with proper sentiment
- Stream cleanup with polling verification

---

## Tableau Pulse Demos

### Acme Retail — Store Manager
**File:** `acme_retail_store_manager_pulse_demo.py`  
**Status:** ✅ Production-ready  
**Runtime:** 2-3 minutes  

**Features:**
- Pulse metrics for retail store performance
- Synthetic data generation
- Tableau Cloud publishing
- Pulse groups and subscriptions

---

## Running Demos

**From project root:**
```bash
source .venv/bin/activate
python3 "Demo Scripts/acme_financial_wealth_advisor_next_demo.py"
```

**First time setup:**
```bash
python3 next_setup.py  # Connect your Salesforce org
```

**Teardown:**
```bash
python3 next_teardown.py  # Select demo to remove
```

---

## Key Patterns Reference

### insightTypes Format
✅ **Correct:**
```python
"insightTypes": [{"enabled": True, "type": "CurrentTrend"}, ...]
```

❌ **Wrong:**
```python
"insightTypes": ["CurrentTrend", ...]
```

### Calculated Measurements
✅ **Use hyphens in endpoint:**
```python
POST /ssot/semantic/models/{model}/calculated-measurements
```

### Stream Deletion
✅ **Include required parameter:**
```python
requests.delete(f"{BASE}/ssot/data-streams/{name}",
                params={"shouldDeleteDataLakeObject": "true"})
```

### UserAgg Metrics in Visualizations
✅ **Use raw fields with func="Avg":**
```python
raw_measure(fld(fact_sdo, "wait_time__c"), fact_sdo, func="Avg")
```

❌ **Don't use calc measurements directly:**
```python
calc_measure("Avg_Wait_Time_clc")  # Breaks visualizations
```

---

## File Organization

- `*_next_demo.py` - Tableau Next demo scripts (Salesforce + Data Cloud)
- `*_pulse_demo.py` - Tableau Pulse demo scripts (Tableau Cloud)
- `*_demo.md` - Comprehensive documentation with architecture and patterns
- `*_demo_guide.md` - Auto-generated quick reference with Concierge questions (matches script base name)
- `README.md` - This file (overview and patterns reference)

**Naming convention:** All files for a demo use the same base name from the script (e.g., `acme_financial_wealth_advisor_*`)

All scripts are self-contained and can be run independently.
