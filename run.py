"""Build the cleaned tables, answer the 12 questions, export data for the dashboard."""
import duckdb, re, pathlib
con = duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
out = ['# Answer table\n']
for block in re.split(r'(?m)^(?=-- Q\d)', open('sql/02_questions.sql').read()):
    if not block.strip(): continue
    title, query = block.split('\n', 1)
    df = con.execute(query).df()
    print(title); print(df.to_string(index=False))
    out.append(f"## {title[3:]}\n\n{df.to_markdown(index=False, floatfmt='.6g') if len(df) else ''}\n\n```sql\n{query.strip()}\n```\n")
pathlib.Path('docs/answers.md').write_text('\n'.join(out))
con.execute("COPY (SELECT order_id,customer_id,store_id,city,ts_ist,week,hr,is_night,since_launch,experiment_group,gmv,discount,refund,delivery_fee,net_revenue,rider_cost,store_cost,cm,(delivered_minutes<=promised_minutes) AS on_time FROM fact ORDER BY ts_ist) TO 'data/fact.parquet' (FORMAT parquet, COMPRESSION zstd)")
