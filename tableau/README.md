# Tableau dashboards

The pipeline publishes five analytics-ready tables in the `marts` schema. Connect
Tableau to them in one of two ways:

| Option | When | How |
|---|---|---|
| **Live / extract from PostgreSQL** | Tableau Desktop / Server | Connect → PostgreSQL → host `localhost`, port `5432`, db `churn_analytics`, user `analytics` → schema `marts` |
| **CSV extracts** | Tableau Public (no DB connectors) | `make export-tableau` (or the last Airflow task) writes `tableau/extracts/*.csv` → Connect → Text file |

## Data sources

| Table | Grain | Use it for |
|---|---|---|
| `dim_customers` | 1 row per customer | Segmentation, risk tiers, drill-down lists |
| `fct_monthly_revenue` | 1 row per billing month | Revenue / ARPU trend, new vs churned customers |
| `mart_churn_by_segment` | 1 row per (segment_type, segment_value) | Churn-rate and lift comparisons across every segment |
| `mart_revenue_at_risk` | revenue_status × risk tier × contract | Lost MRR vs. at-risk MRR |
| `mart_kpi_summary` | 1 row | KPI header tiles |

## Dashboard 1: Churn Overview

* **KPI tiles** (`mart_kpi_summary`): Total customers · Churn rate · Active MRR · MRR lost to churn · High-risk MRR
* **Churn rate by contract type**: bar chart, `dim_customers`, `AVG([Is Churned (int)])` by `contract_type`
* **Churn rate by tenure group**: bar chart sorted by `tenure_group_order`
* **Churn rate by payment method**: horizontal bar chart
* **Filters**: internet service, senior citizen, charge band (apply to all sheets using this data source)

## Dashboard 2: Revenue & Retention

* **Monthly revenue trend** (`fct_monthly_revenue`): line of `revenue`, with `arpu` on a dual axis
* **New vs churned customers**: bars of `new_customers` and `churned_customers` by month
* **Cumulative revenue**: area chart of `cumulative_revenue`

> The source dataset is a single snapshot, so every churn event falls in the
> snapshot month. Read the trend as "how revenue built up", not as month-by-month churn history.

## Dashboard 3: Segments & Revenue at Risk

* **Segment lift chart** (`mart_churn_by_segment`): bar of `churn_rate_lift` by `segment_value`, coloured by `segment_type`; reference line at 1.0 (overall rate). Filter: `customers >= 50`
* **Share of churned MRR**: treemap of `churned_mrr` by `segment_value` (one `segment_type` at a time via a parameter)
* **Revenue at risk** (`mart_revenue_at_risk`): stacked bar of `mrr` by `churn_risk_tier`, split by `revenue_status`
* **Retention target list** (`dim_customers`): table of active customers where `churn_risk_tier = 'High'`, sorted by `monthly_charges` desc

## Calculated fields

```text
Is Churned (int)      = INT([is_churned])
Churn Rate            = AVG([Is Churned (int)])
Retention Rate        = 1 - [Churn Rate]
MRR                   = SUM([monthly_charges])
Churned MRR           = SUM(IF [is_churned] THEN [monthly_charges] END)
Active MRR            = SUM(IF NOT [is_churned] THEN [monthly_charges] END)
Revenue at Risk (12m) = SUM(IF NOT [is_churned] AND [churn_risk_tier] = "High" THEN [monthly_charges] END) * 12
Est. CLV              = AVG([monthly_charges]) / NULLIF([Churn Rate], 0)
```

## Suggested colours

Use one hue for **Churned** and a neutral grey for **Retained**, and one 3-step
sequential ramp for **Low / Medium / High** risk, so colour always means the same thing across dashboards.

Save the finished workbook as `tableau/customer_churn_revenue.twbx` and commit it.
