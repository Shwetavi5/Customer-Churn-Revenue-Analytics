# Local (no Docker) workflow. Needs a running PostgreSQL; settings come from .env.
PY      ?= python3
DBT_DIR := dbt/churn_analytics
DBT     ?= dbt
DBT_ARGS := --project-dir $(DBT_DIR) --profiles-dir $(DBT_DIR)

-include .env
export

.PHONY: help install sample-data etl etl-sample db-init dbt-run dbt-test dbt-docs validate pipeline export-tableau test lint up down logs clean

help:            ## show targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-16s %s\n", $$1, $$2}'

install:         ## install Python + dbt deps into the current environment
	$(PY) -m pip install -r requirements-dev.txt -r requirements-dbt.txt

sample-data:     ## regenerate the synthetic sample CSV
	$(PY) scripts/make_sample_data.py --rows 500

db-init:         ## create raw schema/tables in PostgreSQL
	psql "postgresql://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@$(POSTGRES_HOST):$(POSTGRES_PORT)/$(POSTGRES_DB)" -f sql/ddl/01_create_raw_tables.sql

etl:             ## extract -> validate -> transform -> load (real dataset)
	$(PY) -m etl.pipeline

etl-sample:      ## same, using the synthetic sample
	$(PY) -m etl.pipeline --source data/sample/telco_customer_churn_sample.csv

validate:        ## run post-load SQL validation checks
	psql "postgresql://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@$(POSTGRES_HOST):$(POSTGRES_PORT)/$(POSTGRES_DB)" -f sql/validation_checks.sql

dbt-run:         ## build staging -> intermediate -> marts
	$(DBT) run $(DBT_ARGS)

dbt-test:        ## run dbt schema + singular tests
	$(DBT) test $(DBT_ARGS)

dbt-docs:        ## generate and serve dbt docs (lineage graph)
	$(DBT) docs generate $(DBT_ARGS) && $(DBT) docs serve $(DBT_ARGS)

export-tableau:  ## write marts to tableau/extracts/*.csv
	$(PY) scripts/export_tableau_extracts.py

pipeline: etl validate dbt-run dbt-test export-tableau  ## full run, no Airflow

test:            ## Python unit tests
	$(PY) -m pytest -q

lint:
	ruff check etl scripts tests airflow

up:              ## start Postgres + Airflow in Docker
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f airflow-scheduler

clean:
	rm -rf data/processed tableau/extracts/*.csv $(DBT_DIR)/target $(DBT_DIR)/logs .pytest_cache
