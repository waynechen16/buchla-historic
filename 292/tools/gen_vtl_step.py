"""STEP model of the XL-VTL5C3/2 vactrol (dual photocell) as fitted to footprint 292:PerkinElmer_VTL5Cx2_Drill0.9,
from the maker's dimension drawing (user, 2026-12-10):
  body 12.4 long, 7.5 x 10.5 cross-section (leads in the 10.5 plane, the 10.5 sides rounded), domed ends;
  leads 0.5 mm; LED pair 2.54 apart, photocell three 2.5 apart.
Fitted as the footprint has it: lying flat, LED leads (pins 1 -, 2 +) bent down at x = 0, photocell leads (3, 4, 5) at x = 15,
body centred between them on y = 1.9 (footprint y, down), 7.5 high. Model origin = pad 1, so the footprint offset is 0.
Writes kicad/292.3dshapes/VTL5C3-2.step. No CAD kernel needed: every solid is a closed shell of planar faces
(curves as polygons), written as AP214 advanced faces on planes with line edges, with colours.
Run: python3 -I tools/gen_vtl_step.py"""
import math, pathlib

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

def loft(rings, cap_ends=True):
    """polygons (lists of points) of a closed solid through rings of equal size"""
    polys = []
    m = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for j in range(m):
            q = [a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]]
            if len({tuple(round(c, 9) for c in p) for p in q}) == 4: polys.append(q)
    if cap_ends: polys += [rings[0][:], rings[-1][:]]
    return polys

def prism(A, B, r=LR, n=8):
    d = [b - a for a, b in zip(A, B)]; ln = math.sqrt(sum(c * c for c in d)); d = [c / ln for c in d]
    t = [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0]
    u = [d[1] * t[2] - d[2] * t[1], d[2] * t[0] - d[0] * t[2], d[0] * t[1] - d[1] * t[0]]
    un = math.sqrt(sum(c * c for c in u)); u = [c / un for c in u]
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    ring = lambda P: [tuple(P[i] + r * (math.cos(2 * math.pi * k / n + math.pi / n) * u[i] + math.sin(2 * math.pi * k / n + math.pi / n) * v[i]) for i in range(3)) for k in range(n)]
    return loft([ring(A), ring(B)])

def lead(xpad, ypad, ybody, xin):
    """from inside the body, level, out to the pad, then straight down through the board"""
    return [prism((xin, ybody, ZC), (xpad, ypad, ZC)), prism((xpad, ypad, ZC + LR), (xpad, ypad, ZTAIL))]

rings = body_rings()
SOLIDS = [("body", (0.08, 0.08, 0.08), loft(rings[5:7])),
          ("dome L", (0.42, 0.42, 0.44), loft(rings[:6])),
          ("dome R", (0.42, 0.42, 0.44), loft(rings[6:]))]
for pin, yp, yb in LEDS: SOLIDS += [(f"lead {pin}", (0.82, 0.82, 0.84), s) for s in lead(0.0, yp, yb, XC - L / 2 + 1.0)]
for pin, yp, yb in CELL: SOLIDS += [(f"lead {pin}", (0.82, 0.82, 0.84), s) for s in lead(15.0, yp, yb, XC + L / 2 - 1.0)]

# ---- STEP writer ----
ents = []
def E(s): ents.append(s); return len(ents)
fmt = lambda v: ("%.6f" % v).rstrip("0").rstrip(".") + ("" if "." in ("%.6f" % v).rstrip("0").rstrip(".") else ".")
def pt(p): return E("CARTESIAN_POINT('',(%s))" % ",".join(fmt(c) for c in p))
def dr(v): return E("DIRECTION('',(%s))" % ",".join(fmt(c) for c in v))
sub = lambda a, b: [x - y for x, y in zip(a, b)]
cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
dot = lambda a, b: sum(x * y for x, y in zip(a, b))
def unit(v): n = math.sqrt(dot(v, v)); return [c / n for c in v]

def solid(polys):
    polys = [[(x, -y, z) for x, y, z in p] for p in polys]                     # footprint y (down) -> model y (up)
    allp = [p for q in polys for p in q]; cen = [sum(c) / len(allp) for c in zip(*allp)]
    V, EDG, faces = {}, {}, []
    def vert(p):
        k = tuple(round(c, 7) for c in p)
        if k not in V: V[k] = E("VERTEX_POINT('',#%d)" % pt(p))
        return V[k], k
    for q in polys:
        nrm = [0.0, 0.0, 0.0]
        for i in range(len(q)):                                                    # Newell normal
            a, b = q[i], q[(i + 1) % len(q)]
            nrm[0] += (a[1] - b[1]) * (a[2] + b[2]); nrm[1] += (a[2] - b[2]) * (a[0] + b[0]); nrm[2] += (a[0] - b[0]) * (a[1] + b[1])
        fc = [sum(c) / len(q) for c in zip(*q)]
        if dot(nrm, sub(fc, cen)) < 0: q = q[::-1]; nrm = [-c for c in nrm]
        nrm = unit(nrm); ref = unit(sub(q[1], q[0]))
        oes = []
        for i in range(len(q)):
            (va, ka), (vb, kb) = vert(q[i]), vert(q[(i + 1) % len(q)])
            key = (ka, kb) if ka < kb else (kb, ka)
            if key not in EDG:
                p0, p1 = (q[i], q[(i + 1) % len(q)]) if ka < kb else (q[(i + 1) % len(q)], q[i])
                d = sub(p1, p0); ln = math.sqrt(dot(d, d))
                line = E("LINE('',#%d,#%d)" % (pt(p0), E("VECTOR('',#%d,%s)" % (dr(unit(d)), fmt(ln)))))
                EDG[key] = E("EDGE_CURVE('',#%d,#%d,#%d,.T.)" % (V[key[0]], V[key[1]], line))
            oes.append(E("ORIENTED_EDGE('',*,*,#%d,%s)" % (EDG[key], ".T." if ka < kb else ".F.")))
        loop = E("EDGE_LOOP('',(%s))" % ",".join("#%d" % o for o in oes))
        plane = E("PLANE('',#%d)" % E("AXIS2_PLACEMENT_3D('',#%d,#%d,#%d)" % (pt(q[0]), dr(nrm), dr(ref))))
        faces.append(E("ADVANCED_FACE('',(#%d),#%d,.T.)" % (E("FACE_OUTER_BOUND('',#%d,.T.)" % loop), plane)))
    return E("CLOSED_SHELL('',(%s))" % ",".join("#%d" % f for f in faces))

ctx_app = E("APPLICATION_CONTEXT('automotive design')")
E("APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#%d)" % ctx_app)
prod = E("PRODUCT('VTL5C3-2','XL-VTL5C3/2 vactrol','',(#%d))" % E("PRODUCT_CONTEXT('',#%d,'mechanical')" % ctx_app))
pdf = E("PRODUCT_DEFINITION_FORMATION('','',#%d)" % prod)
pd = E("PRODUCT_DEFINITION('design','',#%d,#%d)" % (pdf, E("PRODUCT_DEFINITION_CONTEXT('part definition',#%d,'design')" % ctx_app)))
pds = E("PRODUCT_DEFINITION_SHAPE('','',#%d)" % pd)
lu = E("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
au = E("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
su = E("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
unc = E("UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),#%d,'distance_accuracy_value','')" % lu)
gctx = E("(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#%d))GLOBAL_UNIT_ASSIGNED_CONTEXT((#%d,#%d,#%d))REPRESENTATION_CONTEXT('',''))" % (unc, lu, au, su))
origin = E("AXIS2_PLACEMENT_3D('',#%d,#%d,#%d)" % (pt((0, 0, 0)), dr((0, 0, 1)), dr((1, 0, 0))))
breps, styled = [], []
for name, rgb, polys in SOLIDS:
    b = E("MANIFOLD_SOLID_BREP('%s',#%d)" % (name, solid(polys)))
    col = E("COLOUR_RGB('',%s,%s,%s)" % tuple(fmt(c) for c in rgb))
    st = E("PRESENTATION_STYLE_ASSIGNMENT((#%d))" % E("SURFACE_STYLE_USAGE(.BOTH.,#%d)" % E("SURFACE_SIDE_STYLE('',(#%d))" % E(
        "SURFACE_STYLE_FILL_AREA(#%d)" % E("FILL_AREA_STYLE('',(#%d))" % E("FILL_AREA_STYLE_COLOUR('',#%d)" % col))))))
    breps.append(b); styled.append(E("STYLED_ITEM('',(#%d),#%d)" % (st, b)))
rep = E("ADVANCED_BREP_SHAPE_REPRESENTATION('VTL5C3-2',(%s),#%d)" % (",".join("#%d" % x for x in [origin] + breps), gctx))
E("SHAPE_DEFINITION_REPRESENTATION(#%d,#%d)" % (pds, rep))
E("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(%s),#%d)" % (",".join("#%d" % s for s in styled), gctx))

OUT.parent.mkdir(exist_ok=True)
OUT.write_text("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('XL-VTL5C3/2 vactrol, 292 footprint PerkinElmer_VTL5Cx2_Drill0.9'),'2;1');\n"
               "FILE_NAME('VTL5C3-2.step','2026-12-10T00:00:00',(''),(''),'gen_vtl_step.py','gen_vtl_step.py','');\n"
               "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n"
               + "".join("#%d=%s;\n" % (i + 1, s) for i, s in enumerate(ents)) + "ENDSEC;\nEND-ISO-10303-21;\n")
print("wrote", OUT, f"({len(SOLIDS)} solids, {len(ents)} entities)")
