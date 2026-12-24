"""
UrbanCart daily sales pipeline (Week 3).

Every day at 06:00 Tashkent time, load yesterday's POS files into the warehouse, check the data
quality, publish the mart and write the daily report. Requirements: TASKS.md, T8-T10.

Tasks:   [wait_for_sales, create_tables] >> load_sales >> check_quality >> build_daily_summary >> write_report

Useful imports (Airflow 3):
    import pendulum
    from airflow.sdk import DAG, task, Variable
    from airflow.exceptions import AirflowFailException
    from airflow.providers.standard.sensors.python import PythonSensor
    from airflow.providers.postgres.hooks.postgres import PostgresHook

Your pipeline code is the `urbancart` package in include/ (it's on PYTHONPATH):
    from urbancart import files, transform, warehouse, report
"""
from __future__ import annotations
import datetime as dt

import pendulum
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import DAG, task

with DAG(
    dag_id = "urbancart_daily",
    schedule = "0 6 * * *",
    start_date = pendulum.datetime(2026, 12, 2, tz="Asia/Tashkent"),
    end_date = pendulum.datetime(2026, 12, 15, 6, tz="Asia/Tashkent"),
    catchup = True,
    max_active_runs = 1,
    default_args={
        "owner": "data-team",
        "retries": 2,
        "retry_delay": dt.timedelta(minutes=5),
    },
    tags=["urbancart"],
) as dag:

    @task 
    def create_tables():
        from urbancart import warehouse

        conn = PostgresHook(postgres_conn_id="urbancart_dw").get_conn()
        warehouse.create_tables(conn)
    create_tables()
    