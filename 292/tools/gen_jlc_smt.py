#!/usr/bin/env python3
"""JLCPCB SMT assembly files for the 292 channel card (card version, 2026-12-10): BOM + placement (CPL), next to the
Gerber zips (as 258), and the parts list for one module.

  fab/292-card_bom.csv, fab/292-card_cpl.csv   every SMD part of the card is on the bottom (B.Cu): order assembly on the
                                              Bottom side only; 4 cards per module
  fab/292_handfit.csv   per module, what is soldered by hand: the card's SMD parts JLCPCB does not stock in this package,
                        and every part of the control board (its back is hand-soldered, user 2026-12-10; the lamps on its
                        front); through-hole parts on both boards
  fab/292_parts.csv     the whole module's parts list (control board + 4 cards): value, footprint, quantity, spec / MPN
                        from docs/netlist.csv, LCSC part when it is on the card's JLCPCB files, where it is fitted

BOM columns as JLCPCB asks: Comment, Designator, Footprint, JLCPCB Part #. CPL: Designator, Mid X, Mid Y, Layer,
Rotation (SMD parts only, board coordinates, the same origin as the Gerbers). Written as the KiCad JLCPCB plugin
(Bouni/kicad-jlcpcb-tools) does: Mid = centre of the soldered pads, Y negated; bottom parts mirrored (180 - angle);
then the per-footprint correction ROT below.
ROT was measured on 2026-12-04 by comparing each KiCad footprint with the LCSC part's own EasyEDA footprint (which
JLCPCB's placement preview overlays); the same comparison gives 258's measured values (SOT-23 180, SOIC-8 270,
3224W 180), which checks the method.
LCSC numbers were picked on 2026-12-04 from the JLCPCB catalogue snapshot of 2026-11-22 (in stock; Basic, then
Preferred, then the largest stock). Through-hole parts (jacks, pots, toggles, LEDs, vactrols, WIMA film caps, power
header) and the test-point pads are not on these files. Still look through JLCPCB's placement preview before paying.
Run with KiCad's own python3:  .../python3 292/tools/gen_jlc_smt.py   (reads kicad/292-card.kicad_pcb, 292-control.kicad_pcb)
"""
import csv, pathlib, re
import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "fab"
R06, R12, C06, C12 = "R_0603_1608Metric", "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder", "C_0603_1608Metric", "C_1206_3216Metric_Pad1.33x1.80mm_HandSolder"

# (value on the board, KiCad footprint) -> (LCSC, what is actually bought)
LCSC = {
    # 0603 1 % thick film (UNI-ROYAL 0603WAF..., JLCPCB Basic unless noted)
    ("0R", R06): ("C21189", "0R 0603 (0603WAF0000T5E)"), ("100k", R06): ("C25803", "100k 1% 0603"),
    ("10M", R06): ("C7250", "10M 1% 0603"), ("10k", R06): ("C25804", "10k 1% 0603"),
    ("110k", R06): ("C25805", "110k 1% 0603 (Preferred)"), ("150", R06): ("C22808", "150R 1% 0603"),
    ("15k", R06): ("C22809", "15k 1% 0603"), ("1k5", R06): ("C22843", "1.5k 1% 0603"),
    ("2k2", R06): ("C4190", "2.2k 1% 0603"), ("30k", R06): ("C22984", "30k 1% 0603"),
    ("33k", R06): ("C4216", "33k 1% 0603"), ("470k", R06): ("C23178", "470k 1% 0603"),
    ("4M7", R06): ("C2930153", "4.7M 1% 0603 (FOJAN FRC0603F4704TS; the UNI-ROYAL Basic part had 9 in stock)"),
    ("4k7", R06): ("C23162", "4.7k 1% 0603"),
    # 1206 resistors (output, LED current, power entry)
    ("1k", R12): ("C4410", "1k 1% 1206"), ("330", R12): ("C17930", "330R 1% 1206 (1206W4F3300T5E)"),
    ("2R2", R12): ("C2907376", "2.2R 1% 1206 (FOJAN FRC1206F2R20TS)"),
    # capacitors
    ("100n", C06): ("C14663", "100nF 50V X7R 0603"), ("1u", C06): ("C59302", "1uF 25V X7R 0603"),
    ("100p", C06): ("C14858", "100pF 50V C0G 5% 0603"), ("22p", C06): ("C1653", "22pF 50V C0G 5% 0603"),
    ("10u", C12): ("C14860", "10uF 25V X7R 1206 (Samsung CL31B106KAHNNNE)"),
    ("220p", C12): ("C527298", "220pF 200V NP0 5% 1206 (YAGEO CC1206JRNPOABN221; = KEMET C1206C221J5GACTU class)"),
    ("4n7", C12): ("C113886", "4.7nF 50V NP0 5% 1206 (YAGEO CC1206JRNPO9BN472; = KEMET C1206C472J5GACTU class)"),
    ("22u", "CP_Elec_5x5.4"): ("C239255", "22uF 25V 5x5.4 electrolytic (VT1E220M0505)"),
    # semiconductors
    ("TL074H", "SOIC-14_3.9x8.7mm_P1.27mm"): ("C2878713", "TL074HIDR (TI)"),
    ("DG412", "SOIC-16_3.9x9.9mm_P1.27mm"): ("C553989", "DG412DY-T1-E3 (Vishay)"),
    ("78L05", "SOT-89-3"): ("C42738", "L78L05ABUTR (ST)"),
    ("1N5228B", "D_SOD-123"): ("C513125", "MMSZ5228B-7-F (Diodes)"),
    ("1N4148W", "D_SOD-123"): ("C81598", "1N4148W (ST Semtech)"),
    ("B5819W", "D_SOD-123"): ("C8598", "B5819W SL (CJ)"),
    # trimmer
    ("20k trim", "Potentiometer_Bourns_3314J_Vertical"): ("C55069", "Bourns 3314J-1-203E"),
}
# rotation correction per KiCad footprint (degrees added after the bottom mirror), from the EasyEDA footprints
ROT = {
    "SOIC-14_3.9x8.7mm_P1.27mm": 270, "SOIC-16_3.9x9.9mm_P1.27mm": 270,   # LCSC SOIC: pin 1 bottom-left vs KiCad top-left
    "Potentiometer_Bourns_3314J_Vertical": 270,   # wiper pad on the right in LCSC's footprint; its pins 1 and 3 land on
                                                  # KiCad pads 3 and 1, so the trimmer turns the other way (still 0-20k)
    # 0: R / C 0603 1206, CP_Elec_5x5.4 (pad 1 = + on both), SOD-123 (pad 1 = cathode on both), SOT-89-3 (same layout)
}
# SMD parts kept off the assembly files (no stock at JLCPCB in this package on 2026-12-04)
HAND = {("2n0", C06): "2nF C0G 0603: none in stock at JLCPCB (0805 only); fit by hand (C1/31/61/91, R3/C1 network)",
        ("910p", C12): "910pF C0G 1206: none in stock at JLCPCB (0603 only); fit by hand, KEMET C1206C911J5GACTU",
        ("PWR LED", "LED_0805_2012Metric"): "power lamp, white 0805 on the FRONT under the 2 mm light pipe: assembly is bottom only; fit by hand"}


CARDS = 4                                              # identical channel cards per module
NET = {r["ref"]: r for r in csv.DictReader(open(ROOT / "docs/netlist.csv"))}
srt = lambda s: (re.sub(r"\d.*", "", s), int(re.sub(r"\D", "", s) or 0), s)  # noqa: E731


def parts(k):
    """(ref, value, footprint, SMD?, side, footprint object) for every part of board k"""
    b = pcbnew.LoadBoard(str(ROOT / f"kicad/292-{k}.kicad_pcb"))
    for f in b.GetFootprints():
        pads = [q for q in f.Pads() if q.GetNumber()]
        smd = bool(pads) and all(q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for q in pads)
        yield f.GetReference(), f.GetValue().split(" (")[0], f.GetFPID().GetLibItemName().wx_str(), smd, "Bottom" if f.IsFlipped() else "Top", f, pads


def main():
    groups, cpl, hand, tht = {}, [], [], []
    for ref, val, name, smd, side, f, pads in parts("card"):
        if ref.startswith("TP") or ref.startswith("H"):
            continue                                   # test point = bare pad; H1 = the M3 hole
        if not smd:
            tht.append(ref)
            continue                                   # through-hole parts are fitted by hand
        key = (val, name)
        if key in HAND:
            hand.append(("card x4", ref, val, name, HAND[key]))
            continue
        assert key in LCSC, f"{ref}: no JLCPCB part for {key}"
        assert side == "Bottom", f"{ref}: SMD on the card's top side"
        lcsc, buy = LCSC[key]
        g = groups.setdefault(lcsc, [buy, [], name, lcsc])
        g[1].append(ref)
        bb = pads[0].GetBoundingBox()
        for q in pads:
            bb.Merge(q.GetBoundingBox())
        c = bb.GetCenter()
        rot = (180 - f.GetOrientation().AsDegrees() + ROT.get(name, 0)) % 360   # bottom: mirrored about the Y axis, then ROT
        cpl.append([ref, f"{pcbnew.ToMM(c.x):.4f}mm", f"{-pcbnew.ToMM(c.y):.4f}mm", side, f"{rot:g}"])
    OUT.mkdir(exist_ok=True)
    with open(OUT / "292-card_bom.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #", "Quantity"])
        for buy, refs, fpn, lcsc in sorted(groups.values(), key=lambda g: srt(sorted(g[1], key=srt)[0])):
            refs = sorted(refs, key=srt)
            w.writerow([buy, ",".join(refs), fpn, lcsc, len(refs)])
    with open(OUT / "292-card_cpl.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(sorted(cpl, key=lambda r: srt(r[0])))
    # the whole module: control board once, the card four times
    jlc = {r for g in groups.values() for r in g[1]}
    rows = {}
    for k, n in (("control", 1), ("card", CARDS)):
        for ref, val, name, smd, side, f, pads in parts(k):
            if ref.startswith("H") and k == "card":
                continue                               # the card's M3 hole
            if ref.startswith("TP"):
                continue
            if k == "card" and ref in jlc:
                where = "card: JLCPCB SMT (bottom)"
            elif k == "card":
                where = "card: by hand" + (" (SMD, " + HAND[(val, name)].split(":")[0] + ")" if (val, name) in HAND else " (through-hole)")
            else:
                where = "control board %s: by hand" % ("front" if side == "Top" else "back")
                if not smd:
                    where += " (through-hole)"
                if smd and side == "Bottom":
                    hand.append(("control", ref, val, name, "control board back, hand-soldered (user, 2026-12-10)"))
                elif smd:
                    hand.append(("control", ref, val, name, HAND.get((val, name), "front 0805 under its light pipe: hand-soldered")))
            if not smd and k == "control":
                tht.append(ref)
            nr = NET.get(ref, {})
            key = (k, val, name, where)
            r = rows.setdefault(key, [k, val, name, [], 0, nr.get("spec", "") if ref[0] != "H" else "M3 solder-in standoff, body 5.5 x 11, locating pin 4 x 1.5 (user's part)",
                                      nr.get("mpn", ""), LCSC.get((val, name), ("", ""))[0] if k == "card" and ref in jlc else "", where])
            r[3].append(ref); r[4] += n
    with open(OUT / "292_parts.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Board", "Value", "Footprint", "Designators", "Qty per module", "Spec", "MPN", "LCSC", "Fitted"])
        for r in sorted(rows.values(), key=lambda r: (r[0] != "control", srt(sorted(r[3], key=srt)[0]))):
            w.writerow([r[0], r[1], r[2], ",".join(sorted(r[3], key=srt)), r[4], r[5], r[6], r[7], r[8]])
    with open(OUT / "292_handfit.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Board", "Designator", "Value", "Footprint", "Why it is fitted by hand"])
        w.writerows(sorted(hand, key=lambda h: (h[0], srt(h[1]))))
    print(f"fab/292-card_bom.csv: {len(groups)} lines; fab/292-card_cpl.csv: {len(cpl)} placements, all bottom (x{CARDS} cards per module)")
    print(f"fab/292_handfit.csv: card {[h[1] for h in hand if h[0] != 'control']}, control board {sum(h[0] == 'control' for h in hand)} SMD parts")
    print(f"fab/292_parts.csv: {len(rows)} lines, {sum(r[4] for r in rows.values())} parts per module")
    print(f"through-hole, fitted by hand: {len(tht)} ({', '.join(sorted(tht, key=srt))})")


if __name__ == "__main__":
    main()
