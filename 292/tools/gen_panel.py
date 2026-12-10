"""292 panel mock-up (solid colours: PyMuPDF does not render SVG gradients), 16 HP Eurorack, following the Buchla 292C Classic Reissue faceplate
(buchla.com/product/292; same as the 1977 original in modularsynthesis.com/roman/buchla292c/292_qlpg.jpg): two staggered outputs per channel.
Writes panel/292_review.svg + .png (rendered panel | drill drawing), panel/292_panel_ink.json (lettering outlines, ink lines,
arrow heads and the cut-outs, for tools/gen_panel_pcb.py) and checks part clearances.
mm, origin top-left. Text is converted to outlines; needs fontTools (PNG also needs PyMuPDF)."""
import json, math, pathlib, sys
from fontTools.ttLib import TTFont, TTCollection
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.basePen import BasePen
class Flat(BasePen):
    """glyph outline -> closed polylines (curves cut into 8 pieces), for the PCB panel (as 258)"""
    def __init__(s,gs,out): super().__init__(gs); s.out,s.c=out,None
    def _moveTo(s,p): s.c=[p]; s.out.append(s.c)
    def _lineTo(s,p): s.c.append(p)
    def _curveToOne(s,a,b,c):
        p0=s.c[-1]; s.c+=[tuple((1-t)**3*p0[i]+3*(1-t)**2*t*a[i]+3*(1-t)*t*t*b[i]+t**3*c[i] for i in(0,1)) for t in(k/8 for k in range(1,9))]
    def _qCurveToOne(s,a,b):
        p0=s.c[-1]; s.c+=[tuple((1-t)**2*p0[i]+2*(1-t)*t*a[i]+t*t*b[i] for i in(0,1)) for t in(k/8 for k in range(1,9))]
    def _closePath(s): s.c=None
INKPOLY,LINES,FILLS=[],[],[]               # for the PCB panel: glyph outlines (bold, contours), ink lines (x1,y1,x2,y2,w), arrow heads
W,H=80.90,128.5; CX=W/2
COL=[23.9,38.3,52.7,67.1]                 # channel columns A-D (original: 0.30/0.48/0.66/0.83 of the width)
X_CV=8.0                                   # CV jacks, left column
Y_OU,Y_OL=16.5,29.5                         # outputs: upper row left of the channel line, lower row (and ALL) right of it
OUT_DX=3.6
Y_MODE,Y_IN=99.0,110.8                    # IN 110.8 / OUT 16.5 as 206: jack pads stay 0.4 mm inside the board
Y_CV=[43.5,57.5,74.5,88.5]                 # CV jacks A-D, >= 14 mm apart (stacked jack pads); gap between B and C for the label, as on the original
Y_KNOB=[44.5,58.3,72.1,85.9]               # knobs step down diagonally
KNOB_D,KNOB_CAP=16.0,9.0                   # knob skirt / cap diameter (front)
LED_DX,LED_DY=6.6,2.9                      # mode LEDs: right of the toggle, lopass above, gate below
RULES=[6.0,36.5,94.0,105.5,121.5]
BOARD=(10.0,118.8)                         # usable PCB height between the rails (as 206)
SCREW=[(x,y) for x in(7.5,7.5+13*5.08) for y in(3,125.5)]; RACK=(5.6,3.2)
INK,AL="#1f4389","#d9d7d1"
# ---------------- clearance check (rear bodies from the KiCad footprints, front nuts / knobs) ----------------
JB=(-4.5,-6.0,4.5,6.5)                     # WQP518MA body incl. lug (206)
PB=(-8.65,-6.41,5.1,6.41)                  # Alpha RD901F 9 mm pot, about the shaft, pins to the left
TB=(-2.54,-4.07,2.54,4.07)                 # Dailywell 2MS1 body
LB=(-1.9,-1.9,1.9,1.9)                     # mode LED: 3 mm light pipe, its 3.8 mm step against the panel back (user, 2026-12-10)
PL=(-1.0,-1.0,1.0,1.0)                     # power lamp: 0805 LED under a 2 mm light pipe
PWR_LED=(77.5,109.25)                      # series power lamp: the same spot on 258 / 281 / 292 (user, 2026-12-04)
rear=[("ALL",X_CV,Y_OL,JB)]+[(f"OUT {c}1",x-OUT_DX,Y_OU,JB) for c,x in zip("ABCD",COL)]+[(f"OUT {c}2",x+OUT_DX,Y_OL,JB) for c,x in zip("ABCD",COL)]
rear+= [(f"CV {c}",X_CV,y,JB) for c,y in zip("ABCD",Y_CV)]+[(f"POT {c}",x,y,PB) for c,x,y in zip("ABCD",COL,Y_KNOB)]
for c,x in zip("ABCD",COL): rear+= [(f"SW {c}",x,Y_MODE,TB),(f"LED LP {c}",x+LED_DX,Y_MODE-LED_DY,LB),(f"LED GATE {c}",x+LED_DX,Y_MODE+LED_DY,LB),(f"IN {c}",x,Y_IN,JB)]
rear+= [("PWR",*PWR_LED,PL)]
box=lambda n,x,y,b:(n,x+b[0],y+b[1],x+b[2],y+b[3])
RB=[box(*p) for p in rear]
def gap(a,b):
    dx=max(b[1]-a[3],a[1]-b[3]); dy=max(b[2]-a[4],a[2]-b[4])
    return math.hypot(max(dx,0),max(dy,0)) if dx>0 or dy>0 else max(dx,dy)
bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
g=min((gap(a,b),a[0],b[0]) for i,a in enumerate(RB) for b in RB[i+1:])
ok(g[0]>=0.3,f"rear bodies: min gap {g[0]:.2f} mm ({g[1]} - {g[2]})")
ok(min(b[2] for b in RB)>=BOARD[0] and max(b[4] for b in RB)<=BOARD[1],f"bodies inside board {BOARD}: {min(b[2] for b in RB):.2f}..{max(b[4] for b in RB):.2f}")
ok(min(b[1] for b in RB)>=0.5 and max(b[3] for b in RB)<=W-0.5,f"bodies inside panel width: {min(b[1] for b in RB):.2f}..{max(b[3] for b in RB):.2f}")
front=[(n,x,y,4.0) for n,x,y,b in rear if b in(JB,TB)]+[(n,x,y,KNOB_D/2) for n,x,y,b in rear if b is PB]+[(n,x,y,1.9) for n,x,y,b in rear if b is LB]+[(n,x,y,1.0) for n,x,y,b in rear if b is PL]
fg=min((math.hypot(a[1]-b[1],a[2]-b[2])-a[3]-b[3],a[0],b[0]) for i,a in enumerate(front) for b in front[i+1:])
ok(fg[0]>=0.8,f"front (nuts r4, knobs r{KNOB_D/2:g}, LED rims): min gap {fg[0]:.2f} mm ({fg[1]} - {fg[2]})")
# PCB pads of the jacks (WQP518MA footprint: T 4.92 above the barrel, TN 3.38 and S 6.48 below), pads of different jacks >= 0.5 mm apart
JP=[(n,x,y+dy,r) for n,x,y,b in rear if b is JB for dy,r in((-4.92,1.07),(3.38,1.07),(6.48,.97))]
pg=min((math.hypot(a[1]-c[1],a[2]-c[2])-a[3]-c[3],a[0],c[0]) for i,a in enumerate(JP) for c in JP[i+1:] if a[0]!=c[0])
ok(pg[0]>=0.5,f"jack pads (PCB): min gap {pg[0]:.2f} mm ({pg[1]} - {pg[2]})")
ok(all(abs(y-r)>4.5 for r in RULES for n,x,y,b in rear if b in(JB,TB) and n[:3]!="CV "),"no rule line runs under a nut")
# ---------------- outlined text (as 206) ----------------
SF="/System/Library/Fonts/Supplemental/"
DIN=TTFont(SF+"DIN Condensed Bold.ttf"); FUT=TTCollection(SF+"Futura.ttc").fonts[0]
def text(s,x0,base,cap,anchor="middle",font=DIN,skew=math.tan(math.radians(12)),bold=.1,fill=INK,hs=1.13,track=0):
    gs,cm=font.getGlyphSet(),font.getBestCmap(); gl=[cm[ord(c)] for c in s]
    bp=BoundsPen(gs); gs[cm[ord("H")]].draw(bp); k=cap/bp.bounds[3]; q=k*hs
    adv=[gs[g].width*q+track for g in gl]; w=sum(adv)-track
    x={"middle":x0-w/2,"start":x0,"end":x0-w}[anchor]-skew*cap/2; d=[]
    for gname,a in zip(gl,adv):
        sp=SVGPathPen(gs,ntos=lambda v:f"{v:.3f}"); gs[gname].draw(TransformPen(sp,(q,0,skew*k,-k,x,base))); d.append(sp.getCommands())
        cs=[]; gs[gname].draw(TransformPen(Flat(gs,cs),(q,0,skew*k,-k,x,base))); INKPOLY.append((bold,[[(round(u,4),round(v,4)) for u,v in c] for c in cs if len(c)>2])); x+=a
    st=f' stroke="{fill}" stroke-width="{bold}" stroke-linejoin="round"' if bold else ""
    return f'<path d="{" ".join(d)}" fill="{fill}"{st}/>'
def L(x1,y1,x2,y2,c=INK,w=.45,d=""): return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" stroke-width="{w}"'+(f' stroke-dasharray="{d}"' if d else "")+'/>'
def P(pts,c=INK,w=.45): return f'<polyline points="{" ".join(f"{x:.2f},{y:.2f}" for x,y in pts)}" fill="none" stroke="{c}" stroke-width="{w}"/>'
def C(x,y,r,f="none",s="none",w=.3): return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{w}"/>'
def R(x,y,w,h,r=0,f="none",s="none",sw=.3): return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def T(x,y,s,z,fill="#1b4f8a",a="middle"): return f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica" font-size="{z}" fill="{fill}" text-anchor="{a}">{s}</text>'
def arrow(x,y):
    FILLS.append([(round(x-.9,3),round(y+1.8,3)),(x,y),(round(x+.9,3),round(y+1.8,3))])
    return f'<path d="M{x-.9:.2f} {y+1.8:.2f} L{x:.2f} {y:.2f} L{x+.9:.2f} {y+1.8:.2f} Z" fill="{INK}"/>'
def line(x1,y1,x2,y2,w=.45):                # an ink line that also goes to the PCB panel
    LINES.append((x1,y1,x2,y2,w)); return L(x1,y1,x2,y2,w=w)
def ink():
    o=[line(0,y,W,y) for y in RULES]
    o.append(text("QUAD LOPASS GATE MODEL 292C",CX,4.35,1.5,"middle",FUT,0,.17,hs=1.12,track=.55))
    o+= [text("SIGNAL",2.6,13.2,2.3,"start"),text("OUTPUTS",2.6,16.5,2.3,"start"),text("all",X_CV+5.2,34.9,2.0,"start")]
    for x in COL: o+= [line(x,Y_IN,x,Y_OL+5.0),arrow(x,Y_OL+4.7)]                  # channel lines, input up past the rule to just under the lower outputs
    for c,y,ky,x in zip("ABCD",Y_CV,Y_KNOB,COL):                                    # CV jack -> its knob
        o+= ([line(X_CV,y,X_CV,ky)] if abs(ky-y)>.1 else [])+[line(X_CV,ky,x-KNOB_D/2-.6,ky),text(c,X_CV+5.4,ky-1.0,2.2,"start")]   # ends at the knob skirt
    o+= [text(s,2.6,64.0+3.2*i,2.3,"start") for i,s in enumerate(("CONTROL","VOLTAGE","INPUTS"))]
    o+= [text("zero",COL[3]-7.8,Y_KNOB[3]+5.8,1.9,"end"),text("max",W-1.5,Y_KNOB[3]+5.8,1.9,"end")]       # beside the knob skirt, as on the reissue
    o+= [text(ch,2.6+1.3*i,96.6+2.5*i,2.2,"start") for i,ch in enumerate("MODE")]
    o+= [text(s,9.0,97.0+2.5*i,1.9,"start") for i,s in enumerate(("lopass","combo","gate"))]
    o+= [text("SIGNAL",2.6,109.8,2.3,"start"),text("INPUTS",2.6,113.1,2.3,"start")]
    o+= [text(c,x-6.6,Y_IN+1.0,2.2) for c,x in zip("ABCD",COL)]
    return "".join(o)
def holes(f,s="none"):
    o=[R(x-RACK[0]/2,y-RACK[1]/2,*RACK,RACK[1]/2,f,s) for x,y in SCREW]
    o+= [C(x,y,3.1,f,s) for n,x,y,b in rear if b is JB]+[C(x,y,3.6,f,s) for n,x,y,b in rear if b is PB]
    o+= [C(x,y,2.5,f,s) for n,x,y,b in rear if b is TB]+[C(x,y,1.55,f,s) for n,x,y,b in rear if b is LB]+[C(x,y,1.0,f,s) for n,x,y,b in rear if b is PL]
    return "".join(o)
def grad(i,st,v=0): return f'<linearGradient id="{i}" x1="0" y1="0" x2="{0 if v else 1}" y2="{1 if v else 0}">'+"".join(f'<stop offset="{a}" stop-color="{c}"/>' for a,c in st)+'</linearGradient>'
DEFS="<defs>"+grad("ch",[(0,"#87837b"),(.4,"#f7f5f0"),(1,"#6e6a63")])+grad("nk",[(0,"#a59d90"),(.45,"#e6e0d4"),(1,"#7c7568")])+grad("tl",[(0,"#16386f"),(.4,"#4f78bb"),(1,"#13305f")])+grad("sh",[(0,"#ffffff"),(.5,"#d9d7d1"),(1,"#bdbab2")],1)
DEFS+='<radialGradient id="kb" cx=".4" cy=".35" r=".75"><stop offset="0" stop-color="#3f6fc2"/><stop offset=".7" stop-color="#1d4796"/><stop offset="1" stop-color="#0f2b63"/></radialGradient>'
DEFS+='<radialGradient id="kc" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#c9c7c1"/><stop offset="1" stop-color="#8a877f"/></radialGradient>'
DEFS+='<radialGradient id="led" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="#ff8a7a"/><stop offset=".5" stop-color="#b3221a"/><stop offset="1" stop-color="#5c0c08"/></radialGradient></defs>'
def metal():
    o=[R(0,0,W,H,.2,AL)]
    for k in range(int(W/.3)):
        v=(k*7919)%23/23; o.append(f'<rect x="{k*.3:.1f}" y="0" width=".15" height="{H}" fill="{"#fff" if k%2 else "#000"}" opacity="{.01+.05*v:.3f}"/>')
    return "".join(o)
def hexn(x,y,r,a=.2): return '<polygon points="'+" ".join(f"{x+r*math.cos(math.pi/3*k+a):.2f},{y+r*math.sin(math.pi/3*k+a):.2f}" for k in range(6))+'" fill="#c9c3b7" stroke="#5f5a51" stroke-width=".2"/>'
def parts():
    o=[R(x-RACK[0]/2,y-RACK[1]/2,*RACK,RACK[1]/2,"#1d1c1a","#8d897f",.5) for x,y in SCREW]
    for n,x,y,b in rear:
        if b is JB: o+= [C(x,y,4,"#c9c3b7","#6b665c",.2),hexn(x,y,3.9),C(x,y,2.75,"#cfc8bb","#7b7569",.2),C(x,y,2.2,"#e4e1da","#5c574e",.2),C(x,y,1.5,"#0b0a09")]
        if b is TB: o+= [hexn(x,y,4.0,.5),C(x,y,2.4,"#e4e1da","#5f5a51",.2),C(x,y,1.9,"#1a1917"),f'<path d="M{x-1.1:.2f} {y} L{x+1.1:.2f} {y} L{x+1.6:.2f} {y-3.4} A1.6 1.6 0 0 0 {x-1.6:.2f} {y-3.4} Z" fill="#3b63a8" stroke="#0f274f" stroke-width=".2"/>']
        if b is LB: o+= [C(x,y,1.9,"#3a0b08","#2a2826",.2),C(x,y,1.5,"#b3221a")]
        if b is PL: o+= [C(x,y,1.0,"#e8f0ff","#2a2826",.15)]
        if b is PB:
            r=KNOB_D/2; a=math.radians(225)                              # pointer at 7 o'clock (zero)
            o+= [C(x+.5,y+.7,r,"#000000",w=0).replace('fill="#000000"','fill="#000" opacity=".25"'),C(x,y,r,"#24519f","#0c234f",.25),C(x,y,KNOB_CAP/2,"#dcdad4","#6d6a63",.2)]
            o+= [f'<path d="M{x+(r-.6)*math.cos(a):.2f} {y-(r-.6)*math.sin(a):.2f} l{1.1*math.cos(a+2.2):.2f} {-1.1*math.sin(a+2.2):.2f} l{-1.1*math.cos(a+2.2)+1.1*math.cos(a-2.2):.2f} {1.1*math.sin(a+2.2)-1.1*math.sin(a-2.2):.2f} Z" fill="#fff"/>']
    return "".join(o)
def drill():
    k="#1b4f8a"; o=[R(0,0,W,H,0,"#fff","#111"),L(0,BOARD[0],W,BOARD[0],"#999",.15,"1 1"),L(0,BOARD[1],W,BOARD[1],"#999",.15,"1 1")]
    o+= [R(b[1],b[2],b[3]-b[1],b[4]-b[2],.3,"#e8eef6","#9bb3d1",.2) for b in RB]
    o+= [C(x,y,KNOB_D/2,"none","#d08a2a",.25) for n,x,y,b in rear if b is PB]
    o+= [holes("#fff","#111")]
    o+= [T((b[1]+b[3])/2,(b[2]+b[4])/2+.6 if not b[0].startswith("LED") else b[2]-.4,b[0].replace("LED ",""),1.4,k) for b in RB]
    for x in [X_CV]+COL+[x+d for x in COL for d in(-OUT_DX,OUT_DX)]: o+= [L(x,-1,x,-2.5,k,.2),T(x,-3.3,f"{x:.1f}",1.8)]
    for y in sorted({3,Y_OU,Y_OL,*Y_CV,*Y_KNOB,Y_MODE,Y_IN,125.5}): o+= [L(-1,y,-2.5,y,k,.2),T(-3.2,y+.6,f"{y:g}",1.6,k,"end")]
    o+= [T(0,H+8+3.2*i,s,2,"#333","start") for i,s in enumerate((f"{W:.2f} x {H} (16 HP) · columns A-D 14.4 mm apart",
        f"Jacks Ø6.2 · pots Ø7.2 · toggles Ø5.0 · LED light pipes Ø3.1 · power light pipe Ø2.0 · knob Ø{KNOB_D:g} (orange)","Blue = rear bodies: WQP518MA, Alpha 9 mm pot, 2MS1, 3 mm light pipe step","Dashed = usable board height 10.0-118.8 (as 206)"))]
    return "".join(o)
out=pathlib.Path(__file__).resolve().parents[1]/"panel"; out.mkdir(exist_ok=True)
vb=(-8,-12,W*2+44,H+36)
CUT=[("slot",x,y,*RACK) for x,y in SCREW]+[("c",x,y,{JB:3.1,PB:3.6,TB:2.5,LB:1.55,PL:1.0}[b]) for n,x,y,b in rear]
INK_SVG=ink()
(out/"292_panel_ink.json").write_text(json.dumps({"W":W,"H":H,"glyphs":INKPOLY,"lines":LINES,"paths":[],"fills":FILLS,"cuts":CUT}))
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{vb[2]}mm" height="{vb[3]}mm" viewBox="{" ".join(map(str,vb))}">'+DEFS+R(*vb,0,"#3b2a22")+metal()+INK_SVG+parts()+f'<g transform="translate({W+24},0)">{R(-13,-9,W+18,H+30,1,"#fff")}{drill()}</g></svg>'
(out/"292_review.svg").write_text(svg)
try:
    import fitz
    doc=fitz.open(stream=svg.encode(),filetype="svg"); doc[0].get_pixmap(dpi=200).save(out/"292_review.png"); print("wrote",out/"292_review.png")
except ImportError: print("PyMuPDF not available: SVG only")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
