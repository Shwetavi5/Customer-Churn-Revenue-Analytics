"""Transform step: clean the extract and split it into three source tables.

The Telco dataset is one wide snapshot (one row per customer). To model it the
way a real subscription business stores data, it is split into:

* ``customers``      - who the customer is (demographics, tenure, churn flag)
* ``subscriptions``  - what they buy and how they pay (one per customer)
* ``transactions``   - one billing record per month of tenure

Transactions are derived, not observed: each customer's ``TotalCharges`` is
spread evenly over ``tenure`` months that end at ``snapshot_month``, so the
monthly amounts always add back up exactly to ``TotalCharges``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

COLUMN_MAP = {
    "customerID": "customer_id",
    "gender": "gender",
    "SeniorCitizen": "senior_citizen",
    "Partner": "partner",
    "Dependents": "dependents",
    "tenure": "tenure_months",
    "PhoneService": "phone_service",
    "MultipleLines": "multiple_lines",
    "InternetService": "internet_service",
    "OnlineSecurity": "online_security",
    "OnlineBackup": "online_backup",
    "DeviceProtection": "device_protection",
    "TechSupport": "tech_support",
    "StreamingTV": "streaming_tv",
    "StreamingMovies": "streaming_movies",
    "Contract": "contract_type",
    "PaperlessBilling": "paperless_billing",
    "PaymentMethod": "payment_method",
    "MonthlyCharges": "monthly_charges",
    "TotalCharges": "total_charges",
    "Churn": "churn",
}

CUSTOMER_COLUMNS = [
    "customer_id", "gender", "senior_citizen", "partner", "dependents",
    "tenure_months", "churn",
]
SUBSCRIPTION_COLUMNS = [
    "subscription_id", "customer_id", "contract_type", "paperless_billing",
    "payment_method", "phone_service", "multiple_lines", "internet_service",
    "online_security", "online_backup", "device_protection", "tech_support",
    "streaming_tv", "streaming_movies", "monthly_charges", "total_charges",
    "start_month", "end_month", "status",
]
TRANSACTION_COLUMNS = [
    "transaction_id", "customer_id", "subscription_id", "billing_month",
    "amount", "payment_method",
]


@dataclass
class TransformedData:
    clean: pd.DataFrame
    customers: pd.DataFrame
    subscriptions: pd.DataFrame
    transactions: pd.DataFrame

    def tables(self) -> dict[str, pd.DataFrame]:
        return {
            "customers": self.customers,
            "subscriptions": self.subscriptions,
            "transactions": self.transactions,
        }


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Trim text, fix types, drop exact duplicates, snake_case the columns."""
    df = raw.copy()
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()

    before = len(df)
    df = df.drop_duplicates(keep="first")
    if len(df) != before:
        log.warning("Dropped %s exact duplicate rows", before - len(df))

    df = df.rename(columns=COLUMN_MAP)
    df["senior_citizen"] = df["senior_citizen"].astype(int)
    df["tenure_months"] = df["tenure_months"].astype(int)
    df["monthly_charges"] = pd.to_numeric(df["monthly_charges"]).round(2)

    # Blank TotalCharges only occurs for tenure = 0 (validated upstream):
    # these customers have not been billed yet, so lifetime charges are 0.
    total = pd.to_numeric(df["total_charges"].replace("", np.nan), errors="coerce")
    df["total_charges"] = total.fillna(0.0).round(2)
    return df.reset_index(drop=True)


def _month_offset(month: date, months: int) -> date:
    idx = month.year * 12 + (month.month - 1) + months
    return date(idx // 12, idx % 12 + 1, 1)


def build_customers(df: pd.DataFrame) -> pd.DataFrame:
    return df[CUSTOMER_COLUMNS].copy()


def build_subscriptions(df: pd.DataFrame, snapshot_month: date) -> pd.DataFrame:
    subs = df.copy()
    subs["subscription_id"] = "SUB-" + subs["customer_id"]
    # Last billed month is the snapshot month; tenure counts billed months.
    subs["start_month"] = [
        _month_offset(snapshot_month, -(max(t, 1) - 1)) for t in subs["tenure_months"]
    ]
    subs["status"] = np.where(subs["churn"].eq("Yes"), "Churned", "Active")
    subs["end_month"] = np.where(subs["status"].eq("Churned"), snapshot_month, None)
    return subs[SUBSCRIPTION_COLUMNS].reset_index(drop=True)


def build_transactions(clean_df: pd.DataFrame, subscriptions: pd.DataFrame) -> pd.DataFrame:
    """One row per customer per billed month.

    ``total_charges`` is split evenly across ``tenure_months``; the rounding
    remainder (in cents) goes on the latest month so every customer's
    transactions sum exactly to ``total_charges``.
    """
    base = clean_df[["customer_id", "tenure_months", "total_charges", "payment_method"]].merge(
        subscriptions[["customer_id", "subscription_id", "start_month"]], on="customer_id"
    )
    base = base[(base["tenure_months"] > 0) & (base["total_charges"] > 0)]
    if base.empty:
        return pd.DataFrame(columns=TRANSACTION_COLUMNS)

    n = base["tenure_months"].to_numpy()
    total_cents = np.round(base["total_charges"].to_numpy() * 100).astype(np.int64)
    per_month = total_cents // n
    remainder = total_cents - per_month * n

    rep = base.loc[base.index.repeat(n)].reset_index(drop=True)
    month_idx = np.concatenate([np.arange(k) for k in n])
    is_last = month_idx == np.repeat(n - 1, n)
    cents = np.repeat(per_month, n) + np.where(is_last, np.repeat(remainder, n), 0)

    start_idx = rep["start_month"].map(lambda d: d.year * 12 + d.month - 1).to_numpy()
    abs_idx = start_idx + month_idx
    rep["billing_month"] = [date(int(i) // 12, int(i) % 12 + 1, 1) for i in abs_idx]
    rep["amount"] = cents / 100.0
    rep["transaction_id"] = (
        "TXN-" + rep["customer_id"] + "-"
        + pd.Series(abs_idx // 12, dtype=str) + pd.Series(abs_idx % 12 + 1).map("{:02d}".format)
    )
    return rep[TRANSACTION_COLUMNS]


def transform(raw: pd.DataFrame, snapshot_month: date) -> TransformedData:
    if snapshot_month.day != 1:
        raise ValueError("snapshot_month must be the first day of a month")
    clean_df = clean(raw)
    customers = build_customers(clean_df)
    subscriptions = build_subscriptions(clean_df, snapshot_month)
    transactions = build_transactions(clean_df, subscriptions)
    log.info(
        "Transformed: %s customers, %s subscriptions, %s transactions",
        len(customers), len(subscriptions), len(transactions),
    )
    return TransformedData(clean_df, customers, subscriptions, transactions)
