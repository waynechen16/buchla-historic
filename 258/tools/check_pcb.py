"""Check the 258 boards (SPEC 8). Run with KiCad's own python3:  .../python3 258/tools/check_pcb.py [control] [vco] [vco-oneside]

both     DRC clean (all severities, nothing unconnected); 2 layers; no via or track outside the outline; project rules kept; every part and every pad net
         equal to docs/netlist.csv (the boards have no schematic of their own name, so parity is checked here)
control  every jack / pot on its panel hole (panel/258_panel_ink.json), front side; LED under the light pipe; the
         four sockets, the power header and its filter on the back; the header inside the slot between the cards
vco      ONE card = the oscillator-1 parts of the netlist that are not on the control board; its two headers on the
         front, pin for pin on the control board's sockets (same for card 2, 57 mm lower); the card fits behind its
         half of the panel and leaves the ribbon slot; trimmers and jumpers on the back; one direction per kind of part
vco-oneside  the preferred VCO card (2026-12-02): the same parts and nets; 80 x 44 mm, stops short of the control
         board's power header and leaves >= 12 mm for the ribbon; every SMD part on the back, only the two headers on
         the front; references in the small text chosen for it (DRC's text-height warning is the one finding allowed)
"""
import csv, json, pathlib, re, subprocess, sys, tempfile
import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "series")); import models3d   # series/models3d.py
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
OFF = (50.0, 30.0)
DY, CARD_H = 57.0, 40.0
bad = 0
NET = {r["ref"]: r for r in csv.DictReader(open(ROOT / "docs/netlist.csv"))}
CTRL = {r for r in NET if re.fullmatch(r"J[12]0[1-9]|J[12]12|RV\d+|R[12]50|[A-Z]+3\d\d", r)}
CARD = {r for r in NET if r not in CTRL and re.match(r"[A-Z]+1\d\d", r)}


def ok(c, m):
    global bad
    bad += not c
    print("PASS" if c else "FAIL", m)


def xy(q):
    return pcbnew.ToMM(q.x) - OFF[0], pcbnew.ToMM(q.y) - OFF[1]


def box(bb):
    return xy(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop())) + xy(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))


def common(name, refs, allow=()):
    pcb = ROOT / f"kicad/258-{name}.kicad_pcb"
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "d.json"
        subprocess.run([CLI, "pcb", "drc", "--severity-all", "--format", "json", "-o", str(f), str(pcb)], check=True, capture_output=True)
        drc = json.loads(f.read_text())
    b = pcbnew.LoadBoard(str(pcb))
    fp = {f.GetReference(): f for f in b.GetFootprints()}
    rest = sorted({v["type"] for v in drc["violations"]} - set(allow))
    ok(not rest, f"{name}: DRC 0 violations (all severities{', but for ' + ', '.join(allow) if allow else ''}) {rest}")
    ok(not drc["unconnected_items"], f"{name}: 0 unconnected ({len(drc['unconnected_items'])})")
    pro = json.loads(pcb.with_suffix(".kicad_pro").read_text())
    ok(pro["board"]["design_settings"]["rules"].get("min_clearance") == .2, f"{name}: project rules present (close KiCad before generating)")
    ok(b.GetCopperLayerCount() == 2, f"{name}: 2 layers")
    e = box(b.GetBoardEdgesBoundingBox())             # every via and track at least 0.5 mm inside the outline
    out = []
    for t in b.GetTracks():
        r_ = t.GetWidth() / 2 if t.Type() != pcbnew.PCB_VIA_T else t.GetWidth(pcbnew.F_Cu) / 2
        for p_ in ([t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]):
            x, y = xy(p_); m = pcbnew.ToMM(r_) + .5 - .005
            if not (e[0] + m <= x <= e[2] - m and e[1] + m <= y <= e[3] - m):
                out.append(f"{'via' if t.Type() == pcbnew.PCB_VIA_T else 'track'} {t.GetNetname()} ({x:.2f}, {y:.2f})")
    ok(not out, f"{name}: every via and track inside the outline, 0.5 mm from the edge {out[:6]}")
    ok(set(fp) == refs, f"{name}: the {len(refs)} parts of the netlist, no more, no fewer {sorted(set(fp) ^ refs)[:8]}")
    wrong = []
    for r in sorted(refs & set(fp)):
        want = dict(kv.split("=") for kv in NET[r]["pins"].split())
        for q in fp[r].Pads():
            if not q.GetNumber():
                continue
            w = want.get(q.GetNumber(), "")
            got = re.sub(r"^/OSC(\d)/", r"O\1_", q.GetNetname()).lstrip("/")
            if w != got and not got.startswith("unconnected-"):
                wrong.append(f"{r}.{q.GetNumber()} {got or '-'} != {w or '-'}")
    ok(not wrong, f"{name}: every pad on the net docs/netlist.csv gives it {wrong[:6]}")
    m3 = models3d.missing(pcb)
    ok(not m3, f"{name}: every footprint has a 3D model file that exists {m3}")
    return b, fp


which = sys.argv[1:] or ["control", "vco", "vco-oneside"]
if "control" in which:
    b, fp = common("control", CTRL)
    ink = json.loads((ROOT / "panel/258_panel_ink.json").read_text())
    holes = [(c[1], c[2], c[3]) for c in ink["cuts"] if c[0] == "c"]
    panel = {r for r in fp if re.fullmatch(r"J[12]0[1-8]|RV\d+|R[12]50", r)}
    miss = []
    for r in sorted(panel):        # jack thread = S + 6.48/11.4 of S->T; pot bushing = midpoint of the two lugs
        f = fp[r]
        if r[0] == "J":
            (sx, sy), (tx, ty) = (xy(f.FindPadByNumber(k).GetPosition()) for k in ("S", "T"))
            x, y = sx + (tx - sx) * 6.48 / 11.4, sy + (ty - sy) * 6.48 / 11.4
        else:
            lugs = [xy(q.GetPosition()) for q in f.Pads() if q.GetNumber() == ""]
            x, y = sum(u for u, _ in lugs) / 2, sum(v for _, v in lugs) / 2
        hr = [k for k in holes if abs(k[0] - x) < .01 and abs(k[1] - y) < .01]
        if not hr or (r[0] == "J") != (abs(hr[0][2] - 3.1) < .01) or f.IsFlipped():
            miss.append((r, round(x, 2), round(y, 2)))
    ok(len(panel) == 28 and not miss, f"control: 16 jacks and 12 pots on their panel holes, front side {miss}")
    led = min(holes, key=lambda k: k[2])               # the smallest hole is the light pipe
    dx, dy = xy(fp["D303"].GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter())
    ok(abs(dx - led[0]) < .05 and abs(dy - led[1]) < .05 and not fp["D303"].IsFlipped(), f"control: LED D303 on the front under the light pipe {led[:2]}")
    rear = sorted(r for r in fp if r not in panel and r != "D303")
    ok(all(fp[r].IsFlipped() for r in rear), f"control: the other {len(rear)} parts (sockets, power, LED resistor) on the back")
    crt = {r: box(fp[r].GetCourtyard(pcbnew.B_CrtYd).BBox()) for r in rear}
    pins = [(r, box(q.GetBoundingBox())) for r in panel for q in fp[r].Pads()]
    hit = sorted({(r, p) for r in rear for p, t in pins for c in [crt[r]]
                  if min(c[2], t[2] + .2) - max(c[0], t[0] - .2) > 0 and min(c[3], t[3] + .2) - max(c[1], t[1] - .2) > 0})
    ok(not hit, f"control: back parts clear the jack / pot pins {hit[:6]}")
    j = crt["J301"]
    ok(j[1] > 10 + CARD_H + .2 and j[3] < 10 + DY - .2,
       f"control: power header inside the slot between the cards (y {j[1]:.2f} to {j[3]:.2f}; slot {10 + CARD_H} to {10 + DY})")
    tall = [r for r in rear if fp[r].GetFPID().GetLibItemName().wx_str().startswith("CP_") and not (crt[r][1] > 10 + CARD_H and crt[r][3] < 10 + DY)]
    ok(not tall, f"control: the electrolytics stand in the slot, not under a card {tall}")
    same = all(abs(xy(fp[f"J2{k}"].GetPosition())[0] - xy(fp[f"J1{k}"].GetPosition())[0]) < .01
               and abs(xy(fp[f"J2{k}"].GetPosition())[1] - xy(fp[f"J1{k}"].GetPosition())[1] - DY) < .01 for k in ("09", "12"))
    ok(same, "control: the lower pair of sockets = the upper pair + 57 mm (the two cards are the same board)")
    (ROOT / "kicad/.258_link_pads.json").write_text(json.dumps({r: {q.GetNumber(): xy(q.GetPosition()) for q in fp[r].Pads()} for r in ("J109", "J112")}, indent=1))
if "vco" in which and (ROOT / "kicad/258-vco.kicad_pcb").exists():
    b, fp = common("vco", CARD)
    link = json.loads((ROOT / "kicad/.258_link_pads.json").read_text())
    for s, h in (("J109", "J110"), ("J112", "J113")):
        hp = {q.GetNumber(): xy(q.GetPosition()) for q in fp[h].Pads()}
        err = max(max(abs(hp[n][0] - x), abs(hp[n][1] - y)) for n, (x, y) in link[s].items())
        ok(err < .01 and not fp[h].IsFlipped(), f"vco: header {h} pin for pin on socket {s}, front side (worst {err:.3f} mm)")
    e = box(b.GetBoardEdgesBoundingBox())
    ok(abs(e[3] - e[1] - CARD_H) < .3 and e[1] > 9.9 and abs(e[2] - e[0] - 80) < .3,
       f"vco: card {e[2] - e[0]:.1f} x {e[3] - e[1]:.1f} mm; two of them leave a {DY - (e[3] - e[1]):.1f} mm ribbon slot")
    need = [r for r in fp if fp[r].GetFPID().GetLibItemName().wx_str().startswith(("Potentiometer_Bourns", "PinHeader_1x"))]
    ok(len(need) == 8 and all(fp[r].IsFlipped() for r in need), "vco: 5 trimmers and 3 jumpers on the back")
    high = [r for r in fp if not fp[r].IsFlipped() and not r.startswith("J") and not fp[r].GetFPID().GetLibItemName().wx_str().startswith(("R_", "C_"))]
    ok(not high, f"vco: only resistors / ceramic capacitors (and the headers) on the front {high}")
    kinds = {}
    for r, f in fp.items():
        n = f.GetFPID().GetLibItemName().wx_str()
        k = "_".join(n.split("_")[:2]) if n.startswith(("R_", "C_", "D_")) else n
        kinds.setdefault(k, set()).add(round(f.GetOrientationDegrees() % (180 if n.startswith(("R_", "C_")) else 360)))
    mixed = {k: sorted(v) for k, v in kinds.items() if len(v) > 1}
    ok(not mixed, f"vco: one direction per kind of part {mixed}")
if "vco-oneside" in which and (ROOT / "kicad/258-vco-oneside.kicad_pcb").exists():
    N = "vco-oneside"
    H1, J301_TOP, J301_BODY, SLOT_MIN = 44.0, 54.2, 54.7, 12.0   # card height; top of the power header's courtyard and of its plastic body (SPEC 8); least ribbon slot
    b, fp = common(N, CARD, allow=("text_height",))     # 0.7 mm reference text, chosen for this card (2026-12-02)
    link = json.loads((ROOT / "kicad/.258_link_pads.json").read_text())
    for s, h in (("J109", "J110"), ("J112", "J113")):
        hp = {q.GetNumber(): xy(q.GetPosition()) for q in fp[h].Pads()}
        err = max(max(abs(hp[n][0] - x), abs(hp[n][1] - y)) for n, (x, y) in link[s].items())
        ok(err < .01 and not fp[h].IsFlipped(), f"{N}: header {h} pin for pin on socket {s}, front side (worst {err:.3f} mm)")
    e = box(b.GetBoardEdgesBoundingBox())
    slot = DY - (e[3] - e[1])
    ok(abs(e[3] - e[1] - H1) < .3 and e[1] > 9.9 and abs(e[2] - e[0] - 80) < .3 and slot >= SLOT_MIN and e[3] - .05 <= J301_TOP - .1,
       f"{N}: card {e[2] - e[0]:.1f} x {e[3] - e[1]:.1f} mm; ribbon slot {slot:.1f} mm (>= {SLOT_MIN:g}); ends {J301_BODY - (e[3] - .05):.2f} mm short of the power header's body "
       f"({J301_TOP - (e[3] - .05):.2f} mm short of its courtyard; the header is lower than the card, SPEC 8)")
    smd = [r for r, f in fp.items() if all(q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for q in f.Pads())]
    front = sorted(r for r, f in fp.items() if not f.IsFlipped())
    ok(front == ["J110", "J113"] and all(fp[r].IsFlipped() for r in smd), f"{N}: all {len(smd)} SMD parts on the back; on the front only the headers {front}")
    need = [r for r in fp if fp[r].GetFPID().GetLibItemName().wx_str().startswith(("Potentiometer_Bourns", "PinHeader_1x"))]
    ok(len(need) == 8 and all(fp[r].IsFlipped() for r in need), f"{N}: 5 trimmers and 3 jumpers on the back")
    off = []
    for r, f in fp.items():                             # every part inside the board, 0.5 mm from the edge (the headers reach the edge by design)
        if r in ("J110", "J113"):
            continue
        c = box(f.GetCourtyard(pcbnew.B_CrtYd).BBox())
        if c[0] < e[0] + .5 or c[1] < e[1] + .5 or c[2] > e[2] - .5 or c[3] > e[3] - .5:
            off.append(r)
    ok(not off, f"{N}: every part at least 0.5 mm inside the outline {off}")
    kinds = {}
    for r, f in fp.items():
        n = f.GetFPID().GetLibItemName().wx_str()
        k = "_".join(n.split("_")[:2]) if n.startswith(("R_", "C_", "D_")) else n
        kinds.setdefault(k, set()).add(round(f.GetOrientationDegrees() % (180 if n.startswith(("R_", "C_", "SOIC")) else 360)))
    mixed = {k: sorted(v) for k, v in kinds.items() if len(v) > 1}
    ok(not mixed, f"{N}: one direction per kind of part (resistors, capacitors and ICs may be turned end for end) {mixed}")
    hidden = sorted(r for r, f in fp.items() if not f.Reference().IsVisible())
    silk = [d for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.B_SilkS]
    words = {d.GetText().split("\n")[0] for d in silk}
    ok(not hidden and {"1V/OCT", "OFFSET", "HF", "SHAPE 0", "SINE", "SAW", "SQ"} <= words and any(w.startswith("258 DUAL OSC") for w in words),
       f"{N}: every reference printed; trimmer and jumper words and the title block on the back {hidden}")
print("\nRESULT:", "ALL PASS" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
