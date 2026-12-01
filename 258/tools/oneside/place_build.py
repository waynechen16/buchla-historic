"""layout_N.json -> an unrouted board: the footprints of the hand-placed trial board moved to the optimiser's places"""
import pcbnew, json, sys, math
S, name, src, dst = sys.argv[1:5]
PARTS = json.load(open(S + "/parts.json")); L = json.load(open(f"{S}/opt/{name}.json"))
CELL, XS = 1.5, 1.2; ROWY = [13.2] + [18.6 + 5.2 * k for k in range(7)]
b = pcbnew.LoadBoard(src); F = pcbnew.FromMM; mm = pcbnew.ToMM
FP = {f.GetReference(): f for f in b.GetFootprints()}
def kind(r):
    f = PARTS[r]["fp"]
    return "trim" if f.startswith("Potentiometer") else "jp" if f.startswith("PinHeader_1x03") else "ic14" if f.startswith("SOIC-14") else "ic8" if f.startswith("SOIC-8") else "sot" if f.startswith("SOT") else "two"
W = {"trim": 4, "jp": 6, "ic14": 6, "ic8": 6, "sot": 3, "two": 2}
def cc(f): return f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox().GetCenter()
def to(f, x, y):
    c = cc(f); f.Move(pcbnew.VECTOR2I(F(x + 50) - c.x, F(y + 30) - c.y))
for r, f in FP.items():
    if r in ("J110", "J113"): continue
    if r in L["fix"]:
        x, y = L["fix"][r]
        if r in ("C101", "C105", "C106"):                  # a quarter turn; of the two, the one that puts pin 1 where the optimiser assumed
            o = PARTS[r]["offs"]["1"]; want = (o[1], -o[0]) if r == "C101" else (o[1], o[0])
            if r == "C101":
                o2 = PARTS[r]["offs"]["2"]; w2 = (o2[1], -o2[0])
                if want[0] > w2[0]: want = (-want[0], -want[1])
            a0 = f.GetOrientationDegrees(); best = None
            for da in (90, -90):
                f.SetOrientationDegrees(a0 + da); to(f, x, y); p = f.FindPadByNumber("1").GetPosition()
                d = math.hypot(mm(p.x) - 50 - x - want[0], mm(p.y) - 30 - y - want[1])
                if best is None or d < best[0]: best = (d, da)
            f.SetOrientationDegrees(a0 + best[1])
        to(f, x, y)
    else:
        row, c, flip = L["pos"][r]
        x = XS + CELL * (c + W[kind(r)] / 2); y = ROWY[row] if kind(r) != "ic14" else (ROWY[row] + ROWY[row + 1]) / 2
        if flip: f.SetOrientationDegrees(f.GetOrientationDegrees() + 180)
        to(f, x, y)
    # provisional reference text (silk is settled last): under the part; on the body for trimmers and ICs
    t = f.Reference(); c = cc(f); h = mm(f.GetCourtyard(pcbnew.B_CrtYd).BBox().GetHeight())
    t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetVisible(True)
    t.SetPosition(pcbnew.VECTOR2I(c.x, c.y + (0 if kind(r) in ("trim", "ic8", "ic14") or r in ("C101", "C105", "C106") else F(h / 2 + .63))))
# free texts: trimmer words under their trimmers, SAW / SQ over the jumpers' end pins
TRIM = {"1V/OCT": "R170", "OFFSET": "R110", "HF": "R119", "SHAPE 0": "R145", "SINE": "R161"}
jp = [(r, n) for r in ("JP101", "JP102", "JP103") for n in ("1", "3")]; saw = [x for x in jp if x[1] == "1"]; sq = [x for x in jp if x[1] == "3"]
for t in b.GetDrawings():
    if not isinstance(t, pcbnew.PCB_TEXT): continue
    s = t.GetText()
    if s in TRIM:
        c = cc(FP[TRIM[s]]); t.SetPosition(pcbnew.VECTOR2I(c.x, c.y + F(3.2)))
    elif s in ("SAW", "SQ"):
        r, n = (saw if s == "SAW" else sq).pop(); p = FP[r].FindPadByNumber(n).GetPosition(); t.SetPosition(pcbnew.VECTOR2I(p.x, p.y - F(2.15)))
# checks
B = {r: f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox() for r, f in FP.items()}
rs = sorted(FP); ov = [(a, c) for i, a in enumerate(rs) for c in rs[i + 1:] if B[a].Intersects(B[c]) and (FP[a].IsFlipped() == FP[c].IsFlipped() or a[0] == "J" or c[0] == "J")
                       and min(B[a].GetRight(), B[c].GetRight()) - max(B[a].GetLeft(), B[c].GetLeft()) > 5000 and min(B[a].GetBottom(), B[c].GetBottom()) - max(B[a].GetTop(), B[c].GetTop()) > 5000]
print("courtyard overlaps:", ov or "none")
print("bounds mm:", round(min(mm(v.GetLeft()) for v in B.values()) - 50, 2), round(min(mm(v.GetTop()) for v in B.values()) - 30, 2), round(max(mm(v.GetRight()) for v in B.values()) - 50, 2), round(max(mm(v.GetBottom()) for v in B.values()) - 30, 2))
pcbnew.SaveBoard(dst, b)
