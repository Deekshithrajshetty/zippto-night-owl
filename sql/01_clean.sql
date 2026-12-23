-- Cleaning. All timestamps end up in IST. legacy_pos is UTC ('...Z'), app is IST.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('data/orders.csv', header=true,
  types={'created_at':'VARCHAR','city':'VARCHAR'});
CREATE OR REPLACE TABLE typed AS
SELECT * EXCLUDE (city, created_at),
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  replace(replace(created_at,'T',' '),'Z','')::TIMESTAMP
    + CASE WHEN source_system='legacy_pos' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts_ist
FROM raw;
-- Duplicates: same order_id (copies differ only in city spelling / time zone format).
CREATE OR REPLACE TABLE dedup AS SELECT * FROM typed
  QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system)=1;
CREATE OR REPLACE TABLE no_test AS SELECT * FROM dedup WHERE NOT is_test;
CREATE OR REPLACE TABLE refunds AS
  SELECT replace(order_id,'-R','') AS order_id, -sum(gmv) AS refund FROM no_test WHERE status='REFUNDED' GROUP BY 1;
-- One row per delivered order. Refund takes the ORIGINAL order's time (refund rows are stamped +6h).
CREATE OR REPLACE TABLE orders AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ts_ist, o.gmv, o.discount, o.delivery_fee,
  o.promised_minutes, o.delivered_minutes, coalesce(r.refund,0) AS refund,
  hour(o.ts_ist) AS hr, hour(o.ts_ist)<4 AS is_night, o.ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
  date_trunc('week',o.ts_ist)::DATE AS week,
  coalesce(e.experiment_group,'unassigned') AS experiment_group, h.rider_cost_per_order AS rider_cost
FROM no_test o
LEFT JOIN refunds r USING(order_id)
LEFT JOIN read_csv('data/experiment_assignment.csv') e USING(customer_id)
LEFT JOIN read_csv('data/cost_rider_by_hour.csv') h ON h.hour=hour(o.ts_ist)
WHERE o.status='DELIVERED';
-- Night store cost: every night-enabled store x every night since launch, idle nights included.
CREATE OR REPLACE TABLE night_cost AS
SELECT city, date_trunc('week',d)::DATE AS week, count(*)*2300.0 AS cost
FROM read_csv('data/stores.csv') s,
 (SELECT unnest(generate_series(TIMESTAMP '2026-09-28', (SELECT max(ts_ist)::DATE::TIMESTAMP FROM orders), INTERVAL 1 DAY)) d)
WHERE s.night_enabled GROUP BY 1,2;
-- Spread each city-week's store cost over its delivered night orders, so any slice adds up.
CREATE OR REPLACE TABLE fact AS
SELECT o.*, CASE WHEN is_night AND since_launch THEN n.cost/count(*) OVER (PARTITION BY o.city,o.week,is_night) ELSE 0 END AS store_cost
FROM orders o LEFT JOIN night_cost n USING(city,week);
ALTER TABLE fact ADD COLUMN net_revenue DOUBLE;
UPDATE fact SET net_revenue = 0.22*(gmv-discount)+delivery_fee;
ALTER TABLE fact ADD COLUMN cm DOUBLE;
UPDATE fact SET cm = net_revenue - rider_cost - 7.0 - store_cost;
