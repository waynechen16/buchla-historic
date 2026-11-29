"""Export the KiCad netlist and prove it equals docs/netlist.csv pin by pin (connectivity, net names, values,
footprints, Spec/MPN/Origin fields). Also runs ERC (must be 0 messages at all severities)."""
import csv, pathlib, re, subprocess, sys, tempfile, xml.etree.ElementTree as ET
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); from kicad_map import sym
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"; SCH=ROOT/"kicad/281.kicad_sch"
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
want={}; ncw=set()
for ref,r in rows.items():
    _,_,alias,extra=sym(ref,r)
    for p in r["pins"].split(";"):
        k,n=p.split("="); k=alias.get(k,k)
        if n=="NC": ncw.add((ref,k))
        else: want[(ref,k)]=n
    ncw|={(ref,k) for k in extra}
got={}
for net in T.iter("net"):
    for nd in net.iter("node"): got[(nd.get("ref"),nd.get("pin"))]=net.get("name")
nc={k for k,v in got.items() if v.startswith("unconnected-")}; got2={k:v for k,v in got.items() if k not in nc}
ok(set(want)==set(got2),f"{len(want)} connected pins match; diff {sorted(set(want)^set(got2))[:20]}")
ok(ncw==nc,f"{len(ncw)} no-connect pins match; diff {sorted(ncw^nc)[:20]}")
ok(all(got2.get(k,"").lstrip("/")==n for k,n in want.items()),
   f"every net carries the netlist name {[(k,n,got2.get(k)) for k,n in want.items() if got2.get(k,'').lstrip('/')!=n][:10]}")
val=lambda r:r["value"].split(" (")[0]
vb=[(k,val(r),comps[k].findtext("value")) for k,r in rows.items() if k in comps and val(r)!=comps[k].findtext("value")]
ok(not vb,f"values match {vb[:10]}")
fb=[]; tbd=[]
for k,c in comps.items():
    fp=c.findtext("footprint") or ""; lib,_,n=fp.partition(":")
    if fp!=sym(k,rows[k])[1]: fb.append((k,fp,"not the kicad_map footprint")); continue
    if not fp: tbd.append(k); continue
    p=(ROOT/"kicad/281.pretty" if lib=="281" else FPL/f"{lib}.pretty")/f"{n}.kicad_mod"
    if not p.exists(): fb.append((k,fp,"missing")); continue
    pads=set(re.findall(r'\(pad "([^"]+)"',p.read_text())); need={q for r,q in got if r==k}
    if not need<=pads: fb.append((k,fp,need-pads))
ok(not fb,f"every footprint exists and has every pin {fb[:10]}")
ok(tbd and sorted(tbd)==sorted(k for k,r in rows.items() if r["value"]=="SP3T on-on-on"),f"only the ON-ON-ON mode switches have no footprint yet (SPEC 8.2): {sorted(tbd)}")
fld=lambda c,n: next((f.text or "" for f in c.iter("field") if f.get("name")==n),"")
sb=[k for k,r in rows.items() if k in comps and (fld(comps[k],"Spec"),fld(comps[k],"MPN"),fld(comps[k],"Origin"))!=(r["spec"],r["mpn"],r["origin"])]
ok(not sb,f"Spec, MPN and Origin fields match {sb[:10]}")
for sz in("1206","1210"):
    pw=[k for k,r in rows.items() if sz in r["spec"] and sz not in (comps[k].findtext("footprint") or "")]
    ok(not pw,f"parts specified {sz} use {sz} footprints {pw}")
mp=[k for k,r in rows.items() if r["value"]=="10k lin" and got.get((k,"MP"))!="AGND"]
ok(not mp,f"{sum(r["value"]=="10k lin" for r in rows.values())} panel pot shells (MP) are on AGND {mp}")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
