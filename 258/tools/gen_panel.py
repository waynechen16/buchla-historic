"""258 panel, 16 HP Eurorack, after the 4U 258 front panel (modularsynthesis.com, 258_front.jpg / 258_v1m.jpg;
artwork (labels, symbols, arrow, signs) and x positions measured from 258_front.jpg; rows re-spaced vertically to keep
parts out of the rail zone. No FINE or 1V/OCT legend: the original has none).

Writes panel/258_panel.svg (print + holes), 258_drill.svg, 258_review.svg, 258_panel_ink.json (for a later PCB
panel). mm, origin top-left. Text is converted to outlines (needs fontTools, macOS system fonts).
Exit status 1 if the mechanical check finds an overlap.
Run: python3 -I 258/tools/gen_panel.py
"""
import json, math, pathlib, shutil, subprocess, sys, tempfile
from fontTools.ttLib import TTFont, TTCollection
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.basePen import BasePen


class Flat(BasePen):
    """glyph outline -> closed polylines (curves cut into 8 pieces), for the PCB panel"""
    def __init__(s, gs, out):
        super().__init__(gs)
        s.out, s.c = out, None

    def _moveTo(s, p):
        s.c = [p]
        s.out.append(s.c)

    def _lineTo(s, p):
        s.c.append(p)

    def _curveToOne(s, a, b, c):
        p0 = s.c[-1]
        s.c += [tuple((1 - t) ** 3 * p0[i] + 3 * (1 - t) ** 2 * t * a[i] + 3 * (1 - t) * t * t * b[i] + t ** 3 * c[i]
                      for i in (0, 1)) for t in (k / 8 for k in range(1, 9))]

    def _qCurveToOne(s, a, b):
        p0 = s.c[-1]
        s.c += [tuple((1 - t) ** 2 * p0[i] + 2 * (1 - t) * t * a[i] + t * t * b[i] for i in (0, 1))
                for t in (k / 8 for k in range(1, 9))]

    def _closePath(s):
        s.c = None


INKPOLY = []
W, H = 80.90, 128.5
CX = W / 2
BOARD = (10.0, 118.8)                         # parts behind the panel stay between the rails
SCREW = [(x, y) for x in (7.5, 7.5 + 13 * 5.08) for y in (3, 125.5)]
RACK = (5.6, 3.2)
# ---- one oscillator; osc 2 = osc 1 + DY ----
DY = 57.0
XJ = [11.3, 22.1, 32.4, 42.9]                 # CV1, FM, CV2, WAVE SHAPE jacks (= the knob below each)
XO = [53.6, 63.9, 74.2]                        # OUTPUT 1-3
Y_J = 17.0                                     # jack row
Y_U, Y_L = 34.3, 52.3                          # FM / WAVE SHAPE knobs, CV attenuverters
FREQ = (64.4, 49.6)
FINE = (63.9, 30.2)
VOCT = (7.0, 38.5)                             # grey jack (MEMS position; 1 V/oct here)
LED = (77.5, 109.25)                           # power LED light pipe: the series spot (right edge above the bottom rail, 2026-12-04; was (7.1, 27.0))
R_LED = 1.0                                    # its hole: 2.0 mm (2026-12-02; was 1.0 mm)
R_KNOB, R_FREQ, R_FINE = 7.5, 11.5, 3.5       # cap radii: 15 mm, 23 mm, 7 mm
R_JACK, R_POT = 3.1, 3.6                       # panel holes: jack 6.2, 9 mm pot bushing 7.2
RULE_J = 22.8                                  # rule under the jack row


def osc(k):
    d = DY * k
    j = [("CV1", XJ[0], Y_J + d), ("FM", XJ[1], Y_J + d), ("CV2", XJ[2], Y_J + d), ("SHAPE", XJ[3], Y_J + d)]
    j += [(f"OUT{i + 1}", x, Y_J + d) for i, x in enumerate(XO)] + [("VOCT", VOCT[0], VOCT[1] + d)]
    p = [("FM", XJ[1], Y_U + d, R_KNOB), ("SHAPE", XJ[3], Y_U + d, R_KNOB), ("CV1", XJ[0], Y_L + d, R_KNOB),
         ("CV2", XJ[2], Y_L + d, R_KNOB), ("FREQ", FREQ[0], FREQ[1] + d, R_FREQ), ("FINE", FINE[0], FINE[1] + d, R_FINE)]
    return j, p


JACKS, POTS = [], []
for k in (0, 1):
    j, p = osc(k)
    JACKS += [(f"{n}.{k + 1}", x, y) for n, x, y in j]
    POTS += [(f"{n}.{k + 1}", x, y, r) for n, x, y, r in p]
RULES = [6.0, RULE_J, 6.0 + DY + 1.5, RULE_J + DY, 121.6]

# ---- mechanical check: real courtyards (KiCad footprints) about the panel hole centre ----
JB = (-5.0, -6.5, 5.0, 7.9)        # PJ398SM, thread at S + 6.48, placed with the S/T pins below (long side down)
PB = (-6.41, -5.1, 6.41, 8.65)     # Alpha RD901F 9 mm, pins down
B = [(n, x + JB[0], y + JB[1], x + JB[2], y + JB[3]) for n, x, y in JACKS]
B += [(n, x + PB[0], y + PB[1], x + PB[2], y + PB[3]) for n, x, y, _ in POTS]
err = []
for i, a in enumerate(B):
    if a[1] < 1.5 or a[3] > W - 1.5 or a[2] < BOARD[0] or a[4] > BOARD[1]:
        err.append(f"{a[0]} body outside the board zone {a[1:]}")
    for b in B[i + 1:]:
        if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
            err.append(f"body {a[0]} x {b[0]}")
caps = [(n, x, y, r) for n, x, y, r in POTS] + [(n, x, y, 4.0) for n, x, y in JACKS]     # jack nut ~8 mm
for i, (n, x, y, r) in enumerate(caps):
    for m, u, v, s in caps[i + 1:]:
        g = math.hypot(x - u, y - v) - r - s
        if g < 0.8:
            err.append(f"front {n} x {m} gap {g:.2f}")
    if x - r < 0.8 or x + r > W - 0.8:
        err.append(f"front {n} off the panel edge")
print("mechanical:", "; ".join(err) if err else "no overlaps (bodies, caps, nuts, edges)")

# ---- outlined text ----
SF = "/System/Library/Fonts/Supplemental/"
DIN = TTFont(SF + "DIN Condensed Bold.ttf")
FUT = TTCollection(SF + "Futura.ttc").fonts[0]
INK, AL = "#0e4eab", "#d9d7d1"                # ink sampled from the photo


def text(s, cx, base, cap, width=None, font=DIN, skew=math.tan(math.radians(12)), bold=.1, fill=INK, hs=1.13):
    gs, cm = font.getGlyphSet(), font.getBestCmap()
    gl = [cm[ord(c)] for c in s]
    bp = BoundsPen(gs)
    gs[cm[ord("H")]].draw(bp)
    k = cap / bp.bounds[3]

    def bb(g):
        p = BoundsPen(gs)
        gs[g].draw(p)
        return p.bounds or (0, 0, 0, 0)
    q = k * hs
    adv = [gs[g].width * q for g in gl]
    lsb = bb(gl[0])[0] * q
    rsb = adv[-1] - bb(gl[-1])[2] * q
    nat = sum(adv) - lsb - rsb
    tr = (width - nat) / (len(s) - 1) if width and len(s) > 1 else 0
    w = width if width and len(s) > 1 else nat
    x = cx - w / 2 - lsb - skew * cap / 2
    d = []
    for g, a in zip(gl, adv):
        sp = SVGPathPen(gs, ntos=lambda v: f"{v:.3f}")
        gs[g].draw(TransformPen(sp, (q, 0, skew * k, -k, x, base)))
        d.append(sp.getCommands())
        cs = []
        gs[g].draw(TransformPen(Flat(gs, cs), (q, 0, skew * k, -k, x, base)))
        INKPOLY.append((bold, [[(round(u, 4), round(v, 4)) for u, v in c] for c in cs if len(c) > 2]))
        x += a + tr
    st = f' stroke="{fill}" stroke-width="{bold}" stroke-linejoin="round"' if bold else ""
    return f'<path d="{" ".join(d)}" fill="{fill}"{st}/>'


def T(x, y, s, z, fill="#1b4f8a", a="middle"):
    return f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica" font-size="{z}" fill="{fill}" text-anchor="{a}">{s}</text>'


def L(x1, y1, x2, y2, c=INK, w=.5, d=""):
    return (f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" stroke-width="{w}"'
            + (f' stroke-dasharray="{d}"' if d else "") + ' stroke-linecap="round"/>')


def C(x, y, r, f="none", s="none", w=.3):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{w}"/>'


def R(x, y, w, h, r=0, f="none", s="none", sw=.3):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'


def P(d, c=INK, w=.45, f="none"):
    return f'<path d="{d}" fill="{f}" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'


LINES, SHAPES, FILLS = [], [], []            # straight ink lines, stroked paths, filled polygons (also for the PCB panel)


def line(x1, y1, x2, y2, w=.5):
    LINES.append((x1, y1, x2, y2, w))
    return L(x1, y1, x2, y2, w=w)


def path(d, w=.45):
    SHAPES.append((d, w))
    return P(d, w=w)


def sign(x, y, plus):
    """circled minus / plus under an attenuverter"""
    r, b = 1.3, .8                            # photo: ring 3.0 mm over the stroke, heavy bars
    o = [f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="none" stroke="{INK}" stroke-width=".42"/>',
         L(x - b, y, x + b, y, w=.45)]
    SHAPES.append((f"M{x - r:.2f} {y:.2f} a{r} {r} 0 1 0 {2 * r} 0 a{r} {r} 0 1 0 {-2 * r} 0", .42))
    LINES.append((x - b, y, x + b, y, .45))
    if plus:
        o.append(L(x, y - b, x, y + b, w=.45))
        LINES.append((x, y - b, x, y + b, .45))
    return "".join(o)


def ink():
    o = [line(0, y, W, y, .6) for y in RULES]
    # every size and x below is measured from 258_front.jpg (1 px = 80.90 / 487 mm); see the module docstring
    for wd, x1, x2 in (("DUAL", 20.93, 27.08), ("OSCILLATOR", 29.4, 44.02), ("MODEL", 46.85, 55.32), ("258", 56.98, 61.3)):
        o.append(text(wd, (x1 + x2) / 2, 4.35, 1.55, x2 - x1, FUT, 0, .17, hs=1.12))   # wide word gaps, as printed
    for k in (0, 1):
        d = DY * k
        yb = 10.0 + d + (1.5 if k else 0)
        o += [text("INPUTS", 27.5, yb, 2.25, 10.8, hs=1.22), text("OUTPUTS", 64.4, yb, 2.25, 12.5, hs=1.22)]
        # jack -> knob lines (the photo's blue verticals)
        for x, yk in ((XJ[0], Y_L), (XJ[1], Y_U), (XJ[2], Y_L), (XJ[3], Y_U)):
            o.append(line(x, Y_J + R_JACK + d, x, yk - R_KNOB - .6 + d, .6))   # from the jack (under its nut) down to the knob
        # split by the line, as on the original; same lettering as INPUTS / OUTPUTS
        o += [text("F", XJ[1] - 1.7, 26.0 + d, 2.25, hs=1.22), text("M", XJ[1] + 2.1, 26.0 + d, 2.25, hs=1.22),
              text("WAVE", XJ[3] - 3.9, 26.0 + d, 2.25, hs=1.22), text("SHAPE", XJ[3] + 5.0, 26.0 + d, 2.25, hs=1.22)]
        # waveform symbol (osc 1 saw /|/|, osc 2 square), 3.2 mm high, and the arrow down to FREQ
        yb = 31.4 + d
        if k == 0:
            xs = [(51.99, yb), (55.06, yb - 3.2), (55.06, yb), (58.05, yb - 3.2), (58.05, yb)]
        else:
            xs = [(51.08, yb), (52.16, yb), (52.16, yb - 3.2), (54.07, yb - 3.2), (54.07, yb), (55.98, yb),
                  (55.98, yb - 3.2), (57.97, yb - 3.2), (57.97, yb), (58.47, yb)]
        o.append(path("M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in xs), .35))
        o.append(path(f"M54.65 {yb + 1.74:.2f} Q55.20 {yb + 3.3:.2f} 55.18 {yb + 6.1:.2f}", .32))
        tri = [(54.52, yb + 5.98), (55.85, yb + 5.98), (55.13, yb + 7.56)]
        FILLS.append(tri)
        o.append(f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in tri)}" fill="{INK}"/>')
        o.append(text("FREQ", 67.95, 36.6 + d, 2.5, 6.3))
        o += [text("5cps", 53.3, 62.4 + d, 2.15, 6.0), text("20kc", 75.35, 62.4 + d, 2.15, 6.5)]
        for x in (XJ[0], XJ[2]):
            o += [sign(x - 7.4, 61.4 + d, False), sign(x + 8.0, 61.4 + d, True)]
    return "".join(o)


def holes(f, s="none"):
    o = [R(x - RACK[0] / 2, y - RACK[1] / 2, *RACK, RACK[1] / 2, f, s) for x, y in SCREW]
    o += [C(x, y, R_JACK, f, s) for _, x, y in JACKS] + [C(x, y, R_POT, f, s) for _, x, y, _ in POTS]
    o.append(C(*LED, R_LED, f, s))
    return "".join(o)


def grad(i, st, v=0):
    return (f'<linearGradient id="{i}" x1="0" y1="0" x2="{0 if v else 1}" y2="{1 if v else 0}">'
            + "".join(f'<stop offset="{a}" stop-color="{c}"/>' for a, c in st) + '</linearGradient>')


DEFS = ("<defs>" + grad("ch", [(0, "#87837b"), (.4, "#f7f5f0"), (1, "#6e6a63")])
        + grad("nk", [(0, "#a59d90"), (.45, "#e6e0d4"), (1, "#7c7568")])
        + grad("gy", [(0, "#8d8f92"), (.45, "#d7d9db"), (1, "#7a7c80")])
        + grad("sh", [(0, "#ffffff"), (.5, "#d9d7d1"), (1, "#bdbab2")], 1)
        + '<radialGradient id="kb" cx=".38" cy=".32" r=".75"><stop offset="0" stop-color="#4a4744"/>'
          '<stop offset=".55" stop-color="#1b1a19"/><stop offset="1" stop-color="#0a0a09"/></radialGradient>'
        + "</defs>")


def metal():
    o = [R(0, 0, W, H, .2, "url(#sh)")]
    for k in range(int(W / .3)):
        v = (k * 7919) % 23 / 23
        o.append(f'<rect x="{k * .3:.1f}" y="0" width=".15" height="{H}" fill="{"#fff" if k % 2 else "#000"}" opacity="{.01 + .05 * v:.3f}"/>')
    return "".join(o)


def hexn(x, y, r, f="url(#nk)", a=.2):
    return ('<polygon points="' + " ".join(f"{x + r * math.cos(math.pi / 3 * k + a):.2f},{y + r * math.sin(math.pi / 3 * k + a):.2f}"
                                          for k in range(6)) + f'" fill="{f}" stroke="#5f5a51" stroke-width=".2"/>')


def knob(x, y, r, ang):
    """Buchla-style black knob: fluted skirt, domed cap, white pointer; ang in degrees from 12 o'clock"""
    o = [C(x + .35, y + .5, r + .2, "#000", "none", 0).replace('/>', ' opacity=".35"/>'), C(x, y, r, "#141312", "#000", .2)]
    n = max(12, int(r * 3.2))
    for k in range(n):
        a = 2 * math.pi * k / n
        o.append(C(x + (r - .45) * math.cos(a), y + (r - .45) * math.sin(a), r * .09, "#2c2a28", "none", 0))
    o.append(C(x, y, r * .78, "url(#kb)", "#050505", .15))
    t = math.radians(ang)
    o.append(L(x + r * .25 * math.sin(t), y - r * .25 * math.cos(t), x + r * .95 * math.sin(t), y - r * .95 * math.cos(t), "#f2f0ea", max(.3, r * .07)))
    return "".join(o)


def jack(x, y, grey=False, black=False):
    if black:
        return (C(x, y, 4, "#151312", "#000", .2) + C(x, y, 3.3, "#211e1c", "#0a0908", .2)
                + C(x, y, 2.2, "#4a463f", "#2a2723", .2) + C(x, y, 1.5, "#0b0a09"))
    if grey:
        return (C(x, y, 4.2, "url(#gy)", "#6c6e72", .2) + C(x, y, 3.1, "#c4c6c9", "#7b7d81", .2)
                + C(x, y, 2.2, "url(#ch)", "#5c574e", .2) + C(x, y, 1.5, "#0b0a09"))
    return (C(x, y, 4, "url(#nk)", "#6b665c", .2) + hexn(x, y, 3.9) + C(x, y, 2.75, "#cfc8bb", "#7b7569", .2)
            + C(x, y, 2.2, "url(#ch)", "#5c574e", .2) + C(x, y, 1.5, "#0b0a09"))


ANG = {"FM": -100, "SHAPE": -110, "CV1": 0, "CV2": 0, "FREQ": -40, "FINE": 0}


def parts():
    o = [R(x - RACK[0] / 2, y - RACK[1] / 2, *RACK, RACK[1] / 2, "#1d1c1a", "#8d897f", .5) for x, y in SCREW]
    o.append(C(*LED, R_LED, "#f4f4f0", "#9b968c", .15))
    o += [jack(x, y, n.startswith("VOCT"), n.split(".")[0] in ("CV1", "CV2", "SHAPE")) for n, x, y in JACKS]
    o += [knob(x, y, r, ANG[n.split(".")[0]]) for n, x, y, r in POTS]
    return "".join(o)


def drill():
    k = "#1b4f8a"
    o = [R(0, 0, W, H, 0, "#fff", "#111"), L(0, BOARD[0], W, BOARD[0], "#999", .15, "1 1"), L(0, BOARD[1], W, BOARD[1], "#999", .15, "1 1")]
    o += [R(x1, y1, x2 - x1, y2 - y1, .3, "#e8eef6", "#9bb3d1", .2) for _, x1, y1, x2, y2 in B]
    o += [C(x, y, r, "none", "#9bb3d1", .2).replace('stroke-width=".2"', 'stroke-width=".2" stroke-dasharray=".8 .6"') for _, x, y, r in POTS]
    o.append(holes("#fff", "#111"))
    o += [T(x, y + .6, n.split(".")[0], 1.5, k) for n, x, y in JACKS] + [T(x, y - 4.4, n.split(".")[0], 1.5, k) for n, x, y, _ in POTS]
    xs = sorted({round(x, 2) for _, x, _ in JACKS[:8]} | {FREQ[0]})
    for i, x in enumerate(xs):
        o += [L(x, -1, x, -2.5, k, .2), T(x, -3.3 - 2.2 * (i % 2), f"{x:.2f}", 1.6)]
    for y in (3, Y_J, FINE[1], VOCT[1], Y_U, FREQ[1], Y_L, Y_J + DY, Y_U + DY, Y_L + DY, 125.5):
        o += [L(-1, y, -2.5, y, k, .2), T(-3.2, y + .6, f"{y:g}", 1.6, k, "end")]
    notes = (f"{W:.2f} x {H} (16 HP) · osc 2 = osc 1 + {DY:g} mm · LED pipe Ø{2 * R_LED:.1f} at {LED}",
             "Jacks Ø6.2 (PJ398SM) · pots Ø7.2 (Alpha 9 mm) · caps: 15 mm, FREQ 23 mm, FINE 7 mm (dashed)",
             "Rack slots 5.6 x 3.2 at x 7.50 / 73.54 · panel held by jack and pot nuts",
             "Blue = footprint courtyards, jacks and pots pins down · dashed lines = rail zone limits")
    o += [T(0, H + 8 + 3.0 * i, s, 1.9, "#333", "start") for i, s in enumerate(notes)]
    return "".join(o)


out = pathlib.Path(__file__).resolve().parents[1] / "panel"
out.mkdir(exist_ok=True)


def save(n, vb, body):
    x, y, w, h = vb
    (out / n).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="{x} {y} {w} {h}">{body}</svg>')


INK_SVG = ink()
save("258_panel.svg", (0, 0, W, H), R(0, 0, W, H, 0, AL) + INK_SVG + holes("#fff"))
CUT = ([("slot", x, y, *RACK) for x, y in SCREW] + [("c", x, y, R_JACK) for _, x, y in JACKS]
       + [("c", x, y, R_POT) for _, x, y, _ in POTS] + [("c", *LED, R_LED)])
(out / "258_panel_ink.json").write_text(json.dumps({"W": W, "H": H, "glyphs": INKPOLY, "lines": LINES,
                                                    "paths": SHAPES, "fills": FILLS, "cuts": CUT}))
dv = (-12, -9, W + 16, H + 30)
save("258_drill.svg", dv, R(*dv, 0, "#fff") + drill())
RW = W * 2 + 44                               # square, so a QuickLook thumbnail needs no cropping
RY = -12 - (RW - (H + 36)) / 2
save("258_review.svg", (-8, RY, RW, RW),
     DEFS + R(-8, RY, RW, RW, 0, "#3b2a22") + metal() + INK_SVG + parts()
     + f'<g transform="translate({W + 24},0)">{R(-13, -9, W + 18, H + 32, 1, "#fff")}{drill()}</g>')
with tempfile.TemporaryDirectory() as td:              # macOS QuickLook renders the square review SVG to PNG
    subprocess.run(["qlmanage", "-t", "-s", "2000", "-o", td, str(out / "258_review.svg")], capture_output=True)
    png = pathlib.Path(td) / "258_review.svg.png"
    if png.exists():
        shutil.copy(png, out / "258_review.png")
    else:
        print("WARNING: qlmanage gave no PNG; 258_review.png is stale")
print("wrote", ", ".join(p.name for p in sorted(out.glob("258_*"))))
sys.exit(bool(err))
