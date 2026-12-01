"""Grouped BOMs: docs/206_bom.csv (main board, from the schematic netlist) and docs/206_panel_bom.csv (PCB panel parts, from
kicad/206-panel.kicad_pcb). Run with KiCad's own python3 after gen_kicad.py and gen_panel_pcb.py. Test points are left out."""
import csv, pathlib, re, subprocess, tempfile, xml.etree.ElementTree as ET
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
def key(r): m=re.match(r"([A-Z]+)(\d+)",r); return (m[1],int(m[2]))
def refs(rs):
    """R1,R2,R3,R5 -> R1-R3,R5 (runs of 3+ collapse; a pair stays a list)"""
    rs=sorted(rs,key=key); out=[]; i=0
    while i<len(rs):
        j=i
        while j+1<len(rs) and key(rs[j+1])[0]==key(rs[i])[0] and key(rs[j+1])[1]==key(rs[j])[1]+1: j+=1
        out+= [f"{rs[i]}-{rs[j]}"] if j-i>=2 else rs[i:j+1]; i=j+1
    return ",".join(out)
def write(path,items):
    g={}
    for r,v,fp,sp,mpn in items: g.setdefault((v,fp,sp,mpn),[]).append(r)
    rows=sorted(((refs(rs),len(rs),*k) for k,rs in g.items()),key=lambda x:key(x[0].split(",")[0].split("-")[0]))
    with path.open("w",newline="") as f:
        w=csv.writer(f,quoting=csv.QUOTE_ALL,lineterminator="\n"); w.writerow(["Refs","Qty","Value","Footprint","Spec","MPN"]); w.writerows(rows)
    print("wrote",path.relative_to(ROOT),len(rows),"lines",sum(r[1] for r in rows),"parts")
with tempfile.TemporaryDirectory() as d:
    x=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/206.kicad_sch"),"-o",str(x)],check=True,capture_output=True)
    T=ET.parse(x)
fld=lambda c,n:next((f.text or "" for f in c.iter("field") if f.get("name")==n),"")
write(ROOT/"docs/206_bom.csv",[(c.get("ref"),c.findtext("value"),c.findtext("footprint"),fld(c,"Spec"),fld(c,"MPN")) for c in T.iter("comp") if not c.get("ref").startswith("TP")])
b=pcbnew.LoadBoard(str(ROOT/"kicad/206-panel.kicad_pcb"))
write(ROOT/"docs/206_panel_bom.csv",[(f.GetReference(),f.GetValue(),str(f.GetFPID().GetLibNickname())+":"+str(f.GetFPID().GetLibItemName()),f.GetFieldText("Spec") if f.HasField("Spec") else "","") for f in b.GetFootprints()])
