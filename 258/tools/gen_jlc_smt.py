#!/usr/bin/env python3
"""JLCPCB SMT assembly files for the 258 boards: BOM + placement (CPL) per board, next to the Gerber zips.

  (the control board is not assembled: its SMD parts are on the hand-fit list, 2026-12-03)
  fab/258-vco-oneside_bom.csv, _cpl.csv               (the VCO card, one-side, 80 x 44 mm: every SMD part on the bottom)
  fab/258_handfit.csv     parts JLCPCB does not stock or should not fit: they stay off the BOM and CPL
  fallback/258-vco_bom.csv, _cpl.csv                  (the two-sided card, not ordered: kept out of fab/, 2026-12-03)

BOM columns as JLCPCB asks: Comment, Designator, Footprint, JLCPCB Part #. CPL: Designator, Mid X, Mid Y, Layer,
Rotation (SMD parts only, board coordinates, the same origin as the Gerbers). Written as the KiCad JLCPCB plugin
(Bouni/kicad-jlcpcb-tools) does: Mid = centre of the soldered pads, Y negated; bottom parts mirrored (180 - angle);
then the per-footprint correction ROT below, measured on 2026-11-30 against the LCSC parts' own EasyEDA footprints
(which JLCPCB's placement preview overlays): pin 1 / polarity mark of the KiCad footprint onto the LCSC one.
LCSC numbers below were picked from the JLCPCB catalogue (in stock, Basic / Preferred first) on 2026-11-30; the
netlist values are the parts bought (substitutions recorded in SPEC 5). Through-hole parts are not on these files.
Still look through JLCPCB's placement preview before paying.
Run with KiCad's own python3:  .../python3 258/tools/gen_jlc_smt.py   (after gen_pcb.py; it reads the boards)
"""
import csv, pathlib, re
import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
OUT = ROOT / "fab"

# (value, package in docs/netlist.csv) -> (LCSC, what is actually bought, note)
LCSC = {
    # 0805 1 % resistors
    ("100k", "0805"): ("C149504", "100k 1% 0805", ""), ("10k", "0805"): ("C17414", "10k 1% 0805", ""),
    ("11k5", "0805"): ("C2933288", "11.5k 1% 0805", ""), ("150k", "0805"): ("C17470", "150k 1% 0805", ""),
    ("15k", "0805"): ("C17475", "15k 1% 0805", ""), ("180k", "0805"): ("C17501", "180k 1% 0805", ""),
    ("1k", "0805"): ("C17513", "1k 1% 0805", ""), ("220k", "0805"): ("C17556", "220k 1% 0805", ""),
    ("270R", "0805"): ("C17590", "270R 1% 0805", ""), ("2M7", "0805"): ("C2933390", "2.7M 1% 0805", ""),
    ("2k2", "0805"): ("C17520", "2.2k 1% 0805", ""), ("2k49", "0805"): ("C2930178", "2.49k 1% 0805", ""),
    ("30k9", "0805"): ("C2933411", "30.9k 1% 0805", ""), ("330k", "0805"): ("C17629", "330k 1% 0805", ""),
    ("33k", "0805"): ("C17633", "33k 1% 0805", ""), ("47k", "0805"): ("C17713", "47k 1% 0805", ""), ("383k", "0805"): ("C17652", "383k 1% 0805", ""), ("374k", "0805"): ("C2933427", "374k 1% 0805", ""),
    ("3k3", "0805"): ("C26010", "3.3k 1% 0805", ""), ("442k", "0805"): ("C2999502", "442k 1% 0805", ""),
    ("470R", "0805"): ("C17710", "470R 1% 0805", ""), ("4k99", "0805"): ("C17677", "4.99k 1% 0805", ""),
    ("549k", "0805"): ("C2933467", "549k 1% 0805", ""), ("60k4", "0805"): ("C218645", "60.4k 1% 25ppm 0805", ""),
    ("680R", "0805"): ("C17798", "680R 1% 0805", ""), ("680k", "0805"): ("C17797", "680k 1% 0805", ""),
    ("68k", "0805"): ("C17801", "68k 1% 0805", ""), ("6k8", "0805"): ("C17772", "6.8k 1% 0805", ""),
    ("820k", "0805"): ("C2933504", "820k 1% 0805", ""), ("86k6", "0805"): ("C2933507", "86.6k 1% 0805", ""),
    ("6k49", "0805"): ("C2933484", "6.49k 1% 0805", ""),
    ("97k6", "0603"): ("C2984378", "97.6k 0.1% 25ppm 0603", ""),
    # 2026-12-04 value changes (review F-05 / F-09 / F-13)
    ("470k", "0805"): ("C17709", "470k 1% 0805", ""), ("5k6", "0805"): ("C4382", "5.6k 1% 0805", ""),
    ("24k", "0805"): ("C17575", "24k 1% 0805", ""),
    ("249k", "0805"): ("C218450", "249k 1% 25ppm thin film 0805 (ARG05FTC2493)", ""),   # R111 offset
    ("37k4", "0805"): ("C2849199", "37.4k 0.1% 25ppm 0805 (PTFR0805B37K4P9)", ""),   # R117 with the PTC + 220R (2026-12-04)
    ("220R", "0603"): ("C22962", "220R 1% 0603", ""),
    # 1206 resistors
    ("10R", "1206"): ("C17903", "10R 1% 1206", ""), ("2R2", "1206"): ("C2907376", "2.2R 1% 1206", ""),
    ("649R", "1206"): ("C414841", "649R 1% 1206", ""),
    # capacitors
    ("100n", "0805"): ("C49678", "100nF 50V X7R 0805", ""), ("1n", "0805"): ("C326940", "1nF 100V NP0 0805", ""),
    ("220p", "0805"): ("C107112", "220pF 50V NP0 0805", ""), ("33p", "0603"): ("C1663", "33pF 50V C0G 0603", ""), ("1u", "0805"): ("C28323", "1uF 50V X7R 0805", ""),
    ("47n", "0805"): ("C53134", "47nF 50V X7R 0805", ""),
    ("4.7n", "1206"): ("C393168", "4.7nF 100V C0G 5% 1206 (Murata GRM3195C2A472JA01D)",
                       ""),
    ("22u", "D5"): ("C239255", "22uF 25V 5x5.4 electrolytic", ""),
    ("10u", "D5"): ("C47023108", "10uF 25V 5x5.4 electrolytic", ""),
    # semiconductors
    ("BC847C", "SOT-23"): ("C8664", "BC847C,215 (Nexperia)", ""), ("BC857C", "SOT-23"): ("C8666", "BC857C,215 (Nexperia)", ""),
    ("MMBFJ201", "SOT-23"): ("C891687", "MMBFJ201 (onsemi)", ""), ("MMBF5485", "SOT-23"): ("C2842701", "MMBF5485 (onsemi)", ""),
    ("BAS416", "SOD-323"): ("C89953", "BAS416,115 (Nexperia)", ""), ("MMSZ5233B", "SOD-123"): ("C151381", "MMSZ5233B-7-F (Diodes)", ""), ("MMSZ5235B", "SOD-123"): ("C500786", "MMSZ5235B-7-F (Diodes)", ""),
    ("B5819W", "SOD-123"): ("C8598", "B5819W SL", ""), ("LED", "0805"): ("C34499", "KT-0805W white LED", ""),
    ("LM4040AIM3-10.0", "SOT-23"): ("C129965", "LM4040AIM3-10.0/NOPB (TI)", ""),
    # matched pairs in place of the THAT340 (2026-12-03): Nexperia's own parts (others under the same name list no matching)
    ("BCM847BS", "SOT-363"): ("C396099", "BCM847BS,115 (Nexperia)", ""),
    ("BCM857BS", "SOT-363"): ("C105887", "BCM857BS,115 (Nexperia)", ""),
    ("OPA2172IDR", "SOIC-8"): ("C545167", "OPA2172IDR (TI)", ""),
    ("TL072IDR", "SOIC-8"): ("C6962", "TL072IDR (TI)", ""),
    # trimmers
    ("20k", "Bourns 3224W"): ("C55071", "Bourns 3224W-1-203E", ""), ("100k", "Bourns 3224W"): ("C53229", "Bourns 3224W-1-104E", ""),
    ("1M", "Bourns 3224W"): ("C116319", "Bourns 3224W-1-105E", ""), ("2M", "Bourns 3224W"): ("C116323", "Bourns 3224W-1-205E", ""),
}
# rotation correction per KiCad footprint (degrees added after the bottom mirror), from the EasyEDA footprints
ROT = {
    "SOT-23": 180,               # LCSC SOT-23 has pin 1 where KiCad's (v6+) has pin 3 side: 180. (Old tables: -90, KiCad 5)
    "SOIC-8_3.9x4.9mm_P1.27mm": 270,                       # LCSC SOIC: pin 1 bottom-left vs KiCad top-left
    "SOT-363_SC-70-6": 180,      # as SOT-23 in the usual JLCPCB rotation tables; NOT measured here: check the preview (2026-12-03)
    "Potentiometer_Bourns_3224W_Vertical": 180,            # LCSC 3224W: wiper pad on the other side
    # 0: R / C 0603 0805 1206, CP_Elec_5x5.4 (pad 1 = + on both), SOD-123 / SOD-323 (pad 1 = cathode bar on both),
    # LED_0805 (LCSC numbers its pads the other way round, but its cathode mark is on KiCad's pad 1 = K side)
}
# parts kept off the assembly files on purpose (bought and fitted by hand)
HAND = {"1k PTC": "PTC 1k Vishay TFPT0603L1001F 0603 (SPEC 4.4; Taobao), not stocked by JLCPCB; fit by hand against IC103",
        "Q110": "sine-shaper JFET: select Vgs(off) 0.8-1.2 V (SPEC 7.4) before fitting; JLCPCB would fit any MMBFJ201",
        "Q111": "wave-shaper JFET: select Vgs(off) 1.0-3.2 V (review F-03, 2026-12-04; 3.2 V leaves margin at -5 % rails) before fitting; JLCPCB would fit any MMBF5485"}
# boards JLCPCB does not assemble at all: every SMD part goes to the hand-fit list, no BOM / CPL is written
HAND_BOARD = {"control": "control board is not assembled by JLCPCB (2026-12-03): fit by hand"}


def netlist():
    return {r["ref"]: r for r in csv.DictReader(open(ROOT / "docs/netlist.csv"))}


def main():
    net = netlist()
    hand = []
    for board in ("control", "vco", "vco-oneside"):
        b = pcbnew.LoadBoard(str(ROOT / f"kicad/258-{board}.kicad_pcb"))
        groups, cpl = {}, []
        for f in b.GetFootprints():
            ref = f.GetReference()
            pads = [q for q in f.Pads() if q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
            if ref not in net or not pads or len(pads) != len([q for q in f.Pads() if q.GetNumber()]):
                continue                               # through-hole parts are fitted by hand
            r = net[ref]
            why = HAND_BOARD.get(board) or HAND.get(r["value"]) or HAND.get(ref) or (HAND["1k PTC"] if "PTC" in r["part"] else None)
            key = (r["value"], r["package"])
            if not why and LCSC.get(key, (None,))[0] is None:
                why = LCSC[key][2] if key in LCSC else "no JLCPCB part chosen"
            if why:
                hand.append((board, ref, r["value"], r["package"], why))
                continue
            lcsc, buy, note = LCSC[key]
            name = f.GetFPID().GetLibItemName().wx_str()
            g = groups.setdefault(lcsc, [buy, [], name, lcsc, note])
            g[1].append(ref)
            bb = pads[0].GetBoundingBox()
            for q in pads:
                bb.Merge(q.GetBoundingBox())
            c = bb.GetCenter()
            rot = f.GetOrientation().AsDegrees()
            if f.IsFlipped():
                rot = 180 - rot                        # bottom: mirrored about the Y axis
            rot = (rot + ROT.get(name, 0)) % 360
            cpl.append([ref, f"{pcbnew.ToMM(c.x):.4f}mm", f"{-pcbnew.ToMM(c.y):.4f}mm",
                        "Bottom" if f.IsFlipped() else "Top", f"{rot:g}"])
        key = lambda s: (re.sub(r"\d.*", "", s), int(re.sub(r"\D", "", s) or 0), s)  # noqa: E731
        if board in HAND_BOARD:
            for p in (OUT / f"258-{board}_bom.csv", OUT / f"258-{board}_cpl.csv"):
                p.unlink(missing_ok=True)              # no assembly files for this board: remove stale ones
            print(f"{board}: not assembled, {sum(h[0] == board for h in hand)} SMD parts on the hand-fit list")
            continue
        out = OUT if board != "vco" else ROOT / "fallback"
        out.mkdir(exist_ok=True)
        with open(out / f"258-{board}_bom.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #", "Quantity", "Note"])
            for buy, refs, fpn, lcsc, note in sorted(groups.values(), key=lambda g: key(sorted(g[1], key=key)[0])):
                refs = sorted(refs, key=key)
                w.writerow([buy, ",".join(refs), fpn, lcsc, len(refs), note])
        with open(out / f"258-{board}_cpl.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
            for row in sorted(cpl, key=lambda r: key(r[0])):
                w.writerow(row)
        sides = {sd: sum(r[3] == sd for r in cpl) for sd in ("Top", "Bottom")}
        print(f"{out.name}/258-{board}_bom.csv: {len(groups)} lines, {len(cpl)} placements (top {sides['Top']}, bottom {sides['Bottom']})")
    with open(OUT / "258_handfit.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Board", "Designator", "Value", "Package", "Why it is not on the JLCPCB files"])
        w.writerows(h for h in hand if h[0] != "vco")         # the boards ordered from fab/ only
    print("fab/258_handfit.csv:", [h[1] for h in hand if h[0] != "vco"])


if __name__ == "__main__":
    main()
