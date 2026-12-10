"""292 three-board version (panel + control board + main board), PLACEMENT stage: writes kicad/292-control.kicad_pcb and
kicad/292-main.kicad_pcb, unrouted. Run with KiCad's own python3. Both boards are 2-layer, 80.0 x 108.8 mm, same outline.

control board: the panel parts (jacks, pots, toggles, lamps) on the front at gen_panel.py's coordinates, four sockets on the back.
main board:    everything else on the back (SMD on one side; vactrols, film caps and the power header also from the back),
               four pin headers on the front that meet the sockets pin for pin.
Board-to-board connectors sit toward the corners (user, 2026-12-10): top left, top right, bottom left, and on the right edge
low down (the bottom right corner holds the power lamp); an M3 spacer hole takes the bottom right corner.

Main board: four identical channel blocks (18.0 mm pitch, A-D left to right as on the panel). One block is placed by
annealing (net half-perimeter + decoupling distance) and copied three times; shared parts (ALL sum, power entry, +5 V)
are placed by hand and legalised. Coordinates are panel mm seen from the FRONT; KiCad = panel + OFF.
The connectors are not in netlist.csv / the schematic yet (placement proposal); refs J19-J22 sockets, J23-J26 headers.
seed= (first start, default 1), starts= (default 8; the cheapest block is kept), steps= (per start, default 4000000),
outdir= (trial boards elsewhere). Also writes kicad/292-place3.json for tools/plot_place3.py. Refuses to overwrite a board edited by hand."""
import csv, hashlib, json, math, pathlib, random, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a)
OUTD=pathlib.Path(ARG["outdir"]) if "outdir" in ARG else ROOT/"kicad"
FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
PCBS={k:OUTD/f"292-{k}.kicad_pcb" for k in("control","main")}
for p in PCBS.values():
    st=p.parent/f".{p.stem}_pcb.sha256"
    if p.exists() and "--force" not in sys.argv and (not st.exists() or st.read_text()!=hashlib.sha256(p.read_bytes()).hexdigest()):
        sys.exit(f"{p.name} was edited after generation; not overwriting")
OFF=(50.0,30.0); mm=pcbnew.FromMM; mmv=pcbnew.ToMM
def V(x,y): return pcbnew.VECTOR2I(mm(x+OFF[0]),mm(y+OFF[1]))
g={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(W,H=|COL=|X_CV=|Y_OU|OUT_DX=|Y_MODE|Y_CV=|Y_KNOB=|LED_DX|BOARD=|PWR_LED=)",line): exec(line,g)
W,COL,XCV,YOU,YOL,ODX,YM,YI,YCV,YK,LDX,LDY=(g[k] for k in("W","COL","X_CV","Y_OU","Y_OL","OUT_DX","Y_MODE","Y_IN","Y_CV","Y_KNOB","LED_DX","LED_DY"))
X0,X1,Y0,Y1=0.45,80.45,*g["BOARD"]; CH="ABCD"
NET={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
pins=lambda r:dict(p.split("=") for p in NET[r]["pins"].split(";"))
def find(val,*nets):
    m=[r for r in NET if NET[r]["value"].split(" (")[0]==val and set(pins(r).values())==set(nets)]
    assert len(m)==1,(val,nets,m); return m[0]
dec=[r for r in NET if NET[r]["value"]=="100n"]            # U1..U8 in order: (V+,AGND), (AGND,V-); then the four VL caps
ten=[r for r in NET if NET[r]["value"]=="10u"]             # F7: U1..U4, V- to LGND
# ---------------- board-to-board connectors: net per pin position (panel mm), the same on both boards ----------------
# name: (centre x, centre y, rows of nets as seen from the front, top row first)
HDR={
 "TL":(7.60,16.50,[["ALLJ","OJ_A","OJ2_A","OJ_B","OJ2_B"],
                   ["AGND","CVJ_A","W_A","CVJ_B","W_B"]]),
 "TR":(74.60,16.50,[["OJ_C","OJ2_C","OJ_D","OJ2_D"],
                    ["AGND","V+","AGND","AGND"]]),
 "BL":(9.70,113.50,[["CVJ_D","LP_A","GATE_A","LPL_A","GATEL_A","LP_B"],
                    ["AGND","INJ_A","INJ_B","GATE_B","LPL_B","GATEL_B"]]),
 "R": (76.30,79.50,[["CVJ_C","AGND"],["W_C","AGND"],["W_D","VL"],["LP_C","LPL_C"],["GATE_C","GATEL_C"],
                    ["LP_D","LPL_D"],["GATE_D","GATEL_D"],["LGND","PWRL"],["INJ_C","AGND"],["INJ_D","AGND"]]),
}
HPIN={}                                                    # (x, y) -> net
for k,(cx,cy,rows) in HDR.items():
    nr,nc=len(rows),len(rows[0])
    for i,row in enumerate(rows):
        for j,n in enumerate(row): HPIN[(round(cx+(j-(nc-1)/2)*2.54,3),round(cy+(i-(nr-1)/2)*2.54,3))]=(k,n)
SPACER=(76.30,114.60)                                      # M3 spacer, bottom right corner (optional: the four connectors already hold the board)
sig=sorted({n for _,n in HPIN.values()}-{"AGND"}); print("board-to-board pins",len(HPIN),"signals",len(sig),"AGND pins",sum(1 for _,n in HPIN.values() if n=="AGND"))
# ---------------- which part goes where ----------------
PANEL={}
for k,(c,x) in enumerate(zip(CH,COL)):
    o=30*k
    PANEL[f"J{3*k+1}"]=(x,YI); PANEL[f"J{3*k+2}"]=(XCV,YCV[k]); PANEL[f"J{3*k+3}"]=(x-ODX,YOU); PANEL[f"J{15+k}"]=(x+ODX,YOL)
    PANEL[f"RV{1+o}"]=(x,YK[k]); PANEL[f"SW{k+1}"]=(x,YM)
    PANEL[find("LED",f"LPL_{c}","LGND")]=(x+LDX,YM-LDY); PANEL[find("LED",f"GATEL_{c}","LGND")]=(x+LDX,YM+LDY)
PANEL["J13"]=(XCV,YOL)
LAMP=find("PWR LED","PWRL","LGND")
ANCH={"J":(0,6.48,180),"RV":(7.5,2.5,0),"SW":(0,0,180),"D":(1.27,0,0)}
CTRL=set(PANEL)|{LAMP}; MAIN=set(NET)-CTRL
# crossing nets must all be on the connectors
cn=set(); mn=set()
for r in NET:
    for n in pins(r).values():
        if n!="NC": (cn if r in CTRL else mn).add(n)
miss=(cn&mn)-set(sig)-{"AGND"}; assert not miss,miss
assert set(sig)<=cn&mn,set(sig)-(cn&mn)
# ---------------- netlist from the schematic ----------------
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/292.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    X=ET.parse(f)
def load(lib,name):
    p=str(ROOT/f"kicad/{lib}.pretty") if lib=="292" else f"{FPL}/{lib}.pretty"; fp=pcbnew.FootprintLoad(p,name); fp.SetFPID(pcbnew.LIB_ID(lib,name)); return fp
def bbox(fp,back):
    bb=fp.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd).BBox()
    return [mmv(bb.GetLeft())-OFF[0],mmv(bb.GetTop())-OFF[1],mmv(bb.GetRight())-OFF[0],mmv(bb.GetBottom())-OFF[1]]
def padbox(p,m=0):
    bb=p.GetBoundingBox(); return [mmv(bb.GetLeft())-OFF[0]-m,mmv(bb.GetTop())-OFF[1]-m,mmv(bb.GetRight())-OFF[0]+m,mmv(bb.GetBottom())-OFF[1]+m]
hit=lambda a,c:a[0]<c[2]-1e-6 and c[0]<a[2]-1e-6 and a[1]<c[3]-1e-6 and c[1]<a[3]-1e-6
def make(refs,title):
    b=pcbnew.CreateEmptyBoard(); ds=b.GetDesignSettings(); ds.SetCopperLayerCount(2); ds.SetBoardThickness(mm(1.6))
    nets={}; pin={}
    for n in X.iter("net"):
        ni=pcbnew.NETINFO_ITEM(b,n.get("name")); b.Add(ni); nets[n.get("name").lstrip("/")]=ni
        for k in n.iter("node"): pin[(k.get("ref"),k.get("pin"))]=ni
    FP={}
    for c in X.iter("comp"):
        ref=c.get("ref")
        if ref not in refs: continue
        fp=load(*c.find("footprint").text.split(":")); fp.SetReference(ref); fp.SetValue(c.find("value").text)
        for q in c.iter("field"):
            if q.get("name") not in("Footprint","Datasheet","Description","Reference","Value"): fp.SetField(q.get("name"),q.text or ""); fp.GetField(q.get("name")).SetVisible(False)
        sp=c.find("sheetpath").get("tstamps"); fp.SetPath(pcbnew.KIID_PATH(sp+c.find("tstamps").text))
        b.Add(fp); FP[ref]=fp
        for p in fp.Pads():
            ni=pin.get((ref,p.GetNumber()))
            if ni: p.SetNet(ni)
    def seg(x1,y1,x2,y2):
        s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(x1,y1)); s.SetEnd(V(x2,y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
    def arc(cx,cy,sx,sy):
        s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_ARC); s.SetCenter(V(cx,cy)); s.SetStart(V(sx,sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90,pcbnew.DEGREES_T)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
    r=1.0
    seg(X0+r,Y0,X1-r,Y0); seg(X1,Y0+r,X1,Y1-r); seg(X1-r,Y1,X0+r,Y1); seg(X0,Y1-r,X0,Y0+r)
    arc(X0+r,Y0+r,X0,Y0+r); arc(X1-r,Y0+r,X1-r,Y0); arc(X1-r,Y1-r,X1,Y1-r); arc(X0+r,Y1-r,X0+r,Y1)
    tb=b.GetTitleBlock(); tb.SetTitle(title); tb.SetRevision("0.2 placement")
    return b,nets,FP
def connector(b,nets,FP,ref,key,socket,back):
    """2xN socket / header centred on HDR[key]; every pad takes the net of the pin position it lands on"""
    cx,cy,rows=HDR[key]; nr,nc=len(rows),len(rows[0]); n=max(nr,nc)
    lib,name=("Connector_PinSocket_2.54mm",f"PinSocket_2x{n:02d}_P2.54mm_Vertical") if socket else ("Connector_PinHeader_2.54mm",f"PinHeader_2x{n:02d}_P2.54mm_Vertical")
    fp=load(lib,name); fp.SetReference(ref); fp.SetValue(f"2x{n} socket" if socket else f"2x{n} header"); b.Add(fp)
    fp.SetPosition(V(0,0))
    if back: fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(90 if nc>nr else 0)
    xs=[mmv(p.GetPosition().x) for p in fp.Pads()]; ys=[mmv(p.GetPosition().y) for p in fp.Pads()]
    fp.Move(pcbnew.VECTOR2I(mm(cx+OFF[0]-(min(xs)+max(xs))/2),mm(cy+OFF[1]-(min(ys)+max(ys))/2)))
    for p in fp.Pads():
        k=(round(mmv(p.GetPosition().x)-OFF[0],3),round(mmv(p.GetPosition().y)-OFF[1],3))
        near=min(HPIN,key=lambda q:math.dist(q,k)); assert math.dist(near,k)<0.02 and HPIN[near][0]==key,(ref,k,near)
        p.SetNet(nets[HPIN[near][1]])
    FP[ref]=fp; return fp
def hole(b,FP,ref):
    fp=load("MountingHole","MountingHole_3.2mm_M3"); fp.SetReference(ref); fp.SetValue("M3 spacer"); fp.SetPosition(V(*SPACER)); b.Add(fp); FP[ref]=fp
def save(b,key):
    p=PCBS[key]; pcbnew.SaveBoard(str(p),b); (p.parent/f".{p.stem}_pcb.sha256").write_text(hashlib.sha256(p.read_bytes()).hexdigest()); print("wrote",p)
# =====================================================================================================================
# control board
# =====================================================================================================================
bc,netc,FC=make(CTRL,"292 QUAD LOPASS GATE  control board")
for ref,(x,y) in PANEL.items():
    fp=FC[ref]; fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
    ax,ay,r=ANCH[re.match("[A-Z]+",ref)[0]]; fp.Move(pcbnew.VECTOR2I(mm(x-ax),mm(y-ay))); fp.Rotate(V(x,y),pcbnew.EDA_ANGLE(r,pcbnew.DEGREES_T))
FC[LAMP].SetPosition(V(*g["PWR_LED"])); FC[LAMP].SetOrientationDegrees(0)
for i,k in enumerate(HDR): connector(bc,netc,FC,f"J{19+i}",k,True,True)
hole(bc,FC,"H1")
# the socket pins come through to the front: they must be clear of every front body (courtyard) and pad
errc=[]
front=[(r,bbox(FC[r],False)) for r in CTRL]
for i in range(4):
    for p in FC[f"J{19+i}"].Pads():
        q=padbox(p,.25)
        for r,c in front:
            if hit(q,c): errc.append(f"J{19+i} pin {p.GetNumber()} under {r}")
        if q[0]<X0+.5 or q[2]>X1-.5 or q[1]<Y0+.5 or q[3]>Y1-.5: errc.append(f"J{19+i} pin {p.GetNumber()} at the edge")
hq=[SPACER[0]-3.2,SPACER[1]-3.2,SPACER[0]+3.2,SPACER[1]+3.2]
errc+= [f"spacer under {r}" for r,c in front if hit(hq,c)]
print("control board: connector pins / spacer against the front parts:",errc or "clear")
save(bc,"control")
# =====================================================================================================================
# main board
# =====================================================================================================================
bm,netm,FM=make(MAIN,"292 QUAD LOPASS GATE  main board")
for i,k in enumerate(HDR): connector(bm,netm,FM,f"J{23+i}",k,False,False)
hole(bm,FM,"H1")
PTH=pcbnew.PAD_ATTRIB_PTH
def geom(ref,angles=(0,90,180,270)):
    fp=FM[ref]; vs=[]
    for a in angles:
        fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
        if not fp.IsFlipped(): fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(a); q=bbox(fp,True); cx,cy=(q[0]+q[2])/2,(q[1]+q[3])/2
        pd=[]
        for p in fp.Pads():
            pb=padbox(p); pd.append(((pb[0]+pb[2])/2-cx,(pb[1]+pb[3])/2-cy,p.GetNetname().lstrip("/"),p.GetNumber(),p.GetAttribute()==PTH,max(pb[2]-pb[0],pb[3]-pb[1])/2))
        vs.append((a,(q[2]-q[0])/2,(q[3]-q[1])/2,pd))
    return vs
def put_fp(ref,x,y,a):
    fp=FM[ref]; fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
    if not fp.IsFlipped(): fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(a); q=bbox(fp,True); fp.Move(pcbnew.VECTOR2I(mm(x-(q[0]+q[2])/2),mm(y-(q[1]+q[3])/2)))
# ---- channel template: the parts of channel A; role = a key that names the same part in every channel ----
SHARED_SUM={f"R{29+30*k}" for k in range(4)}|{"R124","R128","R126"}
def chan_parts(k):
    c=CH[k]; out={}
    for r in MAIN:
        if r in SHARED_SUM: continue
        pn=pins(r)
        if any(n.endswith("_"+c) for n in pn.values()) or NET[r]["value"]==f"X_{c}":
            key=(NET[r]["value"],) if r[0]=="U" else (NET[r]["value"].split(" (")[0].replace(f"X_{c}","X_*"),tuple(sorted((p,re.sub(f"_{c}$","_*",n)) for p,n in pn.items())))
            assert key not in out,(r,key); out[key]=r
    for tag,r in (("dec U V+",dec[2*k]),("dec U V-",dec[2*k+1]),("dec DG V+",dec[8+2*k]),("dec DG V-",dec[8+2*k+1]),("dec DG VL",dec[16+k]),("F7 10u",ten[k])): out[tag]=r
    return out
CP=[chan_parts(k) for k in range(4)]
assert all(set(CP[k])==set(CP[0]) for k in range(4)) and len(set().union(*[set(c.values()) for c in CP]))==4*len(CP[0])
ROLES=sorted(CP[0],key=str); TA=[CP[0][r] for r in ROLES]; N=len(TA); print("parts per channel block:",N)
gen=lambda n:re.sub(r"_A$","_*",n)
VAR=[[(a,hw,hh,[(dx,dy,gen(n),num,th,pr) for dx,dy,n,num,th,pr in pd]) for a,hw,hh,pd in geom(r)] for r in TA]
idx={r:i for i,r in enumerate(TA)}
# blocks: 2 x 2, each 36.0 x 41.3 mm, between the top connectors (above y 20.8) and the power band (below y 103.5); the right
# 7 mm is the lane of the right-edge connector. A square block lets the vactrol, the TL074 and the DG412 touch each other
# (as 18 mm wide strips the vactrol filled the width and split the block: NB ran 34 mm). A / B on the left (their lines are
# on the left connectors), C / D on the right.
BW,BH=36.0,41.3; BORG=[(1.25,20.8),(1.25,62.2),(37.25,20.8),(37.25,62.2)]; BY0,BY1=0.0,BH
GAP=0.5; HG=GAP/2; EDGE=0.3
def weight(n):
    if not n or n in("AGND","PGND","V+","V-") or n.startswith("unconnected") or n.startswith("SPARE"): return 0
    if n=="LGND": return 0.5
    if n=="VL": return 0.4
    if re.match(r"(NA|NB|SS|SC|SUM|INB|INC|FB7|FB8|X|T|NI9|CVC|SG|LK|C4S)_",n): return 3.0
    return 1.0
# the ALL sum sits at U4's section D (pins 12 SUMP, 13 SUMN, 14 ALLO). Every block keeps the same seven slots free beside
# those pins (phantom parts in the template): block D puts the four 33k, the gain pair and the 1k output resistor there
PH=[("R29","12"),("R59","12"),("R89","12"),("R119","12"),("R124","13"),("R128","13"),("R126","14")]
VAR+= [[(a,hw,hh,[(dx,dy,"",num,th,pr) for dx,dy,n,num,th,pr in pd]) for a,hw,hh,pd in geom(r)] for r,_ in PH]
N0=N; N=len(VAR)
netp={}
for i in range(N):
    for j,(dx,dy,n,num,th,pr) in enumerate(VAR[i][0][3]):
        if weight(n): netp.setdefault(n,[]).append((i,j))
DECL=[(idx[CP[0]["dec U V+"]],"V+",idx["U1"],"4"),(idx[CP[0]["dec U V-"]],"V-",idx["U1"],"11"),(idx[CP[0]["dec DG V+"]],"V+",idx["U5"],"13"),
      (idx[CP[0]["dec DG V-"]],"V-",idx["U5"],"4"),(idx[CP[0]["dec DG VL"]],"VL",idx["U5"],"12"),(idx[CP[0]["F7 10u"]],"V-",idx["U1"],"11")]
DECL+= [(N0+i,None,idx["U1"],pn) for i,(_,pn) in enumerate(PH)]
# high-impedance nodes: besides the half perimeter, each pad's distance to the hub pin counts (op-amp input, or the vactrol's
# LDR common), so their parts gather round that pin instead of merely fitting a small box
STAR={"SUM_*":(idx["U1"],None,"2"),"NB_*":(idx["U1"],None,"10"),"FB7_*":(idx["U1"],None,"6"),"FB8_*":(idx["U1"],None,"9"),
      "NI9_*":(idx["U1"],None,"3"),"INB_*":(idx["U1"],None,"5"),"NA_*":(idx["VC1"],None,"4")}
SW=1.5
pos=[None]*N
def rect(i,x,y,v): _,hw,hh,_=VAR[i][v]; return [x-hw-HG,y-hh-HG,x+hw+HG,y+hh+HG]
def legal(i,x,y,v,skip=()):
    q=rect(i,x,y,v)
    if q[0]+HG<EDGE or q[2]-HG>BW-EDGE or q[1]+HG<BY0+EDGE or q[3]-HG>BY1-EDGE: return False
    for j in range(N):
        if j!=i and j not in skip and pos[j] is not None and hit(q,rect(j,*pos[j])): return False
    return True
def padxy(i,net=None,num=None):
    x,y,v=pos[i]
    for dx,dy,n,nm,th,pr in VAR[i][v][3]:
        if (net is None or n==net) and (num is None or nm==num): return x+dx,y+dy
def ncost(n):
    xs=[];ys=[]
    for i,j in netp[n]:
        x,y,v=pos[i]; dx,dy=VAR[i][v][3][j][:2]; xs.append(x+dx); ys.append(y+dy)
    c=weight(n)*(max(xs)-min(xs)+max(ys)-min(ys)) if len(xs)>1 else 0
    if n in STAR:                                                        # high-impedance node: every pad close to its hub pin
        hx,hy=padxy(*STAR[n]); c+=SW*sum(math.hypot(x-hx,y-hy) for x,y in zip(xs,ys))
    return c
def sdist(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]; L2=dx*dx+dy*dy
    s=0 if L2==0 else max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L2)); return math.dist(p,(a[0]+s*dx,a[1]+s*dy))
THI=[i for i in range(N) if any(p[4] for p in VAR[i][0][3])]            # the block's through-hole parts (vactrol, film cap)
def dcost(d):
    c,n,u,pn=d; a_=padxy(c,net=n); b_=padxy(u,num=pn); e=math.dist(a_,b_)
    for i in THI:                                                        # a through-hole pad on the straight line blocks the short link
        x,y,v=pos[i]
        for dx,dy,nn,nm,th,pr in VAR[i][v][3]:
            if th and nn!=n and sdist((x+dx,y+dy),a_,b_)<pr+0.45: e+=4.0
    if c>=N0: return 3.0*e                                              # ALL-sum slot to its op-amp pin
    if TA[c] in ten: return 2.0*e+20.0*max(0.0,e-6.0)
    return 4.0*e+20.0*max(0.0,e-3.0)
byi={}; dbyi={}
for n,l in netp.items():
    for i,_ in l: byi.setdefault(i,set()).add(n)
for d in DECL:
    dbyi.setdefault(d[0],[]).append(d); dbyi.setdefault(d[2],[]).append(d)
for i in THI:
    for d in DECL: dbyi.setdefault(i,[]).append(d)
def run(seed):
    global pos
    random.seed(seed); pos=[None]*N
    # start: biggest first, scanned outward from the middle of the block
    for i in sorted(range(N),key=lambda i:-VAR[i][0][1]*VAR[i][0][2]):
        done=False
        for rr in range(0,400):
            R_=rr*.5; n_=max(1,int(2*math.pi*R_/.5))
            for k in range(n_):
                x=round((BW/2+R_*math.cos(2*math.pi*k/n_))*4)/4; y=round((BH/2+R_*math.sin(2*math.pi*k/n_))*4)/4
                if legal(i,x,y,0): pos[i]=[x,y,0]; done=True; break
            if done: break
        assert done,i
    cur={n:ncost(n) for n in netp}; dcur={d:dcost(d) for d in DECL}
    steps=int(ARG.get("steps",4000000))
    for it in range(steps):
        t=8.0*(0.02/8.0)**(it/steps); i=random.randrange(N); x,y,v=pos[i]; r_=random.random(); moved=[i]
        if r_<0.25:
            j=random.randrange(N)
            if j==i: continue
            x2,y2,v2=pos[j]
            if not (legal(i,x2,y2,v,(j,)) and legal(j,x,y,v2,(i,))): continue
            pos[i]=[x2,y2,v]; pos[j]=[x,y,v2]
            if hit(rect(i,*pos[i]),rect(j,*pos[j])): pos[i]=[x,y,v]; pos[j]=[x2,y2,v2]; continue
            moved=[i,j]; old=[(i,[x,y,v]),(j,[x2,y2,v2])]
        else:
            if r_<0.40: nv=random.randrange(4); nx,ny=x,y
            else: s_=max(.25,3.0*t/8.0*6); nx=round((x+random.gauss(0,s_))*4)/4; ny=round((y+random.gauss(0,s_))*4)/4; nv=v
            if not legal(i,nx,ny,nv): continue
            pos[i]=[nx,ny,nv]; old=[(i,[x,y,v])]
        ns=set().union(*(byi.get(m,set()) for m in moved)); dz={d for m in moved for d in dbyi.get(m,())}
        new={n:ncost(n) for n in ns}; dnew={d:dcost(d) for d in dz}
        delta=sum(new[n]-cur[n] for n in new)+sum(dnew[d]-dcur[d] for d in dnew)
        if delta<=0 or random.random()<math.exp(-delta/t): cur.update(new); dcur.update(dnew)
        else:
            for m,p in old: pos[m]=p
    return sum(cur.values())+sum(dcur.values()),[list(p) for p in pos]
best=None
for sd in range(int(ARG.get("seed",1)),int(ARG.get("seed",1))+int(ARG.get("starts",8))):
    c,ps=run(sd); print("  start",sd,"cost",round(c))
    if best is None or c<best[0]: best=(c,ps,sd)
pos=best[1]; cur={n:ncost(n) for n in netp}; dcur={d:dcost(d) for d in DECL}; print("kept start",best[2])
print("block cost after anneal",round(sum(cur.values())+sum(dcur.values())))
for d in DECL:
    c,n,u,pn=d; print("  decoupling" if c<N0 else "  ALL-sum slot",TA[c] if c<N0 else PH[c-N0][0],"->",TA[u],"pin",pn,"%.1f mm"%math.dist(padxy(c,net=n),padxy(u,num=pn)))
# ---- copy the block four times ----
placed={}                                                  # ref -> [x, y, angle, hw, hh]
for k in range(4):
    for i,role in enumerate(ROLES):
        x,y,v=pos[i]; a,hw,hh,_=VAR[i][v]; ref=CP[k][role]; put_fp(ref,BORG[k][0]+x,BORG[k][1]+y,a); placed[ref]=[BORG[k][0]+x,BORG[k][1]+y,a,hw,hh]
def upin(ref,num):
    p=[p for p in FM[ref].Pads() if p.GetNumber()==num][0].GetPosition(); return mmv(p.x)-OFF[0],mmv(p.y)-OFF[1]
SUMNET={"12":"SUMP","13":"SUMN","14":"ALLO"}
for i,(ref,pn) in enumerate(PH):                           # block D's slots take the real parts; the turn that brings the right pad to the pin
    x,y,v=pos[N0+i]; a,hw,hh,_=VAR[N0+i][v]; t=upin("U4",pn); bestd=None
    for a2 in (a,(a+180)%360):
        put_fp(ref,BORG[3][0]+x,BORG[3][1]+y,a2); q=[p for p in FM[ref].Pads() if p.GetNetname().lstrip("/")==SUMNET[pn]][0].GetPosition()
        d_=math.dist((mmv(q.x)-OFF[0],mmv(q.y)-OFF[1]),t)
        if bestd is None or d_<bestd[0]: bestd=(d_,a2)
    put_fp(ref,BORG[3][0]+x,BORG[3][1]+y,bestd[1]); placed[ref]=[BORG[3][0]+x,BORG[3][1]+y,bestd[1],hw,hh]
# ---- shared parts: target, then the nearest free spot ----
keep=[padbox(p,.45) for i in range(4) for p in FM[f"J{23+i}"].Pads()]+[[SPACER[0]-3.3,SPACER[1]-3.3,SPACER[0]+3.3,SPACER[1]+3.3]]
def free(q):
    if q[0]+HG<X0+.5 or q[2]-HG>X1-.5 or q[1]+HG<Y0+.5 or q[3]-HG>Y1-.5: return False
    q0=[q[0]+HG,q[1]+HG,q[2]-HG,q[3]-HG]
    if any(hit(q0,k_) for k_ in keep): return False
    return not any(hit(q,[x-hw-HG,y-hh-HG,x+hw+HG,y+hh+HG]) for x,y,a,hw,hh in placed.values())
def place(ref,tx,ty,angles=(0,90,180,270),first=None):
    vs=geom(ref,angles); best=None
    for a,hw,hh,_ in vs:
        for rr in range(0,160):
            R_=rr*.25
            if best and R_>=best[0]: break
            n_=max(1,int(2*math.pi*R_/.25)); ok=False
            for k in range(n_):
                x=round((tx+R_*math.cos(2*math.pi*k/n_))*4)/4; y=round((ty+R_*math.sin(2*math.pi*k/n_))*4)/4
                if free([x-hw-HG,y-hh-HG,x+hw+HG,y+hh+HG]): best=(R_,x,y,a,hw,hh); ok=True; break
            if ok: break
    assert best,ref
    put_fp(ref,*best[1:4]); placed[ref]=list(best[1:]); return best[0]
moved={}
# power entry, bottom band (y 104 .. 118.5): header, Schottky -> 2R2 -> 22u per rail, the two ground ties, +5 V
PWR=[("J14",31.0,112.8,(90,)),
     (find("B5819W","+12V","P12F"),46.0,106.3,(0,180)),(find("2R2","P12F","V+"),52.0,106.3,(0,180)),(find("22u","V+","PGND"),59.8,107.6,(0,180)),
     (find("B5819W","N12F","-12V"),46.0,115.6,(0,180)),(find("2R2","N12F","V-"),52.0,115.6,(0,180)),(find("22u","PGND","V-"),59.8,115.2,(0,180)),
     (find("0R","AGND","PGND"),65.6,107.0,(90,270)),(find("0R","LGND","PGND"),65.6,115.0,(90,270)),
     ("U9",70.0,107.4,(0,90,180,270)),(find("1u","V+","LGND"),70.0,111.6,(0,180)),(find("1u","VL","LGND"),70.0,113.7,(0,180)),(find("B5819W","VL","V+"),70.0,116.2,(0,180))]
tps=sorted((r for r in MAIN if r.startswith("TP") and not NET[r]["value"].startswith("X_")),key=lambda r:int(r[2:]))
PWR+= [(r,2.9+3.0*i,106.8,(0,)) for i,r in enumerate(tps)]
for ref,x,y,an in PWR: moved[ref]=place(ref,x,y,an)
# power lamp resistor: beside the PWRL pin of the right connector
pl=[q for q,(k,n) in HPIN.items() if n=="PWRL"][0]; moved[find("10k","V+","PWRL")]=place(find("10k","V+","PWRL"),pl[0],pl[1]+12.0)
far={r:round(d,1) for r,d in moved.items() if d>1.5}; print("shared parts moved more than 1.5 mm from their target:",far or "none")
left=MAIN-set(placed); assert not left,left
# ---- checks: every courtyard on the board, apart, clear of the connector pins ----
errm=[]
rs={r:[x-hw,y-hh,x+hw,y+hh] for r,(x,y,a,hw,hh) in placed.items()}
L=sorted(rs)
for i,a in enumerate(L):
    q=rs[a]
    if q[0]<X0+.5 or q[2]>X1-.5 or q[1]<Y0+.5 or q[3]>Y1-.5: errm.append(f"{a} at the edge")
    if any(hit(q,k_) for k_ in keep): errm.append(f"{a} on a connector pin / spacer")
    for c in L[i+1:]:
        if hit([q[0]-GAP+.01,q[1]-GAP+.01,q[2]+GAP-.01,q[3]+GAP-.01],rs[c]): errm.append(f"{a}-{c} closer than {GAP}")
print("main board placement problems:",errm or "none")
area=sum((q[2]-q[0])*(q[3]-q[1]) for q in rs.values()); print("main board: %d parts on the back, courtyards %.0f mm2 = %.0f%% of the board"%(len(rs),area,100*area/((X1-X0)*(Y1-Y0))))
save(bm,"main")
def dump(b):
    out=[]
    for f in b.GetFootprints():
        back=f.IsFlipped(); cy=f.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd); q=cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
        out.append(dict(ref=f.GetReference(),val=f.GetValue(),back=back,bb=[mmv(q.GetX())-OFF[0],mmv(q.GetY())-OFF[1],mmv(q.GetRight())-OFF[0],mmv(q.GetBottom())-OFF[1]],
            pads=[(mmv(p.GetPosition().x)-OFF[0],mmv(p.GetPosition().y)-OFF[1],mmv(p.GetSize().x),mmv(p.GetSize().y),p.GetAttribute()==PTH,p.GetNetname().lstrip("/"),p.GetNumber()) for p in f.Pads()]))
    return out
# the two boards' connectors must meet pin for pin, net for net
cp={(round(p[0],2),round(p[1],2)):p[5] for f in dump(bc) if f["val"].endswith("socket") for p in f["pads"]}
mp={(round(p[0],2),round(p[1],2)):p[5] for f in dump(bm) if f["val"].endswith("header") for p in f["pads"]}
assert cp==mp and len(cp)==len(HPIN),"connectors do not meet"; print("connectors: %d pins meet, same net on both boards"%len(cp))
(OUTD/"292-place3.json").write_text(json.dumps(dict(control=dump(bc),main=dump(bm),blocks=[[x,y,BW,BH] for x,y in BORG],hdr={k:v[:2] for k,v in HDR.items()},
    hpin=[[x,y,k,n] for (x,y),(k,n) in HPIN.items()],spacer=SPACER,outline=[X0,Y0,X1,Y1])))
sys.exit(1 if errc or errm else 0)
