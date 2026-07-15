from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator

DEFAULT_ARGS = {"owner": "airflow", "retries": 1, "retry_delay": timedelta(minutes=5)}


def run_simulate():
    import subprocess, sys
    subprocess.check_call([sys.executable, "/opt/airflow/scripts/simulate_data.py"])


def run_insert():
    import subprocess, sys
    subprocess.check_call([sys.executable, "/opt/airflow/scripts/insert_to_postgres.py"])


with DAG(
    dag_id="simulation_dag",
    description="Generate orders and load into Bronze layer and PostgreSQL",
    schedule_interval="0 6 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["simulation", "bronze"],
) as dag:

    t1 = PythonOperator(task_id="simulate_data", python_callable=run_simulate)
    t2 = PythonOperator(task_id="insert_to_postgres", python_callable=run_insert)

    t1 >> t2
