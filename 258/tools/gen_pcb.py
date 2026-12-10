"""Build the 258 boards from the schematic netlist (SPEC 8). Both are 2-layer.

  control  kicad/258-control.kicad_pcb  jacks, pots, power LED on the front (panel side); on the back four 2x6
                                        sockets (two per oscillator, left and right edge), the Eurorack power
                                        header with its protection and filter, and the LED resistor
  vco      kicad/258-vco.kicad_pcb      ONE oscillator card, built twice. Headers on the front at the left and right
                                        edge, parts on both sides: actives, trimmers, jumpers and electrolytics
                                        on the back, resistor rows on the front

The card is drawn where card 1 sits behind the panel; card 2 is the same board 57 mm lower. Its parts are the
oscillator-1 parts of the schematic (refs 1xx). Coordinates are panel mm (origin panel top-left, seen from the
FRONT), so they match gen_panel.py; panel (0,0) sits at KiCad (50, 30).
Run with KiCad's own python3:  .../python3 258/tools/gen_pcb.py control|vco [--plot-only | --place-only | --update]   (control
first: it fixes the socket pins the card's headers must meet).

  (default)   the whole board from scratch: placement, routing, pours. For a new layout or a change that moves much.
  --update    incremental: the board on disk keeps every track and via that does not touch a changed part; only the
              nets of parts that moved, changed footprint or changed nets are ripped up and routed again (kept copper
              is locked while Freerouting runs). Hand edits to unchanged parts survive. Commit before and after.
A full run refuses to overwrite a board edited by hand (no --force on purpose: use --update, or delete the file).
"""
import os
import hashlib, json, math, pathlib, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "series")); import models3d   # series 3D models (series/models3d.py)
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FPL = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
FR = "/Users/wayne/Documents/KiCad/7.0/3rdparty/plugins/app_freerouting_kicad-plugin/jar/freerouting-1.9.0.jar"
WHICH = sys.argv[1] if len(sys.argv) > 1 else ""
assert WHICH in ("control", "vco"), "usage: gen_pcb.py control|vco [--plot-only | --place-only | --update]"
PCB = ROOT / f"kicad/258-{WHICH}.kicad_pcb"
STAMP = ROOT / f"kicad/.258-{WHICH}_pcb.sha256"
LINKF = ROOT / "kicad/.258_link_pads.json"             # socket pad positions, written by `control`
UPDATE = "--update" in sys.argv
ONE_SIDE = "--one-side" in sys.argv                    # VCO card trial: every part on the back, only the headers on the front
if ONE_SIDE:                                           # the trial has its own board file; 258-vco.kicad_pcb is not touched
    PCB = ROOT / "kicad/258-vco-oneside.kicad_pcb"
    STAMP = ROOT / "kicad/.258-vco-oneside_pcb.sha256"
if UPDATE and not PCB.exists():
    sys.exit(f"--update needs an existing {PCB.name}")
FROM = ONE_SIDE and "--from-board" in sys.argv         # placement and texts as they are in the (hand-placed) board file
if FROM and not PCB.exists():
    sys.exit(f"--from-board needs {PCB.name}")
if not UPDATE and not FROM and "--plot-only" not in sys.argv and PCB.exists() and (not STAMP.exists() or STAMP.read_text() != hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit(f"{PCB.name} was edited after generation; not overwriting (use --update to keep its copper)")

OFF = (50.0, 30.0)
mm = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(mm(x + OFF[0]), mm(y + OFF[1]))


def back(q):
    return pcbnew.ToMM(q.x) - OFF[0], pcbnew.ToMM(q.y) - OFF[1]


# ---- panel geometry, read from gen_panel.py (single source) ----
g = {}
for line in (ROOT / "tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(W, H =|DY =|XJ =|XO =|Y_J =|Y_U, Y_L =|FREQ =|FINE =|VOCT =|LED =|BOARD =)", line):
        exec(line, g)
XJ, XO, DY = g["XJ"], g["XO"], g["DY"]
X0, X1, (Y0, Y1) = 0.45, 80.45, g["BOARD"]
CARD_H = 40.0                                          # two cards DY = 57 apart leave a 17 mm slot for the power ribbon
if ONE_SIDE:
    CARD_H = 44.0                                      # one-side trial: 4 mm taller (13 mm ribbon slot; the control board's J301 starts at y 54.2)
if WHICH == "vco":
    Y1 = Y0 + CARD_H                                   # card 1: y 10.0 - 50.0; card 2 is the same, DY lower


def control_of(ref):
    return bool(re.fullmatch(r"J[12]0[1-9]|J[12]12|RV\d+|R[12]50|[A-Z]+3\d\d", ref))


SOCK = {"09": (3.6, 18.0), "12": (76.3, 36.0)}         # socket centres on the control board (osc 1): left, right
ANCH = {"J": ((0, 6.48), 180), "P": ((7.5, 2.5), 90)}   # footprint point under the panel hole, rotation (pins down)
GAP = .3                                               # between courtyards in a row
P, BLOCK_OF, FREE = {}, {}, {}                         # ref -> (kind, x, y[, angle]); block name; the two free angles

# ---- netlist from the schematic ----
with tempfile.TemporaryDirectory() as d:
    f = pathlib.Path(d) / "n.xml"
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", str(ROOT / "kicad/258.kicad_sch"), "-o", str(f)],
                   check=True, capture_output=True)
    T = ET.parse(f)
if WHICH == "control":
    comps = [c for c in T.iter("comp") if control_of(c.get("ref"))]
else:                                                  # the card = the oscillator-1 parts that are not on the control board
    comps = [c for c in T.iter("comp") if re.match(r"[A-Z]+1\d\d", c.get("ref")) and not control_of(c.get("ref"))]

b = pcbnew.CreateEmptyBoard()
ds = b.GetDesignSettings()
ds.SetCopperLayerCount(2); b.SetCopperLayerCount(2)
ds.SetBoardThickness(mm(1.6))
CU = [pcbnew.F_Cu, pcbnew.B_Cu]
nets, pin = {}, {}
for n in T.iter("net"):
    ni = pcbnew.NETINFO_ITEM(b, n.get("name"))
    b.Add(ni)
    nets[n.get("name")] = ni
    for k in n.iter("node"):
        pin[(k.get("ref"), k.get("pin"))] = ni

# vendor STEP models in kicad/258.3dshapes (KiCad's own library has none): file, offset, rotation. The jack comes from
# the series table (series/models3d.py, 2026-12-10): its copy of the maker's model has the pins moved onto the datasheet,
# so with the thread 6.48 mm from the sleeve pin both the thread (panel hole) and the pins (pads) line up. Bourns' 3224W file
# is in inches with the body toward -Z: turned 180 about X; offset fitted so the wiper tab sits on pad 2 and the body
# is centred on the pads
M3D = {"Potentiometer_Bourns_3224W_Vertical": ("Bourns_3224W.stp", (.32, .26, 0), (180, 0, 0)),
       # Alpha's model has the shaft at its origin and the pins toward -Y: turned 90, moved onto the footprint's shaft
       "Potentiometer_Alpha_RD901F-40-00D_Single_Vertical": ("Alpha_RD901F-40-15R1.step", (7.5, -2.5, 0), (0, 0, 90))}
FP = {}
for c in comps:
    ref = c.get("ref")
    lib, name = c.find("footprint").text.split(":")
    fp = pcbnew.FootprintLoad(f"{FPL}/{lib}.pretty", name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    models3d.attach(fp)                                  # jacks: series/3dshapes
    if name in M3D:
        f_, o_, r_ = M3D[name]
        fp.Models().clear(); m3 = pcbnew.FP_3DMODEL(); m3.m_Filename = "${KIPRJMOD}/258.3dshapes/" + f_
        m3.m_Offset = pcbnew.VECTOR3D(*o_); m3.m_Rotation = pcbnew.VECTOR3D(*r_); fp.Models().append(m3)
    fp.SetReference(ref)
    fp.SetValue(c.find("value").text)
    for q in c.iter("field"):
        if q.get("name") not in ("Footprint", "Datasheet", "Description", "Reference", "Value"):
            fp.SetField(q.get("name"), q.text or "")
            fp.GetField(q.get("name")).SetVisible(False)
    fp.SetPath(pcbnew.KIID_PATH(c.find("sheetpath").get("tstamps") + c.find("tstamps").text))
    b.Add(fp)
    FP[ref] = fp
    for p in fp.Pads():
        ni = pin.get((ref, p.GetNumber()))
        if ni:
            p.SetNet(ni)


def angle_of(fp):
    """one direction per kind of part (seen from the front)"""
    n = fp.GetFPID().GetLibItemName().wx_str()
    return 0 if n.startswith(("Potentiometer", "PinHeader", "PinSocket", "IDC", "CP_Elec", "SOIC")) else 90


def put(blk, ref, x, y, side="B", a=None):
    P[ref] = (side, x, y, angle_of(FP[ref]) if a is None else a)
    BLOCK_OF[ref] = blk
    if a is None and FP[ref].GetFPID().GetLibItemName().wx_str().startswith(("R_", "C_")):
        FREE[ref] = (P[ref][3], P[ref][3] + 180)


def lay(blk, y, xr, parts, side="B"):
    """a row: parts right-to-left from the right edge xr, GAP apart; a number = extra gap in mm"""
    for t in parts.split():
        if t[0].isdigit():
            xr -= float(t)
            continue
        fp = FP[t]
        fp.SetOrientationDegrees(angle_of(fp))
        w = pcbnew.ToMM(fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox().GetWidth())
        put(blk, t, round(xr - w / 2, 3), y, side)
        xr -= w + GAP


if WHICH == "control":
    for n in (1, 2):
        d = DY * (n - 1)
        for i, x in enumerate(XJ):
            P[f"J{n}0{i + 1}"] = ("J", x, g["Y_J"] + d)
        P[f"J{n}05"] = ("J", g["VOCT"][0], g["VOCT"][1] + d)
        for i, x in enumerate(XO):
            P[f"J{n}0{6 + i}"] = ("J", x, g["Y_J"] + d)
        P[f"RV{n}01"] = ("P", XJ[0], g["Y_L"] + d)
        P[f"RV{n}02"] = ("P", XJ[2], g["Y_L"] + d)
        P[f"RV{n}03"] = ("P", g["FREQ"][0], g["FREQ"][1] + d)
        P[f"RV{n}04"] = ("P", g["FINE"][0], g["FINE"][1] + d)
        P[f"RV{n}06"] = ("P", XJ[1], g["Y_U"] + d)
        P[f"R{n}50"] = ("P", XJ[3], g["Y_U"] + d)
        for k, (x, y) in SOCK.items():                 # sockets on the back, toward the cards
            P[f"J{n}{k}"] = ("B", x, y + d, 180)   # turned so that a plain header on the card meets it pin for pin
    P["D303"] = ("F", g["LED"][0], g["LED"][1], 90)
    put("power", "R305", g["LED"][0], g["LED"][1] + 3.75)   # on the back, just below the lamp
    # power entry on the back, in the slot between the two cards (y 50.0 - 67.0): the header in the middle, its
    # protection and filter in a row to the left (the row is listed right to left)
    put("power", "J301", 47.5, 59.2, "B", 270)
    lay("power", 63.9, 36.3, "D301 R301 C301 1.0 D302 R302 C302")
else:
    # ---- the VCO card (panel mm, seen from the FRONT). Rows 5 mm apart; every small part stands upright, one
    #      direction per kind of part (angle_of); only resistors and ceramic capacitors may be turned end for end.
    #      Left to right: summing (at the left header: everything it needs comes in there), expo, core, shaper and
    #      output (at the right header). Back = actives, trimmers, jumpers, electrolytics; front (toward the control
    #      board, low parts only) = resistor rows under the same block.
    LINK = json.loads(LINKF.read_text())
    P["J110"] = ("H", *LINK["J109"]["1"])
    P["J113"] = ("H", *LINK["J112"]["1"])
    R = [13.2 + 5.0 * k + ((1.6 if ONE_SIDE else 1.0) if k else 0) for k in range(9)]   # row centres; 1 mm more under the trimmers for their names
    ROWS = R
    TRIM = {"R170": (11.0, "1V/OCT"), "R110": (17.0, "OFFSET"), "R119": (37.0, "HF"), "R145": (62.0, "SHAPE 0"), "R161": (68.0, "SINE")}
    for ref, (x, _) in TRIM.items():
        put("trim", ref, x, R[0])                      # all five trimmers in one line along the top edge
    # summing
    put("summing", "IC101", 17.0, R[2])
    lay("summing", R[1], 24.0, "R112 R113 R115 C107")
    lay("summing", R[3], 24.0, "C108 R109 R114 R117")
    if not ONE_SIDE:
        lay("summing", R[2], 24.0, "R104 R103 R111 R169 R102 R101", "F")
    # expo: the matched pairs (NPN IC103 next to the PTC, PNP IC106 below it; one THAT340 until 2026-12-03), the PTC at
    # IC103's base pin, the integrator cluster right below it
    D1 = .6 if ONE_SIDE else 0
    put("expo", "IC103", 38.0, 25.0 + D1)
    put("expo", "IC106", 37.0, 29.0 + D1)
    put("expo", "R118", 42.0, 25.0 + D1); put("expo", "C111", 44.2, 25.0 + D1)
    lay("expo", R[1], 43.6, "Q101 Q112 D101")
    lay("expo", R[4], 43.6, "C103 Q105 Q102 Q103")
    put("expo", "C101", 48.8, 16.30, "B", 0)           # FM coupling: WIMA MKS2 4.7 uF film, 7.2 x 11 mm, between the HF and SHAPE 0 trimmers
    if not ONE_SIDE:
        lay("expo", R[1], 43.6, "R121 C112 R116 R120B R120", "F")
        lay("expo", R[2], 43.6, "R125 R128 R126 C102 R168", "F")
        lay("expo", R[3], 43.6, "R123 R124 R129 R130", "F")
    # core
    lay("core", R[2], 56.0, "Q106 Q107")
    lay("core", R[4], 56.0, "Q108 Q109")
    if not ONE_SIDE:
        lay("core", R[2], 56.0, "R131 R132 R133", "F")
        lay("core", R[3], 56.0, "R135 R136 R127", "F")
        lay("core", R[4], 56.0, "R138 R139", "F")
    # shaper and output
    put("shaper", "IC104", 65.0, R[2])
    put("shaper", "R165", 71.3, R[2])
    lay("shaper", R[1], 72.0, "R141 R163 C104 C109")
    lay("shaper", R[3], 72.0, "C110 R142 R153 R162")
    lay("shaper", R[5], 72.0, "Q111 Q110 D102 D103")
    if not ONE_SIDE:
        lay("shaper", R[4], 72.0, "R152 R151 R105 R146 R147 R148", "F")
        lay("shaper", R[5], 72.0, "R156 R157 R154 R155 R159 R160", "F")
    else:                                              # the 40 front parts moved into the free spots of the back rows
        lay("summing", R[4], 24.0, "R104 R103 R111 R169 R102 R101")          # under the summing block
        lay("expo", R[1], 32.6, "R121 C112 R116")                           # between summing and the THAT340
        lay("expo", R[2], 32.6, "R120B R120 R125")
        lay("expo", R[3], 32.6, "R128 R126 C102")
        lay("expo", R[5], 30.4, "R168 R123 R124 R129 R130")                 # left of the jumpers' SAW / SQ words
        lay("core", R[3], 56.0, "R131 R132 R133 R135 R136")                 # between the two transistor pairs
        lay("core", R[3], 62.8, "R127 R138 R139")                           # beside IC104, next to the core
        lay("shaper", R[4], 72.0, "R152 R151 R105 R146 R147 R148")
        lay("shaper", R[1], 62.8, "R156 R157 R154")                         # beside IC104
        lay("shaper", R[1], 79.0, "R155 R159 R160")                         # above the right header
    # waveform jumpers along the bottom edge, lying down, JP101 - JP103 left to right as seen from the back;
    # pin 1 = SAW, pin 3 = SQUARE, and each one's two resistors stand right above those pins
    for jp, saw, sq, x in (("JP103", "R158", "R171", 34.6), ("JP102", "R144", "R143", 43.6), ("JP101", "R134", "R140", 52.6)):
        put("shaper", jp, x, 47.6, "B", 90)
        put("shaper", saw, x + 2.54, 43.2)
        put("shaper", sq, x - 2.54, 43.2)
    # supply: the card's own filter under the right header (the +-12 V comes in there), its +-10 V references by the
    # summing amplifier that uses them
    put("power", "C105", 61.6, 46.5, "B", 180); put("power", "C106", 69.8, 46.5, "B", 180)
    put("power", "R166", 75.6, 47.0); put("power", "R167", 78.1, 47.0)
    if ONE_SIDE:                                       # the references go down into the free corner
        lay("power", 45.4, 26.0, "C116 R175 U102 1.0 C115 R174 U101")
    else:
        lay("power", R[5], 26.0, "C116 R175 U102 1.0 C115 R174 U101")
if WHICH == "vco" and ONE_SIDE:
    # ---- trial: every part on the back, only the two headers on the front. Rows spaced so that each part's
    #      reference fits right over it (rows 1, 2) or right under it (rows 3 - 5): a 1.2 mm strip per row, and
    #      0.6 mm between parts so that neighbouring references do not touch.
    P.clear(); BLOCK_OF.clear(); FREE.clear()
    GAP = .6
    P["J110"] = ("H", *LINK["J109"]["1"]); P["J113"] = ("H", *LINK["J112"]["1"])
    R = ROWS = [13.2, 20.45, 25.35, 30.0, 34.9, 40.1]
    for ref, (x, _) in TRIM.items():
        put("trim", ref, x, R[0])
    put("summing", "IC101", 17.0, R[2] - .15)
    lay("summing", R[1], 24.0, "R112 R113 R115 C107")
    lay("summing", R[3], 21.7, "C108 R109 R114 R117")                       # centred under IC101
    lay("summing", R[4], 21.7, "R104 R103 R111 R169 R102 R101")
    put("expo", "IC103", 32.7, 29.6)                  # the two pairs where the THAT340 sat on the hand-placed card
    put("expo", "IC106", 32.7, 33.6)
    put("expo", "R118", 42.0, R[2]); put("expo", "C111", 44.5, R[2])
    # new on the hand-placed card (2026-12-04): feedback caps in the summing row, the PTC's series 220R beside it
    put("summing", "C113", 14.0, 23.8); put("summing", "C114", 21.6, 23.8); put("expo", "R172", 36.7, 29.4)
    lay("expo", R[1], 43.6, "Q101 Q112 D101")
    lay("expo", R[4], 41.0, "C103 Q105 Q102 Q103")      # C103 is tall: clear of the core row above it
    put("expo", "C101", 49.5, 14.6, "B", 90)           # lying down along the top edge
    lay("expo", R[1], 32.0, "R121 C112 R116")
    lay("expo", R[2], 32.3, "R120B 0.5 R120 R125")      # room for the five-letter name
    lay("expo", R[3], 32.0, "R128 R126 C102")
    lay("expo", R[5], 30.4, "R168 R123 R124 R129 R130")
    lay("core", R[2], 56.0, "Q106 Q107")
    lay("core", R[4], 56.0, "Q108 Q109")
    lay("core", R[3], 53.9, "R131 R132 R133 R135 R136")
    lay("core", R[3], 61.4, "R127 R138 R139")
    put("shaper", "IC104", 65.0, R[2] - .15); put("shaper", "R165", 71.3, R[2])
    lay("shaper", R[1], 71.9, "R141 R163 C104 C109 R156 R157 R154")
    lay("shaper", R[1], 79.4, "R155 R159 R160")
    lay("shaper", R[3], 72.0, "C110 R142 R153 R162")
    lay("shaper", R[4], 72.0, "R152 R151 R105 R146 R147 R148")
    lay("shaper", R[5], 72.0, "Q111 Q110 D102 D103")
    # jumpers on the bottom edge; SAW / SQ printed right above each jumper's end pins, the two resistors above the words
    for jp, saw, sq, x in (("JP103", "R158", "R171", 34.6), ("JP102", "R144", "R143", 43.6), ("JP101", "R134", "R140", 52.6)):
        put("shaper", jp, x, 47.6, "B", 90)
        put("shaper", saw, x + 2.54, 42.75)
        put("shaper", sq, x - 2.54, 42.75)
    put("power", "C105", 61.6, 46.5, "B", 180); put("power", "C106", 69.8, 46.5, "B", 180)
    put("power", "R166", 75.6, 47.0); put("power", "R167", 78.1, 47.0)
    lay("power", 45.4, 26.0, "C116 R175 U102 1.0 C115 R174 U101")
assert set(P) == set(FP), sorted(set(P) ^ set(FP))


def place(ref):
    fp = FP[ref]
    k, x, y, *a = P[ref]
    if fp.IsFlipped() != (k == "B"):
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(0)
    fp.SetPosition(V(0, 0))
    if k == "H":                                       # front header, pad 1 on the socket's pad 1
        fp.Move(V(x, y) - fp.FindPadByNumber("1").GetPosition())
    elif k in ANCH:
        (ax, ay), r = ANCH[k]
        fp.Move(pcbnew.VECTOR2I(mm(x - ax), mm(y - ay)))
        fp.Rotate(V(x, y), pcbnew.EDA_ANGLE(r, pcbnew.DEGREES_T))
    else:
        fp.SetOrientationDegrees(a[0] if a else 0)
        cc = fp.GetCourtyard(pcbnew.B_CrtYd if k == "B" else pcbnew.F_CrtYd).BBox().GetCenter()
        fp.Move(V(x, y) - cc)


for ref in FP:
    place(ref)


def ratsnest():
    """[(net, (x1, y1), (x2, y2))]: a minimum spanning tree over the pads of every net except AGND (that is the plane)"""
    pads = {}
    for fp in FP.values():
        for q in fp.Pads():
            if q.GetNetname() and q.GetNetname() != "AGND":
                pads.setdefault(q.GetNetname(), []).append(back(q.GetPosition()))
    out = []
    for n, pl in pads.items():
        done, rest = [pl[0]], pl[1:]
        while rest:
            d_, a, c = min((math.hypot(a[0] - c[0], a[1] - c[1]), a, c) for a in done for c in rest)
            out.append((n, a, c)); done.append(c); rest.remove(c)
    return out


OLD_ANG = {}
if UPDATE:                                             # --update: R / C keep the end-for-end turn they have on the board
    for f in pcbnew.LoadBoard(str(PCB)).GetFootprints():
        if f.GetReference() in FREE and f.GetFPID().GetLibItemName().wx_str() == FP[f.GetReference()].GetFPID().GetLibItemName().wx_str():
            OLD_ANG[f.GetReference()] = f.GetOrientationDegrees()
    for ref, a in OLD_ANG.items():
        if min(abs((a - x + 180) % 360 - 180) for x in FREE[ref]) < .01:
            P[ref] = P[ref][:3] + (a,)
            place(ref)
for _ in range(3):                                     # R / C: the end-for-end turn with the shorter ratsnest
    for ref in sorted(r for r in FREE if r not in OLD_ANG):
        best = None
        for a in FREE[ref]:
            P[ref] = P[ref][:3] + (a,)
            place(ref)
            w = sum(math.hypot(a_[0] - c[0], a_[1] - c[1]) for _, a_, c in ratsnest())
            if best is None or w < best[0] - 1e-6:
                best = (w, a)
        P[ref] = P[ref][:3] + (best[1],)
        place(ref)
print(f"ratsnest {sum(math.hypot(a[0] - c[0], a[1] - c[1]) for _, a, c in ratsnest()):.0f} mm")


# --from-board: parts moved on purpose from where the hand-placed board has them (panel mm, angle)
MOVED = {"R118": (34.95, 30.45, 90),                  # PTC next to the NPN pair IC103 (2026-12-03; was 10.7 mm away)
         # the summing row opened up for the feedback caps C113 / C114 (2026-12-04, review F-02)
         "R113": (16.3, 23.8, -90), "R115": (19.3, 23.8, 90), "R117": (23.9, 23.8, 90)}
if FROM:                                               # the hand-placed board decides: side, turn and position of every part
    OLDB = pcbnew.LoadBoard(str(PCB))
    OLDF = {f.GetReference(): f for f in OLDB.GetFootprints()}
    # parts new to the board, or with another footprint (IC103 THAT340 -> two SOT-363 pairs, 2026-12-03): placed as P says
    NEWP = {r for r in FP if r not in OLDF or OLDF[r].GetFPID().GetLibItemName().wx_str() != FP[r].GetFPID().GetLibItemName().wx_str()}
    assert set(OLDF) - set(FP) == set() and set(FP) - set(OLDF) <= NEWP, sorted(set(OLDF) ^ set(FP))
    if NEWP:
        print(f"--from-board: placed by this script (new or other footprint): {sorted(NEWP)}")
    for ref, fp in FP.items():
        if ref in NEWP:
            continue
        o_ = OLDF[ref]
        if ref in MOVED:                               # moved on purpose: side and turn as on the board, the place below
            if fp.IsFlipped() != o_.IsFlipped():
                fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            fp.SetOrientationDegrees(MOVED[ref][2]); fp.SetPosition(V(*MOVED[ref][:2]))
            continue
        assert o_.GetFPID().GetLibItemName().wx_str() == fp.GetFPID().GetLibItemName().wx_str(), ref
        if fp.IsFlipped() != o_.IsFlipped():
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(o_.GetOrientationDegrees()); fp.SetPosition(o_.GetPosition())
        for q in fp.Pads():                            # the same pad in the same place, or the footprint differs
            oq = o_.FindPadByNumber(q.GetNumber())
            assert oq and (oq.GetPosition() - q.GetPosition()).EuclideanNorm() < 2000, (ref, q.GetNumber())
    for h_ in ("J110", "J113"):                        # the headers still meet the control board's sockets
        want = LINK[{"J110": "J109", "J113": "J112"}[h_]]["1"]; got = back(FP[h_].FindPadByNumber("1").GetPosition())
        assert math.hypot(want[0] - got[0], want[1] - got[1]) < .01, (h_, want, got)
    print(f"placement taken from {PCB.name}; ratsnest {sum(math.hypot(a[0] - c[0], a[1] - c[1]) for _, a, c in ratsnest()):.0f} mm")


def texts_from_board():
    """--from-board: every reference and every free text exactly as in the hand-placed board"""
    for ref, fp in FP.items():
        fp.Value().SetVisible(False)
        if ref in NEWP:                                # no text of its own on the old board: beside the part, to be checked
            t = fp.Reference(); t.SetLayer(pcbnew.B_SilkS); t.SetMirrored(True)
            t.SetTextSize(pcbnew.VECTOR2I(mm(REFTXT[1]), mm(REFTXT[0]))); t.SetTextThickness(mm(REFTXT[2]))
            t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetPosition(fp.GetPosition() + pcbnew.VECTOR2I(mm(-2.3), 0))
            continue
        t, o_ = fp.Reference(), OLDF[ref].Reference()
        shift = fp.GetPosition() - OLDF[ref].GetPosition() if ref in MOVED else pcbnew.VECTOR2I(0, 0)   # its text moves along
        t.SetLayer(o_.GetLayer()); t.SetMirrored(o_.IsMirrored()); t.SetKeepUpright(o_.IsKeepUpright())
        t.SetTextSize(o_.GetTextSize()); t.SetTextThickness(o_.GetTextThickness()); t.SetVisible(o_.IsVisible())
        t.SetHorizJustify(o_.GetHorizJustify()); t.SetVertJustify(o_.GetVertJustify())
        t.SetTextAngle(o_.GetTextAngle()); t.SetPosition(o_.GetPosition() + shift)
    n_ = 0
    for o_ in OLDB.GetDrawings():
        if isinstance(o_, pcbnew.PCB_TEXT):
            t = pcbnew.PCB_TEXT(b)
            t.SetText(o_.GetText()); t.SetLayer(o_.GetLayer()); t.SetMirrored(o_.IsMirrored()); t.SetIsKnockout(o_.IsKnockout())
            t.SetTextSize(o_.GetTextSize()); t.SetTextThickness(o_.GetTextThickness())
            t.SetHorizJustify(o_.GetHorizJustify()); t.SetVertJustify(o_.GetVertJustify())
            t.SetTextAngle(o_.GetTextAngle()); t.SetPosition(o_.GetPosition())
            b.Add(t); n_ += 1
    print(f"texts taken from the board: {len(FP)} references, {n_} free texts")


# ---- outline ----
def seg(x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(x1, y1)); s.SetEnd(V(x2, y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)


r = 1.0
for a in ((X0 + r, Y0, X1 - r, Y0), (X1, Y0 + r, X1, Y1 - r), (X1 - r, Y1, X0 + r, Y1), (X0, Y1 - r, X0, Y0 + r)):
    seg(*a)
for cx, cy, sx, sy in ((X0 + r, Y0 + r, X0, Y0 + r), (X1 - r, Y0 + r, X1 - r, Y0), (X1 - r, Y1 - r, X1, Y1 - r), (X0 + r, Y1 - r, X0 + r, Y1)):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC)
    s.SetCenter(V(cx, cy)); s.SetStart(V(sx, sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)

# ---- rules (as 206) ----
ds.m_MinClearance = mm(.2); ds.m_TrackMinWidth = mm(.2); ds.m_ViasMinSize = mm(.6); ds.m_MinThroughDrill = mm(.3)
ds.m_CopperEdgeClearance = mm(.5); ds.m_HoleClearance = mm(.25); ds.m_HoleToHoleMin = mm(.25); ds.m_ViasMinAnnularWidth = mm(.13)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(mm(.2)); nc.SetTrackWidth(mm(.25)); nc.SetViaDiameter(mm(.6)); nc.SetViaDrill(mm(.3))


def inside(t):
    """a via or track at least 0.5 mm inside the outline"""
    r_ = pcbnew.ToMM((t.GetWidth(pcbnew.F_Cu) if t.Type() == pcbnew.PCB_VIA_T else t.GetWidth()) / 2) + .5 - .005
    return all(X0 + r_ <= x <= X1 - r_ and Y0 + r_ <= y <= Y1 - r_
               for x, y in (back(p_) for p_ in ([t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()])))


def save():
    pcbnew.SaveBoard(str(PCB), b)
    STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())


def write_pro():
    pro = PCB.with_suffix(".kicad_pro")
    d = json.loads(pro.read_text()) if pro.exists() else {"meta": {"filename": pro.name, "version": 3}}
    bs = d.setdefault("board", {}).setdefault("design_settings", {})
    bs["rules"] = {"min_clearance": .2, "min_track_width": .2, "min_via_diameter": .6, "min_through_hole_diameter": .3,
                   "min_copper_edge_clearance": .5, "min_hole_clearance": .25, "min_hole_to_hole": .25, "min_via_annular_width": .13}
    c = {"clearance": .2, "track_width": .25, "via_diameter": .6, "via_drill": .3, "diff_pair_gap": .25, "diff_pair_width": .2,
         "microvia_diameter": .3, "microvia_drill": .1, "wire_width": 6, "bus_width": 12, "line_style": 0,
         "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}
    d["net_settings"] = {"classes": [{**c, "name": "Default", "priority": 2147483647}], "meta": {"version": 4}}
    pro.write_text(json.dumps(d, indent=2) + "\n")


def pour(net, layer, poly, prio=0):
    z = pcbnew.ZONE(b)
    z.SetNet(nets[net]); z.SetLayer(layer); z.SetAssignedPriority(prio); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25))
    z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.4)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetZoneName(f"{net}_{b.GetLayerName(layer)}")
    o = z.Outline(); o.NewOutline()
    for x, y in poly:
        q = V(x, y); o.Append(q.x, q.y)
    b.Add(z)


def freeroute(passes=40):
    """Specctra round trip through Freerouting 1.9 (it shows its window while routing)."""
    with tempfile.TemporaryDirectory() as d:
        dsn, ses = pathlib.Path(d) / "b.dsn", pathlib.Path(d) / "b.ses"
        assert pcbnew.ExportSpecctraDSN(b, str(dsn)), "DSN export failed"
        for attempt in range(3):                       # Freerouting 1.9 now and then throws in its batch thread and hangs:
            try:                                       # give it 10 minutes, then start it again
                r_ = subprocess.run(["java", "-jar", FR, "-de", str(dsn), "-do", str(ses), "-mp", str(passes), "-dct", "3"],   # -dct 3: the "start now?" dialog waits 3 s, not 20,
                                    capture_output=True, text=True, cwd=d, timeout=600)   # its logs/ stay in the temp dir
                if ses.exists():
                    break
            except subprocess.TimeoutExpired:
                print(f"Freerouting hung (attempt {attempt + 1}); restarting it")
                r_ = subprocess.CompletedProcess([], 1, "", "timeout")
        if not ses.exists():
            sys.exit("Freerouting gave no session file:\n" + r_.stdout[-2000:] + r_.stderr[-2000:])
        assert pcbnew.ImportSpecctraSES(b, str(ses)), "SES import failed"


REFTXT = (.7, .5, .1) if ONE_SIDE else (.8, .8, .12)  # reference text: height, width, line (one side: narrow, fits over its part)
REV = "rev 0.2"
TITLE = {"control": "258 DUAL OSC - CONTROL", "vco": "258 DUAL OSC - VCO CARD"}[WHICH]
BODY = f"{REV}  2026-12\nrecreation of the Buchla 258\n(B2580C, 1973-09-03)\n(c) 2026 Wayne Chen\nCERN-OHL-S-2.0"
HOME = {"control": (40.0, 113.0), "vco": (14.0, 43.0) if ONE_SIDE else (62.0, 46.0)}[WHICH]   # where the title block would like to be (panel mm)
# where it may go: the control board only where no card covers it (the ribbon slot, below card 2); the VCO card
# anywhere on its back, else on its front
AREA = {"control": [(Y0 + CARD_H, Y0 + DY), (Y0 + DY + CARD_H, Y1)], "vco": [(Y0, Y1)]}[WHICH]


def is_title(t):
    """a title-block text of this or an earlier wording"""
    return isinstance(t, pcbnew.PCB_TEXT) and (t.GetText().startswith("258 DUAL OSC") or "CERN-OHL" in t.GetText())


def title_block(bd, boxes):
    """name, revision, what it recreates and the licence, on the back silk: the free spot nearest HOME that clears
    every pad and every other text (boxes: {layer: [[x0, y0, x1, y1] in KiCad mm]})"""
    for t in [t for t in bd.GetDrawings() if is_title(t)]:
        bd.Remove(t)
    for side in ((pcbnew.B_SilkS, pcbnew.F_SilkS) if WHICH == "vco" else (pcbnew.B_SilkS,)):
        if place_title(bd, boxes, side):
            return
    sys.exit("no room for the title block")


def place_title(bd, boxes, layer):
    ts = []
    for txt, size, th in ((TITLE, 1.0, .16), (BODY, .8, .12)):
        t = pcbnew.PCB_TEXT(bd)
        t.SetText(txt); t.SetLayer(layer); t.SetMirrored(layer == pcbnew.B_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(th))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_TOP)
        ts.append(t)
    rb = lambda t: [pcbnew.ToMM(v) for v in (t.GetBoundingBox().GetLeft(), t.GetBoundingBox().GetTop(), t.GetBoundingBox().GetRight(), t.GetBoundingBox().GetBottom())]  # noqa: E731
    hit = lambda a, c: a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]  # noqa: E731
    ex = [X0 + OFF[0] + .8, Y0 + OFF[1] + .8, X1 + OFF[0] - .8, Y1 + OFF[1] - .8]
    cand = sorted(((math.hypot(x - HOME[0], y - HOME[1]), x, y) for x in [X0 + .5 * i for i in range(int((X1 - X0) * 2) + 1)]
                   for y in [Y0 + .5 * j for j in range(int((Y1 - Y0) * 2) + 1)]))
    ok_y = lambda u: any(lo + OFF[1] + .3 <= u[1] and u[3] <= hi + OFF[1] - .3 for lo, hi in AREA)  # noqa: E731
    for _, x, y in cand:
        ts[0].SetPosition(V(x, y)); ts[1].SetPosition(V(x, y + 1.5))
        bbs = [rb(t) for t in ts]
        u = [min(q[0] for q in bbs) - .3, min(q[1] for q in bbs) - .3, max(q[2] for q in bbs) + .3, max(q[3] for q in bbs) + .3]
        if u[0] > ex[0] and u[1] > ex[1] and u[2] < ex[2] and u[3] < ex[3] and ok_y(u) and not any(hit(u, q) for q in boxes[layer]):
            for t in ts:
                bd.Add(t)
            boxes[layer].append(u)
            print(f"title block on the {'back' if layer == pcbnew.B_SilkS else 'front'} at ({x:.1f}, {y:.1f}), {u[2] - u[0]:.1f} x {u[3] - u[1]:.1f} mm")
            return True
    return False


def silk():
    """reference text on the part's own side, first spot near its courtyard that clears every pad and other text"""
    def R(bb, m=0):
        return [pcbnew.ToMM(bb.GetLeft()) - m, pcbnew.ToMM(bb.GetTop()) - m, pcbnew.ToMM(bb.GetRight()) + m, pcbnew.ToMM(bb.GetBottom()) + m]
    hit = lambda a, c: a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]  # noqa: E731
    boxes = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            for l, cu in ((pcbnew.F_SilkS, pcbnew.F_Cu), (pcbnew.B_SilkS, pcbnew.B_Cu)):
                if p.IsOnLayer(cu):                    # an SMD pad on the other side does not stop silk here
                    boxes[l].append(R(p.GetBoundingBox(), .2))
        for gi in fp.GraphicalItems():
            if gi.GetLayer() in boxes and isinstance(gi, pcbnew.PCB_SHAPE):
                bb = R(gi.GetBoundingBox(), .1)
                if gi.GetShape() in (pcbnew.SHAPE_T_RECT, pcbnew.SHAPE_T_CIRCLE):     # outline: its four edges, not the inside
                    w = .25
                    boxes[gi.GetLayer()] += [[bb[0], bb[1], bb[2], bb[1] + w], [bb[0], bb[3] - w, bb[2], bb[3]],
                                             [bb[0], bb[1], bb[0] + w, bb[3]], [bb[2] - w, bb[1], bb[2], bb[3]]]
                else:
                    boxes[gi.GetLayer()].append(bb)
    OFFS = sorted((math.hypot(i * .25, j * .25) + (.5 if ang else 0), ang, i * .25, j * .25)
                  for ang in (0, 90) for i in range(-40, 41) for j in range(-40, 41))
    if WHICH == "vco":                                 # what each trimmer and jumper position does, on the back
        def word(s_, x, y, size=1.0):
            t = pcbnew.PCB_TEXT(b)
            t.SetText(s_); t.SetLayer(pcbnew.B_SilkS); t.SetMirrored(True); t.SetPosition(V(x, y))
            t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(.15))
            if ONE_SIDE:
                t.SetIsKnockout(True)                  # white box, the letters left open
            b.Add(t); boxes[pcbnew.B_SilkS].append(R(t.GetBoundingBox(), .15))
        for ref, (x, s_) in TRIM.items():
            word(s_, x, P[ref][2] + (3.2 if ONE_SIDE else 3.25), .7 if ONE_SIDE else .8)
        for r_ in ("JP101", "JP102", "JP103"):         # above each jumper's two resistors: which end is which
            for n_, s_ in (("1", "SAW"), ("3", "SQ")):
                word(s_, back(FP[r_].FindPadByNumber(n_).GetPosition())[0], 45.45 if ONE_SIDE else 39.7, .7 if ONE_SIDE else .8)
    title_block(b, boxes)
    ex = [X0 + OFF[0] + .6, Y0 + OFF[1] + .6, X1 + OFF[0] - .6, Y1 + OFF[1] - .6]
    miss, FAR = [], {}
    for fp in sorted(FP.values(), key=lambda f: (f.GetPadCount() if ONE_SIDE else -f.GetPadCount(), f.GetReference())):   # one side: the rows first
        fp.Value().SetVisible(False)
        t = fp.Reference(); l = pcbnew.B_SilkS if fp.IsFlipped() else pcbnew.F_SilkS
        t.SetTextSize(pcbnew.VECTOR2I(mm(REFTXT[1]), mm(REFTXT[0]))); t.SetTextThickness(mm(REFTXT[2])); t.SetKeepUpright(True)
        cc = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox(); c = cc.GetCenter()
        best = None
        cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
        near = [q for q in boxes[l] if q[2] > cx - 12 and q[0] < cx + 12 and q[3] > cy - 12 and q[1] < cy + 12]
        first = []
        if ONE_SIDE:                                   # right over the part, else right under it, before anything else
            t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetPosition(c); tb = R(t.GetBoundingBox()); cr = R(cc)
            up, dn = cr[1] - tb[3] + .25, cr[3] - tb[1] - .25          # the text may sit .25 mm into the courtyard (clear of the pads)
            first = [(0, 0, dx, dy + e) for dy in ((up, dn) if cy - OFF[1] < ROWS[2] + 1 else (dn, up)) for e in (0, -.15 if dy < 0 else .15, -.3 if dy < 0 else .3, .15 if dy < 0 else -.15) for dx in (0, -.2, .2, -.4, .4)]
        for dd, ang, dx, dy in first + OFFS:           # nearest free spot first
            t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
            t.SetPosition(pcbnew.VECTOR2I(int(c.x + mm(dx)), int(c.y + mm(dy))))
            bb = R(t.GetBoundingBox())
            if bb[0] > ex[0] and bb[1] > ex[1] and bb[2] < ex[2] and bb[3] < ex[3] and not any(hit(bb, q) for q in near):
                best = (dd, ang, t.GetPosition())
                break
        if best:
            t.SetTextAngle(pcbnew.EDA_ANGLE(best[1], pcbnew.DEGREES_T)); t.SetPosition(best[2]); boxes[l].append(R(t.GetBoundingBox(), .1))
            tb, cr = R(t.GetBoundingBox()), R(cc)
            gap = math.hypot(max(0, tb[0] - cr[2], cr[0] - tb[2]), max(0, tb[1] - cr[3], cr[1] - tb[3]))
            if gap > .6:
                FAR[fp.GetReference()] = round(gap, 1)
        else:
            t.SetVisible(False); miss.append(fp.GetReference())
    print("no room for silk reference:", miss or "none")
    if ONE_SIDE:
        print(f"reference text {REFTXT[0]} x {REFTXT[1]} mm, line {REFTXT[2]} mm; more than 0.6 mm from its part:", FAR or "none")


def thermals():
    """KiCad wants >= 2 thermal spokes: turn starved ones 45 deg, then make the pad solid (as 206)"""
    fix = []
    for k in range(3):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "d.json"
            subprocess.run([CLI, "pcb", "drc", "--severity-all", "--format", "json", "-o", str(f), str(PCB)], check=True, capture_output=True)
            st = [i["uuid"] for v in json.loads(f.read_text())["violations"] if v["type"] == "starved_thermal" for i in v["items"] if "pad" in i["description"]]
        pads = {q.m_Uuid.AsString(): (r_, q) for r_, fp in FP.items() for q in fp.Pads()}
        st = [pads[u] for u in st if u in pads]
        if not st:
            break
        for r_, q in st:
            if k == 0:
                q.SetThermalSpokeAngleDegrees(0 if abs(q.GetThermalSpokeAngleDegrees() - 45) < 1 else 45)
            else:
                q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            fix.append((r_, q.GetNumber(), "spokes 45 deg" if k == 0 else "solid"))
        b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); save()
    print("thermal fixes:", fix or "none")


def crt(fp):
    bb = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
    (x0, y0), (x1, y1) = back(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop())), back(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
    return x0, y0, x1, y1


def placement_plot():
    """docs/pcb/258_<board>_placement.svg/.png. Control board: one view from the back, front parts dashed. VCO card:
    two views, the back (seen from the back) above and the front (seen from the front) below; coloured by block;
    pads; ratsnest. Also prints courtyard overlaps and parts too close to the edge."""
    col = {"summing": "#4c9be8", "expo": "#e8794c", "core": "#58b368", "shaper": "#b07cd8", "power": "#d8b23c", "trim": "#e05a8a", None: "#8a8a8a"}
    W = g["W"]
    two = WHICH == "vco"
    yo = Y0 - 9
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-24 {yo} 129 129" width="1600" height="1600" font-family="Helvetica">',
         f'<rect x="-24" y="{yo}" width="129" height="129" fill="#fff"/>']
    keys = [(k, col[k], "") for k in ("trim", "summing", "expo", "core", "shaper", "power")] if two else \
           [("solid: on the back", "#8a8a8a", ""), ("dashed: on the front", "#8a8a8a", ' stroke-dasharray=".6 .4"')]
    for k, (t, c, dash) in enumerate(keys):
        o.append(f'<rect x="-22" y="{Y0 + 4 + 4 * k}" width="3" height="2.4" fill="{c}" fill-opacity="{.15 if dash else .5}" stroke="{c}" stroke-width=".15"{dash}/>'
                 f'<text x="-18" y="{Y0 + 6 + 4 * k}" font-size="2">{t}</text>')
    o.append(f'<text x="-22" y="{Y0 + 8 + 4 * len(keys)}" font-size="1.7" fill="#555">grey lines: ratsnest</text>'
             f'<text x="-22" y="{Y0 + 11 + 4 * len(keys)}" font-size="1.7" fill="#555">gold: through-hole pins</text>')
    rects = {ref: crt(fp) for ref, fp in FP.items()}
    DASH = ' stroke-dasharray=".6 .4"'
    views = [("back side (trimmers, jumpers), seen from the back", True, 0), ("front side (faces the control board), seen from the front", False, Y1 - Y0 + 10)] if two else \
            [("placement, seen from the back", None, 0)]
    for title, backview, dy in views:
        mx = (lambda x: x) if backview is False else (lambda x: W - x)       # the back view is mirrored
        name = {"control": "control board", "vco": "VCO card"}[WHICH]
        o.append(f'<rect x="{min(mx(X0), mx(X1))}" y="{Y0 + dy}" width="{X1 - X0}" height="{Y1 - Y0}" rx="1" fill="#f4f1e8" stroke="#333" stroke-width=".2"/>'
                 f'<text x="40.45" y="{Y0 + dy - 2.5}" font-size="2.4" text-anchor="middle">258 {name}: {title}</text>')
        for ref, fp in FP.items():
            x0, y0, x1, y1 = rects[ref]
            c = col.get(BLOCK_OF.get(ref)); fr = not fp.IsFlipped()
            mine = backview is None or (fr != backview)                      # is this part on the side being drawn?
            if mine:
                o.append(f'<rect x="{min(mx(x0), mx(x1)):.2f}" y="{y0 + dy:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" fill="{c}" '
                         f'fill-opacity="{.12 if fr and backview is None else .5}" stroke="{c}" stroke-width=".14"{DASH if fr and backview is None else ""}/>')
            for q in fp.Pads():
                bb = q.GetBoundingBox(); (px0, py0), (px1, py1) = back(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop())), back(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
                tht = q.GetAttribute() != pcbnew.PAD_ATTRIB_SMD
                if mine or tht:
                    o.append(f'<rect x="{min(mx(px0), mx(px1)):.2f}" y="{py0 + dy:.2f}" width="{px1 - px0:.2f}" height="{py1 - py0:.2f}" fill="{"#c9a227" if tht else "#b9b9b9"}"/>')
                    if q.GetNumber() == "1" and fp.GetPadCount() > 2:
                        o.append(f'<circle cx="{mx((px0 + px1) / 2):.2f}" cy="{(py0 + py1) / 2 + dy:.2f}" r=".3" fill="#d00"/>')
        if WHICH == "control":                                               # where the two cards sit, and the ribbon slot
            for k in (0, 1):
                o.append(f'<rect x="{mx(X1)}" y="{Y0 + DY * k}" width="{X1 - X0}" height="{CARD_H}" rx="1" fill="none" stroke="#c22" stroke-width=".25" stroke-dasharray="1.2 .8"/>'
                         f'<text x="{mx(X1) + 1}" y="{Y0 + DY * k + CARD_H - 1}" font-size="1.7" fill="#c22">VCO card {k + 1} sits here</text>')
            o.append(f'<text x="{mx(X1) + 1}" y="{Y0 + CARD_H + 2.2}" font-size="1.6" fill="#c22">slot for the power ribbon</text>')
        if backview is not False:
            for n, a, c in ratsnest():
                o.append(f'<line x1="{mx(a[0]):.2f}" y1="{a[1] + dy:.2f}" x2="{mx(c[0]):.2f}" y2="{c[1] + dy:.2f}" stroke="#333" stroke-opacity=".4" stroke-width=".1"/>')
        if ONE_SIDE:                                                         # the silk texts as they would be printed
            lay_ = pcbnew.B_SilkS if backview else pcbnew.F_SilkS
            txts = [(f_.Reference(), f_.GetReference()) for f_ in FP.values() if f_.Reference().IsVisible() and f_.Reference().GetLayer() == lay_]
            txts += [(t_, t_.GetText().split("\n")[0]) for t_ in b.GetDrawings() if isinstance(t_, pcbnew.PCB_TEXT) and t_.GetLayer() == lay_]
            for t_, s_ in txts:
                bb = t_.GetBoundingBox(); (tx0, ty0), (tx1, ty1) = back(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop())), back(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
                w_, h_ = tx1 - tx0, ty1 - ty0
                cx, cy = mx((tx0 + tx1) / 2), (ty0 + ty1) / 2 + dy
                multi = "\n" in t_.GetText()
                if isinstance(t_, pcbnew.PCB_TEXT) and t_.IsKnockout():
                    o.append(f'<rect x="{cx - w_ / 2:.2f}" y="{cy - h_ / 2:.2f}" width="{w_:.2f}" height="{h_:.2f}" fill="#1a3a8a"/>'
                             f'<text x="{cx:.2f}" y="{cy + h_ * .25:.2f}" font-size="{h_ * .7:.2f}" textLength="{w_ * .8:.2f}" lengthAdjust="spacingAndGlyphs" text-anchor="middle" fill="#fff">{s_}</text>')
                    continue
                o.append(f'<rect x="{cx - w_ / 2:.2f}" y="{cy - h_ / 2:.2f}" width="{w_:.2f}" height="{h_:.2f}" fill="#fff" fill-opacity=".85" stroke="#1a3a8a" stroke-width=".05"/>')
                if multi:
                    o.append(f'<text x="{cx:.2f}" y="{cy:.2f}" font-size="1.1" text-anchor="middle" fill="#1a3a8a">{s_} ...</text>')
                elif h_ > w_:
                    o.append(f'<text x="{cx:.2f}" y="{cy + w_ * .32:.2f}" font-size="{w_ * .9:.2f}" textLength="{h_ * .9:.2f}" lengthAdjust="spacingAndGlyphs" text-anchor="middle" fill="#1a3a8a" transform="rotate(-90 {cx:.2f} {cy:.2f})">{s_}</text>')
                else:
                    o.append(f'<text x="{cx:.2f}" y="{cy + h_ * .32:.2f}" font-size="{h_ * .9:.2f}" textLength="{w_ * .9:.2f}" lengthAdjust="spacingAndGlyphs" text-anchor="middle" fill="#1a3a8a">{s_}</text>')
        for ref, (x0, y0, x1, y1) in rects.items():
            fr = not FP[ref].IsFlipped()
            if backview is not None and fr == backview:
                continue
            if ONE_SIDE and FP[ref].Reference().IsVisible():
                continue
            w, h = x1 - x0, y1 - y0
            fs = min(1.5, max(.85, (max(w, h)) / (len(ref) * .62)))
            cx, cy = mx((x0 + x1) / 2), (y0 + y1) / 2 + dy
            rot = f' transform="rotate(-90 {cx:.2f} {cy:.2f})"' if h > w * 1.3 else ""
            if max(w, h) > 9 and fr and WHICH == "control":                  # jack / pot on the front: small grey name in its corner
                o.append(f'<text x="{mx(x1) + .4:.2f}" y="{y0 + 1.5:.2f}" font-size="1.2" fill="#777">{ref}</text>')
            else:
                o.append(f'<text x="{cx:.2f}" y="{cy + fs * .35:.2f}" font-size="{fs:.2f}" text-anchor="middle" font-weight="bold"{rot}>{ref}</text>')
    o.append("</svg>")
    out = ROOT / f"docs/pcb/258_{WHICH}_placement{'_one_side' if ONE_SIDE else ''}.svg"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(o))
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["qlmanage", "-t", "-s", "2400", "-o", d, str(out)], check=True, capture_output=True)
        (pathlib.Path(d) / (out.name + ".png")).replace(out.with_suffix(".png"))
    rs = sorted(rects)
    ov = [(a_, c) for i, a_ in enumerate(rs) for c in rs[i + 1:] if FP[a_].IsFlipped() == FP[c].IsFlipped()
          and min(rects[a_][2], rects[c][2]) - max(rects[a_][0], rects[c][0]) > .005 and min(rects[a_][3], rects[c][3]) - max(rects[a_][1], rects[c][1]) > .005]
    tht = [(r_, back(pcbnew.VECTOR2I(q.GetBoundingBox().GetLeft(), q.GetBoundingBox().GetTop())) + back(pcbnew.VECTOR2I(q.GetBoundingBox().GetRight(), q.GetBoundingBox().GetBottom())))
           for r_, fp in FP.items() for q in fp.Pads() if q.GetAttribute() != pcbnew.PAD_ATTRIB_SMD]
    ov += sorted({(a_, r_) for a_ in rs for r_, t in tht if r_ != a_ and FP[r_].IsFlipped() != FP[a_].IsFlipped()   # pins coming through
                  and min(rects[a_][2], t[2] + .2) - max(rects[a_][0], t[0] - .2) > 0 and min(rects[a_][3], t[3] + .2) - max(rects[a_][1], t[1] - .2) > 0})
    off = [r_ for r_ in rs if P[r_][0] in ("B", "F") and not r_.startswith("J") and (rects[r_][0] < X0 + .5 or rects[r_][2] > X1 - .5 or rects[r_][1] < Y0 + .5 or rects[r_][3] > Y1 - .5)]
    print("courtyard overlaps:", ov or "none"); print("closer than 0.5 mm to the edge:", off or "none")


KEEP = set()                                           # the pre-drawn bridges and straight links: a corridor rip-up keeps them


def keyof(t):
    return tuple(sorted((round(pcbnew.ToMM(v.x), 3), round(pcbnew.ToMM(v.y), 3)) for v in (t.GetStart(), t.GetEnd())))


def bridge(only=None):
    """Freerouting does not always join two pins of one part that share a net (trimmer wiper + end, the doubled
    power pins of J301): join them here with a straight track first"""
    n_ = 0
    for ref in sorted(r for r in FP if only is None or r in only):
        pads = [q for q in FP[ref].Pads() if q.GetNetname() not in ("", "AGND")]
        others = list(FP[ref].Pads())

        def clear(a, c):                               # the straight line keeps 0.2 mm + half its width from every other-net pad
            for k in range(41):                        # (a SOT-363's diagonal pins would cut across the middle pair)
                pa, pc = a.GetPosition(), c.GetPosition()
                p_ = pcbnew.VECTOR2I(int(pa.x + (pc.x - pa.x) * k / 40), int(pa.y + (pc.y - pa.y) * k / 40))
                if any(o.GetNetname() != a.GetNetname() and o.HitTest(p_, mm(.36)) for o in others):
                    return False
            return True
        for i, a in enumerate(pads):
            for c in pads[i + 1:]:
                if a.GetNetname() == c.GetNetname() and (a.GetPosition() - c.GetPosition()).EuclideanNorm() < mm(3.2) and clear(a, c):
                    t_ = pcbnew.PCB_TRACK(b); t_.SetStart(a.GetPosition()); t_.SetEnd(c.GetPosition()); t_.SetWidth(mm(.3))
                    t_.SetLayer(pcbnew.B_Cu if FP[ref].IsFlipped() else pcbnew.F_Cu); t_.SetNet(a.GetNet()); b.Add(t_); n_ += 1; KEEP.add(keyof(t_))
    print("same-net pin bridges:", n_)


def edge_keepout():
    """Freerouting keeps only its track clearance from the outline: a rule area along the edge holds tracks and vias
    0.5 mm back (pads may stand in it)"""
    w = .65
    for x0, y0, x1, y1 in ((X0, Y0, X1, Y0 + w), (X0, Y1 - w, X1, Y1), (X0, Y0, X0 + w, Y1), (X1 - w, Y0, X1, Y1)):
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(False)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetZoneName("edge")
        ls = pcbnew.LSET()
        for l in CU:
            ls.AddLayer(l)
        z.SetLayerSet(ls)
        o = z.Outline(); o.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            q = V(x, y); o.Append(q.x, q.y)
        b.Add(z)


def dangling():
    """drop track ends Freerouting left hanging (DRC track_dangling), until none are left"""
    n_ = 0
    for _ in range(6):
        save()
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "d.json"
            subprocess.run([CLI, "pcb", "drc", "--severity-all", "--format", "json", "-o", str(f), str(PCB)], check=True, capture_output=True)
            ids = {i["uuid"] for v in json.loads(f.read_text())["violations"] if v["type"] in ("track_dangling", "via_dangling") for i in v["items"]}
        hit = [t for t in b.GetTracks() if t.m_Uuid.AsString() in ids]
        if not hit:
            break
        for t in hit:
            b.Remove(t); n_ += 1
    print("dangling track ends removed:", n_)


def stitch(step=4.0):
    """AGND stitching vias where both pours are filled and nothing else is near: joins front / back pour patches"""
    zf = [z for z in b.Zones() if z.GetNetname() == "AGND" and not z.GetIsRuleArea()]
    other = [(t.GetPosition() if t.Type() == pcbnew.PCB_VIA_T else None, t) for t in b.GetTracks()]
    pads = [q for f_ in b.GetFootprints() for q in f_.Pads()]
    n_ = 0
    y = Y0 + 1.5
    while y < Y1 - 1.5:
        x = X0 + 1.5
        while x < X1 - 1.5:
            p_ = V(x, y)
            if all(any(z.HitTestFilledArea(l, p_, mm(.45)) for z in zf) for l in CU) and \
               not any(t.HitTest(p_, mm(.65)) for _, t in other) and \
               not any(q.HitTest(p_, mm(.65)) or (q.GetPosition() - p_).EuclideanNorm() < mm(1.6) for q in pads):
                v = pcbnew.PCB_VIA(b); v.SetPosition(p_); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(nets["AGND"]); b.Add(v)
                other.append((p_, v)); n_ += 1
            x += step
        y += step
    print("AGND stitching vias:", n_)


def open_nets():
    """nets DRC still reports unconnected (the board is saved first)"""
    save()
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "d.json"
        subprocess.run([CLI, "pcb", "drc", "--severity-all", "--format", "json", "-o", str(f), str(PCB)], check=True, capture_output=True)
        return sorted({m for v in json.loads(f.read_text())["unconnected_items"] for i in v["items"] for m in re.findall(r"\[([^\]]+)\]", i["description"])})


SENSITIVE = ("T0", "IX", "K4", "B1", "RC", "G10", "G11", "SN4", "SN5", "NP5", "N45", "N68", "N10", "N69", "SNI")


def direct(only=None):
    """oscillator 1: the sensitive nets (integrator, expo, JFET gates, op-amp inputs) get their short pad-to-pad links
    as straight B.Cu tracks before the autorouter runs, wherever a straight line is clear"""
    boxes = []
    for fp in b.GetFootprints():
        for q in fp.Pads():
            bb = q.GetBoundingBox()
            boxes.append((q.GetNetname(), pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()),
                          q.IsOnLayer(pcbnew.B_Cu)))
    segs = [(t.GetNetname(), pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetStart().y), pcbnew.ToMM(t.GetEnd().x), pcbnew.ToMM(t.GetEnd().y))
            for t in b.GetTracks()]                    # fan-out stubs / vias and bridges already there

    def pd(x, y, r):
        return math.hypot(max(r[1] - x, 0, x - r[3]), max(r[2] - y, 0, y - r[4]))

    def sd(x, y, g_):
        dx, dy = g_[3] - g_[1], g_[4] - g_[2]
        t_ = 0 if not (dx or dy) else max(0, min(1, ((x - g_[1]) * dx + (y - g_[2]) * dy) / (dx * dx + dy * dy)))
        return math.hypot(x - g_[1] - t_ * dx, y - g_[2] - t_ * dy)
    made = skipped = 0
    for name in SENSITIVE:
        net = "/OSC1/" + name
        if only is not None and net not in only:
            continue
        pl = [q for fp in FP.values() if fp.IsFlipped() for q in fp.Pads() if q.GetNetname() == net and q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
        done, rest = pl[:1], pl[1:]
        while rest:
            d_, a, c = min((((a.GetPosition() - c.GetPosition()).EuclideanNorm()), i, j) for i, a in enumerate(done) for j, c in enumerate(rest))
            a, c = done[a], rest.pop(c); done.append(c)
            if d_ > mm(6):
                skipped += 1
                continue
            x1, y1, x2, y2 = (pcbnew.ToMM(v) for v in (a.GetPosition().x, a.GetPosition().y, c.GetPosition().x, c.GetPosition().y))
            pts = [(x1 + (x2 - x1) * k / 40, y1 + (y2 - y1) * k / 40) for k in range(41)]
            if all(pd(x, y, r) >= .36 for x, y in pts for r in boxes if r[0] != net and r[5]) and \
               all(sd(x, y, g_) >= .65 for x, y in pts for g_ in segs if g_[0] != net):
                t_ = pcbnew.PCB_TRACK(b); t_.SetStart(a.GetPosition()); t_.SetEnd(c.GetPosition()); t_.SetWidth(mm(.25))
                t_.SetLayer(pcbnew.B_Cu); t_.SetNet(a.GetNet()); b.Add(t_); KEEP.add(keyof(t_))
                segs.append((net, x1, y1, x2, y2)); made += 1
            else:
                skipped += 1
    print(f"sensitive-net straight links: {made} drawn, {skipped} left to the autorouter")


def open_links():
    """[(net, (x0, y0, x1, y1))] in board mm: the two ends of every link KiCad's DRC reports as unconnected"""
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "t.kicad_pcb"; j = pathlib.Path(d) / "d.json"
        pcbnew.SaveBoard(str(f), b)
        subprocess.run([CLI, "pcb", "drc", "--format", "json", "-o", str(j), str(f)], check=True, capture_output=True)
        out = []
        for u in json.loads(j.read_text()).get("unconnected_items", []):
            ps = [(i["pos"]["x"], i["pos"]["y"]) for i in u["items"]]
            m_ = re.search(r"\[([^\]]+)\]", u["items"][0]["description"])
            if len(ps) == 2 and m_:
                out.append((m_.group(1), (min(ps[0][0], ps[1][0]), min(ps[0][1], ps[1][1]), max(ps[0][0], ps[1][0]), max(ps[0][1], ps[1][1]))))
        return out


def route_all(first, tag):
    global NETPADS                                     # pad positions per net, read before Freerouting re-imports the board
    NETPADS = {}
    for f_ in b.GetFootprints():
        for q in f_.Pads():
            NETPADS.setdefault(q.GetNetname(), []).append(pcbnew.VECTOR2I(q.GetPosition().x, q.GetPosition().y))
    freeroute(first)
    for k in range(8):                                 # Freerouting sometimes leaves a link or two: go again; from the
        b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())   # third try on, rip a small open net up first
        left = open_nets()
        print(f"{tag}: open nets after pass {k + 1}: {left or 'none'}", flush=True)
        if not left or left == ["AGND"]:               # AGND alone: the ground pours added next join it (check_pcb verifies)
            return
        if UPDATE and k == 1:                          # --update: the kept copper may be pushed aside after all
            for t in b.GetTracks():
                t.SetLocked(False)
            print(f"{tag}: kept copper unlocked so Freerouting may move it for {left}")
        if FROM and k + 1 >= int(os.environ.get("STOP_AT", 99)):   # leave what is still open to be closed by hand
            print(f"{tag}: stopping after pass {k + 1} with {left} open", flush=True)
            return
        if FROM:                                       # hand-placed trial: a corridor around the open link itself (not around
            ripped = set()                             # every pad of its net, which for a supply rail is the whole card)
            for n_, (x0_, y0_, x1_, y1_) in open_links():
                if n_ == "AGND":
                    continue
                w = 3 + 2 * k
                for t in list(b.GetTracks()):
                    bb = t.GetBoundingBox()
                    if t.Type() != pcbnew.PCB_VIA_T and keyof(t) in KEEP:
                        continue
                    if bb.GetRight() > mm(x0_ - w) and bb.GetLeft() < mm(x1_ + w) and bb.GetBottom() > mm(y0_ - w) and bb.GetTop() < mm(y1_ + w):
                        ripped.add(t.GetNetname()); b.Remove(t)
            print(f"{tag}: ripped up {3 + 2 * k} mm around the open link of {left}: {len(ripped)} nets to route again", flush=True)
        elif k >= 2:                                   # still open: rip up the copper in a corridor between
            ripped = set()                             # the open pads (4 mm each side), route those nets again
            for n_ in [x for x in left if x != "AGND"]:   # AGND reaches everywhere: never rip a corridor for it
                pp = NETPADS.get(n_, [])
                if len(pp) < 2:
                    continue
                w = mm(4 + 2 * (k - 2))
                x0_, x1_ = min(p_.x for p_ in pp) - w, max(p_.x for p_ in pp) + w
                y0_, y1_ = min(p_.y for p_ in pp) - w, max(p_.y for p_ in pp) + w
                for t in list(b.GetTracks()):
                    bb = t.GetBoundingBox()
                    if t.Type() != pcbnew.PCB_VIA_T and keyof(t) in KEEP:
                        continue
                    if bb.GetRight() > x0_ and bb.GetLeft() < x1_ and bb.GetBottom() > y0_ and bb.GetTop() < y1_:
                        ripped.add(t.GetNetname()); b.Remove(t)
            print(f"{tag}: ripped up a corridor for {left}: {len(ripped)} nets to route again")
        freeroute(60)
    sys.exit(f"{tag}: routing did not finish")


if "--plot-only" in sys.argv:                           # the placement plot and its checks only; no file of the board is touched
    if ONE_SIDE:
        silk()
    placement_plot()
    for d_, n, a, c in sorted(((math.hypot(a[0] - c[0], a[1] - c[1]), n, a, c) for n, a, c in ratsnest()), reverse=True)[:14]:
        print(f"  {d_:5.1f} mm  {n:14s} ({a[0]:.1f}, {a[1]:.1f}) - ({c[0]:.1f}, {c[1]:.1f})")
    sys.exit()
if "--title-only" in sys.argv:                          # the routed board on disk: (re)place only its title block
    bd = pcbnew.LoadBoard(str(PCB))
    bx = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for f_ in bd.GetFootprints():
        for q in f_.Pads():
            for l, cu in ((pcbnew.F_SilkS, pcbnew.F_Cu), (pcbnew.B_SilkS, pcbnew.B_Cu)):
                if not q.IsOnLayer(cu):
                    continue                           # an SMD pad on the other side does not stop silk here
                bb = q.GetBoundingBox(); bx[l].append([pcbnew.ToMM(bb.GetLeft()) - .3, pcbnew.ToMM(bb.GetTop()) - .3, pcbnew.ToMM(bb.GetRight()) + .3, pcbnew.ToMM(bb.GetBottom()) + .3])
        for it in list(f_.GraphicalItems()) + [f_.Reference()]:
            if it.GetLayer() in bx and (not isinstance(it, pcbnew.PCB_TEXT) or it.IsVisible()):
                bb = it.GetBoundingBox(); bx[it.GetLayer()].append([pcbnew.ToMM(bb.GetLeft()) - .15, pcbnew.ToMM(bb.GetTop()) - .15, pcbnew.ToMM(bb.GetRight()) + .15, pcbnew.ToMM(bb.GetBottom()) + .15])
    for it in bd.GetDrawings():
        if it.GetLayer() in bx and not is_title(it):
            bb = it.GetBoundingBox(); bx[it.GetLayer()].append([pcbnew.ToMM(bb.GetLeft()) - .15, pcbnew.ToMM(bb.GetTop()) - .15, pcbnew.ToMM(bb.GetRight()) + .15, pcbnew.ToMM(bb.GetBottom()) + .15])
    title_block(bd, bx)
    pro = PCB.with_suffix(".kicad_pro").read_bytes()
    pcbnew.SaveBoard(str(PCB), bd)
    PCB.with_suffix(".kicad_pro").write_bytes(pro)   # SaveBoard rewrites the project file: keep the generated rules
    STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
    sys.exit()
write_pro()
if WHICH == "control":
    LINKF.write_text(json.dumps({r: {q.GetNumber(): back(q.GetPosition()) for q in FP[r].Pads()} for r in ("J109", "J112")}, indent=1))
if ONE_SIDE and "--place-only" in sys.argv:
    silk()                                             # the unrouted trial board carries its texts, to be moved by hand
placement_plot()
if "--place-only" in sys.argv:
    save()
    sys.exit()
def carry_over():
    """--update: copy the tracks and vias of the board on disk that do not touch a changed part; returns the changed
    parts and the nets to route again"""
    old = pcbnew.LoadBoard(str(PCB))
    ofp = {f.GetReference(): f for f in old.GetFootprints()}
    sig = lambda f: (f.GetFPID().GetLibItemName().wx_str(), f.IsFlipped(), round(f.GetOrientationDegrees() % 360, 3),  # noqa: E731
                     round(pcbnew.ToMM(f.GetPosition().x), 3), round(pcbnew.ToMM(f.GetPosition().y), 3),
                     tuple(sorted((q.GetNumber(), q.GetNetname()) for q in f.Pads())))
    changed = {r for r, f in FP.items() if r not in ofp or sig(f) != sig(ofp[r])}
    gone = set(ofp) - set(FP)
    hot = {q.GetNetname() for r in changed for q in FP[r].Pads()} | \
          {q.GetNetname() for r in (changed | gone) if r in ofp for q in ofp[r].Pads()}
    hot.discard("")
    pads = [q for r in changed for q in FP[r].Pads()] + [q for r in (changed | gone) if r in ofp for q in ofp[r].Pads()]

    def touches(t):
        pts = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
        return any(q.HitTest(p_) for q in pads for p_ in pts)
    kept = dropped = 0
    for t in old.GetTracks():
        n_ = t.GetNetname()
        if n_ not in nets or (n_ in hot and n_ != "AGND") or (n_ == "AGND" and touches(t)) or not inside(t):
            if n_ in nets and not inside(t):
                hot.add(n_)                            # the outline moved: that copper goes, its net is routed again
            dropped += 1
            continue
        c = t.Duplicate(); c.SetNet(nets[n_]); c.SetLocked(True); b.Add(c); kept += 1
    # kept copper that now runs into a moved / new part: drop it too (its net is routed again)
    for _ in range(4):
        save()
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "d.json"
            subprocess.run([CLI, "pcb", "drc", "--format", "json", "-o", str(f), str(PCB)], check=True, capture_output=True)
            bad = {i["uuid"] for v in json.loads(f.read_text())["violations"]
                   if v["type"] in ("clearance", "shorting_items", "tracks_crossing", "hole_clearance", "copper_edge_clearance",
                                    "items_not_allowed") for i in v["items"]}
        hit = [t for t in b.GetTracks() if t.m_Uuid.AsString() in bad]
        if not hit:
            break
        for t in hit:
            hot.add(t.GetNetname()); b.Remove(t); kept -= 1; dropped += 1
    print(f"--update: changed parts {sorted(changed) or 'none'}, removed {sorted(gone) or 'none'}; "
          f"kept {kept} tracks/vias, ripped up {dropped}; nets to route: {sorted(hot)}")
    return changed, hot


if UPDATE:
    changed, hot = carry_over()
    bridge(changed)
    if WHICH == "vco":
        direct(hot)
else:
    bridge()
    if WHICH == "vco":
        direct()
edge_keepout()
route_all(150 if not UPDATE else 60, WHICH)
for t in b.GetTracks():
    t.SetLocked(False)                                 # locked only while Freerouting runs
for z in [z for z in b.Zones() if z.GetZoneName() == "edge"]:
    b.Remove(z)                                        # only needed while routing; the pours follow the 0.5 mm rule themselves
e = .55
BOX = [(X0 + e, Y0 + e), (X1 - e, Y0 + e), (X1 - e, Y1 - e), (X0 + e, Y1 - e)]
for l in CU:
    pour("AGND", l, BOX)
texts_from_board() if FROM else silk()
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
dangling()
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
if open_nets() == ["AGND"]:                            # pour patches that do not meet: stitch them
    stitch()
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
out = [f"{t.GetNetname()} {back(t.GetPosition())}" for t in b.GetTracks() if not inside(t)]
if out:
    sys.exit(f"copper outside the outline, not saved: {out[:6]}")
save()
thermals()
print("saved", PCB.name)
