"""281 two-board placement (2026-12-03): control board + main board, both 2-layer, 0603. Placement only, no routing.
Run with KiCad's own python3. Writes docs/281_place_control.svg/.png, docs/281_place_main.svg/.png, docs/281_placement.json.
Everything is in panel mm seen from the FRONT (same as gen_panel.py), for both boards.
  control board (10 mm behind the panel): panel parts on the front; on the back the parts that belong to a panel part
      (trigger network at the switch, pot loading resistors, output / lamp parts, 1k output resistors) and four pin headers.
  main board (11 mm behind the control board, pin header + socket): four channel cores, OR'S, reference, power; all parts on
      the rear face, sockets on the front face.
Structure, not global optimisation: every part has a function group, every group a fixed rectangle. Inside its rectangle a
part is placed by a seeded local search on wire length. The A/B block is placed once and copied to C/D (+46.4 mm).
--keep: every part already in docs/281_placement.json stays exactly where it is; only parts missing there are placed
(added parts, e.g. the power lamp resistor R440, 2026-12-04), so a small netlist change does not re-shuffle reviewed boards."""
import collections, json, math, pathlib, random, re, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
import pcbnew
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); from pcb_front import *
ARG=dict(a.split("=") for a in sys.argv[1:] if "=" in a); SEED=int(ARG.get("seed",1)); KS=float(ARG.get("k",1.0))
KEEP={}
if "--keep" in sys.argv:
    _old=json.loads((pathlib.Path(__file__).resolve().parents[1]/"docs/281_placement.json").read_text()); KEEP={**_old["control"],**_old["main"]}
CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"; FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
V=lambda x,y:pcbnew.VECTOR2I(pcbnew.FromMM(x),pcbnew.FromMM(y)); XY=lambda p:(pcbnew.ToMM(p.x),pcbnew.ToMM(p.y))
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/281.kicad_sch"),"-o",str(f)],check=True,capture_output=True); T=ET.parse(f)
NETX={(k.get("ref"),k.get("pin")):n.get("name").lstrip("/") for n in T.iter("net") for k in n.iter("node")}
FPN={c.get("ref"):c.find("footprint").text for c in T.iter("comp")}
brd=pcbnew.CreateEmptyBoard(); FP={}
for r,n in FPN.items():
    lib,name=n.split(":"); fp=pcbnew.FootprintLoad(str(ROOT/"kicad/281.pretty") if lib=="281" else f"{FPL}/{lib}.pretty",name); fp.SetReference(r); brd.Add(fp); FP[r]=fp
CTLDEC=sorted(r for r in NET if "beside the V+ pin" in NET[r]["spec"]); assert len(CTLDEC)==2,CTLDEC
def padnet(r,p): n=NETX.get((r,p.GetNumber()),""); return "" if n.startswith("unconnected") or n=="NC" else n
# ---------------- front parts at their panel holes ----------------
for r,(k,x,y,a) in FRONT.items():
    fp=FP[r]
    if k=="led":
        fp.SetOrientationDegrees(a); fp.SetPosition(V(0,0)); c=XY(fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter()); fp.SetPosition(V(x-c[0],y-c[1])); continue
    want=[(n,x+rot((dx,dy),a)[0],y+rot((dx,dy),a)[1]) for n,dx,dy in EXP[k]]
    for ka in(0,90,180,270):
        fp.SetOrientationDegrees(ka); fp.SetPosition(V(0,0)); have=[(p.GetNumber(),*XY(p.GetPosition())) for p in fp.Pads()]
        p0=next(q for q in have if q[0]==want[0][0]); t=(want[0][1]-p0[1],want[0][2]-p0[2])
        if all(any(h[0]==n and abs(h[1]+t[0]-wx)<.02 and abs(h[2]+t[1]-wy)<.02 for h in have) for n,wx,wy in want): fp.SetPosition(V(*t)); break
    else: sys.exit(f"no orientation of {r}")
def bbx(bb,m=0): (a,c),(e,f)=XY(bb.GetOrigin()),XY(bb.GetEnd()); return (a-m,c-m,e+m,f+m)
FCRT={r:bbx(FP[r].GetCourtyard(pcbnew.F_CrtYd).BBox()) for r in FRONT}
FTHT=[bbx(p.GetBoundingBox()) for r in FRONT for p in FP[r].Pads() if p.GetDrillSize().x]
CUT=[]                                                   # T812 cutouts dropped 2026-12-09 (switch soldered to the board)
# ---------------- which board ----------------
def suf(r): return {v.split("_",1)[1] for v in PIN[r].values() if re.match(r"[ABCD]_",v)}
def chan(r): return "".join(sorted({v[0] for v in PIN[r].values() if re.match(r"[ABCD]_",v)}))
HREF={f"J{b+h}" for b in(30,40) for h in range(1,5)}|{f"MH{k}" for k in(1,2,11,12)}   # board-to-board pairs and standoffs, placed from POS / STANDOFF below
def cgroup(r):
    """group of a control-board part, None for a main-board part"""
    if r in HREF: return None
    if r in FRONT: return "front"
    s=suf(r); nets=set(PIN[r].values())
    if r in CTLDEC: return "dec"                                        # V+ decoupling beside the V+ pin of H1 / H2 (review F10)
    if "PWRL" in nets: return "lamp"                                    # power lamp D435 (front) and its 10k R440 (rear, beside it)
    if s&{"SWT","TR","ACC","JTRIG","SWC"}: return "trig"                # trigger network and cycle diode, at the mode switch and the trigger jack
    if s&{"OJ","PJ","LB","LE","LED"}: return "out"                      # 1k output resistors, pulse clamp, lamp driver
    if "VREF" in nets and s&{"WA","WD"} and len(nets)==2: return "pot"  # R108 / R112: load on the wiper
    if nets&{"QABLK","QCDLK"}: return "out"                             # (R433 / R435 at the OR'S jacks: main board, beside IC11, review F4)
    return None
CTL={r:cgroup(r) for r in PIN if cgroup(r)}; MAIN=[r for r in PIN if r not in CTL and r not in HREF]
def nets_on(parts): return {v for r in parts for v in PIN[r].values() if v not in("NC",)}
CROSS=nets_on(CTL)&nets_on(MAIN)
# ---------------- headers: the real KiCad footprints. Socket J40+n on the main board front (F), pin header J30+n on the control
# board rear (flipped); the socket is turned so pin 1 is top right (vertical, 0 deg) or top left (horizontal, 90 deg) like the
# B2B tables in gen_netlist.py, the header is turned until every pin number sits on its socket pin. Standoffs MH1-3 / MH11-13. ----
POS={"H1":((48.5,(ROW["A"]+ROW["B"])/2),0),"H2":((48.5,(ROW["C"]+ROW["D"])/2),0),"H3":((10.25,106.0),90),"H4":((72.7,116.1),90)}   # H4 in the bottom-right corner under the A|B jack (2026-12-09, OR'S staggered)
STANDOFF={1:(4.75,21.15),2:(76.25,32.3)}   # MH1 0.9 mm down with the TRIG A jack (2026-12-09)                 # top corners (user 2026-12-04): bottom corners are held by H3 / H4
SOR=3.4                                                   # keep-out half size: control rear D6.3 ring pad (courtyard D6.8); main rear M3 head D6.4 pad
HPIN={}; HCRT={}; HDR={}
def padpos(fp): return {p.GetNumber():XY(p.GetPosition()) for p in fp.Pads()}
for h,((cx,cy),a) in POS.items():
    so=FP[f"J{40+int(h[1:])}"]; hd=FP[f"J{30+int(h[1:])}"]
    so.SetOrientationDegrees(a); so.SetPosition(V(0,0)); P=padpos(so); mx=(min(x for x,y in P.values())+max(x for x,y in P.values()))/2; my=(min(y for x,y in P.values())+max(y for x,y in P.values()))/2
    so.SetPosition(V(cx-mx,cy-my)); P=padpos(so)
    want=(lambda q:q["1"][0]>q["2"][0] and abs(q["1"][1]-q["2"][1])<.01) if a==0 else (lambda q:q["1"][1]<q["2"][1] and abs(q["1"][0]-q["2"][0])<.01)
    assert want(P) and P["1"][1]<=min(y for x,y in P.values())+.01 and P["1"][0]<=min(x for x,y in P.values())+.01+(2.54 if a==0 else 0),(h,"socket pin 1 not where the B2B table puts it")
    hd.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for ha in(0,90,180,270):
        hd.SetOrientationDegrees(ha); hd.SetPosition(V(0,0)); Q=padpos(hd); t=(P["1"][0]-Q["1"][0],P["1"][1]-Q["1"][1])
        if all(abs(Q[k][0]+t[0]-P[k][0])<.01 and abs(Q[k][1]+t[1]-P[k][1])<.01 for k in P): hd.SetPosition(V(*t)); break
    else: sys.exit(f"{h}: no rotation of the flipped pin header lands on the socket pin for pin")
    HDR[h]=((cx,cy),a==0,ha); HPIN[h]=[(x,y,padnet(f"J{40+int(h[1:])}",q) or "NC") for q in so.Pads() for x,y in [XY(q.GetPosition())]]
    xs=[p[0] for p in HPIN[h]]; ys=[p[1] for p in HPIN[h]]; HCRT[h]=(min(xs)-1.82,min(ys)-1.82,max(xs)+1.82,max(ys)+1.82)
for k,(x,y) in STANDOFF.items():
    for r in(f"MH{k}",f"MH{10+k}"): FP[r].SetPosition(V(x,y))
SCRT={k:(x-SOR,y-SOR,x+SOR,y+SOR) for k,(x,y) in STANDOFF.items()}
hn={p[2] for v in HPIN.values() for p in v}-{"NC"}
assert hn==CROSS,("header nets differ from the nets shared by the boards",sorted(hn-CROSS),sorted(CROSS-hn))
hit=lambda a,c:a[0]<c[2] and c[0]<a[2] and a[1]<c[3] and c[1]<a[3]
mech=[]
for h,pts in HPIN.items():                                 # header joints are soldered on the control board's FRONT: keep them off front bodies
    for x,y,n in pts:
        q=(x-1.15,y-1.15,x+1.15,y+1.15)
        mech+=[f"{h} pin under {r}" for r,c in FCRT.items() if hit(q,c)]
    mech+=[f"{h} body on a front part's solder joint" for q in FTHT if hit(HCRT[h],(q[0]-.3,q[1]-.3,q[2]+.3,q[3]+.3))]
    mech+=[f"{h} in a cutout" for c in CUT if hit(HCRT[h],c)]
FPAD=[(r,*XY(q.GetBoundingBox().GetOrigin()),*XY(q.GetBoundingBox().GetEnd())) for r in FRONT for q in FP[r].Pads()]
for k,(x,y) in STANDOFF.items():                           # SMT standoff on the control board rear: its D4.2 unplated pin hole goes through the board,
    for r,*c in FPAD:                                      # so it keeps 0.5 mm from every front pad and 0.3 mm from the jack-axis keep-outs (r 1.5: a plug tip may reach the board)
        if math.hypot(max(c[0]-x,0,x-c[2]),max(c[1]-y,0,y-c[3]))<2.1+.5: mech.append(f"standoff {k} hole at {r} pad")
    mech+=[f"standoff {k} hole at the axis of {r}" for r,(kd,jx,jy,_) in FRONT.items() if kd=="jack" and math.dist((x,y),(jx,jy))<1.5+2.1+.3]
    mech+=[f"standoff {k} ring on a front part's pin" for c in FTHT if math.hypot(max(c[0]-x,0,x-c[2]),max(c[1]-y,0,y-c[3]))<3.15+.3]   # D6.3 rear ring vs THT pins
for k,q in SCRT.items():
    mech+=[f"standoff {k} on H{h}" for h,c in HCRT.items() if hit(q,c)]+[f"standoff {k} in a cutout" for c in CUT if hit(q,c)]
print("header mechanical check:",sorted(set(mech)) or "clear")
# ---------------- geometry of movable parts (all on a rear face: flipped), GAP around multi-pin SMD parts ----------------
GAP=.3; GEO={}
MOVC=[r for r in CTL if CTL[r]!="front"]
for r in MOVC+MAIN:
    fp=FP[r]; fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT); GEO[r]={}
    for a in(0,90,180,270):
        fp.SetOrientationDegrees(a); fp.SetPosition(V(0,0)); bb=fp.GetCourtyard(pcbnew.B_CrtYd).BBox(); c=XY(bb.GetCenter())
        m=GAP if len(fp.Pads())>=3 and not any(p.GetDrillSize().x for p in fp.Pads()) else 0
        GEO[r][a]=(pcbnew.ToMM(bb.GetWidth())/2+m,pcbnew.ToMM(bb.GetHeight())/2+m,[(p.GetNumber(),XY(p.GetPosition())[0]-c[0],XY(p.GetPosition())[1]-c[1],padnet(r,p)) for p in fp.Pads()],c)
HIZ=re.compile(r"\w_(QG|TR|ACC|INT|IABC|P10|N6)$|^(VLN|VREFN)$"); MV=re.compile(r"\w_(VB|NA|ND)$"); PWR={"V+":.05,"V-":.05,"VL":.05,"VREF":.15}   # HIZ includes the reference buffers' inverting inputs (review F11)
def rect(r,x,y,a): hw,hh=GEO[r][a][:2]; return (x-hw,y-hh,x+hw,y+hh)
def pads(r,S): x,y,a=S[r]; return [(x+dx,y+dy,n) for pn,dx,dy,n in GEO[r][a][2]]
def pinxy(r,pn,S): x,y,a=S[r]; return next((x+dx,y+dy) for q,dx,dy,n in GEO[r][a][2] if q==pn)
def place(name,mov,REG,OBS,S,fixpts,steps):
    """seeded local search. mov: parts to place; REG[r]: rectangles a part may sit in; OBS: blocked rectangles; S: positions
    (parts already in S stay); fixpts: [(x,y,net)] of headers / front pads. Cost: weighted half-perimeter per net + decoupling ties."""
    for r in mov:                                         # --keep: parts already placed stay
        if r in KEEP: S[r]=list(KEEP[r])
    mov=[r for r in mov if r not in S]
    if not mov: steps=0
    random.seed(SEED); cells=lambda q:[(i,j) for i in range(int(q[0]//3),int(q[2]//3)+1) for j in range(int(q[1]//3),int(q[3]//3)+1)]
    OG={}; G={}
    for o in OBS:
        for c in cells(o): OG.setdefault(c,[]).append(o)
    def put(r):
        for c in cells(rect(r,*S[r])): G.setdefault(c,set()).add(r)
    def take(r):
        for c in cells(rect(r,*S[r])): G[c].discard(r)
    for r in S: put(r)
    def legal(r,x,y,a,skip=()):
        q=rect(r,x,y,a)
        if not any(q[0]>=g[0] and q[2]<=g[2] and q[1]>=g[1] and q[3]<=g[3] for g in REG[r]): return False
        for c in cells(q):
            if any(hit(q,o) for o in OG.get(c,())): return False
            if any(o!=r and o not in skip and hit(q,rect(o,*S[o])) for o in G.get(c,())): return False
        return True
    allp=list(S)+mov; N={}
    for x,y,n in fixpts: N.setdefault(n,[[],[]])[0].append((x,y))
    for r in allp:
        for pn,dx,dy,n in GEO[r][0][2]:
            if n and n!="AGND": N.setdefault(n,[[],[]])[1].append((r,pn))
    W={n:PWR.get(n,5.0 if HIZ.match(n) else 2.0 if MV.match(n) else 1.0) for n in N}; PN={r:sorted({n for pn,dx,dy,n in GEO[r][0][2] if n in N}) for r in allp}
    def ncost(n):
        pts=N[n][0]+[pinxy(r,pn,S) for r,pn in N[n][1] if r in S]
        return 0.0 if len(pts)<2 else W[n]*(max(p[0] for p in pts)-min(p[0] for p in pts)+max(p[1] for p in pts)-min(p[1] for p in pts))
    def tcost(r):
        if r not in TIE or r not in S or TIE[r][0] not in S: return 0.0
        ic,pn=TIE[r]; c=pinxy(ic,pn,S); n=PIN[ic][pn]; return 12.0*min(abs(x-c[0])+abs(y-c[1]) for x,y,m in pads(r,S) if m==n)
    TIED={}
    for c,(ic,_) in TIE.items(): TIED.setdefault(ic,[]).append(c)
    for r in sorted(mov,key=lambda r:(r not in TIE,-GEO[r][0][0]*GEO[r][0][1],r)):       # decoupling caps first, then large to small
        pts=[q for n in PN[r] if W[n]>=1 for q in (N[n][0]+[pinxy(o,pn,S) for o,pn in N[n][1] if o in S])*int(W[n])]   # weighted: sensitive nets pull harder
        if r in TIE and TIE[r][0] in S: pts=[pinxy(TIE[r][0],TIE[r][1],S)]
        g0=REG[r][0]; tx,ty=(sum(p[0] for p in pts)/len(pts),sum(p[1] for p in pts)/len(pts)) if pts else ((g0[0]+g0[2])/2,(g0[1]+g0[3])/2)
        best=None
        for g in REG[r]:
            for i in range(int((g[2]-g[0])/.25)+1):
                for j in range(int((g[3]-g[1])/.25)+1):
                    x,y=g[0]+i*.25,g[1]+j*.25; d=abs(x-tx)+abs(y-ty)
                    if best and d>=best[0]: continue
                    for a in(0,90):
                        if legal(r,x,y,a): best=(d,x,y,a); break
        if not best: sys.exit(f"{name}: no room for {r} in {REG[r]}")
        S[r]=list(best[1:]); put(r)
    cost={n:ncost(n) for n in N}; tie={r:tcost(r) for r in mov}; t0=time.time(); acc=0; T0,T1=3.0,.01
    for it in range(steps):
        T=T0*(T1/T0)**(it/steps); r=random.choice(mov); m=random.random()
        if m<.15:
            o=random.choice(mov)
            if o==r or FPN[o]!=FPN[r]: continue
            new={r:[S[o][0],S[o][1],S[r][2]],o:[S[r][0],S[r][1],S[o][2]]}
        elif m<.35: new={r:[S[r][0],S[r][1],random.choice((0,90,180,270))]}
        else: s=.15+5*(T/T0)**.6; new={r:[round((S[r][0]+random.gauss(0,s))*8)/8,round((S[r][1]+random.gauss(0,s))*8)/8,S[r][2]]}
        old={q:S[q][:] for q in new}
        for q in old: take(q)
        if not all(legal(q,*new[q],skip=tuple(old)) for q in new):
            for q in old: put(q)
            continue
        ns={n for q in old for n in PN[q]}; ts={t for q in old for t in [q]+TIED.get(q,[]) if t in tie}; before=sum(cost[n] for n in ns)+sum(tie[t] for t in ts)
        for q in new: S[q]=new[q]
        nc={n:ncost(n) for n in ns}; nt={t:tcost(t) for t in ts}; after=sum(nc.values())+sum(nt.values())
        if after<=before or random.random()<math.exp((before-after)/T): cost.update(nc); tie.update(nt); acc+=1
        else:
            for q in old: S[q]=old[q]
        for q in old: put(q)
    print(f"{name}: {len(mov)} parts, {steps} steps, {time.time()-t0:.0f} s, wire length {sum(c/W[n] for n,c in cost.items() if W[n]>=1):.0f} mm (signal nets, half-perimeter)")
    return {n:(cost[n]/W[n],W[n]) for n in N}
# ================= control board =================
SC={}; OBSC=[(q[0]-.5,q[1]-.5,q[2]+.5,q[3]+.5) for q in FTHT]+list(HCRT.values())+list(SCRT.values())
OBSC+=[(c[0]-.9,(Y0-1 if c[1]-Y0<1 else c[1]-.9),c[2]+.9,c[3]+.9) for c in CUT]
REGC={}
for r in MOVC:
    c=chan(r) or {"R103":"B","R303":"D"}.get(r,"")
    REGC[r]=[(X0+.4,ROW[c]-11.6,X1-.4,ROW[c]+11.6)] if c in ROW else [(X0+.4,Y0+.4,X1-.4,Y1-.4)]
    if CTL[r]=="out" and c in ROW: REGC[r]=[(52.0,ROW[c]-11.6,X1-.4,ROW[c]+11.6)]   # output, pulse clamp, lamp parts right of H1 / H2, by their jacks (review F5)
    if CTL[r]=="dec":                                     # beside the V+ pin of H1 (C434) / H2 (C435)
        x,y,_=next(p for p in HPIN["H1" if r==CTLDEC[0] else "H2"] if p[2]=="V+"); REGC[r]=[(x-4.5,y-3.5,x+4.5,y+4.5)]
    if CTL[r]=="lamp": REGC[r]=[(18.5,100.0,29.0,Y1-.4)]   # R440 behind the power lamp (23.7, 108.0 since 2026-12-08)
fixc=[(x,y,n) for h in HPIN.values() for x,y,n in h]+[(*XY(p.GetPosition()),padnet(r,p)) for r in FRONT for p in FP[r].Pads() if padnet(r,p)]
NC_=place("control",MOVC,REGC,OBSC,SC,fixc,int(600000*KS))
# ================= main board =================
M=(ROW["A"]+ROW["B"])/2; PITCH=ROW["C"]-ROW["A"]; XL0,XL1,XR0,XR1=X0+.3,45.2,51.8,X1-.3
mir=lambda g:(g[0],2*M-g[3],g[2],2*M-g[1])
RA={"expo":(7.3,16.0,18.5,29.3),"ota":(18.8,20.3,38.5,29.3),"cv":(38.8,20.3,XL1,M),"top":(7.3,Y0+.4,XL1,20.1),
    "right":(XR0,Y0+.4,XR1,M),"capL":(XL0,Y0+.4,XL1,M),"mid":(XL0,25.0,XL1,2*M-25.0),"pair":(XR0,Y0+.4,XR1,2*M-Y0-.4)}
FIXA={"IC4":(19.0,M,("1","up")),"IC2":(31.0,M,("1","up")),"IC1":(27.5,16.2,("1","down")),"IC5":(27.5,2*M-16.2,("1","up")),
      "IC3":(60.2,16.2,("1","down")),"IC7":(60.2,2*M-16.2,("1","up")),"RV14":(4.3,29.65,None),"RV47":(4.3,2*M-21.0,None)}
def mgroup(r):
    if r in TIE:
        ic=TIE[r][0]; return "mid" if ic in("IC4","IC2","IC204","IC202") else ("capL" if PIN[ic].get("7","").endswith("_OUT") else "right")
    s=suf(r)
    if s&{"VB","E","QC","BR","QG","ZS","TRW","IABC"}: return "expo"
    if s&{"NA","ND"} and "AGND" in PIN[r].values(): return "expo"   # R9 / R10 (1k to ground): their ground is the expo pair's ground, so the long NA / ND
                                                                     # traces only carry current and the mV signal appears beside Q1
    if s&{"NA","ND","WA","WD","CVA","CVD"}: return "cv"
    if s&{"OP","ON","A","AL","N2","P3","P5","INT","N6"}: return "ota"
    if s&{"CR","PD","PDK","PULSE"}: return "right"
    if s&{"P10","TP","TN","TO","N20"} or s>={"C","CMP"}: return "top"
    return "right"
def ren(n): return re.sub(r"^A_","C_",re.sub(r"^B_","D_",n)).replace("QAB","QCD").replace("ORAB","ORCD") if not n.startswith(("C_","D_")) else n
sig=lambda r,f=lambda n:n:(NET[r]["value"],frozenset((k,f(v)) for k,v in PIN[r].items()))
CDSIG={sig(r):r for r in MAIN}; AB2CD={}
ABP=[r for r in MAIN if (set(chan(r))<=set("AB") and chan(r)) or set(PIN[r].values())&{"QAB","QAB14"}]
ABP=[r for r in ABP if not any(v.startswith("OR") for v in PIN[r].values())]
for r in ABP:
    s=sig(r,ren); assert s in CDSIG and CDSIG[s]!=r,("no C/D twin for",r); AB2CD[r]=CDSIG[s]
for c,(ic,pn) in TIE.items():                              # decoupling caps follow their IC
    if ic in AB2CD: ABP.append(c); AB2CD[c]=next(k for k,v in TIE.items() if v==(AB2CD[ic],pn))
OBSM=[(min(p[0] for p in v)-1.7,min(p[1] for p in v)-1.7,max(p[0] for p in v)+1.7,max(p[1] for p in v)+1.7) for h,v in HPIN.items()]+list(SCRT.values())
SM={}; REGM={}; GRP={}
for r,(x,y,want) in FIXA.items():
    for a in(90,270):
        SM[r]=[x,y,a]
        if not want: break
        py=pinxy(r,want[0],SM)[1]
        if (py<y)==(want[1]=="up"): break
    GRP[r]="fixed"
for r in ABP:
    if r in SM: continue
    g=mgroup(r); c=chan(r); GRP[r]=g
    if g in("mid",): REGM[r]=[RA["mid"]]
    elif len(c)!=1 and r not in TIE: REGM[r]=[RA["pair"]]; GRP[r]="right"
    else:
        c=c or PIN[TIE[r][0]]["7" if g=="capL" else "5"][0]
        REGM[r]=[RA[g] if c=="A" else mir(RA[g])]
fixm=[(x,y,n) for h in HPIN.values() for x,y,n in h]
place("main A/B block",[r for r in ABP if r not in SM],REGM,OBSM,SM,fixm,int(2500000*KS))
for r,o in AB2CD.items(): SM[o]=[SM[r][0],SM[r][1]+PITCH,SM[r][2]]; GRP[o]=GRP[r]
YS=2*M-Y0-.4+PITCH+.2                                      # bottom strip: power, reference, OR'S
REST=[r for r in MAIN if r not in SM]
FIXB={"J21":(40.0,(YS+Y1)/2+.3,(0,90)),"IC11":(57.2,110.9,(90,270)),"IC9":(70.5,108.4,(90,)),
      "R70":(69.86,103.5,(0,)),                         # VL feedback right above IC9 pin 6 (VLN), review F11; IC9 / R70 / IC10 6 mm up for J44 (2026-12-09)
      "IC10":(64.8,106.3,(0,90)),
      "R426":(78.5,109.0,(90,)),"R428":(59.75,117.375,(0,)),"C3":(62.375,116.75,(90,)),"C424":(78.5,105.625,(90,)),"R429":(73.0,103.5,(0,)),"R427":(65.625,111.2,(0,)),"C425":(75.9,105.2,(90,))}   # R429 (VLN to AGND) and C425 (VLO-VLN) beside R70  # VREF 33R and its 1u at the right edge, where they were before J44 moved (2026-12-09)                         # LM4040 between IC11 and IC9, beside IC9 pin 5 (VR): the corner is full
for r,(x,y,aa) in FIXB.items():
    SM[r]=[x,y,min(aa,key=lambda a:GEO[r][a][1])] if r=="J21" else [x,y,min(aa,key=lambda a:GEO[r][a][0])] if r=="IC10" else [x,y,aa[0]]; GRP[r]="fixed"
RB={"power":[(XL0,YS,29.0,Y1-.4)],"ors":[(51.0,YS,63.4,Y1-.4),(29.2,YS,50.8,Y1-.4)],"ref":[(63.6,YS,XR1,Y1-.4),(51.0,YS,63.4,Y1-.4)]}   # OR'S may spill left around J21 (R433 / R435 joined it), the reference into OR'S (C3 / C424 0805)
for r in REST:
    if r in SM: continue
    n=set(PIN[r].values())
    g="ors" if any(v.startswith("OR") for v in n) or TIE.get(r,("",))[0]=="IC11" else "power" if n&{"+12V","-12V","P12F","N12F"} or TIE.get(r,("",))[0] in("R430","R431") else "ref"
    GRP[r]=g; REGM[r]=RB[g]
    if r in("C424","R426"): REGM[r]=RB["ref"][:1]                             # buffer loops and filter caps stay by IC9, not in the spill area
    if r in("C423","R428","R427"): REGM[r]=RB["ref"]                 # these may spill left since J44 took the corner (2026-12-09)
NM=place("main bottom strip",[r for r in REST if r not in SM],REGM,OBSM,SM,fixm,int(500000*KS))
# ---------------- checks and numbers ----------------
def overlaps(S,OBS):
    R=list(S); o=[]
    for i,a in enumerate(R):
        qa=rect(a,*S[a]); o+=[f"{a} x obstacle" for q in OBS if hit(qa,q)]
        o+=[f"{a} x {b}" for b in R[i+1:] if hit(qa,rect(b,*S[b]))]
        if qa[0]<X0+.25 or qa[2]>X1-.25 or qa[1]<Y0+.25 or qa[3]>Y1-.25: o.append(f"{a} off the board")
    return o
print("control board overlaps:",overlaps(SC,OBSC) or "none"); print("main board overlaps:",overlaps(SM,OBSM) or "none")
assert set(SC)==set(MOVC) and set(SM)==set(MAIN)
def report(name,S,fix):
    N={}
    for x,y,n in fix: N.setdefault(n,[]).append((x,y))
    for r in S:
        for x,y,n in pads(r,S):
            if n and n!="AGND": N.setdefault(n,[]).append((x,y))
    L={n:max(p[0] for p in v)-min(p[0] for p in v)+max(p[1] for p in v)-min(p[1] for p in v) for n,v in N.items() if len(v)>1}
    sig_=[n for n in L if n not in PWR]; hz=[n for n in sig_ if HIZ.match(n)]
    print(f"{name}: {len(S)} parts, {len(sig_)} signal nets, total {sum(L[n] for n in sig_):.0f} mm, median {sorted(L[n] for n in sig_)[len(sig_)//2]:.1f} mm; "
          f"sensitive nets ({len(hz)}): longest {max(L[n] for n in hz):.1f} mm" if hz else f"{name}: {len(S)} parts, total {sum(L[n] for n in sig_):.0f} mm")
    print("   longest:",", ".join(f"{n} {L[n]:.0f}" for n in sorted(sig_,key=lambda n:-L[n])[:12]))
    print("   pulse / out:",", ".join(f"{n} {L[n]:.0f}" for n in sorted(L) if re.search(r"_(PULSE|OUT)$",n)))
    if hz: print("   sensitive:",", ".join(f"{n} {L[n]:.1f}" for n in sorted(hz,key=lambda n:-L[n])[:16]))
    return N,L
NCn,LC=report("control board",SC,fixc); NMn,LM=report("main board",SM,fixm)
far=[]
for c,(ic,pn) in TIE.items():
    n=PIN[ic][pn]; d=min(math.dist((x,y),pinxy(ic,pn,SM)) for x,y,m in pads(c,SM) if m==n); far+=[f"{c}->{ic}.{pn} {d:.1f}"] if d>(20 if NET[c]["value"]=="10u" else 3.5) else []
print("decoupling caps farther than 3.5 mm from their supply pin:",far or "none")
print(f"boards: control {len(CTL)} parts ({len(MOVC)} on the back), main {len(MAIN)}; {len(CROSS)} nets cross on {sum(len(v) for v in HPIN.values())} pins "
      f"({sum(1 for v in HPIN.values() for p in v if p[2]=='AGND')} AGND)")
# footprint anchors for gen_pcb.py: board, on the rear (flipped), x, y (panel mm, seen from the front), orientation in degrees.
# Rear parts: the footprint is flipped first, then turned to its angle, then moved so its courtyard centre lands on the placement.
FPOS={}
for brd_,S_ in(("control",SC),("main",SM)):
    for r,(x,y,a) in S_.items(): c=GEO[r][a][3]; FPOS[r]=[brd_,True,round(x-c[0],4),round(y-c[1],4),a]
for r in FRONT: FPOS[r]=["control",False,*[round(v,4) for v in XY(FP[r].GetPosition())],round(FP[r].GetOrientationDegrees(),3)]
for h in POS:
    for r,b_,fl in((f"J{30+int(h[1:])}","control",True),(f"J{40+int(h[1:])}","main",False)): FPOS[r]=[b_,fl,*[round(v,4) for v in XY(FP[r].GetPosition())],round(FP[r].GetOrientationDegrees(),3)]
for k,(x,y) in STANDOFF.items(): FPOS[f"MH{k}"]=["control",True,x,y,0]; FPOS[f"MH{10+k}"]=["main",False,x,y,0]
assert set(FPOS)==set(PIN),("parts without a board",sorted(set(PIN)-set(FPOS)))
if KEEP:                                                   # --keep: same key order as the old file, new parts at the end (small diff)
    def _order(d,old): return {**{k:d[k] for k in old if k in d},**{k:v for k,v in d.items() if k not in old}}
    FPOS,SC,SM=_order(FPOS,_old["fp"]),_order(SC,_old["control"]),_order(SM,_old["main"]); GRP=_order(GRP,_old["main_group"]); CTL=_order(CTL,_old["control_group"])
(ROOT/f"docs/281_placement.json").write_text(json.dumps({"fp":FPOS,"control":SC,"main":SM,"headers":{h:[[round(x,3),round(y,3),n] for x,y,n in v] for h,v in HPIN.items()},
    "control_group":{r:g for r,g in CTL.items()},"main_group":GRP},indent=1)+"\n")
# ---------------- pictures (seen from the front) ----------------
COL={"lamp":"#6a1b9a","expo":"#c2185b","cv":"#2e7d32","ota":"#1565c0","top":"#ef6c00","right":"#6a1b9a","capL":"#00838f","mid":"#00838f","fixed":"#546e7a",
     "power":"#b71c1c","ref":"#827717","ors":"#4e342e","trig":"#ef6c00","out":"#6a1b9a","pot":"#2e7d32"}
def R_(q,fill,stroke="#222",sw=.08,dash="",op=1.0): return f'<rect x="{q[0]:.2f}" y="{q[1]:.2f}" width="{q[2]-q[0]:.2f}" height="{q[3]-q[1]:.2f}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"'+(f' stroke-dasharray="{dash}"' if dash else "")+'/>'
def T_(x,y,s,fs,fill="#111",anchor="middle",bold=False,rotv=False): return f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica" font-size="{fs:.2f}" fill="{fill}" text-anchor="{anchor}"'+(' font-weight="bold"' if bold else "")+(f' transform="rotate(-90 {x:.2f} {y:.2f})"' if rotv else "")+f'>{s}</text>'
def parts_svg(S,grp):
    o=[]
    for r in S:
        q=rect(r,*S[r]); m=GAP if len(GEO[r][0][2])>=3 and not FP[r].Pads()[0].GetDrillSize().x else 0; q=(q[0]+m,q[1]+m,q[2]-m,q[3]-m)
        o.append(R_(q,COL.get(grp(r),"#777"),"#222",.07,"",.55)); w,h=q[2]-q[0],q[3]-q[1]; fs=min(1.05,max(w,h)/len(r)*1.45,min(w,h)*.8)
        o.append(T_((q[0]+q[2])/2,(q[1]+q[3])/2+fs*.35,r,fs,rotv=h>w))
    return o
def air(N,L):
    o=[]
    for n,pts in N.items():
        if n in PWR or len(pts)<2: continue
        pts=list(pts); done=[pts.pop()]
        while pts:
            d,i,j=min((math.dist(a,c),i,j) for i,a in enumerate(pts) for j,c in enumerate(done))
            o.append(f'<line x1="{pts[i][0]:.2f}" y1="{pts[i][1]:.2f}" x2="{done[j][0]:.2f}" y2="{done[j][1]:.2f}" stroke="{"#d50000" if HIZ.match(n) else "#555"}" stroke-width="{.14 if HIZ.match(n) else .09}" opacity=".75"/>'); done.append(pts.pop(i))
    return o
def hdr_svg(side):
    o=[]
    for h,pts in HPIN.items():
        o.append(R_(HCRT[h],"#fff8e1","#f57f17",.2)); vert=HDR[h][1]; o.append(T_(HCRT[h][0]+.3,HCRT[h][1]-.5,h+(" socket" if side=="main" else " pin header"),1.5,"#e65100","start",True))
        for x,y,n in pts:
            o.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r=".85" fill="{"#222" if n=="AGND" else "#f57f17" if n in("V+","VREF") else "#fff" if n=="NC" else "#1565c0"}"'+(' stroke="#c00" stroke-width=".3"' if n=="NC" else "")+'/>')
            if vert: left=x<HDR[h][0][0]; o.append(T_(x+(-1.1 if left else 1.1),y+.33,n,1.0,"#000","end" if left else "start"))
            else: top=y<HDR[h][0][1]; o.append(T_(x+.33,y+(-1.2 if top else 1.2),n if n!="NC" else "KEY",1.0,"#000" if n!="NC" else "#c00","start" if top else "end",rotv=True))
    for k,(x,y) in STANDOFF.items():                       # M2.5 standoff: keep-out square, 5.6 mm pad, 2.7 mm hole
        o.append(R_(SCRT[k],"#eceff1","#37474f",.15,".6 .4")); o.append(f'<circle cx="{x}" cy="{y}" r="2.8" fill="#b0bec5" stroke="#37474f" stroke-width=".15"/><circle cx="{x}" cy="{y}" r="1.35" fill="#fff"/>')
        o.append(T_(x,y+SOR+1.4,f"MH{k} (back, under the jacks)" if side=="control" else f"MH{10+k} (M3 hole)",1.1,"#37474f","start" if x<W/2 else "end",bold=True))
    return o
def outline():
    return f'M{X0} {Y0} L{X1} {Y0} L{X1} {Y1} L{X0} {Y1}Z'
def save(name,body,title,legend,wide=0):
    k=22; mx,my=13+wide,9; w,h=W+2*mx,Y1-Y0+2*my+8
    lg=[]; x=-8.0; yy=Y1+3.2
    for lab,col in legend:
        if x+3+len(lab)*.8>W+8: x=-8.0; yy+=2.6
        lg.append(R_((x,yy,x+2.2,yy+1.6),col,"#222",.06,"",.6)+T_(x+2.7,yy+1.3,lab,1.5,anchor="start")); x+=4.2+len(lab)*.8
    s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w*k:.0f}" height="{h*k:.0f}" viewBox="{-mx} {Y0-my} {w} {h}"><rect x="{-mx}" y="{Y0-my}" width="{w}" height="{h}" fill="#fff"/>'+T_(W/2,Y0-5,title,2.3,bold=True)+"".join(body+lg)+"</svg>"
    p=ROOT/f"docs/{name}.svg"; p.write_text(s); subprocess.run(["/opt/homebrew/bin/cairosvg",str(p),"-o",str(p.with_suffix(".png"))],check=True); print("wrote",p.with_suffix(".png"))
# control board
o=[f'<path d="{outline()}" fill="#eef3ea" stroke="#2e7d32" stroke-width=".3"/>']+[R_(c,"#fff","#c00",.2) for c in CUT[1:]]
for c,y in ROW.items(): o.append(T_(-4,y+1.2,c,3.6,"#2e7d32",bold=True))
for r,(k,x,y,a) in FRONT.items():
    o.append(R_(FCRT[r],"#ffb300" if k=="led" and x==XL[0] else "#e53935" if k=="led" else "#90a4ae","#455a64",.1,".6 .4",.55 if k=="led" else .16))
    for p in FP[r].Pads():
        if p.GetDrillSize().x: o.append(R_(bbx(p.GetBoundingBox()),"#111","none",0,"",.8))
    if k!="led": o.append(T_((FCRT[r][0]+FCRT[r][2])/2,FCRT[r][1]+1.5,r,1.1,"#37474f"))
o+=air(NCn,LC)+parts_svg(SC,lambda r:CTL[r])+hdr_svg("control")
save("281_place_control",o,"281 control board · back-side parts and pin headers (seen from the front)",
     [("trigger network",COL["trig"]),("pot load",COL["pot"]),("outputs, lamps",COL["out"]),("front part (dashed), its pins black","#90a4ae")])
# main board
o=[f'<rect x="{X0}" y="{Y0}" width="{X1-X0}" height="{Y1-Y0}" rx="1" fill="#eef3ea" stroke="#2e7d32" stroke-width=".3"/>']
for i,c in enumerate("ABCD"): o.append(T_(-4,(M-11.6 if i%2==0 else M+11.6)+(PITCH if i>1 else 0)+1.2,c,3.6,"#2e7d32",bold=True))
for dy in(0,PITCH):
    for g in("expo","ota","cv","top","right"):
        for q in(RA[g],mir(RA[g])): o.append(R_((q[0],q[1]+dy,q[2],q[3]+dy),COL[g],COL[g],.12,".8 .5",.07))
    o.append(f'<line x1="{X0}" y1="{M+dy}" x2="{X1}" y2="{M+dy}" stroke="#2e7d32" stroke-width=".12" stroke-dasharray="2 1"/>')
o.append(f'<line x1="{X0}" y1="{YS-.1}" x2="{X1}" y2="{YS-.1}" stroke="#2e7d32" stroke-width=".25"/>'); o.append(f'<line x1="{X0}" y1="{2*M-Y0-.3}" x2="{X1}" y2="{2*M-Y0-.3}" stroke="#2e7d32" stroke-width=".25"/>')
o+=air(NMn,LM)+parts_svg(SM,lambda r:GRP[r])+hdr_svg("main")
save("281_place_main",o,"281 main board · all parts on the rear face, sockets on the front (seen from the front)",
     [("expo converter",COL["expo"]),("CV sum",COL["cv"]),("OTA, integrator",COL["ota"]),("comparator, trigger",COL["top"]),("pulse, latch",COL["right"]),
      ("decoupling",COL["mid"]),("IC, trimmer",COL["fixed"]),("power",COL["power"]),("reference",COL["ref"]),("OR'S",COL["ors"])])
