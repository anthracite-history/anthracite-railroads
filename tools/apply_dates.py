"""Applies data/date-research.json to data/lines.geojson: sets the opening and abandonment years found by date
research, adds their sources and a sentence to each line's history. Safe to run more than once. Run after the
build scripts and before tools/close_gaps.py.

    python -I tools/apply_dates.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    lp = os.path.join(ROOT, 'data', 'lines.geojson')
    geo = json.load(open(lp, encoding='utf8'))
    F = {f['properties']['id']: f for f in geo['features']}
    R = json.load(open(os.path.join(ROOT, 'data', 'date-research.json'), encoding='utf8'))
    done = 0
    for e in R['lines']:
        f = F.get(e['line'])
        if not f:
            print('  missing line:', e['line'])
            continue
        p = f['properties']
        for k in ('opened', 'abandoned'):
            if k in e:
                p[k] = e[k]
        if 'owners' in e:
            p['owners'] = [o for o in p['owners'] if o['railroad'] not in {x['railroad'] for x in e['owners']}] + e['owners']
            p['owners'].sort(key=lambda o: (o['from'] is None, o['from'] or 0))
        h = p['history']
        for d in e.get('drop', []):
            h = h.replace(d, '')
        if e['add'] not in h:
            h = h.rstrip() + ' ' + e['add']
        p['history'] = h.replace('  ', ' ').strip()
        urls = {s.get('url') for s in p['sources']}
        titles = {s['title'] for s in p['sources']}
        for sid in e['sources']:
            s = R['sources'][sid]
            if s['url'] not in urls and s['title'] not in titles:
                p['sources'].append(dict(s))
        done += 1
    json.dump(geo, open(lp, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
    print('%d lines given researched dates' % done)


if __name__ == '__main__':
    main()
