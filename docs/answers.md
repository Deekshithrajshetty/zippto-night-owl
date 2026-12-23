# Answer table

## Q1 Delivered orders after cleaning

|   delivered_orders |
|-------------------:|
|             316981 |

```sql
SELECT count(*) AS delivered_orders FROM fact;
```

## Q2 Net GMV by city since launch

| city      |     net_gmv |
|:----------|------------:|
| Bengaluru | 3.21238e+07 |
| Mumbai    | 2.9164e+07  |
| Gurugram  | 1.70174e+07 |
| Hyderabad | 1.68159e+07 |

```sql
SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM fact WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
```

## Q3 Night share of orders since launch

|   night_share_pct |
|------------------:|
|             16.89 |

```sql
SELECT round(100*avg(is_night::INT),2) AS night_share_pct FROM fact WHERE since_launch;
```

## Q4 AOV night vs day

| is_night   |    aov |
|:-----------|-------:|
| False      | 575.3  |
| True       | 475.08 |

```sql
SELECT is_night, round(avg(gmv),2) AS aov FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
```

## Q5 On-time % night vs day

| is_night   |   on_time_pct |
|:-----------|--------------:|
| False      |         66.58 |
| True       |         80.31 |

```sql
SELECT is_night, round(100*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
```

## Q6 Contribution margin per order night vs day (idle store-nights included)

| is_night   |   cm_per_order |
|:-----------|---------------:|
| False      |          97.17 |
| True       |         -21.52 |

```sql
SELECT is_night, round((sum(net_revenue-rider_cost-7)
  - CASE WHEN is_night THEN (SELECT sum(cost) FROM night_cost) ELSE 0 END)/count(*),2) AS cm_per_order
FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
```

## Q7 City with most negative night CM per order

| city      |   night_cm_per_order |
|:----------|---------------------:|
| Hyderabad |               -52.14 |
| Gurugram  |               -50.65 |
| Mumbai    |                -9.41 |
| Bengaluru |                -1.77 |

```sql
SELECT city, round(avg(cm),2) AS night_cm_per_order FROM fact WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
```

## Q8 Night repeat rate

|   night_customers |   repeat_pct |
|------------------:|-------------:|
|              8968 |        85.72 |

```sql
SELECT count(*) AS night_customers, round(100*avg((n>=2)::INT),2) AS repeat_pct FROM
 (SELECT customer_id, count(*) n FROM fact WHERE since_launch AND is_night GROUP BY 1);
```

## Q9 Refund rate night vs day

| is_night   |   refund_rate_pct |
|:-----------|------------------:|
| False      |             1.81  |
| True       |             2.719 |

```sql
SELECT is_night, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM fact WHERE since_launch GROUP BY 1 ORDER BY 1;
```

## Q10 Duplicate rows removed

|   duplicate_rows |
|-----------------:|
|             3702 |

```sql
SELECT (SELECT count(*) FROM typed)-(SELECT count(*) FROM dedup) AS duplicate_rows;
```

## Q11 Raw rows stamped in UTC

|   utc_rows |
|-----------:|
|     102224 |

```sql
SELECT count(*) AS utc_rows FROM raw WHERE source_system='legacy_pos';
```

## Q12 Night orders per assigned user

| g             |   users |     n |   per_user |   lift_pct |
|:--------------|--------:|------:|-----------:|-----------:|
| control       |   20902 | 13589 |   0.650129 |       0    |
| free_delivery |   21098 | 15754 |   0.746706 |      14.85 |

```sql
WITH a AS (SELECT experiment_group g, count(*) users FROM read_csv('data/experiment_assignment.csv') GROUP BY 1),
o AS (SELECT experiment_group g, count(*) n FROM fact WHERE since_launch AND is_night GROUP BY 1),
x AS (SELECT g, users, n, n*1.0/users AS per_user FROM a JOIN o USING(g))
SELECT *, round(100*(per_user/(SELECT per_user FROM x WHERE g='control')-1),2) AS lift_pct FROM x ORDER BY g;
```
