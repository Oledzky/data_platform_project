"""
predict_example.py
Sends a sample inference request to the running MLflow model server.

Run AFTER starting the server with serve_model.sh:
    python mlflow_training/predict_example.py
"""

import requests
import json

URL = "http://localhost:1234/invocations"

# Features: product_enc (int), country_enc (int)
# Encoding used during training (LabelEncoder alphabetical order):
#   product : Gadget-X=0, Gadget-Y=1, SuperTool=2, Widget-A=3, Widget-B=4
#   country : DE=0, FR=1, GB=2, PL=3, US=4
payload = {
    "dataframe_records": [
        {"product_enc": 3, "country_enc": 3},  # Widget-A, PL
        {"product_enc": 0, "country_enc": 0},  # Gadget-X, DE
        {"product_enc": 2, "country_enc": 4},  # SuperTool, US
    ]
}

headers = {"Content-Type": "application/json"}
response = requests.post(URL, data=json.dumps(payload), headers=headers)

print("Status:", response.status_code)
print("Predictions:", response.json())
