-- =====================================================================
-- One-time Snowflake setup. Paste into a Snowsight worksheet and run.
-- (etl/load_snowflake.py also creates the warehouse/database/schema if
-- missing, so step 2 is optional.)
-- =====================================================================

-- 1. Key-pair authentication for dbt and the Python loader.
--    Replace <YOUR_USER> and paste the contents of ~/.snowflake/rsa_key.pub
--    WITHOUT the "-----BEGIN/END PUBLIC KEY-----" lines, as one line.
USE ROLE ACCOUNTADMIN;
ALTER USER <YOUR_USER> SET RSA_PUBLIC_KEY = '<PASTE_PUBLIC_KEY_HERE>';
DESC USER <YOUR_USER>;   -- RSA_PUBLIC_KEY_FP should now show a fingerprint

-- 2. Compute + storage. X-Small with a 60-second auto-suspend keeps trial
--    credit use tiny (the whole project uses well under 1 credit).
USE ROLE SYSADMIN;
CREATE WAREHOUSE IF NOT EXISTS CHURN_WH
    WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE INITIALLY_SUSPENDED = TRUE;
CREATE DATABASE IF NOT EXISTS CHURN_ANALYTICS;
CREATE SCHEMA IF NOT EXISTS CHURN_ANALYTICS.RAW;
