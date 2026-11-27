"""206 panel, 18 HP Eurorack. Writes panel/206_panel.svg (artwork), 206_drill.svg (holes+bodies), 206_review.svg (both). mm, origin top-left.
Colours map to a PCB panel: black mask, white silk, gold = exposed copper."""
import math, pathlib, sys
W,H=91.30,128.5; X=[round(9.65+12*i,2) for i in range(7)]; CX=X[3]; CH=[X[0],X[1],X[2],X[4],X[5],X[6]]
Y_OUT,Y_FAD,Y_PRG,Y_MON,Y_IN=22,53,84,98,111
OUT=["1–3","1–3","ALL","MON","ALL","4–6","4–6"]
SLOT=(3,37.5); TRAVEL=30; SCREW=[(x,y) for x in(7.5,7.5+15*5.08) for y in(3,125.5)]
BG,SILK,AU="#17181a","#f2f0ea","#c9a24b"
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
def art():
    o=[Rr(0,0,W,H,.4,BG)]
    o+=[T(13,9,"206",5,w=700,a="start"),T(78.3,9,"DUAL MIXER",3,a="end",sp=.35)]
    bus=31.2; link=28.8
    for g in(CH[:3],CH[3:]): o.append(L(g[0],bus,g[2],bus))
    for x in CH: o+= [L(x,bus,x,Y_FAD-20),L(x,Y_FAD+20,x,Y_MON+5.2),L(x,Y_MON+7.2,x,Y_IN)]
    for x in CH: o.append(L(x,bus,x,Y_OUT))
    o+= [L(X[2],link,CX-1.4,link),L(CX+1.4,link,X[4],link)]
    o+= [f'<path d="M{CX-1.4} {link} A1.4 1.4 0 0 1 {CX+1.4} {link}" fill="none" stroke="{SILK}" stroke-width=".35"/>']
    # monitor bus (gold)
    my=Y_MON+6.2; o.append(L(CX,Y_OUT,CX,my,AU,.5)); o.append(L(CH[0]-5.2,my,CH[5]+5.2,my,AU,.5))
    for k,x in enumerate(CH):
        q=-1 if k<3 else 1; o.append(f'<path d="M{x+5.2*q} {my} V{Y_MON} H{x+3*q}" fill="none" stroke="{AU}" stroke-width=".5" stroke-linecap="round"/>')
    for a,b in((0,1),(2,2),(4,4),(5,6)): o.append(Rr(X[a]-5.4,11.8,X[b]-X[a]+10.8,15.3,1.6,AU))
    o.append(Rr(CX-5.4,11.8,10.8,15.3,1.6,BG,AU,.5))
    for x,s in(((X[0]+X[1])/2,"1–3"),(X[2],"ALL"),(X[4],"ALL"),((X[5]+X[6])/2,"4–6")): o.append(T(x,16,s,3.1,BG,w=700))
    o.append(T(CX,16,"MON",3.1,AU,w=700))
    for t,s in((1,"0"),(.9,"2"),(.75,"5"),(.5,"9"),(.25,"14"),(.1,"21"),(0,"∞")):
        y=fy(t)
        for x in CH: o+= [L(x-4.6,y,x-3.4,y,w=.25),L(x+3.4,y,x+4.6,y,w=.25)]
        for dx in(-4.2,4.2): o.append(T(CX+dx,y+.8,s,2.2,w=500))
    for y,s in((Y_PRG,"PROGRAM"),(Y_MON,"MONITOR")):
        o+= [Rr(CX-6.3,y-5.4,12.6,10.8,0,BG),T(CX,y+.8,s,2.3,SILK if s[0]=="P" else AU,w=700,sp=.15),T(CX,y-3.1,"on",2,w=500),T(CX,y+4.9,"off",2,w=500)]
    for i,x in enumerate(CH): o+= [T(x,Y_IN+8.2,str(i+1),3.2,w=700)]
    o.append(T(CX,Y_IN+1,"IN",3,w=700)); o.append(T(CX,123.3,"HISTORIC SERIES",1.9,w=500,sp=.4))
    return "".join(o)
def holes(f,s="none"):
    o=[C(x,y,1.6,f,s) for x,y in SCREW]+[C(x,Y_OUT,3.1,f,s) for x in X]
    for x in CH: o+= [Rr(x-SLOT[0]/2,Y_FAD-SLOT[1]/2,*SLOT,1.5,f,s),C(x,Y_PRG,3.1,f,s),C(x,Y_MON,3.1,f,s),C(x,Y_IN,3.1,f,s)]
    return "".join(o)
def parts():
    o=[]
    for x,y in SCREW: o+= [C(x,y,2.8,"#b9bcc0","#77797c"),L(x-1.5,y,x+1.5,y,"#555",.5),L(x,y-1.5,x,y+1.5,"#555",.5)]
    for x,y in[(x,Y_OUT) for x in X]+[(x,Y_IN) for x in CH]: o+= [C(x,y,4,"#c3c6ca","#808388"),C(x,y,2.9,"#8e9196","#6d7074"),C(x,y,1.8,"#050505")]
    pos=(1,.75,.5,.9,.6,.25)
    for i,x in enumerate(CH):
        y=fy(pos[i]); o+= [Rr(x-1.5,Y_FAD-SLOT[1]/2,*SLOT,1.5,"#050505"),Rr(x-3,y-4.5,6,9,.8,"#e9e7e0","#8b8a86",.25),L(x-2.8,y,x+2.8,y,"#17181a",.6)]
        for yy,on in((Y_PRG,i!=4),(Y_MON,i==1)):
            d=-3.6 if on else 3.6; o+= [C(x,yy,3.9,"#b4b7bb","#77797c"),C(x,yy,2.6,"#8d9095"),f'<line x1="{x}" y1="{yy}" x2="{x}" y2="{yy+d}" stroke="#e3e5e8" stroke-width="2.4" stroke-linecap="round"/>',C(x,yy+d,1.35,"#f6f7f8","#8b8e92",.25)]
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
out=pathlib.Path(__file__).resolve().parents[1]/"panel"
def save(n,vb,body): x,y,w,h=vb; (out/n).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="{x} {y} {w} {h}">{body}</svg>')
save("206_panel.svg",(0,0,W,H),art()+holes("#fff")); save("206_drill.svg",(-12,-8,W+16,H+28),Rr(-12,-8,W+16,H+28,0,"#fff")+drill())
save("206_review.svg",(-8,-12,W*2+42,H+36),Rr(-8,-12,W*2+42,H+36,0,"#dcdad4")+art()+parts()+f'<g transform="translate({W+24},0)">{Rr(-13,-9,W+18,H+30,1,"#fff")}{drill()}</g>')
sys.exit(bool(err))
