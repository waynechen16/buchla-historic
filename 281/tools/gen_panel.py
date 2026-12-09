"""281 panel mockup, 16 HP Eurorack, following the original Buchla 281 faceplate (photos supplied 2026-11-30; SPEC 6).
Four channel rows A-D, then a bottom strip with QUADRATURE and OR'S. Writes panel/281_review.svg and .png (cairosvg):
rendered panel on the left, drill / body clearance drawing on the right. mm, origin top-left. Text is outlined with fontTools.
Buchla banana colours become printed rings around 3.5 mm jacks: orange pulse in, black CV in, red pulse out, blue CV out
(mock-up only: the PCB panel in the series style "score" has white ink only, see tools/gen_panel_pcb.py).
Also writes panel/281_panel_ink.json for tools/gen_panel_pcb.py: lettering outlines, ink lines, stroked symbols, rings,
scale dots and the cut-outs (as 292)."""
import json, math, pathlib, subprocess, sys
from fontTools.ttLib import TTFont, TTCollection
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.basePen import BasePen
class Flat(BasePen):
    """glyph outline -> closed polylines (curves cut into 8 pieces), for the PCB panel (as 258 / 292)"""
    def __init__(s,gs,out): super().__init__(gs); s.out,s.c=out,None
    def _moveTo(s,p): s.c=[p]; s.out.append(s.c)
    def _lineTo(s,p): s.c.append(p)
    def _curveToOne(s,a,b,c):
        p0=s.c[-1]; s.c+=[tuple((1-t)**3*p0[i]+3*(1-t)**2*t*a[i]+3*(1-t)*t*t*b[i]+t**3*c[i] for i in(0,1)) for t in(k/8 for k in range(1,9))]
    def _qCurveToOne(s,a,b):
        p0=s.c[-1]; s.c+=[tuple((1-t)**2*p0[i]+2*(1-t)*t*a[i]+t*t*b[i] for i in(0,1)) for t in(k/8 for k in range(1,9))]
    def _closePath(s): s.c=None
INKPOLY,LINES,POLYS,RINGS,DOTS,FILLS=[],[],[],[],[],[]   # for the PCB panel: glyph outlines (bold, contours), lines (x1,y1,x2,y2,w), polylines (pts,w), rings (x,y,r,w), dots (x,y,r)
W,H=80.90,128.5; CX=W/2
# ---- geometry (2026-11-30: KiCad jack courtyard, LEDs as 0805 under 2 mm light pipes) ----
DJ=6.25; P=23.2; YC=[21.5+P*i for i in range(4)]       # channel rows; jacks at yc -/+ DJ, 2.5 mm free between them for the pipe
XI,XI2,XK=(8.9,22.4),22.4,(36.1,58.9); XO=72.0           # inputs (left, right), mode switch, attack/decay knobs, outs
DSW=-5.35                                                # mode switch below the jack line: centred between the jack courtyards (SPEC 8.2)
XL=(69.0,75.0)                                           # amber quadrature lamp, red channel lamp (0805 + 2 mm light pipe)
RULES=[6.0]+[y+12.5 for y in YC]+[121.0]
YB=RULES[4]                                              # top of the bottom strip
XQ=(5.5,16.5); YQ=114.0; XDIV=21.4                       # quadrature toggles, divider
KB,KD=(44.4,109.2),(31.4,113.2)                          # OR'S level knobs, staggered as on the original (2026-12-08): B upper right, D lower left
JAB,JCD=(72.0,108.6),(58.9,114.0)                       # OR'S outputs: A|B upper right in the OUTS column, C|D lower left
PWRL=(23.7,108.0)                                       # power lamp, white 0805 + 2 mm pipe: where the original's CONTROL "remote" lamp was (user 2026-12-08, not the series spot)
BOARD=(9.5,119.0); XM=1.0                                # assumed board edges (rails) and side margin
SCREW=[(x,y) for x in(7.5,7.5+13*5.08) for y in(3,125.5)]; RACK=(5.6,3.2)
SKIRT,DOTR,SMALL,RING=6.3,8.0,5.0,4.4; R_TOG,R_JACK,R_PIPE=2.5,3.1,1.0
INK,AL="#1f4389","#d9d7d1"
ORANGE,BLACK,RED,BLUE="#f0641e","#1a1a1a","#d8232a","#2f7fd0"
JACKS=[]                                                 # (name, x, y, ring colour, S-pad side: -1 left, +1 right)
for c,y in zip("ABCD",YC):
    JACKS+= [(f"TRIG {c}",XI[0],y+DSW,ORANGE,-1),(f"ATK CV {c}",XI[0],y+DJ,BLACK,-1),(f"DEC CV {c}",XI[1],y+DJ,BLACK,1),
             (f"PULSE {c}",XO,y-DJ,RED,1),(f"OUT {c}",XO,y+DJ,BLUE,1)]
JACKS+= [("A|B",*JAB,BLUE,1),("C|D",*JCD,BLUE,-1)]
# ---- mechanical check (board side): jacks turned 90 deg, KiCad WQP-PJ398SM courtyard 10 x 14.4 with the bushing 7.9 from the
#      S-pad end; Alpha RV09AF-40: courtyard 14.7 x 11.9 (fp_281.py; shaft 7.0 from the pins; attack pins right, decay and OR'S pins up,
#      as placed by gen_pcb.py); toggle 5.08 x 8.14 (2MS1 size, ON-ON-ON part TBD, SPEC 8.2);
#      light pipe 2.0 mm over an 0805 LED: 2.0 x 2.0 keep-out ----
TW,TH=2.54,4.07
B=[(n,x-(7.9 if s<0 else 6.5),y-5,x+(7.9 if s>0 else 6.5),y+5) for n,x,y,_,s in JACKS]
for c,y in zip("ABCD",YC):
    B+= [(f"RV {c} att",XK[0]-5.75,y-5.95,XK[0]+8.95,y+5.95),(f"RV {c} dec",XK[1]-5.95,y-8.95,XK[1]+5.95,y+5.75),(f"SW {c} body",XI2-5.965,y+DSW-6.45,XI2+5.965,y+DSW+6.45)]   # Salecom T812 soldered to the board (2026-12-09)
    B+= [(f"PIPE {c}{i}",x-1,y-1,x+1,y+1) for i,x in enumerate(XL)]
B+= [("PIPE PWR",PWRL[0]-1,PWRL[1]-1,PWRL[0]+1,PWRL[1]+1)]
B+= [(f"SWQ{i}",x-TW,YQ-TH,x+TW,YQ+TH) for i,x in enumerate(XQ)]+[(f"RV OR{i}",x-5.95,y-8.95,x+5.95,y+5.75) for i,(x,y) in enumerate((KB,KD))]
err=[]
for i,a in enumerate(B):
    if a[1]<XM or a[3]>W-XM or a[2]<BOARD[0] or a[4]>BOARD[1]: err.append(f"{a[0]} outside board zone")
    for b in B[i+1:]:
        if a[1]<b[3] and b[1]<a[3] and a[2]<b[4] and b[2]<a[4]: err.append(f"{a[0]} x {b[0]}")
# panel front: jack colour rings, knob scales, toggle nuts, pipes
FR=[(x,y,RING) for _,x,y,_,_ in JACKS]+[(x,y,DOTR+.45) for x in XK for y in YC]+[(XI2,y+DSW,4.62) for y in YC]+[(x,y,1.25) for x in XL for y in YC]
FR+= [(x,YQ,4.0) for x in XQ]+[(x,y,SMALL) for x,y in(KB,KD)]+[(*PWRL,1.25)]
for i,(x1,y1,r1) in enumerate(FR):
    for x2,y2,r2 in FR[i+1:]:
        if math.hypot(x1-x2,y1-y2)<r1+r2+.3: err.append(f"front ({x1},{y1}) x ({x2},{y2})")
# power lamp vs ink: the OR'S label below it (cap 2.0, 6.0 wide, centred 76.3, baseline YQ+0.9, 12 deg slant) and the strip rule above
ORS=(76.3-3.0-.5,119.4-2.0,76.3+3.0+.5,119.4)
if PWRL[0]-1.25-XDIV<1.0: err.append('power lamp on the divider')
d=math.hypot(max(ORS[0]-PWRL[0],0,PWRL[0]-ORS[2]),max(ORS[1]-PWRL[1],0,PWRL[1]-ORS[3]))-1.25
if d<1.0: err.append(f"power lamp {d:.2f} mm from OR'S")
if PWRL[1]-1.25-YB<1.0: err.append("power lamp on the strip rule")
print("overlaps:",err or "none")
# ---- outlined text (from 206/tools/gen_panel.py) ----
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
def L(x1,y1,x2,y2,c=INK,w=.5,d=""): return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" stroke-width="{w}" stroke-linecap="round"'+(f' stroke-dasharray="{d}"' if d else "")+'/>'
def P(pts,c=INK,w=.35,f="none"): return f'<path d="M'+" L".join(f"{x:.2f} {y:.2f}" for x,y in pts)+f'" fill="{f}" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
def C(x,y,r,f="none",s="none",w=.3): return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{w}"/>'
def R(x,y,w,h,r=0,f="none",s="none",sw=.3): return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def IL(x1,y1,x2,y2,w=.5): LINES.append((x1,y1,x2,y2,w)); return L(x1,y1,x2,y2,INK,w)          # ink that also goes to the PCB panel
def IP(pts,w=.35): POLYS.append(([(round(x,4),round(y,4)) for x,y in pts],w)); return P(pts,INK,w)
def IR(x,y,r,w=.3): RINGS.append((x,y,r,w)); return C(x,y,r,"none",INK,w)
def ID(x,y,r): DOTS.append((round(x,4),round(y,4),r)); return C(x,y,r,INK)
def quad(p0,q,p1,n=12): return [tuple((1-t)**2*p0[i]+2*t*(1-t)*q[i]+t*t*p1[i] for i in(0,1)) for t in(k/n for k in range(n+1))]
ANG=[-150+30*i for i in range(11)]                       # 11 scale dots; .001 / .03 / .3 / 10 printed as on the original
def scale(x,y):
    o=[ID(x+DOTR*math.sin(math.radians(a)),y-DOTR*math.cos(math.radians(a)),.42) for a in ANG]
    return "".join(o)+text(".03",x-6.3,y-6.9,1.45)+text(".3",x+6.5,y-6.9,1.45)+text(".001",x-6.3,y+9.85,1.45)+text("10",x+6.5,y+9.85,1.45)
def orgate(x,y,s=1.0):   # OR symbol, inputs on the left, output at (x+5s, y)
    a,b,c=(x,y-2*s),(x,y+2*s),(x+5*s,y)
    return IP(quad(a,(x+1.3*s,y),b)+quad(b,(x+3.6*s,y+2*s),c)[1:]+quad(c,(x+3.6*s,y-2*s),a)[1:])
def zig(x1,x2,y,n=4,h=.7): return IP([(x1,y)]+[(x1+(x2-x1)*(i+.5)/n,y+(h if i%2 else -h)) for i in range(n)]+[(x2,y)])
LR=1.5
def letter(c,x,y): return IR(x,y,LR,.3)+text(c,x+.1,y+.9,1.8,skew=0)      # circled letter, 2026-12-08 enlarged (r 1.25 -> 1.5)
def ink():
    o=[IL(0,y,W,y) for y in RULES]+[IL(XDIV,YB,XDIV,RULES[-1])]
    o.append(text("QUAD FUNCTION GENERATOR MODEL 281",CX,4.35,1.5,52.0,FUT,0,.17,hs=1.12))
    o+= [text("INPUTS",(XI[0]+XI[1])/2,9.2,2.0,10.5),text("ATTACK",XK[0],9.2,2.0,10.5),text("DECAY",XK[1],9.2,2.0,9.5),text("OUTS",XO,9.2,2.0,7.0)]
    for c,y in zip("ABCD",YC):
        o+= [scale(x,y) for x in XK]
        o+= [text("attack",XI[0],y+11.95,1.2,font=FUT,bold=.06,hs=1.0),text("decay",XI[1],y+11.95,1.2,font=FUT,bold=.06,hs=1.0)]
        o.append(text(c,(XL[0]+XL[1])/2,y+.9,1.8))
        xs,ym=15.85,y+DSW                                 # mode symbols: cycle (up), transient, sustain (down)
        o+= [IP([(xs-1.6,ym-1.6),(xs-.8,ym-3.4),(xs,ym-1.6),(xs+.8,ym-3.4),(xs+1.6,ym-1.6)]),IP([(xs-.8,ym+.9),(xs,ym-.9),(xs+.8,ym+.9)]),
             IP([(xs-1.6,ym+3.5),(xs-.9,ym+1.9),(xs+.9,ym+1.9),(xs+1.6,ym+3.5)])]
    # bottom strip: QUADRATURE (A-B, C-D) and OR'S; the original CONTROL remote/local block is not built (SPEC 6)
    o+= [text("QUADRATURE",(XQ[0]+XQ[1])/2,YB+2.9,1.8,17.5)]
    for x,(a,b) in zip(XQ,("AB","CD")): o+= [letter(a,x-2.6,YB+5.0),IL(x-1.1,YB+5.0,x+1.1,YB+5.0,.3),letter(b,x+2.6,YB+5.0)]
    # OR'S as on the original (2026-12-08 mock-up): B knob and A|B upper right, D knob and C|D lower left; the knob's
    # wiper leaves the knob to the right, bends down and crosses the resistor, open arrow head below it
    def gate(x,y,w,h):                                 # tall OR symbol, back at x, tip at (x+w, y)
        a,b,c=(x,y-h/2),(x,y+h/2),(x+w,y)
        return IP(quad(a,(x+.36*w,y),b,16)+quad(b,(x+.5*w,y+h/2),c,16)[1:]+quad(c,(x+.5*w,y-h/2),a,16)[1:])
    def back(x,y,w,h,dy): t=(dy+h/2)/h; return x+2*t*(1-t)*.36*w
    def wiper(p0,h,q,p1,l=1.3,hw=.6):                  # line, then a solid triangle head at p1
        pts=[p0]+quad(h,q,p1,40); d=lambda a,b: math.hypot(a[0]-b[0],a[1]-b[1])
        k=next(i for i in range(len(pts)) if d(pts[i],p1)<=l); ux,uy=(p1[0]-pts[k][0])/d(pts[k],p1),(p1[1]-pts[k][1])/d(pts[k],p1)
        bx,by=p1[0]-l*ux,p1[1]-l*uy; tri=[(bx-hw*uy,by+hw*ux),p1,(bx+hw*uy,by-hw*ux)]
        FILLS.append([(round(x,4),round(y,4)) for x,y in tri])
        return IP(pts[:k]+[(bx,by)])+P(tri+[tri[0]],INK,.05,INK)
    def arc(k,hx,hy):                                  # the same wiper curve for both: starts outside the knob's gold ring (PCB panel), bend, head 5.0 below
        return ((k[0]+math.sqrt((SMALL+1.1)**2-(hy-k[1])**2),hy),(hx,hy),(hx+3.0,hy),(hx+4.2,hy+5.0))
    def group(gx,gy,gw,gh,j,top,bot,ltop,lbot,z0,z1,wp):
        o=[gate(gx,gy,gw,gh),IP([(gx+gw,gy),(j[0]-math.sqrt(RING**2-(j[1]-gy)**2)-.25,gy)])]
        yt,yb=gy-1.4,gy+1.4
        o+= [letter(top,*ltop),IP([(ltop[0]+LR,yt),(back(gx,gy,gw,gh,-1.4),yt)])]
        o+= [letter(bot,*lbot),IP([(lbot[0]+LR,yb),(z0,yb)]),zig(z0,z1,yb,6,.6),IP([(z1,yb),(back(gx,gy,gw,gh,1.4),yb)])]
        return o+[wiper(*wp)]
    o+= group(61.6,107.3,2.8,5.4,JAB,"A","B",(57.9,105.9),(51.2,108.7),53.6,56.9,
              arc(KB,51.0,105.9))
    o+= group(48.6,117.4,3.0,5.8,JCD,"C","D",(45.4,116.0),(36.9,118.8),39.5,43.4,
              arc(KD,37.76,115.5))
    o.append(text("OR'S",76.3,119.4,2.0,6.0))
    return "".join(o)
def holes(f,s="none"):
    o=[R(x-RACK[0]/2,y-RACK[1]/2,*RACK,RACK[1]/2,f,s) for x,y in SCREW]
    o+= [C(x,y,3.6,f,s) for x in XK for y in YC]+[C(x,y,3.6,f,s) for x,y in(KB,KD)]          # 9 mm pot bushing M7
    o+= [C(XI2,y+DSW,3.2,f,s) for y in YC]+[C(x,YQ,R_TOG,f,s) for x in XQ]
    o+= [C(x,y,R_PIPE,f,s) for x in XL for y in YC]+[C(*PWRL,R_PIPE,f,s)]+[C(x,y,R_JACK,f,s) for _,x,y,_,_ in JACKS]
    return "".join(o)
def grad(i,st,v=0): return f'<linearGradient id="{i}" x1="0" y1="0" x2="{0 if v else 1}" y2="{1 if v else 0}">'+"".join(f'<stop offset="{a}" stop-color="{c}"/>' for a,c in st)+'</linearGradient>'
def rad(i,st,cx=.38,cy=.32,r=.75): return f'<radialGradient id="{i}" cx="{cx}" cy="{cy}" r="{r}">'+"".join(f'<stop offset="{a}" stop-color="{c}"/>' for a,c in st)+'</radialGradient>'
DEFS=("<defs>"+grad("ch",[(0,"#87837b"),(.4,"#f7f5f0"),(1,"#6e6a63")])+grad("nk",[(0,"#a59d90"),(.45,"#e6e0d4"),(1,"#7c7568")])
      +grad("tl",[(0,"#8d8a84"),(.4,"#f2f1ee"),(1,"#77746e")])+grad("ye",[(0,"#d9a91e"),(.4,"#ffe479"),(1,"#cf9d17")])
      +grad("sh",[(0,"#ffffff"),(.5,"#d9d7d1"),(1,"#bdbab2")],1)
      +rad("sk",[(0,"#4f8fe0"),(.7,"#1f5fb8"),(1,"#163f80")])+rad("cap",[(0,"#ffffff"),(.55,"#d6d6d6"),(1,"#8f8f8f")],.35,.3,.8)
      +rad("ledr",[(0,"#ffb3a8"),(.45,"#e3261b"),(1,"#7a0d07")],.4,.35,.7)+rad("ledo",[(0,"#9a4b44"),(1,"#3d0a07")],.4,.35,.7)
      +rad("ledw",[(0,"#ffffff"),(.5,"#eef3ff"),(1,"#8e97aa")],.4,.35,.7)+rad("leda",[(0,"#ffe8a0"),(.45,"#f0a81c"),(1,"#8a5306")],.4,.35,.7)+rad("ledao",[(0,"#a07a3a"),(1,"#4a3008")],.4,.35,.7)
      +"</defs>")
def metal():
    o=[R(0,0,W,H,.2,"url(#sh)")]
    for k in range(int(W/.3)):
        v=(k*7919)%23/23; o.append(f'<rect x="{k*.3:.1f}" y="0" width=".15" height="{H}" fill="{"#fff" if k%2 else "#000"}" opacity="{.01+.05*v:.3f}"/>')
    return "".join(o)
def hexn(x,y,r,f="url(#nk)",a=.2): return '<polygon points="'+" ".join(f"{x+r*math.cos(math.pi/3*k+a):.2f},{y+r*math.sin(math.pi/3*k+a):.2f}" for k in range(6))+f'" fill="{f}" stroke="#5f5a51" stroke-width=".2"/>'
def shade(x,y,r,dx=.3,dy=.45,o=.28): return C(x+dx,y+dy,r,"#000").replace('/>',f' opacity="{o}"/>')
def bknob(x,y,ang,r=SKIRT,cap=4.0):   # Buchla-style blue skirt, aluminium cap, white pointer
    a=math.radians(ang); s,c=math.sin(a),-math.cos(a); px,py=x+s*(r-.6),y+c*(r-.6); qx,qy=-c,s
    o=[shade(x,y,r),C(x,y,r,"url(#sk)","#123a78",.2),C(x,y,cap+.9,"#2a64b8","#173f7e",.25)]
    o+= [L(x+(cap+.35)*math.cos(t),y+(cap+.35)*math.sin(t),x+(cap+.85)*math.cos(t),y+(cap+.85)*math.sin(t),"#14386f",.18) for t in(k*math.pi/18 for k in range(36))]
    o+= [shade(x,y,cap,.15,.25,.35),C(x,y,cap,"url(#cap)","#7a7a7a",.2)]
    if r>5.5: o.append(f'<path d="M{px:.2f} {py:.2f} L{x+s*(r-2.6)+qx*.9:.2f} {y+c*(r-2.6)+qy*.9:.2f} L{x+s*(r-2.6)-qx*.9:.2f} {y+c*(r-2.6)-qy*.9:.2f} Z" fill="#fff"/>')
    else: o.append(L(x+s*1.2,y+c*1.2,x+s*(cap-.5),y+c*(cap-.5),"#5a1a12",.5))
    return "".join(o)
def toggle(x,y,g,e,pos,tip=None):   # pos: -1 up, 0 centre, 1 down
    o=[hexn(x,y,4.0,a=.5),C(x,y,2.4,"url(#ch)","#5f5a51",.2),C(x,y,1.9,"#1a1917")]
    if pos==0: o.append(C(x,y,1.35,g,e,.2))
    else: o.append(f'<path d="M{x-.9:.2f} {y} L{x+.9:.2f} {y} L{x+1.2:.2f} {y+pos*2.9:.2f} L{x-1.2:.2f} {y+pos*2.9:.2f} Z" fill="{g}" stroke="{e}" stroke-width=".2"/>'+C(x,y+pos*3.0,1.35,tip or g,e,.2))
    return "".join(o)
def led(x,y,on,amber=False):
    f=("url(#leda)" if on else "url(#ledao)") if amber else ("url(#ledr)" if on else "url(#ledo)")
    return C(x,y,R_PIPE+.25,"#3a3a3a","#888",.12)+C(x,y,R_PIPE,f)+(C(x,y,2.2,"#ffb020" if amber else "#ff3b2b").replace('/>',' opacity=".22"/>') if on else "")
def jack(x,y,col):
    return "".join([C(x,y,RING,col),C(x,y,4.05,"#e9e6df"),C(x,y,4,"url(#nk)","#6b665c",.2),hexn(x,y,3.9),C(x,y,2.75,"#cfc8bb","#7b7569",.2),C(x,y,2.2,"url(#ch)","#5c574e",.2),C(x,y,1.5,"#0b0a09")])
def parts():
    o=[R(x-RACK[0]/2,y-RACK[1]/2,*RACK,RACK[1]/2,"#1d1c1a","#8d897f",.5) for x,y in SCREW]
    for i,y in enumerate(YC):
        o+= [bknob(XK[0],y,(-150,-40,25,110)[i]),bknob(XK[1],y,(-10,95,-120,40)[i])]
        o.append(toggle(XI2,y+DSW,"url(#tl)","#55524c",(-1,0,1,-1)[i],"#c8322a"))
        o+= [led(XL[0],y,(1,1,0,0)[i],True),led(XL[1],y,(1,0,1,0)[i])]
    for x,pos in zip(XQ,(1,1)): o.append(toggle(x,YQ,"url(#tl)","#55524c",pos,"#f2c01c"))
    o+= [bknob(*KB,-35,SMALL,3.6),bknob(*KD,20,SMALL,3.6)]
    o.append(C(*PWRL,R_PIPE+.25,"#3a3a3a","#888",.12)+C(*PWRL,R_PIPE,"url(#ledw)")+C(*PWRL,2.2,"#ffffff").replace('/>',' opacity=".25"/>'))   # power lamp, lit
    o+= [jack(x,y,c) for _,x,y,c,_ in JACKS]
    return "".join(o)
def drill():
    k="#1b4f8a"; o=[R(0,0,W,H,0,"#fff","#111"),L(0,BOARD[0],W,BOARD[0],"#999",.15,"1 1"),L(0,BOARD[1],W,BOARD[1],"#999",.15,"1 1")]
    o+= [R(x1,y1,x2-x1,y2-y1,.3,"#e8eef6","#9bb3d1",.2) for _,x1,y1,x2,y2 in B]+[holes("#fff","#111")]
    for x in(XI[0],XI[1],XK[0],XK[1],XO): o+= [L(x,-1,x,-2.5,k,.2),T(x,-3.3,f"{x:g}",1.8)]
    for x in(*XQ,PWRL[0],KD[0],KB[0],JCD[0],JAB[0]): o+= [L(x,H+1,x,H+2.5,k,.2),T(x,H+4.5,f"{x:g}",1.8)]
    for y in(3,*YC,108.6,114,125.5): o+= [L(-1,y,-2.5,y,k,.2),T(-3.2,y+.6,f"{y:g}",1.8,k,"end")]
    o+= [T(0,H+9+3.2*i,s,2,"#333","start") for i,s in enumerate((f"{W:.2f} x {H} (16 HP) · after the original 281 faceplate",
        "Jacks Ø6.2 · mode Ø6.35 · toggles Ø5.0 · pots Ø7.2 · light pipes Ø2.0 over 0805 LEDs",
        "Blue = KiCad courtyards: WQP-PJ398SM turned 90°, Alpha 9 mm,",
        "mode: Salecom T812 on the board, pipes · dashed = rails"))]
    return "".join(o)
out=pathlib.Path(__file__).resolve().parents[1]/"panel"; out.mkdir(exist_ok=True)
INK_SVG=ink()
CUT=[("slot",x,y,*RACK) for x,y in SCREW]+[("c",x,y,3.6) for x in XK for y in YC]+[("c",x,y,3.6) for x,y in(KB,KD)]
CUT+= [("c",XI2,y+DSW,3.2) for y in YC]+[("c",x,YQ,R_TOG) for x in XQ]+[("c",x,y,R_PIPE) for x in XL for y in YC]+[("c",*PWRL,R_PIPE)]
CUT+= [("c",x,y,R_JACK) for _,x,y,_,_ in JACKS]
(out/"281_panel_ink.json").write_text(json.dumps({"W":W,"H":H,"glyphs":INKPOLY,"lines":LINES,"polys":POLYS,"rings":RINGS,"dots":DOTS,"fills":FILLS,"cuts":CUT,
    "jacks":[(n,x,y) for n,x,y,_,_ in JACKS]}))
vb=(-8,-12,W*2+44,H+36)
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{vb[2]}mm" height="{vb[3]}mm" viewBox="{" ".join(map(str,vb))}">'+DEFS+R(*vb,0,"#3b2a22")+metal()+INK_SVG+parts()+f'<g transform="translate({W+24},0)">{R(-13,-9,W+18,H+30,1,"#fff")}{drill()}</g></svg>'
(out/"281_review.svg").write_text(svg)
subprocess.run(["/opt/homebrew/bin/cairosvg",str(out/"281_review.svg"),"-o",str(out/"281_review.png"),"--output-width","2400"],check=True,capture_output=True)
sys.exit(bool(err))
