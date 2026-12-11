#!/usr/bin/env python3
"""Generate 258/docs/netlist.csv for the 258 Eurorack rebuild.

Source of truth for the oscillator circuit is cell258.py (also used by the
SPICE checks in sim_258.py).  This script turns two cells into the full
module: designator offsets (cell 1 = 1xx, cell 2 = 2xx), part numbers,
packages and pin numbers, the saw/square jumpers, the panel jacks, the
card's own +-10 V references, and the two 2x6 links between the card and
the control board.  The two cells are identical:
they are two copies of one VCO card (SPEC 8).  3xx = power entry, filter
and LED, once, on the control board.

Run:  python3 -I 258/tools/gen_netlist.py
"""
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cell258 import cell, NEW, ORIGINAL  # noqa: E402

OUT = os.path.join(HERE, "..", "docs", "netlist.csv")

GLOBAL = {"VP": "+12V", "VN": "-12V", "0": "AGND"}     # REFP / REFN are per card (O1_REFP ...): each card has its own

# kind -> (part, package, pin names in the order of the cell's node tuple)
PART = {
    "NPN": ("BC847C", "SOT-23", ("3", "1", "2")),      # c b e -> pins C=3 B=1 E=2
    "PNP": ("BC857C", "SOT-23", ("3", "1", "2")),
    "NJF_4339": ("MMBFJ201", "SOT-23", ("1", "3", "2")),   # d g s -> D=1 G=3 S=2 (verify)
    "NJF_4339S": ("MMBFJ201 (select Vgs(off) 0.8-1.2 V)", "SOT-23", ("1", "3", "2")),
    "NJF_4341": ("MMBF5485 (select Vgs(off) 1.0-3.2 V)", "SOT-23", ("1", "3", "2")),   # sim 2026-12-04: outside 1.0-3.5 V SHAPE 0 or full saw is lost; 3.2 V leaves margin at -5 % rails (Gemini round 2)
    "Z6V": ("MMSZ5233B (6.0 V)", "SOD-123", ("2", "1")),  # anode, cathode -> A=2 K=1
    "Z68": ("MMSZ5235B (6.8 V)", "SOD-123", ("2", "1")),  # 2026-12-04, review F-08
    "D": ("BAS416 (low leakage, matched pair)", "SOD-323", ("2", "1")),
}

# matched pairs, one of each per cell (2026-12-03; was one THAT340, too dear): Nexperia SOT-363 matched doubles,
# TR1 = E 1, B 2, C 6; TR2 = C 3, E 4, B 5 (Nexperia BCM847BS / BCM857BS data sheet, verify).  element -> (package, c, b, e)
PAIR = {
    "Q3A": ("IC3", "6", "2", "1"),   # NPN TR1: reference transistor (uA726 9/1/10)
    "Q3B": ("IC3", "3", "5", "4"),   # NPN TR2: output transistor (uA726 4/2/3)
    "Q4A": ("IC6", "6", "2", "1"),   # PNP TR1: mirror output -> C3
    "Q4B": ("IC6", "3", "5", "4"),   # PNP TR2: mirror diode side
}
PAIR_PART = {"IC3": "BCM847BS", "IC6": "BCM857BS"}

# dual op-amps: IC1+IC2 -> OPA2172 (A/B); IC4+IC5 -> TL072 (A/B; TL072H not stocked, same pins); pins (+, -, out)
OPAMP = {
    "IC1": ("IC1", "OPA2172IDR", ("3", "2", "1")),
    "IC2": ("IC1", "OPA2172IDR", ("5", "6", "7")),
    "IC4": ("IC4", "TL072IDR", ("3", "2", "1")),
    "IC5": ("IC4", "TL072IDR", ("5", "6", "7")),
}

# Saw/square starred resistors (B2580C table) -> jumper-selected alternatives
STAR = {"R34", "R40", "R43", "R44", "R58"}
PANEL = {"RV1", "RV2", "RV3", "RV4", "RV6", "R50"}


# audio (log) taper panel pots (2026-12-04, review F-11): FM depth, as the 1970 drawing ("50K audio") and 258D (100kA)
AUDIO = {"RV6"}

# panel pots whose cell258 end order is (clockwise end, counter-clockwise end)
CW_SWAP = {"RV3", "RV6", "R50"}

def fmt(v):
    if isinstance(v, str):
        return v
    for unit, s in ((1e6, "M"), (1e3, "k"), (1, "R")):
        if v >= unit:
            x = v / unit
            t = ("%.3g" % x)
            return t.replace(".", s) if "." in t else t + s
    if v >= 1e-6:
        return ("%.3g" % (v * 1e6)) + "u"
    if v >= 1e-9:
        return ("%.3g" % (v * 1e9)) + "n"
    return ("%.3g" % (v * 1e12)) + "p"


def rows_for_cell(n):
    """Rows (ref, value, part, package, tag, pins{pin: net}, note) for cell n."""
    off = 100 * n
    shape_default = "saw" if n == 1 else "square"
    parts = [p for p in cell("euro", "saw") if p[0] not in STAR]

    def net(x):
        return GLOBAL.get(x, "O%d_%s" % (n, x))

    def ref(r):
        # R34 -> R134; RV1 -> RV101; IC1 -> IC101; R17A -> R117A; JP1 -> JP101
        m = re.fullmatch(r"([A-Z]+)(\d+)([A-Z]?)", r)
        return "%s%d%s" % (m.group(1), off + int(m.group(2)), m.group(3))

    rows = []
    ic_pins = {}
    for r, kind, val, nodes, tag, note in parts:
        if kind in ("R", "C"):
            pkg = "0805"
            part = ""
            if r == "C1":
                part, pkg = "4.7uF 63V PET film, WIMA MKS2C044701 (5 mm pitch, 7.2 x 11 x 18 mm tall)", "film 5 mm"
            elif r == "C3":
                part, pkg = "C0G 5% 100V (Murata GRM3195C2A472JA01D; OFFSET trim absorbs the tolerance)", "1206"
            elif r == "C4":
                part = "C0G"
            elif r in ("R65",):
                pkg = "1206"
            elif r == "R69":
                pkg = "0603"                           # the 0.1 % 25 ppm part is stocked in 0603 only
            elif r == "R72":
                pkg = "0603"                           # fits beside the PTC on the one-side card
            rows.append((ref(r), fmt(val), part, pkg, tag, {"1": net(nodes[0]), "2": net(nodes[1])}, note))
        elif kind == "PTC":
            rows.append((ref(r), "1k", "PTC Vishay TFPT0603L1001F, +4110 ppm/K (was ERA-V33J102V 3300 ppm, not on Taobao)", "0603", tag,
                         {"1": net(nodes[0]), "2": net(nodes[1])}, note))
        elif kind == "VAR":  # trimmer or panel pot wired as rheostat: pin 2 (wiper) tied to pin 3
            panel = r in PANEL
            pkg = "Alpha 9mm vertical" if panel else "Bourns 3224W"
            # panel rheostat (FINE, 2026-12-12): linear, so the offset (current through R4 + RV4) follows the knob evenly
            rows.append((ref(r), fmt(val) + ("B" if panel else ""), "Alpha RD901F 9 mm, linear taper" if panel else "", pkg, tag,
                         {"1": net(nodes[0]), "2": net(nodes[1]), "3": net(nodes[1])}, note))
        elif kind == "POT":
            panel = r in PANEL
            pkg = "Alpha 9mm vertical" if panel else "Bourns 3224W"
            # pin 3 is the clockwise end.  cell258 lists the ends (x=0 end, x=1 end); for these
            # panel pots that order puts the "off / low" end first, so swap: clockwise = more
            # (FREQ toward 20 kc, FM depth up, WAVE SHAPE toward saw/square, as the panel marks).
            e1, e3 = (nodes[1], nodes[0]) if r in CW_SWAP else (nodes[0], nodes[1])
            taper = ("A" if r in AUDIO else "B") if panel else ""
            rows.append((ref(r), fmt(val) + taper, "Alpha RD901F 9 mm, %s taper" % ("audio (log)" if taper == "A" else "linear") if panel else "", pkg, tag,
                         {"1": net(e1), "2": net(nodes[2]), "3": net(e3)}, note))
        elif kind in ("NPN_X", "PNP_X"):
            pk, c, b, e = PAIR[r]
            d = ic_pins.setdefault((pk, PAIR_PART[pk]), {})
            d.update({c: net(nodes[0]), b: net(nodes[1]), e: net(nodes[2])})
        elif kind == "U":
            pkgref, part, pins = OPAMP[r]
            d = ic_pins.setdefault((pkgref, part), {})
            for pin, x in zip(pins, nodes):
                d[pin] = net(x)
        elif kind in PART:
            part, pkg, pins = PART[kind]
            rows.append((ref(r), part.split(" ")[0], part, pkg, tag,
                         {p: net(x) for p, x in zip(pins, nodes)}, note))
        else:
            raise ValueError(kind)

    for (pkgref, part), d in ic_pins.items():
        if pkgref == "IC3":
            rows.append((ref(pkgref), part, "matched NPN pair, Nexperia BCM847BS,115: expo (was uA726C; then THAT340)",
                         "SOT-363", NEW, d, "keep PTC R%d18 in thermal contact" % n))
        elif pkgref == "IC6":
            rows.append((ref(pkgref), part, "matched PNP pair, Nexperia BCM857BS,115: core mirror (was ITE3802; then THAT340)",
                         "SOT-363", NEW, d, "TR2 diode side (B2 = C2)"))
        else:
            d["4"] = "-12V"
            d["8"] = "+12V"
            rows.append((ref(pkgref), part, part, "SOIC-8", NEW, d,
                         "A/B = B2580C IC%s/IC%s" % (("1", "2") if pkgref == "IC1" else ("4", "5"))))

    # saw/square alternatives + 3-pin jumpers (pin 1 = SAW, pin 3 = SQUARE, pin 2 = common)
    N = lambda x: net(x)  # noqa: E731
    rows += [
        (ref("R34"), "150k", "", "0805", ORIGINAL, {"1": N("EC"), "2": N("JA1")}, "* SAW"),
        (ref("R40"), "330k", "", "0805", ORIGINAL, {"1": N("H"), "2": N("JA3")}, "* SQUARE"),
        (ref("R44"), "820k", "", "0805", ORIGINAL, {"1": N("O4"), "2": N("JB1")}, "* SAW"),
        (ref("R43"), "820k", "", "0805", ORIGINAL, {"1": "AGND", "2": N("JB3")}, "* SQUARE, B2580C 680k-1M"),
        (ref("R58"), "470R", "", "0805", ORIGINAL, {"1": N("S10"), "2": N("JC1")}, "* SAW"),
        (ref("R71"), "2k2", "", "0805", NEW, {"1": N("S10"), "2": N("JC3")}, "* SQUARE value of R58"),
        (ref("JP1"), "1x3", "jumper, default %s" % shape_default.upper(), "2.54 mm header", NEW,
         {"1": N("JA1"), "2": N("SN4"), "3": N("JA3")}, "IC4 input: SAW=R34, SQUARE=R40"),
        (ref("JP2"), "1x3", "jumper, default %s" % shape_default.upper(), "2.54 mm header", NEW,
         {"1": N("JB1"), "2": N("N45"), "3": N("JB3")}, "R45 top: SAW=R44, SQUARE=R43"),
        (ref("JP3"), "1x3", "jumper, default %s" % shape_default.upper(), "2.54 mm header", NEW,
         {"1": N("JC1"), "2": N("NP5"), "3": N("JC3")}, "IC5+: SAW=R58, SQUARE=R71"),
    ]

    # local supply filter: B2580C R66 2.2R (+15) / R67 10R (-15), 15uF on +15
    rows += [
        (ref("R66"), "2R2", "", "1206", ORIGINAL, {"1": "+12V_F", "2": N("VP_L")}, "B2580C 2.2R 0.5W"),
        (ref("R67"), "10R", "", "1206", ORIGINAL, {"1": "-12V_F", "2": N("VN_L")}, ""),
        (ref("C5"), "22u", "electrolytic 25V", "D5", ORIGINAL, {"1": N("VP_L"), "2": "AGND"},
         "drawn as 'C4 15uF' on B2580C (duplicate designator); 15 uF not stocked in 5 x 5.4: 22 uF"),
        (ref("C6"), "22u", "electrolytic 25V", "D5", NEW, {"1": "AGND", "2": N("VN_L")}, ""),
        (ref("C7"), "100n", "X7R", "0805", NEW, {"1": N("VP_L"), "2": "AGND"}, "IC1 decoupling"),
        (ref("C8"), "100n", "X7R", "0805", NEW, {"1": "AGND", "2": N("VN_L")}, "IC1 decoupling"),
        (ref("C9"), "100n", "X7R", "0805", NEW, {"1": N("VP_L"), "2": "AGND"}, "IC4 decoupling"),
        (ref("C10"), "100n", "X7R", "0805", NEW, {"1": "AGND", "2": N("VN_L")}, "IC4 decoupling"),
        (ref("C11"), "1n", "C0G", "0805", NEW, {"1": N("B1"), "2": "AGND"},
         "expo stability (MEMS: 1nF at R18 wiper, added in 258B)"),
        (ref("C12"), "1n", "C0G", "0805", NEW, {"1": N("VP_L"), "2": N("RC")}, "expo stability: across R21 (MEMS)"),
        # OPA2172 (10 MHz, was 741) with its summing nodes out on the link to the panel pots: a feedback cap on each half
        # (2026-12-04, review F-02); corners 48 kHz / 80 kHz, far above any CV
        (ref("C13"), "33p", "C0G", "0603", NEW, {"1": N("N1"), "2": N("SNI")}, "across R%d12: IC1A stability" % n),
        (ref("C14"), "33p", "C0G", "0603", NEW, {"1": N("N2"), "2": N("SNG")}, "across R%d15: IC1B stability" % n),
    ]
    # cell rails: everything in the cell runs from the local filtered rails
    for i, row in enumerate(rows):
        pins = {k: (N("VP_L") if v == "+12V" else N("VN_L") if v == "-12V" else v)
                for k, v in row[5].items()}
        if row[0] in (ref("R66"), ref("R67")):
            pins = row[5]
        rows[i] = row[:5] + (pins,) + row[6:]

    # panel jacks (PJ398SM / WQP518MA): T tip, S sleeve, TN normalled-to contact
    jack = lambda j, sig, nrm, note: (ref(j), "PJ398SM", "WQP518MA", "Thonkiconn", NEW,  # noqa: E731
                                      dict({"T": sig, "S": "AGND"}, **({"TN": nrm} if nrm else {})), note)
    rows += [
        jack("J1", N("CV1"), "AGND", "CV1 in (black)"),
        jack("J2", N("FMIN"), "AGND", "FM in (silver)"),
        jack("J3", N("CV2"), "AGND", "CV2 in (black)"),
        jack("J4", N("SHIN"), "AGND", "WAVE SHAPE in (black)"),
        jack("J5", N("VOCT"), "AGND", "1 V/oct in (grey)"),
        jack("J6", N("OUT"), "", "OUTPUT 1"),
        jack("J7", N("OUT"), "", "OUTPUT 2"),
        jack("J8", N("OUT"), "", "OUTPUT 3"),
    ]

    # every card has its own +-10 V references, fed from the module's filtered +-12 V (control board, right link)
    rows += [
        (ref("U1"), "LM4040AIM3-10.0", "shunt reference 10.000 V, 0.1%", "SOT-23", NEW,
         {"1": N("REFP"), "2": "AGND", "3": "AGND"}, "+10 V reference (cathode to REFP); pin 1 cathode, 2 anode (verify)"),
        (ref("R74"), "270R", "", "0805", NEW, {"1": "+12V_F", "2": N("REFP")},
         "load 1.05 mA (FREQ 10k); +11.4 V rail worst case still leaves 4 mA for the reference"),
        (ref("C15"), "1u", "X7R", "0805", NEW, {"1": N("REFP"), "2": "AGND"}, ""),
        (ref("U2"), "LM4040AIM3-10.0", "shunt reference 10.000 V, 0.1%", "SOT-23", NEW,
         {"1": "AGND", "2": N("REFN"), "3": N("REFN")}, "-10 V reference (anode to REFN); pin 1 cathode, 2 anode (verify)"),
        (ref("R75"), "2k2", "", "0805", NEW, {"1": N("REFN"), "2": "-12V_F"},
         "load 0.07 mA (FINE, offset); 0.66 mA at -11.45 V, still > 0.1 mA LM4040 minimum at -10.8 V (was 4k7)"),
        (ref("C16"), "1u", "X7R", "0805", NEW, {"1": "AGND", "2": N("REFN")}, ""),
    ]

    # link between the control board (sockets) and the VCO card (headers): two 2x6 pairs, one at each side edge,
    # so the card is held at both ends (no standoff). Same pins on socket and header. Left pair J9 = J10: everything
    # the summing amplifier needs (it sits at the left of the card); right pair J12 = J13: shaper, output, FM and the
    # filtered +-12 V from the control board.
    left = {"1": N("VOCT"), "2": "AGND", "3": N("SNG"), "4": N("SNI"), "5": N("WF"), "6": N("NFI"),
            "7": N("REFP"), "8": N("REFN"), "9": N("CV1"), "10": N("W1"), "11": N("CV2"), "12": N("W2")}
    right = {"1": N("OUT"), "2": "AGND", "3": N("SHIN"), "4": N("WSK"), "5": N("VP_L"), "6": "AGND",
             "7": N("WFM"), "8": "AGND", "9": "AGND", "10": "AGND", "11": "+12V_F", "12": "-12V_F"}
    rows += [
        (ref("J9"), "2x6", "2.54 mm female socket, 8.5 mm", "2x6 2.54 mm socket", NEW, left,
         "control board, left"),
        (ref("J10"), "2x6", "2.54 mm male header", "2x6 2.54 mm header", NEW, dict(left), "VCO card, left"),
        (ref("J12"), "2x6", "2.54 mm female socket, 8.5 mm", "2x6 2.54 mm socket", NEW, right,
         "control board, right"),
        (ref("J13"), "2x6", "2.54 mm male header", "2x6 2.54 mm header", NEW, dict(right), "VCO card, right"),
    ]
    return rows


def module_rows():
    """control board parts that exist once: power entry, protection, filter, power LED"""
    return [
        ("J301", "2x5", "Eurorack power header, pin 1 = -12V (red stripe)", "2x5 2.54 mm shrouded", NEW,
         {"1": "-12V_IN", "2": "-12V_IN", "3": "AGND", "4": "AGND", "5": "AGND", "6": "AGND",
          "7": "AGND", "8": "AGND", "9": "+12V_IN", "10": "+12V_IN"}, "control board, between the two cards"),
        ("D301", "B5819W", "Schottky", "SOD-123", NEW, {"2": "+12V_IN", "1": "+12V_D"}, "reverse protection"),
        ("D302", "B5819W", "Schottky", "SOD-123", NEW, {"2": "-12V_D", "1": "-12V_IN"}, "reverse protection"),
        ("R301", "10R", "", "1206", NEW, {"1": "+12V_D", "2": "+12V_F"}, ""),
        ("R302", "10R", "", "1206", NEW, {"1": "-12V_D", "2": "-12V_F"}, ""),
        ("C301", "10u", "electrolytic 25V", "D5", NEW, {"1": "+12V_F", "2": "AGND"}, ""),
        ("C302", "10u", "electrolytic 25V", "D5", NEW, {"1": "AGND", "2": "-12V_F"}, ""),
        ("D303", "LED", "white 0805 + light pipe (as 206)", "0805", NEW, {"1": "AGND", "2": "N_LED"},
         "pin 1 cathode"),
        ("R305", "10k", "", "0805", NEW, {"1": "+12V_F", "2": "N_LED"}, ""),
    ]


def main():
    rows = rows_for_cell(1) + rows_for_cell(2) + module_rows()
    refs = [r[0] for r in rows]
    dup = {r for r in refs if refs.count(r) > 1}
    if dup:
        raise SystemExit("duplicate designators: %s" % sorted(dup))
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ref", "value", "part", "package", "tag", "pins", "note"])
        for r in sorted(rows, key=lambda x: (x[0].rstrip("0123456789AB"), x[0])):
            pins = " ".join("%s=%s" % kv for kv in sorted(r[5].items(), key=lambda kv: (len(kv[0]), kv[0])))
            w.writerow([r[0], r[1], r[2], r[3], r[4], pins, r[6]])
    print("wrote %s: %d parts (%d original, %d new)" % (
        os.path.relpath(OUT), len(rows), sum(r[4] == ORIGINAL for r in rows), sum(r[4] == NEW for r in rows)))


if __name__ == "__main__":
    main()
