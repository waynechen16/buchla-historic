"""206 panel, 16 HP Eurorack, following the proportions of the original 4U faceplate (measured from the owner's photo).
Writes panel/206_panel.svg (print + holes), 206_drill.svg, 206_review.svg. mm, origin top-left. Text is converted to outlines; needs fontTools."""
import math, pathlib, sys
from fontTools.ttLib import TTFont, TTCollection
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.basePen import BasePen
import json
class Flat(BasePen):
    """glyph outline -> list of closed polylines (curves cut into 8 straight pieces), for the PCB panel"""
    def __init__(s,gs,out): super().__init__(gs); s.out=out; s.c=None
    def _moveTo(s,p): s.c=[p]; s.out.append(s.c)
    def _lineTo(s,p): s.c.append(p)
    def _curveToOne(s,a,b,c):
        p0=s.c[-1]; s.c+= [tuple((1-t)**3*p0[i]+3*(1-t)**2*t*a[i]+3*(1-t)*t*t*b[i]+t**3*c[i] for i in(0,1)) for t in(k/8 for k in range(1,9))]
    def _qCurveToOne(s,a,b):
        p0=s.c[-1]; s.c+= [tuple((1-t)**2*p0[i]+2*(1-t)*t*a[i]+t*t*b[i] for i in(0,1)) for t in(k/8 for k in range(1,9))]
    def _closePath(s): s.c=None
INKPOLY=[]   # [(bold, [contour,...])] in panel mm, collected while ink() runs
W,H=80.90,128.5; CX=W/2
CH=[round(CX+d,2) for d in(-30.15,-18.65,-7.15,7.15,18.65,30.15)]; OX=[round(CX+d,2) for d in(-30.15,-18.65,-5.75,5.75,18.65,30.15)]
Y_OUT,Y_FAD,Y_PRG,Y_MON,Y_IN=16.5,54.3,88.9,99.9,110.8
BOARD=(10.0,118.8)   # assumed PCB top/bottom edge
SLOT=(3.5,52.5); CAP=(4.0,8.0); TRAVEL=45; SCREW=[(x,y) for x in(7.5,7.5+13*5.08) for y in(3,125.5)]; RACK=(5.6,3.2)   # rack holes: horizontal slots (w x h) so the panel finds the rail thread
TRIM=[]   # the original's six faceplate screws are left out (2026-11-26): panel and board are held by the jack and toggle nuts
GUIDE=(7.0,55.2,2.4,2.0)   # slot lights (2026-11-27): clear acrylic light guide behind each slot (w x h, inner slot width, thickness); slot 3.5 wide so 0.55 mm of guide edge shows each side; 55.2 long (2026-12-06, was 54.5): 1.35 mm of acrylic at each end of the inner slot
HDR=(1.9,89.5)   # panel-light connector 2x2 (2026-11-27): pin 1 (V-) of the board header J15 / panel socket, left of PROGRAM 1; pin 3 (V+) 2.54 mm below; pins 2/4 (NC) 2.54 mm right
RULES=[6.0,23.4,81.6,94.5,105.7,121.0]
INK,AL="#1f4389","#d9d7d1"
# ---- mechanical check (PTA4543 60x9.4 with lugs, Dailywell 2MS1 5.08x8.13, WQP518MA 9x10.5 + lug; toggle nut 8.0 across corners) ----
TW,TH,R_TOG=2.54,4.07,2.5
B=[(f"OUT{i+1}",x-4.5,Y_OUT-6,x+4.5,Y_OUT+6.5) for i,x in enumerate(OX)]
for i,x in enumerate(CH):
    n=i+1; B+= [(f"RV{n}",x-4.7,Y_FAD-30,x+4.7,Y_FAD+30),(f"SWP{n}",x-TW,Y_PRG-TH,x+TW,Y_PRG+TH),(f"SWM{n}",x-TW,Y_MON-TH,x+TW,Y_MON+TH),(f"IN{n}",x-4.5,Y_IN-6,x+4.5,Y_IN+6.5)]
err=[]
for i,a in enumerate(B):
    if a[1]<2 or a[3]>W-2 or a[2]<BOARD[0] or a[4]>BOARD[1]: err.append(f"{a[0]} outside board zone")
    for b in B[i+1:]:
        if a[1]<b[3] and b[1]<a[3] and a[2]<b[4] and b[2]<a[4]: err.append(f"{a[0]} x {b[0]}")
print("overlaps:",err or "none")
print("gaps mm: jack-fader %.1f, fader-PROG %.1f, PROG-MON %.1f, MON-jack %.1f, fader-fader %.1f"%(Y_FAD-30-Y_OUT-6.5,Y_PRG-TH-Y_FAD-30,Y_MON-Y_PRG-2*TH,Y_IN-6-Y_MON-TH,CH[1]-CH[0]-9.4))
# ---- outlined text: cap height + total width set the tracking ----
SF="/System/Library/Fonts/Supplemental/"
DIN=TTFont(SF+"DIN Condensed Bold.ttf"); FUT=TTCollection(SF+"Futura.ttc").fonts[0]
def text(s,cx,base,cap,width=None,font=DIN,skew=math.tan(math.radians(12)),bold=.1,fill=INK,hs=1.13):
    gs,cm=font.getGlyphSet(),font.getBestCmap(); gl=[cm[ord(c)] for c in s]
    bp=BoundsPen(gs); gs[cm[ord("H")]].draw(bp); k=cap/bp.bounds[3]
    def bb(g): p=BoundsPen(gs); gs[g].draw(p); return p.bounds or (0,0,0,0)
    q=k*hs; adv=[gs[g].width*q for g in gl]; lsb=bb(gl[0])[0]*q; rsb=adv[-1]-bb(gl[-1])[2]*q; nat=sum(adv)-lsb-rsb
    tr=(width-nat)/(len(s)-1) if width and len(s)>1 else 0; w=width if width and len(s)>1 else nat
    x=cx-w/2-lsb-skew*cap/2; d=[]
    for g,a in zip(gl,adv):
        sp=SVGPathPen(gs,ntos=lambda v:f"{v:.3f}"); gs[g].draw(TransformPen(sp,(q,0,skew*k,-k,x,base))); d.append(sp.getCommands())
        cs=[]; gs[g].draw(TransformPen(Flat(gs,cs),(q,0,skew*k,-k,x,base))); INKPOLY.append((bold,[[(round(u,4),round(v,4)) for u,v in c] for c in cs if len(c)>2])); x+=a+tr
    st=f' stroke="{fill}" stroke-width="{bold}" stroke-linejoin="round"' if bold else ""
    return f'<path d="{" ".join(d)}" fill="{fill}"{st}/>'
def T(x,y,s,z,fill="#1b4f8a",a="middle"): return f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica" font-size="{z}" fill="{fill}" text-anchor="{a}">{s}</text>'
def L(x1,y1,x2,y2,c=INK,w=.5,d=""): return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" stroke-width="{w}"'+(f' stroke-dasharray="{d}"' if d else "")+'/>'
def C(x,y,r,f="none",s="none",w=.3): return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{w}"/>'
def R(x,y,w,h,r=0,f="none",s="none",sw=.3): return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def ink():
    o=[L(0,y,W,y) for y in RULES]
    o+= [L(OX[i],Y_OUT,OX[i+1],Y_OUT) for i in(0,2,4)]
    o.append(text("DUAL MIXER MODEL 206",CX,4.35,1.5,34.9,FUT,0,.17,hs=1.12))
    o+= [text("OUTPUTS",CX,10.3,2.35,13.1),text("1-3",(OX[0]+OX[1])/2,10.7,2.35,4.8),text("4-6",(OX[4]+OX[5])/2,10.7,2.35,5.6),text("all",CX,22.2,2.0,3.6)]
    o.append(text("LEVEL",CX,26.9,2.2,7.6))
    o+= [text(str(i+1),x,26.9,2.2) for i,x in enumerate(CH)]
    o+= [text("PROGRAM",CX,84.4,1.9,11.4),text("MONITOR",CX,96.6,1.6,8.4),text("INPUTS",CX,118.9,2.3,10.8)]
    return "".join(o)
def holes(f,s="none",trim=True):
    o=[R(x-RACK[0]/2,y-RACK[1]/2,*RACK,RACK[1]/2,f,s) for x,y in SCREW]+[C(x,Y_OUT,3.1,f,s) for x in OX]+([C(x,y,1.1,f,s) for x,y in TRIM] if trim else [])
    for x in CH: o+= [R(x-SLOT[0]/2,Y_FAD-SLOT[1]/2,*SLOT,1,f,s),C(x,Y_PRG,R_TOG,f,s),C(x,Y_MON,R_TOG,f,s),C(x,Y_IN,3.1,f,s)]
    return "".join(o)
def grad(i,st,v=0): return f'<linearGradient id="{i}" x1="0" y1="0" x2="{0 if v else 1}" y2="{1 if v else 0}">'+"".join(f'<stop offset="{a}" stop-color="{c}"/>' for a,c in st)+'</linearGradient>'
DEFS="<defs>"+grad("ch",[(0,"#87837b"),(.4,"#f7f5f0"),(1,"#6e6a63")])+grad("nk",[(0,"#a59d90"),(.45,"#e6e0d4"),(1,"#7c7568")])+grad("bl",[(0,"#16386f"),(.4,"#4f78bb"),(1,"#13305f")])+grad("tl",[(0,"#23486a"),(.4,"#6f93ad"),(1,"#1d3d5b")])+grad("ye",[(0,"#d9a91e"),(.4,"#ffe479"),(1,"#cf9d17")])+grad("sh",[(0,"#ffffff"),(.5,"#d9d7d1"),(1,"#bdbab2")],1)+"</defs>"
def metal():
    o=[R(0,0,W,H,.2,"url(#sh)")]
    for k in range(int(W/.3)):
        v=(k*7919)%23/23; o.append(f'<rect x="{k*.3:.1f}" y="0" width=".15" height="{H}" fill="{"#fff" if k%2 else "#000"}" opacity="{.01+.05*v:.3f}"/>')
    return "".join(o)
def hexn(x,y,r,f="url(#nk)",a=.2): return '<polygon points="'+" ".join(f"{x+r*math.cos(math.pi/3*k+a):.2f},{y+r*math.sin(math.pi/3*k+a):.2f}" for k in range(6))+f'" fill="{f}" stroke="#5f5a51" stroke-width=".2"/>'
def parts():
    o=[R(x-RACK[0]/2,y-RACK[1]/2,*RACK,RACK[1]/2,"#1d1c1a","#8d897f",.5) for x,y in SCREW]
    for x,y in TRIM: o+= [C(x,y,2,"#c9c5bb","#77736a",.25),L(x-1,y,x+1,y,"#3a3733",.45),L(x,y-1,x,y+1,"#3a3733",.45)]
    for x,y in[(x,Y_OUT) for x in OX]+[(x,Y_IN) for x in CH]: o+= [C(x,y,4,"url(#nk)","#6b665c",.2),hexn(x,y,3.9),C(x,y,2.75,"#cfc8bb","#7b7569",.2),C(x,y,2.2,"url(#ch)","#5c574e",.2),C(x,y,1.5,"#0b0a09")]
    for x in CH:
        o+= [R(x-SLOT[0]/2,Y_FAD-SLOT[1]/2,*SLOT,SLOT[0]/2,"#fff7df","#b9b5aa",.15),R(x-GUIDE[2]/2,Y_FAD-SLOT[1]/2,GUIDE[2],SLOT[1],GUIDE[2]/2,"#141311"),R(x-CAP[0]/2,Y_FAD+TRAVEL/2-CAP[1]/2,*CAP,1.2,"url(#bl)","#0f274f",.2)]
        for y,g,e in((Y_PRG,"url(#tl)","#16324c"),(Y_MON,"url(#ye)","#a87c0c")):
            o+= [hexn(x,y,4.0,a=.5),C(x,y,2.4,"url(#ch)","#5f5a51",.2),C(x,y,1.9,"#1a1917"),f'<path d="M{x-1.1:.2f} {y} L{x+1.1:.2f} {y} L{x+1.8:.2f} {y+3.4} A1.8 1.8 0 0 1 {x-1.8:.2f} {y+3.4} Z" fill="{g}" stroke="{e}" stroke-width=".2"/>']
    return "".join(o)
def drill():
    k="#1b4f8a"; o=[R(0,0,W,H,0,"#fff","#111"),L(0,BOARD[0],W,BOARD[0],"#999",.15,"1 1"),L(0,BOARD[1],W,BOARD[1],"#999",.15,"1 1")]
    o+= [R(x1,y1,x2-x1,y2-y1,.3,"#e8eef6","#9bb3d1",.2) for _,x1,y1,x2,y2 in B]+[holes("#fff","#111")]
    o+= [T((a+c)/2,Y_FAD-28 if n[0]=="R" else (b+d)/2+.6,n,1.7,k) for n,a,b,c,d in B]
    for x in OX: o+= [L(x,-1,x,-2.5,k,.2),T(x,-3.3,f"{x:.2f}",1.8)]
    for x in CH: o+= [L(x,H+1,x,H+2.5,k,.2),T(x,H+4.5,f"{x:.2f}",1.8)]
    for y in(3,Y_OUT,Y_FAD,Y_PRG,Y_MON,Y_IN,125.5): o+= [L(-1,y,-2.5,y,k,.2),T(-3.2,y+.6,f"{y:g}",1.8,k,"end")]
    o+= [T(0,H+9+3.2*i,s,2,"#333","start") for i,s in enumerate((f"{W:.2f} x {H} (16 HP) · top: outputs x, bottom: channels x",f"Jacks Ø6.2 · toggles Ø5.0 · slots {SLOT[0]:g} x {SLOT[1]:g} (lit, guide slot {GUIDE[2]:g}) · fader cap 4 x 8","Rack slots 5.6 x 3.2, x 7.50 / 73.54 · panel held by jack and toggle nuts","Blue = bodies: PTA4543, 2MS1, WQP518MA · dashed = assumed board edge"))]
    return "".join(o)
out=pathlib.Path(__file__).resolve().parents[1]/"panel"
def save(n,vb,body): x,y,w,h=vb; (out/n).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="{x} {y} {w} {h}">{body}</svg>')
save("206_panel.svg",(0,0,W,H),R(0,0,W,H,0,AL)+ink()+holes("#fff"))
# ink for the PCB panel (tools/gen_panel_pcb.py): glyph contours, straight lines, cut-outs
LINES=[(0,y,W,y,.5) for y in RULES]+[(OX[i],Y_OUT,OX[i+1],Y_OUT,.5) for i in(0,2,4)]
CUT=[("slot",x,y,*RACK) for x,y in SCREW]+[("c",x,Y_OUT,3.1) for x in OX]+[("c",x,y,1.1) for x,y in TRIM]+[("slot",x,Y_FAD,*SLOT) for x in CH]+[("c",x,y,R_TOG) for x in CH for y in(Y_PRG,Y_MON)]+[("c",x,Y_IN,3.1) for x in CH]
(out/"206_panel_ink.json").write_text(json.dumps({"W":W,"H":H,"glyphs":INKPOLY,"lines":LINES,"cuts":CUT,"guide":GUIDE,"slot":SLOT,"hdr":HDR,"ch":CH,"y_fad":Y_FAD}))
# ---- light guide (one per slot): laser-cut clear acrylic, drawing in mm (SVG + DXF), outline and inner slot ----
def stadium(cx,cy,w,h,n=24):
    """closed outline of a vertical rounded slot (w <= h), points clockwise"""
    r=w/2; t,u=cy-h/2+r,cy+h/2-r
    return [(cx+r*math.cos(math.pi+math.pi*k/n),t+r*math.sin(math.pi+math.pi*k/n)) for k in range(n+1)]+[(cx+r*math.cos(math.pi*k/n),u+r*math.sin(math.pi*k/n)) for k in range(n+1)]
def rrect(cx,cy,w,h,r=1.0,n=8):
    pts=[]
    for qx,qy,a0 in((cx+w/2-r,cy-h/2+r,-90),(cx+w/2-r,cy+h/2-r,0),(cx-w/2+r,cy+h/2-r,90),(cx-w/2+r,cy-h/2+r,180)):
        pts+= [(qx+r*math.cos(math.radians(a0+90*k/n)),qy+r*math.sin(math.radians(a0+90*k/n))) for k in range(n+1)]
    return pts
GW,GH,GS,GT=GUIDE; gcx,gcy=GW/2+2,GH/2+2
G_OUT=rrect(gcx,gcy,GW,GH); G_IN=stadium(gcx,gcy,GS,SLOT[1])
pl=lambda c:"M"+" L".join(f"{x:.3f},{y:.3f}" for x,y in c)+" Z"
note=[f"206 slot light guide, {GW:g} x {GH:g} mm, inner slot {GS:g} x {SLOT[1]:g}",f"clear cast acrylic {GT:g} mm, qty 6",
      "keep both faces and the outer edge polished","frost only the inner slot edge (#400-#800)","attach at the two ends only (optical tape breaks the light path)"]
gsvg=f'<path d="{pl(G_OUT)} {pl(G_IN)}" fill="none" stroke="#e00" stroke-width="0.1"/>'+"".join(f'<text x="{GW+6}" y="{6+4*i}" font-family="Helvetica" font-size="2.2" fill="#333">{t}</text>' for i,t in enumerate(note))
save("206_light_guide.svg",(0,0,GW+80,GH+4),gsvg)
def dxf(polys):
    o=["0","SECTION","2","ENTITIES"]
    for c in polys:
        for (x1,y1),(x2,y2) in zip(c,c[1:]+c[:1]): o+=["0","LINE","8","CUT","10",f"{x1:.4f}","20",f"{-y1:.4f}","11",f"{x2:.4f}","21",f"{-y2:.4f}"]
    return "\n".join(o+["0","ENDSEC","0","EOF"])+"\n"
(out/"206_light_guide.dxf").write_text(dxf([G_OUT,G_IN]))
dv=(-12,-7,W+16,H+28); save("206_drill.svg",dv,R(*dv,0,"#fff")+drill())
save("206_review.svg",(-8,-12,W*2+44,H+36),DEFS+R(-8,-12,W*2+44,H+36,0,"#3b2a22")+metal()+ink()+parts()+f'<g transform="translate({W+24},0)">{R(-13,-9,W+18,H+30,1,"#fff")}{drill()}</g>')
sys.exit(bool(err))
