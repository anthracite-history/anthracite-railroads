"""Stage 3: Western Middle branches that colliery spurs hang on, from the saved OpenStreetMap extract.

Each was found by following OpenStreetMap track from a colliery spur to the mapped network, then drawn over the
USGS sheets and kept only where it follows a drawn railroad and the sheet draws it joining the line it meets.
A candidate for the Cuyler Colliery (an abandoned OpenStreetMap way toward West Mahanoy) did not follow the drawn
track and was left out. The junctions, for the branches and for the spurs on them, are written to data/junctions.json.

    python -I tools/build_wm_colliery_branches.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osmlib import Extract, tidy, km  # noqa: E402
from connectivity import parts, seg_dist_m  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X = Extract(os.path.join(ROOT, 'sources', 'osm-western-middle-2026-11-11.json'))
S = json.load(open(os.path.join(ROOT, 'data', 'sheets.json'), encoding='utf8'))['sheets']


def src(sid):
    s = S[sid]
    return {'title': '%s, 1:%s, %d' % (s['title'], '{:,}'.format(s['scale']), s['year']), 'url': s['url'], 'sheet': sid}


OSM_SRC = {'title': 'OpenStreetMap railway ways (© OpenStreetMap contributors, ODbL), downloaded 2026-11-11',
           'url': 'https://www.openstreetmap.org/copyright'}
WP_LM = {'title': 'Wikipedia, "Lehigh and Mahanoy Railroad", which cites Thomas T. Taber III, Railroads of Pennsylvania Encyclopedia and Atlas (1987) (lead only)',
         'url': 'https://en.wikipedia.org/wiki/Lehigh_and_Mahanoy_Railroad'}
NOTE = 'OpenStreetMap geometry; drawn over the sheets listed, where it follows the drawn railroad.'

# id, name, ways, from, to, joins (line it meets at its "to" end), sheets checked (first shows the junction),
# junction note, towns, owners, opened, abandoned, status, history, extra sources, principal, spurs that hang on it
BRANCHES = [
    ('branch-shamokin-burnside', 'Track from Shamokin up the run toward Burnside', [524543012, 524543010, 524543007, 524543005, 12000633],
     (-76.56817, 40.77836), (-76.5618, 40.78965), 'spur-shamokin-west-reading',
     ['usgs-shamokin-1943-62k', 'usgs-shamokin-1893-62k', 'usgs-shamokin-1969-24k'],
     'The 1893 and 1943 sheets draw this track coming north out of the run and joining the tracks that curve through the west side of Shamokin.',
     ['Shamokin', 'Burnside'],
     [{'railroad': 'unknown', 'from': None, 'to': None, 'note': 'Railroad not identified; OpenStreetMap gives no operator.'}],
     None, None, 'unknown',
     'A track running south from the west side of Shamokin up the run toward Burnside, drawn on the 1893 and 1943 USGS sheets; the Burnside and Sterling colliery spurs continue along it. OpenStreetMap still maps it as track. Which railroad built it, and when, have not been researched yet.',
     [], 'unknown', ['spur-burnside-colliery', 'spur-sterling-colliery']),
    ('prr-shenandoah-division-connerton-lost-creek', 'Pennsylvania: Shenandoah Division, Girardville through Connerton to Lost Creek',
     [428669484, 428669483, 96191905],
     (-76.25892, 40.80208), (-76.25083, 40.79204), 'reading-st-nicholas-ashland',
     ['usgs-ashland-1947-24k', 'usgs-catawissa-1894-62k'],
     'The 1947 sheet draws this track curving down off the hillside and joining the Reading line east of Girardville.',
     ['Girardville', 'Connerton', 'Lost Creek'],
     [{'railroad': 'prr', 'from': None, 'to': None, 'note': 'The 1894 sheet labels it "P.R.R. Shenandoah Div."'},
      {'railroad': 'reading', 'from': None, 'to': None, 'note': 'OpenStreetMap tags the southern part as former Reading track.'},
      {'railroad': 'rbmn', 'from': None, 'to': None, 'note': 'OpenStreetMap names the southern part the Reading Blue Mountain & Northern today.'}],
     None, None, 'unknown',
     'A loop of the Pennsylvania Railroad\'s Shenandoah Division running west from the Reading line near Girardville, around through Connerton and north to Lost Creek. The 1894 USGS sheet labels it "P.R.R. Shenandoah Div." and the 1947 sheet still draws it. Baer\'s PRR chronology says the PRR gave up its lines from Frackville to Shenandoah and Girardville in 1947, and OpenStreetMap tags the southern part as former Reading track that is still in place; how this piece passed from the Pennsylvania to the Reading has not been researched. The north end at Lost Creek is abandoned. Mapped as far east as the Colorado Colliery spur; the 1894 sheet draws the division continuing northeast toward Shenandoah, which is not mapped yet. The Colorado Colliery spur and the track to the Hammond Colliery leave it.',
     [], 'prr', ['spur-colorado-colliery']),
    ('prr-hammond-colliery-track', 'Pennsylvania: track north from the Shenandoah Division toward the Hammond Colliery', [14999412],
     (-76.265656, 40.804325), (-76.2644991, 40.8016038), 'prr-shenandoah-division-connerton-lost-creek',
     ['usgs-catawissa-1894-62k', 'usgs-ashland-1947-24k'],
     'The 1894 sheet draws this track leaving the Shenandoah Division loop and running north toward Lost Creek.',
     ['Lost Creek'],
     [{'railroad': 'prr', 'from': None, 'to': None, 'note': 'Taken to belong to the Pennsylvania line it leaves; not confirmed.'}],
     None, None, 'abandoned',
     "A short track running north from the Pennsylvania Railroad's Shenandoah Division loop toward Lost Creek and the Hammond Colliery, drawn on the 1894 USGS sheet and mapped as abandoned track in OpenStreetMap. When it was built and taken up has not been researched yet.",
     [], 'prr', ['spur-hammond-colliery']),
    ('lv-midvalley-branch', 'Lehigh Valley: Midvalley branch, Montana toward Big Mine Run', [12005953],
     (-76.3531, 40.82295), (-76.30521, 40.81177), 'lv-raven-run-centralia-mount-carmel',
     ['usgs-ashland-1947-24k'],
     'The 1947 sheet draws this track running beside the Lehigh Valley line east of Montana and merging into it. (The 1894 edition, surveyed in 1889 before the branch was built, does not draw it.)',
     ['Centralia', 'Montana', 'Wilburton'],
     [{'railroad': 'lv', 'from': None, 'to': None, 'note': 'The 1947 sheet labels it "Lehigh Valley".'}],
     1892, 1965, 'abandoned',
     'The Lehigh Valley\'s branch from Montana, east of Centralia, west along the ridge toward the Midvalley collieries, labelled "Lehigh Valley" on the 1947 USGS sheet. Wikipedia (citing Taber) says a three-mile line was built in 1892 from Montana Junction to Midvalley Colliery No. 2, and that the Midvalley lines were abandoned by 1965, when the fine coal plant at Midvalley closed; 1965 is the latest year it can have gone. These years are leads, not yet checked against a primary source. The Midvalley Colliery spur leaves its west end.',
     [WP_LM], 'lv', ['spur-midvalley-colliery']),
]

geo_path = os.path.join(ROOT, 'data', 'lines.geojson')
geo = json.load(open(geo_path, encoding='utf8'))
F = {f['properties']['id']: f for f in geo['features']}
jpath = os.path.join(ROOT, 'data', 'junctions.json')
J = json.load(open(jpath, encoding='utf8'))
mine = {b[0] for b in BRANCHES}
spur_ids = {s for b in BRANCHES for s in b[-1]}
J['junctions'] = [r for r in J['junctions'] if r['line'] not in mine and not (r['line'] in spur_ids and r.get('joins') in mine)]
FEATURES = []
for (fid, name, ways, a, b, joins, checked, jnote, towns, owners, opened, abandoned, status, history, extra, principal, spurs) in BRANCHES:
    pts = X.path(ways, a, b)
    FEATURES.append({'type': 'Feature', 'properties': {
        'id': fid, 'name': name, 'kind': 'branch', 'field': 'Western Middle', 'towns': towns, 'owners': owners,
        'principal': principal, 'opened': opened, 'abandoned': abandoned, 'status': status, 'gauge_in': None,
        'collieries': [], 'history': history, 'sources': [OSM_SRC] + [src(s) for s in checked] + extra,
        'located': {'method': 'osm', 'osm': ['way/%d' % w for w in X.ways_of(pts, ways)], 'checked': checked,
                    'accuracy_m': 25 if '24k' in checked[0] else 60, 'note': NOTE}
    }, 'geometry': {'type': 'LineString', 'coordinates': tidy(pts)}})
    J['junctions'].append({'line': fid, 'end': 'end', 'joins': joins, 'kind': 'junction', 'checked': checked[:1], 'note': jnote})
    print('%-46s %4.2f km  joins %s' % (fid, km(pts), joins))

# Spurs that end close enough to their branch to join it directly (the others are joined by data/gap-fills.json).
SPUR_J = {
    'spur-colorado-colliery': ('usgs-catawissa-1894-62k', 'The 1894 sheet draws the colliery tracks leaving the Shenandoah Division loop here.'),
    'spur-hammond-colliery': ('usgs-catawissa-1894-62k', 'The 1894 sheet draws the track north from the loop reaching the colliery buildings at Lost Creek here.'),
    'spur-midvalley-colliery': ('usgs-ashland-1947-24k', 'The 1947 sheet draws the colliery track continuing west from the end of the Lehigh Valley branch here.'),
}
G = {f['properties']['id']: f for f in FEATURES}
for b in BRANCHES:
    for sid in b[-1]:
        if sid not in SPUR_J or sid not in F:
            continue
        ends = [(min(seg_dist_m(e, p, q) for l in parts(G[b[0]]) for p, q in zip(l, l[1:])), which)
                for e, which in ((parts(F[sid])[0][0], 'start'), (parts(F[sid])[0][-1], 'end'))]
        d, which = min(ends)
        if d <= 75:
            J['junctions'].append({'line': sid, 'end': which, 'joins': b[0], 'kind': 'junction', 'checked': [SPUR_J[sid][0]], 'note': SPUR_J[sid][1]})
        print('   %-30s %s end %.0f m from %s' % (sid, which, d, b[0]))

geo['features'] = [f for f in geo['features'] if f['properties']['id'] not in mine] + FEATURES
json.dump(geo, open(geo_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
json.dump(J, open(jpath, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
print(len(FEATURES), 'branches added')
