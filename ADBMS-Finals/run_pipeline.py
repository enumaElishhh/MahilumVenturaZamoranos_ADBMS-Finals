"""Runs Bronze -> Silver -> Gold. Usage: python run_pipeline.py"""
from pathlib import Path
import duckdb

from pipeline.bronze import bronze
from pipeline.silver import silver
from pipeline.gold import gold

DB = Path(__file__).parent / "data" / "olist.duckdb"

DB.parent.mkdir(exist_ok=True)
con = duckdb.connect(str(DB))
con.execute("BEGIN")          # all or nothing: a failed run changes nothing
for step in (bronze, silver, gold):
    print(step.__name__.upper())
    step(con)
con.execute("COMMIT")
for t in ("gold.dim_customer", "gold.dim_product", "gold.fact_orders", "gold.fact_sales"):
    print(f"{t}: {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:,} rows")
con.close()
