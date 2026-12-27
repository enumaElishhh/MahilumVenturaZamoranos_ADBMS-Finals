from pathlib import Path
import duckdb
import streamlit as st

DB = Path(__file__).parent / "data" / "olist.duckdb"
st.set_page_config(page_title="Olist sales dashboard", layout="wide")
st.title("Olist online store sales, Brazil")

if not DB.exists():
    st.error("No database yet. Run: python run_pipeline.py")
    st.stop()

@st.cache_data
def run_query(sql, params, version):
    """Run SQL and return a list of dictionaries."""
    with duckdb.connect(str(DB), read_only=True) as con:
        cur = con.execute(sql, params)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]
    
def query(sql, params=None):
    return run_query(sql, params, DB.stat().st_mtime)

def chart(title, rows, x, y, label, note, kind="bar", horizontal=False):
    st.subheader(title)
    cat = {"field": x, "type": "nominal", "sort": None, "title": None}
    num = {"field": y, "type": "quantitative", "title": label}
    st.vega_lite_chart({
        "data": {"values": rows},
        "mark": {"type": kind, "tooltip": True, "color": "#0b7a75"},
        "encoding": {"x": num, "y": cat} if horizontal else {"x": cat, "y": num},
    }, width="stretch")
    st.caption(note)

years = [r["y"] for r in query(
    "SELECT DISTINCT year(order_date) AS y FROM gold.fact_orders ORDER BY y")]
states = [r["state"] for r in query("SELECT DISTINCT state FROM gold.dim_customer ORDER BY 1")]
year = st.sidebar.selectbox("Year", ["All"] + years)
state = st.sidebar.selectbox("Customer state", ["All"] + states)

BASE = """WITH o AS (
    SELECT f.* FROM gold.fact_orders f JOIN gold.dim_customer c USING (customer_key)
    WHERE f.status = 'delivered'
    AND ($year IS NULL OR year(f.order_date) = $year)
    AND ($state IS NULL OR c.state = $state))
"""
p = {"year": None if year == "All" else year,
    "state": None if state == "All" else state}

k = query(BASE + """
SELECT (SELECT COUNT(*) FROM o) AS orders,
    (SELECT SUM(price) FROM gold.fact_sales JOIN o USING (order_id)) AS revenue,
    (SELECT AVG(score) FROM o) AS score,
    (SELECT 100 * AVG(CAST(is_late AS INT)) FROM o) AS late""", p)[0]

if not k["orders"]:
    st.info("No delivered orders for this filter. Try another year or state.")
    st.stop()

a, b, c, d = st.columns(4)
a.metric("Delivered orders", f"{k['orders']:,}", border=True)
b.metric("Item revenue", f"R$ {float(k['revenue']):,.0f}", border=True)
c.metric("Average review", f"{k['score']:.2f} / 5" if k["score"] else "none", border=True)
d.metric("Late deliveries", f"{k['late']:.1f}%" if k["late"] is not None else "none", border=True)
sales, delivery, sellers = st.tabs(["Sales", "Delivery", "Sellers"])

with sales:
    chart("Revenue per month", query(BASE + """
    SELECT strftime(o.order_date, '%Y-%m') AS month, CAST(SUM(s.price) AS DOUBLE) AS revenue
    FROM o JOIN gold.fact_sales s USING (order_id)
    GROUP BY month ORDER BY month""", p), "month", "revenue",
        "Item revenue (R$)", "Delivered orders by purchase month.")

with sales:
    chart("Top 10 categories", query(BASE + """
    SELECT d.category, CAST(SUM(s.price) AS DOUBLE) AS revenue
    FROM o JOIN gold.fact_sales s USING (order_id) JOIN gold.dim_product d USING (product_key)
    GROUP BY d.category ORDER BY revenue DESC LIMIT 10""", p),
        "category", "revenue", "Item revenue (R$)", "The top 10 categories.", horizontal=True)
    
with delivery:
    chart("Review score: on time vs late", query(BASE + """
    SELECT CASE WHEN is_late THEN 'Late' ELSE 'On time' END AS delivery,
        ROUND(AVG(score), 2) AS average_score
    FROM o WHERE is_late IS NOT NULL AND score IS NOT NULL
    GROUP BY delivery ORDER BY delivery""", p), "delivery", "average_score",
        "Average review (1 to 5)", "Compares reviews of late and on-time orders.")

with sales:
    chart("How customers paid", query(BASE + """
    SELECT y.payment_name AS payment, COUNT(*) AS orders
    FROM o JOIN gold.dim_payment y USING (payment_key)
    GROUP BY payment ORDER BY orders DESC""", p), "payment", "orders",
        "Orders", "Each order counts once, under its largest payment.", horizontal=True)

with sellers:
    chart("Seller states with above-average sales", query(BASE + """
    , sales AS (SELECT d.state, CAST(SUM(s.total_sales) AS DOUBLE) AS total_sales
    FROM o JOIN gold.fact_sales s USING (order_id)
    JOIN gold.dim_seller d USING (seller_key) GROUP BY d.state)
    SELECT state, SUM(total_sales) AS total_sales FROM sales
    GROUP BY state
    HAVING SUM(total_sales) > (SELECT AVG(total_sales) FROM sales)
    ORDER BY total_sales DESC""", p), "state", "total_sales",
        "Sales incl. freight (R$)", "States that sold more than the average state.")
