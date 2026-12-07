"""Python ETL for the Customer Churn & Revenue Analytics pipeline.

Flow: extract (CSV) -> validate -> transform (customers / subscriptions /
transactions) -> load (PostgreSQL ``raw`` schema). dbt takes over from there.
"""

__version__ = "1.0.0"
