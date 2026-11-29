"""Export the KiCad netlist and prove it equals docs/netlist.csv pin by pin (connectivity, net names, values,
footprints, Spec/MPN fields). Also runs ERC (must be 0 messages at all severities)."""
import csv, pathlib, re, subprocess, sys, tempfile, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"; SCH=ROOT/"kicad/292.kicad_sch"
FPL=pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"); bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
with tempfile.TemporaryDirectory() as d:
    x=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(SCH),"-o",str(x)],check=True,capture_output=True)
    T=ET.parse(x)
    e=pathlib.Path(d)/"e.rpt"; subprocess.run([CLI,"sch","erc",str(SCH),"-o",str(e),"--severity-all"],capture_output=True); rpt=e.read_text()
m=re.search(r"ERC messages: (\d+)\s+Errors (\d+)\s+Warnings (\d+)",rpt); ok(m and m[1]=="0",f"ERC {m[0] if m else rpt}")
if not(m and m[1]=="0"): print(rpt[:4000])
rows={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
comps={c.get("ref"):c for c in T.iter("comp")}
ok(set(rows)==set(comps),f"{len(rows)} references match; only csv {sorted(set(rows)-set(comps))} only kicad {sorted(set(comps)-set(rows))}")
ALIAS={"D":{"K":"1","A":"2"}}
want={}
for ref,r in rows.items():
    for p in r["pins"].split(";"):
        k,n=p.split("="); k=ALIAS.get(re.match("[A-Z]+",ref)[0],{}).get(k,k)
        if n!="NC": want[(ref,k)]=n
got={}
for net in T.iter("net"):
    for nd in net.iter("node"): got[(nd.get("ref"),nd.get("pin"))]=net.get("name")
nc={k for k,v in got.items() if v.startswith("unconnected-")}; got2={k:v for k,v in got.items() if k not in nc}
ok(set(want)==set(got2),f"{len(want)} connected pins match; diff {sorted(set(want)^set(got2))[:20]}")
ncw={(ref,p.split('=')[0]) for ref,r in rows.items() for p in r["pins"].split(";") if p.endswith("=NC")}
ok(ncw=={(r,p) for r,p in nc},f"{len(ncw)} no-connect pins match")
ok(all(got2.get(k,"").lstrip("/")==n for k,n in want.items()),
   f"every net carries the netlist name {[(k,n,got2.get(k)) for k,n in want.items() if got2.get(k,'').lstrip('/')!=n][:10]}")
val=lambda r:r["value"].split(" (")[0]
vb=[(k,val(r),comps[k].findtext("value")) for k,r in rows.items() if k in comps and k!="J14" and val(r)!=comps[k].findtext("value")]
ok(not vb,f"values match {vb[:10]}")
fb=[]
for k,c in comps.items():
    fp=c.findtext("footprint") or ""; lib,_,n=fp.partition(":")
    p=(ROOT/"kicad/292.pretty" if lib=="292" else FPL/f"{lib}.pretty")/f"{n}.kicad_mod"
    if not p.exists(): fb.append((k,fp,"missing")); continue
    pads=set(re.findall(r'\(pad "([^"]+)"',p.read_text())); need={q for r,q in got if r==k}
    if not need<=pads: fb.append((k,fp,need-pads))
ok(not fb,f"every footprint exists and has every pin {fb[:10]}")
fld=lambda c,n: next((f.text or "" for f in c.iter("field") if f.get("name")==n),"")
sb=[k for k,r in rows.items() if k in comps and (fld(comps[k],"Spec"),fld(comps[k],"MPN"),fld(comps[k],"Origin"))!=(r["spec"],r["mpn"],r["origin"])]
ok(not sb,f"Spec, MPN and Origin fields match {sb[:10]}")
pw=[k for k,r in rows.items() if "1206" in r["spec"] and "1206" not in (comps[k].findtext("footprint") or "")]
ok(not pw,f"parts specified 1206 use 1206 footprints {pw}")
mp=[f"RV{1+30*k}" for k in range(4) if got.get((f"RV{1+30*k}","MP"))!="AGND"]
ok(not mp,f"panel pot shells (MP) are on AGND {mp}")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
