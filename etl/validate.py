"""Validation step: data-quality checks on the raw extract.

Each check produces a ``CheckResult``. ``error`` results stop the pipeline;
``warning`` results are logged and the issue is handled in ``transform``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import pandas as pd

log = logging.getLogger(__name__)

YES_NO = {"Yes", "No"}
ALLOWED_VALUES: dict[str, set[str]] = {
    "gender": {"Male", "Female"},
    "SeniorCitizen": {"0", "1"},
    "Partner": YES_NO,
    "Dependents": YES_NO,
    "PhoneService": YES_NO,
    "MultipleLines": YES_NO | {"No phone service"},
    "InternetService": {"DSL", "Fiber optic", "No"},
    "OnlineSecurity": YES_NO | {"No internet service"},
    "OnlineBackup": YES_NO | {"No internet service"},
    "DeviceProtection": YES_NO | {"No internet service"},
    "TechSupport": YES_NO | {"No internet service"},
    "StreamingTV": YES_NO | {"No internet service"},
    "StreamingMovies": YES_NO | {"No internet service"},
    "Contract": {"Month-to-month", "One year", "Two year"},
    "PaperlessBilling": YES_NO,
    "PaymentMethod": {
        "Electronic check", "Mailed check",
        "Bank transfer (automatic)", "Credit card (automatic)",
    },
    "Churn": YES_NO,
}


@dataclass
class CheckResult:
    name: str
    severity: str  # "error" | "warning"
    failed_rows: int
    detail: str = ""

    @property
    def passed(self) -> bool:
        return self.failed_rows == 0


@dataclass
class ValidationReport:
    total_rows: int
    results: list[CheckResult] = field(default_factory=list)

    @property
    def errors(self) -> list[CheckResult]:
        return [r for r in self.results if r.severity == "error" and not r.passed]

    @property
    def warnings(self) -> list[CheckResult]:
        return [r for r in self.results if r.severity == "warning" and not r.passed]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "check": r.name,
                    "severity": r.severity,
                    "failed_rows": r.failed_rows,
                    "passed": r.passed,
                    "detail": r.detail,
                }
                for r in self.results
            ]
        )

    def summary(self) -> str:
        lines = [
            (
                f"Validated {self.total_rows} rows: "
                f"{len(self.errors)} error(s), {len(self.warnings)} warning(s)"
            )
        ]
        for r in self.errors + self.warnings:
            lines.append(f"  [{r.severity.upper()}] {r.name}: {r.failed_rows} rows {r.detail}")
        return "\n".join(lines)


class DataValidationError(Exception):
    def __init__(self, report: ValidationReport):
        super().__init__(report.summary())
        self.report = report


def _is_number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.str.strip(), errors="coerce").notna()


def validate(df: pd.DataFrame) -> ValidationReport:
    report = ValidationReport(total_rows=len(df))
    add = report.results.append

    # Identity
    blank_id = df["customerID"].str.strip().eq("")
    add(CheckResult("customer_id_not_blank", "error", int(blank_id.sum())))

    exact_dupes = df.duplicated(keep="first")
    add(CheckResult("exact_duplicate_rows", "warning", int(exact_dupes.sum()),
                    "(dropped in transform)"))

    deduped = df[~exact_dupes]
    conflicting = deduped["customerID"].duplicated(keep=False)
    add(CheckResult("customer_id_unique", "error", int(conflicting.sum()),
                    "(same customerID with different values)"))

    # Allowed categorical values
    for col, allowed in ALLOWED_VALUES.items():
        bad = ~df[col].str.strip().isin(allowed)
        sample = sorted(df.loc[bad, col].unique().tolist())[:5]
        add(CheckResult(f"accepted_values__{col}", "error", int(bad.sum()),
                        f"unexpected: {sample}" if sample else ""))

    # Numeric fields
    tenure_ok = _is_number(df["tenure"])
    add(CheckResult("tenure_is_numeric", "error", int((~tenure_ok).sum())))
    tenure = pd.to_numeric(df["tenure"], errors="coerce")
    add(CheckResult("tenure_in_range_0_120", "error",
                    int((tenure_ok & ~tenure.between(0, 120)).sum())))

    monthly_ok = _is_number(df["MonthlyCharges"])
    add(CheckResult("monthly_charges_is_numeric", "error", int((~monthly_ok).sum())))
    monthly = pd.to_numeric(df["MonthlyCharges"], errors="coerce")
    add(CheckResult("monthly_charges_positive", "error",
                    int((monthly_ok & (monthly <= 0)).sum())))

    total_blank = df["TotalCharges"].str.strip().eq("")
    total_ok = _is_number(df["TotalCharges"])
    add(CheckResult("total_charges_blank_for_new_customers", "warning",
                    int((total_blank & tenure.eq(0)).sum()),
                    "(tenure = 0, nothing billed yet; set to 0.00)"))
    add(CheckResult("total_charges_blank_for_existing_customers", "error",
                    int((total_blank & tenure.gt(0)).sum())))
    add(CheckResult("total_charges_is_numeric", "error",
                    int((~total_blank & ~total_ok).sum())))

    # Cross-field consistency
    no_internet = df["InternetService"].eq("No")
    addon_cols = ["OnlineSecurity", "OnlineBackup", "DeviceProtection",
                  "TechSupport", "StreamingTV", "StreamingMovies"]
    inconsistent_internet = no_internet & ~df[addon_cols].eq("No internet service").all(axis=1)
    add(CheckResult("addons_consistent_with_internet_service", "error",
                    int(inconsistent_internet.sum())))

    no_phone = df["PhoneService"].eq("No")
    inconsistent_phone = no_phone & df["MultipleLines"].ne("No phone service")
    add(CheckResult("multiple_lines_consistent_with_phone_service", "error",
                    int(inconsistent_phone.sum())))

    total = pd.to_numeric(df["TotalCharges"], errors="coerce")
    # Lifetime billing can't be wildly above tenure x current price (allow price changes).
    implausible = total_ok & tenure_ok & monthly_ok & (total > tenure * monthly * 1.5 + 1)
    add(CheckResult("total_charges_plausible_vs_tenure", "warning", int(implausible.sum())))

    level = logging.ERROR if report.errors else logging.INFO
    log.log(level, report.summary())
    return report


def validate_or_raise(df: pd.DataFrame) -> ValidationReport:
    report = validate(df)
    if not report.ok:
        raise DataValidationError(report)
    return report
