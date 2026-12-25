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
# harbors: every city that has one gets it on the water closest to the city, in a sea with lanes. The game's own pick can lie on the
# wrong side (Havana's was south of Cuba)
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
r1 = lambda q: (round(float(q[0]), 1), round(float(q[1]), 1))
lanes = [[r1(q) for q in p] for a, b, p in good]
used = {lab[c(*q)] for p in lanes for q in (p[0], p[-1])} - {0}
size = np.bincount(lab.ravel()); body = sea & np.isin(lab, [u for u in used if size[u] > 40])
own = np.repeat(r[::2].astype(int) - 1, r[1::2]).reshape(H, W)
coast = set(own[land & nd.binary_dilation(sea)].tolist())
nh = math.ceil(H / 4); full = np.zeros((nh * 4, W), int); full[:H] = land
big = full.reshape(nh, 4, W // 4, 4).sum((1, 3)) < 8
for i in d['straits']: big[divmod(i, W // 4)] = True
for i in d['shut']: big[divmod(i, W // 4)] = False
port = {}
for i, q in enumerate(d['provs']):
    y, x = int(q[3] / 8), int(q[2] / 8)
    if i not in coast or not big[max(0, y - 6):y + 7, max(0, x - 6):x + 7].any(): continue
    Y, X = c(q[2], q[3]); t = 26; box = np.argwhere(body[max(0, Y - t):Y + t, max(0, X - t):X + t])
    if not len(box): continue
    # not right in a corner of the coast when there is open water almost as close
    e = [(math.dist((u * CS + CS / 2, v * CS + CS / 2), (q[2], q[3])) + (1 if off[v, u] < 1.5 else 0), u, v) for v, u in box + (max(0, Y - t), max(0, X - t))]
    _, u, v = min(e); port[i] = (u * CS + 1.0, v * CS + 1.0)
print('harbors', len(port))

class Net:
    """the lanes, cut into pieces wherever two of them meet"""
    def __init__(o, lanes):
        o.id = {}; o.pos = []; o.E = {}; cell16 = {}; seg = []
        for i, p in enumerate(lanes):
            for k in range(1, len(p)):
                (ax, ay), (bx, by) = p[k - 1], p[k]; n = len(seg); seg.append((i, k, ax, ay, bx, by))
                for X in range(int(min(ax, bx) - .1) // 16, int(max(ax, bx) + .1) // 16 + 1):
                    for Y in range(int(min(ay, by) - .1) // 16, int(max(ay, by) + .1) // 16 + 1): cell16.setdefault((X, Y), []).append(n)
        cut = [[] for _ in lanes]
        ends = {q for p in lanes for q in (p[0], p[-1])} | {r1(q) for q in port.values()}
        for x, y in ends:
            for n in cell16.get((int(x) // 16, int(y) // 16), ()):
                i, k, ax, ay, bx, by = seg[n]; L2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1; t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))
                if math.dist((x, y), (ax + (bx - ax) * t, ay + (by - ay) * t)) < .08: cut[i].append((k - 1 + t, (x, y)))
        seen = set()
        for S in cell16.values():
            for a in range(len(S)):
                for b in range(a + 1, len(S)):
                    if (S[a], S[b]) in seen: continue
                    seen.add((S[a], S[b])); i, k, ax, ay, bx, by = seg[S[a]]; j, l, cx, cy, dx, dy = seg[S[b]]
                    if i == j: continue
                    D = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
                    if not D: continue
                    u = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / D; v = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / D
                    if 0 <= u <= 1 and 0 <= v <= 1: q = r1((ax + (bx - ax) * u, ay + (by - ay) * u)); cut[i].append((k - 1 + u, q)); cut[j].append((l - 1 + v, q))
        for p, C in zip(lanes, cut):
            cur = [p[0]]; k = 1
            for t, q in sorted(C) + [(len(p), p[-1])]:
                while k < len(p) and k < t: cur.append(p[k]); k += 1
                if math.dist(q, cur[0]) > .15 or len(cur) > 2 and length(cur + [q]) > 1:
                    if cur[-1] != q: cur.append(q)
                    o.add(cur); cur = [q]
    def node(o, q):
        for x in (0, -.1, .1):
            for y in (0, -.1, .1):
                k = r1((q[0] + x, q[1] + y))
                if k in o.id: return o.id[k]
        o.id[r1(q)] = len(o.pos); o.pos.append(r1(q)); return len(o.pos) - 1
    def add(o, p):
        a, b = o.node(p[0]), o.node(p[-1])
        if a == b: return
        p = [o.pos[a]] + p[1:-1] + [o.pos[b]]
        if a > b: a, b, p = b, a, p[::-1]
        o.E.setdefault((a, b, round(length(p))), p)
    def graph(o):
        G = {}
        for (a, b, _), p in o.E.items(): l = length(p); G.setdefault(a, []).append((b, l)); G.setdefault(b, []).append((a, l))
        return G
lanes = [p for p in lanes if length(p) > .1]
net = Net(lanes)
# a harbor off the lanes gets the shortest way by water to the closest one
spur = 0
raster = np.zeros((H, W), object)
def paint(p):
    for (ax, ay), (bx, by) in zip(p, p[1:]):
        n = max(1, int(math.dist((ax, ay), (bx, by)) / .5))
        for t in range(n + 1): raster[c(ax + (bx - ax) * t / n, ay + (by - ay) * t / n)] = (ax + (bx - ax) * t / n, ay + (by - ay) * t / n)
for p in lanes: paint(p)
def closest(A):
    a = c(*A); g = {a: 0}; h = [(0, a)]; done = set()
    while h:
        v, q = heapq.heappop(h)
        if q in done: continue
        done.add(q)
        if raster[q]: return raster[q]
        for i, j, l in N8:
            z = (q[0] + i, q[1] + j)
            if 0 <= z[0] < H and 0 <= z[1] < W and wet[z] and v + l * (cost[q] + cost[z]) / 2 < g.get(z, 1e9): g[z] = v + l * (cost[q] + cost[z]) / 2; heapq.heappush(h, (g[z], z))
for i, q in port.items():
    if r1(q) in net.id: continue
    z = closest(q)
    if not z: print('no lane near', d['provs'][i][0]); continue
    if math.dist(q, z) < .1: continue
    p, _ = route(q, z, 25); p = [r1(t) for t in p]; lanes.append(p); paint(p); spur += 1
# shortest way by water between harbors that are close to each other
IDX = np.arange(W * H).reshape(H, W); I = []; J = []; V = []
for a, b in ((0, 1), (1, 0), (1, 1), (1, -1)):
    ya, xa = slice(0, H - a), slice(max(0, -b), W - max(0, b)); yb, xb = slice(a, H), slice(max(0, b), W + min(0, b))
    k = wet[ya, xa] & wet[yb, xb]; I.append(IDX[ya, xa][k]); J.append(IDX[yb, xb][k]); V.append(np.full(k.sum(), CS * math.hypot(a, b)))
grid = coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(W * H, W * H)).tocsr()
keys = list(port); at = np.array([c(*port[i])[0] * W + c(*port[i])[1] for i in keys]); pairs = []
for n, i in enumerate(keys):
    v = dijkstra(grid, directed=False, indices=at[n], limit=260)[at]
    pairs += [(float(v[k]), i, keys[k]) for k in np.argsort(v)[:11] if keys[k] > i and v[k] < 260] + [(float(v[k]), i, keys[k]) for k in sorted(range(len(keys)), key=lambda k: math.dist(d['provs'][keys[k]][2:4], d['provs'][i][2:4]))[1:9] if keys[k] != i and v[k] < 260]
pairs = sorted({(v, min(i, j), max(i, j)) for v, i, j in pairs}); cuts = 0
for turn in range(4):
    net = Net(lanes); G = net.graph(); add = 0
    for v, i, j in pairs:
        a, b = net.node(port[i]), net.node(port[j]); lim = v * 1.2 + 5
        if a == b or along(a, b, lim) < lim: continue
        p, _ = route(port[i], port[j], 60); p = [r1(t) for t in p]; l = length(p)
        if dry(p) > 4 or along(a, b, l * 1.12 + 3) < l * 1.12 + 3: continue
        lanes.append(p); add += 1; G.setdefault(a, []).append((b, l)); G.setdefault(b, []).append((a, l))
    cuts += add; print('round', turn, 'shortcuts', add)
    if not add: break
net = Net(lanes)
print('spurs', spur, 'shortcuts', cuts, 'lanes', len(net.E), 'junctions', len(net.pos))
d['lanes'] = [[a, b] + [v for q in p for v in q] for (a, b, _), p in net.E.items()]
d['ports'] = [[i, *r1(q)] for i, q in port.items()]
s = s[:m.start(2)] + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + s[m.end(2):]
open('index.html', 'w', encoding='utf8', newline='').write(s)
