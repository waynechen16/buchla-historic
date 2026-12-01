"""close one open link of a net with a small two-layer maze router (0.25 mm grid, rules: clearance 0.2, track 0.25, via 0.6/0.3)
usage: router2.py in.kicad_pcb out.kicad_pcb NET ax ay bx by   (board mm: the two ends DRC reports)"""
import pcbnew, sys, math, heapq, collections
src, dst, NET = sys.argv[1:4]; SA, SB = (float(sys.argv[4]), float(sys.argv[5])), (float(sys.argv[6]), float(sys.argv[7]))
b = pcbnew.LoadBoard(src); mm = pcbnew.ToMM; F = pcbnew.FromMM
CL, TW, VD, G, VIAC = .2, .25, .6, .25, 4.0
LY = (pcbnew.F_Cu, pcbnew.B_Cu)
P = lambda v: (mm(v.x), mm(v.y))
def dps(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]
    t = 0 if not (dx or dy) else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
def cross(a, c, e, f):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, c, e) * o(a, c, f) < 0 and o(e, f, a) * o(e, f, c) < 0
def dss(a, c, e, f):
    return 0 if cross(a, c, e, f) else min(dps(a, e, f), dps(c, e, f), dps(e, a, c), dps(f, a, c))
def drect(a, c, r):
    if r[0] <= a[0] <= r[2] and r[1] <= a[1] <= r[3]: return 0
    cs = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    return min(dss(a, c, cs[i], cs[(i + 1) % 4]) for i in range(4))
# obstacles of other nets, bucketed in 2 mm cells per layer: ("s", a, c, half) or ("r", rect)
BK = {l: collections.defaultdict(list) for l in LY}
def put(l, x0, y0, x1, y1, o):
    for i in range(int(x0 // 2) - 1, int(x1 // 2) + 2):
        for j in range(int(y0 // 2) - 1, int(y1 // 2) + 2):
            BK[l][(i, j)].append(o)
own = []                                               # this net's copper: (kind, layer(s), geometry)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        p, r = P(t.GetPosition()), mm(t.GetWidth(pcbnew.F_Cu)) / 2
        if t.GetNetname() == NET: own.append(("v", LY, p))
        else:
            for l in LY: put(l, p[0] - r, p[1] - r, p[0] + r, p[1] + r, ("s", p, p, r))
    else:
        a, c, w = P(t.GetStart()), P(t.GetEnd()), mm(t.GetWidth()) / 2
        if t.GetNetname() == NET: own.append(("t", (t.GetLayer(),), (a, c)))
        else: put(t.GetLayer(), min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1]), ("s", a, c, w))
holes = []
for f in b.GetFootprints():
    for q in f.Pads():
        bb = q.GetBoundingBox(); r = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))
        ls = tuple(l for l in LY if q.IsOnLayer(l))
        if q.GetAttribute() != pcbnew.PAD_ATTRIB_SMD: holes.append(P(q.GetPosition()))
        if q.GetNetname() == NET: own.append(("p", ls, r))
        else:
            for l in ls: put(l, r[0], r[1], r[2], r[3], ("r", r))
eb = b.GetBoardEdgesBoundingBox(); E = (mm(eb.GetLeft()) + .7, mm(eb.GetTop()) + .7, mm(eb.GetRight()) - .7, mm(eb.GetBottom()) - .7)
def seg_ok(a, c, l, half=TW / 2):
    if not all(E[0] <= p[0] <= E[2] and E[1] <= p[1] <= E[3] for p in (a, c)): return False
    seen = set()
    for i in range(int(min(a[0], c[0]) // 2), int(max(a[0], c[0]) // 2) + 1):
        for j in range(int(min(a[1], c[1]) // 2), int(max(a[1], c[1]) // 2) + 1):
            for o in BK[l].get((i, j), ()):
                if id(o) in seen: continue
                seen.add(id(o))
                if (dss(a, c, o[1], o[2]) < half + o[3] + CL) if o[0] == "s" else (drect(a, c, o[1]) < half + CL): return False
    return True
def via_ok(p):
    return all(seg_ok(p, p, l, VD / 2) for l in LY) and all(math.hypot(p[0] - h[0], p[1] - h[1]) > 1.3 for h in holes)
# islands of the net's own copper
def touch(x, y):
    (k1, l1, g1), (k2, l2, g2) = x, y
    if not set(l1) & set(l2): return False
    pts = lambda k, g: [g] if k == "v" else list(g) if k == "t" else []
    if k1 == "p" or k2 == "p":
        (r, (ko, go)) = (g1, (k2, g2)) if k1 == "p" else (g2, (k1, g1))
        return ko != "p" and any(r[0] - .05 <= p[0] <= r[2] + .05 and r[1] - .05 <= p[1] <= r[3] + .05 for p in pts(ko, go))
    seg = lambda k, g: g if k == "t" else (g, g)
    return dss(*seg(k1, g1), *seg(k2, g2)) < .06
par = list(range(len(own)))
def find(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
for i in range(len(own)):
    for j in range(i + 1, len(own)):
        if touch(own[i], own[j]): par[find(i)] = find(j)
def near(s):
    def d(o):
        k, l, g = o
        return dps(s, g, g) if k == "v" else dps(s, *g) if k == "t" else drect(s, s, g)
    return find(min(range(len(own)), key=lambda i: d(own[i])))
ia, ib = near(SA), near(SB)
assert ia != ib, "the two ends are already one island"
def seeds(isl):
    out = {}                                           # node -> entry point on the island's copper
    node = lambda p: (round(p[0] / G), round(p[1] / G))
    for i, (k, ls, g) in enumerate(own):
        if find(i) != isl: continue
        if k == "t": n = max(1, int(math.hypot(g[1][0] - g[0][0], g[1][1] - g[0][1]) / (G / 2))); ps = [(g[0][0] + (g[1][0] - g[0][0]) * j / n, g[0][1] + (g[1][1] - g[0][1]) * j / n) for j in range(n + 1)]
        elif k == "v": ps = [g]
        else: ps = [(i_ * G, j_ * G) for i_ in range(math.ceil(g[0] / G), math.floor(g[2] / G) + 1) for j_ in range(math.ceil(g[1] / G), math.floor(g[3] / G) + 1)] or [((g[0] + g[2]) / 2, (g[1] + g[3]) / 2)]
        for p in ps:
            for l in ls:
                n_ = node(p); q = (n_[0] * G, n_[1] * G)
                if seg_ok(p, q, l): out.setdefault((n_[0], n_[1], l), p)
    return out
A, B = seeds(ia), seeds(ib)
print(f"{NET}: islands {sum(find(i) == ia for i in range(len(own)))} / {sum(find(i) == ib for i in range(len(own)))} items, entry nodes {len(A)} / {len(B)}")
xy = lambda n: (n[0] * G, n[1] * G)
bx = [xy(n) for n in B]; hx = lambda n: min(math.hypot(n[0] * G - q[0], n[1] * G - q[1]) for q in bx[::max(1, len(bx) // 12)]) * .9
cost = {n: 0 for n in A}; came = {n: None for n in A}; heap = [(hx(n), 0, n) for n in A]; heapq.heapify(heap); end = None; okn = {}; okv = {}
while heap:
    _, c, n = heapq.heappop(heap)
    if c > cost.get(n, 1e9): continue
    if n in B: end = n; break
    x, y, l = n
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        m = (x + dx, y + dy, l); nc = c + math.hypot(dx, dy) * G
        if nc < cost.get(m, 1e9):
            k_ = (n, m) if n < m else (m, n)
            if k_ not in okn: okn[k_] = seg_ok(xy(n), xy(m), l)
            if okn[k_]: cost[m] = nc; came[m] = n; heapq.heappush(heap, (nc + hx(m), nc, m))
    m = (x, y, LY[1] if l == LY[0] else LY[0]); nc = c + VIAC
    if nc < cost.get(m, 1e9):
        if (x, y) not in okv: okv[(x, y)] = via_ok(xy(n))
        if okv[(x, y)]: cost[m] = nc; came[m] = n; heapq.heappush(heap, (nc + hx(m), nc, m))
if end is None:
    xs = [n[0] * G - 50 for n in cost]; ys = [n[1] * G - 30 for n in cost]
    sys.exit(f"{NET}: no path; reached {len(cost)} nodes from the first end, x {min(xs):.1f}..{max(xs):.1f}, y {min(ys):.1f}..{max(ys):.1f}")
path = []; n = end
while n is not None: path.append(n); n = came[n]
path.reverse()
ni = b.FindNet(NET); nv = 0; L = 0
def trk(a, c, l):
    global L
    if math.hypot(a[0] - c[0], a[1] - c[1]) < 1e-6: return
    t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(F(a[0]), F(a[1]))); t.SetEnd(pcbnew.VECTOR2I(F(c[0]), F(c[1]))); t.SetWidth(F(TW)); t.SetLayer(l); t.SetNet(ni); b.Add(t); L += math.hypot(a[0] - c[0], a[1] - c[1])
trk(A[path[0]], xy(path[0]), path[0][2]); trk(xy(path[-1]), B[path[-1]], path[-1][2])
run = [path[0]]
for n, m in zip(path, path[1:]):
    if n[2] != m[2]:
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(n[0] * G), F(n[1] * G))); v.SetWidth(pcbnew.F_Cu, F(VD)); v.SetDrill(F(.3)); v.SetNet(ni); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); b.Add(v); nv += 1
        run = [m]; continue
    if len(run) >= 2 and (run[-1][0] - run[-2][0], run[-1][1] - run[-2][1]) == (m[0] - n[0], m[1] - n[1]):
        run[-1] = m
    else:
        run.append(m)
    trk(xy(n), xy(m), n[2])
print(f"{NET}: closed with {L:.1f} mm of track and {nv} vias; from {A[path[0]]} to {B[path[-1]]}")
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(dst, b)
