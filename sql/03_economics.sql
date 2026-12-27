-- M2: contribution margin per order by hour band and city, since launch.
CREATE OR REPLACE VIEW econ_band AS
SELECT *, CASE WHEN hr < 4 THEN '1. 00-04 night' WHEN hr < 10 THEN '2. 04-10 morning'
  WHEN hr < 17 THEN '3. 10-17 afternoon' WHEN hr < 22 THEN '4. 17-22 evening'
  ELSE '5. 22-24 late' END AS hour_band
FROM econ WHERE since_launch;

SELECT city, hour_band, COUNT(*) AS orders,
  ROUND(AVG(gmv), 2) AS gmv, ROUND(AVG(discount), 2) AS discount,
  ROUND(AVG(net_revenue), 2) AS net_revenue, ROUND(AVG(rider_cost), 2) AS rider,
  ROUND(AVG(packaging_cost), 2) AS packaging, ROUND(AVG(store_cost), 2) AS night_store,
  ROUND(AVG(net_revenue - rider_cost - packaging_cost - store_cost), 2) AS cm_per_order,
  ROUND(AVG(net_revenue - rider_cost - packaging_cost - store_cost - refund_amt), 2) AS cm_after_full_refunds
FROM econ_band GROUP BY GROUPING SETS ((city, hour_band), (hour_band), (city))
ORDER BY city NULLS FIRST, hour_band;
