"""M4 experiment readout. Run after run.py."""
import pathlib, json, duckdb, numpy as np, pandas as pd
from scipy import stats
ROOT = pathlib.Path(__file__).resolve().parents[1]
con = duckdb.connect(str(ROOT/"outputs/zippto.duckdb"), read_only=True)

u = con.execute("""
WITH o AS (
 SELECT customer_id,
  COUNT(*) FILTER (WHERE is_night AND since_launch) AS night_orders,
  SUM(gmv) FILTER (WHERE is_night AND since_launch) AS night_gmv,
  SUM(net_revenue-rider_cost-packaging_cost) FILTER (WHERE is_night AND since_launch) AS night_cm,
  COUNT(*) FILTER (WHERE NOT is_night AND since_launch) AS day_orders,
  SUM(net_revenue-rider_cost-packaging_cost) FILTER (WHERE since_launch) AS total_cm,
  SUM(net_revenue-rider_cost-packaging_cost-refund_amt) FILTER (WHERE since_launch) AS total_cm_refunds,
  COUNT(*) FILTER (WHERE NOT since_launch) AS pre_orders,
  SUM(net_revenue-rider_cost-packaging_cost) FILTER (WHERE NOT since_launch) AS pre_cm
 FROM econ GROUP BY 1)
SELECT a.customer_id, a.experiment_group AS grp, c.city, c.signup_date, o.* EXCLUDE(customer_id)
FROM assignment a JOIN customers c USING (customer_id) LEFT JOIN o USING (customer_id) ORDER BY 1""").df()
num = ["night_orders","night_gmv","night_cm","day_orders","total_cm","total_cm_refunds","pre_orders","pre_cm"]
u[num] = u[num].fillna(0)
u["converted"] = (u.night_orders > 0).astype(float)
u["signup_days"] = (pd.to_datetime(u.signup_date) - pd.Timestamp("2025-06-01")).dt.days
T = u.grp == "free_delivery"

# 1. randomisation checks
bal = []
n = [T.sum(), (~T).sum()]
bal.append(("group size (SRM chi-square)", n[0], n[1], stats.chisquare(n).pvalue, np.nan))
ct = pd.crosstab(u.city, u.grp)
bal.append(("city mix (chi-square)", np.nan, np.nan, stats.chi2_contingency(ct)[1], np.nan))
for m in ["signup_days","pre_orders","pre_cm"]:
    a, b = u.loc[T, m], u.loc[~T, m]
    bal.append((m, a.mean(), b.mean(), stats.ttest_ind(a, b, equal_var=False).pvalue,
                (a.mean()-b.mean())/np.sqrt((a.var()+b.var())/2)))
bal = pd.DataFrame(bal, columns=["check","free_delivery","control","p_value","std_diff"])

def diff(a, b):
    d = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    return d, d-1.96*se, d+1.96*se, 2*stats.norm.sf(abs(d/se))

def cuped(metric):
    """Adjust by pre-launch orders and signup date (both fixed before assignment)."""
    X = u[["pre_orders","signup_days"]].to_numpy(float); X = X - X.mean(0)
    y = u[metric].to_numpy(float)
    beta = np.linalg.lstsq(X, y - y.mean(), rcond=None)[0]
    return pd.Series(y - X @ beta, index=u.index)

rows = []
for label, m in [("night conversion (share of users)","converted"), ("night orders per assigned user","night_orders"),
                 ("day orders per assigned user","day_orders"), ("night variable contribution per user (Rs)","night_cm"),
                 ("total variable contribution per user (Rs)","total_cm"),
                 ("total contribution after refunds per user (Rs)","total_cm_refunds")]:
    for method, y in [("raw", u[m]), ("adjusted", cuped(m))]:
        d, lo, hi, p = diff(y[T], y[~T]); base = y[~T].mean()
        rows.append((label, method, y[T].mean(), base, d, lo, hi, p, 100*d/base, 100*lo/base, 100*hi/base))

# ratio metrics: resample USERS (orders from one user are not independent)
rng = np.random.default_rng(42)
for label, nm, dn in [("night orders per converting user (frequency)","night_orders","converted"),
                      ("night AOV (Rs)","night_gmv","night_orders"),
                      ("night variable contribution per order (Rs)","night_cm","night_orders")]:
    A = u.loc[T,[nm,dn]].to_numpy(); B = u.loc[~T,[nm,dn]].to_numpy()
    r = lambda x: x[:,0].sum()/x[:,1].sum()
    boot = np.array([r(A[rng.integers(0,len(A),len(A))]) - r(B[rng.integers(0,len(B),len(B))]) for _ in range(3000)])
    d, base = r(A)-r(B), r(B); lo, hi = np.percentile(boot,[2.5,97.5])
    p = 2*stats.norm.sf(abs(d/boot.std()))
    rows.append((label,"user bootstrap",r(A),base,d,lo,hi,p,100*d/base,100*lo/base,100*hi/base))
res = pd.DataFrame(rows, columns=["metric","method","free_delivery","control","diff","ci_low","ci_high","p_value","lift_pct","lift_low_pct","lift_high_pct"])

# 2. novelty: weekly lift
w = con.execute("""SELECT week, grp, COUNT(*) FILTER (WHERE is_night) AS night_orders,
 SUM(net_revenue-rider_cost-packaging_cost) AS total_cm FROM econ WHERE since_launch GROUP BY ALL""").df()
uw = con.execute("""SELECT customer_id, week, COUNT(*) FILTER (WHERE is_night) AS k FROM econ WHERE since_launch GROUP BY ALL""").df()
mat = uw.pivot(index="customer_id", columns="week", values="k").reindex(u.customer_id).fillna(0).to_numpy()
weeks = sorted(uw.week.unique()); wk = []
for j, week in enumerate(weeks):
    a, b = mat[T.to_numpy(), j], mat[~T.to_numpy(), j]; d, lo, hi, p = diff(pd.Series(a), pd.Series(b))
    wk.append((week, j+1, a.mean(), b.mean(), 100*d/b.mean(), 100*lo/b.mean(), 100*hi/b.mean(), p))
wk = pd.DataFrame(wk, columns=["week","week_no","free_per_user","control_per_user","lift_pct","lift_low_pct","lift_high_pct","p_value"])
# trend in the per-user treatment effect: slope of each user's weekly orders, compared between groups
x = np.arange(len(weeks)) - (len(weeks)-1)/2
slopes = pd.Series(mat @ x / (x @ x)); d, lo, hi, p = diff(slopes[T], slopes[~T])
trend = dict(extra_night_orders_per_user_change_per_week=d, ci_low=lo, ci_high=hi, p_value=p)

for name, df in [("exp_balance",bal),("exp_effects",res),("exp_weekly",wk)]:
    df.to_csv(ROOT/f"outputs/{name}.csv", index=False); print(df.round(4).to_string(index=False), "\n")
(ROOT/"outputs/exp_trend.json").write_text(json.dumps(trend, indent=1)); print(trend)
