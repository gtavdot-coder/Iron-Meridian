#!/usr/bin/env python3
"""Last step after sealanes.py and portlanes.mjs: takes the sea lanes off the land.

Those two work on the game's coarse ship grid (8 map units), so a lane could cut across a cape or a whole peninsula. This one
works on the 2 unit country grid: junctions on land move to the water, lanes that touch land are drawn again around it, and those
the other lanes already make up for are dropped. Run from the repository root:  python3 tools/map/offshore.py   (needs numpy, scipy)
"""
import base64, heapq, json, math, re
import numpy as np
from scipy import ndimage as nd

s = open('index.html', encoding='utf8', newline='').read()
m = re.search(r'(id="mapd">)([\s\S]*?)(</script>)', s)
d = json.loads(m[2])
r = np.frombuffer(base64.b64decode(d['runs']), '<u2')
W, H, CS = d['GW'], d['GH'], d['CS']
land = np.repeat(r[::2].astype(int) - 1, r[1::2]).reshape(H, W) >= 0
# real straits and canals too narrow for the grid, as lon, lat
NARROW = [[(25.4, 39.8), (26.2, 40.05), (26.7, 40.45), (28, 40.7), (29, 41), (29.15, 41.25), (29.4, 41.6)], [(32.35, 31.6), (32.3, 30.8), (32.55, 29.9), (33.2, 28.6)],
          [(42.6, 14), (43.3, 12.6), (44.5, 12)], [(10.7, 56.6), (10.9, 56.0), (10.9, 55.4), (11, 54.9), (11.2, 54.5)], [(12.5, 56.3), (12.7, 55.9), (12.6, 55.3)],
          [(36.5, 44.8), (36.6, 45.2), (36.8, 45.6)], [(-79.9, 9.6), (-79.6, 9.1), (-79.4, 8.7)]]
def cell(lo, la): return ((lo + 180) / 360 * W, (910.86 - 325.95 * math.log(math.tan(math.pi / 4 + math.radians(la) / 2))) / CS)
passage = np.zeros((H, W), bool)
for line in NARROW:
    f = [cell(*q) for q in line]
    for (ax, ay), (bx, by) in zip(f, f[1:]):
        for k in range(61): passage[int(ay + (by - ay) * k / 60), int(ax + (bx - ax) * k / 60)] = True
sea = ~land
lab, n = nd.label(sea | passage, np.ones((3, 3)))
off = nd.distance_transform_edt(sea)
cost = np.where(sea, np.where(off < 1.5, 4, 1 + .5 * np.clip((3 - off) / 2, 0, 1)), np.where(passage, 1.5, 60.0))
wet = sea | passage
c = lambda x, y: (min(H - 1, int(y / CS)), min(W - 1, int(x / CS)))
near = nd.distance_transform_edt(~sea, return_distances=False, return_indices=True)
L = [(e[0], e[1], list(zip(e[2::2], e[3::2]))) for e in d['lanes']]
# junctions: on land they move to the closest water
at = {}
for a, b, p in L: at.setdefault(a, p[0]); at.setdefault(b, p[-1])
moved = {}
for k, (x, y) in at.items():
    q = c(x, y)
    if not wet[q]:
        Y, X = near[0][q], near[1][q]; moved[k] = (round((X + .5) * CS, 1), round((Y + .5) * CS, 1))
def dry(p):
    t = 0
    for (ax, ay), (bx, by) in zip(p, p[1:]):
        k = max(1, int(math.dist((ax, ay), (bx, by)) / .2))
        for i in range(k + 1): t += not wet[c(ax + (bx - ax) * i / k, ay + (by - ay) * i / k)]
    return t * .2
# how long it hugs the coast, not counting the way in and out of port
def tight(p):
    t = mx = 0
    for (ax, ay), (bx, by) in zip(p, p[1:]):
        k = max(1, int(math.dist((ax, ay), (bx, by)) / .5))
        for i in range(k):
            t = t + math.dist((ax, ay), (bx, by)) / k if off[c(ax + (bx - ax) * i / k, ay + (by - ay) * i / k)] < 1.5 else 0; mx = max(mx, t)
    return mx
def length(p): return sum(math.dist(a, b) for a, b in zip(p, p[1:]))
N8 = [(a, b, math.hypot(a, b)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
def route(A, B, pad):
    a, b = c(*A), c(*B); y0, y1 = max(0, min(a[0], b[0]) - pad), min(H, max(a[0], b[0]) + pad + 1); x0, x1 = max(0, min(a[1], b[1]) - pad), min(W, max(a[1], b[1]) + pad + 1)
    g = {a: 0}; via = {}; h = [(0, a)]; done = set()
    while h:
        _, q = heapq.heappop(h)
        if q in done: continue
        done.add(q)
        if q == b: break
        for i, j, l in N8:
            z = (q[0] + i, q[1] + j)
            if not (y0 <= z[0] < y1 and x0 <= z[1] < x1): continue
            l *= (cost[q] + cost[z]) / 2
            # no slipping between two land cells that touch at a corner
            if i and j and not wet[q[0], z[1]] and not wet[z[0], q[1]]: l += 30
            v = g[q] + l
            if v < g.get(z, 1e9): g[z] = v; via[z] = q; heapq.heappush(h, (v + math.dist(z, b), z))
    k = [b]
    while k[-1] != a: k.append(via[k[-1]])
    k.reverse(); p = [A] + [((x + .5) * CS, (y + .5) * CS) for y, x in k[1:-1]] + [B]
    # straighten it wherever that stays on water, and not closer to the coast than the way itself
    def fine(i, j):
        A, B = p[i], p[j]; n = max(1, int(math.dist(A, B) / .3)); lim = max(cost[c(*q)] for q in p[i:j + 1]) + .01
        return all(cost[c(A[0] + (B[0] - A[0]) * t / n, A[1] + (B[1] - A[1]) * t / n)] <= lim for t in range(n + 1))
    out = [p[0]]; i = 0
    while i < len(p) - 1:
        j = min(len(p) - 1, i + 60)
        while j > i + 1 and not fine(i, j): j -= 1
        out.append(p[j]); i = j
    return out, g[b]
good = []; bad = []
for a, b, p in L:
    q = list(p)
    if a in moved: q[0] = moved[a]
    if b in moved: q[-1] = moved[b]
    (bad if dry(q) > .3 or tight(q) > 6 or a in moved and len(q) == 2 else good).append((a, b, q))
G = {}
def link(a, b, l): G.setdefault(a, []).append((b, l)); G.setdefault(b, []).append((a, l))
for a, b, p in good: link(a, b, length(p))
def along(a, b, lim):
    g = {a: 0}; h = [(0, a)]
    while h:
        v, q = heapq.heappop(h)
        if q == b: return v
        if v > g[q]: continue
        for z, l in G.get(q, []):
            if v + l < min(g.get(z, 1e9), lim): g[z] = v + l; heapq.heappush(h, (v + l, z))
    return 1e9
new = []
for a, b, p in bad:
    if a == b: continue
    q, w = route(p[0], p[-1], 25)
    if dry(q) > 1: q, w = min((q, w), route(p[0], p[-1], 90), key=lambda t: t[1])
    new.append((w, a, b, q))
dropped = 0; left = []
for w, a, b, p in sorted(new, key=lambda t: t[0]):
    l = length(p)
    if along(a, b, l * 1.25 + 2) < l * 1.25 + 2: dropped += 1; continue
    good.append((a, b, p)); link(a, b, l)
    if dry(p) > 1: left.append((round(dry(p), 1), min(d['provs'], key=lambda z: math.dist(z[2:4], p[len(p) // 2]))[0]))
print('junctions moved', len(moved), 'lanes redrawn', len(new) - dropped, 'dropped', dropped, 'still over land', sorted(left, reverse=True))
d['lanes'] = [[a, b] + [round(float(v), 1) for q in p for v in q] for a, b, p in good]
s = s[:m.start(2)] + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + s[m.end(2):]
open('index.html', 'w', encoding='utf8', newline='').write(s)
