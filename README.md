# Mini Data Platform

A fully containerized data engineering platform built with Apache Airflow, MinIO, Great Expectations, and MLflow. Implements a **Medallion architecture** (Bronze → Silver) with automated data quality checks and ML model training — all orchestrated end-to-end by a single Airflow DAG.

## Tech Stack

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Apache Airflow](https://img.shields.io/badge/Apache_Airflow-2.9-017CEE?logo=apacheairflow&logoColor=white)
![MLflow](https://img.shields.io/badge/MLflow-2.13-0194E2?logo=mlflow&logoColor=white)
![MinIO](https://img.shields.io/badge/MinIO-S3--compatible-C72E49?logo=minio&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-containerized-2496ED?logo=docker&logoColor=white)
![Great Expectations](https://img.shields.io/badge/Great_Expectations-data_quality-FF6B35)

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Apache Airflow DAG                      │
│  simulate_data → insert_postgres → bronze_to_silver          │
│                       → data_quality_check → train_model     │
└─────────────────────────────────────────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
  MinIO (Bronze)       MinIO (Silver)        MinIO (reports/)
  orders/YYYY-MM-DD    orders/country=*/     gx_report_*.html
  .csv (raw)           data.parquet          
                            │
                            ▼
                    MLflow Tracking
                    experiments / Model Registry
                    (artifacts → MinIO mlflow/)
```

**Data flow:**
1. Synthetic orders (200 rows/day) generated and saved as CSV to the **Bronze** layer in MinIO
2. Data mirrored to **PostgreSQL** for SQL access
3. pandas job cleans nulls, filters invalid amounts, partitions by country → **Silver** layer (Parquet)
4. **Great Expectations** runs 11 quality checks on Silver data and publishes an HTML report to MinIO
5. **MLflow** loads Silver data, trains a `LinearRegression` model, logs metrics and registers the model

## Services

| Service       | URL                       | Credentials              |
|---------------|---------------------------|--------------------------|
| Airflow UI    | http://localhost:8080     | admin / admin            |
| MLflow UI     | http://localhost:5001     | —                        |
| MinIO Console | http://localhost:9001     | minioadmin / minioadmin  |
| PostgreSQL    | localhost:5432            | airflow / airflow        |

> ⚠️ All credentials are for **local development only**.

## Quick Start

**Prerequisites:** Docker Desktop (or Docker Engine + Compose plugin)

```bash
git clone <repo-url>
cd project

# Start all services (first run pulls images, takes ~2 min)
docker compose up -d

# Wait ~60 seconds for Airflow to initialise, then open:
# http://localhost:8080 → Trigger "full_pipeline_dag"
```

After the DAG completes, open **http://localhost:5001** to see the MLflow experiment with logged metrics and the registered model.

To run the pipeline manually step by step:

```bash
docker compose exec airflow-scheduler python /opt/airflow/scripts/simulate_data.py
docker compose exec airflow-scheduler python /opt/airflow/spark/bronze_to_silver.py
docker compose exec airflow-scheduler python /opt/airflow/quality/validate_silver.py
docker compose exec airflow-scheduler python /opt/airflow/mlflow_training/train_model.py
```

## Project Structure

```
project/
├── docker-compose.yml              # All services: Airflow, MinIO, MLflow, PostgreSQL
├── dags/
│   ├── simulation_dag.py           # DAG: simulate + insert (daily at 06:00)
│   └── full_pipeline_dag.py        # DAG: full end-to-end pipeline (daily at 07:00)
├── scripts/
│   ├── init_db.sql                 # PostgreSQL schema
│   ├── simulate_data.py            # Synthetic order generator → MinIO Bronze
│   └── insert_to_postgres.py       # Bronze CSV → PostgreSQL
├── spark/
│   └── bronze_to_silver.py         # Bronze → Silver transformation (pandas)
├── quality/
│   └── validate_silver.py          # Great Expectations checks + HTML report
└── mlflow_training/
    ├── train_model.py              # MLflow: train LinearRegression, log metrics
    ├── serve_model.sh              # Serve registered model as REST API (port 1234)
    └── predict_example.py          # Example inference request
```

## Data Quality Checks

Great Expectations validates the Silver layer before each training run. If any check fails, the pipeline stops and the model is not retrained.

| # | Expectation | Target |
|---|-------------|--------|
| 1 | Row count ≥ 1 | table |
| 2 | All required columns exist | order_id, customer_id, product, amount, country, order_date |
| 3 | `order_id` values are unique | order_id |
| 4 | `customer_id` has no nulls | customer_id |
| 5 | `amount` > 0 | amount |
| 6 | `country` in {PL, DE, US, FR, GB} | country |

The HTML validation report is uploaded to `s3://reports/` in MinIO on every run.

## MLflow Experiment

The `orders_amount_prediction` experiment tracks:

- **Parameters:** model type, test split ratio
- **Metrics:** MAE, R²
- **Artifacts:** serialized model (`.pkl`) stored in MinIO
- **Model Registry:** `orders_linear_regression` with versioning

> R² ≈ 0 is expected — `amount` is randomly generated, so there is no learnable pattern. The purpose of the ML step is to demonstrate a functioning training and tracking pipeline, not to build a predictive model.

## Stopping

```bash
docker compose down          # stop containers, keep data volumes
docker compose down -v       # stop containers and delete all data
```
