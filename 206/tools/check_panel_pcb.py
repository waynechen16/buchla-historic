"""Check kicad/206-panel.kicad_pcb against gen_panel.py and against the main board (kicad/206.kicad_pcb).
Run with KiCad's own python3: every panel hole must sit on its part on the main board, the outline and thickness must match,
ink kept off the holes, DRC clean. Slot lights (2026-11-27): copper and parts on the back only, LEDs face the light-guide ends,
each slot is one LED-LED-10k string from V+ to V-, the socket mates J15 on the main board, back copper clear of the nuts and rails.
Front (2026-12-05): series panel style "score" (series/PANEL_STYLE.md): front copper shapes without a net, 0.5 mm off every hole,
slot and the outline; every gold opening on copper; gold >= 0.2 mm wide; silk 0.3 mm off the gold; a gold land under every
jack nut; black mask, white silkscreen, ENIG. 2026-12-06 (Gemini layout review): mask dams between gold >= MIN_DAM, no front copper
under the rack screw heads, light shield without a net, LED lens 0.25-0.45 mm off the guide, JLCPCB order-number spot on the back."""
import hashlib, json, math, pathlib, subprocess, sys, tempfile
import pcbnew
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[2]/"series"))
import panel_art as art_  # noqa: E402
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB=ROOT/"kicad/206-panel.kicad_pcb"; MAIN=ROOT/"kicad/206.kicad_pcb"; OFF=(50.0,30.0)
g={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if line.startswith(("W,H=","CH=","Y_OUT","SLOT=","TRIM=","GUIDE=","HDR=","BOARD=")): exec(line,g)
W,H=g["W"],g["H"]; CX=W/2; CH,OX=g["CH"],g["OX"]; YO,YF,YP,YM,YI=(g[k] for k in("Y_OUT","Y_FAD","Y_PRG","Y_MON","Y_IN"))
bad=0
def ok(c,m):
    global bad; print(("PASS " if c else "FAIL ")+m); bad+=not c
xy=lambda p:(pcbnew.ToMM(p.x)-OFF[0],pcbnew.ToMM(p.y)-OFF[1])
STAMP=ROOT/"kicad/.206-panel_pcb.sha256"
ok(STAMP.exists() and STAMP.read_text()==hashlib.sha256(PCB.read_bytes()).hexdigest(),"board is as generated (stamp matches)")
b=pcbnew.LoadBoard(str(PCB)); ds=b.GetDesignSettings()
ok(abs(pcbnew.ToMM(ds.GetBoardThickness())-2.0)<1e-3,f"thickness {pcbnew.ToMM(ds.GetBoardThickness()):.2f} mm (panel stack in SPEC §7.7 assumes 2.0)")
bb=b.GetBoardEdgesBoundingBox(); w_,h_=pcbnew.ToMM(bb.GetWidth())-.1,pcbnew.ToMM(bb.GetHeight())-.1
ok(abs(w_-W)<.02 and abs(h_-H)<.02,f"outline {w_:.2f} x {h_:.2f} mm (16 HP {W} x {H})")
FPS={f.GetReference():f for f in b.GetFootprints()}
fc=[t for t in b.GetTracks() if t.IsOnLayer(pcbnew.F_Cu)]+[z for z in b.Zones() if z.IsOnLayer(pcbnew.F_Cu)]+[d for d in b.GetDrawings() if d.IsOnCopperLayer() and d.GetLayer()!=pcbnew.F_Cu]
ok(not fc and set(FPS)=={f"PD{i}" for i in range(1,13)}|{f"PR{i}" for i in range(1,7)}|{"PJ1"} and all(f.IsFlipped() for f in FPS.values()),
   f"no tracks or zones on the front, no copper drawings on the back; back parts PD1-PD12, PR1-PR6, PJ1 only ({len(FPS)} footprints, {len(fc)} front copper items)")
E=[d for d in b.GetDrawings() if d.GetLayer()==pcbnew.Edge_Cuts]
circ=[(*xy(d.GetCenter()),pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape()==pcbnew.SHAPE_T_CIRCLE]
arcs=[(*xy(d.GetCenter()),pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape()==pcbnew.SHAPE_T_ARC]
fa=[a for a in arcs if abs(a[2]-g["SLOT"][0]/2)<.01]; ra=[a for a in arcs if abs(a[2]-1.6)<.01]
slots=sorted({(round(x,2),round(sum(a[1] for a in fa if abs(a[0]-x)<.01)/2,2)) for x,y,r in fa})
def has(x,y,r): return any(math.dist((x,y),c[:2])<.01 and abs(c[2]-r)<.01 for c in circ)
want=[(x,YO,3.1) for x in OX]+[(x,YI,3.1) for x in CH]+[(x,y,2.5) for x in CH for y in(YP,YM)]+[(x,y,1.1) for x,y in g["TRIM"]]
ok(len(circ)==len(want) and all(has(*w) for w in want),f"{len(circ)} round holes at gen_panel positions (jacks Ø6.2, toggles Ø5.0; no side screws, no LED pipe)")
ok([s[0] for s in slots]==sorted(CH) and all(abs(s[1]-YF)<.01 for s in slots) and len(fa)==12,f"6 fader slots {g['SLOT'][0]} x {g['SLOT'][1]} centred on y {YF}")
RK=[(x,y) for x in(7.5,7.5+13*5.08) for y in(3,125.5)]   # Doepfer rack-hole centres; slots 5.6 x 3.2 around them
ok(len(ra)==8 and len(arcs)==20 and all(sum(abs(a[1]-y)<.01 and abs(abs(a[0]-x)-1.2)<.01 for a in ra)==2 for x,y in RK),"4 rack slots 5.6 x 3.2 (horizontal) on the Doepfer hole centres")
CAP=[(x-1.2,y,x+1.2,y,1.6) for x,y in RK]+[(x,YF-g["SLOT"][1]/2+g["SLOT"][0]/2,x,YF+g["SLOT"][1]/2-g["SLOT"][0]/2,g["SLOT"][0]/2) for x in CH]   # slots as capsules
def capd(p,c):
    x1,y1,x2,y2,r=c; L=(x2-x1)**2+(y2-y1)**2; t=0 if not L else max(0,min(1,((p[0]-x1)*(x2-x1)+(p[1]-y1)*(y2-y1))/L)); return math.dist(p,(x1+t*(x2-x1),y1+t*(y2-y1)))-r
# --- against the main board: hole centre = part centre ---
m=pcbnew.LoadBoard(str(MAIN)); F={f.GetReference():f for f in m.GetFootprints()}
pad=lambda r,n:xy(F[r].FindPadByNumber(n).GetPosition())
v=[]
for i in range(12):
    s,t=pad(f"J{i+1}","S"),pad(f"J{i+1}","T"); L=math.dist(s,t); c=(s[0]+(t[0]-s[0])*6.48/L,s[1]+(t[1]-s[1])*6.48/L)   # jack axis is 6.48 mm from the S pin towards T
    if not has(*c,3.1): v.append(f"J{i+1}")
for n in range(1,7):
    for r in(f"SWP{n}",f"SWM{n}"):
        if not has(*pad(r,"2"),2.5): v.append(r)
    a,c=pad(f"RV{20+n}","1"),pad(f"RV{20+n}","3"); mid=((a[0]+c[0])/2,(a[1]+c[1])/2); x=CH[n-1]
    if abs(mid[1]-YF)>.01 or abs(abs(mid[0]-x)-1.75)>.01: v.append(f"RV{20+n}")   # slot sits 1.75 mm beside the pin line (PTA4543)
ok(not v,f"panel holes line up with the main board parts (12 jacks, 12 toggles, 6 faders) {v}")
# --- slot lights ---
pp=lambda f,n:xy(f.FindPadByNumber(n).GetPosition())
HX,HY=g["HDR"]; sk=FPS["PJ1"]; cx,cy=HX+1.27,HY+1.27
def contact(q):
    px,py=pp(sk,q); dx,dy=px-cx,py-cy
    return (cx+(1.27 if dx>0 else -1.27),cy+dy) if abs(dx)>abs(dy) else (cx+dx,cy+(1.27 if dy>0 else -1.27))
want_={(HX,HY):("V-","/V-"),(HX,HY+2.54):("V+","/V+"),(HX+2.54,HY):("",None),(HX+2.54,HY+2.54):("",None)}
e=[]
for q in "1234":
    c=contact(q); k=min(want_,key=lambda z:math.dist(z,c)); jp=[n for n in "1234" if math.dist(pad("J15",n),k)<.01]
    if math.dist(c,k)>.01 or len(jp)!=1 or sk.FindPadByNumber(q).GetNetname()!=want_[k][0] or (want_[k][1] and F["J15"].FindPadByNumber(jp[0]).GetNetname()!=want_[k][1]): e.append(q)
ok(not e and not F["J15"].IsFlipped() and len(sk.Pads())==4,f"2x2 socket PJ1 contacts sit on the J15 pins: V- at {HX},{HY}, V+ below, two NC for retention {e}")
GAP,SOCK,PIN,BRD=10.0,8.5,7.5,1.6                    # board-to-panel; socket body; J15 pin above its plastic (13 mm pin, fitted from the board back); board
eng=PIN-BRD-(GAP-SOCK)
ok("8.5 mm" in sk.GetFieldText("Spec") and 3<=eng<=SOCK-1,f"connector stack: {SOCK} mm socket, J15 plastic under the board, {PIN-BRD:.1f} mm of pin above the board, {eng:.1f} mm engaged")
GW,GH,GS,GT=g["GUIDE"]; YT,YB=YF-GH/2,YF+GH/2; e=[]
def lens(f):
    c=xy(f.GetPosition()); q=[xy(z) for d in f.GraphicalItems() if d.GetLayer()==pcbnew.B_Fab and isinstance(d,pcbnew.PCB_SHAPE) for z in(d.GetStart(),d.GetEnd())]
    far=[z for z in q if math.dist(z,c)>.95]; return (sum(z[0] for z in far)/len(far),sum(z[1] for z in far)/len(far))
for i,x in enumerate(CH):
    t,u=FPS[f"PD{i+1}"],FPS[f"PD{i+7}"]; lt,lu=lens(t),lens(u)
    if not(abs(lt[0]-x)<.01 and .25<YT-lt[1]<.45 and lt[1]>xy(t.GetPosition())[1]): e.append(f"PD{i+1}")
    if not(abs(lu[0]-x)<.01 and .25<lu[1]-YB<.45 and lu[1]<xy(u.GetPosition())[1]): e.append(f"PD{i+7}")
    nn=lambda f,k:f.FindPadByNumber(k).GetNetname(); r=FPS[f"PR{i+1}"]
    chain={nn(r,"1"),nn(r,"2")}=={"V+",nn(t,"2")} and nn(t,"1")==nn(u,"2") and nn(u,"1")=="V-" and len({nn(t,"2"),nn(t,"1"),"V+","V-"})==4
    if not chain: e.append(f"string {i+1}")
    if r.GetValue()!="10k": e.append(f"PR{i+1} value")
ok(not e,f"12 side-view LEDs, lens 0.25-0.45 mm off the guide ends ({YT:.2f} / {YB:.2f}) and facing them; 6 strings V+ - 10k - LED - LED - V- {e}")
NUT=[(x,y,4.0) for x in CH for y in(YP,YM)]; B0,B1=g["BOARD"]
cu=[]
for t in b.GetTracks():
    a_,c_=xy(t.GetStart()),xy(t.GetEnd()); k=max(1,int(math.dist(a_,c_)/.2))
    cu+= [((a_[0]+(c_[0]-a_[0])*j/k,a_[1]+(c_[1]-a_[1])*j/k),t.GetWidth()/2e6) for j in range(k+1)]
for f in FPS.values():
    for p_ in f.Pads():
        bb_=p_.GetBoundingBox(); cu+= [(xy(z),0) for z in(bb_.GetOrigin(),bb_.GetEnd(),pcbnew.VECTOR2I(bb_.GetLeft(),bb_.GetBottom()),pcbnew.VECTOR2I(bb_.GetRight(),bb_.GetTop()))]
zb=[z for z in b.Zones() if not z.GetIsRuleArea()]
for z in zb:
    fp_=z.GetFilledPolysList(pcbnew.B_Cu)
    for k in range(fp_.OutlineCount()):
        o=fp_.Outline(k); cu+= [(xy(o.CPoint(j)),0) for j in range(o.PointCount())]
nm=min(math.dist(q,c[:2])-c[2]-w for q,w in cu for c in NUT); rl=[q for q,w in cu if q[1]-w<B0 or q[1]+w>B1]
ok(nm>=.4 and not rl,f"back copper >= 0.4 mm from the toggle nuts under the panel (min {nm:.2f}) and off the rails (y {B0}-{B1}) {rl[:2]}")
area=sum(z.GetFilledArea()/1e12 for z in zb); ok(len(zb)==1 and zb[0].GetNetCode()==0 and area>4000,f"light shield on the back without a net (a jack or nut through the mask shorts no rail): {area:.0f} mm2")
bs=[d for d in b.GetDrawings() if d.GetLayer()==pcbnew.B_SilkS]
ok(any(isinstance(d,pcbnew.PCB_TEXT) and d.GetText()=="JLCJLCJLCJLC" for d in bs),"JLCPCB order-number spot (JLCJLCJLCJLC) on the back silkscreen")
gm=[d for d in bs if isinstance(d,pcbnew.PCB_SHAPE) and d.GetShape()==pcbnew.SHAPE_T_SEGMENT]
ok(len(gm)==6*8,f"light-guide corner marks on the back: {len(gm)} strokes (48 expected)")
# --- ink ---
S=[d for d in b.GetDrawings() if d.GetLayer()==pcbnew.F_SilkS]
pts=[]
for d in S:
    if d.GetShape()==pcbnew.SHAPE_T_SEGMENT:
        a,c=xy(d.GetStart()),xy(d.GetEnd()); k=max(1,int(math.dist(a,c)/.05)); w=pcbnew.ToMM(d.GetWidth())/2
        pts+= [(a[0]+(c[0]-a[0])*i/k,a[1]+(c[1]-a[1])*i/k,w) for i in range(k+1)]
    elif d.GetShape()==pcbnew.SHAPE_T_POLY:
        ps=d.GetPolyShape()
        for j in range(ps.OutlineCount()):
            o=ps.Outline(j); pts+= [(*xy(o.CPoint(i)),0) for i in range(o.PointCount())]
gap=min([math.dist(p[:2],c[:2])-c[2]-p[2] for p in pts for c in circ if abs(p[0]-c[0])<6 and abs(p[1]-c[1])<6]+[capd(p[:2],c)-p[2] for p in pts for c in CAP])
ok(gap>=.2,f"ink >= 0.2 mm from every hole and slot (min {gap:.2f}); slots {g['SLOT'][0]} wide")
ok(sum(d.GetShape()==pcbnew.SHAPE_T_POLY for d in S)==64,f"lettering: {sum(d.GetShape()==pcbnew.SHAPE_T_POLY for d in S)} glyphs (64 expected)")
lw=min((pcbnew.ToMM(d.GetWidth()) for d in S if d.GetShape()==pcbnew.SHAPE_T_SEGMENT),default=9); ok(lw>=.15,f"silk lines >= 0.15 mm (min {lw:.2f})")
# ---- front art: series style "score" ----
draw=list(b.GetDrawings())
def polys(layer):
    p=pcbnew.SHAPE_POLY_SET()
    for d in draw:
        if d.GetLayer()==layer: d.TransformShapeToPolygon(p,layer,0,pcbnew.FromMM(.002),pcbnew.ERROR_INSIDE)
    p.Simplify(); return p
FC=[d for d in draw if d.GetLayer()==pcbnew.F_Cu]
fcu,fmask,fsilk=polys(pcbnew.F_Cu),polys(pcbnew.F_Mask),polys(pcbnew.F_SilkS)
netless=all(d.GetShape()==pcbnew.SHAPE_T_POLY and d.GetNetCode()==0 for d in FC)
cut=pcbnew.SHAPE_POLY_SET()
for x,y,r in circ: cut.BooleanAdd(art_.circle(x,y,r+.5-.005))
for x1,y1,x2,y2,r in CAP: cut.BooleanAdd(art_.capsule(x1,y1,x2,y2,r+.5-.005))   # rack and fader slots
frame=art_.rect(-5,-5,W+5,H+5); frame.BooleanSubtract(art_.rect(.495,.495,W-.495,H-.495)); cut.BooleanAdd(frame)
hit=pcbnew.SHAPE_POLY_SET(fcu); hit.BooleanIntersection(cut)
ok(FC and netless and hit.Area()/1e12<.01 and fcu.Area()/1e12>5000,f"front copper: {len(FC)} shapes without a net, {fcu.Area()/1e12:.0f} mm2, >= 0.5 mm off every hole, slot and the outline ({hit.Area()/1e12:.3f} mm2 too close)")
bare=pcbnew.SHAPE_POLY_SET(fmask); bare.BooleanSubtract(art_.inflate(fcu,-.05))
ok(fmask.OutlineCount() and bare.Area()/1e12<.01,f"every gold opening lies on copper, 0.05 mm in or more ({fmask.Area()/1e12:.0f} mm2 of gold, {bare.Area()/1e12:.3f} mm2 over bare board)")
def _one(ps,i): q=pcbnew.SHAPE_POLY_SET(); q.AddOutline(ps.Outline(i)); return q
thin=[i for i in range(fmask.OutlineCount()) if art_.inflate(_one(fmask,i),-(art_.MIN_GOLD/2-.005)).OutlineCount()==0]
ok(not thin,f"no gold feature narrower than {art_.MIN_GOLD} mm ({fmask.OutlineCount()} gold shapes, {len(thin)} too thin)")
dm=art_.inflate(fmask,art_.MIN_DAM/2-.01); dm.Simplify(); merged=fmask.OutlineCount()-dm.OutlineCount()   # two openings closer than MIN_DAM merge
isl=[]                                                     # black islands inside the gold narrower than MIN_DAM all over (crumbs of mask)
for i in range(fmask.OutlineCount()):
    for h in range(fmask.HoleCount(i)):
        q=pcbnew.SHAPE_POLY_SET(); q.AddOutline(fmask.Hole(i,h))
        if abs(q.Area())/1e12>1e-3 and art_.inflate(q,-(art_.MIN_DAM/2-.01)).OutlineCount()==0: isl.append(xy(q.BBox().Centre()))
ok(merged==0 and not isl,f"black mask between gold openings >= {art_.MIN_DAM} mm ({fmask.OutlineCount()} openings: {merged} pairs closer, {len(isl)} mask crumbs {[tuple(round(v,1) for v in z) for z in isl[:3]]})")
rk=pcbnew.SHAPE_POLY_SET()
for x,y in RK: rk.BooleanAdd(art_.capsule(x-1.2,y,x+1.2,y,art_.RACK_CLEAR-.005))
rh=pcbnew.SHAPE_POLY_SET(fcu); rh.BooleanIntersection(rk)
ok(rh.Area()/1e12<.001,f"no front copper within {art_.RACK_CLEAR} mm of a rack slot's centre line (screw head and washer) ({rh.Area()/1e12:.3f} mm2)")
near=pcbnew.SHAPE_POLY_SET(fsilk); near.BooleanIntersection(art_.inflate(fmask,.3-.005))
ok(near.Area()/1e12<.001,f"white silkscreen >= 0.3 mm off the gold ({near.Area()/1e12:.4f} mm2 closer)")
cov=[]
for x,y,r in circ:
    if abs(r-3.1)<.01:
        ring=art_.circle(x,y,4.6); ring.BooleanSubtract(art_.circle(x,y,3.9)); got=pcbnew.SHAPE_POLY_SET(ring); got.BooleanIntersection(fmask); cov.append(got.Area()/ring.Area())
ok(len(cov)==12 and min(cov)>=.75,f"a gold land under every jack nut, 3.9-4.6 mm from the jack centre, at least 3/4 of it (min {min(cov):.0%}; it grounds the front copper)")
t=PCB.read_text(); ok('(layer "F.Mask" (type "Top Solder Mask") (color "Black")' in t and '(layer "F.SilkS" (type "Top Silk Screen") (color "White")' in t and '(copper_finish "ENIG")' in t,"stackup: black mask, white silkscreen, ENIG (series style)")
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--severity-all","--format","json","-o",str(f),str(PCB)],check=True,capture_output=True); r=json.loads(f.read_text())
ok(not r["violations"],f"DRC (all severities): {len(r['violations'])} findings {[x['type'] for x in r['violations']][:4]}")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
