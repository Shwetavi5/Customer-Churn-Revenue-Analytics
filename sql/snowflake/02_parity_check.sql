-- =====================================================================
-- Run in Snowsight after `dbt build --target snowflake`.
-- The numbers must match the PostgreSQL results (README > Key Findings).
-- =====================================================================
USE WAREHOUSE CHURN_WH;
USE DATABASE CHURN_ANALYTICS;

-- Expect: 7043 | 1869 | 0.2654 | 316985.75 | 139130.85 | 67169.80
SELECT total_customers, churned_customers, churn_rate,
       active_mrr, churned_mrr, high_risk_active_mrr
FROM MARTS.MART_KPI_SUMMARY;

-- Expect: Month-to-month 0.4271 | One year 0.1127 | Two year 0.0283
SELECT segment_value, customers, churn_rate
FROM MARTS.MART_CHURN_BY_SEGMENT
WHERE segment_type = 'Contract type'
ORDER BY churn_rate DESC;

-- Row counts per layer (expect 7043 customers, same transaction count as Postgres)
SELECT 'raw.transactions' AS tbl, COUNT(*) FROM RAW.TRANSACTIONS
UNION ALL SELECT 'staging.stg_transactions', COUNT(*) FROM STAGING.STG_TRANSACTIONS
UNION ALL SELECT 'marts.dim_customers', COUNT(*) FROM MARTS.DIM_CUSTOMERS;

-- Credits used by this project's queries (Snowflake's own accounting; can lag ~45 min)
SELECT query_tag, COUNT(*) AS queries, ROUND(SUM(total_elapsed_time) / 1000, 1) AS seconds
FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY(RESULT_LIMIT => 10000))
WHERE query_tag IN ('churn_analytics_dbt', 'churn_analytics_etl')
GROUP BY query_tag;
