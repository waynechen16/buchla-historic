"""Salecom T812-SEBQ-T1 3D model (2026-12-09), built from the maker's T80-T model the user supplied (T80-T Z1 12mm.step:
SPDT, 15/32 bushing, flat lever) and the SW-T80T datasheet (Nexus Components rev 1.0, page 2, DPDT / SP3T body):
  body + stainless frame  the T80-T solids, scaled to 11.43 x 12.70 x 8.89 (the model's body is 12.9 x 6.5 x 10.5)
  6 solder lugs           the T80-T lug at 0.76 x 1.98, 3.96 beyond the body, 3 x 2 at 4.70 (along the throw) x 4.83
  bushing                 1/4-40 (6.35) x 8.89, keyway (1.0 x 0.5 slot), thread drawn as grooves at the 0.635 pitch
  hardware                flat washer 9.0 x 0.5 and hex nut 7.94 AF x 2.4 on a 1.6 mm panel
  lever                   S actuator, centre position, 10.41 above the bushing, tip 2.92; T1 red cap to 10.58
Origin = bushing axis on the mounting plane (body top / panel back), +z out of the panel, keyway towards -y; lugs 1 2 3
at +x. A generic part: in the 281 footprint it sits 10 mm above the control board (offset z 10).

Needs the OpenCASCADE Python kernel, kept out of the project:
    uv venv --python 3.12 <venv> && VIRTUAL_ENV=<venv> uv pip install cadquery-ocp
    <venv>/bin/python -I 281/tools/gen_t812_step.py "<path to T80-T Z1 12mm.step>"
Writes 281/kicad/281.3dshapes/Salecom_T812-SEBQ-T1.step."""
import math
import pathlib
import sys

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_GTransform, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeSphere
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_EDGE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool
from OCP.gp import gp_Ax2, gp_Dir, gp_GTrsf, gp_Mat, gp_Pnt, gp_Trsf, gp_Vec, gp_XYZ

OUT = pathlib.Path(__file__).resolve().parents[1] / "kicad/281.3dshapes/Salecom_T812-SEBQ-T1.step"
W, L, D = 11.43, 12.70, 8.89          # body across the lug columns, along the throw, depth behind the panel
LUG_T, LUG_W, LUG_OUT, LUG_IN = .76, 1.98, 3.96, 1.0
LX, LY = 4.83 / 2, 4.70               # lug column half-pitch, row pitch
BR, BL = 6.35 / 2, 8.89               # bushing radius, length
PANEL = 1.6
LEVER, TIP, CAP = 10.41, 2.92, 10.58


def bbox(s):
    b = Bnd_Box(); BRepBndLib.Add_s(s, b); a, c = b.CornerMin(), b.CornerMax(); return a.X(), a.Y(), a.Z(), c.X(), c.Y(), c.Z()


def gscale(s, sx, sy, sz):
    g = gp_GTrsf(); g.SetVectorialPart(gp_Mat(sx, 0, 0, 0, sy, 0, 0, 0, sz)); return BRepBuilderAPI_GTransform(s, g, True).Shape()


def move(s, x=0, y=0, z=0, rz=0):
    t = gp_Trsf()
    if rz:
        t.SetRotation(gp_Ax2().Axis(), math.radians(rz))
    s = BRepBuilderAPI_Transform(s, t, True).Shape() if rz else s
    t = gp_Trsf(); t.SetTranslation(gp_Vec(x, y, z)); return BRepBuilderAPI_Transform(s, t, True).Shape()


def cyl(r, z0, h, x=0, y=0):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, y, z0), gp_Dir(0, 0, 1)), r, h).Shape()


def cut(a, b): return BRepAlgoAPI_Cut(a, b).Shape()
def fuse(a, b): return BRepAlgoAPI_Fuse(a, b).Shape()


def solids(path):
    r = STEPControl_Reader()
    assert r.ReadFile(path) == IFSelect_RetDone, path
    r.TransferRoots(); e = TopExp_Explorer(r.OneShape(), TopAbs_SOLID); out = []
    while e.More():
        out.append(e.Current()); e.Next()
    return out


def build(src):
    S = solids(src)
    assert len(S) == 6, f"expected the T80-T model's 6 solids, got {len(S)}"
    body, frame, lug = S[0], S[1], S[3]                  # S[2..4]: the three lugs, S[5]: 15/32 bushing + nut + flat lever (not used)
    x0, y0, z0, x1, y1, z1 = bbox(body)
    bd = -z0                                             # model body depth from the frame top (10.5)
    k = (L / (x1 - x0), W / (y1 - y0), D / bd)          # model x = along the lug row = the throw (12.70 side)
    body = move(gscale(body, *k), rz=90)                 # throw along y, as the footprint
    frame = move(gscale(frame, *k), rz=90)
    lx0, ly0, lz0, lx1, ly1, lz1 = bbox(lug)
    lug = gscale(move(lug, -(lx0 + lx1) / 2, -(ly0 + ly1) / 2, -lz1), LUG_T / (lx1 - lx0), LUG_W / (ly1 - ly0), (LUG_OUT + LUG_IN) / (lz1 - lz0))
    lug = move(lug, rz=90, z=-D + LUG_IN)                # 0.76 along the throw, 1.98 across; top 1.0 inside the body
    lugs = [move(lug, x, -y) for x, y in ((LX, -LY), (LX, 0), (LX, LY), (-LX, -LY), (-LX, 0), (-LX, LY))]   # lugs 1-6 as fp_281 (model y = -footprint y)

    bush = cyl(BR, 0, BL)
    for i in range(int((BL - .6) / .635)):               # 1/4-40 thread: shallow grooves
        z = .5 + i * .635
        bush = cut(bush, cut(cyl(BR + .1, z, .25), cyl(BR - .18, z, .25)))
    key = BRepPrimAPI_MakeBox(gp_Pnt(-.5, -BR - .1, 0), 1.0, .6, BL + .01).Shape()
    bush = cut(bush, key)                                # keyway towards -y
    bush = cut(bush, cyl(1.9, BL - 1.2, 1.21))          # lever bore at the top
    washer = cut(cyl(4.5, PANEL, .5), cyl(BR + .1, PANEL - .01, .52))
    hp = BRepBuilderAPI_MakePolygon()
    for i in range(6):
        a = math.radians(30 + 60 * i); hp.Add(gp_Pnt(7.94 / math.sqrt(3) * math.cos(a), 7.94 / math.sqrt(3) * math.sin(a), PANEL + .5))
    hp.Close()
    nut = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(hp.Wire()).Face(), gp_Vec(0, 0, 2.4)).Shape()
    nut = cut(nut, cyl(BR + .05, PANEL + .49, 2.42))

    pivot = BRepPrimAPI_MakeSphere(gp_Pnt(0, 0, BL - .6), 1.8).Shape()
    lever = fuse(pivot, BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(0, 0, BL - .6), gp_Dir(0, 0, 1)), 1.6, 1.3, LEVER - 1.0).Shape())
    cz0, cz1 = BL + 4.2, BL + CAP                        # T1 cap over the upper lever, rounded top
    cap = fuse(BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(0, 0, cz0), gp_Dir(0, 0, 1)), 1.75, TIP / 2 + .05, cz1 - cz0 - TIP / 2).Shape(),
               BRepPrimAPI_MakeSphere(gp_Pnt(0, 0, cz1 - TIP / 2), TIP / 2 + .05).Shape())
    return [("body", body, (.45, .07, .07)), ("frame", frame, (.72, .73, .76))] + \
           [(f"lug{n}", s, (.86, .86, .88)) for n, s in zip((1, 2, 3, 4, 5, 6), lugs)] + \
           [("bushing", bush, (.80, .80, .82)), ("washer", washer, (.80, .80, .82)), ("nut", nut, (.80, .80, .82)),
            ("lever", lever, (.92, .92, .94)), ("cap T1", cap, (.80, .08, .08))]


def write(parts, out):
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    top = st.NewShape(); TDataStd_Name.Set_s(top, TCollection_ExtendedString("Salecom T812-SEBQ-T1"))
    for name, shape, rgb in parts:
        lab = st.AddShape(shape, False); TDataStd_Name.Set_s(lab, TCollection_ExtendedString(name))
        ct.SetColor(lab, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorType.XCAFDoc_ColorSurf)
        st.AddComponent(top, lab, TopLoc_Location())
    st.UpdateAssemblies()
    w = STEPCAFControl_Writer(); w.SetColorMode(True); w.SetNameMode(True)
    assert w.Transfer(doc, STEPControl_AsIs) and w.Write(str(out)) == IFSelect_RetDone
    print(f"wrote {out}: {len(parts)} parts")


if __name__ == "__main__":
    P = build(sys.argv[1])
    for n, s, _ in P:
        print(f"  {n:8s} " + " ".join(f"{v:7.2f}" for v in bbox(s)))
    write(P, OUT)
