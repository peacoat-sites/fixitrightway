"""Building material price tracker from BLS Producer Price Indexes. Writes data/material_prices.json.
Usage: python pipeline/data_material_prices.py"""
import json, urllib.request
from datetime import date
from pathlib import Path

H = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36', 'Accept': 'application/json', 'Content-Type': 'application/json'}
ITEMS = [('WPU081', 'Lumber'), ('WPU0811', 'Softwood lumber'), ('WPU083', 'Plywood'), ('WPU137', 'Gypsum products (drywall)'), ('WPU1333', 'Ready-mix concrete'),
         ('WPU1321', 'Sand, gravel and crushed stone'), ('WPU1026', 'Nonferrous wire and cable'), ('WPU1017', 'Steel mill products'), ('WPU0621', 'Prepared paint'),
         ('WPUIP2311001', 'All inputs to home building (goods)')]
MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
y = date.today().year
body = json.dumps({'seriesid': [s for s, _ in ITEMS], 'startyear': str(y - 7), 'endyear': str(y)}).encode()
res = json.loads(urllib.request.urlopen(urllib.request.Request('https://api.bls.gov/publicAPI/v1/timeseries/data/', data=body, headers=H), timeout=120).read())
assert res['status'] == 'REQUEST_SUCCEEDED', res.get('message')
series = {s['seriesID']: {(int(p['year']), int(p['period'][1:])): float(p['value']) for p in s['data'] if p['period'].startswith('M') and p['period'] != 'M13' and p['value'] not in ('-', '')}
          for s in res['Results']['series']}
latest = min(max(v) for v in series.values() if v)
ly, lm = latest
ago, three, base = (ly - 1, lm), ((ly, lm - 3) if lm > 3 else (ly - 1, lm + 9)), (2020, 1)
chg = lambda a, b: (a / b - 1) if a and b else None
pc = lambda x: f'{x * 100:+.1f}%' if x is not None else 'n/a'
rows = []
for sid, label in ITEMS:
    v = series.get(sid, {})
    if latest not in v:
        continue
    rows.append(dict(item=label, y=chg(v[latest], v.get(ago)), q=chg(v[latest], v.get(three)), b=chg(v[latest], v.get(base))))
mname = f'{MON[lm - 1]} {ly}'
mat = [r for r in rows if not r['item'].startswith('All inputs')]
allr = next((r for r in rows if r['item'].startswith('All inputs')), None)
up = sorted([r for r in mat if r['y'] is not None], key=lambda r: -r['y'])
since = sorted([r for r in mat if r['b'] is not None], key=lambda r: -r['b'])
lst = lambda rs, k: ', '.join(r['item'].split(' (')[0].lower() + ' (' + pc(r[k]) + ')' for r in rs)
findings = [
    (f"Prices for the goods that go into building and repairing homes are {pc(allr['y'])} over the past year and {pc(allr['b'])} since January 2020 ({mname} producer prices)." if allr else ''),
    f"Biggest 12-month increases: {lst(up[:3], 'y')}.",
    (f"Falling: {lst([r for r in up if r['y'] < 0][::-1], 'y')}." if up[-1]['y'] < 0 else f"Smallest 12-month increases: {lst(up[-2:][::-1], 'y')}."),
    f"Largest increases since January 2020: {lst(since[:3], 'b')}.",
    'These are wholesale producer prices, so store prices usually follow them with a lag of weeks to months.',
]
out = {
    'title': f'Building Material Price Tracker, {mname}',
    'as_of': f'BLS Producer Price Index data for {mname}, retrieved {date.today().isoformat()}',
    'source': 'U.S. Bureau of Labor Statistics, Producer Price Index by commodity',
    'source_url': 'https://www.bls.gov/ppi/',
    'findings': [f for f in findings if f],
    'bars': {'title': 'Price change since January 2020', 'items': [{'label': r['item'].split(' (')[0], 'value': round(r['b'] * 100, 1), 'display': pc(r['b'])} for r in since]},
    'note': ('Producer Price Indexes measure prices manufacturers and wholesalers receive, not shelf prices, and are not seasonally adjusted. '
             '"All inputs to home building" is the BLS index for goods used in residential construction. Recent months can be revised by BLS.'),
    'search': False,
    'columns': [{'key': 'item', 'label': 'Material', 'primary': True}, {'key': 'y', 'label': '12-month change'}, {'key': 'q', 'label': '3-month change'},
                {'key': 'b', 'label': 'Since Jan 2020'}],
    'rows': [{'item': r['item'], 'y': pc(r['y']), 'q': pc(r['q']), 'b': pc(r['b'])} for r in rows],
}
Path('data/material_prices.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
print('\n'.join(out['findings']))
