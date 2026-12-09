"""silk for the one-side VCO card: every reference next to its part (under it, else over it, else beside it), clear of
pads, footprint outlines and other texts; trimmer and jumper words knocked out; title block on the back.
usage: silk.py board.kicad_pcb [texts.json]   - with texts.json: write the text positions there too"""
import pcbnew, sys, json, math
PCB = sys.argv[1]; b = pcbnew.LoadBoard(PCB); mm = pcbnew.ToMM; F = pcbnew.FromMM
H, Wd, TH = .7, .5, .1                                     # reference text: height, width, line
FP = {f.GetReference(): f for f in b.GetFootprints()}
BS = pcbnew.B_SilkS
def R(bb, m=0): return [mm(bb.GetLeft()) - m, mm(bb.GetTop()) - m, mm(bb.GetRight()) + m, mm(bb.GetBottom()) + m]
hit = lambda a, c: a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
eb = R(b.GetBoardEdgesBoundingBox(), -.6)
pads, gfx = [], {}
for r, f in FP.items():
    for q in f.Pads():
        if q.IsOnLayer(pcbnew.B_Cu): pads.append(R(q.GetBoundingBox(), .15))
    g = []
    for gi in f.GraphicalItems():
        if gi.GetLayer() == BS and isinstance(gi, pcbnew.PCB_SHAPE):
            bb = R(gi.GetBoundingBox(), .05)
            if gi.GetShape() in (pcbnew.SHAPE_T_RECT, pcbnew.SHAPE_T_CIRCLE):
                w = .2; g += [[bb[0], bb[1], bb[2], bb[1] + w], [bb[0], bb[3] - w, bb[2], bb[3]], [bb[0], bb[1], bb[0] + w, bb[3]], [bb[2] - w, bb[1], bb[2], bb[3]]]
            else: g.append(bb)
    gfx[r] = g
allg = [q for g in gfx.values() for q in g]
placed = []                                                # boxes of the texts already set
def ok(bx, m=.08):
    q = [bx[0] - m, bx[1] - m, bx[2] + m, bx[3] + m]
    return bx[0] > eb[0] and bx[1] > eb[1] and bx[2] < eb[2] and bx[3] < eb[3] and not any(hit(q, p) for p in pads) and not any(hit(q, p) for p in allg) and not any(hit(q, p) for p in placed)
def cy(f): return f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox()
# ---- free texts first: trimmer words, jumper words, title ----
TRIM = {"1V/OCT": "R170", "OFFSET": "R110", "HF": "R119", "SHAPE 0": "R145", "SINE": "R161"}
jp = {"SAW": [(r, "1") for r in ("JP101", "JP102", "JP103")], "SQ": [(r, "3") for r in ("JP101", "JP102", "JP103")]}
title = []
notes = []
for t in list(b.GetDrawings()):
    if not isinstance(t, pcbnew.PCB_TEXT): continue
    s = t.GetText()
    if s in TRIM:
        c = cy(FP[TRIM[s]]); t.SetIsKnockout(True)
        t.SetTextSize(pcbnew.VECTOR2I(F(.65), F(.65))); t.SetTextThickness(F(.12))
        own_ = set(map(tuple, gfx[TRIM[s]]))               # the word may touch its own trimmer's outline
        for dy in (3.15, 3.1, 3.2, 3.05, 3.25, 3.0):
            t.SetPosition(pcbnew.VECTOR2I(c.GetCenter().x, c.GetCenter().y + F(dy))); bx = R(t.GetBoundingBox())
            if not any(hit(bx, p) for p in pads) and not any(hit(bx, p) for p in allg if tuple(p) not in own_) and not any(hit(bx, p) for p in placed): break
        else: notes.append(f"{s}: no clear spot under {TRIM[s]}")
        placed.append(R(t.GetBoundingBox(), .05))
    elif s in jp:
        r, n = jp[s].pop(0); p = FP[r].FindPadByNumber(n).GetPosition(); t.SetIsKnockout(True); done = False
        for dy in (-2.15, -2.3, -2.45, 2.15, 2.3, 2.45):
            for dx in (0, -.3, .3, -.6, .6):
                t.SetPosition(pcbnew.VECTOR2I(p.x + F(dx), p.y + F(dy)))
                if ok(R(t.GetBoundingBox()), .02): done = True; break
            if done: break
        if not done: notes.append(f"{s} at {r}: no clear spot")
        placed.append(R(t.GetBoundingBox(), .05))
    else:
        title.append(t)
# title block on the back: the free spot nearest the bottom corner beside the references
title.sort(key=lambda t: -t.GetTextHeight())
for t, sz in zip(title, (.9, .7)):
    t.SetTextSize(pcbnew.VECTOR2I(F(sz), F(sz))); t.SetTextThickness(F(.14 if sz > .8 else .1))
    t.SetLayer(BS); t.SetMirrored(True); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_TOP)
best = None
for x in [50 + 4 + .5 * i for i in range(120)]:
    for y in [30 + 40 + .5 * j for j in range(24)]:
        title[0].SetPosition(pcbnew.VECTOR2I(F(x), F(y))); title[1].SetPosition(pcbnew.VECTOR2I(F(x), F(y + 1.4)))
        bs = [R(t.GetBoundingBox()) for t in title]; u = [min(q[0] for q in bs) - .3, min(q[1] for q in bs) - .3, max(q[2] for q in bs) + .3, max(q[3] for q in bs) + .3]
        foot = [R(cy(f), .3) for f in FP.values() if f.IsFlipped()]
        if ok(u, 0) and not any(hit(u, q) for q in foot):
            d = math.hypot(x - 50 - 14, y - 30 - 45)
            if best is None or d < best[0]: best = (d, x, y, u)
if best:
    title[0].SetPosition(pcbnew.VECTOR2I(F(best[1]), F(best[2]))); title[1].SetPosition(pcbnew.VECTOR2I(F(best[1]), F(best[2] + 1.4))); placed.append(best[3])
    print(f"title block on the back at ({best[1] - 50:.1f}, {best[2] - 30:.1f}), {best[3][2] - best[3][0]:.1f} x {best[3][3] - best[3][1]:.1f} mm")
else:
    for t in title: t.SetLayer(pcbnew.F_SilkS); t.SetMirrored(False)
    notes.append("title block: no room on the back, left on the front")
# ---- references ----
how = {}
def kindof(f):
    n = f.GetFPID().GetLibItemName().wx_str()
    return "trim" if n.startswith("Potentiometer") else "big" if n.startswith(("SOIC", "C_Rect", "CP_Elec", "PinHeader")) else "small"
import os
FIRST = os.environ.get("FIRST", "").split(",")               # parts with few free spots get theirs before the others
order = sorted((f for f in FP.values() if f.IsFlipped()), key=lambda f: (f.GetReference() not in FIRST, kindof(f) != "small", round(mm(cy(f).GetCenter().y)), mm(cy(f).GetCenter().x)))
for f in order:
    f.Value().SetVisible(False); t = f.Reference(); r = f.GetReference()
    t.SetLayer(BS); t.SetVisible(True); t.SetMirrored(True); t.SetKeepUpright(True)
    t.SetTextSize(pcbnew.VECTOR2I(F(Wd), F(H))); t.SetTextThickness(F(TH))
    c = cy(f); cr = R(c); cx, cyy = c.GetCenter().x, c.GetCenter().y
    t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetPosition(c.GetCenter()); tb = R(t.GetBoundingBox()); tw, th = tb[2] - tb[0], tb[3] - tb[1]
    cand = []
    for name, dy in (("under", cr[3] - mm(cyy) + th / 2 - .2), ("over", cr[1] - mm(cyy) - th / 2 + .2)):
        for e in (0, .12, .24, -.12, .36):
            for dx in (0, -.25, .25, -.5, .5):
                cand.append((name, 0, dx, dy + (e if dy > 0 else -e)))
    for name, dx in (("beside", cr[2] - mm(cx) + th / 2 - .15), ("beside", cr[0] - mm(cx) - th / 2 + .15)):
        for e in (0, .15, .3):
            for dy in (0, -.4, .4, -.8, .8):
                cand.append((name, 90, dx + (e if dx > 0 else -e), dy))
    for d_, a_, dx, dy in sorted((math.hypot(i * .25, j * .25), a_, i * .25, j * .25) for a_ in (0, 90) for i in range(-16, 17) for j in range(-16, 17)):
        if d_ > 1.2: cand.append(("near", a_, dx, dy))
    own = gfx[r]
    got = None
    for name, ang, dx, dy in cand:
        t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T)); t.SetPosition(pcbnew.VECTOR2I(cx + F(dx), cyy + F(dy)))
        bx = R(t.GetBoundingBox())
        if name == "near":                                 # not on any part's body
            if any(hit(bx, R(cy(g_), -.3)) for g_ in FP.values() if g_.IsFlipped()): continue
        if ok(bx):
            got = name; break
    if not got and (kindof(f) == "small" or r.startswith("JP")):                   # a small part: anywhere free within 5 mm rather than on its pads
        for d_, a_, dx, dy in sorted((math.hypot(i * .25, j * .25), a_, i * .25, j * .25) for a_ in (0, 90) for i in range(-20, 21) for j in range(-20, 21)):
            t.SetTextAngle(pcbnew.EDA_ANGLE(a_, pcbnew.DEGREES_T)); t.SetPosition(pcbnew.VECTOR2I(cx + F(dx), cyy + F(dy)))
            if ok(R(t.GetBoundingBox())): got = "near"; break
    if not got:                                            # last resort: on the body (hidden once the part is on)
        t.SetTextAngle(pcbnew.EDA_ANGLE(0 if cr[2] - cr[0] >= tw else 90, pcbnew.DEGREES_T)); t.SetPosition(c.GetCenter()); got = "on the body"
        inb = sorted((math.hypot(i_ * .2, j_ * .2), a_, i_ * .2, j_ * .2) for a_ in (0, 90) for i_ in range(-20, 21) for j_ in range(-25, 26)
                     if abs(i_ * .2) < (cr[2] - cr[0]) / 2 and abs(j_ * .2) < (cr[3] - cr[1]) / 2)
        for _, a_, dx, dy in inb:                          # inside the outline, clear of pads, lines and texts if there is such a spot
            t.SetTextAngle(pcbnew.EDA_ANGLE(a_, pcbnew.DEGREES_T)); t.SetPosition(pcbnew.VECTOR2I(cx + F(dx), cyy + F(dy)))
            if ok(R(t.GetBoundingBox()), .02): break
        else:
            t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetPosition(c.GetCenter())
    bx = R(t.GetBoundingBox()); gap = math.hypot(max(0, bx[0] - cr[2], cr[0] - bx[2]), max(0, bx[1] - cr[3], cr[1] - bx[3]))
    how[r] = (got, round(gap, 2)); placed.append(R(t.GetBoundingBox(), .03))
for f in FP.values():                                      # the two headers on the front: name beside them
    if not f.IsFlipped():
        f.Value().SetVisible(False); t = f.Reference(); t.SetTextSize(pcbnew.VECTOR2I(F(Wd), F(H))); t.SetTextThickness(F(TH))
import collections
print("references:", dict(collections.Counter(v[0] for v in how.values())))
print("beside:", sorted(r for r, v in how.items() if v[0] == "beside")); print("near (not touching):", sorted((r, v[1]) for r, v in how.items() if v[0] == "near")); print("on the body:", sorted(r for r, v in how.items() if v[0] == "on the body"))
print("HARD:" + ",".join(sorted(r for r, v in how.items() if (v[0] == "on the body" and (kindof(FP[r]) == "small" or r.startswith("JP"))) or (v[0] == "near" and v[1] > .6))))
pcbnew.SaveBoard(PCB, b)
if len(sys.argv) > 2:
    out = {"refs": {r: [f.Reference().GetPosition().x, f.Reference().GetPosition().y, f.Reference().GetTextAngleDegrees()] for r, f in FP.items()},
           "free": [[t.GetText(), t.GetPosition().x, t.GetPosition().y, t.GetLayer()] for t in b.GetDrawings() if isinstance(t, pcbnew.PCB_TEXT)]}
    json.dump(out, open(sys.argv[2], "w"))
