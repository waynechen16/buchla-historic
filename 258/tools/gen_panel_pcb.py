"""Build kicad/258-panel.kicad_pcb (own .kicad_pro, beside the other boards): the 258 faceplate made as a PCB
in the series panel style "score" (series/PANEL_STYLE.md, chosen 2026-12-02): 1.6 mm FR4, black mask, ENIG, white silk.

Geometry and lettering come from tools/gen_panel.py (run it first: it writes panel/258_panel_ink.json).
  ink            -> F.Silkscreen: filled glyph outlines, rules, waveform symbols, arrows, the (-)/(+) marks
  holes, slots   -> Edge.Cuts: 16 jacks, 12 pots, the 2.0 mm light pipe, 4 rack slots
  front art      -> F.Cu pour (no net; it grounds through the jack nuts) with tone lines left out, F.Mask openings = gold:
                    a five-line staff that swells into each oscillator's wave (sine above, square below), rays round
                    FREQ, a ring round every knob, ripples (tone) from FREQ and the knobs, gold dust, a land under each jack
  back           -> solid copper without a net between the rails (keeps the power LED's light out of the FR4 and
                    gives the board an even look from the front); a small fab note on B.Silkscreen
No parts, no tracks.

Run with KiCad's own python3. Coordinates are panel mm seen from the front; KiCad = panel + (50, 30), as on the other
boards. Refuses to overwrite a board edited by hand (use --force)."""
import hashlib
import json
import math
import pathlib
import re
import sys

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "series"))
import panel_art as art_  # noqa: E402
OUT = ROOT / "kicad"
PCB, STAMP, PRO = OUT / "258-panel.kicad_pcb", OUT / ".258-panel_pcb.sha256", OUT / "258-panel.kicad_pro"
if PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text() != hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit("258-panel.kicad_pcb was edited after generation; not overwriting (--force to override)")
D = json.loads((ROOT / "panel/258_panel_ink.json").read_text())
W, H = D["W"], D["H"]
g = {}
for line in (ROOT / "tools/gen_panel.py").read_text().splitlines():
    if line.startswith("BOARD ="):
        exec(line, g)
B0, B1 = g["BOARD"]                                         # between the rails
THICK = 1.6                                                 # 2026-12-03 (was 2.0): the standard JLCPCB thickness
REV = "rev 0.2"                                             # 0.2: series style "score" (black, gold, white)
GAP = .25                                                   # board left between ink and a hole edge (the nuts hide it)
OFF = (50.0, 30.0)
mm = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(mm(x + OFF[0]), mm(y + OFF[1]))


b = pcbnew.CreateEmptyBoard()
ds = b.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.SetBoardThickness(mm(THICK))


def shape(kind, layer, w=.1):
    s = pcbnew.PCB_SHAPE(b, kind)
    s.SetLayer(layer); s.SetWidth(mm(w)); b.Add(s)
    return s


def seg(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, w=.1):
    s = shape(pcbnew.SHAPE_T_SEGMENT, layer, w)
    s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2))


# ---- outline and cut-outs ----
for a in ((0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)):
    seg(*a)


def arc(cx, cy, sx, sy, side):
    """half circle from (sx, sy) around (cx, cy), bulging towards -x / +x (side)"""
    for px, py in ((sx, sy), (2 * cx - sx, 2 * cy - sy)):   # KiCad folds -180 into +180: try the other end, not the other sign
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC)
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); s.SetCenter(V(cx, cy)); s.SetStart(V(px, py))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))
        if (pcbnew.ToMM(s.GetArcMid().x) - OFF[0] - cx) * side > 0:
            b.Add(s)
            return
    raise SystemExit("slot arc")


HOLE, SLOT = [], []                                         # (x, y, r); capsules (x1, y1, x2, y2, r)
for c in D["cuts"]:
    if c[0] == "c":
        s = shape(pcbnew.SHAPE_T_CIRCLE, pcbnew.Edge_Cuts)
        s.SetCenter(V(c[1], c[2])); s.SetEnd(V(c[1] + c[3], c[2]))
        HOLE.append((c[1], c[2], c[3]))
    else:                                                   # rack slot: horizontal stadium
        _, x, y, w_, h_ = c
        assert w_ > h_, "only horizontal slots on this panel"
        r = h_ / 2; l, rr = x - w_ / 2 + r, x + w_ / 2 - r
        seg(l, y - r, rr, y - r); seg(l, y + r, rr, y + r); arc(l, y, l, y - r, -1); arc(rr, y, rr, y + r, 1)
        SLOT.append((l, y, rr, y, r))


# ---- ink on F.Silkscreen ----
def poly(c):
    p = pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    for x, y in c:
        q = V(x, y); p.Append(q.x, q.y)
    return p


def inside(pt, c):
    x, y = pt; n = False
    for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            n = not n
    return n


glyphs = 0
for bold, cs in D["glyphs"]:                                # lettering: filled outlines
    if not cs:
        continue
    solid, holes = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    for i, c in enumerate(cs):                              # even-odd nesting: depth 0 / 2 = ink, depth 1 = counter (O, A, 0 ...)
        depth = sum(inside(c[0], o) for j, o in enumerate(cs) if j != i)
        (holes if depth % 2 else solid).BooleanAdd(poly(c))
    if holes.OutlineCount():
        solid.BooleanSubtract(holes)
    if bold:                                                # the SVG strokes each glyph with this width
        solid.Inflate(mm(bold / 2), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(.005))
    solid.Fracture()
    s = shape(pcbnew.SHAPE_T_POLY, pcbnew.F_SilkS, 0)
    s.SetPolyShape(solid); s.SetFilled(True); glyphs += 1


def clip(x1, y1, x2, y2, w):
    """the parts of an ink line that stay GAP clear of every hole: [(xa, ya, xb, yb)]"""
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    cut = []
    for cx, cy, r in HOLE:
        m = r + GAP + w / 2
        fx, fy = x1 - cx, y1 - cy
        bq, cq = 2 * (fx * dx + fy * dy), fx * fx + fy * fy - m * m
        disc = bq * bq - 4 * L2 * cq
        if disc > 0:
            sq = math.sqrt(disc)
            cut.append(((-bq - sq) / (2 * L2), (-bq + sq) / (2 * L2)))
    out, a = [], 0.0
    for t0, t1 in sorted(cut):
        if t1 <= a or t0 >= 1:
            continue
        if t0 > a:
            out.append((a, t0))
        a = max(a, t1)
    if a < 1:
        out.append((a, 1.0))
    return [(x1 + dx * p, y1 + dy * p, x1 + dx * q, y1 + dy * q) for p, q in out if (q - p) * math.sqrt(L2) > .05]


rules = 0
for x1, y1, x2, y2, w in D["lines"]:                        # rules end flush with the panel edge (round caps)
    if x1 == 0 and x2 == W:
        x1, x2 = w / 2, W - w / 2
    for p in clip(x1, y1, x2, y2, w):
        seg(*p, pcbnew.F_SilkS, w); rules += 1

NUM = r"-?\d+(?:\.\d+)?"
strokes = 0
for d, w in D["paths"]:                                     # stroked shapes: waveforms, arrow shafts, the rings of (-) / (+)
    m = re.fullmatch(rf"M({NUM}) ({NUM}) a({NUM}) \3 0 1 0 ({NUM}) 0 a\3 \3 0 1 0 -\4 0", d)
    if m:                                                   # two half circles = a ring
        x, y, r = float(m[1]), float(m[2]), float(m[3])
        s = shape(pcbnew.SHAPE_T_CIRCLE, pcbnew.F_SilkS, w)
        s.SetCenter(V(x + r, y)); s.SetEnd(V(x + 2 * r, y)); s.SetFilled(False); strokes += 1
        continue
    tok = re.findall(rf"[MLQ]|{NUM}", d)
    pts, i, cur = [], 0, None
    while i < len(tok):
        c = tok[i]
        if c in "ML":
            cur = (float(tok[i + 1]), float(tok[i + 2])); pts.append(cur); i += 3
        elif c == "Q":                                      # quadratic Bezier, 16 chords
            (qx, qy), (ex, ey) = (float(tok[i + 1]), float(tok[i + 2])), (float(tok[i + 3]), float(tok[i + 4]))
            for k in range(1, 17):
                t = k / 16
                pts.append(((1 - t) ** 2 * cur[0] + 2 * t * (1 - t) * qx + t * t * ex, (1 - t) ** 2 * cur[1] + 2 * t * (1 - t) * qy + t * t * ey))
            cur = (ex, ey); i += 5
        else:
            raise SystemExit(f"path not understood: {d}")
    for a, c in zip(pts, pts[1:]):
        seg(*a, *c, pcbnew.F_SilkS, w)
    strokes += 1
for c in D["fills"]:                                        # arrow heads
    s = shape(pcbnew.SHAPE_T_POLY, pcbnew.F_SilkS, 0)
    s.SetPolyShape(poly([tuple(p) for p in c])); s.SetFilled(True)

# ---- back: solid copper without a net, between the rails (a filled shape, not a zone: a zone with no pad on it
#      is "isolated copper" to the DRC). 0.5 mm back from every hole, as the copper-to-edge rule asks.
EDGE = .5
cu = poly([(1.0, B0 + .5), (W - 1.0, B0 + .5), (W - 1.0, B1 - .5), (1.0, B1 - .5)])
for cx, cy, r in HOLE:
    k = pcbnew.SHAPE_POLY_SET(); k.NewOutline(); n_ = 72; rr = (r + EDGE + .01) / math.cos(math.pi / n_)   # the chords stay outside the circle
    for a in range(n_):
        q = V(cx + rr * math.cos(2 * math.pi * a / n_), cy + rr * math.sin(2 * math.pi * a / n_)); k.Append(q.x, q.y)
    cu.BooleanSubtract(k)
AREA = cu.Area() / 1e12
cu.Fracture()
s = shape(pcbnew.SHAPE_T_POLY, pcbnew.B_Cu, 0)
s.SetPolyShape(cu); s.SetFilled(True)


def note(s, x, y, size=1.0):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(pcbnew.B_SilkS); t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(.15)); b.Add(t)


note(f"258 DUAL OSCILLATOR PANEL {REV}", W / 2, 123.9)      # bottom rail strip, between the rack holes
note(f"FR4 {THICK} mm, black mask, ENIG", W / 2, 126.0)

# ---- front art: style "score" ----
DY = 57.0
FREQ, FINE = (64.4, 49.6), (63.9, 30.2)
KNOBS = [(22.1, 34.3), (42.9, 34.3), (11.3, 52.3), (32.4, 52.3)]
RULES = (6.0, 22.8, 64.5, 79.8, 121.6)
JACKS = [(c[1], c[2]) for c in D["cuts"] if c[0] == "c" and abs(c[3] - 3.1) < .01]
A = art_.Art()
for k in (0, 1):
    d = k * DY
    fx, fy = FREQ[0], FREQ[1] + d
    art_.ripples(A, fx, fy, 15.5, 2.6, 22)                  # tone: ripples from FREQ
    for x, y in KNOBS:
        for r in (10.9, 12.5, 14.1):
            A.ring(x, y + d, r, "tone")
    wave = (lambda u: math.sin(u)) if k == 0 else (lambda u: (1 if math.sin(u) > 0 else -1) * min(1, abs(math.sin(u)) * 3))
    art_.staff(A, 0, W, 41.5 + d, wave)                     # the staff that becomes this oscillator's wave
    art_.rays(A, fx, fy, 12.9, 17.4, 15.4)
    for x, y in KNOBS:
        A.ring(x, y + d, 9.3)
    A.ring(FINE[0], FINE[1] + d, 5.2)
    for x, y, r in ((48.5, 44.0, .75), (51.5, 55.8, .5), (3.8, 31.0, .6), (76.5, 31.5, .45), (46.5, 58.0, .4)):   # notes
        A.dot(x, y + d, r)
keep = [(FREQ[0], FREQ[1] + dd, 18.5) for dd in (0, DY)] + [(x, y + dd, 10.6) for x, y in KNOBS for dd in (0, DY)] + [(x, y, 6.2) for x, y in JACKS]
NDUST = art_.dust(A, W, H, 120, 258, keep, RULES)
RACKCLR = [(x1, y1, x2, y2, art_.RACK_CLEAR) for x1, y1, x2, y2, _ in SLOT]   # rack screw head + washer anywhere along the slot (2026-12-06)
FIG = art_.build(b, W, H, HOLE, SLOT, A, [(RULES[1] + k * DY, RULES[2] + k * DY) for k in (0, 1)], JACKS, clear=RACKCLR)

# ---- rules ----
ds.m_MinClearance = mm(.2); ds.m_TrackMinWidth = mm(.2); ds.m_CopperEdgeClearance = mm(.5); ds.m_HoleClearance = mm(.25); ds.m_HoleToHoleMin = mm(.25)
pcbnew.SaveBoard(str(PCB), b)
# the stackup is not reachable from KiCad's python API: write it into (setup) so the 3D view and the fab drawing carry the colours
stk = art_.stackup(THICK)
t = PCB.read_text()
assert "(stackup" not in t and "\t(setup\n" in t
PCB.write_text(t.replace("\t(setup\n", "\t(setup\n" + stk, 1))
STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
d = json.loads(PRO.read_text()) if PRO.exists() else {"meta": {"filename": PRO.name, "version": 3}}
d.setdefault("board", {}).setdefault("design_settings", {})["rules"] = {"min_clearance": .2, "min_track_width": .2, "min_copper_edge_clearance": .5,
                                                                      "min_hole_clearance": .25, "min_hole_to_hole": .25}
PRO.write_text(json.dumps(d, indent=2) + "\n")
print(f"wrote {PCB.relative_to(ROOT)}: {W} x {H} mm, {THICK} mm, {len(HOLE)} round holes, {len(SLOT)} rack slots, "
      f"{glyphs} glyphs, {rules} rules, {strokes} stroked shapes, {len(D['fills'])} arrow heads; "
      f"front copper {FIG['copper_mm2']:.0f} mm2, gold {FIG['gold_mm2']:.0f} mm2, tone {FIG['tone_mm2']:.0f} mm2, {NDUST} dust dots")
