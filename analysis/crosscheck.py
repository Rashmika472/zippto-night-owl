"""Re-derive the answers in pandas, independently of the SQL. Usage: python analysis/crosscheck.py <data folder>"""
import sys, pandas as pd
D = sys.argv[1]
r = pd.read_csv(f"{D}/orders.csv")
utc = r.created_at.str.endswith("Z")
ts = pd.to_datetime(r.created_at.str.replace("T"," ").str.rstrip("Z"))
r["ts"] = ts + pd.to_timedelta(utc.astype(int)*330, unit="min")
r["city"] = r.city.str.strip().str.lower().replace({"bombay":"mumbai","bangalore":"bengaluru","blr":"bengaluru","gurgaon":"gurugram","hyd":"hyderabad"})
x = r.drop(columns=["created_at","source_system"]).drop_duplicates()
dups = len(r)-len(x); x = x[~x.is_test]
ref = x[x.status=="REFUNDED"]; ref = -ref.set_index(ref.order_id.str[:-2]).gmv
o = x[x.status=="DELIVERED"].copy()
o["ref"] = o.order_id.map(ref).fillna(0); o["night"] = o.ts.dt.hour < 4
p = o[o.ts >= "2026-09-28"].copy()
rider = pd.read_csv(f"{D}/cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
p["cm"] = .22*(p.gmv-p.discount)+p.delivery_fee-p.ts.dt.hour.map(rider)-7
stores = pd.read_csv(f"{D}/stores.csv"); nights = (p.ts.dt.normalize().max()-pd.Timestamp("2026-09-28")).days+1
fixed = stores[stores.night_enabled].groupby("city").size()*nights*2300
g = p.groupby("night")
e = pd.read_csv(f"{D}/experiment_assignment.csv")
per = p[p.night].customer_id.map(e.set_index("customer_id").experiment_group).value_counts()/e.experiment_group.value_counts()
cm_city = (p[p.night].groupby("city").cm.sum()-fixed.rename(str.lower))/p[p.night].groupby("city").size()
for k,v in {1:len(o), 2:(p.gmv-p.ref).groupby(p.city).sum().sort_values(ascending=False).round(2).to_dict(),
 3:round(p.night.mean()*100,2), 4:g.gmv.mean().round(2).to_dict(),
 5:(g.apply(lambda a:(a.delivered_minutes<=a.promised_minutes).mean())*100).round(2).to_dict(),
 6:{False:round(g.cm.mean()[False],2), True:round((p[p.night].cm.sum()-fixed.sum())/p.night.sum(),2)},
 7:cm_city.sort_values().round(2).to_dict(), 8:round((p[p.night].groupby("customer_id").size()>=2).mean()*100,2),
 9:(g.ref.sum()/g.gmv.sum()*100).round(3).to_dict(), 10:dups, 11:int(utc.sum()),
 12:(per.round(4).to_dict(), round((per["free_delivery"]/per["control"]-1)*100,2))}.items(): print(f"Q{k}: {v}")
