"""Stage 3: Southern field branches, from the saved OpenStreetMap extract.

Each was drawn over the 1891-1893 USGS 1:62,500 sheets and kept only where it follows a drawn railroad.
Junctions with other lines are recorded separately in data/junctions.json after being checked on the sheets.

    python -I tools/build_sf_branches.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, cut, tidy, km, pieces, dist  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-southern-2026-11-12.json'))
NY = lambda t: t.get('service') not in ('yard', 'siding', 'crossover', 'spur')
READING = X.sel(lambda t: t.get('old_railway_operator') == 'Reading' and NY(t))
SHEETS = json.load(open(os.path.join(ROOT, 'data', 'sheets.json'), encoding='utf8'))
TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
SHEETS['sheets']['usgs-lykens-1893-62k'] = {
    'title': 'USGS Lykens, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1893, 'scale': 62500,
    'url': TNM + 'PA_Lykens_170169_1893_62500_geo.tif',
    'georef': 'USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand.',
    'rms_m': None}
json.dump(SHEETS, open(os.path.join(ROOT, 'data', 'sheets.json'), 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
S = SHEETS['sheets']
TITLE = {'usgs-pottsville-1891-62k': 'USGS Pottsville, PA 1:62,500 quadrangle, 1891 edition (surveyed 1889)',
         'usgs-pine-grove-1892-62k': 'USGS Pine Grove, PA 1:62,500 quadrangle, 1892',
         'usgs-hazleton-1893-62k': 'USGS Hazleton, PA 1:62,500 quadrangle, 1893 edition (surveyed 1889)',
         'usgs-lykens-1893-62k': 'USGS Lykens, PA 1:62,500 quadrangle, 1893'}
src = lambda s: {'title': TITLE[s], 'url': S[s]['url'], 'sheet': s}
ICC_PR = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 32, Philadelphia and Reading Railway (corporate history and development tables, as transcribed by WikiProject Trains)',
          'url': 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/Philadelphia_and_Reading_Railway'}
HEY = 'https://thehopkinthomasproject.com/TheHopkinThomasProject/CoalFireIronSteel/Appendices/HeydingerSegments/'
HEY_T = 'Earl J. Heydinger, "Railroads of the First and Second Anthracite Coal Fields of Pennsylvania", Railway & Locomotive Historical Society Bulletin '
HEY4 = {'title': HEY_T + '107, pp. 28-32 (Mine Hill & Schuylkill Haven)', 'url': HEY + 'HeydingerSeg4.htm'}
HEY9 = {'title': HEY_T + '110, pp. 59-62 (Lehigh Coal & Navigation railroads)', 'url': HEY + 'HeydingerSeg9.htm'}
WP_LT = {'title': 'Wikipedia, "Lebanon and Tremont Branch" (used for the later history and cut-backs; not yet checked against a primary source)',
         'url': 'https://en.wikipedia.org/wiki/Lebanon_and_Tremont_Branch'}
WP_NV = {'title': 'Wikipedia, "Nesquehoning Valley Railroad" (lead only)', 'url': 'https://en.wikipedia.org/wiki/Nesquehoning_Valley_Railroad'}
OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-12',
           'url': 'https://www.openstreetmap.org/copyright'}
OLD = 'OpenStreetMap geometry. Checked against the 1:62,500 sheet, where it follows the drawn railroad; not yet checked on a 1:24,000 sheet.'
FEATURES = []


def add(fid, name, pts, cands, towns, owners, opened, status, history, sources, checked, acc, note, principal, abandoned=None):
    ways = X.ways_of(pts, cands)
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': 'branch', 'field': 'Southern', 'towns': towns, 'owners': owners,
        'principal': principal, 'opened': opened, 'abandoned': abandoned, 'status': status, 'gauge_in': None,
        'collieries': [], 'history': history, 'sources': [OSM_SRC] + [src(s) for s in checked] + sources,
        'located': {'method': 'osm', 'osm': ['way/%d' % w for w in ways], 'checked': checked, 'accuracy_m': acc, 'note': note}
    }, 'geometry': {'type': 'LineString', 'coordinates': tidy(pts)}})
    print('%-42s %5.1f km  %2d OSM ways' % (fid, km(pts), len(ways)))


def rail_share(pts, cands):
    ws = X.ways_of(pts, cands)
    tot = sum(km(X.verts(w)) for w in ws) or 1
    return sum(km(X.verts(w)) for w in ws if X.ways[w]['tags']['railway'] == 'rail') / tot


# Schuylkill & Susquehanna: Auburn west through Pine Grove
ss = X.path([w for w in READING if X.ways[w]['tags']['railway'] != 'rail'], (-76.087, 40.595), (-76.495, 40.544))
add('reading-schuylkill-susquehanna-auburn-pine-grove', 'Reading: Schuylkill & Susquehanna Branch, Auburn to Pine Grove and west', ss, READING,
    ['Auburn', 'Summit Station', 'Pine Grove', 'Outwood'],
    [{'railroad': 'coal-co', 'from': 1854, 'to': 1859, 'note': 'Built by the Dauphin & Susquehanna Coal Company, 1850-1854, as part of its 53-mile line from Auburn to Rockville.'},
     {'railroad': 'shortline', 'from': 1859, 'to': 1861, 'note': 'Schuylkill & Susquehanna Railroad, which bought the line on April 1, 1859.'},
     {'railroad': 'reading', 'from': 1861, 'to': None, 'note': 'Operated by the Philadelphia & Reading under lease from August 16, 1861; the company was merged into the Reading on June 22, 1872. When the line was given up has not been found yet.'}],
    1854, 'abandoned',
    'The Dauphin & Susquehanna Coal Company built a 53-mile railroad from Auburn, on the Reading, west through Pine Grove and Rausch Gap to the Susquehanna at Rockville in 1850-1854 (the ICC valuation dates "Rausch\'s Gap to Auburn" to 1853-1854). It passed to the Schuylkill & Susquehanna Railroad in 1859 and to the Reading in 1861. The 1891-1892 USGS sheets label it "Schuylkill and Susquehanna Branch of Philadelphia and Reading Railroad". It is abandoned; the year has not been found yet. Mapped only as far west as the edge of the 1892 Pine Grove sheet.',
    [ICC_PR], ['usgs-pottsville-1891-62k', 'usgs-pine-grove-1892-62k'], 60, OLD, 'reading')

# Swatara Railroad / Brookside Branch: Tremont west through Good Spring to Brookside
sw_ids = [w for w in X.sel(NY) if 'Williams Valley' not in X.ways[w]['tags'].get('name', '')]
sw = X.path(sw_ids, (-76.3885, 40.6269), (-76.5709, 40.5950))
# split where today's track ends (Good Spring) from the part taken up
ws = X.ways_of(sw, sw_ids)
idx = max(i for i, q in enumerate(sw) if any(q in set(X.verts(w)) for w in ws if X.ways[w]['tags']['railway'] == 'rail'))
active, gone = sw[:idx + 1], sw[idx:]
SW = [{'railroad': 'shortline', 'from': 1851, 'to': 1862, 'note': 'Swatara Railroad, built Lorberry Junction to Williams Valley Junction (16.9 miles) in 1842-1851.'},
      {'railroad': 'reading', 'from': 1862, 'to': 1976, 'note': 'Leased to the Philadelphia & Reading from March 22, 1862; sold to the Reading-controlled Good Spring Railroad in 1863; Lebanon & Tremont Railroad from March 1871 and the Reading from May 8, 1871.'}]
SW_HIST = ('The Swatara Railroad built its line from Lorberry Junction through Tremont and up the valley past Donaldson and Good Spring to Williams Valley Junction (Brookside) between 1842 and 1851. The Reading leased it in 1862, and it became the Brookside Branch of the Lebanon & Tremont. The 1892 USGS sheet labels it "Brookside Branch" and "Good Spring Creek P&R RR". ')
add('reading-brookside-branch-tremont-good-spring', 'Reading: Brookside Branch, Tremont to Donaldson and Good Spring (Swatara Railroad)', active, sw_ids,
    ['Tremont', 'Donaldson', 'Good Spring'],
    SW + [{'railroad': 'conrail', 'from': 1976, 'to': 1990},
          {'railroad': 'rbmn', 'from': 1990, 'to': None, 'note': 'Sold by Conrail in 1990 to the Reading Blue Mountain & Northern (Wikipedia, Lebanon and Tremont Branch).'}],
    1851, 'active' if rail_share(active, sw_ids) > 0.8 else 'unknown',
    SW_HIST + 'This part is still track today, under the Reading Blue Mountain & Northern.',
    [ICC_PR, WP_LT], ['usgs-pine-grove-1892-62k'], 15,
    "OpenStreetMap geometry; follows the line drawn on the 1892 sheet. Split where today's track ends.", 'reading')
add('reading-brookside-branch-good-spring-brookside', 'Reading: Brookside Branch, Good Spring to Brookside (Swatara Railroad)', gone, sw_ids,
    ['Good Spring', 'Keffers', 'Brookside'],
    SW + [{'railroad': 'conrail', 'from': 1976, 'to': None}],
    1851, 'abandoned',
    SW_HIST + 'Wikipedia (Lebanon and Tremont Branch) says the line was cut back from Brookside to Keffers in 1971 and to Good Spring by 1973; since the split point here has not been matched to those places exactly, no abandonment year is set.',
    [ICC_PR, WP_LT], ['usgs-pine-grove-1892-62k', 'usgs-lykens-1893-62k'], 60, OLD, 'reading')

# Mount Eagle Branch
me_ids = X.sel(lambda t: 'Mount Eagle' in t.get('name', '') and NY(t))
add('reading-mount-eagle-branch', 'Reading: Mount Eagle Branch, Tremont toward Rausch Creek',
    X.path(me_ids, (-76.388, 40.626), (-76.431, 40.618)), me_ids, ['Tremont'],
    [{'railroad': 'shortline', 'from': None, 'to': 1862, 'note': 'Mount Eagle Railroad (incorporated 1856).'},
     {'railroad': 'reading', 'from': 1862, 'to': None, 'note': 'Merged into the Mine Hill & Schuylkill Haven in 1862, leased with it to the Philadelphia & Reading in 1864. When it was given up has not been found yet.'}],
    None, 'abandoned',
    'The Mount Eagle Railroad, incorporated in 1856, extended west from Tremont; the Mine Hill & Schuylkill Haven merged with it during 1862. Its opening year has not been found yet. The 1892 USGS sheet labels it "Mount Eagle Branch P&R RR". It is abandoned; the year has not been found yet.',
    [HEY4], ['usgs-pine-grove-1892-62k'], 60, OLD, 'reading')

# Middle Creek line
mc_ids = X.sel(lambda t: t.get('old_railway_operator') == 'Reading' and NY(t))
add('reading-middle-creek-branch', 'Reading: Middle Creek Branch, Swatara to Middle Creek',
    X.path(mc_ids, (-76.332, 40.639), (-76.374, 40.648)), mc_ids, ['Swatara', 'Newtown', 'Middle Creek'],
    [{'railroad': 'reading', 'from': None, 'to': None, 'note': 'Builder and dates not found yet.'}],
    None, 'abandoned',
    'A line up Middle Creek from the Tremont Extension near Swatara to the Middle Creek mines, drawn on the 1892 USGS sheet and named the Middle Creek Branch in OpenStreetMap. Its builder and dates have not been found yet. It is abandoned; the year has not been found yet.',
    [], ['usgs-pine-grove-1892-62k'], 60, OLD, 'reading')

# Panther Creek: CNJ Tunnel Branch
lne = X.sel(lambda t: t.get('old_railway_operator') == 'L&NE' and NY(t))
tb = X.path(X.sel(NY), (-75.970, 40.797), (-75.868, 40.839))
add('cnj-tunnel-branch-tamaqua-lansford', 'Central of New Jersey: Tunnel Branch, Tamaqua to Coaldale and Lansford (Panther Creek)', tb, X.sel(NY),
    ['Tamaqua', 'Coaldale', 'Lansford'],
    [{'railroad': 'cnj', 'from': 1872, 'to': None, 'note': 'Lehigh Coal & Navigation property worked by the Central Railroad of New Jersey under its 1871 lease of the Lehigh & Susquehanna. The Lehigh & New England had trackage rights from Tamaqua to Hauto from 1912, and OpenStreetMap tags the line as L&NE. Later owners are not established.'}],
    1872, 'unknown',
    'The Lehigh Coal & Navigation Company drove the Hauto Tunnel, 3,800 feet, from the Nesquehoning valley into the Panther Creek valley so locomotives could reach the Lansford and Coaldale mines instead of the old gravity railroad; the headings met on September 15, 1871 and the first train passed on February 1, 1872. Heydinger lists the "5.2-mile Tunnel Branch, Hauto to Greenwood, near Tamaqua" among the Lehigh & Susquehanna\'s coal branches by 1895, which matches this line. The 1893 USGS sheet draws it up Panther Creek past Coaldale and Lansford. The tunnel itself is not mapped yet. Parts are still track or out of service today; its present status has not been sorted out.',
    [HEY9, WP_NV], ['usgs-hazleton-1893-62k'], 60, OLD, 'cnj')

lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'Southern branches;', len(geo['features']), 'line features')
