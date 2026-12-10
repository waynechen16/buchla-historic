"""Check the card version's boards: kicad/292-control.kicad_pcb and kicad/292-card.kicad_pcb (or the ones given:
check_card_pcb.py [control=<board>] [card=<board>]). DRC, parity with docs/netlist.csv, panel positions, the connectors
(every card header pin meets a socket pin with the same line, on all four cards; standoff under the card's hole; keying),
grounds, decoupling as routed, sensitive nets, silk. Run with KiCad's python3."""
import csv, heapq, json, math, pathlib, re, subprocess, sys, tempfile
from collections import Counter, defaultdict
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a)
PCB={k:pathlib.Path(ARG.get(k,ROOT/f"kicad/292-{k}.kicad_pcb")) for k in("control","card")}
OFF=(50.0,30.0); bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
NET={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
pins=lambda r:dict(p.split("=") for p in NET[r]["pins"].split(";"))
xy=lambda q:(pcbnew.ToMM(q.x)-OFF[0],pcbnew.ToMM(q.y)-OFF[1])
def box(bb): return [pcbnew.ToMM(bb.GetLeft())-OFF[0],pcbnew.ToMM(bb.GetTop())-OFF[1],pcbnew.ToMM(bb.GetRight())-OFF[0],pcbnew.ToMM(bb.GetBottom())-OFF[1]]
hit=lambda a,c:a[0]<c[2]-1e-6 and c[0]<a[2]-1e-6 and a[1]<c[3]-1e-6 and c[1]<a[3]-1e-6
B={k:pcbnew.LoadBoard(str(p)) for k,p in PCB.items()}; F={k:{f.GetReference():f for f in b.GetFootprints()} for k,b in B.items()}
nn=lambda q:q.GetNetname().lstrip("/")
import xml.etree.ElementTree as ET                                              # the schematic itself (pad numbers, values)
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(ROOT/"kicad/292.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    X=ET.parse(f)
SV={c.get("ref"):c.find("value").text for c in X.iter("comp")}; SP={}
for n in X.iter("net"):
    for k in n.iter("node"): SP[(k.get("ref"),k.get("pin"))]=n.get("name").lstrip("/")
# ---------------- what goes where ----------------
SOCK=[f"J{19+i}" for i in range(8)]; HDR=["J27","J28"]
for k,b in B.items():
    print(f"--- {PCB[k].name}")
    with tempfile.TemporaryDirectory() as d:
        j=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--severity-all","--format","json","-o",str(j),str(PCB[k])],check=True,capture_output=True); D=json.loads(j.read_text())
    ok(not D["unconnected_items"],f"{k}: unconnected {len(D['unconnected_items'])}")
    vt=Counter(v["type"] for v in D["violations"] if not v.get("excluded"))
    ok(not vt,f"{k}: DRC findings (all severities) {dict(vt)}")
    xs=[v for v in D["violations"] if v.get("excluded")]
    jk=lambda v:re.fullmatch(r"PTH pad \w+ \[.*\] of J([1-9]|1[0-35-8])",v["items"][0]["description"]) and re.fullmatch(r"Footprint J(19|2[0-6])",v["items"][1]["description"])
    good=[v for v in xs if v["type"]=="pth_inside_courtyard" and (re.fullmatch(r"PTH pad 1 \[<no net>\] of H\d",v["items"][0]["description"]) or jk(v))]
    deep=[]
    for v in good:
        if not jk(v): continue
        jr=re.sub(r".* of ","",v["items"][0]["description"]); sr=v["items"][1]["description"].split()[-1]
        pp=min(F[k][jr].Pads(),key=lambda q:math.hypot(pcbnew.ToMM(q.GetPosition().x)-v["items"][0]["pos"]["x"],pcbnew.ToMM(q.GetPosition().y)-v["items"][0]["pos"]["y"]))
        pb=pp.GetBoundingBox(); cb=F[k][sr].GetCourtyard(pcbnew.B_CrtYd).BBox()
        dep=min(pcbnew.ToMM(pb.GetRight()-cb.GetLeft()),pcbnew.ToMM(cb.GetRight()-pb.GetLeft()),pcbnew.ToMM(pb.GetBottom()-cb.GetTop()),pcbnew.ToMM(cb.GetBottom()-pb.GetTop()))
        if dep>0.65: deep.append((jr,sr,round(dep,2)))
    ok(not deep,f"{k}: a jack pin in a socket courtyard reaches at most 0.65 mm in (copper stays >= 0.5 mm off); deeper {deep}")
    ok(len(good)==len(xs),f"{k}: DRC exclusions only for a standoff hole under a front part's edge, or a jack pin in a socket courtyard's margin (user, 2026-12-10): "+(", ".join(re.sub(r".* of ","",v["items"][0]["description"])+" under "+v["items"][1]["description"].replace("Footprint ","") for v in good) or "none")+(f"; other exclusions {[v['type'] for v in xs if v not in good]}" if len(good)!=len(xs) else ""))
    hp=[q for r,f in F[k].items() if re.fullmatch(r"H\d",r) and k=="control" for q in f.Pads()]
    sz=lambda q,L:round(pcbnew.ToMM(q.GetSize(L).x),2)
    ok(all(sz(q,pcbnew.B_Cu)>=6.0 and sz(q,pcbnew.F_Cu)<=4.7 and q.IsOnLayer(pcbnew.B_Mask) and not q.IsOnLayer(pcbnew.F_Mask) for q in hp),
       f"{k}: standoff solder ring on the back (with mask opening), front only a thin ring under solder mask {[(sz(q,pcbnew.B_Cu),sz(q,pcbnew.F_Cu)) for q in hp][:1]} x {len(hp)}")
    # parity with the netlist: every pad carries its schematic net, every value as in the schematic
    wr=[]
    for r,fp in F[k].items():
        if r not in SV: continue
        if fp.GetValue()!=SV[r]: wr.append((r,"value",fp.GetValue(),SV[r]))
        for q in fp.Pads():
            want=SP.get((r,q.GetNumber()),""); have=nn(q)
            if not (have==want or (have=="" and want.startswith("unconnected")) or (want=="" and have.startswith("unconnected"))): wr.append((r,q.GetNumber(),have,want))
    ok(not wr,f"{k}: every pad on its schematic net and every value as in the schematic; wrong {wr[:5]}")
    mech=[r for r in F[k] if r not in NET]
    ok(all(re.fullmatch(r"H\d",r) for r in mech),f"{k}: only the standoffs / card hole are not in the schematic {mech}")
    gz={z.GetNetname().lstrip("/") for z in b.Zones() if not z.GetIsRuleArea()}
    ok(gz=={"AGND"},f"{k}: pours AGND only {sorted(gz)}")
# the module is complete: the control board's parts + four times card A's (B-D are card A's board again; check_292.py checks
# that the four cards are the same circuit) = the schematic
FA={r for r in F["card"] if r in NET}; FC={r for r in F["control"] if r in NET}; CH="ABCD"
ok(not (FA&FC) and len(FC)+4*len(FA)==len(NET),f"parts: control board {len(FC)} + 4 x card {len(FA)} = {len(FC)+4*len(FA)}, schematic {len(NET)}; on both {sorted(FA&FC)[:5]}")
# ---------------- connectors ----------------
side=lambda k,r:"B" if F[k][r].IsFlipped() else "F"
hp={nn(q):None for q in []}
def pinsat(k,r):
    """(pin centre, line, ref, number): a staggered SMD socket's pads sit off the row; the pin is on the row line"""
    ps=[(xy(q.GetPosition()),nn(q),r,q.GetNumber()) for q in F[k][r].Pads()]; ym=sum(p[0][1] for p in ps)/len(ps)
    return [((p[0],ym),n_,r_,u) for p,n_,r_,u in ps]
hdr=[x for r in HDR for x in pinsat("card",r)]
ok(all(side("card",r)=="F" for r in HDR) and all(side("control",r)=="B" for r in SOCK),"card headers on the card front, sockets on the control board back")
meet=0; e=[]; org=[]
for k,c in enumerate(CH):
    sp=[x for r in (f"J{19+2*k}",f"J{20+2*k}") for x in pinsat("control",r)]
    p1=[p for p,_,r,n in sp if r==f"J{19+2*k}" and n=="1"][0]; h1=[p for p,_,r,n in hdr if r=="J27" and n=="1"][0]
    o_=(p1[0]-h1[0],p1[1]-h1[1]); org.append(o_)
    for p,n,r,num in hdr:
        s=[x for x in sp if math.dist(x[0],(p[0]+o_[0],p[1]+o_[1]))<.02]
        if len(s)!=1 or re.sub("_A$","_"+c,n)!=s[0][1] or s[0][3]!=num: e.append((c,r,num,n,s[:1]))
        else: meet+=1
    hc=[xy(q.GetPosition()) for q in F["card"]["H1"].Pads()][0]; hs=[xy(q.GetPosition()) for q in F["control"][f"H{k+1}"].Pads()][0]
    if math.dist((hc[0]+o_[0],hc[1]+o_[1]),hs)>.02: e.append((c,"standoff",hs,hc))
ok(meet==64 and not e,f"connectors: {meet} of 64 card pins meet a socket pin of the same number and line; each standoff under its card's hole; wrong {e[:4]}")
eb=box(B["card"].GetBoardEdgesBoundingBox()); cw,ch_=eb[2]-eb[0]-.1,eb[3]-eb[1]-.1
cards=[[o_[0]+eb[0]+.05,o_[1]+eb[1]+.05,o_[0]+eb[2]-.05,o_[1]+eb[3]-.05] for o_ in org]
ok(not any(hit(cards[i],cards[j]) for i in range(4) for j in range(i)) and all(hit(c_,box(B["control"].GetBoardEdgesBoundingBox())) for c_ in cards),f"four {cw:.1f} x {ch_:.1f} cards side by side within the control board, none overlapping")
hp_=[p for p,_,_,_ in hdr]; cc=((eb[0]+eb[2])/2,(eb[1]+eb[3])/2); rot=lambda p:(2*cc[0]-p[0],2*cc[1]-p[1])
nr=min(math.dist(rot(p),q) for p in hp_ for q in hp_); hc=[xy(q.GetPosition()) for q in F["card"]["H1"].Pads()][0]
ok(nr>1.0 and math.dist(rot(hc),hc)>8,f"keying: a card turned round has no pin on a socket hole (nearest {nr:.2f} mm) and its hole {math.dist(rot(hc),hc):.1f} mm from the standoff")
fps={F["control"][r].GetFPID().GetLibItemName().wx_str() for r in SOCK}
ok(len(fps)==1,f"control: all eight sockets the same part (user, 2026-12-10): {sorted(fps)}")
hx,hy=[xy(q.GetPosition()) for q in F["card"]["H1"].Pads()][0]; near=[]
for t in B["card"].GetTracks():
    a,c=xy(t.GetStart()),xy(t.GetEnd()); w=pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu) if t.Type()==pcbnew.PCB_VIA_T else t.GetWidth())/2
    dx,dy=c[0]-a[0],c[1]-a[1]; L2=dx*dx+dy*dy; u=0 if L2==0 else max(0,min(1,((hx-a[0])*dx+(hy-a[1])*dy)/L2))
    if math.hypot(a[0]+u*dx-hx,a[1]+u*dy-hy)-w<3.5: near.append(nn(t))
for z in B["card"].Zones():
    if z.GetIsRuleArea(): continue
    for L in (pcbnew.F_Cu,pcbnew.B_Cu):
        if not z.IsOnLayer(L): continue
        fl=z.GetFilledPolysList(L)
        for i in range(fl.OutlineCount()):
            for j in range(fl.Outline(i).PointCount()):
                q=fl.Outline(i).CPoint(j)
                if math.hypot(pcbnew.ToMM(q.x)-OFF[0]-hx,pcbnew.ToMM(q.y)-OFF[1]-hy)<3.5-.01: near.append(f"{nn(z)} pour"); break
for f in F["card"].values():
    for q in f.Pads():
        if q.GetAttribute()!=pcbnew.PAD_ATTRIB_NPTH and nn(q) and math.dist(xy(q.GetPosition()),(hx,hy))<3.5+max(pcbnew.ToMM(q.GetSize().x),pcbnew.ToMM(q.GetSize().y))/2: near.append(f.GetReference())
ok(not near,f"card: no copper within 3.5 mm of the M3 hole on either side (standoff and screw head, review C-02); found {sorted(set(near))[:6]}")
H11=[q for q in F["control"]["H1"].Pads()]; ok(H11 and abs(pcbnew.ToMM(H11[0].GetDrillSize().x)-4.2)<.01,"standoff footprint: 4.2 mm hole for the 4 mm locating pin")
# ---------------- control board: panel parts at gen_panel.py's positions, pin directions ----------------
g={}
for l in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(COL=|X_CV=|Y_OU|OUT_DX=|Y_MODE|Y_CV=|Y_KNOB=|LED_DX|BOARD=|PWR_LED=)",l): exec(l,g)
COL,XCV,YOU,YOL,ODX,YM,YI,YCV,YK,LDX,LDY=(g[k] for k in("COL","X_CV","Y_OU","Y_OL","OUT_DX","Y_MODE","Y_IN","Y_CV","Y_KNOB","LED_DX","LED_DY"))
FCt=F["control"]; pad=lambda r,n:xy(FCt[r].FindPadByNumber(n).GetPosition())
led=lambda net:[r for r in NET if NET[r]["value"]=="LED" and net in NET[r]["pins"]][0]
e=[]
def at(r,p,x,y):
    if math.dist(p,(x,y))>.02: e.append((r,[round(v,2) for v in p],(x,y)))
jk=lambda r:(pad(r,"S")[0],pad(r,"S")[1]-6.48)
for k,(c,x) in enumerate(zip(CH,COL)):
    at(f"J{3*k+1}",jk(f"J{3*k+1}"),x,YI); at(f"J{3*k+2}",jk(f"J{3*k+2}"),XCV,YCV[k]); at(f"J{3*k+3}",jk(f"J{3*k+3}"),x-ODX,YOU); at(f"J{15+k}",jk(f"J{15+k}"),x+ODX,YOL)
    a=pad(f"RV{1+30*k}","2"); at(f"RV{1+30*k}",(a[0]+7.5,a[1]),x,YK[k]); at(f"SW{k+1}",pad(f"SW{k+1}","2"),x,YM)
    for net,y in((f"LPL_{c}",YM-LDY),(f"GATEL_{c}",YM+LDY)):
        r=led(net); p1,p2=pad(r,"1"),pad(r,"2"); at(r,((p1[0]+p2[0])/2,p1[1]),x+LDX,y)
at("J13",jk("J13"),XCV,YOL)
lamp=[r for r in NET if NET[r]["value"]=="PWR LED"][0]; p1,p2=pad(lamp,"1"),pad(lamp,"2"); at(lamp,((p1[0]+p2[0])/2,(p1[1]+p2[1])/2),*g["PWR_LED"])
ok(not e,f"control: panel parts at gen_panel.py positions; wrong {e[:4]}")
w=[f"SW{k+1}" for k in range(4) if not pad(f"SW{k+1}","1")[1]>pad(f"SW{k+1}","3")[1]]
w+= [r for r in FCt if re.fullmatch(r"J([1-9]|1[0-35-8])",r) and not pad(r,"S")[1]>pad(r,"T")[1]]
w+= [r for r in FCt if NET.get(r,{}).get("value") in("LED","PWR LED") and not pad(r,"1")[0]<pad(r,"2")[0]]
ok(not w,f"control: toggle pin 1 (LOPASS) down, jack S down, LED cathode left; wrong {w}")
for k in F:
    thp=[(r,q) for r in F[k] for q in F[k][r].Pads() if q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH]
    sb=[]
    for r in F[k]:
        if not F[k][r].IsFlipped(): continue
        for q in F[k][r].Pads():
            if q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH: continue
            sh=q.GetEffectiveShape(pcbnew.B_Cu)                                 # pad copper shapes, not their boxes
            for r2,t in thp:
                if r2!=r and sh.Collide(t.GetEffectiveShape(pcbnew.B_Cu),pcbnew.FromMM(.5)): sb.append((r,q.GetNumber(),r2)); break
    ok(not sb,f"{k}: back SMD pads >= 0.5 mm from through-hole pads {sb[:6]}")
    smf=[r for r in F[k] if not F[k][r].IsFlipped() and any(q.GetAttribute()==pcbnew.PAD_ATTRIB_SMD for q in F[k][r].Pads()) and NET.get(r,{}).get("value") not in("PWR LED","LED")]
    ok(not smf,f"{k}: every SMD part on the back except the lamps under the light pipes (hand-soldered); on the front {smf}")
ties=[r for r in FCt if NET.get(r,{}).get("value")=="0R"]
ok(sorted(tuple(sorted(set(pins(r).values()))) for r in ties)==[("AGND","PGND"),("LGND","PGND")],"AGND and LGND meet PGND only through the two 0R ties (control board)")
# ---------------- routed: decoupling and sensitive nets ----------------
def route(b,qa,qb):
    net=qa.GetNetname(); segs=[]; vias=set()
    for t in b.GetTracks():
        if t.GetNetname()!=net: continue
        if t.Type()==pcbnew.PCB_VIA_T: vias.add(xy(t.GetPosition()))
        else: segs.append((xy(t.GetStart()),xy(t.GetEnd())))
    pts=list({p for s_ in segs for p in s_}|vias); adj=defaultdict(list)
    on=lambda p,a,c:abs(math.dist(a,p)+math.dist(p,c)-math.dist(a,c))<.02
    for a,c in segs:
        ps=sorted([p for p in pts if p in(a,c) or on(p,a,c)],key=lambda p:math.dist(a,p))
        for u,v in zip(ps,ps[1:]): adj[u].append(v); adj[v].append(u)
    inside=lambda q,p:q.GetBoundingBox().Contains(pcbnew.VECTOR2I(pcbnew.FromMM(p[0]+OFF[0]),pcbnew.FromMM(p[1]+OFF[1])))
    dst={p for p in pts if inside(qb,p)}; D_={p:(0,0) for p in pts if inside(qa,p)}; h=[(0,0,p) for p in D_]
    while h:
        d_,n_,p=heapq.heappop(h)
        if p in dst: return d_,n_
        if (d_,n_)>D_[p]: continue
        for q in adj[p]:
            c_=(d_+math.dist(p,q),n_+(q in vias))
            if c_<D_.get(q,(1e9,0)): D_[q]=c_; heapq.heappush(h,(*c_,q))
    return math.inf,0
for k in F:
    Fk=F[k]; npq=lambda r,n:[q for q in Fk[r].Pads() if nn(q)==n][0]
    rt={}
    for u in [r for r in Fk if r.startswith("U")]:
        for rail in("V+","V-","VL"):
            for q in [q for q in Fk[u].Pads() if nn(q)==rail]:
                cs=[c for c in Fk if NET.get(c,{}).get("value") in("100n","1u") and rail in pins(c).values() and set(pins(c).values())&{"AGND","LGND"}]
                if not cs: continue
                c=min(cs,key=lambda c:math.dist(xy(npq(c,rail).GetPosition()),xy(q.GetPosition())))
                rt[(c,u,q.GetNumber())]=route(B[k],npq(c,rail),q)
        if NET[u]["value"].startswith("TL074"):
            for c in [c for c in Fk if NET.get(c,{}).get("value")=="10u"]: rt[(c,u,"V-")]=route(B[k],npq(c,"V-"),npq(u,"V-"))
    lim=lambda c:(15.0,2) if NET[c]["value"]=="10u" else (8.0,2)
    far_=sorted((round(v[0],1),v[1],c) for c,v in rt.items() if v[0]>lim(c[0])[0] or v[1]>lim(c[0])[1])
    ok(rt and not far_,f"{k}: decoupling as routed, 100n / 1u <= 8 mm and <= 2 vias to their pin (worst {max(v[0] for c,v in rt.items() if NET[c[0]]['value']!='10u'):.1f} mm), F7 10u <= 15 mm; over {far_}")
    def ratio(n_):
        ps=[xy(q.GetPosition()) for f in Fk.values() for q in f.Pads() if nn(q)==n_]
        hp=max(p[0] for p in ps)-min(p[0] for p in ps)+max(p[1] for p in ps)-min(p[1] for p in ps)
        return sum(pcbnew.ToMM(t.GetLength()) for t in B[k].GetTracks() if t.Type()!=pcbnew.PCB_VIA_T and nn(t)==n_),hp
    sens=[n_ for n_ in {nn(q) for f in Fk.values() for q in f.Pads()} if re.match(r"(INJ|SC|NA|NB|FB7|FB8|SUM)_|SUMN$|SUMP$",n_)]
    lng=sorted((round(l_-1.5*h_-10,1),n_,round(l_,1)) for n_ in sens for l_,h_ in [ratio(n_)] if l_>1.5*h_+10)
    ok(not lng,f"{k}: sensitive nets no longer than 1.5 x their pads' half perimeter + 10 mm ({len(sens)} nets); over {lng[-5:]}")
# ---------------- silk (tools/gen_silk.py) ----------------
for k in F:
    Fk=F[k]; SL=lambda r:pcbnew.B_SilkS if Fk[r].IsFlipped() else pcbnew.F_SilkS
    bodyb={r:box(Fk[r].GetCourtyard(pcbnew.B_CrtYd if Fk[r].IsFlipped() else pcbnew.F_CrtYd).BBox()) for r in Fk}
    shr=lambda q,m:[q[0]+m,q[1]+m,q[2]-m,q[3]-m]
    hid=[r for r in Fk if not Fk[r].Reference().IsVisible()]; wl=[r for r in Fk if r not in hid and Fk[r].Reference().GetLayer()!=SL(r)]
    on=[(r,q) for r in Fk if r not in hid for q in Fk if SL(q)==SL(r) and hit(shr(box(Fk[r].Reference().GetBoundingBox()),.02),shr(bodyb[q],.25))]
    ok(not wl and not on and not hid,f"{k}: silk references on their part's side and beside the parts; wrong side {wl}, on a part {on[:6]}, hidden {hid}")
    ttl=[t.GetText() for t in B[k].GetDrawings() if isinstance(t,pcbnew.PCB_TEXT)]
    ok(any("292" in t for t in ttl) and any("CERN-OHL-S-2.0" in t for t in ttl),f"{k}: silk carries the title and the licence")
print("\nRESULT:","ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
