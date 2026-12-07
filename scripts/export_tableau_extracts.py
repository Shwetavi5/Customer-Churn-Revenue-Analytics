"""Export dbt marts to CSV for Tableau (Public/Desktop without a live DB connection).

    python scripts/export_tableau_extracts.py --out tableau/extracts

Tableau Desktop users can instead connect straight to PostgreSQL and use the
``marts`` schema (see tableau/README.md).
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from etl.config import get_settings  # noqa: E402
from etl.load import get_engine  # noqa: E402

MARTS = [
    "dim_customers",
    "fct_monthly_revenue",
    "mart_churn_by_segment",
    "mart_revenue_at_risk",
    "mart_kpi_summary",
]

log = logging.getLogger("export_tableau_extracts")


def export(out_dir: Path, schema: str = "marts") -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    engine = get_engine(get_settings().database_url)
    counts = {}
    with engine.connect() as conn:
        for name in MARTS:
            df = pd.read_sql_table(name, conn, schema=schema)
            df.to_csv(out_dir / f"{name}.csv", index=False)
            counts[name] = len(df)
            log.info("Exported %s rows -> %s", len(df), out_dir / f"{name}.csv")
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("tableau/extracts"))
    parser.add_argument("--schema", default="marts")
    args = parser.parse_args()
    export(args.out, args.schema)


if __name__ == "__main__":
    main()
