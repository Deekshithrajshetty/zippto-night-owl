"""Experiment readout, decision scenarios and bonus analyses. Run after run.py."""
import duckdb, numpy as np, pandas as pd, json
from scipy import stats
q = duckdb.connect().sql
f = q("SELECT * FROM 'data/fact.parquet'").df()
a = pd.read_csv('data/experiment_assignment.csv').merge(pd.read_csv('data/customers.csv', parse_dates=['signup_date']))
U = a.set_index('customer_id'); T = U.experiment_group.eq('free_delivery')
f['var_cm'] = f.net_revenue - f.rider_cost - 7
pre, post = f[~f.since_launch], f[f.since_launch]; night, day = post[post.is_night], post[~post.is_night]
def per_user(d, col=None):
    g = d.groupby('customer_id'); s = g.size() if col is None else g[col].sum()
    return s.reindex(U.index, fill_value=0).astype(float)

def compare(name, y):
    t, c = y[T].dropna(), y[~T].dropna(); d = t.mean()-c.mean()
    vt, vc = t.var()/len(t), c.var()/len(c); se = np.sqrt(vt+vc)
    lift = t.mean()/c.mean()-1; sel = np.sqrt(vt/c.mean()**2 + vc*t.mean()**2/c.mean()**4)
    return dict(metric=name, control=c.mean(), free=t.mean(), diff=d, ci_low=d-1.96*se, ci_high=d+1.96*se,
                lift_pct=100*lift, lift_low=100*(lift-1.96*sel), lift_high=100*(lift+1.96*sel), p=2*stats.norm.sf(abs(d/se)))

def aov():  # per-order mean with user-clustered SE (delta method)
    n, s = per_user(night), per_user(night,'gmv'); out = {}
    for k, m in (('t',T),('c',~T)):
        r = s[m].sum()/n[m].sum(); out[k] = (r, (s[m]-r*n[m]).var()/(m.sum()*n[m].mean()**2))
    d = out['t'][0]-out['c'][0]; se = np.sqrt(out['t'][1]+out['c'][1])
    return dict(metric='Night AOV (INR)', control=out['c'][0], free=out['t'][0], diff=d, ci_low=d-1.96*se,
                ci_high=d+1.96*se, lift_pct=100*d/out['c'][0], p=2*stats.norm.sf(abs(d/se)))

balance = [compare(n, y) for n, y in [
    ('Pre-launch orders per user', per_user(pre)), ('Pre-launch GMV per user', per_user(pre,'gmv')),
    ('Pre-launch ordered at all', per_user(pre).gt(0).astype(float)),
    ('Days since signup', (pd.Timestamp('2026-09-28')-U.signup_date).dt.days.astype(float))]]
srm_p = stats.chisquare(T.value_counts()).pvalue
city_p = stats.chi2_contingency(pd.crosstab(U.city, T)).pvalue
effects = [compare('Night conversion (share of users)', per_user(night).gt(0).astype(float)),
    compare('Night orders per user', per_user(night)), aov(),
    compare('Night variable margin per user (INR, excl. store)', per_user(night,'var_cm')),
    compare('Night margin per user after refunds (INR)', per_user(night,'var_cm')-per_user(night,'refund')),
    compare('Day orders per user', per_user(day)),
    compare('All-hours variable margin per user (INR)', per_user(post,'var_cm'))]

night = night.assign(wk=((night.week-night.week.min()).dt.days//7+1))
weekly = pd.DataFrame([{**compare(f'week {w}', per_user(night[night.wk==w])), 'week':w} for w in range(1,9)])
change = per_user(night[night.wk>4]) - per_user(night[night.wk<=4])
novelty = compare('Change in night orders, weeks 5-8 minus 1-4', change)

# Scenarios, 8 weeks. "Fee for all" = control-group behaviour scaled to all users.
stores = pd.read_csv('data/stores.csv'); ncost = stores[stores.night_enabled].groupby('city').size()*56*2300
def pnl(d, scale=1): return (d.groupby('city').var_cm.sum()*scale - ncost).round()
fee_all = pnl(night[night.experiment_group=='control'], len(U)/(~T).sum())
free_all = pnl(night[night.experiment_group=='free_delivery'], len(U)/T.sum())
city = pd.DataFrame({'as_run':pnl(night), 'fee_for_all':fee_all, 'free_for_all':free_all,
    'orders_per_store_night': night.groupby('city').size()/(ncost/2300),
    'breakeven_orders_fee': 2300/night[night.experiment_group=='control'].groupby('city').var_cm.mean()})

# Bonus 1: day habit. Difference-in-differences, night adopters vs the rest (self-selected, not causal).
adopt = per_user(night).gt(0)
delta = per_user(post[~post.is_night])/8 - per_user(pre[~pre.is_night])/8
did = dict(adopters=delta[adopt].mean(), others=delta[~adopt].mean())
did['did'] = did['adopters']-did['others']
did['se'] = float(np.sqrt(delta[adopt].var()/adopt.sum()+delta[~adopt].var()/(~adopt).sum()))

# Bonus 2: 4-week night demand forecast (log trend + weekday), backtested on the last 14 days.
daily = night.groupby(night.ts_ist.dt.normalize()).size()
def weekday_mean(train, idx):  # same-weekday average of the last 28 days
    m = train[-28:].groupby(train[-28:].index.dayofweek).mean()
    return pd.Series(m.loc[idx.dayofweek].values, idx)
def trend(train, idx):  # rejected alternative: log trend + weekday dummies
    X = lambda i: np.column_stack([(i-daily.index[0]).days, pd.get_dummies(pd.Categorical(i.dayofweek, range(7))).values]).astype(float)
    return pd.Series(np.exp(X(idx) @ np.linalg.lstsq(X(train.index), np.log(train.values), rcond=None)[0]), idx)
test = daily[-14:]
mape = lambda f: float(np.mean(np.abs(f(daily[:-14], test.index)-test)/test)*100)
idx = pd.date_range(daily.index[-1]+pd.Timedelta(days=1), periods=28)
future = weekday_mean(daily, idx)
err = np.std([v/weekday_mean(daily[:i], daily.index[i:i+1]).iloc[0]-1 for i,v in enumerate(daily) if i>=28])
fc = pd.DataFrame({'date':idx, 'forecast':future.round().values, 'low':(future*(1-1.96*err)).round().values,
                   'high':(future*(1+1.96*err)).round().values})
# Robustness: regression-adjust the frequency effect for the pre-period imbalance.
X = np.column_stack([np.ones(len(U)), T, per_user(pre), per_user(pre).gt(0), (pd.Timestamp('2026-09-28')-U.signup_date).dt.days]).astype(float)
adj = np.linalg.lstsq(X, per_user(night).values, rcond=None)[0][1]
adj_lift = float(100*adj/per_user(night)[~T].mean())
print('adjusted', adj, adj_lift)
fc.to_csv('data/forecast.csv', index=False); weekly.to_csv('data/experiment_weekly.csv', index=False)
pd.DataFrame(effects).to_csv('data/experiment_effects.csv', index=False)

for n, t in [('balance',pd.DataFrame(balance)),('effects',pd.DataFrame(effects)),('weekly',weekly),('novelty',pd.DataFrame([novelty])),('city',city.reset_index())]:
    print(f'\n== {n}\n', t.round(4).to_string(index=False))
print('srm_p', srm_p, 'city_p', city_p, '\ndid', did, '\nmape', mape(weekday_mean), 'trend', mape(trend))
print(fc.groupby(fc.index//7)[['forecast']].sum(), daily.resample('W-SUN').sum())
json.dump(dict(balance=balance, effects=effects, novelty=novelty, srm_p=srm_p, city_p=city_p, did=did,
    mape=mape(weekday_mean), mape_trend=mape(trend), adj_diff=adj, adj_lift=adj_lift, weekly=weekly.to_dict('records'), city=city.reset_index().to_dict('records'),
    fc_weeks=fc.groupby(fc.index//7).forecast.sum().tolist()), open('data/results.json','w'), default=float)
