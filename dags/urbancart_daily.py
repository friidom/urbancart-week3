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
from airflow.providers.standard.sensors.python import PythonSensor
from airflow.exceptions import AirflowFailException
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import DAG, task, Variable
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Tashkent")


def get_business_date(logical_date):
    return logical_date.astimezone(TZ).date() - dt.timedelta(days=1)


def get_landing_dir():
    return Variable.get("urbancart_landing_dir", default="/opt/airflow/data/landing")


def is_sales_ready(logical_date):
    from urbancart import files

    day = get_business_date(logical_date)
    landing = get_landing_dir()
    min_share = float(Variable.get("urbancart_min_store_share", default=0.8))
    
    return files.sales_ready(landing, day, min_share)


with DAG(
    dag_id="urbancart_daily",
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2026, 12, 2, tz="Asia/Tashkent"),
    end_date=pendulum.datetime(2026, 12, 15, 6, tz="Asia/Tashkent"),
    catchup=True,
    max_active_runs=1,
    default_args={
        "owner": "data-team",
        "retries": 2,
        "retry_delay": dt.timedelta(minutes=5),
    },
    tags=["urbancart"],
) as dag:
    wait_for_sales = PythonSensor(
        task_id="wait_for_sales",
        python_callable=is_sales_ready,
        mode="reschedule",
        poke_interval=10 * 60,
        timeout=60 * 60 * 3,
    )

    @task
    def create_tables():
        from urbancart import warehouse

        conn = PostgresHook(postgres_conn_id="urbancart_dw").get_conn()
        warehouse.create_tables(conn)

    @task
    def load_sales(logical_date):
        from urbancart import files, transform, warehouse

        day = get_business_date(logical_date)
        landing = get_landing_dir()
        expected = files.expected_stores(landing, day)
        catalog = transform.load_catalog(landing)

        batches = {}
        for store, path in files.list_sales_files(landing, day).items():
            if store in expected:
                batches[store] = transform.read_sales_file(path, day, catalog)

        conn = PostgresHook(postgres_conn_id="urbancart_dw").get_conn()
        warehouse.load_sales(conn, day, batches)
        return {
            "business_date": day.isoformat(),
            "stores": len(batches),
            "rows_loaded": sum(len(b.rows) for b in batches.values()),
        }

    @task
    def check_quality(logical_date):
        from urbancart import warehouse

        day = get_business_date(logical_date)
        max_rate = float(Variable.get("urbancart_max_reject_rate", default=0.05))
        conn = PostgresHook(postgres_conn_id="urbancart_dw").get_conn()

        problems = warehouse.check_quality(conn, day, max_rate)
        conn.close()
        if problems:
            raise AirflowFailException(", ".join(problems))

    @task
    def build_daily_summary(logical_date):
        from urbancart import warehouse

        day = get_business_date(logical_date)
        conn = PostgresHook(postgres_conn_id="urbancart_dw").get_conn()

        warehouse.build_daily_summary(conn, day)

    @task
    def write_report(logical_date):
        from urbancart import files, report
        from pathlib import Path
        import json

        day = get_business_date(logical_date)
        landing = get_landing_dir()
        conn = PostgresHook(postgres_conn_id="urbancart_dw").get_conn()

        expected = files.expected_stores(landing, day)
        found = files.list_sales_files(landing, day)

        data = report.build_report(conn, day, expected, found)

        folder = Path(
            Variable.get("urbancart_reports_dir", default="/opt/airflow/reports")
        )
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{day.isoformat()}.json"
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    (
        [wait_for_sales,create_tables()]
        >> load_sales()
        >> check_quality()
        >> build_daily_summary()
        >> write_report()
    )
