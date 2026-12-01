"""placement optimiser for the one-side VCO card (80 x 44 mm): parts on a grid of rows and 1.5 mm cells, simulated
annealing on weighted net length (minimum spanning tree over pad positions). Writes layout.json and layout.svg."""
import json, math, random, sys, collections
S = sys.argv[1]; SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1; ITER = int(sys.argv[3]) if len(sys.argv) > 3 else 300000
random.seed(SEED)
PARTS = json.load(open(S + "/parts.json"))
CELL, XS, NC = 1.5, 1.2, 52                                # cell width, x of the first cell's left edge, cells per row
ROWY = [13.2] + [18.6 + 5.2 * k for k in range(7)]         # row 0 = trimmers; rows 1 - 7
def blocked(r, i):
    xl, xr = XS + CELL * i, XS + CELL * (i + 1)
    if r in (0, 1, 2) and xl < 7.2: return True            # left header J110 (through-hole pins)
    if r in (0, 1, 2) and xr > 71.8: return True           # C101 standing in the top right corner
    if r in (3, 4, 5, 6) and xr > 72.7: return True        # right header J113
    if r in (6, 7) and xr > 60.2: return True              # supply entry: C105 C106 R166 R167
    return False
# fixed parts: courtyard centre (panel mm), pad offsets
FIX = {"J110": (PARTS["J110"]["x"], PARTS["J110"]["y"], PARTS["J110"]["offs"]), "J113": (PARTS["J113"]["x"], PARTS["J113"]["y"], PARTS["J113"]["offs"])}
o = PARTS["C101"]["offs"]; rot = {k: (v[1], -v[0]) for k, v in o.items()}
if rot["1"][0] > rot["2"][0]: rot = {k: (-v[0], -v[1]) for k, v in rot.items()}       # pin 1 (N16) to the left, pin 2 (WFM) toward J113
FIX["C101"] = (75.9, 16.5, rot)
FIX["C106"] = (63.6, 47.2, None); FIX["C105"] = (69.9, 47.2, None); FIX["R166"] = (75.0, 47.5, None); FIX["R167"] = (77.6, 47.5, None)
for r in ("C105", "C106"):                                 # electrolytics standing: turn the pads a quarter
    o = PARTS[r]["offs"]; FIX[r] = FIX[r][:2] + ({k: (v[1], v[0]) for k, v in o.items()},)
for r in ("R166", "R167"):
    FIX[r] = FIX[r][:2] + (PARTS[r]["offs"],)
def kind(r):
    f = PARTS[r]["fp"]
    return "trim" if f.startswith("Potentiometer") else "jp" if f.startswith("PinHeader_1x03") else "ic14" if f.startswith("SOIC-14") else "ic8" if f.startswith("SOIC-8") else "sot" if f.startswith("SOT") else "two"
MOV = [r for r in PARTS if r not in FIX]
W = {"trim": 4, "jp": 6, "ic14": 6, "ic8": 6, "sot": 3, "two": 2}
ROWS = {"trim": [0], "jp": [6, 7], "ic14": [1, 2, 3, 4, 5, 6], "ic8": [1, 2, 3, 4, 5, 6, 7], "sot": list(range(1, 8)), "two": list(range(1, 8))}
CANFLIP = lambda r: kind(r) in ("ic8", "ic14") or (kind(r) == "two" and r[0] in "RC")
SENS = set("T0 IX K4 B1 RC G10 G11 SN4 SN5 NP5 N45 N68 N10 N69 SNI SNG M E4A E4B EE NQ1 S5 B6".split())
def wnet(n):
    if n.startswith("dc"): return 2
    if n in ("+12V_F", "-12V_F"): return 1
    return 0 if n == "AGND" else .25 if n in ("VP_L", "VN_L") else .15 if n in ("+12V_F", "-12V_F") else 3 if n in SENS else 1
NETS = collections.defaultdict(list)
for r, p in PARTS.items():
    for k, n in p["pins"].items():
        if wnet(n): NETS[n].append((r, k))
# the +-12 V feeders come up the left edge (routed along the bottom edge): their far ends count from there
VIRT = {"@p": (2.0, 30.0), "@n": (4.5, 30.0)}
NETS["+12V_F"] = [("R174", "1"), ("@p", "")]; NETS["-12V_F"] = [("R175", "2"), ("@n", "")]
for n_, a_, b_ in (("dc1", ("C107", "1"), ("IC101", "8")), ("dc2", ("C108", "2"), ("IC101", "4")), ("dc3", ("C109", "1"), ("IC104", "8")), ("dc4", ("C110", "2"), ("IC104", "4"))):
    NETS[n_] = [a_, b_]                                    # each decoupling capacitor at its supply pin
PNETS = collections.defaultdict(set)
for n, pl in NETS.items():
    for r, _ in pl:
        if r not in ("@p", "@n"): PNETS[r].add(n)
pos = {}                                                   # movable: ref -> [row, cell, flip]
occ = {}                                                   # (row, cell) -> ref
def rows_of(r, row): return (row, row + 1) if kind(r) == "ic14" else (row,)
def centre(r):
    if r in FIX: return FIX[r][0], FIX[r][1]
    row, c, _ = pos[r]; w = W[kind(r)]
    y = ROWY[row] if kind(r) != "ic14" else (ROWY[row] + ROWY[row + 1]) / 2
    return XS + CELL * (c + w / 2), y
def pad(r, k):
    if r in VIRT: return VIRT[r]
    x, y = centre(r)
    if r in FIX: o = FIX[r][2][k]; return x + o[0], y + o[1]
    o = PARTS[r]["offs"][k]; s = -1 if pos[r][2] else 1
    return x + s * o[0], y + s * o[1]
def free(r, row, c):
    w = W[kind(r)]
    if c < 0 or c + w > NC: return None
    hit = set()
    for rr in rows_of(r, row):
        for i in range(c, c + w):
            if blocked(rr, i): return None
            q = occ.get((rr, i))
            if q and q != r: hit.add(q)
    return hit
def put(r, row, c, flip):
    pos[r] = [row, c, flip]
    for rr in rows_of(r, row):
        for i in range(c, c + W[kind(r)]): occ[(rr, i)] = r
def lift(r):
    row, c, _ = pos[r]
    for rr in rows_of(r, row):
        for i in range(c, c + W[kind(r)]): occ.pop((rr, i), None)
def tall_ok(r):
    """two tall parts (IC, 1206, C103, D101) may not sit right above one another: the rows are 5.2 mm apart"""
    row, c, _ = pos[r]; k = kind(r); h = PARTS[r]["h"]
    if k == "ic14": return True
    if row == 1 and h > 5.3 and any(occ.get((0, i)) for i in range(c - 1, c + W[k] + 1)): return False
    if row == 0:
        return all(not occ.get((1, i)) or PARTS[occ[(1, i)]]["h"] <= 5.3 for i in range(c - 1, c + W[k] + 1))
    for rr in (row - 1, row + 1):
        for i in range(c - 1, c + W[k] + 1):
            q = occ.get((rr, i))
            if q and q != r and kind(q) not in ("ic14", "trim") and h + PARTS[q]["h"] > 9.95: return False
    return True


def mst(pts):
    if len(pts) == 2: return math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1])
    d = [math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) for p in pts]; done = [False] * len(pts); done[0] = True; t = 0
    for _ in range(len(pts) - 1):
        j = min((i for i in range(len(pts)) if not done[i]), key=lambda i: d[i]); t += d[j]; done[j] = True
        for i in range(len(pts)):
            if not done[i]: d[i] = min(d[i], math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]))
    return t
def ncost(n): return wnet(n) * mst([pad(r, k) for r, k in NETS[n]])
def cost_of(nets): return sum(ncost(n) for n in nets)
# start: the earlier layout's order (by x, y) poured into the grid row by row
order = sorted(MOV, key=lambda r: (kind(r) not in ("ic14", "ic8", "jp", "trim"), PARTS[r]["x"]))
for r in order:
    best = None
    for row in ROWS[kind(r)]:
        for c in range(NC):
            if free(r, row, c) == set():
                x = XS + CELL * (c + W[kind(r)] / 2); d = abs(x - PARTS[r]["x"]) + .5 * abs(ROWY[row] - PARTS[r]["y"])
                if best is None or d < best[0]: best = (d, row, c)
    assert best, r
    put(r, best[1], best[2], 0)
for r in MOV:                                              # the start may break the tall-part rule: shove offenders to a free legal spot
    if not tall_ok(r):
        o_ = list(pos[r]); lift(r); done_ = False
        for row in ROWS[kind(r)]:
            for c in range(NC):
                if free(r, row, c) == set():
                    put(r, row, c, 0)
                    if tall_ok(r): done_ = True; break
                    lift(r)
            if done_: break
        assert done_, r
total = cost_of(NETS); T0, T1 = 3.0, .02
for it in range(ITER):
    T = T0 * (T1 / T0) ** (it / ITER)
    r = random.choice(MOV); old = list(pos[r]); k = kind(r)
    if CANFLIP(r) and random.random() < .15:
        nets = PNETS[r]; c0 = cost_of(nets); pos[r][2] ^= 1; d = cost_of(nets) - c0
        if d < 0 or random.random() < math.exp(-d / T): total += d
        else: pos[r][2] ^= 1
        continue
    if random.random() < .5:                                # a short hop, else anywhere
        row = old[0] + random.choice((-1, 0, 0, 1)); c = old[1] + random.randint(-4, 4)
    else:
        row = random.choice(ROWS[k]); c = random.randrange(NC)
    if row not in ROWS[k] or (row, c) == (old[0], old[1]): continue
    hit = free(r, row, c)
    if hit is None or len(hit) > 1: continue
    if hit:                                                 # swap with the one part in the way, if it fits where this one was
        q = next(iter(hit))
        if W[kind(q)] != W[k] or old[0] not in ROWS[kind(q)] or kind(q) == "ic14" or k == "ic14" or pos[q][1] != c or pos[q][0] != row: continue
        nets = PNETS[r] | PNETS[q]; c0 = cost_of(nets); oq = list(pos[q])
        lift(r); lift(q); put(r, row, c, old[2]); put(q, old[0], old[1], oq[2]); d = cost_of(nets) - c0
        if tall_ok(r) and tall_ok(q) and (d < 0 or random.random() < math.exp(-d / T)): total += d
        else: lift(r); lift(q); put(r, *old); put(q, *oq)
    else:
        nets = PNETS[r]; c0 = cost_of(nets); lift(r); put(r, row, c, old[2]); d = cost_of(nets) - c0
        if tall_ok(r) and (d < 0 or random.random() < math.exp(-d / T)): total += d
        else: lift(r); put(r, *old)
total = cost_of(NETS)
raw = sum(mst([pad(r, k) for r, k in pl]) for n, pl in NETS.items() if not n.startswith("dc"))
assert all(tall_ok(r) for r in MOV)
print(f"seed {SEED}: weighted {total:.0f}, plain net length {raw:.0f} mm")
json.dump({"pos": pos, "fix": {r: FIX[r][:2] for r in FIX}, "cost": total, "raw": raw}, open(f"{S}/opt/layout_{SEED}.json", "w"))
