"""Interactive HTML BOM for the main board -> docs/bom/206_ibom.html (run with KiCad's own python3).
Uses the InteractiveHtmlBom plugin installed for KiCad 7 (v2.8). That version predates KiCad 10, so a copy is patched in a temp dir:
SWIG sequences are indexed instead of iterated, sub-shapes are cast to their real type, and PCB_FIELD (KiCad 8+ reference text) is drawn.
The installed plugin itself is not touched. MPN and Spec come from the schematic netlist (kicadxml)."""
import os, pathlib, shutil, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PLUGIN=pathlib.Path.home()/"Documents/KiCad/7.0/3rdparty/plugins/org_openscopeproject_InteractiveHtmlBom"
if not PLUGIN.exists(): sys.exit(f"InteractiveHtmlBom not found at {PLUGIN}")
with tempfile.TemporaryDirectory() as d:
    d=pathlib.Path(d); p=d/"ibom"; shutil.copytree(PLUGIN,p)
    k=p/"ecad/kicad.py"; s=k.read_text()
    for a,b in(("for s in shape.GetSubshapes():","for s in _seq(shape.GetSubshapes()):"),("for s in d.GetShapes():","for s in _seq(d.GetShapes()):"),
               ('elif d.GetClass() in ["PTEXT", "MTEXT", "FP_TEXT", "PCB_TEXT"]:','elif d.GetClass() in ["PTEXT", "MTEXT", "FP_TEXT", "PCB_TEXT", "PCB_FIELD"]:'),
               ("import pcbnew\n","import pcbnew\n\n\ndef _seq(v):\n    return [(x.Cast() if hasattr(x, 'Cast') else x) for x in (v[i] for i in range(len(v)))]\n")):
        if a not in s: sys.exit(f"InteractiveHtmlBom changed, patch point missing: {a[:50]}")
        s=s.replace(a,b,1)
    k.write_text(s)
    xml=d/"206.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml","-o",str(xml),str(ROOT/"kicad/206.kicad_sch")],check=True,capture_output=True)
    out=ROOT/"docs/bom"; out.mkdir(exist_ok=True)
    r=subprocess.run([sys.executable,str(p/"generate_interactive_bom.py"),"--no-browser","--dest-dir",str(out),"--name-format","206_ibom",
        "--include-tracks","--include-nets","--highlight-pin1","all","--extra-data-file",str(xml),
        "--show-fields","Value,Footprint,MPN,Spec","--group-fields","Value,Footprint,MPN","--checkboxes","Sourced,Placed","--blacklist","TP*",
        str(ROOT/"kicad/206.kicad_pcb")],env={**os.environ,"INTERACTIVE_HTML_BOM_NO_DISPLAY":"1"},capture_output=True,text=True)
    if r.returncode or not (out/"206_ibom.html").exists(): sys.exit(r.stdout[-2000:]+r.stderr[-2000:])
print("wrote",(out/"206_ibom.html").relative_to(ROOT))
