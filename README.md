## End-to-End Customer Churn & Revenue Analytics Pipeline

**Technologies:** Python | SQL | PostgreSQL | Snowflake | Apache Airflow | dbt | Tableau | Docker

### Project Overview
An end-to-end data engineering and analytics pipeline that processes customer, subscription and transaction data, analyzes customer churn patterns, and produces analytics-ready tables for Tableau dashboards.

```
CSV data source ─► Python ETL ─► PostgreSQL (raw) ─► dbt (staging ► intermediate ► marts) ─► Tableau
   (extract, validate, transform, load)        ▲ orchestrated & scheduled by Apache Airflow (Docker) ▲
```

The same dbt project also runs on **Snowflake** with identical results (see *Warehouse portability* below).

### 📊 Dashboard

**[View the interactive dashboard on Tableau Public →](https://public.tableau.com/app/profile/fnu.shwetarni/viz/CustomerChurnRevenueAnalytics_17966846518900/CustomerChurnOverview)**

[![Customer Churn Overview dashboard](docs/images/churn_overview_dashboard.png)](https://public.tableau.com/app/profile/fnu.shwetarni/viz/CustomerChurnRevenueAnalytics_17966846518900/CustomerChurnOverview)

The workbook is in [`tableau/customer_churn_revenue.twbx`](tableau/customer_churn_revenue.twbx).

### 🔑 Key Findings
Results from the full IBM Telco dataset (7,043 customers) after running the pipeline:

| Metric | Value |
|---|---|
| Customers | 7,043 |
| Churn rate | **26.5%** (1,869 customers) |
| Active monthly recurring revenue (MRR) | $316,986 |
| MRR lost to churn | **$139,131** (~$1.67M per year) |
| MRR at risk (active, high-risk customers) | $67,170 (~$806K per year) |

1. **Revenue churn is higher than customer churn.** Churned customers paid **$74.44/month** on average vs. **$61.27** for retained customers, so **30.5% of MRR** was lost compared with 26.5% of customers.
2. **Contract type is the strongest driver.** Month-to-month customers churn at **42.7%**, compared with **11.3%** on one-year and **2.8%** on two-year contracts. Month-to-month customers account for **87% of lost MRR**.
3. **The first year is the riskiest.** Customers in their first 12 months churn at **48.3%**, falling to **9.5%** after four years.
4. **Payment method matters.** Electronic-check customers churn at **45.3%**, roughly 3x the rate of customers on automatic bank transfer (16.7%) or credit card (15.2%).
5. **Fiber-optic and senior customers churn more:** 41.9% and 41.7% respectively.
6. **The risk score separates customers well.** Customers scored *High* risk churned at **57.6%**, 2.2x the overall rate, and they account for 68% of lost MRR.
7. **There is a clear retention target.** **906 active customers** are high-risk, worth $67K MRR. **711 of them** are month-to-month + electronic check, which is about 80% of the revenue at risk.

### 💡 Recommendations
- **Move month-to-month customers onto annual contracts**, for example with a discount or added service for committing, starting with the 711 month-to-month + electronic-check customers.
- **Encourage automatic payment.** A small incentive to switch from electronic check to auto-pay targets the payment method with the highest churn.
- **Invest in the first 12 months.** Onboarding, check-ins and bundled security/tech support for new customers, where churn is highest.
- **Track the high-risk segment monthly.** Use `dim_customers.churn_risk_tier` as a retention target list, and measure whether churn in that segment falls.

> Caveat: the dataset is a single snapshot, so these are associations, not proven causes, and the monthly revenue trend is reconstructed from tenure (see *Notes & assumptions*).

### ❄️ Warehouse portability: PostgreSQL + Snowflake
The same dbt project (10 models, 60 tests) runs unchanged on both warehouses. Data was loaded into a Snowflake trial account with a Python `write_pandas` loader (key-pair auth, ~228K rows in 22 s), and the Snowflake KPIs match PostgreSQL exactly.

| `dbt build` (warm run) | PostgreSQL 16 (local Docker) | Snowflake (X-Small) |
|---|---:|---:|
| Wall-clock | **3.9 s** | **12.6 s** |
| Models / tests | 3.6 s / 6.1 s | 7.3 s / 19.0 s |
| Passed / failed | 70 / 0 | 70 / 0 |

At this data size, per-query overhead (compilation, network round-trip, scheduling) dominates, so local PostgreSQL is faster. The gap is smallest on the heaviest model, `fct_monthly_revenue` (0.94 s vs 1.29 s). Full numbers and method: [`docs/benchmarks/dbt_runtime_comparison.md`](docs/benchmarks/dbt_runtime_comparison.md).

### Key Features & Implementation

1. **Data Ingestion & ETL** (`etl/`): Python reads the source CSV, runs 30 validation checks, cleans it, splits it into `customers`, `subscriptions` and `transactions`, and bulk-loads PostgreSQL with `COPY` in a single transaction. A second loader (`etl/load_snowflake.py`) loads the same tables into Snowflake.
2. **Workflow Orchestration** (`airflow/dags/`): an Airflow DAG runs file sensor ► extract & validate ► transform ► load ► SQL checks ► dbt freshness/run/test ► Tableau export, with retries and a daily schedule.
3. **Data Transformation & Modeling** (`dbt/churn_analytics/`): dbt models in staging, intermediate and mart layers, built from modular SQL and macros. Cross-database macros let the same models run on PostgreSQL and Snowflake (`--target snowflake`).
4. **Data Quality & Validation**: Python checks before load, SQL checks after load (`sql/validation_checks.sql`), and 60 dbt tests (unique, not-null, accepted values, relationships, ranges, and reconciliation tests).
5. **Business Intelligence & Analytics** (`tableau/`): marts built for Tableau, a CSV export for Tableau Public, and a [published Tableau dashboard](https://public.tableau.com/app/profile/fnu.shwetarni/viz/CustomerChurnRevenueAnalytics_17966846518900/CustomerChurnOverview) of churn by contract, tenure and payment method with KPI tiles.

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

The first Postgres start creates the `airflow` metadata DB and the `raw` tables.

> **Port 5432 already in use?** If you already run PostgreSQL locally, `docker compose up` fails with `address already in use`. Change the Postgres port mapping in `docker-compose.yml` to a free port (e.g. `"55432:5432"`) and set `POSTGRES_PORT` to the same value in `.env`. Airflow is unaffected, because it connects inside Docker. In the Airflow UI, unpause and trigger **`customer_churn_revenue_pipeline`**. To run on the sample, set `RAW_DATA_PATH=/opt/project/data/sample/telco_customer_churn_sample.csv` in `docker-compose.yml`.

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

### Running on Snowflake

The same dbt models also run on Snowflake (`--target snowflake`); only the load step differs. All model SQL is written to compile on both warehouses (see `macros/cross_db.sql`).

```
data/processed/*.csv ─► etl/load_snowflake.py (write_pandas → RAW) ─► dbt build --target snowflake ─► STAGING / INTERMEDIATE / MARTS
```

1. **Key pair** (Snowflake requires MFA for password sign-ins, which would prompt on every dbt connection):
   ```bash
   mkdir -p ~/.snowflake && cd ~/.snowflake
   openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out rsa_key.p8 -nocrypt
   openssl rsa -in rsa_key.p8 -pubout -out rsa_key.pub
   chmod 600 rsa_key.p8
   ```
   Register the public key with `sql/snowflake/01_setup.sql` in a Snowsight worksheet.
2. **Environment:** fill in the `SNOWFLAKE_*` values in `.env` (see `.env.example`).
3. **Install:** `pip install -r requirements-dbt.txt -r requirements-snowflake.txt` (Python 3.9+).
4. **Load and build:**
   ```bash
   set -a && source .env && set +a
   python -m etl.load_snowflake                      # ~228K rows into RAW
   dbt build --project-dir dbt/churn_analytics --profiles-dir dbt/churn_analytics --target snowflake
   ```
5. **Check parity:** run `sql/snowflake/02_parity_check.sql`. The KPIs must match the PostgreSQL results.

**Runtime comparison:** `make bench-postgres bench-snowflake bench-report` builds on both targets and writes [`docs/benchmarks/dbt_runtime_comparison.md`](docs/benchmarks/dbt_runtime_comparison.md).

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
