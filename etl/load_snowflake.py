"""Load the ETL output into Snowflake (RAW schema), so the same dbt models can run there.

    python -m etl.load_snowflake                    # load data/processed/*.csv
    python -m etl.load_snowflake --run-transform    # rebuild them from the raw CSV first

Reads connection settings from environment variables (see .env.example) and
authenticates with a key pair (README > Running on Snowflake). It creates the
warehouse, database and RAW schema if they don't exist, then replaces the
CUSTOMERS, SUBSCRIPTIONS and TRANSACTIONS tables using ``write_pandas``
(Parquet upload + COPY INTO). Per-table load times are logged and written to
docs/benchmarks/load_snowflake.json for the runtime comparison.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import time
from pathlib import Path

import pandas as pd

from etl.config import PROJECT_ROOT, get_settings
from etl.pipeline import read_processed, run_transform

log = logging.getLogger("etl.load_snowflake")

LOAD_ORDER = ["customers", "subscriptions", "transactions"]
BENCHMARK_DIR = PROJECT_ROOT / "docs" / "benchmarks"


def _env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if not value:
        raise SystemExit(f"Missing environment variable {name}. See .env.example (Snowflake section).")
    return value


def snowflake_settings() -> dict[str, str]:
    return {
        "account": _env("SNOWFLAKE_ACCOUNT"),
        "user": _env("SNOWFLAKE_USER"),
        "private_key_file": str(Path(_env("SNOWFLAKE_PRIVATE_KEY_PATH")).expanduser()),
        "role": _env("SNOWFLAKE_ROLE", "SYSADMIN"),
        "warehouse": _env("SNOWFLAKE_WAREHOUSE", "CHURN_WH"),
        "database": _env("SNOWFLAKE_DATABASE", "CHURN_ANALYTICS"),
        "schema": _env("SNOWFLAKE_RAW_SCHEMA", "RAW"),
    }


def prepare_frame(df: pd.DataFrame, loaded_at: pd.Timestamp) -> pd.DataFrame:
    """Upper-case column names so Snowflake stores them unquoted (dbt's lower-case
    references then resolve), and add the _loaded_at audit column."""
    out = df.copy()
    out["_loaded_at"] = loaded_at
    out.columns = [c.upper() for c in out.columns]
    return out


def bootstrap(cur, cfg: dict[str, str]) -> None:
    cur.execute(
        f"CREATE WAREHOUSE IF NOT EXISTS {cfg['warehouse']} WITH WAREHOUSE_SIZE = XSMALL "
        "AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE"
    )
    cur.execute(f"USE WAREHOUSE {cfg['warehouse']}")
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {cfg['database']}")
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {cfg['database']}.{cfg['schema']}")
    cur.execute(f"USE SCHEMA {cfg['database']}.{cfg['schema']}")


def load(tables: dict[str, pd.DataFrame], cfg: dict[str, str]) -> dict[str, dict]:
    import snowflake.connector
    from snowflake.connector.pandas_tools import write_pandas

    loaded_at = pd.Timestamp.now(tz="UTC").tz_localize(None)
    results: dict[str, dict] = {}
    conn = snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], private_key_file=cfg["private_key_file"],
        role=cfg["role"], session_parameters={"QUERY_TAG": "churn_analytics_etl"},
    )
    try:
        cur = conn.cursor()
        bootstrap(cur, cfg)
        for name in LOAD_ORDER:
            df = prepare_frame(tables[name], loaded_at)
            start = time.perf_counter()
            ok, _, nrows, _ = write_pandas(
                conn, df, table_name=name.upper(), database=cfg["database"], schema=cfg["schema"],
                auto_create_table=True, overwrite=True, quote_identifiers=False,
                use_logical_type=True,
            )
            seconds = round(time.perf_counter() - start, 2)
            if not ok:
                raise RuntimeError(f"write_pandas failed for {name}")
            count = cur.execute(f"SELECT COUNT(*) FROM {name.upper()}").fetchone()[0]
            if count != len(df):
                raise RuntimeError(f"{name}: wrote {len(df)} rows but table has {count}")
            results[name] = {"rows": int(nrows), "seconds": seconds}
            log.info("Loaded %s rows into %s.%s.%s in %.2fs",
                     nrows, cfg["database"], cfg["schema"], name.upper(), seconds)
    finally:
        conn.close()
    return results


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--processed-dir", type=Path, default=settings.processed_dir)
    parser.add_argument("--run-transform", action="store_true",
                        help="rebuild data/processed from the raw CSV before loading")
    args = parser.parse_args(argv)

    if args.run_transform:
        run_transform(settings.raw_data_path, args.processed_dir, settings.snapshot_month)

    cfg = snowflake_settings()
    started = time.perf_counter()
    results = load(read_processed(args.processed_dir), cfg)
    total = round(time.perf_counter() - started, 2)

    BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)
    out = BENCHMARK_DIR / "load_snowflake.json"
    out.write_text(json.dumps({"total_seconds": total, "tables": results,
                               "warehouse": cfg["warehouse"]}, indent=2) + "\n")
    log.info("Snowflake load finished in %.2fs (details in %s)", total, out)


if __name__ == "__main__":
    main()
