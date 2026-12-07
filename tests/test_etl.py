import sqlite3
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from etl.extract import EXPECTED_COLUMNS, SourceFileError, extract_csv  # noqa: E402
from etl.load import load_sqlite  # noqa: E402
from etl.pipeline import read_processed, run_transform  # noqa: E402
from etl.transform import transform  # noqa: E402
from etl.validate import DataValidationError, validate, validate_or_raise  # noqa: E402
from make_sample_data import make_sample  # noqa: E402

SNAPSHOT = date(2024, 12, 1)
SAMPLE = ROOT / "data" / "sample" / "telco_customer_churn_sample.csv"


@pytest.fixture
def raw() -> pd.DataFrame:
    return make_sample(300, seed=7).astype(str)[EXPECTED_COLUMNS]


def test_sample_file_is_valid():
    df = extract_csv(SAMPLE)
    assert validate(df).ok


def test_missing_file_raises(tmp_path):
    with pytest.raises(SourceFileError):
        extract_csv(tmp_path / "nope.csv")


def test_missing_column_raises(tmp_path, raw):
    p = tmp_path / "bad.csv"
    raw.drop(columns=["Churn"]).to_csv(p, index=False)
    with pytest.raises(SourceFileError):
        extract_csv(p)


def test_blank_total_charges_for_new_customers_is_only_a_warning(raw):
    raw.loc[0, ["tenure", "TotalCharges"]] = ["0", " "]
    report = validate(raw)
    assert report.ok
    assert any(w.name == "total_charges_blank_for_new_customers" for w in report.warnings)


@pytest.mark.parametrize("col,value,check", [
    ("Contract", "Weekly", "accepted_values__Contract"),
    ("MonthlyCharges", "abc", "monthly_charges_is_numeric"),
    ("tenure", "-3", "tenure_in_range_0_120"),
])
def test_invalid_values_fail(raw, col, value, check):
    raw.loc[3, col] = value
    with pytest.raises(DataValidationError) as exc:
        validate_or_raise(raw)
    assert check in {r.name for r in exc.value.report.errors}


def test_blank_total_for_existing_customer_fails(raw):
    raw.loc[5, ["tenure", "TotalCharges"]] = ["12", " "]
    assert "total_charges_blank_for_existing_customers" in {r.name for r in validate(raw).errors}


def test_conflicting_duplicate_id_fails_but_exact_duplicate_is_dropped(raw):
    exact = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    assert validate(exact).ok
    assert len(transform(exact, SNAPSHOT).customers) == len(raw)

    conflict = exact.copy()
    conflict.loc[len(conflict) - 1, "gender"] = "Female" if raw.loc[0, "gender"] == "Male" else "Male"
    assert "customer_id_unique" in {r.name for r in validate(conflict).errors}


def test_transactions_reconcile_to_total_charges(raw):
    data = transform(raw, SNAPSHOT)
    by_cust = data.transactions.groupby("customer_id")["amount"].sum().round(2)
    expected = data.subscriptions.set_index("customer_id")["total_charges"]
    expected = expected[expected > 0]
    pd.testing.assert_series_equal(by_cust.sort_index(), expected.sort_index(), check_names=False)


def test_transaction_counts_and_months(raw):
    data = transform(raw, SNAPSHOT)
    counts = data.transactions.groupby("customer_id").size()
    tenure = data.customers.set_index("customer_id")["tenure_months"]
    assert (counts == tenure[counts.index]).all()
    assert data.transactions["billing_month"].max() == SNAPSHOT
    assert data.transactions["transaction_id"].is_unique
    assert (data.transactions["amount"] > 0).all()


def test_subscription_status_and_dates(raw):
    data = transform(raw, SNAPSHOT)
    subs = data.subscriptions.merge(data.customers[["customer_id", "churn"]], on="customer_id")
    assert ((subs["status"] == "Churned") == (subs["churn"] == "Yes")).all()
    assert subs.loc[subs["status"] == "Churned", "end_month"].eq(SNAPSHOT).all()
    assert subs.loc[subs["status"] == "Active", "end_month"].isna().all()
    first_txn = data.transactions.groupby("subscription_id")["billing_month"].min()
    starts = subs.set_index("subscription_id")["start_month"]
    assert (first_txn == starts[first_txn.index]).all()


def test_snapshot_must_be_first_of_month(raw):
    with pytest.raises(ValueError):
        transform(raw, date(2024, 12, 15))


def test_end_to_end_to_sqlite(tmp_path):
    run_transform(SAMPLE, tmp_path, SNAPSHOT)
    tables = read_processed(tmp_path)
    conn = sqlite3.connect(":memory:")
    counts = load_sqlite(tables, conn)
    assert counts["customers"] == counts["subscriptions"] > 0
    orphans = conn.execute(
        "SELECT COUNT(*) FROM transactions t LEFT JOIN customers c USING (customer_id) "
        "WHERE c.customer_id IS NULL"
    ).fetchone()[0]
    assert orphans == 0
    churn_rate = conn.execute("SELECT AVG(churn = 'Yes') FROM customers").fetchone()[0]
    assert 0 < churn_rate < 1
