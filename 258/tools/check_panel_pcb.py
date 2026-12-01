"""Check kicad/258-panel.kicad_pcb against gen_panel.py (panel/258_panel_ink.json) and against the control board
(kicad/258-control.kicad_pcb). Run with KiCad's own python3.

  - board as generated (stamp), 2.0 mm, outline 16 HP
  - no parts, no tracks, no copper on the front; one solid copper area without a net on the back, between the rails
  - every round hole and rack slot of gen_panel.py, no more
  - every jack and pot of the control board sits under its hole; the power LED under the light pipe
  - ink kept off the holes and slots; every glyph, rule, symbol there; lines wide enough to print
  - white mask, black silkscreen; DRC clean"""
import hashlib
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB, CTRL, STAMP = ROOT / "kicad/258-panel.kicad_pcb", ROOT / "kicad/258-control.kicad_pcb", ROOT / "kicad/.258-panel_pcb.sha256"
OFF = (50.0, 30.0)
D = json.loads((ROOT / "panel/258_panel_ink.json").read_text())
W, H = D["W"], D["H"]
g = {}
for line in (ROOT / "tools/gen_panel.py").read_text().splitlines():
    if line.startswith("BOARD ="):
        exec(line, g)
B0, B1 = g["BOARD"]
bad = 0


def ok(c, m):
    global bad
    print(("PASS " if c else "FAIL ") + m)
    bad += not c


def xy(p):
    return pcbnew.ToMM(p.x) - OFF[0], pcbnew.ToMM(p.y) - OFF[1]


ok(STAMP.exists() and STAMP.read_text() == hashlib.sha256(PCB.read_bytes()).hexdigest(), "board is as generated (stamp matches)")
txt = PCB.read_text()
# ---- the control board first (one board at a time: KiCad's python does not like two loaded boards) ----
m = pcbnew.LoadBoard(str(CTRL))
parts = {}
for f in m.GetFootprints():
    r = f.GetReference()
    if re.fullmatch(r"J[12]0[1-8]", r):                    # jack thread = S + 6.48 / 11.4 of S -> T
        (sx, sy), (tx, ty) = (xy(f.FindPadByNumber(k).GetPosition()) for k in ("S", "T"))
        parts[r] = (sx + (tx - sx) * 6.48 / 11.4, sy + (ty - sy) * 6.48 / 11.4, 3.1, f.IsFlipped())
    elif re.fullmatch(r"RV\d+|R[12]50", r):                # pot bushing = midpoint of the two lugs
        lugs = [xy(q.GetPosition()) for q in f.Pads() if q.GetNumber() == ""]
        parts[r] = (sum(u for u, _ in lugs) / 2, sum(v for _, v in lugs) / 2, 3.6, f.IsFlipped())
    elif r == "D303":
        parts[r] = (*xy(f.GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter()), 1.0, f.IsFlipped())
del m

b = pcbnew.LoadBoard(str(PCB))
ds = b.GetDesignSettings()
th = pcbnew.ToMM(ds.GetBoardThickness())
ok(abs(th - 2.0) < 1e-3, f"thickness {th:.2f} mm (as the 206 panel)")
bb = b.GetBoardEdgesBoundingBox()
w_, h_ = pcbnew.ToMM(bb.GetWidth()) - .1, pcbnew.ToMM(bb.GetHeight()) - .1
ok(abs(w_ - W) < .02 and abs(h_ - H) < .02, f"outline {w_:.2f} x {h_:.2f} mm (16 HP {W} x {H})")
draw = list(b.GetDrawings())
tracks = list(b.GetTracks())
fps = list(b.GetFootprints())
zones = list(b.Zones())
fc = [z for z in zones if z.IsOnLayer(pcbnew.F_Cu)] + [d for d in draw if d.GetLayer() == pcbnew.F_Cu]
ok(not fps and not tracks and not fc, f"no parts, no tracks, no copper on the front ({len(fps)} footprints, {len(tracks)} tracks, {len(fc)} front copper items)")
E = [d for d in draw if d.GetLayer() == pcbnew.Edge_Cuts]
circ = [(*xy(d.GetCenter()), pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape() == pcbnew.SHAPE_T_CIRCLE]
arcs = [(*xy(d.GetCenter()), pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape() == pcbnew.SHAPE_T_ARC]
want = [(c[1], c[2], c[3]) for c in D["cuts"] if c[0] == "c"]


def has(x, y, r, tol=.01):
    return any(math.dist((x, y), c[:2]) < tol and abs(c[2] - r) < .01 for c in circ)


n = {r: sum(abs(c[2] - r) < .01 for c in circ) for r in (3.1, 3.6, 1.0)}
ok(len(circ) == len(want) == 29 and all(has(*w) for w in want) and (n[3.1], n[3.6], n[1.0]) == (16, 12, 1),
   f"{len(circ)} round holes at gen_panel positions: {n[3.1]} jacks (6.2 mm), {n[3.6]} pots (7.2 mm), {n[1.0]} light pipe (2.0 mm)")
RK = [(x, y) for x in (7.5, 7.5 + 13 * 5.08) for y in (3, 125.5)]     # Doepfer rack-hole centres; slots 5.6 x 3.2 around them
ok(len(arcs) == 8 and all(abs(a[2] - 1.6) < .01 for a in arcs) and all(sum(abs(a[1] - y) < .01 and abs(abs(a[0] - x) - 1.2) < .01 for a in arcs) == 2 for x, y in RK),
   "4 rack slots 5.6 x 3.2 (horizontal) on the Doepfer hole centres")
CAP = [(x - 1.2, y, x + 1.2, y, 1.6) for x, y in RK]


def capd(p, c):
    x1, y1, x2, y2, r = c
    L = (x2 - x1) ** 2 + (y2 - y1) ** 2
    t = 0 if not L else max(0, min(1, ((p[0] - x1) * (x2 - x1) + (p[1] - y1) * (y2 - y1)) / L))
    return math.dist(p, (x1 + t * (x2 - x1), y1 + t * (y2 - y1))) - r


# ---- against the control board ----
miss = [r for r, (x, y, rad, flipped) in sorted(parts.items()) if flipped or not has(x, y, rad, .05)]
nj, npot = sum(r[0] == "J" for r in parts), sum(r[0] == "R" for r in parts)
ok(not miss and (nj, npot) == (16, 12) and "D303" in parts,
   f"every panel hole has its part on the control board: {nj} jacks, {npot} pots, the power LED under the light pipe {miss}")
# ---- back ----
cu = [d for d in draw if d.GetLayer() == pcbnew.B_Cu]
pts, area = [], 0
for d in cu:
    ps = d.GetPolyShape(); area += ps.Area() / 1e12
    for k in range(ps.OutlineCount()):
        o = ps.Outline(k)
        pts += [xy(o.CPoint(j)) for j in range(o.PointCount())]
edge = min([math.dist(q, c[:2]) - c[2] for q in pts for c in circ if abs(q[0] - c[0]) < 6 and abs(q[1] - c[1]) < 6], default=9)
ok(len(cu) == 1 and not zones and cu[0].GetShape() == pcbnew.SHAPE_T_POLY and area > 5000 and min(q[1] for q in pts) >= B0 and max(q[1] for q in pts) <= B1
   and edge >= .5, f"back: one solid copper area without a net, {area:.0f} mm2, between the rails (y {B0} - {B1}), >= 0.5 mm from every hole (min {edge:.2f})")
# ---- ink ----
S = [d for d in draw if d.GetLayer() == pcbnew.F_SilkS]
ink = []
for d in S:
    sh = d.GetShape()
    if sh == pcbnew.SHAPE_T_SEGMENT:
        a, c = xy(d.GetStart()), xy(d.GetEnd())
        k = max(1, int(math.dist(a, c) / .05)); w = pcbnew.ToMM(d.GetWidth()) / 2
        ink += [(a[0] + (c[0] - a[0]) * i / k, a[1] + (c[1] - a[1]) * i / k, w) for i in range(k + 1)]
    elif sh == pcbnew.SHAPE_T_CIRCLE:
        c, r, w = xy(d.GetCenter()), pcbnew.ToMM(d.GetRadius()), pcbnew.ToMM(d.GetWidth()) / 2
        ink += [(c[0] + r * math.cos(i * math.pi / 32), c[1] + r * math.sin(i * math.pi / 32), w) for i in range(64)]
    elif sh == pcbnew.SHAPE_T_POLY:
        ps = d.GetPolyShape()
        for j in range(ps.OutlineCount()):
            o = ps.Outline(j)
            ink += [(*xy(o.CPoint(i)), 0) for i in range(o.PointCount())]
gap = min([math.dist(p[:2], c[:2]) - c[2] - p[2] for p in ink for c in circ if abs(p[0] - c[0]) < 6 and abs(p[1] - c[1]) < 6] + [capd(p[:2], c) - p[2] for p in ink for c in CAP])
ok(gap >= .2, f"ink >= 0.2 mm from every hole and slot (min {gap:.2f})")
off = [p for p in ink if p[0] - p[2] < -.001 or p[0] + p[2] > W + .001 or p[1] - p[2] < -.001 or p[1] + p[2] > H + .001]
ok(not off, f"ink inside the panel outline {off[:2]}")
np_ = sum(d.GetShape() == pcbnew.SHAPE_T_POLY for d in S)
nr = sum(d.GetShape() == pcbnew.SHAPE_T_CIRCLE for d in S)
ng = sum(bool(cs) for _, cs in D["glyphs"])
rings = sum("a" in p for p, _ in D["paths"])
ok(np_ == ng + len(D["fills"]) and nr == rings, f"lettering: {np_ - len(D['fills'])} glyphs ({ng} expected), {len(D['fills'])} arrow heads, {nr} rings of the (-) / (+) marks ({rings} expected)")
lw = min((pcbnew.ToMM(d.GetWidth()) for d in S if d.GetShape() in (pcbnew.SHAPE_T_SEGMENT, pcbnew.SHAPE_T_CIRCLE)), default=9)
ok(lw >= .15, f"silk lines >= 0.15 mm (min {lw:.2f})")
bs = [d.GetText() for d in draw if d.GetLayer() == pcbnew.B_SilkS and isinstance(d, pcbnew.PCB_TEXT)]
ok(len(bs) == 2 and not any("buchla" in s.lower() for s in bs + [""]), f"back: fab note only, no trademark {bs}")
ok('(layer "F.Mask" (type "Top Solder Mask") (color "White")' in txt and '(layer "F.SilkS" (type "Top Silk Screen") (color "Black")' in txt, "stackup: white mask, black silkscreen")
with tempfile.TemporaryDirectory() as d:
    f = pathlib.Path(d) / "d.json"
    subprocess.run([CLI, "pcb", "drc", "--severity-all", "--format", "json", "-o", str(f), str(PCB)], check=True, capture_output=True)
    r = json.loads(f.read_text())
ok(not r["violations"] and not r["unconnected_items"], f"DRC (all severities): {len(r['violations'])} findings {[x['type'] for x in r['violations']][:4]}")
print("\nRESULT:", "ALL PASS" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
