"""Builds the Northern field main-line features from the saved OpenStreetMap extract.

Every line was drawn over the 1892-1894 USGS 1:62,500 sheets (and the 1928 Ariel sheet for the Erie east of
Dunmore) and checked by eye. Lines are clipped to the sheets they were checked against. Where OpenStreetMap
only has a line in pieces, the gaps are left empty. Dates and owners come from the sources on each feature.

    python -I tools/build_nf_mainlines.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, cut, tidy, km, pieces, dist  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-northern-2026-11-13.json'))
NY = lambda t: t.get('service') not in ('yard', 'siding', 'crossover', 'spur')
RAIL = X.sel(lambda t: t['railway'] == 'rail' and NY(t))
OP = lambda *o: X.sel(lambda t: t.get('old_railway_operator') in o and NY(t))
DLW = OP('DL&W', 'Delaware, Lackawanna, and Western Railroad', 'Delaware, Lackawanna and Western Railroad')
DH = OP('D&H', 'Delaware and Hudson Railway')

# ---- map sheets ------------------------------------------------------------------------------
SHEETS_PATH = os.path.join(ROOT, 'data', 'sheets.json')
SHEETS_FILE = json.load(open(SHEETS_PATH, encoding='utf8'))
SHEETS = SHEETS_FILE['sheets']
TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
GEOREF = 'USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand.'
NEW = {
    'usgs-wilkes-barre-1894-62k': ('Wilkes-Barre', 1894, 'PA_Wilkes-Barre_170098_1894_62500_geo.tif'),
    'usgs-pittston-1893-62k': ('Pittston', 1893, 'PA_Pittston_169953_1893_62500_geo.tif'),
    'usgs-scranton-1893-62k': ('Scranton', 1893, 'PA_Scranton_462065_1893_62500_geo.tif'),
    'usgs-dundaff-1892-62k': ('Dundaff', 1892, 'PA_Dundaff_167741_1892_62500_geo.tif'),
    'usgs-shickshinny-1894-62k': ('Shickshinny', 1894, 'PA_Shickshinny_170012_1894_62500_geo.tif'),
    'usgs-ariel-1928-62k': ('Ariel', 1928, 'PA_Ariel_168017_1928_62500_geo.tif'),
}
for k, (name, year, f) in NEW.items():
    SHEETS[k] = {'title': 'USGS %s, PA quadrangle' % name, 'publisher': 'U.S. Geological Survey', 'year': year,
                 'scale': 62500, 'url': TNM + f, 'georef': GEOREF, 'rms_m': None}


def sheet_src(sid):
    s = SHEETS[sid]
    return {'title': '%s 1:62,500 quadrangle, %d' % (s['title'].replace(' quadrangle', ''), s['year']), 'url': s['url'], 'sheet': sid}


# ---- written sources -------------------------------------------------------------------------
WPT = 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/'
ICC = lambda co, vol: {'title': 'Interstate Commerce Commission, Valuation Reports, %s (as transcribed by WikiProject Trains)' % co,
                       'url': WPT + co.replace(' ', '_').replace(',', '%2C')}
ICC_DLW = ICC('Delaware, Lackawanna and Western Railroad', None)
ICC_LV = ICC('Lehigh Valley Railroad', None)
ICC_PRR = ICC('Pennsylvania Railroad', None)
WP = lambda page, use: {'title': 'Wikipedia, "%s" (%s; not yet checked against a primary source)' % (page.replace('_', ' '), use),
                        'url': 'https://en.wikipedia.org/wiki/' + page}
WP_DLW = WP('Delaware,_Lackawanna_and_Western_Railroad', 'used for opening dates and later owners')
WP_LB = WP('Lackawanna_and_Bloomsburg_Railroad', 'used for the 1856 start of operation and the 1873 takeover')
WP_DH = WP('Delaware_and_Hudson_Railway', 'used for the dates of the line west of Carbondale')
WP_DHG = WP('Delaware_and_Hudson_Gravity_Railroad', 'used for the dates of the Carbondale-Scranton line')
WP_AP = WP('Ashley_Planes', 'used for the construction and the 1948 end of use')
WP_LS = WP('Lehigh_and_Susquehanna_Railroad', 'used for the charter, the 1871 CNJ lease and the 1976 transfer')
HEY9 = {'title': 'Earl J. Heydinger, "Railroads of the First and Second Anthracite Coal Fields of Pennsylvania", Railway & Locomotive Historical Society Bulletin 110, pp. 59-62 (Lehigh & Susquehanna)',
        'url': 'https://thehopkinthomasproject.com/TheHopkinThomasProject/CoalFireIronSteel/Appendices/HeydingerSegments/HeydingerSeg9.htm'}
OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-13',
           'url': 'https://www.openstreetmap.org/copyright'}
PENNDOT = {'title': 'PennDOT open data, rail lines layer (operator and line name today), downloaded 2026-11-13',
           'url': 'https://gis.penndot.pa.gov/arcgis/rest/services/opendata/raillines/MapServer/0'}

ACTIVE = "OpenStreetMap geometry (drawn from current imagery); it follows PennDOT's rail layer and the railroad drawn on the old USGS sheet."
OLD = ('OpenStreetMap geometry for an abandoned line. Checked against the 1:62,500 sheet, where it follows the drawn railroad; '
       'not yet checked on a 1:24,000 sheet. Gaps in OpenStreetMap are left empty.')
FEATURES = []


def clip(pts, keep):
    """Keeps the runs of a route whose points satisfy keep(lon, lat) (used to stay inside the checked sheets)."""
    out, cur = [], []
    for p in pts:
        if keep(*p):
            cur.append(p)
        else:
            if len(cur) > 1:
                out.append(cur)
            cur = []
    if len(cur) > 1:
        out.append(cur)
    return out


def add(fid, name, kind, parts, candidates, towns, owners, opened, status, history, sources, checked, accuracy, note,
        principal, field='Northern', abandoned=None):
    if parts and isinstance(parts[0], tuple):
        parts = [parts]
    ways = []
    for p in parts:
        for w in X.ways_of(p, candidates):
            if w not in ways:
                ways.append(w)
    geom = ({'type': 'LineString', 'coordinates': tidy(parts[0])} if len(parts) == 1 else
            {'type': 'MultiLineString', 'coordinates': [tidy(p) for p in parts]})
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': kind, 'field': field, 'towns': towns, 'owners': owners, 'principal': principal,
        'opened': opened, 'abandoned': abandoned, 'status': status, 'gauge_in': None, 'collieries': [], 'history': history,
        'sources': [OSM_SRC] + [sheet_src(s) for s in checked] + sources,
        'located': {'method': 'osm', 'osm': ['way/%d' % w for w in ways], 'checked': checked, 'accuracy_m': accuracy, 'note': note}
    }, 'geometry': geom})
    print('%-40s %5.1f km  %2d OSM ways  %d part(s)' % (fid, sum(km(p) for p in parts), len(ways), len(parts)))


SCRANTON = (-75.6725, 41.4444)

# ---- Delaware, Lackawanna & Western ----------------------------------------------------------
DLW_LATER = [{'railroad': 'el', 'from': 1960, 'to': 1976, 'note': 'The DL&W merged with the Erie on October 17, 1960.'},
             {'railroad': 'conrail', 'from': 1976, 'to': None}]
north = X.path(DLW, SCRANTON, (-75.7769, 41.6213))
add('dlw-scranton-clarks-summit-dalton', "Lackawanna: Scranton to Clarks Summit and Dalton (Liggett's Gap line)", 'main',
    clip(north, lambda lon, lat: lon >= -75.75), DLW, ['Scranton', 'Clarks Summit', 'Dalton'],
    [{'railroad': 'shortline', 'from': 1851, 'to': 1853, 'note': "Liggett's Gap Railroad (chartered 1849), renamed Lackawanna & Western on April 14, 1851."},
     {'railroad': 'dlw', 'from': 1853, 'to': 1960, 'note': 'Consolidated into the Delaware, Lackawanna & Western on March 11, 1853.'}] + DLW_LATER[:1] +
    [{'railroad': 'conrail', 'from': 1976, 'to': 1980},
     {'railroad': 'dh', 'from': 1980, 'to': 2014, 'note': 'Sold by Conrail to the Delaware & Hudson (Wikipedia gives both 1979 and 1980); the D&H was owned by Canadian Pacific from 1991.'},
     {'railroad': 'ns', 'from': 2014, 'to': None, 'note': 'Bought by Norfolk Southern from Canadian Pacific in 2014.'}],
    1851, 'active',
    "The DL&W's oldest line: the Liggett's Gap Railroad, renamed the Lackawanna & Western, opened on December 20, 1851 north from Scranton to Great Bend, built to six-foot broad gauge like the Erie (the whole system was re-gauged to standard gauge on March 15, 1876). The 1893 and 1892 USGS sheets label it \"Delaware Lackawanna and Western\". North of Clarks Summit the 1912-1915 Nicholson cutoff later replaced the old line; this feature follows today's track and is mapped only as far as the edge of the checked sheets. It is in service today as Norfolk Southern's Sunbury Line.",
    [WP_DLW, PENNDOT], ['usgs-scranton-1893-62k', 'usgs-dundaff-1892-62k'], 10,
    ACTIVE + ' Clipped at 75.75 W, the edge of the checked sheets.', 'dlw')

pocono = X.path(DLW + RAIL, SCRANTON, (-75.4304, 41.1850))
add('dlw-scranton-moscow-pocono', 'Lackawanna: Scranton to Moscow and the Pocono summit (Southern Division)', 'main',
    clip(pocono, lambda lon, lat: lat >= 41.25), DLW + RAIL, ['Scranton', 'Nay Aug', 'Moscow', 'Elmhurst'],
    [{'railroad': 'dlw', 'from': 1856, 'to': 1960, 'note': "Built by the DL&W as the Delaware & Cobb's Gap line, its Southern Division."}] + DLW_LATER[:1] +
    [{'railroad': 'conrail', 'from': 1976, 'to': 1999},
     {'railroad': 'shortline', 'from': 1999, 'to': None, 'note': 'Owned by the Pennsylvania Northeast Regional Railroad Authority and run by the Delaware-Lackawanna Railroad and Steamtown National Historic Site (Wikipedia; operator also from PennDOT).'}],
    1856, 'active',
    "The DL&W's line east from Scranton over the Poconos to the Delaware River, which opened on May 27, 1856 and carried Lackawanna coal toward New York. Hurricane Diane's floods in August 1955 cut the railroad in 88 places. Conrail ended through freight here in 1979. The 1893 USGS sheet labels it \"Delaware Lackawanna & Western\". It is in service today for freight and Steamtown excursions. Mapped only as far south as 41.25 N, the edge of the checked sheets.",
    [WP_DLW, PENNDOT], ['usgs-scranton-1893-62k', 'usgs-ariel-1928-62k'], 10, ACTIVE + ' Clipped at 41.25 N.', 'dlw', field='Outlet')

LB = [{'railroad': 'shortline', 'from': None, 'to': 1873, 'note': 'Lackawanna & Bloomsburg Railroad (incorporated 1852).'},
      {'railroad': 'dlw', 'from': 1873, 'to': 1960, 'note': 'Taken over by the DL&W on June 17, 1873 and run as its Bloomsburg Division.'}] + DLW_LATER[:1]
dlw_pieces = sorted(pieces(X, DLW), key=km, reverse=True)
east_piece = [p for p in dlw_pieces if dist(p[0], (-75.9013, 41.2658)) < 0.05 or dist(p[-1], (-75.9013, 41.2658)) < 0.05][0]
add('dlw-bloomsburg-taylor-kingston', 'Lackawanna: Bloomsburg Division, Taylor to Pittston and Kingston', 'main', east_piece, DLW,
    ['Taylor', 'Old Forge', 'Duryea', 'Pittston', 'West Pittston', 'Wyoming', 'Forty Fort', 'Kingston'],
    [dict(LB[0], **{'from': 1856})] + LB[1:] +
    [{'railroad': 'conrail', 'from': 1976, 'to': None},
     {'railroad': 'shortline', 'from': None, 'to': None, 'note': 'Today the Reading Blue Mountain & Northern runs Taylor to Duryea and the Luzerne & Susquehanna Railway (R.J. Corman) Duryea to Kingston (Wikipedia, as of 2018; OpenStreetMap agrees).'}],
    1856, 'active',
    'The Lackawanna & Bloomsburg Railroad built from Scranton to Kingston in 1854-1856 and began operating in 1856; it was extended down the Susquehanna to Northumberland. The DL&W took it over in 1873. The 1893 USGS sheet labels it "Bloomsburg Division, Delaware Lackawanna and Western Railroad". It is still in use, though parts near Kingston are out of service.',
    [ICC_DLW, WP_LB, WP_DLW, PENNDOT], ['usgs-pittston-1893-62k', 'usgs-scranton-1893-62k'], 15,
    'OpenStreetMap geometry; it follows the line drawn on the 1893 sheets. The east end is where the connected OpenStreetMap track ends at Taylor; the link into Scranton is not mapped yet.', 'dlw')

west_ids = X.sel(lambda t: t.get('old_railway_operator') in ('DL&W',) and 'Warrior' in t.get('name', '') and NY(t)) + \
    X.sel(lambda t: t.get('old_railway_operator') == 'DL&W' and t.get('name') == 'Bloomsburg Branch' and t['railway'] != 'rail' and NY(t))
west = [p for p in pieces(X, west_ids) if km(p) >= 1.0]
add('dlw-bloomsburg-kingston-shickshinny', 'Lackawanna: Bloomsburg Division, Kingston to Plymouth, Nanticoke and Shickshinny', 'main',
    [clip(p, lambda lon, lat: lon >= -76.25)[0] for p in west], west_ids,
    ['Kingston', 'Plymouth', 'Nanticoke', 'West Nanticoke', 'Hunlock Creek', 'Shickshinny'],
    LB + [{'railroad': 'conrail', 'from': 1976, 'to': None, 'note': 'When this part was given up has not been found yet.'}],
    None, 'abandoned',
    "The Lackawanna & Bloomsburg's line down the west bank of the Susquehanna from Kingston toward Northumberland. Its opening year has not been found yet (the company began operating in 1856 and reached Northumberland by the time the DL&W took it over in 1873). The 1894 USGS sheets label it \"Bloomsburg Division, Delaware Lackawanna & Western\". It is abandoned; OpenStreetMap names much of the grade the Susquehanna Warrior Trail, but that hasn't been confirmed from a trail source yet.",
    [ICC_DLW, WP_LB], ['usgs-wilkes-barre-1894-62k', 'usgs-shickshinny-1894-62k'], 60, OLD, 'dlw')

# ---- Delaware & Hudson ----------------------------------------------------------------------
dh = X.path(DH + RAIL, (-75.8320, 41.2735), (-75.5031, 41.5781))
_, dh_sv, dh_vc = cut(dh, (-75.6650, 41.4130), (-75.6045, 41.4676))
DH_OWN = lambda frm, note: [
    {'railroad': 'dh', 'from': frm, 'to': None, 'note': note + ' The Delaware & Hudson Canal Company became the Delaware & Hudson Company, owned by Canadian Pacific from 1991.'},
    {'railroad': 'shortline', 'from': None, 'to': None, 'note': 'Run today as the Carbondale Line by the Delaware-Lackawanna Railroad (operator from PennDOT and OpenStreetMap). When it changed hands has not been found yet.'}]
add('dh-scranton-olyphant', 'Delaware & Hudson: Scranton to Providence and Olyphant (Valley Junction)', 'main', dh_sv, DH + RAIL,
    ['Scranton', 'Providence', 'Throop', 'Olyphant'],
    DH_OWN(1863, 'Steam line built by the Delaware & Hudson Canal Company from its gravity railroad at Olyphant to new mines at Providence in 1860 and on to Scranton in 1863.'),
    1863, 'active',
    'The D&H reached its new Providence mines in 1860 and extended to a terminal at Vine Street in Scranton in 1863, where it built a station and offices. Passenger service west of Carbondale began in 1860. The 1893 USGS sheet draws it up the Lackawanna valley. It is in service today as the Carbondale Line.',
    [WP_DHG, WP_DH, PENNDOT], ['usgs-scranton-1893-62k'], 10, ACTIVE, 'dh')
add('dh-olyphant-carbondale', 'Delaware & Hudson: Valley Junction (Olyphant) to Jessup, Archbald, Jermyn and Carbondale', 'main', dh_vc, DH + RAIL,
    ['Olyphant', 'Jessup', 'Archbald', 'Jermyn', 'Mayfield', 'Carbondale'],
    DH_OWN(1871, 'Built by the Delaware & Hudson Canal Company in 1871 to carry its steam line north from Valley Junction to Carbondale, parallel to its gravity railroad.'),
    1871, 'active',
    'The D&H gravity railroad had been pushed south from Carbondale to Archbald in 1848 and to Olyphant in 1858. In 1871 the steam line was extended north from Valley Junction at Olyphant to Carbondale, where it met the Jefferson Railroad and the Erie. The 1892-1893 USGS sheets label it "Delaware & Hudson Canal Co. R.R." It is in service today as the Carbondale Line.',
    [WP_DHG, WP_DH, PENNDOT], ['usgs-scranton-1893-62k', 'usgs-dundaff-1892-62k'], 10, ACTIVE, 'dh')

# ---- Lehigh & Susquehanna / Central of New Jersey ----------------------------------------------
LS_OWN = lambda frm, to, last: ([{'railroad': 'lcn', 'from': frm, 'to': 1871, 'note': 'Lehigh & Susquehanna Railroad of the Lehigh Coal & Navigation Company (chartered March 31, 1837).'},
                                  {'railroad': 'cnj', 'from': 1871, 'to': to, 'note': 'Leased to the Central Railroad of New Jersey on March 31, 1871; the Lehigh Valley took over the lease in 1972.'}] + last)
add('cnj-ashley-planes', 'Central of New Jersey: Ashley Planes (Lehigh & Susquehanna)', 'plane',
    X.path([97077027], (-75.8991, 41.2063), (-75.8818, 41.1782)), [97077027], ['Ashley', 'Mountain Top'],
    LS_OWN(1840, 1948, []), 1840, 'abandoned',
    'Three cable-worked inclined planes that lifted Wyoming Valley coal more than 1,000 feet from Ashley over the mountain to Mountain Top, so it could run down to the Lehigh Canal at White Haven. They were built in 1837-1838 and the Lehigh & Susquehanna opened on July 1, 1840 (Heydinger; Wikipedia gives 1841 for completion). Like the Gordon and Mahanoy planes they used "barneys" pushing the cars on a continuous cable. They were used until 1948. The 1894 USGS sheet draws them below Mountain Top.',
    [HEY9, WP_AP, WP_LS], ['usgs-wilkes-barre-1894-62k'], 60, OLD, 'cnj', abandoned=1948)

cnj_main = sorted(pieces(X, OP('CNJ')), key=km, reverse=True)[0]
add('cnj-mountain-top-glen-summit', 'Central of New Jersey: Mountain Top to Penobscot and Glen Summit, toward White Haven (Lehigh & Susquehanna)', 'main',
    clip(cnj_main, lambda lon, lat: lat >= 41.0), OP('CNJ'), ['Mountain Top', 'Penobscot', 'Glen Summit'],
    LS_OWN(1840, 1972, [{'railroad': 'lv', 'from': 1972, 'to': 1976}, {'railroad': 'conrail', 'from': 1976, 'to': None},
                         {'railroad': 'rbmn', 'from': None, 'to': None, 'note': 'Reading Blue Mountain & Northern (operator from OpenStreetMap). When it took over has not been found yet.'}]),
    1840, 'active',
    "The Lehigh & Susquehanna's line from the head of the Ashley Planes over the mountain toward the Lehigh Canal at White Haven, opened on July 1, 1840 with an 1,800-foot tunnel north of White Haven. After the 1862 flood wrecked the upper Lehigh Canal, the L&S was extended down the Lehigh to Easton, and through trains ran from February 3, 1868. The 1894 USGS sheet labels it \"Lehigh & Susquehanna Division\". Whether today's track follows the 1840 line everywhere has not been checked. It is in service today under the Reading Blue Mountain & Northern.",
    [HEY9, WP_LS], ['usgs-wilkes-barre-1894-62k'], 10, ACTIVE, 'cnj')

ls_ext = [p for p in pieces(X, OP('CNJ')) if dist(p[0], (-75.8389, 41.2700)) < 0.05 or dist(p[-1], (-75.8389, 41.2700)) < 0.05][0]
add('cnj-plains-laflin', 'Central of New Jersey: Plains to Miners Mills and Laflin, toward Scranton (Lehigh & Susquehanna)', 'main', ls_ext, OP('CNJ'),
    ['Plains', 'Miners Mills', 'Laflin'],
    LS_OWN(1868, None, []), 1868, 'abandoned',
    "Part of the Lehigh & Susquehanna's extension north from Wilkes-Barre to Scranton. Scranton to Easton passenger and freight service began on February 3, 1868, so the line was open by then (the year given here). The Delaware & Hudson ran its own trains to Wilkes-Barre over the L&S from 1886. The 1893 USGS sheet labels it \"Lehigh and Susquehanna Division, Central Railroad of New Jersey\". This stretch is abandoned; the year has not been found yet.",
    [HEY9, WP_LS, WP_DH], ['usgs-pittston-1893-62k'], 60, OLD, 'cnj')

# ---- Lehigh Valley (Pennsylvania & New York) ---------------------------------------------------
lv = X.path(OP('LV') + RAIL, (-75.8457, 41.2161), (-76.1471, 41.6413))
lv_n = cut(lv, (-75.8016, 41.3660))[1]
add('lv-pittston-falls', 'Lehigh Valley: Pittston up the Susquehanna to Ransom and Falls (Pennsylvania & New York)', 'main',
    clip(lv_n, lambda lon, lat: lat <= 41.5 and lon >= -76.0), OP('LV') + RAIL, ['Pittston', 'Ransom', 'Falls', 'Mill City'],
    [{'railroad': 'shortline', 'from': None, 'to': 1888, 'note': 'Pennsylvania & New York Canal & Railroad Company.'},
     {'railroad': 'lv', 'from': 1888, 'to': 1976, 'note': 'Leased to the Lehigh Valley for 99 years from December 1, 1888 (ICC valuation).'},
     {'railroad': 'conrail', 'from': 1976, 'to': None},
     {'railroad': 'rbmn', 'from': None, 'to': None, 'note': 'Reading Blue Mountain & Northern (operator from OpenStreetMap). When it took over has not been found yet.'}],
    None, 'active',
    "The Lehigh Valley's line north from the Wyoming Valley up the North Branch of the Susquehanna toward Towanda and New York State, built by the Pennsylvania & New York Canal & Railroad and leased to the Lehigh Valley in 1888. Its opening year has not been found yet. The 1893 USGS sheet labels it \"Lehigh Valley Railroad\". It is in service today as the Reading Blue Mountain & Northern's Susquehanna Branch. Mapped only as far as the edge of the 1893 Pittston sheet.",
    [ICC_LV, PENNDOT], ['usgs-pittston-1893-62k'], 10, ACTIVE + ' Clipped at the edge of the 1893 Pittston sheet.', 'lv')

# ---- Pennsylvania (North & West Branch) --------------------------------------------------------
prr = sorted(pieces(X, OP('PRR')), key=km, reverse=True)[0]
add('prr-wilkes-barre-nanticoke-shickshinny', 'Pennsylvania: Wilkes-Barre to Nanticoke and Shickshinny (North & West Branch)', 'main',
    clip(prr, lambda lon, lat: lon >= -76.25 and lat >= 41.0), OP('PRR'), ['Wilkes-Barre', 'Hanover', 'Nanticoke', 'Shickshinny'],
    [{'railroad': 'prr', 'from': 1882, 'to': 1968, 'note': 'North & West Branch Railway (reorganized August 10, 1881 from the North & West Branch Railroad), controlled by the Pennsylvania Railroad through its stock; Schuylkill & Juniata Railroad from June 1, 1900; merged into the PRR April 1, 1902.'},
     {'railroad': 'pc', 'from': 1968, 'to': 1976}, {'railroad': 'conrail', 'from': 1976, 'to': None},
     {'railroad': 'ns', 'from': None, 'to': None, 'note': 'Norfolk Southern (operator from PennDOT); presumably since the 1999 division of Conrail, not yet sourced for this line.'}],
    1882, 'active',
    "The North & West Branch Railroad began a line from Catawissa Junction up the Susquehanna to Wilkes-Barre in 1880; after foreclosure it was finished by the reorganized North & West Branch Railway, and the ICC valuation dates the 43.13-mile line to 1880-1882, with its original section put in operation in 1882. It gave the Pennsylvania Railroad its own way into the Wyoming Valley. The 1894 USGS sheets label it \"Sunbury & Wilkes-Barre Division, Pennsylvania R.R.\" It is in service today as Norfolk Southern's Sunbury Line.",
    [ICC_PRR, PENNDOT], ['usgs-wilkes-barre-1894-62k', 'usgs-shickshinny-1894-62k'], 10,
    ACTIVE + ' Clipped at the edge of the 1894 Shickshinny sheet.', 'prr')

# ---- write -----------------------------------------------------------------------------------
lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(SHEETS_FILE, open(SHEETS_PATH, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'Northern field features;', len(geo['features']), 'line features in data/lines.geojson')
