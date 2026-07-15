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


def run_bronze_to_silver():
    import subprocess, sys
    subprocess.check_call([sys.executable, "/opt/airflow/spark/bronze_to_silver.py"])


def run_quality_check():
    import subprocess, sys
    result = subprocess.run([sys.executable, "/opt/airflow/quality/validate_silver.py"], capture_output=True, text=True)
    print(result.stdout)
    print(result.stderr)
    if result.returncode != 0:
        raise RuntimeError("Data quality validation failed")


def run_train():
    import subprocess, sys
    subprocess.check_call([sys.executable, "/opt/airflow/mlflow_training/train_model.py"])


with DAG(
    dag_id="full_pipeline_dag",
    description="End-to-end pipeline: simulate -> bronze -> silver -> quality check -> train model",
    schedule_interval="0 7 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["pipeline", "bronze", "silver", "mlflow", "quality"],
) as dag:

    t1 = PythonOperator(task_id="simulate_data", python_callable=run_simulate)
    t2 = PythonOperator(task_id="insert_to_postgres", python_callable=run_insert)
    t3 = PythonOperator(task_id="bronze_to_silver", python_callable=run_bronze_to_silver)
    t4 = PythonOperator(task_id="data_quality_check", python_callable=run_quality_check)
    t5 = PythonOperator(task_id="train_model", python_callable=run_train)

    t1 >> t2 >> t3 >> t4 >> t5
