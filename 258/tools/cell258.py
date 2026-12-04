"""Buchla 258 oscillator cell (B2580C, 1973-09-03) as a component list.

Single source of truth for the netlist (gen_netlist.py) and the SPICE
simulation (sim_258.py).  Designators follow B2580C; cell n (1 or 2) gets
an n00 offset (R34 of oscillator 1 -> R134).  Panel parts that carry no
designator on B2580C are R1-R8 (inferred, see SPEC section 2).

Panel controls: RV1/RV2 (CV attenuverters), RV3 (FREQ), RV4 (FINE), RV6 (FM),
R50 (WAVE SHAPE, the only panel pot with a B2580C designator).

Each entry: (ref, kind, value, nodes, tag, note)
  kind: R C D Z Q(npn/pnp) J(njf) U(opamp half) POT
  nodes: tuple of local node names; 'VP','VN','0' are global rails.
"""

ORIGINAL = "1973"
NEW = "new"


def cell(variant="euro", shape="saw", fm_pos=0.0):
    """Return component list for one oscillator cell.

    variant: 'orig15' = B2580C at +-15 V, values as drawn
             'euro'   = this project's +-12 V Eurorack version
    shape:   'saw' or 'square' (B2580C starred-resistor table)
    """
    e = variant == "euro"
    P = []

    def add(ref, kind, value, nodes, tag=ORIGINAL, note=""):
        P.append((ref, kind, value, tuple(nodes), tag, note))

    # ---------------- CV summing (IC1, IC2) ----------------
    add("R1", "R", 180e3, ("CV1", "W1"), note="panel, CV1 input")
    add("R2", "R", 180e3, ("CV2", "W2"), note="panel, CV2 input")
    # attenuverters: both ends on virtual grounds (IC1- and IC2-)
    add("RV1", "POT", 100e3, ("SNI", "SNG", "W1"), NEW if e else ORIGINAL,
        "panel CV1 +/- ; value not on B2580C")
    add("RV2", "POT", 100e3, ("SNI", "SNG", "W2"), NEW if e else ORIGINAL,
        "panel CV2 +/- ; value not on B2580C")
    add("IC1", "U", "", ("P1", "SNI", "N1"), note="inverter")  # (+, -, out)
    add("R9", "R", 10e3, ("P1", "0"), note="IC1+ to 0 (bias comp)")
    add("R12", "R", 100e3, ("N1", "SNI"))
    add("R13", "R", 100e3, ("N1", "SNG"), note="1%")
    # FREQ pot: original +15 .. Q(0); euro: +10 V reference
    add("RV3", "POT", 10e3, ("REFP" if e else "VP", "0", "WF"),
        NEW if e else ORIGINAL, "panel FREQ")
    add("R3", "R", 86.6e3 if e else 100e3, ("WF", "SNG"),
        NEW if e else ORIGINAL, "1%; FREQ to summing node; full CW = ~23 kHz (21.7 kHz before the 2026-12-04 HF / R11 change) (66.5k left the top 15% of travel stuck at the ~30 kHz core limit; cf. modularsynthesis.com 258: 100k -> 110k)")
    # FINE (panel): 650k + 100k var to -15  -> euro: -10 V ref, scaled 2/3
    add("R4", "R", 442e3 if e else 650e3, ("SNG", "NFI"),
        NEW if e else ORIGINAL, "panel FINE series R")
    add("RV4", "VAR", 50e3 if e else 100e3, ("NFI", "REFN" if e else "VN"),
        NEW if e else ORIGINAL, "panel FINE rheostat (set 50%)")
    # card offset: R10 100k var + R11 330k to -15
    add("R10", "VAR", 100e3, ("SNG", "N10"), note="trim, offset")
    add("R11", "R", 249e3 if e else 330e3, ("N10", "REFN" if e else "VN"),
        NEW if e else ORIGINAL, "220k until 2026-12-04; 249k 1% 25 ppm re-centres the offset after the HF network change (R68 470k)")
    if e:  # new calibrated 1 V/oct input (grey jack)
        add("R69", "R", 97.6e3, ("VOCT", "N69"), NEW, "1 V/oct input, 0.1% 25 ppm")
        add("R70", "VAR", 20e3, ("N69", "SNG"), NEW, "trim, 1 V/oct scale")
    add("IC2", "U", "", ("P2", "SNG", "N2"), note="summer")
    add("R14", "R", 10e3, ("P2", "0"), note="IC2+ to 0")
    add("R15", "R", 60.4e3, ("N2", "SNG"), note="1%")
    # scale divider to expo reference base
    if e:
        # 1k PTC + 220R in series (2026-12-04, review F-06): 4110 ppm/K alone over-compensated (+0.79 % scale over 27 -> 40 C);
        # 1220R at 3370 ppm/K matches 1/T; R17 scaled with it (37.4k / 1.22k = 30.9k / 1k)
        add("R17", "R", 37.4e3, ("N2", "B1"), NEW, "0.1% 25 ppm; divider ratio = original 4.99k||68k / 150R")
        add("R18", "PTC", 1e3, ("B1", "N18"), NEW, "1k PTC (TFPT, ~4110 ppm/K) against the NPN pair IC3")
        add("R72", "R", 220, ("N18", "0"), NEW, "in series with the PTC: effective 3370 ppm/K (review F-06)")
    else:
        add("R17", "R", 4.99e3, ("N2", "B1"), note="1%")
        add("R17A", "R", 68e3, ("N2", "B1"), note="62k or 68k as necessary")
        add("R18", "R", 150, ("B1", "0"), note="1%, to Q")
    # HF compensation from mirror supply node M
    # euro (2026-12-04, review F-05): 470k (the original value) + 2M trim = 0.47 - 2.47M, the optimum for an expo-pair
    # emitter resistance of about 4 ohm down to 0.3 ohm (sim); the 2.7M + 1M before only fitted an ideal pair (RE = 0)
    add("R68", "R", 470e3, ("B1", "N68"), note="HF comp series R")
    add("R19", "VAR", 2e6 if e else 1e6, ("N68", "M"), NEW if e else ORIGINAL, "trim, HF" + (" (2M: wider range)" if e else ""))
    if not e:  # B2580C: the 56k runs from M straight to B1, beside R19 + R68 (review F-05 reading); euro: dropped
        add("R19A", "R", 56e3, ("B1", "M"), note="56k from M to B1, in parallel with R19 + R68")

    # ---------------- expo converter (IC3 = uA726 -> BCM847BS matched NPN pair) -------------
    # reference transistor A: base B1, collector RC (pin 9), emitter EE
    add("Q3A", "NPN_X", "", ("RC", "B1", "EE"), NEW if e else ORIGINAL,
        "IC3 BCM847BS TR1 (uA726 pins 9/1/10)")
    add("Q3B", "NPN_X", "", ("IX", "0", "EE"), NEW if e else ORIGINAL,
        "IC3 BCM847BS TR2 (uA726 pins 4/2/3)")
    add("R21", "R", 383e3 if e else 330e3, ("VP", "RC"), NEW if e else ORIGINAL,
        "Iref = (Vz - Veb)/R21" + (" = 16 uA as the original (383k with the 6.8 V D1; 330k until 2026-12-04)" if e else ""))
    add("D1", "Z68" if e else "Z6V", "1N5235" if e else "1N5233", ("NZ", "VP"), NEW if e else ORIGINAL,
        "anode NZ, cathode VP" + ("; 6.8 V since 2026-12-04: keeps the expo pair's reverse V_EB below 6 V with a low-tolerance zener (review F-08)" if e else ""))
    add("Q1", "PNP", "", ("NQ1", "RC", "NZ"), note="2N4248 (c,b,e)")
    add("R20B", "R", 24e3 if e else 33e3, ("NQ1", "VN"), NEW if e else ORIGINAL,
        "Q1 collector to -15; euro 24k keeps D1 near the original 0.47 mA (33k gave 0.34 mA; review F-13)")
    add("Q12", "NPN", "", ("VP", "NQ1", "EE"))
    add("R20", "R", 6.8e3, ("EE", "VN"))
    # FM (linear, AC): panel pot wiper -> C1 + R16 -> RC
    add("RV6", "POT", 100e3, ("FMIN", "0", "WFM"), NEW if e else ORIGINAL,
        "panel FM depth")
    add("C1", "C", 4.7e-6, ("N16", "WFM"), note="film, low leakage: its DC leakage would add to the ~16 uA reference current (SPEC 7.2)")
    add("R16", "R", 33e3, ("N16", "RC"))

    # ---------------- triangle core ----------------
    add("R26", "R", 1e3, ("VP", "M"))
    add("C2", "C", 47e-9, ("VP", "M"), note="B2580C 0.05 uF; 47 nF stock value")
    add("R25", "R", 2.49e3, ("M", "E4A"), note="1%")
    add("R28", "R", 2.49e3, ("M", "E4B"), note="1%")
    add("Q4A", "PNP_X", "", ("T0", "K4", "E4A"), NEW if e else ORIGINAL,
        "IC6 BCM857BS TR1 (ITE3802)")
    add("Q4B", "PNP_X", "", ("K4", "K4", "E4B"), NEW if e else ORIGINAL,
        "IC6 BCM857BS TR2, diode side")
    add("Q2", "NPN", "", ("T0", "B2", "IX"))
    add("Q3", "NPN", "", ("K4", "B3", "IX"))
    add("C3", "C", 4.7e-9, ("T0", "0"), note="timing; poly-carb -> C0G")
    add("R24", "R", 47e3 if e else 33e3, ("VP", "B2"), NEW if e else ORIGINAL,
        "B2 = 1.08 V at +11.3 (33k until 2026-12-04: Q2 saturated and the core latched at FREQ min, 45 C, Q5 Idss 1.0 mA / Vp -1.5 V; review F-01)")
    add("R23", "R", 4.99e3, ("B2", "0"), note="1%")
    add("R29", "R", 68e3, ("SQ", "B3"))
    add("R30", "R", 15e3, ("B3", "0"))
    add("Q5", "NJF_4339", "", ("VP", "T0", "S5"), note="buffer (d,g,s)")
    add("R31", "R", 10e3, ("S5", "B6"))
    add("R32", "R", 33e3, ("B6", "VN"))
    add("Q6", "NPN", "", ("VP", "B6", "TRI"))
    add("R33", "R", 5.6e3 if e else 6.8e3, ("TRI", "VN"), NEW if e else ORIGINAL,
        "euro 5.6k: Q6 keeps its current at the TRI negative peak on -12 V (review F-09)")
    # comparator
    add("Q7", "NPN", "", ("VP", "TRI", "EC"))
    add("Q8", "NPN", "", ("B9", "H", "EC"))
    add("R35", "R", 15e3, ("EC", "VN"))
    add("R36", "R", 3.3e3, ("VP", "B9"))
    add("Q9", "PNP", "", ("SQ", "B9", "VP"))
    add("R27", "R", (4.99e3 if e else 6.81e3), ("SQ", "H"), NEW if e else ORIGINAL, "1%; thresholds +1.96/-2.09 V")
    add("R38", "R", 2.49e3, ("H", "0"), note="1%")
    add("R39", "R", (11.5e3 if e else 15.0e3), ("H", "VN"), NEW if e else ORIGINAL, "1%")

    # ---------------- sine shaper ----------------
    add("R56", "R", 680, ("TRI", "D10"), note="matched with R57")
    add("Q10", "NJF_4339S", "", ("D10", "G10", "S10"), note="select Idss 0.7-1.2 mA")
    add("R57", "R", 680, ("S10", "0"))
    add("R54", "R", 330e3, ("TRI", "G10"), note="matched with R55")
    add("R55", "R", 330e3, ("G10", "0"))
    add("D2", "D", "1N457", ("G10", "TRI"), note="anode G10 (orientation per 258M)")
    add("D3", "D", "1N457", ("G10", "0"))
    # output mixer IC5
    add("R59", "R", 6.49e3, ("TRI", "N59"), note="B2580C 6.5k; 6.49k E96")
    add("R60", "R", 6.8e3, ("N59", "0"), note="value missing on B2580C; 6.8k per 258M")
    add("R61", "VAR", 20e3, ("N59", "SN5"), note="trim, sine shape")
    add("R62", "R", 3.3e3, ("SN5", "0"))
    add("R63", "R", 15e3, ("OUT5", "SN5"))
    add("C4", "C", 220e-12, ("OUT5", "SN5"))
    add("IC5", "U", "", ("NP5", "SN5", "OUT5"))
    add("R58", "R", 470 if shape == "saw" else 2.2e3, ("S10", "NP5"), note="* table")
    add("R53", "R", 680, ("S11", "NP5"))
    add("R65", "R", 649 if e else 650, ("OUT5", "OUT"), NEW if e else ORIGINAL)

    # ---------------- waveshaper IC4 + Q11 ----------------
    if shape == "saw":
        add("R34", "R", 150e3, ("EC", "SN4"), note="* saw")
    else:
        add("R40", "R", 330e3, ("H", "SN4"), note="* square")
    add("R41", "R", 68e3, ("O4", "SN4"))
    add("R42", "R", 10e3, ("P4", "0"), note="IC4+ to 0")
    add("IC4", "U", "", ("P4", "SN4", "O4"))
    add("Q11", "NJF_4341", "", ("O4", "G11", "S11"))
    if shape == "saw":
        add("R44", "R", 820e3, ("O4", "N45"), note="* saw")
    else:
        add("R43", "R", 820e3, ("0", "N45"), note="* square, 680k-1M")
    add("R45", "POT", 1e6, ("N45", "WS", "G11"), note="trim, shape zero")
    add("R46", "R", (374e3 if e else 470e3), ("WS", "VN"), NEW if e else ORIGINAL,
        "B2580C: 230k, 470k if necessary; sim needs 470k; x12/15")
    add("R52", "R", 680e3, ("SHIN", "WS"), note="shape CV input")
    add("R51", "R", 150e3, ("SHIN", "0"))
    add("R50", "POT", 10e3, ("VP", "0", "WSK"), note="panel WAVE SHAPE knob")
    add("R5", "R", (549e3 if e else 680e3), ("WSK", "WS"), NEW if e else ORIGINAL,
        "panel, SHAPE knob to WS; x12/15")
    add("R47", "R", 680e3, ("WS", "N47"))
    add("R48", "R", 150e3, ("N47", "0"), note="tap = test point G")
    return P
