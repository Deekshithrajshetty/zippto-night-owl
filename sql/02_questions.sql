-- Q1 Delivered orders after cleaning
SELECT count(*) AS delivered_orders FROM fact;
-- Q2 Net GMV by city since launch
SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM fact WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
-- Q3 Night share of orders since launch
SELECT round(100*avg(is_night::INT),2) AS night_share_pct FROM fact WHERE since_launch;
-- Q4 AOV night vs day
SELECT is_night, round(avg(gmv),2) AS aov FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q5 On-time % night vs day
SELECT is_night, round(100*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q6 Contribution margin per order night vs day (idle store-nights included)
SELECT is_night, round((sum(net_revenue-rider_cost-7)
  - CASE WHEN is_night THEN (SELECT sum(cost) FROM night_cost) ELSE 0 END)/count(*),2) AS cm_per_order
FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q7 City with most negative night CM per order
SELECT city, round(avg(cm),2) AS night_cm_per_order FROM fact WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- Q8 Night repeat rate
SELECT count(*) AS night_customers, round(100*avg((n>=2)::INT),2) AS repeat_pct FROM
 (SELECT customer_id, count(*) n FROM fact WHERE since_launch AND is_night GROUP BY 1);
-- Q9 Refund rate night vs day
SELECT is_night, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q10 Duplicate rows removed
SELECT (SELECT count(*) FROM typed)-(SELECT count(*) FROM dedup) AS duplicate_rows;
-- Q11 Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw WHERE source_system='legacy_pos';
-- Q12 Night orders per assigned user
WITH a AS (SELECT experiment_group g, count(*) users FROM read_csv('data/experiment_assignment.csv') GROUP BY 1),
o AS (SELECT experiment_group g, count(*) n FROM fact WHERE since_launch AND is_night GROUP BY 1),
x AS (SELECT g, users, n, n*1.0/users AS per_user FROM a JOIN o USING(g))
SELECT *, round(100*(per_user/(SELECT per_user FROM x WHERE g='control')-1),2) AS lift_pct FROM x ORDER BY g;
