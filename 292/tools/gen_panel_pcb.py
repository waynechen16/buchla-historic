"""Build kicad/292-panel.kicad_pcb (own .kicad_pro, beside the main board): the 292 faceplate made as a PCB in the
series panel style "score" (series/PANEL_STYLE.md): 1.6 mm FR4, black mask, ENIG, white silk. Same layout as 258's.

Geometry and lettering come from tools/gen_panel.py (run it first: it writes panel/292_panel_ink.json).
  ink            -> F.Silkscreen: filled glyph outlines, rules, channel lines with their arrow heads, CV lines
  holes, slots   -> Edge.Cuts: 17 jacks (6.2), 4 pots (7.2), 4 toggles (5.0), 8 mode LED light pipes (3.1), the power light pipe
                    (2.0; series spot 77.5, 109.25), 4 rack slots
  front art      -> F.Cu pour (no net; it grounds through the jack nuts) with tone lines left out, F.Mask openings = gold.
                    Theme (PANEL_STYLE suggestion for the 292): a five-line staff that is pinched to almost one line and
                    let go again, as the gate squeezes the signal; it runs in the free corner above the knob diagonal.
                    Also a ring round every OFFSET knob, short rays round each knob (those pointing at a neighbour left
                    out), ripples (tone) from the four knobs, a few notes, gold dust, a land under each jack
  back           -> solid copper without a net between the rails (keeps the mode LEDs' light out of the FR4 and gives
                    the board an even look from the front); a small fab note on B.Silkscreen
No parts, no tracks.

Run with KiCad's own python3. Coordinates are panel mm seen from the front; KiCad = panel + (50, 30), as on the main
board. Refuses to overwrite a board edited by hand (use --force).
Options: theme=pinch|ping|bode|glow|quiet (the front art, default pinch; see THEMES below), out=<file> (a trial board
written elsewhere: no stamp, its own .kicad_pro beside it; the real board is not touched)."""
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
ARG = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
THEME = ARG.get("theme", "pinch")
assert THEME in ("pinch", "ping", "bode", "glow", "quiet"), f"theme={THEME}?"
PCB, STAMP, PRO = OUT / "292-panel.kicad_pcb", OUT / ".292-panel_pcb.sha256", OUT / "292-panel.kicad_pro"
TRIAL = "out" in ARG
if TRIAL:
    PCB = pathlib.Path(ARG["out"]).resolve(); STAMP, PRO = None, PCB.with_suffix(".kicad_pro")
if not TRIAL and PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text() != hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit("292-panel.kicad_pcb was edited after generation; not overwriting (--force to override)")
D = json.loads((ROOT / "panel/292_panel_ink.json").read_text())
W, H = D["W"], D["H"]
g = {}
for line in (ROOT / "tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(BOARD|COL|Y_KNOB|RULES|KNOB_D,KNOB_CAP)=", line):
        exec(line, g)
B0, B1 = g["BOARD"]                                         # between the rails
COL, YK, RULES, KNOB_R = g["COL"], g["Y_KNOB"], g["RULES"], g["KNOB_D"] / 2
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
assert not D["paths"], "stroked paths are not used on the 292 panel"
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


note(f"292 QUAD LOPASS GATE PANEL {REV}", W / 2, 123.9)    # bottom rail strip, between the rack slots
note(f"FR4 {THICK} mm, black mask, ENIG", W / 2, 126.0)

# ---- front art: style "score" ----
KNOBS = list(zip(COL, YK))
JACKS = [(c[1], c[2]) for c in D["cuts"] if c[0] == "c" and abs(c[3] - 3.1) < .01]
A = art_.Art()


def knob_rays(x, y, n=24, r_long=3.4, r_short=2.7):
    """short gold rays round a knob; those pointing at a neighbouring knob are left out"""
    for i in range(n):
        t = 2 * math.pi * i / n
        r0, r1 = KNOB_R + 1.9, KNOB_R + (r_long if i % 2 == 0 else r_short)
        tip = (x + r1 * math.cos(t), y + r1 * math.sin(t))
        if any(math.dist(tip, k) < KNOB_R + 3.6 for k in KNOBS if k != (x, y)):
            continue
        A.line([(x + r0 * math.cos(t), y + r0 * math.sin(t)), tip], "gold", art_.RAY_W)


def pinch(art, p0, p1, lines=5, gap=1.25, pinch_at=.42, waist=.12, open_=2.4, amp=1.6, steps=220):
    """the 292 theme: a five-line staff along p0 -> p1, squeezed to a waist (as the gate closes) and let go again,
    the lines opening out wider and starting to ring (the 'bongo' decay) after the waist"""
    (x0, y0), (x1, y1) = p0, p1
    L = math.dist(p0, p1); ux, uy = (x1 - x0) / L, (y1 - y0) / L; nx, ny = -uy, ux
    for j in range(lines):
        o = j - (lines - 1) / 2
        pts = []
        for i in range(steps + 1):
            s = i / steps
            if s < pinch_at:                                # closing: the spacing narrows smoothly to the waist
                k = waist + (1 - waist) * (1 - (s / pinch_at)) ** 1.6
                ring = 0
            else:                                           # opening: wider than at the start, with a decaying ring
                v = (s - pinch_at) / (1 - pinch_at)
                k = waist + (open_ - waist) * (1 - (1 - v) ** 2)
                ring = amp * math.sin(v * 5.2 * math.pi) * math.exp(-2.6 * v) * v
            d = o * gap * k + ring
            pts.append((x0 + ux * L * s + nx * d, y0 + uy * L * s + ny * d))
        art.line(pts, "gold")


def ping(art, p0, p1, lines=5, gap=1.15, hit=.16, amp=2.6, cycles=6.5, decay=3.6, steps=320):
    """a quiet staff that is struck: every line jumps into one damped sine (the low-pass gate's 'bongo' ping) and rings out"""
    (x0, y0), (x1, y1) = p0, p1
    L = math.dist(p0, p1); ux, uy = (x1 - x0) / L, (y1 - y0) / L; nx, ny = -uy, ux
    for j in range(lines):
        o = j - (lines - 1) / 2
        pts = []
        for i in range(steps + 1):
            s = i / steps
            v = max(0.0, (s - hit) / (1 - hit))
            env = (1 - math.exp(-v * 40)) * math.exp(-decay * v)     # a fast strike, then the vactrol's slow decay
            d = o * gap * (1 + .35 * env) + amp * env * math.sin(2 * math.pi * cycles * v)
            pts.append((x0 + ux * L * s + nx * d, y0 + uy * L * s + ny * d))
        art.line(pts, "gold")


def bode(art, x0, x1, ys, corners, slope=.82, soft=3.2, steps=220):
    """five low-pass responses, flat then rolling off (one corner each, the gate opening wider line by line): the
    lowest line bends first; their roll-off runs parallel to the knob diagonal"""
    for y, xc in zip(ys, corners):
        pts = []
        for i in range(steps + 1):
            x = x0 + (x1 - x0) * i / steps
            pts.append((x, y + slope * soft * math.log1p(math.exp((x - xc) / soft))))
        art.line(pts, "gold")


# THEMES: what the five-line staff of the series becomes on the 292 (series/PANEL_STYLE.md)
#   pinch  squeezed to a waist and let go, ringing (the first proposal)
#   ping   a quiet staff struck once, ringing out as a damped sine (the bongo sound of a low-pass gate)
#   bode   five low-pass response curves, flat then rolling off, parallel to the knob diagonal
#   glow   no staff: the knobs shine like the vactrols' lamps (long rays, a dotted halo), ripples as before
#   quiet  no staff, no rays, no ripples: knob rings, jack lands and dust only
for x, y in KNOBS:
    if THEME != "quiet":
        art_.ripples(A, x, y, KNOB_R + 3.3, 2.6, 7)        # tone: ripples from the four OFFSET knobs (they interfere)
    A.ring(x, y, KNOB_R + 1.0)                              # gold ring round the knob skirt
    if THEME == "glow":
        knob_rays(x, y, 36, 5.6, 3.9)
        for i in range(56):                                 # dotted halo
            t = 2 * math.pi * i / 56; r = KNOB_R + 7.2
            q = (x + r * math.cos(t), y + r * math.sin(t))
            if all(math.dist(q, k) > KNOB_R + 3.0 for k in KNOBS if k != (x, y)):
                A.dot(*q, .25)
    elif THEME != "quiet":
        knob_rays(x, y)
if THEME == "pinch":                                        # the free corner above the knob diagonal
    pinch(A, (35.5, 40.5), (W, 51.5))
elif THEME == "ping":
    ping(A, (33.5, 41.0), (W, 52.5))
elif THEME == "bode":
    bode(A, 33.0, W, [39.6 + 1.15 * j for j in range(5)], [66.0 - 4.5 * j for j in range(5)])
if THEME in ("pinch", "ping", "bode"):
    for x, y, r in ((47.0, 47.6, .6), (58.5, 41.0, .45), (73.5, 44.0, .5), (13.0, 80.0, .55), (30.5, 92.0, .4)):   # notes
        A.dot(x, y, r)
keep = [(x, y, KNOB_R + 2.2) for x, y in KNOBS] + [(x, y, 6.2) for x, y in JACKS] + \
       [(c[1], c[2], c[3] + 2.0) for c in D["cuts"] if c[0] == "c" and c[3] < 3]                 # toggles, LEDs
NDUST = art_.dust(A, W, H, 140, 292, keep, RULES)
RACKCLR = [(x1, y1, x2, y2, art_.RACK_CLEAR) for x1, y1, x2, y2, _ in SLOT]   # rack screw head + washer anywhere along the slot (2026-12-06)
FIG = art_.build(b, W, H, HOLE, SLOT, A, [(RULES[1], RULES[2])], JACKS, clear=RACKCLR)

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
      f"{glyphs} glyphs, {rules} ink lines, {len(D['fills'])} arrow heads; back copper {AREA:.0f} mm2; "
      f"front copper {FIG['copper_mm2']:.0f} mm2, gold {FIG['gold_mm2']:.0f} mm2, tone {FIG['tone_mm2']:.0f} mm2, {NDUST} dust dots")
