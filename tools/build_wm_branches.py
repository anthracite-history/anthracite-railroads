"""Stage 3: Western Middle field branches, from the saved OpenStreetMap extract.

Each branch was drawn over the 1891-1894 USGS 1:62,500 sheets and kept only where it follows a drawn railroad.
Candidates that did not match (the Lehigh Valley "Mahanoy City Loop", the Montana line, the PRR Lancaster Branch)
are left in data/not-yet-mapped.json.

    python -I tools/build_wm_branches.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, cut, tidy, km  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-western-middle-2026-11-11.json'))
NY = lambda t: t.get('service') not in ('yard', 'siding', 'crossover')
ANY = X.sel(NY)
OP = lambda o: X.sel(lambda t: t.get('old_railway_operator') == o and NY(t))
SHEETS = json.load(open(os.path.join(ROOT, 'data', 'sheets.json'), encoding='utf8'))['sheets']
TITLE = {'usgs-mahanoy-1893-62k': 'USGS Mahanoy, PA 1:62,500 quadrangle, 1893',
         'usgs-catawissa-1894-62k': 'USGS Catawissa, PA 1:62,500 quadrangle, 1894 edition (surveyed 1889)',
         'usgs-pottsville-1891-62k': 'USGS Pottsville, PA 1:62,500 quadrangle, 1891 edition (surveyed 1889)'}
src = lambda s: {'title': TITLE[s], 'url': SHEETS[s]['url'], 'sheet': s}
HEY = 'https://thehopkinthomasproject.com/TheHopkinThomasProject/CoalFireIronSteel/Appendices/HeydingerSegments/'
HEY_T = 'Earl J. Heydinger, "Railroads of the First and Second Anthracite Coal Fields of Pennsylvania", Railway & Locomotive Historical Society Bulletin '
HEY3 = {'title': HEY_T + '106, pp. 37-39 (Mill Creek & Mine Hill)', 'url': HEY + 'HeydingerSeg3.htm'}
HEY7 = {'title': HEY_T + '109, pp. 29-32 (Mahanoy & Broad Mountain)', 'url': HEY + 'HeydingerSeg7.htm'}
HEY8 = {'title': HEY_T + '109, pp. 18-29 (Lehigh Valley and Pennsylvania lines)', 'url': HEY + 'HeydingerSeg8.htm'}
ICC_LV = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 34, Lehigh Valley Railroad (as transcribed by WikiProject Trains)',
          'url': 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/Lehigh_Valley_Railroad'}
ICC_PRR = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 22, Pennsylvania Railroad (as transcribed by WikiProject Trains)',
           'url': 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/Pennsylvania_Railroad'}
OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-11',
           'url': 'https://www.openstreetmap.org/copyright'}
OLD = ('OpenStreetMap geometry. Checked against the 1:62,500 sheet, where it follows the drawn railroad; '
       'not yet checked on a 1:24,000 sheet.')
FEATURES = []


def add(fid, name, pts, cands, towns, owners, opened, status, history, sources, checked, acc, note, principal):
    ways = X.ways_of(pts, cands)
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': 'branch', 'field': 'Western Middle', 'towns': towns, 'owners': owners,
        'principal': principal, 'opened': opened, 'abandoned': None, 'status': status, 'gauge_in': None,
        'collieries': [], 'history': history, 'sources': [OSM_SRC] + [src(s) for s in checked] + sources,
        'located': {'method': 'osm', 'osm': ['way/%d' % w for w in ways], 'checked': checked, 'accuracy_m': acc, 'note': note}
    }, 'geometry': {'type': 'LineString', 'coordinates': tidy(pts)}})
    print('%-40s %5.1f km  %2d OSM ways' % (fid, km(pts), len(ways)))


# Pennsylvania: Mill Creek to Pottsville, and the Minersville Branch
prr = X.path(OP('PRR'), (-76.201, 40.752), (-76.280, 40.703))
mill_creek, minersville = cut(prr, (-76.196, 40.692))
P_M = ('Pottsville & Mahanoy Railroad, consolidated into the Pennsylvania Schuylkill Valley Railroad on Nov. 29, 1886; '
       'Schuylkill & Juniata Railroad 1900; Pennsylvania Railroad from April 1, 1902.')
add('prr-wetherill-jct-st-clair-pottsville', 'Pennsylvania: Wetherill Junction down Mill Creek to St. Clair and Pottsville', mill_creek, OP('PRR'),
    ['St. Clair', 'Pottsville'],
    [{'railroad': 'prr', 'from': 1886, 'to': None, 'note': P_M + ' When it was given up has not been found yet.'}],
    1886, 'abandoned',
    'The southern part of the Pottsville & Mahanoy Railroad, which the ICC valuation records as built from Pottsville to New Boston in 1885-1886; it was completed into New Boston on November 15, 1886. Down Mill Creek it ran beside the Reading\'s older Mill Creek line through St. Clair. The 1891 USGS sheet labels it "Pennsylvania Railroad". It is abandoned; the year has not been found yet.',
    [ICC_PRR, HEY8], ['usgs-pottsville-1891-62k', 'usgs-mahanoy-1893-62k'], 60, OLD, 'prr')
add('prr-minersville-branch', 'Pennsylvania: Minersville Branch, Pottsville to Minersville', minersville, OP('PRR'),
    ['Pottsville', 'Minersville'],
    [{'railroad': 'prr', 'from': None, 'to': None, 'note': 'Builder and opening year not found yet. When it was given up has not been found yet.'}],
    None, 'abandoned',
    'The Pennsylvania Railroad\'s branch west from Pottsville through the Norwegian valley to Minersville, which OpenStreetMap names the Minersville Branch. It is drawn on the 1891 USGS sheet. Its builder and opening year have not been found yet. It is abandoned; the year has not been found yet.',
    [], ['usgs-pottsville-1891-62k'], 60, OLD + ' OpenStreetMap tags part of it as a rough alignment.', 'prr')

# Reading: Mill Creek line
MC = ('Mill Creek & Mine Hill Navigation & Railroad Company (incorporated Feb. 7, 1828), a 40-inch-gauge horse railroad until the '
      'Reading connection of November 30, 1844 brought standard gauge and T-rail.')
add('reading-mill-creek-port-carbon-st-clair', 'Reading: Mill Creek line, Port Carbon to St. Clair (Mill Creek & Mine Hill)',
    X.path(OP('Reading'), (-76.178, 40.707), (-76.202, 40.754)), OP('Reading'), ['Port Carbon', 'St. Clair'],
    [{'railroad': 'shortline', 'from': 1829, 'to': 1861, 'note': MC},
     {'railroad': 'reading', 'from': 1861, 'to': None, 'note': 'Leased to the Philadelphia & Reading for 99 years on July 25, 1861. When it was given up has not been found yet.'}],
    1829, 'abandoned',
    'One of the five pioneer Schuylkill railroads. H. Morris began a two-mile, 40-inch-gauge line up Mill Creek from Port Carbon in May 1829 and coal passed to the canal that year; by 1832 it ran four miles to Mine Hill with nine branches. Horses worked it until the November 30, 1844 link with the Reading brought T-rail and standard gauge, so the line mapped here (as drawn in 1889) is the rebuilt one, not the 1829 horse road. From 1932 to 1952 Mahanoy and Shamokin coal reached St. Clair this way after the Mahanoy Plane closed. The 1891 USGS sheet labels it "P. & R. R.R." It is abandoned; the year has not been found yet.',
    [HEY3, HEY7], ['usgs-pottsville-1891-62k'], 60, OLD, 'reading')

# Reading: Ashland Upper Route
add('reading-ashland-upper-route', 'Reading: Ashland Upper Route, Girardville to Ashland and Locust Dale',
    X.path(X.sel(lambda t: t.get('old_railway_operator') == 'Reading' and t['railway'] != 'rail' and NY(t)), (-76.310, 40.788), (-76.382, 40.777)),
    ANY, ['Girardville', 'Ashland', 'Locust Dale'],
    [{'railroad': 'reading', 'from': None, 'to': None, 'note': 'Builder and opening year not found yet. OpenStreetMap notes part of it as most likely the original terminus of the Mine Hill & Schuylkill Haven\'s Ashland extension, which Heydinger dates to 1854; that is not confirmed.'}],
    None, 'abandoned',
    'A Reading line along the north side of Ashland from near Girardville west to Locust Dale, named the "Ashland Upper Route Branch No. 1" in OpenStreetMap. It is drawn on the 1889 survey of the USGS Catawissa sheet. Its builder and dates have not been found yet. It is abandoned; the year has not been found yet.',
    [], ['usgs-catawissa-1894-62k'], 60, OLD, 'reading')

# Lehigh Valley: New Boston Branch
add('lv-new-boston-branch', 'Lehigh Valley: New Boston Branch, Mahanoy City to New Boston and Morea',
    X.path([428660875], (-76.128, 40.801), (-76.184, 40.777)), [428660875], ['Mahanoy City', 'New Boston', 'Morea'],
    [{'railroad': 'lv', 'from': 1866, 'to': None, 'note': 'Built by the Lehigh & Mahanoy Railroad, acquired by the Lehigh Valley on June 20, 1866. When it was given up has not been found yet.'}],
    1866, 'abandoned',
    'The Lehigh Valley\'s line from Mahanoy City over to New Boston and Morea, where the Pennsylvania Railroad met it at New Boston Junction from 1886. The ICC valuation lists a Lehigh & Mahanoy line "Laurel Junction to New Boston Junction, 1866" of 5.45 miles, close to the length mapped here, so 1866 is given as the opening year; that identification is not confirmed. The 1893 USGS sheet labels the line near Morea "Lehigh Valley Railroad". It is abandoned; the year has not been found yet.',
    [ICC_LV, HEY8], ['usgs-mahanoy-1893-62k'], 80,
    OLD + ' The southwest half follows the drawn line closely; near New Boston Junction the match is looser.', 'lv')

# Reading: Shenandoah to Lost Creek
sl = X.path(ANY, (-76.188, 40.824), (-76.268, 40.799))
keep = [p for p in sl if p[0] >= -76.25]
rail_km = sum(km(X.verts(w)) for w in X.ways_of(keep, ANY) if X.ways[w]['tags']['railway'] == 'rail')
add('reading-shenandoah-lost-creek', 'Reading: Shenandoah to William Penn and Lost Creek', keep, ANY,
    ['Shenandoah', 'William Penn', 'Lost Creek'],
    [{'railroad': 'reading', 'from': None, 'to': None, 'note': 'Builder and opening year not found yet.'}],
    None, 'abandoned' if rail_km < 0.2 * km(keep) else 'unknown',
    'A Reading line west from Shenandoah past William Penn and Lost Creek, drawn on the 1893 USGS sheet. Heydinger describes a "U-shaped Shenandoah Branch, 4.7 miles long, from the foot of the plane to Shenandoah", opened during 1863; this may be part of it, but that is not confirmed, so no opening year is given. Mapped only as far west as the edge of the 1893 Mahanoy sheet. Part of it near Shenandoah is still track in OpenStreetMap.',
    [HEY7], ['usgs-mahanoy-1893-62k'], 60, OLD + ' Clipped at 76.25 W, the edge of the 1893 Mahanoy sheet.', 'reading')

lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'Western Middle branches;', len(geo['features']), 'line features in data/lines.geojson')
