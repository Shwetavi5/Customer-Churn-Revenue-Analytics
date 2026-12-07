"""Generate a SYNTHETIC sample in the exact Telco CSV format.

The rows are made up (seeded random), not real customers. They exist so the
pipeline, dbt models and CI can run without the full Kaggle/IBM download.
Churn odds are loosely shaped like the real data (month-to-month and
electronic-check customers churn more) so the dashboards look sensible.

    python scripts/make_sample_data.py --rows 500 --out data/sample/telco_customer_churn_sample.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
          "StreamingTV", "StreamingMovies"]


def make_sample(rows: int, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    pick = lambda opts, p=None: rng.choice(opts, size=rows, p=p)  # noqa: E731

    contract = pick(["Month-to-month", "One year", "Two year"], [0.55, 0.21, 0.24])
    max_tenure = np.select([contract == "Month-to-month", contract == "One year"], [40, 60], 72)
    tenure = (rng.beta(1.2, 1.6, rows) * max_tenure).astype(int)
    tenure[rng.choice(rows, size=max(1, rows // 150), replace=False)] = 0  # brand-new customers

    internet = pick(["DSL", "Fiber optic", "No"], [0.34, 0.44, 0.22])
    phone = pick(["Yes", "No"], [0.9, 0.1])
    df = pd.DataFrame({
        "customerID": [f"{rng.integers(1000, 9999)}-{''.join(rng.choice(list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'), 5))}"
                       for _ in range(rows)],
        "gender": pick(["Male", "Female"]),
        "SeniorCitizen": pick([0, 1], [0.84, 0.16]),
        "Partner": pick(["Yes", "No"]),
        "Dependents": pick(["Yes", "No"], [0.3, 0.7]),
        "tenure": tenure,
        "PhoneService": phone,
        "MultipleLines": np.where(phone == "No", "No phone service", pick(["Yes", "No"])),
        "InternetService": internet,
    })
    for col in ADDONS:
        df[col] = np.where(internet == "No", "No internet service", pick(["Yes", "No"], [0.4, 0.6]))
    df["Contract"] = contract
    df["PaperlessBilling"] = pick(["Yes", "No"], [0.6, 0.4])
    df["PaymentMethod"] = pick(["Electronic check", "Mailed check", "Bank transfer (automatic)",
                                "Credit card (automatic)"], [0.34, 0.23, 0.22, 0.21])

    base = np.select([internet == "Fiber optic", internet == "DSL"], [70.0, 45.0], 20.0)
    addons_on = (df[ADDONS] == "Yes").sum(axis=1).to_numpy()
    monthly = np.round(base + addons_on * 5 + (phone == "Yes") * 5 + rng.normal(0, 3, rows), 2)
    df["MonthlyCharges"] = np.clip(monthly, 18.25, 118.75).round(2)
    drift = rng.normal(1.0, 0.03, rows)
    total = np.round(df["MonthlyCharges"] * tenure * drift, 2)
    df["TotalCharges"] = [" " if t == 0 else f"{v:.2f}" for t, v in zip(tenure, total)]

    logit = (-1.6 + 1.6 * (contract == "Month-to-month") - 1.2 * (contract == "Two year")
             + 0.7 * (df["PaymentMethod"] == "Electronic check") + 0.5 * (internet == "Fiber optic")
             - 0.03 * tenure + 0.3 * df["SeniorCitizen"])
    churn = rng.random(rows) < 1 / (1 + np.exp(-logit))
    df["Churn"] = np.where(churn & (tenure > 0), "Yes", "No")
    return df.drop_duplicates(subset="customerID")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("data/sample/telco_customer_churn_sample.csv"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df = make_sample(args.rows, args.seed)
    df.to_csv(args.out, index=False)
    print(f"Wrote {len(df)} synthetic rows to {args.out}")


if __name__ == "__main__":
    main()
