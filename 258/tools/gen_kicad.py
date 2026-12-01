"""Draw the 258 schematic (KiCad 10) from docs/netlist.csv.

  kicad/258.kicad_sch   root: Eurorack power, +-10 V references, power LED, two sheet symbols
  kicad/osc1.kicad_sch  oscillator 1 (upper card, SAW), parts 1xx
  kicad/osc2.kicad_sch  oscillator 2 (lower card, SQUARE), parts 2xx
  kicad/258.kicad_sym   project symbols: SOT-23 BJTs (1=B 2=E 3=C), THAT340 (4 transistors + substrate), LM4040

Connectivity is by labels: every pin gets a short stub and its net label (local nets, sheet-local)
or a power symbol (AGND, +12V_F, -12V_F, +10VREF, -10VREF). Parts sit in function blocks that follow
B2580C. Values, part numbers and origin (1973/new) come from the netlist; tools/check_kicad.py proves
the schematic equals the netlist pin by pin.

Overwrites the files above. It refuses to run once a file was edited in KiCad (checksum in
kicad/.gen_kicad.sha256); after that, edit the schematic by hand and keep check_kicad.py passing.
Run with plain python3 (no KiCad python needed).
"""
import csv, hashlib, json, math, pathlib, re, sys, uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
K = ROOT / "kicad"
LIBS = pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols")
NET = {r["ref"]: r for r in csv.DictReader((ROOT / "docs/netlist.csv").open())}
NS = uuid.UUID("5f0b2580-1973-0903-8258-000000000258")
cnt = [0]


def uid(*k):
    if not k:
        cnt[0] += 1
        k = (cnt[0],)
    return str(uuid.uuid5(NS, "/".join(map(str, k))))


ROOTID = uid("root")
SHEETS = {1: uid("sheet", 1), 2: uid("sheet", 2)}
FILES = {0: "258.kicad_sch", 1: "osc1.kicad_sch", 2: "osc2.kicad_sch"}

# ---------------- s-expressions ----------------
def parse(t):
    st = [[]]
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', t):
        k = m[0]
        if k == "(":
            st.append([])
        elif k == ")":
            x = st.pop()
            st[-1].append(x)
        else:
            st[-1].append(k)
    return st[0][0]


def dump(x, d=1):
    if isinstance(x, str):
        return x
    if all(isinstance(i, str) for i in x):
        return "(" + " ".join(x) + ")"
    o = "(" + x[0]
    for i in x[1:]:
        o += (" " + i) if isinstance(i, str) else "\n" + "\t" * (d + 1) + dump(i, d + 1)
    return o + "\n" + "\t" * d + ")"


q = lambda s: '"' + str(s).replace('"', '\\"') + '"'  # noqa: E731
deep = lambda x: json.loads(json.dumps(x))  # noqa: E731
_lib = {}


def raw(lib, n):
    if lib not in _lib:
        _lib[lib] = {x[1].strip('"'): x for x in parse((LIBS / f"{lib}.kicad_sym").read_text())
                     if isinstance(x, list) and x[0] == "symbol"}
    return _lib[lib][n]


def flat(lib, n):
    """Library symbol with any 'extends' resolved; sub-symbols renamed to n."""
    s = raw(lib, n)
    e = next((x for x in s if isinstance(x, list) and x[0] == "extends"), None)
    if not e:
        return deep(s)
    pn = e[1].strip('"')
    par = flat(lib, pn)
    own = {p[1]: p for p in s if isinstance(p, list) and p[0] == "property"}
    out = []
    for x in par:
        if isinstance(x, list) and x[0] == "property":
            out.append(deep(own.get(x[1], x)))
            continue
        if isinstance(x, list) and x[0] == "symbol":
            x[1] = x[1].replace(f'"{pn}_', f'"{n}_')
        out.append(x)
    out[1] = q(n)
    return out


def subs(s):
    return [x for x in s if isinstance(x, list) and x[0] == "symbol"]


def setprop(s, name, val):
    for p in s:
        if isinstance(p, list) and p[0] == "property" and p[1] == q(name):
            p[2] = q(val)


def renumber(s, m):
    for u in subs(s):
        for p in u:
            if isinstance(p, list) and p[0] == "pin":
                for z in p:
                    if isinstance(z, list) and z[0] == "number" and z[1].strip('"') in m:
                        z[1] = q(m[z[1].strip('"')])


def rename(s, new):
    old = s[1].strip('"').split(":")[-1]
    s[1] = q(new)
    for u in subs(s):
        u[1] = u[1].replace(f'"{old}_', f'"{new}_')
    return s


# ---------------- project symbols ----------------
def bjt(kind):
    s = rename(flat("Device", f"Q_{kind}"), f"Q_{kind}_BEC")
    renumber(s, {"B": "1", "E": "2", "C": "3"})
    setprop(s, "Footprint", "Package_TO_SOT_SMD:SOT-23")
    setprop(s, "Description", f"{kind} BJT, SOT-23 pinout 1=B 2=E 3=C")
    return s


def that340():
    """THAT340 (SOIC-14): units 1/2 NPN, 3/4 PNP, 5 substrate. Pinout per THAT340 datasheet."""
    n, p = flat("Device", "Q_NPN"), flat("Device", "Q_PNP")
    hdr = [x for x in n if not (isinstance(x, list) and x[0] in ("symbol", "embedded_fonts"))]
    hdr[1] = q("THAT340")
    s = deep(hdr)
    setprop(s, "Reference", "IC")
    setprop(s, "Value", "THAT340")
    setprop(s, "Footprint", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm")
    setprop(s, "Datasheet", "https://thatcorp.com/datashts/THAT_300-Series_Datasheet.pdf")
    setprop(s, "Description", "THAT340 matched transistor array, 2 NPN + 2 PNP")
    units = {1: (n, {"C": "1", "B": "2", "E": "3"}), 2: (n, {"C": "14", "B": "13", "E": "12"}),
             3: (p, {"E": "5", "B": "6", "C": "7"}), 4: (p, {"E": "10", "B": "9", "C": "8"})}
    for k, (src, m) in units.items():
        body = [deep(x) for u in subs(src) for x in u[2:]]
        u = ["symbol", q(f"THAT340_{k}_1")] + body
        tmp = ["symbol", "x", u]
        renumber(tmp, m)
        s.append(u)
    pin = lambda num, x, a: parse(  # noqa: E731
        f'(pin passive line (at {x} 0 {a}) (length 2.54) (name "SUB" (effects (font (size 1.27 1.27)))) '
        f'(number "{num}" (effects (font (size 1.27 1.27)))))')
    rect = parse('(rectangle (start -2.54 1.27) (end 2.54 -1.27) (stroke (width 0.254) (type default)) (fill (type background)))')
    txt = parse('(text "SUB" (at 0 0 0) (effects (font (size 1 1))))')
    s.append(["symbol", q("THAT340_5_1"), rect, txt, pin("4", "-5.08", "0"), pin("11", "5.08", "180")])
    s.append(["embedded_fonts", "no"])
    for x in s:  # show pin numbers so the SOIC pins can be read off the sheet
        if isinstance(x, list) and x[0] == "pin_numbers":
            s.remove(x)
            break
    return s


def lm4040():
    s = rename(flat("Reference_Voltage", "LM4040DBZ-10"), "LM4040_SOT23")
    for u in subs(s):
        for p in u:
            if isinstance(p, list) and p[0] == "pin" and p[1] == "no_connect":
                p[1] = "passive"   # pin 3: datasheet allows tying it to pin 2 (anode)
                for z in p:          # library draws it on top of pin 2; move it below the body
                    if isinstance(z, list) and z[0] == "at":
                        z[1:] = ["0", "-3.81", "90"]
                    if isinstance(z, list) and z[0] == "length":
                        z[1] = "2.54"
                for z in p:
                    if isinstance(z, list) and z[0] == "name":
                        z[1] = q("A")
    setprop(s, "Description", "LM4040-10.0 shunt reference, SOT-23: 1=K 2=A 3=A (tied)")
    return s


PROJ = {"Q_NPN_BEC": bjt("NPN"), "Q_PNP_BEC": bjt("PNP"), "THAT340": that340(), "LM4040_SOT23": lm4040()}

USED, PINS = {}, {}


def use(lid):
    if lid in USED:
        return
    lib, n = lid.split(":")
    s = deep(PROJ[n]) if lib == "258" else flat(lib, n)
    s[1] = q(lid)
    USED[lid] = s
    PINS[lid] = {}
    for u in subs(s):
        unit = int(u[1].strip('"').rsplit("_", 2)[1])
        for p in u:
            if isinstance(p, list) and p[0] == "pin":
                g = {z[0]: z for z in p if isinstance(z, list)}
                PINS[lid][g["number"][1].strip('"')] = (unit, float(g["at"][1]), float(g["at"][2]), float(g["at"][3]))


# ---------------- drawing ----------------
n2 = lambda v: f"{round(v, 4):g}"  # noqa: E731
G = 1.27


def snap(v):
    return round(v / G) * G


def xf(px, py, rot):
    """library offset (y up) -> sheet offset (y down), rotated CCW by rot."""
    u, v = px, -py
    for _ in range(int(rot) // 90):
        u, v = v, -u
    return u, v


class Sheet:
    def __init__(self, idx):
        self.idx, self.body, self.wires = idx, [], set()
        self.path = f"/{ROOTID}" + (f"/{SHEETS[idx]}" if idx else "")

    def place(self, lid, ref, val, x, y, rot=0, unit=1, fp="", fields=None, rt=None, vt=None, hideval=False):
        use(lid)
        pw = ref.startswith("#")
        th = 90 if rot in (90, 270) else 0
        pr = USED[lid]

        def libpos(name):
            for p in pr:
                if isinstance(p, list) and p[0] == "property" and p[1] == q(name):
                    a = next(z for z in p if isinstance(z, list) and z[0] == "at")
                    j = [z for z in p if isinstance(z, list) and z[0] == "effects"]
                    js = next((w for e in j for w in e if isinstance(w, list) and w[0] == "justify"), None)
                    return float(a[1]), float(a[2]), (" ".join(js[1:]) if js else "")
            return 0, 0, ""

        def prop(name, v, o, hide):
            if o is None:
                lx, ly, js = libpos(name)
                dx, dy = xf(lx, ly, rot)
                o = (dx, dy, js if rot == 0 else "")
            j = f" (justify {o[2]})" if len(o) > 2 and o[2] else ""
            return (f'\t\t(property {q(name)} {q(v)} (at {n2(x + o[0])} {n2(y + o[1])} {0 if rot == 0 else th}) '
                    f'(effects (font (size 1.27 1.27)){j}' + (" (hide yes)" if hide else "") + "))")

        onb = "no" if pw else "yes"
        L = [f'\t(symbol (lib_id {q(lid)}) (at {n2(x)} {n2(y)} {rot}) (unit {unit}) (exclude_from_sim no) '
             f'(in_bom {onb}) (on_board {onb}) (dnp no) (uuid "{uid("s", self.idx, ref, unit)}")']
        L.append(prop("Reference", ref, rt, pw))
        L.append(prop("Value", val, vt, hideval))
        L.append(prop("Footprint", fp, (0, 0), True))
        L.append(prop("Datasheet", "", (0, 0), True))
        for k, v in (fields or {}).items():
            L.append(prop(k, v, (0, 0), True))
        for k, (u, *_r) in PINS[lid].items():
            if u in (0, unit):
                L.append(f'\t\t(pin {q(k)} (uuid "{uid("p", self.idx, ref, unit, k)}"))')
        L.append(f'\t\t(instances (project "258" (path "{self.path}" (reference {q(ref)}) (unit {unit}))))\n\t)')
        self.body.append("\n".join(L))
        out = {}
        for k, (u, a, b, ang) in PINS[lid].items():
            if u in (0, unit):
                dx, dy = xf(a, b, rot)
                ox, oy = xf(math.cos(math.radians(ang + 180)), math.sin(math.radians(ang + 180)), rot)
                out[k] = ((round(x + dx, 4), round(y + dy, 4)), (round(ox), round(oy)))
        return out

    def wire(self, a, b):
        a, b = tuple(round(v, 4) for v in a), tuple(round(v, 4) for v in b)
        if a != b:
            self.wires.add((a, b))

    def label(self, t, x, y, d):
        ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
        js = "left" if ang in (0, 90) else "right"
        self.body.append(f'\t(label {q(t)} (at {n2(x)} {n2(y)} {ang}) (effects (font (size 1.27 1.27)) '
                         f'(justify {js} bottom)) (uuid "{uid()}"))')

    def text(self, t, x, y, s=1.27, b=False):
        self.body.append(f'\t(text {q(t)} (exclude_from_sim no) (at {n2(x)} {n2(y)} 0) (effects (font (size {s} {s})'
                         f'{" (bold yes)" if b else ""}) (justify left bottom)) (uuid "{uid()}"))')

    def box(self, x, y, X, Y):
        self.body.append(f'\t(rectangle (start {n2(x)} {n2(y)}) (end {n2(X)} {n2(Y)}) (stroke (width 0) (type dash)) '
                         f'(fill (type none)) (uuid "{uid()}"))')

    def junctions(self):
        pts = {}
        for a, b in self.wires:
            for p in (a, b):
                pts[p] = pts.get(p, 0) + 1
        for p, c in pts.items():
            if c >= 3:
                self.body.append(f'\t(junction (at {n2(p[0])} {n2(p[1])}) (diameter 0) (color 0 0 0 0) (uuid "{uid()}"))')
        for a, b in sorted(self.wires):
            self.body.append(f'\t(wire (pts (xy {n2(a[0])} {n2(a[1])}) (xy {n2(b[0])} {n2(b[1])})) '
                             f'(stroke (width 0) (type default)) (uuid "{uid()}"))')


POWER = {"AGND": "power:GNDA", "+12V_F": "power:+12V", "-12V_F": "power:-12V"}   # the only nets that cross sheets
npw = [0]


def power(sh, net, x, y, d, flag=False):
    """power symbol whose body points along d (sheet direction) from (x, y)."""
    npw[0] += 1
    lid = "power:PWR_FLAG" if flag else POWER[net]
    use(lid)
    a = next(iter(PINS[lid].values()))[3]                 # pin angle = body direction (library, y up)
    want = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
    rot = int((want - a) % 360)
    ref = f"#FLG{npw[0]:03d}" if flag else f"#PWR{npw[0]:03d}"
    # field justification is in the symbol frame, so a sideways symbol needs the mirrored word
    js = "right" if a == 270 else "left"    # found by rendering all four cases (KiCad 10)
    far = {0: (3.2, 0, js), 90: (0, -3.81, ""), 180: (-3.2, 0, js), 270: (0, 3.81, "")}[want]
    sh.place(lid, ref, "PWR_FLAG" if flag else net, x, y, rot, vt=(far[0], far[1], far[2]), hideval=flag)


# footprints by netlist package
FP = {"0805R": "Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder",
      "1206R": "Resistor_SMD:R_1206_3216Metric_Pad1.30x1.75mm_HandSolder",
      "0603R": "Resistor_SMD:R_0603_1608Metric_Pad0.98x0.95mm_HandSolder",
      "0805C": "Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder",
      "1206C": "Capacitor_SMD:C_1206_3216Metric_Pad1.33x1.80mm_HandSolder",
      "D5": "Capacitor_SMD:CP_Elec_5x5.4",
      "SOD-123": "Diode_SMD:D_SOD-123", "SOD-323": "Diode_SMD:D_SOD-323_HandSoldering",
      "0805D": "LED_SMD:LED_0805_2012Metric_Pad1.15x1.40mm_HandSolder",
      "SOT-23": "Package_TO_SOT_SMD:SOT-23", "SOIC-8": "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
      "SOIC-14": "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
      "Thonkiconn": "Connector_Audio:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles",
      "Bourns 3224W": "Potentiometer_SMD:Potentiometer_Bourns_3224W_Vertical",
      "Alpha 9mm vertical": "Potentiometer_THT:Potentiometer_Alpha_RD901F-40-00D_Single_Vertical",
      "2.54 mm header": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
      "2x5 2.54 mm shrouded": "Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical",
      "film 5 mm": "Capacitor_THT:C_Rect_L7.2mm_W11.0mm_P5.00mm_FKS2_FKP2_MKS2_MKP2",
      "2x6 2.54 mm socket": "Connector_PinSocket_2.54mm:PinSocket_2x06_P2.54mm_Vertical",
      "2x6 2.54 mm header": "Connector_PinHeader_2.54mm:PinHeader_2x06_P2.54mm_Vertical"}


def symbol_for(ref):
    r = NET[ref]
    c = re.match(r"[A-Z]+", ref)[0]
    pk, part = r["package"], r["part"]
    if c == "R" and "PTC" in part:
        return "Device:Thermistor_PTC", 90, FP["0603R"]
    if c == "R" and pk in ("Bourns 3224W",):
        return "Device:R_Potentiometer_Trim", 0, FP[pk]
    if c in ("R", "RV") and pk == "Alpha 9mm vertical":
        return "Device:R_Potentiometer", 0, FP[pk]
    if c == "R":
        return "Device:R", 90, FP[pk + "R"]
    if c == "C":
        if pk == "D5":
            return "Device:C_Polarized", 90, FP["D5"]
        if pk in FP:
            return "Device:C", 90, FP[pk]
        return "Device:C", 90, FP[pk + "C"]
    if c == "D":
        if r["value"] == "LED":
            return "Device:LED", 0, FP["0805D"]
        if "5233" in r["value"]:
            return "Device:D_Zener", 0, FP[pk]
        if "5819" in r["value"]:
            return "Device:D_Schottky", 0, FP[pk]
        return "Device:D", 0, FP[pk]
    if c == "Q":
        v = r["value"]
        if v.startswith("BC857"):
            return "258:Q_PNP_BEC", 0, FP[pk]
        if v.startswith("BC847"):
            return "258:Q_NPN_BEC", 0, FP[pk]
        return "Device:Q_NJFET_DSG", 0, FP[pk]
    if c == "IC":
        if r["value"].startswith("THAT340"):
            return "258:THAT340", 0, FP[pk]
        return "Amplifier_Operational:TL072", 0, FP[pk]
    if c == "U":
        return "258:LM4040_SOT23", 0, FP[pk]
    if c == "J" and pk.startswith("2x5"):
        return "Connector_Generic:Conn_02x05_Odd_Even", 0, FP[pk]
    if c == "J" and pk.startswith("2x6"):
        return "Connector_Generic:Conn_02x06_Odd_Even", 0, FP[pk]
    if c == "J":
        return "Connector_Audio:AudioJack2_SwitchT", 0, FP[pk]
    if c == "JP":
        return "Jumper:Jumper_3_Open", 0, FP[pk]
    raise KeyError(ref)


def pinnets(ref):
    return dict(kv.split("=") for kv in NET[ref]["pins"].split())


def local(net, cellno):
    pre = f"O{cellno}_"
    return net[len(pre):] if cellno and net.startswith(pre) else net


STUB = 2.54


def put(sh, ref, x, y, unit=1, cellno=0):
    """place ref (one unit) at x, y; stub + label / power symbol on every pin of that unit."""
    lid, rot, fp = symbol_for(ref)
    r = NET[ref]
    fields = {"Part": r["part"], "Package": r["package"], "Origin": r["tag"], "Note": r["note"]}
    two = lid in ("Device:R", "Device:C", "Device:C_Polarized", "Device:Thermistor_PTC") or lid.startswith("Device:D") or lid == "Device:LED"
    kw = {}
    if two:
        kw = dict(rt=(0, -2.54 if rot == 90 else -2.54), vt=(0, 2.54))
        if rot == 0:   # diodes: horizontal by default; text above/below
            kw = dict(rt=(0, -2.54), vt=(0, 2.54))
    if two:   # keep a power symbol on the right: left-pointing ones collide with the next slot
        nn = pinnets(ref)
        if nn.get("1") in POWER and nn.get("2") not in POWER:
            rot = (rot + 180) % 360
    val = r["value"]
    if r["package"] == "Thonkiconn":
        kw = dict(rt=(-1.27, -5.08, ""), vt=(-1.27, 5.08, ""))
        sh.text(r["note"].split(" (")[0], x - 6.35, y + 8.89, 1.27)       # panel function
    if "Potentiometer" in lid:
        kw = dict(rt=(-2.54, -1.27, "right"), vt=(-2.54, 1.27, "right"))
    if r["package"].startswith("2x5"):
        val = "Eurorack 2x5"
    P = sh.place(lid, ref, val, x, y, rot, unit, fp, fields, **kw)
    nets = pinnets(ref)
    for pin, ((px, py), d) in P.items():
        net = nets.get(pin)
        if net is None:            # unused pin (output jack switch): no-connect flag
            sh.body.append(f'\t(no_connect (at {n2(px)} {n2(py)}) (uuid "{uid()}"))')
            continue
        ex, ey = px + d[0] * STUB, py + d[1] * STUB
        sh.wire((px, py), (ex, ey))
        if net in POWER:
            power(sh, net, ex, ey, d)
        else:
            sh.label(local(net, cellno), ex, ey, d)
    return P


SLOT = {"two": (27.94, 10.16), "q": (27.94, 22.86), "that": (35.56, 22.86), "pot": (25.4, 22.86), "op": (33.02, 22.86),
        "opp": (20.32, 22.86), "jack": (25.4, 20.32), "jp": (27.94, 17.78), "sub": (25.4, 12.7),
        "j301": (35.56, 22.86), "ref": (35.56, 15.24), "b2b": (40.64, 25.4)}


def kind(ref, unit):
    lid, rot, _ = symbol_for(ref)
    if lid == "258:THAT340":
        return "sub" if unit == 5 else "that"
    if lid.startswith("Amplifier"):
        return "opp" if unit == 3 else "op"
    if "Q_" in lid:
        return "q"
    if "Potentiometer" in lid:
        return "pot"
    if "AudioJack" in lid:
        return "jack"
    if "Jumper" in lid:
        return "jp"
    if lid.startswith("Connector_Generic:Conn_02x06"):
        return "b2b"
    if lid.startswith("Connector_Generic"):
        return "j301"
    if "LM4040" in lid:
        return "ref"
    return "two"


def bbox(ref, unit):
    """pin bounding box (sheet coords about the origin) of one unit, stubs included."""
    lid, rot, _ = symbol_for(ref)
    use(lid)
    xs, ys = [], []
    for k, (u, a, b, ang) in PINS[lid].items():
        if u in (0, unit):
            dx, dy = xf(a, b, rot)
            xs.append(dx)
            ys.append(dy)
    return min(xs), max(xs), min(ys), max(ys)


def block(sh, title, x0, y0, w, items, cellno=0, prefix="", wide=1.0):
    """flow-lay items (ref or 'ref:unit') in rows inside width w; returns bottom y."""
    sh.text(title, x0 + 1.27, y0 + 3.81, 1.8, True)
    x, y, rowh = x0, y0 + 6.35, 0
    for it in items:
        if it == "|":          # forced new row
            x, y, rowh = x0, y + rowh, 0
            continue
        ref, _, unit = it.partition(":")
        ref = prefix + ref if prefix and re.match(r"[A-Z]+\d", ref) and not ref.startswith(("J3", "U3")) else ref
        unit = int(unit or 1)
        sw, shh = SLOT[kind(ref, unit)]
        sw *= wide
        if x + sw > x0 + w + 0.01:
            x, y, rowh = x0, y + rowh, 0
        a, b, c, d = bbox(ref, unit)
        cx = snap(x + sw / 2 - (a + b) / 2)
        cy = snap(y + shh / 2 - (c + d) / 2)
        put(sh, ref, cx, cy, unit, cellno)
        x += sw
        rowh = max(rowh, shh)
    bottom = y + rowh + 1.27
    print(f"  {title[:40]:40s} x {x0:6.1f}..{x0 + w:6.1f}  y {y0:6.1f}..{bottom:6.1f}")
    sh.box(x0 - 1.27, y0, x0 + w + 1.27, bottom)
    return bottom


def cellref(r, n):
    """B2580C designator -> cell designator (R34 -> R134, R20B -> R120B, IC4 -> IC104)."""
    m = re.match(r"([A-Z]+)(\d+)(.*)$", r)
    return f"{m[1]}{100 * n + int(m[2])}{m[3]}"


def draw_cell(n):
    sh = Sheet(n)
    c = lambda *rs: [(cellref(r.split(":")[0], n) + (":" + r.split(":")[1] if ":" in r else "")) if r != "|" else r for r in rs]  # noqa: E731
    shape = "SAW" if n == 1 else "SQUARE"
    X = [12.7, 148.59, 284.48]
    W = 119.38
    yA = block(sh, "CV INPUTS AND SUMMING (IC1 inverter, IC2 summer)", X[0], 20.32, W,
               c("J1", "J3", "J5", "|", "RV1", "RV2", "RV3", "RV4", "R10", "R70", "|", "IC1:1", "IC1:2",
                 "R1", "R2", "R3", "R4", "R9", "R11", "R12", "R13", "R14", "R15", "R69"), n)
    yB = block(sh, "EXPO CONVERTER (THAT340 NPN pair) AND HF COMPENSATION", X[0], yA + 5.08, W,
               c("IC3:1", "IC3:2", "R19", "|", "R17", "R18", "R68", "C11"), n)
    yC = block(sh, "REFERENCE CURRENT AND LINEAR FM", X[0], yB + 5.08, W,
               c("Q1", "Q12", "J2", "RV6", "|", "R21", "C12", "D1", "R20B", "R20", "C1", "R16"), n)
    yD = block(sh, "TRIANGLE CORE (Q2/Q3 steering, THAT340 PNP mirror, C3)", X[1], 20.32, W,
               c("IC3:3", "IC3:4", "Q2", "Q3", "Q5", "Q6", "IC3:5", "|",
                 "C3", "R26", "C2", "R25", "R28", "R24", "R23", "R29", "R30", "R31", "R32", "R33"), n)
    yE = block(sh, "COMPARATOR (thresholds +1.96 / -2.09 V at node H)", X[1], yD + 5.08, W,
               c("Q7", "Q8", "Q9", "|", "R35", "R36", "R27", "R38", "R39"), n)
    yF = block(sh, "SINE SHAPER (Q10 JFET)", X[1], yE + 5.08, W,
               c("Q10", "|", "R56", "R57", "R54", "R55", "D2", "D3"), n)
    yG = block(sh, f"WAVE SHAPER (IC4, Q11 VCR)  jumpers: {shape}", X[2], 20.32, W + 2.54 * 1,
               c("IC4:1", "Q11", "R45", "R50", "JP1", "JP2", "J4", "|",
                 "R34", "R40", "R41", "R42", "R43", "R44", "R46", "R52", "R51", "R5", "R47", "R48"), n)
    yH = block(sh, f"OUTPUT MIXER (IC5)  jumper: {shape}", X[2], yG + 5.08, W + 2.54 * 1,
               c("IC4:2", "JP3", "J6", "J7", "J8", "|", "R59", "R60", "R61", "R62", "R63", "C4",
                 "R58", "R71", "R53", "R65"), n)
    yI = block(sh, "LOCAL SUPPLY (B2580C R66 / R67 / C5) AND DECOUPLING", X[1], yF + 5.08, W,
               c("IC1:3", "IC4:3", "|", "R66", "R67", "C5", "C6", "C7", "C8", "C9", "C10"), n)
    yJ = block(sh, "LINK: control board sockets J9 / J12 = VCO card headers J10 / J13", X[2], yH + 5.08, W + 2.54,
               c("J9", "J10", "J12", "J13"), n, wide=.72)
    yL = block(sh, "+-10 V REFERENCES (FREQ, FINE, offset)", X[0], yC + 5.08, W,
               c("U1", "U2", "|", "R74", "R75", "C15", "C16"), n, wide=1.3)
    # PWR_FLAGs: the local rails are fed through R66/R67 (passive); drawn beside the op-amp supply units
    yf = yF + 5.08 + 10.16
    for i, net in enumerate(("VP_L", "VN_L")):
        x = X[1] + 55.88 + 27.94 * i
        sh.wire((x, yf + 5.08), (x + 5.08, yf + 5.08))
        power(sh, None, x, yf + 5.08, (0, -1), flag=True)
        sh.label(net, x + 5.08, yf + 5.08, (1, 0))
    sh.text("Power flags: local rails", X[1] + 55.88, yf - 1.27, 1.27)
    notes = [f"Oscillator {n}, {'upper card, SAW' if n == 1 else 'lower card, SQUARE'}. After Buchla B2580C (1973-09-03).",
             f"Designators = B2580C + {100 * n}. Connected by sheet-local labels and power symbols.",
             "Value, Part, Origin (1973 / new) and Note fields come from docs/netlist.csv.",
             "Starred parts (B2580C table), all fitted, JP1-JP3 select:",
             "  SAW = R34, R44, R58     SQUARE = R40, R43, R71 (square value of R58)",
             "Keep the PTC R18 in thermal contact with the THAT340 (IC3). C3: C0G 1 %."]
    y = yL + 6.35
    for i, t in enumerate(notes):
        sh.text(t, X[0], y + 4.45 * i, 1.4)
    return sh, max(yJ, yI, y + 18)


def draw_root():
    sh = Sheet(0)
    yJ = block(sh, "EURORACK POWER (control board; pin 1 = -12 V, red stripe)", 12.7, 20.32, 132.08,
               ["J301", "|", "D301", "D302", "R301", "R302", "C301", "C302"], wide=1.45)
    yL = block(sh, "POWER LED (control board)", 12.7, yJ + 5.08, 132.08, ["R305", "D303"], wide=1.45)
    y = yL + 7.62
    sh.text("Power flags", 12.7, y, 1.27)
    for i, net in enumerate(("AGND", "+12V_F", "-12V_F")):
        x = 15.24 + 20.32 * i
        sh.wire((x, y + 7.62), (x + 5.08, y + 7.62))
        power(sh, None, x, y + 7.62, (0, -1), flag=True)
        power(sh, net, x + 5.08, y + 7.62, (0, 1) if net == "AGND" else (0, -1) if net[0] == "+" else (0, 1))
    for n in (1, 2):
        x, yy, w, h = 152.4, 30.48 + 55.88 * (n - 1), 76.2, 38.1
        sh.body.append(
            f'\t(sheet (at {n2(x)} {n2(yy)}) (size {n2(w)} {n2(h)}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
            f'\t\t(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid "{SHEETS[n]}")\n'
            f'\t\t(property "Sheetname" "OSC{n}" (at {n2(x)} {n2(yy - 0.71)} 0) (effects (font (size 1.27 1.27)) (justify left bottom)))\n'
            f'\t\t(property "Sheetfile" "{FILES[n]}" (at {n2(x)} {n2(yy + h + 0.59)} 0) (effects (font (size 1.27 1.27)) (justify left top)))\n'
            f'\t\t(instances (project "258" (path "/{ROOTID}" (page "{n + 1}"))))\n\t)')
        sh.text(f"Oscillator {n}: {'upper card, SAW (top row of the panel)' if n == 1 else 'lower card, SQUARE'}",
                x + 2.54, yy + 8.89, 1.5)
        sh.text("One VCO card and its half of the control board. Shares only AGND and the filtered +-12 V.", x + 2.54, yy + 15.24, 1.27)
    for i, t in enumerate(["258 Dual Oscillator, Eurorack 3U 16 HP. After Buchla B2580C (1973-09-03).",
                           "Three boards: one control board (jacks, pots, LED) and two identical VCO cards (SPEC 8).",
                           "Every part carries an Origin field: 1973 (on B2580C) or new (this rebuild). See docs/SPEC.md.",
                           "AGND is the only ground; the header ground pins go straight to it.",
                           "Schematic generated by tools/gen_kicad.py from docs/netlist.csv; checked by tools/check_kicad.py."]):
        sh.text(t, 152.4, 160.02 + 5.08 * i, 1.4)
    return sh


def write_sheet(sh, path, title, comment, page_uuid):
    sh.junctions()
    out = (f'(kicad_sch\n\t(version 20250114)\n\t(generator "gen_kicad")\n\t(generator_version "1.0")\n'
           f'\t(uuid "{page_uuid}")\n\t(paper "A2")\n'
           f'\t(title_block (title {q(title)}) (date "2026-11-29") (rev "0.1") '
           f'(company "Buchla Historic (Eurorack 3U)") (comment 1 {q(comment)}))\n\t(lib_symbols\n')
    out += "\n".join("\t\t" + dump(USED[k], 2) for k in sorted(USED)) + "\n\t)\n" + "\n".join(sh.body)
    if path.name == FILES[0]:
        out += '\n\t(sheet_instances (path "/" (page "1")))'
    out += "\n\t(embedded_fonts no)\n)\n"
    return out


def main():
    K.mkdir(exist_ok=True)
    shafile = K / ".gen_kicad.sha256"
    old = json.loads(shafile.read_text()) if shafile.exists() else {}
    for f in list(FILES.values()) + ["258.kicad_sym"]:
        p = K / f
        if p.exists() and old.get(f) != hashlib.sha256(p.read_bytes()).hexdigest() and "--force" not in sys.argv:
            sys.exit(f"refusing: {p} was edited after generation (hand edits win; see the docstring)")
    sheets = {1: draw_cell(1)[0], 2: draw_cell(2)[0], 0: draw_root()}
    texts = {}
    for n, sh in sheets.items():
        # every sheet embeds the symbols it uses; USED is shared, harmless (KiCad keeps only used ones)
        title = "258 Dual Oscillator" if n == 0 else f"258 Oscillator {n}"
        texts[FILES[n]] = write_sheet(sh, K / FILES[n], title, "After Buchla B2580C, 1973-09-03",
                                      ROOTID if n == 0 else uid("page", n))
    lib = "(kicad_symbol_lib\n\t(version 20241209)\n\t(generator \"gen_kicad\")\n\t(generator_version \"1.0\")\n"
    lib += "\n".join("\t" + dump(rename(deep(PROJ[k]), k), 1) for k in PROJ) + "\n)\n"
    texts["258.kicad_sym"] = lib
    new = {}
    for f, t in texts.items():
        (K / f).write_text(t)
        new[f] = hashlib.sha256(t.encode()).hexdigest()
    shafile.write_text(json.dumps(new, indent=1) + "\n")
    pro = K / "258.kicad_pro"
    if not pro.exists():
        pro.write_text(json.dumps({"meta": {"filename": "258.kicad_pro", "version": 3},
                                   "sheets": [[ROOTID, "Root"], [SHEETS[1], "OSC1"], [SHEETS[2], "OSC2"]]}, indent=2))
    (K / "sym-lib-table").write_text('(sym_lib_table\n  (version 7)\n  (lib (name "258")(type "KiCad")'
                                     '(uri "${KIPRJMOD}/258.kicad_sym")(options "")(descr "258 project symbols"))\n)\n')
    print("wrote", ", ".join(texts), "->", K)


if __name__ == "__main__":
    main()
