import re
import duckdb, pandas as pd, plotly.express as px, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
BANDS = ["00-04 night", "04-10 morning", "10-17 afternoon", "17-22 evening", "22-24 late"]

@st.cache_data
def load():
    df = duckdb.sql("select * from 'app_data/orders.parquet'").df()
    df["band"] = pd.cut(df.hr, [-1, 3, 9, 16, 21, 23], labels=BANDS).astype(str)
    df["week"] = pd.to_datetime(df.week).dt.strftime("%Y-%m-%d")
    df["cm"] = df.net_revenue - df.rider_cost - df.packaging_cost - df.store_cost
    df["net_gmv"] = df.gmv - df.refund_amt
    return df
df = load()

st.title("Zippto Night Owl")
st.caption("Delivered orders, cleaned, IST. Night = 00:00-04:00. Contribution margin includes night store cost; "
           "refunds are not deducted from margin unless ticked.")
# Headline: day vs night since launch, independent of the sidebar filters
launch = df[df.since_launch]
night, day = launch[launch.is_night], launch[~launch.is_night]
with st.container(border=True):
    st.subheader("Night orders lose money; day orders make money")
    h = st.columns(4)
    h[0].metric("Night margin / order", f"Rs {night.cm.mean():,.2f}")
    h[1].metric("Day margin / order", f"Rs {day.cm.mean():,.2f}")
    h[2].metric("Night store cost / night order", f"Rs {night.store_cost.mean():,.2f}")
    h[3].metric("Night total since launch", f"Rs {night.cm.sum()/1e5:,.1f} lakh")
    st.caption("All cities and groups, 28 Sep onwards, refunds not deducted. This box does not change with the filters.")

sb = st.sidebar
since = sb.toggle("Since launch only (28 Sep)", True)
base = df[df.since_launch] if since else df
def pick(label, col, options):
    chosen = sb.multiselect(label, options, placeholder="All")
    return chosen or options
cities = pick("City", "city", sorted(df.city.unique()))
bands = pick("Hour band", "band", BANDS)
weeks = pick("Week starting", "week", sorted(base.week.unique()))
groups = pick("Experiment group", "grp", ["control", "free_delivery"])
with_ref = sb.checkbox("Deduct refunds from margin")
f = base[base.city.isin(cities) & base.band.isin(bands) & base.week.isin(weeks) & base.grp.isin(groups)]
if with_ref:
    f = f.assign(cm=f.cm - f.refund_amt)
if f.empty:
    st.warning("No orders match these filters."); st.stop()

def summary(g):
    out = g.agg(orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
                margin_per_order=("cm", "mean"), total_margin=("cm", "sum"), on_time_pct=("on_time", "mean"))
    out["on_time_pct"] *= 100
    return out
def repeat(x):
    n = x.groupby("customer_id").size()
    return 100 * (n >= 2).mean() if len(n) else 0

k = st.columns(6)
k[0].metric("Orders", f"{len(f):,}")
k[1].metric("GMV", f"Rs {f.gmv.sum()/1e7:,.1f} Cr")
k[2].metric("AOV", f"Rs {f.gmv.mean():,.0f}")
k[3].metric("Margin / order", f"Rs {f.cm.mean():,.2f}")
k[4].metric("Repeat rate", f"{repeat(f):.1f}%", help="Customers with 2+ orders within the current selection")
k[5].metric("On time", f"{f.on_time.mean()*100:.1f}%")

t1, t2, t3, t4, t5 = st.tabs(["Trends", "Drill-down", "Experiment", "Outlook", "Ask the data"])
with t1:
    w = f.assign(period=f.is_night.map({True: "night", False: "day"}))
    w = summary(w.groupby(["week", "period"])).reset_index()
    a, b = st.columns(2)
    for i, (col, title) in enumerate([("orders", "Orders"), ("margin_per_order", "Margin per order (Rs)"),
                                      ("aov", "AOV (Rs)"), ("on_time_pct", "On-time %")]):
        (a if i % 2 == 0 else b).plotly_chart(px.line(w, x="week", y=col, color="period", markers=True, title=title), width="stretch")
with t2:
    st.subheader("City > store > hour")
    c = summary(f.groupby("city")).reset_index()
    st.plotly_chart(px.bar(c, x="city", y="margin_per_order", title="Margin per order by city"), width="stretch")
    st.dataframe(c.round(2), hide_index=True, width="stretch")
    city = st.selectbox("Open a city", sorted(f.city.unique()))
    fc = f[f.city == city]
    st.dataframe(summary(fc.groupby("store_id")).reset_index().round(2), hide_index=True, width="stretch")
    store = st.selectbox("Open a store", sorted(fc.store_id.unique()))
    h = summary(fc[fc.store_id == store].groupby("hr")).reset_index()
    st.plotly_chart(px.bar(h, x="hr", y="margin_per_order", title=f"{store}: margin per order by hour"), width="stretch")
    st.dataframe(h.round(2), hide_index=True, width="stretch")
with t3:
    st.caption("Fixed results for the full 8 weeks since launch (sidebar filters do not apply).")
    wk = pd.read_csv("outputs/exp_weekly.csv")
    fig = px.line(wk, x="week_no", y="lift_pct", markers=True, title="Night-order lift from free delivery, by week (95% CI)")
    fig.update_traces(error_y=dict(type="data", symmetric=False, array=wk.lift_high_pct - wk.lift_pct,
                                   arrayminus=wk.lift_pct - wk.lift_low_pct))
    fig.add_hline(y=0, line_dash="dot")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pd.read_csv("outputs/exp_effects.csv").round(4), hide_index=True, width="stretch")
    st.dataframe(pd.read_csv("outputs/exp_balance.csv").round(4), hide_index=True, width="stretch")
with t4:
    fc_ = pd.read_csv("outputs/forecast.csv")
    st.plotly_chart(px.line(fc_, x="d", y=["forecast", "low80", "high80"], title="Night orders per day, next 4 weeks"), width="stretch")
    st.caption("Assumes current policy continues. Range is the 10th-90th percentile of 14-day holdout errors.")
    st.subheader("What would make nights break even?")
    st.markdown("**Option A: raise the night delivery fee** (today Rs 25), keeping all 16 night stores. "
                "The effect of a higher fee on demand has not been tested.")
    st.dataframe(pd.read_csv("outputs/breakeven_fee.csv"), hide_index=True, width="stretch")
    st.markdown("**Option B: run fewer night stores**")
    st.dataframe(pd.read_csv("outputs/scenarios.csv"), hide_index=True, width="stretch")
with t5:
    st.caption("Keyword-based, no language model. Answers use the sidebar filters. "
               "Try: 'night margin by city', 'aov by hour', 'on time night vs day', 'orders by week'.")
    q = st.text_input("Question")
    if q:
        s = q.lower()
        metric = next((m for pat, m in [(r"margin|profit|money|loss", "margin_per_order"), (r"aov|order value|basket", "aov"),
                       (r"on.?time|late", "on_time_pct"), (r"gmv|revenue|sales", "gmv"), (r"order", "orders")] if re.search(pat, s)), None)
        dim = [d for pat, d in [(r"cit", "city"), (r"store", "store_id"), (r"hour", "hr"), (r"week", "week"),
                                (r"group|experiment|free", "grp"), (r"band", "band")] if re.search(pat, s)]
        if metric is None:
            st.info("I can answer about margin, AOV, on-time %, GMV or orders, by city, store, hour, week, band or experiment group.")
        else:
            x = f
            vs = bool(re.search(r"\bvs\b|versus|compare", s))
            if "night" in s and "day" in s or vs:
                x = x.assign(period=x.is_night.map({True: "night", False: "day"})); dim.append("period")
            elif "night" in s:
                x = x[x.is_night]
            elif re.search(r"\bday\b|daytime", s):
                x = x[~x.is_night]
            x = x.assign(all="all")
            if x.empty:
                st.info("No orders match that question under the current filters.")
            else:
                st.dataframe(summary(x.groupby(dim or ["all"])).reset_index()[(dim or ["all"]) + [metric]].round(2), hide_index=True)
