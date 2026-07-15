import io
import os
import sys
from datetime import date

import boto3
import pandas as pd
import great_expectations as gx

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_KEY = os.getenv("AWS_ACCESS_KEY_ID", "minioadmin")
MINIO_SECRET = os.getenv("AWS_SECRET_ACCESS_KEY", "minioadmin")
SILVER_BUCKET = "silver"
REPORT_BUCKET = "reports"


def s3_client():
    return boto3.client("s3", endpoint_url=MINIO_ENDPOINT, aws_access_key_id=MINIO_KEY, aws_secret_access_key=MINIO_SECRET)


def load_silver():
    s3 = s3_client()
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=SILVER_BUCKET, Prefix="orders/")
    dfs = []
    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".parquet"):
                body = s3.get_object(Bucket=SILVER_BUCKET, Key=obj["Key"])["Body"].read()
                dfs.append(pd.read_parquet(io.BytesIO(body)))
    if not dfs:
        raise RuntimeError("No parquet files in silver bucket")
    return pd.concat(dfs, ignore_index=True)


def build_html_report(results, df) -> bytes:
    rows_html = ""
    for r in results.results:
        status = "PASS" if r.success else "FAIL"
        color = "#2ecc71" if r.success else "#e74c3c"
        expectation = r.expectation_config.type
        rows_html += f"<tr><td>{expectation}</td><td style='color:{color};font-weight:bold'>{status}</td></tr>"

    total = results.statistics.get("evaluated_expectations", 0)
    passed = results.statistics.get("successful_expectations", 0)
    pct = results.statistics.get("success_percent", 0)
    overall_color = "#2ecc71" if results.success else "#e74c3c"
    overall = "PASSED" if results.success else "FAILED"

    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Data Quality Report</title>
<style>
  body {{ font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }}
  h1 {{ color: #2c3e50; }}
  .summary {{ background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
  .overall {{ font-size: 24px; font-weight: bold; color: {overall_color}; }}
  table {{ width: 100%; border-collapse: collapse; background: white; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
  th {{ background: #2c3e50; color: white; padding: 12px; text-align: left; }}
  td {{ padding: 10px 12px; border-bottom: 1px solid #eee; }}
  tr:last-child td {{ border-bottom: none; }}
</style>
</head>
<body>
  <h1>Data Quality Report – Silver Layer</h1>
  <div class="summary">
    <p>Date: {date.today().isoformat()}</p>
    <p>Rows validated: <strong>{len(df)}</strong></p>
    <p>Checks: <strong>{passed}/{total}</strong> passed ({pct:.1f}%)</p>
    <p class="overall">Overall: {overall}</p>
  </div>
  <table>
    <tr><th>Expectation</th><th>Result</th></tr>
    {rows_html}
  </table>
</body>
</html>"""
    return html.encode("utf-8")


def run_validation():
    df = load_silver()
    print(f"Loaded {len(df)} rows from silver layer")

    context = gx.get_context(mode="ephemeral")

    ds = context.data_sources.add_pandas(name="silver")
    asset = ds.add_dataframe_asset(name="orders")
    batch_def = asset.add_batch_definition_whole_dataframe("batch")

    suite = gx.ExpectationSuite(name="silver_suite")
    suite.add_expectation(gx.expectations.ExpectTableRowCountToBeBetween(min_value=1))
    for col in ["order_id", "customer_id", "product", "amount", "country", "order_date"]:
        suite.add_expectation(gx.expectations.ExpectColumnToExist(column=col))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column="order_id"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="customer_id"))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="amount", min_value=0, strict_min=True))
    suite.add_expectation(gx.expectations.ExpectColumnValuesToBeInSet(column="country", value_set=["PL", "DE", "US", "FR", "GB"]))
    context.suites.add(suite)

    validation_def = gx.ValidationDefinition(data=batch_def, suite=suite, name="silver_validation")
    context.validation_definitions.add(validation_def)
    results = validation_def.run(batch_parameters={"dataframe": df})

    stats = results.statistics
    print(f"Success: {results.success} | Passed: {stats.get('successful_expectations')}/{stats.get('evaluated_expectations')}")

    html = build_html_report(results, df)
    report_key = f"gx_report_{date.today().isoformat()}.html"

    with open("/tmp/gx_report.html", "wb") as f:
        f.write(html)
    print("Report saved to /tmp/gx_report.html")

    try:
        s3_client().put_object(Bucket=REPORT_BUCKET, Key=report_key, Body=html, ContentType="text/html")
        print(f"Report uploaded to s3://reports/{report_key}")
    except Exception as e:
        print(f"Could not upload report: {e}")

    return results.success


if __name__ == "__main__":
    ok = run_validation()
    sys.exit(0 if ok else 1)
