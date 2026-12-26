"""Which lines on the map are joined to the main-line network.

Main lines, inclined planes and gravity roads are the network's starting points. A spur, branch, siding or
trolley line part counts as joined only through a record in data/junctions.json that names the line it meets
and (for a real junction) the sheet on which the joining track was seen, and whose end really lies within
JOIN_M meters of that line. Being close to a line is not enough: tracks can run side by side without meeting.

    python -I tools/connectivity.py            report only
    python -I tools/connectivity.py --prune    take unjoined parts off the map and list them in not-yet-mapped
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JOIN_M = 75          # a recorded junction's end must lie this close to the line it joins (hand traces are about 50 m off)
ANCHOR_KINDS = ('main', 'plane', 'gravity')
AUTO_TAG = 'Not joined to a mapped line'


def parts(f):
    g = f['geometry']
    return [g['coordinates']] if g['type'] == 'LineString' else list(g['coordinates'])


def seg_dist_m(p, a, b):
    kx, ky = 84400.0 * math.cos(math.radians(p[1])) / math.cos(math.radians(40.8)), 111200.0
    px, py = (p[0] - a[0]) * kx, (p[1] - a[1]) * ky
    bx, by = (b[0] - a[0]) * kx, (b[1] - a[1]) * ky
    t = max(0.0, min(1.0, (px * bx + py * by) / ((bx * bx + by * by) or 1.0)))
    return math.hypot(px - t * bx, py - t * by)


def near(end, line, limit):
    lon0, lat0 = end
    for a, b in zip(line, line[1:]):
        if (min(a[0], b[0]) - 0.002 > lon0 or max(a[0], b[0]) + 0.002 < lon0 or
                min(a[1], b[1]) - 0.002 > lat0 or max(a[1], b[1]) + 0.002 < lat0):
            continue
        if seg_dist_m(end, a, b) <= limit:
            return True
    return False


def load_junctions():
    return json.load(open(os.path.join(ROOT, 'data', 'junctions.json'), encoding='utf8'))['junctions']


def check_junctions(junctions, sheets):
    """Problems with the junction records themselves."""
    probs = []
    for r in junctions:
        tag = '%s %s -> %s' % (r.get('line'), r.get('end'), r.get('joins'))
        if r.get('kind') not in ('junction', 'continuation'):
            probs.append('junction %s: kind must be junction or continuation' % tag)
        if 'at' not in r and r.get('end') not in ('start', 'end'):
            probs.append('junction %s: end must be start or end' % tag)
        if r.get('kind') == 'junction' and not r.get('checked'):
            probs.append('junction %s: name the sheet(s) the joining track was seen on in "checked"' % tag)
        for sid in r.get('checked', []):
            if sid not in sheets:
                probs.append('junction %s: sheet %s is not in sheets.json' % (tag, sid))
        if not r.get('note'):
            probs.append('junction %s: needs a note saying what the sheet shows' % tag)
    return probs


def analyse(features, junctions, limit=JOIN_M):
    """Returns the (feature index, part index) pairs joined to the network, and the junction records whose
    end is not actually near the line they name."""
    index = {f['properties']['id']: i for i, f in enumerate(features)}
    fparts = [parts(f) for f in features]
    joined = {(i, j) for i, f in enumerate(features) for j in range(len(fparts[i]))
              if f['properties']['kind'] in ANCHOR_KINDS}
    usable, stale = [], []
    for r in junctions:
        i, k = index.get(r.get('line')), index.get(r.get('joins'))
        if i is None or k is None:
            continue                      # that line is not on the map (yet); the record waits for it
        if 'at' in r:                     # the end is given by its position; find the part end it names
            ends = [(seg_dist_m(r['at'], q[x], q[x]), jj, q[x]) for jj, q in enumerate(fparts[i]) for x in (0, -1)]
            d, j, e = min(ends, key=lambda t: t[0])
            if d > 25:
                continue                  # that piece is not on the map (yet)
        else:
            j = r.get('part', 0)
            if j >= len(fparts[i]):
                continue
            e = fparts[i][j][0 if r['end'] == 'start' else -1]
        if not any(near(e, other, limit) for other in fparts[k]):
            stale.append(r)
            continue
        usable.append((i, j, k))
    changed = True
    while changed:
        changed = False
        for i, j, k in usable:
            if (i, j) not in joined and any((k, m) in joined for m in range(len(fparts[k]))):
                joined.add((i, j))
                changed = True
    return joined, stale


def main():
    prune = '--prune' in sys.argv
    lines_path = os.path.join(ROOT, 'data', 'lines.geojson')
    geo = json.load(open(lines_path, encoding='utf8'))
    feats = geo['features']
    sheets = json.load(open(os.path.join(ROOT, 'data', 'sheets.json'), encoding='utf8'))['sheets']
    junctions = load_junctions()
    probs = check_junctions(junctions, sheets)
    joined, stale = analyse(feats, junctions)
    for r in stale:
        probs.append('junction %s %s -> %s: that end is more than %d m from the line it names' % (r['line'], r['end'], r['joins'], JOIN_M))
    for msg in probs:
        print('PROBLEM', msg)
    keep, dropped = [], []
    for i, f in enumerate(feats):
        ps = parts(f)
        ok = [p for j, p in enumerate(ps) if (i, j) in joined]
        if len(ok) < len(ps):
            dropped.append((f['properties'], len(ps) - len(ok), len(ps)))
        if not ok:
            continue
        if len(ok) < len(ps):
            f['geometry'] = ({'type': 'LineString', 'coordinates': ok[0]} if len(ok) == 1 else
                             {'type': 'MultiLineString', 'coordinates': ok})
        keep.append(f)
    for p, n, total in dropped:
        print('%-10s %-45s %d of %d part(s) not joined (no checked junction)' % (p['kind'], p['id'], n, total))
    print('%d of %d features have unjoined parts; %d would be removed entirely' %
          (len(dropped), len(feats), sum(1 for _, n, t in dropped if n == t)))
    if probs:
        return 1
    if not prune:
        return 1 if dropped else 0
    geo['features'] = keep
    json.dump(geo, open(lines_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
    nym_path = os.path.join(ROOT, 'data', 'not-yet-mapped.json')
    nym = json.load(open(nym_path, encoding='utf8'))
    on_map = {f['properties']['id'] for f in keep}
    redo = {p['id'] for p, _, _ in dropped}
    id_of = lambda it: it['why'].rsplit('Its id was ', 1)[-1].rstrip('.')
    # keep earlier entries for lines still off the map; replace entries for lines pruned now, drop ones now joined
    # (an entry for some pieces of a line stays while the rest of the line is on the map: those pieces were cut off it)
    nym['items'] = [it for it in nym['items'] if not it['name'].startswith(AUTO_TAG)
                    or (id_of(it) not in redo and (id_of(it) not in on_map or it['name'].endswith(' pieces)')))]
    for p, n, total in dropped:
        whole = n == total
        nym['items'].append({
            'name': '%s: %s%s' % (AUTO_TAG, p['name'], '' if whole else ' (%d of %d pieces)' % (n, total)),
            'railroad': p['owners'][0]['railroad'], 'field': p['field'],
            'why': ('No junction with a mapped line has been seen on a named map for it (being near a line is not enough), so it is '
                    'kept off the map until one is checked and recorded in data/junctions.json. Its id was %s.') % p['id'],
            'leads': [s['title'] for s in p['sources'][:2]]})
    json.dump(nym, open(nym_path, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
    print('pruned; not-yet-mapped now has', len(nym['items']), 'items')
    return 0


if __name__ == '__main__':
    sys.exit(main())
