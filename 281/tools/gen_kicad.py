"""Draw kicad/281.kicad_sch from docs/netlist.csv (same approach as 292/tools/gen_kicad.py).
Every pin gets a short stub ending in a net label, power symbol or no-connect named exactly as in the netlist,
so the drawing cannot drift from netlist.csv; tools/check_kicad.py proves the two agree.
Parts are found by the nets they join (not by reference), laid out per channel by function; every unit of every
part must be placed exactly once. Symbols/footprints/pin numbers: tools/kicad_map.py.
WARNING: overwrites kicad/281.kicad_sch. Stop using this once the schematic is edited by hand."""
import csv, json, math, pathlib, re, shutil, sys, uuid
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); from kicad_map import sym, DS
ROOT=pathlib.Path(__file__).resolve().parents[1]; K=ROOT/"kicad"; K.mkdir(exist_ok=True)
SS=pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport"); LIBS=SS/"symbols"
NET={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
PINNET={ref:dict(x.split("=") for x in r["pins"].split(";")) for ref,r in NET.items()}
NS=uuid.UUID("5f0b2810-1978-4016-8281-000000000281"); cnt=[0]
def uid(*k):
    if not k: cnt[0]+=1; k=(cnt[0],)
    return str(uuid.uuid5(NS,"/".join(map(str,k))))
ROOTID=uid("root")
# ---------------- s-expressions and library symbols ----------------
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
    if lib not in _lib: _lib[lib]={x[1].strip('"'):x for x in parse(((K if lib=="281" else LIBS)/f"{lib}.kicad_sym").read_text()) if isinstance(x,list) and x[0]=="symbol"}
    s=_lib[lib][n]; e=next((x for x in s if isinstance(x,list) and x[0]=="extends"),None)
    if e:                                         # flatten a derived symbol
        pn=e[1].strip('"'); par=json.loads(json.dumps(libsym(f"{lib}:{pn}")))
        par[1]=q(pn); own={p[1]:p for p in s if isinstance(p,list) and p[0]=="property"}
        out=[]
        for x in par:
            if isinstance(x,list) and x[0]=="property": out.append(own.get(x[1],x)); continue
            if isinstance(x,list) and x[0]=="symbol": x[1]=x[1].replace(f'"{pn}_',f'"{n}_')
            out.append(x)
        names={x[1] for x in out if isinstance(x,list) and x[0]=="property"}
        last=max(i for i,x in enumerate(out) if isinstance(x,list) and x[0]=="property")
        out[last+1:last+1]=[v for k,v in own.items() if k not in names]   # properties only the child has
        s=out
    s=json.loads(json.dumps(s)); s[1]=q(lid); return s
# project symbols: KiCad has no dual PNP with the PMP5201Y pinout (datasheet v.6, SOT363-3: 1 B1, 2 B2, 3 C2, 4 E2,
# 5 E1, 6 C1), so the E1B1C2E2B2C1 symbol is copied with its pins renumbered by name into kicad/281.kicad_sym
PROJSYM={"Q_Dual_PNP_PNP_B1B2C2E2E1C1":("Transistor_BJT:Q_Dual_PNP_PNP_E1B1C2E2B2C1",{"B1":"1","B2":"2","C2":"3","E2":"4","E1":"5","C1":"6"})}
def projlib():
    out=[]
    for n,(base,num) in PROJSYM.items():
        b=base.split(":")[1]; s=libsym(base); s[1]=q(n)
        def walk(x):
            if not isinstance(x,list): return
            if x[0]=="symbol" and x[1].startswith(f'"{b}_'): x[1]=x[1].replace(f'"{b}_',f'"{n}_')
            if x[0]=="property" and x[1] in('"Value"','"Description"'):
                x[2]=q(n) if x[1]=='"Value"' else q("Dual PNP/PNP, pins 1 B1, 2 B2, 3 C2, 4 E2, 5 E1, 6 C1 (Nexperia PMP5201Y)")
            if x[0]=="pin":
                g={z[0]:z for z in x if isinstance(z,list)}; g["number"][1]=q(num[g["name"][1].strip('"')])
            for y in x: walk(y)
        walk(s); out.append(s)
    (K/"281.kicad_sym").write_text("(kicad_symbol_lib\n\t(version 20241209)\n\t(generator \"gen_kicad\")\n\t(generator_version \"9.0\")\n"
                                   +"\n".join("\t"+dump(x,1) for x in out)+"\n)\n")
    (K/"sym-lib-table").write_text('(sym_lib_table\n  (version 7)\n  (lib (name "281")(type "KiCad")(uri "${KIPRJMOD}/281.kicad_sym")(options "")(descr "281 project symbols"))\n)\n')
projlib()
USED={}; PINS={}
def use(lid):
    if lid in USED: return
    s=USED[lid]=libsym(lid); PINS[lid]={}
    for u in s:
        if isinstance(u,list) and u[0]=="symbol":
            unit,style=map(int,u[1].strip('"').rsplit("_",2)[1:])
            if style>1: continue                  # De Morgan body of the 4001: not used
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
    use(lid); pw=ref.startswith("#"); th=90 if rot in(90,270) else 0
    def pr(name,v,o,hide):
        jj=o[2] if len(o)>2 and o[2] else ""
        if rot in(90,270) and jj: jj={"left":"right","right":"left"}[jj]
        j=f" (justify {jj})" if jj else ""
        return f'\t\t(property {q(name)} {q(v)} (at {n2(x+o[0])} {n2(y+o[1])} {th}) (effects (font (size 1.27 1.27)){j})'+(" (hide yes)" if hide else "")+")"
    L=[f'\t(symbol (lib_id {q(lid)}) (at {n2(x)} {n2(y)} {rot})'+(f" (mirror {mir})" if mir else "")+f' (unit {unit}) (exclude_from_sim no) (in_bom {"no" if pw else "yes"}) (on_board {"no" if pw else "yes"}) (dnp no) (uuid "{uid("s",ref,unit)}")']
    ex=dict(extra or {}); ds=ex.pop("Datasheet","")
    L.append(pr("Reference",ref,rt or (0,-5.08),pw or hideref)); L.append(pr("Value",val,vt or (0,5.08),hideval))
    L.append(pr("Footprint",fp,(0,0),True)); L.append(pr("Datasheet",ds,(0,0),True)); L.append(pr("Description","",(0,0),True))
    for k,v in ex.items(): L.append(pr(k,v,(0,0),True))
    for k in PINS[lid]: L.append(f'\t\t(pin {q(k)} (uuid "{uid("p",ref,unit,k)}"))')
    L.append(f'\t\t(instances (project "281" (path "/{ROOTID}" (reference {q(ref)}) (unit {unit}))))\n\t)')
    BODY.append("\n".join(L))
WIRES=set()
def wire(a,b):
    a=tuple(round(v,4) for v in a); b=tuple(round(v,4) for v in b)
    if a!=b: assert a[0]==b[0] or a[1]==b[1],("diagonal",a,b); WIRES.add((a,b))
def label(t,x,y,a=0): BODY.append(f'\t(label {q(t)} (at {n2(x)} {n2(y)} {a}) (effects (font (size 1.27 1.27)) (justify {"left" if a in(0,90) else "right"} bottom)) (uuid "{uid()}"))')
def nc(x,y): BODY.append(f'\t(no_connect (at {n2(x)} {n2(y)}) (uuid "{uid()}"))')
def text(t,x,y,s=1.8,b=False): BODY.append(f'\t(text {q(t)} (exclude_from_sim no) (at {n2(x)} {n2(y)} 0) (effects (font (size {s} {s}){" (bold yes)" if b else ""}) (justify left bottom)) (uuid "{uid()}"))')
def box(x,y,X,Y): BODY.append(f'\t(rectangle (start {n2(x)} {n2(y)}) (end {n2(X)} {n2(Y)}) (stroke (width 0) (type dash)) (fill (type none)) (uuid "{uid()}"))')
PWR={"AGND":("power:GNDA",0),"+12V":("power:+12V",1),"-12V":("power:-12V",1),"FLAG":("power:PWR_FLAG",1)}
npw=[0]
def pwr(kind,x,y,d):
    """power symbol whose pin is at (x,y), graphic pointing in direction d (unit vector, screen coords)"""
    npw[0]+=1; lid,up=PWR[kind]
    ang={(0,1):0,(1,0):90,(0,-1):180,(-1,0):270} if not up else {(0,-1):0,(-1,0):90,(0,1):180,(1,0):270}
    rot=ang[d]; o={(0,1):(0,3.81),(0,-1):(0,-3.81),(1,0):(3.2,0,"left"),(-1,0):(-3.2,0,"right")}[d]
    place(lid,f"#PWR{npw[0]:03d}" if kind!="FLAG" else f"#FLG{npw[0]:03d}",kind if kind!="FLAG" else "PWR_FLAG",x,y,rot,vt=o,hideval=kind=="FLAG")
STUB=2.54; G=lambda n:n*2.54
def geo(lid,x,y,rot,mir,unit):
    out=[]
    for k,(u,px,py,a) in PINS[lid].items():
        if u not in(0,unit): continue
        dx,dy=xf(px,py,rot,mir); ux,uy=xf(-round(math.cos(math.radians(a))),-round(math.sin(math.radians(a))),rot,mir)
        out.append((k,(round(x+dx,4),round(y+dy,4)),(int(ux),int(uy))))
    return out
def hook(ref,lid,x,y,rot,mir,unit):
    """stub + label / power symbol / no-connect on every pin of this unit"""
    _,_,alias,extra_nc=sym(ref,NET[ref]); rev={v:k for k,v in alias.items()}
    G_=geo(lid,x,y,rot,mir,unit)
    for k,P,d in G_:
        net="NC" if k in extra_nc else PINNET[ref].get(rev.get(k,k))
        assert net,(ref,k)
        if net=="NC": nc(*P); continue
        E=(P[0]+d[0]*STUB,P[1]+d[1]*STUB); wire(P,E)
        if net in PWR:
            if d[1]==0:                           # ground on a sideways stub: bend away from the part's other pins
                side=[Q for kk,Q,dd in G_ if dd==d and kk!=k and abs(Q[0]-P[0])<0.01 and abs(Q[1]-P[1])<=5.09]
                above=any(Q[1]<P[1] for Q in side); below=any(Q[1]>P[1] for Q in side)
                if not(above and below):
                    v=(0,-1) if below else (0,1); F=(E[0],E[1]+v[1]*STUB); wire(E,F); pwr(net,*F,v); continue
            pwr(net,*E,d)
        else: label(net,*E,{(1,0):0,(-1,0):180,(0,-1):90,(0,1):270}[d])
# ---------------- finding parts by their nets ----------------
DONE=set()
def F(*nets,val=None,many=False):
    """refs whose set of pin nets is exactly `nets` (and value, if given)"""
    s=set(nets); r=[k for k in NET if set(PINNET[k].values())==s and (val is None or NET[k]["value"]==val)]
    if many: return r
    assert len(r)==1,(nets,val,r); return r[0]
def pinned(val,pin,net):
    r=[k for k in NET if NET[k]["value"]==val and PINNET[k].get(pin)==net]; assert len(r)==1,(val,pin,net,r); return r[0]
ROT={"D":90}                                      # diodes and LEDs stand upright like the resistors
def textpos(ref,g,v):
    """reference / value offsets for one unit with pin geometry g"""
    c=re.match(r"[A-Z]+",ref)[0]
    ups=any(d==(0,-1) for _,_,d in g); downs=any(d==(0,1) for _,_,d in g); sides=any(d[1]==0 for _,_,d in g)
    top=max([-P[1] for _,P,_ in g]+[2.54]); bot=max([P[1] for _,P,_ in g]+[2.54]); wid=max([abs(P[0]) for _,P,_ in g]+[2.54])
    lefts=any(d==(-1,0) for _,_,d in g); rights=any(d==(1,0) for _,_,d in g)
    if c=="RV": return ((-2.5,-0.6,"right"),(-2.5,1.6,"right")) if "trim" in v else ((-4,-8.4,"right"),(-4,-6.0,"right"))
    if not sides or ((ups or downs) and lefts and not rights): return (wid+1.6,-0.6,"left"),(wid+1.6,1.4,"left")
    if (ups or downs) and rights and not lefts: return (-wid-1.6,-0.6,"right"),(-wid-1.6,1.4,"right")
    if not ups: return (0,-top-5.0),(0,-top-2.6)
    if not downs: return (0,bot+2.6),(0,bot+5.0)
    return (0,-top-3.2),(0,bot+3.2)
def extent(ref,unit=1,rot=None,mir=None):
    """(left, right) reach of one unit incl. stubs, labels and its text, from the symbol origin"""
    lid=sym(ref,NET[ref])[0]; use(lid); rot=ROT.get(ref[0],0) if rot is None else rot
    g=geo(lid,0,0,rot,mir,unit); xs=[P[0] for _,P,_ in g]; v=NET[ref]["value"].split(" (")[0]
    l=-min(xs+[0])+(11 if any(d==(-1,0) for _,_,d in g) else 0)
    r=max(xs+[0])+(11 if any(d==(1,0) for _,_,d in g) else 0)
    n=max(len(v),len(ref)+1)*1.1+1
    for o in textpos(ref,g,v):
        if len(o)>2 and o[2]=="left": r=max(r,o[0]+n)
        elif len(o)>2: l=max(l,-o[0]+n)
        else: l,r=max(l,n/2),max(r,n/2)
    if NET[ref]["value"]=="3.5mm jack": l=max(l,8)     # jack body left of its pins
    return l,max(r,3)
NAMES={}                                          # jack ref -> panel name (drawn as text)
def part(ref,x,y,unit=1,rot=None,mir=None):
    assert (ref,unit) not in DONE,(ref,unit); DONE.add((ref,unit))
    lid,fp,_,_=sym(ref,NET[ref]); r=NET[ref]; v=r["value"].split(" (")[0]; c=re.match(r"[A-Z]+",ref)[0]
    rot=ROT.get(ref[0],0) if rot is None else rot
    ex={"Origin":r["origin"]}
    if r["spec"]: ex["Spec"]=r["spec"]
    if r["mpn"]: ex["MPN"]=r["mpn"]
    if v in DS: ex["Datasheet"]=DS[v]
    use(lid); g=geo(lid,0,0,rot,mir,unit); top=max([-P[1] for _,P,_ in g]+[2.54]); rt,vt=textpos(ref,g,v)
    place(lid,ref,v,x,y,rot,mir,unit,fp,extra=ex,rt=rt,vt=vt,hideval=r["value"]=="3.5mm jack")
    if ref in NAMES: text(NAMES[ref],x-4,y-top-10,1.5,True)
    if ref=="J21": return j21(lid,x,y)
    hook(ref,lid,x,y,rot,mir,unit)
def row(items,x0,y,gap=G(1)):
    """place items left to right from x0 on row y; item = ref or (ref, unit[, rot, mir]); returns the end x"""
    x=x0
    for it in items:
        ref,unit,rot,mir=(it if isinstance(it,tuple) else (it,))+(1,None,None)[len(it if isinstance(it,tuple) else (it,))-1:]
        l,r=extent(ref,unit,rot,mir); px=G(math.ceil((x+l)/G(1)))
        part(ref,px,y,unit,rot,mir); x=px+r+gap
    return x
def j21(lid,x,y):
    """Eurorack header: rails out sideways, the three ground pins per side on one bus"""
    P={k:Q for k,Q,_ in geo(lid,x,y,0,None,1)}
    for (lo,gnd,hi),sx in((("1","3 5 7","9"),-1),(("2","4 6 8","10"),1)):
        for k,kind in((lo,"-12V"),(hi,"+12V")):
            assert PINNET["J21"][k]==kind
            E=(P[k][0]+sx*G(5),P[k][1]); wire(P[k],E); pwr(kind,*E,(sx,0))
        ks=gnd.split(); bx=P[ks[0]][0]+sx*G(2)
        for k in ks: assert PINNET["J21"][k]=="AGND"; wire(P[k],(bx,P[k][1]))
        wire((bx,P[ks[0]][1]),(bx,P[ks[-1]][1])); E=(bx+sx*G(2),P[ks[1]][1]); wire((bx,P[ks[1]][1]),E)
        F_=(E[0],E[1]+G(1)); wire(E,F_); pwr("AGND",*F_,(0,1))
    text("pin 1/2 = -12 V = red stripe",x-G(6),y+G(9),1.27)
# ---------------- one channel ----------------
WCH=G(132)
def channel(c,bx,by,partner,top):
    p=lambda s:f"{c}_{s}"; jk=lambda n,*o:F(p(n),"AGND",*o,val="3.5mm jack")
    box(bx-G(2),by-G(2),bx+WCH,by+G(112))
    text(f"CHANNEL {c}  (B2810A {'top' if top else 'bottom'} section{', refs +200' if c in 'CD' else ''})",bx,by+G(1),2.5,True)
    ic1=pinned("TL074H","1",p("A")); ota=pinned("LM13700","1",p("IABC")) if any(PINNET[k].get("1")==p("IABC") for k in NET) else pinned("LM13700","16",p("IABC"))
    ou=3 if PINNET[ota]["1"]==p("IABC") else 1
    for n,j in(("ATTACK CV","CVA"),("DECAY CV","CVD"),("TRIGGER","JTRIG")): NAMES[jk(j)]=f"{n} {c}"
    NAMES[jk("OJ","NC")]=f"OUT {c}"; NAMES[jk("PJ","NC")]=f"PULSE {c}"
    y=by+G(16); text("ATTACK / DECAY: knob (VREF 5 V) + CV summed at N_A / N_D; CD4066 (pair block) passes the active one to VB",bx,y-G(11),1.5)
    row([jk("CVA"),F("AGND",p("WA"),"VREF"),F("VREF",p("WA")),F(p("WA"),p("NA")),F(p("CVA"),p("NA")),F(p("NA"),"AGND"),
         jk("CVD"),F("AGND",p("WD"),"VREF"),F("VREF",p("WD")),F(p("WD"),p("ND")),F(p("CVD"),p("ND")),F(p("ND"),"AGND")],bx+G(2),y)
    y+=G(18); text("EXPO CONVERTER: matched PNP pair, JFET servo sets the reference current (RV = 10 s calibration); collector -> Iabc",bx,y-G(11),1.5)
    q1=F(p("VB"),p("E"),p("QC"),p("BR"),p("QG"))
    row([F(p("VB"),"AGND"),(q1,1),(q1,2),F(p("QG"),p("E"),p("ZS")),F("V-",p("ZS")),F(p("QG"),"V-"),F("V+",p("E")),
         F("VREF",p("TRW")),F(p("TRW"),p("BR")),F(p("BR"),"AGND"),F(p("QC"),p("IABC"))],bx+G(2),y)
    y+=G(18); text("OTA + INTEGRATOR: error amp = 48 L - 47 OUT drives the OTA; OTA current into C1 (TL074 B) = linear slope",bx,y-G(11),1.5)
    row([(ota,ou),F(p("OP"),"AGND"),F(p("ON"),"AGND"),F(p("A"),p("ON")),F(p("A"),p("AL")),F(p("L"),p("P3")),(ic1,1),
         F(p("A"),p("N2")),F(p("OUT"),p("N2")),F(p("P5"),"AGND"),F(p("INT"),p("N6")),F(p("INT"),p("OUT")),(ic1,2)],bx+G(2),y)
    y+=G(18); text("END OF CYCLE: comparator (0.71 V / about 9 V, TL074 C); C2 (via 470R) makes the ~1 ms pulse, clamped at -9.7 V; pulse out 10 V",bx,y-G(11),1.5)
    e=row([F(p("CMP"),p("P10")),F(p("P10"),"AGND"),F("VREF",p("P10")),F(p("C"),p("P10")),(ic1,3),F(p("C"),p("CMP")),F(p("C"),p("CR")),F(p("CR"),p("PD")),
         F(p("PD"),"AGND"),F(p("PD"),"V-"),F("AGND",p("PDK")),F(p("PD"),p("PDK")),F(p("PD"),p("PULSE")),
         F(p("PULSE"),"AGND"),F(p("PULSE"),p("PJ")),F("AGND",p("PJ")),jk("PJ","NC")],bx+G(2),y); assert e<bx+WCH,("end of cycle row too wide",e,bx+WCH)
    y+=G(18); text("TRIGGER + MODE: AC-coupled jack (Dave Brown Alt 3, clamp diode resets the cap); switch picks cycle (own pulse) / trans (TR latch) / sust (gate); TL074 D",bx,y-G(11),1.5)
    sw=F(p("N20"),p("SWC"),p("SWT"),p("JTRIG"))
    e=row([jk("JTRIG"),F(p("JTRIG"),p("ACC"),val="1M"),F(p("JTRIG"),p("ACC"),val="10n"),F("AGND",p("ACC")),F(p("ACC"),p("N20")),sw,
         F(p("PULSE"),p("SWC")),F(p("TR"),p("SWT")),F(p("TR"),"V+",val="4.7M"),F(p("TR"),"V+",val="47n"),
         F(p("N20"),p("TP")),F(p("TP"),"AGND"),F(p("TN"),"AGND"),F("VREF",p("TN")),F(p("TO"),p("T")),(ic1,4)],bx+G(2),y); assert e<bx+WCH,("trigger row too wide",e,bx+WCH)
    y+=G(18); text("OUTPUT + LAMP",bx,y-G(11),1.5)
    row([F(p("OUT"),p("OJ")),(jk("OJ","NC"),1,0,"y"),F(p("OUT"),p("LB")),F(p("LB"),"AGND"),F(p("LB"),p("LE"),p("LED")),F(p("LE"),"AGND"),F("V+",p("LED"))],bx+G(2),y)
# ---------------- one pair: logic, quadrature ----------------
WPR=G(150)
def pairblock(X,Y,bx,by):
    x=lambda s:f"{X}_{s}"; y_=lambda s:f"{Y}_{s}"; Q=f"Q{X}{Y}"
    box(bx-G(2),by-G(2),bx+WPR,by+G(112))
    text(f"PAIR {X}/{Y}: latches, switches, OTA spare, quadrature",bx,by+G(1),2.5,True)
    n1=pinned("CD4001B","5",x("L")); n2=pinned("CD4001B","5",y_("L")); sw=pinned("CD4066B","1",x("ND")); ota=pinned("LM13700","1",x("IABC"))
    y=by+G(16); text(f"LATCH {X} (CD4001, VL = 10 V): L = NOR(G1, G2); G1 = NOR(L, T); G2 = NOR(A_L, T); G4 = quadrature gate",bx,y-G(11),1.5)
    row([(n1,1),(n1,2),(n1,3),(n1,4),(n1,5)],bx+G(2),y,G(4))
    y+=G(18); text(f"LATCH {Y}",bx,y-G(11),1.5)
    row([(n2,1),(n2,2),(n2,3),(n2,4),(n2,5)],bx+G(2),y,G(4))
    y+=G(18); text(f"CV SWITCHES (CD4066): A decay {X}, B attack {X}, C attack {Y}, D decay {Y}; on = high (L for attack, G1 for decay)",bx,y-G(11),1.5)
    row([(sw,1),(sw,2),(sw,3),(sw,4),(sw,5)],bx+G(2),y,G(4))
    y+=G(18); text("POWER UNITS (TL074 x2, LM13700) and unused LM13700 buffers (input to V-, output open)",bx,y-G(11),1.5)
    row([(pinned("TL074H","1",x("A")),5),(pinned("TL074H","1",y_("A")),5),(ota,5),(ota,2),(ota,4)],bx+G(2),y,G(4))
    y+=G(18); text(f"QUADRATURE: switch {Q} low = quadrature; {X} top (end of attack) starts {Y} (47k Dave Brown) and {Y} gates {X} through D1 / G4; two lamps in series",bx,y-G(11),1.5)
    row([F(x("TP"),x("QJ")),F(y_("CMP"),x("QJ")),F(x("QJ"),x("G4")),F(y_("G4"),y_("TP")),F(x("CMP"),y_("QX")),
         F("AGND",f"{Q}14","V+"),F(f"{Q}14",Q),F(f"{Q}LK",f"{Q}14"),F("V+",f"{Q}LM"),F(f"{Q}LM",f"{Q}LK")],bx+G(2),y)
# ---------------- sheet ----------------
Y0=G(6)
for k,(X,Y) in enumerate((("A","B"),("C","D"))):
    by=Y0+k*G(118)
    channel(X,G(8),by,Y,True); channel(Y,G(8)+WCH+G(5),by,X,False); pairblock(X,Y,G(8)+2*(WCH+G(5)),by)
YS=Y0+2*G(118); W=2*(WCH+G(5))+WPR
box(G(6),YS-G(2),G(8)+W,YS+G(52))
text("REFERENCES: LM4040 5.000 V -> VREF (buffer, knobs and thresholds); x2 -> VL 10.0 V (CMOS supply, latch high level)",G(8),YS+G(1),2.2,True)
ic9=pinned("TL072H","1","VRO")
row([pinned("LM4040-5.0","K","VR"),F("V+","VR"),(ic9,1),F("VRO","VREF"),F("VREF","VREFN"),F("VRO","VREFN"),F("VREF","AGND",val="1u"),
     (ic9,2),F("VLO","VL"),F("VL","VLN"),F("VLN","AGND"),F("VLO","VLN"),F("VL","AGND",val="1u"),(ic9,3)],G(10),YS+G(12))
text("POWER: +/-12 V Eurorack, reverse-protected (B5819W) and filtered (2R2 / 10u) -> V+ / V-; one ground (AGND); white power lamp",G(205),YS+G(1),2.2,True)
part("J21",G(222),YS+G(14))
row([F("+12V","P12F"),F("N12F","-12V"),F("P12F","V+"),F("N12F","V-")]+F("V+","AGND",val="10u",many=True)+F("AGND","V-",val="10u",many=True)+[F("V+","PWRL"),F("PWRL","AGND")],G(240),YS+G(14))
# OR'S (original faceplate; not on B2810A): A|B = max(A, level x B), C|D = max(C, level x D); TL074 IC11 super diodes
XO_=G(318); text("OR'S (original faceplate, circuit designed here): super diodes into one node = max(X, level x Y)",XO_,YS+G(1),2.2,True)
ic11=pinned("TL074H","3","A_OUT")
for i,(X,Y,u) in enumerate((("A","B",(1,2)),("C","D",(3,4)))):
    o=f"OR{X}{Y}"; jo=F(f"{o}_J","NC","AGND",val="3.5mm jack"); NAMES[jo]=f"{X} OR {Y}"
    row([F("AGND",f"{o}_W",f"{Y}_OUT"),(ic11,u[1]),F(f"{o}_{Y}",o),(ic11,u[0]),F(f"{o}_{X}",o),F(o,"V-"),F(o,f"{o}_J"),(jo,1,0,"y")]+([(ic11,5)] if i==0 else []),XO_+G(2),YS+G(14+32*i))
text("Decoupling: one 100n per supply pin, next to IC1/IC5/IC201/IC205/IC11/IC9 (V+, V-), IC4/IC204 (V+, V-), CD4001/CD4066 (VL), and at the connector",G(8),YS+G(26),1.5)
row(F("V+","AGND",val="100n",many=True)+F("AGND","V-",val="100n",many=True)+F("VL","AGND",val="100n",many=True),G(10),YS+G(36),G(0.5))
text("Power flags",G(300),YS+G(26),1.5)
for i,n in enumerate(("+12V","-12V","AGND","V+","V-","VL")):
    x=G(302+8*i); y=YS+G(36); pwr("FLAG",x,y,(0,-1)); wire((x,y),(x,y+G(2)))
    if n in PWR: pwr(n,x,y+G(2),(0,1))
    else: label(n,x,y+G(2),270)
text("Circuit after drawing B2810A (Buchla & Associates, 281A rev 10/16/78) with Dave Brown's 2024 mods. Values and origin: docs/netlist.csv; deviations: docs/SPEC.md section 5.",G(8),YS+G(44),1.6)
text("Refs: channels A/B = drawing numbers (top/bottom section), C/D = +200; new parts from 400. Remote (Buchla 300) not built. Mode switches SW1 SW2 SW4 SW5: Salecom T812, panel mounted and wired (SPEC 8.2).",G(8),YS+G(47),1.6)
# board to board (SPEC 6): pin header Jn (control board rear) mates with socket Jn+10 (main board front), same nets pin for pin
YB2=YS+G(56); x=G(10)
text("BOARD TO BOARD (SPEC 6): pin headers J31-J34 on the control board rear mate with sockets J41-J44 on the main board front (H1-H4, same nets pin for pin; H3 pin 7 = key); top-corner M3 standoffs: SMT MH1 MH2 on the control board, holes MH11 MH12 on the main board",G(8),YB2+G(1),2.2,True)
for h in range(1,5):
    for ref in(f"J{30+h}",f"J{40+h}"):
        lid=sym(ref,NET[ref])[0]; use(lid); tp=max(-P[1] for _,P,_ in geo(lid,0,0,0,None,1)); x=row([ref],x,YB2+G(9)+tp,G(1))
    x+=G(3)
for k in(1,2):
    for ref in(f"MH{k}",f"MH{10+k}"):
        lid=sym(ref,NET[ref])[0]; use(lid); tp=max(-P[1] for _,P,_ in geo(lid,0,0,0,None,1)); x=row([ref],x,YB2+G(9)+tp,G(1))
box(G(6),YB2-G(2),x,YB2+G(25))
# every unit of every part placed exactly once
need={(ref,u) for ref in NET for u in {v[0] for v in (use(sym(ref,NET[ref])[0]) or PINS[sym(ref,NET[ref])[0]]).values()}-{0}}
assert need==DONE,("unplaced",sorted(need-DONE)[:20],"extra",sorted(DONE-need)[:20])
# ---------------- output ----------------
pts={}
for a,b in WIRES:
    for p_ in(a,b): pts[p_]=pts.get(p_,0)+1
for p_ in pts:
    for a,b in WIRES:
        if p_ in(a,b): continue
        if (a[0]==b[0]==p_[0] and min(a[1],b[1])<p_[1]<max(a[1],b[1])) or (a[1]==b[1]==p_[1] and min(a[0],b[0])<p_[0]<max(a[0],b[0])): pts[p_]+=2
for p_,c in pts.items():
    if c>=3: BODY.append(f'\t(junction (at {n2(p_[0])} {n2(p_[1])}) (diameter 0) (color 0 0 0 0) (uuid "{uid()}"))')
for a,b in sorted(WIRES): BODY.append(f'\t(wire (pts (xy {n2(a[0])} {n2(a[1])}) (xy {n2(b[0])} {n2(b[1])})) (stroke (width 0) (type default)) (uuid "{uid()}"))')
out=f'(kicad_sch\n\t(version 20250114)\n\t(generator "gen_kicad")\n\t(generator_version "1.0")\n\t(uuid "{ROOTID}")\n\t(paper "A0")\n\t(title_block (title "281 Quad Function Generator") (date "2026-11-29") (rev "0.1") (company "Buchla Historic (Eurorack 3U)") (comment 1 "After drawing B2810A, 281A rev 10/16/78, with Dave Brown mods"))\n\t(lib_symbols\n'
out+="\n".join("\t\t"+dump(s,2) for s in USED.values())+"\n\t)\n"+"\n".join(BODY)+'\n\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n'
(K/"281.kicad_sch").write_text(out)
pro=K/"281.kicad_pro"
if not pro.exists(): pro.write_text(json.dumps({"meta":{"filename":"281.kicad_pro","version":3},"sheets":[[ROOTID,"Root"]]},indent=2))
(K/"fp-lib-table").write_text('(fp_lib_table\n  (version 7)\n  (lib (name "281")(type "KiCad")(uri "${KIPRJMOD}/281.pretty")(options "")(descr "281 project footprints"))\n)\n')
# project footprints: the 206 toggle and the Alpha 9 mm pot with its bushing tabs named MP (shell to AGND)
fpd=K/"281.pretty"; fpd.mkdir(exist_ok=True); d3=K/"281.3dshapes"; d3.mkdir(exist_ok=True)
sw=fpd/"SW_Toggle_Dailywell_2MS1_SPDT.kicad_mod"
if not sw.exists(): sw.write_text((ROOT.parent/"206/kicad/206.pretty/SW_Toggle_Dailywell_2MS1_SPDT.kicad_mod").read_text().replace("206.3dshapes","281.3dshapes"))
st=ROOT.parent/"206/kicad/206.3dshapes/Dailywell_2MS1T1B1M2QES.step"
if st.exists() and not (d3/st.name).exists(): shutil.copy(st,d3/st.name)
# mode switch Salecom T812 (T80-T SP3T on-on-on): body 11.43 x 12.70 x 12.83 deep is too deep for the 10 mm panel-board
# spacing, so it sits on the panel and passes through a board cutout; four wire pads to the right (SPEC 8.2).
# Origin = bushing centre (panel hole). Pads: 3 = C (lug 2), 1 = cycle (lug 6), 2 = trans (lug 4), 4 = sust (lug 1).
CW,CH_=11.63,12.90; PX=7.15
t812=["(footprint \"SW_Salecom_T812_Wired\"","\t(version 20241229)","\t(generator \"gen_kicad\")","\t(layer \"F.Cu\")",
      "\t(descr \"Salecom T812 (T80-T SP3T on-on-on), panel mounted, solder lugs wired to the 4 pads; board cutout for the body 11.43 x 12.70, 12.83 deep + 4 mm lugs. Jumper lugs 3-5. Panel hole 6.35\")",
      "\t(attr through_hole)",
      "\t(property \"Reference\" \"REF**\" (at 0 -7.6 0) (layer \"F.SilkS\") (effects (font (size 1 1) (thickness 0.15))))",
      "\t(property \"Value\" \"SW_Salecom_T812_Wired\" (at 0 7.6 0) (layer \"F.Fab\") (effects (font (size 1 1) (thickness 0.15))))",
      f"\t(fp_rect (start {-CW/2} {-CH_/2}) (end {CW/2} {CH_/2}) (stroke (width 0.05) (type solid)) (fill no) (layer \"Dwgs.User\"))",   # the cutout itself (with corner reliefs) is drawn by gen_pcb.py
      "\t(fp_rect (start -5.715 -6.35) (end 5.715 6.35) (stroke (width 0.1) (type solid)) (fill no) (layer \"F.Fab\"))",
      f"\t(fp_rect (start {-CW/2-0.25} {-CH_/2}) (end {PX+1.05} {CH_/2}) (stroke (width 0.05) (type solid)) (fill no) (layer \"F.CrtYd\"))",   # top/bottom = the cutout edge: the 12.70 body can only sit inside the 12.90 hole
      "\t(fp_text user \"C=lug2 1=lug6 2=lug4 4=lug1, jumper 3-5\" (at 0 0 90) (layer \"F.Fab\") (effects (font (size 0.8 0.8) (thickness 0.12))))"]
t812+= [f"\t(pad \"{n}\" thru_hole {'rect' if n=='3' else 'circle'} (at {PX} {y}) (size 1.6 1.6) (drill 1.0) (layers \"*.Cu\" \"*.Mask\"))"
        for n,y in(("3",-3.81),("1",-1.27),("2",1.27),("4",3.81))]
(fpd/"SW_Salecom_T812_Wired.kicad_mod").write_text("\n".join(t812+[")"])+"\n")
# PPS film chip capacitor Panasonic ECHU, size D (6041 / 2416): body 6.0 x 4.1, height 2.8 (0.18u) / 3.2 (0.22u).
# Reflow land from the Panasonic ECHU datasheet (Mar. 2006): A 3.8 (gap) B 7.8 (outside) C 3.8 (pad width).
pps=["(footprint \"C_PPS_Panasonic_ECHU_6041\"","\t(version 20241229)","\t(generator \"gen_kicad\")","\t(layer \"F.Cu\")",
     "\t(descr \"Panasonic ECHU(X) stacked PPS film chip capacitor, size D 6.0 x 4.1 mm (6041/2416); land A 3.8 B 7.8 C 3.8 per datasheet\")",
     "\t(attr smd)",
     "\t(property \"Reference\" \"REF**\" (at 0 -3.2 0) (layer \"F.SilkS\") (effects (font (size 1 1) (thickness 0.15))))",
     "\t(property \"Value\" \"C_PPS_Panasonic_ECHU_6041\" (at 0 3.2 0) (layer \"F.Fab\") (effects (font (size 1 1) (thickness 0.15))))",
     "\t(fp_rect (start -3 -2.05) (end 3 2.05) (stroke (width 0.1) (type solid)) (fill no) (layer \"F.Fab\"))",
     "\t(fp_rect (start -4.15 -2.3) (end 4.15 2.3) (stroke (width 0.05) (type solid)) (fill no) (layer \"F.CrtYd\"))",
     "\t(fp_line (start -1.2 -2.16) (end 1.2 -2.16) (stroke (width 0.12) (type solid)) (layer \"F.SilkS\"))",
     "\t(fp_line (start -1.2 2.16) (end 1.2 2.16) (stroke (width 0.12) (type solid)) (layer \"F.SilkS\"))"]
pps+= [f"\t(pad \"{n}\" smd roundrect (at {x} 0) (size 2.0 3.8) (layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (roundrect_rratio 0.125))" for n,x in(("1",-2.9),("2",2.9))]
(fpd/"C_PPS_Panasonic_ECHU_6041.kicad_mod").write_text("\n".join(pps+[")"])+"\n")
# SMT standoff (SPEC 6): brass nickel-plated, M3 internal thread, body D5.5 x 11, locating pin D4 x 1.5, soldered on the control
# board rear (footprint side = mounting side). Plated D4.2 hole for the pin (AGND, like the standoff), ring D6.3 with paste.
so=["(footprint \"Standoff_SMT_M3_D5.5_Pin4\"","\t(version 20241229)","\t(generator \"gen_kicad\")","\t(layer \"F.Cu\")",
    "\t(descr \"SMT standoff M3 internal thread, D5.5 x 11 mm, locating pin D4 x 1.5 mm (pin shorter than a 1.6 mm board)\")","\t(attr smd)",
    "\t(property \"Reference\" \"REF**\" (at 0 -4.2 0) (layer \"F.SilkS\") (effects (font (size 1 1) (thickness 0.15))))",
    "\t(property \"Value\" \"Standoff_SMT_M3_D5.5_Pin4\" (at 0 4.2 0) (layer \"F.Fab\") (effects (font (size 1 1) (thickness 0.15))))",
    "\t(fp_circle (center 0 0) (end 2.75 0) (stroke (width 0.1) (type solid)) (fill no) (layer \"F.Fab\"))",
    "\t(fp_circle (center 0 0) (end 3.4 0) (stroke (width 0.05) (type solid)) (fill no) (layer \"F.CrtYd\"))",
    "\t(pad \"\" np_thru_hole circle (at 0 0) (size 4.2 4.2) (drill 4.2) (layers \"*.Cu\" \"*.Mask\"))",   # locating pin hole, unplated
    # solder ring D4.7-D6.3 on the standoff side only (0.25 mm bare board around the hole, hole clearance rule); the far side of the
    # board carries front parts close to the hole. Custom pad: anchor on the ring, the ring itself a stroked circle around the hole;
    # paste for a stencil, solid (not thermal) to the rear pour so the ring joins AGND without vias in it (routing review 2026-12-04)
    "\t(pad \"1\" smd custom (at 2.75 0) (size 0.8 0.8) (layers \"F.Cu\" \"F.Paste\" \"F.Mask\") (zone_connect 2) (options (clearance outline) (anchor circle))",
    "\t\t(primitives (gr_circle (center -2.75 0) (end 0 0) (width 0.8) (fill no))))"]
(fpd/"Standoff_SMT_M3_D5.5_Pin4.kicad_mod").write_text("\n".join(so+[")"])+"\n")
pot=fpd/"Potentiometer_Alpha_RD901F-40_Single_Vertical_MP.kicad_mod"
if not pot.exists():
    t=(SS/"footprints/Potentiometer_THT.pretty/Potentiometer_Alpha_RD901F-40-00D_Single_Vertical.kicad_mod").read_text()
    pot.write_text(t.replace('(pad "" thru_hole','(pad "MP" thru_hole').replace('"Potentiometer_Alpha_RD901F-40-00D_Single_Vertical"','"Potentiometer_Alpha_RD901F-40_Single_Vertical_MP"',1))
print("wrote",K/"281.kicad_sch",len(DONE),"units,",len(WIRES),"wires")
