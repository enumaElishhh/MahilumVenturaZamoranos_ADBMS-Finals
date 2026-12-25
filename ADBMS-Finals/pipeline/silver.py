SQL = """
CREATE SCHEMA IF NOT EXISTS silver;

CREATE OR REPLACE TABLE silver.orders AS
SELECT DISTINCT order_id, customer_id, TRIM(order_status) AS status,
    CAST(SPLIT_PART(order_purchase_timestamp, ' ', 1) AS DATE) AS order_date,
    TRY_CAST(order_delivered_customer_date AS TIMESTAMP) AS delivered_at,
    TRY_CAST(order_estimated_delivery_date AS TIMESTAMP) AS estimated_at
FROM bronze_orders;
DELETE FROM silver.orders WHERE order_id IS NULL;

CREATE OR REPLACE TABLE silver.items AS
SELECT DISTINCT order_id, CAST(order_item_id AS INTEGER) AS item_no,
    product_id, seller_id,
    CAST(price AS DECIMAL(10,2)) AS price,
    CAST(freight_value AS DECIMAL(10,2)) AS freight
FROM bronze_order_items;

CREATE OR REPLACE TABLE silver.payments AS
SELECT order_id,
    arg_max(TRIM(payment_type), CAST(payment_value AS DECIMAL(10,2))) AS payment_name
FROM bronze_order_payments GROUP BY order_id;

CREATE OR REPLACE TABLE silver.reviews AS
SELECT order_id, CAST(review_score AS INTEGER) AS score
FROM bronze_order_reviews
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id
        ORDER BY review_answer_timestamp DESC, review_id) = 1;

CREATE OR REPLACE TABLE silver.customers AS
SELECT DISTINCT customer_id, TRIM(customer_state) AS state,
    CONCAT(TRIM(customer_city), ', ', TRIM(customer_state)) AS location
FROM bronze_customers;

CREATE OR REPLACE TABLE silver.sellers AS
SELECT DISTINCT seller_id, TRIM(seller_state) AS state FROM bronze_sellers;

CREATE OR REPLACE TABLE silver.products AS
SELECT DISTINCT p.product_id,
    COALESCE(c.product_category_name_english,
            p.product_category_name, 'unknown') AS category
FROM bronze_products p
LEFT JOIN bronze_categories c USING (product_category_name);
"""

def silver(con):
    con.execute(SQL)
