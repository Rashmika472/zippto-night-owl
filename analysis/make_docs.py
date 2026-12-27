"""Build docs/report.pdf and docs/cfo_memo.pdf from outputs/."""
import pathlib, re, html, io, base64, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parents[1]; O = ROOT/"outputs"
def tbl(df): return df.to_html(index=False, border=0, na_rep="All", float_format=lambda v: f"{v:,.4f}".rstrip("0").rstrip("."))
REPO = "https://github.com/Rashmika472/zippto-night-owl"
DASH = "https://zippto-night-owl-rsvsbzuqgcsgwsnxxzaahu.streamlit.app"
LINKS = f"<p style='font-size:10pt'><b>Live dashboard:</b> <a href='{DASH}'>{DASH}</a><br><b>Code and SQL:</b> <a href='{REPO}'>{REPO}</a></p>"
CSS = """<style>body{font-family:Arial,Helvetica,sans-serif;font-size:11pt;line-height:1.5;color:#000;margin:0;-webkit-print-color-adjust:exact}
h1{font-size:21pt;line-height:1.2;margin:0 0 8px;color:#0b2545}h2{font-size:14pt;color:#0b2545;border-bottom:2.5px solid #0b2545;padding-bottom:3px;margin:20px 0 10px;break-after:avoid}
h3{font-size:11.5pt;color:#0b2545;margin:14px 0 6px;break-after:avoid}table{border-collapse:collapse;width:100%;font-size:10pt;margin:6px 0 10px}
th{background:#0b2545;color:#fff;text-align:left;padding:5px 7px}td{border-bottom:1px solid #9aa5b1;padding:4px 7px}tr{break-inside:avoid}tr:nth-child(even) td{background:#eef2f7}
pre{background:#f1f3f5;border-left:3px solid #0b2545;padding:6px 8px;font-size:8.5pt;white-space:pre-wrap;break-inside:avoid;margin:3px 0 10px}
.cards{display:flex;gap:10px;margin:14px 0}.card{flex:1;border:1.5px solid #0b2545;border-radius:6px;padding:9px 10px}.card b{display:block;font-size:18pt;color:#0b2545}.card span{font-size:9.5pt}
.page{break-before:page}.memo{line-height:1.38}.memo h2{margin:11px 0 6px}.memo p{margin:4px 0}.memo ul{margin:4px 0}.memo table{margin:4px 0 6px}.qa td:nth-child(2){width:27%}code{font-size:7.5pt;white-space:pre-wrap;display:block}img{width:100%;break-inside:avoid}ul{margin:6px 0;padding-left:20px}p{margin:6px 0}</style>"""

def chart(kind):
    fig, ax = plt.subplots(figsize=(8, 2.9), dpi=200)
    if kind == "city":
        d = pd.read_csv(O/"q07.csv")
        bars = ax.bar(d.city, d.night_cm_per_order, color="#b02a2a")
        ax.bar_label(bars, labels=[f"Rs {v:.1f}" for v in d.night_cm_per_order], padding=3, fontsize=10)
        ax.set_title("Contribution margin per night order, by city"); ax.set_ylim(d.night_cm_per_order.min()*1.25, 4)
    elif kind == "forecast":
        h = pd.read_csv(O/"daily_night.csv", parse_dates=["d"]); d = pd.read_csv(O/"forecast.csv", parse_dates=["d"])
        ax.plot(h.d, h.orders, color="#0b2545", lw=1.5, label="actual")
        ax.plot(d.d, d.forecast, color="#b02a2a", lw=1.8, label="forecast")
        ax.fill_between(d.d, d.low80, d.high80, color="#b02a2a", alpha=.2, label="80% range")
        ax.set_title("Night orders per day: actual and 4-week forecast"); ax.legend(frameon=False, ncol=3, fontsize=9); ax.set_ylim(0, h.orders.max()*1.35)
        import matplotlib.dates as md; ax.xaxis.set_major_formatter(md.DateFormatter("%d %b"))
    else:
        d = pd.read_csv(O/"exp_weekly.csv")
        ax.errorbar(d.week_no, d.lift_pct, yerr=[d.lift_pct-d.lift_low_pct, d.lift_high_pct-d.lift_pct], marker="o", color="#0b2545", capsize=4, lw=2)
        for x, y in zip(d.week_no, d.lift_pct): ax.annotate(f"{round(y)+0:d}%", (x, y), xytext=(8, 4), textcoords="offset points", fontsize=10)
        ax.set_title("Night-order lift from free delivery, by week (95% CI)"); ax.set_xlabel("Week since launch")
    ax.axhline(0, color="black", lw=1); ax.spines[["top","right"]].set_visible(False)
    buf = io.BytesIO(); fig.tight_layout(); fig.savefig(buf, format="png"); plt.close(fig)
    return f"<img src='data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}'>"

memo = """<h1>Night delivery: keep it, stop free delivery, shrink the store footprint</h1>
<p>To: CFO &nbsp; Re: Zippto Night Owl, 8 weeks from 28 September 2026</p>
<h2>Decision</h2>
<ul><li><b>End free night delivery now.</b></li>
<li><b>Run a 4-week test with fewer night stores:</b> Gurugram 4 to 2, Hyderabad 4 to 2, Mumbai 4 to 3. Keep Bengaluru at 4.</li>
<li><b>Stop rule:</b> if nights are still negative after the test, close nights in the cities that are.</li></ul>
<p>Today you are right: nights lose money. They made <b>Rs -21.52 per order</b> (day: Rs +97.17), about <b>Rs 6.3 lakh lost in 8 weeks</b>, or Rs 10.1 lakh if refunds are charged in full.</p>
<h2>Three pieces of evidence</h2>
<p><b>1. The loss is the store cost.</b> A night order earns Rs 48.71 after rider (Rs 58) and packaging (Rs 7), then carries Rs 70.23 of night store cost. Stores average 32.7 orders a night and need about 47 at the current mix.</p>
<p><b>2. Free delivery costs more than it brings.</b> It raised night orders per user by 14.9% (95% CI 10.3 to 19.4), but cut variable contribution per night order from Rs 62 to Rs 37. Total contribution per user fell 2.0% (CI -3.7 to -0.3).</p>
<p><b>3. The habit did not last.</b> The lift was 37% in week 1, 12% in week 3 and 0% in week 8 (CI -7 to +7). We found no clear rise in daytime orders (+1.0%, CI -0.8 to +2.7).</p>
<h2>What the plan is worth (estimate, not a measurement)</h2>
<table><tr><th>8-week night contribution, all users paying the fee</th><th>Refunds not deducted</th></tr>
<tr><td>Current 16 stores</td><td>about Rs -3.7 lakh</td></tr>
<tr><td>11 stores, all demand kept</td><td>about Rs +2.8 lakh</td></tr>
<tr><td>11 stores, demand kept needed to break even</td><td>about 84%</td></tr></table>
<p>Ending free delivery alone is not enough. Keeping 16 stores instead would need a night fee of about <b>Rs 38.50, not Rs 25</b>, with no demand lost (untested).</p>
<h2>Risks</h2>
<ul><li><b>Fewer stores means longer trips:</b> rider cost and lateness may rise, and some demand may go. Track both weekly.</li>
<li><b>Refunds:</b> night refunds run at 2.72% of GMV against 1.81% by day. Charged in full, even the 11-store plan is slightly negative, so refunds need their own fix.</li>
<li><b>Short window:</b> 8 weeks only; lifetime value is not measured.</li></ul>""" + LINKS

def queries():
    text = (ROOT/"sql/02_questions.sql").read_text()
    parts = re.split(r"(?m)^-- Q\d+.*$", text)[1:]
    return [p.strip() for p in parts]
answers = ["316,981 delivered orders",
 "1. Bengaluru Rs 32,123,771.74; 2. Mumbai Rs 29,164,027.49; 3. Gurugram Rs 17,017,372.66; 4. Hyderabad Rs 16,815,852.52",
 "16.89%", "Night Rs 475.08; day Rs 575.30", "Night 80.31%; day 66.58%", "Night Rs -21.52; day Rs 97.17", "Hyderabad (Rs -52.14)",
 "85.72% (of 8,968 night customers)", "Night 2.719%; day 1.810%", "3,702", "102,224", "Free delivery 0.7467; control 0.6501; lift +14.85%"]
qa = "".join(f"<h3>Q{i}. {a}</h3><pre>{html.escape(q)}</pre>" for i,(a,q) in enumerate(zip(answers, queries()),1))
clean = pd.DataFrame([
 ["City spelled 13 ways (case, spaces, Bombay, BLR, Hyd...)","102,359","Trim, lower-case, map to 4 cities","340,249","340,249"],
 ["legacy_pos stamps are UTC, app stamps are IST","102,224","Add 5h30 to legacy_pos","340,249","340,249"],
 ["Duplicate rows","3,702","Normalise first, then keep one identical copy","340,249","336,547"],
 ["Test orders (is_test, Rs 1, one QA customer)","900 (917 before de-duplication)","Remove","336,547","335,647"],
 ["Refunds as negative rows, id ending -R","10,005","Strip -R, attach to the original order","335,647","325,642"],
 ["Cancelled orders","8,661","Exclude","325,642","316,981"]], columns=["Issue","Rows affected","Fix","Before","After"])
eff = pd.read_csv(O/"exp_effects.csv"); eff = eff[eff.method.ne("raw")]
def pv(v): return "<0.001" if v < 0.001 else f"{v:.3f}"
effects = pd.DataFrame({"Metric": eff.metric, "Free": eff.free_delivery.map("{:.3f}".format), "Control": eff.control.map("{:.3f}".format),
  "Lift %": eff.lift_pct.map("{:+.1f}".format), "95% CI (%)": [f"{a:+.1f} to {b:+.1f}" for a,b in zip(eff.lift_low_pct, eff.lift_high_pct)], "p": eff.p_value.map(pv)})
bal = pd.read_csv(O/"exp_balance.csv")
balance = pd.DataFrame({"Check": ["Group size","City mix","Days since 1 Jun 2025 at signup","Orders before launch","Margin before launch (Rs)"],
  "Free": [f"{v:,.2f}".replace(".00","") if pd.notna(v) else "-" for v in bal.free_delivery],
  "Control": [f"{v:,.2f}".replace(".00","") if pd.notna(v) else "-" for v in bal.control], "p": bal.p_value.map(pv)})
ue = pd.read_csv(O/"unit_economics.csv")
def econ(d, first, col):
    return pd.DataFrame({first: d[col], "Orders": d.orders.map("{:,}".format), "GMV": d.gmv.map("{:.0f}".format), "Disc.": d.discount.map("{:.1f}".format), "Net revenue": d.net_revenue.map("{:.2f}".format),
      "Rider": d.rider.map("{:.2f}".format), "Packaging": d.packaging.map("{:.2f}".format), "Store": d.night_store.map("{:.2f}".format),
      "Margin": d.cm_per_order.map("{:+.2f}".format), "After refunds": d.cm_after_full_refunds.map("{:+.2f}".format)})
by_band = econ(ue[ue.city.isna()].assign(hour_band=lambda d: d.hour_band.str[3:]), "Hour band", "hour_band")
by_city = econ(ue[ue.city.notna() & ue.hour_band.fillna("").str.startswith("1.")], "City (night)", "city")
full = ue[ue.city.notna() & ue.hour_band.notna()].assign(k=lambda d: d.city + ", " + d.hour_band.str[3:])
by_both = econ(full, "City, hour band", "k")
sc = pd.read_csv(O/"scenarios.csv")
scen = pd.DataFrame({"City": sc.city, "Night stores": sc.night_stores, "Orders per store-night": sc.orders_per_store_night_if_all_demand_kept,
  "Break-even orders": sc.breakeven_orders_per_store_night, "Margin per order": sc.cm_per_order.map("{:+.2f}".format)})
halo = pd.read_csv(O/"halo.csv")
halo = pd.DataFrame({"Group": halo.night_user.map({True:"Ordered at night", False:"Never ordered at night"}), "Users": halo.users.map("{:,}".format),
  "Day orders before": halo.pre_day.map("{:.2f}".format), "Day orders after": halo.post_day.map("{:.2f}".format), "Change": halo.change.map("{:+.2f}".format)})
fe = pd.read_csv(O/"breakeven_fee.csv")
def fee_table(col):
    t = fe.pivot(index="city", columns="demand_drop_pct", values=col).loc[["Bengaluru","Mumbai","Hyderabad","Gurugram","All cities"]]
    return pd.DataFrame({"City": t.index, "No demand lost": t[0].map("Rs {:.2f}".format), "10% lost": t[10].map("Rs {:.2f}".format), "20% lost": t[20].map("Rs {:.2f}".format)})
did = pd.read_csv(O/"halo_did.csv")
did_t = pd.DataFrame({"Compared with never-night users": did.group, "Users": did.users.map("{:,}".format),
  "Extra change in day orders": did.did_day_orders.map("{:+.3f}".format), "95% CI": [f"{a:+.3f} to {b:+.3f}" for a,b in zip(did.ci_low, did.ci_high)]})
summary_answers = "<table class='qa'><tr><th>#</th><th>Answer</th><th>Query</th></tr>" + "".join(
  f"<tr><td>{i}</td><td>{a}</td><td><code>{html.escape(q)}</code></td></tr>" for i,(a,q) in enumerate(zip(answers, queries()),1)) + "</table>"
cards = "".join(f"<div class='card'><b>{v}</b><span>{t}</span></div>" for v,t in [("Rs -21.52","margin per night order"),("Rs +97.17","margin per day order"),("+14.9%","8-week lift from free delivery"),("0%","lift by week 8 (CI -7 to +7)")])
shot = f"<img style='border:1px solid #999' src='data:image/png;base64,{base64.b64encode((ROOT/'docs/dashboard.png').read_bytes()).decode()}'>"
report = f"""<div class="memo">{memo}</div><h1 class="page">Zippto Night Owl: are late-night orders making or losing money?</h1>
<p style="font-size:12.5pt"><b>Losing money today.</b> Each night order earns money after rider and packaging, but night store cost turns it negative. Free delivery made this worse, and its effect did not last.</p>
{LINKS}
<div class="cards">{cards}</div>
<p><b>Recommendation:</b> end free night delivery, and test fewer night stores in Gurugram, Hyderabad and Mumbai.</p>
{chart("city")}
<h2>1. Data quality</h2>{tbl(clean)}
<p>Of the 3,702 duplicates, 1,133 were exact copies, 1,022 differed only in city spelling, 775 only in time zone and 772 in both. An exact-match de-duplication would miss 2,569.</p>
<p>Refunds are stamped 6 hours after their order, so each is assigned to its order's date and hour.</p>
<h2 class="page">2. Unit economics</h2>
<p>Margin = 22% x (GMV - discount) + delivery fee - rider cost - Rs 7 packaging - night store cost (Rs 2,300 x 16 stores x 56 nights). All figures are rupees per order, since launch.</p>
<h3>By hour band, all cities</h3>{tbl(by_band)}<h3>Night orders by city</h3>{tbl(by_city)}<h3>Every city by hour band</h3>{tbl(by_both)}<p><b>Are night orders margin-positive?</b> No, in all four cities, once store cost is included.</p>
<p><b>Refunds:</b> the cost sheet's revenue formula does not include them, so "Margin" excludes them. "After refunds" deducts the full refunded amount, the harshest case.</p>
<h2 class="page">3. The 12 questions</h2>{summary_answers}
<p>Queries run on the cleaned tables built by sql/01_clean.sql. All answers were re-derived separately in pandas and matched.</p>
<h2 class="page">4. Experiment: free night delivery vs control</h2>{chart("weekly")}
<p>The lift shrinks week by week (p &lt; 0.001), so the 8-week average of +14.9% overstates what to expect from now on.</p>
<h3>Randomisation</h3>{tbl(balance)}
<p>Groups are balanced on size, city and pre-launch behaviour. Signup date differs by about 3 days, a very small gap that is adjusted for. Night fee was Rs 0 for free delivery and Rs 25 for control.</p>
<h3>Effects</h3>{tbl(effects)}
<p>Adjusted for pre-launch orders and signup date; ratio metrics use a bootstrap over users. Frequency, AOV and margin per order are conditional on ordering, so the per-assigned-user rows are the causal ones. Several metrics are tested, so read p-values near 0.02 with caution.</p>
<h2 class="page">5. Scenarios: how nights could break even</h2>
<h3>Option A: raise the night delivery fee (today Rs 25), keep 16 stores</h3>{tbl(fee_table("breakeven_fee"))}
<h3>Same, with refunds deducted in full</h3>{tbl(fee_table("breakeven_fee_with_refunds"))}
<p>Fee per night order needed for zero contribution, using control-group demand and margin. We have not tested how demand responds to a higher fee, so the 10% and 20% columns are what-if cases, not estimates. Gurugram and Hyderabad would need fees several times today's, which points to store changes there.</p>
<h3>Option B: fewer night stores</h3>{tbl(scen)}
<p>Assumes all demand is kept and every user pays the fee. Retention after closing stores is unknown, which is why this should be run as a test.</p>
<h2>6. Dashboard</h2><p>Filters: city, hour band, week and experiment group. Drill-down: city, store, hour. Live at <a href="{DASH}">{DASH}</a>.</p>{shot}
<h2>7. Bonus analysis</h2><h3>Do night users order more by day?</h3>{tbl(halo)}
<h3>Difference-in-differences with 95% confidence intervals</h3>{tbl(did_t)}
<p>Each row compares the change in day orders per user (8 weeks after launch minus 8 weeks before) with users who never ordered at night. Every interval includes zero: no evidence that night ordering changes daytime ordering. This comparison is observational, since users choose to order at night. The randomised comparison (+1.1%, CI -0.3 to +2.4) shows no significant day effect either.</p>
<h3>4-week night demand forecast</h3><p>About 3,570 night orders a week under current policy. The method was chosen on a 14-day holdout (error about 3.2%).</p>{chart("forecast")}
<h3>Ask the data</h3><p>A keyword-based question box in the dashboard. It does not use a language model.</p>
<div style="break-inside:avoid"><h2>8. AI judgment</h2>{(ROOT/"docs/ai_judgment.html").read_text()}</div>"""

with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_page()
    tight = "<style>body{line-height:1.38}h2{margin:11px 0 6px}p{margin:4px 0}ul{margin:4px 0}table{margin:4px 0 6px}</style>"
    for name, body in [("cfo_memo", memo), ("report", report)]:
        extra = tight if name == "cfo_memo" else ""
        g.set_content(f"<meta charset='utf-8'>{CSS}{extra}<body>{body}</body>")
        g.pdf(path=str(ROOT/f"docs/{name}.pdf"), format="A4", margin=dict(top="15mm",bottom="15mm",left="15mm",right="15mm"))
    b.close()
