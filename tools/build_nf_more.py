"""Northern field, second pass: the Erie's Wyoming Division and the Laurel Line, from the saved OpenStreetMap extract.

The Erie was drawn over the 1893 Scranton and Pittston and the 1928 Ariel sheets, where it follows the line they label
"Erie & Wyoming Valley". The Laurel Line was drawn over the 1946-1947 1:24,000 sheets, which label it "Lackawanna and
Wyoming Valley". Only OpenStreetMap ways named for each line are used; gaps where OpenStreetMap has no way are left empty.

    python -I tools/build_nf_more.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, pieces, tidy, km  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-northern-2026-11-13.json'))
NY = lambda t: t.get('service') not in ('yard', 'siding', 'crossover', 'spur')

SP = os.path.join(ROOT, 'data', 'sheets.json')
SF = json.load(open(SP, encoding='utf8'))
S = SF['sheets']
TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
G24 = 'USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand.'
for sid, name, year, f, extra in [
        ('usgs-pittston-1947-24k', 'Pittston', 1947, 'PA_Pittston_221437_1947_24000_geo.tif', ''),
        ('usgs-avoca-1946-24k', 'Avoca', 1946, 'PA_Avoca_168053_1946_24000_geo.tif', ''),
        ('usgs-scranton-1947-24k', 'Scranton', 1947, 'PA_Scranton_221788_1947_24000_geo.tif',
         ' This print carries later photo-revisions overprinted in purple.'),
        ('usgs-wilkes-barre-east-1947-24k', 'Wilkes-Barre East', 1947, 'PA_Wilkes-Barre%20East_222539_1947_24000_geo.tif', '')]:
    S[sid] = {'title': 'USGS %s, PA quadrangle' % name, 'publisher': 'U.S. Geological Survey', 'year': year, 'scale': 24000,
              'url': TNM + f, 'georef': G24 + extra, 'rms_m': None}


def src(sid):
    s = S[sid]
    return {'title': '%s, 1:%s, %d' % (s['title'], '{:,}'.format(s['scale']), s['year']), 'url': s['url'], 'sheet': sid}


OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-13',
           'url': 'https://www.openstreetmap.org/copyright'}
WP = lambda page, use: {'title': 'Wikipedia, "%s" (%s; not yet checked against a primary source)' % (page.replace('_', ' '), use),
                        'url': 'https://en.wikipedia.org/wiki/' + page}
NOTE = 'OpenStreetMap geometry; drawn over the sheets listed, where it follows the drawn railroad. Gaps in OpenStreetMap are left empty.'
FEATURES = []


def add(fid, name, ids, towns, owners, opened, abandoned, status, history, sources, checked, acc, principal, min_km=0.3):
    ps = [p for p in sorted(pieces(X, ids, min_km=min_km), key=km, reverse=True)]
    ways = []
    for p in ps:
        for w in X.ways_of(p, ids):
            if w not in ways:
                ways.append(w)
    geom = ({'type': 'LineString', 'coordinates': tidy(ps[0])} if len(ps) == 1 else
            {'type': 'MultiLineString', 'coordinates': [tidy(p) for p in ps]})
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': 'main', 'field': 'Northern', 'towns': towns, 'owners': owners, 'principal': principal,
        'opened': opened, 'abandoned': abandoned, 'status': status, 'gauge_in': None, 'collieries': [], 'history': history,
        'sources': [OSM_SRC] + [src(s) for s in checked] + sources,
        'located': {'method': 'osm', 'osm': ['way/%d' % w for w in ways], 'checked': checked, 'accuracy_m': acc, 'note': NOTE}
    }, 'geometry': geom})
    print('%-40s %5.1f km  %2d OSM ways  %d part(s)' % (fid, sum(km(p) for p in ps), len(ways), len(ps)))


# ---- Erie: Wyoming Division (Erie & Wyoming Valley) --------------------------------------------------------
erie = X.sel(lambda t: t.get('old_railway_operator') == 'Erie' and t.get('name') == 'Wyoming Branch' and NY(t))
add('erie-wyoming-division', 'Erie: Wyoming Division, Lake Ariel to Dunmore, Scranton and Pittston (Erie & Wyoming Valley)', erie,
    ['Lake Ariel', 'Maplewood', 'Saco', 'Wimmers', 'Dunmore', 'Scranton', 'Moosic', 'Avoca', 'Pittston'],
    [{'railroad': 'shortline', 'from': 1886, 'to': 1941, 'note': 'Erie & Wyoming Valley Railroad (company 1882-1941), worked by the Erie.'},
     {'railroad': 'erie', 'from': 1941, 'to': 1960, 'note': 'Absorbed into the Erie Railroad.'},
     {'railroad': 'el', 'from': 1960, 'to': 1976}, {'railroad': 'conrail', 'from': 1976, 'to': None,
                                                   'note': 'When each part was given up has not been found yet.'}],
    1886, None, 'abandoned',
    "The Pennsylvania Coal Company's gravity railroad carried coal from Dunmore over the Moosic Mountains toward the Delaware & "
    "Hudson Canal at Hawley; the Erie & Wyoming Valley Railroad succeeded it in 1885 and built a steam railroad in 1886, which the "
    'Erie worked as its Wyoming Division and absorbed in 1941. The 1893 sheets label it "Erie & Wyoming Valley". OpenStreetMap '
    'maps it as abandoned or disused; the stretch east of the Ariel sheet toward Hawley is not mapped yet.',
    [WP('Pennsylvania_Gravity_Railroad', 'used for the 1885 succession'), WP('Scranton,_Pennsylvania', 'used for the 1886 steam railroad'),
     WP('List_of_Pennsylvania_railroads', 'used for the company years 1882-1941')],
    ['usgs-scranton-1893-62k', 'usgs-ariel-1928-62k', 'usgs-pittston-1893-62k'], 60, 'erie')

# ---- Laurel Line (Lackawanna & Wyoming Valley) ---------------------------------------------------------------
lwv = X.sel(lambda t: t.get('old_railway_operator') in ('L&WV', 'Lackawanna and Wyoming Valley Railroad') and NY(t)
            and t['railway'] in ('rail', 'abandoned', 'disused'))
add('laurel-line', 'Laurel Line: Scranton to Pittston and Wilkes-Barre (Lackawanna & Wyoming Valley)', lwv,
    ['Scranton', 'Moosic', 'Avoca', 'Dupont', 'Pittston', 'Port Blanchard', 'Plains', 'Wilkes-Barre'],
    [{'railroad': 'trolley', 'from': 1903, 'to': 1957, 'note': 'Lackawanna & Wyoming Valley Railroad, built by Westinghouse, Church, Kerr & Co.; Westinghouse interests controlled it until 1914.'},
     {'railroad': 'dlw', 'from': 1957, 'to': 1960, 'note': 'Bought by the DL&W and run as an independent subsidiary.'},
     {'railroad': 'el', 'from': 1960, 'to': 1976},
     {'railroad': 'conrail', 'from': 1976, 'to': None, 'note': 'Freight service ended in 1976; parts at the Scranton end are used today by the county-owned railroad and trolley excursions.'}],
    1903, None, 'abandoned',
    'A third-rail electric interurban that ran fast passenger trains between Scranton and Wilkes-Barre from 1903 to 1952 and carried '
    'freight until 1976. Electric working ended in 1953, when diesels took over. On July 3, 1920 three trains collided at Sebastopol '
    'in Jenkins Township. The 1946-1947 sheets label it "Lackawanna and Wyoming Valley". The Scranton end, through the Crown Avenue '
    'Tunnel, is still track; the rest is abandoned.',
    [WP('Lackawanna_and_Wyoming_Valley_Railroad', 'used for the dates, owners and the 1920 collision')],
    ['usgs-pittston-1947-24k', 'usgs-avoca-1946-24k', 'usgs-scranton-1947-24k', 'usgs-kingston-1946-24k', 'usgs-wilkes-barre-east-1947-24k'],
    25, 'trolley', min_km=0.15)

lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(SF, open(SP, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'features;', len(geo['features']), 'line features in data/lines.geojson')
