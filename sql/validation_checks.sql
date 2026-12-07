-- =====================================================================
-- Post-load SQL validation on the raw layer.
-- Every query returns (check_name, failed_rows). failed_rows must be 0.
-- The Airflow DAG runs this file and fails the run if any check fails.
-- =====================================================================

SELECT 'customers_not_empty' AS check_name,
       CASE WHEN COUNT(*) = 0 THEN 1 ELSE 0 END AS failed_rows
FROM raw.customers

UNION ALL
SELECT 'duplicate_customer_ids', COUNT(*) - COUNT(DISTINCT customer_id)
FROM raw.customers

UNION ALL
SELECT 'missing_required_customer_fields', COUNT(*)
FROM raw.customers
WHERE customer_id IS NULL OR gender IS NULL OR churn IS NULL OR tenure_months IS NULL

UNION ALL
SELECT 'invalid_churn_values', COUNT(*)
FROM raw.customers
WHERE churn NOT IN ('Yes', 'No')

UNION ALL
SELECT 'customers_without_subscription', COUNT(*)
FROM raw.customers c
LEFT JOIN raw.subscriptions s ON s.customer_id = c.customer_id
WHERE s.subscription_id IS NULL

UNION ALL
SELECT 'invalid_contract_type', COUNT(*)
FROM raw.subscriptions
WHERE contract_type NOT IN ('Month-to-month', 'One year', 'Two year')

UNION ALL
SELECT 'negative_or_zero_monthly_charges', COUNT(*)
FROM raw.subscriptions
WHERE monthly_charges <= 0

UNION ALL
SELECT 'churn_status_mismatch', COUNT(*)
FROM raw.customers c
JOIN raw.subscriptions s ON s.customer_id = c.customer_id
WHERE (c.churn = 'Yes') <> (s.status = 'Churned')

UNION ALL
SELECT 'duplicate_transaction_ids', COUNT(*) - COUNT(DISTINCT transaction_id)
FROM raw.transactions

UNION ALL
SELECT 'orphan_transactions', COUNT(*)
FROM raw.transactions t
LEFT JOIN raw.subscriptions s ON s.subscription_id = t.subscription_id
WHERE s.subscription_id IS NULL

UNION ALL
SELECT 'transactions_do_not_reconcile', COUNT(*)
FROM (
    SELECT s.subscription_id
    FROM raw.subscriptions s
    LEFT JOIN raw.transactions t ON t.subscription_id = s.subscription_id
    GROUP BY s.subscription_id, s.total_charges
    HAVING ABS(s.total_charges - COALESCE(SUM(t.amount), 0)) > 0.01
) x

UNION ALL
SELECT 'transactions_outside_subscription_window', COUNT(*)
FROM raw.transactions t
JOIN raw.subscriptions s ON s.subscription_id = t.subscription_id
WHERE t.billing_month < s.start_month
   OR (s.end_month IS NOT NULL AND t.billing_month > s.end_month);
