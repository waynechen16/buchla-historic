"""STEP model of the XL-VTL5C3/2 vactrol (dual photocell) as fitted to footprint 292:PerkinElmer_VTL5Cx2_Drill0.9,
from the maker's dimension drawing (user, 2026-12-10):
  body 12.4 long, 7.5 x 10.5 cross-section (leads in the 10.5 plane, the 10.5 sides rounded), domed ends;
  leads 0.5 mm; LED pair 2.54 apart, photocell three 2.5 apart.
Fitted as the footprint has it: lying flat, LED leads (pins 1 -, 2 +) bent down at x = 0, photocell leads (3, 4, 5) at x = 15,
body centred between them on y = 1.9 (footprint y, down), 7.5 high. Model origin = pad 1, so the footprint offset is 0.
Writes kicad/292.3dshapes/VTL5C3-2.step through step_poly.py (planar faces, curves as polygons).
Run: python3 -I tools/gen_vtl_step.py"""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from step_poly import loft, prism, write

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "kicad/292.3dshapes/VTL5C3-2.step"

L, W, H = 12.4, 10.5, 7.5          # body length (x), width (y, lead plane), height (z)
XC, YC, ZC = 7.5, 1.9, H / 2         # body centre, footprint frame (y down)
CAP, CAPMIN = 2.0, 0.6               # domed end depth, end-face scale
SAG = 1.0                            # bulge of the rounded 10.5 sides
LR = 0.25                            # lead radius (0.5 mm)
LEDS = [(1, 0.0, YC - 1.27), (2, 3.8, YC + 1.27)]                 # pin, pad y, lead y at the body
CELL = [(3, -0.64, YC - 2.5), (4, 1.9, YC), (5, 4.44, YC + 2.5)]
ZTAIL = -3.0                         # lead end below the board top

def profile(n=10):
    """cross-section (y, z) around the body centre, convex, counter-clockwise"""
    R = ((H / 2) ** 2 + SAG ** 2) / (2 * SAG); c = W / 2 - R
    right = [(c + math.sqrt(R * R - z * z), z) for z in (H / 2 * (2 * i / n - 1) for i in range(n + 1))]
    left = [(-y, -z) for y, z in right]
    return right + left

def body_rings():
    P = profile(); xs = []
    for k in range(6):                                   # left dome, from the end face in
        u = 1 - k / 5; xs.append((XC - L / 2 + CAP * (1 - u), CAPMIN + (1 - CAPMIN) * math.sqrt(1 - u * u)))
    for k in range(6):                                   # right dome, out to the end face
        u = k / 5; xs.append((XC + L / 2 - CAP * (1 - u), CAPMIN + (1 - CAPMIN) * math.sqrt(1 - u * u)))
    return [[(x, YC + s * y, ZC + s * z) for y, z in P] for x, s in xs]

def lead(xpad, ypad, ybody, xin):
    """from inside the body, level, out to the pad, then straight down through the board"""
    return [prism((xin, ybody, ZC), (xpad, ypad, ZC), LR), prism((xpad, ypad, ZC + LR), (xpad, ypad, ZTAIL), LR)]

rings = body_rings()
SOLIDS = [("body", (0.08, 0.08, 0.08), loft(rings[5:7])),
          ("dome L", (0.42, 0.42, 0.44), loft(rings[:6])),
          ("dome R", (0.42, 0.42, 0.44), loft(rings[6:]))]
for pin, yp, yb in LEDS: SOLIDS += [(f"lead {pin}", (0.82, 0.82, 0.84), s) for s in lead(0.0, yp, yb, XC - L / 2 + 1.0)]
for pin, yp, yb in CELL: SOLIDS += [(f"lead {pin}", (0.82, 0.82, 0.84), s) for s in lead(15.0, yp, yb, XC + L / 2 - 1.0)]

write(OUT, "VTL5C3-2", "XL-VTL5C3/2 vactrol, 292 footprint PerkinElmer_VTL5Cx2_Drill0.9", SOLIDS)
