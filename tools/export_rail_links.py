"""Writes ../anthracite-collieries/data/rail-links.json: for each colliery, the lines on this map that served it,
so the collieries site can link to them. Lines list their collieries in `collieries`; colliery spurs are named
after theirs. Only lines and points that are on the map are written.

    python -I tools/export_rail_links.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), 'anthracite-collieries', 'data', 'rail-links.json')
SITE = 'https://anthracite-history.github.io/anthracite-railroads/'

by = {}
for name in ('lines.geojson', 'points.geojson'):
    for f in json.load(open(os.path.join(ROOT, 'data', name), encoding='utf8'))['features']:
        p = f['properties']
        for c in p.get('collieries') or []:
            by.setdefault(c, []).append({'id': p['id'], 'name': p['name']})
for c in by:
    by[c].sort(key=lambda l: l['name'])

json.dump({'about': 'Written by tools/export_rail_links.py in the anthracite-railroads repository. Do not edit by hand.',
           'site': SITE, 'collieries': dict(sorted(by.items()))},
          open(OUT, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(by), 'collieries linked,', sum(len(v) for v in by.values()), 'links ->', OUT)
