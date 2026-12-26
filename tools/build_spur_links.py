"""Stage 3: short tracks traced by hand that join floating colliery spurs to the mapped network.

Each track was read off a USGS sheet with tools/tracegrid.py (sheet pixels, converted with sheetlib.lonlat) where
OpenStreetMap has no track. Junction records are written for the track and for the spurs that hang on it; a spur
that already touches a mapped line only needs its junction record.
Run after import_colliery_spurs.py and build_wm_colliery_branches.py.

    python -I tools/build_spur_links.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheetlib import Sheet, lonlat  # noqa: E402
from connectivity import parts, seg_dist_m  # noqa: E402
from osmlib import km  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = json.load(open(os.path.join(ROOT, 'data', 'sheets.json'), encoding='utf8'))['sheets']
FILES = {'usgs-shenandoah-1950-24k': 'PA_Shenandoah_221916_1950_24000.tif'}


def src(sid):
    s = S[sid]
    return {'title': '%s, 1:%s, %d' % (s['title'], '{:,}'.format(s['scale']), s['year']), 'url': s['url'], 'sheet': sid}


# id, name, sheet, sheet pixels (start joins the spur, end joins `joins`), joins, junction note, towns, owners,
# status, history, spurs that hang on its start
TRACKS = [
    ('lv-mahanoy-city-yard-track', 'Lehigh Valley: track through the Mahanoy City yard to the Reading line', 'usgs-shenandoah-1950-24k',
     [(5265, 3561), (5225, 3591), (5185, 3617), (5152, 3639), (5138, 3664), (5138, 3700), (5152, 3735), (5185, 3759), (5230, 3767), (5280, 3766)],
     'reading-east-mahanoy-jct-st-nicholas',
     'The 1950 sheet draws this track curving south out of the yard and running into the tracks along the north edge of the town.',
     ['Mahanoy City'],
     [{'railroad': 'lv', 'from': None, 'to': None, 'note': 'The 1950 sheet labels the line up North Mahanoy Creek "Lehigh Valley".'}],
     'abandoned',
     'Track at the north side of Mahanoy City, where the Lehigh Valley line coming down North Mahanoy Creek ran through a small yard '
     'and curved south onto the tracks along the edge of the town. Traced by hand from the 1950 USGS sheet, because OpenStreetMap has no '
     'track here. The Mahanoy City Colliery spur leaves its north end. The Lehigh Valley line up the creek is not mapped yet.',
     ['spur-mahanoy-city-colliery']),
]

# spurs that already touch a mapped line: (spur, line it joins, sheet, note)
DIRECT = [
    ('spur-cuyler-colliery', 'spur-girard-mammoth-colliery', 'pamma-bmsa-4614-001',
     'The 1890 mine map draws the Cuyler breaker track running into the Girard Mammoth track here; both spurs were traced from it.'),
]

geo_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(geo_path, encoding='utf8'))
F = {f['properties']['id']: f for f in geo['features']}
jpath = os.path.join(ROOT, 'data', 'junctions.json')
J = json.load(open(jpath, encoding='utf8'))
mine = {t[0] for t in TRACKS}
direct = {d[0] for d in DIRECT}
J['junctions'] = [r for r in J['junctions'] if r['line'] not in mine and r['line'] not in direct
                  and not (r.get('joins') in mine)]


def nearest_end(fid, target):
    lines = parts(target) if isinstance(target, dict) else [target]
    best = None
    for l in parts(F[fid]):
        for e, which in ((l[0], 'start'), (l[-1], 'end')):
            d = min(seg_dist_m(e, a, b) for t in lines for a, b in zip(t, t[1:]))
            if best is None or d < best[0]:
                best = (d, which, e)
    return best


FEATURES = []
for fid, name, sid, px, joins, jnote, towns, owners, status, history, spurs in TRACKS:
    sh = Sheet(os.path.join(ROOT, 'sheets', FILES[sid]))
    pts = [[round(v, 5) for v in lonlat(sh, *p)] for p in px]
    acc = 40 if S[sid]['scale'] == 24000 else 80
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': 'branch', 'field': 'Western Middle', 'towns': towns, 'owners': owners,
        'opened': None, 'abandoned': None, 'status': status, 'gauge_in': None, 'collieries': [], 'history': history,
        'sources': [src(sid)],
        'located': {'method': 'traced-topo', 'sheet': sid, 'accuracy_m': acc,
                    'note': 'Traced by hand from the sheet (%d points) and converted with the sheet\'s own projection.' % len(px)}
    }, 'geometry': {'type': 'LineString', 'coordinates': pts}})
    d = min(seg_dist_m(pts[-1], a, b) for l in parts(F[joins]) for a, b in zip(l, l[1:]))
    assert d <= 75, (fid, d)
    J['junctions'].append({'line': fid, 'end': 'end', 'joins': joins, 'kind': 'junction', 'checked': [sid], 'note': jnote})
    print('%-34s %4.2f km  joins %s (%.0f m)' % (fid, km(pts), joins, d))
    for s in spurs:
        if s not in F:
            print('   missing spur', s)
            continue
        d, which, e = nearest_end(s, pts)
        assert d <= 75, (s, d)
        J['junctions'].append({'line': s, 'at' if F[s]['geometry']['type'] == 'MultiLineString' else 'end': e if F[s]['geometry']['type'] == 'MultiLineString' else which,
                               'joins': fid, 'kind': 'junction', 'checked': [sid],
                               'note': 'The sheet draws the colliery track continuing along this track here.'})
        print('   %-30s %s end %.0f m from it' % (s, which, d))

for s, joins, sid, note in DIRECT:
    if s not in F:
        print('   missing spur', s)
        continue
    d, which, e = nearest_end(s, F[joins])
    assert d <= 75, (s, d)
    rec = {'line': s, 'joins': joins, 'kind': 'junction', 'checked': [sid], 'note': note}
    if F[s]['geometry']['type'] == 'MultiLineString':
        rec['at'] = e
    else:
        rec['end'] = which
    J['junctions'].append(rec)
    print('%-34s %s end %.0f m from %s' % (s, which, d, joins))

geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(geo_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(J, open(jpath, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'tracks added')
