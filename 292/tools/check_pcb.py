"""Check kicad/292.kicad_pcb: DRC and schematic parity, panel positions against gen_panel.py, pin directions,
front bodies (vactrols clear of the panel parts), back parts clear of through-hole pads, grounds.
Run with KiCad's python3."""
import json, math, pathlib, re, subprocess, sys, tempfile
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"kicad/292.kicad_pcb"; OFF=(50.0,30.0); bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
g={}
for l in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(COL=|X_CV=|Y_OU|OUT_DX=|Y_MODE|Y_CV=|Y_KNOB=|LED_DX|BOARD=|PWR_LED=)",l): exec(l,g)
COL,XCV,YOU,YOL,ODX,YM,YI,YCV,YK,LDX,LDY=(g[k] for k in("COL","X_CV","Y_OU","Y_OL","OUT_DX","Y_MODE","Y_IN","Y_CV","Y_KNOB","LED_DX","LED_DY"))
with tempfile.TemporaryDirectory() as d:
    j=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--schematic-parity","--severity-all","--format","json","-o",str(j),str(PCB)],check=True,capture_output=True); D=json.loads(j.read_text())
ok(not D["unconnected_items"],f"unconnected {len(D['unconnected_items'])}"); ok(not D["schematic_parity"],f"schematic parity issues {len(D['schematic_parity'])}")
from collections import Counter
vt=Counter(v["type"] for v in D["violations"]); ok(not vt,f"DRC findings (all severities) {dict(vt)}")
ok(not any(k.startswith("silk") or k.startswith("text") for k in vt),f"silkscreen: nothing over pads, other silk or too small { {k:n for k,n in vt.items() if k.startswith(('silk','text'))} }")
b=pcbnew.LoadBoard(str(PCB)); F={f.GetReference():f for f in b.GetFootprints()}
xy=lambda q:(pcbnew.ToMM(q.x)-OFF[0],pcbnew.ToMM(q.y)-OFF[1])
pad=lambda r,n:xy(F[r].FindPadByNumber(n).GetPosition())
NET={r["ref"]:r for r in __import__("csv").DictReader((ROOT/"docs/netlist.csv").open())}
led=lambda net:[r for r in NET if NET[r]["value"]=="LED" and net in NET[r]["pins"]][0]
e=[]
def at(r,p,x,y):
    if math.dist(p,(x,y))>.02: e.append((r,[round(v,2) for v in p],(x,y)))
jk=lambda r:(pad(r,"S")[0],pad(r,"S")[1]-6.48)
for k,(c,x) in enumerate(zip("ABCD",COL)):
    at(f"J{3*k+1}",jk(f"J{3*k+1}"),x,YI); at(f"J{3*k+2}",jk(f"J{3*k+2}"),XCV,YCV[k]); at(f"J{3*k+3}",jk(f"J{3*k+3}"),x-ODX,YOU); at(f"J{15+k}",jk(f"J{15+k}"),x+ODX,YOL)
    a=pad(f"RV{1+30*k}","2"); at(f"RV{1+30*k}",(a[0]+7.5,a[1]),x,YK[k]); at(f"SW{k+1}",pad(f"SW{k+1}","2"),x,YM)
    for net,y in((f"LPL_{c}",YM-LDY),(f"GATEL_{c}",YM+LDY)):
        r=led(net); p1,p2=pad(r,"1"),pad(r,"2"); at(r,((p1[0]+p2[0])/2,p1[1]),x+LDX,y)
at("J13",jk("J13"),XCV,YOL)
lamp=[r for r in NET if NET[r]["value"]=="PWR LED"][0]; p1,p2=pad(lamp,"1"),pad(lamp,"2"); at(lamp,((p1[0]+p2[0])/2,(p1[1]+p2[1])/2),*g["PWR_LED"])   # series power lamp under its light pipe
ok(not e,f"panel parts at gen_panel.py positions; wrong {e[:4]}")
w=[f"SW{k+1}" for k in range(4) if not pad(f"SW{k+1}","1")[1]>pad(f"SW{k+1}","3")[1]]
w+= [r for r in F if r.startswith("J") and r!="J14" and not pad(r,"S")[1]>pad(r,"T")[1]]
w+= [r for r in F if NET.get(r,{}).get("value") in("LED","PWR LED") and not pad(r,"1")[0]<pad(r,"2")[0]]
ok(not w,f"toggle pin 1 (LOPASS) down = lever up for LOPASS, jack S down, LED cathode left; wrong {w}")
side=lambda r:"B" if F[r].IsFlipped() else "F"
front=[r for r in F if side(r)=="F"]; panel={r for r in front if not r.startswith("VC")}
ok(all(side(f"VC{k+1}")=="F" for k in range(4)) and side(lamp)=="F" and all(side(r)=="B" for r in F if r not in front),"vactrols, panel parts and the power lamp on the front, everything else on the back")
cy=lambda r,L:F[r].GetCourtyard(L).BBox()
def box(bb): return [pcbnew.ToMM(bb.GetLeft())-OFF[0],pcbnew.ToMM(bb.GetTop())-OFF[1],pcbnew.ToMM(bb.GetRight())-OFF[0],pcbnew.ToMM(bb.GetBottom())-OFF[1]]
hit=lambda a,c:a[0]<c[2]-1e-6 and c[0]<a[2]-1e-6 and a[1]<c[3]-1e-6 and c[1]<a[3]-1e-6
vb=[(f"VC{k+1}",r) for k in range(4) for r in panel if hit(box(cy(f"VC{k+1}",pcbnew.F_CrtYd)),box(cy(r,pcbnew.F_CrtYd)))]
ok(not vb,f"vactrol bodies clear of the panel parts' courtyards {vb}")
thp=[(r,box(q.GetBoundingBox())) for r in F for q in F[r].Pads() if q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH]
sb=[]
for r in F:
    if side(r)!="B": continue
    for q in F[r].Pads():
        if q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH: continue
        a=box(q.GetBoundingBox()); m=.5
        for r2,t in thp:
            if r2!=r and hit([a[0]-m,a[1]-m,a[2]+m,a[3]+m],t): sb.append((r,q.GetNumber(),r2)); break
ok(not sb,f"back SMD pads >= 0.5 mm from through-hole pads {sb[:6]}")
gz=[z.GetNetname() for z in b.Zones() if not z.GetIsRuleArea()]
ok(set(gz)=={"AGND","PGND"},f"pours: AGND (whole board, both sides) and PGND (power entry) only {sorted(set(gz))}")
ties=[r for r in NET if NET[r]["value"]=="0R"]
nets=lambda r:{q.GetNetname() for q in F[r].Pads()}
ok(sorted(tuple(sorted(nets(r))) for r in ties)==[("AGND","PGND"),("LGND","PGND")],"AGND and LGND meet PGND only through the two 0R ties")
# decoupling (gen_pcb.py DEC): each cap's supply pad near its IC supply pin; F7 10u V- end at its TL074H
dec=[r for r in NET if NET[r]["value"]=="100n"]; ten=[r for r in NET if NET[r]["value"]=="10u"]
npad=lambda r,n:xy([q for q in F[r].Pads() if q.GetNetname().lstrip("/")==n][0].GetPosition())
dd={}
for k in range(8):
    u=f"U{k+1}"; pv,pn=("4","11") if k<4 else ("13","4")
    dd[dec[2*k]]=math.dist(npad(dec[2*k],"V+"),pad(u,pv)); dd[dec[2*k+1]]=math.dist(npad(dec[2*k+1],"V-"),pad(u,pn))
    if k<4: dd[ten[k]]=math.dist(npad(ten[k],"V-"),pad(u,pn))
lim=lambda r:20.0 if r in ten else 7.0                                     # F7 10u is bulk: 20 mm (user, 2026-12-04)
far_=sorted(((round(v,1),r) for r,v in dd.items() if v>lim(r)),reverse=True)
ok(len(ten)==4 and not far_,f"decoupling: 100n per op-amp / DG412 supply pin within 7 mm (worst {max(v for r,v in dd.items() if r not in ten):.1f}), F7 10u at each TL074H V- within 20 mm (worst {max(dd[r] for r in ten):.1f}); far {far_}")
# routed lengths (layout review 2026-12-05 L-02/L-05/L-06/L-08): a cap near its pin but joined by a long detour does not count.
# route(net, pad a, pad b) = shortest copper path along the tracks (T junctions included) and the vias on it.
import heapq
from collections import defaultdict
def route(qa,qb):
    net=qa.GetNetname(); segs=[]; vias=set()
    for t in b.GetTracks():
        if t.GetNetname()!=net: continue
        if t.Type()==pcbnew.PCB_VIA_T: vias.add(xy(t.GetPosition()))
        else: segs.append((xy(t.GetStart()),xy(t.GetEnd())))
    pts=list({p for s_ in segs for p in s_}|vias); adj=defaultdict(list)
    on=lambda p,a,c:abs(math.dist(a,p)+math.dist(p,c)-math.dist(a,c))<.02
    for a,c in segs:
        ps=sorted([p for p in pts if p in(a,c) or on(p,a,c)],key=lambda p:math.dist(a,p))
        for u,v in zip(ps,ps[1:]): adj[u].append(v); adj[v].append(u)
    inside=lambda q,p:q.GetBoundingBox().Contains(pcbnew.VECTOR2I(pcbnew.FromMM(p[0]+OFF[0]),pcbnew.FromMM(p[1]+OFF[1])))
    dst={p for p in pts if inside(qb,p)}; D_={p:(0,0) for p in pts if inside(qa,p)}; h=[(0,0,p) for p in D_]
    while h:
        d_,n_,p=heapq.heappop(h)
        if p in dst: return d_,n_
        if (d_,n_)>D_[p]: continue
        for q in adj[p]:
            c_=(d_+math.dist(p,q),n_+(q in vias))
            if c_<D_.get(q,(1e9,0)): D_[q]=c_; heapq.heappush(h,(*c_,q))
    return math.inf,0
npq=lambda r,n:[q for q in F[r].Pads() if q.GetNetname().lstrip("/")==n][0]
ipin=lambda u,n:F[u].FindPadByNumber(n)
rt={}
for k in range(8):
    u=f"U{k+1}"; pv,pn=("4","11") if k<4 else ("13","4")
    rt[dec[2*k]]=route(npq(dec[2*k],"V+"),ipin(u,pv)); rt[dec[2*k+1]]=route(npq(dec[2*k+1],"V-"),ipin(u,pn))
    if k<4: rt[ten[k]]=route(npq(ten[k],"V-"),ipin(u,pn))
for k in range(4): rt[dec[16+k]]=route(npq(dec[16+k],"VL"),ipin(f"U{5+k}","12"))
u9=[r for r in NET if NET[r]["value"]=="78L05"][0]
for r in NET:
    if NET[r]["value"] in("1u",) and "LGND" in NET[r]["pins"]: n_="V+" if "=V+" in NET[r]["pins"] else "VL"; rt[r]=route(npq(r,n_),npq(u9,n_))
clamp=[r for r in NET if NET[r]["value"]=="B5819W" and "=VL" in NET[r]["pins"]][0]; rt[clamp]=route(npq(clamp,"VL"),npq(u9,"VL"))
rlim=lambda r:(15.0,2) if r in ten else (8.0,2)
far_=sorted((round(v[0],1),v[1],r) for r,v in rt.items() if v[0]>rlim(r)[0] or v[1]>rlim(r)[1])
ok(not far_,f"decoupling as routed: 100n / 1u / VL clamp <= 8 mm and <= 2 vias to their pin (worst {max(v[0] for r,v in rt.items() if r not in ten):.1f} mm), F7 10u <= 15 mm (worst {max(rt[r][0] for r in ten):.1f}); over {far_}")
# power entry (L-01/L-02): every power-entry part inside the PGND pour, nothing else in it; each 22u right after its 2R2
pz=[z for z in b.Zones() if z.GetNetname()=="PGND"][0].GetBoundingBox(); pzb=box(pz)
pin_=[r for r in NET if r!="J14" and set(re.findall(r"=([^;]+)",NET[r]["pins"]))&{"PGND","P12F","N12F","+12V","-12V"} and NET[r]["value"]!="0R"]+["J14"]
inz=lambda q:q[0]>=pzb[0]-.01 and q[1]>=pzb[1]-.01 and q[2]<=pzb[2]+.01 and q[3]<=pzb[3]+.01
outz=[r for r in pin_ if not inz(box(cy(r,pcbnew.B_CrtYd)))]
inn=[r for r in F if r not in pin_ and NET.get(r,{}).get("value")!="0R" and F[r].IsFlipped() and hit(box(cy(r,pcbnew.B_CrtYd)),pzb)]
ok(not outz and not inn,f"PGND area {[round(v,1) for v in pzb]}: power-entry parts inside (outside: {outz}), no other back part in it ({inn})")
r22=[(r,route(npq(r,n_),npq([s for s in NET if NET[s]['value']=='2R2' and '='+n_ in NET[s]['pins']][0],n_))) for n_ in("V+","V-") for r in NET if NET[r]["value"]=="22u" and "="+n_ in NET[r]["pins"]]
ok(all(v[0]<=10 for _,v in r22),f"22u filter caps routed <= 10 mm from their 2R2 {[(r,round(v[0],1),v[1]) for r,v in r22]}")
# sensitive signal nets: copper length against the pads' half perimeter (a long detour picks up the neighbours)
def ratio(n_):
    ps=[xy(q.GetPosition()) for f in F.values() for q in f.Pads() if q.GetNetname().lstrip("/")==n_]
    hp=max(p[0] for p in ps)-min(p[0] for p in ps)+max(p[1] for p in ps)-min(p[1] for p in ps)
    ln=sum(pcbnew.ToMM(t.GetLength()) for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T and t.GetNetname().lstrip("/")==n_)
    return ln,hp
sens=[n_ for n_ in {q.GetNetname().lstrip("/") for f in F.values() for q in f.Pads()} if re.match(r"(INJ|SC|NA|NB|FB7|FB8|SUM)_|SUMN$|SUMP$",n_)]
lng=sorted((round(l_-1.5*h_-10,1),n_,round(l_,1)) for n_ in sens for l_,h_ in [ratio(n_)] if l_>1.5*h_+10)
ok(not lng,f"sensitive nets (inputs, LDR / summing / feedback nodes) no longer than 1.5 x their pads' half perimeter + 10 mm; over {lng[-5:]}")
# silk references (tools/gen_silk.py): shown on the part's own side, never on a part of that side
SL=lambda r:pcbnew.B_SilkS if F[r].IsFlipped() else pcbnew.F_SilkS
bodyb={r:box(cy(r,pcbnew.B_CrtYd if F[r].IsFlipped() else pcbnew.F_CrtYd)) for r in F}
shr=lambda q,m:[q[0]+m,q[1]+m,q[2]-m,q[3]-m]
hid=[r for r in F if not F[r].Reference().IsVisible()]; wl=[r for r in F if r not in hid and F[r].Reference().GetLayer()!=SL(r)]
on=[(r,k) for r in F if r not in hid for k in F if SL(k)==SL(r) and hit(shr(box(F[r].Reference().GetBoundingBox()),.02),shr(bodyb[k],.25))]
ok(not wl and not on,f"silk references on their part's side and beside the parts, not on them; wrong side {wl}, on a part {on[:6]}")
ok(not hid,f"silk references hidden for lack of room: {hid}")
ttl=[t.GetText() for t in b.GetDrawings() if isinstance(t,pcbnew.PCB_TEXT)]
ok(any("292 QUAD LOPASS GATE" in t for t in ttl) and any("CERN-OHL-S-2.0" in t for t in ttl) and any(t.startswith("-12V") for t in ttl),"silk carries the title, the licence and the -12V end of the power header")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
