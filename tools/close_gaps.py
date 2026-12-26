"""Applies data/gap-fills.json to data/lines.geojson: adds the checked pieces of track that close gaps where a
line stopped short of the line it really met. Safe to run more than once. Run after the build scripts and
before tools/connectivity.py --prune.

    python -I tools/close_gaps.py
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from connectivity import parts  # noqa: E402

TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
GEO24 = 'USGS GeoTIFF used as published, read with tools/sheetlib.py. Not re-fitted by hand.'
NEW_SHEETS = {
    'esri-world-imagery': {'title': 'Esri World Imagery (satellite and aerial photographs, viewed 2026-11-14)', 'publisher': 'Esri, Maxar, Earthstar Geographics',
                           'year': 2026, 'scale': None, 'url': 'https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9',
                           'georef': 'Web Mercator tiles as served. Used only to look at gaps; no geometry is taken from it.', 'rms_m': None},
}
for sid, (name, year, f) in {
        'usgs-auburn-1945-24k': ('Auburn', 1945, 'PA_Auburn_168035_1945_24000_geo.tif'),
        'usgs-pine-grove-1954-24k': ('Pine Grove', 1954, 'PA_Pine%20Grove_221393_1954_24000_geo.tif'),
        'usgs-nesquehoning-1948-24k': ('Nesquehoning', 1948, 'PA_Nesquehoning_171720_1948_24000_geo.tif'),
        'usgs-hazleton-1947-24k': ('Hazleton', 1947, 'PA_Hazleton_171944_1947_24000_geo.tif'),
        'usgs-nanticoke-1954-24k': ('Nanticoke', 1954, 'PA_Nanticoke_171691_1954_24000_geo.tif'),
        'usgs-kingston-1946-24k': ('Kingston', 1946, 'PA_Kingston_170940_1946_24000_geo.tif')}.items():
    NEW_SHEETS[sid] = {'title': 'USGS %s, PA quadrangle' % name, 'publisher': 'U.S. Geological Survey', 'year': year, 'scale': 24000,
                       'url': TNM + f, 'georef': GEO24, 'rms_m': None}


def close(a, b, m=6):
    return math.hypot((a[0] - b[0]) * 84400, (a[1] - b[1]) * 111200) <= m


def main():
    sp = os.path.join(ROOT, 'data', 'sheets.json')
    sf = json.load(open(sp, encoding='utf8'))
    sf['sheets'].update({k: v for k, v in NEW_SHEETS.items() if k not in sf['sheets']})
    json.dump(sf, open(sp, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
    sheets = sf['sheets']

    lp = os.path.join(ROOT, 'data', 'lines.geojson')
    geo = json.load(open(lp, encoding='utf8'))
    F = {f['properties']['id']: f for f in geo['features']}
    jp = os.path.join(ROOT, 'data', 'junctions.json')
    J = json.load(open(jp, encoding='utf8'))
    fills = json.load(open(os.path.join(ROOT, 'data', 'gap-fills.json'), encoding='utf8'))['fills']
    done = skipped = 0
    for fl in fills:
        f = F.get(fl['line'])
        if not f:
            skipped += 1
            continue
        ps = parts(f)
        pts = fl['points']
        verts = [q for p in ps for q in p]
        if all(any(close(x, q, 1) for q in verts) for x in pts):
            continue                                   # already applied: every point of the fill is on the line
        idx = next((i for i, p in enumerate(ps) if close(p[0], fl['end_at']) or close(p[-1], fl['end_at'])), None)
        if idx is None:
            skipped += 1
            print('  not applied (end not found):', fl['line'], fl['end_at'])
            continue
        p = ps[idx]
        if close(p[-1], fl['end_at']):
            p = p + pts[1:]
        else:
            p = pts[::-1][:-1] + p
        ps[idx] = p
        # merge with another piece of the same line that the fill reaches
        for j, q in enumerate(ps):
            if j == idx:
                continue
            if close(p[-1], q[0]):
                ps[idx] = p + q[1:]; ps.pop(j); break
            if close(p[-1], q[-1]):
                ps[idx] = p + q[::-1][1:]; ps.pop(j); break
            if close(p[0], q[-1]):
                ps[idx] = q + p[1:]; ps.pop(j); break
            if close(p[0], q[0]):
                ps[idx] = q[::-1] + p[1:]; ps.pop(j); break
        f['geometry'] = ({'type': 'LineString', 'coordinates': ps[0]} if len(ps) == 1 else
                         {'type': 'MultiLineString', 'coordinates': ps})
        pr = f['properties']
        loc = pr['located']
        if fl['how'] == 'osm':
            loc.setdefault('osm', [])
            for w in fl['osm']:
                if 'way/%d' % w not in loc['osm']:
                    loc['osm'].append('way/%d' % w)
        for sid in fl['checked']:
            if sid not in [s.get('sheet') for s in pr['sources']]:
                s = sheets[sid]
                pr['sources'].append({'title': '%s, %s%d' % (s['title'], ('1:{:,}, '.format(s['scale']) if s['scale'] else ''), s['year']),
                                      'url': s['url'], 'sheet': sid})
        loc['note'] = (loc.get('note', '') + ' Gap closed: ' + fl['note']).strip()
        if fl['joins'] != fl['line']:
            new_end = pts[-1]
            J['junctions'] = [r for r in J['junctions'] if not (r['line'] == fl['line'] and r.get('joins') == fl['joins'])]
            J['junctions'].append({'line': fl['line'], 'at': new_end, 'end': 'end', 'joins': fl['joins'], 'kind': 'junction',
                                   'checked': [c for c in fl['checked'] if c != 'esri-world-imagery'] or ['esri-world-imagery'],
                                   'note': fl['note']})
        done += 1
    json.dump(geo, open(lp, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
    json.dump(J, open(jp, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
    print('%d gaps closed, %d skipped' % (done, skipped))


if __name__ == '__main__':
    main()
