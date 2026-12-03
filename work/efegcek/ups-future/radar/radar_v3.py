"""Pieces-at-Risk Radar  (UPS Data & AI Summit)
One global LightGBM model over all customers predicts how far each customer's
pieces-per-day will drift from its own seasonal reference. Customer forecasts are
reconciled to a working-day-adjusted total, split by service level, priced, and
turned into a ranked at-risk / growth list with plain-language reasons (SHAP).

Usage:  python radar.py CUBE.csv CALENDAR.csv OUT_DIR
Writes: forecast.csv (month,customer,service_level,pieces,revenue to 2027-12)
        radar.csv    (ranked customers: pieces/day change next 3 months vs last year, band, reasons)
        switchers.csv(customers moving volume out of level 1, revenue effect / year)
        accuracy.csv (rolling backtest, per-customer and total WAPE vs naive baselines)
"""
import sys, os, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, lightgbm as lgb
cube_p, cal_p, out = sys.argv[1], sys.argv[2], sys.argv[3]; os.makedirs(out, exist_ok=True)
HORIZON_END = pd.Timestamp('2027-12-01'); ELAST = 0.78

cube = pd.read_csv(cube_p, parse_dates=['month']); cube = cube[cube.customer != 'OTHER']
cal = pd.read_csv(cal_p); D = pd.Series(cal.days_rule.values, index=pd.to_datetime(cal.month + '-01'))
cust = cube.groupby(['customer', 'month']).pieces.sum().unstack(fill_value=0)
M = list(cust.columns); X = cust.values.astype(float); C = cust.index.values
last = len(M) - 1
fut = list(pd.date_range(M[-1] + pd.offsets.MonthBegin(1), HORIZON_END, freq='MS'))
ALL = M + fut; d = D.reindex(ALL).values.astype(float); P = X / d[:len(M)]
def mat(df, col, agg='sum'):
    return df.groupby(['customer', 'month'])[col].agg(agg).unstack(fill_value=0).reindex(index=C, columns=M, fill_value=0).values
REV = mat(cube, 'revenue'); L1 = mat(cube[cube.service_level == 1], 'pieces')
NL = mat(cube[cube.pieces > 0], 'service_level', 'nunique'); NET = P.sum(0)

FEATS = ['h','mon','logsize','yoy3','yoy6','last_vs_r3','ly_vs_r3ly','cv','zeros','dratio',
         'flat_vs_ref','mom1','mom2','lysurge','r12',
         'rpp_yoy','rpp_lvl','l1sh','l1sh_chg','nlev','net_yoy3','net_ly_season','mom3','max6','min6']
NICE = {'yoy3':'trend last 3 months vs last year','yoy6':'trend last 6 months vs last year',
        'last_vs_r3':'latest month vs its 3-month average','ly_vs_r3ly':'seasonal pattern last year',
        'cv':'volatility','zeros':'months with no shipments','logsize':'customer size',
        'dratio':'working days','mon':'calendar month','h':'months ahead',
        'flat_vs_ref':'recent level vs seasonal expectation','mom1':'last month change',
        'mom2':'change the month before','lysurge':'last year\'s month-on-month jump','r12':'12-month average size',
        'rpp_yoy':'price per piece vs last year','rpp_lvl':'price per piece','l1sh':'share in service level 1',
        'l1sh_chg':'shift in service-level-1 share','nlev':'number of service levels used','net_yoy3':'network-wide trend',
        'net_ly_season':'network seasonal pattern last year','mom3':'change 3 months ago','max6':'recent peak vs average',
        'min6':'recent dip vs average'}
def feats(o, h):
    """Features known at origin o for target month o+h. Anchor = recent 3-month pieces/day."""
    t = o + h; ly = t - 12
    r3 = P[:, o-2:o+1].mean(1); r3ly = P[:, o-14:o-11].mean(1)
    r6 = P[:, o-5:o+1].mean(1); r6ly = P[:, max(0, o-17):o-11].mean(1)
    yoy3 = np.log((r3+1)/(r3ly+1)); yoy6 = np.log((r6+1)/(r6ly+1))
    lyp = P[:, ly]; ref = lyp*np.exp(np.clip(yoy3, -1.5, 1.5))
    F = pd.DataFrame(dict(h=h, mon=ALL[t].month, logsize=np.log1p(r6), yoy3=yoy3, yoy6=yoy6,
        last_vs_r3=np.log((P[:, o]+1)/(r3+1)), ly_vs_r3ly=np.log((lyp+1)/(r3ly+1)),
        cv=P[:, o-5:o+1].std(1)/(r6+1), zeros=(X[:, o-5:o+1] == 0).sum(1), dratio=d[t]/d[ly],
        flat_vs_ref=np.log((r3+1)/(ref+1)), mom1=np.log((P[:, o]+1)/(P[:, o-1]+1)),
        mom2=np.log((P[:, o-1]+1)/(P[:, o-2]+1)), lysurge=np.log((P[:, ly]+1)/(P[:, ly-1]+1)),
        r12=np.log1p(P[:, o-11:o+1].mean(1))))
    s, sl = slice(o-2, o+1), slice(o-14, o-11)
    rpp = REV[:, s].sum(1)/(X[:, s].sum(1)+1); rppl = REV[:, sl].sum(1)/(X[:, sl].sum(1)+1)
    F['rpp_yoy'] = np.log((rpp+0.1)/(rppl+0.1)); F['rpp_lvl'] = np.log1p(rpp)
    F['l1sh'] = L1[:, s].sum(1)/(X[:, s].sum(1)+1); F['l1sh_chg'] = F.l1sh - L1[:, sl].sum(1)/(X[:, sl].sum(1)+1)
    F['nlev'] = NL[:, o]; F['net_yoy3'] = np.log(NET[s].mean()/NET[sl].mean())
    F['net_ly_season'] = np.log(NET[ly]/NET[sl].mean()); F['mom3'] = np.log((P[:, o-2]+1)/(P[:, o-3]+1))
    F['max6'] = np.log((P[:, o-5:o+1].max(1)+1)/(r3+1)); F['min6'] = np.log((P[:, o-5:o+1].min(1)+1)/(r3+1))
    return F[FEATS], r3
KW = dict(n_estimators=800, learning_rate=0.02, num_leaves=31, min_child_samples=30,
          subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=8)
def train(o_last, H=3, obj='huber', alpha=None):
    """Global model: log(actual pieces/day / recent pieces/day), weighted by size (matches WAPE).
    Returns the model and its smearing factor (undoes the log-scale bias, from training data only)."""
    Fs, ys, ws = [], [], []
    for o in range(17, o_last):
        for h in range(1, H+1):
            t = o + h
            if t > o_last: continue
            F, a = feats(o, h); Fs.append(F); ys.append(np.log((P[:, t]+1)/(a+1))); ws.append(a+1)
    F, y, w = pd.concat(Fs), np.concatenate(ys), np.concatenate(ws)
    m = lgb.LGBMRegressor(objective=obj, **({'alpha': alpha} if alpha else {}), **KW).fit(F, y, sample_weight=w)
    smear = (np.exp(y)*w).sum()/(np.exp(m.predict(F))*w).sum() if obj == 'huber' else 1.0
    return m, smear
def predict(ms, o, h):
    m, smear = ms; F, a = feats(o, h); return ((np.exp(m.predict(F))*(a+1)-1)*smear).clip(0)  # pieces/day

# ---------- 1. rolling backtest (honest: trained only on data before each origin) ----------
acc = {}; tot_err = {}
for o in [last-12, last-9, last-6, last-3]:
    m = train(o)
    for h in (1, 2, 3):
        t = o + h; a = X[:, t]; ly = t - 12
        cands = [('naive_same_month_last_year', X[:, ly]), ('naive_days_adjusted', X[:, ly]*(d[t]/d[ly])**ELAST),
                 ('naive_recent_pieces_per_day', P[:, o-2:o+1].mean(1)*d[t]), ('radar_ml', predict(m, o, h)*d[t])]
        for k, f in cands:
            r = acc.setdefault(k, np.zeros(3)); r += [np.abs(f-a).sum(), a.sum(), f.sum()]
            e = tot_err.setdefault(k, np.zeros(2)); e += [abs(f.sum()-a.sum()), a.sum()]
accdf = pd.DataFrame([(k, v[0]/v[1]*100, tot_err[k][0]/tot_err[k][1]*100, (v[2]/v[1]-1)*100) for k, v in acc.items()],
                     columns=['model', 'per_customer_wape_pct', 'total_monthly_wape_pct', 'total_bias_pct']).round(1)
accdf.to_csv(f'{out}/accuracy.csv', index=False); print(accdf.to_string(index=False))

# ---------- 2. final model on all history ----------
m50 = train(last); m10 = train(last, obj='quantile', alpha=0.1); m90 = train(last, obj='quantile', alpha=0.9)
near = {h: predict(m50, last, h) for h in (1, 2, 3)}
lo = {h: predict(m10, last, h) for h in (1, 2, 3)}; hi = {h: predict(m90, last, h) for h in (1, 2, 3)}
scale = 1.0  # bias already removed by smearing inside the model
# beyond 3 months: hold each customer's predicted level and apply the network seasonal shape
# (pieces/day by calendar month, averaged over full history years; robust for small/new customers)
refly = np.mean([P[:, last+h-12] for h in (1, 2, 3)], 0)
net = pd.Series(P.sum(0), index=M); full_years = [y for y in sorted({m.year for m in M}) if sum(m.year == y for m in M) == 12]
S = net[[m.year in full_years for m in M]].groupby(lambda m: m.month).mean()
lvl_months = [ALL[last+h].month for h in (1, 2, 3)]
level = np.mean([near[h] for h in (1, 2, 3)], 0) / S[lvl_months].mean()
fppd = np.zeros((len(C), len(fut)))
for j, t in enumerate(range(last+1, len(ALL))):
    h = j + 1
    fppd[:, j] = near[h] if h <= 3 else level * S[ALL[t].month]
fppd *= scale; fpcs = fppd * d[last+1:]

# ---------- 3. split by service level and price ----------
recent = cube[cube.month > M[-1] - pd.DateOffset(months=6)]
mix = recent.groupby(['customer', 'service_level']).pieces.sum(); mix = (mix/mix.groupby(level=0).transform('sum')).rename('share')
rate = recent.groupby(['customer', 'service_level'])[['revenue', 'pieces']].sum()
lvl_rate = rate.groupby(level=1).revenue.sum()/rate.groupby(level=1).pieces.sum()
rate = (rate.revenue/rate.pieces.where(rate.pieces >= 50)).rename('rate')
fc = pd.DataFrame(fpcs, index=C, columns=fut).stack().rename('cust_pieces').reset_index().rename(columns={'level_0': 'customer', 'level_1': 'month'})
fc = fc.merge(mix.reset_index(), on='customer').merge(rate.reset_index(), on=['customer', 'service_level'], how='left')
fc['rate'] = fc.rate.fillna(fc.service_level.map(lvl_rate)); fc['pieces'] = fc.cust_pieces*fc.share; fc['revenue'] = fc.pieces*fc.rate
fc['month'] = fc.month.dt.strftime('%Y-%m-01')
fc[['month', 'customer', 'service_level', 'pieces', 'revenue']].round(1).to_csv(f'{out}/forecast.csv', index=False)

# ---------- 4. the radar: who moves, in pieces/day, and why ----------
import shap
ex = shap.TreeExplainer(m50[0]); F1, _ = feats(last, 1); sv = ex.shap_values(F1)
nxt = np.mean([near[h] for h in (1, 2, 3)], 0)*scale
lyv = refly; delta = nxt - lyv
band_lo = np.mean([lo[h] for h in (1, 2, 3)], 0)*scale - lyv; band_hi = np.mean([hi[h] for h in (1, 2, 3)], 0)*scale - lyv
def reason(i):
    top = np.argsort(-np.abs(sv[i]))[:2]
    yo = (np.exp(F1.yoy3.iloc[i])-1)*100
    lead = f"last 3 months {yo:+.0f}% vs last year; next months: "
    return lead + '; '.join(f"{NICE[FEATS[j]]} {'pushes up' if sv[i][j] > 0 else 'pushes down'}" for j in top)
rad = pd.DataFrame(dict(customer=C, ppd_last_year=lyv.round(0), ppd_next_3m=nxt.round(0), change_ppd=delta.round(0),
    change_pct=(delta/(lyv+1)*100).round(0), band_low=band_lo.round(0), band_high=band_hi.round(0)))
rad['confidence'] = np.where((band_hi < 0) | (band_lo > 0), 'high', 'watch')
rad['direction'] = np.where(delta < 0, 'decline', 'growth')
rad['reasons'] = [reason(i) for i in range(len(C))]
rad = rad.reindex(rad.change_ppd.abs().sort_values(ascending=False).index)
rad.to_csv(f'{out}/radar.csv', index=False)

# ---------- 5. service-level switchers (volume leaving level 1) ----------
cl = cube.pivot_table(index='customer', columns=['month', 'service_level'], values='pieces', aggfunc='sum', fill_value=0)
def share(months, lvl):
    sub = cube[cube.month.isin(months)]; g = sub.groupby(['customer', 'service_level']).pieces.sum().unstack(fill_value=0)
    return g.get(lvl, 0)/g.sum(1), g.sum(1)
s_now, v_now = share(M[-3:], 1); s_before, _ = share(M[-15:-3], 1)
sw = pd.DataFrame({'l1_share_before': s_before, 'l1_share_now': s_now, 'pieces_3m': v_now}).dropna()
r1 = rate.xs(1, level=1).reindex(sw.index).fillna(lvl_rate[1]); r3 = rate.xs(3, level=1).reindex(sw.index).fillna(lvl_rate[3])
sw['revenue_effect_per_year'] = ((sw.l1_share_now-sw.l1_share_before)*sw.pieces_3m*4*(r1-r3)).round(0)
sw = sw[(sw.l1_share_before-sw.l1_share_now) > 0.10].sort_values('revenue_effect_per_year')
sw.round(3).to_csv(f'{out}/switchers.csv')

print('\nsmearing factor =', round(m50[1], 3))
print('\nTop decliners (pieces/day, next 3 months vs same months last year):'); print(rad[rad.change_ppd < 0].head(8).to_string(index=False))
print('\nTop growers:'); print(rad[rad.change_ppd > 0].head(5).to_string(index=False))
print('\nLevel-1 switchers:', len(sw)); print(sw.head(5).to_string())
tot = fc.assign(y=fc.month.str[:4]).groupby('y')[['pieces', 'revenue']].sum()
hist = cube.assign(y=cube.month.dt.year.astype(str)).groupby('y')[['pieces', 'revenue']].sum()
print('\nKept customers, yearly:'); print(pd.concat([hist, tot]).groupby(level=0).sum().round(-3))
