"""Thonkiconn / QingPu WQP-PJ398SM jack for the series library (2026-12-09).
The maker's model (206/kicad/206.3dshapes/PJ398SM_WQP518MA.step, SolidWorks, no colours) has its body and thread where the
datasheet and KiCad's footprint put them (thread axis 6.48 mm from the S pin, body 2.03 .. 12.48), but its three pins sit
0.87 mm off (S 7.35, TN 4.25 and T 4.05 from the thread axis instead of 6.48, 3.38 and 4.92). 206 placed the model by the pins
(offset 7.35), so the thread showed 0.87 mm off the panel hole. Here the pins are moved onto the datasheet and colours added;
the model goes on with offset (0, -6.48, 0), rotate (-90, 0, 180) (series/models3d.py).
Model axes: the thread points to -y, S is at +z.  <venv>/bin/python -I series/gen_step_jack.py  (OpenCASCADE, see 281/tools/gen_t812_step.py)"""
import pathlib

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.Bnd import Bnd_Box
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "206/kicad/206.3dshapes/PJ398SM_WQP518MA.step"; OUT = ROOT / "series/3dshapes/PJ398SM_WQP518MA.step"
PINS = {"S": 6.48, "TN": 3.38, "T": -4.92}                 # datasheet: pin z (model) from the thread axis


def bbox(s):
    b = Bnd_Box(); BRepBndLib.Add_s(s, b); a, z = b.CornerMin(), b.CornerMax(); return a.X(), a.Y(), a.Z(), z.X(), z.Y(), z.Z()


def vol(s):
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(s, g); return g.Mass()


def leg_z(s):                                              # centre of the part below the board (y < -0.5)
    c = BRepAlgoAPI_Common(s, BRepPrimAPI_MakeBox(gp_Pnt(-50, -50, -50), gp_Pnt(50, -0.5, 50)).Shape()).Shape()
    b = bbox(c); return (b[2] + b[5]) / 2


r = STEPControl_Reader(); assert r.ReadFile(str(SRC)) == IFSelect_RetDone; r.TransferRoots()
e = TopExp_Explorer(r.OneShape(), TopAbs_SOLID); sol = []
while e.More(): sol.append(e.Current()); e.Next()
assert len(sol) == 5, len(sol)
pins = sorted((s for s in sol if vol(s) < 10), key=leg_z); assert len(pins) == 3
legs = [leg_z(p) for p in pins]; print("pins now", [round(z, 2) for z in legs])
shift = [PINS[n] for n in ("T", "TN", "S")]; d = [b - a for a, b in zip(legs, shift)]
assert max(d) - min(d) < 0.05, d                           # the model's pins are one rigid 0.87 mm offset
parts = []
for s in sol:
    if any(s.IsSame(p) for p in pins):
        t = gp_Trsf(); t.SetTranslation(gp_Vec(0, 0, sum(d) / 3)); s = BRepBuilderAPI_Transform(s, t, True).Shape()
        parts.append((s, "pin", (0.80, 0.80, 0.78)))
    elif bbox(s)[1] > 8.5: parts.append((s, "thread", (0.78, 0.78, 0.80)))       # thread bushing above the body
    else: parts.append((s, "body", (0.06, 0.06, 0.06)))
print("pins moved by", round(sum(d) / 3, 3), "->", [round(leg_z(s), 2) for s, n, _ in parts if n == "pin"])
doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
for s, n, rgb in parts:
    lab = st.AddShape(s, False); TDataStd_Name.Set_s(lab, TCollection_ExtendedString(f"PJ398SM {n}"))
    ct.SetColor(lab, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorType.XCAFDoc_ColorSurf)
w = STEPCAFControl_Writer(); w.SetColorMode(True); w.SetNameMode(True)
assert w.Transfer(doc, STEPControl_AsIs) and w.Write(str(OUT)) == IFSelect_RetDone
print("wrote", OUT)
