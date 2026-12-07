"""Extract step: read the raw Telco CSV exactly as delivered."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

EXPECTED_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
    "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity",
    "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV",
    "StreamingMovies", "Contract", "PaperlessBilling", "PaymentMethod",
    "MonthlyCharges", "TotalCharges", "Churn",
]


class SourceFileError(Exception):
    """Raised when the source file is missing or has the wrong shape."""


def extract_csv(path: Path | str) -> pd.DataFrame:
    """Read every column as text so validation sees the data untouched.

    TotalCharges contains blank strings (" ") for brand-new customers, which
    pandas would otherwise hide by guessing types.
    """
    path = Path(path)
    if not path.exists():
        raise SourceFileError(
            f"Source file not found: {path}. Download the IBM Telco Customer Churn "
            "dataset into data/raw/ (see README > Getting the data)."
        )

    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]

    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if missing:
        raise SourceFileError(f"Source file is missing columns: {missing}")

    log.info("Extracted %s rows x %s columns from %s", len(df), len(df.columns), path)
    return df[EXPECTED_COLUMNS]
