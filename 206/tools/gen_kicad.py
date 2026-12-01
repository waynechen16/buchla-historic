"""Draw kicad/206.kicad_sch from docs/netlist.csv values. Creates the project on first run.
Geometry lives here; values/origin come from the netlist. tools/check_kicad.py proves the two agree.
WARNING: overwrites kicad/206.kicad_sch. Stop using this once the schematic is edited by hand."""
import csv, json, pathlib, re, uuid
ROOT=pathlib.Path(__file__).resolve().parents[1]; K=ROOT/"kicad"; K.mkdir(exist_ok=True)
LIBS=pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols")
NET={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
NS=uuid.UUID("5f0b2060-1970-4702-8206-000000000206"); cnt=[0]
def uid(*k):
    if not k: cnt[0]+=1; k=(cnt[0],)
    return str(uuid.uuid5(NS,"/".join(map(str,k))))
ROOTID=uid("root")
# ---- s-expressions ----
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
def prop(s,n): return next((p for p in s if isinstance(p,list) and p[0]=="property" and p[1]==q(n)),None)
_lib={}
def libsym(lid):
    lib,n=lid.split(":")
    if lib not in _lib: _lib[lib]={x[1].strip('"'):x for x in parse((LIBS/f"{lib}.kicad_sym").read_text()) if isinstance(x,list) and x[0]=="symbol"}
    s=_lib[lib][n]; e=next((x for x in s if isinstance(x,list) and x[0]=="extends"),None)
    if e:                                         # flatten a derived symbol
        pn=e[1].strip('"'); par=json.loads(json.dumps(_lib[lib][pn]))
        own={p[1]:p for p in s if isinstance(p,list) and p[0]=="property"}
        out=[]; done=set()
        for x in par:
            if isinstance(x,list) and x[0]=="property": out.append(own.get(x[1],x)); done.add(x[1]); continue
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
                    PINS[lid][g["number"][1].strip('"')]=(unit,float(g["at"][1]),float(g["at"][2]))
BODY=[]; n2=lambda v:f"{round(v,4):g}"
def xf(px,py,rot,mir):
    u,v=px,-py
    for _ in range(int(rot)//90): u,v=v,-u
    return (u,-v) if mir=="x" else (-u,v) if mir=="y" else (u,v)
def pins(lid,x,y,rot=0,mir=None,unit=1):
    use(lid); return {k:(round(x+xf(a,b,rot,mir)[0],4),round(y+xf(a,b,rot,mir)[1],4)) for k,(u,a,b) in PINS[lid].items() if u in(0,unit)}
def place(lid,ref,val,x,y,rot=0,mir=None,unit=1,fp="",rt=None,vt=None,extra=None,just=None,hideval=False,hideref=False):
    """rt/vt: text offsets (dx,dy,justify) for reference and value."""
    P=pins(lid,x,y,rot,mir,unit); pw=ref.startswith("#")
    th=90 if rot in(90,270) else 0                # keep text horizontal
    def pr(name,v,o,hide):
        j=f" (justify {o[2]})" if len(o)>2 and o[2] else ""
        return f'\t\t(property {q(name)} {q(v)} (at {n2(x+o[0])} {n2(y+o[1])} {th}) (effects (font (size 1.27 1.27)){j})'+(" (hide yes)" if hide else "")+")"
    L=[f'\t(symbol (lib_id {q(lid)}) (at {n2(x)} {n2(y)} {rot})'+(f" (mirror {mir})" if mir else "")+f' (unit {unit}) (exclude_from_sim no) (in_bom {"no" if pw or ref.startswith("TP") else "yes"}) (on_board {"no" if pw else "yes"}) (dnp no) (uuid "{uid("s",ref,unit)}")']
    L.append(pr("Reference",ref,rt or (0,-5.08),pw or hideref)); L.append(pr("Value",val,vt or (0,5.08),hideval))
    L.append(pr("Footprint",fp,(0,0),True)); L.append(pr("Datasheet",(extra or {}).pop("Datasheet","") if extra else "",(0,0),True)); L.append(pr("Description","",(0,0),True))
    for k,v in (extra or {}).items(): L.append(pr(k,v,(0,0),True))
    for k in PINS[lid]: L.append(f'\t\t(pin {q(k)} (uuid "{uid("p",ref,unit,k)}"))')
    L.append(f'\t\t(instances (project "206" (path "/{ROOTID}" (reference {q(ref)}) (unit {unit}))))\n\t)')
    BODY.append("\n".join(L)); return P
WIRES=set()
def wire(*pts):
    for (a,b),(c,d) in zip(pts,pts[1:]):
        a,b,c,d=[round(v,4) for v in(a,b,c,d)]
        if (a,b)==(c,d): continue
        assert a==c or b==d,("diagonal",a,b,c,d)
        WIRES.add(((a,b),(c,d)))
def label(t,x,y,a=0): BODY.append(f'\t(label {q(t)} (at {n2(x)} {n2(y)} {a}) (effects (font (size 1.27 1.27)) (justify {"left" if a in(0,90) else "right"} bottom)) (uuid "{uid()}"))')
def nc(x,y): BODY.append(f'\t(no_connect (at {n2(x)} {n2(y)}) (uuid "{uid()}"))')
def text(t,x,y,s=1.8,b=False): BODY.append(f'\t(text {q(t)} (exclude_from_sim no) (at {n2(x)} {n2(y)} 0) (effects (font (size {s} {s}){" (bold yes)" if b else ""}) (justify left bottom)) (uuid "{uid()}"))')
def box(x,y,X,Y): BODY.append(f'\t(rectangle (start {n2(x)} {n2(y)}) (end {n2(X)} {n2(Y)}) (stroke (width 0) (type dash)) (fill (type none)) (uuid "{uid()}"))')
npw=[0]
def pwr(kind,x,y,rot=0):
    npw[0]+=1; lid,val={"AGND":("power:GNDA","AGND"),"PGND":("power:GND","PGND"),"+12V":("power:+12V","+12V"),"-12V":("power:-12V","-12V"),"FLAG":("power:PWR_FLAG","PWR_FLAG")}[kind]
    up=kind in("+12V","-12V","FLAG"); o={0:(0,-3.81) if up else (0,3.81),90:(-3.2,0,"left") if up else (3.2,0,"right"),180:(0,3.81) if up else (0,-3.81),270:(3.2,0,"left") if up else (-3.2,0,"right")}[rot]
    place(lid,f"#PWR{npw[0]:03d}" if kind!="FLAG" else f"#FLG{npw[0]:03d}",val,x,y,rot,vt=o,hideval=kind=="FLAG")
FP={"R":"Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder","C":"Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder","film":"Capacitor_THT:C_Rect_L7.2mm_W3.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2",
 "CP":"Capacitor_SMD:CP_Elec_5x5.4","RV":"Potentiometer_THT:Potentiometer_Bourns_PTA4543_Single_Slide","SW":"206:SW_Toggle_Dailywell_2MS1_SPDT","J":"Connector_Audio:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles",
 "D":"Diode_SMD:D_SOD-123","J13":"Connector_IDC:IDC-Header_2x05_P2.54mm_Vertical","J14":"Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical","R1206":"Resistor_SMD:R_1206_3216Metric_Pad1.30x1.75mm_HandSolder","TP":"TestPoint:TestPoint_Pad_D1.5mm","U":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm","J15":"Connector_PinHeader_2.54mm:PinHeader_2x02_P2.54mm_Vertical"}
def part(ref,x,y,rot=0,mir=None,unit=1,**k):
    v=NET[ref]["value"].split(" (")[0]; o=NET[ref]["origin"]; c=re.match(r"[A-Z]+",ref)[0]
    lid={"R":"Device:R","C":"Device:C","RV":"Device:R_Potentiometer_MountingPin","TP":"Connector:TestPoint","SWM":"Switch:SW_SPDT","SWP":"Switch:SW_SPDT","J":"Connector_Audio:AudioJack2_SwitchT","D":"Device:D_Schottky","U":"Amplifier_Operational:TL074"}[c]
    fp=FP.get(ref) or FP[{"SWM":"SW","SWP":"SW"}.get(c,c)]
    if v=="470n": fp=FP["film"]
    if "1206" in NET[ref]["spec"]: fp=FP["R1206"]
    if ref in("C11","C12"): lid,fp="Device:C_Polarized",FP["CP"]
    if ref=="J13": lid="Connector_Generic:Conn_02x05_Odd_Even"
    if ref=="J14": lid="Connector_Generic:Conn_01x04"; 
    if ref=="J15": lid="Connector_Generic:Conn_02x02_Odd_Even"
    ex={"Origin":o}; 
    if NET[ref]["spec"]: ex["Spec"]=NET[ref]["spec"]
    if NET[ref]["mpn"]: ex["MPN"]=NET[ref]["mpn"]
    if c=="U": ex["Datasheet"]="https://www.ti.com/lit/gpn/TL074"
    show={"J13":"Eurorack power","J14":"Monitor (rear)","J15":"Panel lights"}.get(ref, "" if c=="J" else v)
    if c=="J" and int(ref[1:])<=12:            # value is the part; the panel name is drawn as text
        nm=k.pop("val"); show=NET[ref]["value"]; k["hideval"]=True; o=k.get("vt",(0,7.62)); text(nm,x-len(nm)*0.62,y+o[1]+0.8,1.27)
    if c in "RC" and c==ref[0] and not ref.startswith("RV"):
        if rot in(90,270): d=3.81 if c=="C" else 2.54; k.setdefault("rt",(0,-d)); k.setdefault("vt",(0,d))
        else: k.setdefault("rt",(2.54,-1.27,"left")); k.setdefault("vt",(2.54,1.27,"left"))
    return place(lid,ref,show,x,y,rot,mir,unit,fp,extra=ex,**k)
# ---- channels ----
Y0=45.72; DY=38.1
Yc=[Y0+DY*i for i in range(6)]
text("INPUTS 1-3",17.78,Y0-19.05,2.2,True); text("INPUTS 4-6",17.78,Yc[3]-19.05,2.2,True)
for i,Y in enumerate(Yc):
    n=i+1; rr=12+n if n<4 else 14+n
    p=part(f"J{n}",30.48,Y,val=f"IN {n}",rt=(0,-7.62),vt=(0,7.62))
    wire(p["S"],(38.1,Y-2.54)); pwr("AGND",38.1,Y-2.54,90); wire(p["TN"],(38.1,Y+2.54)); wire((38.1,Y+2.54),(38.1,Y+3.81)); pwr("AGND",38.1,Y+3.81)
    c=part(f"C{n}",54.61,Y,90); wire(p["T"],c["1"]); label(f"IN{n}",45.72,Y)
    r=part(f"R{6+n}",63.5,Y+7.62); wire((63.5,Y),r["1"]); pwr("AGND",*r["2"])
    s=part(f"SWP{n}",83.82,Y+2.54,0,"y",rt=(0,-5.08),vt=(0,0),hideval=True)
    wire(c["2"],s["1"]); label(f"AC{n}",73.66,Y); wire(s["3"],(s["3"][0],Y+6.35)); pwr("AGND",s["3"][0],Y+6.35)
    text("PROGRAM",83.82,Y+9.53,1.27)
    m=part(f"SWM{n}",81.28,Y-10.16,rt=(0,-5.08),vt=(0,0),hideval=True); wire((71.12,Y),(71.12,Y-10.16),m["2"]); nc(*m["3"])
    text("MONITOR",77.47,Y-16.51,1.27)
    g=part(f"R{n}",96.52,Y-12.7,90); wire(m["1"],g["1"]); wire(g["2"],(102.87,Y-12.7)); label("MONSUM",102.87,Y-12.7)
    a=part(f"R{rr}",101.6,Y+2.54,90); wire(s["2"],a["1"])
    v=part(f"RV{20+n}",115.57,Y+2.54,180,rt=(-2.54,-6.35,"left"),vt=(-2.54,-3.81,"left")); wire(a["2"],v["2"]); pwr("AGND",*v["1"]); wire(v["MP"],(v["MP"][0],v["1"][1]),v["1"])
    wire(v["3"],(115.57,Y-5.08),(127,Y-5.08))
wire((127,Yc[0]-5.08),(127,Yc[1]-5.08)); wire((127,Yc[1]-5.08),(127,Yc[2]-5.08)); wire((127,Yc[3]-5.08),(127,Yc[4]-5.08)); wire((127,Yc[4]-5.08),(127,Yc[5]-5.08))
# ---- op-amp stages ----
U="Amplifier_Operational:TL074"
def stage(unit,x,yin,inn,inp,out,rf,cf,rp,names):
    yc=yin+2.54; u=part("U1",x,yc,0,"x",unit,rt=(0,-6.35,"left"),vt=(0,6.35,"left"))
    xl,xr=x-12.7,x+12.7
    wire(u[inn],(xl,yin)); wire((xl,yin),(xl,yin-10.16)); wire((xl,yin-10.16),(xl,yin-19.05))
    r=part(rf,x,yin-10.16,90); c=part(cf,x,yin-19.05,90)
    wire((xl,yin-10.16),r["1"]); wire((xl,yin-19.05),c["1"]); wire(r["2"],(xr,yin-10.16)); wire(c["2"],(xr,yin-19.05)); wire((xr,yin-19.05),(xr,yin-10.16)); wire((xr,yin-10.16),(xr,yc)); wire(u[out],(xr,yc))
    b=part(rp,xl,yc+10.16); wire(u[inp],(xl,yc+2.54),b["1"]); pwr("AGND",*b["2"])
    return (xl,yin),(xr,yc)
def outs(yc,j1,j2,net,title,x):
    a=part(j1,x,yc,0,"y",val=title,rt=(0,-6.35),vt=(0,6.35)); b=part(j2,x,yc+17.78,0,"y",val=title,rt=(0,-6.35),vt=(0,6.35))
    xs=x-20.32
    wire(a["T"],(xs,yc)); wire((xs,yc),(xs,yc+17.78),b["T"])
    for p in(a,b):
        wire(p["S"],(p["S"][0]-2.54,p["S"][1])); pwr("AGND",p["S"][0]-2.54,p["S"][1],270); nc(*p["TN"])
    return (xs,yc)
X1=157.48; JX=259.08
text("1-3 SUM (inverting)",X1-12.7,Yc[1]-30.48,2,True)
i1,o1=stage(1,X1,Yc[1]-5.08,"2","3","1","R27","C7","R16",("SUMA",)); wire((127,Yc[1]-5.08),i1); label("SUMA",132.08,Yc[1]-5.08)
text("4-6 SUM (inverting)",X1-12.7,Yc[4]-30.48,2,True)
i2,o2=stage(2,X1,Yc[4]-5.08,"6","5","7","R34","C9","R17",("SUMB",)); wire((127,Yc[4]-5.08),i2); label("SUMB",132.08,Yc[4]-5.08)
for o,rr,lab,net in((o1,"R28","OA","OUT13"),(o2,"R35","OB","OUT46")):
    r=part(rr,220.98,o[1],90); wire(o,(180.34,o[1])); wire((180.34,o[1]),r["1"]); label(lab,185.42,o[1])
    xs=outs(o[1],*(("J7","J8") if net=="OUT13" else ("J11","J12")),net,"1-3" if net=="OUT13" else "4-6",JX); wire(r["2"],xs); label(net,227.33,o[1])
ym=round((Yc[2]+Yc[3])/2/2.54)*2.54
text("ALL (non-inverting overall)",203.2,ym-25.4,2,True)
i3,o3=stage(3,215.9,ym,"9","10","8","R30","C8","R31",("SUMC",))
ra=part("R29",190.5,ym-7.62,90); rb=part("R33",190.5,ym+7.62,90)
wire((180.34,o1[1]),(180.34,ym-7.62),ra["1"]); wire((180.34,o2[1]),(180.34,ym+7.62),rb["1"])
wire(ra["2"],(198.12,ym-7.62)); wire((198.12,ym-7.62),(198.12,ym)); wire(rb["2"],(198.12,ym+7.62)); wire((198.12,ym+7.62),(198.12,ym)); wire((198.12,ym),i3); label("SUMC",198.12,ym,180)
r=part("R32",241.3,o3[1],90); wire(o3,r["1"]); label("OC",229.87,o3[1])
xs=outs(o3[1],"J9","J10","OUTALL","ALL",JX+15.24); wire(r["2"],xs); label("OUTALL",246.38,o3[1])
# ---- monitor ----
ymn=Yc[5]+20.32-2.54; ymn=round(ymn/2.54)*2.54
text("MONITOR (pre-fader, inverting)",X1+22.86,ymn-25.4,2,True)
xm=203.2
i4,o4=stage(4,xm,ymn,"13","12","14","R36","C10","R39",("MONSUM",)); wire((177.8,ymn),i4); label("MONSUM",177.8,ymn)
xb=o4[0]+5.08; wire(o4,(xb,o4[1])); label("OD",o4[0]+1.27,o4[1])
wire((xb,o4[1]-10.16),(xb,o4[1])); wire((xb,o4[1]),(xb,o4[1]+10.16))
j=part("J14",281.94,o4[1]-0,rt=(0,-6.35),vt=(0,8.89))
for rr,dy,net,pin in(("R37",-10.16,"MON_L","1"),("R38",0,"MON_R","3"),("R41",10.16,"MONJ","4")):
    r=part(rr,231.14,o4[1]+dy,90); wire((xb,o4[1]+dy),r["1"]); wire(r["2"],(237.49,o4[1]+dy)); label(net,237.49,o4[1]+dy)
    wire((269.24,j[pin][1]),j[pin]); label(net,269.24,j[pin][1])
wire((261.62,j["2"][1]),j["2"]); pwr("AGND",261.62,j["2"][1],270)
# ---- power ----
bx=299.72; box(bx,25.4,406.4,208.28); text("POWER  +/-12 V Eurorack",bx+2.54,31.75,2.2,True)
J=part("J13",347.98,53.34,rt=(1.27,-8.89),vt=(1.27,10.16))
for a,kx in(("1",-12.7),("2",15.24)):
    e=(347.98+kx,J[a][1]); wire(J[a],e); pwr("-12V",*e,90 if kx<0 else 270)
for a,kx in(("9",-12.7),("10",15.24)):
    e=(347.98+kx,J[a][1]); wire(J[a],e); pwr("+12V",*e,90 if kx<0 else 270)
for s,kx in((("3","5","7"),-12.7),(("4","6","8"),15.24)):
    x=347.98+kx
    for a in s: wire(J[a],(x,J[a][1]))
    wire((x,J[s[0]][1]),(x,J[s[1]][1])); wire((x,J[s[1]][1]),(x,J[s[2]][1]))
    ex=x+(-12.7 if kx<0 else 12.7); wire((x,J[s[1]][1]),(ex,J[s[1]][1])); pwr("PGND",ex,J[s[1]][1])
text("pin 1/2 = -12 V = red stripe",330.2,71.12,1.27)
yp,yn=91.44,132.08
pwr("+12V",309.88,yp-2.54); wire((309.88,yp-2.54),(309.88,yp))
pwr("-12V",309.88,yn+2.54,180); wire((309.88,yn+2.54),(309.88,yn))
for y,d,r0,rot,ends,net,mid in((yp,"D1","R42",180,("A","K"),"V+","P12F"),(yn,"D2","R43",0,("K","A"),"V-","N12F")):
    D=part(d,320.04,y,rot,rt=(0,-3.81),vt=(0,3.81)); D={"A":D["2"],"K":D["1"]}; R=part(r0,335.28,y,90)
    wire((309.88,y),D[ends[0]]); wire(D[ends[1]],R["1"]); label(mid,325.12,y)
    for a,b in((R["2"],(345.44,y)),((345.44,y),(360.68,y)),((360.68,y),(375.92,y)),((375.92,y),(386.08,y))): wire(a,b)
    label(net,340.36,y)
c11=part("C11",345.44,97.79); c12=part("C12",345.44,125.73); c13=part("C13",360.68,97.79); c14=part("C14",360.68,125.73)
for a,b,k,x in((c11,c12,"PGND",345.44),(c13,c14,"AGND",360.68)):
    wire((x,yp),a["1"]); wire(b["2"],(x,yn)); wire(a["2"],(x,111.76)); wire((x,111.76),b["1"]); wire((x,111.76),(x-6.35,111.76)); pwr(k,x-6.35,111.76)
u=part("U1",388.62,111.76,0,None,5,rt=(2.54,-2.54,"left"),vt=(2.54,2.54,"left")); wire((386.08,yp),u["4"]); wire(u["11"],(386.08,yn))
for y in(yp,yn):
    pwr("FLAG",375.92,y,0 if y==yp else 180)
text("AGND is joined to PGND only at R40",bx+5.08,149.86,1.5)
r=part("R40",345.44,160.02,90); wire((332.74,160.02),r["1"]); wire((332.74,160.02),(332.74,162.56)); pwr("AGND",332.74,162.56); wire(r["2"],(358.14,160.02)); wire((358.14,160.02),(358.14,162.56)); pwr("PGND",358.14,162.56)
text("Panel slot lights (LEDs on the panel back)",bx+60.96,149.86,1.5)
jl=part("J15",391.16,162.56,rt=(0,-5.08),vt=(0,7.62))
wire(jl["1"],(381,jl["1"][1])); label("V-",381,jl["1"][1],180); wire(jl["3"],(381,jl["3"][1])); label("V+",381,jl["3"][1],180); nc(*jl["2"]); nc(*jl["4"])
text("rail to rail: no LED current in AGND",bx+60.96,172.72,1.27)
text("Power flags",bx+5.08,177.8,1.5)
for x,k in((317.5,"+12V"),(337.82,"-12V"),(358.14,"PGND"),(378.46,"AGND")):
    up=k[0] in "+-"; wire((x,185.42),(x+7.62,185.42)); pwr("FLAG",x+7.62,185.42); pwr(k,x,185.42,0)
text("Test points",bx+5.08,193.04,1.5)
for i in range(8):
    tp=f"TP{i+1}"; nt=NET[tp]["value"]; x=307.34+12.7*i; t=part(tp,x,201.93,rt=(0,-5.08),vt=(0,0),hideval=True)["1"]
    if nt in("AGND","PGND"): pwr(nt,*t)
    else: wire(t,(x+2.54,t[1])); label(nt,x+2.54,t[1])
text("Circuit after drawing B2060 (7-2-70). Values and origin: docs/netlist.csv.",299.72,213.36,1.4); text("Inputs are AC coupled: audio only, no CV.",299.72,226.06,1.4)
text("Faders must stay 50k LINEAR: the 33k into the wiper shapes the taper.",299.72,219.71,1.4)
# ---- junctions: a point where >=3 wire ends / pins / pass-through segments meet ----
pts={}
for a,b in WIRES:
    for p in(a,b): pts.setdefault(p,0); pts[p]+=1
for p in pts:
    for a,b in WIRES:
        if p in(a,b): continue
        if (a[0]==b[0]==p[0] and min(a[1],b[1])<p[1]<max(a[1],b[1])) or (a[1]==b[1]==p[1] and min(a[0],b[0])<p[0]<max(a[0],b[0])): pts[p]+=2
for p,c in pts.items():
    if c>=3: BODY.append(f'\t(junction (at {n2(p[0])} {n2(p[1])}) (diameter 0) (color 0 0 0 0) (uuid "{uid()}"))')
for a,b in sorted(WIRES): BODY.append(f'\t(wire (pts (xy {n2(a[0])} {n2(a[1])}) (xy {n2(b[0])} {n2(b[1])})) (stroke (width 0) (type default)) (uuid "{uid()}"))')
out=f'(kicad_sch\n\t(version 20250114)\n\t(generator "gen_kicad")\n\t(generator_version "1.0")\n\t(uuid "{ROOTID}")\n\t(paper "A3")\n\t(title_block (title "206 Dual Mixer") (date "2026-11-25") (rev "0.4") (company "Buchla Historic (Eurorack 3U)") (comment 1 "After drawing B2060, 7-2-70"))\n\t(lib_symbols\n'
out+="\n".join("\t\t"+dump(s,2) for s in USED.values())+"\n\t)\n"+"\n".join(BODY)+'\n\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
(K/"206.kicad_sch").write_text(out)
pro=K/"206.kicad_pro"
if not pro.exists(): pro.write_text(json.dumps({"meta":{"filename":"206.kicad_pro","version":3},"sheets":[[ROOTID,"Root"]]},indent=2))
(K/"fp-lib-table").write_text('(fp_lib_table\n  (version 7)\n  (lib (name "206")(type "KiCad")(uri "${KIPRJMOD}/206.pretty")(options "")(descr "206 project footprints"))\n)\n')
fpd=K/"206.pretty"; fpd.mkdir(exist_ok=True)
F=fpd/"SW_Toggle_Dailywell_2MS1_SPDT.kicad_mod"
M3D='\t(model "${KIPRJMOD}/206.3dshapes/Dailywell_2MS1T1B1M2QES.step"\n\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz -90 0 90))\n\t)\n'   # vendor STEP is Y-up, pins along X
if not F.exists():
    ln=lambda l,w,X0,Y0,X1,Y1:f'\t(fp_rect (start {X0} {Y0}) (end {X1} {Y1}) (stroke (width {w}) (type solid)) (fill no) (layer "{l}"))\n'
    F.write_text('(footprint "SW_Toggle_Dailywell_2MS1_SPDT"\n\t(version 20241229)\n\t(generator "gen_kicad")\n\t(layer "F.Cu")\n\t(descr "Dailywell 2MS1T1B1M2QES sub-miniature toggle, SPDT on-on, 2.54 mm pitch, body 5.08x8.13x8.64; drawing 2MSP0361. Panel hole 4.95 mm")\n\t(attr through_hole)\n\t(property "Reference" "REF**" (at 0 -5.3 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n\t(property "Value" "SW_Toggle_Dailywell_2MS1_SPDT" (at 0 5.3 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
     +ln("F.Fab",0.1,-2.54,-4.065,2.54,4.065)+ln("F.SilkS",0.12,-2.65,-4.175,2.65,4.175)+ln("F.CrtYd",0.05,-2.79,-4.32,2.79,4.32)
     +"".join(f'\t(pad "{i+1}" thru_hole {"rect" if i==0 else "circle"} (at 0 {(i-1)*2.54:g}) (size 1.8 1.8) (drill 1.1) (layers "*.Cu" "*.Mask"))\n' for i in range(3))+M3D+")\n")
print("wrote",K/"206.kicad_sch",len(WIRES),"wires")
