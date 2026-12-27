-- Load raw files (path {data} is substituted by run.py)
CREATE OR REPLACE TABLE raw_orders AS SELECT * FROM read_csv('{data}/orders.csv', all_varchar=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('{data}/customers.csv');
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('{data}/stores.csv');
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('{data}/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('{data}/cost_rider_by_hour.csv');

-- Fix 1 (timestamps): legacy_pos stamps are UTC (trailing Z); app stamps are IST. Store everything as IST.
-- Fix 2 (city): 13 spellings -> 4 cities.
-- Fix 3 (types)
CREATE OR REPLACE TABLE normalised AS
SELECT order_id, customer_id, store_id, rider_id,
  CASE lower(trim(city))
    WHEN 'mumbai' THEN 'Mumbai'       WHEN 'bombay' THEN 'Mumbai'
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'gurugram' THEN 'Gurugram'   WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
  END AS city,
  CASE WHEN source_system = 'legacy_pos'
       THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
       ELSE CAST(created_at AS TIMESTAMP) END AS ts_ist,
  status, CAST(gmv AS DOUBLE) AS gmv, CAST(discount AS DOUBLE) AS discount,
  CAST(delivery_fee AS DOUBLE) AS delivery_fee, promo_code,
  CAST(promised_minutes AS INT) AS promised_minutes,
  CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
  CAST(is_test AS BOOLEAN) AS is_test
FROM raw_orders;

-- Fix 4 (duplicates): after normalising, copies of an order are identical in every column.
CREATE OR REPLACE TABLE deduped AS SELECT DISTINCT * FROM normalised;

-- Fix 5 (test orders)
CREATE OR REPLACE TABLE no_test AS SELECT * FROM deduped WHERE NOT is_test;

-- Fix 6 (refunds): negative rows with id '<order_id>-R', stamped 6 hours AFTER the order.
-- Attach each to its order so it takes the ORDER's night/day, date and city.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id, '-R$', '') AS order_id, -SUM(gmv) AS refund_amt
FROM no_test WHERE status = 'REFUNDED' GROUP BY 1;

-- Fix 7: delivered orders only
CREATE OR REPLACE TABLE orders AS
SELECT o.*, COALESCE(r.refund_amt, 0) AS refund_amt,
  hour(o.ts_ist) AS hr,
  hour(o.ts_ist) < 4 AS is_night,
  o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  CAST(date_trunc('week', o.ts_ist) AS DATE) AS week,
  delivered_minutes <= promised_minutes AS on_time,
  a.experiment_group AS grp
FROM no_test o
LEFT JOIN refunds r USING (order_id)
LEFT JOIN assignment a USING (customer_id)
WHERE o.status = 'DELIVERED';

-- Night store cost: every night-enabled store, every night since launch, orders or not.
CREATE OR REPLACE TABLE nights AS
SELECT CAST(d AS DATE) AS night FROM generate_series(DATE '2026-09-28',
  (SELECT CAST(max(ts_ist) AS DATE) FROM orders), INTERVAL 1 DAY) t(d);
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, n.night, 2300.0 AS store_cost
FROM stores s CROSS JOIN nights n WHERE s.night_enabled;

-- Order-level economics
CREATE OR REPLACE TABLE econ AS
WITH per_store_night AS (
  SELECT store_id, CAST(ts_ist AS DATE) AS night, COUNT(*) AS n
  FROM orders WHERE is_night AND since_launch GROUP BY 1, 2)
SELECT o.*,
  0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
  r.rider_cost_per_order AS rider_cost,
  7.0 AS packaging_cost,
  CASE WHEN o.is_night AND o.since_launch THEN 2300.0 / p.n ELSE 0 END AS store_cost
FROM orders o
JOIN rider_cost r ON r.hour = o.hr
LEFT JOIN per_store_night p ON p.store_id = o.store_id AND p.night = CAST(o.ts_ist AS DATE);
