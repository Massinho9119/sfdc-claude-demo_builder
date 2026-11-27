# Tableau Next — ClaudeOrg / workspace acme_wealth_advisor

Generated 2026-10-16T14:03:36.405Z

## Workspaces

| Name | Label | Assets |
|---|---|---|
| acme_wealth_advisor | acme_wealth_advisor | 6 |
| everlane_regional_retail_director | everlane_regional_retail_director | 6 |

## Dashboards

| Name | Label | Workspace | Created by |
|---|---|---|---|
| acme_wealth_advisor_dashboard | Acme Financial — Wealth Advisory Overview | acme_wealth_advisor | Massimiliano Palmioli |

## Visualizations

| Name | Label | Model | Measures | Interactions | Saved value filters |
|---|---|---|---|---|---|
| acme_wealth_advisor_aum_trend | AUM Trend | acme_wealth_advisor | Sum(Total_AUM_clc) |  |  |
| acme_wealth_advisor_churn_segment | Churn Rate by Segment | acme_wealth_advisor | Avg(Churn_Flag) |  |  |
| acme_wealth_advisor_wallet_region | Wallet Share by Region | acme_wealth_advisor | Sum(Wallet_Share) |  |  |
| acme_wealth_advisor_nna_trend | Net New Assets Trend | acme_wealth_advisor | Sum(Total_Net_New_Assets_clc) |  |  |

## Semantic model acme_wealth_advisor (Acme Financial — Wealth Advisor, id 2SMgK000001exOzWAI)

### Metrics

| apiName | Label | Measure | id |
|---|---|---|---|
| total_aum_mtc | Total AUM | Total_AUM_clc | 1DOgK000003jBjxWAE |
| active_client_count_mtc | Active Client Count | Active_Client_Count_clc | 1DOgK000003jBlZWAU |
| net_new_assets_mtc | Net New Assets | Total_Net_New_Assets_clc | 1DOgK000003jBonWAE |
| churn_rate_mtc | Client Churn Rate | Churn_Rate_clc | 1DOgK000003jBqPWAU |
| wallet_share_mtc | Wallet Share | Avg_Wallet_Share_clc | 1DOgK000003jBs1WAE |
| revenue_per_client_mtc | Revenue per Client | Revenue_Per_Client_clc | 1DOgK000003jBtdWAE |

### Fields (use `Object.Field` refs in filters)

| Ref | Label | Type | Role |
|---|---|---|---|
| Client_Activity.Date1 | Date | Date | Dimension |
| Client_Activity.Year | Year | Number | Dimension |
| Client_Activity.Quarter | Quarter | Number | Dimension |
| Client_Activity.Month_Name | Month Name | Text | Dimension |
| Client_Activity.Client_ID | Client ID | Text | Dimension · id? |
| Client_Activity.Advisor_ID | Advisor ID | Text | Dimension · id? |
| Client_Activity.Client_Segment | Client Segment | Text | Dimension |
| Client_Activity.Client_Tier | Client Tier | Text | Dimension |
| Client_Activity.Region1 | Region | Text | Dimension |
| Client_Activity.AUM_Balance | AUM Balance | Number | Measure None |
| Client_Activity.Net_New_Assets | Net New Assets | Number | Measure None |
| Client_Activity.Monthly_Revenue | Monthly Revenue | Number | Measure None |
| Client_Activity.Wallet_Share | Wallet Share | Number | Measure None |
| Client_Activity.Churn_Flag | Churn Flag | Number | Measure None |
| Clients.Client_ID | Client ID | Text | Dimension · id? |
| Clients.Client_Name | Client Name | Text | Dimension |
| Clients.Client_Segment | Client Segment | Text | Dimension |
| Clients.Client_Tier | Client Tier | Text | Dimension |
| Clients.Region1 | Region | Text | Dimension |
| Clients.Advisor_ID | Advisor ID | Text | Dimension · id? |
| Clients.Onboarding_Year | Onboarding Year | Number | Measure None |
| Advisors.Advisor_ID | Advisor ID | Text | Dimension · id? |
| Advisors.Advisor_Name | Advisor Name | Text | Dimension |
| Advisors.Region1 | Region | Text | Dimension |
| Advisors.Tenure_Years | Tenure (Years) | Number | Measure None |
| Advisors.Book_Size | Book Size | Number | Measure None |
| Activity_Date_clc | Activity Date | Date | Dimension (calc) |
| Total_AUM_clc | Total AUM | Currency | Measure (calc) Sum |
| Active_Client_Count_clc | Active Client Count | Number | Measure (calc) Sum |
| Total_Net_New_Assets_clc | Net New Assets | Currency | Measure (calc) Sum |
| Churn_Rate_clc | Client Churn Rate | Percentage | Measure (calc) UserAgg |
| Avg_Wallet_Share_clc | Wallet Share | Percentage | Measure (calc) UserAgg |
| Revenue_Per_Client_clc | Revenue per Client | Currency | Measure (calc) UserAgg |
