-- Raw layer loaded by etl/load.py (TRUNCATE + COPY on every run).
-- dbt reads from here; dbt owns the staging / intermediate / marts schemas.

CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.customers (
    customer_id         TEXT PRIMARY KEY,
    gender              TEXT        NOT NULL,
    senior_citizen      SMALLINT    NOT NULL CHECK (senior_citizen IN (0, 1)),
    partner             TEXT        NOT NULL,
    dependents          TEXT        NOT NULL,
    tenure_months       INTEGER     NOT NULL CHECK (tenure_months >= 0),
    churn               TEXT        NOT NULL CHECK (churn IN ('Yes', 'No')),
    _loaded_at          TIMESTAMP   NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.subscriptions (
    subscription_id     TEXT PRIMARY KEY,
    customer_id         TEXT        NOT NULL REFERENCES raw.customers (customer_id),
    contract_type       TEXT        NOT NULL,
    paperless_billing   TEXT        NOT NULL,
    payment_method      TEXT        NOT NULL,
    phone_service       TEXT        NOT NULL,
    multiple_lines      TEXT        NOT NULL,
    internet_service    TEXT        NOT NULL,
    online_security     TEXT        NOT NULL,
    online_backup       TEXT        NOT NULL,
    device_protection   TEXT        NOT NULL,
    tech_support        TEXT        NOT NULL,
    streaming_tv        TEXT        NOT NULL,
    streaming_movies    TEXT        NOT NULL,
    monthly_charges     NUMERIC(10, 2) NOT NULL CHECK (monthly_charges >= 0),
    total_charges       NUMERIC(12, 2) NOT NULL CHECK (total_charges >= 0),
    start_month         DATE        NOT NULL,
    end_month           DATE,
    status              TEXT        NOT NULL CHECK (status IN ('Active', 'Churned')),
    _loaded_at          TIMESTAMP   NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.transactions (
    transaction_id      TEXT PRIMARY KEY,
    customer_id         TEXT        NOT NULL REFERENCES raw.customers (customer_id),
    subscription_id     TEXT        NOT NULL REFERENCES raw.subscriptions (subscription_id),
    billing_month       DATE        NOT NULL,
    amount              NUMERIC(10, 2) NOT NULL CHECK (amount >= 0),
    payment_method      TEXT        NOT NULL,
    _loaded_at          TIMESTAMP   NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_transactions_customer ON raw.transactions (customer_id);
CREATE INDEX IF NOT EXISTS ix_transactions_month    ON raw.transactions (billing_month);

CREATE TABLE IF NOT EXISTS raw.etl_run_log (
    run_id              BIGSERIAL PRIMARY KEY,
    loaded_at           TIMESTAMP   NOT NULL,
    customers_rows      INTEGER     NOT NULL,
    subscriptions_rows  INTEGER     NOT NULL,
    transactions_rows   INTEGER     NOT NULL
);
