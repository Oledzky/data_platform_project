#!/usr/bin/env bash
# serve_model.sh
# Serves the latest registered MLflow model as a REST API on port 1234.
#
# Usage:
#   bash mlflow_training/serve_model.sh

export MLFLOW_TRACKING_URI="${MLFLOW_TRACKING_URI:-http://localhost:5001}"
export MLFLOW_S3_ENDPOINT_URL="${MINIO_ENDPOINT:-http://localhost:9000}"
export AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID:-minioadmin}"
export AWS_SECRET_ACCESS_KEY="${AWS_SECRET_ACCESS_KEY:-minioadmin}"

MODEL_NAME="orders_linear_regression"
MODEL_STAGE="None"   # use "Staging" or "Production" if promoted

echo "Starting MLflow model server for '${MODEL_NAME}' on port 1234 ..."
mlflow models serve \
  --model-uri "models:/${MODEL_NAME}/latest" \
  --host 0.0.0.0 \
  --port 1234 \
  --no-conda
