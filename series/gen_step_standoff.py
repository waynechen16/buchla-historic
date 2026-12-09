"""SMT standoff, M3 internal thread, D5.5 x 11, locating pin D4 x 1.5 (281 MH1/MH2, Taobao 655855111684), brass nickel.
Origin = pin axis on the board surface; body +z (0 .. 11), pin -z (-1.5 .. 0). Writes series/3dshapes/Standoff_SMT_M3_D5.5_L11_Pin4.step.
Needs the OpenCASCADE kernel (see 281/tools/gen_t812_step.py):  <venv>/bin/python -I series/gen_step_standoff.py"""
import math
import pathlib

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

OUT = pathlib.Path(__file__).resolve().parent / "3dshapes/Standoff_SMT_M3_D5.5_L11_Pin4.step"
cyl = lambda r, z0, h: BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, z0), gp_Dir(0, 0, 1)), r, h).Shape()
s = BRepAlgoAPI_Fuse(cyl(2.75, 0, 11.0), cyl(2.0, -1.5, 1.5)).Shape()
s = BRepAlgoAPI_Cut(s, cyl(1.25, 3.0, 8.01)).Shape()        # M3 tap drill 2.5, 8 deep from the top
doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
lab = st.AddShape(s, False); TDataStd_Name.Set_s(lab, TCollection_ExtendedString("SMT standoff M3 D5.5 L11"))
ct.SetColor(lab, Quantity_Color(.78, .78, .74, Quantity_TOC_RGB), XCAFDoc_ColorType.XCAFDoc_ColorSurf)
w = STEPCAFControl_Writer(); w.SetColorMode(True); w.SetNameMode(True)
assert w.Transfer(doc, STEPControl_AsIs) and w.Write(str(OUT)) == IFSelect_RetDone
print("wrote", OUT)
