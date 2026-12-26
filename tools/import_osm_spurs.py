"""Stage 3: colliery and industry spurs taken from OpenStreetMap, Western Middle field.

Only spurs that (1) follow track drawn on a USGS sheet and (2) meet a mapped line where that sheet draws the
two tracks joining. Each was checked by eye on a 1940s-60s 1:24,000 sheet and the 1890s 1:62,500 sheet.
Candidates that only ran beside a main line, or that no sheet draws, were left out.
The junction for each is written to data/junctions.json.

    python -I tools/import_osm_spurs.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, tidy, km  # noqa: E402
from connectivity import parts, seg_dist_m  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-western-middle-2026-11-11.json'))
SP = os.path.join(ROOT, 'data', 'sheets.json')
SF = json.load(open(SP, encoding='utf8'))
TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
G24 = 'USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand.'
SF['sheets'].setdefault('usgs-shamokin-1969-24k', {'title': 'USGS Shamokin, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1969,
                                                   'scale': 24000, 'url': TNM + 'PA_Shamokin_221811_1969_24000_geo.tif', 'georef': G24, 'rms_m': None})
SF['sheets'].setdefault('usgs-delano-1949-24k', {'title': 'USGS Delano, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1949,
                                                 'scale': 24000, 'url': TNM + 'PA_Delano_170473_1949_24000_geo.tif', 'georef': G24, 'rms_m': None})
json.dump(SF, open(SP, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
S = SF['sheets']


def stitle(sid):
    s = S[sid]
    return '%s %s, 1:%s, %d' % (s['title'], '', '{:,}'.format(s['scale']), s['year'])


OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-11',
           'url': 'https://www.openstreetmap.org/copyright'}

# way id, id, name, joins, sheets checked (first one shows the junction), colliery ids, towns, what the sheets show
SPURS = [
    (14997915, 'spur-middleport-creek', 'Spur up the creek northwest of Middleport', 'schuylkill-valley-middleport-tuscarora',
     ['usgs-pottsville-1891-62k'], [], ['Middleport'],
     'The 1891 sheet draws a track leaving the Schuylkill Valley line at Middleport and running up the creek to the northwest.'),
    (14998036, 'spur-stony-creek-frackville', 'Stony Creek spur north of Frackville', 'reading-frackville-mill-creek',
     ['usgs-shenandoah-1950-24k', 'usgs-mahanoy-1893-62k'], [], ['Frackville'],
     'The 1950 sheet draws a track leaving the line north of Frackville and running east along Stony Creek.'),
    (96191891, 'spur-shamokin-north-prr', 'Spur north of Shamokin (Pennsylvania side)', 'prr-shamokin-paxinos-reed',
     ['usgs-shamokin-1969-24k', 'usgs-shamokin-1893-62k'], [], ['Shamokin'],
     'The 1969 and 1893 sheets draw this track running off the Pennsylvania line at the north edge of Shamokin.'),
    (96191896, 'spur-shamokin-west-reading', 'Spur on the west side of Shamokin (Reading side)', 'reading-enterprise-shamokin',
     ['usgs-shamokin-1969-24k', 'usgs-shamokin-1893-62k'], [], ['Shamokin'],
     'The 1969 and 1893 sheets draw this track curving off the Reading line through the west side of Shamokin.'),
    (96191901, 'spur-mahanoy-tunnel-station', 'Track at Mahanoy Tunnel station', 'reading-east-mahanoy-jct-st-nicholas',
     ['usgs-delano-1949-24k', 'usgs-mahanoy-1893-62k'], [], ['Mahanoy City'],
     'At Mahanoy Tunnel station the 1949 and 1893 sheets draw a second track leaving the main line here.'),
    (96329345, 'spur-big-mine-run', 'Big Mine Run spur, north of the Reading at Ashland', 'reading-st-nicholas-ashland',
     ['usgs-ashland-1947-24k', 'usgs-catawissa-1894-62k'], ['bast-colliery'], ['Ashland', 'Big Mine Run'],
     'The 1947 and 1894 sheets draw a track running north up Big Mine Run from the line east of Ashland, toward the Bast Colliery.'),
    (96329588, 'spur-locust-gap-enterprise-prr', 'Pennsylvania spur from Enterprise up to Locust Gap', 'prr-shamokin-mount-carmel',
     ['usgs-catawissa-1894-62k', 'usgs-mount-carmel-1947-24k'], ['locust-gap-colliery'], ['Enterprise', 'Locust Gap'],
     'The 1894 sheet draws this track leaving the Pennsylvania line at Enterprise and running south up the creek toward Locust Gap.'),
    (465901041, 'spur-alaska-loop', 'Loop track at Alaska', 'reading-locust-gap-enterprise',
     ['usgs-mount-carmel-1947-24k', 'usgs-catawissa-1894-62k'], [], ['Alaska'],
     'The 1947 sheet draws a loop track around the village of Alaska leaving the Reading line here; the 1894 sheet draws track on the same curve.'),
    (692714328, 'spur-big-mine-run-branch', 'Big Mine Run Branch (Reading)', 'reading-ashland-upper-route',
     ['usgs-ashland-1947-24k', 'usgs-catawissa-1894-62k'], ['bast-colliery'], ['Ashland', 'Big Mine Run'],
     'The 1947 and 1894 sheets draw this track running up Big Mine Run from the Ashland Upper Route. OpenStreetMap names it the Big Mine Run Branch.'),
]
OWN = {'Reading': 'reading', 'PRR': 'prr', 'LV': 'lv'}

geo_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(geo_path, encoding='utf8'))
F = {f['properties']['id']: f for f in geo['features']}
jpath = os.path.join(ROOT, 'data', 'junctions.json')
J = json.load(open(jpath, encoding='utf8'))
mine = {s[1] for s in SPURS}
J['junctions'] = [r for r in J['junctions'] if r['line'] not in mine]
FEATURES = []
for wid, fid, name, joins, checked, coll, towns, shows in SPURS:
    g = X.verts(wid)
    t = X.ways[wid]['tags']
    target = parts(F[joins])
    dmin = lambda e: min(seg_dist_m(e, a, b) for l in target for a, b in zip(l, l[1:]))
    end = 'start' if dmin(g[0]) <= dmin(g[-1]) else 'end'
    rr = OWN.get(t.get('old_railway_operator'), 'unknown')
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': 'spur', 'field': 'Western Middle', 'towns': towns,
        'owners': [{'railroad': rr, 'from': None, 'to': None,
                    'note': ('OpenStreetMap tags it as former %s track.' % t['old_railway_operator']) if rr != 'unknown' else 'Railroad not identified.'}],
        'opened': None, 'abandoned': None, 'status': 'abandoned' if t['railway'] == 'abandoned' else 'unknown', 'gauge_in': None,
        'collieries': coll,
        'history': shows + ' When it was built and taken up, and who owned it, have not been researched yet.',
        'sources': [OSM_SRC] + [{'title': '%s, 1:%s, %d' % (S[s]['title'], '{:,}'.format(S[s]['scale']), S[s]['year']), 'url': S[s]['url'], 'sheet': s} for s in checked],
        'located': {'method': 'osm', 'osm': ['way/%d' % wid], 'checked': checked, 'accuracy_m': 25 if '24k' in checked[0] else 60,
                    'note': 'OpenStreetMap geometry; drawn over the sheets listed, where it follows the drawn track.'}
    }, 'geometry': {'type': 'LineString', 'coordinates': tidy(g)}})
    J['junctions'].append({'line': fid, 'end': end, 'joins': joins, 'kind': 'junction', 'checked': checked[:1], 'note': shows})
    print('%-36s %4.2f km  joins %s at its %s' % (fid, km(g), joins, end))

geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(geo_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(J, open(jpath, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'spurs added')
