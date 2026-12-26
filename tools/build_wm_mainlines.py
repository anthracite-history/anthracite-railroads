"""Builds the Western Middle field main-line features from the saved OpenStreetMap extract.

Geometry is OpenStreetMap's (way ids are recorded on every feature). Each line was drawn over the
1890s USGS 1:62,500 sheets with tools/overlay.py and checked by eye before being accepted.
Dates and owners come from the sources listed on each feature, not from OpenStreetMap.

    python -I tools/build_wm_mainlines.py
"""
import json, math, heapq, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OSM = json.load(open(os.path.join(ROOT, 'sources', 'osm-western-middle-2026-11-11.json'), encoding='utf8'))['elements']
WAYS = {w['id']: w for w in OSM}


def dist(a, b):
    return math.hypot((a[0] - b[0]) * 84.4, (a[1] - b[1]) * 111.2)   # km, good enough at this latitude


def verts(wid):
    return [(round(p['lon'], 7), round(p['lat'], 7)) for p in WAYS[wid]['geometry']]


def path(way_ids, a, b):
    """Shortest route along the given OSM ways between the vertices nearest to a and b.
    Ways only connect where they share a vertex: no gaps are bridged."""
    adj = {}
    for wid in way_ids:
        g = verts(wid)
        for u, v in zip(g, g[1:]):
            w = dist(u, v)
            adj.setdefault(u, []).append((v, w))
            adj.setdefault(v, []).append((u, w))
    s = min(adj, key=lambda n: dist(n, a))
    t = min(adj, key=lambda n: dist(n, b))
    assert dist(s, a) < 0.15 and dist(t, b) < 0.15, (a, b, dist(s, a), dist(t, b))
    best, prev, pq = {s: 0}, {}, [(0, s)]
    while pq:
        c, u = heapq.heappop(pq)
        if u == t:
            break
        if c > best[u]:
            continue
        for v, w in adj[u]:
            if c + w < best.get(v, 1e9):
                best[v] = c + w
                prev[v] = u
                heapq.heappush(pq, (c + w, v))
    assert t in best, ('no connected route', a, b)
    pts = [t]
    while pts[-1] != s:
        pts.append(prev[pts[-1]])
    return pts[::-1]


def cut(pts, *breaks):
    """Splits a route at the vertices nearest to each break point."""
    idx = [0] + [min(range(len(pts)), key=lambda i: dist(pts[i], b)) for b in breaks] + [len(pts) - 1]
    assert idx == sorted(idx), idx
    return [pts[i:j + 1] for i, j in zip(idx, idx[1:])]


def ways_of(pts, candidates):
    """Which of the candidate ways a route runs along (two consecutive vertices in common)."""
    pairs = set(zip(pts, pts[1:])) | set(zip(pts[1:], pts))
    out = []
    for wid in candidates:
        g = verts(wid)
        if any((u, v) in pairs for u, v in zip(g, g[1:])):
            out.append(wid)
    return out


def tidy(pts):
    out = []
    for lon, lat in pts:
        p = [round(lon, 5), round(lat, 5)]
        if not out or out[-1] != p:
            out.append(p)
    return out


def sel(pred):
    return [w['id'] for w in OSM if pred(w['tags'])]


RAIL = sel(lambda t: t['railway'] == 'rail')
LV = sel(lambda t: t.get('old_railway_operator') == 'LV')
PRR = sel(lambda t: t.get('old_railway_operator') == 'PRR')
READING = sel(lambda t: t.get('old_railway_operator') == 'Reading')

# ---- map sheets ------------------------------------------------------------------------------
SHEETS_PATH = os.path.join(ROOT, 'data', 'sheets.json')
SHEETS_FILE = json.load(open(SHEETS_PATH, encoding='utf8'))
SHEETS = SHEETS_FILE['sheets']
TNM = 'https://prd-tnm.s3.amazonaws.com/StagedProducts/Maps/HistoricalTopo/GeoTIFF/PA/'
GEOREF = ('USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. '
          'Not re-fitted by hand.')
SHEETS.update({
    'usgs-mahanoy-1893-62k': {'title': 'USGS Mahanoy, PA quadrangle', 'publisher': 'U.S. Geological Survey',
                              'year': 1893, 'scale': 62500, 'url': TNM + 'PA_Mahanoy_170176_1893_62500_geo.tif',
                              'georef': GEOREF, 'rms_m': None},
    'usgs-catawissa-1894-62k': {'title': 'USGS Catawissa, PA quadrangle (surveyed 1889)', 'publisher': 'U.S. Geological Survey',
                                'year': 1894, 'scale': 62500, 'url': TNM + 'PA_Catawissa_169862_1894_62500_geo.tif',
                                'georef': GEOREF, 'rms_m': None},
    'usgs-shamokin-1893-62k': {'title': 'USGS Shamokin, PA quadrangle', 'publisher': 'U.S. Geological Survey',
                               'year': 1893, 'scale': 62500, 'url': TNM + 'PA_Shamokin_170003_1893_62500_geo.tif',
                               'georef': GEOREF, 'rms_m': None},
})
SHEET_TITLE = {
    'usgs-mahanoy-1893-62k': 'USGS Mahanoy, PA 1:62,500 quadrangle, 1893',
    'usgs-catawissa-1894-62k': 'USGS Catawissa, PA 1:62,500 quadrangle, 1894 edition (surveyed 1889)',
    'usgs-shamokin-1893-62k': 'USGS Shamokin, PA 1:62,500 quadrangle, 1893',
}


def sheet_src(sid):
    return {'title': SHEET_TITLE[sid], 'url': SHEETS[sid]['url'], 'sheet': sid}


# ---- written sources -------------------------------------------------------------------------
WPT = 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/'
HEY = 'https://thehopkinthomasproject.com/TheHopkinThomasProject/CoalFireIronSteel/Appendices/HeydingerSegments/'
HEY_T = 'Earl J. Heydinger, "Railroads of the First and Second Anthracite Coal Fields of Pennsylvania", Railway & Locomotive Historical Society Bulletin '
OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-11',
           'url': 'https://www.openstreetmap.org/copyright'}
PENNDOT = {'title': 'PennDOT open data, rail lines layer (operator and line name today), downloaded 2026-11-11',
           'url': 'https://gis.penndot.pa.gov/arcgis/rest/services/opendata/raillines/MapServer/0'}
ICC_PR = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 32, Philadelphia and Reading Railway (corporate history tables, as transcribed by WikiProject Trains)',
          'url': WPT + 'Philadelphia_and_Reading_Railway'}
ICC_LV = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 34, Lehigh Valley Railroad (corporate history tables, as transcribed by WikiProject Trains)',
          'url': WPT + 'Lehigh_Valley_Railroad'}
ICC_SVP = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 22, Shamokin Valley and Pottsville Railroad (as transcribed by WikiProject Trains)',
           'url': WPT + 'Shamokin_Valley_and_Pottsville_Railroad'}
ICC_PRR = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 22, Pennsylvania Railroad (development tables, as transcribed by WikiProject Trains)',
           'url': WPT + 'Pennsylvania_Railroad'}
HEY4 = {'title': HEY_T + '107, pp. 28-32', 'url': HEY + 'HeydingerSeg4.htm'}
HEY8 = {'title': HEY_T + '109, pp. 18-29', 'url': HEY + 'HeydingerSeg8.htm'}
HEY5 = {'title': HEY_T + '107, pp. 34-39', 'url': HEY + 'HeydingerSeg5.htm'}
HEY6 = {'title': HEY_T + '108, pp. 19-28', 'url': HEY + 'HeydingerSeg6.htm'}
HEY7 = {'title': HEY_T + '109, pp. 29-32', 'url': HEY + 'HeydingerSeg7.htm'}
WP_RBMN = {'title': 'Wikipedia, "Reading Blue Mountain and Northern Railroad" (used only for the 1990 purchase from Conrail; not yet checked against a primary source)',
           'url': 'https://en.wikipedia.org/wiki/Reading_Blue_Mountain_and_Northern_Railroad'}
WP_SVRR = {'title': 'Wikipedia, "Shamokin Valley Railroad" (used only for the 1989 takeover from Conrail; not yet checked against a primary source)',
           'url': 'https://en.wikipedia.org/wiki/Shamokin_Valley_Railroad'}
WP_LM = {'title': 'Wikipedia, "Lehigh and Mahanoy Railroad", which cites Thomas T. Taber III, Railroads of Pennsylvania Encyclopedia and Atlas (1987). Used only for cut-back and abandonment years; not yet checked against a primary source',
         'url': 'https://en.wikipedia.org/wiki/Lehigh_and_Mahanoy_Railroad'}
WP_MP = {'title': 'Wikipedia, "Mahanoy Plane" (used only for the opening and closing dates; not yet checked against a primary source)',
         'url': 'https://en.wikipedia.org/wiki/Mahanoy_Plane'}
WP_RDG = {'title': 'Wikipedia, "Reading Company" (used only for the April 1, 1976 transfer to Conrail)',
          'url': 'https://en.wikipedia.org/wiki/Reading_Company'}

FEATURES = []


def add(fid, name, kind, pts, candidates, towns, owners, opened, status, history, sources, checked, accuracy, note):
    principal = fid.split('-')[0]      # reading, lv or prr: the railroad each line is best known under
    ways = ways_of(pts, candidates)
    km = sum(dist(a, b) for a, b in zip(pts, pts[1:]))
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': kind, 'field': 'Western Middle', 'towns': towns,
        'owners': owners, 'principal': principal, 'opened': opened, 'abandoned': None, 'status': status, 'gauge_in': None,
        'collieries': [], 'history': history,
        'sources': [OSM_SRC] + [sheet_src(s) for s in checked] + sources,
        'located': {'method': 'osm', 'osm': ['way/%d' % w for w in ways], 'checked': checked,
                    'accuracy_m': accuracy, 'note': note}
    }, 'geometry': {'type': 'LineString', 'coordinates': tidy(pts)}})
    print('%-38s %5.1f km  %2d OSM ways' % (fid, km, len(ways)))


ACTIVE_NOTE = ("OpenStreetMap geometry (drawn from current imagery). It agrees with PennDOT's rail layer to within "
               "6 m along the whole line, and follows the railroad drawn on the old USGS sheet.")
OLD_NOTE = ('OpenStreetMap geometry for an abandoned line. Checked only against the 1:62,500 sheet, where it follows '
            'the drawn railroad; not yet checked on a 1:24,000 sheet.')
RBMN_NOTE = 'Reading Blue Mountain & Northern (operator from PennDOT; 1990 is its purchase of Conrail\'s "Reading Cluster" as given by Wikipedia).'
SVRR_NOTE = 'Shamokin Valley Railroad (operator from PennDOT; 1989 from Wikipedia).'


def rdg(frm, built_note, last, last_from):
    return [{'railroad': 'reading', 'from': frm, 'to': 1976, 'note': built_note},
            {'railroad': 'conrail', 'from': 1976, 'to': last_from},
            {'railroad': last, 'from': last_from, 'to': None, 'note': RBMN_NOTE if last == 'rbmn' else SVRR_NOTE}]


# ---- Reading: East Mahanoy Junction to Shamokin ----------------------------------------------
pts = path(RAIL, (-76.042, 40.812), (-76.557, 40.791))
ST_NICHOLAS = (-76.1885, 40.8025)      # east end of OSM way 821666812, by the St. Nicholas yard
ASHLAND = (-76.339, 40.778)            # where today's line turns south for Gordon
LOCUST_GAP = (-76.433, 40.770)
SVRR_LIMIT = (-76.476, 40.775)         # where PennDOT's operator changes from RBMN to SVRR
a, b, c, d1, d2 = cut(pts, ST_NICHOLAS, ASHLAND, LOCUST_GAP, SVRR_LIMIT)

add('reading-east-mahanoy-jct-st-nicholas', 'Reading: East Mahanoy Junction to St. Nicholas (East Mahanoy Railroad)', 'main', a, RAIL,
    ['Mahanoy City', 'St. Nicholas'],
    rdg(1863, 'Built by the East Mahanoy Railroad (incorporated 1854), leased to the Little Schuylkill company in 1860. The Philadelphia & Reading ran trains over it from June 22, 1863 and leased it for 999 years from Dec. 1, 1896.', 'rbmn', 1990),
    1863, 'active',
    'The East Mahanoy Railroad ran from East Mahanoy Junction through a 3,400-foot tunnel into the Mahanoy Valley as far as Waste House Run, later the site of St. Nicholas. Heydinger says the tunnel line, chartered in 1853, was "not opened until a decade later"; the Philadelphia & Reading began passenger and freight trains over it between Ashland and Tamaqua on June 22, 1863. The 1893 USGS sheet labels it "Philadelphia and Reading Railroad" and marks Mahanoy Tunnel Station. It is in service today as part of the Reading Blue Mountain & Northern\'s Mahanoy and Shamokin Branch.',
    [HEY6, ICC_PR, PENNDOT, WP_RDG, WP_RBMN], ['usgs-mahanoy-1893-62k'], 10,
    ACTIVE_NOTE + ' The west end of this piece (St. Nicholas) is a working split point, not a surveyed property line.')

add('reading-st-nicholas-ashland', 'Reading: St. Nicholas to Ashland (Mahanoy & Broad Mountain Railroad)', 'main', b, RAIL,
    ['St. Nicholas', 'Gilberton', 'Mahanoy Plane', 'Girardville', 'Ashland'],
    rdg(1862, 'Built by the Mahanoy & Broad Mountain Railroad, which leased its line to the Philadelphia & Reading on June 11, 1861, before it was finished. Merged into the Mahanoy & Shamokin Railroad on Sept. 17, 1870 and conveyed to the Philadelphia & Reading on March 28, 1871.', 'rbmn', 1990),
    1862, 'active',
    'The Mahanoy & Broad Mountain Railroad was chartered in 1859 and built its line "Broad Mountain to Ashland, including branches" in 1861 and 1862; the Mahanoy Plane, which lifted the coal out of this valley, was in use before June 2, 1862. This valley line ran from the foot of the plane east toward Mahanoy City and west to Ashland. The 1893 and 1894 USGS sheets label it "Philadelphia and Reading Railroad". It is in service today under the Reading Blue Mountain & Northern.',
    [ICC_PR, HEY7, PENNDOT, WP_RDG, WP_RBMN], ['usgs-mahanoy-1893-62k', 'usgs-catawissa-1894-62k'], 10, ACTIVE_NOTE)

add('reading-ashland-gordon-locust-gap', 'Reading: Ashland to Gordon, Locust Summit and Locust Gap', 'main', c, RAIL,
    ['Ashland', 'Gordon', 'Locust Dale', 'Locust Summit', 'Locust Gap'],
    [{'railroad': 'shortline', 'from': 1860, 'to': 1864, 'note': 'Mine Hill & Schuylkill Haven Railroad.'}] +
    rdg(1864, 'The Philadelphia & Reading leased the Mine Hill & Schuylkill Haven for 999 years on May 12, 1864. Labelled Philadelphia & Reading Railroad, Williamsport Division, on the 1889 survey.', 'rbmn', 1990),
    1860, 'active',
    'Today\'s line turns south at Ashland, loops through Gordon, climbs back north to Locust Dale and runs west over Locust Summit to Locust Gap. All of it is drawn on the USGS Catawissa sheet surveyed in 1889 and labelled "Philadelphia & Reading Railroad, Williamsport Div.", so it was in place by then. Heydinger credits this route to the Mine Hill & Schuylkill Haven: its extension over the Gordon Planes reached Big Mine Run, at the east edge of Ashland, on September 16, 1854; its Big Run Branch from Gordon to Locustdale opened in 1856; and in 1860 it was carried on from Locustdale to the Shamokin Valley & Pottsville by way of the Locust Gap Railroad. The opening year given here, 1860, is when the whole route was in use; whether the track of today follows the 1850s line everywhere has not been checked. It is in service today as the Reading Blue Mountain & Northern\'s Mahanoy and Shamokin Industrial Track.',
    [HEY4, PENNDOT, WP_RDG, WP_RBMN], ['usgs-catawissa-1894-62k'], 10, ACTIVE_NOTE)

ENT = 'Built by the Enterprise Railroad (chartered 1865) and finished by the Philadelphia & Reading. Merged into the Mahanoy & Shamokin Railroad on Sept. 17, 1870 and conveyed to the Philadelphia & Reading on March 28, 1871.'
ENT_HIST = ('The Enterprise Railroad began building in 1866. Passenger trains ran between Locust Gap and Greenback from August 3, 1868 '
            'and through to Shamokin later that year; the ICC valuation dates the Shamokin to Enterprise section to 1868. '
            'The 1893 and 1894 USGS sheets label it "P. & R. R.R." and "Philadelphia & Reading Railroad, Williamsport Div." ')
add('reading-locust-gap-enterprise', 'Reading: Locust Gap to Alaska and Enterprise (Enterprise Railroad)', 'main', d1, RAIL,
    ['Locust Gap', 'Alaska', 'Enterprise'],
    rdg(1868, ENT, 'rbmn', 1990), 1868, 'active',
    ENT_HIST + 'This eastern part is in service today under the Reading Blue Mountain & Northern.',
    [ICC_PR, HEY7, PENNDOT, WP_RDG, WP_RBMN], ['usgs-catawissa-1894-62k'], 10,
    ACTIVE_NOTE + " The west end, about a mile west of Enterprise, is where PennDOT's operator changes from RBMN to SVRR.")

add('reading-enterprise-shamokin', 'Reading: Enterprise to Excelsior and Shamokin (Enterprise Railroad)', 'main', d2, RAIL,
    ['Excelsior', 'Shamokin'],
    rdg(1868, ENT, 'shortline', 1989), 1868, 'active',
    ENT_HIST + 'This western part is in service today under the Shamokin Valley Railroad.',
    [ICC_PR, HEY7, PENNDOT, WP_RDG, WP_SVRR], ['usgs-catawissa-1894-62k', 'usgs-shamokin-1893-62k'], 10, ACTIVE_NOTE)

# ---- Lehigh Valley ---------------------------------------------------------------------------
LM = 'Built by the Lehigh & Mahanoy Railroad (incorporated Dec. 8, 1862), acquired by the Lehigh Valley on June 20, 1866.'
add('lv-delano-shenandoah-raven-run', 'Lehigh Valley: Delano to Shenandoah and Raven Run (Mahanoy Branch)', 'main',
    path(LV, (-76.066, 40.840), (-76.305, 40.812)), LV,
    ['Delano', 'Park Place', 'Yatesville', 'Shenandoah', 'Brownsville', 'Raven Run'],
    [{'railroad': 'lv', 'from': 1865, 'to': None, 'note': LM + ' When the Lehigh Valley gave up the line has not been found yet.'}],
    1865, 'abandoned',
    'Part of the Lehigh & Mahanoy Railroad\'s main line from Black Creek Junction to Mount Carmel. The ICC valuation dates Park Place to Barry Junction to 1863-1864 and Barry Junction to Mount Carmel to 1864-1865, so all of this stretch was open by 1865 (the opening year given here); the Delano end is older. The 1893 USGS sheet labels it "Lehigh Valley Railroad". Heydinger says rails reached Mount Carmel during 1865. It is abandoned. Taber (1987), as quoted by Wikipedia, says the line from Delano to Gerhards was abandoned in 1963 and the remaining Lehigh Valley track in this area was all gone by 1976; where Gerhards was has not been pinned down, so no abandonment year is set yet.',
    [ICC_LV, HEY8, WP_LM], ['usgs-mahanoy-1893-62k', 'usgs-catawissa-1894-62k'], 60, OLD_NOTE)

add('lv-delano-mahanoy-city', 'Lehigh Valley: Delano Junction to Mahanoy City', 'main',
    path(RAIL, (-76.066, 40.840), (-76.136, 40.803)), RAIL,
    ['Delano', 'Mahanoy City'],
    [{'railroad': 'lv', 'from': 1866, 'to': None, 'note': LM + " Later owners are not established: OpenStreetMap tags the track as operated by the Reading Blue Mountain & Northern, but most of it is missing from PennDOT's rail layer."}],
    None, 'unknown',
    'The Lehigh Valley\'s line down the valley from Delano Junction past the south side of Mahanoy City toward New Boston Junction, labelled "Lehigh Valley Railroad" on the 1893 USGS sheet. The ICC valuation lists two Lehigh & Mahanoy sections here, "Pine Junction to Mahanoy City, 1862-1863" and "Laurel Junction to New Boston Junction, 1866", and Heydinger says "a 2.5-mile branch opened to Mahanoy City on September 1st, 1862", but which of these this track is has not been settled, so no opening year is given. Its condition today needs checking: OpenStreetMap maps it as track in use, PennDOT does not list most of it.',
    [ICC_LV, HEY8, PENNDOT], ['usgs-mahanoy-1893-62k'], 15,
    "OpenStreetMap geometry (drawn from current imagery); follows the railroad drawn on the 1893 sheet. Only short parts could be compared with PennDOT's layer.")

# ---- Pennsylvania ----------------------------------------------------------------------------
add('prr-shamokin-mount-carmel', 'Pennsylvania: Shamokin to Mount Carmel (Shamokin Valley & Pottsville Railroad)', 'main',
    path(PRR, (-76.552, 40.792), (-76.4183505, 40.8003523)), PRR,
    ['Shamokin', 'Excelsior', 'Enterprise', 'Mount Carmel'],
    [{'railroad': 'shortline', 'from': 1854, 'to': 1863, 'note': 'Built by the Philadelphia & Sunbury Rail Road; reorganized as the Shamokin Valley & Pottsville Railroad in 1858.'},
     {'railroad': 'prr', 'from': 1863, 'to': None, 'note': 'Leased to the Northern Central Railway from Feb. 27, 1863; operated directly by the Pennsylvania Railroad from Jan. 1, 1911. The 1889 survey already labels it "Penna. R.R., Shamokin Div." When it was given up has not been found yet.'}],
    1854, 'abandoned',
    'The Philadelphia & Sunbury Rail Road, successor to the Danville & Pottsville, extended its line from Shamokin to Mount Carmel; the ICC valuation dates the work to 1852-1854 (7.02 miles), while Heydinger gives 1855 for the extension. The company became the Shamokin Valley & Pottsville in 1858 and was leased to the Northern Central in 1863. The 1893 and 1894 USGS sheets label it "Pennsylvania" and "Penna. R.R., Shamokin Div." This stretch is abandoned; the year has not been found yet. The east end mapped here is where the track labelled "Lehigh" on the 1947 sheet begins; the real property line between the two railroads at Mount Carmel is not established.',
    [ICC_SVP, HEY5], ['usgs-shamokin-1893-62k', 'usgs-catawissa-1894-62k'], 60, OLD_NOTE)

add('prr-frackville-shenandoah', 'Pennsylvania: Frackville to Shenandoah (Schuylkill Division)', 'main',
    path(PRR, (-76.232, 40.787), (-76.201, 40.815)), PRR,
    ['Frackville', 'Gilberton', 'Shenandoah'],
    [{'railroad': 'prr', 'from': 1887, 'to': 1951, 'note': 'Built by the Pennsylvania Schuylkill Valley Railroad, which became part of the Schuylkill & Juniata Railroad in 1900 and of the Pennsylvania Railroad on April 1, 1902.'},
     {'railroad': 'reading', 'from': 1952, 'to': None, 'note': 'Heydinger says the Reading had "recently purchased" the line by early 1952, when it rebuilt the part from Frackville into the Mahanoy Valley. The exact year of the sale, and how much of the line the Reading kept, are not established.'}],
    1887, 'abandoned',
    'The Pennsylvania Schuylkill Valley Railroad built from Frackville to Shenandoah in 1887 (4.98 miles), giving the Pennsylvania Railroad its own way to the Shenandoah collieries; its trains reached Frackville over Reading track from Wetherill Junction. The 1893 USGS sheet labels it "Pennsylvania Railroad". By early 1952 the Reading had bought the line and rebuilt the Frackville end to replace the Mahanoy Plane. It is abandoned; the year has not been found yet.',
    [ICC_PRR, HEY7], ['usgs-mahanoy-1893-62k'], 60, OLD_NOTE)

add('prr-morea-new-boston-junction', 'Pennsylvania: Mill Creek to Morea and New Boston Junction', 'branch',
    path(PRR, (-76.201, 40.752), (-76.138, 40.801)), PRR,
    ['Morea', 'New Boston', 'Mahanoy City'],
    [{'railroad': 'prr', 'from': 1886, 'to': None, 'note': 'Built by the Pottsville & Mahanoy Railroad, consolidated into the Pennsylvania Schuylkill Valley Railroad on Nov. 29, 1886; Schuylkill & Juniata Railroad 1900; Pennsylvania Railroad April 1, 1902. When it was given up has not been found yet.'}],
    1886, 'abandoned',
    'The north end of the Pottsville & Mahanoy Railroad, built from Pottsville to New Boston in 1885-1886 (10.80 miles) and completed into New Boston on November 15, 1886. It climbed Mill Creek from Wetherill Junction, passed Morea and New Boston and met the Lehigh Valley at New Boston Junction, south of Mahanoy City. The 1893 USGS sheet labels it "Pennsylvania Railroad". It is abandoned; the year has not been found yet.',
    [ICC_PRR, HEY8], ['usgs-mahanoy-1893-62k'], 60, OLD_NOTE)

# ---- gaps filled after the first pass --------------------------------------------------------
TNM24 = ('USGS GeoTIFF used as published (polyconic projection, NAD27), read with tools/sheetlib.py. Not re-fitted by hand; '
         'OpenStreetMap track drawn from modern imagery falls on its railroad symbols.')
SHEETS.update({
    'usgs-mount-carmel-1947-24k': {'title': 'USGS Mount Carmel, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1947, 'scale': 24000,
                                   'url': TNM + 'PA_Mt%20Carmel_171657_1947_24000_geo.tif', 'georef': TNM24, 'rms_m': None},
    'usgs-ashland-1947-24k': {'title': 'USGS Ashland, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1947, 'scale': 24000,
                              'url': TNM + 'PA_Ashland_168021_1947_24000_geo.tif', 'georef': TNM24, 'rms_m': None},
    'usgs-shenandoah-1950-24k': {'title': 'USGS Shenandoah, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1950, 'scale': 24000,
                                 'url': TNM + 'PA_Shenandoah_221916_1950_24000_geo.tif', 'georef': TNM24, 'rms_m': None},
    'usgs-pine-grove-1892-62k': {'title': 'USGS Pine Grove, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1892, 'scale': 62500,
                                 'url': TNM + 'PA_Pine%20Grove_169944_1892_62500_geo.tif', 'georef': GEOREF, 'rms_m': None},
})
ORTHO = ('USGS GeoTIFF used as published (Lambert conformal conic projection, NAD27), read with tools/sheetlib.py. '
         'This edition is an orthophotoquad: an aerial photograph with a few labels and no railroad symbols.')
SHEETS.update({
    'usgs-mount-carmel-1955-24k': {'title': 'USGS Mount Carmel, PA quadrangle', 'publisher': 'U.S. Geological Survey', 'year': 1955, 'scale': 24000,
                                   'url': TNM + 'PA_Mount%20Carmel_171586_1955_24000_geo.tif', 'georef': TNM24, 'rms_m': None},
    'usgs-mount-carmel-1977-24k': {'title': 'USGS Mount Carmel, PA orthophotoquad', 'publisher': 'U.S. Geological Survey', 'year': 1977, 'scale': 24000,
                                   'url': TNM + 'PA_Mount%20Carmel_171590_1977_24000_geo.tif', 'georef': ORTHO, 'rms_m': None},
    'usgs-ashland-1976-24k': {'title': 'USGS Ashland, PA orthophotoquad', 'publisher': 'U.S. Geological Survey', 'year': 1976, 'scale': 24000,
                              'url': TNM + 'PA_Ashland_168026_1976_24000_geo.tif', 'georef': ORTHO, 'rms_m': None},
})
SHEET_TITLE.update({
    'usgs-mount-carmel-1955-24k': 'USGS Mount Carmel, PA 1:24,000 quadrangle, 1955',
    'usgs-mount-carmel-1977-24k': 'USGS Mount Carmel, PA 1:24,000 orthophotoquad, 1977',
    'usgs-ashland-1976-24k': 'USGS Ashland, PA 1:24,000 orthophotoquad, 1976',
})
SHEET_TITLE.update({
    'usgs-mount-carmel-1947-24k': 'USGS Mount Carmel, PA 1:24,000 quadrangle, 1947',
    'usgs-ashland-1947-24k': 'USGS Ashland, PA 1:24,000 quadrangle, 1947',
    'usgs-shenandoah-1950-24k': 'USGS Shenandoah, PA 1:24,000 quadrangle, 1950',
    'usgs-pine-grove-1892-62k': 'USGS Pine Grove, PA 1:62,500 quadrangle, 1892',
})


def last():
    return FEATURES[-1]['properties']


# Lehigh Valley: hand trace from Mount Carmel east to the Raven Run junction
import sys
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from sheetlib import Sheet, lonlat
trace = json.load(open(os.path.join(ROOT, 'traces', 'lv-raven-run-mount-carmel.json'), encoding='utf8'))
tpts = []
for part in trace['parts']:
    sh = Sheet(os.path.join(ROOT, 'sheets', part['file']))
    tpts += [lonlat(sh, x + part['origin'][0], y + part['origin'][1]) for x, y in part['points']]
W_END, E_END = (-76.4183505, 40.8003523), (-76.304731, 40.8117365)   # end of the Pennsylvania line (OSM way 1359721415) and of OSM way 1567494355
def nearest_on(pts, q):
    """(distance in km, index of the segment's first vertex) for the point of a line nearest to q."""
    best = (1e9, 0)
    for i, (u, v) in enumerate(zip(pts, pts[1:])):
        ux, uy = (q[0] - u[0]) * 84.4, (q[1] - u[1]) * 111.2
        vx, vy = (v[0] - u[0]) * 84.4, (v[1] - u[1]) * 111.2
        t = max(0.0, min(1.0, (ux * vx + uy * vy) / ((vx * vx + vy * vy) or 1)))
        d = math.hypot(ux - t * vx, uy - t * vy)
        if d < best[0]:
            best = (d, i)
    return best


dw, i0 = nearest_on(tpts, W_END)
de, i1 = nearest_on(tpts, E_END)
print('trace passes %.0f m (west) and %.0f m (east) from the ends of the OpenStreetMap lines it joins' % (dw * 1000, de * 1000))
assert dw < 0.03 and de < 0.03
i1 += 1
i0 = -1 if i0 == 0 else i0      # the trace starts beside the west join: keep its first point
tpts = [W_END] + tpts[i0 + 1:i1] + [E_END]
FEATURES.append({'type': 'Feature', 'properties': {
    'id': 'lv-raven-run-centralia-mount-carmel', 'name': 'Lehigh Valley: Raven Run junction to Centralia and Mount Carmel (Mahanoy Branch)',
    'kind': 'main', 'field': 'Western Middle', 'towns': ['Centralia', 'Mount Carmel', 'Diamondtown'],
    'owners': [{'railroad': 'lv', 'from': 1865, 'to': 1971, 'note': LM + ' Heydinger gives the merger as June 30, 1866.'}],
    'principal': 'lv', 'opened': None, 'abandoned': 1971, 'status': 'abandoned', 'gauge_in': None, 'collieries': [],
    'history': 'The west end of the Lehigh & Mahanoy main line. Rails reached Mount Carmel during 1865, but Heydinger notes that the Lehigh Valley re-located the old route west of Raven Run toward Centralia before 1884, so the track traced here (as it stood in 1947) may not all be the 1865 line; no opening year is given for that reason. From the junction with the Aristes branch it ran through the north side of Centralia and dropped into Mount Carmel around a horseshoe curve. Both 1947 USGS sheets still draw it as track, labelled "Lehigh Valley". OpenStreetMap tags the last stretch along the north side of Mount Carmel as Pennsylvania Railroad, but the 1947 sheet labels it "Lehigh"; where Lehigh Valley track ended and Pennsylvania track began is not established. The 1955 sheet still draws it as track. According to Taber (1987), as quoted by Wikipedia, the line to Mount Carmel was cut back to Aristes Junction in 1965 and from there to Raven Run in 1971, so the west part went six years before the east. Where Aristes Junction was has not been pinned down, so the line is not split there and 1971 is given for all of it. The 1976 and 1977 USGS orthophotos show the cleared grade but cannot show whether rails were still down. It is gone today (PennDOT lists no railroad here).',
    'sources': [sheet_src('usgs-ashland-1947-24k'), sheet_src('usgs-mount-carmel-1947-24k'), sheet_src('usgs-mount-carmel-1955-24k'), sheet_src('usgs-mount-carmel-1977-24k'), sheet_src('usgs-ashland-1976-24k'), sheet_src('usgs-catawissa-1894-62k'), ICC_LV, HEY8, WP_LM, PENNDOT],
    'located': {'method': 'traced-topo', 'sheet': 'usgs-ashland-1947-24k', 'checked': ['usgs-mount-carmel-1947-24k', 'usgs-mount-carmel-1955-24k', 'usgs-mount-carmel-1977-24k', 'usgs-ashland-1976-24k'], 'accuracy_m': 30,
                'note': 'Traced by hand from gridded close-ups of the 1947 Ashland and Mount Carmel sheets (points in traces/lv-raven-run-mount-carmel.json), then drawn back over the sheets and checked. West of Centralia the sheet shows two parallel tracks; the southern one was followed. The two ends are joined to the ends of the neighboring OpenStreetMap lines. OpenStreetMap way 1359721414, which covers the Mount Carmel end, was not used: it runs 30 to 70 m north of the track drawn on the sheet. Drawn over the 1976 and 1977 orthophotos, the trace follows the visible grade around the Mount Carmel horseshoe and past Centralia.'}
}, 'geometry': {'type': 'LineString', 'coordinates': tidy(tpts)}})
print('%-38s %5.1f km  hand trace' % ('lv-raven-run-centralia-mount-carmel', sum(dist(a, b) for a, b in zip(tpts, tpts[1:]))))

# Shamokin and the lines toward Sunbury and Trevorton (as far as the edge of the 1893 Shamokin sheet)
SVP_OWN = 'Danville & Pottsville Railroad; Philadelphia & Sunbury from 1851; Shamokin Valley & Pottsville from 1858.'
NC = ('Leased to the Northern Central Railway from Feb. 27, 1863; operated directly by the Pennsylvania Railroad from Jan. 1, 1911. '
      'The 1893 sheet labels it "Pennsylvania, Northern Central Railroad, Shamokin Division".')

add('prr-shamokin-paxinos-reed', 'Pennsylvania: Shamokin to Paxinos and Reed (Shamokin Valley & Pottsville Railroad)', 'main',
    path([w for w in PRR if w in RAIL], (-76.563, 40.792), (-76.588, 40.868)), PRR,
    ['Shamokin', 'Weigh Scales', 'Paxinos', 'Reed'],
    [{'railroad': 'shortline', 'from': 1838, 'to': 1863, 'note': SVP_OWN},
     {'railroad': 'prr', 'from': 1863, 'to': 1976, 'note': NC + ' Penn Central after the 1968 merger.'},
     {'railroad': 'conrail', 'from': 1976, 'to': 1989},
     {'railroad': 'shortline', 'from': 1989, 'to': None, 'note': SVRR_NOTE}],
    1838, 'active',
    'Part of the western section of the Danville & Pottsville Railroad, built 1830-1837. It opened formally as far as Paxinos in November 1835, and the first coal came over it from Shamokin on August 15, 1838. The road was sold in 1847, relaid with T-rail and reopened in 1853 as the Philadelphia & Sunbury, and became the Shamokin Valley & Pottsville in 1858. It is in service today as the Shamokin Valley Railroad.',
    [ICC_SVP, HEY5, PENNDOT, WP_SVRR], ['usgs-shamokin-1893-62k'], 10, ACTIVE_NOTE)
last()['field'] = 'Outlet'

add('prr-reed-snydertown', 'Pennsylvania: Reed to Snydertown, toward Sunbury (Shamokin Valley & Pottsville Railroad)', 'main',
    path([w for w in PRR if w not in RAIL], (-76.590, 40.869), (-76.744, 40.870)), PRR,
    ['Reed', 'Deibler', 'Snydertown', 'Arters'],
    [{'railroad': 'shortline', 'from': 1835, 'to': 1863, 'note': SVP_OWN},
     {'railroad': 'prr', 'from': 1863, 'to': None, 'note': NC + ' When it was given up has not been found yet.'}],
    1835, 'abandoned',
    "The Danville & Pottsville's line up Shamokin Creek from Sunbury, opened as far as Paxinos in November 1835. This stretch is abandoned (today's Shamokin Valley Railroad uses the former Reading line on the other side of the creek); the year has not been found yet. Mapped only as far west as the edge of the 1893 Shamokin sheet; the rest of the way to Sunbury is not mapped yet.",
    [ICC_SVP, HEY5, PENNDOT], ['usgs-shamokin-1893-62k'], 60, OLD_NOTE)
last()['field'] = 'Outlet'

SSL = 'Built by the Shamokin, Sunbury & Lewisburg Railroad (incorporated Feb. 16, 1882), leased to the Philadelphia & Reading for 999 years from July 1883.'
add('reading-shamokin-reed', 'Reading: Shamokin to Reed (Shamokin, Sunbury & Lewisburg Railroad)', 'main',
    path([w for w in READING if w not in RAIL], (-76.566, 40.797), (-76.592, 40.869)), READING,
    ['Shamokin', 'Weigh Scales', 'Paxinos', 'Reed'],
    [{'railroad': 'reading', 'from': 1883, 'to': None, 'note': SSL + ' When it was given up has not been found yet.'}],
    1883, 'abandoned',
    'The Shamokin, Sunbury & Lewisburg gave the Reading its own line from Shamokin to the Susquehanna; the 31-mile road was completed during 1883 with a bridge at Sunbury. Between Shamokin and Reed it ran beside the older Pennsylvania line. The 1893 USGS sheet labels it "Philadelphia and Reading Railroad, Williamsport Division". This stretch is abandoned; the year has not been found yet.',
    [HEY7, ICC_PR, PENNDOT], ['usgs-shamokin-1893-62k'], 60, OLD_NOTE)
last()['field'] = 'Outlet'

w2 = [p for p in verts(11992393) if p[0] >= -76.75]      # stop at the west edge of the 1893 Shamokin sheet
add('reading-reed-snydertown', 'Reading: Reed to Snydertown, toward Sunbury (Shamokin, Sunbury & Lewisburg Railroad)', 'main',
    w2 if w2[0][0] > w2[-1][0] else w2[::-1], [11992393],
    ['Reed', 'Snydertown', 'Arters'],
    rdg(1883, SSL, 'shortline', 1989), 1883, 'active',
    'The Shamokin, Sunbury & Lewisburg, completed during 1883 and leased to the Philadelphia & Reading that July. The 1893 USGS sheet labels it "Philadelphia and Reading Railroad, Williamsport Division". West of Reed this is the line the Shamokin Valley Railroad uses today. Mapped only as far west as the edge of the 1893 Shamokin sheet; the rest of the way to Sunbury is not mapped yet.',
    [HEY7, ICC_PR, PENNDOT, WP_RDG, WP_SVRR], ['usgs-shamokin-1893-62k'], 10, ACTIVE_NOTE)
last()['field'] = 'Outlet'

trev = verts(440463216)
trev = trev if trev[0][0] > trev[-1][0] else trev[::-1]           # east to west
trev = [p for p in trev if p[0] >= -76.75]
east, west = cut(trev, (-76.673, 40.781))
add('reading-shamokin-trevorton', 'Reading: Shamokin to Trevorton (Shamokin & Trevorton Railroad)', 'branch', east, [440463216],
    ['Shamokin', 'Kulps', 'Trevorton'],
    [{'railroad': 'reading', 'from': 1869, 'to': None, 'note': 'Built as the Shamokin & Trevorton Railroad, promoted by the Philadelphia & Reading. Merged into the Mahanoy & Shamokin Railroad on Sept. 17, 1870 and conveyed to the Philadelphia & Reading on March 28, 1871. When it was given up has not been found yet.'}],
    1869, 'abandoned',
    'Built to join the Reading\'s new lines at Shamokin to the older railroad at Trevorton. Work began in 1868 and the Reading opened it on August 2, 1869, with through trains between Shamokin and Port Trevorton. (One table in the ICC valuation dates "Shamokin to Trevorton" to 1850-1854; its own narrative and Heydinger both give 1868-1869.) The 1893 USGS sheet labels it "Philadelphia and Reading Railroad, Herndon Division". It is abandoned; the year has not been found yet.',
    [ICC_PR, HEY7], ['usgs-shamokin-1893-62k'], 60, OLD_NOTE)
add('reading-trevorton-west', 'Reading: Trevorton west toward the Susquehanna (Zerbe Valley Railroad)', 'branch', west, [440463216],
    ['Trevorton'],
    [{'railroad': 'shortline', 'from': 1855, 'to': 1868, 'note': 'Trevorton, Mahanoy & Susquehanna Railroad; Trevorton Coal & Railroad Co. from 1856; Zerbe Valley Railroad from 1868.'},
     {'railroad': 'reading', 'from': 1868, 'to': None, 'note': 'The Philadelphia & Reading took over the line on July 1, 1868. Merged into the Mahanoy & Shamokin Railroad in 1870 and conveyed to the Philadelphia & Reading in 1871. When it was given up has not been found yet.'}],
    1855, 'abandoned',
    'The Trevorton, Mahanoy & Susquehanna Railroad, chartered in 1850, finished its 15-mile line from Trevorton down to the Susquehanna, with a bridge to Port Trevorton, by January 1855. It failed, passed to the Zerbe Valley Railroad in 1868 and to the Reading that July. It is abandoned; the year has not been found yet. Mapped only as far west as the edge of the 1893 Shamokin sheet.',
    [HEY7, ICC_PR], ['usgs-shamokin-1893-62k'], 60, OLD_NOTE)
last()['field'] = 'Outlet'

# Planes and the Broad Mountain line
MBM = ('Built by the Mahanoy & Broad Mountain Railroad, leased to the Philadelphia & Reading from 1861. '
       'Merged into the Mahanoy & Shamokin Railroad in 1870 and conveyed to the Philadelphia & Reading in 1871.')
add('reading-mahanoy-plane', 'Reading: Mahanoy Plane', 'plane',
    path([96200986], (-76.245, 40.792), (-76.232, 40.787)), [96200986],
    ['Mahanoy Plane', 'Frackville'],
    [{'railroad': 'reading', 'from': 1862, 'to': 1932, 'note': MBM}],
    1862, 'abandoned',
    'The inclined plane that lifted Mahanoy Valley coal about 350 feet up Broad Mountain to Frackville. It was 2,410 feet long and in use before June 2, 1862; rebuilt in 1910 at 2,466 feet. The Reading stopped using it in 1932 (Wikipedia gives the day as February 27, 1932, and an opening date of July 16, 1861), its top and bottom connections were removed before 1946, and it was scrapped in early 1952. The line mapped here is the plane together with its head track at Frackville; where exactly the plane began and ended along it has not been measured. The 1893 USGS sheet draws it; the 1950 sheet no longer does.',
    [HEY7, ICC_PR, WP_MP], ['usgs-mahanoy-1893-62k', 'usgs-shenandoah-1950-24k'], 60,
    "OpenStreetMap geometry for an abandoned line. On the 1893 sheet the plane is drawn about 50 m south of this line, within that sheet's error.")
last()['abandoned'] = 1932

add('reading-frackville-mill-creek', 'Reading: Frackville toward Mill Creek (Mahanoy & Broad Mountain Railroad)', 'main',
    path([96200988], (-76.232, 40.787), (-76.213, 40.767)), [96200988],
    ['Frackville'],
    [{'railroad': 'reading', 'from': 1862, 'to': None, 'note': MBM + ' When it was given up has not been found yet.'}],
    1862, 'abandoned',
    "The Mahanoy & Broad Mountain's line from the head of the Mahanoy Plane through Frackville and down toward Mill Creek and St. Clair, built 1861-1862. Pennsylvania Railroad trains used 3.2 miles of it, from Wetherill Junction to Frackville, to reach their Shenandoah line. The 1893 USGS sheet draws it through Frackville. It is abandoned; the year has not been found yet.",
    [ICC_PR, HEY7], ['usgs-mahanoy-1893-62k'], 60, OLD_NOTE)
add('reading-mill-creek-wetherill', 'Reading: Mill Creek, south of Frackville (Mahanoy & Broad Mountain Railroad)', 'main',
    path([898205674], (-76.213, 40.767), (-76.202, 40.754)), [898205674],
    ['Frackville'],
    [{'railroad': 'reading', 'from': 1862, 'to': None, 'note': MBM}],
    1862, 'unknown',
    'The next stretch of the Mahanoy & Broad Mountain line down Mill Creek, built 1861-1862. OpenStreetMap maps this part today as a cycle path named "Schuylkill River Trail"; that has not been confirmed from a trail source, so it is not marked as a rail-trail here yet.',
    [ICC_PR, HEY7], ['usgs-mahanoy-1893-62k'], 60, OLD_NOTE)

gp = verts(96327498)
gp = gp if dist(gp[0], (-76.343, 40.750)) < dist(gp[-1], (-76.343, 40.750)) else gp[::-1]    # start at Gordon
HEAD = lonlat(Sheet(os.path.join(ROOT, 'sheets', 'PA_Pine_Grove_169944_1892_62500.tif')), 3440, 478)   # engine-house symbol on the 1892 sheet
planes = cut(gp, HEAD)[0]
add('reading-gordon-planes', 'Reading: Gordon Planes (Mine Hill & Schuylkill Haven Railroad)', 'plane', planes, [96327498],
    ['Gordon'],
    [{'railroad': 'shortline', 'from': 1854, 'to': 1864, 'note': 'Mine Hill & Schuylkill Haven Railroad.'},
     {'railroad': 'reading', 'from': 1864, 'to': 1896, 'note': 'The Philadelphia & Reading leased the Mine Hill & Schuylkill Haven for 999 years on May 12, 1864.'}],
    1854, 'abandoned',
    'Two inclined planes that carried the Mine Hill & Schuylkill Haven Railroad over Broad Mountain to Gordon and Ashland: Plane 1 was 5,048 feet long and 313 feet high, Plane 2 5,124 feet long and 404 feet high. The first train passed over the unfinished planes on September 16, 1854, and they were completed in 1855. They were used until August 18, 1896, when trouble with cave-ins brought about their abandonment. The 1892 USGS sheet draws the line from Gordon up Rattling Run; the east end mapped here is the engine-house symbol on that sheet, taken to be the head of the upper plane.',
    [HEY4, HEY7], ['usgs-pine-grove-1892-62k'], 80,
    'OpenStreetMap geometry, which is coarse here (long straight segments, tagged as a rough alignment). It runs within about 50 m of the line drawn on the 1892 sheet.')
last()['abandoned'] = 1896

# ---- write -----------------------------------------------------------------------------------
lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(SHEETS_FILE, open(SHEETS_PATH, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(geo['features']), 'line features in data/lines.geojson')
