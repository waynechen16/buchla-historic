"""Check kicad/206-panel.kicad_pcb against gen_panel.py and against the main board (kicad/206.kicad_pcb).
Run with KiCad's own python3: every panel hole must sit on its part on the main board, the outline and thickness must match,
no copper, ink kept off the holes, DRC clean."""
import hashlib, json, math, pathlib, subprocess, sys, tempfile
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PCB=ROOT/"kicad/206-panel.kicad_pcb"; MAIN=ROOT/"kicad/206.kicad_pcb"; OFF=(50.0,30.0)
g={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if line.startswith(("W,H=","CH=","Y_OUT","SLOT=","TRIM=","PLED")): exec(line,g)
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
ok(not list(b.GetTracks()) and not list(b.GetFootprints()) and not list(b.Zones()) and not any(d.IsOnCopperLayer() for d in b.GetDrawings()),"no copper, no footprints")
E=[d for d in b.GetDrawings() if d.GetLayer()==pcbnew.Edge_Cuts]
circ=[(*xy(d.GetCenter()),pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape()==pcbnew.SHAPE_T_CIRCLE]
arcs=[(*xy(d.GetCenter()),pcbnew.ToMM(d.GetRadius())) for d in E if d.GetShape()==pcbnew.SHAPE_T_ARC]
fa=[a for a in arcs if abs(a[2]-g["SLOT"][0]/2)<.01]; ra=[a for a in arcs if abs(a[2]-1.6)<.01]
slots=sorted({(round(x,2),round(sum(a[1] for a in fa if abs(a[0]-x)<.01)/2,2)) for x,y,r in fa})
def has(x,y,r): return any(math.dist((x,y),c[:2])<.01 and abs(c[2]-r)<.01 for c in circ)
want=[(x,YO,3.1) for x in OX]+[(x,YI,3.1) for x in CH]+[(x,y,2.5) for x in CH for y in(YP,YM)]+[(x,y,1.1) for x,y in g["TRIM"]]+[(*g["PLED"],g["PLED_D"]/2)]
ok(len(circ)==len(want) and all(has(*w) for w in want),f"{len(circ)} round holes at gen_panel positions (jacks Ø6.2, toggles Ø5.0, LED pipe Ø1.0; no side screws)")
ok([s[0] for s in slots]==sorted(CH) and all(abs(s[1]-YF)<.01 for s in slots) and len(fa)==12,f"6 fader slots {g['SLOT'][0]} x {g['SLOT'][1]} centred on y {YF}")
RK=[(x,y) for x in(7.5,7.5+13*5.08) for y in(3,125.5)]   # Doepfer rack-hole centres; slots 5.6 x 3.2 around them
ok(len(ra)==8 and len(arcs)==20 and all(sum(abs(a[1]-y)<.01 and abs(abs(a[0]-x)-1.2)<.01 for a in ra)==2 for x,y in RK),"4 rack slots 5.6 x 3.2 (horizontal) on the Doepfer hole centres")
CAP=[(x-1.2,y,x+1.2,y,1.6) for x,y in RK]+[(x,YF-g["SLOT"][1]/2+1.25,x,YF+g["SLOT"][1]/2-1.25,1.25) for x in CH]   # slots as capsules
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
bb=F["D3"].GetCourtyard(pcbnew.F_CrtYd).BBox(); c=xy(bb.GetCenter())
if F["D3"].IsFlipped() or not has(*c,g["PLED_D"]/2): v.append("D3")
ok(not v,f"panel holes line up with the main board parts (12 jacks, 12 toggles, 6 faders, power LED under its pipe) {v}")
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
ok(gap>=.2,f"ink >= 0.2 mm from every hole and slot (min {gap:.2f})")
ok(sum(d.GetShape()==pcbnew.SHAPE_T_POLY for d in S)==64,f"lettering: {sum(d.GetShape()==pcbnew.SHAPE_T_POLY for d in S)} glyphs (64 expected)")
lw=min((pcbnew.ToMM(d.GetWidth()) for d in S if d.GetShape()==pcbnew.SHAPE_T_SEGMENT),default=9); ok(lw>=.15,f"silk lines >= 0.15 mm (min {lw:.2f})")
t=PCB.read_text(); ok('(layer "F.Mask" (type "Top Solder Mask") (color "White")' in t and '(layer "F.SilkS" (type "Top Silk Screen") (color "Black")' in t,"stackup: white mask, black silkscreen")
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--severity-all","--format","json","-o",str(f),str(PCB)],check=True,capture_output=True); r=json.loads(f.read_text())
ok(not r["violations"],f"DRC (all severities): {len(r['violations'])} findings {[x['type'] for x in r['violations']][:4]}")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
