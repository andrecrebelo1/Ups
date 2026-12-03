"""RPP (revenue per piece) by service level (SL code) from data/raw.xlsx.
Usage: python rpp_by_service_level.py data/raw.xlsx outputs/
Writes rpp_by_service_level.csv (Jan-Sep like-for-like per year) and rpp_monthly_by_sl.csv,
and prints the rate-vs-mix decomposition of the total RPP change 2025 -> 2026."""
import sys, os, openpyxl, pandas as pd
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
wb = openpyxl.load_workbook(src, read_only=True); rows = []
for name in ['2024', '2025', '2026']:
    for i, r in enumerate(wb[name].iter_rows(values_only=True)):
        if i: rows.append((int(r[0]), int(r[1]), r[2], r[4], r[10], r[11]))
df = pd.DataFrame(rows, columns=['y', 'm', 'acct', 'pieces', 'rpp', 'sl'])
df = df[~((df.y == 2026) & (df.m == 10))]          # Oct 2026 is a partial month
df['rev'] = df.rpp * df.pieces
js = df[df.m <= 9]                                   # like-for-like Jan-Sep
g = js.groupby(['sl', 'y']).agg(pieces=('pieces', 'sum'), rev=('rev', 'sum'), cust=('acct', 'nunique')).reset_index()
g['rpp'] = g.rev / g.pieces; g['share'] = g.pieces / g.y.map(g.groupby('y').pieces.sum()) * 100
p = g.pivot(index='sl', columns='y')
t = pd.DataFrame({'pieces_2026_janSep': p.pieces[2026], 'share_2025': p.share[2025], 'share_2026': p.share[2026],
    'rpp_2024': p.rpp[2024], 'rpp_2025': p.rpp[2025], 'rpp_2026': p.rpp[2026],
    'rpp_chg_26v25_pct': (p.rpp[2026]/p.rpp[2025]-1)*100, 'pieces_chg_26v25_pct': (p.pieces[2026]/p.pieces[2025]-1)*100,
    'rev_2026': p.rev[2026], 'customers_2026': p.cust[2026]}).sort_values('pieces_2026_janSep', ascending=False).round(2)
t.to_csv(f'{out}/rpp_by_service_level.csv'); print(t.head(10).to_string())
a, r = p.pieces.fillna(0), p.rpp.fillna(0); s25, s26 = a[2025]/a[2025].sum(), a[2026]/a[2026].sum()
print(f"total RPP {(s25*r[2025]).sum():.2f} -> {(s26*r[2026]).sum():.2f} | rate effect {(s25*(r[2026]-r[2025])).sum():+.2f} | mix effect {((s26-s25)*r[2026]).sum():+.2f}")
mm = df.groupby(['sl', 'y', 'm']).agg(p=('pieces', 'sum'), r=('rev', 'sum')).reset_index(); mm['rpp'] = mm.r/mm.p
mm['ym'] = mm.y.astype(str) + '-' + mm.m.astype(str).str.zfill(2)
mm[mm.sl.isin(t.index[:8])].pivot(index='ym', columns='sl', values='rpp').round(2).to_csv(f'{out}/rpp_monthly_by_sl.csv')
