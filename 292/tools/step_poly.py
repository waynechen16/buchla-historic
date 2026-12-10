"""Shared writer for simple STEP models made of convex solids with planar faces (curves as polygons), AP214 advanced faces on
planes with line edges, with colours. No CAD kernel needed. Coordinates are footprint mm (y DOWN, z up from the board top);
the writer turns y over for KiCad's model frame, so a model made here goes on its footprint with offset 0.
Used by gen_vtl_step.py (VC1) and gen_front_steps.py (jacks, pots)."""
import math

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

def prism(A, B, r, n=8):
    d = [b - a for a, b in zip(A, B)]; ln = math.sqrt(sum(c * c for c in d)); d = [c / ln for c in d]
    t = [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0]
    u = [d[1] * t[2] - d[2] * t[1], d[2] * t[0] - d[0] * t[2], d[0] * t[1] - d[1] * t[0]]
    un = math.sqrt(sum(c * c for c in u)); u = [c / un for c in u]
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    ring = lambda P: [tuple(P[i] + r * (math.cos(2 * math.pi * k / n + math.pi / n) * u[i] + math.sin(2 * math.pi * k / n + math.pi / n) * v[i]) for i in range(3)) for k in range(n)]
    return loft([ring(A), ring(B)])


def box(x0, y0, z0, x1, y1, z1):
    r = lambda z: [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return loft([r(z0), r(z1)])

def cyl(cx, cy, r, z0, z1, n=24, rot=0.0):
    ring = lambda z: [(cx + r * math.cos(rot + 2 * math.pi * k / n), cy + r * math.sin(rot + 2 * math.pi * k / n), z) for k in range(n)]
    return loft([ring(z0), ring(z1)])

def tube(cx, cy, ri, ro, z0, z1, n=24, outer_sides=None, rot=0.0):
    """a ring (bushing, nut) as n convex sectors; outer_sides=6 makes a hex outline"""
    out = []
    def po(a):
        if not outer_sides: return ro
        s = 2 * math.pi / outer_sides; d = ((a - rot) % s) - s / 2
        return ro / math.cos(d)
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        ring = lambda z: [(cx + ri * math.cos(a0), cy + ri * math.sin(a0), z), (cx + po(a0) * math.cos(a0), cy + po(a0) * math.sin(a0), z),
                          (cx + po(a1) * math.cos(a1), cy + po(a1) * math.sin(a1), z), (cx + ri * math.cos(a1), cy + ri * math.sin(a1), z)]
        out.append(loft([ring(z0), ring(z1)]))
    return out

def write(OUT, NAME, DESCR, SOLIDS):
    """SOLIDS: [(name, (r, g, b), polygons)]"""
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
    prod = E("PRODUCT('%s','%s'" % (NAME, DESCR) + ",'',(#%d))" % E("PRODUCT_CONTEXT('',#%d,'mechanical')" % ctx_app))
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
    rep = E("ADVANCED_BREP_SHAPE_REPRESENTATION('%s'" % NAME + ",(%s),#%d)" % (",".join("#%d" % x for x in [origin] + breps), gctx))
    E("SHAPE_DEFINITION_REPRESENTATION(#%d,#%d)" % (pds, rep))
    E("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(%s),#%d)" % (",".join("#%d" % s for s in styled), gctx))

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('%s'),'2;1');\n" % DESCR
                   + "FILE_NAME('%s','2026-12-10T00:00:00',(''),(''),'step_poly.py','step_poly.py','');\n" % OUT.name
                   + "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n"
                   + "".join("#%d=%s;\n" % (i + 1, s) for i, s in enumerate(ents)) + "ENDSEC;\nEND-ISO-10303-21;\n")
    print("wrote", OUT, f"({len(SOLIDS)} solids, {len(ents)} entities)")
