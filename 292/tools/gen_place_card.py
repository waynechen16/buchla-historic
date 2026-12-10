"""292 card version (panel + control board + four identical channel cards), PLACEMENT stage: writes kicad/292-control.kicad_pcb
and kicad/292-card.kicad_pcb, unrouted. Run with KiCad's own python3. All boards 2-layer.

control board (80.0 x 108.8): panel parts (jacks, pots, toggles, lamps) on the front at gen_panel.py's coordinates. On the back
               (hand-soldered): eight 1x8 SMD sockets for the cards, power entry, +5 V, the ALL sum with its own op-amp, test points.
channel card  (39.0 x 44.0, four of them, 2 x 2 behind the control board): one channel, every part on the back; two 1x8 pin
               headers on the front, top and bottom edge, carry the 15 lines and hold the card (user, 2026-12-10).
The Eurorack power header J14 sits at the bottom left, below card B (user, 2026-12-10: reachable, not between two cards); the
only bottom spot whose pins do not come out under a front part (the IN jacks fill the rest of the bottom row). SMD sockets:
no holes; their pads and plastic body stay 0.5 mm from the front parts' solder joints, and no front pin's hole lies inside
their courtyard. All eight are the same part (user, 2026-12-10), Pin1Right (gen_kicad.py SOCK_RIGHT); with that, rows 2.0 mm
inside the card's edges, the card positions and the standoff spot were found by search (2026-12-10): card A has no slack.
The top row of cards is aligned (user, 2026-12-10); a jack pin may reach into the margin of a socket's courtyard (reviewed
DRC exclusion, user 2026-12-10: no spot avoids it with one socket part), its copper still 0.5 mm off.
Keying (user, 2026-12-10): one M3 solder-in standoff per card (user's part: body 5.5 x 11, locating pin 4 x 1.5, soldered into
the control board from the back; 292.pretty footprint; a screw from behind holds the card), away from the card's centre, so a
card turned 180 degrees does not go on. Its ring is clear of the front solder joints; its hole may lie under the edge of a front
part (the pin stays inside the board; copper ring on the back only; user, 2026-12-10: no spot clears every front part for all
four cards). The two pin rows are also half a pitch out of symmetry: turned round, every pin lands between two socket holes.
The card is channel A's parts; placed by annealing (net half-perimeter, hub distance of the high-impedance nodes, decoupling).
Coordinates are panel mm seen from the FRONT; KiCad = panel + OFF; the card's own origin is its top left corner.
Connectors, the ALL-sum op-amp U10 (+ C170 / C171) come from the schematic: sockets J19-J26 on the control board, card A's
headers J27 / J28 on the card (cards B-D are the same board). The standoffs H1-H4 and the card's hole H1 are mechanical (not in it).
seed= (first start, default 1), starts= (default 8; the cheapest card is kept), steps= (per start, default 4000000),
outdir= (trial boards elsewhere). Also writes kicad/292-place-card.json for tools/plot_place_card.py. Refuses to overwrite a board edited by hand."""
import csv, hashlib, json, math, pathlib, random, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a)
OUTD=pathlib.Path(ARG["outdir"]) if "outdir" in ARG else ROOT/"kicad"
FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
PCBS={k:OUTD/f"292-{k}.kicad_pcb" for k in("control","card")}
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
# ---------------- cards: size, where they sit on the control board, the two pin rows ----------------
CW,CHT=39.0,44.0; INS=2.0                                  # card size; pin rows this far inside the top and bottom edge
XT,XB=24.75,10.5                                            # centre x of the top / bottom row on the card
SO=(35.0,13.25)                                             # M3 standoff, card mm: off centre, so a card turned round meets no hole
CORG=[(1.2,14.25),(1.2,62.75),(40.7,14.25),(40.7,67.5)]    # card A, B (left), C, D (right): top left corner on the control board;
# top row aligned (user, 2026-12-10). Fully aligned would need B at 67.5 (the right column cannot go higher), which leaves J14 no spot
# off the cards anywhere on the board; so B stays at 62.75 above J14 and the bottom row is 4.75 mm out of line
# the lines on each row, pin 1 .. 8 = left to right seen from the front (netlist: card A's sockets J19 / J20)
ROWT,ROWB=([re.sub("_A$","",pins(r)[str(i)]) for i in range(1,9)] for r in("J19","J20"))
RAIL={"AGND","V+","V-","VL","LGND"}
CPIN=[(XT+(i-3.5)*2.54,INS,n) for i,n in enumerate(ROWT)]+[(XB+(i-3.5)*2.54,CHT-INS,n) for i,n in enumerate(ROWB)]   # card mm
cnet=lambda n,c:n if n in RAIL else f"{n}_{c}"
# ---------------- which part goes where ----------------
PANEL={}
for k,(c,x) in enumerate(zip(CH,COL)):
    o=30*k
    PANEL[f"J{3*k+1}"]=(x,YI); PANEL[f"J{3*k+2}"]=(XCV,YCV[k]); PANEL[f"J{3*k+3}"]=(x-ODX,YOU); PANEL[f"J{15+k}"]=(x+ODX,YOL)
    PANEL[f"RV{1+o}"]=(x,YK[k]); PANEL[f"SW{k+1}"]=(x,YM)
    PANEL[find("LED",f"LPL_{c}","LGND")]=(x+LDX,YM-LDY); PANEL[find("LED",f"GATEL_{c}","LGND")]=(x+LDX,YM+LDY)
PANEL["J13"]=(XCV,YOL)
LAMP=find("PWR LED","PWRL","LGND")
ANCH={"J":(0,6.48,180),"RV":(7.5,2.5,0),"SW":(0,0,180),"D":(0,0,0)}     # D: 0805 mode LED under its light pipe, centred
CTRL=set(PANEL)|{LAMP}
SOCKS={f"J{19+i}" for i in range(8)}; HDRS={f"J{27+i}" for i in range(8)}; MAIN=set(NET)-CTRL-SOCKS-HDRS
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
CARD=set(CP[0].values()); CHAN=set().union(*[set(c.values()) for c in CP]); BACK=MAIN-CHAN
an=set(); on=set()
for r in NET:
    if r in SOCKS|HDRS: continue
    for n in pins(r).values():
        if n!="NC": (an if r in CARD else on).add(n)
assert an&on=={cnet(n,"A") for n in ROWT+ROWB},sorted((an&on)^{cnet(n,"A") for n in ROWT+ROWB})
print("card: %d parts, %d lines on %d pins"%(len(CARD),len(an&on),len(CPIN)))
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
def make(refs,title,box):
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
    r=1.0; X0,Y0,X1,Y1=box
    seg(X0+r,Y0,X1-r,Y0); seg(X1,Y0+r,X1,Y1-r); seg(X1-r,Y1,X0+r,Y1); seg(X0,Y1-r,X0,Y0+r)
    arc(X0+r,Y0+r,X0,Y0+r); arc(X1-r,Y0+r,X1-r,Y0); arc(X1-r,Y1-r,X1,Y1-r); arc(X0+r,Y1-r,X0+r,Y1)
    tb=b.GetTitleBlock(); tb.SetTitle(title); tb.SetRevision("0.2 placement")
    return b,nets,FP
def save(b,key):
    p=PCBS[key]; pcbnew.SaveBoard(str(p),b); (p.parent/f".{p.stem}_pcb.sha256").write_text(hashlib.sha256(p.read_bytes()).hexdigest()); print("wrote",p)
    if "outdir" not in ARG: subprocess.run([sys.executable,"-I",str(ROOT/"tools/set_colours.py"),key],check=True)   # blue mask, white silk, OSP (as 258)
PTH=pcbnew.PAD_ATTRIB_PTH
def back(fp):
    fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
    if not fp.IsFlipped(): fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
def geom(FP,ref,angles=(0,90,180,270)):
    fp=FP[ref]; vs=[]
    for a in angles:
        back(fp); fp.SetOrientationDegrees(a); q=bbox(fp,True); cx,cy=(q[0]+q[2])/2,(q[1]+q[3])/2
        pd=[]
        for p in fp.Pads():
            pb=padbox(p); pd.append(((pb[0]+pb[2])/2-cx,(pb[1]+pb[3])/2-cy,p.GetNetname().lstrip("/"),p.GetNumber(),p.GetAttribute()==PTH,max(pb[2]-pb[0],pb[3]-pb[1])/2))
        vs.append((a,(q[2]-q[0])/2,(q[3]-q[1])/2,pd))
    return vs
def put_fp(FP,ref,x,y,a):
    fp=FP[ref]; back(fp); fp.SetOrientationDegrees(a); q=bbox(fp,True); fp.Move(pcbnew.VECTOR2I(mm(x-(q[0]+q[2])/2),mm(y-(q[1]+q[3])/2)))
def row(FP,ref,cx,cy,rownets,on_back):
    """1x8 connector lying left-right, pin centres on (cx +- ..., cy), pin 1 on the left seen from the front (front header at
    90 degrees, back socket at 270); checks that the pin at each place carries the line the row wants there"""
    fp=FP[ref]; fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
    if on_back and not fp.IsFlipped(): fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(270 if on_back else 90)
    xs=[mmv(p.GetPosition().x) for p in fp.Pads()]; ys=[mmv(p.GetPosition().y) for p in fp.Pads()]
    fp.Move(pcbnew.VECTOR2I(mm(cx+OFF[0]-(min(xs)+max(xs))/2),mm(cy+OFF[1]-(min(ys)+max(ys))/2)))
    for p in fp.Pads():
        i=round((mmv(p.GetPosition().x)-OFF[0]-cx)/2.54+3.5,3); assert abs(i-round(i))<0.01 and 0<=round(i)<8,(ref,i)
        assert p.GetNumber()==str(round(i)+1) and p.GetNetname().lstrip("/")==rownets[round(i)],(ref,p.GetNumber(),round(i),p.GetNetname(),rownets[round(i)])
    return fp
GAP=0.5; HG=GAP/2
BOX=(X0,Y0,X1,Y1)
# =====================================================================================================================
# control board
# =====================================================================================================================
bc,netc,FC=make(CTRL|BACK|SOCKS,"292 QUAD LOPASS GATE  control board",BOX)
for ref,(x,y) in PANEL.items():
    fp=FC[ref]; fp.SetPosition(V(0,0)); fp.SetOrientationDegrees(0)
    ax,ay,r=ANCH[re.match("[A-Z]+",ref)[0]]; fp.Move(pcbnew.VECTOR2I(mm(x-ax),mm(y-ay))); fp.Rotate(V(x,y),pcbnew.EDA_ANGLE(r,pcbnew.DEGREES_T))
FC[LAMP].SetPosition(V(*g["PWR_LED"])); FC[LAMP].SetOrientationDegrees(0)
FRONT=[(r,bbox(FC[r],False)) for r in CTRL]                 # bodies on the front
THF=[]                                                     # their solder pads, which also take room on the back: (x, y, radius)
for r in CTRL:
    for p in FC[r].Pads():
        if p.GetAttribute()==PTH: q=padbox(p); THF.append(((q[0]+q[2])/2,(q[1]+q[3])/2,max(q[2]-q[0],q[3]-q[1])/2))
def thclear(q,cl):
    """rectangle q at least cl away from every through-hole pad of the front parts"""
    return not any(math.hypot(max(q[0]-x,0,x-q[2]),max(q[1]-y,0,y-q[3]))<r_+cl for x,y,r_ in THF)
CL=0.5
errc=[]; placed={}                                          # ref -> [x0, y0, x1, y1] courtyard on the back
SOCK={}
for k,(ox,oy) in enumerate(CORG):
    for j,(cx,cy,rn) in enumerate(((ox+XT,oy+INS,ROWT),(ox+XB,oy+CHT-INS,ROWB))):
        ref=f"J{19+2*k+j}"; fp=row(FC,ref,cx,cy,[cnet(n,CH[k]) for n in rn],True)
        if not all(thclear(padbox(p),CL) for p in fp.Pads()):     # the other pad stagger may fit: gen_kicad.py SOCK_RIGHT
            errc.append(f"{ref} ({fp.GetFPID().GetLibItemName()}) on a solder pad of the front parts")
        if not thclear([cx-10.16,cy-1.27,cx+10.16,cy+1.27],CL):    # the plastic body over a front part's solder joint
            errc.append(f"{ref}: body over a solder joint of the front parts")
        cq=bbox(fp,True)
        if any(cq[0]<x<cq[2] and cq[1]<y<cq[3] for x,y,_ in THF) or not thclear(cq,-.6):   # a front pin's hole inside its courtyard (DRC)
            errc.append(f"{ref}: a through hole of the front parts inside its courtyard")
        placed[ref]=bbox(fp,True); SOCK[ref]=(k,cx,cy,rn)
for k,(ox,oy) in enumerate(CORG):                          # standoffs H1..H4
    fp=load("292","Standoff_M3_Solder_D5.5_H11_Pin4x1.5"); fp.SetReference(f"H{k+1}"); fp.SetValue("M3 standoff 5.5x11"); bc.Add(fp); FC[f"H{k+1}"]=fp
    back(fp); fp.SetPosition(V(ox+SO[0],oy+SO[1])); q=bbox(fp,True); placed[f"H{k+1}"]=q
    pr=max(math.dist(((padbox(p_)[0]+padbox(p_)[2])/2,(padbox(p_)[1]+padbox(p_)[3])/2),(ox+SO[0],oy+SO[1]))+(padbox(p_)[2]-padbox(p_)[0])/2 for p_ in fp.Pads())   # solder ring round the 4.2 mm hole of the locating pin
    if any(math.hypot(ox+SO[0]-x,oy+SO[1]-y)<pr+r_+CL for x,y,r_ in THF): errc.append(f"H{k+1} on a solder pad of the front parts")
    if any(hit(q,placed[j]) for j in placed if j.startswith("J")): errc.append(f"H{k+1} on a socket")
print("control board: 8 SMD sockets and 4 standoffs against the front parts' solder pads (%.1f mm):"%CL,errc or "clear")
BACKP=BACK                                                 # incl. the ALL-sum op-amp U10 and its decoupling (netlist)
CARDBOX=[[ox,oy,ox+CW,oy+CHT] for ox,oy in CORG]
def free(q,open_,gap=GAP):
    if q[0]<X0+.5 or q[2]>X1-.5 or q[1]<Y0+.5 or q[3]>Y1-.5: return False
    if not thclear(q,0.3): return False
    if open_ and any(hit(q,c) for c in CARDBOX): return False          # must stay reachable from behind: not under a card
    g_=[q[0]-gap+.01,q[1]-gap+.01,q[2]+gap-.01,q[3]+gap-.01]
    return not any(hit(g_,c) for c in placed.values())
def place(ref,tx,ty,angles=(0,90,180,270),open_=False,gap=GAP):
    best=None
    for a,hw,hh,_ in geom(FC,ref,angles):
        for rr in range(0,240):
            R_=rr*.25
            if best and R_>=best[0]: break
            n_=max(1,int(2*math.pi*R_/.25)); ok=False
            for k in range(n_):
                x=round((tx+R_*math.cos(2*math.pi*k/n_))*4)/4; y=round((ty+R_*math.sin(2*math.pi*k/n_))*4)/4
                if free([x-hw,y-hh,x+hw,y+hh],open_,gap): best=(R_,x,y,a,hw,hh); ok=True; break
            if ok: break
    assert best,ref
    R_,x,y,a,hw,hh=best; put_fp(FC,ref,x,y,a); placed[ref]=[x-hw,y-hh,x+hw,y+hh]; return R_
def cpin(ref,num=None,net=None):
    p=[p for p in FC[ref].Pads() if (num is None or p.GetNumber()==num) and (net is None or p.GetNetname().lstrip("/")==net)][0].GetPosition(); return mmv(p.x)-OFF[0],mmv(p.y)-OFF[1]
moved={}
# power header at the bottom left, below card B (no front part there, so its pins come through freely)
moved["J14"]=place("J14",12.0,113.25,(270,),True,0.3)     # 0.35 mm from card B's socket courtyard: the only way it fits; 270 keeps its silk on the board
for p in FC["J14"].Pads():
    q=padbox(p,.25)
    errc+= [f"J14 pin {p.GetNumber()} under {r}" for r,c in FRONT if hit(q,c)]
# per rail: Schottky -> 2R2 -> 22u, beside the header; ground ties; +5 V for the switches' logic
PWR=[(find("B5819W","+12V","P12F"),26.5,109.5,(0,180)),(find("2R2","P12F","V+"),31.5,109.5,(0,180)),(find("22u","V+","PGND"),36.5,110.0,(0,180)),
     (find("B5819W","N12F","-12V"),26.5,116.5,(0,180)),(find("2R2","N12F","V-"),31.5,116.5,(0,180)),(find("22u","PGND","V-"),36.5,115.5,(0,180)),
     (find("0R","AGND","PGND"),40.0,109.5,(90,270)),(find("0R","LGND","PGND"),40.0,113.0,(90,270)),
     # +5 V in the gap between cards C and D (9 mm, the widest): 78L05, each 1u beside its own pin, the VL clamp diode
     ("U9",62.0,62.75,(0,)),(find("1u","V+","LGND"),57.0,61.5,(0,180)),(find("1u","VL","LGND"),57.0,64.0,(0,180)),(find("B5819W","VL","V+"),67.0,62.75,(0,180))]
for ref,x,y,an in PWR: moved[ref]=place(ref,x,y,an)
tps=sorted((r for r in BACK if r.startswith("TP")),key=lambda r:int(r[2:]))
for i,r in enumerate(tps): moved[r]=place(r,44.0+3.0*i,116.0,(0,),True)
moved[find("10k","V+","PWRL")]=place(find("10k","V+","PWRL"),g["PWR_LED"][0],g["PWR_LED"][1]-4.0)
# ALL sum beside the ALL jack (J13): op-amp, then each part at the pin it hangs on
moved["U10"]=place("U10",15.5,29.0)
for ref,pn in [("C170","7"),("C171","4"),("R124","2"),("R128","2"),("R126","6")]+[(f"R{29+30*k}","3") for k in range(4)]:
    moved[ref]=place(ref,*cpin("U10",pn))
far={r:round(d,1) for r,d in moved.items() if d>2.0}; print("control board back: parts moved more than 2 mm from their target:",far or "none")
left=BACKP-set(placed); assert not left,left
L=sorted(placed)
for i,a in enumerate(L):
    q=placed[a]
    m_=.4 if a in SOCKS else .5          # cards A / B: the left sockets' courtyard 0.45 mm from the edge (pads and body > 1.5 mm)
    if q[0]<X0+m_ or q[2]>X1-m_ or q[1]<Y0+m_ or q[3]>Y1-m_: errc.append(f"{a} at the edge")
    if a[0] not in "JH" and not thclear(q,0.3): errc.append(f"{a} on a solder pad")
    for c in L[i+1:]:
        if hit(q,placed[c]): errc.append(f"{a}-{c} overlap")
print("control board back: %d parts + 8 sockets; problems:"%len(BACKP),errc or "none")
save(bc,"control")
# =====================================================================================================================
# channel card (channel A's parts)
# =====================================================================================================================
bk,netk,FK=make(CARD|{"J27","J28"},"292 QUAD LOPASS GATE  channel card",(0,0,CW,CHT))
row(FK,"J27",XT,INS,[cnet(n,"A") for n in ROWT],False)
row(FK,"J28",XB,CHT-INS,[cnet(n,"A") for n in ROWB],False)
fp=load("MountingHole","MountingHole_3.2mm_M3"); fp.SetReference("H1"); fp.SetValue("M3 hole"); fp.SetPosition(V(*SO)); bk.Add(fp); FK["H1"]=fp
KEEP=[[SO[0]-3.8,SO[1]-3.8,SO[0]+3.8,SO[1]+3.8]]+[padbox(p,.45) for r in("J27","J28") for p in FK[r].Pads()]       # the header pins come through to the parts' side
ROLES=sorted(CP[0],key=str); TA=[CP[0][r] for r in ROLES]; N=len(TA)
gen=lambda n:re.sub(r"_A$","_*",n)
VAR=[[(a,hw,hh,[(dx,dy,gen(n),num,th,pr) for dx,dy,n,num,th,pr in pd]) for a,hw,hh,pd in geom(FK,r)] for r in TA]
idx={r:i for i,r in enumerate(TA)}
BW,BH=CW,CHT; EDGE=0.5
def weight(n):
    if not n or n in("AGND","PGND","V+","V-") or n.startswith("unconnected") or n.startswith("SPARE"): return 0
    if n=="LGND": return 0.5
    if n=="VL": return 0.4
    if re.match(r"(NA|NB|SS|SC|SUM|INB|INC|FB7|FB8|X|T|NI9|CVC|SG|LK|C4S)_",n): return 3.0
    return 1.0
netp={}; FIX={}
for i in range(N):
    for j,(dx,dy,n,num,th,pr) in enumerate(VAR[i][0][3]):
        if weight(n): netp.setdefault(n,[]).append((i,j))
for x,y,n in CPIN:
    if gen(cnet(n,"A")) in netp: FIX.setdefault(gen(cnet(n,"A")),[]).append((x,y))
DECL=[(idx[CP[0]["dec U V+"]],"V+",idx["U1"],"4"),(idx[CP[0]["dec U V-"]],"V-",idx["U1"],"11"),(idx[CP[0]["dec DG V+"]],"V+",idx["U5"],"13"),
      (idx[CP[0]["dec DG V-"]],"V-",idx["U5"],"4"),(idx[CP[0]["dec DG VL"]],"VL",idx["U5"],"12"),(idx[CP[0]["F7 10u"]],"V-",idx["U1"],"11")]
# high-impedance nodes: besides the half perimeter, each pad's distance to the hub pin counts (op-amp input, or the vactrol's
# LDR common), so their parts gather round that pin instead of merely fitting a small box
STAR={"SUM_*":(idx["U1"],None,"2"),"NB_*":(idx["U1"],None,"10"),"FB7_*":(idx["U1"],None,"6"),"FB8_*":(idx["U1"],None,"9"),
      "NI9_*":(idx["U1"],None,"3"),"INB_*":(idx["U1"],None,"5"),"NA_*":(idx["VC1"],None,"4"),"SG_*":(idx["U5"],None,"3"),"SS_*":(idx["U5"],None,"14")}
SW=1.5
pos=[None]*N
def rect(i,x,y,v): _,hw,hh,_=VAR[i][v]; return [x-hw-HG,y-hh-HG,x+hw+HG,y+hh+HG]
def legal(i,x,y,v,skip=()):
    q=rect(i,x,y,v)
    if q[0]+HG<EDGE or q[2]-HG>BW-EDGE or q[1]+HG<EDGE or q[3]-HG>BH-EDGE: return False
    q0=[q[0]+HG,q[1]+HG,q[2]-HG,q[3]-HG]
    if any(hit(q0,k_) for k_ in KEEP): return False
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
    c=0
    if n in STAR:                                                        # high-impedance node: every pad close to its hub pin
        hx,hy=padxy(*STAR[n]); c+=SW*sum(math.hypot(x-hx,y-hy) for x,y in zip(xs,ys))
    for x,y in FIX.get(n,()): xs.append(x); ys.append(y)                 # the card's own pin for this line
    return c+(weight(n)*(max(xs)-min(xs)+max(ys)-min(ys)) if len(xs)>1 else 0)
def sdist(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]; L2=dx*dx+dy*dy
    s=0 if L2==0 else max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L2)); return math.dist(p,(a[0]+s*dx,a[1]+s*dy))
THI=[i for i in range(N) if any(p[4] for p in VAR[i][0][3])]            # the card's through-hole parts (vactrol, film cap)
def dcost(d):
    c,n,u,pn=d; a_=padxy(c,net=n); b_=padxy(u,num=pn); e=math.dist(a_,b_)
    for i in THI:                                                        # a through-hole pad on the straight line blocks the short link
        x,y,v=pos[i]
        for dx,dy,nn,nm,th,pr in VAR[i][v][3]:
            if th and nn!=n and sdist((x+dx,y+dy),a_,b_)<pr+0.45: e+=4.0
    if TA[c] in ten: return 2.0*e+20.0*max(0.0,e-6.0)
    return 4.0*e+20.0*max(0.0,e-3.0)
byi={}; dbyi={}
for n,l in netp.items():
    for i,_ in l: byi.setdefault(i,set()).add(n)
for n in STAR:
    byi.setdefault(STAR[n][0],set()).add(n)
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
print("card cost after anneal",round(sum(cur.values())+sum(dcur.values())))
for d in DECL:
    c,n,u,pn=d; print("  decoupling",TA[c],"->",TA[u],"pin",pn,"%.1f mm"%math.dist(padxy(c,net=n),padxy(u,num=pn)))
placedk={}
for i,role in enumerate(ROLES):
    x,y,v=pos[i]; a,hw,hh,_=VAR[i][v]; put_fp(FK,TA[i],x,y,a); placedk[TA[i]]=[x-hw,y-hh,x+hw,y+hh]
errk=[]; L=sorted(placedk)
for i,a in enumerate(L):
    q=placedk[a]
    if q[0]<EDGE or q[2]>CW-EDGE or q[1]<EDGE or q[3]>CHT-EDGE: errk.append(f"{a} at the edge")
    if any(hit(q,k_) for k_ in KEEP): errk.append(f"{a} on a header pin")
    for c in L[i+1:]:
        if hit([q[0]-GAP+.01,q[1]-GAP+.01,q[2]+GAP-.01,q[3]+GAP-.01],placedk[c]): errk.append(f"{a}-{c} closer than {GAP}")
area=sum((q[2]-q[0])*(q[3]-q[1]) for q in placedk.values())
print("card: %d parts on the back, courtyards %.0f mm2 = %.0f%% of the card; problems:"%(len(placedk),area,100*area/(CW*CHT)),errk or "none")
save(bk,"card")
def dump(b):
    out=[]
    for f in b.GetFootprints():
        bk_=f.IsFlipped(); cy=f.GetCourtyard(pcbnew.B_CrtYd if bk_ else pcbnew.F_CrtYd); q=cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
        out.append(dict(ref=f.GetReference(),val=f.GetValue(),back=bk_,bb=[mmv(q.GetX())-OFF[0],mmv(q.GetY())-OFF[1],mmv(q.GetRight())-OFF[0],mmv(q.GetBottom())-OFF[1]],
            pads=[(mmv(p.GetPosition().x)-OFF[0],mmv(p.GetPosition().y)-OFF[1],mmv(p.GetSize().x),mmv(p.GetSize().y),p.GetAttribute()==PTH,p.GetNetname().lstrip("/"),p.GetNumber()) for p in f.Pads()]))
    return out
# every card pin must meet a socket pin with the same line, on all four cards
hp={(round(p.GetPosition().x/1e6-OFF[0],2),round(p.GetPosition().y/1e6-OFF[1],2)):p.GetNetname().lstrip("/") for r in("J27","J28") for p in FK[r].Pads()}
nmeet=0
for ref,(k,cx,cy,rn) in SOCK.items():
    for p in FC[ref].Pads():
        x=round(mmv(p.GetPosition().x)-OFF[0]-CORG[k][0],2); y=round(cy-CORG[k][1],2)
        n=hp.get((x,y)); assert n is not None and re.sub("_A$","_"+CH[k],n)==p.GetNetname().lstrip("/"),(ref,p.GetNumber(),x,y,n); nmeet+=1
# keying: the card turned 180 degrees
sp=[(x,y) for x,y in hp]; rot=min(math.dist((CW-x,CHT-y),q) for x,y in hp for q in sp); rs=math.dist((CW-SO[0],CHT-SO[1]),SO)
assert rot>1.0 and rs>8.0,(rot,rs)
print("keying: turned 180 degrees the nearest pin is %.2f mm from a socket hole, and the standoff %.1f mm from the card's hole"%(rot,rs))
print("connectors: %d socket pins meet the card pins, same line on every card"%nmeet)
(OUTD/"292-place-card.json").write_text(json.dumps(dict(control=dump(bc),card=dump(bk),cards=[[ox,oy,CW,CHT,CH[k]] for k,(ox,oy) in enumerate(CORG)],
    cpin=CPIN,standoff=SO,outline=[X0,Y0,X1,Y1],backrefs=sorted(BACKP))))
sys.exit(1 if errc or errk else 0)
