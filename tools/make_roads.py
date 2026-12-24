#!/usr/bin/env python3
"""Builds the road network between neighbouring cities and writes it into the map data in index.html.

Each road runs from city to city and stays inside the two provinces it joins.
Format: [a, b, main, x1, y1, ...]: province numbers, 1 for a drawn main road or 0 for a
back road (only used when the main roads are cut off), then the bends between the two cities.
Run from the repository root:  python3 tools/make_roads.py
"""
import base64, heapq, json, math, re, struct

s = open('index.html', encoding='utf8', newline='').read()
m = re.search(r'(id="mapd">)([\s\S]*?)(</script>)', s)
d = json.loads(m[2])
b = base64.b64decode(d['runs'])
r = struct.unpack('<%dH' % (len(b) // 2), b)
P = []
for i in range(0, len(r), 2):
    P += [r[i] - 1] * r[i + 1]
W, H, CS, pr = d['GW'], d['GH'], d['CS'], d['provs']
at = lambda x, y: P[int(y // CS) * W + int(x // CS)] if 0 <= x < W * CS and 0 <= y < H * CS else -1
border = [0] * (W * H)  # cells next to water or another province cost a bit more, so roads keep off the edges
nb = set()
for y in range(H):
    for x in range(W):
        i = y * W + x
        a = P[i]
        if a < 0: continue
        for X, Y in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
            q = P[Y * W + X] if 0 <= X < W and 0 <= Y < H else -1
            if q < 0: border[i] = 1
            elif q != a: nb.add((min(a, q), max(a, q)))

def clear(p, q, ok):
    n = max(1, int(math.dist(p, q) * 8))
    return all(at(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) in ok for k in range(n + 1))

def road(a, b):
    A, B, ok = tuple(pr[a][2:4]), tuple(pr[b][2:4]), {a, b}
    if clear(A, B, ok): return [A, B]
    c = lambda p: int(p[1] // CS) * W + int(p[0] // CS)
    s, t = c(A), c(B)
    g, prev, h = {s: 0}, {}, [(0, s)]
    while h:
        f, i = heapq.heappop(h)
        if i == t: break
        if f > g[i]: continue
        x, y = i % W, i // W
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            X, Y = x + dx, y + dy
            if not (0 <= X < W and 0 <= Y < H): continue
            j = Y * W + X
            if P[j] not in ok or (dx and dy and (P[y * W + X] not in ok or P[Y * W + x] not in ok)): continue
            n = f + math.hypot(dx, dy) * (1 + border[j])
            if n < g.get(j, 1e9):
                g[j] = n; prev[j] = i; heapq.heappush(h, (n, j))
    if t not in g: return None
    cells = [t]
    while cells[-1] != s: cells.append(prev[cells[-1]])
    pts = [A] + [((i % W + .5) * CS, (i // W + .5) * CS) for i in cells[::-1][1:-1]] + [B]
    out, i = [A], 0
    while i < len(pts) - 1:
        k = next((j for j in range(len(pts) - 1, i, -1) if clear(pts[i], pts[j], ok)), i + 1)
        out.append(pts[k]); i = k
    return out

ln = lambda p: sum(math.dist(p[i], p[i + 1]) for i in range(len(p) - 1))
E = sorted(((ln(p), a, b, p) for a, b in nb if (p := road(a, b))), key=lambda e: e[:3])
G = [[] for _ in pr]
out = []
for L, a, b, p in E:  # a road is a main road unless main roads already join the cities with little detour
    best, h, lim = {a: 0}, [(0, a)], L * 1.4
    while h:
        f, v = heapq.heappop(h)
        if v == b: break
        if f > best[v]: continue
        for q, l in G[v]:
            if f + l < min(best.get(q, 1e9), lim + 1e-6): best[q] = f + l; heapq.heappush(h, (f + l, q))
    main = b not in best
    if main: G[a].append((b, L)); G[b].append((a, L))
    out.append([a, b, int(main)] + [int(v) if v == int(v) else v for q in p[1:-1] for v in q])
d['roads'] = out
s = s[:m.start(2)] + json.dumps(d, separators=(',', ':'), ensure_ascii=False) + s[m.end(2):]
open('index.html', 'w', encoding='utf8', newline='').write(s)
print(len(nb), 'borders,', len(out), 'roads,', sum(e[2] for e in out), 'main,', len(json.dumps(out)) // 1024, 'KB')
