FROM apache/airflow:2.10.4-python3.11

# dbt goes in its own virtualenv so its pins don't fight Airflow's constraints.
COPY requirements-dbt.txt /tmp/requirements-dbt.txt
RUN python -m venv /home/airflow/dbt-venv \
 && /home/airflow/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt
ENV PATH="/home/airflow/dbt-venv/bin:${PATH}"

# ETL dependencies, installed against Airflow's constraint file.
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir \
      --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.10.4/constraints-3.11.txt" \
      pandas numpy SQLAlchemy psycopg2-binary
