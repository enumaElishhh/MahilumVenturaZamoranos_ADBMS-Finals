SQL = """
CREATE SCHEMA IF NOT EXISTS gold;
CREATE OR REPLACE MACRO was_late(delivered, estimated) AS
    CAST(delivered AS DATE) > CAST(estimated AS DATE);

CREATE OR REPLACE TABLE gold.dim_customer AS
SELECT row_number() OVER (ORDER BY customer_id) AS customer_key, * FROM silver.customers;
CREATE OR REPLACE TABLE gold.dim_product AS
SELECT row_number() OVER (ORDER BY product_id) AS product_key, * FROM silver.products;
CREATE OR REPLACE TABLE gold.dim_seller AS
SELECT row_number() OVER (ORDER BY seller_id) AS seller_key, * FROM silver.sellers;
CREATE OR REPLACE TABLE gold.dim_payment AS
SELECT row_number() OVER (ORDER BY payment_name) AS payment_key, payment_name
FROM (SELECT DISTINCT payment_name FROM silver.payments);

CREATE OR REPLACE TABLE gold.fact_orders AS
SELECT o.order_id, c.customer_key, y.payment_key, o.status, o.order_date,
    was_late(o.delivered_at, o.estimated_at) AS is_late, r.score
FROM silver.orders o
JOIN gold.dim_customer c USING (customer_id)
LEFT JOIN silver.payments p USING (order_id)
LEFT JOIN gold.dim_payment y USING (payment_name)
LEFT JOIN silver.reviews r USING (order_id);

CREATE OR REPLACE TABLE gold.fact_sales AS
SELECT row_number() OVER (ORDER BY i.order_id, i.item_no) AS sales_key,
    uuidv7() AS sales_uuid,          -- public ID, hard to guess
    i.order_id, i.item_no, p.product_key, s.seller_key,
    i.price, i.freight, i.price + i.freight AS total_sales
FROM silver.items i
JOIN gold.dim_product p USING (product_id)
JOIN gold.dim_seller s USING (seller_id);
"""

CHECKS = {
    "duplicate orders": "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM gold.fact_orders",
    "duplicate items": "SELECT COUNT(*) - COUNT(DISTINCT (order_id, item_no)) FROM gold.fact_sales",
    "lost orders": "SELECT (SELECT COUNT(*) FROM silver.orders) - (SELECT COUNT(*) FROM gold.fact_orders)",
    "lost items": "SELECT (SELECT COUNT(*) FROM silver.items) - (SELECT COUNT(*) FROM gold.fact_sales)",
}

def gold(con):
    con.execute(SQL)
    for name, query in CHECKS.items():
        bad = con.execute(query).fetchone()[0]
        print(f"  check {name}: {bad}")
        if bad:
            raise ValueError(f"Data check failed: {name}")
