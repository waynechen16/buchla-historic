"""281 footprints that are drawn here, not taken from KiCad (2026-12-09). Used by gen_kicad.py; run alone to rewrite them:
    python3 -I 281/tools/fp_281.py

SW_Salecom_T812_PCB  Salecom T812-SEB (T80-T SP3T on-on-on) soldered to the control board front. From the maker's drawing
    SWT812-007 rev 3: body 11.43 x 12.70, 8.89 deep (the 10 mm panel-board gap leaves 1.1 mm under the panel), solder lugs
    3.96 beyond the body, 0.76 thick, 3 x 2 at 4.70 (along the throw) x 4.83. Lug width is not dimensioned (about 2-3 mm
    by the drawing scale): plated slots 3.4 x 1.2 take up to 3.1 mm. Origin = bushing centre (panel hole 6.35).
    Seen from the front with the keyway down: lugs 1 4 / 2 5 / 3 6 (right column 1 2 3 at x +2.415, left 4 5 6), so the
    lever up gives 2-3, 5-6 = cycle (lug 6). Confirm on a sample before ordering (SPEC 8.2).
    Pads carry the SW_SP3T symbol pins: 3 = common (lug 2), 1 = cycle (lug 6), 2 = trans (lug 4), 4 = sust (lug 1);
    lugs 3 and 5 are both pad "5" (no net) joined by a copper bridge in the pad itself (the old jumper wire).
    3D: Salecom_T812-SEBQ-T1.step from tools/gen_t812_step.py (the maker's T80-T model reshaped to the T812 drawing).
Potentiometer_Alpha_RV09AF-40_Single_Vertical  Alpha RV09AF-40 9 mm vertical snap-in pot (no bushing), drawn from the
    datasheet: pins 0 / 2.5 / 5, shaft AND legs on the line 7.0 from the pins (legs 8.8 apart). Until 2026-12-09 this was the
    RD901F with moved legs, which left the shaft at 7.5 - 0.5 mm off; the maker's STEP (RV09AF-40-20K, user 2026-12-09) and
    the drawing both put it at 7.0. 3D: that STEP (knurled 20K shaft; the ordered 20F has a D shaft, same length)."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
FPD = ROOT / "kicad/281.pretty"
SS = pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport")

LX, LY = 4.83 / 2, 4.70                                   # lug column half-pitch, row pitch
LUG = {1: (LX, -LY), 2: (LX, 0), 3: (LX, LY), 4: (-LX, -LY), 5: (-LX, 0), 6: (-LX, LY)}   # front view, keyway down
PAD = {2: "3", 6: "1", 4: "2", 1: "4"}                    # lug -> symbol pin (Switch:SW_SP3T via kicad_map: C=3, 1, 2, 3->4)
BODY = (11.43 / 2, 12.70 / 2)


def t812():
    o = ['(footprint "SW_Salecom_T812_PCB"', "\t(version 20241229)", '\t(generator "fp_281")', '\t(layer "F.Cu")',
         '\t(descr "Salecom T812-SEB (T80-T SP3T on-on-on) on the board: body 11.43 x 12.70 x 8.89, solder lugs through plated '
         'slots 3.4 x 1.2, 3 x 2 at 4.70 x 4.83; keyway down, lever up = lugs 2-3 5-6 (cycle). Lugs 3-5 bridged. Panel hole 6.35")',
         "\t(attr through_hole)",
         '\t(property "Reference" "REF**" (at 0 -7.4 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '\t(property "Value" "SW_Salecom_T812_PCB" (at 0 7.6 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         f'\t(fp_rect (start {-BODY[0]} {-BODY[1]}) (end {BODY[0]} {BODY[1]}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))',
         f'\t(fp_rect (start {-BODY[0]-.25:.3f} {-BODY[1]-.1:.2f}) (end {BODY[0]+.25:.3f} {BODY[1]+.1:.2f}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))',
         f'\t(fp_rect (start {-BODY[0]-.15:.3f} {-BODY[1]-.12:.2f}) (end {BODY[0]+.15:.3f} {BODY[1]+.12:.2f}) (stroke (width 0.12) (type solid)) (fill no) (layer "F.SilkS"))',
         f'\t(fp_poly (pts (xy -0.6 {BODY[1]-.6:.2f}) (xy 0.6 {BODY[1]-.6:.2f}) (xy 0 {BODY[1]-1.6:.2f})) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))',   # keyway mark (down)
         '\t(fp_circle (center 0 0) (end 3.175 0) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))',
         '\t(fp_text user "keyway" (at 0 4.4 0) (layer "F.Fab") (effects (font (size 0.7 0.7) (thickness 0.1))))']
    slot = '(drill oval 3.4 1.2) (layers "*.Cu" "*.Mask")'
    for lug, (x, y) in LUG.items():
        if lug in PAD:
            o.append(f'\t(pad "{PAD[lug]}" thru_hole {"rect" if PAD[lug] == "3" else "oval"} (at {x:.3f} {y:.2f}) (size 4.0 2.0) {slot})')
        elif lug == 5:
            o.append(f'\t(pad "5" thru_hole oval (at {x:.3f} {y:.2f}) (size 4.0 2.0) {slot})')
        else:                                             # lug 3: the bridge to lug 5 is part of this pad
            dx, dy = LUG[5][0] - x, LUG[5][1] - y
            o.append(f'\t(pad "5" thru_hole custom (at {x:.3f} {y:.2f}) (size 2.0 2.0) {slot} (options (clearance outline) (anchor circle))\n'
                     f'\t\t(primitives (gr_line (start -1 0) (end 1 0) (width 2.0)) (gr_line (start 0 0) (end {dx:.3f} {dy:.3f}) (width 1.0))))')
    o.append('\t(model "${KIPRJMOD}/281.3dshapes/Salecom_T812-SEBQ-T1.step" (offset (xyz 0 0 10)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')   # body top at the panel back, 10 mm up (gen_t812_step.py)
    return "\n".join(o + [")"]) + "\n"


SH = (7.0, 2.5)                                           # RV09 shaft: on the line of the two legs, 7.0 from the pins (datasheet p.3)


def rv09():
    """Alpha RV09AF-40 from the datasheet (p.3 RV09AF-40 outline + P.C.B. mounting hole detail): pins 3 x 2.5 in a row, the
    legs 10.6 over the slots (8.8 centres) on a line 7.0 from the pins, the shaft on that line. Holes at the drawing's minimum
    + 0.1 (pins 1.0 +0.2 -> 1.1, slots 1.8 x 2.1 +0.2 -> 1.9 x 2.2). Body 9.8 x 11.0, legs 11.4 over the snap hooks; the pin
    shoulders reach 8.7 from the shaft (STEP), so the courtyard starts at -1.95. STEP placed so its pins and legs sit in the holes."""
    sx, sy = SH
    o = ['(footprint "Potentiometer_Alpha_RV09AF-40_Single_Vertical"', "\t(version 20241229)", '\t(generator "fp_281")', '\t(layer "F.Cu")',
         '\t(descr "Alpha RV09AF-40 / RV09BF-40 9 mm vertical snap-in pot (no bushing): pins 0 / 2.5 / 5, shaft and legs on the line '
         '7.0 from the pins, legs 8.8 apart. https://www.taiwanalpha.com/downloads?target=products&id=71")',
         '\t(tags "potentiometer vertical 9mm single Alpha RV09")', "\t(attr through_hole)",
         f'\t(property "Reference" "REF**" (at {sx:.2f} -4.4 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         f'\t(property "Value" "Potentiometer_Alpha_RV09AF-40_Single_Vertical" (at {sx:.2f} 9.6 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         f'\t(fp_rect (start {sx-5.5:.2f} {sy-4.9:.2f}) (end {sx+5.5:.2f} {sy+4.9:.2f}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))',
         f'\t(fp_circle (center {sx:.2f} {sy:.2f}) (end {sx+3:.2f} {sy:.2f}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))',
         f'\t(fp_rect (start -1.95 {sy-5.95:.2f}) (end {sx+5.75:.2f} {sy+5.95:.2f}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))']
    sl = lambda a, b: o.append(f'\t(fp_line (start {a[0]:.2f} {a[1]:.2f}) (end {b[0]:.2f} {b[1]:.2f}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))')
    x0, x1, y0, y1 = sx - 5.62, sx + 5.62, sy - 5.02, sy + 5.02  # body outline + 0.12, broken at the leg pads (y 2.5 +- 4.4 +- 1.3 + 0.2)
    sl((x0, y0), (sx - 1.65, y0)); sl((sx + 1.65, y0), (x1, y0)); sl((x0, y1), (sx - 1.65, y1)); sl((sx + 1.65, y1), (x1, y1))
    sl((x1, y0), (x1, y1)); sl((x0, y0), (x0, -1.15)); sl((x0, 6.15), (x0, y1))
    for n, y in (("1", 0), ("2", 2.5), ("3", 5)):
        o.append(f'\t(pad "{n}" thru_hole {"rect" if n == "1" else "circle"} (at 0 {y}) (size 1.8 1.8) (drill 1.1) (layers "*.Cu" "*.Mask"))')
    for y in (sy - 4.4, sy + 4.4):
        o.append(f'\t(pad "MP" thru_hole oval (at {sx:.2f} {y:.2f}) (size 2.9 2.6) (drill oval 2.2 1.9) (layers "*.Cu" "*.Mask"))')
    o.append('\t(model "${KIPRJMOD}/281.3dshapes/Alpha_RV09AF-40-20K-B10K.step" (offset (xyz 7 -2.5 20)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 90)))')
    return "\n".join(o + [")"]) + "\n"


def write():
    (FPD / "SW_Salecom_T812_PCB.kicad_mod").write_text(t812())
    (FPD / "Potentiometer_Alpha_RV09AF-40_Single_Vertical.kicad_mod").write_text(rv09())


if __name__ == "__main__":
    write(); print("wrote", FPD / "SW_Salecom_T812_PCB.kicad_mod", FPD / "Potentiometer_Alpha_RV09AF-40_Single_Vertical.kicad_mod")
