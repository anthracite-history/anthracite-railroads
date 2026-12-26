"""Builds the Southern field main-line features from the saved OpenStreetMap extract.

Every line was drawn over the 1890s USGS 1:62,500 sheets and checked by eye before being accepted.
Dates and owners come from the sources listed on each feature, not from OpenStreetMap.
Where OpenStreetMap has gaps in a line, the line is a MultiLineString and the gaps are left empty.

    python -I tools/build_sf_mainlines.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, cut, tidy, km  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-southern-2026-11-12.json'))
NOT_YARD = lambda t: t.get('service') not in ('yard', 'siding', 'crossover')
RAIL = X.sel(lambda t: t['railway'] == 'rail' and NOT_YARD(t))
READING = X.sel(lambda t: t.get('old_railway_operator') == 'Reading' and NOT_YARD(t))
ANY = X.sel(NOT_YARD)

# ---- map sheets ------------------------------------------------------------------------------
SHEETS_PATH = os.path.join(ROOT, 'data', 'sheets.json')
SHEETS_FILE = json.load(open(SHEETS_PATH, encoding='utf8'))
SHEETS = SHEETS_FILE['sheets']
TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
GEOREF = 'USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand.'
NEW = {
    'usgs-pottsville-1891-62k': ('USGS Pottsville, PA quadrangle (surveyed 1889)', 1891, 'PA_Pottsville_169963_1891_62500_geo.tif',
                                 'USGS Pottsville, PA 1:62,500 quadrangle, 1891 edition (surveyed 1889)'),
    'usgs-hazleton-1893-62k': ('USGS Hazleton, PA quadrangle (surveyed 1889)', 1893, 'PA_Hazleton_167855_1893_62500_geo.tif',
                               'USGS Hazleton, PA 1:62,500 quadrangle, 1893 edition (surveyed 1889)'),
    'usgs-hamburg-1909-62k': ('USGS Hamburg, PA quadrangle', 1909, 'PA_Hamburg_170710_1909_62500_geo.tif',
                              'USGS Hamburg, PA 1:62,500 quadrangle, 1909'),
    'usgs-mauch-chunk-1922-62k': ('USGS Mauch Chunk, PA quadrangle', 1922, 'PA_Mauch%20Chunk_171125_1922_62500_geo.tif',
                                  'USGS Mauch Chunk, PA 1:62,500 quadrangle, 1922'),
}
TITLE = {k: v[3] for k, v in NEW.items()}
TITLE['usgs-pine-grove-1892-62k'] = 'USGS Pine Grove, PA 1:62,500 quadrangle, 1892'
TITLE['usgs-mahanoy-1893-62k'] = 'USGS Mahanoy, PA 1:62,500 quadrangle, 1893'
for k, (title, year, f, _) in NEW.items():
    SHEETS[k] = {'title': title, 'publisher': 'U.S. Geological Survey', 'year': year, 'scale': 62500,
                 'url': TNM + f, 'georef': GEOREF, 'rms_m': None}


def sheet_src(sid):
    return {'title': TITLE[sid], 'url': SHEETS[sid]['url'], 'sheet': sid}


# ---- written sources -------------------------------------------------------------------------
HEY = 'https://thehopkinthomasproject.com/TheHopkinThomasProject/CoalFireIronSteel/Appendices/HeydingerSegments/'
HEY_T = 'Earl J. Heydinger, "Railroads of the First and Second Anthracite Coal Fields of Pennsylvania", Railway & Locomotive Historical Society Bulletin '
HEY2 = {'title': HEY_T + '106, pp. 33-36 (Schuylkill Navigation; Mt. Carbon & Port Carbon)', 'url': HEY + 'HeydingerSeg2.htm'}
HEY3 = {'title': HEY_T + '106, pp. 37-39 (Mill Creek; Schuylkill Valley)', 'url': HEY + 'HeydingerSeg3.htm'}
HEY4 = {'title': HEY_T + '107, pp. 28-32 (Mine Hill & Schuylkill Haven)', 'url': HEY + 'HeydingerSeg4.htm'}
HEY6 = {'title': HEY_T + '108, pp. 19-28 (Little Schuylkill; East Mahanoy; Catawissa)', 'url': HEY + 'HeydingerSeg6.htm'}
HEY8 = {'title': HEY_T + '109, pp. 18-29 (Lehigh Valley and Pennsylvania lines)', 'url': HEY + 'HeydingerSeg8.htm'}
HEY9 = {'title': HEY_T + '110, pp. 59-62 (Lehigh Coal & Navigation railroads)', 'url': HEY + 'HeydingerSeg9.htm'}
OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-12',
           'url': 'https://www.openstreetmap.org/copyright'}
PENNDOT = {'title': 'PennDOT open data, rail lines layer (operator and line name today), downloaded 2026-11-12',
           'url': 'https://gis.penndot.pa.gov/arcgis/rest/services/opendata/raillines/MapServer/0'}
ICC_PRR = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 22, Pennsylvania Railroad (development tables, as transcribed by WikiProject Trains)',
           'url': 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/Pennsylvania_Railroad'}
ICC_PR = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 32, Philadelphia and Reading Railway (corporate history tables, as transcribed by WikiProject Trains)',
          'url': 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/Philadelphia_and_Reading_Railway'}
WP = lambda page, use: {'title': 'Wikipedia, "%s" (%s; not yet checked against a primary source)' % (page.replace('_', ' '), use),
                        'url': 'https://en.wikipedia.org/wiki/' + page}
WP_RBMN = WP('Reading_Blue_Mountain_and_Northern_Railroad', "used only for the 1990 purchase of Conrail's lines")
WP_RDG = WP('Reading_Company', 'used only for the April 1, 1976 transfer to Conrail')
WP_LT = WP('Lebanon_and_Tremont_Branch', 'used for the corporate history and the abandonment dates')
WP_SB = WP('Mauch_Chunk_Switchback_Railway', 'used for the gauge and the owners after 1872')
WP_SBR = WP('Schuylkill_Branch', 'used for the 1886 opening to Pottsville')
TRAIL_SB = {'title': 'Rails-to-Trails Conservancy, TrailLink: Switchback Railroad Trail (trail route and the 1977 conversion)',
            'url': 'https://www.traillink.com/trail/switchback-railroad-trail/'}

FEATURES = []


def add(fid, name, kind, parts, candidates, towns, owners, opened, status, history, sources, checked, accuracy, note,
        principal, abandoned=None, trail=None, gauge=None):
    if parts and isinstance(parts[0], tuple):
        parts = [parts]
    ways = []
    for p in parts:
        for w in X.ways_of(p, candidates):
            if w not in ways:
                ways.append(w)
    geom = ({'type': 'LineString', 'coordinates': tidy(parts[0])} if len(parts) == 1 else
            {'type': 'MultiLineString', 'coordinates': [tidy(p) for p in parts]})
    props = {'id': fid, 'name': name, 'kind': kind, 'field': 'Southern', 'towns': towns,
             'owners': owners, 'principal': principal, 'opened': opened, 'abandoned': abandoned, 'status': status,
             'gauge_in': gauge, 'collieries': [], 'history': history,
             'sources': [OSM_SRC] + [sheet_src(s) for s in checked] + sources,
             'located': {'method': 'osm', 'osm': ['way/%d' % w for w in ways], 'checked': checked,
                         'accuracy_m': accuracy, 'note': note}}
    if trail:
        props['trail'] = trail
    FEATURES.append({'type': 'Feature', 'properties': props, 'geometry': geom})
    print('%-44s %5.1f km  %2d OSM ways  %d part(s)' % (fid, sum(km(p) for p in parts), len(ways), len(parts)))


def chain(way_ids):
    """Joins ways in the order given into parts. Each way is turned to follow on from the previous one;
    a new part starts wherever two ways don't share a vertex (the gap is left empty)."""
    from osmlib import dist
    parts = []
    for i, wid in enumerate(way_ids):
        g = list(X.verts(wid))
        if i == 0 and len(way_ids) > 1:
            nxt = X.verts(way_ids[1])
            if min(dist(g[0], nxt[0]), dist(g[0], nxt[-1])) < min(dist(g[-1], nxt[0]), dist(g[-1], nxt[-1])):
                g.reverse()
        elif parts:
            end = parts[-1][-1]
            if dist(end, g[-1]) < dist(end, g[0]):
                g.reverse()
            if g[0] == end:
                parts[-1].extend(g[1:])
                continue
            print('    gap of %.0f m before way %d' % (dist(end, g[0]) * 1000, wid))
        parts.append(g)
    return parts


ACTIVE = ("OpenStreetMap geometry (drawn from current imagery); it follows PennDOT's rail layer and the railroad drawn "
          "on the old USGS sheet.")
OLD = ('OpenStreetMap geometry for an abandoned line. Checked against the 1:62,500 sheet, where it follows the drawn '
       'railroad; not yet checked on a 1:24,000 sheet.')
RBMN = {'railroad': 'rbmn', 'from': 1990, 'to': None,
        'note': 'Reading Blue Mountain & Northern (operator from PennDOT; 1990 is its purchase of Conrail\'s "Reading Cluster" as given by Wikipedia).'}


def reading_after(frm, note):
    return [{'railroad': 'reading', 'from': frm, 'to': 1976, 'note': note},
            {'railroad': 'conrail', 'from': 1976, 'to': 1990}, RBMN]


# ---- Reading main line: Port Clinton, Schuylkill Haven, Mount Carbon ---------------------------
PC, SH, PV = (-76.028, 40.580), (-76.1789, 40.6322), (-76.1864, 40.6725)
MAIN = ('Built by the Philadelphia & Reading Railroad as part of its main line from Philadelphia to the coal region. '
        'Heydinger dates the Reading to Mount Carbon and Schuylkill Haven in 1842: on May 17, 1842 a coal train left '
        'Schuylkill Haven at 4 a.m. for the new Port Richmond docks.')
add('reading-port-clinton-schuylkill-haven', 'Reading main line: Port Clinton to Schuylkill Haven', 'main',
    X.path(RAIL, PC, SH), RAIL, ['Port Clinton', 'Auburn', 'Landingville', 'Schuylkill Haven'],
    reading_after(1842, 'Philadelphia & Reading Railroad; Reading Company from 1924.'), 1842, 'active',
    MAIN + ' The 1891 USGS sheet labels the line along the river "Philadelphia and Reading Railroad". It is in service today as the Reading Blue Mountain & Northern\'s Pottsville Branch.',
    [HEY2, HEY4, PENNDOT, WP_RDG, WP_RBMN], ['usgs-pottsville-1891-62k'], 10, ACTIVE, 'reading')

add('reading-schuylkill-haven-mount-carbon', 'Reading main line: Schuylkill Haven to Mount Carbon (Pottsville)', 'main',
    X.path(RAIL, SH, PV), RAIL, ['Schuylkill Haven', 'Mount Carbon', 'Pottsville'],
    reading_after(1842, 'Philadelphia & Reading Railroad; Reading Company from 1924.'), 1842, 'active',
    MAIN + ' The Reading\'s arrival at Mount Carbon cut coal tolls $1.11 a ton below the 1841 canal rate. It is in service today as the Reading Blue Mountain & Northern\'s Pottsville Branch and Pottsville Industrial Track.',
    [HEY2, HEY4, PENNDOT, WP_RDG, WP_RBMN], ['usgs-pottsville-1891-62k'], 10, ACTIVE, 'reading')

# ---- Little Schuylkill -----------------------------------------------------------------------
TQ, EMJ = (-75.9668, 40.7904), (-76.0422, 40.8121)
LS = ('Little Schuylkill Navigation, Railroad & Coal Company (chartered 1826 as the Schuylkill East Branch Navigation; '
      'allowed to build a railroad instead of a canal in 1828).')
LS_RDG = ('The Philadelphia & Reading operated the Little Schuylkill from April 1, 1863 and took a 93-year lease on July 7, 1868; '
          'the ICC valuation lists a 999-year lease from Dec. 1, 1896.')
add('little-schuylkill-port-clinton-tamaqua', 'Little Schuylkill: Port Clinton to Tamaqua', 'main',
    X.path(RAIL, PC, TQ), RAIL, ['Port Clinton', 'New Ringgold', 'Reynolds', 'Tamaqua'],
    [{'railroad': 'shortline', 'from': 1831, 'to': 1863, 'note': LS}] + reading_after(1863, LS_RDG),
    1831, 'active',
    'One of the five pioneer Schuylkill railroads, built to standard gauge with Moncure Robinson as engineer. It opened with horses on November 18, 1831, when two pleasure cars and two burden cars left Port Clinton at 10 a.m. and reached Tamaqua shortly after one. Locomotives tried in 1833 proved too heavy for the wooden track; they returned for good in 1845, when T-rail went down and a bridge over the Schuylkill linked the line to the Reading. The 1891 and 1893 USGS sheets label it "Philadelphia and Reading Railroad". It is in service today as the Reading Blue Mountain & Northern\'s main line.',
    [HEY6, ICC_PR, PENNDOT, WP_RDG, WP_RBMN], ['usgs-pottsville-1891-62k', 'usgs-hamburg-1909-62k', 'usgs-hazleton-1893-62k'], 10, ACTIVE, 'reading')

add('little-schuylkill-tamaqua-east-mahanoy-jct', 'Little Schuylkill: Tamaqua to East Mahanoy Junction (Tamanend extension)', 'main',
    X.path(RAIL, TQ, EMJ), RAIL, ['Tamaqua', 'East Mahanoy Junction'],
    [{'railroad': 'shortline', 'from': 1854, 'to': 1863, 'note': LS}] + reading_after(1863, LS_RDG),
    1854, 'active',
    'The Little Schuylkill\'s extension north from Tamaqua, through a 900-foot tunnel, to a junction with the Catawissa, Williamsport & Erie at Tamanend. It was contracted in 1852 and opened in 1854; local historians date the first train through Tamaqua to July 4, 1854. East Mahanoy Junction, where the East Mahanoy Railroad turned off for the Mahanoy Valley, lies on this extension. It is in service today as part of the Reading Blue Mountain & Northern\'s main line.',
    [HEY6, PENNDOT, WP_RDG, WP_RBMN], ['usgs-hazleton-1893-62k', 'usgs-mahanoy-1893-62k'], 10, ACTIVE, 'reading')

# ---- Mine Hill & Schuylkill Haven ------------------------------------------------------------
MH_RDG = 'The Philadelphia & Reading leased the Mine Hill & Schuylkill Haven for 999 years on May 12, 1864 and took it over four days later.'
add('mine-hill-schuylkill-haven-minersville', 'Mine Hill & Schuylkill Haven: Schuylkill Haven to Cressona and Minersville', 'main',
    X.path(RAIL, SH, (-76.2538, 40.6943)), RAIL, ['Schuylkill Haven', 'Cressona', 'Minersville'],
    [{'railroad': 'shortline', 'from': 1831, 'to': 1864, 'note': 'Mine Hill & Schuylkill Haven Railroad (incorporated March 24, 1828).'}] + reading_after(1864, MH_RDG),
    1831, 'active',
    'By April 1831 the Mine Hill & Schuylkill Haven\'s heavy down track carried coal ten miles from above Mine Hill Gap, north of Minersville, to the Schuylkill Canal at Schuylkill Haven. Horses drew all the coal until 1847, when the line was rebuilt for locomotives; the old grade had followed the winding West Branch with many small curves and low stringer bridges, so today\'s track may not follow the 1831 line everywhere. Cressona was laid out for its engine houses and shops. The 1891 USGS sheet labels it "Mine Hill and Schuylkill Haven Railroad". It is in service today as the Reading Blue Mountain & Northern\'s Minersville Branch.',
    [HEY4, PENNDOT, WP_RDG, WP_RBMN], ['usgs-pottsville-1891-62k', 'usgs-pine-grove-1892-62k'], 10, ACTIVE, 'reading')

add('reading-tremont-extension', 'Reading: Tremont Extension, Minersville to Tremont', 'main',
    X.path(RAIL, (-76.3871, 40.6250), (-76.2362, 40.6679)), RAIL, ['Minersville', 'Llewellyn', 'Silverton', 'Tremont'],
    [{'railroad': 'reading', 'from': None, 'to': 1976, 'note': 'Labelled "Tremont Extension of Philadelphia and Reading Railroad" on the 1892 USGS sheet. Who built it, and when, has not been found yet.'},
     {'railroad': 'conrail', 'from': 1976, 'to': 1990}, RBMN],
    None, 'active',
    'The line up the Swatara Creek valley from Minersville to Tremont. The 1892 USGS sheet labels it "Tremont Extension of Philadelphia and Reading Railroad". The Mine Hill & Schuylkill Haven built a Swatara extension to Tremont in 1845-47, but whether this is that line or a later Reading line has not been worked out, so no opening year is given. It is in service today as the Reading Blue Mountain & Northern\'s Tremont Branch.',
    [HEY4, PENNDOT, WP_RBMN], ['usgs-pine-grove-1892-62k'], 10, ACTIVE, 'reading')

# ---- Lebanon & Tremont -----------------------------------------------------------------------
LORBERRY = (-76.4110, 40.5876)
lt_a, lt_b = cut(X.path(READING, (-76.3949, 40.5594), (-76.3885, 40.6269)), LORBERRY)
LT_RDG = 'Consolidated into the Lebanon & Tremont Railroad on March 25, 1871, and merged into the Philadelphia & Reading on May 8, 1871.'
LT_ABAND = ('Wikipedia (Lebanon and Tremont Branch) says the remaining track went to Conrail in 1976, that the Lorberry Junction to Pine Grove '
            'part was abandoned before 1978 and the rest of the Lebanon & Tremont before 1981; no exact year is set here.')
add('lebanon-tremont-pine-grove-lorberry', 'Lebanon & Tremont: North Pine Grove to Lorberry Junction', 'main', lt_a, READING,
    ['Pine Grove', 'Lorberry Junction'],
    [{'railroad': 'unknown', 'from': None, 'to': 1871, 'note': 'Built as the railroad of the Union Canal; owners before 1871 not established.'},
     {'railroad': 'reading', 'from': 1871, 'to': 1976, 'note': LT_RDG}, {'railroad': 'conrail', 'from': 1976, 'to': None}],
    None, 'abandoned',
    'The southern part of the Reading\'s Lebanon & Tremont Branch, from the Union Canal\'s old line at Pine Grove up Swatara Creek to Lorberry Junction, where the Lorberry Creek line came in. The 1892 USGS sheet labels it "Lebanon and Tremont Branch P&R RR". Its opening year has not been found. ' + LT_ABAND,
    [WP_LT], ['usgs-pine-grove-1892-62k'], 60, OLD, 'reading')
add('lebanon-tremont-lorberry-tremont', 'Lebanon & Tremont: Lorberry Junction to Tremont', 'main', lt_b, READING,
    ['Lorberry Junction', 'Tremont'],
    [{'railroad': 'shortline', 'from': None, 'to': 1863, 'note': 'Swatara Railroad.'},
     {'railroad': 'reading', 'from': 1863, 'to': 1976, 'note': 'The Reading transferred the Swatara Railroad\'s property to its Good Spring Railroad in 1863. ' + LT_RDG},
     {'railroad': 'conrail', 'from': 1976, 'to': None}],
    None, 'abandoned',
    'The northern part of the Lebanon & Tremont Branch, through the gap from Lorberry Junction to Tremont. It came from the Swatara Railroad, whose property the Reading passed to the Good Spring Railroad in 1863. The 1892 USGS sheet labels it "Lebanon & Tremont Branch P&R RR". ' + LT_ABAND,
    [WP_LT], ['usgs-pine-grove-1892-62k'], 60, OLD, 'reading')

# ---- Schuylkill Valley: Pottsville, Port Carbon, Middleport, Tuscarora, Tamaqua ----------------
PORT_CARBON, MIDDLEPORT, TUSCARORA = (-76.1675, 40.6965), (-76.0985, 40.7268), (-76.0388, 40.7629)
sv = X.path(READING + ANY, PV, (-75.9841, 40.7924))
sv_a, sv_b, sv_c, sv_d = cut(sv, PORT_CARBON, MIDDLEPORT, TUSCARORA)
SV = ('Schuylkill Valley Navigation & Railroad Company (incorporated 1827 as a navigation; a railroad from April 14, 1828). '
      'The Philadelphia & Reading bought an interest in 1843 and leased it for 999 years on July 25, 1861.')
add('reading-mount-carbon-port-carbon', 'Reading: Mount Carbon to Port Carbon (Mt. Carbon & Port Carbon Railroad)', 'main', sv_a, READING + ANY,
    ['Pottsville', 'Palo Alto', 'Port Carbon'],
    reading_after(1844, 'Mt. Carbon & Port Carbon Railroad (incorporated July 16, 1842), operated by the Philadelphia & Reading; leased to it for 50 years in 1860 and for 999 years from Sept. 30, 1909.'),
    1844, 'active',
    'The Reading\'s 2.5-mile link from Mount Carbon to the Mill Creek and Schuylkill Valley lines at Port Carbon. It was financed only in July 1844, and round-the-clock digging got a coal train over it by the November 30, 1844 charter deadline. A second track opened in 1848. It is in service today as part of the Reading Blue Mountain & Northern\'s Pottsville Industrial Track.',
    [HEY2, PENNDOT, WP_RDG, WP_RBMN], ['usgs-pottsville-1891-62k'], 10, ACTIVE, 'reading')
add('schuylkill-valley-port-carbon-middleport', 'Schuylkill Valley: Port Carbon to Middleport', 'main', sv_b, READING + ANY,
    ['Port Carbon', 'Cumbola', 'New Philadelphia', 'Middleport'],
    [{'railroad': 'shortline', 'from': 1830, 'to': 1861, 'note': SV}] + reading_after(1861, 'Leased to the Philadelphia & Reading on July 25, 1861.'),
    1830, 'active',
    'The Schuylkill Valley Navigation & Railroad was working in 1829 and complete, except for one mile, by July 12, 1830: a double-track, 40-inch-gauge horse railroad with strap rail running ten miles from Port Carbon to Tuscarora, with 15 branches. Passengers rode it from 1830. The 1844 connection with the Reading at Port Carbon brought T-rail, standard gauge and locomotives. The 1891 USGS sheet labels it "Schuylkill Valley Branch, Philadelphia and Reading Railroad". This part is in service today under the Reading Blue Mountain & Northern; PennDOT\'s layer ends at about Middleport.',
    [HEY3, PENNDOT, WP_RDG, WP_RBMN], ['usgs-pottsville-1891-62k'], 10, ACTIVE + ' The east end is where PennDOT\'s line ends.', 'reading')
add('schuylkill-valley-middleport-tuscarora', 'Schuylkill Valley: Middleport to Tuscarora', 'main', sv_c, READING + ANY,
    ['Middleport', 'Tuscarora'],
    [{'railroad': 'shortline', 'from': 1830, 'to': 1861, 'note': SV},
     {'railroad': 'reading', 'from': 1861, 'to': None, 'note': 'Leased to the Philadelphia & Reading on July 25, 1861. When the line was given up has not been found yet.'}],
    1830, 'abandoned',
    'The upper end of the original Schuylkill Valley Navigation & Railroad, complete by July 1830 as a 40-inch-gauge horse railroad and rebuilt to standard gauge after 1844. The 1891 USGS sheet labels it "Schuylkill Valley Branch". It is abandoned; the year has not been found yet.',
    [HEY3], ['usgs-pottsville-1891-62k'], 60, OLD, 'reading')
add('schuylkill-valley-tuscarora-tamaqua', 'Schuylkill Valley: Tuscarora to Tamaqua', 'main', sv_d, READING + ANY,
    ['Tuscarora', 'Tamaqua'],
    [{'railroad': 'reading', 'from': 1865, 'to': None, 'note': 'Built under the Philadelphia & Reading\'s lease of the Schuylkill Valley. When it was given up has not been found yet.'}],
    1865, 'abandoned',
    'A supplemental act of March 8, 1859 authorized the Schuylkill Valley to extend from Tuscarora to Tamaqua, and the extension was built under the Reading\'s 1861 lease. Heydinger also records a "Mountain Link Railroad" connecting the Little Schuylkill with the Schuylkill Valley line, opened July 10, 1865; this line is taken to be that link, so 1865 is given as the opening year, but the identification is not confirmed. It is abandoned; the year has not been found yet.',
    [HEY3, HEY6], ['usgs-pottsville-1891-62k', 'usgs-hazleton-1893-62k'], 60, OLD, 'reading')

# ---- Central Railroad of New Jersey: Nesquehoning Railroad ------------------------------------
CNJ = X.sel(lambda t: t.get('old_railway_operator') == 'CNJ' and NOT_YARD(t))
add('cnj-nesquehoning-jct-tamanend', 'Central of New Jersey: Nesquehoning Junction to Hauto and Tamanend (Nesquehoning Railroad)', 'main',
    X.path(CNJ, (-75.7610, 40.8740), (-76.0355, 40.8313)), CNJ, ['Jim Thorpe', 'Nesquehoning', 'Hauto', 'Haucks', 'Tamanend'],
    [{'railroad': 'lcn', 'from': 1870, 'to': 1871, 'note': 'Nesquehoning Railroad (chartered April 12, 1861), leased for 999 years to and completed by the Lehigh Coal & Navigation Company.'},
     {'railroad': 'cnj', 'from': 1871, 'to': 1976, 'note': 'Passed with the other LC&N railroads by lease to the Central Railroad of New Jersey. Heydinger gives March 31, 1871 for the matching Tresckow lease; the exact date for this line is not confirmed.'},
     {'railroad': 'conrail', 'from': 1976, 'to': None},
     {'railroad': 'rbmn', 'from': None, 'to': None, 'note': 'PennDOT lists the line as "C and S RR", operated by the Reading Blue Mountain & Northern. When RBMN took it over has not been found yet.'}],
    1870, 'active',
    'The Lehigh Coal & Navigation Company\'s line west from the mouth of Nesquehoning Creek, near Mauch Chunk (now Jim Thorpe), up the Nesquehoning valley and over to Tamanend on the Catawissa Railroad, 16½ miles. It opened on May 2, 1870 and cost $1,004,624 with about three miles of sidings. From 1872 the Hauto Tunnel carried a branch through to Lansford and the Panther Creek mines. The 1893 USGS sheet labels it "Nesquehoning Br. of Central Railroad of N.J." Near Hauto that sheet draws the line on the north shore of the reservoir, up to about 250 m from the track of today, which runs along the south shore; this may be a later relocation and has not been checked. It is in service today under the Reading Blue Mountain & Northern.',
    [HEY9, PENNDOT], ['usgs-hazleton-1893-62k', 'usgs-mahanoy-1893-62k'], 10,
    ACTIVE + ' Near Hauto the 1893 sheet differs (see the history).', 'cnj')

# ---- Mauch Chunk Switchback ------------------------------------------------------------------
SB_TRAIL = {'name': 'Switchback Railroad Trail', 'url': 'https://www.traillink.com/trail/switchback-railroad-trail/'}
SB_OWN = lambda frm: [
    {'railroad': 'lcn', 'from': frm, 'to': 1874, 'note': 'Mauch Chunk Railroad of the Lehigh Coal & Navigation Company. Coal traffic ended in 1872, when the Hauto Tunnel opened.'},
    {'railroad': 'cnj', 'from': 1874, 'to': 1929, 'note': 'Bought by the Central Railroad of New Jersey and run as a tourist ride by lessees (Wikipedia).'},
    {'railroad': 'shortline', 'from': 1929, 'to': 1933, 'note': 'Mauch Chunk Switchback Railway Company (Wikipedia).'}]
SB_END = (' Heydinger says the line ran as a tourist ride until 1932, which is followed here; TrailLink gives 1929 for the end of the ride and 1937 for its sale for scrap. '
          'The right-of-way became the Switchback Railroad Trail in 1977.')
SB_NOTE = ('OpenStreetMap geometry of the trail on the old grade. It follows the gravity road drawn on the 1893 Hazleton sheet. '
           'Where OpenStreetMap has no way (three gaps of about 300 to 700 m), the line is left with a gap rather than drawn in.')
down = chain([242422882, 49683289, 625027169, 286469633, 1015150944])
add('switchback-down-track', 'Mauch Chunk Switchback: the Down Track, Summit Hill to Mauch Chunk', 'gravity', down,
    X.sel(lambda t: 'Switchback' in t.get('name', '')), ['Summit Hill', 'Jim Thorpe'],
    SB_OWN(1827), 1827, 'rail-trail',
    'Pennsylvania\'s first railroad and first anthracite carrier, opened on Saturday, May 5, 1827, when seven cars of coal ran by gravity from the Lehigh Coal & Navigation mines at Summit Hill to the company\'s canal at Mauch Chunk, dropping 936 feet in nine miles. Loaded cars took half an hour; mules hauled the empties back up in three to four hours, riding down with the coal. From 1845 the empties went back over the separate Back Track, and after 1872 the line became purely a tourist ride.' + SB_END,
    [HEY9, WP_SB, TRAIL_SB], ['usgs-hazleton-1893-62k', 'usgs-mauch-chunk-1922-62k'], 30, SB_NOTE, 'lcn',
    abandoned=1933, trail=SB_TRAIL, gauge=42)
back = chain([49683296, 908430237, 743673028, 743673027])
add('switchback-back-track', 'Mauch Chunk Switchback: the Back Track, with the Mt. Pisgah and Mt. Jefferson planes', 'gravity', back,
    X.sel(lambda t: 'Switchback' in t.get('name', '')), ['Jim Thorpe', 'Mount Pisgah', 'Summit Hill'],
    SB_OWN(1845), 1845, 'rail-trail',
    'Added in 1845 to return empty cars over a separate route and do away with the mules. Cars were hauled up the Mt. Pisgah Plane (664 feet high, 2,322 feet long) and the Mt. Jefferson Plane (462 feet high, 2,070 feet long) and coasted between them. The line mapped here includes both planes; where each began and ended along it has not been measured.' + SB_END,
    [HEY9, WP_SB, TRAIL_SB], ['usgs-hazleton-1893-62k', 'usgs-mauch-chunk-1922-62k'], 30, SB_NOTE, 'lcn',
    abandoned=1933, trail=SB_TRAIL, gauge=42)

# ---- Pennsylvania Railroad Schuylkill Branch ------------------------------------------------
PRR = X.sel(lambda t: t.get('old_railway_operator') == 'PRR' and NOT_YARD(t))
prr = chain([1029052325, 579979962, 1064221711, 15016742, 704978061, 817663095, 898205676, 96815204, 90282523, 90282514,
             90282526, 90282519, 96815207, 1277791967, 1277791968, 738611640, 1463846089, 428823510, 428823513, 1014957131,
             14212330])
add('prr-schuylkill-branch-pottsville-port-clinton', 'Pennsylvania: Schuylkill Branch, Pottsville to Port Clinton', 'main', prr, PRR,
    ['Pottsville', 'Schuylkill Haven', 'Landingville', 'Auburn', 'Port Clinton'],
    [{'railroad': 'prr', 'from': 1886, 'to': 1968, 'note': 'Pennsylvania Schuylkill Valley Railroad, leased to the Pennsylvania Railroad; Schuylkill & Juniata Railroad 1900; Pennsylvania Railroad from April 1, 1902.'},
     {'railroad': 'pc', 'from': 1968, 'to': 1976}, {'railroad': 'conrail', 'from': 1976, 'to': None}],
    1886, 'abandoned',
    'The Pennsylvania Railroad\'s own line up the Schuylkill, built to compete with the Reading for Schuylkill coal. Its Pottsville & Mahanoy subsidiary built from Pottsville to New Boston in 1885-1886, and Wikipedia gives 1886 for the opening of service to Pottsville. Between Port Clinton and Schuylkill Haven it runs beside the Reading, sometimes within a few dozen meters. The 1891 USGS sheet labels it "Pennsylvania". It is abandoned; when has not been found yet. Parts of the grade now carry the Schuylkill River Trail (PennDOT lists the stretch near Auburn as rail-trail), and a short stretch near Landingville is used by the Reading Blue Mountain & Northern; neither has been mapped separately yet.',
    [ICC_PRR, HEY8, WP_SBR, PENNDOT], ['usgs-pottsville-1891-62k'], 60,
    OLD + ' OpenStreetMap has gaps in this line, which are left empty: about 2.9 km between Mount Carbon and Schuylkill Haven, about 650 m near Landingville, and a few under 200 m.', 'prr')

# ---- write -----------------------------------------------------------------------------------
lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(SHEETS_FILE, open(SHEETS_PATH, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'Southern field features;', len(geo['features']), 'line features in data/lines.geojson')
