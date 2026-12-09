"""Check kicad/281-panel.kicad_pcb against gen_panel.py (panel/281_panel_ink.json) and against the control board
(kicad/281-control.kicad_pcb, which carries every panel part). Run with KiCad's own python3; a path argument checks a
trial board instead (no stamp). As 258 / 292 tools/check_panel_pcb.py.

  - board as generated (stamp), 1.6 mm, outline 16 HP
  - no parts, no tracks; on the back one solid copper area without a net, between the rails
  - front art in the series style "score" (series/PANEL_STYLE.md): copper shapes without a net, 0.5 mm off every hole,
    slot and the outline; every gold opening on copper; gold >= 0.2 mm wide; silk 0.3 mm off the gold; a gold land under
    every jack; black mask between gold >= MIN_DAM; no front copper under the rack screw heads (RACK_CLEAR, 2026-12-06)
  - every round hole and rack slot of gen_panel.py, no more
  - every panel part of the control board sits under its hole: 22 jacks, 10 pots, 4 mode switches (T812), 2 quadrature
    toggles, 8 channel lamps and the power lamp (0805 under 2 mm light pipes)
  - ink kept off the holes and slots; every glyph, line and arrow head there; lines wide enough to print
  - black mask, white silkscreen, ENIG; DRC clean"""
import hashlib
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile

import pcbnew

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "series"))
import panel_art as art_  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB, MAIN, STAMP = ROOT / "kicad/281-panel.kicad_pcb", ROOT / "kicad/281-control.kicad_pcb", ROOT / "kicad/.281-panel_pcb.sha256"
TRIAL = len(sys.argv) > 1                                    # a trial board (gen_panel_pcb.py out=...): no stamp
if TRIAL:
    PCB = pathlib.Path(sys.argv[1]).resolve()
OFF = (50.0, 30.0)
D = json.loads((ROOT / "panel/281_panel_ink.json").read_text())
W, H = D["W"], D["H"]
g = {}
for line in (ROOT / "tools/gen_panel.py").read_text().splitlines():
    if line.startswith("BOARD="):
        exec(line.split(";")[0], g)
B0, B1 = g["BOARD"]
bad = 0


def ok(c, m):
    global bad
    print(("PASS " if c else "FAIL ") + m)
    bad += not c


def xy(p):
    return pcbnew.ToMM(p.x) - OFF[0], pcbnew.ToMM(p.y) - OFF[1]


ok(TRIAL or STAMP.exists() and STAMP.read_text() == hashlib.sha256(PCB.read_bytes()).hexdigest(), "board is as generated (stamp matches)")
txt = PCB.read_text()
# ---- the control board first (one board at a time: KiCad's python does not like two loaded boards) ----
m = pcbnew.LoadBoard(str(MAIN))
parts = {}
for f in m.GetFootprints():
    r, fp = f.GetReference(), f.GetFPIDAsString().split(":")[-1]
    pad = lambda n: xy(f.FindPadByNumber(n).GetPosition())  # noqa: E731
    if fp.startswith("Jack_3.5mm_QingPu_WQP-PJ398SM"):      # jack thread = S + 6.48 / 11.4 of S -> T
        (sx, sy), (tx, ty) = pad("S"), pad("T")
        parts[r] = (sx + (tx - sx) * 6.48 / 11.4, sy + (ty - sy) * 6.48 / 11.4, 3.1, f.IsFlipped())
    elif fp.startswith("Potentiometer_Alpha_RV09"):         # RV09: the shaft is on the line of the two legs, midway (datasheet p.3)
        lugs = [xy(q.GetPosition()) for q in f.Pads() if q.GetNumber() == "MP"]
        parts[r] = (sum(u for u, _ in lugs) / 2, sum(v for _, v in lugs) / 2, 3.6, f.IsFlipped())
    elif fp == "SW_Salecom_T812_PCB":                       # mode switch soldered to the control board, bushing at the origin
        parts[r] = (*xy(f.GetPosition()), 3.2, f.IsFlipped())
    elif fp.startswith("SW_Toggle_Dailywell_2MS1"):         # quadrature toggle, bushing at the origin
        parts[r] = (*xy(f.GetPosition()), 2.5, f.IsFlipped())
    elif fp == "LED_0805_2012Metric" and not f.IsFlipped(): # channel lamps and the power lamp: 0805 under a 2 mm light pipe
        (ax, ay), (kx, ky) = pad("1"), pad("2")
        parts[r] = ((ax + kx) / 2, (ay + ky) / 2, 1.0, f.IsFlipped())
del m
NUMS = {3.1: 22, 3.6: 10, 3.2: 4, 2.5: 2, 1.0: 9}         # jacks, pots, mode switches, quadrature toggles, light pipes

b = pcbnew.LoadBoard(str(PCB))
ds = b.GetDesignSettings()
th = pcbnew.ToMM(ds.GetBoardThickness())
ok(abs(th - 1.6) < 1e-3, f"thickness {th:.2f} mm (series: 1.6 mm)")
bb = b.GetBoardEdgesBoundingBox()
w_, h_ = pcbnew.ToMM(bb.GetWidth()) - .1, pcbnew.ToMM(bb.GetHeight()) - .1
ok(abs(w_ - W) < .02 and abs(h_ - H) < .02, f"outline {w_:.2f} x {h_:.2f} mm (16 HP {W} x {H})")
draw = list(b.GetDrawings())
tracks = list(b.GetTracks())
fps = list(b.GetFootprints())
zones = list(b.Zones())
fc = [d for d in draw if d.GetLayer() == pcbnew.F_Cu]
ok(not fps and not tracks and not zones, f"no parts, no tracks, no zones ({len(fps)} footprints, {len(tracks)} tracks, {len(zones)} zones)")
E = [d for d in draw if d.GetLayer() == pcbnew.Edge_Cuts]
circ = [(*xy(d.GetCenter()), pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape() == pcbnew.SHAPE_T_CIRCLE]
arcs = [(*xy(d.GetCenter()), pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape() == pcbnew.SHAPE_T_ARC]
want = [(c[1], c[2], c[3]) for c in D["cuts"] if c[0] == "c"]


def has(x, y, r, tol=.01):
    return any(math.dist((x, y), c[:2]) < tol and abs(c[2] - r) < .01 for c in circ)


n = {r: sum(abs(c[2] - r) < .01 for c in circ) for r in NUMS}
ok(len(circ) == len(want) == sum(NUMS.values()) and all(has(*w) for w in want) and n == NUMS,
   f"{len(circ)} round holes at gen_panel positions: {n[3.1]} jacks (6.2 mm), {n[3.6]} pots (7.2), {n[3.2]} mode switches (6.4), {n[2.5]} toggles (5.0), {n[1.0]} light pipes (2.0)")
RK = [(x, y) for x in (7.5, 7.5 + 13 * 5.08) for y in (3, 125.5)]     # Doepfer rack-hole centres; slots 5.6 x 3.2 around them
ok(len(arcs) == 8 and all(abs(a[2] - 1.6) < .01 for a in arcs) and all(sum(abs(a[1] - y) < .01 and abs(abs(a[0] - x) - 1.2) < .01 for a in arcs) == 2 for x, y in RK),
   "4 rack slots 5.6 x 3.2 (horizontal) on the Doepfer hole centres")
CAP = [(x - 1.2, y, x + 1.2, y, 1.6) for x, y in RK]


def capd(p, c):
    x1, y1, x2, y2, r = c
    L = (x2 - x1) ** 2 + (y2 - y1) ** 2
    t = 0 if not L else max(0, min(1, ((p[0] - x1) * (x2 - x1) + (p[1] - y1) * (y2 - y1)) / L))
    return math.dist(p, (x1 + t * (x2 - x1), y1 + t * (y2 - y1))) - r


# ---- against the main board ----
miss = [r for r, (x, y, rad, flipped) in sorted(parts.items()) if flipped or not has(x, y, rad, .05)]
cnt = {k: sum(abs(v[2] - k) < .01 for v in parts.values()) for k in NUMS}
ok(not miss and cnt == NUMS,
   f"every panel hole has its part on the control board (front side, within 0.05 mm): {cnt[3.1]} jacks, {cnt[3.6]} pots, {cnt[3.2]} mode switches, {cnt[2.5]} toggles, {cnt[1.0]} lamps {miss}")
# ---- back ----
cu = [d for d in draw if d.GetLayer() == pcbnew.B_Cu]
pts, area = [], 0
for d in cu:
    ps = d.GetPolyShape(); area += ps.Area() / 1e12
    for k in range(ps.OutlineCount()):
        o = ps.Outline(k)
        pts += [xy(o.CPoint(j)) for j in range(o.PointCount())]
edge = min([math.dist(q, c[:2]) - c[2] for q in pts for c in circ if abs(q[0] - c[0]) < 6 and abs(q[1] - c[1]) < 6], default=9)
ok(len(cu) == 1 and cu[0].GetShape() == pcbnew.SHAPE_T_POLY and area > 5000 and min(q[1] for q in pts) >= B0 and max(q[1] for q in pts) <= B1
   and edge >= .5, f"back: one solid copper area without a net, {area:.0f} mm2, between the rails (y {B0} - {B1}), >= 0.5 mm from every hole (min {edge:.2f})")


# ---- front art: style "score" ----
def polys(layer):
    p = pcbnew.SHAPE_POLY_SET()
    for d in draw:
        if d.GetLayer() == layer:
            d.TransformShapeToPolygon(p, layer, 0, pcbnew.FromMM(.002), pcbnew.ERROR_INSIDE)
    p.Simplify()
    return p


fcu, fmask, fsilk = polys(pcbnew.F_Cu), polys(pcbnew.F_Mask), polys(pcbnew.F_SilkS)
netless = all(d.GetShape() == pcbnew.SHAPE_T_POLY and d.GetNetCode() == 0 for d in fc)
cut = pcbnew.SHAPE_POLY_SET()
for x, y, r in circ:
    cut.BooleanAdd(art_.circle(x, y, r + .5 - .005))
for x1, y1, x2, y2, r in CAP:
    cut.BooleanAdd(art_.capsule(x1, y1, x2, y2, r + .5 - .005))
frame = art_.rect(-5, -5, W + 5, H + 5); frame.BooleanSubtract(art_.rect(.495, .495, W - .495, H - .495)); cut.BooleanAdd(frame)
hit = pcbnew.SHAPE_POLY_SET(fcu); hit.BooleanIntersection(cut)
ok(fc and netless and hit.Area() / 1e12 < .01 and fcu.Area() / 1e12 > 5000,
   f"front copper: {len(fc)} shapes without a net, {fcu.Area() / 1e12:.0f} mm2, >= 0.5 mm off every hole, slot and the outline ({hit.Area() / 1e12:.3f} mm2 too close)")
bare = pcbnew.SHAPE_POLY_SET(fmask); bare.BooleanSubtract(art_.inflate(fcu, -.05))
ok(fmask.OutlineCount() and bare.Area() / 1e12 < .01, f"every gold opening lies on copper, 0.05 mm in or more ({fmask.Area() / 1e12:.0f} mm2 of gold, {bare.Area() / 1e12:.3f} mm2 over bare board)")


def _one(ps, i):
    q = pcbnew.SHAPE_POLY_SET(); q.AddOutline(ps.Outline(i)); return q


thin = [i for i in range(fmask.OutlineCount()) if art_.inflate(_one(fmask, i), -(art_.MIN_GOLD / 2 - .005)).OutlineCount() == 0]
ok(not thin, f"no gold feature narrower than {art_.MIN_GOLD} mm ({fmask.OutlineCount()} gold shapes, {len(thin)} too thin)")
dm = art_.inflate(fmask, art_.MIN_DAM / 2 - .01); dm.Simplify(); merged = fmask.OutlineCount() - dm.OutlineCount()   # openings closer than MIN_DAM merge
isl = []                                                   # black islands inside the gold narrower than MIN_DAM all over (crumbs of mask)
for i in range(fmask.OutlineCount()):
    for h in range(fmask.HoleCount(i)):
        q = pcbnew.SHAPE_POLY_SET(); q.AddOutline(fmask.Hole(i, h))
        if abs(q.Area()) / 1e12 > 1e-3 and art_.inflate(q, -(art_.MIN_DAM / 2 - .01)).OutlineCount() == 0:
            isl.append(xy(q.BBox().Centre()))
ok(merged == 0 and not isl, f"black mask between gold openings >= {art_.MIN_DAM} mm ({fmask.OutlineCount()} openings: {merged} pairs closer, "
   f"{len(isl)} mask crumbs {[tuple(round(v, 1) for v in z) for z in isl[:3]]})")
rk = pcbnew.SHAPE_POLY_SET()
for x, y in RK:
    rk.BooleanAdd(art_.capsule(x - 1.2, y, x + 1.2, y, art_.RACK_CLEAR - .005))
rh = pcbnew.SHAPE_POLY_SET(fcu); rh.BooleanIntersection(rk)
ok(rh.Area() / 1e12 < .001, f"no front copper within {art_.RACK_CLEAR} mm of a rack slot's centre line (screw head and washer) ({rh.Area() / 1e12:.3f} mm2)")
near = pcbnew.SHAPE_POLY_SET(fsilk); near.BooleanIntersection(art_.inflate(fmask, .3 - .005))
ok(near.Area() / 1e12 < .001, f"white silkscreen >= 0.3 mm off the gold ({near.Area() / 1e12:.4f} mm2 closer)")
lands, cov = [], []
for x, y, r in circ:
    if abs(r - 3.1) < .01:
        ring = art_.circle(x, y, 4.6); ring.BooleanSubtract(art_.circle(x, y, 3.9)); got = pcbnew.SHAPE_POLY_SET(ring); got.BooleanIntersection(fmask)
        cov.append(got.Area() / ring.Area())
        if cov[-1] < .75:                                   # a silk line or label may notch a land
            lands.append((x, y))
ok(not lands, f"a gold land under every jack nut, 3.9 - 4.6 mm from the jack's centre, at least 3/4 of it (min {min(cov):.0%}; it grounds the front copper) {lands}")
# ---- ink ----
S = [d for d in draw if d.GetLayer() == pcbnew.F_SilkS]
ink = []
for d in S:
    sh = d.GetShape()
    if sh == pcbnew.SHAPE_T_SEGMENT:
        a, c = xy(d.GetStart()), xy(d.GetEnd())
        k = max(1, int(math.dist(a, c) / .05)); w = pcbnew.ToMM(d.GetWidth()) / 2
        ink += [(a[0] + (c[0] - a[0]) * i / k, a[1] + (c[1] - a[1]) * i / k, w) for i in range(k + 1)]
    elif sh == pcbnew.SHAPE_T_POLY:
        ps = d.GetPolyShape()
        for j in range(ps.OutlineCount()):
            o = ps.Outline(j)
            ink += [(*xy(o.CPoint(i)), 0) for i in range(o.PointCount())]
    elif sh == pcbnew.SHAPE_T_CIRCLE:                       # rings (stroked) and scale dots (filled): the outer edge
        (cx, cy), r = xy(d.GetCenter()), pcbnew.ToMM(d.GetRadius()) + pcbnew.ToMM(d.GetWidth()) / 2
        ink += [(cx + r * math.cos(t / 16 * math.pi), cy + r * math.sin(t / 16 * math.pi), 0) for t in range(32)]
gap = min([math.dist(p[:2], c[:2]) - c[2] - p[2] for p in ink for c in circ if abs(p[0] - c[0]) < 6 and abs(p[1] - c[1]) < 6] + [capd(p[:2], c) - p[2] for p in ink for c in CAP])
ok(gap >= .2, f"ink >= 0.2 mm from every hole and slot (min {gap:.2f})")
off = [p for p in ink if p[0] - p[2] < -.001 or p[0] + p[2] > W + .001 or p[1] - p[2] < -.001 or p[1] + p[2] > H + .001]
ok(not off, f"ink inside the panel outline {off[:2]}")
np_ = sum(d.GetShape() == pcbnew.SHAPE_T_POLY for d in S)
ng = sum(bool(cs) for _, cs in D["glyphs"])
nseg = sum(d.GetShape() == pcbnew.SHAPE_T_SEGMENT for d in S)
ncirc = sum(d.GetShape() == pcbnew.SHAPE_T_CIRCLE for d in S)
ok(np_ == ng + len(D["fills"]) and nseg >= len(D["lines"]) + len(D["polys"]) and ncirc == len(D["rings"]) + len(D["dots"]),
   f"lettering: {np_} glyphs ({ng} expected), {nseg} line pieces from {len(D['lines'])} ink lines and {len(D['polys'])} symbols, {ncirc} rings and scale dots ({len(D['rings'])} + {len(D['dots'])})")
lw = min((pcbnew.ToMM(d.GetWidth()) for d in S if d.GetShape() == pcbnew.SHAPE_T_SEGMENT), default=9)
ok(lw >= .15, f"silk lines >= 0.15 mm (min {lw:.2f})")
bs = [d.GetText() for d in draw if d.GetLayer() == pcbnew.B_SilkS and isinstance(d, pcbnew.PCB_TEXT)]
ok(len(bs) == 2 and not any("buchla" in s.lower() for s in bs), f"back: fab note only, no trademark {bs}")
ok('(layer "F.Mask" (type "Top Solder Mask") (color "Black")' in txt and '(layer "F.SilkS" (type "Top Silk Screen") (color "White")' in txt
   and '(copper_finish "ENIG")' in txt, "stackup: black mask, white silkscreen, ENIG (series style)")
with tempfile.TemporaryDirectory() as d:
    f = pathlib.Path(d) / "d.json"
    subprocess.run([CLI, "pcb", "drc", "--severity-all", "--format", "json", "-o", str(f), str(PCB)], check=True, capture_output=True)
    r = json.loads(f.read_text())
ok(not r["violations"] and not r["unconnected_items"], f"DRC (all severities): {len(r['violations'])} findings {[x['type'] for x in r['violations']][:4]}")
print("\nRESULT:", "ALL PASS" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
