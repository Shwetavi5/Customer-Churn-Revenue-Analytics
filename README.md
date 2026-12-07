## End-to-End Customer Churn & Revenue Analytics Pipeline

**Technologies:** Python | SQL | PostgreSQL | Apache Airflow | dbt | Tableau | Docker

### Project Overview
An end-to-end data engineering and analytics pipeline that processes customer, subscription and transaction data, analyzes customer churn patterns, and produces analytics-ready tables for Tableau dashboards.

```
CSV data source ─► Python ETL ─► PostgreSQL (raw) ─► dbt (staging ► intermediate ► marts) ─► Tableau
   (extract, validate, transform, load)        ▲ orchestrated & scheduled by Apache Airflow (Docker) ▲
```

### Key Features & Implementation

1. **Data Ingestion & ETL** (`etl/`): Python reads the source CSV, runs 30+ validation checks, cleans it, splits it into `customers`, `subscriptions` and `transactions`, and bulk-loads PostgreSQL with `COPY` in a single transaction.
2. **Workflow Orchestration** (`airflow/dags/`): an Airflow DAG runs file sensor ► extract & validate ► transform ► load ► SQL checks ► dbt freshness/run/test ► Tableau export, with retries and a daily schedule.
3. **Data Transformation & Modeling** (`dbt/churn_analytics/`): dbt models in staging, intermediate and mart layers, built from modular SQL and macros.
4. **Data Quality & Validation**: Python checks before load, SQL checks after load (`sql/validation_checks.sql`), and 60+ dbt tests (unique, not-null, accepted values, relationships, ranges, and reconciliation tests).
5. **Business Intelligence & Analytics** (`tableau/`): marts built for Tableau, a CSV export for Tableau Public, and a spec for three dashboards (churn overview, revenue & retention, segments & revenue at risk).

### Business Questions Addressed
| Question | Where it's answered |
|---|---|
| Which customer segments have the highest churn rates? | `mart_churn_by_segment` (churn rate + lift vs. overall) |
| How does churn vary across contract types and payment methods? | `mart_churn_by_segment`, `sql/analysis_queries.sql` #4, #6 |
| What is MRR, and how much revenue is at risk from churn? | `mart_kpi_summary`, `mart_revenue_at_risk` |
| Which tenure groups are more likely to discontinue service? | `mart_churn_by_segment` (Tenure group), query #5 |
| Which segments offer opportunities for better retention? | `dim_customers.churn_risk_tier`, query #9 |

---

### Repository layout

```
├── etl/                      Python ETL package
│   ├── config.py             settings from env vars
│   ├── extract.py            read + schema-check the CSV
│   ├── validate.py           data-quality checks (errors stop the run)
│   ├── transform.py          clean + split into customers / subscriptions / transactions
│   ├── load.py               TRUNCATE + COPY into PostgreSQL raw schema
│   └── pipeline.py           CLI: python -m etl.pipeline
├── airflow/dags/             churn_revenue_pipeline.py
├── dbt/churn_analytics/      dbt project (models, macros, tests, analyses)
├── sql/
│   ├── ddl/                  raw tables (also run by the Postgres container on first start)
│   ├── validation_checks.sql post-load checks
│   └── analysis_queries.sql  business-question queries on the marts
├── notebooks/                01 understanding · 02 cleaning · 03 churn & revenue analysis
├── tableau/                  dashboard guide; extracts/ written by the pipeline
├── scripts/                  synthetic sample generator, Tableau CSV export
├── tests/                    pytest suite for the ETL
├── data/sample/              500-row SYNTHETIC sample in the Telco format
├── docker-compose.yml        Postgres + Airflow
└── Makefile                  local shortcuts (make help)
```

### Data model

**Raw (loaded by Python)**

| Table | Grain | Notes |
|---|---|---|
| `raw.customers` | customer | demographics, tenure, churn flag |
| `raw.subscriptions` | customer (1:1) | contract, services, payment, `monthly_charges`, `total_charges`, `start_month`, `end_month`, `status` |
| `raw.transactions` | customer × billing month | derived: `total_charges` spread evenly over `tenure` months ending at `SNAPSHOT_MONTH`; sums back exactly to `total_charges` |
| `raw.etl_run_log` | load run | row counts per load |

**dbt**

| Layer | Models |
|---|---|
| staging (views) | `stg_customers`, `stg_subscriptions`, `stg_transactions`: renamed, typed, Yes/No → boolean |
| intermediate (views) | `int_customer_subscriptions` (segments, tenure group, add-on count), `int_customer_revenue` (lifetime revenue) |
| marts (tables) | `dim_customers`, `fct_monthly_revenue`, `mart_churn_by_segment`, `mart_revenue_at_risk`, `mart_kpi_summary` |

**Churn risk score** (`dim_customers`): a transparent rule-based score from 0 to 11. Month-to-month +3, electronic check +2, tenure < 12 months +2, fiber optic +1, internet without security/tech support +1, senior +1, paperless billing +1. Tiers: High ≥ 7, Medium 4–6, Low ≤ 3. Thresholds live in `dbt_project.yml` vars.

### Getting the data

The pipeline uses the public **IBM Telco Customer Churn** dataset (7,043 customers, 21 columns). Download `WA_Fn-UseC_-Telco-Customer-Churn.csv` from [Kaggle](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) and save it as:

```
data/raw/WA_Fn-UseC_-Telco-Customer-Churn.csv
```

(`data/WA_Fn-UseC_-Telco-Customer-Churn.csv`, where the notebooks look, also works.) Raw data is git-ignored.

No dataset yet? `data/sample/telco_customer_churn_sample.csv` is a **synthetic** 500-row file in the same format. It lets you run everything end to end, but its numbers are not real findings.

### Run it with Docker (recommended)

```bash
cp .env.example .env
docker compose up -d --build        # Postgres on :5432, Airflow UI on :8080 (admin / admin)
```

The first Postgres start creates the `airflow` metadata DB and the `raw` tables. In the Airflow UI, unpause and trigger **`customer_churn_revenue_pipeline`**. To run on the sample, set `RAW_DATA_PATH=/opt/project/data/sample/telco_customer_churn_sample.csv` in `docker-compose.yml`.

### Run it locally (no Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m venv .dbt-venv && .dbt-venv/bin/pip install -r requirements-dbt.txt   # dbt in its own venv
cp .env.example .env                 # point at your PostgreSQL

make db-init                         # create raw tables
make etl                             # or: make etl-sample
make validate                        # SQL checks
make dbt-run dbt-test DBT=.dbt-venv/bin/dbt
make export-tableau                  # CSVs for Tableau Public
```

Other commands: `make test` (pytest), `make dbt-docs` (lineage graph), `python -m etl.pipeline --skip-load` (write `data/processed/*.csv` only).

### Data-quality checks

| Stage | Checks |
|---|---|
| Python, before load (`etl/validate.py`) | required columns; blank / duplicate / conflicting IDs; allowed values for every categorical column; numeric types and ranges; blank `TotalCharges` allowed only when tenure = 0 (set to 0.00, since nothing has been billed); add-ons consistent with internet/phone service |
| SQL, after load (`sql/validation_checks.sql`) | row counts, duplicates, orphans, churn ↔ status match, transactions reconcile to `total_charges`, transactions inside the subscription window |
| dbt (`dbt test`) | source + model tests (unique, not_null, accepted_values, relationships, `between`, `non_negative`, `unique_combination`) and singular tests (reconciliation, months billed = tenure, segments cover all customers) |

### Notes & assumptions
* The Telco data is a **single snapshot**. Monthly transactions are reconstructed from tenure and TotalCharges, so all churn falls in the snapshot month; the monthly trend shows how revenue built up, not historical churn by month.
* For the 11 customers with tenure 0, `TotalCharges` is blank. The ETL sets it to 0.00 rather than the median (notebook 02's approach), because those customers haven't been billed yet.
* Airflow 2.10 + dbt 1.9 (dbt runs in a separate virtualenv inside the image to avoid dependency conflicts).
