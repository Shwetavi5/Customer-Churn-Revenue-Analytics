import json

import pandas as pd

from etl.load_snowflake import prepare_frame
from scripts.dbt_runtime_report import compare, save, summarize


def test_prepare_frame_uppercases_and_adds_audit_column():
    df = pd.DataFrame({"customer_id": ["A"], "tenure_months": [3]})
    ts = pd.Timestamp("2026-01-01 00:00:00")
    out = prepare_frame(df, ts)
    assert list(out.columns) == ["CUSTOMER_ID", "TENURE_MONTHS", "_LOADED_AT"]
    assert out.loc[0, "_LOADED_AT"] == ts
    assert list(df.columns) == ["customer_id", "tenure_months"]  # input untouched


def _run_results(model_secs, test_secs, elapsed, status="success"):
    results = [{"unique_id": f"model.churn_analytics.{m}", "execution_time": t, "status": status}
               for m, t in model_secs.items()]
    results += [{"unique_id": f"test.churn_analytics.t{i}", "execution_time": t, "status": "pass"}
                for i, t in enumerate(test_secs)]
    return {"results": results, "elapsed_time": elapsed, "metadata": {"dbt_version": "1.9.0"}, "args": {}}


def test_summarize_counts_models_and_tests():
    s = summarize(_run_results({"dim_customers": 1.5, "stg_customers": 0.5}, [0.1, 0.2], 4.0))
    assert s["model_seconds"] == 2.0
    assert s["tests"] == 2
    assert s["passed"] == 4 and s["failed"] == 0
    assert s["total_elapsed"] == 4.0


def test_save_and_compare_write_markdown(tmp_path):
    for label, rr in {
        "postgres": _run_results({"dim_customers": 0.4}, [0.05], 6.2),
        "snowflake": _run_results({"dim_customers": 1.9, "fct_monthly_revenue": 1.1}, [0.3], 21.5),
    }.items():
        src = tmp_path / f"{label}.json"
        src.write_text(json.dumps(rr))
        save(label, source=src, bench_dir=tmp_path)
    (tmp_path / "load_snowflake.json").write_text(json.dumps(
        {"total_seconds": 9.5, "tables": {"customers": {"rows": 7043, "seconds": 2.1}}}))

    md = compare(["postgres", "snowflake"], bench_dir=tmp_path).read_text()
    assert "| | postgres | snowflake |" in md
    assert "| Wall-clock `dbt build` (s) | 6.2 | 21.5 |" in md
    assert "| `fct_monthly_revenue` | – | 1.10 |" in md
    assert "| customers | 7,043 | 2.10 |" in md
