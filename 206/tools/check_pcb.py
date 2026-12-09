"""Check kicad/206.kicad_pcb: project rules, DRC, schematic parity, panel positions, pin directions, grounding, copper near metal bodies,
screw heads, MS routing, supply order, solder access.
Run with KiCad's python3. Optional argument: another .kicad_pcb (its project must sit beside it)."""
import json, math, pathlib, re, subprocess, sys, tempfile
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"kicad/206.kicad_pcb"; OFF=(50.0,30.0); bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
g={}
for l in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(W,H=|CH=|Y_OUT|BOARD=|TRIM=|HDR=)",l): exec(l,g)
CH,OX=g["CH"],g["OX"]; YO,YF,YP,YM,YI=(g[k] for k in("Y_OUT","Y_FAD","Y_PRG","Y_MON","Y_IN"))
pro=json.loads(PCB.with_suffix(".kicad_pro").read_text()); ds=pro.get("board",{}).get("design_settings",{}); ru=ds.get("rules",{})
DEF={"starved_thermal":"error","silk_over_copper":"warning","courtyards_overlap":"error","silk_overlap":"warning","text_height":"warning","clearance":"error","copper_edge_clearance":"error"}   # KiCad defaults
want={"min_clearance":.2,"min_track_width":.2,"min_via_diameter":.6,"min_copper_edge_clearance":.5,"min_hole_clearance":.25}
ok(all(ru.get(k)==v for k,v in want.items()) and ru.get("min_resolved_spokes",2)==2 and all(ds.get("rule_severities",{}).get(k,v)==v for k,v in DEF.items()) and "Power" in [c["name"] for c in pro.get("net_settings",{}).get("classes",[])],
   "project rules from gen_pcb.py present, KiCad defaults for spokes and severities, Power netclass")
with tempfile.TemporaryDirectory() as d:
    j=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--schematic-parity","--severity-all","--format","json","-o",str(j),str(PCB)],check=True,capture_output=True); D=json.loads(j.read_text())
ok(not D["unconnected_items"],f"unconnected {len(D['unconnected_items'])}"); ok(not D["schematic_parity"],f"schematic parity issues {len(D['schematic_parity'])}")
b=pcbnew.LoadBoard(str(PCB)); F={f.GetReference():f for f in b.GetFootprints()}
xy=lambda q:(pcbnew.ToMM(q.x)-OFF[0],pcbnew.ToMM(q.y)-OFF[1])
pad=lambda r,n:xy(F[r].FindPadByNumber(n).GetPosition()); net=lambda r,n:F[r].FindPadByNumber(n).GetNetname()
# front parts that nest on purpose (bodies checked by check_placement.py)
EXP={frozenset(p) for i in range(6) for p in((f"RV{21+i}",f"J{7+i}"),(f"RV{21+i}",f"SWP{1+i}"))}
co=[frozenset(i["description"].split()[-1] for i in v["items"]) for v in D["violations"] if v["type"]=="courtyards_overlap"]
ok(set(co)<=EXP,f"courtyard overlaps {len(co)}, unexpected {[sorted(x) for x in set(co)-EXP]}")
sil=[v for v in D["violations"] if v["type"]=="silk_overlap"]; ok(all("F.Silkscreen" in i["description"] for v in sil for i in v["items"]),f"silk overlaps {len(sil)} (front outlines under bodies only)")
oth=[v["type"]+": "+" / ".join(i["description"] for i in v["items"]) for v in D["violations"] if v["type"] not in("courtyards_overlap","silk_overlap")]; ok(not oth,f"other DRC findings {len(oth)} {oth[:4]}")
# positions on panel coordinates: jack barrel = 6.48 from S, fader = mid of pins 1/3 rows, toggle = pin 2
e=[]
def at(r,p,x,y):
    if math.dist(p,(x,y))>.02: e.append((r,p,(x,y)))
for i,x in enumerate(OX): q=pad(f"J{7+i}","S"); at(f"J{7+i}",(q[0],q[1]-6.48),x,YO)
for i,x in enumerate(CH):
    n=i+1; q=pad(f"J{n}","S"); at(f"J{n}",(q[0],q[1]-6.48),x,YI); at(f"SWP{n}",pad(f"SWP{n}","2"),x,YP); at(f"SWM{n}",pad(f"SWM{n}","2"),x,YM)
    a,c=pad(f"RV{20+n}","1"),pad(f"RV{20+n}","3"); at(f"RV{20+n}",((a[0]+c[0])/2+1.75,(a[1]+c[1])/2),x,YF)
hx,hy=g["HDR"]
for n,q in(("1",(hx,hy)),("2",(hx+2.54,hy)),("3",(hx,hy+2.54)),("4",(hx+2.54,hy+2.54))): at("J15",pad("J15",n),*q)
ok(not e,f"30 panel parts and J15 at panel coordinates; wrong {e[:3]}")
ok(net("J15","1")=="/V-" and net("J15","3")=="/V+" and not net("J15","2").startswith("/") and not net("J15","4").startswith("/"),f"J15 pin 1 V-, pin 3 V+, pins 2/4 NC ({[net('J15',n) for n in '1234']})")
w=[r for i in range(6) for r in(f"RV{21+i}",) if not(pad(r,"3")[1]<pad(r,"1")[1])]+[r for i in range(1,7) for r in(f"SWP{i}",f"SWM{i}") if not pad(r,"1")[1]>pad(r,"3")[1]]
ok(not w,f"fader pin 3 up, toggle pin 1 down; wrong {w}"); ok(pad("J13","1")[1]>pad("J13","10")[1],"J13 pin 1 (-12 V, red stripe) faces down")
side=[r for r,f in F.items() if f.IsFlipped()==bool(re.fullmatch(r"J([1-9]|1[0-2]|15)|RV\d+|SW[PM]\d|H\d",r))]; ok(not side,f"panel parts and the panel-light header J15 on F, rest on B; wrong {side}")
# metal-bodied front parts: no through pins of back parts, no non-ground vias, no signal tracks on F under faders/toggles
body=[(x-4.7,YF-30,x+4.7,YF+30) for x in CH]+[(x-2.54,y-4.07,x+2.54,y+4.07) for x in CH for y in(YP,YM)]; jb=[(x-4.5,y-6,x+4.5,y+4.5) for x,y in[(x,YO) for x in OX]+[(x,YI) for x in CH]]
ins=lambda q,B,m=0:any(a-m<q[0]<c+m and t-m<q[1]<u+m for a,t,c,u in B)
v=[f"{r}.{p.GetNumber()}" for r,f in F.items() if f.IsFlipped() for p in f.Pads() if p.GetDrillSize().x and ins(xy(p.GetPosition()),body+jb,pcbnew.ToMM(p.GetSize().x)/2)]; ok(not v,f"no back-part pins under front bodies {v}")
T=list(b.GetTracks()); vias=[t for t in T if t.Type()==pcbnew.PCB_VIA_T]
rd=lambda q,B:math.hypot(max(B[0]-q[0],0,q[0]-B[2]),max(B[1]-q[1],0,q[1]-B[3]))
def pts(t,st=.05):
    s_,u=xy(t.GetStart()),xy(t.GetEnd()); k=max(1,int(math.dist(s_,u)/st)); return [(s_[0]+(u[0]-s_[0])*i/k,s_[1]+(u[1]-s_[1])*i/k) for i in range(k+1)]
KM=.98   # 1 mm in gen_pcb.py, less grid rounding
v=[(t.GetNetname(),xy(t.GetPosition()),round(min(rd(xy(t.GetPosition()),B) for B in body)-.3,2)) for t in vias if t.GetNetname()!="AGND" and min(rd(xy(t.GetPosition()),B) for B in body)-.3<KM]
ok(not v,f"signal vias >= 1 mm from fader/toggle bodies {v[:3]}")
v=[]
for t in T:
    if t.Type()!=pcbnew.PCB_VIA_T and t.GetLayer()==pcbnew.F_Cu and t.GetNetname()!="AGND":
        d_=min(rd(q,B) for q in pts(t) for B in body)-t.GetWidth()/2e6
        if d_<KM: v.append((t.GetNetname(),xy(t.GetStart()),round(d_,2)))
ok(not v,f"front signal copper >= 1 mm from fader/toggle bodies {v[:3]}")
# pad distance helper; no mounting holes on this board (held by the jack and toggle nuts)
def pd(q,p):
    c=xy(p.GetPosition())
    if p.GetShape()==pcbnew.PAD_SHAPE_CIRCLE: return max(0,math.dist(q,c)-p.GetSize().x/2e6)
    bb=p.GetBoundingBox(); return rd(q,(pcbnew.ToMM(bb.GetLeft())-OFF[0],pcbnew.ToMM(bb.GetTop())-OFF[1],pcbnew.ToMM(bb.GetRight())-OFF[0],pcbnew.ToMM(bb.GetBottom())-OFF[1]))
fbod=body+[(x-4.5,y-6,x+4.5,y+6.5) for x,y in[(x,YO) for x in OX]+[(x,YI) for x in CH]]
hl=[r for r in F if r[0]=="H"]+[d for d in b.GetDrawings() if d.GetLayer()==pcbnew.Edge_Cuts and d.GetShape()==pcbnew.SHAPE_T_CIRCLE]
ok(not hl,f"no mounting holes (panel nuts carry the board) {hl[:3]}")
# MS (monitor send) copper: >= 0.8 mm from audio/supply pads, never under the film caps
loud=re.compile(r"/AC\d|/IN\d|Net-\(SWP\d-B\)|Net-\(R(1[3-58-9]|20)-Pad2\)|/O[ABCD]|/OUT\w+|[-+]12V|/[PN]12F|/V[-+]|PGND")
LP=[p for f in F.values() for p in f.Pads() if loud.fullmatch(p.GetNetname())]
fab=lambda f:[(pcbnew.ToMM(g.GetBoundingBox().GetLeft())-OFF[0],pcbnew.ToMM(g.GetBoundingBox().GetTop())-OFF[1],pcbnew.ToMM(g.GetBoundingBox().GetRight())-OFF[0],pcbnew.ToMM(g.GetBoundingBox().GetBottom())-OFF[1]) for g in f.GraphicalItems() if g.GetLayer()==pcbnew.B_Fab and isinstance(g,pcbnew.PCB_SHAPE) and g.GetShape()==pcbnew.SHAPE_T_RECT]
CB=[B for n in range(1,7) for B in fab(F[f"C{n}"])]
v=[];u=[];mn=9
for t in T:
    if not re.fullmatch(r"Net-\(SWM\d-A\)",t.GetNetname()): continue
    q_=[xy(t.GetPosition())] if t.Type()==pcbnew.PCB_VIA_T else pts(t,.1); w_=.3 if t.Type()==pcbnew.PCB_VIA_T else t.GetWidth()/2e6
    for p in LP:
        if not(p.GetDrillSize().x or t.Type()==pcbnew.PCB_VIA_T or t.GetLayer()==pcbnew.B_Cu): continue
        d_=min(pd(q,p) for q in q_)-w_; mn=min(mn,d_)
        if d_<.78: v.append((t.GetNetname(),p.GetParentFootprint().GetReference()+"."+p.GetNumber(),round(d_,2)))
    if (t.Type()==pcbnew.PCB_VIA_T or t.GetLayer()==pcbnew.B_Cu) and any(rd(q,B)<w_ for q in q_ for B in CB): u.append(t.GetNetname())
ok(len(CB)==6 and not v and not u,f"MS copper >= 0.8 mm from audio/supply pads (min {mn:.2f}) and not under C1-C6 {sorted(set(v))[:3]} {sorted(set(u))}")
# no side-by-side runs: SUMB vs OUTALL, MS vs audio/supply tracks (same layer; length of track whose edge gap is under the limit)
def side(a,bs,lim):
    A=[(t.GetLayer(),q,t.GetWidth()/2e6) for t in T if t.Type()!=pcbnew.PCB_VIA_T and re.fullmatch(a,t.GetNetname()) for q in pts(t,.1)]
    Bq=[(t.GetLayer(),q,t.GetWidth()/2e6) for t in T if t.Type()!=pcbnew.PCB_VIA_T and bs.fullmatch(t.GetNetname()) for q in pts(t,.1)]
    L=0;mn=9
    for l,q,w in A:
        d_=min((math.dist(q,z)-w-w2 for l2,z,w2 in Bq if l2==l and abs(q[0]-z[0])<3 and abs(q[1]-z[1])<3),default=9); mn=min(mn,d_)
        if d_<lim: L+=.1
    return L,mn
L1,m1=side(r"/SUMB",re.compile(r"/OUTALL"),1.0); ok(L1<=1,f"SUMB beside OUTALL with < 1.0 mm gap: {L1:.1f} mm (min gap {m1:.2f})")
L2,m2=side(r"Net-\(SWM\d-A\)",loud,.7); ok(L2<=1,f"MS beside audio/supply tracks with < 0.7 mm gap: {L2:.1f} mm (min gap {m2:.2f})")
L3,m3=side(r"/SUM[ABC]|/MONSUM",re.compile(r"/V[-+]"),.6); ok(L3<=0,f"summing nodes beside V+/V- with < 0.6 mm gap: {L3:.1f} mm (min gap {m3:.2f})")
SP=[p for f in F.values() for p in f.Pads() if p.GetNetname() in("/V+","/V-")]; sv=[]; smin=9   # vias too (2026-12-06, Gemini M7: a SUMA via 0.39 mm from C13)
for t in T:
    if not re.fullmatch(r"/SUM[ABC]|/MONSUM",t.GetNetname()): continue
    for p in SP:
        for L in(pcbnew.F_Cu,pcbnew.B_Cu):
            if not(t.IsOnLayer(L) and p.IsOnLayer(L)): continue
            a_,c_=t.GetEffectiveShape(L),p.GetEffectiveShape(L)
            if a_.Collide(c_,pcbnew.FromMM(.8)):
                d_=next(k/100 for k in range(0,81) if a_.Collide(c_,pcbnew.FromMM(k/100))); smin=min(smin,d_)
                if d_<.59: sv.append((t.GetNetname(),"via" if t.Type()==pcbnew.PCB_VIA_T else "track",p.GetParentFootprint().GetReference()+"."+p.GetNumber(),d_))
ok(not sv,f"summing-node tracks and vias >= 0.6 mm from V+/V- pads (min {smin:.2f}) {sv[:3]}")
agv=[t.GetPosition() for t in T if t.Type()==pcbnew.PCB_VIA_T and t.GetNetname()=="AGND"]
sl=[]
for z in b.Zones():
    if z.GetNetname()!="AGND" or z.GetIsRuleArea() or not z.IsOnLayer(pcbnew.B_Cu): continue
    fp_=z.GetFilledPolysList(pcbnew.B_Cu)
    for k_ in range(fp_.OutlineCount()):
        o=fp_.Outline(k_)
        if abs(o.Area())/1e12<5 and not any(o.PointInside(v) for v in agv): sl.append(round(abs(o.Area())/1e12,1))
ok(not sl,f"no back AGND slivers (< 5 mm2 without a via) {sl}")
# V+ reaches C13 before U1 pin 4: the copper at U1.4 leads to C13.1 and nothing else
def reach(net,start,stop):
    segs=[t for t in T if t.GetNetname()==net]; pads=[(f.GetReference()+"."+p.GetNumber(),p) for f in F.values() for p in f.Pads() if p.GetNetname()==net]
    on=lambda q,p:pd(q,p)<1e-3; seen=set(); got={start}; todo=[q for t in segs for q in(xy(t.GetStart()),xy(t.GetEnd())) if on(q,dict(pads)[start])]
    while todo:
        q=todo.pop()
        for t in segs:
            if id(t) in seen: continue
            a_,c_=xy(t.GetStart()),xy(t.GetEnd())
            if min(math.dist(q,a_),math.dist(q,c_))<1e-3:
                seen.add(id(t))
                for z in(a_,c_):
                    hit_=[n for n,p in pads if on(z,p)]
                    got|=set(hit_)
                    if stop not in hit_: todo.append(z)
    return got
r_=reach("/V+","U1.4","C13.1"); ok(r_=={"U1.4","C13.1"},f"V+ reaches U1 pin 4 only through C13 {sorted(r_)}")
# hand soldering: back SMD pads clear of front through-hole pads
v=[]
for f in F.values():
    if not f.IsFlipped(): continue
    for p in f.Pads():
        if p.GetDrillSize().x: continue
        for gg in F.values():
            if gg.IsFlipped() or gg.GetReference()[0]=="H": continue
            for q in gg.Pads():
                d_=min(pd(xy(q.GetPosition()),p)-q.GetSize().x/2e6,9); lim=1.2 if f.GetReference() in("D1","D2") else .8
                if d_<lim: v.append((f.GetReference(),gg.GetReference()+"."+q.GetNumber(),round(d_,2)))
ok(not v,f"back SMD pads >= 0.8 mm (D1/D2 >= 1.2 mm) from front through-hole pads {v[:3]}")
# grounds meet only in R40; pours; power widths
br=[r for r,f in F.items() if {p.GetNetname() for p in f.Pads()}>={"AGND","PGND"}]; ok(br==["R40"],f"AGND-PGND joined only by {br}")
# PGND floor 50 mm2 (was 60): since the power LED (2026-11-27) V- crosses the front PGND pour (58 mm2); MS tracks no longer do
z={(q.GetNetname(),b.GetLayerName(q.GetFirstLayer())):q.GetFilledArea()/1e12 for q in b.Zones() if not q.GetIsRuleArea()}; ok(all(z.get((n,l),0)>a for n,a in(("AGND",4000),("PGND",50)) for l in("F.Cu","B.Cu")),f"pour areas mm2 { {k:round(x) for k,x in z.items()} }")
fz=[q for q in b.Zones() if q.GetNetname()=="AGND" and q.IsOnLayer(pcbnew.F_Cu)][0].GetFilledPolysList(pcbnew.F_Cu)
rows=[y/10 for y in range(510,710,2) if all(fz.Contains(pcbnew.VECTOR2I(int((x/10+OFF[0])*1e6),int((y/10+OFF[1])*1e6))) for x in range(300,511,2))]
ok(len(rows)>=10,f"front AGND joins left and right between y 51 and 71: {len(rows)*.2:.1f} mm of straight full-width rows")
P={"+12V","-12V","/P12F","/N12F","/V+","/V-","PGND"}; v=[t.GetNetname() for t in T if t.Type()!=pcbnew.PCB_VIA_T and t.GetNetname() in P and t.GetWidth()<pcbnew.FromMM(.6)]; ok(not v,f"power tracks >= 0.6 mm {v[:3]}")
bb=b.GetBoardEdgesBoundingBox(); w_,h_=pcbnew.ToMM(bb.GetWidth())-.1,pcbnew.ToMM(bb.GetHeight())-.1; ok(abs(w_-80)<.02 and abs(h_-(g["BOARD"][1]-g["BOARD"][0]))<.02,f"outline {w_:.2f} x {h_:.2f} mm")
sys.path.insert(0,str(ROOT.parent/"series")); import models3d
m3=models3d.missing(PCB); ok(not m3,f"every footprint has a 3D model file that exists {m3}")
print(f"{len(F)} footprints, {len(T)-len(vias)} segments {sum(t.GetLength() for t in T if t not in vias)/1e6:.0f} mm, {len(vias)} vias ({sum(t.GetNetname()=='AGND' for t in vias)} ground)")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
