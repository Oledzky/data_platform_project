-- Creates the orders table in the default airflow database.
-- This script runs automatically when the postgres container starts for the first time.

CREATE TABLE IF NOT EXISTS orders (
    order_id     SERIAL PRIMARY KEY,
    customer_id  VARCHAR(20)    NOT NULL,
    product      VARCHAR(50)    NOT NULL,
    amount       NUMERIC(10, 2) NOT NULL,
    country      VARCHAR(3)     NOT NULL,
    order_date   DATE           NOT NULL,
    created_at   TIMESTAMP      DEFAULT NOW()
);
