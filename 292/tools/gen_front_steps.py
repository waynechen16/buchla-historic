"""Stand-in STEP models for the front parts that KiCad 10's library has no model for (its Connector_Audio and Potentiometer_THT
3D folders do not carry them). Simple shapes, for the 3D views and the assembly picture, not for mechanical sign-off.
Footprint frame (origin = footprint origin, y down); the panel is 10 mm above the board (series rule), 1.6 mm thick.
  Jack_3.5mm_QingPu_WQP-PJ398SM (Thonkiconn): body 9 x 10.5 (F.Fab), 10 high to the panel; 6 mm threaded bushing on the
    socket axis (0, 6.48) through the panel, hex nut on the panel front.
  Potentiometer_Alpha_RD901F-40 (9 mm): body 11.45 x 9.6 (F.Fab), 6.5 high; 7 mm bushing on the shaft axis (7.5, 2.5) to
    13.6, hex nut on the panel front, 6 mm shaft to 25.
  LightPipe_LEP3.0_L7 (Taobao LEP3.0 "flat head with step", 3.0-7 mm; user, 2026-12-10): rod 2.8 x 7, flange 3.8 x 1.0
    (stops against the panel back), head 3.0 x 1.3 in the panel hole (seller's drawing: 2.3 = flange + head; split not
    stated, so 1.0 / 1.3 is a guess; buy samples). Origin at the rod's foot; the footprint lifts it 2 mm above the board.
Writes kicad/292.3dshapes/Jack_3.5mm_PJ398SM_standin.step, Pot_Alpha_RD901F_standin.step and LightPipe_LEP3.0_L7.step.  Run: python3 -I tools/gen_front_steps.py"""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from step_poly import box, cyl, tube, write

ROOT = pathlib.Path(__file__).resolve().parent.parent
D3 = ROOT / "kicad/292.3dshapes"
PANEL, PT = 10.0, 1.6
BLACK, SILVER, DARK, METAL = (0.06, 0.06, 0.06), (0.80, 0.80, 0.82), (0.25, 0.25, 0.27), (0.62, 0.62, 0.64)

# ---- Thonkiconn jack ----
jx, jy = 0.0, 6.48
S = [("body", BLACK, box(-4.5, 2.03, 0, 4.5, 12.53, PANEL))]
S += [("bushing", SILVER, p) for p in tube(jx, jy, 1.8, 3.0, PANEL, PANEL + PT + 2.6, 24)]
S += [("nut", SILVER, p) for p in tube(jx, jy, 3.0, 4.0, PANEL + PT, PANEL + PT + 2.0, 24, outer_sides=6)]
S += [("leg", METAL, box(x - 0.4, y - 0.15, -3.0, x + 0.4, y + 0.15, 0.5)) for x, y in ((0, 0), (0, 3.1), (0, 11.4))]
write(D3 / "Jack_3.5mm_PJ398SM_standin.step", "PJ398SM", "Thonkiconn PJ398SM stand-in, 292 jack footprint", S)

# ---- Alpha 9 mm pot ----
px, py = 7.5, 2.5
TOP = PANEL + PT + 2.0
S = [("body", DARK, box(0.95, -2.3, 0, 12.4, 7.3, 6.5)),
     ("bushing", SILVER, cyl(px, py, 3.5, 6.5, TOP, 32)),
     ("shaft", METAL, cyl(px, py, 3.0, TOP, 25.0, 32))]
S += [("nut", SILVER, p) for p in tube(px, py, 3.5, 4.5, PANEL + PT, PANEL + PT + 1.8, 24, outer_sides=6)]
S += [("pin", METAL, box(x - 0.4, y - 0.15, -3.0, x + 0.4, y + 0.15, 0.5)) for x, y in ((0, 0), (0, 2.5), (0, 5.0))]
S += [("tab", METAL, box(7.5 - 1.0, y - 0.2, -3.0, 7.5 + 1.0, y + 0.2, 0.5)) for y in (-2.3, 7.3)]
write(D3 / "Pot_Alpha_RD901F_standin.step", "RD901F", "Alpha RD901F 9 mm pot stand-in, 292 pot footprint", S)

# ---- 3 mm light pipe over the mode LEDs ----
ROD, FL, HEAD = 7.0, 1.0, 1.3
CLEAR = (0.86, 0.92, 0.96)
S = [("rod", CLEAR, cyl(0, 0, 1.4, 0, ROD, 32)),
     ("flange", CLEAR, cyl(0, 0, 1.9, ROD, ROD + FL, 32)),
     ("head", CLEAR, cyl(0, 0, 1.5, ROD + FL, ROD + FL + HEAD, 32))]
write(D3 / "LightPipe_LEP3.0_L7.step", "LEP3.0", "3 mm light pipe LEP3.0, rod 7 mm, 292 mode LEDs", S)
