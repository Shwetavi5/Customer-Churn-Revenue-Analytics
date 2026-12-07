-- =====================================================================
-- Customer Churn & Revenue Analysis
-- Runs against the dbt marts (schema: marts) after `make pipeline`.
--   psql -h localhost -U analytics -d churn_analytics -f sql/analysis_queries.sql
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Total number of customers
-- ---------------------------------------------------------------------
SELECT COUNT(*) AS total_customers
FROM marts.dim_customers;

-- ---------------------------------------------------------------------
-- 2. Overall churn rate
-- ---------------------------------------------------------------------
SELECT ROUND(100.0 * AVG(is_churned::int), 2) AS churn_rate_percent
FROM marts.dim_customers;

-- ---------------------------------------------------------------------
-- 3. Average monthly charges (all customers, retained, churned)
-- ---------------------------------------------------------------------
SELECT
    ROUND(AVG(monthly_charges), 2)                                  AS avg_monthly_charges,
    ROUND(AVG(monthly_charges) FILTER (WHERE NOT is_churned), 2)    AS avg_monthly_charges_retained,
    ROUND(AVG(monthly_charges) FILTER (WHERE is_churned), 2)        AS avg_monthly_charges_churned
FROM marts.dim_customers;

-- ---------------------------------------------------------------------
-- 4. Business question: How does contract type impact churn rates?
-- ---------------------------------------------------------------------
SELECT
    contract_type,
    COUNT(*)                                    AS total_customers,
    SUM(is_churned::int)                        AS churned_customers,
    ROUND(100.0 * AVG(is_churned::int), 2)      AS churn_rate_percent
FROM marts.dim_customers
GROUP BY contract_type
ORDER BY churn_rate_percent DESC;

-- ---------------------------------------------------------------------
-- 5. Business question: Which tenure groups are most likely to churn?
-- ---------------------------------------------------------------------
SELECT
    tenure_group,
    COUNT(*)                                    AS total_customers,
    SUM(is_churned::int)                        AS churned_customers,
    ROUND(100.0 * AVG(is_churned::int), 2)      AS churn_rate_percent
FROM marts.dim_customers
GROUP BY tenure_group, tenure_group_order
ORDER BY tenure_group_order;

-- ---------------------------------------------------------------------
-- 6. Business question: Which payment methods show the highest churn?
-- ---------------------------------------------------------------------
SELECT
    payment_method,
    COUNT(*)                                    AS total_customers,
    SUM(is_churned::int)                        AS churned_customers,
    ROUND(100.0 * AVG(is_churned::int), 2)      AS churn_rate_percent
FROM marts.dim_customers
GROUP BY payment_method
ORDER BY churn_rate_percent DESC;

-- ---------------------------------------------------------------------
-- 7. Business question: What is MRR, and how much revenue is at risk?
-- ---------------------------------------------------------------------
SELECT
    active_mrr,
    churned_mrr                         AS mrr_lost_to_churn,
    ROUND(100.0 * mrr_churn_rate, 2)    AS mrr_churn_rate_percent,
    high_risk_active_customers,
    high_risk_active_mrr                AS mrr_at_risk,
    high_risk_active_mrr * 12           AS annualized_revenue_at_risk
FROM marts.mart_kpi_summary;

-- ---------------------------------------------------------------------
-- 8. Business question: Which segments have the highest churn?
--    (lift = segment churn rate / overall churn rate)
-- ---------------------------------------------------------------------
SELECT
    segment_type,
    segment_value,
    customers,
    ROUND(100.0 * churn_rate, 2)            AS churn_rate_percent,
    churn_rate_lift,
    churned_mrr,
    ROUND(100.0 * share_of_churned_mrr, 2)  AS share_of_churned_mrr_percent
FROM marts.mart_churn_by_segment
WHERE customers >= 50
ORDER BY churn_rate_lift DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- 9. Business question: Where are the retention opportunities?
--    Active, high-risk customers by contract and payment method.
-- ---------------------------------------------------------------------
SELECT
    contract_type,
    payment_method,
    COUNT(*)                        AS high_risk_active_customers,
    SUM(monthly_charges)            AS mrr_at_risk,
    ROUND(AVG(tenure_months), 1)    AS avg_tenure_months
FROM marts.dim_customers
WHERE NOT is_churned
  AND churn_risk_tier = 'High'
GROUP BY contract_type, payment_method
ORDER BY mrr_at_risk DESC;

-- ---------------------------------------------------------------------
-- 10. Monthly revenue trend (last 12 billing months)
-- ---------------------------------------------------------------------
SELECT billing_month, billed_customers, revenue, arpu, new_customers, churned_customers
FROM marts.fct_monthly_revenue
ORDER BY billing_month DESC
LIMIT 12;
