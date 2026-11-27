"""Pad- and body-level clearance of the panel parts, using the real footprints at the panel coordinates (mm, y down from panel top)."""
import math, pathlib, re, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]; LIB=pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
src=(ROOT/"tools/gen_panel.py").read_text(); g={}
for line in src.splitlines():
    if re.match(r"(W,H=|CH=|Y_OUT|BOARD=|HDR=)",line): exec(line,g)
CH,OX=g["CH"],g["OX"]; YO,YF,YP,YM,YI=(g[k] for k in("Y_OUT","Y_FAD","Y_PRG","Y_MON","Y_IN")); B0,B1=g["BOARD"]
def pads(p):
    t=p.read_text(); out=[]
    for m in re.finditer(r'\(pad "([^"]+)" \S+ (\S+)(.*?)\(size ([\d.]+) ([\d.]+)\)',t,re.S):
        a=re.search(r"\(at (-?[\d.]+) (-?[\d.]+)",m[3]); out.append((m[1],float(a[1]),float(a[2]),float(m[4]),float(m[5])))
    return out
def rot(x,y,r):
    for _ in range(r//90): x,y=y,-x
    return x,y
def put(ref,f,cx,cy,x,y,r,body,net):
    """cx,cy = footprint point that sits on the panel centre; body = x0,y0,x1,y1 about that centre as placed."""
    P=[]
    for n,px,py,w,h in pads(f):
        u,v=rot(px-cx,py-cy,r); w,h=(h,w) if r%180 else (w,h); P.append((f"{ref}.{n}",x+u-w/2,y+v-h/2,x+u+w/2,y+v+h/2,net.get(n,f"{ref}.{n}")))
    return ref,P,(x+body[0],y+body[1],x+body[2],y+body[3])
J=LIB/"Connector_Audio.pretty/Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles.kicad_mod"; T=ROOT/"kicad/206.pretty/SW_Toggle_Dailywell_2MS1_SPDT.kicad_mod"
R=LIB/"Potentiometer_THT.pretty/Potentiometer_Bourns_PTA4543_Single_Slide.kicad_mod"
parts=[]
jb=(-4.5,-6,4.5,4.5)                              # sleeve lug side (4.5 + lug to 6.5) faces down
for i,x in enumerate(OX): parts.append(put(f"OUT{i+1}",J,0,6.48,x,YO,180,jb,{"S":"AGND"}))
for i,x in enumerate(CH):
    n=i+1
    parts.append(put(f"RV{20+n}",R,29.25,1.75,x,YF,90,(-4.7,-30,4.7,30),{"1":"AGND","MP":"AGND"}))   # pin 3 up, pin 1 down
    parts.append(put(f"SWP{n}",T,0,0,x,YP,180,(-2.54,-4.065,2.54,4.065),{"3":"AGND"}))
    parts.append(put(f"SWM{n}",T,0,0,x,YM,180,(-2.54,-4.065,2.54,4.065),{}))
    parts.append(put(f"IN{n}",J,0,6.48,x,YI,180,jb,{"S":"AGND","TN":"AGND"}))
HD=LIB/"Connector_PinHeader_2.54mm.pretty/PinHeader_2x02_P2.54mm_Vertical.kicad_mod"
parts.append(put("J15",HD,0,0,*g["HDR"],0,(-1.27,-1.27,3.81,3.81),{"1":"V-","3":"V+"}))   # panel-light header 2x2, pin 1 at HDR; body = the 5.08 x 5.08 socket above it
def gap(a,b):
    dx=max(b[0]-a[2],a[0]-b[2]); dy=max(b[1]-a[3],a[1]-b[3])
    return math.hypot(max(dx,0),max(dy,0)) if dx>0 or dy>0 else max(dx,dy)
bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
bb=[];pp=[];bp=[]
for i,(ra,pa,ba) in enumerate(parts):
    for rb,pb,bo in parts[i+1:]:
        bb.append((gap(ba,bo),ra,rb))
        for a in pa:
            for b in pb: pp.append((gap(a[1:5],b[1:5]),a[0],b[0],a[5]==b[5]))
        for a in pa: bp.append((gap(a[1:5],bo),a[0],rb))
        for b in pb: bp.append((gap(b[1:5],ba),b[0],ra))
d=min(bb); ok(d[0]>=.3,f"min body-body {d[0]:.2f} mm {d[1]}-{d[2]}")
d=min(p for p in pp if not p[3]); ok(d[0]>=.25,f"min pad-pad, different nets {d[0]:.2f} mm {d[1]}-{d[2]}")
d=min(p for p in pp if p[3]); ok(d[0]>=.15,f"min pad-pad, same net {d[0]:.2f} mm {d[1]}-{d[2]}")
d=min(bp); ok(d[0]>=0,f"min pad of one part to body of another {d[0]:.2f} mm {d[1]}-{d[2]}")
lo=min(p[2] for _,P,_ in parts for p in P); hi=max(p[4] for _,P,_ in parts for p in P); bl=min(b[1] for *_,b in parts); bh=max(b[3] for *_,b in parts)
ok(min(lo-.4,bl)>=B0 and max(hi+.4,bh)<=B1,f"copper {lo:.2f}..{hi:.2f}, bodies {bl:.2f}..{bh:.2f} inside board {B0}..{B1} with 0.4 mm copper-to-edge")
fr=[("jack nut/slot",YF-26.25-(YO+4)),("slot/PROGRAM nut",YP-4-(YF+26.25)),("PROGRAM/MONITOR nuts",YM-YP-8),("MONITOR nut/jack nut",YI-4-(YM+4))]
ok(all(v>0 for _,v in fr),"front face gaps "+", ".join(f"{k} {v:.2f}" for k,v in fr))
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
