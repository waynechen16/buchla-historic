"""292 card version, ROUTING stage: routes kicad/292-card.kicad_pcb or kicad/292-control.kicad_pcb in place (the placement from
tools/gen_place_card.py is kept; any copper on the board is taken off first, so a rerun starts from the placement again).
Run with KiCad's own python3:   gen_route_card.py card|control  [iter=200] [out=<trial board>]
Same flow as gen_pcb.py (single board): tools/route.cpp negotiated grid router, AGND poured on both layers and stitched, stranded
AGND pieces joined by local rip-up, decoupling as routed (an IC supply pin joins its rail only through its own cap: route.cpp
"late" pads), then a DRC clean-up (kicad-cli DRC -> pull up the nets near a finding and reroute; kept only if DRC got better).
PGND (control board only) is routed as a wide track, not poured: J14's ground pins -> the 22u caps and the two 0R ties.
Last step: tools/gen_silk.py (references beside the parts, title). Refuses a board edited by hand (sha256 stamp, as the other generators)."""
import hashlib, heapq, json, math, os, pathlib, re, subprocess, sys, tempfile
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
KIND=[a for a in sys.argv[1:] if a in("card","control")]
if len(KIND)!=1: sys.exit(__doc__)
KIND=KIND[0]; ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a)
SRC=pathlib.Path(ARG["src"]) if "src" in ARG else ROOT/f"kicad/292-{KIND}.kicad_pcb"; PCB=pathlib.Path(ARG["out"]) if "out" in ARG else SRC
def stamp_ok(p):
    st=p.parent/f".{p.stem}_pcb.sha256"; return st.exists() and st.read_text()==hashlib.sha256(p.read_bytes()).hexdigest()
if not stamp_ok(SRC): sys.exit(f"{SRC.name} was edited by hand (or has no stamp): not touching it")
if PCB!=SRC and PCB.exists() and not stamp_ok(PCB): sys.exit(f"{PCB.name} was edited by hand: not overwriting")
STAMP=PCB.parent/f".{PCB.stem}_pcb.sha256"
OFF=(50.0,30.0); mm=pcbnew.FromMM; T=pcbnew.ToMM
def V(x,y): return pcbnew.VECTOR2I(mm(x+OFF[0]),mm(y+OFF[1]))
def placement_only(text):
    """the board file without its copper (top-level segment / via / arc / zone): deleting many tracks through pcbnew's python
    leaves its SWIG objects broken, so the old copper is taken out of the file text before loading"""
    out=[]; i=0; n=len(text); depth=0; start=None; q=False
    while i<n:
        c=text[i]
        if q:
            if c=="\\": i+=2; continue
            if c=='"': q=False
        elif c=='"': q=True
        elif c=="(":
            depth+=1
            if depth==2: start=i
        elif c==")":
            if depth==2:
                item=text[start:i+1]; head=re.match(r"\((\w+)",item).group(1)
                if head not in("segment","via","arc","zone"): out.append(item)
                start=None
            depth-=1
        i+=1
    first=text[:text.index("(",1)]
    return first+"\n  ".join(out)+"\n)\n"
_tmpf=pathlib.Path(tempfile.mkdtemp())/SRC.name; _tmpf.write_text(placement_only(SRC.read_text()))
b=pcbnew.LoadBoard(str(_tmpf)); FP={f.GetReference():f for f in b.GetFootprints()}
nets={str(k):v for k,v in b.GetNetsByName().items() if str(k)}
base=lambda n:n.lstrip("/")
gn=lambda s_:[n for n in nets if base(n)==s_][0]
eb=b.GetBoardEdgesBoundingBox(); X0,Y0,X1,Y1=T(eb.GetLeft())-OFF[0],T(eb.GetTop())-OFF[1],T(eb.GetRight())-OFF[0],T(eb.GetBottom())-OFF[1]
X0,Y0,X1,Y1=(round(v+d,3) for v,d in zip((X0,Y0,X1,Y1),(.05,.05,-.05,-.05)))          # edge line centre (0.1 mm lines)
PTH=pcbnew.PAD_ATTRIB_PTH; LY=(pcbnew.F_Cu,pcbnew.B_Cu)
def P_(v): return (T(v.x)-OFF[0],T(v.y)-OFF[1])
print(f"{PCB.name}: {X1-X0:.1f} x {Y1-Y0:.1f} mm, {len(FP)} parts")
# ---- board rules (kept in the board's .kicad_pro so KiCad and kicad-cli use the same numbers; as gen_pcb.py) ----
WIDE={"+12V","-12V","P12F","N12F","V+","V-","PGND","LGND"}
def write_rules():
    pro=PCB.with_suffix(".kicad_pro"); d=json.loads(pro.read_text()) if pro.exists() else {}
    bs=d.setdefault("board",{}).setdefault("design_settings",{})
    bs.setdefault("rules",{}).update({"min_clearance":.2,"min_track_width":.2,"min_via_diameter":.6,"min_through_hole_diameter":.3,"min_copper_edge_clearance":.5,"min_hole_clearance":.25,"min_hole_to_hole":.25,"min_via_annular_width":.13})
    c={"clearance":.2,"track_width":.25,"via_diameter":.6,"via_drill":.3,"diff_pair_gap":.25,"diff_pair_width":.2,"microvia_diameter":.3,"microvia_drill":.1,"wire_width":6,"bus_width":12,"line_style":0,"pcb_color":"rgba(0, 0, 0, 0.000)","schematic_color":"rgba(0, 0, 0, 0.000)"}
    d["net_settings"]={"classes":[{**c,"name":"Default","priority":2147483647},{**c,"name":"Power","track_width":.6,"priority":0}],"meta":{"version":4},"net_colors":None,"netclass_assignments":None,"netclass_patterns":[{"netclass":"Power","pattern":p_} for n in sorted(WIDE) for p_ in (n,"/"+n)]}
    d.setdefault("meta",{"filename":pro.name,"version":1})
    pro.write_text(json.dumps(d,indent=2)+"\n")
ds=b.GetDesignSettings(); ds.m_MinClearance=mm(.2); ds.m_TrackMinWidth=mm(.2); ds.m_ViasMinSize=mm(.6); ds.m_MinThroughDrill=mm(.3); ds.m_CopperEdgeClearance=mm(.5); ds.m_HoleClearance=mm(.25); ds.m_HoleToHoleMin=mm(.25)
def board_save():
    pro=PCB.with_suffix(".kicad_pro"); keep=pro.read_bytes() if pro.exists() else None     # SaveBoard rewrites the project; keep our rules
    pcbnew.SaveBoard(str(PCB),b); STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
    if keep is not None: pro.write_bytes(keep)
board_save(); write_rules()
# ---- what the router needs ----
tmp=pathlib.Path(tempfile.mkdtemp()); exe=tmp/"route"
sdk=subprocess.run(["xcrun","--show-sdk-path"],text=True,capture_output=True).stdout.strip()
subprocess.run(["clang++","-O2","-std=c++17","-isysroot",sdk,f"-I{sdk}/usr/include/c++/v1","-o",str(exe),str(ROOT/"tools/route.cpp")],check=True)
N=list(nets); idx={n:i for i,n in enumerate(N)}
pads=[]; pi={}
for r_,fp in FP.items():
    for q in fp.Pads():
        bb=q.GetBoundingBox(); c=bb.Centre(); th=q.GetAttribute()==PTH
        f_=1 if th else 0 if q.IsOnLayer(pcbnew.B_Cu) else 2                     # 0 back SMD, 1 through hole, 2 front SMD
        pi[(r_,q.GetNumber())]=len(pads)
        pads.append((idx.get(q.GetNetname(),-1),T(c.x)-OFF[0],T(c.y)-OFF[1],T(bb.GetWidth()),T(bb.GetHeight()),int(q.GetShape()==pcbnew.PAD_SHAPE_CIRCLE),f_))
# hole keepouts: the standoff / card hole (no net), and each jack's centre on the control board (as 206 / gen_pcb.py)
HOLE_KEEP=3.5     # card's M3 hole: no copper within 3.5 mm on either side (the standoff and the screw head press there; review C-02)
kz=[]
for r_,fp in FP.items():
    for q in fp.Pads():
        if not q.GetNetname() and q.GetDrillSize().x>0:
            x,y=P_(q.GetPosition()); kz.append((x,y,HOLE_KEEP if KIND=="card" and r_=="H1" else T(q.GetSize().x)/2+.3))
fr=[]                                                                            # metal bodies on the front (pots, toggles)
for r_,fp in FP.items():
    if fp.IsFlipped(): continue
    x,y=P_(fp.GetPosition()); a=round(fp.GetOrientationDegrees())%360
    if re.fullmatch(r"J([1-9]|1[0-3]|1[5-8])",r_):              # the jack footprint's own keep-out: 3 x 3 mm, FRONT copper only
        for z in fp.Zones():
            if z.GetIsRuleArea() and z.GetLayer()==pcbnew.F_Cu: q=z.GetBoundingBox(); fr.append((T(q.GetLeft())-OFF[0],T(q.GetTop())-OFF[1],T(q.GetRight())-OFF[0],T(q.GetBottom())-OFF[1]))
    elif r_.startswith("RV"): sx,sy=x+7.5,y+2.5; fr.append((sx-8.65,sy-6.41,sx+5.1,sy+6.41))
    elif r_.startswith("SW"): fr.append((x-2.6,y-4.1,x+2.6,y+4.1))
PZ=(X0-30,Y0-30,X0-29,Y0-29)                                                    # no PGND pour (outside the board)
# decoupling: (cap, rail, IC, IC pin); only those whose parts are on this board
NETV={f.GetReference():f.GetValue() for f in FP.values()}
def capnets(r): return {base(q.GetNetname()) for q in FP[r].Pads()}
def ic_pin(u,net): return [q.GetNumber() for q in FP[u].Pads() if base(q.GetNetname())==net] if u in FP else []
DEC=[]
caps=[r for r in FP if r.startswith("C")]
for u in sorted(r for r in FP if r.startswith("U")):
    for rail in("V+","V-","VL"):
        for pn in ic_pin(u,rail):
            ux,uy=P_([q for q in FP[u].Pads() if q.GetNumber()==pn][0].GetPosition())
            cand=[c for c in caps if NETV[c] in("100n","1u") and rail in capnets(c) and capnets(c)&{"AGND","LGND"}]
            if not cand: continue
            c=min(cand,key=lambda c:math.dist((ux,uy),P_(FP[c].GetPosition())))
            if math.dist((ux,uy),P_(FP[c].GetPosition()))<12: DEC.append((c,rail,u,pn))
for c in caps:                                                                   # F7 10u: its V- end at the TL074H's V- pin
    if NETV[c]=="10u" and "V-" in capnets(c):
        us=[u for u in FP if NETV.get(u,"").startswith("TL074") and ic_pin(u,"V-")]
        if us: DEC.append((c,"V-",us[0],ic_pin(us[0],"V-")[0]))
for d_ in [r for r in FP if NETV[r]=="B5819W" and capnets(r)=={"VL","V+"}]:     # VL clamp diode beside the 78L05
    us=[u for u in FP if ic_pin(u,"VL") and NETV[u].startswith("78L05")]
    if us: DEC.append((d_,"VL",us[0],ic_pin(us[0],"VL")[0]))
used=set(); DEC=[d for d in DEC if not (d[0],d[1]) in used and not used.add((d[0],d[1]))]
print("decoupling links:",[(c,u,pn) for c,_,u,pn in DEC])
LT=[]; anchor={}
for cr,nn_,u,pn_ in DEC:
    cp=[q.GetNumber() for q in FP[cr].Pads() if base(q.GetNetname())==nn_][0]; ni_=idx[gn(nn_)]
    if (u,pn_) not in anchor: anchor[(u,pn_)]=pi[(cr,cp)]; LT.append((ni_,pi[(u,pn_)],pi[(cr,cp)]))
    else: LT.append((ni_,pi[(cr,cp)],pi[(u,pn_)]))
assert len({t[1] for t in LT})==len(LT),"a pad is late twice"
o=[f"{X0} {Y0} {X1} {Y1}",str(len(kz))]+[f"{x:.3f} {y:.3f} {r:.3f}" for x,y,r in kz]+[str(len(N))]
o+= [f"{int(base(n) in WIDE)} 0 {2 if n.startswith('unconnected-') or not n else 1 if base(n)=='AGND' else 0} 0" for n in N]
o+= [str(len(pads))]+[f"{n} {x:.4f} {y:.4f} {w:.4f} {h:.4f} {r} {f}" for n,x,y,w,h,r,f in pads]
o+= [str(len(fr))]+[" ".join(f"{v:.3f}" for v in q) for q in fr]+[" ".join(map(str,PZ))]
o+= ["1.0","0","0","0.8",str(len(LT))]+[" ".join(map(str,t)) for t in LT]+["0","6"]
def add_route(path):
    for ln in path.read_text().splitlines():
        q=ln.split(); ni=nets[N[int(q[1])]]
        if q[0]=="V":
            v=pcbnew.PCB_VIA(b); v.SetPosition(V(float(q[2]),float(q[3]))); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(ni); b.Add(v)
        else:
            k=pcbnew.PCB_TRACK(b); k.SetStart(V(float(q[3]),float(q[4]))); k.SetEnd(V(float(q[5]),float(q[6]))); k.SetLayer(LY[int(q[2])]); k.SetWidth(mm(float(q[7]))); k.SetNet(ni); b.Add(k)
def pour(net,layer,poly,prio):
    z=pcbnew.ZONE(b); z.SetNet(nets[net]); z.SetLayer(layer); z.SetAssignedPriority(prio); z.SetLocalClearance(mm(.25)); z.SetMinThickness(mm(.25)); z.SetThermalReliefGap(mm(.3)); z.SetThermalReliefSpokeWidth(mm(.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetZoneName(f"{base(net)}_{'F' if layer==pcbnew.F_Cu else 'B'}")
    ol=z.Outline(); ol.NewOutline()
    for x,y in poly: q=V(x,y); ol.Append(q.x,q.y)
    b.Add(z)
def hole_keepout():
    """rule area round the card's M3 hole, both copper layers: no pour, track or via (review C-02)"""
    hx,hy=P_(FP["H1"].GetPosition()); z=pcbnew.ZONE(b); z.SetIsRuleArea(True)
    ls=pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    (z.SetDoNotAllowZoneFills if hasattr(z,"SetDoNotAllowZoneFills") else z.SetDoNotAllowCopperPour)(True); z.SetZoneName("M3 hole keep-out")
    ol=z.Outline(); ol.NewOutline()
    for i in range(32): q=V(hx+HOLE_KEEP*math.cos(i*math.pi/16)/math.cos(math.pi/32),hy+HOLE_KEEP*math.sin(i*math.pi/16)/math.cos(math.pi/32)); ol.Append(q.x,q.y)
    b.Add(z)
def fill(): b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
AG=gn("AGND"); ag_i=idx[AG]
def stitch():
    ag=[z for z in b.Zones() if z.GetNetname()==AG]
    isl=[]
    for z in ag:
        L=z.GetLayer(); fl=z.GetFilledPolysList(L)
        for i in range(fl.OutlineCount()): isl.append((L,fl,i))
    par=list(range(len(isl)))
    def f_(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    def inside(k,pt): L,fl,i=isl[k]; return fl.Outline(i).PointInside(pt) and not any(fl.Hole(i,h).PointInside(pt) for h in range(fl.HoleCount(i)))
    joins=[t.GetPosition() for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and t.GetNetname()==AG]
    joins+= [q.GetPosition() for f in FP.values() for q in f.Pads() if q.GetNetname()==AG and q.GetAttribute()==PTH]
    for pt in joins:
        ks=[k for k in range(len(isl)) if inside(k,pt)]
        for k in ks[1:]: par[f_(k)]=f_(ks[0])
    for f in FP.values():
        for q in f.Pads():
            if q.GetNetname()!=AG or q.GetAttribute()==PTH: continue
            L=pcbnew.B_Cu if q.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu
            ks=[k for k in range(len(isl)) if isl[k][0]==L and isl[k][1].Outline(isl[k][2]).PointInside(q.GetPosition())]
            for k in ks[1:]: par[f_(k)]=f_(ks[0])
    added=0
    vp=[P_(t.GetPosition()) for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T]
    hp=[(*P_(q.GetPosition()),T(q.GetDrillSize().x)/2) for f in FP.values() for q in f.Pads() if q.GetDrillSize().x>0]
    for yy in [Y0+1+.5*j for j in range(int((Y1-Y0-2)/.5))]:
        for xx in [X0+1+.5*i for i in range(int((X1-X0-2)/.5))]:
            if any(abs(xx-p[0])<.9 and abs(yy-p[1])<.9 for p in vp): continue
            if any(math.hypot(xx-x,yy-y)<r+.15+.25+.05 for x,y,r in hp): continue      # hole to hole
            if any(q[0]-.6<xx<q[2]+.6 and q[1]-.6<yy<q[3]+.6 for q in fr): continue           # never under a pot / toggle body or in a jack keep-out
            c=V(xx,yy); ring=[V(xx+.32*math.cos(a*math.pi/4),yy+.32*math.sin(a*math.pi/4)) for a in range(8)]+[c]
            ks=[k for k in range(len(isl)) if all(inside(k,q) for q in ring)]
            fs=[k for k in ks if isl[k][0]==pcbnew.F_Cu]; bs=[k for k in ks if isl[k][0]==pcbnew.B_Cu]
            if fs and bs and f_(fs[0])!=f_(bs[0]):
                v=pcbnew.PCB_VIA(b); v.SetPosition(c); v.SetWidth(mm(.6)); v.SetDrill(mm(.3)); v.SetNet(nets[AG]); b.Add(v); par[f_(fs[0])]=f_(bs[0]); added+=1; vp.append((xx,yy))
    return added,len({f_(k) for k in range(len(isl))})
def clusters():
    b.BuildConnectivity(); cn=b.GetConnectivity(); code=nets[AG].GetNetCode()
    its=[t_ for t_ in b.GetTracks() if t_.GetNetCode()==code]+[q for f in FP.values() for q in f.Pads() if q.GetNetCode()==code]
    key=lambda i:i.m_Uuid.AsString(); byk={key(i):i for i in its}; cl={}; out=[]
    for i in its:
        if key(i) in cl: continue
        k=len(out); out.append([])
        for x in [i]+list(cn.GetConnectedItems(i)):
            kk=key(x)
            if kk in byk and kk not in cl: cl[kk]=k; out[k].append(byk[kk])
    return out
def pts(i):
    if i.Type()==pcbnew.PCB_VIA_T: return [(*P_(i.GetPosition()),1)]
    if i.Type()==pcbnew.PCB_PAD_T:
        f_=1 if i.GetAttribute()==PTH else 0 if i.IsOnLayer(pcbnew.B_Cu) else 2
        return [(*P_(i.GetBoundingBox().Centre()),f_)]
    f_=0 if i.GetLayer()==pcbnew.B_Cu else 2; return [(*P_(i.GetStart()),f_),(*P_(i.GetEnd()),f_)]
def segd(a,b_,c,d):
    def pd(p,a,b_):
        ax,ay=b_[0]-a[0],b_[1]-a[1]; L2=ax*ax+ay*ay; u=0 if L2==0 else max(0,min(1,((p[0]-a[0])*ax+(p[1]-a[1])*ay)/L2)); return math.dist(p,(a[0]+u*ax,a[1]+u*ay))
    return min(pd(a,c,d),pd(b_,c,d),pd(c,a,b_),pd(d,a,b_))
def T_(t_):
    s_,e_=t_.GetStart(),t_.GetEnd(); v_=t_.Type()==pcbnew.PCB_VIA_T
    return (t_.GetNetname(),-1 if v_ else 0 if t_.GetLayer()==pcbnew.F_Cu else 1,*P_(s_),*P_(e_),T(t_.GetWidth(pcbnew.F_Cu)) if v_ else T(t_.GetWidth()))
def mk(n_,L,x1,y1,x2,y2,w):
    if L<0: v=pcbnew.PCB_VIA(b); v.SetPosition(V(x1,y1)); v.SetWidth(mm(w)); v.SetDrill(mm(.3)); v.SetNet(nets[n_]); b.Add(v)
    else: k=pcbnew.PCB_TRACK(b); k.SetStart(V(x1,y1)); k.SetEnd(V(x2,y2)); k.SetLayer(LY[L]); k.SetWidth(mm(w)); k.SetNet(nets[n_]); b.Add(k)
NORIP={AG}
def repair(pairs,rip,it_="60"):
    """reroute the nets in rip (+ links in pairs) with every other copper fixed; True if all routed clean (then added)"""
    gone=[T_(t_) for t_ in b.GetTracks() if t_.GetNetname() in rip]
    for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
    fx=[f"{idx[q[0]]} {q[1]} {q[2]:.3f} {q[3]:.3f} {q[4]:.3f} {q[5]:.3f} {q[6]:.3f}" for q in map(T_,b.GetTracks()) if q[0] in idx]
    (tmp/"rin.txt").write_text("\n".join(o+[str(len(fx))]+fx+[str(len(pairs))]+[" ".join(f"{v:.3f}" if isinstance(v,float) else str(v) for v in p) for p in pairs]+[str(len(rip))]+[str(idx[n_]) for n_ in sorted(rip)]))
    r_=subprocess.run([str(exe),str(tmp/"rin.txt"),str(tmp/"rout.txt")],text=True,capture_output=True,env={**os.environ,"STRICTF":"1","ITER":it_})
    msg=[l for l in r_.stderr.splitlines() if l.startswith("repair:")]
    m=re.search(r"repair: (\d+) of (\d+) nets routed .* clashing after clean-up (\d+)",msg[-1] if msg else "")
    if m and m.group(1)==m.group(2) and m.group(3)=="0": add_route(tmp/"rout.txt"); return True,gone,msg[-1]
    for q in gone: mk(*q)
    return False,gone,(msg[-1] if msg else r_.stderr[-300:])
def near_nets(pairs,rad,hold=()):
    rip=set()
    for t_ in b.GetTracks():
        n_=t_.GetNetname()
        if n_ in NORIP or n_ not in idx or n_ in hold: continue
        q=T_(t_)
        if any(segd(q[2:4],q[4:6],p[1:3],p[4:6])<rad for p in pairs): rip.add(n_)
    return rip
# ---- route, pour, stitch; stranded AGND clusters become extra links for the next full route ----
EXTRA=[]
for att in range(3):
    if att:
        for t_ in list(b.GetTracks()): b.Remove(t_)
        for z in list(b.Zones()): b.Remove(z)
    (tmp/"in.txt").write_text("\n".join(o+["0",str(len(EXTRA))]+EXTRA))
    r_=subprocess.run([str(exe),str(tmp/"in.txt"),str(tmp/"out.txt")],text=True,capture_output=True,env={**os.environ,"STRICTF":"1","ITER":ARG.get("iter","200")})
    print("\n".join(l for l in r_.stderr.splitlines() if not l.startswith("it ") or l.startswith("it 0 "))[-800:])
    add_route(tmp/"out.txt")
    e=.55
    for l in LY: pour(AG,l,[(X0+e,Y0+e),(X1-e,Y0+e),(X1-e,Y1-e),(X0+e,Y1-e)],0)
    if KIND=="card" and not any(z.GetIsRuleArea() for z in b.Zones()): hole_keepout()
    fill()
    for _ in range(3):
        a_,r2=stitch(); print(f"AGND island vias added {a_}, pieces left unjoined {r2-1}")
        if not a_: break
        fill()
    cs=sorted(clusters(),key=len,reverse=True); print(f"route attempt {att+1}: {len(cs)-1} stranded AGND clusters, {len(EXTRA)} extra links")
    if len(cs)<2: break
    anchors=[pts(q)[0] for q in cs[0] if q.Type()==pcbnew.PCB_PAD_T and q.GetAttribute()==PTH] or [p for q in cs[0] for p in pts(q)]
    for c_ in cs[1:]:
        src=[pts(q)[0] for q in c_ if q.Type()==pcbnew.PCB_PAD_T] or [p_ for q in c_ for p_ in pts(q)]
        _,a,m_=min((math.dist(a[:2],m_[:2]),a,m_) for a in src for m_ in anchors)
        e_=f"{ag_i} {a[0]:.3f} {a[1]:.3f} {a[2]} {m_[0]:.3f} {m_[1]:.3f} {m_[2]}"
        if e_ not in EXTRA: EXTRA.append(e_)
board_save()
# ---- stranded AGND clusters: a link each to the main cluster by local rip-up ----
tried=set()
for rnd in range(80):
    cs=sorted(clusters(),key=len,reverse=True)
    if len(cs)<2: break
    main=[p for i in cs[0] for p in pts(i)]; cand=[]
    for c_ in cs[1:]:
        near=sorted((min((math.dist(a[:2],m_[:2]),a,m_) for m_ in main) for i in c_ for a in pts(i)),key=lambda q:q[0])
        took=[]
        for d_,a,m_ in near:
            if len(took)<6 and all(math.dist(a[:2],t_[:2])>=3 for t_ in took): took.append(a); cand.append((d_,(ag_i,*a,*m_)))
    todo_=[(rad,pr) for rad in (1.0,2.0,3.5,5.0) for _,pr in sorted(cand) if (round(pr[1],1),round(pr[2],1),rad) not in tried]
    if not todo_: break
    rad,pr=todo_[0]; tried.add((round(pr[1],1),round(pr[2],1),rad))
    ok,_,msg=repair([pr],near_nets([pr],rad)); print(f"  AGND link {rad} mm at ({pr[1]:.1f},{pr[2]:.1f}):",msg)
    fill()
    for _ in range(2):
        a_,_=stitch()
        if not a_: break
        fill()
print("AGND clusters left:",len(clusters())); board_save()
# ---- DRC clean-up (as gen_pcb.py) ----
BADV={"tracks_crossing","clearance","shorting_items","track_dangling","hole_to_hole","unconnected_items","items_not_allowed"}
def drc():
    with tempfile.TemporaryDirectory() as d:
        f=pathlib.Path(d)/"d.json"; subprocess.run([CLI,"pcb","drc","--format","json","-o",str(f),str(PCB)],check=True,capture_output=True)
        return json.loads(f.read_text())
def drc_bad(): j=drc(); return [v for v in j["violations"] if v["type"] in BADV]+[v for v in j.get("unconnected_items",[])]
seen=set(); stuck=set(); at_=lambda v:(round(v["items"][0]["pos"]["x"]-OFF[0],1),round(v["items"][0]["pos"]["y"]-OFF[1],1))
for rnd in range(40):
    bad_=drc_bad(); todo_=[v for v in bad_ if at_(v) not in stuck]
    if not todo_: break
    tu={t_.m_Uuid.AsString():t_ for t_ in b.GetTracks()}; v=todo_[0]
    if v["type"]=="track_dangling":
        for i in v["items"]:
            if i["uuid"] in tu: b.Remove(tu[i["uuid"]])
        print("  removed a dangling stub at",at_(v)); board_save(); continue
    if v["type"]=="hole_to_hole":
        vv=[tu[i["uuid"]] for i in v["items"] if i["uuid"] in tu and tu[i["uuid"]].Type()==pcbnew.PCB_VIA_T]
        if len(vv)==2 and vv[0].GetNetname()==vv[1].GetNetname():
            a_,d_=vv[0].GetPosition(),vv[1].GetPosition(); n_=vv[1].GetNetname(); b.Remove(vv[1])
            for L in LY: k=pcbnew.PCB_TRACK(b); k.SetStart(d_); k.SetEnd(a_); k.SetLayer(L); k.SetWidth(mm(.25)); k.SetNet(nets[n_]); b.Add(k)
            fill(); board_save(); print("  merged two vias at",at_(v)); continue
        if len(vv)>=1 and vv[0].GetNetname()==AG: b.Remove(vv[0]); fill(); board_save(); print("  removed a stitching via at",at_(v)); continue
    px,py=at_(v)
    own_l=sorted({tu[i["uuid"]].GetNetname() for i in v["items"] if i["uuid"] in tu}-NORIP)
    if v["type"]=="unconnected_items":
        own_l=sorted({n_ for n_ in nets if any(n_ and n_.lstrip("/") in i.get("description","") for i in v["items"])}-NORIP)
    done_=False
    for rad,it_,hold in [(r_,i_,None) for i_ in ("60","150") for r_ in (1.0,2.0,3.5,5.0)]+([(r_,"150",h_) for h_ in own_l for r_ in (2.0,3.5,5.0)] if len(own_l)>1 else []):
        if (px,py,rad,it_,hold) in seen: continue
        seen.add((px,py,rad,it_,hold))
        rip=set(n_ for n_ in own_l if n_!=hold and n_ in idx)|near_nets([(0,px,py,0,px,py,0)],rad,(hold,) if hold else ())
        if not rip: break
        n0=len(bad_)
        ok,gone,msg=repair([],rip,it_); print(f"  {v['type']} at ({px},{py}): {rad} mm{', '+base(hold)+' held' if hold else ''}, {len(rip)} nets;",msg)
        if ok:
            fill(); board_save()
            if len(drc_bad())<n0: done_=True; break
            for t_ in [t_ for t_ in b.GetTracks() if t_.GetNetname() in rip]: b.Remove(t_)
            for q in gone: mk(*q)
            fill(); board_save()
    if not done_: print("  could not clear",v["type"],"at",(px,py)); stuck.add((px,py))
fill()
for _ in range(3):
    a_,_=stitch()
    if not a_: break
    fill()
board_save()
# starved thermals: turn the spokes 45 deg, then make the pad solid (as gen_pcb.py)
fixes=[]
for k in range(3):
    st=[i["uuid"] for v in drc()["violations"] if v["type"]=="starved_thermal" for i in v["items"] if "pad" in i["description"].lower()]
    pu={q.m_Uuid.AsString():(r_,q) for r_,fp in FP.items() for q in fp.Pads()}; st=[pu[u] for u in st if u in pu]
    if not st: break
    for r_,q in st:
        if k==0: q.SetThermalSpokeAngleDegrees(0 if abs(q.GetThermalSpokeAngleDegrees()-45)<1 else 45)
        else: q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        fixes.append((r_,q.GetNumber()))
    fill(); board_save()
print("thermal fixes:",fixes or "none")
# reviewed DRC exclusions, and nothing else (both user, 2026-12-10):
#  - a standoff hole under the edge of a front part (no spot clears every front part for all four cards; the pin stays inside
#    the board and the ring is on the back only)
#  - a front jack's pin inside the margin of a card socket's courtyard (the cards' top row aligned and one socket part: no
#    spot avoids it; gen_place_card.py keeps pads and socket body >= 0.5 mm from the solder joint, the pin <= 0.6 mm in)
XOK=lambda v:v["type"]=="pth_inside_courtyard" and (re.fullmatch(r"PTH pad 1 \[<no net>\] of H\d",v["items"][0]["description"])
    or (re.fullmatch(r"PTH pad \w+ \[.*\] of J([1-9]|1[0-35-8])",v["items"][0]["description"]) and re.fullmatch(r"Footprint J(19|2[0-6])",v["items"][1]["description"])))
pro=PCB.with_suffix(".kicad_pro"); d_=json.loads(pro.read_text()); ex=d_["board"]["design_settings"].setdefault("drc_exclusions",[])
key_=lambda e_:e_[0] if isinstance(e_,list) else e_                   # KiCad 10 stores [key, comment]
ex[:]=[e_ for e_ in ex if not key_(e_).startswith("pth_inside_courtyard|")]
for v in drc()["violations"]:
    if XOK(v):
        it=v["items"]; ex.append(["pth_inside_courtyard|%d|%d|%s|%s"%(round(it[0]["pos"]["x"]*1e6),round(it[0]["pos"]["y"]*1e6),it[0]["uuid"],it[1]["uuid"]),""]); print("  DRC exclusion:",v["items"][0]["description"],"under",v["items"][1]["description"])
pro.write_text(json.dumps(d_,indent=2)+"\n")
j=drc(); cnt={}
for v in j["violations"]: cnt[v["type"]]=cnt.get(v["type"],0)+1
tl=sum(T(t_.GetLength()) for t_ in b.GetTracks() if t_.Type()!=pcbnew.PCB_VIA_T); nv=sum(t_.Type()==pcbnew.PCB_VIA_T for t_ in b.GetTracks())
tb=b.GetTitleBlock(); tb.SetRevision("0.2"); board_save()
print(f"done: {tl:.0f} mm of track, {nv} vias; AGND clusters {len(clusters())}; unconnected {len(j.get('unconnected_items',[]))}; DRC {cnt or 'clean'}")
print("wrote",PCB)
subprocess.run([sys.executable,str(ROOT/"tools/gen_silk.py"),str(PCB),f"title=292 QUAD LOPASS GATE  {KIND.upper()}","rev=rev 0.2"],check=True)   # references beside the parts, title
