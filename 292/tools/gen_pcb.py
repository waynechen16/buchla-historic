"""Build kicad/292.kicad_pcb from the schematic netlist (placement stage; routing comes later, as 206).
Run with KiCad's own python3. Coordinates are panel mm (origin panel top-left, seen from the FRONT), so they match gen_panel.py;
KiCad = panel + OFF. Panel parts and the four vactrols are on F.Cu (the vactrols sit between board and panel, where there is room);
everything else is on B.Cu. Back parts get a target point per role; a legaliser moves each to the nearest spot where its courtyard
is clear of the other back parts, the THT pads and the board edge. Refuses to overwrite a board edited by hand (--force)."""
import csv, hashlib, math, pathlib, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a)                  # steps=, seed=, gap=, out= (a trial board elsewhere)
# place=<board>: every part already on that board keeps its exact spot and side (no anneal); with tracks=<the same board> its copper
# is kept too, and only the new parts' pads get links, routed by local rip-up (a small addition without re-placing the board)
PCB=pathlib.Path(ARG["out"]) if "out" in ARG else ROOT/"kicad/292.kicad_pcb"; STAMP=PCB.parent/f".{PCB.stem}_pcb.sha256"; FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
if PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit("292.kicad_pcb was edited after generation; not overwriting (--force to override)")
if "--fields-only" in sys.argv:
    # copy the schematic's symbol fields (Spec, MPN, Origin, ...) onto the existing board; placement and copper untouched.
    # Refuses if a value or footprint changed (that needs a full run, e.g. with tracks=).
    with tempfile.TemporaryDirectory() as d:
        f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/292.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
        X=ET.parse(f)
    b=pcbnew.LoadBoard(str(PCB)); F={fp.GetReference():fp for fp in b.GetFootprints()}; n=0
    for c in X.iter("comp"):
        fp=F[c.get("ref")]
        if fp.GetValue()!=c.find("value").text or fp.GetFPIDAsString()!=c.find("footprint").text:
            sys.exit(f"{c.get('ref')}: value or footprint changed; run the full gen_pcb (tracks=<this board>)")
        for q in c.iter("field"):
            k=q.get("name")
            if k in("Footprint","Datasheet","Description","Reference","Value") or (fp.HasField(k) and fp.GetField(k).GetText()==(q.text or "")): continue
            fp.SetField(k,q.text or ""); fp.GetField(k).SetVisible(False); n+=1
    pro=PCB.with_suffix(".kicad_pro"); keep=pro.read_bytes() if pro.exists() else None   # SaveBoard rewrites the project (rules); keep ours
    pcbnew.SaveBoard(str(PCB),b); STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
    if keep is not None: pro.write_bytes(keep)
    print(f"fields updated: {n}; wrote {PCB}"); sys.exit(0)
OFF=(50.0,30.0); mm=pcbnew.FromMM
def V(x,y): return pcbnew.VECTOR2I(mm(x+OFF[0]),mm(y+OFF[1]))
g={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(W,H=|COL=|X_CV=|Y_OU|OUT_DX=|Y_MODE|Y_CV=|Y_KNOB=|LED_DX|BOARD=|PWR_LED=)",line): exec(line,g)
W,COL,XCV,YOU,YOL,ODX,YM,YI,YCV,YK,LDX,LDY=(g[k] for k in("W","COL","X_CV","Y_OU","Y_OL","OUT_DX","Y_MODE","Y_IN","Y_CV","Y_KNOB","LED_DX","LED_DY"))
X0,X1,Y0,Y1=0.45,80.45,*g["BOARD"]; CH="ABCD"
NET={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
pins=lambda r:dict(p.split("=") for p in NET[r]["pins"].split(";"))
def find(val,*nets):
    """the one part of this value whose pins carry exactly these nets"""
    m=[r for r in NET if NET[r]["value"].split(" (")[0]==val and set(pins(r).values())==set(nets)]
    assert len(m)==1,(val,nets,m); return m[0]
dec=[r for r in NET if NET[r]["value"]=="100n"]            # U1..U8 in order: (V+,AGND), (AGND,V-)
ten=[r for r in NET if NET[r]["value"]=="10u"]             # F7: U1..U4, V- to LGND
TEN=set(ten)
# ---------------- placement ----------------
# panel parts: (x, y) of the panel hole; anchor = footprint point that sits on it, angle
P={}; FRONT=set()
ANCH={"J":(0,6.48,180),"RV":(7.5,2.5,0),"SW":(0,0,180),"D":(1.27,0,0)}   # jack barrel above S; pot shaft; toggle pin 2 (pin 1 = LP down); LED centre, cathode left
for k,(c,x) in enumerate(zip(CH,COL)):
    o=30*k
    P[f"J{3*k+1}"]=(x,YI); P[f"J{3*k+2}"]=(XCV,YCV[k]); P[f"J{3*k+3}"]=(x-ODX,YOU); P[f"J{15+k}"]=(x+ODX,YOL)
    P[f"RV{1+o}"]=(x,YK[k]); P[f"SW{k+1}"]=(x,YM)
    P[find("LED",f"LPL_{c}","LGND")]=(x+LDX,YM-LDY); P[find("LED",f"GATEL_{c}","LGND")]=(x+LDX,YM+LDY)
P["J13"]=(XCV,YOL)
PANEL=set(P)
# vactrols on the front: footprint origin = LED pin 1 (the LDR pins are 15 mm to the right)
VC={"A":(20.0,58.0),"B":(37.0,72.0),"C":(45.0,44.0),"D":(68.0,62.0)}                 # target centres; the nearest free front spot is used
for k,c in enumerate(CH): FRONT.add(f"VC{k+1}")
# back parts: target centre (x, y, angle). Per channel a core around its TL074 (U) and DG412, placed in the free area of that channel
CORE={"A":(20.0,62.0),"B":(37.5,74.0),"C":(52.0,44.0),"D":(70.0,45.0)}
T={}
def core(c,k):
    o=30*k; R=lambda n:f"R{n+o}"; C=lambda n:f"C{n+o}"; ux,uy=CORE[c]
    t=lambda dx,dy,a=0:(ux+dx,uy+dy,a)
    m={f"U{k+1}":t(0,0,0),f"U{5+k}":t(0,13.5,0),
       # control (IC9) on the left of the TL074
       R(11):t(-6,-4.5,90),find("100p",f"SUM_{c}",f"DRV_{c}"):t(-6,-2,0),find("1N4148W",f"DRV_{c}",f"SUM_{c}"):t(-6,0),R(2):t(-6,2),R(4):t(-6,4),C(1):t(-6,6),R(3):t(-6,8),
       R(9):t(-9,-2,90),R(7):t(-9,2,90),
       # LED node X: zener, 4k7, trimmer, test point
       f"RV{8+o}":t(-4,-10),R(10):t(-9,-7,90),f"D{1+o}":t(-1,-8,90),
       # audio: IC7 feedback, input coupling, LDR nodes, IC8 feedback
       R(14):t(5,6,0),find("100p",f"BUF_{c}",f"FB7_{c}"):t(5,8),R(15):t(-5,10),C(3):t(-8,16,90),R(12):t(-5,12),
       C(6):t(5.5,-4),C(4):t(5.5,-6),R(16):t(5.5,-2),C(5):t(9,-4,90),R(26):t(9,0,90),
       R(25):t(5.5,2),find("22p",f"OUT_{c}",f"FB8_{c}"):t(5.5,4),
       dec[2*k]:t(-3,-5.6,0),dec[2*k+1]:t(3,-5.6,0),dec[8+2*k]:t(5.5,10,0),dec[8+2*k+1]:t(-5,14,0)}
    m[find("2k2",f"INC_{c}",f"INB_{c}")]=t(-8,12,90); m[find("10M",f"SC_{c}","AGND")]=t(5.5,-8,0); m[dec[16+k]]=t(3,20,0); m[ten[k]]=t(2.5,-9,0)   # review 2026-11-30 (ten: F7)
    m[find("150",f"C4S_{c}",f"SC_{c}")]=t(9,-7.5,90)                                                       # review 2026-12-04 G-03: C4 -> 150R -> DG412
    tp=[r for r in NET if r.startswith("TP") and NET[r]["value"]==f"X_{c}"][0]; m[tp]=t(-9,-11)
    return m
for k,c in enumerate(CH):
    o=30*k; x=COL[k]; T.update(core(c,k))
    T[f"R{27+o}"]=(x-ODX,YOU+9.2,90); T[f"R{28+o}"]=(x+ODX,YOL-7.8,90)          # 1k output resistors between the two jack rows
    T[f"R{13+o}"]=(x-4.6 if k else x+3.4,YI-3.0,90)                                # IN jack load (A: right of J1, out of the PGND area)
    T[find("10k",f"LP_{c}","LGND")]=(x-4.3,YM-3.0,90); T[find("10k",f"GATE_{c}","LGND")]=(x-4.3,YM+3.0,90)
    T[find("1k5",f"LP_{c}",f"LPL_{c}")]=(x+3.2,YM-3.0,90); T[find("1k5",f"GATE_{c}",f"GATEL_{c}")]=(x+3.2,YM+3.0,90)
    T[f"R{29+o}"]=(62.0+4.5*k,74.0,90)                                             # into the ALL sum at U4 D
T.update({"R124":(76.5,46.0,90),"R128":(76.5,50.0,90),"R126":(XCV+4.8,YOL+3.0,90),
   "U9":(20.0,92.5,0),find("1u","V+","LGND"):(18.5,91.0,0),find("1u","VL","LGND"):(22.0,91.0,0),find("B5819W","VL","V+"):(25.5,93.0,90)})
# power entry, bottom left (fixed, not annealed). PZ = PGND pour; everything of the entry stays inside it and nothing else
# goes in (layout review 2026-12-05 L-01/L-02). Header at the bottom edge (as far left as J1's pads allow); above it, in
# signal order: Schottky -> 2R2 (row y 106.6), then the 22u right above its 2R2 (row y 102.0), the rails leave upward.
# R148 (AGND-PGND) straddles the top edge of PZ, so its AGND pad sits on the AGND pour.
PWR={"J14":(11.5,112.6,90),find("B5819W","+12V","P12F"):(3.5,105.9,0),find("2R2","P12F","V+"):(8.9,105.9,0),
   find("B5819W","N12F","-12V"):(14.4,105.9,0),find("2R2","N12F","V-"):(19.8,105.9,0),
   find("22u","V+","PGND"):(4.8,99.2,0),find("22u","PGND","V-"):(17.2,99.2,0),find("0R","AGND","PGND"):(11.0,96.2,90),find("0R","LGND","PGND"):(11.0,99.0,0)}
# (J14 0.7 mm up from the bottom edge: its own silk outline must stay on the board; 22u row right under the top of PZ, leaving
#  2.6 mm above the Schottky / 2R2 row for their labels; the 22u 0.7 mm clear of R149 between them)
tps=sorted((r for r in NET if r.startswith("TP") and not NET[r]["value"].startswith("X_")),key=lambda r:int(r[2:]))
for r in tps: PWR[r]=(11.0,102.0,0) if NET[r]["value"]=="PGND" else (2.4,40.0+4.0*tps.index(r),0)
PWR[find("10k","V+","PWRL")]=(77.0,106.0,90)                                  # series power lamp (2026-12-04): its resistor, back, beside the lamp
T.update(PWR); PZ=(X0,96.2,22.9,118.4)
PIN={r for r in PWR if r=="J14" or set(pins(r).values())&{"PGND","P12F","N12F","+12V","-12V"}}-{find("0R","AGND","PGND")}   # must lie inside PZ
PEDGE={find("0R","AGND","PGND")}                                                                               # on the edge of PZ
# the power lamp: 0805 on the front under the panel's light pipe. Kept out of P (the panel parts) so it changes nothing in the
# vactrol and back-part placement; nothing on the back is near it
LAMP={find("PWR LED","PWRL","LGND"):g["PWR_LED"]}
missing=set(NET)-set(P)-set(T)-FRONT-set(LAMP); assert not missing,missing
# ---------------- netlist from the schematic ----------------
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/292.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    X=ET.parse(f)
b=pcbnew.CreateEmptyBoard(); ds=b.GetDesignSettings(); ds.SetCopperLayerCount(2); ds.SetBoardThickness(mm(1.6))
nets={}; pin={}
for n in X.iter("net"):
    ni=pcbnew.NETINFO_ITEM(b,n.get("name")); b.Add(ni); nets[n.get("name")]=ni
    for k in n.iter("node"): pin[(k.get("ref"),k.get("pin"))]=ni
def load(lib,name):
    p=str(ROOT/f"kicad/{lib}.pretty") if lib=="292" else f"{FPL}/{lib}.pretty"; fp=pcbnew.FootprintLoad(p,name); fp.SetFPID(pcbnew.LIB_ID(lib,name)); return fp
FP={}
for c in X.iter("comp"):
    ref=c.get("ref"); fp=load(*c.find("footprint").text.split(":")); fp.SetReference(ref); fp.SetValue(c.find("value").text)
    for q in c.iter("field"):
        if q.get("name") not in("Footprint","Datasheet","Description","Reference","Value"): fp.SetField(q.get("name"),q.text or ""); fp.GetField(q.get("name")).SetVisible(False)
    for k in("Datasheet","Description"):
        e=c.find(k.lower()); fp.SetField(k,(e.text or "") if e is not None else ""); fp.GetField(k).SetVisible(False)
    sp=c.find("sheetpath").get("tstamps"); fp.SetPath(pcbnew.KIID_PATH(sp+c.find("tstamps").text))
    b.Add(fp); FP[ref]=fp
    for p in fp.Pads():
        ni=pin.get((ref,p.GetNumber()))
        if ni: p.SetNet(ni)
mmv=lambda v:pcbnew.ToMM(v)
def bbox(fp,back):
    bb=fp.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd).BBox()
    return [mmv(bb.GetLeft())-OFF[0],mmv(bb.GetTop())-OFF[1],mmv(bb.GetRight())-OFF[0],mmv(bb.GetBottom())-OFF[1]]
def padbox(p,m=0):
    bb=p.GetBoundingBox(); return [mmv(bb.GetLeft())-OFF[0]-m,mmv(bb.GetTop())-OFF[1]-m,mmv(bb.GetRight())-OFF[0]+m,mmv(bb.GetBottom())-OFF[1]+m]
hit=lambda a,c:a[0]<c[2]-1e-6 and c[0]<a[2]-1e-6 and a[1]<c[3]-1e-6 and c[1]<a[3]-1e-6
# fixed parts
for ref,(x,y) in P.items():
    fp=FP[ref]; fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
    if ref in PANEL:
        ax,ay,r=ANCH[re.match("[A-Z]+",ref)[0]]; fp.Move(pcbnew.VECTOR2I(mm(x-ax),mm(y-ay))); fp.Rotate(V(x,y),pcbnew.EDA_ANGLE(r,pcbnew.DEGREES_T))
    else: fp.SetPosition(V(x,y))
for ref,(x,y) in LAMP.items(): FP[ref].SetPosition(V(x,y)); FP[ref].SetOrientationDegrees(0)   # cathode (pad 1) left
# vactrols: nearest spot (any quarter turn) clear of the panel parts' bodies and pads, inside the board
for k,c in enumerate(CH):
    ref=f"VC{k+1}"; fp=FP[ref]; tx,ty=VC[c]; best=None
    for a in(0,90,180,270):
        fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(a); q=bbox(fp,False); cx,cy=(q[0]+q[2])/2,(q[1]+q[3])/2
        pd=[padbox(p,.3) for p in fp.Pads()]
        for i in range(-60,61):
            for j in range(-60,61):
                dx,dy=tx-cx+i*.25,ty-cy+j*.25; d=math.hypot(i*.25,j*.25)
                if best and d>=best[0]: continue
                qq=[q[0]+dx,q[1]+dy,q[2]+dx,q[3]+dy]
                if qq[0]<X0+.3 or qq[2]>X1-.3 or qq[1]<Y0+.3 or qq[3]>Y1-.3: continue
                if any(hit(qq,bbox(FP[r],False)) for r in P): continue
                if any(hit([u[0]+dx,u[1]+dy,u[2]+dx,u[3]+dy],padbox(p,.3)) for u in pd for r in P for p in FP[r].Pads()): continue
                best=(d,a,dx,dy)
    assert best,ref
    fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(best[1]); fp.Move(pcbnew.VECTOR2I(mm(best[2]),mm(best[3]))); P[ref]=(0,0)
    print(ref,"at",[round(v,1) for v in bbox(fp,False)],"turned",best[1])
front=[bbox(FP[r],False) for r in P]                                                  # bodies between board and panel
tht=[(r,padbox(p)) for r in P for p in FP[r].Pads()]                                  # through-hole pads of the front parts
err=[]
for i,a in enumerate(P):
    for b_ in list(P)[i+1:]:
        if (a in FRONT or b_ in FRONT) and hit(bbox(FP[a],False),bbox(FP[b_],False)): err.append(f"front {a}-{b_}")
# ---------------- back parts: legalise the targets, then anneal ----------------
# Each back part is a courtyard rectangle with pad offsets, for each allowed rotation (read from KiCad itself).
# Legal: inside the board, courtyards do not overlap, clear of every through-hole pad; THT back parts keep their pins off the front bodies.
# Cost: weighted half-perimeter of every net (AGND/LGND/PGND are pours: left out) + each decoupling cap to its IC supply pin.
import random
CLR=0.45                                                                       # courtyard to THT pad (back SMD pads end up >= 0.5 mm from them)
FIXROT={"J14"}
var={}
for ref in T:
    fp=FP[ref]; vs=[]
    for a in ((T[ref][2],) if ref in FIXROT else (0,90,180,270)):
        fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
        if not fp.IsFlipped(): fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(a); q=bbox(fp,True); cx,cy=(q[0]+q[2])/2,(q[1]+q[3])/2
        pd=[]
        for p in fp.Pads():
            pb=padbox(p); pd.append(((pb[0]+pb[2])/2-cx,(pb[1]+pb[3])/2-cy,(pb[2]-pb[0])/2,(pb[3]-pb[1])/2,p.GetNetname(),p.GetNumber()))
        vs.append((a,(q[2]-q[0])/2,(q[3]-q[1])/2,pd))
    var[ref]=vs
THB={r for r in T if any(p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH for p in FP[r].Pads())}
keep=[[t[0]-CLR,t[1]-CLR,t[2]+CLR,t[3]+CLR] for _,t in tht]
NTHT=len(keep)
keep+= [[x-1.75,y-1.75,x+1.75,y+1.75] for r_,(x,y) in P.items() if re.fullmatch(r'J\d+',r_) and r_!='J14']   # jack centre keepouts (router holes, r 1.55); J14's plastic body may sit on them (only pads matter there)
# panel pot wipers (pin 2): the front under the pot's metal body is closed to copper, so the wiper can only leave on the
# back between pins 1 and 3; keep a back channel across the pin row open on both sides (two parts beside the pin can
# otherwise cage it in: seed 6's W_C at RV61 had to cross FB8_B)
for r_ in P:
    ps={q.GetNumber():padbox(q) for q in FP[r_].Pads()} if r_.startswith("RV") else {}
    if not {"1","2","3"}<=set(ps): continue
    (x1,y1),(x2,y2),(x3,y3)=[((ps[k][0]+ps[k][2])/2,(ps[k][1]+ps[k][3])/2) for k in ("1","2","3")]
    keep.append([x2-4.0,y2-.8,x2+4.0,y2+.8] if abs(x3-x1)<abs(y3-y1) else [x2-.8,y2-4.0,x2+.8,y2+4.0])
GS=4.0; grid={}
def cells(q):
    for i in range(int((q[0]+5)//GS),int((q[2]+5)//GS)+1):
        for j in range(int((q[1]+5)//GS),int((q[3]+5)//GS)+1): yield (i,j)
kgrid={}
for k,q in enumerate(keep):
    for c in cells(q): kgrid.setdefault(c,[]).append(q)
fgrid={}
for q in front:
    for c in cells(q): fgrid.setdefault(c,[]).append(q)
pos={}                                                         # ref -> [x, y, variant index]
# GAP: free strip kept between any two back courtyards, so the router has a channel between parts (0.5 mm = one track)
GAP=float(ARG.get("gap",0.5)); HG=GAP/2
def rect(ref,x,y,v): _,hw,hh,_=var[ref][v]; return [x-hw-HG,y-hh-HG,x+hw+HG,y+hh+HG]
def ok_at(ref,x,y,v,ignore=()):
    q=rect(ref,x,y,v); q0=[q[0]+HG,q[1]+HG,q[2]-HG,q[3]-HG]
    if q0[0]<X0+.3-1e-6 or q0[2]>X1-.3+1e-6 or q0[1]<Y0+.3-1e-6 or q0[3]>Y1-.3+1e-6: return False
    if ref in PIN:
        if q0[0]<PZ[0]-1e-6 or q0[1]<PZ[1]-1e-6 or q0[2]>PZ[2]+1e-6 or q0[3]>PZ[3]+1e-6: return False
    elif ref not in PEDGE and hit(q0,PZ): return False
    seen=set()
    for c in cells(q):
        for o in kgrid.get(c,()):
            if hit(q0,o) and not (ref=="J14" and o in keep[NTHT:]): return False
        for r2 in grid.get(c,()):
            if r2 in seen or r2==ref or r2 in ignore: continue
            seen.add(r2)
            if hit(q,rect(r2,*pos[r2])): return False
    if ref in THB:
        for px,py,hw,hh,_,_ in var[ref][v][3]:
            s_=[x+px-hw-.3,y+py-hh-.3,x+px+hw+.3,y+py+hh+.3]
            for c in cells(s_):
                if any(hit(s_,f) for f in fgrid.get(c,())): return False
    return True
def put(ref,x,y,v):
    pos[ref]=[x,y,v]
    for c in cells(rect(ref,x,y,v)): grid.setdefault(c,set()).add(ref)
def take(ref):
    for c in cells(rect(ref,*pos[ref])): grid[c].discard(ref)
err2=[]
for ref in sorted(T,key=lambda r:-var[r][0][1]*var[r][0][2]):
    x,y,a=T[ref]; v=[i for i,t in enumerate(var[ref]) if t[0]==a][0]; done=False
    for rr in range(0,120):
        R_=rr*.25; n=max(1,int(2*math.pi*R_/.25))
        for k in range(n):
            dx,dy=round(R_*math.cos(2*math.pi*k/n)*4)/4,round(R_*math.sin(2*math.pi*k/n)*4)/4
            if ok_at(ref,x+dx,y+dy,v): put(ref,x+dx,y+dy,v); done=True; break
        if done: break
    if not done: err2.append(ref); put(ref,x,y,v)
print("no legal start for:",err2 or "none")
# fixed pads (front parts) per net, for the cost
fixed={}
for r in P:
    for p in FP[r].Pads():
        if p.GetNetname(): q=padbox(p); fixed.setdefault(p.GetNetname(),[]).append(((q[0]+q[2])/2,(q[1]+q[3])/2))
POUR={"AGND","PGND"}                                                           # LGND is routed (tracks), so it is costed (review L-07)
def weight(n):
    n=n.lstrip("/")
    if n in POUR or n.startswith("unconnected"): return 0
    if n in("V+","V-"): return 0.15
    if n=="LGND": return 0.5
    if n in("VL",): return 0.4
    if re.match(r"(NA|NB|SS|SC|SUM|INB|INC|FB7|FB8|X|T|NI9|CVC|SG|LK)_|SUMP|SUMN",n): return 3.0
    return 1.0
pnets={}
for ref in T:
    for i,(_,_,_,_,n,_) in enumerate(var[ref][0][3]):
        if weight(n): pnets.setdefault(n,set()).add(ref)
NW={n:weight(n) for n in pnets}
# decoupling: cap pad on the supply net -> that IC's supply pin
DEC=[]
for k in range(8):
    u=f"U{k+1}"; pv,pn=("4","11") if k<4 else ("13","4")
    DEC+= [(dec[2*k],"V+",u,pv),(dec[2*k+1],"V-",u,pn)]
DEC+= [(dec[16+k],"VL",f"U{5+k}","12") for k in range(4)]
DEC+= [(find("1u","V+","LGND"),"V+","U9","3"),(find("1u","VL","LGND"),"VL","U9","1")]
DEC+= [(find("B5819W","VL","V+"),"VL","U9","1")]                                  # VL clamp diode beside the 78L05 (review L-08)
DEC+= [("R124","SUMN","U4","net:SUMN"),("R128","SUMN","U4","net:SUMN")]          # ALL summer: its inverting-input resistors at U4 (review L-08)
DEC+= [d for k in range(4) for d in((ten[k],"V-",f"U{k+1}","11"),(ten[k],"LGND",f"D{1+30*k}","net:LGND"))]   # F7: V- end at the TL074H, LGND end at that channel's LED return (zener)
def padxy(ref,num=None,net=None):
    x,y,v=pos[ref]
    for px,py,_,_,n,nm in var[ref][v][3]:
        if (num is None or nm==num) and (net is None or n.lstrip('/')==net): return x+px,y+py
def ncost(n):
    xs=[];ys=[]
    for ref in pnets[n]:
        x,y,v=pos[ref]
        for px,py,_,_,nn,_ in var[ref][v][3]:
            if nn==n: xs.append(x+px); ys.append(y+py)
    for a_,b_ in fixed.get(n,()): xs.append(a_); ys.append(b_)
    return NW[n]*(max(xs)-min(xs)+max(ys)-min(ys)) if len(xs)>1 else 0
# fixed through-hole pads (front parts) of other nets: one lying on the straight line from a decoupling cap to its IC pin
# blocks that short link on both layers (seed 6: VC3 pins 4 / 5 between C151 and U3 pin 11, routed 9.5 mm for 4.7 mm)
THP=[]; thg={}
for r in P:
    for p in FP[r].Pads():
        if p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH:
            q=padbox(p); THP.append(((q[0]+q[2])/2,(q[1]+q[3])/2,max(q[2]-q[0],q[3]-q[1])/2,p.GetNetname().lstrip("/")))
for k,t_ in enumerate(THP):
    for c in cells([t_[0]-t_[2],t_[1]-t_[2],t_[0]+t_[2],t_[1]+t_[2]]): thg.setdefault(c,[]).append(k)
def sdist(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]; L2=dx*dx+dy*dy
    s=0 if L2==0 else max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L2))
    return math.dist(p,(a[0]+s*dx,a[1]+s*dy))
def thblock(a_,b_,net):
    ks=set()
    for c in cells([min(a_[0],b_[0])-1,min(a_[1],b_[1])-1,max(a_[0],b_[0])+1,max(a_[1],b_[1])+1]): ks.update(thg.get(c,()))
    return sum(1 for k in ks if THP[k][3]!=net and sdist(THP[k][:2],a_,b_)<THP[k][2]+0.45)
def dcost(d):
    c,n,u,pn=d; a_=padxy(c,net=n); b_=padxy(u,net=pn[4:]) if pn.startswith("net:") else padxy(u,num=pn)
    e=math.dist(a_,b_)
    if n in("V+","V-","VL"): e+=4.0*min(2,thblock(a_,b_,n))                         # each through-hole pad in the way counts as 4 mm more
    if c in TEN: return 0.25*(0.5*e+20.0*max(0.0,e-12.0)) if n=="LGND" else 2.0*e+20.0*max(0.0,e-6.0)   # F7 10u: V- end within ~6 mm of its TL074H (review L-06), LGND end loosely
    return 4.0*e+20.0*max(0.0,e-3.0)                                                 # beyond 3 mm a 100n/1u does little: pull hard
byref={}
for n in pnets:
    for ref in pnets[n]: byref.setdefault(ref,[]).append(n)
dby={}
for d in DEC: dby.setdefault(d[0],[]).append(d); dby.setdefault(d[2],[]).append(d)
cur={n:ncost(n) for n in pnets}; dcur={d:dcost(d) for d in DEC}
total=sum(cur.values())+sum(dcur.values()); print("cost before anneal",round(total))
random.seed(int(ARG.get("seed",8))); refs=[r for r in T if r not in PWR]
steps=int(ARG.get("steps",0 if "place" in ARG else 800000))
for it in range(steps):
    t=8.0*(0.02/8.0)**(it/steps); ref=random.choice(refs); x,y,v=pos[ref]
    r_=random.random()
    if r_<0.25:                                                                # swap with a neighbour: lets a part get through a crowd (a decoupling cap to its IC pin)
        near=set()
        for c in cells([x-6,y-6,x+6,y+6]): near|=grid.get(c,set())
        near=sorted(r2 for r2 in near if r2!=ref and r2 in pos and r2 not in PWR)   # sorted: same seed, same board
        if not near: continue
        ref2=random.choice(near); x2,y2,v2=pos[ref2]
        take(ref); take(ref2)
        if ok_at(ref,x2,y2,v):
            put(ref,x2,y2,v)
            if ok_at(ref2,x,y,v2):
                put(ref2,x,y,v2)
                ns=set(byref.get(ref,()))|set(byref.get(ref2,())); dz=set(dby.get(ref,()))|set(dby.get(ref2,()))
                new={n:ncost(n) for n in ns}; dnew={d:dcost(d) for d in dz}
                delta=sum(new[n]-cur[n] for n in new)+sum(dnew[d]-dcur[d] for d in dnew)
                if delta<=0 or random.random()<math.exp(-delta/t):
                    cur.update(new); dcur.update(dnew); total+=delta; continue
                take(ref2)
            take(ref)
        put(ref,x,y,v); put(ref2,x2,y2,v2); continue
    if r_<0.40: nv=random.randrange(len(var[ref])); nx,ny=x,y
    else:
        s_=max(.25,3.0*t/8.0*6); nx=round((x+random.gauss(0,s_))*4)/4; ny=round((y+random.gauss(0,s_))*4)/4; nv=v
    take(ref)
    if not ok_at(ref,nx,ny,nv): put(ref,x,y,v); continue
    pos[ref]=[nx,ny,nv]
    new={n:ncost(n) for n in byref.get(ref,())}; dnew={d:dcost(d) for d in dby.get(ref,())}
    delta=sum(new[n]-cur[n] for n in new)+sum(dnew[d]-dcur[d] for d in dnew)
    if delta<=0 or random.random()<math.exp(-delta/t):
        put(ref,nx,ny,nv); cur.update(new); dcur.update(dnew); total+=delta
    else: put(ref,x,y,v)
print("cost after anneal",round(sum(cur.values())+sum(dcur.values())))
# polish: a decoupling cap still far from its IC pin tries every free spot (any turn) near that pin, or a swap with a part
# sitting there (within 7 / 6 mm); the best move that lowers the cost is kept. Repeated until nothing improves.
def trial(moves):
    """moves: [(ref,x,y,v)]; returns the cost change, leaving the parts there (caller undoes)"""
    rs=[m[0] for m in moves]; old=[(r,*pos[r]) for r in rs]
    for r in rs: take(r)
    for i,(r,x,y,v) in enumerate(moves):
        if not ok_at(r,x,y,v): 
            for r2 in rs[:i]: take(r2)
            for r2,x2,y2,v2 in old: put(r2,x2,y2,v2)
            return None,old
        put(r,x,y,v)
    ns=set().union(*(byref.get(r,()) for r in rs)); dz=set().union(*(dby.get(r,()) for r in rs))
    new={n:ncost(n) for n in ns}; dnew={d:dcost(d) for d in dz}
    return (sum(new[n]-cur[n] for n in new)+sum(dnew[d]-dcur[d] for d in dnew),new,dnew),old
def undo(moves,old):
    for r,*_ in moves: take(r)
    for r,x,y,v in old: put(r,x,y,v)
DECREF={d[0] for d in DEC}
for rnd in range(4):
    better=0
    for d in sorted(DEC,key=lambda d:-dcur[d]):
        c,n,u,pn=d
        if n=="LGND" or dcost(d)<=(2.0*6.0 if c in TEN else 4.0*3.5): continue
        px,py=padxy(u,net=pn[4:]) if pn.startswith("net:") else padxy(u,num=pn); best=None
        opts=[]
        for v in range(len(var[c])):
            for i in range(-28,29):
                for j in range(-28,29):
                    if i*i+j*j<=784: opts.append([(c,px+i*.25,py+j*.25,v)])        # within 7 mm (THT keepouts can fill the first few)
        near=set()
        for cc in cells([px-6,py-6,px+6,py+6]): near|=grid.get(cc,set())
        for r2 in sorted(near):
            if r2==c or r2 in DECREF or r2 in PWR or r2 in THB or r2 not in pos: continue
            x2,y2,v2=pos[r2]; xc,yc,vc=pos[c]
            for v in range(len(var[c])):
                for w in range(len(var[r2])): opts.append([(c,x2,y2,v),(r2,xc,yc,w)])
        for mv in opts:
            res,old=trial(mv)
            if res is None: continue
            if res[0]<-0.5 and (best is None or res[0]<best[0][0]): best=(res,mv)
            undo(mv,old)
        if best:
            (delta,new,dnew),mv=best; res,old=trial(mv); cur.update(new); dcur.update(dnew); better+=1
    print(f"polish round {rnd+1}: {better} decoupling caps moved nearer")
    if not better: break
print("cost after polish",round(sum(cur.values())+sum(dcur.values())))
for ref,(x,y,v) in pos.items():
    fp=FP[ref]; fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
    if not fp.IsFlipped(): fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(var[ref][v][0]); q=bbox(fp,True); fp.Move(pcbnew.VECTOR2I(mm(x-(q[0]+q[2])/2),mm(y-(q[1]+q[3])/2)))
NEWP=[]
if "place" in ARG:
    ob={f.GetReference():(f.IsFlipped(),f.GetOrientation(),f.GetPosition()) for f in pcbnew.LoadBoard(ARG["place"]).GetFootprints()}
    NEWP=sorted(r for r in FP if r not in ob)
    for r,fp in FP.items():
        if r not in ob: continue
        fl,an,ps=ob[r]
        if fp.IsFlipped()!=fl: fp.Flip(fp.GetPosition(),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientation(an); fp.SetPosition(ps)
    nb=[r for r in NEWP if FP[r].IsFlipped()]
    clash=[(r,r2) for r in nb for r2 in FP if r2!=r and FP[r2].IsFlipped() and hit(bbox(FP[r],True),bbox(FP[r2],True))]
    print(f"place=: {len(FP)-len(NEWP)} parts kept from {ARG['place']}; new {NEWP}; new back parts overlapping {clash or 'none'}")
    assert not clash,clash
print("placement problems:",err or "none")
# ---------------- outline ----------------
def seg(x1,y1,x2,y2):
    s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(x1,y1)); s.SetEnd(V(x2,y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
r=1.0
for a in((X0+r,Y0,X1-r,Y0),(X1,Y0+r,X1,Y1-r),(X1-r,Y1,X0+r,Y1),(X0,Y1-r,X0,Y0+r)): seg(*a)
for cx,cy,sx,sy in((X0+r,Y0+r,X0,Y0+r),(X1-r,Y0+r,X1-r,Y0),(X1-r,Y1-r,X1,Y1-r),(X0+r,Y1-r,X0+r,Y1)):
    s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_ARC); s.SetCenter(V(cx,cy)); s.SetStart(V(sx,sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90,pcbnew.DEGREES_T)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
ds.m_MinClearance=mm(.2); ds.m_TrackMinWidth=mm(.2); ds.m_ViasMinSize=mm(.6); ds.m_MinThroughDrill=mm(.3); ds.m_CopperEdgeClearance=mm(.5); ds.m_HoleClearance=mm(.25); ds.m_HoleToHoleMin=mm(.25)
def board_save():
    pcbnew.SaveBoard(str(PCB),b); STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest()); print("wrote",PCB)
if "--place-only" in sys.argv: board_save(); sys.exit()
# ---------------- route (tools/route.cpp, as 206) ----------------
import json, os
WIDE={"+12V","-12V","P12F","N12F","V+","V-","PGND","LGND"}
tmp=pathlib.Path(tempfile.mkdtemp()); exe=tmp/"route"
sdk=subprocess.run(["xcrun","--show-sdk-path"],text=True,capture_output=True).stdout.strip()
subprocess.run(["clang++","-O2","-std=c++17","-isysroot",sdk,f"-I{sdk}/usr/include/c++/v1","-o",str(exe),str(ROOT/"tools/route.cpp")],check=True)
N=list(nets); idx={n:i for i,n in enumerate(N)}; base=lambda n:n.lstrip("/")
pads=[]; pi={}
for r_,fp in FP.items():
    for q in fp.Pads():
        bb=q.GetBoundingBox(); c=bb.Centre();   # box centre: SOT-89 tab pad's anchor is off its copper
        th=q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH
        f_=1 if th else 0 if q.IsOnLayer(pcbnew.B_Cu) else 2                     # 0 back SMD, 1 through hole, 2 front SMD (the power lamp D145)
        pi[(r_,q.GetNumber())]=len(pads)
        pads.append((idx.get(q.GetNetname(),-1),pcbnew.ToMM(c.x)-OFF[0],pcbnew.ToMM(c.y)-OFF[1],pcbnew.ToMM(bb.GetWidth()),pcbnew.ToMM(bb.GetHeight()),int(q.GetShape()==pcbnew.PAD_SHAPE_CIRCLE),f_))
# decoupling as routed (layout review 2026-12-05 L-06/L-08): an IC supply pin joins its rail only through its own cap
# (route.cpp "late" pads: the rail reaches the cap first, then a separate short link cap -> pin). Further parts on the same
# pin (the F7 10u, the VL clamp diode) get a short link of their own straight to the pin.
LT=[]; anchor={}
for cr,nn_,u,pn_ in DEC:
    if nn_ not in("V+","V-","VL") or pn_.startswith("net:"): continue
    cp=[q.GetNumber() for q in FP[cr].Pads() if base(q.GetNetname())==nn_][0]; ni_=idx["/"+nn_] if "/"+nn_ in idx else idx[nn_]
    if (u,pn_) not in anchor: anchor[(u,pn_)]=pi[(cr,cp)]; LT.append((ni_,pi[(u,pn_)],pi[(cr,cp)]))
    else: LT.append((ni_,pi[(cr,cp)],pi[(u,pn_)]))                             # a link of its own straight to the pin
assert len({t[1] for t in LT})==len(LT),"a pad is late twice"
jacks=[r for r in P if r.startswith("J")]
kz=[(*P[r],1.55) for r in jacks]                                                   # jack centre keepouts (as 206)
o=[f"{X0} {Y0} {X1} {Y1}",str(len(kz))]+[f"{x} {y} {r}" for x,y,r in kz]+[str(len(N))]
o+= [f"{int(base(n) in WIDE)} 0 {2 if n.startswith('unconnected-') else 1 if base(n)=='AGND' else 0} 0" for n in N]
o+= [str(len(pads))]+[f"{n} {x:.4f} {y:.4f} {w:.4f} {h:.4f} {r} {f}" for n,x,y,w,h,r,f in pads]
fr=[(x-8.65,y-6.41,x+5.1,y+6.41) for x,y in (P[f"RV{1+30*k}"] for k in range(4))]+[(x-2.6,y-4.1,x+2.6,y+4.1) for x,y in (P[f"SW{k+1}"] for k in range(4))]   # metal bodies on the front
o+= [str(len(fr))]+[" ".join(f"{v:.3f}" for v in q) for q in fr]+[" ".join(map(str,PZ))]
o+= ["1.0","0","0","0.8",str(len(LT))]+[" ".join(map(str,t)) for t in LT]+["0","6"]
LY=(pcbnew.F_Cu,pcbnew.B_Cu)
def add_route(path):
    for ln in path.read_text().splitlines():
        q=ln.split(); ni=nets[N[int(q[1])]]
        if q[0]=="V":
            v=pcbnew.PCB_VIA(b); v.SetPosition(V(float(q[2]),float(q[3]))); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ni); b.Add(v)
        else:
            k=pcbnew.PCB_TRACK(b); k.SetStart(V(float(q[3]),float(q[4]))); k.SetEnd(V(float(q[5]),float(q[6]))); k.SetLayer(LY[int(q[2])]); k.SetWidth(mm(float(q[7]))); k.SetNet(ni); b.Add(k)
def pour(net,layer,poly,prio):
    z=pcbnew.ZONE(b); z.SetNet(nets[net]); z.SetLayer(layer); z.SetAssignedPriority(prio); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetZoneName(f"{base(net)}_{'F' if layer==pcbnew.F_Cu else 'B'}")
    ol=z.Outline(); ol.NewOutline()
    for x,y in poly: q=V(x,y); ol.Append(q.x,q.y)
    b.Add(z)
gn=lambda s_:[n for n in nets if base(n)==s_][0]
def stitch():
    ag=[z for z in b.Zones() if base(z.GetNetname())=="AGND" and not z.GetIsRuleArea()]
    isl=[]
    for z in ag:
        L=z.GetLayer(); fl=z.GetFilledPolysList(L)
        for i in range(fl.OutlineCount()): isl.append((L,fl,i))
    par=list(range(len(isl)))
    def f_(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    def inside(k,pt): L,fl,i=isl[k]; return fl.Outline(i).PointInside(pt) and not any(fl.Hole(i,h).PointInside(pt) for h in range(fl.HoleCount(i)))
    joins=[t.GetPosition() for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and base(t.GetNetname())=="AGND"]
    joins+= [q.GetPosition() for f in FP.values() for q in f.Pads() if base(q.GetNetname())=="AGND" and q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH]
    for pt in joins:
        ks=[k for k in range(len(isl)) if inside(k,pt)]
        for k in ks[1:]: par[f_(k)]=f_(ks[0])
    # SMD pads join pieces on their own side (several pieces can touch one pad)
    for f in FP.values():
        for q in f.Pads():
            if base(q.GetNetname())!="AGND" or q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH: continue
            ks=[k for k in range(len(isl)) if isl[k][0]==pcbnew.B_Cu and isl[k][1].Outline(isl[k][2]).PointInside(q.GetPosition())]
            for k in ks[1:]: par[f_(k)]=f_(ks[0])
    added=0
    vp=[(pcbnew.ToMM(t.GetPosition().x)-OFF[0],pcbnew.ToMM(t.GetPosition().y)-OFF[1]) for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]
    for yy in [Y0+1+.5*j for j in range(int((Y1-Y0-2)/.5))]:
        for xx in [X0+1+.5*i for i in range(int((X1-X0-2)/.5))]:
            if PZ[0]-.6<xx<PZ[2]+.6 and PZ[1]-.6<yy<PZ[3]+.6: continue
            if any(abs(xx-p[0])<.9 and abs(yy-p[1])<.9 for p in vp): continue    # hole-to-hole: never next to another via
            c=V(xx,yy); ring=[V(xx+.32*math.cos(a*math.pi/4),yy+.32*math.sin(a*math.pi/4)) for a in range(8)]+[c]
            ks=[k for k in range(len(isl)) if all(inside(k,q) for q in ring)]
            fs=[k for k in ks if isl[k][0]==pcbnew.F_Cu]; bs=[k for k in ks if isl[k][0]==pcbnew.B_Cu]
            if fs and bs and f_(fs[0])!=f_(bs[0]):
                v=pcbnew.PCB_VIA(b); v.SetPosition(c); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(nets[gn("AGND")]); b.Add(v); par[f_(fs[0])]=f_(bs[0]); added+=1; vp.append((xx,yy))
    roots={f_(k) for k in range(len(isl))}
    return added,len(roots)
# AGND pieces the stitching could not reach: route a real AGND track from each stranded cluster to the main one
# (route.cpp repair mode, every copper item already on the board is a wall for other nets)
ag_i=idx[gn("AGND")]
def clusters():
    b.BuildConnectivity(); cn=b.GetConnectivity(); code=nets[gn("AGND")].GetNetCode()
    its=[t_ for t_ in b.GetTracks() if t_.GetNetCode()==code]+[q for f in FP.values() for q in f.Pads() if q.GetNetCode()==code]
    key=lambda i:i.m_Uuid.AsString(); byk={key(i):i for i in its}; cl={}; out=[]
    for i in its:
        if key(i) in cl: continue
        k=len(out); out.append([])
        for x in [i]+list(cn.GetConnectedItems(i)):
            kk=key(x)
            if kk in byk and kk not in cl: cl[kk]=k; out[k].append(byk[kk])
    return out
def pts(i):
    P_=lambda v:(pcbnew.ToMM(v.x)-OFF[0],pcbnew.ToMM(v.y)-OFF[1])
    if i.Type()==pcbnew.PCB_VIA_T: return [(*P_(i.GetPosition()),1)]
    if i.Type()==pcbnew.PCB_PAD_T:
        f_=1 if i.GetAttribute()==pcbnew.PAD_ATTRIB_PTH else 0 if i.IsOnLayer(pcbnew.B_Cu) else 2
        return [(*P_(i.GetBoundingBox().Centre()),f_)]
    f_=0 if i.GetLayer()==pcbnew.B_Cu else 2; return [(*P_(i.GetStart()),f_),(*P_(i.GetEnd()),f_)]
inPZ=lambda x,y:PZ[0]-1<x<PZ[2]+1 and PZ[1]-1<y<PZ[3]+1
def clear_copper():
    for t_ in list(b.GetTracks()): b.Remove(t_)
    for z in list(b.Zones()): b.Remove(z)
# route, pour, stitch; AGND clusters left stranded become extra AGND links (pad -> nearest AGND through-hole pad of the
# main cluster) that the next full route negotiates together with every other net
EXTRA=[]
for att in range(int(ARG.get('attempts',1))):
    if att: clear_copper()
    if "tracks" in ARG:                                                        # tracks= : take the copper of an earlier run of the same seed/gap (skips the long first route)
        old_=list(pcbnew.LoadBoard(ARG["tracks"]).GetTracks())
        ends_={(p_.x,p_.y) for t_ in old_ if t_.Type()!=pcbnew.PCB_VIA_T for p_ in (t_.GetStart(),t_.GetEnd())}
        for t_ in old_:
            v_=t_.Type()==pcbnew.PCB_VIA_T; s_,e_=t_.GetStart(),t_.GetEnd(); P_=lambda q:(pcbnew.ToMM(q.x)-OFF[0],pcbnew.ToMM(q.y)-OFF[1])
            if v_ and (s_.x,s_.y) not in ends_: continue                         # stitching vias (no track) are made again by stitch()
            if v_: v=pcbnew.PCB_VIA(b); v.SetPosition(V(*P_(s_))); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(nets[t_.GetNetname()]); b.Add(v)
            else: k=pcbnew.PCB_TRACK(b); k.SetStart(V(*P_(s_))); k.SetEnd(V(*P_(e_))); k.SetLayer(t_.GetLayer()); k.SetWidth(t_.GetWidth()); k.SetNet(nets[t_.GetNetname()]); b.Add(k)
    else:
        (tmp/"in.txt").write_text("\n".join(o+["0",str(len(EXTRA))]+EXTRA)); r_=subprocess.run([str(exe),str(tmp/"in.txt"),str(tmp/"out.txt")],text=True,capture_output=True,env={**os.environ,"ITER":os.environ.get("ITER","200")})
        print("\n".join(l for l in r_.stderr.splitlines() if not l.startswith("it ") or l.startswith("it 0 ")) [-800:])
        add_route(tmp/"out.txt")
    for l in LY:
        e=.55; g_=.3; pour(gn("AGND"),l,[(X0+e,Y0+e),(X1-e,Y0+e),(X1-e,Y1-e),(PZ[2]+g_,Y1-e),(PZ[2]+g_,PZ[1]-g_),(X0+e,PZ[1]-g_)],0)   # AGND never inside PZ (L-01)
        pour(gn("PGND"),l,[(PZ[0],PZ[1]),(PZ[2],PZ[1]),(PZ[2],PZ[3]),(PZ[0],PZ[3])],1)
    b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    for _ in range(3):
        a_,r_=stitch(); print(f"AGND island vias added {a_}, pieces left unjoined {r_-1}")
        if not a_: break
        b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    cs=sorted(clusters(),key=len,reverse=True); print(f'route attempt {att+1}: {len(cs)-1} stranded AGND clusters, {len(EXTRA)} extra links')
    if len(cs)<2: break
    anchors=[pts(q)[0] for q in cs[0] if q.Type()==pcbnew.PCB_PAD_T and q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH and not inPZ(*pts(q)[0][:2])]
    for c_ in cs[1:]:
        src=[pts(q)[0] for q in c_ if q.Type()==pcbnew.PCB_PAD_T] or [p_ for q in c_ for p_ in pts(q)]
        _,a,m_=min((math.dist(a[:2],m_[:2]),a,m_) for a in src for m_ in anchors)
        e_=f'{ag_i} {a[0]:.3f} {a[1]:.3f} {a[2]} {m_[0]:.3f} {m_[1]:.3f} {m_[2]}'
        if e_ not in EXTRA: EXTRA.append(e_)
# local rip-up: each stranded AGND cluster gets a link to the main one; nets passing near that link are pulled up and
# rerouted together with it (everything else fixed). Kept only if every net routes with no conflicts, else put back.
def segd(a,b,c,d):
    def pd(p,a,b):
        ax,ay=b[0]-a[0],b[1]-a[1]; L2=ax*ax+ay*ay; u=0 if L2==0 else max(0,min(1,((p[0]-a[0])*ax+(p[1]-a[1])*ay)/L2)); return math.dist(p,(a[0]+u*ax,a[1]+u*ay))
    return min(pd(a,c,d),pd(b,c,d),pd(c,a,b),pd(d,a,b))
def T_(t_):
    s_,e_=t_.GetStart(),t_.GetEnd(); v_=t_.Type()==pcbnew.PCB_VIA_T
    return (t_.GetNetname(),-1 if v_ else 0 if t_.GetLayer()==pcbnew.F_Cu else 1,pcbnew.ToMM(s_.x)-OFF[0],pcbnew.ToMM(s_.y)-OFF[1],pcbnew.ToMM(e_.x)-OFF[0],pcbnew.ToMM(e_.y)-OFF[1],pcbnew.ToMM(t_.GetWidth(pcbnew.F_Cu)) if v_ else pcbnew.ToMM(t_.GetWidth()))
def mk(n_,L,x1,y1,x2,y2,w):
    if L<0: v=pcbnew.PCB_VIA(b); v.SetPosition(V(x1,y1)); v.SetWidth(mm(w)); v.SetDrill(mm(.3)); v.SetNet(nets[n_]); b.Add(v)
    else: k=pcbnew.PCB_TRACK(b); k.SetStart(V(x1,y1)); k.SetEnd(V(x2,y2)); k.SetLayer(LY[L]); k.SetWidth(mm(w)); k.SetNet(nets[n_]); b.Add(k)
NORIP={gn("AGND"),gn("PGND")}
tried=set()
def agnd_join():
    """join stranded AGND clusters to the main one (each link by local rip-up; kept only if all route clean)"""
    for rnd in range(80):
        cs=sorted(clusters(),key=len,reverse=True)
        if len(cs)<2: break
        main=[p for i in cs[0] for p in pts(i) if not inPZ(p[0],p[1])]; cand=[]
        for c_ in cs[1:]:                                                          # up to 6 link places per cluster, >= 3 mm apart, nearest first
            near=sorted((min((math.dist(a[:2],m_[:2]),a,m_) for m_ in main) for i in c_ for a in pts(i)),key=lambda q:q[0]) if main else []
            took=[]
            for d_,a,m_ in near:
                if len(took)<6 and all(math.dist(a[:2],t_[:2])>=3 for t_ in took): took.append(a); cand.append((d_,(ag_i,*a,*m_)))
        todo_=[(rad,pr) for rad in (1.0,2.0,3.5,5.0) for _,pr in sorted(cand) if (round(pr[1],1),round(pr[2],1),rad) not in tried]
        if not todo_: break
        rad,pr=todo_[0]; tried.add((round(pr[1],1),round(pr[2],1),rad)); pairs=[pr]
        rip=set()
        for t_ in b.GetTracks():
            n_=t_.GetNetname()
            if n_ in NORIP or n_ not in idx: continue
            q=T_(t_)
            if any(segd(q[2:4],q[4:6],p[1:3],p[4:6])<rad for p in pairs): rip.add(n_)
        gone=[T_(t_) for t_ in b.GetTracks() if t_.GetNetname() in rip]
        for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
        fx=[f"{idx[q[0]]} {q[1]} {q[2]:.3f} {q[3]:.3f} {q[4]:.3f} {q[5]:.3f} {q[6]:.3f}" for q in map(T_,b.GetTracks()) if q[0] in idx]
        (tmp/"rin.txt").write_text("\n".join(o+[str(len(fx))]+fx+[str(len(pairs))]+[" ".join(f"{v:.3f}" if isinstance(v,float) else str(v) for v in p) for p in pairs]+[str(len(rip))]+[str(idx[n_]) for n_ in sorted(rip)]))
        r_=subprocess.run([str(exe),str(tmp/"rin.txt"),str(tmp/"rout.txt")],text=True,capture_output=True,env={**os.environ,"ITER":"60"})
        msg=[l for l in r_.stderr.splitlines() if l.startswith("repair:")]; print(f"  rip-up {rad} mm at ({pr[1]:.1f},{pr[2]:.1f}): {len(pairs)} links, {len(rip)} nets pulled;",msg[-1] if msg else r_.stderr[-300:])
        m=re.search(r"repair: (\d+) of (\d+) nets routed .* clashing after clean-up (\d+)",msg[-1] if msg else "")
        if m and m.group(1)==m.group(2) and m.group(3)=="0":
            add_route(tmp/"rout.txt")
        else:
            for q in gone: mk(*q)
        b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        for _ in range(2):
            a_,r2=stitch()
            if not a_: break
            b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
agnd_join()
# place=: the new parts' pads (not on a pour) get links to the nearest copper of their net (or to the net's other new pad),
# each routed by local rip-up like the AGND links above; kept only if it routes with no conflicts
def reaches(q):
    """a track end on one of the pad's copper layers, or a via, inside the pad (KiCad's connectivity list ignores the layer here)"""
    bb=q.GetBoundingBox(); n_=q.GetNetname()
    for t_ in b.GetTracks():
        if t_.GetNetname()!=n_: continue
        if t_.Type()==pcbnew.PCB_VIA_T:
            if bb.Contains(t_.GetPosition()): return True
        elif q.IsOnLayer(t_.GetLayer()) and (bb.Contains(t_.GetStart()) or bb.Contains(t_.GetEnd())): return True
    return False
if NEWP:
    NEWN={q.GetNetname() for r in NEWP for q in FP[r].Pads()}   # never pulled up by a later link: a reroute can lose a front-only pad
    for r in NEWP:
        for q in FP[r].Pads():
            n_=q.GetNetname()
            if not n_ or n_ in NORIP or n_ not in idx: continue
            b.BuildConnectivity()
            if reaches(q): continue                                            # already joined (the other end of a link just routed)
            a=pts(q)[0]; cand_=[]
            for t_ in b.GetTracks():
                if t_.GetNetname()==n_: cand_+=pts(t_)
            for r2,f2 in FP.items():
                for q2 in f2.Pads():
                    if q2.GetNetname()==n_ and not (r2==r and q2.GetNumber()==q.GetNumber()): cand_.append(pts(q2)[0]+(r2,))
            if not cand_: continue
            m_=min(cand_,key=lambda c:math.dist(a[:2],c[:2]))
            ok_=False
            for pr,rad in [(pr_,rad_) for pr_ in ((idx[n_],*a,*m_[:3]),(idx[n_],*m_[:3],*a)) for rad_ in (1.0,2.0,3.5,5.0)]:   # if a route does not reach the pad (layer), try the other way round
                if ok_: break
                rip=set()
                for t_ in b.GetTracks():
                    n2=t_.GetNetname()
                    if n2 in NORIP or n2 not in idx or n2 in NEWN: continue
                    qq=T_(t_)
                    if segd(qq[2:4],qq[4:6],pr[1:3],pr[4:6])<rad: rip.add(n2)
                gone=[T_(t_) for t_ in b.GetTracks() if t_.GetNetname() in rip]
                for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
                fx=[f"{idx[qq[0]]} {qq[1]} {qq[2]:.3f} {qq[3]:.3f} {qq[4]:.3f} {qq[5]:.3f} {qq[6]:.3f}" for qq in map(T_,b.GetTracks()) if qq[0] in idx]
                (tmp/"rin.txt").write_text("\n".join(o+[str(len(fx))]+fx+["1"," ".join(f"{v:.3f}" if isinstance(v,float) else str(v) for v in pr)]+[str(len(rip))]+[str(idx[x_]) for x_ in sorted(rip)]))
                r_=subprocess.run([str(exe),str(tmp/"rin.txt"),str(tmp/"rout.txt")],text=True,capture_output=True,env={**os.environ,"ITER":"60"})
                msg=[l for l in r_.stderr.splitlines() if l.startswith("repair:")]
                print(f"  new part {r} pad {q.GetNumber()} ({n_}) -> ({m_[0]:.1f},{m_[1]:.1f}): {rad} mm, {len(rip)} nets pulled;",msg[-1] if msg else r_.stderr[-300:])
                m=re.search(r"repair: (\d+) of (\d+) nets routed .* clashing after clean-up (\d+)",msg[-1] if msg else "")
                if m and m.group(1)==m.group(2) and m.group(3)=="0":
                    before={t_.m_Uuid.AsString() for t_ in b.GetTracks()}
                    add_route(tmp/"rout.txt"); b.BuildConnectivity()
                    if reaches(q): ok_=True; continue
                    print("    the route does not reach the pad; taken out")
                    for t_ in [t_ for t_ in b.GetTracks() if t_.m_Uuid.AsString() not in before]: b.Remove(t_)
                    for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
                for qq in gone: mk(*qq)
            b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
            if not ok_: print("  could not link",r,q.GetNumber(),n_)
    b.BuildConnectivity()
    lost=[f"{r}.{q.GetNumber()}" for r in NEWP for q in FP[r].Pads() if q.GetNetname() in idx and q.GetNetname() not in NORIP and not reaches(q)]
    print("new parts: pads without copper", lost or "none")
print("AGND clusters left:",len(clusters()))
# decoupling links as routed (layout review L-06; the same numbers as check_pcb.py): a cap -> pin path along the copper
# longer than its limit (100n / 1u / VL clamp 8 mm, F7 10u 15 mm, both <= 2 vias) has its own link (late pad -> anchor)
# taken out and rerouted first with the nets near the straight line pulled up; kept only if all route clean and it got shorter
def cpath(qa,qb):
    """shortest copper path pad qa -> pad qb on their net: (mm, vias, the tracks / vias on it)"""
    net_=qa.GetNetname(); its=[t_ for t_ in b.GetTracks() if t_.GetNetname()==net_]; adj={}; nodes={}
    key=lambda v:(round(pcbnew.ToMM(v.x),3),round(pcbnew.ToMM(v.y),3))
    vias_={key(t_.GetPosition()):t_ for t_ in its if t_.Type()==pcbnew.PCB_VIA_T}
    segs=[(key(t_.GetStart()),key(t_.GetEnd()),t_) for t_ in its if t_.Type()!=pcbnew.PCB_VIA_T]
    pts_=set(vias_)|{p for s_ in segs for p in s_[:2]}
    on_=lambda p,a,c:abs(math.dist(a,p)+math.dist(p,c)-math.dist(a,c))<.02
    for a,c,t_ in segs:
        ps=sorted([p for p in pts_ if p in(a,c) or on_(p,a,c)],key=lambda p:math.dist(a,p))
        for u_,w_ in zip(ps,ps[1:]): adj.setdefault(u_,[]).append((w_,t_)); adj.setdefault(w_,[]).append((u_,t_))
    inside=lambda q,p:q.GetBoundingBox().Contains(pcbnew.VECTOR2I(pcbnew.FromMM(p[0]),pcbnew.FromMM(p[1])))
    dst={p for p in pts_ if inside(qb,p)}; D_={p:(0,0) for p in pts_ if inside(qa,p)}; prev={}; h=[(0,0,p) for p in D_]
    import heapq
    while h:
        d_,n_,p=heapq.heappop(h)
        if (d_,n_)>D_[p]: continue
        if p in dst:
            used=[]; x_=p
            while x_ in prev: x_,t_=prev[x_]; used.append(t_)
            return d_,n_,used
        for q,t_ in adj.get(p,[]):
            c_=(d_+math.dist(p,q),n_+(q in vias_))
            if c_<D_.get(q,(1e9,0)): D_[q]=c_; prev[q]=(p,t_); heapq.heappush(h,(*c_,q))
    return math.inf,0,[]
def link_vias(qa,qb):
    """the vias on the link's path (cpath lists only the tracks reliably)"""
    _,_,used=cpath(qa,qb); ks={(round(pcbnew.ToMM(t_.GetStart().x),3),round(pcbnew.ToMM(t_.GetStart().y),3)) for t_ in used}|{(round(pcbnew.ToMM(t_.GetEnd().x),3),round(pcbnew.ToMM(t_.GetEnd().y),3)) for t_ in used}
    return [t_ for t_ in b.GetTracks() if t_.Type()==pcbnew.PCB_VIA_T and t_.GetNetname()==qa.GetNetname() and (round(pcbnew.ToMM(t_.GetPosition().x),3),round(pcbnew.ToMM(t_.GetPosition().y),3)) in ks]
def padq(ref,num): return [q for q in FP[ref].Pads() if q.GetNumber()==num][0]
MEAS=[]                                                                        # (cap pad, IC pin pad, limit mm, late pad, anchor pad)
for (ni_,lp,ap),(cr,nn_,u,pn_) in zip(LT,[d for d in DEC if d[1] in("V+","V-","VL") and not d[3].startswith("net:")]):
    cq=[q for q in FP[cr].Pads() if base(q.GetNetname())==nn_][0]
    lq=[padq(r_,n_) for (r_,n_),i_ in pi.items() if i_==lp][0]; aq=[padq(r_,n_) for (r_,n_),i_ in pi.items() if i_==ap][0]
    MEAS.append((cq,padq(u,pn_),15.0 if cr in ten else 8.0,lq,aq))
def dec_over():
    out=[]
    for cq,iq,lim_,lq,aq in MEAS:
        d_,n_,_=cpath(cq,iq)
        if d_>lim_ or n_>2: out.append((d_,n_,cq,iq,lim_,lq,aq))
    return sorted(out,key=lambda v:-v[0])
# sensitive nets as routed (the same rule as check_pcb.py: copper <= 1.5 x the pads' half perimeter + 10 mm): a net that
# came out as a long detour is pulled up with the nets near the straight lines between its pads (spanning tree) and
# rerouted; kept only if all route clean, it got within its limit, no other net came back much longer and no
# decoupling link got worse
SENS=lambda n_:bool(re.match(r"(INJ|SC|NA|NB|FB7|FB8|SUM)_|SUMN$|SUMP$",base(n_)))
def nlen(n_): return sum(pcbnew.ToMM(t_.GetLength()) for t_ in b.GetTracks() if t_.GetNetname()==n_ and t_.Type()!=pcbnew.PCB_VIA_T)
def npads(n_): return [q for fp in FP.values() for q in fp.Pads() if q.GetNetname()==n_]
def slim(n_):
    ps=[(pcbnew.ToMM(q.GetPosition().x),pcbnew.ToMM(q.GetPosition().y)) for q in npads(n_)]
    return 1.5*(max(p[0] for p in ps)-min(p[0] for p in ps)+max(p[1] for p in ps)-min(p[1] for p in ps))+10
def sens_over(): return sorted(((nlen(n_)-slim(n_),n_) for n_ in idx if SENS(n_) and nlen(n_)>slim(n_)),reverse=True)
def mst(ps):
    if not ps: return []
    inn=[ps[0]]; out_=ps[1:]; ed=[]
    while out_:
        d_,a,c=min((math.dist(a[:2],c[:2]),a,c) for a in inn for c in out_); ed.append((a,c)); inn.append(c); out_.remove(c)
    return ed
dec_sum=lambda:sum(max(0,v[0]-v[4]) for v in dec_over())
tried_s=set()
for rnd in range(8):
    so=[v for v in sens_over() if v[1] not in tried_s]
    print(f"sensitive nets over the limit: {len(so)}",[(n_,round(e_,1)) for e_,n_ in so])
    if not so: break
    e0,sn=so[0]; tried_s.add(sn); ed=mst([pts(q)[0] for q in npads(sn)]); l0=nlen(sn)
    for rad,it_ in [(r_,i_) for r_ in (1.0,2.0,3.5,5.0) for i_ in ("60","150")]:
        rip={sn}
        for t_ in b.GetTracks():
            n_=t_.GetNetname()
            if n_ in NORIP or n_ not in idx: continue
            q=T_(t_)
            if any(segd(q[2:4],q[4:6],a[:2],c[:2])<rad for a,c in ed): rip.add(n_)
        len0={n_:nlen(n_) for n_ in rip}; ds0=dec_sum()
        gone=[T_(t_) for t_ in b.GetTracks() if t_.GetNetname() in rip]
        for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
        fx=[f"{idx[q[0]]} {q[1]} {q[2]:.3f} {q[3]:.3f} {q[4]:.3f} {q[5]:.3f} {q[6]:.3f}" for q in map(T_,b.GetTracks()) if q[0] in idx]
        (tmp/"rin.txt").write_text("\n".join(o+[str(len(fx))]+fx+["0",str(len(rip))]+[str(idx[x_]) for x_ in sorted(rip)]))
        r_=subprocess.run([str(exe),str(tmp/"rin.txt"),str(tmp/"rout.txt")],text=True,capture_output=True,env={**os.environ,"ITER":it_})
        msg=[l for l in r_.stderr.splitlines() if l.startswith("repair:")]
        m=re.search(r"repair: (\d+) of (\d+) nets routed .* clashing after clean-up (\d+)",msg[-1] if msg else "")
        keep_=False; l1=math.inf; worse=[]
        if m and m.group(1)==m.group(2) and m.group(3)=="0":
            add_route(tmp/"rout.txt"); b.BuildConnectivity(); l1=nlen(sn)
            # another sensitive net must stay within its own limit (or not get longer if it was already over); a plain net may
            # come back longer (at most double, +20 mm) as long as the pulled-up copper as a whole got shorter
            worse=[n_ for n_ in rip if n_!=sn and (nlen(n_)>slim(n_) and nlen(n_)>len0[n_]+.5 if SENS(n_) else nlen(n_)>max(2*len0[n_],len0[n_]+20.0))]
            grow=[f"{base(n_)} {len0[n_]:.0f}->{nlen(n_):.0f}" for n_ in rip if n_!=sn and nlen(n_)>len0[n_]+3]
            if grow: print("    longer:",", ".join(grow))
            if l1<=slim(sn) and not worse and sum(map(nlen,rip))<sum(len0.values()) and dec_sum()<=ds0+.01: keep_=True
            else:
                for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
        print(f"  {sn}: {l0:.1f} mm (limit {slim(sn):.1f}), {rad} mm / {it_} it, {len(rip)} nets pulled;",(msg[-1] if msg else r_.stderr[-200:]),"->",f"{l1:.1f} mm,","kept" if keep_ else f"not kept{' (longer: '+','.join(worse)+')' if worse else ''}")
        if keep_: break
        for q in gone: mk(*q)
        b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
# then the decoupling links (after the sensitive nets: their reroute must not lengthen a link, checked by dec_sum)
for rnd in range(len(MEAS)):
    ov=dec_over()
    print(f"decoupling over the limit: {len(ov)}",[(round(v[0],1),v[1],v[2].GetParentFootprint().GetReference()) for v in ov])
    if not ov: break
    fixed_=False
    for d0,n0,cq,iq,lim_,lq,aq in ov:
        if fixed_: break
        worse=[]
        for two,rad,it_ in [(t_,r_,i_) for i_ in ("60","150") for t_,r_ in [(0,1.0),(0,2.0),(0,3.5),(0,5.0),(1,1.0),(1,2.0),(1,3.5),(1,5.0)]]:   # two: the link alone first (the pulled-up nets out of the way), then those nets around it
            _,_,used=cpath(lq,aq); lv=link_vias(lq,aq); lk=list({t_.m_Uuid.AsString():t_ for t_ in used+lv}.values())   # a path can pass a track twice: restore it once
            if not used: break
            a_=pts(lq)[0]; c_=pts(aq)[0]; pr=(idx[lq.GetNetname()],*a_,*c_)
            rip=set()
            for t_ in b.GetTracks():
                n_=t_.GetNetname()
                if n_ in NORIP or n_ not in idx or n_==lq.GetNetname(): continue
                q=T_(t_)
                if segd(q[2:4],q[4:6],a_[:2],c_[:2])<rad: rip.add(n_)
            nlen=lambda n_:sum(pcbnew.ToMM(t_.GetLength()) for t_ in b.GetTracks() if t_.GetNetname()==n_ and t_.Type()!=pcbnew.PCB_VIA_T)
            len0={n_:nlen(n_) for n_ in rip}
            gone_l=[T_(t_) for t_ in lk]; gone=[T_(t_) for t_ in b.GetTracks() if t_.GetNetname() in rip]
            for t_ in lk: b.Remove(t_)
            for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
            before={t_.m_Uuid.AsString() for t_ in b.GetTracks()}
            prs=" ".join(f"{v:.3f}" if isinstance(v,float) else str(v) for v in pr)
            for st_ in ([(1,[])] if two else [])+[(0 if two else 1,sorted(rip))]:
                fx=[f"{idx[q[0]]} {q[1]} {q[2]:.3f} {q[3]:.3f} {q[4]:.3f} {q[5]:.3f} {q[6]:.3f}" for q in map(T_,b.GetTracks()) if q[0] in idx]
                (tmp/"rin.txt").write_text("\n".join(o+[str(len(fx))]+fx+[str(st_[0])]+([prs] if st_[0] else [])+[str(len(st_[1]))]+[str(idx[x_]) for x_ in st_[1]]))
                r_=subprocess.run([str(exe),str(tmp/"rin.txt"),str(tmp/"rout.txt")],text=True,capture_output=True,env={**os.environ,"ITER":it_})
                msg=[l for l in r_.stderr.splitlines() if l.startswith("repair:")]
                m=re.search(r"repair: (\d+) of (\d+) nets routed .* clashing after clean-up (\d+)",msg[-1] if msg else "")
                if not (m and m.group(1)==m.group(2) and m.group(3)=="0"): break
                add_route(tmp/"rout.txt"); b.BuildConnectivity()
            keep_=False; d1,n1=math.inf,0
            if m and m.group(1)==m.group(2) and m.group(3)=="0":
                d1,n1,_=cpath(cq,iq)
                worse=[n_ for n_ in rip if nlen(n_)>max(1.3*len0[n_],len0[n_]+5.0) or SENS(n_) and nlen(n_)>slim(n_)>=len0[n_]]   # the pulled-up nets must not come back much longer (a sensitive one not over its limit)
                if ((d1<=lim_ and n1<=2) or (d1<d0-0.5 and n1<=n0)) and not worse: keep_=True
            if not keep_:
                for t_ in [t_ for t_ in b.GetTracks() if t_.m_Uuid.AsString() not in before]: b.Remove(t_)
            ref_=cq.GetParentFootprint().GetReference()
            print(f"  {ref_}: {d0:.2f} mm / {n0} vias, {'link first, ' if two else ''}{rad} mm / {it_} it, {len(rip)} nets pulled;",(msg[-1] if msg else r_.stderr[-200:]),"->",f"{d1:.2f} mm / {n1} vias,","kept" if keep_ else f"not kept{' (longer: '+','.join(worse)+')' if m and m.group(1)==m.group(2) and m.group(3)=='0' and worse else ''}")
            if keep_: fixed_=True; break
            for q in gone_l+gone: mk(*q)
            b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    if not fixed_: break
board_save()
# DRC clean-up: a dangling stub is deleted; at a crossing / clearance / short the nets with copper within a radius are
# pulled up and rerouted (route.cpp repair mode, no links; everything else is a wall). Kept only if all route clean.
BADV={"tracks_crossing","clearance","shorting_items","track_dangling","hole_to_hole"}
def drc_bad():
    with tempfile.TemporaryDirectory() as d:
        f=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--format","json","-o",str(f),str(PCB)],check=True,capture_output=True)
        return [v for v in json.loads(f.read_text())["violations"] if v["type"] in BADV]
seen=set(); stuck=set(); at_=lambda v:(round(v["items"][0]["pos"]["x"]-OFF[0],1),round(v["items"][0]["pos"]["y"]-OFF[1],1))
for rnd in range(30):
    bad_=drc_bad(); todo_=[v for v in bad_ if at_(v) not in stuck]
    if not todo_: break
    tu={t_.m_Uuid.AsString():t_ for t_ in b.GetTracks()}; v=todo_[0]
    if v["type"]=="track_dangling":
        for i in v["items"]:
            if i["uuid"] in tu: b.Remove(tu[i["uuid"]])
        print("  removed a dangling stub at",v["items"][0]["pos"]); board_save(); continue
    if v["type"]=="hole_to_hole":                                              # two vias of one net side by side: keep one, join the other's spot to it on both layers
        vv=[tu[i["uuid"]] for i in v["items"] if i["uuid"] in tu and tu[i["uuid"]].Type()==pcbnew.PCB_VIA_T]
        if len(vv)==2 and vv[0].GetNetname()==vv[1].GetNetname():
            a_,d_=vv[0].GetPosition(),vv[1].GetPosition(); n_=vv[1].GetNetname(); b.Remove(vv[1])
            for L in LY: k=pcbnew.PCB_TRACK(b); k.SetStart(d_); k.SetEnd(a_); k.SetLayer(L); k.SetWidth(mm(.25)); k.SetNet(nets[n_]); b.Add(k)
            b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); board_save(); print("  merged two vias at",v["items"][0]["pos"]); continue
        print("  could not clear",v["type"],"at",at_(v)); stuck.add(at_(v)); continue
    px,py=v["items"][0]["pos"]["x"]-OFF[0],v["items"][0]["pos"]["y"]-OFF[1]
    own_={tu[i["uuid"]].GetNetname() for i in v["items"] if i["uuid"] in tu}
    done_=False
    own_l=sorted(n_ for n_ in own_ if n_ not in NORIP and n_ in idx)
    for rad,it_,hold in [(r_,i_,None) for i_ in ("60","150") for r_ in (1.0,2.0,3.5,5.0)]+([(r_,"150",h_) for h_ in own_l for r_ in (2.0,3.5,5.0)] if len(own_l)>1 else []):   # a tight spot may need more negotiation rounds, or one of the two nets held where it is
        if (round(px,1),round(py,1),rad,it_,hold) in seen: continue
        seen.add((round(px,1),round(py,1),rad,it_,hold))
        rip=set(n_ for n_ in own_l if n_!=hold)
        for t_ in b.GetTracks():
            n_=t_.GetNetname(); q=T_(t_)
            if n_ not in NORIP and n_ in idx and segd(q[2:4],q[4:6],(px,py),(px,py))<rad and n_!=hold: rip.add(n_)
        len0={n_:nlen(n_) for n_ in rip}
        gone=[T_(t_) for t_ in b.GetTracks() if t_.GetNetname() in rip]
        for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
        fx=[f"{idx[q[0]]} {q[1]} {q[2]:.3f} {q[3]:.3f} {q[4]:.3f} {q[5]:.3f} {q[6]:.3f}" for q in map(T_,b.GetTracks()) if q[0] in idx]
        (tmp/"rin.txt").write_text("\n".join(o+[str(len(fx))]+fx+["0",str(len(rip))]+[str(idx[n_]) for n_ in sorted(rip)]))
        r_=subprocess.run([str(exe),str(tmp/"rin.txt"),str(tmp/"rout.txt")],text=True,capture_output=True,env={**os.environ,"ITER":it_})
        msg=[l for l in r_.stderr.splitlines() if l.startswith("repair:")]; print(f"  {v['type']} at ({px:.1f},{py:.1f}): {rad} mm{', '+base(hold)+' held' if hold else ''}, {len(rip)} nets pulled;",msg[-1] if msg else r_.stderr[-300:])
        m=re.search(r"repair: (\d+) of (\d+) nets routed .* clashing after clean-up (\d+)",msg[-1] if msg else "")
        if m and m.group(1)==m.group(2) and m.group(3)=="0":
            add_route(tmp/"rout.txt"); b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); board_save()
            over_=[n_ for n_ in rip if SENS(n_) and nlen(n_)>slim(n_)>=len0[n_]]   # a sensitive net must not come back over its limit
            if over_: print("    sensitive net now too long:",[base(n_) for n_ in over_])
            elif len(drc_bad())<len(bad_): done_=True; break
            for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
        for q in gone: mk(*q)
        b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); board_save()
    if not done_: print("  could not clear",v["type"],"at",at_(v)); stuck.add(at_(v))
print("DRC copper findings left:",len(drc_bad()))
# the repairs above can cut a piece off the AGND pour: stitch and join again
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
for _ in range(3):
    a_,r2=stitch()
    if not a_: break
    b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
if len(clusters())>1: tried.clear(); agnd_join()
print("AGND clusters left after the repairs:",len(clusters())); board_save()
# ---- project rules (kept in the .kicad_pro so KiCad and kicad-cli use the same numbers; as 206) ----
if PCB==ROOT/"kicad/292.kicad_pcb":
    pro=ROOT/"kicad/292.kicad_pro"; d=json.loads(pro.read_text())
    bs=d.setdefault("board",{}).setdefault("design_settings",{})
    bs.setdefault("rules",{}).update({"min_clearance":.2,"min_track_width":.2,"min_via_diameter":.6,"min_through_hole_diameter":.3,"min_copper_edge_clearance":.5,"min_hole_clearance":.25,"min_hole_to_hole":.25,"min_via_annular_width":.13})
    c={"clearance":.2,"track_width":.25,"via_diameter":.6,"via_drill":.3,"diff_pair_gap":.25,"diff_pair_width":.2,"microvia_diameter":.3,"microvia_drill":.1,"wire_width":6,"bus_width":12,"line_style":0,"pcb_color":"rgba(0, 0, 0, 0.000)","schematic_color":"rgba(0, 0, 0, 0.000)"}
    d["net_settings"]={"classes":[{**c,"name":"Default","priority":2147483647},{**c,"name":"Power","track_width":.6,"priority":0}],"meta":{"version":4},"net_colors":None,"netclass_assignments":None,"netclass_patterns":[{"netclass":"Power","pattern":p_} for n in sorted(WIDE) for p_ in (n,"/"+n)]}   # nets are "/V+" etc. (L-15)
    pro.write_text(json.dumps(d,indent=2)+"\n")
# starved thermals (KiCad default: >= 2 spokes): turn the spokes 45 deg, then make the pad solid (as 206)
fix=[]
for k in range(3):
    with tempfile.TemporaryDirectory() as d:
        f=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--format","json","-o",str(f),str(PCB)],check=True,capture_output=True)
        st=[i["uuid"] for v in json.loads(f.read_text())["violations"] if v["type"]=="starved_thermal" for i in v["items"] if "pad" in i["description"].lower()]
    pu={q.m_Uuid.AsString():(r_,q) for r_,fp in FP.items() for q in fp.Pads()}; st=[pu[u] for u in st if u in pu]
    if not st: break
    for r_,q in st:
        if k==0: q.SetThermalSpokeAngleDegrees(0 if abs(q.GetThermalSpokeAngleDegrees()-45)<1 else 45)
        else: q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        fix.append((r_,q.GetNumber(),"spokes turned 45 deg" if k==0 else "solid"))
    b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); board_save()
print("thermal fixes:",fix or "none")
subprocess.run([sys.executable,str(ROOT/"tools/gen_silk.py"),str(PCB)],check=True)        # silkscreen: references beside the parts, names, title
