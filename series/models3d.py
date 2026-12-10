"""Series 3D models: which footprints get a model from series/3dshapes, and a check that every footprint on a board has a
model file that exists (2026-12-09). KiCad's own library has no model for some parts we use (the WQP-PJ398SM jack points at
Connector_Audio.3dshapes/Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical.step, which KiCad does not ship), so a board built
straight from the library footprints shows those parts as bare pads.

In a module's gen_pcb.py (KiCad's python), right after loading each footprint:
    sys.path.insert(0, str(<repo>/"series")); import models3d
    models3d.attach(fp)                                  # sets the series model when the footprint is in MODELS
In its check_pcb.py (any python):
    bad = models3d.missing(<board.kicad_pcb>)            # [(ref, footprint, why)], empty when all models resolve
Alone:  python3 -I series/models3d.py <board.kicad_pcb> ...

A new shared part: put its STEP in series/3dshapes/, add a MODELS line, and list it in series/3dshapes/README.md."""
import os
import pathlib
import re
import sys

SERIES = pathlib.Path(__file__).resolve().parent
PREFIX = "${KIPRJMOD}/../../series/3dshapes/"           # <module>/kicad/ -> repo root -> series/3dshapes
KICAD3D = os.environ.get("KICAD_3DMODELS", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels")

# footprint name (without the library) -> (STEP in series/3dshapes, offset mm, rotation deg)
MODELS = {
    "Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles": ("PJ398SM_WQP518MA.step", (0, -6.48, 0), (-90, 0, 180)),  # series/gen_step_jack.py: thread 6.48 from S
    "Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_TightCourtyard": ("PJ398SM_WQP518MA.step", (0, -6.48, 0), (-90, 0, 180)),  # 292's copy: same pads
    "Standoff_SMT_M3_D5.5_Pin4": ("Standoff_SMT_M3_D5.5_L11_Pin4.step", (0, 0, 0), (0, 0, 0)),   # series/gen_step_standoff.py
    # Alpha's model (from 258) has the shaft at its origin and the pins toward -Y: turned 90, moved onto the footprint's shaft
    "Potentiometer_Alpha_RD901F-40-00D_Single_Vertical": ("Alpha_RD901F-40-15R1.step", (7.5, -2.5, 0), (0, 0, 90)),
    "Potentiometer_Alpha_RD901F-40_Single_Vertical_MP": ("Alpha_RD901F-40-15R1.step", (7.5, -2.5, 0), (0, 0, 90)),   # 292's copy: same pads
    "PerkinElmer_VTL5Cx2_Drill0.9": ("PerkinElmer_VTL5Cx2.step", (0, 0, 0), (0, 0, 0)),   # 292 vactrols; series/gen_step_vactrol.py
}
# footprints that have nothing to show in 3D
NO_MODEL = re.compile(r"^(MountingHole|TestPoint|Fiducial|NetTie|Symbol)[:_]|:MountingHole")


def attach(fp):
    """give a pcbnew FOOTPRINT its series model; returns True when it is one of MODELS"""
    import pcbnew
    name = str(fp.GetFPID().GetLibItemName())
    if name not in MODELS:
        return False
    f, o, r = MODELS[name]
    fp.Models().clear()
    m = pcbnew.FP_3DMODEL(); m.m_Filename = PREFIX + f; m.m_Offset = pcbnew.VECTOR3D(*o); m.m_Rotation = pcbnew.VECTOR3D(*r)
    fp.Models().append(m)
    return True


def _resolve(path, prj):
    def var(m):
        v = m.group(1)
        if v == "KIPRJMOD":
            return str(prj)
        if re.fullmatch(r"KICAD\d*_3DMODEL_DIR", v):
            return os.environ.get(v, KICAD3D)
        return os.environ.get(v, m.group(0))
    return pathlib.Path(os.path.normpath(re.sub(r"\$\{([^}]+)\}", var, path)))


def missing(board):
    """[(reference, footprint, why)] for every footprint without a model file that exists"""
    board = pathlib.Path(board); txt = board.read_text(); bad = []
    for blk in re.split(r"\n\t\(footprint ", txt)[1:]:
        fpn = re.match(r'"([^"]+)"', blk).group(1)
        ref = (re.search(r'\(property "Reference" "([^"]*)"', blk) or re.search(r'\(fp_text reference "([^"]*)"', blk))
        ref = ref.group(1) if ref else "?"
        models = [m for m in re.findall(r'\(model "([^"]+)"', blk)]
        hidden = re.findall(r'\(model "[^"]+"\s*\(hide yes\)', blk)
        if NO_MODEL.search(fpn):
            continue
        if not models:
            bad.append((ref, fpn, "no model")); continue
        gone = [m for m in models if not _resolve(m, board.parent).exists()]
        if gone:
            bad.append((ref, fpn, "file not found: " + ", ".join(gone)))
        elif len(hidden) == len(models):
            bad.append((ref, fpn, "model hidden"))
    return bad


if __name__ == "__main__":
    rc = 0
    for b in sys.argv[1:]:
        bad = missing(b)
        byfp = {}
        for r, f, w in bad:
            byfp.setdefault((f, w), []).append(r)
        print(f"{b}: {'every footprint has its 3D model' if not bad else f'{len(bad)} footprints without a 3D model'}")
        for (f, w), refs in sorted(byfp.items()):
            print(f"   {f}  ({w})  {' '.join(sorted(refs))}")
        rc |= bool(bad)
    sys.exit(rc)
