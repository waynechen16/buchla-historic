"""Checks the two 281 boards made by gen_pcb.py: kicad/281-control.kicad_pcb and kicad/281-main.kicad_pcb (SPEC 6).
Run with KiCad's own python3. --place-only: skip the routing checks (unconnected items, power widths) for an unrouted run."""
import json, math, pathlib, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
import pcbnew
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); from pcb_front import *
CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"; OFF=(50.0,30.0); bad=[]; K=ROOT/"kicad"; ROUTED="--place-only" not in sys.argv
def nn(x): return x.GetNetname().lstrip("/")
def ok(c,m): print(("PASS " if c else "FAIL ")+m); c or bad.append(m)
def XY(p): return pcbnew.ToMM(p.x)-OFF[0],pcbnew.ToMM(p.y)-OFF[1]
FPOS=json.loads((ROOT/"docs/281_placement.json").read_text())["fp"]
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(K/"281.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    T=ET.parse(f)
NODE={(k.get("ref"),k.get("pin")):n.get("name").lstrip("/") for n in T.iter("net") for k in n.iter("node")}
HDR={f"J{30+h}" for h in range(1,5)}
B={n:pcbnew.LoadBoard(str(K/f"281-{n}.kicad_pcb")) for n in("control","main")}
F={n:{f.GetReference():f for f in b.GetFootprints()} for n,b in B.items()}
def pads(n,r,pn): return [XY(p.GetPosition()) for p in F[n][r].Pads() if p.GetNumber()==pn]
# ---------------- both boards: the two boards together hold every part once, nets as in the schematic, sides as placed
ok(sorted(F["control"])+sorted(F["main"])==sorted(F["control"])+sorted(F["main"]) and set(F["control"])|set(F["main"])==set(NODE[k] and k[0] for k in NODE) and not set(F["control"])&set(F["main"]),
   f"{len(F['control'])} + {len(F['main'])} footprints, each schematic part on one board")
e=[f"{n}:{r}" for n in B for r in F[n] if FPOS[r][0]!=n or F[n][r].IsFlipped()!=FPOS[r][1]]
ok(not e,f"boards and sides as in 281_placement.json {e[:4]}")
e=[f"{r}.{p.GetNumber()} {nn(p)}!={NODE.get((r,p.GetNumber()))}" for n in B for r,f in F[n].items() for p in f.Pads()
   if p.GetNumber() and nn(p)!=(NODE.get((r,p.GetNumber())) or "").lstrip("/") and not (nn(p)=="" and (NODE.get((r,p.GetNumber())) or "").startswith("unconnected-"))]
ok(not e,f"pad nets equal the schematic {e[:4]}")
# headers: pin header J3h (control rear) and socket J4h (main front) pin for pin at the same place with the same net; standoffs over their holes
e=[]
for h in range(1,5):
    for p in F["control"][f"J{30+h}"].Pads():
        q=pads("main",f"J{40+h}",p.GetNumber())
        na,nb=(NODE.get((f"J{b+h}",p.GetNumber()),"") for b in(30,40))
        if len(q)!=1 or math.dist(q[0],XY(p.GetPosition()))>.01 or (na!=nb and not (na+nb).count("unconnected-")==2): e.append(f"J{30+h}.{p.GetNumber()}")
for k in(1,2):
    if math.dist(XY(F["control"][f"MH{k}"].GetPosition()),XY(F["main"][f"MH{10+k}"].GetPosition()))>.01: e.append(f"MH{k}")
ok(not e,f"J31-J34 on J41-J44 pin for pin ({sum(len(F['control'][r].Pads()) for r in HDR)} pins, same nets), MH1/MH2 over MH11/MH12 {e[:4]}")
# rules, layers, DRC (no schematic parity: each board holds half the schematic)
ed={}
for n,b in B.items():
    PCB=K/f"281-{n}.kicad_pcb"; ru=json.loads(PCB.with_suffix(".kicad_pro").read_text())["board"]["design_settings"]["rules"]
    want={"min_clearance":.15,"min_track_width":.15,"min_via_diameter":.45,"min_through_hole_diameter":.25,"min_copper_edge_clearance":.3}
    ok(all(ru.get(k)==v for k,v in want.items()) and b.GetCopperLayerCount()==2,f"{n}: JLCPCB 2-layer rules, layers {b.GetCopperLayerCount()}")
    with tempfile.TemporaryDirectory() as t:
        js=pathlib.Path(t)/"drc.json"; subprocess.run([CLI,"pcb","drc","--severity-all","--format","json","-o",str(js),str(PCB)],capture_output=True); D=json.loads(js.read_text())
    sil=[v for v in D["violations"] if v["type"] in("silk_overlap","silk_over_copper","silk_edge_clearance")]
    # the standoff pin holes MH1 / MH2 sit under a jack body by design (flat jack bottom, user 2026-12-04; kept off the jack axis)
    dsn=[v for v in D["violations"] if v["type"]=="npth_inside_courtyard" and all(re.search(r"of MH\d$|Footprint J\d+$",i["description"]) for i in v["items"])]
    oth=[v["type"]+": "+" / ".join(i["description"] for i in v["items"]) for v in D["violations"] if v not in sil+dsn and (ROUTED or v["type"]!="unconnected_items")]
    ok(not oth,f"{n}: DRC findings {len(oth)} {oth[:4]}"); print(f"     (silkscreen notes {len(sil)}; standoff holes under jack bodies {len(dsn)})")
    if ROUTED:
        # control board: a net on k header pins is joined on the main board, so up to k-1 islands here are by design (gen_pcb ISLANDS)
        hp={}
        for r in HDR & set(F[n]):
            for p in F[n][r].Pads():
                if nn(p) and nn(p)!="AGND": hp[nn(p)]=hp.get(nn(p),0)+1
        un={}
        for v in D["unconnected_items"]:
            m=v["items"][0]["description"]; net=m[m.find("[")+1:m.find("]")].lstrip("/") if "[" in m else "?"; un[net]=un.get(net,0)+1
        e=[f"{k} {c}" for k,c in un.items() if c>hp.get(k,1)-1]
        ok(not e,f"{n}: everything connected (islands joined through the headers: { {k:c for k,c in un.items() if k not in dict(x.split(' ') for x in e)} }) {e[:4]}")
    ss=pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ss,False); holes=ss.HoleCount(0) if ss.OutlineCount()==1 else -1
    bb=b.GetBoardEdgesBoundingBox(); w_,h_=pcbnew.ToMM(bb.GetWidth())-.1,pcbnew.ToMM(bb.GetHeight())-.1; nh=3 if n=="control" else 0
    ok(abs(w_-(X1-X0))<.02 and abs(h_-(Y1-Y0))<.02 and ss.OutlineCount()==1 and holes==nh,f"{n}: outline {w_:.2f} x {h_:.2f} mm (want {X1-X0:.2f} x {Y1-Y0:.2f}), {nh} T812 cutouts: outlines {ss.OutlineCount()} holes {holes}")
    o=ss.Outline(0); SG=[]
    for c in [o]+[ss.Hole(0,i) for i in range(holes)]:
        P=[XY(c.CPoint(i)) for i in range(c.PointCount())]; SG+=list(zip(P,P[1:]+P[:1]))
    def dseg(p,a,c):
        dx,dy=c[0]-a[0],c[1]-a[1]; L=dx*dx+dy*dy or 1e-9; u=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L)); return math.dist(p,(a[0]+u*dx,a[1]+u*dy))
    mn=min(dseg(XY(p.GetPosition()),*q)-pcbnew.ToMM(max(p.GetSize().x,p.GetSize().y))/2 for f in b.GetFootprints() for p in f.Pads() for q in SG)
    ok(mn>=.3,f"{n}: every pad >= 0.3 mm from the board edge and cutouts (min {mn:.2f})")
    z={b.GetLayerName(q.GetFirstLayer()):q.GetFilledArea()/1e12 for q in b.Zones() if nn(q)=="AGND"}
    ok(len(z)==2 and min(z.values())>2500,f"{n}: AGND pours on F and B, mm2 > 2500 each { {k:round(x) for k,x in z.items()} }")
    if ROUTED:
        P={"+12V","-12V","P12F","N12F"}; v=[nn(t) for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T and nn(t) in P and t.GetWidth()<pcbnew.FromMM(.6)]
        ok(not v,f"{n}: supply input tracks >= 0.6 mm {sorted(set(v))}")
# ---------------- control board: panel parts where the panel needs them, nothing hard behind them, no front copper under metal bodies
C=F["control"]; e=[]
for r,(k,x,y,a) in FRONT.items():
    if k=="led":
        e+=[r] if math.dist(XY(C[r].GetPosition()),(x,y))>.01 else []; continue
    for pn,dx,dy in EXP[k]:
        px,py=rot((dx,dy),a)
        if not any(math.dist(q,(px+x,py+y))<.02 for q in pads("control",r,pn)): e.append(f"{r}.{pn}")
ok(not e and not any(C[r].IsFlipped() for r in FRONT),f"{len(FRONT)} panel parts on F at panel coordinates (jacks, knobs, T812, toggles, lamps); wrong {e[:4]}")
FC=[(r,C[r].GetCourtyard(pcbnew.F_CrtYd).BBox()) for r in FRONT]
def inbb(p,bb): x0,y0=XY(bb.GetOrigin()); x1,y1=XY(bb.GetEnd()); return x0<=p[0]<=x1 and y0<=p[1]<=y1
v=[f"{r}.{p.GetNumber()} in {fr}" for r,f in C.items() if f.IsFlipped() for p in f.Pads() if p.GetDrillSize().x and not r.startswith("MH") for fr,bb in FC if inbb(XY(p.GetPosition()),bb)]
ok(not v,f"control: rear through-hole pins clear of front part courtyards (header pins J31-J34 included) {v[:3]}")
body=[(x-4.9,y-5.5,x+4.9,y+5.5) for k,x,y,a in FRONT.values() if k=="pot"]+[(x-2.6,y-4.1,x+2.6,y+4.1) for k,x,y,a in FRONT.values() if k=="tog"]
def inr(p,q,m): return q[0]-m<=p[0]<=q[2]+m and q[1]-m<=p[1]<=q[3]+m
v=[]
for t in B["control"].GetTracks():
    if nn(t)=="AGND": continue
    if t.Type()==pcbnew.PCB_VIA_T: pts=[XY(t.GetPosition())]
    elif t.GetLayer()==pcbnew.F_Cu:
        s,en=XY(t.GetStart()),XY(t.GetEnd()); L=max(1,int(math.dist(s,en)/.1)); pts=[(s[0]+(en[0]-s[0])*i/L,s[1]+(en[1]-s[1])*i/L) for i in range(L+1)]
    else: continue
    w=pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu) if t.Type()==pcbnew.PCB_VIA_T else t.GetWidth())/2
    if any(inr(p,q,.3+w-.01) for p in pts for q in body): v.append(nn(t))
ok(not v,f"control: no front signal copper or signal vias under knob / toggle bodies {sorted(set(v))[:4]}")
# ---------------- decoupling: 100n within 6 mm of its supply pin, 10u filter caps within 20 mm; C434/C435 beside the V+ pin of J31/J32
tie=dict(TIE); tie.update({"C434":("J31",next(p for (r,p),n in NODE.items() if r=="J31" and n=="V+")),"C435":("J32",next(p for (r,p),n in NODE.items() if r=="J32" and n=="V+"))})
far=[]; dd=[]
for c,(ic,pn) in tie.items():
    bc=FPOS[c][0]; assert FPOS[ic][0]==bc,(c,ic)
    net=NODE[(ic,pn)]; cp=[XY(p.GetPosition()) for p in F[bc][c].Pads() if nn(p)==net]; d=min(math.dist(x,y) for x in cp for y in pads(bc,ic,pn)); dd.append(d)
    far+=[f"{c}->{ic}.{pn} {d:.1f}"] if d>{"10u":20,"1u":8}.get(NET[c]["value"],6) else []
ok(not far,f"{len(tie)} decoupling caps near their supply pin (100n <= 6 mm, the 1u reference caps C3 / C424 <= 8 mm, 10u <= 20 mm; median {sorted(dd)[len(dd)//2]:.1f} mm) {far[:4]}")
print("RESULT:","ALL PASS" if not bad else f"{len(bad)} FAIL")
sys.exit(bool(bad))
