"""Dual-cell vactrol (PerkinElmer / Excelitas VTL5Cx/2: one LED, two LDRs), lying flat, for the footprint
PerkinElmer_VTL5Cx2_Drill0.9 (292 VC1-VC4). Neither KiCad nor the maker ships a model (2026-12-10).
The body follows the footprint's fab outline: 9.9 x 9.9 mm with one corner cut 2.55 x 2.55, between x 2.55 and 12.45;
its height (5.0 mm) is an estimate, not from a drawing. LED leads leave the x = 2.55 face at y 0.9 / 2.9 and go to pads 1
(0, 0) and 2 (0, 3.8); the three LDR leads leave the x = 12.45 face and go straight to pads 3 / 4 / 5 (15, -0.64 / 1.9 / 4.44).
Leads run at half the body height, then bend down through the board (1.6) to 1.5 mm below it.
Model axes = footprint axes with y flipped (KiCad: model y = -footprint y); offset 0, rotation 0.
Writes series/3dshapes/PerkinElmer_VTL5Cx2.step.  <venv>/bin/python -I series/gen_step_vactrol.py  (OpenCASCADE, see 281/tools/gen_t812_step.py)"""
import math
import pathlib

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeSphere
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec

OUT = pathlib.Path(__file__).resolve().parent / "3dshapes/PerkinElmer_VTL5Cx2.step"
H, R, BOARD, TAIL = 5.0, 0.25, 1.6, 1.5                       # body height, lead radius (0.5 wire), board, lead below it
P = lambda x, y, z: gp_Pnt(x, -y, z)                          # footprint (x, y) -> model


def prism(pts, h):
    w = BRepBuilderAPI_MakePolygon()
    for x, y in pts + pts[:1]: w.Add(P(x, y, 0))
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire()).Face(), gp_Vec(0, 0, h)).Shape()


def rod(a, b):                                                # cylinder from a to b (footprint coords + z)
    v = [b[i] - a[i] for i in range(3)]; L = math.sqrt(sum(c * c for c in v))
    return BRepPrimAPI_MakeCylinder(gp_Ax2(P(*a), gp_Dir(v[0], -v[1], v[2])), R, L).Shape()


def fuse(*s):
    out = s[0]
    for x in s[1:]: out = BRepAlgoAPI_Fuse(out, x).Shape()
    return out


body = prism([(2.55, -0.5), (5.1, -3.05), (12.45, -3.05), (12.45, 6.85), (2.55, 6.85)], H)
z = H / 2; leads = []
for (ex, ey), (px, py) in (((2.55, 0.9), (0, 0)), ((2.55, 2.9), (0, 3.8)),
                           ((12.45, -0.64), (15, -0.64)), ((12.45, 1.9), (15, 1.9)), ((12.45, 4.44), (15, 4.44))):
    knee = BRepPrimAPI_MakeSphere(P(px, py, z), R).Shape()
    leads.append(fuse(rod((ex, ey, z), (px, py, z)), knee, rod((px, py, z), (px, py, -BOARD - TAIL))))
doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
for s, n, rgb in [(body, "body", (0.05, 0.05, 0.05))] + [(l, f"lead {i + 1}", (0.80, 0.80, 0.78)) for i, l in enumerate(leads)]:
    lab = st.AddShape(s, False); TDataStd_Name.Set_s(lab, TCollection_ExtendedString(f"VTL5Cx/2 {n}"))
    ct.SetColor(lab, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorType.XCAFDoc_ColorSurf)
w = STEPCAFControl_Writer(); w.SetColorMode(True); w.SetNameMode(True)
assert w.Transfer(doc, STEPControl_AsIs) and w.Write(str(OUT)) == IFSelect_RetDone
print("wrote", OUT)
