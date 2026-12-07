"""Load step: write the source tables into the warehouse ``raw`` schema.

Tables are created by ``sql/ddl/01_create_raw_tables.sql``. Each run is a full
refresh: TRUNCATE + bulk COPY inside a single transaction, so dbt views that
depend on the raw tables never see a half-loaded state and never get dropped.

The loader also works against a plain ``sqlite3`` connection (used by tests).
"""

from __future__ import annotations

import csv
import io
import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any

import pandas as pd

log = logging.getLogger(__name__)

LOAD_ORDER = ["customers", "subscriptions", "transactions"]


def _pg_copy(table, conn, keys, data_iter):  # pandas `method=` callable
    """Bulk insert via PostgreSQL COPY (much faster than INSERTs)."""
    dbapi_conn = conn.connection
    with dbapi_conn.cursor() as cur:
        buf = io.StringIO()
        csv.writer(buf).writerows(data_iter)
        buf.seek(0)
        cols = ", ".join(f'"{k}"' for k in keys)
        name = f'"{table.schema}"."{table.name}"' if table.schema else f'"{table.name}"'
        cur.copy_expert(f"COPY {name} ({cols}) FROM STDIN WITH CSV", buf)


def _with_audit(df: pd.DataFrame, loaded_at: datetime) -> pd.DataFrame:
    out = df.copy()
    out["_loaded_at"] = loaded_at
    return out


def load_sqlite(tables: dict[str, pd.DataFrame], conn: sqlite3.Connection) -> dict[str, int]:
    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None)
    counts: dict[str, int] = {}
    with conn:
        for name in LOAD_ORDER:
            df = _with_audit(tables[name], loaded_at)
            conn.execute(f'DROP TABLE IF EXISTS "{name}"')
            df.to_sql(name, conn, index=False)
            counts[name] = len(df)
    return counts


def load_postgres(tables: dict[str, pd.DataFrame], engine: Any, schema: str = "raw") -> dict[str, int]:
    from sqlalchemy import text

    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None)
    counts: dict[str, int] = {}
    with engine.begin() as conn:  # one transaction for the whole refresh
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
        conn.execute(text(
            f'CREATE TABLE IF NOT EXISTS "{schema}".etl_run_log ('
            "run_id BIGSERIAL PRIMARY KEY, loaded_at TIMESTAMP NOT NULL, "
            "customers_rows INTEGER NOT NULL, subscriptions_rows INTEGER NOT NULL, "
            "transactions_rows INTEGER NOT NULL)"
        ))
        existing = set(
            conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema = :s"),
                {"s": schema},
            ).scalars()
        )
        to_truncate = [n for n in LOAD_ORDER if n in existing]
        if to_truncate:
            names = ", ".join(f'"{schema}"."{n}"' for n in to_truncate)
            conn.execute(text(f"TRUNCATE {names}"))

        for name in LOAD_ORDER:
            df = _with_audit(tables[name], loaded_at)
            df.to_sql(name, conn, schema=schema, if_exists="append", index=False,
                      method=_pg_copy, chunksize=50_000)
            counts[name] = len(df)
            log.info("Loaded %s rows into %s.%s", len(df), schema, name)

        conn.execute(
            text(
                f'INSERT INTO "{schema}".etl_run_log '
                "(loaded_at, customers_rows, subscriptions_rows, transactions_rows) "
                "VALUES (:ts, :c, :s, :t)"
            ),
            {"ts": loaded_at, "c": counts["customers"], "s": counts["subscriptions"],
             "t": counts["transactions"]},
        )
    return counts


def get_engine(database_url: str):
    from sqlalchemy import create_engine

    return create_engine(database_url, pool_pre_ping=True)
