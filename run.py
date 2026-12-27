"""Run the full SQL pipeline.  Usage: python run.py <folder containing orders.csv etc.>"""
import sys, pathlib, duckdb
ROOT = pathlib.Path(__file__).parent
data = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "data")
con = duckdb.connect(str(ROOT / "outputs" / "zippto.duckdb"))
def statements(name):
    text = (ROOT / "sql" / name).read_text().replace("{data}", data)
    return [s for s in con.extract_statements(text)]
for s in statements("01_clean.sql"):
    con.execute(s)
for i, s in enumerate(statements("02_questions.sql"), 1):
    df = con.execute(s).df(); df.to_csv(ROOT / f"outputs/q{i:02d}.csv", index=False)
    print(f"--- Q{i}\n{df.to_string(index=False)}")
*views, last = statements("03_economics.sql")
for s in views: con.execute(s)
e = con.execute(last).df(); e.to_csv(ROOT / "outputs/unit_economics.csv", index=False)
print(e.to_string(index=False))
counts = {t: con.execute(f"select count(*) from {t}").fetchone()[0] for t in
          ["raw_orders", "normalised", "deduped", "no_test", "orders"]}
print(counts)
print(con.execute("""select (select count(*) from deduped where is_test) test_rows,
 (select count(*) from no_test where status='REFUNDED') refunds,
 (select count(*) from no_test where status='CANCELLED') cancelled,
 (select count(*) from raw_orders where lower(trim(city))<>city or city in ('Bombay','Bangalore','BLR','Gurgaon','Hyd')) bad_city,
 (select count(*) from raw_orders where city<>trim(city)) padded_city,
 (select sum(refund_amt) from orders where since_launch and is_night) night_refunds,
 (select count(*) from store_nights) store_nights,
 (select count(*) from store_nights s where not exists (select 1 from orders o where o.store_id=s.store_id and o.is_night and cast(o.ts_ist as date)=s.night)) empty_store_nights,
 (select count(*) from orders o join stores s using(store_id) where o.is_night and o.since_launch and not s.night_enabled) night_at_disabled,
 (select count(*) from orders where is_night and not since_launch) prelaunch_night""").df().T.to_string())
# compact order-level extract for the dashboard
con.execute(f"""COPY (select order_id, customer_id, store_id, city, week, hr, is_night, since_launch, grp, gmv, discount,
 refund_amt, on_time, net_revenue, rider_cost, packaging_cost, store_cost from econ order by ts_ist)
 TO '{ROOT}/app_data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)""")
con.execute(f"COPY store_nights TO '{ROOT}/app_data/store_nights.parquet' (FORMAT parquet)")
con.execute(f"COPY assignment TO '{ROOT}/app_data/assignment.parquet' (FORMAT parquet)")
