"""Helpers for building line features from a saved OpenStreetMap extract.

Ways only join where they share a vertex, so no gap is ever bridged by guesswork.
"""
import json
import math
import heapq


def dist(a, b):
    """Distance in km between two (lon, lat) points; good enough at this latitude."""
    return math.hypot((a[0] - b[0]) * 84.4, (a[1] - b[1]) * 111.2)


class Extract:
    def __init__(self, path):
        self.elements = json.load(open(path, encoding='utf8'))['elements']
        self.ways = {w['id']: w for w in self.elements}

    def verts(self, wid):
        return [(round(p['lon'], 7), round(p['lat'], 7)) for p in self.ways[wid]['geometry']]

    def sel(self, pred):
        return [w['id'] for w in self.elements if pred(w['tags'])]

    def path(self, way_ids, a, b, snap_km=0.15):
        """Shortest route along the given ways between the vertices nearest to a and b."""
        adj = {}
        for wid in way_ids:
            g = self.verts(wid)
            for u, v in zip(g, g[1:]):
                w = dist(u, v)
                adj.setdefault(u, []).append((v, w))
                adj.setdefault(v, []).append((u, w))
        s = min(adj, key=lambda n: dist(n, a))
        t = min(adj, key=lambda n: dist(n, b))
        assert dist(s, a) < snap_km and dist(t, b) < snap_km, ('end too far from any way', a, b, dist(s, a), dist(t, b))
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

    def ways_of(self, pts, candidates):
        """Which of the candidate ways a route runs along (two consecutive vertices in common)."""
        pairs = set(zip(pts, pts[1:])) | set(zip(pts[1:], pts))
        out = []
        for wid in candidates:
            g = self.verts(wid)
            if any((u, v) in pairs for u, v in zip(g, g[1:])):
                out.append(wid)
        return out


def cut(pts, *breaks):
    """Splits a route at the vertices nearest to each break point."""
    idx = [0] + [min(range(len(pts)), key=lambda i: dist(pts[i], b)) for b in breaks] + [len(pts) - 1]
    assert idx == sorted(idx), idx
    return [pts[i:j + 1] for i, j in zip(idx, idx[1:])]


def tidy(pts):
    out = []
    for lon, lat in pts:
        p = [round(lon, 5), round(lat, 5)]
        if not out or out[-1] != p:
            out.append(p)
    return out


def km(pts):
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def pieces(X, way_ids, min_km=0.3):
    """Splits a set of ways into connected pieces and returns, for each piece, the route between its two
    farthest-apart dead ends. Used for abandoned lines that OpenStreetMap only has in fragments:
    the gaps between pieces are left empty, never bridged."""
    adj = {}
    for wid in way_ids:
        g = X.verts(wid)
        for u, v in zip(g, g[1:]):
            adj.setdefault(u, set()).add(v)
            adj.setdefault(v, set()).add(u)
    seen, out = set(), []
    for start in adj:
        if start in seen:
            continue
        comp, stack = [], [start]
        seen.add(start)
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        ends = [n for n in comp if len(adj[n]) == 1] or comp
        a, b = max(((p, q) for p in ends for q in ends), key=lambda pq: dist(*pq))
        ids = [w for w in way_ids if X.verts(w)[0] in set(comp)]
        route = X.path(ids, a, b, snap_km=0.01)
        if km(route) >= min_km:
            out.append(route)
    return out
