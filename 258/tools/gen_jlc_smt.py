#!/usr/bin/env python3
"""JLCPCB SMT assembly files for the 258 boards: BOM + placement (CPL) per board, next to the Gerber zips.

  fab/258-control_bom.csv, fab/258-control_cpl.csv
  fab/258-vco_bom.csv,     fab/258-vco_cpl.csv        (one card; order 2 per module)
  fab/258_handfit.csv     parts JLCPCB does not stock or should not fit: they stay off the BOM and CPL

BOM columns as JLCPCB asks: Comment, Designator, Footprint, JLCPCB Part #. CPL: Designator, Mid X, Mid Y, Layer,
Rotation, from KiCad's position file (SMD parts only, board coordinates, the same origin as the Gerbers).
LCSC numbers below were picked from the JLCPCB catalogue (in stock, Basic / Preferred first) on 2026-11-30; the
netlist values are the parts bought (substitutions recorded in SPEC 5). Through-hole parts are not on these files.
Rotations are KiCad's: JLCPCB's placement preview must be checked before paying (see SPEC 8).
Run:  python3 -I 258/tools/gen_jlc_smt.py   (after gen_pcb.py; it reads the boards)
"""
import csv, pathlib, re, subprocess, tempfile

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
    ("33k", "0805"): ("C17633", "33k 1% 0805", ""), ("374k", "0805"): ("C2933427", "374k 1% 0805", ""),
    ("3k3", "0805"): ("C26010", "3.3k 1% 0805", ""), ("442k", "0805"): ("C2999502", "442k 1% 0805", ""),
    ("470R", "0805"): ("C17710", "470R 1% 0805", ""), ("4k99", "0805"): ("C17677", "4.99k 1% 0805", ""),
    ("549k", "0805"): ("C2933467", "549k 1% 0805", ""), ("60k4", "0805"): ("C218645", "60.4k 1% 25ppm 0805", ""),
    ("680R", "0805"): ("C17798", "680R 1% 0805", ""), ("680k", "0805"): ("C17797", "680k 1% 0805", ""),
    ("68k", "0805"): ("C17801", "68k 1% 0805", ""), ("6k8", "0805"): ("C17772", "6.8k 1% 0805", ""),
    ("820k", "0805"): ("C2933504", "820k 1% 0805", ""), ("86k6", "0805"): ("C2933507", "86.6k 1% 0805", ""),
    ("6k49", "0805"): ("C2933484", "6.49k 1% 0805", ""),
    ("97k6", "0603"): ("C2984378", "97.6k 0.1% 25ppm 0603", ""),
    # 1206 resistors
    ("10R", "1206"): ("C17903", "10R 1% 1206", ""), ("2R2", "1206"): ("C2907376", "2.2R 1% 1206", ""),
    ("649R", "1206"): ("C414841", "649R 1% 1206", ""),
    # capacitors
    ("100n", "0805"): ("C49678", "100nF 50V X7R 0805", ""), ("1n", "0805"): ("C326940", "1nF 100V NP0 0805", ""),
    ("220p", "0805"): ("C107112", "220pF 50V NP0 0805", ""), ("1u", "0805"): ("C28323", "1uF 50V X7R 0805", ""),
    ("47n", "0805"): ("C53134", "47nF 50V X7R 0805", ""),
    ("4.7n", "1206"): ("C393168", "4.7nF 100V C0G 5% 1206 (Murata GRM3195C2A472JA01D)",
                       ""),
    ("22u", "D5"): ("C239255", "22uF 25V 5x5.4 electrolytic", ""),
    ("10u", "D5"): ("C47023108", "10uF 25V 5x5.4 electrolytic", ""),
    # semiconductors
    ("BC847C", "SOT-23"): ("C8664", "BC847C,215 (Nexperia)", ""), ("BC857C", "SOT-23"): ("C8666", "BC857C,215 (Nexperia)", ""),
    ("MMBFJ201", "SOT-23"): ("C891687", "MMBFJ201 (onsemi)", ""), ("MMBF5485", "SOT-23"): ("C2842701", "MMBF5485 (onsemi)", ""),
    ("BAS416", "SOD-323"): ("C89953", "BAS416,115 (Nexperia)", ""), ("MMSZ5233B", "SOD-123"): ("C151381", "MMSZ5233B-7-F (Diodes)", ""),
    ("B5819W", "SOD-123"): ("C8598", "B5819W SL", ""), ("LED", "0805"): ("C34499", "KT-0805W white LED", ""),
    ("LM4040AIM3-10.0", "SOT-23"): ("C129965", "LM4040AIM3-10.0/NOPB (TI)", ""),
    ("OPA2172IDR", "SOIC-8"): ("C545167", "OPA2172IDR (TI)", ""),
    ("TL072IDR", "SOIC-8"): ("C6962", "TL072IDR (TI)", ""),
    # trimmers
    ("20k", "Bourns 3224W"): ("C55071", "Bourns 3224W-1-203E", ""), ("100k", "Bourns 3224W"): ("C53229", "Bourns 3224W-1-104E", ""),
    ("1M", "Bourns 3224W"): ("C116319", "Bourns 3224W-1-105E", ""),
}
# parts kept off the assembly files on purpose (bought and fitted by hand)
HAND = {"THAT340S14-U": "THAT Corporation part, not stocked by JLCPCB; SOIC-14, fit by hand (or consign)",
        "1k PTC": "PTC 1k 3300 ppm/K 0603 (SPEC 7.3), not stocked by JLCPCB; fit by hand against IC103",
        "Q110": "sine-shaper JFET: select Vgs(off) 0.8-1.2 V (SPEC 7.4) before fitting; JLCPCB would fit any MMBFJ201"}


def netlist():
    return {r["ref"]: r for r in csv.DictReader(open(ROOT / "docs/netlist.csv"))}


def main():
    net = netlist()
    hand = []
    for board in ("control", "vco"):
        with tempfile.TemporaryDirectory() as d:
            pos = pathlib.Path(d) / "p.csv"
            subprocess.run([CLI, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--smd-only",
                            "-o", str(pos), str(ROOT / f"kicad/258-{board}.kicad_pcb")], check=True, capture_output=True)
            parts = list(csv.DictReader(open(pos)))
        groups, cpl = {}, []
        for p in parts:
            r = net[p["Ref"]]
            why = HAND.get(r["value"]) or HAND.get(p["Ref"]) or (HAND["1k PTC"] if "PTC" in r["part"] else None)
            key = (r["value"], r["package"])
            if not why and LCSC.get(key, (None,))[0] is None:
                why = LCSC[key][2] if key in LCSC else "no JLCPCB part chosen"
            if why:
                hand.append((board, p["Ref"], r["value"], r["package"], why))
                continue
            lcsc, buy, note = LCSC[key]
            g = groups.setdefault(lcsc, [buy, [], p["Package"], lcsc, note])
            g[1].append(p["Ref"])
            cpl.append([p["Ref"], f"{float(p['PosX']):.4f}mm", f"{float(p['PosY']):.4f}mm",
                        "Top" if p["Side"] == "top" else "Bottom", f"{float(p['Rot']) % 360:g}"])
        key = lambda s: (re.sub(r"\d.*", "", s), int(re.sub(r"\D", "", s) or 0), s)  # noqa: E731
        with open(OUT / f"258-{board}_bom.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #", "Quantity", "Note"])
            for buy, refs, fpn, lcsc, note in sorted(groups.values(), key=lambda g: key(sorted(g[1], key=key)[0])):
                refs = sorted(refs, key=key)
                w.writerow([buy, ",".join(refs), fpn, lcsc, len(refs), note])
        with open(OUT / f"258-{board}_cpl.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
            for row in sorted(cpl, key=lambda r: key(r[0])):
                w.writerow(row)
        sides = {s: sum(r[3] == s for r in cpl) for s in ("Top", "Bottom")}
        print(f"fab/258-{board}_bom.csv: {len(groups)} lines, {len(cpl)} placements (top {sides['Top']}, bottom {sides['Bottom']})")
    with open(OUT / "258_handfit.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Board", "Designator", "Value", "Package", "Why it is not on the JLCPCB files"])
        w.writerows(hand)
    print("fab/258_handfit.csv:", [h[1] for h in hand])


if __name__ == "__main__":
    main()
