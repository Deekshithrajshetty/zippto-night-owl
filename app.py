import json, pandas as pd, plotly.express as px, streamlit as st
st.set_page_config(page_title='Zippto Night Owl', layout='wide')

@st.cache_data
def load():
    d = pd.read_parquet('data/fact.parquet')
    d['hour_band'] = pd.cut(d.hr, [-1,3,7,11,15,19,23], labels=['00-04 night','04-08','08-12','12-16','16-20','20-24']).astype(str)
    d['week'] = pd.to_datetime(d.week).dt.strftime('%Y-%m-%d'); d['hour'] = d.hr
    return d
d = load()
st.title('Zippto Night Owl: do late-night orders pay?')
s = st.sidebar
def pick(label, col):
    v = s.multiselect(label, sorted(d[col].unique()), placeholder='All')
    return d[col].isin(v) if v else True
since = s.toggle('Since night launch only (28 Sep)', True)
mask = d.since_launch if since else pd.Series(True, index=d.index)
for label, col in [('City','city'),('Hour band','hour_band'),('Week starting','week'),('Experiment group','experiment_group')]:
    mask &= pick(label, col)
x = d[mask]
if x.empty: st.warning('No orders match these filters.'); st.stop()

def metrics(g):
    r = dict(orders=len(g), gmv=g.gmv.sum(), aov=g.gmv.mean(), cm_per_order=g.cm.mean(),
             repeat_pct=100*g.customer_id.value_counts().ge(2).mean(), on_time_pct=100*g.on_time.mean())
    return pd.Series(r)
m = metrics(x)
for c, (label, val) in zip(st.columns(6), [('Delivered orders', f'{m.orders:,.0f}'), ('GMV', f'₹{m.gmv/1e7:,.2f} Cr'),
    ('AOV', f'₹{m.aov:,.0f}'), ('Margin per order', f'₹{m.cm_per_order:,.2f}'), ('Repeat rate', f'{m.repeat_pct:.1f}%'),
    ('On-time', f'{m.on_time_pct:.1f}%')]): c.metric(label, val)
st.caption('Margin = 22% × (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost (idle store-nights included, '
           'spread across each city-week’s night orders). Repeat rate = customers with 2+ orders within the current selection.')

t1, t2, t3 = st.tabs(['Trend', 'Drill down', 'Experiment and forecast'])
with t1:
    w = x.assign(period=x.is_night.map({True:'night',False:'day'})).groupby(['week','period']).agg(
        orders=('gmv','size'), gmv=('gmv','sum'), aov=('gmv','mean'), margin_per_order=('cm','mean'), on_time=('on_time','mean')).reset_index()
    k = st.selectbox('Measure', ['margin_per_order','orders','gmv','aov','on_time'])
    st.plotly_chart(px.line(w, x='week', y=k, color='period', markers=True))
with t2:
    st.write('Pick a city, then a store, to go down to hour of day.')
    city = st.selectbox('City', ['All cities'] + sorted(x.city.unique()))
    y, level = x, 'city'
    if city != 'All cities':
        y, level = x[x.city == city], 'store_id'
        store = st.selectbox('Store', ['All stores'] + sorted(y.store_id.unique()))
        if store != 'All stores': y, level = y[y.store_id == store], 'hour'
    table = pd.DataFrame({k: metrics(g) for k, g in y.groupby(level)}).T.rename_axis(level).reset_index()
    st.plotly_chart(px.bar(table, x=level, y='cm_per_order', title='Margin per order (₹)'))
    st.dataframe(table.round(2), hide_index=True)
    if level != 'city': st.caption('Night store cost is allocated at city-week level, so store margins are approximate.')
with t3:
    st.caption('These two charts use the full experiment and ignore the sidebar filters.')
    w = pd.read_csv('data/experiment_weekly.csv')
    st.plotly_chart(px.line(w, x='week', y='lift_pct', error_y=w.lift_high-w.lift_pct, error_y_minus=w.lift_pct-w.lift_low,
        markers=True, title='Free delivery: lift in night orders per user by week since launch (%, 95% CI)'))
    st.dataframe(pd.read_csv('data/experiment_effects.csv').round(4), hide_index=True)
    f = pd.read_csv('data/forecast.csv')
    st.plotly_chart(px.line(f, x='date', y=['forecast','low','high'], title='Night orders per day: 4-week forecast'))
