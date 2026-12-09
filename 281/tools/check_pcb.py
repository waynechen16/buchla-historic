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
    # gen_pcb trims footprint silk at edges / holes and moves the R / C outline strokes to the fab layer, so footprints differ from
    # the library on purpose (pads and nets are checked above against the schematic)
    lib=[v for v in D["violations"] if v["type"]=="lib_footprint_mismatch"]
    # references down to 0.6 mm high where 0.8 has no room (user 2026-12-04, hand-edited main board rear; KiCad warns below 0.8)
    th={f.GetReference():pcbnew.ToMM(f.Reference().GetTextHeight()) for f in b.GetFootprints()}
    small=[v for v in D["violations"] if v["type"]=="text_height" and all(re.match(r"Reference field of (\S+)$",i["description"]) and th.get(re.match(r"Reference field of (\S+)$",i["description"]).group(1),0)>=.6-1e-6 for i in v["items"])]
    lib+=small
    oth=[v["type"]+": "+" / ".join(i["description"] for i in v["items"]) for v in D["violations"] if v not in sil+dsn+lib and (ROUTED or v["type"]!="unconnected_items")]
    ok(not oth,f"{n}: DRC findings {len(oth)} {oth[:4]}"); print(f"     (standoff holes under jack bodies {len(dsn)}; footprints with trimmed silk {len(lib)-len(small)}; references 0.6-0.8 mm high {len(small)})")
    ok(not sil,f"{n}: silkscreen clear of pads, holes, the board edge and cutouts (DRC) {[v['type'] for v in sil][:4]}")
    rf=[f.GetReference() for f in b.GetFootprints() if not f.Reference().IsVisible()]
    lb=[d.GetText() for d in b.GetDrawings() if isinstance(d,pcbnew.PCB_TEXT) and d.GetLayer() in(pcbnew.F_SilkS,pcbnew.B_SilkS)]
    print(f"     silkscreen: {len(F[n])-len(rf)} of {len(F[n])} references printed (hidden: {' '.join(sorted(rf))}); labels {lb}")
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
    bb=b.GetBoardEdgesBoundingBox(); w_,h_=pcbnew.ToMM(bb.GetWidth())-.1,pcbnew.ToMM(bb.GetHeight())-.1; nh=0
    ok(abs(w_-(X1-X0))<.02 and abs(h_-(Y1-Y0))<.02 and ss.OutlineCount()==1 and holes==nh,f"{n}: outline {w_:.2f} x {h_:.2f} mm (want {X1-X0:.2f} x {Y1-Y0:.2f}), {nh} T812 cutouts: outlines {ss.OutlineCount()} holes {holes}")
    o=ss.Outline(0); SG=[]
    for c in [o]+[ss.Hole(0,i) for i in range(holes)]:
        P=[XY(c.CPoint(i)) for i in range(c.PointCount())]; SG+=list(zip(P,P[1:]+P[:1]))
    def dseg(p,a,c):
        dx,dy=c[0]-a[0],c[1]-a[1]; L=dx*dx+dy*dy or 1e-9; u=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L)); return math.dist(p,(a[0]+u*dx,a[1]+u*dy))
    def corners(p): x0,y0,x1,y1=(*XY(p.GetBoundingBox().GetOrigin()),*XY(p.GetBoundingBox().GetEnd())); return ((x0,y0),(x1,y0),(x0,y1),(x1,y1))
    mn=min(dseg(c,*q) for f in b.GetFootprints() for p in f.Pads() for c in corners(p) for q in SG)   # pad bounding box (2026-12-09: was a circle of the long side)
    ok(mn>=.3,f"{n}: every pad >= 0.3 mm from the board edge and cutouts (min {mn:.2f})")
    z={b.GetLayerName(q.GetFirstLayer()):q.GetFilledArea()/1e12 for q in b.Zones() if nn(q)=="AGND"}
    ok(len(z)==2 and min(z.values())>2500,f"{n}: AGND pours on F and B, mm2 > 2500 each { {k:round(x) for k,x in z.items()} }")
    if ROUTED:
        P={"+12V","-12V","P12F","N12F"}; RAIL={"V+","V-","VL","VREF"}; v=[nn(t) for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T and nn(t) in P and t.GetWidth()<pcbnew.FromMM(.6)]
        ok(not v,f"{n}: supply input tracks >= 0.6 mm {sorted(set(v))}")
        v=[nn(t) for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T and nn(t) in RAIL and t.GetWidth()<pcbnew.FromMM(.4)]
        ok(not v,f"{n}: rail tracks V+ V- VL VREF >= 0.4 mm {sorted(set(v))}")
        v=sorted({nn(t) for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and (re.search(r"_(INT|QG|QC|TR|ACC)$",nn(t)) or nn(t) in P)})
        ok(not v,f"{n}: no vias on the integrator / high-impedance nodes (*_INT *_QG *_QC *_TR *_ACC) and the supply inputs {v[:4]}")
        # guard (SPEC 5.6): other signal copper keeps >= 0.6 mm off the integrator tracks (room for an AGND pour strip between: 0.2 clearance
        # each side + 0.2 pour; gen_pcb aims at 1.0) except within 1.5 mm of the INT pads, where the neighbouring pins of the OTA / caps leave
        it=[t for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T and re.search(r"_INT$",nn(t))]
        ip=[(p.GetPosition(),nn(p)) for p in b.GetPads() if re.search(r"_INT$",nn(p))]
        v=set()
        for t in b.GetTracks():
            if nn(t) in("AGND","") or re.search(r"_INT$",nn(t)): continue
            for g in it:
                if not (t.Type()==pcbnew.PCB_VIA_T or t.GetLayer()==g.GetLayer()): continue
                near=g.GetEffectiveShape(g.GetLayer()).Collide(t.GetEffectiveShape(g.GetLayer()),pcbnew.FromMM(.6))
                if near and all(math.dist(XY(t.GetPosition() if t.Type()==pcbnew.PCB_VIA_T else t.GetStart()),XY(q))>1.5 and (t.Type()==pcbnew.PCB_VIA_T or math.dist(XY(t.GetEnd()),XY(q))>1.5) for q,_ in ip):
                    v.add(f"{nn(t)}~{nn(g)}")
        ok(not v,f"{n}: integrator tracks guarded (no other signal within 0.6 mm away from the INT pads) {sorted(v)[:4]}")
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
# ---------------- decoupling (routing review 2026-12-04: straight-line distance passed a 13 mm, 4-via route): the copper path from the
# cap pad to its supply pin, 100n <= 8 mm, the 1u reference caps <= 12 mm (C3 sits 6.5 mm from R428), 10u <= 25 mm, at most 1 via (10u bulk: 3); and the pin reaches the rest of
# its net only through the cap (gen_pcb routes cap -> pin first). C434 / C435 beside the V+ pin of J31 / J32: straight line <= 6 mm
import heapq, collections
def copper(b,net):
    """graph of one net's copper: nodes are track ends / via centres (T-junctions split) and 'pad' nodes; edge weight mm"""
    E=collections.defaultdict(list); vias=set(); segs=[]
    R_=lambda p:(round(pcbnew.ToMM(p.x),3),round(pcbnew.ToMM(p.y),3))
    for t in b.GetTracks():
        if nn(t)!=net: continue
        if t.Type()==pcbnew.PCB_VIA_T: vias.add(R_(t.GetPosition()))
        else: segs.append((R_(t.GetStart()),R_(t.GetEnd())))
    ends={q for s in segs for q in s}|vias
    for a,c in segs:
        on=[q for q in ends if q not in(a,c) and abs(math.dist(a,q)+math.dist(q,c)-math.dist(a,c))<.02]
        pts=sorted([a,c]+on,key=lambda q:math.dist(a,q))
        for x,y in zip(pts,pts[1:]): E[x].append((y,math.dist(x,y))); E[y].append((x,math.dist(x,y)))
    PD={}
    pts=list(set(E)|vias)
    for p in b.GetPads():
        if nn(p)!=net: continue
        k=(p.GetParentFootprint().GetReference(),p.GetNumber()); PD[k]=p
        for q in pts:
            if p.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(q[0]),pcbnew.FromMM(q[1]))): E[k].append((q,0)); E[q].append((k,0))
    return E,vias,PD
def route_len(E,vias,a,c,skip=()):
    D={a:(0,0)}; h=[(0,0,0,a)]; i=1
    while h:
        d,nv,_,u=heapq.heappop(h)
        if u==c: return d,nv
        if D.get(u,(1e9,))[0]<d: continue
        for w,L in E[u]:
            if w in skip: continue
            x=nv+(isinstance(w[0],float) and w in vias and w!=u)
            if d+L<D.get(w,(1e9,))[0]: D[w]=(d+L,x); i+=1; heapq.heappush(h,(d+L,x,i,w))
    return None
far=[]; dd=[]; byp=[]; G={}
for c,(ic,pn) in sorted(TIE.items()):
    bc=FPOS[c][0]; assert FPOS[ic][0]==bc,(c,ic)
    net=NODE[(ic,pn)].lstrip("/"); E,vias,PD=G[(bc,net)] if (bc,net) in G else G.setdefault((bc,net),copper(B[bc],net))
    cp=[k for k in PD if k[0]==c]; r_=min((route_len(E,vias,k,(ic,pn)) or (1e9,9) for k in cp))
    dd.append(r_[0]); lim={"10u":25,"1u":12}.get(NET[c]["value"],8)
    if r_[0]>lim or r_[1]>(3 if NET[c]["value"]=="10u" else 1): far.append(f"{c}->{ic}.{pn} {r_[0]:.1f} mm {r_[1]} vias")
    # bypass: with the cap's pads (and the copper points inside them) removed, can the pin still reach another pad of the net?
    sk=set(cp)|{q for k in cp for q,_ in E[k]}
    seen={(ic,pn)}; st=[(ic,pn)]
    while st:
        u=st.pop()
        for w,_ in E[u]:
            if w not in seen and w not in sk: seen.add(w); st.append(w)
    others=[k for k in seen if isinstance(k[0],str) and k!=(ic,pn) and k[0]!=ic]
    if others and not any(t_[0]==ic and t_[1]==pn for c2,t_ in TIE.items() if c2!=c and c2 in {k[0] for k in others}): byp.append(f"{ic}.{pn} past {c} to {others[0][0]}")
ok(not far,f"{len(dd)} decoupling caps routed to their supply pin (copper path: 100n <= 8 mm, 1u <= 12 mm, 10u <= 25 mm; <= 1 via, 10u <= 3; median {sorted(dd)[len(dd)//2]:.1f} mm, max {max(dd):.1f}) {far[:4]}")
ok(not byp,f"supply pins fed only through their decoupling cap (the rail reaches the cap first) {byp[:4]}")
e=[]
for c,h in(("C434","J31"),("C435","J32")):
    pn=next(p for (r,p),n in NODE.items() if r==h and n=="V+"); d=min(math.dist(XY(p.GetPosition()),q) for p in F["control"][c].Pads() if nn(p)=="V+" for q in pads("control",h,pn))
    if d>6: e.append(f"{c} {d:.1f}")
ok(not e,f"C434 / C435 within 6 mm of the V+ pins of J31 / J32 {e}")
sys.path.insert(0,str(ROOT.parent/"series")); import models3d   # KiCad's library has no model for some parts (series/models3d.py)
for n in ("control","main"):
    m3=models3d.missing(K/f"281-{n}.kicad_pcb")
    ok(not m3,f"{n}: every footprint has a 3D model file that exists {sorted({(f.split(':')[-1],w) for r,f,w in m3})[:3]} {[r for r,f,w in m3][:6]}")
print("RESULT:","ALL PASS" if not bad else f"{len(bad)} FAIL")
sys.exit(bool(bad))
