-- Q1
SELECT COUNT(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, ROUND(SUM(gmv - refund_amt), 2) AS net_gmv,
       RANK() OVER (ORDER BY SUM(gmv - refund_amt) DESC) AS rank
FROM orders WHERE since_launch GROUP BY city ORDER BY rank;
-- Q3
SELECT ROUND(100.0 * AVG(is_night::INT), 2) AS night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, ROUND(AVG(gmv), 2) AS aov
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       ROUND(100.0 * AVG(on_time::INT), 2) AS on_time_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6 (store cost includes empty store-nights because the full cost is added to the night total)
WITH v AS (
  SELECT is_night, COUNT(*) AS n, SUM(net_revenue - rider_cost - packaging_cost) AS contrib
  FROM econ WHERE since_launch GROUP BY 1)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
  ROUND((contrib - CASE WHEN is_night THEN (SELECT SUM(store_cost) FROM store_nights) ELSE 0 END) / n, 2) AS cm_per_order
FROM v ORDER BY 1 DESC;
-- Q7
WITH v AS (
  SELECT city, COUNT(*) AS n, SUM(net_revenue - rider_cost - packaging_cost) AS contrib
  FROM econ WHERE since_launch AND is_night GROUP BY 1),
s AS (SELECT city, SUM(store_cost) AS store_cost FROM store_nights GROUP BY 1)
SELECT city, ROUND((contrib - store_cost) / n, 2) AS night_cm_per_order
FROM v JOIN s USING (city) ORDER BY 2;
-- Q8
WITH c AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE since_launch AND is_night GROUP BY 1)
SELECT ROUND(100.0 * AVG((n >= 2)::INT), 2) AS night_repeat_pct, COUNT(*) AS night_customers FROM c;
-- Q9
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       ROUND(100.0 * SUM(refund_amt) / SUM(gmv), 3) AS refund_rate_pct
FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT COUNT(*) FROM normalised) - (SELECT COUNT(*) FROM deduped) AS duplicate_rows_removed;
-- Q11
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
-- Q12
WITH users AS (SELECT experiment_group AS grp, COUNT(*) AS assigned FROM assignment GROUP BY 1),
o AS (SELECT grp, COUNT(*) AS night_orders FROM orders WHERE since_launch AND is_night GROUP BY 1),
r AS (SELECT grp, night_orders, assigned, night_orders * 1.0 / assigned AS per_user FROM o JOIN users USING (grp))
SELECT grp, night_orders, assigned, ROUND(per_user, 4) AS night_orders_per_user,
  ROUND(100.0 * (per_user / MAX(per_user) FILTER (WHERE grp = 'control') OVER () - 1), 2) AS lift_vs_control_pct
FROM r ORDER BY grp;
