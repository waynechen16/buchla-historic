"""Ground and power fixes on the hand-tuned one-side VCO card (kicad/258-vco-oneside.kicad_pcb), in place (Gemini layout
review 2026-12-04, L-04 / L-05). Moves no part and re-routes nothing:

1. power tracks (+12V_F, -12V_F, VP_L, VN_L) widened from 0.25 mm: each segment gets the widest of WIDTHS that DRC accepts;
2. AGND stitching vias where both pours are filled (grid STEP), and one via next to the ground pad of each decoupling and
   supply capacitor, so their return no longer runs along a thin track;
3. pours refilled. The vias keep off the silkscreen and the motif of style.py (run style.py again afterwards).

Run with KiCad's own python3:  .../python3 258/tools/oneside/power_gnd.py   then  style.py  and  check_pcb.py vco-oneside"""
import json
import pathlib
import subprocess
import tempfile

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[2]
PCB = ROOT / "kicad/258-vco-oneside.kicad_pcb"
PRO = PCB.with_suffix(".kicad_pro")
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
POWER = ("+12V_F", "-12V_F", "/OSC1/VP_L", "/OSC1/VN_L")
WIDTHS = (.5, .4, .3)                       # tried in this order; a segment that fits none stays at 0.25 mm
STEP = 3.0                                  # stitching grid, mm
CAPS = {"C105": None, "C106": None, "C107": None, "C108": None, "C109": None, "C110": None, "C115": None, "C116": None,
        "C103": None, "C111": None, "C112": None}   # their AGND pad gets a via close by, on a straight run of the back pour
mm, MM = pcbnew.FromMM, pcbnew.ToMM
pro = PRO.read_bytes()                      # SaveBoard rewrites the project file: put it back afterwards
b = pcbnew.LoadBoard(str(PCB))


def fill():
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())


def drc_items(kinds=("clearance", "copper_edge_clearance", "hole_clearance", "shorting_items", "tracks_crossing",
                     "hole_to_hole", "silk_over_copper", "solder_mask_bridge")):
    """uuids DRC flags (the board is saved, pours refilled)"""
    pcbnew.SaveBoard(str(PCB), b)
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "d.json"
        subprocess.run([CLI, "pcb", "drc", "--severity-all", "--all-track-errors", "--refill-zones", "--format", "json", "-o", str(f), str(PCB)],
                       check=True, capture_output=True)
        r = json.loads(f.read_text())
    return {i["uuid"] for v in r["violations"] if v["type"] in kinds for i in v["items"]}, r


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def seg_at(net, a, z_):
    """the track of net running from a to z_ (KiCad mm, either direction)"""
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == net:
            s_, e_ = (MM(t.GetStart().x), MM(t.GetStart().y)), (MM(t.GetEnd().x), MM(t.GetEnd().y))
            if (at(s_, a) and at(e_, z_)) or (at(s_, z_) and at(e_, a)):
                return t
    raise SystemExit(f"{net}: no track {a} -> {z_} (board changed? check MOVES)")


def at(p_, q_):
    return abs(p_[0] - q_[0]) < .01 and abs(p_[1] - q_[1]) < .01


# VN_L's way in along the bottom edge sat 0.22 mm from C105's pad and could not widen: 0.6 mm lower, into the free strip
# above the edge (review round 2, L-05). Old ends -> new ends, KiCad mm
MOVES = [("/OSC1/VN_L", (127.6, 79.05), (125.405, 81.245), (127.6, 79.05), (124.805, 81.845)),
         ("/OSC1/VN_L", (125.405, 81.245), (112.825, 81.245), (124.805, 81.845), (113.425, 81.845)),
         ("/OSC1/VN_L", (112.825, 81.245), (112.426, 80.846), (113.425, 81.845), (112.426, 80.846))]
for net, a, z_, na, nz in [(m[0], m[1], m[2], m[3], m[4]) for m in MOVES]:
    t = seg_at(net, a, z_)
    s_ = at((MM(t.GetStart().x), MM(t.GetStart().y)), a)
    t.SetStart(P(*(na if s_ else nz))); t.SetEnd(P(*(nz if s_ else na)))

fill()
# ---- 1. power tracks: cut into pieces of at most PIECE mm first, so only the piece beside an obstacle stays narrow
PIECE = 1.0
groups = []                                 # pieces of one original track, in order
for t in [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() in POWER]:
    n_ = max(1, int(MM(t.GetLength()) // PIECE) + (MM(t.GetLength()) % PIECE > 1e-6))
    s_, e_ = t.GetStart(), t.GetEnd()
    if n_ == 1:
        groups.append([t]); continue
    pts = [pcbnew.VECTOR2I(int(s_.x + (e_.x - s_.x) * k / n_), int(s_.y + (e_.y - s_.y) * k / n_)) for k in range(n_ + 1)]
    pts[-1] = e_
    g = []
    for k in range(n_):
        c = pcbnew.PCB_TRACK(b); c.SetStart(pts[k]); c.SetEnd(pts[k + 1]); c.SetWidth(t.GetWidth())
        c.SetLayer(t.GetLayer()); c.SetNet(t.GetNet()); b.Add(c); g.append(c)
    b.Remove(t); groups.append(g)
segs = [c for g in groups for c in g]
before = {t.m_Uuid.AsString(): t.GetWidth() for t in segs}
bad0, _ = drc_items()                       # violations that were there already are not ours
todo = list(segs)
for w in WIDTHS:
    for t in todo:
        t.SetWidth(mm(w))
    fill()
    bad, _ = drc_items()
    bad -= bad0
    todo = [t for t in todo if t.m_Uuid.AsString() in bad]
for t in todo:                              # fits none of WIDTHS
    t.SetWidth(before[t.m_Uuid.AsString()])
segs = []
for g in groups:                            # join neighbouring pieces of one width again
    run = [g[0]]
    for c in g[1:] + [None]:
        if c is not None and c.GetWidth() == run[0].GetWidth():
            run.append(c); continue
        if len(run) > 1:
            run[0].SetEnd(run[-1].GetEnd())
            for r_ in run[1:]:
                b.Remove(r_)
        segs.append(run[0])
        run = [c]
fill()
wid = {}
for t in segs:
    wid.setdefault(t.GetNetname(), {}).setdefault(round(MM(t.GetWidth()), 2), 0.0)
    wid[t.GetNetname()][round(MM(t.GetWidth()), 2)] += MM(t.GetLength())
for n, d in wid.items():
    print(f"{n}: " + ", ".join(f"{w} mm {l:.1f} mm long" for w, l in sorted(d.items(), reverse=True)))

# ---- 2. AGND vias
agnd = b.GetNetInfo().GetNetItem("AGND")
zf = [z for z in b.Zones() if z.GetNetname() == "AGND" and not z.GetIsRuleArea()]
CU = (pcbnew.F_Cu, pcbnew.B_Cu)
keep_out = [d.GetBoundingBox() for d in b.GetDrawings() if d.GetLayer() in (pcbnew.B_SilkS, pcbnew.F_SilkS, pcbnew.B_Mask)]
for f_ in b.GetFootprints():
    for it in [f_.Reference(), f_.Value()] + list(f_.GraphicalItems()):
        if it.IsVisible() if hasattr(it, "IsVisible") else True:
            if it.GetLayer() in (pcbnew.B_SilkS, pcbnew.F_SilkS):
                keep_out.append(it.GetBoundingBox())
pads = [q for f_ in b.GetFootprints() for q in f_.Pads()]
yards = [y_ for f_ in b.GetFootprints() for y_ in (f_.GetCourtyard(pcbnew.B_CrtYd), f_.GetCourtyard(pcbnew.F_CrtYd))
         if y_.OutlineCount()]               # no via under a part's body (review round 2, L-14)
vias = []


def free(p_, pad_gap=.65):
    if not all(any(z.HitTestFilledArea(l, p_, mm(.45)) for z in zf) for l in CU):
        return False
    if any(t.HitTest(p_, mm(.65)) for t in b.GetTracks()):
        return False
    if any(q.HitTest(p_, mm(pad_gap)) for q in pads):
        return False
    if any(_near(bx, p_) for bx in keep_out):
        return False
    if any(y_.Collide(pcbnew.SHAPE_CIRCLE(p_, mm(.3)), mm(.2)) for y_ in yards):
        return False
    return True


def straight(a, p_):
    """the back pour runs straight from pad centre a to p_: nothing of another net on the way (review round 2, L-13)"""
    for k in range(1, 20):
        q_ = pcbnew.VECTOR2I(int(a.x + (p_.x - a.x) * k / 20), int(a.y + (p_.y - a.y) * k / 20))
        if any(t.IsOnLayer(pcbnew.B_Cu) and t.GetNetname() != "AGND" and t.HitTest(q_, mm(.35)) for t in b.GetTracks()):
            return False
        if any(q.IsOnLayer(pcbnew.B_Cu) and q.GetNetname() != "AGND" and q.HitTest(q_, mm(.35)) for q in pads):
            return False
    return True


def _near(bx, p_, m=.4):
    return bx.GetLeft() - mm(m) <= p_.x <= bx.GetRight() + mm(m) and bx.GetTop() - mm(m) <= p_.y <= bx.GetBottom() + mm(m)


def add(p_):
    v = pcbnew.PCB_VIA(b); v.SetPosition(p_); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(agnd); b.Add(v); vias.append(v)


near_caps = []
for ref in CAPS:
    f_ = b.FindFootprintByReference(ref)
    q = [q for q in f_.Pads() if q.GetNetname() == "AGND"]
    if not q:
        continue
    c = q[0].GetPosition(); best = None
    for r in (1.2, 1.5, 1.8, 2.2, 2.6, 3.0, 3.5, 4.0):
        for k in range(24):
            import math
            p_ = pcbnew.VECTOR2I(int(c.x + mm(r) * math.cos(k * math.pi / 12)), int(c.y + mm(r) * math.sin(k * math.pi / 12)))
            if free(p_) and straight(c, p_):
                best = p_; break
        if best:
            break
    if best:
        add(best); near_caps.append(f"{ref} {MM((best - c).EuclideanNorm()):.1f} mm")
    else:
        near_caps.append(f"{ref} none")
print("vias next to capacitor ground pads:", ", ".join(near_caps))
bb = b.GetBoardEdgesBoundingBox()
y = bb.GetTop() + mm(1.5)
n_grid = 0
while y < bb.GetBottom() - mm(1.5):
    x = bb.GetLeft() + mm(1.5)
    while x < bb.GetRight() - mm(1.5):
        p_ = pcbnew.VECTOR2I(int(x), int(y))
        if free(p_, .8) and not any((v.GetPosition() - p_).EuclideanNorm() < mm(STEP * .8) for v in b.GetTracks()
                                    if v.Type() == pcbnew.PCB_VIA_T and v.GetNetname() == "AGND"):
            add(p_); n_grid += 1
        x += mm(STEP)
    y += mm(STEP)
print("stitching vias:", n_grid)


# where the back has no pour (the dense core), drop vias onto the back's AGND tracks down to the front pour; the ground
# pads of C103 and C110 first (review round 2, L-04 / L-13)
def on_track(p_):
    if not any(z.HitTestFilledArea(pcbnew.F_Cu, p_, mm(.45)) for z in zf):
        return False
    if any(t.GetNetname() != "AGND" and t.HitTest(p_, mm(.65)) for t in b.GetTracks()):
        return False
    if any(q.HitTest(p_, mm(.65 if q.GetNetname() != "AGND" else .5)) for q in pads):
        return False
    if any(_near(bx, p_) for bx in keep_out) or any(y_.Collide(pcbnew.SHAPE_CIRCLE(p_, mm(.3)), mm(.2)) for y_ in yards):
        return False
    return not any((v.GetPosition() - p_).EuclideanNorm() < mm(2.5) for v in b.GetTracks()
                   if v.Type() == pcbnew.PCB_VIA_T and v.GetNetname() == "AGND")


cand = []
for t in [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == "AGND" and t.GetLayer() == pcbnew.B_Cu]:
    n_ = max(1, int(MM(t.GetLength()) / .4))
    s_, e_ = t.GetStart(), t.GetEnd()
    cand += [pcbnew.VECTOR2I(int(s_.x + (e_.x - s_.x) * k / n_), int(s_.y + (e_.y - s_.y) * k / n_)) for k in range(n_ + 1)]
first = [q.GetPosition() for ref in ("C103", "C110") for q in b.FindFootprintByReference(ref).Pads() if q.GetNetname() == "AGND"]
cand.sort(key=lambda p_: min((p_ - c).EuclideanNorm() for c in first))
n_trk, near_first = 0, []
for p_ in cand:
    if on_track(p_):
        d_ = min((p_ - c).EuclideanNorm() for c in first)
        if d_ < mm(5):
            near_first.append(f"{MM(d_):.1f} mm")
        add(p_); n_trk += 1
print("vias on back AGND tracks:", n_trk, "(of them near C103 / C110:", ", ".join(near_first) or "none", ")")
fill()
bad, r = drc_items()
drop = [v for v in vias if v.m_Uuid.AsString() in bad]
for v in drop:
    b.Remove(v)
fill()
pcbnew.SaveBoard(str(PCB), b)
PRO.write_bytes(pro)
print("vias dropped by DRC:", len(drop), "kept:", len(vias) - len(drop))
