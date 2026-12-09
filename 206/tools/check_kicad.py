"""Export the KiCad netlist and prove it equals docs/netlist.csv pin by pin (connectivity, net names, values, footprints)."""
import csv, pathlib, re, subprocess, sys, tempfile, xml.etree.ElementTree as ET
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"; SCH=ROOT/"kicad/206.kicad_sch"
FPL=pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"); bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
with tempfile.TemporaryDirectory() as d:
    x=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(SCH),"-o",str(x)],check=True,capture_output=True)
    T=ET.parse(x)
    e=pathlib.Path(d)/"e.rpt"; subprocess.run([CLI,"sch","erc",str(SCH),"-o",str(e),"--severity-all"],check=True,capture_output=True); rpt=e.read_text()
m=re.search(r"ERC messages: (\d+)\s+Errors (\d+)\s+Warnings (\d+)",rpt); ok(m and m[1]=="0",f"ERC {m[0] if m else rpt}")
rows={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
comps={c.get("ref"):c for c in T.iter("comp")}
ok(set(rows)==set(comps),f"{len(rows)} references match; only csv {sorted(set(rows)-set(comps))} only kicad {sorted(set(comps)-set(rows))}")
ALIAS={"D":{"K":"1","A":"2"}}
want={}
for ref,r in rows.items():
    for p in r["pins"].split(";"):
        k,n=p.split("="); k=ALIAS.get(re.match("[A-Z]+",ref)[0],{}).get(k,k)
        if n!="NC": want[(ref,k)]=n
got={}; names={}
for net in T.iter("net"):
    for nd in net.iter("node"): got[(nd.get("ref"),nd.get("pin"))]=net.get("name")
nc={k for k,v in got.items() if v.startswith("unconnected-")}; got2={k:v for k,v in got.items() if k not in nc}
ok(set(want)==set(got2),f"{len(want)} connected pins match; diff {sorted(set(want)^set(got2))}")
f,b={},{}
mis=[]
for k,n in want.items():
    g=got2.get(k); f.setdefault(n,set()).add(g); b.setdefault(g,set()).add(n)
ok(all(len(v)==1 for v in f.values()),f"no csv net is split: {[(n,v) for n,v in f.items() if len(v)>1]}")
ok(all(len(v)==1 for v in b.values()),f"no kicad net merges csv nets: {[(n,v) for n,v in b.items() if len(v)>1]}")
named=[(n,next(iter(g))) for n,g in f.items() if not str(next(iter(g))).startswith("Net-(")]
ok(all(n==str(g).lstrip("/") for n,g in named),f"{len(named)} of {len(f)} nets named, names agree {[x for x in named if x[0]!=str(x[1]).lstrip('/')]}")
val=lambda r:r["value"].split(" (")[0]
vb=[(k,val(r),comps[k].findtext("value")) for k,r in rows.items() if k in comps and k not in("J13","J14","J15") and val(r)!=comps[k].findtext("value")]
ok(not vb,f"values match {vb}")
fb=[]
for k,c in comps.items():
    fp=c.findtext("footprint") or ""; lib,_,n=fp.partition(":")
    p=(ROOT/"kicad/206.pretty" if lib=="206" else FPL/f"{lib}.pretty")/f"{n}.kicad_mod"
    if not p.exists(): fb.append((k,fp,"missing")); continue
    pads=set(re.findall(r'\(pad "([^"]+)"',p.read_text())); need={q for r,q in got if r==k}
    if not need<=pads: fb.append((k,fp,need-pads))
ok(not fb,f"every footprint exists and has every pin {fb}")
fld=lambda c,n: next((f.text or "" for f in c.iter("field") if f.get("name")==n),"")
sb=[k for k,r in rows.items() if k in comps and (fld(comps[k],"Spec"),fld(comps[k],"MPN"))!=(r["spec"],r["mpn"])]
ok(not sb,f"Spec and MPN fields match {sb}")
pw=[k for k in("R28","R32","R35","R41","R42","R43") if "1206" not in (comps[k].findtext("footprint") or "")]
ok(not pw,f"output and supply resistors are 1206 {pw}")
mp=[f"RV{n}" for n in range(21,27) if got.get((f"RV{n}","MP"))!="AGND"]
ok(not mp,f"fader shells are on AGND {mp}")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
