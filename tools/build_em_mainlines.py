"""Builds the Eastern Middle field main-line features from the saved OpenStreetMap extract.

Every line was drawn over the 1893-1894 USGS 1:62,500 sheets and checked by eye before being accepted.
Lines that could not be checked (built after the 1889 survey, or not drawn on it) are left in
data/not-yet-mapped.json instead. Dates and owners come from the sources listed on each feature.

    python -I tools/build_em_mainlines.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, cut, tidy, km  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-eastern-middle-2026-11-12.json'))
NOT_YARD = lambda t: t.get('service') not in ('yard', 'siding', 'crossover')
RAIL = X.sel(lambda t: t['railway'] == 'rail' and NOT_YARD(t))
ANY = X.sel(NOT_YARD)
READING = X.sel(lambda t: t.get('old_railway_operator') == 'Reading' and NOT_YARD(t))

SHEETS = json.load(open(os.path.join(ROOT, 'data', 'sheets.json'), encoding='utf8'))['sheets']
TITLE = {
    'usgs-hazleton-1893-62k': 'USGS Hazleton, PA 1:62,500 quadrangle, 1893 edition (surveyed 1889)',
    'usgs-mahanoy-1893-62k': 'USGS Mahanoy, PA 1:62,500 quadrangle, 1893',
    'usgs-catawissa-1894-62k': 'USGS Catawissa, PA 1:62,500 quadrangle, 1894 edition (surveyed 1889)',
}


def sheet_src(sid):
    return {'title': TITLE[sid], 'url': SHEETS[sid]['url'], 'sheet': sid}


HEY = 'https://thehopkinthomasproject.com/TheHopkinThomasProject/CoalFireIronSteel/Appendices/HeydingerSegments/'
HEY_T = 'Earl J. Heydinger, "Railroads of the First and Second Anthracite Coal Fields of Pennsylvania", Railway & Locomotive Historical Society Bulletin '
HEY6 = {'title': HEY_T + '108, pp. 19-28 (Little Schuylkill; Catawissa)', 'url': HEY + 'HeydingerSeg6.htm'}
HEY8 = {'title': HEY_T + '109, pp. 18-29 (Beaver Meadow; Hazleton; Lehigh & Mahanoy; Danville, Hazleton & Wilkes-Barre)', 'url': HEY + 'HeydingerSeg8.htm'}
OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-12',
           'url': 'https://www.openstreetmap.org/copyright'}
PENNDOT = {'title': 'PennDOT open data, rail lines layer (operator and line name today), downloaded 2026-11-12',
           'url': 'https://gis.penndot.pa.gov/arcgis/rest/services/opendata/raillines/MapServer/0'}
ICC_LV = {'title': 'Interstate Commerce Commission, Valuation Reports, vol. 34, Lehigh Valley Railroad (corporate history tables, as transcribed by WikiProject Trains)',
          'url': 'https://en.wikipedia.org/wiki/Wikipedia:WikiProject_Trains/ICC_valuations/Lehigh_Valley_Railroad'}
WP_LM = {'title': 'Wikipedia, "Lehigh and Mahanoy Railroad" (lead only; not yet checked against a primary source)',
         'url': 'https://en.wikipedia.org/wiki/Lehigh_and_Mahanoy_Railroad'}

FEATURES = []
ACTIVE = "OpenStreetMap geometry (drawn from current imagery); it follows PennDOT's rail layer and the railroad drawn on the old USGS sheet."
OLD = ('OpenStreetMap geometry for an abandoned line. Checked against the 1:62,500 sheet, where it follows the drawn '
       'railroad; not yet checked on a 1:24,000 sheet.')


def add(fid, name, kind, pts, candidates, towns, owners, opened, status, history, sources, checked, accuracy, note,
        principal, field='Eastern Middle', abandoned=None):
    ways = X.ways_of(pts, candidates)
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': kind, 'field': field, 'towns': towns, 'owners': owners, 'principal': principal,
        'opened': opened, 'abandoned': abandoned, 'status': status, 'gauge_in': None, 'collieries': [], 'history': history,
        'sources': [OSM_SRC] + [sheet_src(s) for s in checked] + sources,
        'located': {'method': 'osm', 'osm': ['way/%d' % w for w in ways], 'checked': checked, 'accuracy_m': accuracy, 'note': note}
    }, 'geometry': {'type': 'LineString', 'coordinates': tidy(pts)}})
    print('%-40s %5.1f km  %2d OSM ways' % (fid, km(pts), len(ways)))


LV_LATER = [{'railroad': 'conrail', 'from': 1976, 'to': None},
            {'railroad': 'ns', 'from': None, 'to': None,
             'note': 'Norfolk Southern (operator from PennDOT); presumably since the 1999 division of Conrail, but not yet sourced for this line.'}]
WEATHERLY = (-75.8485, 40.9462)

# ---- Beaver Meadow Railroad ------------------------------------------------------------------
BM = 'Beaver Meadow Railroad, merged into the Lehigh Valley on July 8, 1864.'
BM_HIST = ('The Beaver Meadow Railroad opened in November 1836 ("The Beaver Meadow Railroad opened and beside some bottles of champagne", '
           'the Beaver Meadow Register noted on November 5), carrying coal from the Beaver Meadow mines past Weatherly to the Lehigh '
           'Canal at Parryville. Floods closed it from January to August 1841 and again in 1850. It merged into the Lehigh Valley on '
           'July 8, 1864, bringing that railroad its first coal lands. ')
add('lv-beaver-meadow-weatherly', 'Lehigh Valley: Beaver Meadow to Weatherly (Beaver Meadow Railroad)', 'main',
    X.path([96779595], (-75.9170, 40.9268), WEATHERLY), [96779595], ['Beaver Meadow', 'Weatherly'],
    [{'railroad': 'shortline', 'from': 1836, 'to': 1864, 'note': BM},
     {'railroad': 'lv', 'from': 1864, 'to': 1938}],
    1836, 'abandoned',
    BM_HIST + 'The 1893 USGS sheet labels this stretch "Beaver Meadow Br. of L. Val. R.R." Heydinger, writing in 1956, notes it as an abandoned line above Weatherly and says the scrapping occurred in 1938.',
    [HEY8], ['usgs-hazleton-1893-62k'], 60, OLD, 'lv', abandoned=1938)

add('lv-weatherly-penn-haven', 'Lehigh Valley: Weatherly down Black Creek toward Penn Haven (Beaver Meadow Railroad)', 'main',
    X.path(RAIL, WEATHERLY, (-75.7447, 40.9418)), RAIL, ['Weatherly', 'Penn Haven Junction'],
    [{'railroad': 'shortline', 'from': 1836, 'to': 1864, 'note': BM},
     {'railroad': 'lv', 'from': 1864, 'to': 1976}] + LV_LATER,
    1836, 'active',
    BM_HIST + 'The Hazleton Railroad also used about six miles of it to reach its own wharf at Penn Haven until 1852. The 1893 USGS sheet draws it along Black Creek. It is in service today as Norfolk Southern\'s Ashmore Secondary.',
    [HEY8, PENNDOT], ['usgs-hazleton-1893-62k'], 10, ACTIVE + ' The east end is the edge of the 1893 Hazleton sheet.', 'lv')

# ---- Hazleton Railroad -----------------------------------------------------------------------
add('lv-hazleton-weatherly', 'Lehigh Valley: Hazleton to Stockton and Weatherly (Hazleton Railroad)', 'main',
    X.path(RAIL, (-75.9827, 40.9533), WEATHERLY), RAIL, ['Hazleton', 'Stockton', 'Lumber Yard', 'Weatherly'],
    [{'railroad': 'shortline', 'from': 1838, 'to': 1868, 'note': 'Hazleton Railroad (incorporated March 18, 1836), owned with the Hazleton Coal Company.'},
     {'railroad': 'lv', 'from': 1868, 'to': 1976, 'note': 'Merged into the Lehigh Valley soon after June 1, 1868.'}] + LV_LATER,
    1838, 'active',
    'Ario Pardee located the Hazleton Railroad in 1836; it ran from Hazleton to Weatherly and used six miles of the Beaver Meadow road to reach the Hazleton company\'s wharf on the Lehigh Canal at Penn Haven. Its first coal left Penn Haven on May 14, 1838. Between Lumber Yard and the Buck Mountain Railroad crossing, today\'s track swings in a loop up to about 400 m away from the line drawn on the 1893 USGS sheet, which ran straighter along Hazle Creek; the loop is presumably a later relocation. Elsewhere the two agree. It is in service today as Norfolk Southern\'s Hazleton Industrial Track and Ashmore Secondary.',
    [HEY8, PENNDOT], ['usgs-hazleton-1893-62k'], 10,
    ACTIVE + ' Between Lumber Yard and the Buck Mountain R.R. crossing it is today\'s track, not the 1893 alignment (see the history).', 'lv')

# ---- Lehigh & Mahanoy (Quakake) --------------------------------------------------------------
add('lv-quakake-black-creek-delano', 'Lehigh Valley: Black Creek Junction to Quakake and Delano (Quakake Railroad / Mahanoy Branch)', 'main',
    X.path([57019836], (-75.8211, 40.9314), (-76.0660, 40.8397)), [57019836], ['Black Creek Junction', 'Hudsondale', 'Quakake', 'Delano'],
    [{'railroad': 'shortline', 'from': 1858, 'to': 1866, 'note': 'Quakake Railroad (chartered April 25, 1857); sold under foreclosure in 1862 and reorganized as the Lehigh & Mahanoy Railroad.'},
     {'railroad': 'lv', 'from': 1866, 'to': None, 'note': 'The Lehigh & Mahanoy merged into the Lehigh Valley on June 30, 1866 and the line became its Mahanoy Branch. When it was given up has not been found yet.'}],
    1858, 'abandoned',
    'The Quakake Railroad followed a grade first made around 1840 by the Little Schuylkill & Susquehanna for its Lehigh Branch. It opened on August 25, 1858 from Black Creek Junction on the Beaver Meadow Railroad up Quakake Creek, giving the Catawissa line a route to New York; the Lehigh & Mahanoy then carried it west through Delano into the Mahanoy Valley. The ICC valuation gives the Quakake line from Black Creek Junction to Pine Junction as 16.66 miles, about the length mapped here. The 1893 USGS sheet labels it "Mahanoy Branch of Lehigh Valley Railroad". It is abandoned; the year has not been found yet.',
    [HEY6, HEY8, ICC_LV, WP_LM], ['usgs-hazleton-1893-62k', 'usgs-mahanoy-1893-62k'], 60, OLD, 'lv')

# ---- Lehigh Valley around Hazleton -----------------------------------------------------------
LV_NODATE = 'Opening year and builder not found yet, so the line is shown for every year until they are.'
add('lv-hazleton-audenried-delano', 'Lehigh Valley: Hazleton to Audenried and McAdoo, toward Delano (Hazleton & Delano Branch)', 'main',
    X.path(RAIL, (-75.9795, 40.9496), (-76.0329, 40.8639)), RAIL, ['Hazleton', 'Audenried', 'McAdoo', 'Kelayres'],
    [{'railroad': 'lv', 'from': None, 'to': 1976, 'note': LV_NODATE}, {'railroad': 'conrail', 'from': 1976, 'to': None},
     {'railroad': 'rbmn', 'from': None, 'to': None, 'note': 'Reading Blue Mountain & Northern (operator from PennDOT; the first kilometre at Hazleton is Norfolk Southern). When RBMN took over has not been found yet.'}],
    None, 'active',
    'The Lehigh Valley\'s line south from Hazleton past Audenried and McAdoo toward Delano, labelled "Hazleton and Delano Br. of Lehigh Val. R.R." on the 1893 USGS sheet. ' + LV_NODATE + ' It is in service today, mostly as the Reading Blue Mountain & Northern\'s Catawissa and Hazleton Industrial Track.',
    [PENNDOT], ['usgs-hazleton-1893-62k', 'usgs-mahanoy-1893-62k'], 10, ACTIVE, 'lv')

west = X.path(ANY, (-76.0053, 40.9534), (-76.0968, 40.9668))
active_part, gone_part = cut(west, (-76.0290, 40.9713))
add('lv-hazleton-west-hazleton', 'Lehigh Valley: Hazleton to West Hazleton (Pottsville Branch)', 'main', active_part, ANY,
    ['Hazleton', 'West Hazleton'],
    [{'railroad': 'lv', 'from': None, 'to': 1976, 'note': LV_NODATE}] + LV_LATER,
    None, 'active',
    'The start of the Lehigh Valley\'s line west from Hazleton to Tomhicken, labelled "Lehigh Valley Railroad, Pottsville Branch" on the 1893 USGS sheet; OpenStreetMap notes it as the original Hazleton Branch. ' + LV_NODATE + ' This part is in service today as Norfolk Southern\'s West Hazleton Industrial Track.',
    [PENNDOT], ['usgs-mahanoy-1893-62k'], 10, ACTIVE + ' The west end is where PennDOT\'s line ends.', 'lv')
add('lv-west-hazleton-tomhicken', 'Lehigh Valley: West Hazleton to Tomhicken (Pottsville Branch)', 'main', gone_part, ANY,
    ['West Hazleton', 'Tomhicken'],
    [{'railroad': 'lv', 'from': None, 'to': None, 'note': LV_NODATE + ' When it was given up has not been found yet.'}],
    None, 'abandoned',
    'The Lehigh Valley\'s line from West Hazleton down Black Creek to Tomhicken, where it met the Danville, Hazleton & Wilkes-Barre. The 1893 USGS sheet labels it "Lehigh Valley Railroad, Pottsville Branch". ' + LV_NODATE + ' It is abandoned; the year has not been found yet.',
    [], ['usgs-mahanoy-1893-62k'], 60, OLD, 'lv')

# ---- Danville, Hazleton & Wilkes-Barre (Pennsylvania) -----------------------------------------
DHWB = [{'railroad': 'shortline', 'from': 1869, 'to': 1872, 'note': 'Danville, Hazleton & Wilkes-Barre Railroad (incorporated 1859 as the Wilkes-Barre & Pittston; renamed April 10, 1867).'},
        {'railroad': 'prr', 'from': 1872, 'to': None, 'note': 'Leased to the Pennsylvania Railroad on March 1, 1872; after foreclosure, reorganized on May 1, 1878 and leased again for fifty years. When it was given up has not been found yet.'}]
DHWB_HIST = ('Grading of the Danville, Hazleton & Wilkes-Barre began on October 10, 1867, and the 45-mile line from Tomhicken to Sunbury '
             'opened on November 4, 1869. The Pennsylvania Railroad leased it in 1872, giving the PRR its own line into the Hazleton '
             'coal region. ')
add('prr-tomhicken-rock-glen', 'Pennsylvania: Tomhicken to Derringer and Rock Glen (Danville, Hazleton & Wilkes-Barre)', 'main',
    X.path([57024042], (-76.0968, 40.9668), (-76.1810, 40.9560)), [57024042], ['Tomhicken', 'Derringer', 'Gowen', 'Rock Glen'],
    DHWB, 1869, 'abandoned',
    DHWB_HIST + 'The 1893 USGS sheet labels it "Pennsylvania Railroad" along Black Creek. It is abandoned; the year has not been found yet.',
    [HEY8], ['usgs-mahanoy-1893-62k'], 60, OLD, 'prr')
add('prr-rock-glen-west', 'Pennsylvania: Rock Glen west toward Sunbury (Danville, Hazleton & Wilkes-Barre)', 'main',
    X.path([10664432], (-76.1810, 40.9560), (-76.3125, 40.9744)), [10664432], ['Rock Glen', 'Mainville'],
    DHWB, 1869, 'abandoned',
    DHWB_HIST + 'The 1893-1894 USGS sheets draw it west from Rock Glen along Scotch Run. Mapped only as far as the end of the OpenStreetMap way; the rest of the way to Sunbury is not mapped yet. It is abandoned; the year has not been found yet.',
    [HEY8], ['usgs-mahanoy-1893-62k', 'usgs-catawissa-1894-62k'], 60, OLD, 'prr', field='Outlet')

# ---- Catawissa Railroad (Reading) ------------------------------------------------------------
add('reading-catawissa-tamanend-west', 'Reading: Catawissa Railroad, Tamanend west toward Catawissa', 'main',
    X.path(READING, (-76.0340, 40.8714), (-76.3121, 40.9487)), READING, ['Tamanend', 'Ringtown', 'Shuman', 'Mainville'],
    [{'railroad': 'shortline', 'from': 1854, 'to': 1872, 'note': 'Catawissa, Williamsport & Erie Railroad (the old Little Schuylkill & Susquehanna, renamed March 20, 1849); reorganized as the Catawissa Railroad on March 21, 1860.'},
     {'railroad': 'reading', 'from': 1872, 'to': None, 'note': 'Leased to the Philadelphia & Reading on November 1, 1872. When this stretch was given up has not been found yet.'}],
    1854, 'abandoned',
    'The Little Schuylkill & Susquehanna graded this line around 1838-1841 but laid no rail before the 1841 depression. Reorganized as the Catawissa, Williamsport & Erie, it opened in 1854: a construction train is dated to Tamaqua on July 4, and the first passenger train left Catawissa on July 16. Its wooden trestles were replaced with steel in 1896-97 and with fills in 1922-27. The 1893-1894 USGS sheets label it "Philadelphia and Reading Railroad, Catawissa Division". This stretch is abandoned; the year has not been found yet. Mapped only as far as the end of the OpenStreetMap ways.',
    [HEY6], ['usgs-mahanoy-1893-62k', 'usgs-catawissa-1894-62k'], 60, OLD, 'reading', field='Outlet')

# ---- write -----------------------------------------------------------------------------------
lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(lines_path, encoding='utf8'))
mine = {f['properties']['id'] for f in FEATURES}
geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'Eastern Middle features;', len(geo['features']), 'line features in data/lines.geojson')
