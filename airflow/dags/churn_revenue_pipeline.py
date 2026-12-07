"""Airflow DAG: Customer Churn & Revenue Analytics pipeline.

    check_source_file
        -> extract_and_validate
        -> transform
        -> load_to_postgres
        -> sql_validation_checks
        -> dbt_source_freshness
        -> dbt_run_staging -> dbt_run_intermediate -> dbt_run_marts
        -> dbt_test
        -> export_tableau_extracts

Runs daily at 06:00 UTC. Retries twice with a 5-minute delay; any failed
validation (Python or SQL) or dbt test stops the run before Tableau data is
refreshed, so dashboards never show partially-loaded data.
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.exceptions import AirflowFailException
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.sensors.filesystem import FileSensor

PROJECT_DIR = Path(os.getenv("PROJECT_DIR", "/opt/project"))
sys.path.insert(0, str(PROJECT_DIR))

DBT_DIR = PROJECT_DIR / "dbt" / "churn_analytics"
DBT = f"cd {DBT_DIR} && dbt --no-use-colors"
DBT_FLAGS = f"--profiles-dir {DBT_DIR} --project-dir {DBT_DIR}"

log = logging.getLogger(__name__)


def _settings():
    from etl.config import get_settings

    return get_settings()


def extract_and_validate(**_):
    from etl.pipeline import run_extract_validate

    s = _settings()
    report = run_extract_validate(s.raw_data_path, s.processed_dir)
    log.info(report.summary())
    return {"rows": report.total_rows, "warnings": len(report.warnings)}


def transform(**context):
    from etl.pipeline import run_transform

    s = _settings()
    snapshot = context["params"].get("snapshot_month") or s.snapshot_month.isoformat()
    data = run_transform(s.raw_data_path, s.processed_dir, date.fromisoformat(snapshot))
    return {name: len(df) for name, df in data.tables().items()}


def load_to_postgres(**_):
    from etl.pipeline import run_load

    s = _settings()
    return run_load(s.processed_dir, s)


def sql_validation_checks(**_):
    import pandas as pd
    from sqlalchemy import text

    from etl.load import get_engine

    sql = (PROJECT_DIR / "sql" / "validation_checks.sql").read_text()
    with get_engine(_settings().database_url).connect() as conn:
        results = pd.read_sql(text(sql), conn)
    log.info("\n%s", results.to_string(index=False))
    failed = results[results["failed_rows"] > 0]
    if not failed.empty:
        raise AirflowFailException(
            "SQL validation failed: " + ", ".join(f"{r.check_name}={r.failed_rows}" for r in failed.itertuples())
        )


def export_tableau_extracts(**_):
    from scripts.export_tableau_extracts import export

    return export(PROJECT_DIR / "tableau" / "extracts")


default_args = {
    "owner": "analytics",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
}

with DAG(
    dag_id="customer_churn_revenue_pipeline",
    description="CSV -> Python ETL -> PostgreSQL -> dbt -> Tableau extracts",
    default_args=default_args,
    start_date=datetime(2024, 1, 1),
    schedule="0 6 * * *",
    catchup=False,
    max_active_runs=1,
    params={"snapshot_month": None},
    tags=["churn", "revenue", "dbt"],
) as dag:
    check_source_file = FileSensor(
        task_id="check_source_file",
        filepath=str(_settings().raw_data_path),
        fs_conn_id="fs_default",
        poke_interval=60,
        timeout=60 * 30,
        mode="reschedule",
    )

    t_extract = PythonOperator(task_id="extract_and_validate", python_callable=extract_and_validate)
    t_transform = PythonOperator(task_id="transform", python_callable=transform)
    t_load = PythonOperator(task_id="load_to_postgres", python_callable=load_to_postgres)
    t_sql_checks = PythonOperator(task_id="sql_validation_checks", python_callable=sql_validation_checks)

    t_freshness = BashOperator(task_id="dbt_source_freshness",
                               bash_command=f"{DBT} source freshness {DBT_FLAGS}")
    t_stg = BashOperator(task_id="dbt_run_staging",
                         bash_command=f"{DBT} run --select staging {DBT_FLAGS}")
    t_int = BashOperator(task_id="dbt_run_intermediate",
                         bash_command=f"{DBT} run --select intermediate {DBT_FLAGS}")
    t_marts = BashOperator(task_id="dbt_run_marts",
                           bash_command=f"{DBT} run --select marts {DBT_FLAGS}")
    t_test = BashOperator(task_id="dbt_test", bash_command=f"{DBT} test {DBT_FLAGS}")

    t_export = PythonOperator(task_id="export_tableau_extracts", python_callable=export_tableau_extracts)

    (
        check_source_file
        >> t_extract
        >> t_transform
        >> t_load
        >> t_sql_checks
        >> t_freshness
        >> t_stg
        >> t_int
        >> t_marts
        >> t_test
        >> t_export
    )
