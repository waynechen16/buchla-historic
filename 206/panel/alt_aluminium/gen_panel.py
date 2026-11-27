"""206 panel, 18 HP Eurorack. Writes panel/206_panel.svg (artwork), 206_drill.svg (holes+bodies), 206_review.svg (both). mm, origin top-left.
Natural anodised aluminium, two-colour print (black + blue). Original artwork in a 1970s instrument idiom; no logos."""
import math, pathlib, sys
W,H=91.30,128.5; X=[round(9.65+12*i,2) for i in range(7)]; CX=X[3]; CH=[X[0],X[1],X[2],X[4],X[5],X[6]]
Y_OUT,Y_FAD,Y_PRG,Y_MON,Y_IN=22,53,84,98,111
OUT=["1–3","1–3","ALL","MON","ALL","4–6","4–6"]
SLOT=(3,37.5); TRAVEL=30; SCREW=[(x,y) for x in(7.5,7.5+15*5.08) for y in(3,125.5)]
BG,SILK,AU="#d3d5d6","#1c1d1f","#1f4e9c"
# ---- mechanical check (PTA3043 45x9, MTS-102 7.9x13.2, PJ398SM 9x10.5 + lug) ----
B=[]
for i,x in enumerate(X): B.append((f"OUT{i+1}",x-4.5,Y_OUT-6.5,x+4.5,Y_OUT+6))
for i,x in enumerate(CH):
    n=i+1; B+= [(f"RV{n}",x-5,Y_FAD-23,x+5,Y_FAD+23),(f"SWP{n}",x-3.95,Y_PRG-6.6,x+3.95,Y_PRG+6.6),(f"SWM{n}",x-3.95,Y_MON-6.6,x+3.95,Y_MON+6.6),(f"IN{n}",x-4.5,Y_IN-6,x+4.5,Y_IN+6.5)]
err=[]
for i,a in enumerate(B):
    if a[1]<2 or a[3]>W-2 or a[2]<10.5 or a[4]>118: err.append(f"{a[0]} outside board zone")
    for b in B[i+1:]:
        if a[1]<b[3] and b[1]<a[3] and a[2]<b[4] and b[2]<a[4]: err.append(f"{a[0]} x {b[0]}")
gaps=[("jack-fader",Y_FAD-23-(Y_OUT+6)),("fader-PROG",Y_PRG-6.6-(Y_FAD+23)),("PROG-MON",Y_MON-Y_PRG-13.2),("MON-jack",Y_IN-6-(Y_MON+6.6))]
print("overlaps:",err or "none"); print("vertical gaps mm:",", ".join(f"{n} {g:.1f}" for n,g in gaps)); print("edge margin mm: %.2f"%(X[0]-5))
# ---- drawing helpers ----
def T(x,y,s,z,fill=SILK,a="middle",w=600,sp=0): return f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica Neue,Helvetica,Arial" font-size="{z}" font-weight="{w}" fill="{fill}" text-anchor="{a}" letter-spacing="{sp}">{s}</text>'
def L(x1,y1,x2,y2,c=SILK,w=.35,d=""): return f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" stroke-width="{w}" stroke-linecap="round" {f"stroke-dasharray=\'{d}\'" if d else ""}/>'
def C(x,y,r,f="none",s="none",w=.3): return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{w}"/>'
def Rr(x,y,w,h,r,f="none",s="none",sw=.3): return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def fy(t): return Y_FAD+TRAVEL/2-TRAVEL*t
def up(x,y,c=SILK): return f'<path d="M{x-.9:.2f} {y+1.9:.2f} L{x:.2f} {y:.2f} L{x+.9:.2f} {y+1.9:.2f}Z" fill="{c}"/>'
def art():
    o=[Rr(0,0,W,H,.3,BG)]
    o+=[T(CX,8.4,"DUAL MIXER",3.2,w=500,sp=.7),L(17,11,74.3,11,w=.2)]
    for a,b,n in((0,1,"1–3"),(2,2,"all"),(4,4,"all"),(5,6,"4–6")):
        o+= [Rr(X[a]-5.3,12.8,X[b]-X[a]+10.6,14.4,2.6,"none",SILK,.28),T((X[a]+X[b])/2,16.2,n,2.5,w=500,sp=.15)]
    o+= [Rr(CX-5.3,12.8,10.6,14.4,2.6,"none",AU,.28),T(CX,16.2,"monitor",2.1,AU,w=500)]
    for x in X: o.append(C(x,Y_OUT,4.4,"none",AU if x==CX else SILK,.22))
    bus,link=32.2,30.5
    for g in(CH[:3],CH[3:]): o.append(L(g[0],bus,g[2],bus,w=.28))
    for x in CH: o+= [L(x,bus,x,28.4,w=.28),up(x,27.3),L(x,bus,x,Y_FAD-18.75,w=.28)]
    o+= [L(X[2],link,CX-1.1,link,w=.28),L(CX+1.1,link,X[4],link,w=.28),f'<path d="M{CX-1.1} {link} A1.1 1.1 0 0 1 {CX+1.1} {link}" fill="none" stroke="{SILK}" stroke-width=".28"/>']
    for x in(X[2],X[4]): o.append(C(x,link,.5,SILK))
    # fader scales: ticks at the calculated dB positions
    for x in CH:
        for k in(0,1,2.5,5,7.5,9,10):
            y=fy(k/10); r=1.5 if k%5==0 else 1.0
            o+= [L(x-2.6-r,y,x-2.6,y,w=.2),L(x+2.6,y,x+2.6+r,y,w=.2)]
    for t,n in((1,"0"),(.9,"2"),(.75,"5"),(.5,"9"),(.25,"14"),(.1,"21"),(0,"∞")):
        for dx in(-4.6,4.6): o.append(T(CX+dx,fy(t)+.75,n,2,w=400))
    # input to fader
    my=Y_MON+6.2
    for x in CH: o+= [L(x,Y_PRG-4,x,73.3,w=.28),up(x,71.95),L(x,Y_PRG+4,x,Y_MON-4,w=.28),L(x,Y_MON+4,x,my-.8,w=.28),L(x,my+.8,x,Y_IN-4.2,w=.28)]
    # monitor bus (blue)
    o+= [L(CX,a,CX,b,AU,.35) for a,b in((my,my-1),(Y_MON-5.6,Y_PRG+5.6),(Y_PRG-5.6,29.0))]
    o+= [up(CX,27.3,AU),L(CH[0]-5.2,my,CH[5]+5.2,my,AU,.35)]
    for k,x in enumerate(CH):
        q=-1 if k<3 else 1; o.append(f'<path d="M{x+5.2*q:.2f} {my} V{Y_MON+1.4:.2f} a1.4 1.4 0 0 {1 if q<0 else 0} {-1.4*q} -1.4 H{x+4.1*q:.2f}" fill="none" stroke="{AU}" stroke-width=".35"/>')
    for y,n,c in((Y_PRG,"program",SILK),(Y_MON,"monitor",AU)):
        o+= [T(CX,y+.75,n,2.5,c,w=500,sp=.1),T(CX,y-3.2,"on",1.8,w=400),T(CX,y+4.6,"off",1.8,w=400)]
    for i,x in enumerate(CH): o+= [C(x,Y_IN,4.4,"none",SILK,.22),T(x,Y_IN+8.3,str(i+1),3,w=500)]
    o+= [T(CX,Y_IN+.8,"in",2.5,w=500),L(17,121,74.3,121,w=.2),T(CX,125.6,"206",3.6,w=500,sp=.5)]
    return "".join(o)
def holes(f,s="none"):
    o=[C(x,y,1.6,f,s) for x,y in SCREW]+[C(x,Y_OUT,3.1,f,s) for x in X]
    for x in CH: o+= [Rr(x-SLOT[0]/2,Y_FAD-SLOT[1]/2,*SLOT,1.5,f,s),C(x,Y_PRG,3.1,f,s),C(x,Y_MON,3.1,f,s),C(x,Y_IN,3.1,f,s)]
    return "".join(o)
DEFS='<defs><linearGradient id="al" x1="0" y1="0" x2="1" y2="0.25"><stop offset="0" stop-color="#fff" stop-opacity=".30"/><stop offset=".45" stop-color="#000" stop-opacity=".05"/><stop offset=".7" stop-color="#fff" stop-opacity=".28"/><stop offset="1" stop-color="#000" stop-opacity=".10"/></linearGradient><linearGradient id="ch" x1="0" x2="1"><stop offset="0" stop-color="#8b8f94"/><stop offset=".4" stop-color="#fdfdfd"/><stop offset="1" stop-color="#6f7378"/></linearGradient><linearGradient id="bl" x1="0" x2="1"><stop offset="0" stop-color="#1b4a94"/><stop offset=".45" stop-color="#3f7fd6"/><stop offset="1" stop-color="#173f80"/></linearGradient></defs>'
def metal():
    o=[DEFS]
    for k in range(int(H/.5)):
        v=(k*7919)%17/17; o.append(f'<rect x="0" y="{k*.5:.1f}" width="{W}" height=".25" fill="{"#fff" if k%2 else "#000"}" opacity="{.02+.05*v:.3f}"/>')
    return "".join(o)+f'<rect width="{W}" height="{H}" fill="url(#al)"/>'
def hexn(x,y,r): return '<polygon points="'+" ".join(f"{x+r*math.cos(math.pi/3*k):.2f},{y+r*math.sin(math.pi/3*k):.2f}" for k in range(6))+'" fill="url(#ch)" stroke="#62666b" stroke-width=".2"/>'
def parts():
    o=[]
    for x,y in SCREW: o+= [C(x,y,2.7,"url(#ch)","#6b6e72",.2),L(x-1.5,y,x+1.5,y,"#3d3f42",.5),L(x,y-1.5,x,y+1.5,"#3d3f42",.5)]
    for x,y in[(x,Y_OUT) for x in X]+[(x,Y_IN) for x in CH]: o+= [C(x,y,3.9,"url(#ch)","#5f6368",.2),C(x,y,2.9,"#a5a9ae","#75797e",.2),C(x,y,1.8,"#060606")]
    pos=(1,.75,.5,.9,.6,.25)
    for i,x in enumerate(CH):
        y=fy(pos[i]); o+= [Rr(x-1.5,Y_FAD-SLOT[1]/2,*SLOT,1.5,"#0b0b0c","#777b80",.2),Rr(x-2.6,y-4.4,6,9,.7,"#000")[:-2]+' opacity=".22"/>',Rr(x-3,y-4.5,6,9,.7,"url(#bl)","#12336a",.2),L(x-2.8,y,x+2.8,y,"#fff",.5)]
        for yy,on in((Y_PRG,i!=4),(Y_MON,i==1)):
            d=-3.4 if on else 3.4
            o+= [hexn(x,yy,4),C(x,yy,2.5,"#9ea2a7","#6b6f74",.2),f'<polygon points="{x-.8},{yy} {x+.8},{yy} {x+1.5},{yy+d} {x-1.5},{yy+d}" fill="url(#ch)" stroke="#62666b" stroke-width=".15"/>',C(x,yy+d,1.5,"#eceef0","#73777c",.2)]
    return "".join(o)
def drill():
    k="#1b4f8a"; o=[Rr(0,0,W,H,0,"#fff","#111",.3),L(0,10.5,W,10.5,"#999",.15,"1 1"),L(0,118,W,118,"#999",.15,"1 1")]
    for n,x1,y1,x2,y2 in B: o.append(Rr(x1,y1,x2-x1,y2-y1,.3,"#e8eef6","#9bb3d1",.2))
    o.append(holes("#fff","#111"))
    for n,x1,y1,x2,y2 in B:
        o.append(T((x1+x2)/2,(y1+y2)/2+.6,n,1.7,k,w=500) if not n.startswith("RV") else T((x1+x2)/2,Y_FAD-20.2,n,1.7,k,w=500))
    for i,x in enumerate(X): o+= [L(x,-1,x,-3,k,.2),T(x,-4,f"{x:.2f}",1.9,k,w=500)]
    for y in(3,Y_OUT,Y_FAD,Y_PRG,Y_MON,Y_IN,125.5): o+= [L(-1,y,-3,y,k,.2),T(-4,y+.7,f"{y:g}",1.9,k,"end",500)]
    for x in(7.5,83.7): o+= [L(x,H+1,x,H+3,k,.2),T(x,H+5.5,f"{x:.2f}",1.9,k,w=500)]
    o.append(T(CX,H+5.5,"91.30 × 128.50 (18 HP)",2.2,k))
    o+= [T(0,H+10+3.4*i,s,2.1,"#333","start",500) for i,s in enumerate(("Jacks, toggles Ø6.2 · screws Ø3.2 · fader slots 3 × 37.5","Blue = component bodies: PTA3043, MTS-102, PJ398SM","Dashed = assumed board zone 10.5–118 mm"))]
    return "".join(o)
def metal_art(): a=art(); k=a.index('/>')+2; return a[:k]+metal()+a[k:]
out=pathlib.Path(__file__).resolve().parents[1]/"panel"
def save(n,vb,body): x,y,w,h=vb; (out/n).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="{x} {y} {w} {h}">{body}</svg>')
save("206_panel.svg",(0,0,W,H),art()+holes("#fff")); save("206_drill.svg",(-12,-8,W+16,H+28),Rr(-12,-8,W+16,H+28,0,"#fff")+drill())
save("206_review.svg",(-8,-12,W*2+42,H+36),Rr(-8,-12,W*2+42,H+36,0,"#dcdad4")+metal_art()+parts()+f'<g transform="translate({W+24},0)">{Rr(-13,-9,W+18,H+30,1,"#fff")}{drill()}</g>')
sys.exit(bool(err))
