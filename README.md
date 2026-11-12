## End-to-End Customer Churn & Revenue Analytics Pipeline

**Technologies:** Python | SQL | PostgreSQL | Apache Airflow | dbt | Tableau | Docker

### Project Overview
Built an end-to-end data engineering and analytics pipeline to process customer, subscription, and transaction data, analyze customer churn patterns, and generate actionable business insights.

### Key Features & Implementation

1. **Data Ingestion & ETL:** Developed automated data ingestion workflows using Python and PostgreSQL to extract, validate, clean, and load customer, subscription, and transaction data.

2. **Workflow Orchestration:** Used Apache Airflow to orchestrate ETL workflows, manage task dependencies, schedule pipeline execution, and monitor task status and failures.

3. **Data Transformation & Modeling:** Implemented dbt models with staging, intermediate, and mart layers to transform raw data into structured, analytics-ready datasets using modular SQL transformations.

4. **Data Quality & Validation:** Implemented dbt tests and SQL validation checks to identify duplicate records, missing values, invalid data, and inconsistencies across datasets.

5. **Business Intelligence & Analytics:** Developed interactive Tableau dashboards to analyze customer churn rates, revenue trends, customer retention, and customer segmentation to support data-driven decision-making.

### Business Questions Addressed
- Which customer segments have the highest churn rates?
- How does churn vary across contract types and payment methods?
- What is the monthly recurring revenue and revenue at risk from churn?
- Which customer tenure groups are more likely to discontinue services?
- What customer segments offer opportunities for improved retention?

### Project Architecture
CSV Data Sources → Python ETL → PostgreSQL → Apache Airflow → dbt Transformations → Tableau Dashboards

