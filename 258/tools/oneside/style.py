"""Colours for the one-side VCO card (kicad/258-vco-oneside.kicad_pcb): blue mask (MASK below), white silkscreen, OSP
(FINISH below), and the series motif on the back (bare copper under OSP; gold only with ENIG) (the side seen once the module is built), next to the title block.

The motif is series/panel_art.staff(): five lines that swell into the oscillator's wave. It is made of solder-mask
openings over the back AGND pour only - never over a track, a pad or a via of another net, never under the silkscreen -
so it changes no copper and no connection. Run it again after the board changes: it removes its own openings first.

Run with KiCad's own python3:  .../python3 258/tools/oneside/style.py"""
import json
import math
import pathlib
import sys

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parent / "series"))
import panel_art as art_  # noqa: E402

PCB = ROOT / "kicad/258-vco-oneside.kicad_pcb"
PRO = PCB.with_suffix(".kicad_pro")
KEEP = .25                   # opening this far inside the AGND fill
CLEAR = .3                   # and this far from the silkscreen, from every pad and every via
L, HGT = 17.0, 3.6           # motif length and height, mm
MASK = "Blue"                # this card's mask colour (2026-12-03; the series panels stay black); silk white
FINISH = "OSP"               # 2026-12-03 (was ENIG, too dear): the motif shows as bare copper under OSP, darkening with age
pro = PRO.read_bytes()       # SaveBoard rewrites the project file: put it back afterwards
b = pcbnew.LoadBoard(str(PCB))
ZONES, FPS, TRACKS, DRAW = list(b.Zones()), list(b.GetFootprints()), list(b.GetTracks()), list(b.GetDrawings())   # read once: KiCad's lists go stale
for d in [d for d in DRAW if d.GetLayer() == pcbnew.B_Mask]:
    b.Remove(d)                                          # this script's previous openings

safe = pcbnew.SHAPE_POLY_SET()
for z in ZONES:
    if z.GetNetname() == "AGND" and z.IsOnLayer(pcbnew.B_Cu):
        f = z.GetFilledPolysList(pcbnew.B_Cu)
        for i in range(f.OutlineCount()):
            safe.AddOutline(f.Outline(i))
            for h in range(f.HoleCount(i)):
                safe.AddHole(f.Hole(i, h), -1)
safe.Simplify()
safe = art_.inflate(safe, -KEEP)
avoid = art_.silk_polys(b, pcbnew.B_SilkS)          # board texts (title block, trimmer and jumper words)
for fp in FPS:                             # and every part's silk: its reference and its outline
    for it in [fp.Reference()] + list(fp.GraphicalItems()):
        if it.GetLayer() == pcbnew.B_SilkS and (not isinstance(it, pcbnew.PCB_TEXT) or it.IsVisible()):
            it.TransformShapeToPolygon(avoid, pcbnew.B_SilkS, 0, pcbnew.FromMM(.005), pcbnew.ERROR_INSIDE)
for fp in FPS:
    for q in fp.Pads():
        if q.IsOnLayer(pcbnew.B_Cu) or q.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            q.TransformShapeToPolygon(avoid, pcbnew.B_Cu, 0, pcbnew.FromMM(.005), pcbnew.ERROR_INSIDE)
for t in TRACKS:
    if t.Type() == pcbnew.PCB_VIA_T:
        t.TransformShapeToPolygon(avoid, pcbnew.B_Cu, 0, pcbnew.FromMM(.005), pcbnew.ERROR_INSIDE)
avoid.Simplify()
safe.BooleanSubtract(art_.inflate(avoid, CLEAR))


def motif(x0, yc):
    a = art_.Art()
    art_.staff(a, x0, x0 + L, yc, math.sin, gap=.5, swell=.25, amp=1.0, steps=160)
    p = pcbnew.SHAPE_POLY_SET()
    for kind, layer, band, geom, w in a.items:
        q = art_._poly_of(b, kind, geom, w)
        for i in range(q.OutlineCount()):
            p.AddOutline(q.Outline(i))
    p.Simplify()
    return p


title = [t for t in DRAW if t.GetLayer() == pcbnew.B_SilkS and isinstance(t, pcbnew.PCB_TEXT) and t.GetText().startswith("258 DUAL OSC")]
tb = title[0].GetBoundingBox()
tx = (pcbnew.ToMM(tb.GetLeft()) + pcbnew.ToMM(tb.GetRight())) / 2 - art_.OFF[0]
ty = pcbnew.ToMM(tb.GetTop()) - art_.OFF[1]
best = None
for L in (17.0, 14.0, 11.0, 8.0):                        # the longest motif that fits somewhere near the title block
    base = motif(0, 0)
    base_area = base.Area()
    cand = sorted((math.hypot(x0 + L / 2 - tx, yc - ty), x0, yc) for x0 in [1.0 + .5 * i for i in range(int((78.5 - L) / .5) + 1)]
                  for yc in [11.5 + .5 * j for j in range(int((53.0 - HGT / 2 - 11.5) / .5) + 1)])
    for d, x0, yc in cand:
        m = pcbnew.SHAPE_POLY_SET(base); m.Move(pcbnew.VECTOR2I(pcbnew.FromMM(x0 + art_.OFF[0]) - pcbnew.FromMM(art_.OFF[0]), pcbnew.FromMM(yc + art_.OFF[1]) - pcbnew.FromMM(art_.OFF[1])))
        cut = pcbnew.SHAPE_POLY_SET(m); cut.BooleanIntersection(safe)
        if cut.Area() > .995 * base_area:
            best = (d, x0, yc, m); break
    if best:
        break
if not best:
    sys.exit("no room for the motif")
_, x0, yc, m = best
m.BooleanIntersection(safe)
m.Fracture()
for i in range(m.OutlineCount()):
    one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(m.Outline(i))
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY); s.SetLayer(pcbnew.B_Mask); s.SetWidth(0)
    s.SetPolyShape(one); s.SetFilled(True); b.Add(s)
pcbnew.SaveBoard(str(PCB), b)
PRO.write_bytes(pro)
t = PCB.read_text()
stk = art_.stackup(1.6).replace(f'(color "{art_.MASK}")', f'(color "{MASK}")').replace(f'(copper_finish "{art_.FINISH}")', f'(copper_finish "{FINISH}")')
if "(stackup" in t:                                      # replace an earlier block
    a = t.index("\t\t(stackup"); z = t.index("\n\t\t)\n", a) + 5
    t = t[:a] + stk + t[z:]
else:
    t = t.replace("\t(setup\n", "\t(setup\n" + stk, 1)
PCB.write_text(t)
print(f"motif {L:g} mm long at x {x0:.1f} - {x0 + L:.1f}, y {yc:.1f} (front view), {m.Area() / 1e12:.1f} mm2 of gold in {m.OutlineCount()} shapes; "
      f"stackup: {MASK} mask, {art_.SILK} silk, {FINISH}")
