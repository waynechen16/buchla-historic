"""Build the two 281 boards (SPEC 6): kicad/281-control.kicad_pcb and kicad/281-main.kicad_pcb, both 2-layer, each with its
own .kicad_pro in kicad/. Run with KiCad's own python3. Coordinates: panel mm, origin panel top-left, seen from the FRONT
(= KiCad top view) for both boards, like gen_panel.py and place_boards.py; KiCad = panel + OFF.
Placement is not decided here: every footprint goes where docs/281_placement.json ("fp": board, rear?, x, y, angle) puts it
(tools/place_boards.py). Rear parts are flipped, turned, then moved, in the same order place_boards uses.
  control board: panel parts on F (jacks, knobs, T812 soldered through lug slots, toggles, lamps); trigger / output / lamp parts,
      pin headers J31-J34 and SMT standoffs MH1/MH2 on B. Plain rounded outline (the T812 cutouts went 2026-12-09).
  main board: all parts on B, sockets J41-J44 and M3 holes MH11/MH12 on F. Plain outline, same size.
Routing: tools/route.cpp (negotiated-congestion grid router, from 206) on F and B; AGND is poured on both layers, every rear
SMD ground pad gets a stub and a via (router mode 1). A net that crosses on two header pins (B_OUT, D_OUT, V+, VREF) is
joined on the main board only: on the control board each pad goes to the header pin of its own section (islands, see ISLANDS()).
Net classes (routing review 2026-12-04): supply inputs 0.6 mm, rails V+ V- VL VREF 0.4 mm, signals 0.25 mm; every decoupling cap
(pcb_front.TIE) is routed to its supply pin first and the rail reaches the pin only through the cap, VREF runs straight from J42 to
J41; integrator nodes *_INT and the high-impedance nodes stay on one layer with other nets kept 1.0 / 0.6 mm away (soft).
Silkscreen (silk()): every reference beside its part on that part's side, board name / revision, header names H1-H4 with the key,
the power stripe and the four 10 s trimmers; footprint silk that would touch the board edge, a cutout or a standoff hole is clipped.
Options: board=control|main|both (default both), --place-only, --silk-only (redo the silkscreen of the boards already made, no
routing), --pictures (only redraw docs/281_pcb_* from the boards as they are, hand edits included), pw=N (router keep-apart weight), fc=N (front copper cost).
Refuses to overwrite a board edited by hand (no --force here: delete the file yourself if you mean it)."""
import hashlib, json, math, pathlib, re, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
import pcbnew
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); from pcb_front import *
CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"; FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a); BOARDS=("control","main") if ARG.get("board","both")=="both" else (ARG["board"],)
OFF=(50.0,30.0); mm=pcbnew.FromMM
def V(x,y): return pcbnew.VECTOR2I(mm(x+OFF[0]),mm(y+OFF[1]))
def XY(v): return (pcbnew.ToMM(v.x)-OFF[0],pcbnew.ToMM(v.y)-OFF[1])
M3D={"Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles":("PJ398SM_WQP518MA.step",(0,-7.35,0),(-90,0,180))}   # series/3dshapes/README.md
K=ROOT/"kicad"; FPOS=json.loads((ROOT/"docs/281_placement.json").read_text())["fp"]
HDR=[f"J{30+h}" for h in range(1,5)]                      # pin headers on the control board (sockets J41-J44 on the main board)
with tempfile.TemporaryDirectory() as d:
    f=pathlib.Path(d)/"n.xml"; subprocess.run([CLI,"sch","export","netlist","--format","kicadxml",str(K/"281.kicad_sch"),"-o",str(f)],check=True,capture_output=True)
    T=ET.parse(f)
COMP={c.get("ref"):c for c in T.iter("comp")}; NODE={}
for n in T.iter("net"):
    for k in n.iter("node"): NODE[(k.get("ref"),k.get("pin"))]=n.get("name")
assert set(COMP)==set(FPOS),"placement and schematic disagree on the parts: run place_boards.py"
# ---------------- outline: rounded rectangle; control board adds the T812 cutouts (corner reliefs r 0.6, 1 mm cutter) ----------------
RR=0.6; CUT=[]; NOTCH=None                                # no cutouts since 2026-12-09: the T812 is soldered to the board (8.89 deep body)
def relief(c,u1,u2,inside):
    """270 deg arc around corner c between the two edges, on the side away from the cut region (inside(pt) -> True in the cut)"""
    a1=math.atan2(-u1[1],-u1[0]); a2=math.atan2(u2[1],u2[0]); d=(a2-a1+math.pi)%(2*math.pi)-math.pi
    for dd in(d,d-2*math.pi*math.copysign(1,d)):
        m=(c[0]+RR*math.cos(a1+dd/2),c[1]+RR*math.sin(a1+dd/2))
        if not inside(m): return [(c[0]+RR*math.cos(a1+dd*i/18),c[1]+RR*math.sin(a1+dd*i/18)) for i in range(19)]
def rect_cut(r):
    x0,y0,x1,y1=r; ins=lambda q:x0<q[0]<x1 and y0<q[1]<y1; pts=[]
    for c,u1,u2 in(((x0,y0),(0,-1),(1,0)),((x1,y0),(1,0),(0,1)),((x1,y1),(0,1),(-1,0)),((x0,y1),(-1,0),(0,-1))): pts+=relief(c,u1,u2,ins)
    return pts
def outline(notch):
    r=1.0; arc=lambda cx,cy,a0:[(cx+r*math.cos(math.radians(a0+90*i/6)),cy+r*math.sin(math.radians(a0+90*i/6))) for i in range(7)]
    pts=arc(X0+r,Y0+r,180)
    if notch:
        nx0,_,nx1,ny1=NOTCH; ins=lambda q:nx0<q[0]<nx1 and q[1]<ny1
        pts+=[(nx0,Y0)]+relief((nx0,ny1),(0,1),(1,0),ins)+relief((nx1,ny1),(1,0),(0,-1),ins)+[(nx1,Y0)]
    return pts+arc(X1-r,Y0+r,270)+arc(X1-r,Y1-r,0)+arc(X0+r,Y1-r,90)
SECTION_HDR={"AB":("J31",),"CD":("J32",),"ORAB":("J33",),"ORCD":("J34","J33")}   # which header serves which part of the control board
def section(ref,net):
    """the control-board section a part belongs to, from its other nets: channel A/B, C/D, or the OR'S / quadrature block"""
    for n in sorted({NODE[k].lstrip("/") for k in NODE if k[0]==ref}-{net,"AGND"}):
        if re.match(r"(QAB|ORAB)",n): return "ORAB"
        if re.match(r"(QCD|ORCD)",n): return "ORCD"
        if re.match(r"[AB]_",n): return "AB"
        if re.match(r"[CD]_",n): return "CD"
def ISLANDS(name,pads,net=None):
    """control board: a net on several header pins is joined on the main board, so here every other pad joins one header pin: the
    one of its own section (channels A/B -> J31, C/D -> J32, OR'S A+B -> J33, C+D -> J34), the nearest one when the section has
    no pin on this net (C434 / C435, which only touch V+ and AGND). Nearest-only sent five lamps to J31 and D_OUT of the OR'S pot
    to J32 over the front (routing review 2026-12-04). pads: [(ref, pin, x, y)] of one net -> pad groups to connect on this board"""
    hp=[p for p in pads if p[0] in HDR]
    if name!="control" or len(hp)<2: return [pads]
    g={id(h):[h] for h in hp}
    for p in pads:
        if p[0] in HDR: continue
        s=section(p[0],net); want=[h for k in SECTION_HDR.get(s,()) for h in hp if h[0]==k][:1] or hp
        g[id(min(want,key=lambda h:math.dist(h[2:],p[2:])))].append(p)
    return list(g.values())
# cost per mm of front copper (rear = 1, a via = 3): the main board's front is its ground reference, so signals stay on the rear
# and hop to the front only briefly (user 2026-12-04); the control board's front is mostly panel parts anyway. fc=N overrides both
FCOST={"control":2.0,"main":3.0}                          # control 1.3 -> 2.0: 16-20 mm front runs (review 2026-12-04)
if "fc" in ARG: FCOST={k:float(ARG["fc"]) for k in FCOST}
WIDE={"+12V","-12V","P12F","N12F"}; RAIL={"V+","V-","VL","VREF"}
# quiet: timing, integrator, expo and threshold nodes; loud: comparator outputs (*_C, *_CR: +-11 V edges, were wrongly quiet before
# the 2026-12-04 review), gates, pulses, lamp drive, quadrature logic. INT: guarded; HIZ: 4.7M / 1M nodes and the C2 switch node
QUIET=re.compile(r"\w_(QG|QC|TR|ACC|INT|IABC|VB|TP|OP|ON|N20|WA|WD|P10|N6)$|^(VLN|VREFN)$")
LOUD=re.compile(r"\w_(C|CR|CMP|PULSE|PJ|T|L|AL|G1|G2|G4|LED)$|^Q(AB|CD)")
INT=re.compile(r"\w_INT$"); HIZ=re.compile(r"\w_(QG|QC|TR|ACC)$")
NOVIA=lambda n:bool(INT.search(n) or HIZ.search(n) or n in WIDE)       # one layer only: no via on these
def build(name):
    PCB=K/f"281-{name}.kicad_pcb"; STAMP=K/f".281-{name}_pcb.sha256"
    if "--pictures" in sys.argv: picture(name,PCB); return       # pictures of the board as it is (hand edits included), nothing written to it
    if PCB.exists() and (not STAMP.exists() or STAMP.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest()):
        sys.exit(f"{PCB.name} was edited after generation; not overwriting")
    if "--silk-only" in sys.argv:
        b=pcbnew.LoadBoard(str(PCB)); FP={f.GetReference():f for f in b.GetFootprints()}
        for d in list(b.GetDrawings()):
            if d.GetLayer() in(pcbnew.F_SilkS,pcbnew.B_SilkS) and isinstance(d,(pcbnew.PCB_TEXT,pcbnew.PCB_SHAPE)): b.Delete(d)   # Remove() leaves a Python-owned text that crashes the board later
        pro=PCB.with_suffix(".kicad_pro"); keep=pro.read_text() if pro.exists() else None   # SaveBoard of a loaded board writes every default into it
        silk(name,b,FP); pcbnew.SaveBoard(str(PCB),b)
        if keep is not None: pro.write_text(keep)
        STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest()); print("wrote",PCB); picture(name,PCB); return
    b=pcbnew.CreateEmptyBoard(); ds=b.GetDesignSettings(); ds.SetCopperLayerCount(2); ds.SetBoardThickness(mm(1.6))
    refs=sorted(r for r,v in FPOS.items() if v[0]==name)
    used=sorted({NODE[(r,p)] for (r,p) in NODE if r in refs})
    nets={}
    for n in used: ni=pcbnew.NETINFO_ITEM(b,n); b.Add(ni); nets[n.lstrip("/")]=ni
    FP={}
    for r in refs:
        c=COMP[r]; lib,fn=c.find("footprint").text.split(":")
        fp=pcbnew.FootprintLoad(str(K/"281.pretty") if lib=="281" else f"{FPL}/{lib}.pretty",fn); fp.SetFPID(pcbnew.LIB_ID(lib,fn))
        if fn in M3D:                                    # series 3D model (series/3dshapes, placement as 206)
            f_,o_,r_=M3D[fn]; fp.Models().clear(); m=pcbnew.FP_3DMODEL(); m.m_Filename="${KIPRJMOD}/../../series/3dshapes/"+f_
            m.m_Offset=pcbnew.VECTOR3D(*o_); m.m_Rotation=pcbnew.VECTOR3D(*r_); fp.Models().append(m)
        fp.SetReference(r); fp.SetValue(c.find("value").text)
        for q in c.iter("field"):
            if q.get("name")=="Datasheet": fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(q.text or "")
            elif q.get("name") not in("Footprint","Description","Reference","Value"): fp.SetField(q.get("name"),q.text or ""); fp.GetField(q.get("name")).SetVisible(False)
        fp.SetPath(pcbnew.KIID_PATH(c.find("sheetpath").get("tstamps")+c.find("tstamps").text)); b.Add(fp); FP[r]=fp
        _,rear,x,y,a=FPOS[r]
        if rear: fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(a); fp.SetPosition(V(x,y)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
        for p in fp.Pads():
            n=NODE.get((r,p.GetNumber()))
            if n: p.SetNet(nets[n.lstrip("/")])
    def poly(pts):
        s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_POLY); s.SetPolyPoints([V(*q) for q in pts]); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); s.SetFilled(False); b.Add(s)
    poly(outline(False))
    if name=="control":
        for c in CUT[1:]: poly(rect_cut(c))
    if "--place-only" not in sys.argv: route(name,b,FP,nets)
    pour(b,nets)
    if "--place-only" not in sys.argv: tidy(b,nets)
    silk(name,b,FP)
    ds.m_MinClearance=mm(.15); ds.m_TrackMinWidth=mm(.15); ds.m_ViasMinSize=mm(.45); ds.m_MinThroughDrill=mm(.25); ds.m_CopperEdgeClearance=mm(.3); ds.m_HoleClearance=mm(.25); ds.m_HoleToHoleMin=mm(.25); ds.m_MinResolvedSpokes=1                     # 2-layer, tracks between header pins: one spoke is enough
    pcbnew.SaveBoard(str(PCB),b); STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
    pro=PCB.with_suffix(".kicad_pro"); d=json.loads(pro.read_text()) if pro.exists() else {"meta":{"filename":pro.name,"version":3}}
    d.setdefault("board",{}).setdefault("design_settings",{})["rules"]={"min_clearance":.15,"min_track_width":.15,"min_via_diameter":.45,"min_through_hole_diameter":.25,
        "min_copper_edge_clearance":.3,"min_hole_clearance":.25,"min_hole_to_hole":.25,"min_resolved_spokes":1}
    pro.write_text(json.dumps(d,indent=2)+"\n"); print("wrote",PCB)
    picture(name,PCB)
def route(name,b,FP,nets):
    # router nets: one per (net, island); AGND one net in mode 1 (stub + via per rear SMD pad, planes on F and B)
    groups=[]                                                 # (kicad net, [pads])
    bynet={}
    for r,fp in FP.items():
        for q in fp.Pads():
            n=q.GetNetname().lstrip("/")
            if n: bynet.setdefault(n,[]).append((r,q.GetNumber(),*XY(q.GetPosition())))
    for n,pads in sorted(bynet.items()):
        for g in(ISLANDS(name,pads,n) if n!="AGND" else [pads]): groups.append((n,g))
    gi={(r,pn):i for i,(n,g) in enumerate(groups) for r,pn,x,y in g}
    padl=[]; pidx={}
    for r,fp in FP.items():
        for q in fp.Pads():
            bb=q.GetBoundingBox(); x,y=XY(q.GetPosition()); th=q.GetAttribute() in(pcbnew.PAD_ATTRIB_PTH,pcbnew.PAD_ATTRIB_NPTH)
            e=.3 if r.startswith("MH") else 0                # standoff pin hole: 0.25 hole clearance (router keeps 0.21); its ring: mask margin
            if r.startswith("MH") and q.GetAttribute()!=pcbnew.PAD_ATTRIB_NPTH: x,y=XY(fp.GetPosition())   # ring pad anchor sits on the ring
            lay=1 if th else 0 if q.IsOnLayer(pcbnew.B_Cu) else 2
            if q.GetShape()==pcbnew.PAD_SHAPE_CUSTOM and "T812" in fp.GetFPIDAsString():   # T812 lug 3 + its 1 mm bridge to lug 5 (fp_281.py, 2026-12-09): the bounding box
                net=gi.get((r,q.GetNumber()),-1); pidx[(r,q.GetNumber())]=len(padl)   # would wall in lugs 2 and 6, so pass the 4.0 x 2.0 lug
                padl.append((net,x,y,4.0,2.0,0,lay))           # land and the bridge as a row of 1 mm round pads (swig cannot list primitives)
                ex,ey=next(XY(o.GetPosition()) for o in fp.Pads() if o.GetNumber()==q.GetNumber() and o.GetShape()!=pcbnew.PAD_SHAPE_CUSTOM)
                k=max(1,int(math.hypot(ex-x,ey-y)/.2)); padl+=[(net,x+(ex-x)*i/k,y+(ey-y)*i/k,1.0,1.0,1,lay) for i in range(1,k)]
                continue
            pidx[(r,q.GetNumber())]=len(padl); padl.append((-1 if r.startswith("MH") else gi.get((r,q.GetNumber()),-1),x,y,pcbnew.ToMM(bb.GetWidth())+e,pcbnew.ToMM(bb.GetHeight())+e,int(q.GetShape()==pcbnew.PAD_SHAPE_CIRCLE),
                         lay))
    body=[]
    if name=="control":
        for x0,y0,x1,y1 in CUT:                                # cutouts incl. corner reliefs and 0.3 mm edge clearance -> blocked "pads"
            e=RR+.15; y0=Y0-1 if y0-Y0<1 else y0; padl.append((-1,(x0+x1)/2,(y0+y1)/2,x1-x0+2*e,y1-y0+2*e,0,1))
        # metal knob / toggle bodies touch the front: no F copper there; jack barrel keep-outs (footprint rule areas, F.Cu)
        body=[(x-4.9,y-5.5,x+4.9,y+5.5) for k,x,y,a in FRONT.values() if k=="pot"]+[(x-2.6,y-4.1,x+2.6,y+4.1) for k,x,y,a in FRONT.values() if k=="tog"]
        for r in FRONT:                                     # jack-axis rule areas (F.Cu, nothing allowed, AGND included): blocked front pads
            for z in FP[r].Zones():
                if z.GetIsRuleArea(): bb=z.GetBoundingBox(); (x0,y0),(x1,y1)=XY(bb.GetOrigin()),XY(bb.GetEnd()); padl.append((-1,(x0+x1)/2,(y0+y1)/2,x1-x0+.1,y1-y0+.1,1,2))
    # late: (router net, supply pin pad, decoupling cap pad): the pin joins the rail only through its cap; one cap per pin, the
    # nearest (R430.2 / R431.2 have a 10u and a 100n); VREF J41 pin through J42's pin, so the reference runs straight up the header column
    late=[]; seen=set(); pd=lambda c,ic,pn:min(math.dist(XY(a.GetPosition()),XY(q.GetPosition())) for a in FP[c].Pads() for q in FP[ic].Pads() if q.GetNumber()==pn)
    for c,(ic,pn) in sorted(((c,v) for c,v in TIE.items() if FPOS[c][0]==name),key=lambda kv:pd(kv[0],*kv[1])):
        if FPOS[c][0]!=name or FPOS[ic][0]!=name or (ic,pn) in seen: continue
        net=NODE[(ic,pn)]; cp=[k for k in pidx if k[0]==c and NODE.get(k)==net]
        if not cp or (ic,pn) not in pidx: continue
        seen.add((ic,pn)); late.append((gi[(ic,pn)],pidx[(ic,pn)],pidx[cp[0]]))
    vj=[(r,pn) for (r,pn) in pidx if r in("J41","J42") and NODE.get((r,pn),"").lstrip("/")=="VREF"]
    if len(vj)==2: a_,b_=sorted(vj); late.append((gi[a_],pidx[a_],pidx[b_]))
    # keep-apart (router adds PW per 0.1 mm cell inside the gap; negative gap = one way: the first net keeps off the second)
    nm=[n for n,g in groups]; ch=lambda n:n[0] if re.match(r"[A-D]_",n) else None; apart=[]
    for i,n in enumerate(nm):
        if n=="AGND" or n.startswith("unconnected-"): continue
        for j,m in enumerate(nm):
            if i==j or m==n: continue
            if INT.search(m): apart.append((i,j,-1.0))                                   # guard: tracks 1.0 mm (a via, 0.6 wide, then ~0.8 mm) off the integrator
            elif HIZ.search(m) and (n in RAIL or n in WIDE): apart.append((i,j,-0.6))    # supplies away from 4.7M / 1M nodes
            elif LOUD.search(n) and QUIET.search(m) and ch(n) in(ch(m),None): apart.append((i,j,-0.5))
    cls=lambda n:1 if n in WIDE else 2 if n in RAIL else 0
    o=[f"{X0} {Y0} {X1} {Y1}","0",str(len(groups))]
    o+=[f"{cls(n)} {1 if QUIET.search(n) else 2 if LOUD.search(n) else 0} {2 if n.startswith('unconnected-') or n=='NC' else 1 if n=='AGND' else 0} {2 if NOVIA(n) else 0}" for n,g in groups]
    o+=[str(len(padl))]+[f"{a} {x:.4f} {y:.4f} {w:.4f} {h:.4f} {c} {f}" for a,x,y,w,h,c,f in padl]
    o+=[str(len(body))]+[" ".join(f"{v:.3f}" for v in q) for q in body]+["-100 -100 -99 -99","0.3","0","0","0.8"]
    o+=[str(len(late))]+[f"{a} {p_} {c_}" for a,p_,c_ in late]+[str(len(apart))]+[f"{a} {c_} {g}" for a,c_,g in apart]+[str(float(ARG.get("pw",6)))]
    tmp=pathlib.Path(tempfile.mkdtemp()); exe=tmp/"route"
    sdk=subprocess.run(["xcrun","--show-sdk-path"],text=True,capture_output=True).stdout.strip()
    subprocess.run(["clang++","-O2","-std=c++17","-isysroot",sdk,f"-I{sdk}/usr/include/c++/v1","-o",str(exe),str(ROOT/"tools/route.cpp")],check=True)
    (tmp/"in.txt").write_text("\n".join(o)); t0=time.time(); LOG=K/f"route-{name}.log"            # one line per router pass, readable while it runs
    with LOG.open("w") as lg: subprocess.run([str(exe),str(tmp/"in.txt"),str(tmp/"out.txt"),"2",str(FCOST[name])],stderr=lg,check=True)
    print(name,"router:",LOG.read_text().strip().splitlines()[-2:],f"{time.time()-t0:.0f} s")
    LY=(pcbnew.F_Cu,pcbnew.B_Cu)
    for ln in (tmp/"out.txt").read_text().splitlines():
        q=ln.split(); ni=nets[groups[int(q[1])][0]]
        if q[0]=="V": v=pcbnew.PCB_VIA(b); v.SetPosition(V(float(q[2]),float(q[3]))); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ni); b.Add(v)
        else:
            k=pcbnew.PCB_TRACK(b); k.SetStart(V(float(q[3]),float(q[4]))); k.SetEnd(V(float(q[5]),float(q[6]))); k.SetLayer(LY[int(q[2])]); k.SetWidth(mm(float(q[7]))); k.SetNet(ni); b.Add(k)
def pour(b,nets,e=.4):
    for layer in(pcbnew.F_Cu,pcbnew.B_Cu):
        z=pcbnew.ZONE(b); z.SetNet(nets["AGND"]); z.SetLayer(layer); z.SetLocalClearance(mm(.2)); z.SetMinThickness(mm(.2))   # 0.25 / 0.25 left a ground strip between D_ON and D_OP cut off
        z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.4)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName(f"AGND_{b.GetLayerName(layer)}"); ol=z.Outline(); ol.NewOutline()
        for x,y in((X0+e,Y0+e),(X1-e,Y0+e),(X1-e,Y1-e),(X0+e,Y1-e)): q=V(x,y); ol.Append(q.x,q.y)
        b.Add(z)
    b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
def tidy(b,nets):
    """after the fill: drop router stubs that end nowhere and AGND vias that reach copper on one layer only, then give every pour
    island that has no AGND via a via into the other layer's pour (both fills 0.35 mm deep around it)"""
    T=[t for t in b.GetTracks()]
    def touches(n,pt,me):
        if any(q.GetNetname()==n and q.HitTest(pt) for q in b.GetPads()): return True
        return any(t is not me and t.GetNetname()==n and (t.HitTest(pt) if t.Type()==pcbnew.PCB_VIA_T else pt in(t.GetStart(),t.GetEnd())) for t in T)
    for t in T:
        if t.Type()!=pcbnew.PCB_VIA_T and t.GetLength()<=mm(.15) and not (touches(t.GetNetname(),t.GetStart(),t) and touches(t.GetNetname(),t.GetEnd(),t)): b.Remove(t)
    Z={z.GetFirstLayer():z for z in b.Zones()}; FL=lambda l:Z[l].GetFilledPolysList(l)
    th=[q for q in b.GetPads() if q.GetNetname()=="AGND" and q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH]
    for t in [t for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and t.GetNetname()=="AGND"]:
        on=[l for l in Z if FL(l).Collide(t.GetPosition(),mm(.3)) or any(u is not t and u.Type()!=pcbnew.PCB_VIA_T and u.GetLayer()==l and u.GetNetname()=="AGND" and t.GetPosition() in(u.GetStart(),u.GetEnd()) for u in b.GetTracks())]
        if len(on)<2: b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); added=0
    vias=lambda:[t.GetPosition() for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and t.GetNetname()=="AGND"]
    for l,o in((pcbnew.F_Cu,pcbnew.B_Cu),(pcbnew.B_Cu,pcbnew.F_Cu)):
        f=FL(l); V_=vias()
        for i in range(f.OutlineCount()):
            isl=pcbnew.SHAPE_POLY_SET(); isl.AddOutline(f.Outline(i))
            for h in range(f.HoleCount(i)): isl.AddHole(f.Hole(i,h))
            if any(isl.Contains(v) for v in V_): continue        # a through-hole pad alone is not trusted: its spokes may all be cut
            a=pcbnew.SHAPE_POLY_SET(isl); a.Deflate(mm(.35),pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.01))
            c=pcbnew.SHAPE_POLY_SET(FL(o)); c.Deflate(mm(.35),pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.01)); a.BooleanIntersection(c)
            if a.OutlineCount()==0:
                if not any(isl.Collide(q.GetPosition(),q.GetBoundingRadius()+mm(.05)) for q in th): print("  pour island without a way to the other layer at",XY(f.Outline(i).CPoint(0)))
                continue
            v=pcbnew.PCB_VIA(b); v.SetPosition(a.Outline(0).CPoint(0)); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(nets["AGND"]); b.Add(v); added+=1
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    # pieces that each have a via can still form a closed group (a front island and two rear islands joined only to each other):
    # find the AGND copper groups and give every group apart from the main one a via into the main group's pour on the other layer
    for _ in range(5):
        G=agnd_groups(b)
        if len(G)<2: break
        main=max(G,key=len); stuck=0
        for g in G:
            if g is main: continue
            ok_=False
            for l,s_ in [x for x in g if x[0] in(pcbnew.F_Cu,pcbnew.B_Cu)]:
                o=pcbnew.B_Cu if l==pcbnew.F_Cu else pcbnew.F_Cu
                c=pcbnew.SHAPE_POLY_SET()
                for l2,s2 in main:
                    if l2==o: c.BooleanAdd(s2)
                a=pcbnew.SHAPE_POLY_SET(s_); a.Deflate(mm(.35),pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.01))
                c.Deflate(mm(.35),pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.01)); a.BooleanIntersection(c)
                if a.OutlineCount():
                    v=pcbnew.PCB_VIA(b); v.SetPosition(a.Outline(0).CPoint(0)); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(nets["AGND"]); b.Add(v); added+=1; ok_=True; break
            stuck+=not ok_
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        if stuck==len(G)-1: print("  AGND groups apart from the main one that no via can reach:",len(G)-1); break
    print("  tidy: added",added,"island vias")
def agnd_groups(b):
    """AGND copper of the board split into connected groups; each group is a list of (layer, SHAPE_POLY_SET) for its pour islands
    (layer None for the vias / pads / tracks in it, which only join islands)"""
    par={}
    def f(a):
        while par.setdefault(a,a)!=a: par[a]=par.get(par[a],par[a]); a=par[a]
        return a
    def u(a,c): par[f(a)]=f(c)
    isl={}
    for z in b.Zones():
        if z.GetNetname().lstrip("/")!="AGND": continue
        l=z.GetFirstLayer(); fp=z.GetFilledPolysList(l)
        for i in range(fp.OutlineCount()):
            s=pcbnew.SHAPE_POLY_SET(); s.AddOutline(fp.Outline(i))
            for h in range(fp.HoleCount(i)): s.AddHole(fp.Hole(i,h))
            isl[(l,i)]=s; f((l,i))
    it=[x for x in list(b.GetPads())+list(b.GetTracks()) if x.GetNetname().lstrip("/")=="AGND"]
    for j,x in enumerate(it):
        f(j)
        for (l,i),s in isl.items():
            if x.IsOnLayer(l) and s.Collide(x.GetEffectivePolygon(l,pcbnew.ERROR_INSIDE) if isinstance(x,pcbnew.PAD) else x.GetEffectiveShape(l)): u(j,(l,i))
    for j,x in enumerate(it):
        for k in range(j+1,len(it)):
            y=it[k]
            if any(x.IsOnLayer(l) and y.IsOnLayer(l) and x.GetEffectiveShape(l).Collide(y.GetEffectiveShape(l),0) for l in(pcbnew.F_Cu,pcbnew.B_Cu)): u(j,k)
    G={}
    for k in list(par): G.setdefault(f(k),[]).append((k[0],isl[k]) if isinstance(k,tuple) else (None,None))
    return list(G.values())
def gitems(fp): return list(fp.GraphicalItems())
REV="rev A 2026-12"
CAL={"RV14":"A","RV47":"B","RV214":"C","RV247":"D"}                  # 10 s trimmers (SPEC 5.6), on the main board rear, left edge
def silk(name,b,FP):
    """references and labels on F.SilkS / B.SilkS at the first free spot (off pads, holes, cutouts, other text and footprint silk;
    rear text first tried off every rear courtyard so it stays readable after assembly). Text 0.8 mm (KiCad's minimum default)."""
    FS,BS=pcbnew.F_SilkS,pcbnew.B_SilkS
    def rect(bb,m=0):
        (x0,y0),(x1,y1)=XY(bb.GetOrigin()),XY(bb.GetEnd()); return (min(x0,x1)-m,min(y0,y1)-m,max(x0,x1)+m,max(y0,y1)+m)
    ol=pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol,False); inner=pcbnew.SHAPE_POLY_SET(ol); inner.Deflate(mm(.25),pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.01))
    holes=[(XY(q.GetPosition()),pcbnew.ToMM(q.GetDrillSize().x)/2) for q in b.GetPads() if q.GetAttribute()==pcbnew.PAD_ATTRIB_NPTH]
    good=lambda x,y:inner.Contains(V(x,y)) and all(math.dist((x,y),c)>r+.25 for c,r in holes)
    padr={FS:[],BS:[]}                                          # other parts' pads (+0.15): footprint silk over them is clipped too (2026-12-09:
    for fp in FP.values():                                      # J21's outline ran over R432)
        for q in fp.Pads():
            for l,cu in((FS,pcbnew.F_Cu),(BS,pcbnew.B_Cu)):
                if q.IsOnLayer(cu) or q.GetDrillSize().x: padr[l].append((fp.GetReference(),rect(q.GetBoundingBox(),.15)))
    offpad=lambda x,y,l,r:not any(o!=r and p[0]<x<p[2] and p[1]<y<p[3] for o,p in padr[l])
    clipped=0                                                   # footprint silk near the edge, a cutout, a hole or another part's pad: keep the good runs
    for fp in FP.values():
        for g in gitems(fp):
            if g.GetLayer() not in(FS,BS) or not isinstance(g,pcbnew.PCB_SHAPE): continue
            if g.GetShape()==pcbnew.SHAPE_T_SEGMENT:
                a,c=XY(g.GetStart()),XY(g.GetEnd()); n=max(1,int(math.dist(a,c)/.05)); P=[(a[0]+(c[0]-a[0])*i/n,a[1]+(c[1]-a[1])*i/n) for i in range(n+1)]
                ok_=[good(*q) and offpad(*q,g.GetLayer(),fp.GetReference()) for q in P]
                if all(ok_): continue
                runs=[]; s=None
                for i,o in enumerate(ok_+[False]):
                    if o and s is None: s=i
                    if not o and s is not None: runs.append((s,i-1)); s=None
                # edit in place (adding / removing footprint items from Python corrupts KiCad 10's swig objects): keep the longest
                # good run, or move the line to the fab layer when nothing useful is left
                s,e=max(runs,key=lambda q:math.dist(P[q[0]],P[q[1]]),default=(0,0))
                if math.dist(P[s],P[e])>=.3: g.SetStart(V(*P[s])); g.SetEnd(V(*P[e]))
                else: g.SetLayer(pcbnew.F_Fab if g.GetLayer()==FS else pcbnew.B_Fab)
                clipped+=1
            else:
                r_=rect(g.GetBoundingBox())
                if not all(good(x,y) for x in(r_[0],r_[2]) for y in(r_[1],r_[3])): g.SetLayer(pcbnew.F_Fab if g.GetLayer()==FS else pcbnew.B_Fab); clipped+=1
    # outline lines of the unpolarised SMD R / C (two short strokes between the pads) say nothing and fill the dense main board rear:
    # moved to the fab layer so the references fit; diodes, transistors, ICs keep theirs (polarity, pin 1)
    for fp in FP.values():
        if re.match(r"[RC]\d",fp.GetReference()) and fp.GetPadCount()==2 and not any(q.GetDrillSize().x for q in fp.Pads()):
            for g in gitems(fp):
                if g.GetLayer() in(FS,BS) and isinstance(g,pcbnew.PCB_SHAPE): g.SetLayer(pcbnew.F_Fab if g.GetLayer()==FS else pcbnew.B_Fab)
    G=2.0; idx={FS:{},BS:{}}
    def cells(r): return [(i,j) for i in range(int(r[0]//G),int(r[2]//G)+1) for j in range(int(r[1]//G),int(r[3]//G)+1)]
    def add(l,r):
        for k in cells(r): idx[l].setdefault(k,[]).append(r)
    ov=lambda a,c:a[0]<c[2] and c[0]<a[2] and a[1]<c[3] and c[1]<a[3]
    def hit(l,r): return any(ov(r,c) for k in cells(r) for c in idx[l].get(k,()))
    for q in b.GetPads():
        for l,cu in((FS,pcbnew.F_Cu),(BS,pcbnew.B_Cu)):
            if q.IsOnLayer(cu) or q.GetDrillSize().x: add(l,rect(q.GetBoundingBox(),.15))   # JLCPCB silk to pad 0.15
    for (x,y),r in holes:
        for l in(FS,BS): add(l,(x-r-.25,y-r-.25,x+r+.25,y+r+.25))
    if name=="control":
        for x0,y0,x1,y1 in CUT:
            for l in(FS,BS): add(l,(x0-.85,y0-.85,x1+.85,y1+.85))
    for fp in FP.values():
        for g in gitems(fp):
            if g.GetLayer() in(FS,BS) and isinstance(g,pcbnew.PCB_SHAPE):
                r_=rect(g.GetBoundingBox(),.1)
                if g.GetShape() in(pcbnew.SHAPE_T_RECT,pcbnew.SHAPE_T_CIRCLE) or (r_[2]-r_[0]>1.5 and r_[3]-r_[1]>1.5 and g.GetShape()!=pcbnew.SHAPE_T_SEGMENT):
                    w=.25; [add(g.GetLayer(),s) for s in((r_[0],r_[1],r_[2],r_[1]+w),(r_[0],r_[3]-w,r_[2],r_[3]),(r_[0],r_[1],r_[0]+w,r_[3]),(r_[2]-w,r_[1],r_[2],r_[3]))]
                else: add(g.GetLayer(),r_)
    crt={FS:[],BS:[]}
    for fp in FP.values():
        l=BS if fp.IsFlipped() else FS; c=fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        if c.OutlineCount(): crt[l].append(rect(c.BBox(),-.05))
    cidx={FS:{},BS:{}}
    for l in crt:
        for r_ in crt[l]:
            for k in cells(r_): cidx[l].setdefault(k,[]).append(r_)
    inb=lambda r:all(inner.Contains(V(x,y)) for x in(r[0],r[2]) for y in(r[1],r[3]))
    OFS={}
    def offsets(lim):
        if lim not in OFS:
            n=int(lim/.25); OFS[lim]=sorted(((math.hypot(i*.25,j*.25),i*.25,j*.25) for i in range(-n,n+1) for j in range(-n,n+1) if math.hypot(i*.25,j*.25)<=lim))
        return OFS[lim]
    def spot(t,l,c,lim,strict,angles=(0,90)):
        best=None
        for ang in angles:
            t.SetTextAngle(pcbnew.EDA_ANGLE(ang,pcbnew.DEGREES_T)); t.SetPosition(V(*c)); r0=rect(t.GetBoundingBox())
            pen=.8 if ang else 0
            for d,dx,dy in offsets(lim):
                if best and d+pen>=best[0]: break
                r_=(r0[0]+dx,r0[1]+dy,r0[2]+dx,r0[3]+dy)
                if not inb(r_) or hit(l,r_): continue
                if strict and any(ov(r_,q) for k in cells(r_) for q in cidx[l].get(k,())): continue
                best=(d+pen,ang,(c[0]+dx,c[1]+dy)); break
        if not best: return False
        t.SetTextAngle(pcbnew.EDA_ANGLE(best[1],pcbnew.DEGREES_T)); t.SetPosition(V(*best[2])); add(l,rect(t.GetBoundingBox(),.08)); return True
    def label(s,c,l,size=.8,lim=8,strict=True):
        t=pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(l); t.SetMirrored(l==BS); t.SetTextSize(pcbnew.VECTOR2I(mm(size),mm(size))); t.SetTextThickness(mm(.15 if size>.9 else .12))
        if spot(t,l,c,lim,strict,(0,)) or spot(t,l,c,lim,False): b.Add(t); return True
        print("  silk: no room for label",repr(s)); return False
    pad=lambda r,n:XY(next(q for q in FP[r].Pads() if q.GetNumber()==n).GetPosition())
    def ring(r,n,l):                                            # silk circle round one pin (the H3 key)
        q=next(q for q in FP[r].Pads() if q.GetNumber()==n); c=pad(r,n); rr=pcbnew.ToMM(max(q.GetSize().x,q.GetSize().y))/2+.4
        s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_CIRCLE); s.SetLayer(l); s.SetWidth(mm(.15)); s.SetCenter(V(*c)); s.SetEnd(V(c[0]+rr,c[1])); b.Add(s)
        add(l,(c[0]-rr-.1,c[1]-rr-.1,c[0]+rr+.1,c[1]+rr+.1))
    if name=="main":
        label("BUCHLA 281 QUAD FUNCTION GENERATOR",(40,50),FS,1.2,30); label("MAIN BOARD  "+REV,(40,54),FS,1.0,30)
        for h in range(1,5): label(f"H{h}",XY(FP[f"J4{h}"].GetPosition()),FS,1.0,12)
        ring("J43","7",FS); label("KEY (plugged)",pad("J43","7"),FS,.8,6)
        label("-12V RED STRIPE",pad("J21","1"),BS,.8,14)
        for r,ch in CAL.items(): label(f"{ch} 10s",XY(FP[r].GetPosition()),BS,.8,6)
    else:
        label("281 CONTROL BOARD",(40,60),BS,1.0,30); label(REV,(40,63),BS,.8,30)
        for h in range(1,5): label(f"H{h}",XY(FP[f"J3{h}"].GetPosition()),BS,1.0,12)
        ring("J33","7",BS); label("KEY: no pin",pad("J33","7"),BS,.8,6)
    # references (user 2026-12-04: the text runs the same way as its part): angle fixed to the part's long axis (2-pin parts: the
    # pad-to-pad line; ICs: the pin rows), placed against the part (the text box at most 0.6 mm from the part's courtyard), first
    # beside a long side, then off an end, off every rear courtyard; failing that over its own body, then over a neighbour's body
    # (still against its own part; readable before assembly)
    def gap(a,c): return math.hypot(max(0,c[0]-a[2],a[0]-c[2]),max(0,c[1]-a[3],a[1]-c[3]))
    def place(t,l,own,ang,strict,maxgap):
        cx,cy=(own[0]+own[2])/2,(own[1]+own[3])/2
        t.SetTextAngle(pcbnew.EDA_ANGLE(ang,pcbnew.DEGREES_T)); t.SetPosition(V(cx,cy)); r0=rect(t.GetBoundingBox())
        w,h=own[2]-own[0],own[3]-own[1]; n=int((max(w,h)/2+maxgap+3)/.1)
        cand=[]
        for i in range(-n,n+1):
            for j in range(-n,n+1):
                dx,dy=i*.1,j*.1; r_=(r0[0]+dx,r0[1]+dy,r0[2]+dx,r0[3]+dy); g=gap(r_,own)
                if g>maxgap: continue
                along,perp=(dx,dy) if ang==0 else (dy,dx)
                cand.append((abs(perp)+2.5*abs(along)+3*g,dx,dy,r_))
        for d,dx,dy,r_ in sorted(cand):
            if not inb(r_) or hit(l,r_): continue
            if strict and any(ov(r_,q) for k in cells(r_) for q in cidx[l].get(k,())): continue
            t.SetPosition(V(cx+dx,cy+dy)); add(l,rect(t.GetBoundingBox(),.08)); return True
        return False
    miss=[]; under=[]; rear=[]
    for fp in sorted(FP.values(),key=lambda f:(-f.GetPadCount(),f.GetReference())):
        t=fp.Reference(); l=BS if fp.IsFlipped() else FS; t.SetLayer(l); t.SetVisible(True); t.SetKeepUpright(True); fp.Value().SetVisible(False)
        t.SetTextSize(pcbnew.VECTOR2I(mm(.7),mm(.8))); t.SetTextThickness(mm(.12))      # 0.8 high (JLCPCB minimum), a little narrower
        cc=fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
        own=rect(cc.BBox()) if cc.OutlineCount() else rect(fp.GetBoundingBox(False))
        ang=0 if own[2]-own[0]>=own[3]-own[1] else 90
        tries=[(l,True,.3),(l,True,.6),(l,False,0),(l,False,.6),(l,False,1.0)]
        if l==FS and any(q.GetDrillSize().x for q in fp.Pads()): tries[2:2]=[(BS,True,.3),(BS,True,.6),(BS,False,0),(BS,False,.6)]   # panel part: else beside its solder joints (the front is under the panel)
        for l2,strict,mg in tries:
            if l2!=t.GetLayer(): t.SetLayer(l2); t.SetMirrored(l2==BS)
            if place(t,l2,own,ang,strict,mg):
                if not strict: under.append(fp.GetReference())     # over its own or a neighbour's body: readable before assembly
                if l2!=l: rear.append(fp.GetReference())
                break
        else: t.SetVisible(False); miss.append(fp.GetReference())
    print(f"  silk {name}: footprint silk clipped {clipped}; references over a part body {len(under)} {under[:8]}; panel parts labelled on the rear {rear}; no room {len(miss)} {miss[:12]}")
def picture(name,PCB):
    """docs/281_pcb_<name>.png: F.Cu, B.Cu, outline, courtyards, seen from the front"""
    out=ROOT/f"docs/281_pcb_{name}"
    subprocess.run([CLI,"pcb","export","svg","--layers","B.Cu,F.Cu,Edge.Cuts,F.Courtyard,B.Courtyard","--mode-single","--fit-page-to-board","--exclude-drawing-sheet",
                    "-o",str(out.with_suffix(".svg")),str(PCB)],check=True,capture_output=True)
    subprocess.run(["/opt/homebrew/bin/cairosvg",str(out.with_suffix(".svg")),"-o",str(out.with_suffix(".png")),"--output-width","2200","-b","white"],check=True,capture_output=True)
    print("wrote",out.with_suffix(".png"))
    for side,ly,mir in(("front","F.SilkS,F.Mask,Edge.Cuts",[]),("back","B.SilkS,B.Mask,Edge.Cuts",["--mirror"])):   # silkscreen as seen from that side
        o=ROOT/f"docs/281_pcb_{name}_silk_{side}"
        subprocess.run([CLI,"pcb","export","svg","--layers",ly,"--mode-single","--fit-page-to-board","--exclude-drawing-sheet",*mir,"-o",str(o.with_suffix(".svg")),str(PCB)],check=True,capture_output=True)
        subprocess.run(["/opt/homebrew/bin/cairosvg",str(o.with_suffix(".svg")),"-o",str(o.with_suffix(".png")),"--output-width","2200","-b","#202020"],check=True,capture_output=True)
        o.with_suffix(".svg").unlink()
for name in BOARDS: build(name)
