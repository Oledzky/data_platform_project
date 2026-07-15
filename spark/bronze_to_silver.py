import io
import os
import shutil
import tempfile

import boto3
import pandas as pd

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
BRONZE_BUCKET = "bronze"
SILVER_BUCKET = "silver"


def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_KEY,
        aws_secret_access_key=MINIO_SECRET,
    )


def load_bronze() -> pd.DataFrame:
    s3 = s3_client()
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=BRONZE_BUCKET, Prefix="orders/"
    )
    dfs = []
    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".csv"):
                body = s3.get_object(Bucket=BRONZE_BUCKET, Key=obj["Key"])["Body"].read()
                dfs.append(pd.read_csv(io.BytesIO(body)))
    if not dfs:
        raise RuntimeError("No CSV files found in bronze bucket")
    return pd.concat(dfs, ignore_index=True)


def transform(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["order_id", "customer_id", "amount", "order_date"])
    df = df[df["amount"] > 0].copy()
    df["order_date"] = pd.to_datetime(df["order_date"]).dt.date
    df["customer_id"] = df["customer_id"].str.strip()
    df["product"] = df["product"].str.strip()
    df["country"] = df["country"].str.strip().str.upper()
    return df


def upload_silver(df: pd.DataFrame):
    s3 = s3_client()
    for country, group in df.groupby("country"):
        buf = io.BytesIO()
        group.reset_index(drop=True).to_parquet(buf, index=False)
        buf.seek(0)
        key = f"orders/country={country}/data.parquet"
        s3.put_object(Bucket=SILVER_BUCKET, Key=key, Body=buf.read())
        print(f"Uploaded {len(group)} rows -> s3://silver/{key}")


if __name__ == "__main__":
    df_bronze = load_bronze()
    print(f"Bronze rows: {len(df_bronze)}")
    df_silver = transform(df_bronze)
    print(f"Silver rows after cleaning: {len(df_silver)}")
    upload_silver(df_silver)
    print("Done.")
