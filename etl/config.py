"""Runtime configuration, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_FILENAME = "WA_Fn-UseC_-Telco-Customer-Churn.csv"


def _default_raw_path() -> Path:
    """data/raw/<file> is preferred; data/<file> is what the notebooks use."""
    preferred = DATA_DIR / "raw" / RAW_FILENAME
    legacy = DATA_DIR / RAW_FILENAME
    if not preferred.exists() and legacy.exists():
        return legacy
    return preferred


def _parse_date(value: str | None, default: date) -> date:
    if not value:
        return default
    return date.fromisoformat(value)


@dataclass(frozen=True)
class Settings:
    raw_data_path: Path = field(
        default_factory=lambda: Path(os.getenv("RAW_DATA_PATH", str(_default_raw_path())))
    )
    processed_dir: Path = field(
        default_factory=lambda: Path(os.getenv("PROCESSED_DIR", str(DATA_DIR / "processed")))
    )
    # The Telco dataset is a single snapshot. Every customer's history is laid
    # out backwards from this month (first day of the month).
    snapshot_month: date = field(
        default_factory=lambda: _parse_date(os.getenv("SNAPSHOT_MONTH"), date(2024, 12, 1))
    )
    raw_schema: str = field(default_factory=lambda: os.getenv("RAW_SCHEMA", "raw"))

    pg_host: str = field(default_factory=lambda: os.getenv("POSTGRES_HOST", "localhost"))
    pg_port: int = field(default_factory=lambda: int(os.getenv("POSTGRES_PORT", "5432")))
    pg_db: str = field(default_factory=lambda: os.getenv("POSTGRES_DB", "churn_analytics"))
    pg_user: str = field(default_factory=lambda: os.getenv("POSTGRES_USER", "analytics"))
    pg_password: str = field(default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "analytics"))

    @property
    def database_url(self) -> str:
        explicit = os.getenv("DATABASE_URL")
        if explicit:
            return explicit
        return (
            f"postgresql+psycopg2://{self.pg_user}:{self.pg_password}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_db}"
        )


def get_settings() -> Settings:
    return Settings()
