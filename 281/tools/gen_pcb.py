"""Build kicad/281.kicad_pcb: ONE board behind the panel carries every part (user decision 2026-12-03, SPEC 10).
Run with KiCad's own python3. Coordinates: panel mm, origin panel top-left, seen from the FRONT (= KiCad top view), so they
match gen_panel.py; KiCad = panel + OFF. F.Cu faces the panel: jacks, knobs, switches and the 0805 lamps sit there at their
panel holes (orientation found by matching the pads). Everything else is on B.Cu, the rear face: each part gets a row band
(its channel's panel row; shared parts span two rows; power, reference and OR'S anywhere / lower half), an initial greedy spot
near the pads it connects to, then simulated annealing on weighted net length with hard rules: courtyards never overlap,
stay clear of every through-hole pad and the T812 cutouts, and through-hole parts on the rear keep their pins out of the
front parts' bodies. Decoupling caps are tied to their IC supply pin. 4 copper layers (In1 = AGND plane, later).
Options: seed=N steps=N out=path. Refuses to overwrite a board edited by hand (--force). Writes docs/281_pcb_placement.png."""
import csv, hashlib, json, math, pathlib, random, re, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a)
PCB=pathlib.Path(ARG["out"]) if "out" in ARG else ROOT/"kicad/281.kicad_pcb"; STAMP=PCB.parent/f".{PCB.stem}_pcb.sha256"
if PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit(f"{PCB.name} was edited after generation; not overwriting (--force to override)")
SEED=int(ARG.get("seed",1)); STEPS=int(ARG.get("steps",6000000)); random.seed(SEED)
OFF=(50.0,30.0); mm=pcbnew.FromMM
def V(x,y): return pcbnew.VECTOR2I(mm(x+OFF[0]),mm(y+OFF[1]))
def XY(v): return (pcbnew.ToMM(v.x)-OFF[0],pcbnew.ToMM(v.y)-OFF[1])
sys.path.insert(0,str(ROOT/"tools")); from pcb_front import *
# ---------------- board, nets, footprints ----------------
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/281.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    T=ET.parse(f)
b=pcbnew.CreateEmptyBoard(); ds=b.GetDesignSettings(); ds.SetCopperLayerCount(4); ds.SetBoardThickness(mm(1.6))
nets={}; pin={}
for n in T.iter("net"):
    ni=pcbnew.NETINFO_ITEM(b,n.get("name")); b.Add(ni); nets[n.get("name").lstrip("/")]=ni
    for k in n.iter("node"): pin[(k.get("ref"),k.get("pin"))]=ni
def load(lib,name): fp=pcbnew.FootprintLoad(str(ROOT/"kicad/281.pretty") if lib=="281" else f"{FPL}/{lib}.pretty",name); fp.SetFPID(pcbnew.LIB_ID(lib,name)); return fp
FP={}
for c in T.iter("comp"):
    ref=c.get("ref"); fp=load(*c.find("footprint").text.split(":")); fp.SetReference(ref); fp.SetValue(c.find("value").text)
    for q in c.iter("field"):
        if q.get("name")=="Datasheet": fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(q.text or "")
        elif q.get("name") not in("Footprint","Description","Reference","Value"): fp.SetField(q.get("name"),q.text or ""); fp.GetField(q.get("name")).SetVisible(False)
    fp.SetPath(pcbnew.KIID_PATH(c.find("sheetpath").get("tstamps")+c.find("tstamps").text))
    b.Add(fp); FP[ref]=fp
    for p in fp.Pads():
        ni=pin.get((ref,p.GetNumber()))
        if ni: p.SetNet(ni)
def padlist(fp): return [(p.GetNumber(),*XY(p.GetPosition())) for p in fp.Pads()]
for r,(k,x,y,a) in FRONT.items():
    fp=FP[r]
    if k=="led":
        fp.SetOrientationDegrees(0); fp.SetPosition(V(0,0)); c=XY(fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter()); fp.SetPosition(V(x-c[0],y-c[1])); continue
    want=[(n,x+rot((dx,dy),a)[0],y+rot((dx,dy),a)[1]) for n,dx,dy in EXP[k]]
    for ka in(0,90,180,270):
        fp.SetOrientationDegrees(ka); fp.SetPosition(V(0,0)); have=padlist(fp)
        n0=want[0][0]; p0=next(q for q in have if q[0]==n0); t=(want[0][1]-p0[1],want[0][2]-p0[2])
        if all(any(h[0]==n and abs(h[1]+t[0]-wx)<.02 and abs(h[2]+t[1]-wy)<.02 for h in have) for n,wx,wy in want): fp.SetPosition(V(*t)); break
    else: sys.exit(f"no orientation of {r} ({fp.GetFPID().GetLibItemName()}) matches the {k} pads")
# ---------------- outline and T812 cutouts (corner reliefs r 0.6 for a 1 mm cutter; row A opens into the top edge) ----------------
RR=0.6; CW,CH=11.63,12.90
def relief(c,u1,u2,inside):
    """270 deg arc around corner c between the two edges, on the side away from the cut region (inside(pt) -> True in the cut)"""
    a1=math.atan2(-u1[1],-u1[0]); a2=math.atan2(u2[1],u2[0]); d=(a2-a1+math.pi)%(2*math.pi)-math.pi
    for dd in(d,d-2*math.pi*math.copysign(1,d)):
        m=(c[0]+RR*math.cos(a1+dd/2),c[1]+RR*math.sin(a1+dd/2))
        if not inside(m): return [(c[0]+RR*math.cos(a1+dd*i/18),c[1]+RR*math.sin(a1+dd*i/18)) for i in range(19)]
def poly(pts,layer=pcbnew.Edge_Cuts):
    s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_POLY); s.SetPolyPoints([V(*q) for q in pts]); s.SetLayer(layer); s.SetWidth(mm(.1)); s.SetFilled(False); b.Add(s)
CUT=[(XI2-CW/2,y+DSW-CH/2,XI2+CW/2,y+DSW+CH/2) for y in YC]
def rect_cut(r):
    x0,y0,x1,y1=r; ins=lambda q:x0<q[0]<x1 and y0<q[1]<y1; pts=[]
    for c,u1,u2 in(((x0,y0),(0,-1),(1,0)),((x1,y0),(1,0),(0,1)),((x1,y1),(0,1),(-1,0)),((x0,y1),(-1,0),(0,-1))): pts+=relief(c,u1,u2,ins)
    return pts
NOTCH=CUT[0]; assert NOTCH[1]-Y0<1.0                                  # 0.2 mm sliver: open it into the top edge
def outline():
    r=1.0; pts=[]
    arc=lambda cx,cy,a0:[(cx+r*math.cos(math.radians(a0+90*i/6)),cy+r*math.sin(math.radians(a0+90*i/6))) for i in range(7)]
    nx0,_,nx1,ny1=NOTCH; ins=lambda q:nx0<q[0]<nx1 and q[1]<ny1
    pts+=arc(X0+r,Y0+r,180)+[(nx0,Y0)]+relief((nx0,ny1),(0,1),(1,0),ins)+relief((nx1,ny1),(1,0),(0,-1),ins)+[(nx1,Y0)]
    pts+=arc(X1-r,Y0+r,270)+arc(X1-r,Y1-r,0)+arc(X0+r,Y1-r,90)
    return pts
poly(outline())
for c in CUT[1:]: poly(rect_cut(c))
# ---------------- rear parts: geometry per rotation ----------------
MOV=[r for r in FP if r not in FRONT]
for r in MOV: FP[r].Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
# multi-pin SMD parts (SOT, SOIC) keep GAP mm clear around their courtyard: their middle pins can only leave outward, and two
# touching courtyards leave ~0.5 mm between pads, less than one 0.25 mm track with clearance (Q204 was walled in, 2026-12-03)
GAP=float(ARG.get("gap",.3))
GEO={}
for r in MOV:
    fp=FP[r]; GEO[r]={}
    for a in(0,90,180,270):
        fp.SetOrientationDegrees(a); fp.SetPosition(V(0,0)); bb=fp.GetCourtyard(pcbnew.B_CrtYd).BBox(); c=XY(bb.GetCenter())
        m=GAP if len(fp.Pads())>=3 and not any(p.GetDrillSize().x for p in fp.Pads()) else 0
        GEO[r][a]=(pcbnew.ToMM(bb.GetWidth())/2+m,pcbnew.ToMM(bb.GetHeight())/2+m,[(p.GetNumber(),XY(p.GetPosition())[0]-c[0],XY(p.GetPosition())[1]-c[1]) for p in fp.Pads()],c)
THT={r for r in MOV if any(p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH for p in FP[r].Pads())}
# obstacles for rear courtyards: through-hole pads of the front parts (+0.35), cutouts (+relief +0.3); front bodies for rear THT pins
OBS=[]; FCRT=[]
for r in FRONT:
    for p in FP[r].Pads():
        if p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH:
            bb=p.GetBoundingBox(); (a,c),(e,f)=XY(bb.GetOrigin()),XY(bb.GetEnd()); OBS.append((a-.35,c-.35,e+.35,f+.35))
    bb=FP[r].GetCourtyard(pcbnew.F_CrtYd).BBox(); (a,c),(e,f)=XY(bb.GetOrigin()),XY(bb.GetEnd()); FCRT.append((a,c,e,f))
for x0,y0,x1,y1 in CUT: OBS.append((x0-RR-.3,(Y0-5 if y0-Y0<1 else y0-RR-.3),x1+RR+.3,y1+RR+.3))
# ---------------- roles: region (y band), decoupling ties, net weights ----------------
BAND={"A":(Y0,RULES[1]),"B":(RULES[1],RULES[2]),"C":(RULES[2],RULES[3]),"D":(RULES[3],YB),"AB":(Y0,RULES[2]),"CD":(RULES[2],YB),"*":(Y0,Y1),"low":(RULES[2],Y1)}
def chan(r): return "".join(sorted({n[0] for n in PIN[r].values() if re.match(r"[ABCD]_",n)}))
def region(r):
    if r in TIE: return BAND["*"]                         # decoupling caps follow their IC through the tie, wherever the IC ends up
    if r in THT: return BAND["*"]                         # rear through-hole parts: pins need a spot free of front bodies, few exist
    if r.startswith("IC11") or any(n.startswith(("ORAB","ORCD")) for n in PIN[r].values()): return BAND["low"]
    c=chan(r); return BAND.get(c,BAND["*"]) if c else BAND["*"]
REG={r:region(r) for r in MOV}
FPK={r:str(FP[r].GetFPID().GetLibItemName()) for r in MOV}
WN={"V+":.1,"V-":.1,"VL":.3,"VREF":.3}; HIZ=re.compile(r"\w_(QG|TR|ACC|C|INT|IABC)$")
NETS={}                                                   # net -> [weight, fixed points, [(part, dx-dy getter)]]
for r,p in PIN.items():
    for pn,n in p.items():
        if n in("AGND","NC"): continue
        NETS.setdefault(n,[WN.get(n,2.0 if HIZ.match(n) else 1.0),[],[]])
        if r in FRONT:
            for q in FP[r].Pads():
                if q.GetNumber()==pn: NETS[n][1].append(XY(q.GetPosition()))
        else: NETS[n][2].append((r,pn))
PNETS={r:sorted({n for pn,n in PIN[r].items() if n in NETS}) for r in MOV}
# ---------------- state, legality ----------------
S={}                                                      # ref -> [x, y, angle]
CELL=3.0; GRID={}
def cells(q): return [(i,j) for i in range(int(q[0]//CELL),int(q[2]//CELL)+1) for j in range(int(q[1]//CELL),int(q[3]//CELL)+1)]
OGRID={}
for k,o in enumerate(OBS):
    for c in cells(o): OGRID.setdefault(c,[]).append(o)
def rect(r,x,y,a): hw,hh=GEO[r][a][:2]; return (x-hw,y-hh,x+hw,y+hh)
hit=lambda a,c:a[0]<c[2] and c[0]<a[2] and a[1]<c[3] and c[1]<a[3]
def legal(r,x,y,a,skip=(),band=False):
    q=rect(r,x,y,a); lo,hi=REG[r] if band else (Y0,Y1)
    if q[0]<X0+.25 or q[2]>X1-.25 or q[1]<max(Y0+.25,lo) or q[3]>min(Y1-.25,hi): return False
    for c in cells(q):
        if any(hit(q,o) for o in OGRID.get(c,())): return False
        for o in GRID.get(c,()):
            if o!=r and o not in skip and hit(q,rect(o,*S[o])): return False
    if r in THT:
        for pn,dx,dy in GEO[r][a][2]:
            pq=(x+dx-1,y+dy-1,x+dx+1,y+dy+1)
            if any(hit(pq,f) for f in FCRT): return False
    return True
def put(r):
    for c in cells(rect(r,*S[r])): GRID.setdefault(c,set()).add(r)
def take(r):
    for c in cells(rect(r,*S[r])): GRID[c].discard(r)
def pins_of(r,n,x=None,y=None,a=None):
    x,y,a=S[r] if x is None else (x,y,a); return [(x+dx,y+dy) for pn,dx,dy in GEO[r][a][2] if PIN[r].get(pn)==n]
def ncost(n):
    w,fx,mv=NETS[n]; pts=list(fx)
    for r,pn in mv:
        if r in S: x,y,a=S[r]; pts+=[(x+dx,y+dy) for q,dx,dy in GEO[r][a][2] if q==pn]
    if len(pts)<2: return 0.0
    xs=[p[0] for p in pts]; ys=[p[1] for p in pts]; return w*(max(xs)-min(xs)+max(ys)-min(ys))
def tcost(r):                                             # decoupling tie + soft row band (10 per mm outside)
    if r not in S: return 0.0
    lo,hi=REG[r]; q=rect(r,*S[r]); pen=10.0*(max(0.0,lo-q[1])+max(0.0,q[3]-hi))
    if r not in TIE: return pen
    ic,pn=TIE[r]
    if ic not in S: return 0.0
    n=PIN[ic][pn]; a=pins_of(r,n); x,y,ang=S[ic]; c=[(x+dx,y+dy) for q,dx,dy in GEO[ic][ang][2] if q==pn][0]
    return pen+12.0*min(abs(p[0]-c[0])+abs(p[1]-c[1]) for p in a)
TIED={}
for c,(ic,_) in TIE.items(): TIED.setdefault(ic,[]).append(c)
# ---------------- initial placement: big parts first, nearest legal spot to the pads they connect to ----------------
order=sorted(MOV,key=lambda r:-GEO[r][0][0]*GEO[r][0][1])
def target(r):
    pts=[]
    for n in PNETS[r]:
        w,fx,mv=NETS[n]; pts+=fx+[tuple(S[q][:2]) for q,_ in mv if q in S and q!=r]
    if r in TIE and TIE[r][0] in S: pts=[tuple(S[TIE[r][0]][:2])]*4
    lo,hi=REG[r]; cy=(max(lo,Y0)+min(hi,Y1))/2
    if not pts: return ((X0+X1)/2,cy)
    return (sum(p[0] for p in pts)/len(pts),min(max(sum(p[1] for p in pts)/len(pts),lo+1),hi-1))
fail=[]
for r in order:
    tx,ty=target(r); done=False
    for band in(True,False):
     if done: break
     for k in range(0,320):
         d=k*.5
         if band and d>25: break
         ring=[(tx+i*.5,ty+d*s) for i in range(-k,k+1) for s in((-1,1) if k else (1,))]+[(tx+d*s,ty+j*.5) for j in range(-k+1,k) for s in(-1,1)]
         ring.sort(key=lambda p:abs(p[0]-tx)+abs(p[1]-ty))
         for x,y in ring:
             for a in((0,90) if GEO[r][0][0]>=GEO[r][0][1] else (90,0)):
                 if legal(r,x,y,a,band=band): S[r]=[x,y,a]; put(r); done=True; break
             if done: break
         if done: break
    if not done: fail.append(r)
if fail: sys.exit(f"initial placement: no legal spot for {fail}")
cost={n:ncost(n) for n in NETS}; tie={r:tcost(r) for r in MOV}
def total(): return sum(cost.values())+sum(tie.values())
def out_band(): return [r for r in MOV if (lambda lo,hi,q:lo-q[1]>1e-6 or q[3]-hi>1e-6)(*REG[r],rect(r,*S[r]))]
print("outside their row band:",out_band() or "none")
print(f"initial: net length {sum(cost.values()):.0f}, decoupling ties {sum(tie.values()):.0f}")
# ---------------- annealing ----------------
def affected(rs):
    ns=set(); ts=set()
    for r in rs: ns.update(PNETS[r]); ts.add(r); ts.update(TIED.get(r,()))
    return ns,ts
T0,T1=4.0,0.01; t0=time.time(); acc=0
for it in range(STEPS):
    T=T0*(T1/T0)**(it/STEPS); r=random.choice(MOV); m=random.random()
    if m<.12:                                              # swap with a part of the same region or the same footprint (IC5 got
        o=random.choice(MOV)                               # stuck a row away from its band, 2026-12-03); tied caps travel along
        if o==r or (REG[o]!=REG[r] and FPK[o]!=FPK[r]): continue
        old={r:S[r][:],o:S[o][:]}; new={r:[S[o][0],S[o][1],S[r][2]],o:[S[r][0],S[r][1],S[o][2]]}
        for a_,b_ in((r,o),(o,r)):
            for c_ in TIED.get(a_,()):
                if c_ not in old: old[c_]=S[c_][:]; new[c_]=[S[c_][0]+S[b_][0]-S[a_][0],S[c_][1]+S[b_][1]-S[a_][1],S[c_][2]]
    elif m<.30: old={r:S[r][:]}; new={r:[S[r][0],S[r][1],random.choice((0,90,180,270))]}
    else:
        s=.2+7*(T/T0)**.6; old={r:S[r][:]}; new={r:[round((S[r][0]+random.gauss(0,s))*8)/8,round((S[r][1]+random.gauss(0,s))*8)/8,S[r][2]]}
        if r in TIED and random.random()<.5:               # move an IC together with its decoupling caps
            for c_ in TIED[r]: old[c_]=S[c_][:]; new[c_]=[S[c_][0]+new[r][0]-S[r][0],S[c_][1]+new[r][1]-S[r][1],S[c_][2]]
    for q in old: take(q)
    ok=all(legal(q,*new[q],skip=tuple(old)) for q in new)
    if not ok:
        for q in old: put(q)
        continue
    ns,ts=affected(old); before=sum(cost[n] for n in ns)+sum(tie[t] for t in ts)
    for q in new: S[q]=new[q]
    nc={n:ncost(n) for n in ns}; nt={t:tcost(t) for t in ts}; after=sum(nc.values())+sum(nt.values())
    if after<=before or random.random()<math.exp((before-after)/T):
        cost.update(nc); tie.update(nt); acc+=1
    else:
        for q in old: S[q]=old[q]
    for q in old: put(q)
print("outside their row band:",out_band() or "none")
print(f"anneal: {STEPS} steps, {acc} accepted, {time.time()-t0:.0f} s; net length {sum(cost.values()):.0f}, decoupling ties {sum(tie.values()):.0f}")
# ---------------- apply ----------------
for r in MOV:
    x,y,a=S[r]; fp=FP[r]; fp.SetOrientationDegrees(a); c=GEO[r][a][3]; fp.SetPosition(V(x-c[0],y-c[1]))
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
for r in FRONT: FP[r].Reference().SetVisible(False); FP[r].Value().SetVisible(False)
# ---------------- routing: tools/route.cpp (negotiated-congestion grid router, from 206) on F.Cu / B.Cu / In2.Cu ----------------
# Stack-up: F signal, In1 solid AGND (reference for the rear parts), In2 signal + AGND fill, B signal. Two signal layers stall
# at ~7000 conflicts on this board (2026-12-03), so In2 carries signals too (layers=2 for the old behaviour).
# AGND: every rear SMD ground pad gets a short stub and a via into the In1 AGND plane (router mode 1); through-hole ground pads
# reach the planes directly. The T812 cutouts are passed as blocked pads. Metal knob / toggle bodies: no F copper under them.
WIDE={"+12V","-12V","P12F","N12F"}
QUIET=re.compile(r"\w_(QG|TR|ACC|C|CR|INT|IABC|N20|WA|WD)$"); LOUD=re.compile(r"\w_(PULSE|PJ|T|L|AL|G1|G2|G4|LED)$|^Q(AB|CD)")
if "--place-only" not in sys.argv:
    N_=list(nets); idx={n:i for i,n in enumerate(N_)}
    pads=[]
    for r_,fp in FP.items():
        for q in fp.Pads():
            bb=q.GetBoundingBox(); x,y=XY(q.GetPosition()); th=q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH
            if q.GetAttribute()==pcbnew.PAD_ATTRIB_NPTH: th=True
            pads.append((idx.get(q.GetNetname().lstrip("/"),-1),x,y,pcbnew.ToMM(bb.GetWidth()),pcbnew.ToMM(bb.GetHeight()),int(q.GetShape()==pcbnew.PAD_SHAPE_CIRCLE),1 if th else 2 if r_ in FRONT else 0))
    for x0,y0,x1,y1 in CUT:                                        # cutouts incl. corner reliefs and 0.3 mm edge clearance -> blocked "pads"
        e=RR+.15; y0=Y0-1 if y0-Y0<1 else y0
        pads.append((-1,(x0+x1)/2,(y0+y1)/2,x1-x0+2*e,y1-y0+2*e,0,1))
    body=[(x-4.9,y-5.5,x+4.9,y+5.5) for k,x,y,a in FRONT.values() if k=="pot"]+[(x-2.6,y-4.1,x+2.6,y+4.1) for k,x,y,a in FRONT.values() if k=="tog"]
    for r_ in FRONT:                                               # footprint keep-outs (jack barrel, F.Cu only): no F copper, no vias
        for z in FP[r_].Zones():
            if z.GetIsRuleArea(): bb=z.GetBoundingBox(); body.append((*XY(bb.GetOrigin()),*XY(bb.GetEnd())))
    o=[f"{X0} {Y0} {X1} {Y1}","0",str(len(N_))]
    o+=[f"{int(n in WIDE)} {1 if QUIET.search(n) else 2 if LOUD.search(n) else 0} {2 if n.startswith('unconnected-') or n=='NC' else 1 if n=='AGND' else 0} 0" for n in N_]
    o+=[str(len(pads))]+[f"{a} {x:.4f} {y:.4f} {w:.4f} {h:.4f} {c} {f}" for a,x,y,w,h,c,f in pads]
    o+=[str(len(body))]+[" ".join(f"{v:.3f}" for v in q) for q in body]+["-100 -100 -99 -99","0.3","0","0","0.8","0","0",str(float(ARG.get("pw",6)))]
    tmp=pathlib.Path(tempfile.mkdtemp()); exe=tmp/"route"
    sdk=subprocess.run(["xcrun","--show-sdk-path"],text=True,capture_output=True).stdout.strip()
    subprocess.run(["clang++","-O2","-std=c++17","-isysroot",sdk,f"-I{sdk}/usr/include/c++/v1","-o",str(exe),str(ROOT/"tools/route.cpp")],check=True)
    (tmp/"in.txt").write_text("\n".join(o)); t0=time.time(); LOG=PCB.parent/"route.log"                         # one line per router pass, readable while it runs
    with LOG.open("w") as lg: subprocess.run([str(exe),str(tmp/"in.txt"),str(tmp/"out.txt"),ARG.get("layers","3")],stderr=lg,check=True)
    print("router:",LOG.read_text().strip().splitlines()[-2:],f"{time.time()-t0:.0f} s")
    LY=(pcbnew.F_Cu,pcbnew.B_Cu,pcbnew.In2_Cu)
    for ln in (tmp/"out.txt").read_text().splitlines():
        q=ln.split(); ni=nets[N_[int(q[1])]]
        if q[0]=="V": v=pcbnew.PCB_VIA(b); v.SetPosition(V(float(q[2]),float(q[3]))); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ni); b.Add(v)
        else:
            k=pcbnew.PCB_TRACK(b); k.SetStart(V(float(q[3]),float(q[4]))); k.SetEnd(V(float(q[5]),float(q[6]))); k.SetLayer(LY[int(q[2])]); k.SetWidth(mm(float(q[7]))); k.SetNet(ni); b.Add(k)
    def pour(layer,prio=0,e=.4):
        z=pcbnew.ZONE(b); z.SetNet(nets["AGND"]); z.SetLayer(layer); z.SetAssignedPriority(prio); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25))
        z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.4)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(f"AGND_{b.GetLayerName(layer)}"); ol=z.Outline(); ol.NewOutline()
        for x,y in((X0+e,Y0+e),(X1-e,Y0+e),(X1-e,Y1-e),(X0+e,Y1-e)): q=V(x,y); ol.Append(q.x,q.y)
        b.Add(z)
    for l in(pcbnew.In1_Cu,pcbnew.In2_Cu,pcbnew.F_Cu,pcbnew.B_Cu): pour(l)
    b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
# rules: JLCPCB 4-layer standard (kept in the .kicad_pro so KiCad and kicad-cli use the same numbers)
ds.m_MinClearance=mm(.15); ds.m_TrackMinWidth=mm(.15); ds.m_ViasMinSize=mm(.45); ds.m_MinThroughDrill=mm(.25); ds.m_CopperEdgeClearance=mm(.3); ds.m_HoleClearance=mm(.25); ds.m_HoleToHoleMin=mm(.25)
pcbnew.SaveBoard(str(PCB),b); STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
pro=PCB.with_suffix(".kicad_pro"); d=json.loads(pro.read_text()) if pro.exists() else {"meta":{"filename":pro.name,"version":3}}
d.setdefault("board",{}).setdefault("design_settings",{})["rules"]={"min_clearance":.15,"min_track_width":.15,"min_via_diameter":.45,"min_through_hole_diameter":.25,
    "min_copper_edge_clearance":.3,"min_hole_clearance":.25,"min_hole_to_hole":.25}
pro.write_text(json.dumps(d,indent=2)+"\n")
print("wrote",PCB)
# ---------------- picture: docs/281_pcb_placement.png (seen from the front; rear parts coloured, airwires grey) ----------------
COL={"R":"#d9822b","C":"#3a7bd5","D":"#7c4dbe","I":"#2e7d32","Q":"#c2185b","J":"#666","R_":"#d9822b"}
def svgrect(q,fill,stroke="#222",sw=.1,dash="",op=1): return f'<rect x="{q[0]:.2f}" y="{q[1]:.2f}" width="{q[2]-q[0]:.2f}" height="{q[3]-q[1]:.2f}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"'+(f' stroke-dasharray="{dash}"' if dash else "")+'/>'
o=[f'<path d="M'+" L".join(f"{x:.2f} {y:.2f}" for x,y in outline())+'Z" fill="#e7efe2" stroke="#2e7d32" stroke-width=".3"/>']
for c in CUT[1:]: o.append('<path d="M'+" L".join(f"{x:.2f} {y:.2f}" for x,y in rect_cut(c))+'Z" fill="#fff" stroke="#c00" stroke-width=".25"/>')
o+=[f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="#bbb" stroke-width=".2" stroke-dasharray="1 1"/>' for y in RULES[1:4]+[YB]]
for r,(k,x,y,a) in FRONT.items():
    bb=FP[r].GetCourtyard(pcbnew.F_CrtYd).BBox(); q=(*XY(bb.GetOrigin()),*XY(bb.GetEnd()))
    o.append(svgrect(q,"#ffb300" if k=="led" and FRONT[r][1]==XL[0] else "#e53935" if k=="led" else "#9aa","#555",.12,".7 .5",.6 if k=="led" else .18))
    for p in FP[r].Pads():
        if p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH: bb=p.GetBoundingBox(); o.append(svgrect((*XY(bb.GetOrigin()),*XY(bb.GetEnd())),"#111","none",0,"",.85))
for n,(w,fx,mv) in NETS.items():                          # airwires: minimum spanning tree of each net (power nets left out)
    if n in("V+","V-","VL"): continue
    pts=list(fx)+[q for r,pn in mv for q in [(S[r][0]+dx,S[r][1]+dy) for k,dx,dy in GEO[r][S[r][2]][2] if k==pn]]
    if len(pts)<2: continue
    done=[pts.pop()]
    while pts:
        dmin,i,j=min((math.dist(a,c),i,j) for i,a in enumerate(pts) for j,c in enumerate(done))
        o.append(f'<line x1="{pts[i][0]:.2f}" y1="{pts[i][1]:.2f}" x2="{done[j][0]:.2f}" y2="{done[j][1]:.2f}" stroke="{"#c62828" if w>1.5 else "#777"}" stroke-width=".12" opacity=".7"/>'); done.append(pts.pop(i))
for r in MOV:
    q=rect(r,*S[r]); o.append(svgrect(q,COL.get(r[0],"#777"),"#222",.08,"",.55))
    w=q[2]-q[0]; h=q[3]-q[1]; fs=min(1.0,max(w,h)/len(r)*1.5)
    o.append(f'<text x="{(q[0]+q[2])/2:.2f}" y="{(q[1]+q[3])/2+fs*.35:.2f}" font-family="Helvetica" font-size="{fs:.2f}" text-anchor="middle"'+(f' transform="rotate(-90 {(q[0]+q[2])/2:.2f} {(q[1]+q[3])/2:.2f})"' if h>w else "")+f'>{r}</text>')
for c,y in ROW.items(): o.append(f'<text x="-2.5" y="{y+1:.2f}" font-family="Helvetica" font-size="3" font-weight="bold" fill="#2e7d32" text-anchor="middle">{c}</text>')
o.append(f'<text x="{W/2:.2f}" y="-2.5" font-family="Helvetica" font-size="2.2" font-weight="bold" text-anchor="middle">281 one-board placement, seen from the front (rear parts coloured) · seed {SEED}</text>')
o.append(f'<text x="{W/2:.2f}" y="{Y1+4.5:.2f}" font-family="Helvetica" font-size="1.4" fill="#444" text-anchor="middle">black = through-hole pads · dashed = front parts · red outline = T812 cutouts · grey lines = airwires (red = high-impedance nets) · power nets not drawn</text>')
vb=(-6,Y0-14,W+12,Y1-Y0+22)
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{vb[2]*10}" height="{vb[3]*10}" viewBox="{" ".join(map(str,vb))}"><rect x="{vb[0]}" y="{vb[1]}" width="{vb[2]}" height="{vb[3]}" fill="#fff"/>'+"".join(o)+"</svg>"
out=ROOT/"docs/281_pcb_placement"; out.with_suffix(".svg").write_text(svg)
subprocess.run(["/opt/homebrew/bin/cairosvg",str(out.with_suffix(".svg")),"-o",str(out.with_suffix(".png")),"--output-width","2200"],check=True,capture_output=True)
print("wrote",out.with_suffix(".png"))
