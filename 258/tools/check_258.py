#!/usr/bin/env python3
"""Checks for the 258 rebuild: netlist against B2580C, then SPICE (ngspice).

Run:  python3 -I 258/tools/gen_netlist.py && python3 -I 258/tools/check_258.py
      add --fast to skip the slower SPICE tracking/temperature checks.
"""
import csv
import re
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cell258 import cell  # noqa: E402
import sim_258 as S  # noqa: E402

NETLIST = os.path.join(HERE, "..", "docs", "netlist.csv")
FAIL = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        FAIL.append(msg)


# B2580C (1973-09-03) per-card values as read from the scan.  None = value not
# written on the drawing.  Parts dropped in this rebuild are listed in DROPPED.
B2580C = {
    "R1": 180e3, "R2": 180e3, "R3": 100e3, "R4": 650e3, "R5": 680e3,
    "R9": 10e3, "R10": 100e3, "R11": 330e3, "R12": 100e3, "R13": 100e3, "R14": 10e3,
    "R15": 60.4e3, "R16": 33e3, "R17": 4.99e3, "R18": 150, "R19": 1e6, "R20": 6.8e3,
    "R21": 330e3, "R23": 4.99e3, "R24": 33e3, "R25": 2.49e3, "R26": 1e3,
    "R27": 6.81e3, "R28": 2.49e3, "R29": 68e3, "R30": 15e3, "R31": 10e3, "R32": 33e3,
    "R33": 6.8e3, "R34": 150e3, "R35": 15e3, "R36": 3.3e3, "R38": 2.49e3, "R39": 15.0e3,
    "R40": 330e3, "R41": 68e3, "R42": 10e3, "R43": 820e3, "R44": 820e3, "R45": 1e6,
    "R46": 230e3, "R47": 680e3, "R48": 150e3, "R50": 10e3, "R51": 150e3, "R52": 680e3,
    "R53": 680, "R54": 330e3, "R55": 330e3, "R56": 680, "R57": 680, "R58": 470,
    "R59": 6.5e3, "R60": None, "R61": 20e3, "R62": 3.3e3, "R63": 15e3, "R65": 650,
    "R66": 2.2, "R67": 10, "R68": 470e3,
    "C1": 15e-6, "C2": 0.05e-6, "C3": 4.7e-9, "C4": 220e-12, "C5": 15e-6,
    "D1": None, "D2": None, "D3": None,
    "Q1": None, "Q2": None, "Q3": None, "Q5": None, "Q6": None, "Q7": None, "Q8": None,
    "Q9": None, "Q10": None, "Q11": None, "Q12": None,
}
DROPPED = {"R22": "uA726 heater set (no heater on the BCM847BS pair)",
           "R17A": "62k/68k select across R17: fixed by the new R17 value",
           "R19A": "56k from M to B1: euro HF range set by R68 470k + R19 2M instead",
           "Q4": "ITE3802 dual PNP -> BCM857BS matched PNP pair (IC6)",
           "IC2_726": "uA726C -> BCM847BS matched NPN pair (IC3)"}
# Intentional value changes (SPEC section 5): ref -> reason
CHANGED = {
    "R3": "FREQ pot from +10 V reference; sized for ~23 kHz at full CW",
    "R4": "FINE from -10 V reference",
    "R11": "offset from -10 V reference: 330k x 10/15",
    "R17": "divider scaled for 1k PTC in R18",
    "R18": "1k PTC (Vishay TFPT, ~4110 ppm/K)",
    "R19": "HF trim 2M: 0.47 - 2.47M covers the expo pair's emitter resistance (review F-05)",
    "R27": "+-12 V: keeps comparator thresholds", "R39": "+-12 V: keeps comparator thresholds",
    "R46": "+-12 V and B2580C '470k if necessary'", "R5": "+-12 V: x12/15",
    "R43": None, "R65": "650R -> 649R (E96)", "R60": None,
    "R20B": "+-12 V: 24k keeps the D1 current (review F-13)", "R33": "+-12 V: 5.6k keeps Q6 on at the TRI negative peak (review F-09)",
    "R24": "+-12 V: 47k keeps Q2 out of saturation at FREQ min (review F-01)",
    "R21": "383k keeps Iref 16 uA with the 6.8 V D1 (review F-08)",
    "R66": None, "R67": None,
    "C1": "film 4.7 uF (low leakage into the reference current; MEMS: production 258C 4.7 uF)",
    "C2": "0.05 uF -> 47 nF (stock value)", "R59": "6.5k -> 6.49k (E96)", "C5": "15 uF -> 22 uF (stocked in 5 x 5.4)",
}


def parse_val(s):
    s = s.strip()
    mult = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "R": 1, "k": 1e3, "M": 1e6}
    s = s.rstrip("AB")
    for k, m in mult.items():
        if k in s:
            a, _, b = s.partition(k)
            return float(a + ("." + b if b else "")) * m
    return float(s)


def netlist_checks():
    rows = list(csv.DictReader(open(NETLIST)))
    refs = [r["ref"] for r in rows]
    check(len(refs) == len(set(refs)), "designators unique (%d parts)" % len(refs))
    nets = {}
    for r in rows:
        for kv in r["pins"].split():
            pin, net = kv.split("=")
            nets.setdefault(net, []).append(r["ref"] + "." + pin)
    single = [n for n, p in nets.items() if len(p) < 2]
    check(not single, "every net has >= 2 pins%s" % (": " + ", ".join(single) if single else ""))
    by = {r["ref"]: r for r in rows}
    for n in (1, 2):
        missing, wrong = [], []
        for ref, val in B2580C.items():
            letters = ref.rstrip("0123456789")
            num = int(ref[len(letters):])
            nr = "%s%d" % (letters, 100 * n + num)
            if nr not in by:
                missing.append(ref)
                continue
            if val is None or ref in CHANGED:
                continue
            if by[nr]["tag"] != "1973":
                wrong.append("%s tag %s" % (nr, by[nr]["tag"]))
                continue
            v = parse_val(by[nr]["value"])
            if abs(v / val - 1) > 0.006:
                wrong.append("%s %s != %g" % (nr, by[nr]["value"], val))
        check(not missing, "cell %d: every B2580C part present%s" % (n, (" (missing " + ", ".join(missing) + ")") if missing else ""))
        check(not wrong, "cell %d: B2580C values kept unless listed as changed%s" % (n, (": " + "; ".join(wrong)) if wrong else ""))
        th = dict(x.split("=") for x in by["IC%d" % (100 * n + 3)]["pins"].split())
        mi = dict(x.split("=") for x in by["IC%d" % (100 * n + 6)]["pins"].split())
        check(th["5"] == "AGND" and th["1"] == th["4"] and mi["2"] == mi["3"] == mi["5"],
              "cell %d: NPN pair IC3 emitters joined, output base (5) on AGND; PNP pair IC6 TR2 a diode, TR1 base on it" % n)
        jp = [by["JP%d" % (100 * n + k)]["part"] for k in (1, 2, 3)]
        want = "SAW" if n == 1 else "SQUARE"
        check(all(want in p for p in jp), "cell %d: jumpers default to %s (as B2580C)" % (n, want))
    # panel pots: pin 3 = clockwise end.  Panel marks: 5cps -> 20kc, FM up, SHAPE toward saw/square,
    # CV attenuverters minus (CCW) -> plus (CW; SNG is the direct, frequency-raising summing node)
    for n in (1, 2):
        cw = {"RV%d03" % n: "O%d_REFP" % n, "RV%d06" % n: "O%d_FMIN" % n, "R%d50" % n: "O%d_VP_L" % n,
              "RV%d01" % n: "O%d_SNG" % n, "RV%d02" % n: "O%d_SNG" % n}
        bad = [r for r, net in cw.items() if "3=%s" % net not in by[r]["pins"].split()]
        check(not bad, "cell %d: panel pots turn the panel's way (clockwise = pin 3) %s" % (n, bad or ""))
    # electrolytics: pin 1 (+, the footprint's marked pad) on the more positive DC node
    for n in (1, 2):
        pol = {"C%d05" % n: "O%d_VP_L" % n, "C%d06" % n: "AGND"}
        bad = [r for r, net in pol.items() if "1=%s" % net not in by[r]["pins"].split()]
        check(not bad, "cell %d: electrolytic + (pin 1) on the positive side %s" % (n, bad or ""))
    check("1=+12V_F" in by["C301"]["pins"] and "1=AGND" in by["C302"]["pins"], "power filter electrolytics: + on the positive side")
    for n in (1, 2):                                   # LM4040-10.0 needs >= 0.1 mA: worst case rails at -5 %, 0.8 V lost in D/R (B5819W + 10R at ~40 mA)
        r75 = parse_val(by["R%d75" % n]["value"]); r74 = parse_val(by["R%d74" % n]["value"])
        r11 = parse_val(by["R%d11" % n]["value"]); r4 = parse_val(by["R%d04" % n]["value"])
        i_n = (12 * .95 - .8 - 10) / r75 - 10 / r11 - 10 / r4
        i_p = (12 * .95 - .8 - 10) / r74 - 10 / 10e3
        check(min(i_n, i_p) > 150e-6, "cell %d: +-10 V references keep > 0.15 mA at -5 %% rails (+ %.2f mA, - %.2f mA)" % (n, i_p * 1e3, i_n * 1e3))
    for ic in ("IC101", "IC104", "IC201", "IC204"):
        p = by[ic]["pins"]
        check("4=O%s_VN_L" % ic[2] in p and "8=O%s_VP_L" % ic[2] in p, "%s supplied from the local cell rails" % ic)
    # three boards (SPEC 8): one control board (panel parts, LED) and two identical VCO cards. Every net a card shares
    # with the control board passes through J109/J209 (socket) = J110/J210 (header); the cards are the same netlist.
    ctrl = {r for r in by if re.fullmatch(r"J[12]0[1-9]|J[12]12|RV\d+|R[12]50|[A-Z]+3\d\d", r)}
    pins = lambda r: {kv.split("=")[1] for kv in by[r]["pins"].split()}  # noqa: E731
    for n in (1, 2):
        check(by["J%d09" % n]["pins"] == by["J%d10" % n]["pins"] and by["J%d12" % n]["pins"] == by["J%d13" % n]["pins"],
              "card %d: sockets J%d09 / J%d12 and headers J%d10 / J%d13 carry the same pins" % (n, n, n, n, n))
        card = {r for r in by if r not in ctrl and re.match(r"[A-Z]+%d\d\d" % n, r)}
        cn = set().union(*(pins(r) for r in ctrl if not r.endswith(("09", "12"))))
        cross = cn & set().union(*(pins(r) for r in card if not r.endswith(("10", "13"))))
        via = pins("J%d09" % n) | pins("J%d12" % n)
        check(cross <= via, "card %d: every net shared with the control board goes through the link%s"
              % (n, ": missing " + ", ".join(sorted(cross - via)) if cross - via else " (%d nets)" % len(cross)))
    one = sorted((r["ref"], r["value"], r["package"], r["pins"]) for r in rows if r["ref"] not in ctrl and re.match(r"[A-Z]+1\d\d", r["ref"]))
    two = sorted((re.sub(r"^([A-Z]+)2", r"\g<1>1", r["ref"]), r["value"], r["package"], r["pins"].replace("O2_", "O1_"))
                 for r in rows if r["ref"] not in ctrl and re.match(r"[A-Z]+2\d\d", r["ref"]))
    check(one == two and len(one) > 90, "the two VCO cards are the same netlist (%d parts each)" % len(one))
    check(not [r for r in by if r not in ctrl and not re.match(r"[A-Z]+[12]\d\d", r)], "every part is on the control board or on a card")
    check(sum(r["tag"] == "1973" for r in rows) > 0 and all(r["tag"] in ("1973", "new") for r in rows),
          "every part tagged 1973 or new")


SRC0 = {"CV1": 0, "CV2": 0, "FMIN": 0, "SHIN": 0, "VOCT": 0}
K = 1 / (2 * 4.7e-9 * 5.24)  # expo current -> approx. frequency


def freq(parts, rails, pots, src=None, temp=27, override=None):
    src = dict(SRC0, **(src or {}))
    fg = S.expo_current(parts, rails, src, pots, temp=temp, override=override) * K
    t, (tri,) = S.transient(parts, rails, src, pots, fg, temp=temp, ncyc=8, nodes=("TRI",), override=override)
    return S.measure(t, tri, 0.3)


def spice_checks(fast):
    if not shutil.which("ngspice"):
        check(False, "ngspice installed (brew install ngspice)")
        return
    e = cell("euro", "saw")
    o = cell("orig15", "saw")
    base = {"R50": 1.0, "R45": 0.8, "R61": 0.9, "R70": 0.35}
    # 1. comparator thresholds equal to the original
    fe, lo_e, hi_e = freq(e, (12, 12), dict(base, RV3=0.5))
    fo, lo_o, hi_o = freq(o, (15, 15), dict(base, RV3=0.5), override={"R46": 470e3})
    check(abs(lo_e - lo_o) < 0.1 and abs(hi_e - hi_o) < 0.1,
          "triangle %.2f..%.2f V at +-12 V vs %.2f..%.2f V original (+-15 V)" % (lo_e, hi_e, lo_o, hi_o))
    check(fe > 0 and fo > 0, "both versions oscillate (%.0f Hz euro / %.0f Hz original, FREQ mid)" % (fe, fo))
    # 2. FREQ knob range covers the panel's 5 cps .. 20 kc
    fmin = freq(e, (12, 12), dict(base, RV3=1.0))[0]
    fmax = freq(e, (12, 12), dict(base, RV3=0.0))[0]
    fnear = freq(e, (12, 12), dict(base, RV3=0.05))[0]
    check(fmin <= 5.5 and 20e3 <= fmax <= 25e3, "FREQ full travel %.1f Hz .. %.1f kHz (panel 5 cps .. 20 kc)" % (fmin, fmax / 1e3))
    check(fnear < 0.8 * fmax, "FREQ has no dead zone at the top (5 %% from CW: %.1f kHz)" % (fnear / 1e3))
    # 3. waveshapes: sine purity and SHAPE knob effect, both cards
    for shape in ("saw", "square"):
        c = cell("euro", shape)
        pots = dict(base, RV3=0.5)
        fg = S.expo_current(c, (12, 12), SRC0, pots) * K
        t, (out,) = S.transient(c, (12, 12), SRC0, pots, fg, ncyc=6, nodes=("OUT",))
        f = S.measure(t, out, 0.3)[0]
        th_sine = S.thd(t, out, f, 0.3)
        pots["R50"] = 0.0
        t, (out,) = S.transient(c, (12, 12), SRC0, pots, fg, ncyc=6, nodes=("OUT",))
        th_full = S.thd(t, out, f, 0.3)
        check(th_sine < 0.08, "%s card: sine THD %.1f%% (< 8%%, after R61/R45 trim)" % (shape, 100 * th_sine))
        check(th_full > 0.4, "%s card: SHAPE knob full turns sine into %s (THD %.0f%%)" % (shape, shape, 100 * th_full))
    if fast:
        return
    # 4. 1 V/oct: trim R70 (scale) on 1 V / 5 V, then R19 (HF) for the top
    #    octaves, as in a bench calibration; 0..10 V must stay within +-15 cents
    def trim_scale(r19):
        lo, hi = 0.0, 1.0
        for _ in range(9):
            m = (lo + hi) / 2
            p = dict(base, RV3=0.85, R70=m, R19=r19)
            r = math.log2(freq(e, (12, 12), p, {"VOCT": 5})[0] / freq(e, (12, 12), p, {"VOCT": 1})[0]) / 4
            lo, hi = (m, hi) if r > 1 else (lo, m)
        p = dict(base, RV3=0.85, R70=m, R19=r19)
        f1 = freq(e, (12, 12), p, {"VOCT": 1})[0]
        errs = [(v, f, 1200 * (math.log2(f / f1) - (v - 1)))
                for v in range(0, 11) for f in [freq(e, (12, 12), p, {"VOCT": v})[0]]]
        return max(abs(x[2]) for x in errs), m, p, errs
    # R19 as on the bench: a coarse pass over the travel, then a finer one around the best
    tried = {r19: trim_scale(r19) + (r19,) for r19 in (0.0, 0.25, 0.5, 0.75, 1.0)}
    r0 = min(tried.values(), key=lambda x: x[0])[-1]
    for r19 in (r0 - .125, r0 + .125, r0 - .0625, r0 + .0625):
        if 0 <= r19 <= 1 and r19 not in tried:
            tried[r19] = trim_scale(r19) + (r19,)
    best = min(tried.values(), key=lambda x: x[0])
    worst, m, p, errs, r19 = best
    print("     " + "  ".join("%dV %.0fHz %+.0fc" % x for x in errs))
    check(worst <= 15, "1 V/oct 0..10 V within +-15 cents after trim (worst %.0f c; R70 %.0f%%, R19 %.0f%%)"
          % (worst, 100 * m, 100 * r19))
    # 5. temperature: scale drift 27 -> 40 C with the PTC
    #    The TFPT PTC (~4110 ppm/K) alone over-compensated VT by about +0.8 % at 40 C; with R72 220R in
    #    series (2026-12-04, review F-06) it is ~0.1 %, so the limit is back to 0.5 %; no PTC would be -4 %.
    a = [freq(e, (12, 12), p, {"VOCT": v}, temp=40)[0] for v in (1, 5)]
    sc = math.log2(a[1] / a[0]) / 4
    d = [1200 * math.log2(a[i] / errs[v][1]) for i, v in enumerate((1, 5))]
    check(abs(sc - 1) < 0.005, "scale at 40 C %.4f oct/V (PTC compensates, < 0.5%%); drift 27 -> 40 C: 1 V %+.0f c, 5 V %+.0f c"
          % (sc, d[0], d[1]))


if __name__ == "__main__":
    netlist_checks()
    spice_checks("--fast" in sys.argv)
    print("ALL PASS" if not FAIL else "%d FAIL" % len(FAIL))
    sys.exit(1 if FAIL else 0)
