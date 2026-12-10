"""Copy the 3D model entries of the project's own footprints (kicad/292.pretty) onto the generated boards, without touching
placement, copper or silk. Run with KiCad's python:  tools/sync_3d.py [board.kicad_pcb ...]  (default: control and card).
Refuses a board edited by hand (sha256 stamp, as the generators) and re-stamps it afterwards.
KiCad has no 3D model for the VTL5Cx2; VC1 uses kicad/292.3dshapes/VTL5C3-2.step, made by tools/gen_vtl_step.py from the XL-VTL5C3/2 drawing."""
import hashlib, pathlib, sys
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parent.parent; LIB=ROOT/"kicad/292.pretty"
boards=[pathlib.Path(a) for a in sys.argv[1:]] or [ROOT/"kicad/292-control.kicad_pcb",ROOT/"kicad/292-card.kicad_pcb"]
for PCB in boards:
    st=PCB.parent/f".{PCB.stem}_pcb.sha256"
    if not st.exists() or st.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest(): sys.exit(f"{PCB.name} was edited by hand; not touched")
    b=pcbnew.LoadBoard(str(PCB)); changed=[]
    for f in b.GetFootprints():
        if f.GetFPID().GetLibNickname().wx_str()!="292": continue
        lib=pcbnew.FootprintLoad(str(LIB),f.GetFPID().GetLibItemName().wx_str())
        new=[(m.m_Filename,m.m_Offset.x,m.m_Offset.y,m.m_Offset.z) for m in lib.Models()]
        if new==[(m.m_Filename,m.m_Offset.x,m.m_Offset.y,m.m_Offset.z) for m in f.Models()]: continue
        f.Models().clear()
        for m in lib.Models(): f.Models().push_back(m)
        changed.append(f.GetReference())
    if changed:
        pcbnew.SaveBoard(str(PCB),b); st.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
    print(PCB.name,"3D models updated:",changed or "none")
