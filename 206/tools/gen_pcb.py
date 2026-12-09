"""Build kicad/206.kicad_pcb from the schematic netlist: place (this file), route (tools/route.cpp), pour.
Run with KiCad's own python3. Coordinates below are panel mm (origin panel top-left, seen from the FRONT), so they match gen_panel.py.
Panel parts are on F.Cu (faces the panel); everything else is on B.Cu. Refuses to overwrite a board edited by hand (use --force)."""
import hashlib, json, math, pathlib, re, subprocess, sys, tempfile
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB=ROOT/"kicad/206.kicad_pcb"; STAMP=ROOT/"kicad/.206_pcb.sha256"; FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
if PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit("206.kicad_pcb was edited after generation; not overwriting (--force to override)")
OFF=(50.0,30.0)                                             # panel (0,0) on the KiCad sheet
mm=pcbnew.FromMM
def V(x,y): return pcbnew.VECTOR2I(mm(x+OFF[0]),mm(y+OFF[1]))
g={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(W,H=|CH=|Y_OUT|BOARD=|TRIM=|HDR=)",line): exec(line,g)
CH,OX,W=g["CH"],g["OX"],g["W"]; YO,YF,YP,YM,YI=(g[k] for k in("Y_OUT","Y_FAD","Y_PRG","Y_MON","Y_IN"))
X0,X1,Y0,Y1=0.45,80.45,*g["BOARD"]
# ---- placement: ref -> (x,y,angle seen from front,side) ; anchor = courtyard centre unless listed in PIN ----
P={}; CX=W/2
for i,x in enumerate(OX): P[f"J{7+i}"]=(x,YO)
for i,x in enumerate(CH):
    n=i+1; s=-1 if i<3 else 1
    P[f"RV{20+n}"]=(x,YF); P[f"SWP{n}"]=(x,YP); P[f"SWM{n}"]=(x,YM); P[f"J{n}"]=(x,YI)
    P[f"C{n}"]=(x+s*5.75,99.3,90); P[f"R{6+n}"]=(x+s*2.75,95.4,90)
    P[f"R{12+n if n<4 else 14+n}"]=(x+s*3.6,86.7,90)
    P[f"R{n}"]=(34.95+2.2*i,57.3,90)                        # 68k at U1D; MS1..6 enter from below
U=(CX,46.0)
P.update({"U1":(*U,90),"C13":(CX,40.2,90),"R16":(38.25,40.2,90),"R17":(42.65,40.2,90),"R27":(36.05,40.2,90),"R34":(44.85,40.2,90),"C7":(33.85,40.2,90),"C9":(47.05,40.2,90),
 "C14":(CX,51.6,90),"R39":(38.25,51.6,90),"R31":(42.65,51.6,90),"R36":(36.05,51.6,90),"C10":(33.85,51.6,90),"R30":(44.85,51.6,90),"C8":(47.05,51.6,90),
 "R29":(33.4,46,90),"R33":(47.5,46,90),"R28":(33.4,34.6,90),"R35":(47.5,34.6,90),"R32":(50.1,46,90),
 "J14":(CX,65.3,0),"R41":(35.2,61.4,0),"R38":(35.6,65.6,0),"R37":(35.6,68.6,0),
 "J13":(CX,96.0,180),"C11":(35.9,73.95,0),"C12":(45.0,73.95,0),"R42":(30.6,73.4,90),"R43":(50.3,73.4,90),"D1":(33.3,79.6,90),"D2":(47.6,79.6,90),"R40":(43.4,81.2,0),
 "TP1":(33.3,69.4),"TP2":(47.6,69.4),"TP3":(CX,35.4),"TP4":(CX,79.6),"TP5":(30.6,40.2),"TP6":(50.3,40.2),"TP7":(50.3,51.6),"TP8":(30.6,51.6)})
P["TP1"]=(28.0,70.4); P["TP2"]=(52.9,70.4)
FRONT={"J15"}                                               # panel-light header: on the front, mates the socket on the panel back
P["J15"]=(g["HDR"][0]+1.27,g["HDR"][1]+1.27,0)              # 2x2: courtyard centre; pin 1 (V-) at HDR, pin 3 (V+) 2.54 below, pins 2/4 (NC) to the right
ANCH={"J":(0,6.48,180),"RV":(29.25,1.75,90),"SW":(0,0,180)}  # footprint point on the panel centre, angle
# ---- netlist ----
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/206.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    import xml.etree.ElementTree as ET; T=ET.parse(f)

b=pcbnew.CreateEmptyBoard(); ds=b.GetDesignSettings(); ds.SetCopperLayerCount(2); ds.SetBoardThickness(mm(1.6))
nets={}; pin={}
for n in T.iter("net"):
    ni=pcbnew.NETINFO_ITEM(b,n.get("name")); b.Add(ni); nets[n.get("name")]=ni
    for k in n.iter("node"): pin[(k.get("ref"),k.get("pin"))]=ni
def load(lib,name): 
    p=str(ROOT/f"kicad/{lib}.pretty") if lib=="206" else f"{FPL}/{lib}.pretty"; fp=pcbnew.FootprintLoad(p,name); fp.SetFPID(pcbnew.LIB_ID(lib,name)); return fp
# vendor STEP model of the fader in kicad/206.3dshapes (Y-up file; offset/rotation fitted so the pins land in the pads). KiCad's own library has none.
# The jack comes from the series table (series/models3d.py, 2026-12-09): the maker's model in 206.3dshapes has its pins 0.87 mm off the
# datasheet, so placed by the pins (the old offset 7.35) its thread sat 0.87 mm off the panel hole; the series copy has the pins fixed.
sys.path.insert(0,str(ROOT.parent/"series")); import models3d
M3D={"Potentiometer_Bourns_PTA4543_Single_Slide":("PTA4543-2015CPB503.step",(29.25,-1.75,0),(-90,0,0))}
FP={}
for c in T.iter("comp"):
    ref=c.get("ref"); fp=load(*c.find("footprint").text.split(":")); fp.SetReference(ref); fp.SetValue(c.find("value").text)
    models3d.attach(fp)
    if str(fp.GetFPID().GetLibItemName()) in M3D:
        f_,o_,r_=M3D[str(fp.GetFPID().GetLibItemName())]; fp.Models().clear(); m=pcbnew.FP_3DMODEL(); m.m_Filename="${KIPRJMOD}/206.3dshapes/"+f_; m.m_Offset=pcbnew.VECTOR3D(*o_); m.m_Rotation=pcbnew.VECTOR3D(*r_); fp.Models().append(m)
    for q in c.iter("field"):
        if q.get("name") not in("Footprint","Datasheet","Description","Reference","Value"): fp.SetField(q.get("name"),q.text or ""); fp.GetField(q.get("name")).SetVisible(False)
    for k in("Datasheet","Description"):
        e=c.find(k.lower()); fp.SetField(k,(e.text or "") if e is not None else ""); fp.GetField(k).SetVisible(False)
    sp=c.find("sheetpath").get("tstamps"); fp.SetPath(pcbnew.KIID_PATH(sp+c.find("tstamps").text))
    b.Add(fp); FP[ref]=fp
    for p in fp.Pads():
        ni=pin.get((ref,p.GetNumber()))
        if ni: p.SetNet(ni)
    k="J" if re.fullmatch(r"J([1-9]|1[0-2])",ref) else "RV" if ref[:2]=="RV" else "SW" if ref[:2]=="SW" else None
    x,y,*a=P[ref]
    if ref in FRONT:
        fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(a[0]); cc=fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter(); fp.Move(V(x,y)-cc)
    elif k:
        ax,ay,r=ANCH[k]; fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0); fp.Move(pcbnew.VECTOR2I(mm(x-ax),mm(y-ay))); fp.Rotate(V(x,y),pcbnew.EDA_ANGLE(r,pcbnew.DEGREES_T))
    else:
        fp.SetPosition(V(0,0)); fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT); fp.SetOrientationDegrees((a[0] if a else 0))
        bb=fp.GetCourtyard(pcbnew.B_CrtYd).BBox(); cc=bb.GetCenter(); fp.Move(V(x,y)-cc)
def padpos(r,n): 
    q=FP[r].FindPadByNumber(n).GetPosition(); return pcbnew.ToMM(q.x)-OFF[0],pcbnew.ToMM(q.y)-OFF[1]
def padxy(q): return pcbnew.ToMM(q.GetPosition().x)-OFF[0],pcbnew.ToMM(q.GetPosition().y)-OFF[1]
def turn(r):
    fp=FP[r]; cc=fp.GetCourtyard(pcbnew.B_CrtYd).BBox().GetCenter(); fp.Rotate(cc,pcbnew.EDA_ANGLE(180,pcbnew.DEGREES_T))
# orientation intent (seen from front)
if padpos("U1","1")[1]>U[1] or padpos("U1","1")[0]>U[0]: turn("U1")
assert padpos("U1","1")[0]<U[0] and padpos("U1","1")[1]<U[1] and padpos("U1","7")[0]>U[0] and padpos("U1","14")[0]<U[0], "U1 orientation"
if padpos("J13","1")[1]<P["J13"][1]: turn("J13")            # red stripe / -12 V end faces down
hx,hy=g["HDR"]; assert all(math.dist(padpos("J15",n),q)<.01 for n,q in(("1",(hx,hy)),("2",(hx+2.54,hy)),("3",(hx,hy+2.54)),("4",(hx+2.54,hy+2.54)))), "J15 position"
# two-pad parts: flip by 180 deg when that shortens the ratsnest
two=[r for r in P if FP[r].GetPadCount()==2 and not r.startswith("TP") and r not in FRONT]
def wl():
    t=0
    for n,ni in nets.items():
        if n in("AGND",): continue
        pts=[p.GetPosition() for fp in FP.values() for p in fp.Pads() if p.GetNetCode()==ni.GetNetCode()]
        if len(pts)>1:
            q=[(a.x/1e6,a.y/1e6) for a in pts]; done=[q.pop()]
            while q:
                d,i=min((min(math.dist(a,c) for c in done),i) for i,a in enumerate(q)); t+=d; done.append(q.pop(i))
    return t
best=wl()
for _ in range(2):
    for r in two:
        if r in("C1","C2","C3","C4","C5","C6"): continue
        turn(r); w=wl()
        if w<best-1e-6: best=w
        else: turn(r)
for n in range(1,7):
    if padpos(f"C{n}","1")[1]<padpos(f"C{n}","2")[1]: turn(f"C{n}")   # IN pad down, AC pad up
if padpos("R40","2")[0]>padpos("R40","1")[0]: turn("R40")      # PGND pad inside the PGND pour, AGND pad outside
for p in FP["R40"].Pads(): p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)   # the only AGND-PGND joint: solid, no spokes
for r in("C13","C14"):
    v=FP[r].FindPadByNumber("1" if r=="C13" else "2"); 
    if abs(padpos(r,v.GetNumber())[1]-U[1])>abs(P[r][1]-U[1]): turn(r)
print("ratsnest mm (no AGND)",round(best,1))
# ---- outline (no mounting holes: the board hangs from the panel by the jack and toggle nuts) ----
def seg(x1,y1,x2,y2):
    s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(x1,y1)); s.SetEnd(V(x2,y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
r=1.0
for a in((X0+r,Y0,X1-r,Y0),(X1,Y0+r,X1,Y1-r),(X1-r,Y1,X0+r,Y1),(X0,Y1-r,X0,Y0+r)): seg(*a)
for cx,cy,sx,sy in((X0+r,Y0+r,X0,Y0+r),(X1-r,Y0+r,X1-r,Y0),(X1-r,Y1-r,X1,Y1-r),(X0+r,Y1-r,X0+r,Y1)):
    s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_ARC); s.SetCenter(V(cx,cy)); s.SetStart(V(sx,sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90,pcbnew.DEGREES_T)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
H=[]
for i,(x,y) in enumerate(sorted(g["TRIM"])):
    fp=load("MountingHole","MountingHole_2.2mm_M2"); fp.SetReference(f"H{i+1}"); fp.SetPosition(V(x,y)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    fp.SetAttributes(pcbnew.FP_BOARD_ONLY|pcbnew.FP_EXCLUDE_FROM_BOM|pcbnew.FP_EXCLUDE_FROM_POS_FILES); b.Add(fp); H.append((x,y))
    z=pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls=pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls); z.SetZoneName(f"screw{i+1}")
    o=z.Outline(); o.NewOutline()
    for k in range(32): q=V(x+2.3*math.cos(k*math.pi/16),y+2.3*math.sin(k*math.pi/16)); o.Append(q.x,q.y)
    b.Add(z)
# ---- rules ----
ds.m_MinClearance=mm(.2); ds.m_TrackMinWidth=mm(.2); ds.m_ViasMinSize=mm(.6); ds.m_MinThroughDrill=mm(.3); ds.m_CopperEdgeClearance=mm(.5); ds.m_HoleClearance=mm(.25); ds.m_HoleToHoleMin=mm(.25); ds.m_ViasMinAnnularWidth=mm(.13)
nc=ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(.2)); nc.SetTrackWidth(mm(.25)); nc.SetViaDiameter(mm(.6)); nc.SetViaDrill(mm(.3))
WIDE={n:.6 for n in("+12V","-12V","/P12F","/N12F","/V+","/V-","PGND")}
# ---- dump for router ----
J={"x0":X0,"y0":Y0,"x1":X1,"y1":Y1,"holes":H,"pads":[],"nets":[n for n in nets],"wide":WIDE,
   "quiet":[n for n in nets if re.fullmatch(r"Net-\(SWM\d-A\)|/MONSUM|/SUM[ABC]",n)],"loud":[n for n in nets if re.fullmatch(r"/AC\d|/IN\d|Net-\(SWP\d-B\)|Net-\(R(1[3-58-9]|20)-Pad2\)|/O[ABCD]|/OUT\w+",n)],
   "hard":[n for n in nets if re.fullmatch(r"Net-\(SWM\d-A\)",n)]}
for r_,fp in FP.items():
    for p in fp.Pads():
        q=p.GetPosition(); bb=p.GetBoundingBox(); th=p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH
        J["pads"].append({"ref":r_,"num":p.GetNumber(),"net":p.GetNetname(),"x":pcbnew.ToMM(q.x)-OFF[0],"y":pcbnew.ToMM(q.y)-OFF[1],"w":pcbnew.ToMM(bb.GetWidth()),"h":pcbnew.ToMM(bb.GetHeight()),
          "round":p.GetShape()==pcbnew.PAD_SHAPE_CIRCLE,"f":1 if th else 2 if r_ in FRONT else 0,"b":True})

def silk():
    """reference text: first free spot around each part; back parts on B.SilkS, panel parts on F.SilkS"""
    boxes={pcbnew.F_SilkS:[],pcbnew.B_SilkS:[]}; sz=.8
    def R(bb,m=0): return [pcbnew.ToMM(bb.GetLeft())-m,pcbnew.ToMM(bb.GetTop())-m,pcbnew.ToMM(bb.GetRight())+m,pcbnew.ToMM(bb.GetBottom())+m]
    hit=lambda a,c:a[0]<c[2] and c[0]<a[2] and a[1]<c[3] and c[1]<a[3]
    for fp in b.GetFootprints():
        for p in fp.Pads():
            for l,cu in((pcbnew.F_SilkS,pcbnew.F_Cu),(pcbnew.B_SilkS,pcbnew.B_Cu)):
                if p.IsOnLayer(cu) or p.GetDrillSize().x: boxes[l].append(R(p.GetBoundingBox(),.18))
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() in boxes and isinstance(g,pcbnew.PCB_SHAPE):
                big=g.GetShape()==pcbnew.SHAPE_T_RECT or g.GetShape()==pcbnew.SHAPE_T_CIRCLE; bb=R(g.GetBoundingBox(),.08)
                if big:
                    w=.2; boxes[g.GetLayer()]+= [[bb[0],bb[1],bb[2],bb[1]+w],[bb[0],bb[3]-w,bb[2],bb[3]],[bb[0],bb[1],bb[0]+w,bb[3]],[bb[2]-w,bb[1],bb[2],bb[3]]]
                else: boxes[g.GetLayer()].append(bb)
    ex=[X0+OFF[0]+.6,Y0+OFF[1]+.6,X1+OFF[0]-.6,Y1+OFF[1]-.6]
    def free(l,bb): return bb[0]>ex[0] and bb[1]>ex[1] and bb[2]<ex[2] and bb[3]<ex[3] and not any(hit(bb,c) for c in boxes[l])
    def label(s,x,y,l,size=.9,rot=0):
        t=pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(V(x,y)); t.SetLayer(l); t.SetTextSize(pcbnew.VECTOR2I(mm(size),mm(size))); t.SetTextThickness(mm(.15)); t.SetTextAngleDegrees(rot); t.SetMirrored(l==pcbnew.B_SilkS); b.Add(t)
        bb=R(t.GetBoundingBox(),.05); 
        if not free(l,bb): print("label collides:",s)
        boxes[l].append(bb)
    B=pcbnew.B_SilkS
    for s,x,y,*z in LABELS: label(s,x,y,B,*z)
    crt=[R(f.GetCourtyard(pcbnew.B_CrtYd).BBox(),-.05) for f in FP.values() if f.IsFlipped()]
    def spot(t,l,c,hw,hh,strict,lim=None):
        """nearest free position around c; strict = also off every back-part courtyard (text stays visible after assembly)"""
        best=None; lim=lim or (1.6 if not strict else 2.6); n=int(lim/.25)+12
        for ang in(0,90):
            t.SetTextAngle(pcbnew.EDA_ANGLE(ang,pcbnew.DEGREES_T))
            for i in range(-n,n+1):
                for j in range(-n,n+1):
                    dx,dy=i*.25,j*.25
                    if abs(dx)>pcbnew.ToMM(hw)+lim or abs(dy)>pcbnew.ToMM(hh)+lim: continue
                    d=math.hypot(dx,dy)+(.8 if ang else 0)
                    if best and d>=best[0]: continue
                    t.SetPosition(pcbnew.VECTOR2I(int(c.x+mm(dx)),int(c.y+mm(dy)))); bb=R(t.GetBoundingBox(),0)
                    if free(l,bb) and not(strict and l==B and any(hit(bb,q) for q in crt)): best=(d,ang,t.GetPosition())
        if best: t.SetTextAngle(pcbnew.EDA_ANGLE(best[1],pcbnew.DEGREES_T)); t.SetPosition(best[2]); boxes[l].append(R(t.GetBoundingBox(),.05))
        return best is not None
    def nearer(t,own):
        """True when the label's centre is closer to another back part's courtyard than to its own"""
        q=t.GetBoundingBox().GetCenter(); x,y=pcbnew.ToMM(q.x),pcbnew.ToMM(q.y)
        def d(f):
            r=R(f.GetCourtyard(pcbnew.B_CrtYd).BBox()); return math.hypot(max(r[0]-x,0,x-r[2]),max(r[1]-y,0,y-r[3]))
        return any(d(f)<d(own) for f in FP.values() if f.IsFlipped() and f is not own)
    PRE={f"R{n}" for n in range(1,7)}                     # the 68k row at U1D: one group label "R1-R6" under it (LABELS), no label each (2026-12-06, Gemini m4)
    miss=[]; small=[]; under=[]
    for fp in sorted(FP.values(),key=lambda f:(f.GetReference() not in("R31","R39","C14"),-f.GetPadCount())):   # R31/R39 sit in the densest row: label them first
        t=fp.Reference(); l=B if fp.IsFlipped() else pcbnew.F_SilkS; t.SetLayer(l); t.SetTextThickness(mm(.12)); t.SetKeepUpright(True); fp.Value().SetVisible(False)
        if fp.GetReference() in PRE: t.SetVisible(False); continue
        cc=fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox(); c=cc.GetCenter(); hw,hh=cc.GetWidth()/2,cc.GetHeight()/2
        for size,strict,lim in((sz,True,2.6),(sz,True,4.5),(sz,False,1.6)):   # KiCad's default minimum text height is 0.8 mm
            t.SetTextSize(pcbnew.VECTOR2I(mm(size),mm(size))); t.SetTextThickness(mm(.12 if size>.7 else .1))
            if spot(t,l,c,hw,hh,strict or l!=B,lim):
                if lim>3 and l==B and nearer(t,fp): boxes[l].pop(); continue     # a far label must not read as another part's (R3 sat by R38: Gemini m4)
                if lim>3: small.append(fp.GetReference())
                if not strict and l==B: under.append(fp.GetReference())
                break
        else: t.SetVisible(False); miss.append(fp.GetReference())
    for r_ in sorted(x for x in FP if x.startswith("TP")):        # test-point net names beside the TP reference
        fp=FP[r_]; t=pcbnew.PCB_TEXT(b); t.SetText(fp.Pads()[0].GetNetname().lstrip("/").replace("PGND","PGND").replace("AGND","GND")); t.SetLayer(B); t.SetMirrored(True)
        t.SetTextSize(pcbnew.VECTOR2I(mm(.8),mm(.8))); t.SetTextThickness(mm(.12)); b.Add(t); cc=fp.GetCourtyard(pcbnew.B_CrtYd).BBox()
        if not spot(t,B,cc.GetCenter(),cc.GetWidth()/2,cc.GetHeight()/2,True): miss.append(r_+" name")
    print("silk: far from its part",small or "none","| under a part body",under or "none")
    print("no room for silk reference:",miss or "none")
LABELS=[("206 DUAL MIXER",CX,112.4,.8),("rev C",CX,114.5,.8),("+12V",CX,84.35,.8),("-12V  RED STRIPE",CX,108.4,.8)]+[(s,45.2,y,.8) for s,y in(("MON L",69.1),("GND",66.6),("MON R",64.0),("LOW Z",61.5))]+[("R1-R6",31.5,57.3,.8)]   # left of the 68k row, which runs R1 to R6 left to right
def board_save():
    pcbnew.SaveBoard(str(PCB),b); STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
if "--place-only" in sys.argv: board_save(); sys.exit()
tmp=pathlib.Path(tempfile.mkdtemp()); exe=tmp/"route"
sdk=subprocess.run(["xcrun","--show-sdk-path"],text=True,capture_output=True).stdout.strip()
subprocess.run(["clang++","-O2","-std=c++17","-isysroot",sdk,f"-I{sdk}/usr/include/c++/v1","-o",str(exe),str(ROOT/"tools/route.cpp")],check=True)
N=J["nets"]; idx={n:i for i,n in enumerate(N)}; skip=lambda n:n.startswith("unconnected-")
kz=[(x,y,2.3) for x,y in H]+[(x,YO,1.55) for x in OX]+[(x,YI,1.55) for x in CH]   # screw heads, jack centre keepouts
o=[f"{X0} {Y0} {X1} {Y1}",str(len(kz))]+[f"{x} {y} {r}" for x,y,r in kz]+[str(len(N))]
SUMN=[n for n in N if re.fullmatch(r"/SUM[ABC]|/MONSUM",n)]   # hard 2: summing-node copper and vias >= 0.6 mm from supply pads (2026-12-06, Gemini M7)
o+= [f"{int(n in WIDE)} {1 if n in J['quiet'] else 2 if n in J['loud'] else 0} {2 if skip(n) else 1 if n=='AGND' else 0} {1 if n in J['hard'] else 2 if n in SUMN else 0}" for n in N]
o+= [str(len(J["pads"]))]+[f"{idx.get(p['net'],-1)} {p['x']:.4f} {p['y']:.4f} {p['w']:.4f} {p['h']:.4f} {int(p['round'])} {int(p['f'])}" for p in J["pads"]]
fr=[(x-4.7,YF-30,x+4.7,YF+30) for x in CH]+[(x-2.6,y-4.1,x+2.6,y+4.1) for x in CH for y in(YP,YM)]      # metal bodies on the front
o+= [str(len(fr))]+[" ".join(f"{v:.3f}" for v in a) for a in fr]
PZ=(37.9,71,43,103); o+= [" ".join(map(str,PZ))]
KM=1.0                                                       # metal bodies: no signal copper on F and no signal via within 1 mm
ST=[(30,53.6,51,56.0)]                                       # F strip kept for AGND: joins the left and right ground halves above J14
CB=[(x-1.75-.2,95.7-.2,x+1.75+.2,102.9+.2) for x in (P[f"C{n}"][0] for n in range(1,7))]   # film-cap bodies: no MS track under them
QK=0.8                                                       # MS copper >= 0.8 mm from loud and supply pads
pi={(p["ref"],p["num"]):i for i,p in enumerate(J["pads"])}
LT=[(idx["/V+"],pi[("U1","4")],pi[("C13","1")])]     # V+ reaches C13 before U1 pin 4 (C14 is boxed in by pads; V- keeps the plain route)
LT+= [(idx["/V+"],pi[("J15","3")],pi[("C11","1")]),(idx["/V-"],pi[("J15","1")],pi[("C12","2")])]   # slot-light feed: its own branch from the bulk caps (2026-12-06, Gemini M2), not in series with U1
o+= [str(KM),str(len(ST))]+[" ".join(map(str,a)) for a in ST]+[str(len(CB))]+[" ".join(f"{v:.3f}" for v in a) for a in CB]+[str(QK),str(len(LT))]+[" ".join(map(str,t)) for t in LT]
import os
AG=float(os.environ.get("AG","0.9")); SG=float(os.environ.get("SG","0.6")); PW=float(os.environ.get("PW","4"))   # keep-apart: edge gap (mm) and cost per 0.1 mm cell inside it; PW 6 -> 4 (rev C, 2x2 J15 by PROGRAM 1): 6 leaves 16 conflicts, 4 routes clean
AP=[(idx["/SUMB"],idx["/OUTALL"],1.3)]+[(idx[m],idx[n],SG) for m in os.environ.get("SUMS","/SUMA,/SUMB,/SUMC,/MONSUM").split(",") for n in("/V+","/V-") if SG>0]+[(idx[m],idx[n],AG) for m in J["hard"] for n in N if n in J["loud"] or n in WIDE]   # pairs that must not run side by side on one layer
o+= [str(len(AP))]+[f"{a} {c} {e}" for a,c,e in AP]+[str(PW)]
(tmp/"in.txt").write_text("\n".join(o)); r_=subprocess.run([str(exe),str(tmp/"in.txt"),str(tmp/"out.txt")],text=True,capture_output=True); print(r_.stderr[-1500:])
LY=(pcbnew.F_Cu,pcbnew.B_Cu)
for ln in (tmp/"out.txt").read_text().splitlines():
    q=ln.split(); ni=nets[N[int(q[1])]]
    if q[0]=="V":
        v=pcbnew.PCB_VIA(b); v.SetPosition(V(float(q[2]),float(q[3]))); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ni); b.Add(v)
    else:
        k=pcbnew.PCB_TRACK(b); k.SetStart(V(float(q[3]),float(q[4]))); k.SetEnd(V(float(q[5]),float(q[6]))); k.SetLayer(LY[int(q[2])]); k.SetWidth(mm(float(q[7]))); k.SetNet(ni); b.Add(k)
# ---- pours ----
def pour(net,layer,poly,prio):
    z=pcbnew.ZONE(b); z.SetNet(nets[net]); z.SetLayer(layer); z.SetAssignedPriority(prio); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetZoneName(f"{net}_{'F' if layer==pcbnew.F_Cu else 'B'}")
    o=z.Outline(); o.NewOutline()
    for x,y in poly: q=V(x,y); o.Append(q.x,q.y)
    b.Add(z)
for l in LY:
    e=.55; pour("AGND",l,[(X0+e,Y0+e),(X1-e,Y0+e),(X1-e,Y1-e),(X0+e,Y1-e)],0)
    pour("PGND",l,[(PZ[0],PZ[1]),(PZ[2],PZ[1]),(PZ[2],PZ[3]),(PZ[0],PZ[3])],1)
silk()
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
board_save()
# ---- project rules (kept in the .kicad_pro so KiCad and kicad-cli use the same numbers) ----
pro=ROOT/"kicad/206.kicad_pro"; d=json.loads(pro.read_text())
bs=d.setdefault("board",{}).setdefault("design_settings",{})
bs["rules"]={"min_clearance":.2,"min_track_width":.2,"min_via_diameter":.6,"min_through_hole_diameter":.3,"min_copper_edge_clearance":.5,"min_hole_clearance":.25,"min_hole_to_hole":.25,"min_via_annular_width":.13}
c={"clearance":.2,"track_width":.25,"via_diameter":.6,"via_drill":.3,"diff_pair_gap":.25,"diff_pair_width":.2,"microvia_diameter":.3,"microvia_drill":.1,"wire_width":6,"bus_width":12,"line_style":0,"pcb_color":"rgba(0, 0, 0, 0.000)","schematic_color":"rgba(0, 0, 0, 0.000)"}
d["net_settings"]={"classes":[{**c,"name":"Default","priority":2147483647},{**c,"name":"Power","track_width":.6,"priority":0}],"meta":{"version":4},"net_colors":None,"netclass_assignments":None,"netclass_patterns":[{"netclass":"Power","pattern":n} for n in WIDE]}
pro.write_text(json.dumps(d,indent=2)+"\n")
# starved thermals (KiCad default: >= 2 spokes): turn the spokes 45 deg, then make the pad solid
fix=[]
for k in range(3):
    with tempfile.TemporaryDirectory() as d:
        f=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--format","json","-o",str(f),str(PCB)],check=True,capture_output=True)
        st=[i["uuid"] for v in json.loads(f.read_text())["violations"] if v["type"]=="starved_thermal" for i in v["items"] if "pad" in i["description"]]
    pads={q.m_Uuid.AsString():(r_,q) for r_,fp in FP.items() for q in fp.Pads()}; st=[pads[u] for u in st if u in pads]
    if not st: break
    for r_,q in st:
        if k==0: q.SetThermalSpokeAngleDegrees(0 if abs(q.GetThermalSpokeAngleDegrees()-45)<1 else 45)
        else: q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        fix.append((r_,q.GetNumber(),"%.1f,%.1f"%padxy(q),"spokes turned 45 deg" if k==0 else "solid"))
    b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); board_save()
print("thermal fixes:",fix or "none")
# back AGND slivers: pour fragments under 5 mm2 that reach the front through no via and no through-hole pad add nothing but etch risk -> keep the pour out of them
agv=[v.GetPosition() for v in b.GetTracks() if v.Type()==pcbnew.PCB_VIA_T and v.GetNetname()=="AGND"]+[q.GetPosition() for f in FP.values() for q in f.Pads() if q.GetNetname()=="AGND" and q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH]
sliv=[]
for z in [z for z in b.Zones() if z.GetNetname()=="AGND" and not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.B_Cu)]:
    fp_=z.GetFilledPolysList(pcbnew.B_Cu)
    for i in range(fp_.OutlineCount()):
        o=fp_.Outline(i)
        if abs(o.Area())/1e12<5 and not any(o.PointInside(v) for v in agv):
            k=pcbnew.ZONE(b); k.SetIsRuleArea(True); k.SetDoNotAllowZoneFills(True); k.SetDoNotAllowTracks(False); k.SetDoNotAllowVias(False); k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False)
            k.SetLayer(pcbnew.B_Cu); k.SetZoneName(f"no_sliver{len(sliv)+1}"); ol=k.Outline(); ol.NewOutline()
            for j in range(o.PointCount()): ol.Append(o.CPoint(j).x,o.CPoint(j).y)
            b.Add(k); bb=o.BBox(); sliv.append((round(pcbnew.ToMM(bb.Centre().x)-OFF[0],1),round(pcbnew.ToMM(bb.Centre().y)-OFF[1],1),round(abs(o.Area())/1e12,1)))
print("back AGND slivers removed:",sliv or "none")
if sliv: b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); board_save()

