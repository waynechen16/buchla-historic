"""281 PCB placement plan (before gen_pcb): which part goes on which board, the panel parts with their real pads, and a first
packing of every SMD part into its zone. Run with KiCad's own python3. Writes docs/281_pcb_plan.svg/.png.
Two boards, both drawn as seen from the FRONT, panel mm (origin panel top-left), same coordinates as gen_panel.py:
  panel board (10 mm behind the panel): jacks, knobs, switches, LEDs on the front; SMD on the back in three zones per channel
      (trigger input, knob dividers, outputs), kept off every through-hole pad.
  main board (11 mm behind the panel board, plain 2.54 header + socket): the four channel cores, OR'S, reference, power;
      everything on the rear face so the trimmers and the power header can be reached.
PROPOSED panel changes (not yet in gen_panel.py; the knob footprint with pins and lugs is 13.84 x 12.91, not 9.8 x 11):
  attack knobs pins-right, decay knobs pins-up at x 58.9, OR'S knobs pins-up at x 26.0 / 53.6, C|D jack at x 68.1,
  row A switch cutout opened into a notch, header column at x 48.5, three M3 standoffs."""
import collections, csv, itertools, pathlib, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
g={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(W,H=|DJ=|XI,|DSW=|XL=|RULES=|YB=|XQ=|KB,|JAB,|BOARD=|TW,)",line): exec(line,g)
W,H,YC,DJ,XI,XI2,XO,DSW,XL=(g[k] for k in("W","H","YC","DJ","XI","XI2","XO","DSW","XL"))
Y0,Y1=g["BOARD"]; X0,X1=1.0,W-1.0; YB=g["YB"]
XK=(35.8,58.9); KB,KD=(26.0,113.5),(53.6,113.5); JAB,JCD=(40.45,113.5),(68.1,113.5)        # proposed (see docstring)
HX=48.5; HDR=[(HX,(YC[0]+YC[1])/2),(HX,(YC[2]+YC[3])/2)]                                    # 2x10 headers on the row boundaries
M3=[(58.0,31.2),(38.0,79.4),(10.0,106.0)]                                                   # standoffs: free of every front part
NET={r["ref"]:dict(p.split("=") for p in r["pins"].split(";")) for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/281.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    T=ET.parse(f)
SZ={}; FPN={}
for c in T.iter("comp"):
    ref=c.get("ref"); lib,name=c.find("footprint").text.split(":"); FPN[ref]=name
    if name not in SZ:
        fp=pcbnew.FootprintLoad(str(ROOT/"kicad/281.pretty") if lib=="281" else f"{FPL}/{lib}.pretty",name)
        bb=fp.GetCourtyard(pcbnew.F_CrtYd).BBox(); SZ[name]=(pcbnew.ToMM(bb.GetWidth()),pcbnew.ToMM(bb.GetHeight()))
area=lambda r:SZ[FPN[r]][0]*SZ[FPN[r]][1]
# ---- panel parts: courtyard and pads relative to the panel hole (from the KiCad footprints), angle 0 as listed ----
LIB={"jack":((-7.95,-5.04,6.55,5.04),[(-6.48,0,1.93,1.83),(-3.38,0,2.13,2.13),(4.92,0,2.13,2.13)]),                 # S pad left
     "pot":((-8.70,-6.46,5.14,6.46),[(-7.5,-2.5,1.8,1.8),(-7.5,0,1.8,1.8),(-7.5,2.5,1.8,1.8),(0,-4.8,2.72,3.24),(0,4.8,2.72,3.24)]),  # pins left
     "t812":((-6.11,-6.75,8.24,6.75),[(7.15,-3.81,1.6,1.6),(7.15,-1.27,1.6,1.6),(7.15,1.27,1.6,1.6),(7.15,3.81,1.6,1.6),(0,0,11.63,12.9)]),
     "tog":((-2.83,-4.37,2.83,4.37),[(0,-2.54,1.8,1.8),(0,0,1.8,1.8),(0,2.54,1.8,1.8)]),
     "led":((-1.9,-1.0,1.9,1.0),[(-1.03,0,1.15,1.4),(1.03,0,1.15,1.4)]),
     "hdr":((-3.09,-13.24,3.09,13.24),[(sx*1.27,-11.43+2.54*i,1.7,1.7) for sx in(-1,1) for i in range(10)]),
     "m3":((-3.2,-3.2,3.2,3.2),[(0,0,6.0,6.0)])}
def rot(p,a): x,y=p; return {0:(x,y),90:(-y,x),180:(-x,-y),270:(y,-x)}[a]
def rr(r,a): (a0,b0),(a1,b1)=rot(r[:2],a),rot(r[2:],a); return (min(a0,a1),min(b0,b1),max(a0,a1),max(b0,b1))
def inst(name,kind,x,y,a=0):
    c,pads=LIB[kind]; sh=lambda r:(r[0]+x,r[1]+y,r[2]+x,r[3]+y)
    return (name,kind,sh(rr(c,a)),[sh(rr((px-w/2,py-h/2,px+w/2,py+h/2),a)) for px,py,w,h in pads],(x,y))
PAN=[]
for c,y in zip("ABCD",YC):
    PAN+=[inst(f"J TRIG {c}","jack",XI[0],y-DJ),inst(f"J ATK {c}","jack",XI[0],y+DJ),inst(f"J DEC {c}","jack",XI[1],y+DJ,180),
          inst(f"J PULSE {c}","jack",XO,y-DJ,180),inst(f"J OUT {c}","jack",XO,y+DJ,180),
          inst(f"RV att {c}","pot",XK[0],y,180),inst(f"RV dec {c}","pot",XK[1],y,90),inst(f"SW {c}","t812",XI2,y+DSW)]
    PAN+=[inst(f"LED {c}{i}","led",x,y) for i,x in enumerate(XL)]
PAN+=[inst(f"SWQ{i}","tog",x,g["YQ"]) for i,x in enumerate(g["XQ"])]
PAN+=[inst("RV OR AB","pot",*KB,90),inst("RV OR CD","pot",*KD,90),inst("J A|B","jack",*JAB),inst("J C|D","jack",*JCD)]
HD=[inst(f"HDR{i+1}","hdr",x,y) for i,(x,y) in enumerate(HDR)]; ST=[inst(f"M3 {i+1}","m3",x,y) for i,(x,y) in enumerate(M3)]
def ov(a,b,m=0): return a[0]<b[2]+m and b[0]<a[2]+m and a[1]<b[3]+m and b[1]<a[3]+m
mech=[]
for n,k,C,P,_ in PAN+HD+ST:
    for p in P:
        cut=k=="t812" and p[2]-p[0]>5
        if (p[0]<X0+.3 or p[2]>X1-.3 or p[1]<Y0+.3 or p[3]>Y1-.3) and not cut: mech.append(f"{n} pad off the board")
for (n1,k1,C1,P1,_),(n2,k2,C2,P2,_) in itertools.combinations(PAN+HD+ST,2):
    if any(ov(p,q,.3) for p in P1 for q in P2): mech.append(f"PADS {n1} x {n2}")
    elif ov(C1,C2,-.2): mech.append(f"courtyard {n1} x {n2}")       # 0.19 mm between the DEC jack and T812 courtyards is accepted (SPEC 6)
# ---- board assignment ----
POWER_REF=set("J21 D425 D426 R430 R431 C426 C427 C428 C429 IC10 R425 IC9 R426 R427 C423 C424 R428 R429 C425 C3 R70".split())
ORS=set("IC11 D427 D428 D429 D430 R432 R433 R434 R435 C430 C431".split())       # OR'S on the main board, next to the A..D outputs
MAIN_NEW=ORS|set("C432 C433 R436 R437 R438 R439 D401 D402 R401 D406 D407 R406 D413 D414 R413 D418 D419 R418 R411 R423".split())
DEC={f"C{n}":"AB"[i%2] for i,n in enumerate(range(403,412))}|{f"C{n}":"CD"[i%2] for i,n in enumerate(range(414,423))}   # 100n beside each IC
def on_panel(r):
    n=int(re.search(r"\d+",r).group())
    if r=="J21" or r in DEC: return False
    if r[0]=="J" or r.startswith("SW") or re.match(r"RV[134]\d\d$",r): return True
    if n//100 in(1,3): return True
    return n>=400 and r not in POWER_REF|MAIN_NEW
HOME={"R103":"A","R303":"C","R412":"B","R424":"D"}        # panel-wiring parts with no channel net
def chan(r):
    if r in HOME: return HOME[r]
    if r in DEC: return DEC[r]
    c=collections.Counter(v[0] for v in NET[r].values() if re.match(r"[ABCD]_",v)); return "".join(sorted(c))
FIXED=lambda r: FPN[r].startswith(("Jack","Potentiometer_Alpha","SW_"))
LEDS=set("D403 D408 D415 D420 D411 D412 D423 D424".split())
cross=sorted(n for n in {v for p in NET.values() for v in p.values()}
             if n!="NC" and len({on_panel(r) for r,p in NET.items() if n in p.values()})==2)
def zone(r):                                              # panel-board back: where a part belongs
    s={v.split("_",1)[-1] for v in NET[r].values()}
    if s&{"JTRIG","ACC","N20","SWC","SWT","TR"}: return "trig"
    if s&{"OUT","OJ","PULSE","PJ","LED"} or r in HOME: return "out"
    return "knob"
# ---- zones: (name, board, rect, parts) ; obstacles per board ----
OB={"P":[], "M":[]}
for n,k,C,P,_ in PAN:
    if k!="led": OB["P"]+=[(p[0]-.5,p[1]-.5,p[2]+.5,p[3]+.5) for p in P]
for n,k,C,P,_ in HD+ST: OB["P"].append(C); OB["M"].append(C)
blocks=[]
def blk(name,board,rect,parts): blocks.append([name,board,rect,sorted(parts,key=lambda r:(-SZ[FPN[r]][1],-SZ[FPN[r]][0],r))])
pp=[r for r in NET if on_panel(r) and not FIXED(r) and r not in LEDS]; mp=[r for r in NET if not on_panel(r)]
yAB,yBC,yCD=(YC[0]+YC[1])/2,(YC[1]+YC[2])/2,(YC[2]+YC[3])/2; YM=YB-5.5
bands=[(Y0,yAB),(yAB,yBC),(yBC,yCD),(yCD,YM)]
for i,c in enumerate("ABCD"):
    y=YC[i]; mine=[r for r in pp if chan(r)==c]
    blk(f"trig {c}","P",(X0+.4,y-4.6,16.3,y+4.6),[r for r in mine if zone(r)=="trig"])
    blk(f"knob {c}","P",(30.9,y-11.2,HX-3.4,y+11.2),[r for r in mine if zone(r)=="knob"])
    blk(f"out {c}","P",(65.6,y-4.6,X1-.4,y+4.6),[r for r in mine if zone(r)=="out"])
    ya,yb=bands[i]
    mine=[r for r in mp if chan(r)==c and r not in ORS]+([r for r in mp if chan(r)==("AB" if i<2 else "CD")] if i%2==0 else [])
    L=(X0+.5,ya+.4,HX-3.6,yb-.4); Rr=(HX+3.6,ya+.4,X1-.5,yb-.4); left=[]; right=[]; sa=sb=0
    for r in sorted(mine,key=lambda r:(-area(r),r)):
        if sa/(L[2]-L[0])<=sb/(Rr[2]-Rr[0]): left.append(r); sa+=area(r)
        else: right.append(r); sb+=area(r)
    blk(f"core {c}","M",L,left); blk(f"core {c}'","M",Rr,right)
blk("power + ref","M",(X0+.5,YM+.4,54.0,Y1-.4),[r for r in mp if chan(r)=="" and r not in ORS])
blk("OR'S","M",(54.5,YM+.4,X1-.5,Y1-.4),[r for r in mp if r in ORS])
# ---- packing: first free spot on a 0.25 mm grid, top row first, clear of obstacles and of the parts already in the zone ----
GAP=.4; place={}; bad=[]
for b in blocks:
    name,board,(x0,y0,x1,y1),parts=b; done=[]
    for r in parts:
        w,h=SZ[FPN[r]]; opts=[(w,h)]+([(h,w)] if abs(w-h)>.1 else []); hit=None
        if w<h: opts.reverse()
        y=y0
        while y<=y1-min(o[1] for o in opts)+1e-6 and not hit:
            x=x0
            while x<=x1-min(o[0] for o in opts)+1e-6 and not hit:
                for ww,hh in opts:
                    q=(x,y,x+ww,y+hh)
                    if q[2]<=x1+1e-6 and q[3]<=y1+1e-6 and not any(ov(q,o) for o in OB[board]) and not any(ov(q,d,GAP) for d in done): hit=q; break
                x+=.25
            y+=.25
        if hit: done.append(hit); place[r]=(board,hit[0],hit[1],hit[2]-hit[0],hit[3]-hit[1])
        else: bad.append(f"{name}: no room for {r}")
    b.append(sum(area(r) for r in parts)/((x1-x0)*(y1-y0)))
missing=sorted(set(NET)-set(place)-{r for r in NET if FIXED(r)}-LEDS-{r for b in bad for r in [b.split()[-1]]})
print("panel board:",sum(on_panel(r) for r in NET),"parts; main board:",sum(not on_panel(r) for r in NET),"parts")
print("nets between boards:",len(cross)," ".join(cross))
for b in blocks: print(f"  {b[0]:12s} {len(b[3]):3d} parts  fill {b[4]:.0%}")
print("panel pad / courtyard check:",mech or "none"); print("unplaced:",missing or "none"); print("no room:",bad or "none")
# ---- drawing ----
COL={"R":"#d9822b","C":"#3a7bd5","D":"#7c4dbe","I":"#2e7d32","Q":"#c2185b","J":"#777"}
def rect(x,y,w,h,fill,stroke="#222",sw=.12,dash="",op=1):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}" fill-opacity="{op}" stroke="{stroke}" stroke-width="{sw}"'+(f' stroke-dasharray="{dash}"' if dash else "")+'/>'
def box(q,*a,**k): return rect(q[0],q[1],q[2]-q[0],q[3]-q[1],*a,**k)
def circ(x,y,r,fill="none",stroke="#444",sw=.25): return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
def txt(x,y,s,z=1.1,c="#222",a="middle",w="normal"): return f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica" font-size="{z}" fill="{c}" text-anchor="{a}" font-weight="{w}">{s}</text>'
def board(bd,dx):
    o=[f'<g transform="translate({dx},0)">',rect(0,0,W,H,"#f4f1ea","#999",.2),rect(X0,Y0,X1-X0,Y1-Y0,"#e7efe2","#2e7d32",.35)]
    o+=[f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="#bbb" stroke-width=".2" stroke-dasharray="1 1"/>' for y in g["RULES"]]
    for i,y in enumerate(YC): o.append(txt(-2.2,y+1,"ABCD"[i],3,"#2e7d32","middle","bold"))
    if bd=="P":
        for n,k,C,P,(x,y) in PAN:
            if k=="led": o.append(box(C,"#ffb300" if n.endswith("0") else "#e53935","#222",.15)); continue
            o.append(box(C,{"jack":"#999","pot":"#88a","t812":"none","tog":"#999"}[k],"#555",.15,".8 .5",.22))
            for p in P:
                if k=="t812" and p[2]-p[0]>5:
                    if p[1]-Y0<1: p=(p[0],Y0-.3,p[2],p[3])                      # row A: open notch in the top edge
                    o.append(box(p,"#fff","#c00",.3)); o.append(txt(x,y+.4,"T812",1.3,"#c00"))
                else: o.append(box(p,"#111","none",0,"",.85))
            if k in("jack","pot","tog"): o.append(circ(x,y,{"jack":3.0,"pot":3.5,"tog":2.5}[k]))
    for n,k,C,P,(x,y) in HD:
        o.append(box(C,"#333","#000",.2,"",.8 if bd=="M" else .55)); o+=[box(p,"#c9a227","none",0) for p in P]
        o.append(f'<text transform="translate({x+.5},{y}) rotate(-90)" font-family="Helvetica" font-size="1.3" fill="#fff" text-anchor="middle">2x10</text>')
    for n,k,C,P,(x,y) in ST: o.append(circ(x,y,3.0,"#ddd","#000",.3)); o.append(circ(x,y,1.6,"#fff","#000",.2)); o.append(txt(x,y+4.4,"M3",1.2))
    for name,b_,(x0,y0,x1,y1),parts,fill in blocks:
        if b_!=bd: continue
        o.append(rect(x0,y0,x1-x0,y1-y0,"none","#2e7d32",.15,".8 .5"))
        for r in parts:
            if r not in place: continue
            _,x,y,w,h=place[r]; o.append(rect(x,y,w,h,COL.get(r[0],"#777"),"#222",.08,"",.6))
            if w>3: o.append(txt(x+w/2,y+h/2+.35,r,min(1.0,w/len(r)*1.6)))
            else: o.append(f'<text transform="translate({x+w/2+.3:.2f},{y+h/2:.2f}) rotate(-90)" font-family="Helvetica" font-size="{min(1.0,h/len(r)*1.6):.2f}" text-anchor="middle">{r}</text>')
        if bd=="M": o.append(txt(x1-.3,y1-.4,f"{name} {fill:.0%}",1.2,"#1b5e20","end","bold"))
    o.append(txt(W/2,-3,{"P":"PANEL BOARD — front parts (dashed, pads black) + back SMD, seen from front",
                         "M":"MAIN BOARD — all parts on the rear face, seen from front"}[bd],2.0,"#111","middle","bold"))
    o.append("</g>"); return "".join(o)
leg=("black = through-hole pads · red = T812 cutout · yellow/red = 0805 lamps (front) · gold = header pins · "
     "orange R, blue C, purple D, green IC, pink Q · % = courtyard fill of the block")
vb=(-8,-8,2*W+26,H+16)
svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{vb[2]*8}" height="{vb[3]*8}" viewBox="{" ".join(map(str,vb))}">'
     +rect(*vb,"#fff","none")+board("P",0)+board("M",W+10)+txt(W+5,H+5.5,leg,1.5,"#444")+"</svg>")
d=ROOT/"docs"; (d/"281_pcb_plan.svg").write_text(svg)
subprocess.run(["/opt/homebrew/bin/cairosvg",str(d/"281_pcb_plan.svg"),"-o",str(d/"281_pcb_plan.png"),"--output-width","3000"],check=True,capture_output=True)
sys.exit(bool(missing or bad or mech))
