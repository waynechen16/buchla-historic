"""Build kicad/281-panel.kicad_pcb (own .kicad_pro, beside the two boards): the 281 faceplate made as a PCB in the
series panel style "score" (series/PANEL_STYLE.md): 1.6 mm FR4, black mask, ENIG, white silk. Same make-up as 258 / 292.

Geometry and lettering come from tools/gen_panel.py (run it first: it writes panel/281_panel_ink.json).
  ink            -> F.Silkscreen: filled glyph outlines, rules, the OR'S drawing, mode symbols, the A-D rings, scale dots
  holes, slots   -> Edge.Cuts: 22 jacks (6.2), 10 pots (7.2), 4 mode switches (6.4), 2 quadrature toggles (5.0),
                    9 light pipes (2.0, the power lamp at 23.7, 108.0 where the original's remote lamp was), 4 rack slots
  front art      -> F.Cu pour (no net; it grounds through the jack nuts) with tone lines left out, F.Mask openings = gold.
                    Theme (PANEL_STYLE suggestion for the 281: attack / decay ramps), see THEMES below.
                    Also a gold ring round every knob skirt (inside the scale dots), ripples (tone) from the eight time knobs,
                    a gold land under every jack and, round the pulse jacks (TRIG in, PULSE out), short gold rays: the
                    Buchla colour code (orange / red = pulse) in the one colour the panel has
  back           -> solid copper without a net between the rails (keeps the lamps' light out of the FR4); a fab note on B.Silkscreen
No parts, no tracks.

Run with KiCad's own python3. Coordinates are panel mm seen from the front; KiCad = panel + (50, 30), as on the boards.
Refuses to overwrite a board edited by hand (--force overrides).
Options: theme=envelope|modes|quadrature|spine|quiet (default envelope), out=<file> (a trial board written elsewhere: no stamp, its own
.kicad_pro beside it; the real board is not touched), --render (also writes panel/281_panel_pcb_front.png / _back.png,
or <out>_front.png / _back.png for a trial)."""
import hashlib
import json
import math
import pathlib
import subprocess
import sys

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "series"))
import panel_art as art_  # noqa: E402
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
OUT = ROOT / "kicad"
ARG = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
THEME = ARG.get("theme", "envelope")
THEMES = ("envelope", "modes", "quadrature", "spine", "quiet")
assert THEME in THEMES, f"theme={THEME}? one of {THEMES}"
PCB, STAMP, PRO = OUT / "281-panel.kicad_pcb", OUT / ".281-panel_pcb.sha256", OUT / "281-panel.kicad_pro"
TRIAL = "out" in ARG
if TRIAL:
    PCB = pathlib.Path(ARG["out"]).resolve(); STAMP, PRO = None, PCB.with_suffix(".kicad_pro")
if not TRIAL and PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text() != hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit("281-panel.kicad_pcb was edited after generation; not overwriting (--force to override)")
D = json.loads((ROOT / "panel/281_panel_ink.json").read_text())
W, H = D["W"], D["H"]
g = {}                                                      # the geometry block of gen_panel.py (rows, knobs, rules, strip)
src = (ROOT / "tools/gen_panel.py").read_text()
exec(src[src.index("W,H="):src.index("# ---- mechanical check")], g)
B0, B1 = g["BOARD"]
YC, XK, RULES, YB = g["YC"], g["XK"], g["RULES"], g["YB"]
SKIRT, DOTR, SMALL = g["SKIRT"], g["DOTR"], g["SMALL"]
THICK = 1.6                                                 # series: 1.6 mm since 258 (2026-12-03)
REV = "rev 0.1"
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
    if L2 == 0:
        return []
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
strokes = 0
for pts, w in D["polys"]:                                   # mode symbols, the OR'S drawing (lines, resistor, OR gates, arrows)
    for a, c in zip(pts, pts[1:]):
        for p in clip(*a, *c, w):
            seg(*p, pcbnew.F_SilkS, w)
    strokes += 1
for x, y, r, w in D["rings"]:                               # the A-D letters of QUADRATURE and OR'S
    s = shape(pcbnew.SHAPE_T_CIRCLE, pcbnew.F_SilkS, w)
    s.SetCenter(V(x, y)); s.SetEnd(V(x + r, y)); s.SetFilled(False)
for x, y, r in D["dots"]:                                   # scale dots of the attack / decay knobs
    s = shape(pcbnew.SHAPE_T_CIRCLE, pcbnew.F_SilkS, 0)
    s.SetCenter(V(x, y)); s.SetEnd(V(x + r, y)); s.SetFilled(True)
for pts in D["fills"]:                                      # solid triangle heads of the OR'S wiper arrows (2026-12-08)
    s = shape(pcbnew.SHAPE_T_POLY, pcbnew.F_SilkS, 0)
    s.SetPolyShape(poly(pts)); s.SetFilled(True)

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


note(f"281 QUAD FUNCTION GENERATOR PANEL {REV}", W / 2, 123.9)   # bottom rail strip, between the rack slots
note(f"FR4 {THICK} mm, black mask, ENIG", W / 2, 126.0)

# ---- front art: style "score" ----
KNOBS = [(x, y) for x in XK for y in YC]                    # the eight time knobs (skirt r SKIRT, scale dots at DOTR)
SMALLK = [g["KB"], g["KD"]]                                 # OR'S level knobs
JACKS = [(x, y) for _, x, y in D["jacks"]]
PULSE = [(x, y) for n, x, y in D["jacks"] if n.startswith(("TRIG", "PULSE"))]
A = art_.Art()


def envelope(art, yc, x0=28.2, x1=66.6, base=9.6, gap=.95, peak=(43.4, 1.15), rise=(15.0, -.4), tau=(3.4, 1.25),
             bend=(1.6, -.2), steps=260):
    """the 281 theme, one per channel row: a five-line staff that leaves the inputs flat, then each line rises (attack)
    and falls away (exponential decay) as one envelope; the five lines are five settings of the two knobs (the top line
    rises latest and highest and decays slowest), so the staff opens into a fan of attack / decay ramps between the
    ATTACK and DECAY knobs and settles into a staff again before the outputs"""
    for j in range(5):
        y0 = yc + base - j * gap                            # j 0 = bottom line
        xp = peak[0] + peak[1] * j                          # peak (end of attack)
        hp = rise[0] + rise[1] * j                          # rise above the line's own rest height
        tj = tau[0] + tau[1] * j                            # decay time constant (mm)
        kj = bend[0] + bend[1] * j                          # attack curvature: > 1 slow start (RC-like charge seen backwards)
        xs = x0 + 3.0 + .6 * j                              # attack starts here
        pts = []
        for i in range(steps + 1):
            x = x0 + (x1 - x0) * i / steps
            if x < xs:
                v = 0.0
            elif x < xp:
                v = ((x - xs) / (xp - xs)) ** kj
            else:
                v = math.exp(-(x - xp) / tj)
            pts.append((x, y0 - hp * v))
        art.line(pts, "gold")


def jack_rays(art, x, y, n=16):
    """pulse jacks: short gold rays out of the land (r 5.0), long and short in turn"""
    for i in range(n):
        t = 2 * math.pi * i / n + math.pi / n
        r1 = art_.LAND_R + (1.0 if i % 2 == 0 else .6)
        art.line([(x + (art_.LAND_R - .2) * math.cos(t), y + (art_.LAND_R - .2) * math.sin(t)), (x + r1 * math.cos(t), y + r1 * math.sin(t))], "gold", art_.RAY_W)


def ad(u, a=.3, k=4.0):
    """one attack / decay shape over u 0..1: a linear rise over the fraction a, then an exponential fall"""
    return u / a if u < a else math.exp(-k * (u - a) / (1 - a))


def row_staff(art, yc, v, x0=28.2, x1=66.6, base=9.6, gap=.95, hp=12.5, steps=320):
    """a five-line staff along a channel row that follows one shape v(x) in 0..1 (all five lines parallel, as on 258)"""
    for j in range(5):
        art.line([(x, yc + base - j * gap - hp * v(x)) for x in (x0 + (x1 - x0) * i / steps for i in range(steps + 1))], "gold")


def cycle(xs, period, phase=0.0):
    return lambda x: 0.0 if x < xs else ad(((x - xs) / period + phase) % 1)


def transient(xs, xp, tau):
    return lambda x: 0.0 if x < xs else (x - xs) / (xp - xs) if x < xp else math.exp(-(x - xp) / tau)


def sustain(xs, xp, xh, tau):
    return lambda x: 0.0 if x < xs else (x - xs) / (xp - xs) if x < xp else 1.0 if x < xh else math.exp(-(x - xh) / tau)


def spine(art, xc=47.35, y0=None, y1=None, gap=.95, amp=2.2, steps=900):
    """a vertical five-line staff down the lane between the ATTACK and DECAY columns; level with every row it kicks
    out sideways into one attack / decay (towards DECAY) and settles again"""
    y0, y1 = y0 or RULES[0] + 1.2, y1 or YB - 1.2
    for j in range(5):
        pts = []
        for i in range(steps + 1):
            y = y0 + (y1 - y0) * i / steps
            dx = sum(amp * transient(yc - 7.0, yc - 4.2, 3.2)(y) for yc in YC)
            pts.append((xc + (j - 2) * gap + dx, y))
        art.line(pts, "gold")


# THEMES: what the five-line staff of the series becomes on the 281 (series/PANEL_STYLE.md)
#   envelope    in every channel row the staff opens into five attack / decay ramps between the knobs (the first proposal)
#   modes       every row shows one of the three modes of its switch: A cycle, B transient, C sustain, D cycle
#   quadrature  every row cycles; B runs half a cycle behind A and D behind C (quadrature: one falls while the other rises)
#   spine       one vertical staff down the lane between the two knob columns, kicking out into an envelope at every row
#   quiet       no staff: knob rings, ripples, jack lands and rays, dust only
for x, y in KNOBS:
    if THEME != "quiet":
        art_.ripples(A, x, y, DOTR + 1.1, 2.6, 5)            # tone: ripples from the time knobs, outside the scale dots
    A.ring(x, y, SKIRT + .65)                                # gold ring round the knob skirt, inside the scale dots
for x, y in SMALLK:
    A.ring(x, y, SMALL + .7)
for x, y in PULSE:
    jack_rays(A, x, y)
if THEME == "envelope":
    for yc in YC:
        envelope(A, yc)
elif THEME == "modes":
    for yc, v in zip(YC, (cycle(30.0, 12.2), transient(31.0, 43.0, 5.5), sustain(31.0, 39.5, 55.5, 2.6), cycle(30.0, 12.2))):
        row_staff(A, yc, v)
elif THEME == "quadrature":
    for yc, ph in zip(YC, (0.0, .5, 0.0, .5)):
        row_staff(A, yc, cycle(29.0, 18.6, ph))
elif THEME == "spine":
    spine(A)
if THEME != "quiet":
    for x, y, r in ((47.4, 18.4, .5), (46.6, 63.0, .45), (48.2, 87.1, .55), (14.6, 104.0, .4)):   # notes
        A.dot(x, y, r)
keep = [(x, y, DOTR + .9) for x, y in KNOBS] + [(x, y, SMALL + 1.4) for x, y in SMALLK] + [(x, y, 6.4) for x, y in JACKS] + \
       [(c[1], c[2], c[3] + 2.0) for c in D["cuts"] if c[0] == "c" and c[3] < 3.5]          # switches, toggles, light pipes
NDUST = art_.dust(A, W, H, 150, 281, keep, RULES)
RACKCLR = [(x1, y1, x2, y2, art_.RACK_CLEAR) for x1, y1, x2, y2, _ in SLOT]   # rack screw head + washer anywhere along the slot (2026-12-06)
FIG = art_.build(b, W, H, HOLE, SLOT, A, [(RULES[0], RULES[-1])], JACKS, clear=RACKCLR)

# ---- rules ----
ds.m_MinClearance = mm(.2); ds.m_TrackMinWidth = mm(.2); ds.m_CopperEdgeClearance = mm(.5); ds.m_HoleClearance = mm(.25); ds.m_HoleToHoleMin = mm(.25)
pcbnew.SaveBoard(str(PCB), b)
# the stackup is not reachable from KiCad's python API: write it into (setup) so the 3D view and the fab drawing carry the colours
stk = art_.stackup(THICK)
t = PCB.read_text()
assert "(stackup" not in t and "\t(setup\n" in t
PCB.write_text(t.replace("\t(setup\n", "\t(setup\n" + stk, 1))
if not TRIAL:
    STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
d = json.loads(PRO.read_text()) if PRO.exists() else {"meta": {"filename": PRO.name, "version": 3}}
d.setdefault("board", {}).setdefault("design_settings", {})["rules"] = {"min_clearance": .2, "min_track_width": .2, "min_copper_edge_clearance": .5,
                                                                      "min_hole_clearance": .25, "min_hole_to_hole": .25}
PRO.write_text(json.dumps(d, indent=2) + "\n")
print(f"wrote {PCB if TRIAL else PCB.relative_to(ROOT)} ({THEME}): {W} x {H} mm, {THICK} mm, {len(HOLE)} round holes, {len(SLOT)} rack slots, "
      f"{glyphs} glyphs, {rules} ink lines, {strokes} stroked symbols, {len(D['rings'])} rings, {len(D['dots'])} scale dots; back copper {AREA:.0f} mm2; "
      f"front copper {FIG['copper_mm2']:.0f} mm2, gold {FIG['gold_mm2']:.0f} mm2, tone {FIG['tone_mm2']:.0f} mm2, {NDUST} dust dots")
if "--render" in sys.argv:                                  # KiCad draws ENIG bright yellow and black mask brownish
    stem = PCB.with_suffix("") if TRIAL else ROOT / "panel/281_panel_pcb"
    for side in ("top", "bottom"):
        png = pathlib.Path(f"{stem}_{'front' if side == 'top' else 'back'}.png")
        subprocess.run([CLI, "pcb", "render", "--side", side, "--width", "1176", "--height", "1768", "--quality", "high",
                        "--use-board-stackup-colors", "--background", "opaque", "--floor", "-o", str(png), str(PCB)], check=True, capture_output=True)
        print("wrote", png)
