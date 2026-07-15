import csv
import io
import os
from datetime import date

import boto3
import psycopg2

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
BUCKET = "bronze"
DB_DSN = os.getenv("DB_DSN", "host=postgres port=5432 dbname=airflow user=airflow password=airflow")


def fetch_csv():
    key = f"orders/{date.today().isoformat()}.csv"
    s3 = boto3.client("s3", endpoint_url=MINIO_ENDPOINT, aws_access_key_id=MINIO_KEY, aws_secret_access_key=MINIO_SECRET)
    body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read().decode()
    return list(csv.DictReader(io.StringIO(body)))


def insert(rows):
    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()
    cur.executemany(
        "INSERT INTO orders (customer_id, product, amount, country, order_date) "
        "VALUES (%(customer_id)s, %(product)s, %(amount)s, %(country)s, %(order_date)s) "
        "ON CONFLICT DO NOTHING",
        rows,
    )
    conn.commit()
    cur.close()
    conn.close()
    print(f"Inserted {len(rows)} rows")


if __name__ == "__main__":
    insert(fetch_csv())
