#!/usr/bin/env python3
"""JLCPCB SMT assembly files for the 281 boards: BOM + placement (CPL) per board, next to the Gerber zips (as 292).

  fab/281-control_bom.csv, _cpl.csv   control board: SMD parts on the rear (B.Cu) only; the 9 front lamps are hand-fit
  fab/281-main_bom.csv, _cpl.csv      main board: every SMD part on the rear (B.Cu)
  fab/281_handfit.csv                 SMD parts kept off the BOM / CPL (not stocked by JLCPCB, or on the front)
  -> order assembly on the Bottom side only, for both boards

BOM columns as JLCPCB asks: Comment, Designator, Footprint, JLCPCB Part #. CPL: Designator, Mid X, Mid Y, Layer,
Rotation (SMD parts only, board coordinates, the same origin as the Gerbers). Written as the KiCad JLCPCB plugin
(Bouni/kicad-jlcpcb-tools) does: Mid = centre of the soldered pads, Y negated; bottom parts mirrored (180 - angle);
then the per-footprint correction ROT below, the values measured for 258 (2026-11-30) and 292 (2026-12-04) against
the LCSC parts' own EasyEDA footprints.
LCSC numbers were picked on 2026-12-06 from the JLCPCB catalogue snapshot of 2026-11-22 (stock >= 200; Basic, then
Preferred, then the largest stock; BAS416 is Nexperia as in 258, for its leakage spec). Through-hole parts (jacks,
pots, switches, headers, sockets, trimmers, power header) are not on these files. Still look through JLCPCB's
placement preview before paying.
Run with KiCad's own python3:  .../python3 281/tools/gen_jlc_smt.py   (only reads kicad/281-control / 281-main)
"""
import csv, pathlib, re
import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "fab"
R06, R08, R12 = "R_0603_1608Metric", "R_0805_2012Metric", "R_1206_3216Metric"
C06, C08, C12 = "C_0603_1608Metric", "C_0805_2012Metric", "C_1206_3216Metric"
SOD1, SOD3, SO14 = "D_SOD-123", "D_SOD-323", "SOIC-14_3.9x8.7mm_P1.27mm"

# (value on the board, KiCad footprint) -> (LCSC, what is actually bought)
LCSC = {
    # 0603 1 % thick film (UNI-ROYAL 0603WAF..., JLCPCB Basic unless noted)
    ("100k", R06): ("C25803", "100k 1% 0603"), ("10k", R06): ("C25804", "10k 1% 0603"),
    ("1M", R06): ("C22935", "1M 1% 0603"), ("22k", R06): ("C31850", "22k 1% 0603"),
    ("2k2", R06): ("C4190", "2.2k 1% 0603"), ("3k3", R06): ("C22978", "3.3k 1% 0603"),
    ("15k", R06): ("C22809", "15k 1% 0603"), ("1k", R06): ("C21190", "1k 1% 0603"),
    ("1k5", R06): ("C22843", "1.5k 1% 0603"), ("22", R06): ("C23345", "22R 0603 (0603WAF220JT5E)"),
    ("33", R06): ("C23140", "33R 0603 (0603WAF330JT5E)"), ("33k", R06): ("C4216", "33k 1% 0603"),
    ("4.7k", R06): ("C23162", "4.7k 1% 0603"), ("470k", R06): ("C23178", "470k 1% 0603"),
    ("47k", R06): ("C25819", "47k 1% 0603"), ("49.9k", R06): ("C23184", "49.9k 1% 0603"),
    ("680", R06): ("C23228", "680R 1% 0603"), ("68k", R06): ("C23231", "68k 1% 0603"),
    ("6k8", R06): ("C23212", "6.8k 1% 0603"), ("2M2", R06): ("C22938", "2.2M 1% 0603 (Preferred)"),
    # 0603 1 % Extended (E96 values)
    ("15k8", R06): ("C2960716", "15.8k 1% 0603 (FOJAN FRC0603F1582TS)"),
    ("12k1", R06): ("C2930059", "12.1k 1% 0603 (FOJAN FRC0603F1212TS)"),
    ("16k5", R06): ("C22812", "16.5k 1% 0603 (0603WAF1652T5E)"),
    ("215k", R06): ("C22954", "215k 1% 0603 (0603WAF2153T5E)"),
    ("30k1", R06): ("C137745", "30.1k 1% 0603 (YAGEO RC0603FR-0730K1L)"),
    ("9k76", R06): ("C2933269", "9.76k 1% 0603 (FOJAN FRC0603F9761TS)"),
    # 0805 / 1206
    ("1k", R08): ("C17513", "1k 1% 0805 0.125W"), ("470", R08): ("C17710", "470R 1% 0805 0.125W"),
    ("4.7M", R08): ("C2933449", "4.7M 1% 0805 (FOJAN FRC0805F4704TS)"),
    ("2R2", R12): ("C2907376", "2.2R 1% 1206 0.25W (FOJAN FRC1206F2R20TS)"),
    # capacitors
    ("100n", C06): ("C14663", "100nF 50V X7R 0603"), ("1u", C08): ("C28323", "1uF 50V X7R 0805 (Samsung CL21B105KBFNNNE)"),
    ("10n", C12): ("C326648", "10nF 50V NP0 5% 1206 (YAGEO CC1206JKNPO9BN103)"),
    ("47n", C12): ("C21812", "47nF 50V C0G 5% 1206 (Murata GRM31M5C1H473JA01L)"),
    ("220n", "C_PPS_Panasonic_ECHU_6041"): ("C569856", "220nF 50V PPS 2% 2416 (Panasonic ECHU1H224GX9; netlist ECHU1H224JX9 5%)"),
    ("10u", "CP_Elec_5x5.4"): ("C30110", "10uF 35V 5x5.4 electrolytic (RVT1V100M0505)"),
    # semiconductors
    ("BAS416", SOD3): ("C89953", "BAS416,115 (Nexperia)"),
    ("B5819W", SOD1): ("C8598", "B5819W SL (CJ)"),
    ("BZT52C10", SOD1): ("C19077408", "BZT52C10 (hongjiacheng, Preferred)"),
    ("BZT52C9V1", SOD1): ("C19077407", "BZT52C9V1 (hongjiacheng, Preferred)"),
    ("BZT52C7V5", SOD1): ("C19077405", "BZT52C7V5 (hongjiacheng, Preferred)"),
    ("MMBT3904", "SOT-23"): ("C20526", "MMBT3904 (CJ)"),
    ("MMBF4393", "SOT-23"): ("C152291", "MMBF4393LT1G (onsemi)"),
    ("LM4040-5.0", "SOT-23"): ("C140239", "LM4040AIM3-5.0/NOPB (TI)"),
    ("TL074H", SO14): ("C2878713", "TL074HIDR (TI)"),
    ("CD4001B", SO14): ("C49967", "CD4001BM96 (TI)"),
    ("CD4066B", SO14): ("C54755", "CD4066BM96 (TI)"),
    ("LM13700", "SOIC-16_3.9x9.9mm_P1.27mm"): ("C174050", "LM13700MX/NOPB (TI)"),
}
# rotation correction per KiCad footprint (degrees added after the bottom mirror), from the EasyEDA footprints
ROT = {
    "SOT-23": 180,                                                  # 258, measured
    "SOIC-8_3.9x4.9mm_P1.27mm": 270, SO14: 270, "SOIC-16_3.9x9.9mm_P1.27mm": 270,   # 258 / 292, measured
    "SOT-363_SC-70-6": 180,                                         # hand-fit here
    # 0: R / C 0603 0805 1206, PPS 6041 (no polarity), CP_Elec_5x5.4 (pad 1 = + on both), SOD-123 / SOD-323
    # (pad 1 = cathode on both)
}
# SMD parts kept off the assembly files, by value (no stock at JLCPCB on the 2026-11-22 snapshot, or not on the rear)
HAND = {
    "PMP5201Y": "Nexperia PNP/PNP matched pair: not stocked by JLCPCB (BCM857BS has another pinout); buy from Mouser / DigiKey",
    "TL072H": "TL072HIDR: not stocked by JLCPCB; buy from Mouser / DigiKey (TL072IDR C6962 fits the pads but is the older die)",
    "180n": "Panasonic ECHU1H184GX9 PPS 2% (6041): not stocked by JLCPCB; buy from Mouser / DigiKey",
    "M3 SMT standoff": "SMT standoff M3 D5.5 x 11 (Taobao 655855111684): solder by hand after assembly",
}
LED = {"red": "red 0805 (e.g. NationStar NCD0805R1, LCSC C84256)", "amber": "amber 0805 (e.g. NationStar NCD0805O1 610 nm, LCSC C84262)",
       "white": "white 0805 (e.g. KENTO KT-0805W, LCSC C34499)"}


def spec():
    return {r["ref"]: r["spec"] for r in csv.DictReader(open(ROOT / "docs/netlist.csv"))}


def main():
    sp = spec()
    srt = lambda s: (re.sub(r"\d.*", "", s), int(re.sub(r"\D", "", s) or 0), s)  # noqa: E731
    hand, report = [], []
    OUT.mkdir(exist_ok=True)
    for board in ("control", "main"):
        b = pcbnew.LoadBoard(str(ROOT / f"kicad/281-{board}.kicad_pcb"))
        groups, cpl, tht = {}, [], []
        for f in b.GetFootprints():
            ref = f.GetReference()
            pads = [q for q in f.Pads() if q.GetNumber()]
            if not pads or any(q.GetAttribute() != pcbnew.PAD_ATTRIB_SMD for q in pads):
                tht.append(ref)
                continue                               # through-hole parts are fitted by hand
            name = f.GetFPID().GetLibItemName().wx_str()
            val = f.GetValue()
            if val in HAND:
                hand.append((board, ref, val, name, HAND[val]))
                continue
            if not f.IsFlipped():                      # front: the panel lamps under the light pipes
                colour = next(c for c in LED if sp[ref].startswith(c))
                hand.append((board, ref, val, name, f"front lamp, {LED[colour]}, under the 2 mm light pipe: assembly is bottom only"))
                continue
            key = (val, name)
            assert key in LCSC, f"{board} {ref}: no JLCPCB part for {key}"
            lcsc, buy = LCSC[key]
            g = groups.setdefault(lcsc, [buy, [], name, lcsc])
            g[1].append(ref)
            bb = pads[0].GetBoundingBox()
            for q in pads:
                bb.Merge(q.GetBoundingBox())
            c = bb.GetCenter()
            rot = (180 - f.GetOrientation().AsDegrees() + ROT.get(name, 0)) % 360   # bottom: mirrored about the Y axis
            cpl.append([ref, f"{pcbnew.ToMM(c.x):.4f}mm", f"{-pcbnew.ToMM(c.y):.4f}mm", "Bottom", f"{rot:g}"])
        with open(OUT / f"281-{board}_bom.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #", "Quantity"])
            for buy, refs, fpn, lcsc in sorted(groups.values(), key=lambda g: srt(sorted(g[1], key=srt)[0])):
                refs = sorted(refs, key=srt)
                w.writerow([buy, ",".join(refs), fpn, lcsc, len(refs)])
        with open(OUT / f"281-{board}_cpl.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
            w.writerows(sorted(cpl, key=lambda r: srt(r[0])))
        report.append(f"fab/281-{board}_bom.csv: {len(groups)} lines; _cpl.csv: {len(cpl)} placements, all Bottom; "
                      f"through-hole {len(tht)}")
    with open(OUT / "281_handfit.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Board", "Designator", "Value", "Footprint", "Why it is not on the JLCPCB files"])
        w.writerows(sorted(hand, key=lambda h: (h[0], srt(h[1]))))
    print("\n".join(report))
    print("fab/281_handfit.csv:", [f"{h[0]}:{h[1]}" for h in sorted(hand, key=lambda h: (h[0], srt(h[1])))])


if __name__ == "__main__":
    main()
