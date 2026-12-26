"""Stage 4: stations, tunnels and yards.

Each point comes from an OpenStreetMap node or way (sources/osm-points-2026-12-20.json) and was drawn over the
USGS sheet named in `checked`, where it falls on the track that sheet draws (tunnels: on the tunnel the sheet
draws or labels). Candidates that no sheet shows, or that sit off the drawn track, were left out.
A tunnel is placed at the middle of its OpenStreetMap way. Owners and status follow the mapped line it is on.

    python -I tools/build_points.py
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from connectivity import parts, seg_dist_m  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OSM = json.load(open(os.path.join(ROOT, 'sources', 'osm-points-2026-12-20.json'), encoding='utf8'))['elements']
E = {(x['type'], x['id']): x for x in OSM}
SP = os.path.join(ROOT, 'data', 'sheets.json')
SF = json.load(open(SP, encoding='utf8'))
SF['sheets'].setdefault('usgs-pottsville-1944-24k', {
    'title': 'USGS Pottsville, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1944, 'scale': 24000,
    'url': 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/PA_Pottsville_221502_1944_24000_geo.tif',
    'georef': 'USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand.', 'rms_m': None})
json.dump(SF, open(SP, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
S = SF['sheets']
LINES = {f['properties']['id']: f for f in json.load(open(os.path.join(ROOT, 'data', 'lines.geojson'), encoding='utf8'))['features']}

OSM_SRC = {'title': 'OpenStreetMap railway stations, tunnels and yards (© OpenStreetMap contributors, ODbL), downloaded 2026-12-20',
           'url': 'https://www.openstreetmap.org/copyright'}
TUNNEL_LIST = {'title': 'Wikipedia, "List of tunnels in Pennsylvania" (name, place, railroad and length; not yet checked against a primary source)',
               'url': 'https://en.wikipedia.org/wiki/List_of_tunnels_in_Pennsylvania'}
WP = lambda page, use: {'title': 'Wikipedia, "%s" (%s; not yet checked against a primary source)' % (page.replace('_', ' '), use),
                        'url': 'https://en.wikipedia.org/wiki/' + page}


def sheet_src(sid):
    s = S[sid]
    return {'title': '%s 1:%s, %d' % (s['title'], '{:,}'.format(s['scale']), s['year']), 'url': s['url'], 'sheet': sid}


def where(el):
    """Point for a node, or the middle (by length) of a way."""
    if el['type'] == 'node':
        return el['lon'], el['lat']
    g = [(q['lon'], q['lat']) for q in el['geometry']]
    seg = [math.hypot((a[0] - b[0]) * 84.4, (a[1] - b[1]) * 111.2) for a, b in zip(g, g[1:])]
    half, acc = sum(seg) / 2, 0.0
    for (a, b), d in zip(zip(g, g[1:]), seg):
        if acc + d >= half and d > 0:
            t = (half - acc) / d
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        acc += d
    return g[0]


def way_m(el):
    g = el.get('geometry') or []
    return sum(math.hypot((a['lon'] - b['lon']) * 84400, (a['lat'] - b['lat']) * 111200) for a, b in zip(g, g[1:]))


# (osm type, id), id, name, kind, on line, sheets checked (first shows it), towns, history, extra sources,
# and overrides of the values taken from the line (opened, abandoned, status, owners)
POINTS = [
    # ---- tunnels ----
    (('way', 96191902), 'mahanoy-tunnel', 'Mahanoy Tunnel', 'tunnel', 'reading-east-mahanoy-jct-st-nicholas',
     ['usgs-delano-1949-24k', 'usgs-mahanoy-1893-62k'], ['Mahanoy City'],
     'About 4,000 feet long, carrying the Reading under Broad Mountain and the divide between the Delaware and Susquehanna '
     'watersheds into the Mahanoy Valley. The 1949 sheet draws it under Vulcan Hill, ending at Mahanoy Tunnel station. '
     'Its opening let coal trains avoid the Mahanoy Plane. Still in use.', [TUNNEL_LIST, WP('Mahanoy_Plane', 'used for the tunnel replacing the plane')], {}),
    (('way', 96325706), 'lofty-tunnel', 'Lofty Tunnel', 'tunnel', 'reading-catawissa-tamanend-west',
     ['usgs-delano-1949-24k', 'usgs-mahanoy-1893-62k'], ['Lofty'],
     'About 1,100 feet long, carrying the Catawissa line under Broad Mountain and the Delaware-Susquehanna divide at Lofty. '
     'Abandoned with the line.', [TUNNEL_LIST], {}),
    (('way', 96910848), 'hauto-tunnel', 'Hauto Tunnel', 'tunnel', None,
     ['usgs-hazleton-1893-62k', 'usgs-nesquehoning-1948-24k'], ['Lansford', 'Hauto', 'Nesquehoning'],
     'A single-track tunnel about 1.1 miles long, dug in 1871-72 under Nesquehoning Mountain between Lansford in the Panther '
     'Creek valley and the line near the Hauto dam. It cut about 15 miles off the haul from the Panther Creek mines toward the '
     'Lehigh Canal. The 1893 sheet labels it "Tunnel". Later used by the Lehigh & New England; abandoned.',
     [WP('Hauto_Tunnel', 'used for the 1871-72 construction, length and purpose'), TUNNEL_LIST],
     {'opened': 1872, 'abandoned': None, 'status': 'abandoned', 'field': 'Southern',
      'owners': [{'railroad': 'unknown', 'from': 1872, 'to': None, 'note': 'Builder not yet checked.'},
                 {'railroad': 'lne', 'from': None, 'to': None, 'note': 'Named as a Lehigh & New England tunnel in the list of Pennsylvania tunnels.'}]}),
    (('way', 164473300), 'rockport-tunnel', 'Rockport Tunnel', 'tunnel', None,
     ['usgs-mauch-chunk-1922-62k', 'usgs-hazleton-1893-62k'], ['Rockport'],
     'Carries the Lehigh Valley main line through a bend of the Lehigh Gorge at Rockport. The 1922 sheet labels it '
     '"Rockport Tunnel". Its south portal can be seen from the towpath across the river. Still in use.', [TUNNEL_LIST],
     {'opened': None, 'abandoned': None, 'status': 'active', 'field': 'Outlet',
      'owners': [{'railroad': 'lv', 'from': None, 'to': 1976}, {'railroad': 'conrail', 'from': 1976, 'to': None},
                 {'railroad': 'rbmn', 'from': None, 'to': None}]}),
    (('way', 173223352), 'nay-aug-tunnel', 'Nay Aug Tunnel', 'tunnel', 'dlw-scranton-moscow-pocono',
     ['usgs-scranton-1893-62k'], ['Scranton', 'Dunmore'],
     'Carries the Lackawanna main line east out of Scranton through the Roaring Brook gorge at Nay Aug Park. OpenStreetMap '
     'has a second, parallel bore beside it. Still in use.', [TUNNEL_LIST], {}),
    (('way', 919370915), 'shuman-tunnel', 'Shuman Tunnel', 'tunnel', 'reading-catawissa-tamanend-west',
     ['usgs-catawissa-1894-62k'], ['Mainville', 'Shuman'],
     'A short tunnel on the Catawissa line at Shuman, near Mainville; the 1894 sheet draws the line through this point. '
     'Abandoned with the line.', [TUNNEL_LIST], {}),
    (('way', 96779138), 'jeddo-railroad-tunnel', 'Jeddo railroad tunnel', 'tunnel', None,
     ['usgs-hazleton-1947-24k'], ['Hazle Brook', 'Jeddo'],
     'A Lehigh Valley tunnel at Hazle Brook, still used by the Reading & Northern. Not to be confused with the Jeddo mine '
     'drainage tunnel. The 1947 sheet draws the track through this point.', [TUNNEL_LIST],
     {'opened': None, 'abandoned': None, 'status': 'active', 'field': 'Eastern Middle',
      'owners': [{'railroad': 'lv', 'from': None, 'to': 1976}, {'railroad': 'conrail', 'from': 1976, 'to': None},
                 {'railroad': 'rbmn', 'from': None, 'to': None}]}),
    # ---- stations ----
    (('node', 1338951542), 'glenburn-station', 'Glenburn station', 'station', 'dlw-scranton-clarks-summit-dalton',
     ['usgs-dundaff-1892-62k'], ['Glenburn'], 'A Lackawanna station north of Clarks Summit. OpenStreetMap marks it as a former station.', [], {}),
    (('node', 367958566), 'peckville-station', 'Peckville station', 'station', 'dh-olyphant-carbondale',
     ['usgs-scranton-1893-62k'], ['Peckville'], 'A Delaware & Hudson station in Peckville. OpenStreetMap marks it as a former station.', [], {}),
    (('node', 367958637), 'winton-station', 'Winton station', 'station', 'dh-olyphant-carbondale',
     ['usgs-scranton-1893-62k'], ['Winton'], 'A Delaware & Hudson station at Winton. OpenStreetMap marks it as a former station.', [], {}),
    (('node', 367958666), 'green-ridge-station', 'Green Ridge station', 'station', 'dh-scranton-olyphant',
     ['usgs-scranton-1893-62k'], ['Scranton', 'Green Ridge'], 'A Delaware & Hudson station in the Green Ridge section of Scranton. OpenStreetMap marks it as a former station.', [], {}),
    (('node', 3443516995), 'tamaqua-station', 'Tamaqua station', 'station', 'little-schuylkill-tamaqua-east-mahanoy-jct',
     ['usgs-hazleton-1893-62k'], ['Tamaqua'],
     'The Reading station at Tamaqua, built in 1874 and closed to regular passengers in 1961. Restored, it is now a visitor '
     'center and the boarding place for Reading & Northern excursion trains.',
     [WP('Tamaqua_station', 'used for its present use'), {'title': 'Wikidata Q7680717, "Tamaqua Railroad Station" (1874 opening, 1961 closing)', 'url': 'https://www.wikidata.org/wiki/Q7680717'}],
     {'opened': 1874, 'status': 'active'}),
    (('node', 13695469710), 'schuylkill-haven-station', 'Schuylkill Haven station', 'station', 'reading-port-clinton-schuylkill-haven',
     ['usgs-pottsville-1944-24k', 'usgs-pottsville-1891-62k'], ['Schuylkill Haven'],
     'The Reading station at 12 West Main Street, Schuylkill Haven. Passenger service ended in 1981; the site is now the '
     'Reading & Northern office building.', [WP('Schuylkill_Haven_station', 'used for its address, closing and present use')], {}),
    (('node', 3456663303), 'port-clinton-station', 'Port Clinton station', 'station', 'reading-port-clinton-schuylkill-haven',
     ['usgs-auburn-1945-24k', 'usgs-pottsville-1891-62k'], ['Port Clinton'],
     'At Port Clinton, where the Little Schuylkill line meets the Schuylkill line. Now a Reading & Northern stop.', [], {}),
    # ---- yards ----
    (('node', 12818427416), 'port-clinton-yard', 'Port Clinton Yard', 'yard', 'reading-port-clinton-schuylkill-haven',
     ['usgs-auburn-1945-24k'], ['Port Clinton'], 'Reading & Northern yard at Port Clinton. The 1945 sheet draws several tracks side by side here.', [], {}),
]

out = []
for key, fid, name, kind, line, checked, towns, history, extra, over in POINTS:
    el = E[key]
    lon, lat = where(el)
    host = LINES.get(line)
    p = {'id': fid, 'name': name, 'kind': kind,
         'field': over.get('field') or host['properties']['field'], 'towns': towns,
         'owners': over.get('owners') or host['properties']['owners'],
         'opened': over['opened'] if 'opened' in over else (host['properties']['opened'] if kind == 'tunnel' else None),
         'abandoned': over['abandoned'] if 'abandoned' in over else host['properties']['abandoned'],
         'status': over.get('status') or host['properties']['status'],
         'collieries': [], 'history': history,
         'sources': [OSM_SRC] + extra + [sheet_src(s) for s in checked]}
    if host:
        p['on_line'] = line
        # a tunnel only has to touch the line (the mapped line can stop at a portal); other points must sit on it
        probe = [(q['lon'], q['lat']) for q in el['geometry']] if kind == 'tunnel' else [(lon, lat)]
        d = min(seg_dist_m(q, a, b) for q in probe for l in parts(host) for a, b in zip(l, l[1:]))
        assert d < 80, (fid, d)
    if kind == 'tunnel':
        p['history'] += ' About %d m of it is mapped in OpenStreetMap; the point marks its middle.' % round(way_m(el), -1)
    p['located'] = {'method': 'osm', 'osm': ['%s/%d' % key], 'checked': checked,
                    'accuracy_m': 25 if '24k' in checked[0] else 60,
                    'note': 'OpenStreetMap position; drawn over the sheets listed, where it falls on the track they draw.'}
    out.append({'type': 'Feature', 'properties': p, 'geometry': {'type': 'Point', 'coordinates': [round(lon, 5), round(lat, 5)]}})
    print('%-26s %-8s %s' % (fid, kind, line))

path = os.path.join(ROOT, 'data', 'points.geojson')
geo = json.load(open(path, encoding='utf8'))
mine = {f['properties']['id'] for f in out}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + out
json.dump(geo, open(path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(out), 'points')
