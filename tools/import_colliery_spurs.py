"""Imports the colliery spurs from the anthracite-collieries site (../anthracite-collieries/data/railroads.geojson).

Those spurs were hand-traced for the collieries site from USGS topographic maps and the PA Mine Map Atlas.
Each one was drawn back over its sheet for this map (see the stage 3 notes in the commit) before import.
The railroad that owned each spur is not recorded, so it is left as 'unknown'; the line it joins today's map at
is worked out from the geometry and only mentioned in the history.

    python -I tools/import_colliery_spurs.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import dist  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(os.path.dirname(ROOT), 'anthracite-collieries', 'data')
spurs = [f for f in json.load(open(os.path.join(SRC, 'railroads.geojson'), encoding='utf8'))['features']
         if f['properties'].get('status') == 'spur']
COLL = {f['properties']['id']: f['properties'] for f in json.load(open(os.path.join(SRC, 'collieries.geojson'), encoding='utf8'))['features']}

SHEETS_PATH = os.path.join(ROOT, 'data', 'sheets.json')
SHEETS_FILE = json.load(open(SHEETS_PATH, encoding='utf8'))
SHEETS = SHEETS_FILE['sheets']
TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
SHEETS['usgs-shamokin-1943-62k'] = {
    'title': 'USGS Shamokin, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1943, 'scale': 62500,
    'url': TNM + 'PA_Shamokin_221806_1943_62500_geo.tif',
    'georef': 'USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand.',
    'rms_m': None}
SHEETS['pamma-bmsa-4614-001']['georef'] = ('Traced for the collieries site; how the scan was lined up was not recorded. '
                                           'The traces could only partly be compared with the 1940s USGS sheets, because several of these collieries were gone by then.')

# sheet named in the collieries site's note -> (sheet id, method, accuracy in m)
BY_NOTE = {
    'USGS Shenandoah 1:24,000': ('usgs-shenandoah-1950-24k', 'traced-topo', 50),
    'USGS Mount Carmel 1:24,000': ('usgs-mount-carmel-1947-24k', 'traced-topo', 50),
    'USGS Ashland 1:24,000': ('usgs-ashland-1947-24k', 'traced-topo', 50),
    'USGS Shamokin 1:62,500': ('usgs-shamokin-1943-62k', 'traced-topo', 100),
    'USGS Mahanoy 1:62,500': ('usgs-mahanoy-1893-62k', 'traced-topo', 100),
    'BMSA_4614-001': ('pamma-bmsa-4614-001', 'traced-mine-map', 100),
}
TITLE = {
    'usgs-shenandoah-1950-24k': 'USGS Shenandoah, PA 1:24,000 quadrangle, 1950',
    'usgs-mount-carmel-1947-24k': 'USGS Mount Carmel, PA 1:24,000 quadrangle, 1947',
    'usgs-ashland-1947-24k': 'USGS Ashland, PA 1:24,000 quadrangle, 1947',
    'usgs-shamokin-1943-62k': 'USGS Shamokin, PA 1:62,500 quadrangle, 1943',
    'usgs-mahanoy-1893-62k': 'USGS Mahanoy, PA 1:62,500 quadrangle, 1893',
    'pamma-bmsa-4614-001': 'PA Mine Map Atlas, geologic map BMSA_4614-001, about 1890',
}
# What the check against the sheets found, per colliery (see the stage 3 commit).
CHECK = {
    'mahanoy-city-colliery': 'Drawn back over the 1950 sheet it runs about 50 m north of the track shown there.',
    'locust-spring-colliery': ('The collieries site names the Ashland sheet, but this spot is on the 1947 Mount Carmel sheet, '
                               'where the line follows the track drawn beside Locust Gap; that sheet is recorded here instead.'),
    'colorado-colliery': 'The colliery closed in 1892 and the 1947 Ashland sheet shows no track here, so the trace could not be compared.',
}
FIX_SHEET = {'locust-spring-colliery': 'usgs-mount-carmel-1947-24k'}
MINE_NOTE = ('Traced for the collieries site from the 1890 mine map. Drawn over the 1940s USGS sheets, some of the short pieces '
             'fall on drawn track and some do not; the mine map has not been georeferenced again, so the position is uncertain.')
TOPO_NOTE = 'Hand-traced for the collieries site and drawn back over the sheet for this map, where it follows the track shown.'

COLLIERIES_SITE = {'title': 'Anthracite Collieries of Pennsylvania (spur traces in data/railroads.geojson)',
                   'url': 'https://anthracite-history.github.io/anthracite-collieries/'}

# Nearby mapped lines, to say in the history which line each spur joins.
lines = [f for f in json.load(open(os.path.join(ROOT, 'data', 'lines.geojson'), encoding='utf8'))['features']
         if f['properties']['kind'] in ('main', 'branch')]


def line_pts(f):
    g = f['geometry']
    return g['coordinates'] if g['type'] == 'LineString' else [p for part in g['coordinates'] for p in part]


def joins(segs):
    ends = [s[0] for s in segs] + [s[-1] for s in segs]
    best = None
    for f in lines:
        d = min(dist(e, p) for e in ends for p in line_pts(f))
        if best is None or d < best[0]:
            best = (d, f['properties']['name'])
    return best if best and best[0] < 0.25 else None


groups = {}
for f in spurs:
    groups.setdefault(f['properties']['colliery'], []).append(f)

FEATURES = []
for cid, fs in sorted(groups.items()):
    c = COLL[cid]
    note = fs[0]['properties']['note']
    sid, method, acc = next(v for k, v in BY_NOTE.items() if k in note)
    sid = FIX_SHEET.get(cid, sid)
    segs = [f['geometry']['coordinates'] for f in fs]
    yo, yc = c.get('year_opened'), c.get('year_closed')
    years = ('worked %s-%s' % (yo or '?', yc or '?')) if (yo or yc) else 'whose working years are not recorded'
    j = joins(segs)
    hist = 'Track serving the %s, %s according to the collieries site. ' % (c['name'], years)
    if j:
        hist += 'On this map it ends about %d m from the "%s" line. ' % (round(j[0] * 1000, -1), j[1])
    hist += 'Which railroad built and owned it, and when it opened and was taken up, have not been researched yet.'
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': 'spur-' + cid, 'name': c['name'] + ' spur', 'kind': 'spur', 'field': c.get('field') or 'Western Middle',
        'towns': [t.strip() for t in re.split(r'[(/;,]', c.get('nearest_town') or '')[:1] if t.strip()],
        'owners': [{'railroad': 'unknown', 'from': None, 'to': None}],
        'opened': None, 'abandoned': None, 'status': 'unknown', 'gauge_in': None,
        'collieries': [cid], 'history': hist,
        'sources': [{'title': TITLE[sid], 'url': SHEETS[sid]['url'], 'sheet': sid}, COLLIERIES_SITE],
        'located': {'method': method, 'sheet': sid, 'accuracy_m': acc,
                    'note': CHECK.get(cid, MINE_NOTE if method == 'traced-mine-map' else TOPO_NOTE)}
    }, 'geometry': ({'type': 'LineString', 'coordinates': segs[0]} if len(segs) == 1 else
                    {'type': 'MultiLineString', 'coordinates': segs})})

lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(SHEETS_FILE, open(SHEETS_PATH, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'spur features from', len(spurs), 'traces;', len(geo['features']), 'line features in data/lines.geojson')
print(sum(1 for f in FEATURES if 'ends about' in f['properties']['history']), 'spurs end within 250 m of a mapped line')
