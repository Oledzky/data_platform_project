import io
import os
import pickle
import tempfile

import boto3
import mlflow
import mlflow.tracking
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
SILVER_BUCKET = "silver"
MLFLOW_URI = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")


def load_silver():
    s3 = boto3.client("s3", endpoint_url=MINIO_ENDPOINT, aws_access_key_id=MINIO_KEY, aws_secret_access_key=MINIO_SECRET)
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=SILVER_BUCKET, Prefix="orders/")
    dfs = []
    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".parquet"):
                body = s3.get_object(Bucket=SILVER_BUCKET, Key=obj["Key"])["Body"].read()
                dfs.append(pd.read_parquet(io.BytesIO(body)))
    if not dfs:
        raise RuntimeError("No data in silver bucket")
    return pd.concat(dfs, ignore_index=True)


def train():
    mlflow.set_tracking_uri(MLFLOW_URI)
    mlflow.set_experiment("orders_amount_prediction")

    df = load_silver()
    print(f"Loaded {len(df)} rows")

    df = df.copy()
    df["product_enc"] = LabelEncoder().fit_transform(df["product"].astype(str))
    df["country_enc"] = LabelEncoder().fit_transform(df["country"].astype(str))

    X = df[["product_enc", "country_enc"]]
    y = df["amount"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    with mlflow.start_run(run_name="linear_regression") as run:
        mlflow.log_params({"model": "LinearRegression", "test_size": 0.2})

        model = LinearRegression()
        model.fit(X_train, y_train)

        mae = mean_absolute_error(y_test, model.predict(X_test))
        r2 = r2_score(y_test, model.predict(X_test))
        mlflow.log_metric("mae", mae)
        mlflow.log_metric("r2", r2)
        print(f"MAE: {mae:.2f}  R2: {r2:.4f}")

        with tempfile.TemporaryDirectory() as tmp:
            model_path = os.path.join(tmp, "model.pkl")
            with open(model_path, "wb") as f:
                pickle.dump(model, f)
            mlflow.log_artifact(model_path, artifact_path="model")

        run_id = run.info.run_id

    client = mlflow.tracking.MlflowClient()
    try:
        client.create_registered_model("orders_linear_regression")
    except Exception:
        pass

    client.create_model_version(
        name="orders_linear_regression",
        source=f"runs:/{run_id}/model/model.pkl",
        run_id=run_id,
    )
    print("Model registered in MLflow")


if __name__ == "__main__":
    train()
