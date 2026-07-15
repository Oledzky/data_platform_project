import csv
import io
import os
import random
from datetime import date, timedelta

import boto3

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
BUCKET = "bronze"
NUM_ROWS = int(os.getenv("SIM_ROWS", "200"))

PRODUCTS = ["Widget-A", "Widget-B", "Gadget-X", "Gadget-Y", "SuperTool"]
COUNTRIES = ["PL", "DE", "US", "FR", "GB"]
CUSTOMERS = [f"CUST-{i:04d}" for i in range(1, 51)]


def generate_orders(n):
    today = date.today()
    rows = []
    for i in range(1, n + 1):
        rows.append({
            "order_id": i,
            "customer_id": random.choice(CUSTOMERS),
            "product": random.choice(PRODUCTS),
            "amount": round(random.uniform(5.0, 500.0), 2),
            "country": random.choice(COUNTRIES),
            "order_date": (today - timedelta(days=random.randint(0, 29))).isoformat(),
        })
    return rows


def upload(rows):
    key = f"orders/{date.today().isoformat()}.csv"
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    s3 = boto3.client(
        "s3",
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_KEY,
        aws_secret_access_key=MINIO_SECRET,
    )
    s3.put_object(Bucket=BUCKET, Key=key, Body=buf.getvalue().encode())
    print(f"Uploaded {len(rows)} rows to s3://{BUCKET}/{key}")


if __name__ == "__main__":
    orders = generate_orders(NUM_ROWS)
    upload(orders)
