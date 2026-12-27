"""Scenarios, daytime halo, 4-week night demand forecast. Run after run.py."""
import pathlib, duckdb, numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
con = duckdb.connect(str(ROOT/"outputs/zippto.duckdb"), read_only=True)

# A. Break-even and scenarios. Night demand without the waiver = control-group rate x all users.
users = con.execute("select experiment_group g, count(*) n from assignment group by 1").df().set_index("g").n
base = con.execute("""select city, count(*) filter (where grp='control') ctrl_orders,
  avg(net_revenue-rider_cost-packaging_cost) filter (where grp='control') var_cm
  from econ where is_night and since_launch group by 1 order by 1""").df()
cu = con.execute("select c.city, count(*) n, count(*) filter (where experiment_group='control') nc from assignment join customers c using(customer_id) group by 1 order by 1").df()
rows=[]
for (_,r),(_,k) in zip(base.iterrows(), cu.iterrows()):
    orders = r.ctrl_orders * k.n / k.nc
    for stores in (4,3,2):
        per_sn = orders/(stores*56)
        rows.append((r.city, stores, round(per_sn,1), round(r.var_cm,2), round(2300/r.var_cm,1), round(r.var_cm-2300/per_sn,2),
                     round(100*min(1,(2300/r.var_cm)/per_sn),1)))
sc = pd.DataFrame(rows, columns=["city","night_stores","orders_per_store_night_if_all_demand_kept","var_cm_with_fee",
                                 "breakeven_orders_per_store_night","cm_per_order","min_demand_retention_to_breakeven_pct"])
sc.to_csv(ROOT/"outputs/scenarios.csv", index=False); print(sc.to_string(index=False))

# A2. Night delivery fee needed to break even (control-group demand and margin, fee Rs 25 today).
ref = con.execute("""select city, sum(refund_amt) filter (where grp='control')/count(*) filter (where grp='control') r
  from econ where is_night and since_launch group by 1""").df().set_index("city").r
cur = sc[sc.night_stores == 4].set_index("city")
n = cur.orders_per_store_night_if_all_demand_kept * 4 * 56
# recompute city order volumes without rounding
vol = pd.Series({r.city: r.ctrl_orders * k.n / k.nc for (_, r), (_, k) in zip(base.iterrows(), cu.iterrows())})
var = base.set_index("city").var_cm
fee_rows = []
for drop in (0, 0.1, 0.2):
    for city in list(vol.index) + ["All cities"]:
        cities = list(vol.index) if city == "All cities" else [city]
        orders = vol[cities].sum() * (1 - drop)
        margin = (var[cities] * vol[cities]).sum() / vol[cities].sum()
        refunds = (ref[cities] * vol[cities]).sum() / vol[cities].sum()
        fee = 25 + 4 * 56 * 2300 * len(cities) / orders - margin
        fee_rows.append((city, int(drop * 100), round(fee, 2), round(fee + refunds, 2)))
fees = pd.DataFrame(fee_rows, columns=["city", "demand_drop_pct", "breakeven_fee", "breakeven_fee_with_refunds"])
fees.to_csv(ROOT/"outputs/breakeven_fee.csv", index=False); print(fees.to_string(index=False))

# B. Do night users order more in the day? Difference-in-differences (observational).
h = con.execute("""
with f as (select customer_id, bool_or(is_night and since_launch) night_user,
   count(*) filter (where not is_night and not since_launch) pre,
   count(*) filter (where not is_night and since_launch) post from orders group by 1)
select coalesce(night_user,false) night_user, count(*) users, avg(coalesce(pre,0)) pre_day, avg(coalesce(post,0)) post_day
from assignment a left join f using(customer_id) group by 1 order by 1""").df()
h["change"] = h.post_day - h.pre_day
h.to_csv(ROOT/"outputs/halo.csv", index=False); print(h.round(3).to_string(index=False))

# difference-in-differences with 95% CI, also split by how often the user ordered at night
pu = con.execute("""
with f as (select customer_id, count(*) filter (where is_night and since_launch) nights,
   count(*) filter (where not is_night and not since_launch) pre,
   count(*) filter (where not is_night and since_launch) post from orders group by 1)
select coalesce(nights,0) nights, coalesce(post,0)-coalesce(pre,0) change from assignment a left join f using(customer_id) order by a.customer_id""").df()
never = pu[pu.nights == 0].change
did = []
for label, mask in [("Any night order", pu.nights > 0), ("1 night order", pu.nights == 1),
                    ("2-3 night orders", pu.nights.between(2, 3)), ("4 or more night orders", pu.nights >= 4)]:
    x = pu[mask].change; d_ = x.mean() - never.mean()
    se = np.sqrt(x.var()/len(x) + never.var()/len(never))
    did.append((label, len(x), round(d_, 3), round(d_ - 1.96*se, 3), round(d_ + 1.96*se, 3)))
did = pd.DataFrame(did, columns=["group", "users", "did_day_orders", "ci_low", "ci_high"])
did.to_csv(ROOT/"outputs/halo_did.csv", index=False); print(did.to_string(index=False))

# C. Forecast: daily night orders, next 28 days. Pick the method on a 14-day holdout.
d = con.execute("select cast(ts_ist as date) d, count(*) y from orders where is_night and since_launch group by 1 order by 1").df()
d["d"] = pd.to_datetime(d.d); d["dow"] = d.d.dt.dayofweek
d[["d","y"]].rename(columns={"y":"orders"}).to_csv(ROOT/"outputs/daily_night.csv", index=False)
def fit(train, future, method):
    if method == "seasonal_naive_week":
        last = train.tail(7).set_index("dow").y; return future.dow.map(last).to_numpy(float)
    window = train.tail(28)
    factor = train.y.groupby(train.dow).mean()/train.y.mean()
    if method == "recent_level_x_weekday":
        return window.y.mean()*future.dow.map(factor).to_numpy(float)
    t = (window.d - train.d.iloc[0]).dt.days; z = window.y/window.dow.map(factor)
    b, a = np.polyfit(t, z, 1)
    return (a + b*(future.d - train.d.iloc[0]).dt.days).to_numpy()*future.dow.map(factor).to_numpy(float)
tr, te = d.iloc[:-14], d.iloc[-14:]
scores = {m: float(np.mean(np.abs(fit(tr,te,m)-te.y)/te.y)*100) for m in ["seasonal_naive_week","recent_level_x_weekday","trend_x_weekday"]}
best = min(scores, key=scores.get); print(scores, best)
fut = pd.DataFrame({"d": pd.date_range(d.d.iloc[-1]+pd.Timedelta(days=1), periods=28)}); fut["dow"]=fut.d.dt.dayofweek
res = te.y - fit(tr,te,best); lo, hi = np.quantile(res, [0.1,0.9])
fut["forecast"] = fit(d,fut,best).round(); fut["low80"]=(fut.forecast+lo).round(); fut["high80"]=(fut.forecast+hi).round()
fut[["d","forecast","low80","high80"]].to_csv(ROOT/"outputs/forecast.csv", index=False)
pd.DataFrame(scores.items(), columns=["method","holdout_mape_pct"]).to_csv(ROOT/"outputs/forecast_backtest.csv", index=False)
print("history weekly:", d.set_index("d").y.resample("W").sum().tolist()); print("forecast weekly:", fut.set_index("d").forecast.resample("W").sum().tolist())
