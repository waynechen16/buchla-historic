#!/usr/bin/env python3
"""JLCPCB SMT assembly files for the 206 boards: BOM + placement (CPL) per board, next to the Gerber zips.

  fab/206-main_bom.csv, _cpl.csv     main board (every SMD part on the bottom)
  fab/206-panel_bom.csv, _cpl.csv    faceplate (the slot lights on its back)
  fab/206_handfit.csv                SMD parts kept off the JLCPCB files on purpose (bought and fitted by hand:
                                     the slot-light LEDs PD1-PD12, 2026-12-06)
  docs/bom/206_<board>_jlc_estimate.csv  catalogue price for the order (BOARDS boards), read from the local copy of
                                     the JLCPCB parts database; gen_ibom.py shows it until a real cart is read into
                                     docs/bom/206_<board>_jlc_quote.csv (same columns as 258's)

BOM columns as JLCPCB asks: Comment, Designator, Footprint, JLCPCB Part #. CPL: Designator, Mid X, Mid Y, Layer,
Rotation (SMD parts only, board coordinates, the same origin as the Gerbers). Written as 258/tools/gen_jlc_smt.py does
(and the KiCad JLCPCB plugin, Bouni/kicad-jlcpcb-tools): Mid = centre of the soldered pads, Y negated; bottom parts
mirrored (180 - angle); then the per-footprint correction ROT. Test points and through-hole parts are not on these files.
LCSC numbers picked from the JLCPCB catalogue on 2026-12-06 (local database of 2026-11-22: in stock, Basic first).
Still look through JLCPCB's placement preview before paying.
Run with KiCad's own python3:  .../python3 206/tools/gen_jlc_smt.py   (it reads the boards)
"""
import csv, json, pathlib, re, sqlite3
import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "fab"
BOARDS = 5                                     # boards per order (JLCPCB's smallest)
PCB = {"main": "206", "panel": "206-panel"}
DB = pathlib.Path.home() / "Library/Application Support/kicad-mcp/jlcpcb_parts.db"

# (value on the board, KiCad footprint) -> (LCSC, what is bought, note)
R0805, C0805, R1206 = ("R_0805_2012Metric_Pad1.20x1.40mm_HandSolder", "C_0805_2012Metric_Pad1.18x1.45mm_HandSolder",
                       "R_1206_3216Metric_Pad1.30x1.75mm_HandSolder")
LCSC = {
    ("68k", R0805): ("C17801", "68k 1% 0805", ""), ("100k", R0805): ("C149504", "100k 1% 0805", ""),
    ("33k", R0805): ("C17633", "33k 1% 0805", ""), ("10k", R0805): ("C17414", "10k 1% 0805", ""),
    ("15k", R0805): ("C17475", "15k 1% 0805", ""), ("4k7", R0805): ("C17673", "4.7k 1% 0805", ""),
    ("0R", R0805): ("C17477", "0R 0805", "0R only; never 2.2R (crosstalk)"),
    ("470", R1206): ("C4502", "470R 1% 1206 0.25W", "output short"), ("10R", R1206): ("C17903", "10R 1% 1206 0.25W", "inrush pulse"),
    ("100p", C0805): ("C1790", "100pF 50V C0G 0805", ""), ("47p", C0805): ("C14857", "47pF 50V C0G 0805", ""),
    ("1u", C0805): ("C28323", "1uF 50V X7R 0805", ""),
    ("10u", "CP_Elec_5x5.4"): ("C445058", "10uF 35V 5x5.4 electrolytic (UWT1V100MCL1GB)", ""),
    ("B5819W", "D_SOD-123"): ("C8598", "B5819W SL", ""),
    ("TL074H", "SOIC-14_3.9x8.7mm_P1.27mm"): ("C2878713", "TL074HIDR (TI)", "not TL074 / TL074C"),
    # faceplate back (the LED line is the fallback if JLCPCB should fit them: PD1-PD12 are on HAND since 2026-12-06)
    ("white side-view", "LED_Kingbright_APA1606_1.6x0.6mm_Horizontal"):
        ("C965866", "XL-1606UWC (XINGLIGHT) side-view white 1.7x0.6x1.1", "flat front face: 0.6 mm further from the guide than the APA1606 lens"),
    ("2x2 socket", "PinSocket_2x02_P2.54mm_Vertical_SMD"): ("C19268771", "XDM254-2-02-S-8.5-G0 2x2 female 2.54 SMD, 8.5 mm", ""),
}
# rotation correction per KiCad footprint (degrees added after the bottom mirror)
ROT = {
    "SOIC-14_3.9x8.7mm_P1.27mm": 270,   # as SOIC-8 on the 258 VCO card (measured there 2026-11-30): LCSC pin 1 bottom-left
    # 0: R / C 0805 1206, CP_Elec_5x5.4 (pad 1 = +), D_SOD-123 (pad 1 = cathode on both), the 2x2 socket (symmetric);
    # the side-view LED is NOT measured: check its lens faces the slot in the preview
}
# ref -> why it is fitted by hand (taken off the JLCPCB BOM / CPL, listed in fab/206_handfit.csv)
HAND = {f"PD{i}": "XINGLIGHT XL-1606UWC white side-view bought on Taobao (2026-12-06), fitted by hand" for i in range(1, 13)}


def main():
    hand, est = [], {}
    key = lambda s: (re.sub(r"\d.*", "", s), int(re.sub(r"\D", "", s) or 0), s)  # noqa: E731
    for board, name in PCB.items():
        b = pcbnew.LoadBoard(str(ROOT / f"kicad/{name}.kicad_pcb"))
        groups, cpl = {}, []
        for f in b.GetFootprints():
            ref = f.GetReference()
            pads = [q for q in f.Pads() if q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
            if ref.startswith("TP") or not pads or len(pads) != len([q for q in f.Pads() if q.GetNumber()]):
                continue                               # test points, through-hole parts: not assembled
            fpn = f.GetFPID().GetLibItemName().wx_str()
            k = (f.GetValue(), fpn)
            why = HAND.get(ref) or (None if k in LCSC else "no JLCPCB part chosen")
            if why:
                hand.append((board, ref, f.GetValue(), fpn, why))
                continue
            lcsc, buy, note = LCSC[k]
            groups.setdefault(lcsc, [buy, [], fpn, lcsc, note])[1].append(ref)
            bb = pads[0].GetBoundingBox()
            for q in pads:
                bb.Merge(q.GetBoundingBox())
            c = bb.GetCenter()
            rot = f.GetOrientation().AsDegrees()
            if f.IsFlipped():
                rot = 180 - rot                        # bottom: mirrored about the Y axis
            rot = (rot + ROT.get(fpn, 0)) % 360
            cpl.append([ref, f"{pcbnew.ToMM(c.x):.4f}mm", f"{-pcbnew.ToMM(c.y):.4f}mm",
                        "Bottom" if f.IsFlipped() else "Top", f"{rot:g}"])
        OUT.mkdir(exist_ok=True)
        with open(OUT / f"206-{board}_bom.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #", "Quantity", "Note"])
            for buy, refs, fpn, lcsc, note in sorted(groups.values(), key=lambda g: key(sorted(g[1], key=key)[0])):
                refs = sorted(refs, key=key)
                w.writerow([buy, ",".join(refs), fpn, lcsc, len(refs), note])
        with open(OUT / f"206-{board}_cpl.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
            w.writerows(sorted(cpl, key=lambda r: key(r[0])))
        sides = {sd: sum(r[3] == sd for r in cpl) for sd in ("Top", "Bottom")}
        print(f"fab/206-{board}_bom.csv: {len(groups)} lines, {len(cpl)} placements (top {sides['Top']}, bottom {sides['Bottom']})")
        est[board] = {g[3]: len(g[1]) for g in groups.values()}
    with open(OUT / "206_handfit.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Board", "Designator", "Value", "Footprint", "Why it is not on the JLCPCB files"])
        hand.sort(key=lambda h: (h[0], key(h[1])))
        w.writerows(hand)
    print("fab/206_handfit.csv:", [h[1] for h in hand])
    if not DB.exists():
        print("no local JLCPCB database: catalogue estimate not written"); return
    con = sqlite3.connect(DB)
    for board, parts in est.items():
        p = ROOT / f"docs/bom/206_{board}_jlc_estimate.csv"
        with open(p, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["LCSC", "Type", "Qty ordered", "Ext. Price USD", "MPN", "Stock"])
            for lcsc, n in sorted(parts.items()):
                typ, mpn, stock, pj = con.execute("select library_type,mfr_part,stock,price_json from components where lcsc=?", (lcsc,)).fetchone()
                q = n * BOARDS
                unit = [t["price"] for t in sorted(json.loads(pj), key=lambda t: t["qty"]) if t["qty"] <= q][-1]
                w.writerow([lcsc, typ, q, f"{unit * q:.4f}", mpn, stock])
        print("wrote", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
