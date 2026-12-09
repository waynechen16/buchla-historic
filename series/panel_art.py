"""Series panel art for the PCB faceplates (style "score", chosen 2026-12-02; see series/PANEL_STYLE.md).

A panel is a 2.0 mm board with black solder mask, ENIG finish and white silkscreen. Four looks come out of three layers:
  black      the mask over a copper pour (the ground of the front)
  deep black the mask where the pour is left out ("tone" lines, seen in raking light)
  gold       the mask opened over the pour (ENIG)
  white      the silkscreen: every functional mark of the original panel, and nothing else

A module's gen_panel_pcb.py draws its silkscreen first, then describes its art with an Art() and calls build(). Every
size below is a manufacturing limit or a series constant: change it here, for every module at once.
Coordinates are panel mm seen from the front; KiCad = panel + OFF.

Run with KiCad's own python3 (it needs pcbnew)."""
import math
import random

import pcbnew

OFF = (50.0, 30.0)
# ---- series constants ----
MASK, SILK, FINISH = "Black", "White", "ENIG"
GOLD_W = .28           # gold line: the width of the mask opening
RAY_W = .34            # short gold strokes (rays, ticks)
TONE_W = .42           # deep-black line: the gap left in the pour
DOT_R = (.2, .2, .25, .3)   # gold dust radii (0.4 - 0.6 mm dots)
LAND_R = 5.0           # gold land under every jack nut: it grounds the front copper through the jack sleeve
COPPER_EDGE = .5       # front copper back from the outline, every hole and every slot
MASK_IN = .1           # a mask opening stays this far inside the copper: the gold edge is the mask's, no bare FR4 shows
HALO = .35             # no gold and no tone line within this of the silkscreen (letters stay clean, silk never on gold)
MIN_GOLD = .2          # thinnest gold feature the board house prints reliably
SLIVER = .2            # copper narrower than this (wedges between crossing tone lines) is removed: no "copper sliver"
MIN_DAM = .15          # black mask between two gold openings at least this wide (2026-12-06): a narrower mask dam flakes off
                       # (non-green mask is the weak case), so gaps under it are closed on purpose instead of by the board house
RACK_CLEAR = 3.5       # no front copper within this of a rack slot's centre line: an M3 head (5.5) or washer (7) pressing on the mask
                       # would wear through to the copper and tie the module ground to the case (2026-12-06; pass clear= to build)


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x + OFF[0]), pcbnew.FromMM(y + OFF[1]))


class Art:
    """gold and tone strokes; 'band' items are clipped to the module's art bands, 'free' ones are not"""

    def __init__(self):
        self.items = []                                    # (kind, layer, banded, geometry, width)

    def line(self, pts, layer="gold", w=None, band=True):
        self.items.append(("line", layer, band, list(pts), w or (GOLD_W if layer == "gold" else TONE_W)))

    def ring(self, x, y, r, layer="gold", w=None, band=True):
        self.items.append(("ring", layer, band, (x, y, r), w or (GOLD_W if layer == "gold" else TONE_W)))

    def dot(self, x, y, r, band=True):
        self.items.append(("dot", "gold", band, (x, y, r), 0))


# ---- motifs (shared by every module; a module picks and places them) ----
def ripples(art, x, y, r0, step, n, layer="tone"):
    for i in range(n):
        art.ring(x, y, r0 + step * i, layer)


def rays(art, x, y, r0, r_long, r_short, n=24, w=RAY_W):
    for i in range(n):
        t = 2 * math.pi * i / n
        r1 = r_short if i % 2 else r_long
        art.line([(x + r0 * math.cos(t), y + r0 * math.sin(t)), (x + r1 * math.cos(t), y + r1 * math.sin(t))], "gold", w)


def staff(art, x0, x1, yc, wave, lines=5, gap=1.05, swell=2.3, amp=5.5, steps=200):
    """a five-line staff that swells, left to right, into the module's waveform: wave(u) in -1..1"""
    for j in range(lines):
        pts = []
        for i in range(steps + 1):
            x = x0 + (x1 - x0) * i / steps
            g = ((x - x0) / (x1 - x0)) ** 2.2
            u = (x - x0) / (9.5 - 5.5 * g)
            pts.append((x, yc + (j - (lines - 1) / 2) * (gap + swell * g) + wave(u) * amp * g))
        art.line(pts, "gold")


def dust(art, W, H, n, seed, keep_out, avoid_y=(), margin=1.5):
    """gold dust: random dots, none within keep_out circles [(x, y, r)] or within 1.2 mm of the y values in avoid_y"""
    rnd = random.Random(seed)
    k = 0
    for _ in range(n):
        x, y = rnd.uniform(margin, W - margin), rnd.uniform(margin, H - margin)
        r = rnd.choice(DOT_R)
        if any(math.hypot(x - cx, y - cy) < cr for cx, cy, cr in keep_out) or any(abs(y - a) < 1.2 for a in avoid_y):
            continue
        art.dot(x, y, r, band=False); k += 1
    return k


# ---- geometry ----
def _poly_of(board, kind, geom, w):
    """one stroke as a polygon set"""
    p = pcbnew.SHAPE_POLY_SET()
    mm = pcbnew.FromMM
    if kind == "line":
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.F_Cu); s.SetWidth(mm(w))
        for a, c in zip(geom, geom[1:]):
            s.SetStart(V(*a)); s.SetEnd(V(*c))
            s.TransformShapeToPolygon(p, pcbnew.F_Cu, 0, mm(.002), pcbnew.ERROR_INSIDE)
    elif kind == "ring":
        x, y, r = geom
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE); s.SetLayer(pcbnew.F_Cu); s.SetWidth(mm(w)); s.SetFilled(False)
        s.SetCenter(V(x, y)); s.SetEnd(V(x + r, y))
        s.TransformShapeToPolygon(p, pcbnew.F_Cu, 0, mm(.002), pcbnew.ERROR_INSIDE)
    else:
        x, y, r = geom
        p = circle(x, y, r)
    return p


def circle(x, y, r, n=96):
    p = pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    rr = r / math.cos(math.pi / n)                         # the chords stay outside the circle
    for i in range(n):
        q = V(x + rr * math.cos(2 * math.pi * i / n), y + rr * math.sin(2 * math.pi * i / n)); p.Append(q.x, q.y)
    return p


def rect(x0, y0, x1, y1):
    p = pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        q = V(x, y); p.Append(q.x, q.y)
    return p


def capsule(x1, y1, x2, y2, r, n=48):
    """a slot: two half circles joined (x1, y1) - (x2, y2)"""
    p = pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    a = math.atan2(y2 - y1, x2 - x1)
    rr = r / math.cos(math.pi / n)
    for cx, cy, t0 in ((x2, y2, a - math.pi / 2), (x1, y1, a + math.pi / 2)):
        for i in range(n // 2 + 1):
            t = t0 + math.pi * i / (n // 2)
            q = V(cx + rr * math.cos(t), cy + rr * math.sin(t)); p.Append(q.x, q.y)
    return p


def inflate(p, d):
    q = p.CloneDropTriangulation() if hasattr(p, "CloneDropTriangulation") else pcbnew.SHAPE_POLY_SET(p)
    q.Inflate(pcbnew.FromMM(d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.FromMM(.005))
    return q


def silk_polys(board, layer=pcbnew.F_SilkS):
    """everything printed on a silkscreen layer, as one polygon set"""
    p = pcbnew.SHAPE_POLY_SET()
    for d in board.GetDrawings():
        if d.GetLayer() == layer:
            d.TransformShapeToPolygon(p, layer, 0, pcbnew.FromMM(.002), pcbnew.ERROR_INSIDE)
    p.Simplify()
    return p


def build(board, W, H, holes, slots, art, bands, lands, clear=()):
    """front copper and mask for a panel. holes [(x, y, r)], slots [(x1, y1, x2, y2, r)] (both cut through), art an Art(),
    bands [(y0, y1)] where banded art may go, lands [(x, y)] jack nuts, clear [(x1, y1, x2, y2, r)] capsules kept free of copper
    (rack screw heads). The silkscreen must be on the board already.
    Adds filled F.Cu shapes (no net) and filled F.Mask shapes (the openings), one per outline; returns figures for the report."""
    silk = silk_polys(board)
    keep = silk if silk.OutlineCount() else pcbnew.SHAPE_POLY_SET()
    keep = inflate(keep, HALO) if keep.OutlineCount() else keep
    band = pcbnew.SHAPE_POLY_SET()
    for y0, y1 in bands:
        band.BooleanAdd(rect(-1, y0, W + 1, y1))
    gold, tone = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    gb, tb = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    for kind, layer, banded, geom, w in art.items:
        p = _poly_of(board, kind, geom, w)
        tgt = (gb if banded else gold) if layer == "gold" else (tb if banded else tone)
        for i in range(p.OutlineCount()):
            tgt.AddOutline(p.Outline(i))
    for s in (gold, tone, gb, tb):
        s.Simplify()
    gb.BooleanIntersection(band); tb.BooleanIntersection(band)
    gold.BooleanAdd(gb); tone.BooleanAdd(tb)
    for x, y in lands:
        gold.BooleanAdd(circle(x, y, LAND_R))
    # copper: the whole front less the edge, the holes, the slots and the tone lines; gold always sits on copper
    cut = pcbnew.SHAPE_POLY_SET()
    for x, y, r in holes:
        cut.BooleanAdd(circle(x, y, r + COPPER_EDGE))
    for x1, y1, x2, y2, r in slots:
        cut.BooleanAdd(capsule(x1, y1, x2, y2, r + COPPER_EDGE))
    for x1, y1, x2, y2, r in clear:
        cut.BooleanAdd(capsule(x1, y1, x2, y2, r))
    if keep.OutlineCount():
        tone.BooleanSubtract(keep); gold.BooleanSubtract(keep)
    cu = rect(COPPER_EDGE, COPPER_EDGE, W - COPPER_EDGE, H - COPPER_EDGE)
    cu.BooleanSubtract(cut)
    tone_cut = pcbnew.SHAPE_POLY_SET(tone); tone_cut.BooleanSubtract(inflate(gold, MASK_IN))   # a gold line keeps its copper
    cu.BooleanSubtract(tone_cut)
    cu = inflate(inflate(cu, -SLIVER / 2), SLIVER / 2)     # round off the thin wedges where tone lines cross at a small angle
    # mask openings: the gold, inside the copper by MASK_IN
    inner = inflate(cu, -MASK_IN)
    gold.BooleanIntersection(inner)
    # drop slivers thinner than the board house prints
    thin = inflate(inflate(gold, -MIN_GOLD / 2), MIN_GOLD / 2)
    gold.BooleanIntersection(thin)
    # then close mask dams narrower than MIN_DAM (gold lines that nearly touch merge here, not at random in the board house)
    gold = inflate(inflate(gold, MIN_DAM / 2), -MIN_DAM / 2)
    gold.BooleanIntersection(inner)
    gold.BooleanIntersection(inflate(inflate(gold, -MIN_GOLD / 2), MIN_GOLD / 2))   # that clip can cut a new sliver (281, 2026-12-09)
    gold.Simplify()
    keep_ = pcbnew.SHAPE_POLY_SET()                        # the clip can leave specks of a few square microns: drop them
    for i in range(gold.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(gold.Outline(i))
        for h in range(gold.HoleCount(i)):
            one.AddHole(gold.Hole(i, h))
        if one.Area() / 1e12 > .01:
            keep_.BooleanAdd(one)
    gold = keep_
    areas = (cu.Area() / 1e12, gold.Area() / 1e12, tone_cut.Area() / 1e12)
    n = {}
    for p, layer in ((cu, pcbnew.F_Cu), (gold, pcbnew.F_Mask)):
        p.Fracture()                                       # holes joined to their outline: one board shape per outline
        n[layer] = p.OutlineCount()
        for i in range(p.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(p.Outline(i))
            s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY); s.SetLayer(layer); s.SetWidth(0)
            s.SetPolyShape(one); s.SetFilled(True); board.Add(s)
    return {"copper_mm2": areas[0], "gold_mm2": areas[1], "tone_mm2": areas[2], "copper_shapes": n[pcbnew.F_Cu], "gold_shapes": n[pcbnew.F_Mask]}


def stackup(thick):
    """the (stackup) block for the board file: the 3D view and the fab drawing carry the series colours"""
    return f"""\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen") (color "{SILK}"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "{MASK}") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "core") (thickness {thick - .09:.2f}) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "{MASK}") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen") (color "{SILK}"))
\t\t\t(copper_finish "{FINISH}")
\t\t\t(dielectric_constraints no)
\t\t)
"""
