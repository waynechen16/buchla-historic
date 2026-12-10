"""Draw kicad/292.kicad_sch from docs/netlist.csv. Creates the project on first run.
Every pin gets a short stub ending in a net label (or a power symbol / no-connect) named exactly as in the
netlist, so the drawing cannot drift from netlist.csv; tools/check_kicad.py proves the two agree.
Geometry (which block, where) lives here; values, origin, spec and MPN come from the netlist.
WARNING: overwrites kicad/292.kicad_sch. Stop using this once the schematic is edited by hand."""
import csv, json, math, pathlib, re, shutil, uuid
ROOT=pathlib.Path(__file__).resolve().parents[1]; K=ROOT/"kicad"; K.mkdir(exist_ok=True)
SS=pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport"); LIBS=SS/"symbols"
NET={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
PINNET={ref:dict(x.split("=") for x in r["pins"].split(";")) for ref,r in NET.items()}
NS=uuid.UUID("5f0b2920-1977-4925-8292-000000000292"); cnt=[0]
def uid(*k):
    if not k: cnt[0]+=1; k=(cnt[0],)
    return str(uuid.uuid5(NS,"/".join(map(str,k))))
ROOTID=uid("root")
# ---------------- s-expressions and library symbols (same approach as 206/tools/gen_kicad.py) ----------------
def parse(t):
    st=[[]]
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+',t):
        k=m[0]
        if k=="(": st.append([])
        elif k==")": x=st.pop(); st[-1].append(x)
        else: st[-1].append(k)
    return st[0][0]
def dump(x,d=1):
    if isinstance(x,str): return x
    if all(isinstance(i,str) for i in x): return "("+" ".join(x)+")"
    o="("+x[0]
    for i in x[1:]: o+=(" "+i) if isinstance(i,str) else "\n"+"\t"*(d+1)+dump(i,d+1)
    return o+"\n"+"\t"*d+")"
q=lambda s:'"'+str(s).replace('"','\\"')+'"'
_lib={}
def libsym(lid):
    lib,n=lid.split(":")
    if lib not in _lib: _lib[lib]={x[1].strip('"'):x for x in parse((LIBS/f"{lib}.kicad_sym").read_text()) if isinstance(x,list) and x[0]=="symbol"}
    s=_lib[lib][n]; e=next((x for x in s if isinstance(x,list) and x[0]=="extends"),None)
    if e:                                         # flatten a derived symbol
        pn=e[1].strip('"'); par=json.loads(json.dumps(_lib[lib][pn]))
        own={p[1]:p for p in s if isinstance(p,list) and p[0]=="property"}
        out=[]
        for x in par:
            if isinstance(x,list) and x[0]=="property": out.append(own.get(x[1],x)); continue
            if isinstance(x,list) and x[0]=="symbol": x[1]=x[1].replace(f'"{pn}_',f'"{n}_')
            out.append(x)
        s=out
    s=json.loads(json.dumps(s)); s[1]=q(lid); return s
USED={}; PINS={}
def use(lid):
    if lid in USED: return
    s=USED[lid]=libsym(lid); PINS[lid]={}
    for u in s:
        if isinstance(u,list) and u[0]=="symbol":
            unit=int(u[1].strip('"').rsplit("_",2)[1])
            for p in u:
                if isinstance(p,list) and p[0]=="pin":
                    g={z[0]:z for z in p if isinstance(z,list)}
                    PINS[lid][g["number"][1].strip('"')]=(unit,float(g["at"][1]),float(g["at"][2]),float(g["at"][3]))
BODY=[]; n2=lambda v:f"{round(v,4):g}"
def xf(px,py,rot,mir):
    u,v=px,-py
    for _ in range(int(rot)//90): u,v=v,-u
    return (u,-v) if mir=="x" else (-u,v) if mir=="y" else (u,v)
def place(lid,ref,val,x,y,rot=0,mir=None,unit=1,fp="",extra=None,rt=None,vt=None,hideval=False,hideref=False):
    use(lid); pw=ref.startswith("#"); th=90 if rot in(90,270) else 0      # keep text horizontal
    def pr(name,v,o,hide):
        jj=o[2] if len(o)>2 and o[2] else ""
        if rot in(90,270) and jj: jj={"left":"right","right":"left"}[jj]     # KiCad mirrors justification on rotated symbols
        j=f" (justify {jj})" if jj else ""
        return f'\t\t(property {q(name)} {q(v)} (at {n2(x+o[0])} {n2(y+o[1])} {th}) (effects (font (size 1.27 1.27)){j})'+(" (hide yes)" if hide else "")+")"
    L=[f'\t(symbol (lib_id {q(lid)}) (at {n2(x)} {n2(y)} {rot})'+(f" (mirror {mir})" if mir else "")+f' (unit {unit}) (exclude_from_sim no) (in_bom {"no" if pw or ref.startswith("TP") else "yes"}) (on_board {"no" if pw else "yes"}) (dnp no) (uuid "{uid("s",ref,unit)}")']
    ex=dict(extra or {}); ds=ex.pop("Datasheet","")
    L.append(pr("Reference",ref,rt or (0,-5.08),pw or hideref)); L.append(pr("Value",val,vt or (0,5.08),hideval))
    L.append(pr("Footprint",fp,(0,0),True)); L.append(pr("Datasheet",ds,(0,0),True)); L.append(pr("Description","",(0,0),True))
    for k,v in ex.items(): L.append(pr(k,v,(0,0),True))
    for k in PINS[lid]: L.append(f'\t\t(pin {q(k)} (uuid "{uid("p",ref,unit,k)}"))')
    L.append(f'\t\t(instances (project "292" (path "/{ROOTID}" (reference {q(ref)}) (unit {unit}))))\n\t)')
    BODY.append("\n".join(L))
WIRES=set()
def wire(a,b):
    a=tuple(round(v,4) for v in a); b=tuple(round(v,4) for v in b)
    if a!=b: assert a[0]==b[0] or a[1]==b[1],("diagonal",a,b); WIRES.add((a,b))
def label(t,x,y,a=0): BODY.append(f'\t(label {q(t)} (at {n2(x)} {n2(y)} {a}) (effects (font (size 1.27 1.27)) (justify {"left" if a in(0,90) else "right"} bottom)) (uuid "{uid()}"))')
def nc(x,y): BODY.append(f'\t(no_connect (at {n2(x)} {n2(y)}) (uuid "{uid()}"))')
def text(t,x,y,s=1.8,b=False): BODY.append(f'\t(text {q(t)} (exclude_from_sim no) (at {n2(x)} {n2(y)} 0) (effects (font (size {s} {s}){" (bold yes)" if b else ""}) (justify left bottom)) (uuid "{uid()}"))')
def box(x,y,X,Y): BODY.append(f'\t(rectangle (start {n2(x)} {n2(y)}) (end {n2(X)} {n2(Y)}) (stroke (width 0) (type dash)) (fill (type none)) (uuid "{uid()}"))')
PWR={"AGND":("power:GNDA",0),"LGND":("power:GNDD",0),"PGND":("power:GND",0),"+12V":("power:+12V",1),"-12V":("power:-12V",1),"FLAG":("power:PWR_FLAG",1)}
npw=[0]
def pwr(kind,x,y,d):
    """power symbol whose pin is at (x,y), graphic pointing in direction d (unit vector, screen coords)"""
    npw[0]+=1; lid,up=PWR[kind]
    ang={(0,1):0,(1,0):90,(0,-1):180,(-1,0):270} if not up else {(0,-1):0,(-1,0):90,(0,1):180,(1,0):270}
    rot=ang[d]; o={(0,1):(0,3.81),(0,-1):(0,-3.81),(1,0):(3.2,0,"left"),(-1,0):(-3.2,0,"right")}[d]
    place(lid,f"#PWR{npw[0]:03d}" if kind!="FLAG" else f"#FLG{npw[0]:03d}",kind if kind!="FLAG" else "PWR_FLAG",x,y,rot,vt=o,hideval=kind=="FLAG")
STUB=2.54
def geo(lid,x,y,rot,mir,unit):
    """[(pin, P, outward d)] for one unit, in schematic coordinates"""
    out=[]
    for k,(u,px,py,a) in PINS[lid].items():
        if u not in(0,unit): continue
        dx,dy=xf(px,py,rot,mir); ux,uy=xf(-round(math.cos(math.radians(a))),-round(math.sin(math.radians(a))),rot,mir)
        out.append((k,(round(x+dx,4),round(y+dy,4)),(int(ux),int(uy))))
    return out
def hook(ref,lid,x,y,rot,mir,unit,skip=()):
    """stub + label / power symbol / no-connect on every pin of this unit.
    A ground on a sideways stub bends up or down, away from the part's other pins on that side."""
    G_=geo(lid,x,y,rot,mir,unit)
    for k,P,d in G_:
        if k in skip: continue
        net=PINNET[ref].get(k) or PINNET[ref].get({"1":"K","2":"A"}.get(k,"") if ref[0]=="D" else "")
        assert net,(ref,k)
        if net=="NC": nc(*P); continue
        E=(P[0]+d[0]*STUB,P[1]+d[1]*STUB); wire(P,E)
        if net in PWR:
            if d[1]==0:
                side=[Q for kk,Q,dd in G_ if dd==d and kk!=k and abs(Q[0]-P[0])<0.01 and abs(Q[1]-P[1])<=5.09]
                above=any(Q[1]<P[1] for Q in side); below=any(Q[1]>P[1] for Q in side)
                if not(above and below):
                    v=(0,-1) if below else (0,1); F=(E[0],E[1]+v[1]*STUB); wire(E,F); pwr(net,*F,v); continue
                if NET[ref]["value"].startswith("1x8"):                       # connector: past the neighbours' labels
                    F=(P[0]+d[0]*STUB*5,P[1]); wire(E,F); pwr(net,*F,d); continue
            pwr(net,*E,d)
        else: label(net,*E,{(1,0):0,(-1,0):180,(0,-1):90,(0,1):270}[d])
# ---------------- symbols and footprints per part ----------------
FP={"R":"Resistor_SMD:R_0603_1608Metric","R1206":"Resistor_SMD:R_1206_3216Metric_Pad1.30x1.75mm_HandSolder",
    "C":"Capacitor_SMD:C_0603_1608Metric","C1206":"Capacitor_SMD:C_1206_3216Metric_Pad1.33x1.80mm_HandSolder",
    "film":"Capacitor_THT:C_Rect_L7.2mm_W5.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2","CP":"Capacitor_SMD:CP_Elec_5x5.4",
    "D":"Diode_SMD:D_SOD-123","LED":"292:LED_0805_LightPipe_LEP3.0","PWRLED":"LED_SMD:LED_0805_2012Metric","TL074H":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
    "DG412":"Package_SO:SOIC-16_3.9x9.9mm_P1.27mm","78L05":"Package_TO_SOT_SMD:SOT-89-3",
    "J":"292:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_TightCourtyard","J14":"Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical",
    "SW":"292:SW_Toggle_Dailywell_2MS1_SPDT","RV":"292:Potentiometer_Alpha_RD901F-40_Single_Vertical_MP",
    "TRIM":"Potentiometer_SMD:Potentiometer_Bourns_3314J_Vertical","TL071H":"Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
    "HDR":"Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical","SOCK":"Connector_PinSocket_2.54mm:PinSocket_1x08_P2.54mm_Vertical_SMD_Pin1{}","VC":"292:PerkinElmer_VTL5Cx2_Drill0.9","TP":"TestPoint:TestPoint_Pad_D1.5mm"}
# SMD socket pad stagger: one part for all eight (user, 2026-12-10); Pin1Right is the one whose pads clear the front parts'
# solder pads with the cards where tools/gen_place_card.py puts them (it checks it again)
SOCK_RIGHT={f"J{i}" for i in range(19,27)}
DS={"TL074H":"https://www.ti.com/lit/gpn/TL074H","TL071H":"https://www.ti.com/lit/gpn/TL071H","DG412":"https://www.renesas.com/us/en/document/dst/dg411-dg412-dg413-datasheet"}
def sym(ref):
    r=NET[ref]; v=r["value"]; c=re.match(r"[A-Z]+",ref)[0]; sp=r["spec"]
    if c=="R": return "Device:R",FP["R1206" if "1206" in sp else "R"]
    if c=="C":
        if v=="22u": return "Device:C_Polarized",FP["CP"]
        if "film" in sp: return "Device:C",FP["film"]
        return "Device:C",FP["C1206" if "1206" in sp else "C"]
    if c=="RV": return ("Device:R_Potentiometer_Trim",FP["TRIM"]) if "trim" in v else ("Device:R_Potentiometer_MountingPin",FP["RV"])
    if c=="D": return {"LED":("Device:LED",FP["LED"]),"PWR LED":("Device:LED",FP["PWRLED"]),"1N5228B":("Device:D_Zener",FP["D"]),"B5819W":("Device:D_Schottky",FP["D"])}.get(v,("Device:D",FP["D"]))
    if c=="VC": return "Isolator:VTL5Cx2",FP["VC"]
    if c=="U": return {"TL071H":"Amplifier_Operational:TL071","TL074H":"Amplifier_Operational:TL074","DG412":"Analog_Switch:DG412xY","78L05":"Regulator_Linear:L78L05_SOT89"}[v],FP[v]
    if c=="J" and v=="1x8 header": return "Connector_Generic:Conn_01x08",FP["HDR"]
    if c=="J" and v=="1x8 socket": return "Connector:Conn_01x08_Socket",FP["SOCK"].format("Right" if ref in SOCK_RIGHT else "Left")
    if c=="J": return ("Connector_Generic:Conn_02x05_Odd_Even",FP["J14"]) if ref=="J14" else ("Connector_Audio:AudioJack2_SwitchT",FP["J"])
    if c=="SW": return "Switch:SW_SPDT",FP["SW"]
    if c=="TP": return "Connector:TestPoint",FP["TP"]
    raise KeyError(ref)
def part(ref,x,y,rot=0,mir=None,unit=1,name=None):
    """place one unit of a netlist part and hook all its pins"""
    lid,fp=sym(ref); r=NET[ref]; v=r["value"].split(" (")[0]; c=re.match(r"[A-Z]+",ref)[0]
    ex={"Origin":r["origin"]}
    if r["spec"]: ex["Spec"]=r["spec"]
    if r["mpn"]: ex["MPN"]=r["mpn"]
    if v in DS: ex["Datasheet"]=DS[v]
    use(lid); g=geo(lid,0,0,rot,mir,unit)
    ups=any(d==(0,-1) for _,_,d in g); downs=any(d==(0,1) for _,_,d in g); sides=any(d[1]==0 for _,_,d in g)
    top=max([-P[1] for _,P,_ in g]+[2.54]); bot=max([P[1] for _,P,_ in g]+[2.54]); wid=max([abs(P[0]) for _,P,_ in g]+[2.54])
    if ref.startswith("TP"): rt,vt=(1.6,-1.0,"left"),(0,0)
    elif c=="RV": rt,vt=(3.2,4.2,"left"),(3.2,6.4,"left")
    elif not sides: rt,vt=(max(wid,0)+1.6,-0.6,"left"),(max(wid,0)+1.6,1.4,"left")   # vertical parts: text to the right
    elif not ups: rt,vt=(0,-top-5.0),(0,-top-2.6)
    elif not downs: rt,vt=(0,bot+2.6),(0,bot+5.0)
    else: rt,vt=(0,-top-3.2),(0,bot+3.2)
    if ref=="U10": rt,vt=(2.0,-top-3.2,"left"),(2.0,bot+3.2,"left")      # clear of the vertical V- label under pin 4
    shown=NET[ref]["value"] if ref=="J14" or v.startswith("1x8") else v            # panel names are drawn as text, not stored as values
    place(lid,ref,shown,x,y,rot,mir,unit,fp,extra=ex,rt=rt,vt=vt,hideval=ref.startswith("TP") or (ref[0]=="J" and ref!="J14" and not v.startswith("1x8")))
    if ref[0]=="J" and name: text(name,x-3,y+(rt[1] if rt else -6)-1.5,1.5,True)
    if ref=="J14": return j14(lid,x,y)
    hook(ref,lid,x,y,rot,mir,unit)
def j14(lid,x,y):
    """Eurorack header drawn like 206: rails out sideways, the three PGND pins per side on one bus"""
    P={k:Q for k,Q,_ in geo(lid,x,y,0,None,1)}
    for side,(rail_lo,gnd,rail_hi),sx in((-1,("1","3 5 7","9"),-1),(1,("2","4 6 8","10"),1)):
        for k,kind in((rail_lo,"-12V"),(rail_hi,"+12V")):
            E=(P[k][0]+sx*G(5),P[k][1]); wire(P[k],E); pwr(kind,*E,(sx,0))
        ks=gnd.split(); bx=P[ks[0]][0]+sx*G(2)
        for k in ks: wire(P[k],(bx,P[k][1]))
        wire((bx,P[ks[0]][1]),(bx,P[ks[-1]][1])); E=(bx+sx*G(2),P[ks[1]][1]); wire((bx,P[ks[1]][1]),E)
        F=(E[0],E[1]+G(1)); wire(E,F); pwr("PGND",*F,(0,1))
    text("pin 1/2 = -12 V = red stripe",x-G(6),y+G(9),1.27)
G=lambda n:n*2.54
# ---------------- channels: 2 x 2 blocks ----------------
CH="ABCD"; BX=[G(8),G(168)]; BY=[G(6),G(66)]
for k,c in enumerate(CH):
    o=30*k; bx=BX[k%2]; by=BY[k//2]; R=lambda n:f"R{n+o}"; C=lambda n:f"C{n+o}"
    box(bx-G(3),by-G(2),bx+G(152),by+G(56))
    text(f"CHANNEL {c}  (B2920C section, refs +{o})",bx,by+G(0.5),2.5,True)
    extra=[r for r,v in ((r,NET[r]) for r in NET) if v["origin"] in("alt","new") and any(n.endswith("_"+c) for n in PINNET[r].values())]
    alt100=[r for r in extra if NET[r]["value"]=="100p"]; c22=[r for r in extra if NET[r]["value"]=="22p"][0]
    clamp=[r for r in extra if NET[r]["value"]=="1N4148W"][0]
    cfb9=[r for r in alt100 if "SUM_"+c in PINNET[r].values()][0]; cfb7=[r for r in alt100 if "BUF_"+c in PINNET[r].values()][0]
    pull=[r for r in extra if NET[r]["value"]=="10k"]; r15=[r for r in extra if NET[r]["value"]=="1k5"]; leds=[r for r in extra if NET[r]["value"]=="LED"]
    # row 1: CV -> LED driver (IC9)
    y1=by+G(12); text("CV in, OFFSET, LED driver IC9: LED current ~ CV until node X reaches 3.9 V (D1), then full on",bx,y1-G(7),1.5)
    part(f"J{3*k+2}",bx+G(6),y1,name=f"CV {c}")
    part(f"RV{1+o}",bx+G(18),y1)
    for i,r in enumerate([R(4),R(3),C(1),R(2),R(7),cfb9,clamp,R(9),f"RV{8+o}",R(11),R(10),f"D{1+o}"]):
        part(r,bx+G(28+6*i),y1,0 if r[0]!="D" else 90)
    part(f"U{k+1}",bx+G(110),y1,0,"x",1)
    part(f"VC{k+1}",bx+G(132),y1+G(2))
    # row 2: audio
    y2=by+G(33); text("Audio: IC7 input (gain 2 in GATE), LDR1 - node A - LDR2 - node B, IC8 follower. C4 to OUT = LOPASS, R16 to AGND = GATE",bx,y2-G(8),1.5)
    part(f"J{3*k+1}",bx+G(6),y2,name=f"IN {c}")
    for i,r in enumerate([R(13),C(3),R(12),R(14),cfb7,R(15),C(6),C(4),R(16),C(5),R(26),R(25),c22,R(27),R(29)]):
        part(r,bx+G(16+5.5*i),y2)
    part(f"U{k+1}",bx+G(110),y2,0,None,2); part(f"U{k+1}",bx+G(128),y2,0,"x",3)
    part(f"J{3*k+3}",bx+G(144),y2,0,"y",name=f"OUT {c}")
    part(R(28),bx+G(132),by+G(47)); part(f"J{15+k}",bx+G(144),by+G(47),0,"y",name=f"OUT {c} 2")   # second panel output, own 1k
    # row 3: mode switch and lamps
    y3=by+G(48); text("MODE: up LOPASS / centre COMBO / down GATE (lines drive DG412 switches below)",bx,y3-G(5),1.5)
    part(f"SW{k+1}",bx+G(8),y3)
    for i,r in enumerate(pull+r15+leds): part(r,bx+G(22+6*i),y3,90 if r in leds else 0)
    rev=[r for r in extra if NET[r]["value"] in("2k2","10M","150")]
    text("Reviews: 2k2 into IC7 + (input protection); 10M holds the C4 switch side at 0 V; 150R C4 to switch (2026-12-04 G-03)",bx+G(66),y3-G(5),1.3)
    for i,r in enumerate(rev): part(r,bx+G(72+8*i),y3)
# ---------------- common strip ----------------
YS=G(130)
box(G(5),YS-G(4),G(320),YS+G(92))
text("MODE SWITCHES  U5-U8 DG412, one per channel A-D; switch 4 spare (on = logic high, VL = +5 V)",G(8),YS,2.2,True)
for row,u in enumerate((5,6,7,8)):
    y=YS+G(10+16*row)
    for un in (1,2,3,4): part(f"U{u}",G(14+22*(un-1)),y,0,None,un)
    part(f"U{u}",G(104),y,0,None,5)
text("OP-AMPS  U1-U4 TL074H (one per card): power units",G(124),YS,2.2,True)
for i in range(4): part(f"U{i+1}",G(130+14*i),YS+G(12),0,None,5)
text("OP-AMPS  U1-U4 TL074H section D: spare on every card (follower to AGND)",G(124),YS+G(24),1.5)
for i in range(4): part(f"U{i+1}",G(130+18*i),YS+G(32),0,"x",4)
text("ALL OUT  IC13 = U10 TL071H on the control board: non-inverting, gain 4 over four 33k (R29) = unity per channel",G(124),YS+G(46),1.8,True)
part("U10",G(140),YS+G(58))
for i,r in enumerate(("R124","R128","R126")): part(r,G(158+6*i),YS+G(58))
part("J13",G(186),YS+G(58),0,"y",name="ALL")
# power
text("POWER  +/-12 V Eurorack; AGND, LGND (B2920C 'N': LED currents and mode logic) meet PGND only at the 0R ties",G(210),YS,2.2,True)
newp=lambda v:[r for r in NET if NET[r]["origin"]=="new" and NET[r]["value"]==v]
part("J14",G(222),YS+G(14))
for i,r in enumerate(newp("B5819W")+newp("2R2")+newp("22u")+newp("0R")):
    part(r,G(240+6*i),YS+G(14),90 if r[0]=="D" else 0)
part("U9",G(296),YS+G(14))
text("Power lamp (front, under a 2 mm light pipe; same panel spot on 258/281/292)",G(280),YS+G(26),1.3)
part(newp("10k")[-1],G(288),YS+G(32)); part(newp("PWR LED")[0],G(296),YS+G(32),90)
for i,r in enumerate(newp("1u")+newp("10u")): part(r,G(240+6*i),YS+G(32))   # 10u: F7, V- to LGND at each TL074H
text("Decoupling: one 100n per supply pin, next to U1-U8 and U10; 10u V- to LGND at U1-U4 (LED current)",G(210),YS+G(40),1.5)
for i,r in enumerate(newp("100n")): part(r,G(214+6.5*(i%7)),YS+G(48+12*(i//7)))
text("Power flags",G(270),YS+G(40),1.5)
for i,n in enumerate(("+12V","-12V","PGND","AGND","LGND")):
    x=G(272+8*i); y=YS+G(48); pwr("FLAG",x,y,(0,-1)); wire((x,y),(x,y+G(2)))
    if n in PWR: pwr(n,x,y+G(2),(0,1) if n not in("+12V","-12V") else (0,1))
for i,n in enumerate(("V+","V-")):
    x=G(272+8*i); y=YS+G(62); pwr("FLAG",x,y,(0,-1)); wire((x,y),(x,y+G(2))); label(n,x,y+G(2),270)
text("Test points (X_n: calibrate the knee with RV8)",G(270),YS+G(70),1.5)
for i in range(10): part(f"TP{i+1}",G(272+5*i),YS+G(76))
text("Circuit after drawing B2920C (Buchla & Associates, 9/25/77), Quad Lopass Gate Model 292C. Values and origin: docs/netlist.csv; deviations: docs/SPEC.md section 5.",G(8),YS+G(84),1.6)
text("Buchla 300 remote interface (LF13331 control, 74LS05, P12) not built; modes are switched by SW1-SW4 through DG412. Refs: channel B/C/D = drawing number + 30/60/90.",G(8),YS+G(88),1.6)
# ---------------- card connectors (card version 2026-12-10) ----------------
XC=G(334)
box(XC-G(4),G(4),XC+G(124),G(122))
text("CARD CONNECTORS  each channel is a card behind the control board (card A carries channel A's part numbers; B-D are the same board)",XC,G(8),2.2,True)
text("J19-J26: 1x8 SMD sockets on the control board back.  J27-J34: 1x8 pin headers on the card front.  Pin n = n-th from the left seen from the front.",XC,G(12),1.5)
text("Mated height 11.0 mm; one M3 standoff per card (control board H1-H4, card hole H1) holds the card and keys it: turned round it does not fit.",XC,G(15),1.5)
for k,c in enumerate(CH):
    x=XC+G(8+30*k); text(f"CARD {c}",x-G(4),G(22),2.0,True)
    for j,(ttl,y) in enumerate((("top edge",G(30)),("bottom edge",G(74)))):
        text(ttl,x-G(4),y-G(4),1.3)
        part(f"J{19+2*k+j}",x+G(2),y+G(10)); part(f"J{27+2*k+j}",x+G(18),y+G(10))
# ---------------- output ----------------
pts={}                                            # junction where >= 3 wire ends / pass-throughs meet
for a,b in WIRES:
    for p in(a,b): pts[p]=pts.get(p,0)+1
for p in pts:
    for a,b in WIRES:
        if p in(a,b): continue
        if (a[0]==b[0]==p[0] and min(a[1],b[1])<p[1]<max(a[1],b[1])) or (a[1]==b[1]==p[1] and min(a[0],b[0])<p[0]<max(a[0],b[0])): pts[p]+=2
for p,c in pts.items():
    if c>=3: BODY.append(f'\t(junction (at {n2(p[0])} {n2(p[1])}) (diameter 0) (color 0 0 0 0) (uuid "{uid()}"))')
for a,b in sorted(WIRES): BODY.append(f'\t(wire (pts (xy {n2(a[0])} {n2(a[1])}) (xy {n2(b[0])} {n2(b[1])})) (stroke (width 0) (type default)) (uuid "{uid()}"))')
out=f'(kicad_sch\n\t(version 20250114)\n\t(generator "gen_kicad")\n\t(generator_version "1.0")\n\t(uuid "{ROOTID}")\n\t(paper "A0")\n\t(title_block (title "292 Quad Lopass Gate") (date "2026-11-29") (rev "0.1") (company "Buchla Historic (Eurorack 3U)") (comment 1 "After drawing B2920C, 9/25/77"))\n\t(lib_symbols\n'
out+="\n".join("\t\t"+dump(s,2) for s in USED.values())+"\n\t)\n"+"\n".join(BODY)+'\n\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
(K/"292.kicad_sch").write_text(out)
pro=K/"292.kicad_pro"
if not pro.exists(): pro.write_text(json.dumps({"meta":{"filename":"292.kicad_pro","version":3},"sheets":[[ROOTID,"Root"]]},indent=2))
(K/"fp-lib-table").write_text('(fp_lib_table\n  (version 7)\n  (lib (name "292")(type "KiCad")(uri "${KIPRJMOD}/292.pretty")(options "")(descr "292 project footprints"))\n)\n')
# project footprints: the 206 toggle (same 2MS1 body) and the Alpha 9 mm pot with its bushing tabs named MP (shell to AGND)
fpd=K/"292.pretty"; fpd.mkdir(exist_ok=True)
src206=ROOT.parent/"206/kicad/206.pretty/SW_Toggle_Dailywell_2MS1_SPDT.kicad_mod"
sw=fpd/"SW_Toggle_Dailywell_2MS1_SPDT.kicad_mod"
if not sw.exists(): sw.write_text(src206.read_text().replace("206.3dshapes","292.3dshapes").replace("SPDT on-on","SPDT (on-on or on-off-on, same body)"))
st=ROOT.parent/"206/kicad/206.3dshapes/Dailywell_2MS1T1B1M2QES.step"; d3=K/"292.3dshapes"; d3.mkdir(exist_ok=True)
if st.exists() and not (d3/st.name).exists(): shutil.copy(st,d3/st.name)
pot=fpd/"Potentiometer_Alpha_RD901F-40_Single_Vertical_MP.kicad_mod"
if not pot.exists():
    t=(SS/"footprints/Potentiometer_THT.pretty/Potentiometer_Alpha_RD901F-40-00D_Single_Vertical.kicad_mod").read_text()
    t=t.replace('(pad "" thru_hole','(pad "MP" thru_hole').replace('"Potentiometer_Alpha_RD901F-40-00D_Single_Vertical"','"Potentiometer_Alpha_RD901F-40_Single_Vertical_MP"',1)
    pot.write_text(t)
print("wrote",K/"292.kicad_sch",len(WIRES),"stubs")
