#!/usr/bin/env python3
"""Draws sea lanes between neighbouring ports and writes them into the map data in index.html.

Ships follow these. Each lane is [a, b, x1, y1, ...]: two port cities, then every point from port to port.
Run from the repository root:  python3 tools/map/sealanes.py   (needs numpy and scipy)
"""
import base64, heapq, json, math, re
import numpy as np
from scipy import ndimage as nd

s = open('index.html', encoding='utf8', newline='').read()
m = re.search(r'(id="mapd">)([\s\S]*?)(</script>)', s)
d = json.loads(m[2])
r = np.frombuffer(base64.b64decode(d['runs']), '<u2')
W, H, CS = d['GW'], d['GH'], d['CS']
P = np.repeat(r[::2].astype(int) - 1, r[1::2]).reshape(H, W)
pr = d['provs']
# the game's own ship grid: 4 x 4 cells, water when under half is land
h4 = math.ceil(H / 4) * 4
q = np.zeros((h4, W), int); q[:H] = P >= 0
big = (q.reshape(h4 // 4, 4, W // 4, 4).sum((1, 3)) < 8)
# narrow straits and canals that this coarse grid closes; the game opens the same cells
STRAITS = [[(25.4, 39.8), (26.5, 40.3), (28, 40.7), (29.1, 41.05), (29.6, 41.7)], [(32.3, 31.8), (32.5, 30), (33.4, 28.2)], [(42.6, 14), (43.3, 12.6), (44.5, 12), (46, 12)]]
cells = set()
for line in STRAITS:
    f = [((lo + 180) / 360 * W / 4, (910.86 - 325.95 * math.log(math.tan(math.pi / 4 + math.radians(la) / 2))) / CS / 4) for lo, la in line]
    for (ax, ay), (bx, by) in zip(f, f[1:]):
        for k in range(41): cells.add((int(ay + (by - ay) * k / 40), int(ax + (bx - ax) * k / 40)))
cells = sorted(c for c in cells if not big[c])
for c in cells: big[c] = True
d['straits'] = [int(y * (W // 4) + x) for y, x in cells]
# and land that the coarse grid leaves a gap in: the Malay Peninsula
f = [((lo + 180) / 360 * W / 4, (910.86 - 325.95 * math.log(math.tan(math.pi / 4 + math.radians(la) / 2))) / CS / 4) for lo, la in [(99.2, 13), (98.9, 11), (98.9, 9), (100, 7.2), (101.5, 5.3), (102.4, 3.8), (103.2, 2.4)]]
shut = set()
for (ax, ay), (bx, by) in zip(f, f[1:]):
    for k in range(81):
        y, x = int(ay + (by - ay) * k / 80), int(ax + (bx - ax) * k / 80)
        shut.add((y, x))
shut = sorted(shut)
# steps between diagonal cells would still leak, so fill the corner with more land in it
for (ay, ax), (by, bx) in zip(shut, shut[1:]):
    if ax != bx and ay != by: shut.append(max(((ay, bx), (by, ax)), key=lambda c: q.reshape(h4 // 4, 4, W // 4, 4).sum((1, 3))[c]))
shut = sorted({c for c in shut if big[c] and q.reshape(h4 // 4, 4, W // 4, 4).sum((1, 3))[c] > 0})
for c in shut: big[c] = False
d['shut'] = [int(y * (W // 4) + x) for y, x in shut]
print('opened', len(cells), 'shut', len(shut))
sail = np.repeat(np.repeat(big, 4, 0), 4, 1)[:H]
sea = P < 0
off = nd.distance_transform_edt(sea)
cost = np.where(sea, 1 + 2.2 * np.clip((5 - off) / 5, 0, 1), 40.0)
for y, x in cells: cost[y * 4:y * 4 + 4, x * 4:x * 4 + 4] = np.minimum(cost[y * 4:y * 4 + 4, x * 4:x * 4 + 4], 3)
ok = sail
lab, n = nd.label(ok)
main = np.bincount(lab[ok]).argmax()
ok = lab == main
print('open water', ok.sum(), 'of', sail.sum())
# one starting cell for every coastal city that a ship can reach
port = {}
idx = nd.distance_transform_edt(~(ok & sea), return_distances=False, return_indices=True)
near = set(P[(nd.binary_dilation(sea & ok)) & (P >= 0)].tolist())
for i, p in enumerate(pr):
    x, y = min(W - 1, int(p[2] / CS)), min(H - 1, int(p[3] / CS))
    Y, X = idx[0][y, x], idx[1][y, x]
    if i in near and math.hypot(X - x, Y - y) < 9: port[i] = (Y, X)
print('ports', len(port))
N8 = [(a, b, math.hypot(a, b)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
D = np.full((H, W), 1e9); O = np.full((H, W), -1); B = {}
hq = []
for i, (y, x) in port.items():
    if D[y, x] > 0: D[y, x] = 0; O[y, x] = i; heapq.heappush(hq, (0, y, x))
while hq:
    g, y, x = heapq.heappop(hq)
    if g > D[y, x]: continue
    for a, b, l in N8:
        Y, X = y + a, x + b
        if not (0 <= Y < H and 0 <= X < W) or not ok[Y, X]: continue
        v = g + l * (cost[y, x] + cost[Y, X]) / 2
        if v < D[Y, X] - 1e-9: D[Y, X] = v; O[Y, X] = O[y, x]; B[Y, X] = (y, x); heapq.heappush(hq, (v, Y, X))
meet = {}
for y in range(H):
    for x in range(W):
        if O[y, x] < 0: continue
        for a, b in ((0, 1), (1, 0), (1, 1), (1, -1)):
            Y, X = y + a, x + b
            if 0 <= Y < H and 0 <= X < W and O[Y, X] >= 0 and O[Y, X] != O[y, x]:
                k = tuple(sorted((O[y, x], O[Y, X]))); v = D[y, x] + D[Y, X]
                if v < meet.get(k, (1e9,))[0]: meet[k] = (v, (y, x), (Y, X)) if O[y, x] == k[0] else (v, (Y, X), (y, x))
G = {i: {} for i in port}
def far(a, b, lim):
    seen = {a: 0}; h = [(0, a)]
    while h:
        g, n = heapq.heappop(h)
        if n == b: return g
        if g > seen[n] or g > lim: continue
        for q, l in G[n].items():
            if g + l < seen.get(q, 1e9): seen[q] = g + l; heapq.heappush(h, (g + l, q))
    return 1e9
keep = []
for (a, b), (v, p, q) in sorted(meet.items(), key=lambda e: e[1][0]):
    if far(a, b, v * 1.35) <= v * 1.35: continue
    G[a][b] = G[b][a] = v; L = [p]
    while L[0] in B: L.insert(0, B[L[0]])
    L.append(q)
    while L[-1] in B: L.append(B[L[-1]])
    keep.append((int(a), int(b), L))
def clear(p, q, slack):
    n = max(1, int(math.dist(p, q) * 3)); c = 0; mx = 0
    for k in range(n + 1):
        y = int(p[0] + (q[0] - p[0]) * k / n + .5); x = int(p[1] + (q[1] - p[1]) * k / n + .5)
        if not ok[y, x]: return False
        if cost[y, x] > slack + .01: return False
    return True
out = []; pts = 0
for a, b, L in keep:
    k = [L[0]]; i = 0
    while i < len(L) - 1:
        j = len(L) - 1
        while j > i + 1 and not clear(L[i], L[j], max(cost[L[t]] for t in range(i, j + 1))): j -= max(1, (j - i) // 12)
        j = max(j, i + 1); k.append(L[j]); i = j
    # round the corners where there is room
    z = [tuple(map(float, t)) for t in k]
    for _ in range(2):
        w = [z[0]]
        for t in range(1, len(z) - 1):
            u, v, x = z[t - 1], z[t], z[t + 1]; f = lambda e: tuple(v[c] + (e[c] - v[c]) * min(.25, 9 / (math.dist(e, v) + 1e-6)) for c in (0, 1))
            A, C = f(u), f(x)
            w += [A, C] if clear(A, C, 3.3) else [v]
        w.append(z[-1]); z = w
    e = [a, b]
    for y, x in z: e += [round((x + .5) * CS, 1), round((y + .5) * CS, 1)]
    out.append(e); pts += len(z)
for e in out:
    n = sum(cost[min(H - 1, int(y / CS)), int(x / CS)] > 30 for (ax, ay), (bx, by) in zip(zip(e[2::2], e[3::2]), zip(e[4::2], e[5::2])) for x, y in [(ax + (bx - ax) * k / 20, ay + (by - ay) * k / 20) for k in range(20)] if math.dist((ax, ay), (bx, by)) > 1)
    if n > 12: print('crosses land:', pr[e[0]][0], '-', pr[e[1]][0], n)
d['lanes'] = out
print('lanes', len(out), 'points', pts)
s = s[:m.start(2)] + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + s[m.end(2):]
open('index.html', 'w', encoding='utf8', newline='').write(s)
