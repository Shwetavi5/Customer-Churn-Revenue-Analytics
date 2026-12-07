"""Run the ETL end to end.

    python -m etl.pipeline                 # extract -> validate -> transform -> load
    python -m etl.pipeline --skip-load     # stop after writing data/processed/*.csv
    python -m etl.pipeline --source data/sample/telco_customer_churn_sample.csv

Each step is also exposed as a function so Airflow can run them as separate tasks.
"""

from __future__ import annotations

import argparse
import logging
from datetime import date
from pathlib import Path

import pandas as pd

from etl.config import Settings, get_settings
from etl.extract import extract_csv
from etl.transform import TransformedData, transform
from etl.validate import ValidationReport, validate_or_raise

log = logging.getLogger("etl.pipeline")


def run_extract_validate(source: Path, processed_dir: Path) -> ValidationReport:
    raw = extract_csv(source)
    report = validate_or_raise(raw)
    processed_dir.mkdir(parents=True, exist_ok=True)
    report.to_frame().to_csv(processed_dir / "validation_report.csv", index=False)
    return report


def run_transform(source: Path, processed_dir: Path, snapshot_month: date) -> TransformedData:
    raw = extract_csv(source)
    validate_or_raise(raw)
    data = transform(raw, snapshot_month)

    processed_dir.mkdir(parents=True, exist_ok=True)
    data.clean.to_csv(processed_dir / "cleaned_customer_churn.csv", index=False)
    for name, df in data.tables().items():
        df.to_csv(processed_dir / f"{name}.csv", index=False)
    log.info("Wrote processed files to %s", processed_dir)
    return data


def read_processed(processed_dir: Path) -> dict[str, pd.DataFrame]:
    tables = {}
    for name, dates in {
        "customers": [],
        "subscriptions": ["start_month", "end_month"],
        "transactions": ["billing_month"],
    }.items():
        df = pd.read_csv(processed_dir / f"{name}.csv", dtype={"customer_id": str},
                         parse_dates=dates)
        for col in dates:
            df[col] = df[col].dt.date.where(df[col].notna(), None)
        tables[name] = df
    return tables


def run_load(processed_dir: Path, settings: Settings) -> dict[str, int]:
    from etl.load import get_engine, load_postgres

    tables = read_processed(processed_dir)
    engine = get_engine(settings.database_url)
    return load_postgres(tables, engine, schema=settings.raw_schema)


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=settings.raw_data_path)
    parser.add_argument("--processed-dir", type=Path, default=settings.processed_dir)
    parser.add_argument("--snapshot-month", type=date.fromisoformat, default=settings.snapshot_month)
    parser.add_argument("--skip-load", action="store_true", help="don't write to PostgreSQL")
    args = parser.parse_args(argv)

    run_transform(args.source, args.processed_dir, args.snapshot_month)
    if not args.skip_load:
        counts = run_load(args.processed_dir, settings)
        log.info("Load complete: %s", counts)


if __name__ == "__main__":
    main()
