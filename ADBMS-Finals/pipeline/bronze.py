from pathlib import Path
from urllib.request import urlretrieve

DATA = Path(__file__).resolve().parents[1] / "data"
URL = "https://raw.githubusercontent.com/dujiaying/olist/master/data/"
FILES = {name: f"olist_{name}_dataset.csv" for name in (
    "orders", "order_items", "order_payments", "customers", "products",
    "sellers", "order_reviews")}
FILES["categories"] = "product_category_name_translation.csv"

def bronze(con):
    for folder in ("raw", "bronze"):
        (DATA / folder).mkdir(parents=True, exist_ok=True)
    for name, filename in FILES.items():
        csv = DATA / "raw" / filename
        if not csv.exists():
            print("  downloading", filename)
            urlretrieve(URL + filename, csv.with_suffix(".part"))
            csv.with_suffix(".part").rename(csv)
        out = (DATA / "bronze" / f"{name}.parquet").as_posix()
        con.execute(f"""COPY (SELECT * FROM read_csv('{csv.as_posix()}',
            header=true, all_varchar=true)) TO '{out}' (FORMAT PARQUET)""")
        con.execute(f"""CREATE OR REPLACE VIEW bronze_{name} AS
            SELECT * FROM '{out}'""")
