"""Silkscreen of kicad/292.kicad_pcb: every reference BESIDE its part (never on it), clear of pads, footprint silk,
via holes, the other parts and the other texts; test-point net names, trimmer names, power polarity, title block.
Only silk texts change: placement and copper are left alone. Refuses a hand-edited board (as gen_pcb.py).
Run with KiCad's python3:  gen_silk.py [board] [title=...] [rev=...]      (gen_pcb.py runs it as its last step)"""
import hashlib, math, pathlib, sys
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]
PCB=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"kicad/292.kicad_pcb"; STAMP=PCB.parent/f".{PCB.stem}_pcb.sha256"
if not STAMP.exists() or STAMP.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest():
    sys.exit(f"{PCB.name} was edited by hand (or has no stamp): not touching it")
REV="rev 0.1"; TITLE="292 QUAD LOPASS GATE"
_A=dict(a.split("=",1) for a in sys.argv[2:] if "=" in a)
if "title" in _A: TITLE=_A["title"]                                    # card version: "292 QUAD LOPASS GATE  CONTROL" / "... CARD x4"
if "rev" in _A: REV=_A["rev"]; BODY="2026-12  recreation of the Buchla 292C\n(c) 2026 Wayne Chen  CERN-OHL-S-2.0"
A=dict(a.split("=") for a in sys.argv[2:] if "=" in a); SZ=.8; WREF=float(A.get("w",.6)); BM=float(A.get("body",.25)); LIM=float(A.get("lim",4.5))   # height: KiCad's default minimum; references are narrow so they fit beside the parts
mm=pcbnew.FromMM; T=pcbnew.ToMM; F_,B_=pcbnew.F_SilkS,pcbnew.B_SilkS
b=pcbnew.LoadBoard(str(PCB)); FP={f.GetReference():f for f in b.GetFootprints()}
def R(bb,m=0): return [T(bb.GetLeft())-m,T(bb.GetTop())-m,T(bb.GetRight())+m,T(bb.GetBottom())+m]
hit=lambda a,c:a[0]<c[2] and c[0]<a[2] and a[1]<c[3] and c[1]<a[3]
gone=[t for t in b.GetDrawings() if isinstance(t,pcbnew.PCB_TEXT) and t.GetLayer() in(F_,B_)]   # texts of an earlier run (kept referenced: pcbnew breaks if they are collected)
for t in gone: b.Remove(t)
E=R(b.GetBoardEdgesBoundingBox(),-.6)
hard={F_:[],B_:[]}; soft={F_:[],B_:[]}; crt={F_:{},B_:{}}     # hard: never under a text. soft: via holes, avoided when there is room
for r,fp in FP.items():
    l=B_ if fp.IsFlipped() else F_; crt[l][r]=R(fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox(),-BM)   # the part itself: KiCad courtyards stand 0.25 mm off the body and pads
    for p in fp.Pads():
        for s,cu in((F_,pcbnew.F_Cu),(B_,pcbnew.B_Cu)):
            if p.IsOnLayer(cu) or p.GetDrillSize().x: hard[s].append(R(p.GetBoundingBox(),.2))
    for g in fp.GraphicalItems():
        if g.GetLayer() in hard and isinstance(g,pcbnew.PCB_SHAPE):
            bb=R(g.GetBoundingBox(),.1)
            if g.GetShape() in(pcbnew.SHAPE_T_RECT,pcbnew.SHAPE_T_CIRCLE):          # outline: its four edges, not the inside
                w=.25; hard[g.GetLayer()]+= [[bb[0],bb[1],bb[2],bb[1]+w],[bb[0],bb[3]-w,bb[2],bb[3]],[bb[0],bb[1],bb[0]+w,bb[3]],[bb[2]-w,bb[1],bb[2],bb[3]]]
            else: hard[g.GetLayer()].append(bb)
for v in b.GetTracks():
    if v.Type()==pcbnew.PCB_VIA_T:
        p=v.GetPosition(); d=T(v.GetDrill())/2+.1
        for s in(F_,B_): soft[s].append([T(p.x)-d,T(p.y)-d,T(p.x)+d,T(p.y)+d])
def style(t,size,w=None):
    t.SetTextSize(pcbnew.VECTOR2I(mm(w or size),mm(size))); t.SetTextThickness(mm(.12))
def spot(t,l,own,lim,bodies=True,vias=True):
    """nearest place around the box `own` where the text clears everything; the text never lies on `own` itself.
    bodies: also off every other part of that side (stays readable after assembly)"""
    c=pcbnew.VECTOR2I(mm((own[0]+own[2])/2),mm((own[1]+own[3])/2)); best=None; n=int((max(own[2]-own[0],own[3]-own[1])/2+lim)/.25)+2
    near=lambda L:[q for q in L if q[2]>own[0]-lim-6 and q[0]<own[2]+lim+6 and q[3]>own[1]-lim-6 and q[1]<own[3]+lim+6]
    obs=near(hard[l])+(near(soft[l]) if vias else [])+(near(crt[l].values()) if bodies else [own])
    for ang in(0,90):
        t.SetTextAngle(pcbnew.EDA_ANGLE(ang,pcbnew.DEGREES_T)); t.SetPosition(c); t0=R(t.GetBoundingBox())
        for i in range(-n,n+1):
            for j in range(-n,n+1):
                dx,dy=i*.25,j*.25; q=[t0[0]+dx,t0[1]+dy,t0[2]+dx,t0[3]+dy]
                gap=math.hypot(max(0,q[0]-own[2],own[0]-q[2]),max(0,q[1]-own[3],own[1]-q[3]))      # text to its part
                if gap>lim or hit(q,own): continue
                d=gap+.02*math.hypot(dx,dy)+(.3 if ang else 0)
                if best and d>=best[0]: continue
                if q[0]<E[0] or q[1]<E[1] or q[2]>E[2] or q[3]>E[3] or any(hit(q,o) for o in obs): continue
                best=(d,ang,dx,dy,gap)
    if not best: return None
    t.SetTextAngle(pcbnew.EDA_ANGLE(best[1],pcbnew.DEGREES_T)); t.SetPosition(pcbnew.VECTOR2I(c.x+mm(best[2]),c.y+mm(best[3])))
    hard[l].append(R(t.GetBoundingBox(),.08)); return best[4]
def text(s,l,size=SZ):
    t=pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(l); t.SetMirrored(l==B_); style(t,size); b.Add(t); return t
def padbox(ref,net):
    q=[R(p.GetBoundingBox()) for p in FP[ref].Pads() if p.GetNetname().lstrip("/")==net]
    return [min(a[0] for a in q),min(a[1] for a in q),max(a[2] for a in q),max(a[3] for a in q)]
notes=[]
# ---- power polarity at the header: the two end pairs, named where the cable's stripe goes ----
for net,alts in(("-12V",("-12V RED STRIPE","-12V RED","-12V")),("+12V",("+12V",))) if "J14" in FP else ():   # the board with the power header
    for s in alts:
        t=text(s,B_,.9)
        if spot(t,B_,padbox("J14",net),10.0,vias=False) is not None: break
        b.Remove(t); gone.append(t)
    else: notes.append(f"no room for '{net}'")
# ---- what each test point and trimmer is ----
for r in sorted(FP,key=lambda r:(r[:2],int("".join(c for c in r if c.isdigit())))):
    if not(r.startswith("TP") or FP[r].GetValue().endswith("trim")): continue
    fp=FP[r]; l=B_ if fp.IsFlipped() else F_
    s=fp.Pads()[0].GetNetname().lstrip("/") if r.startswith("TP") else "TRIM "+[p.GetNetname().lstrip("/") for p in fp.Pads() if p.GetNetname().lstrip("/").startswith("X_")][0][-1]
    t=text(s,l)
    for lim,bodies in((2.0,True),(4.0,True),(2.0,False)):
        if spot(t,l,crt[l][r],lim,bodies,vias=False) is not None: break
    else: b.Remove(t); gone.append(t); notes.append(f"no room for the name of {r}")
# ---- references. Every place a label could go is listed first; then the part with the fewest places left is
#      labelled next, so a part with room to spare does not take the only spot of its neighbour ----
cand={}; tx={}
def dist(q,o): return math.hypot(max(0,q[0]-o[2],o[0]-q[2]),max(0,q[1]-o[3],o[1]-q[3]))
for r,fp in FP.items():
    l=B_ if fp.IsFlipped() else F_; t=fp.Reference(); t.SetLayer(l); t.SetVisible(True); t.SetKeepUpright(True); fp.Value().SetVisible(False); style(t,SZ,WREF)
    own=crt[l][r]; c=pcbnew.VECTOR2I(mm((own[0]+own[2])/2),mm((own[1]+own[3])/2)); n=int((max(own[2]-own[0],own[3]-own[1])/2+LIM)/.25)+2; tx[r]=(t,l,c,own)
    near=lambda L:[q for q in L if q[2]>own[0]-LIM-6 and q[0]<own[2]+LIM+6 and q[3]>own[1]-LIM-6 and q[1]<own[3]+LIM+6]
    obs=near(hard[l])+near(crt[l].values()); vs=near(soft[l]); oth=[o for k,o in crt[l].items() if k!=r and dist(o,own)<LIM+4]; L=[]
    for ang in(0,90):
        t.SetTextAngle(pcbnew.EDA_ANGLE(ang,pcbnew.DEGREES_T)); t.SetPosition(c); t0=R(t.GetBoundingBox(),.08)
        for i in range(-n,n+1):
            for j in range(-n,n+1):
                dx,dy=i*.25,j*.25; q=[t0[0]+dx,t0[1]+dy,t0[2]+dx,t0[3]+dy]; gap=dist(q,own)
                if gap>LIM or q[0]<E[0] or q[1]<E[1] or q[2]>E[2] or q[3]>E[3] or any(hit(q,o) for o in obs): continue
                d=gap+.02*math.hypot(dx,dy)+(.3 if ang else 0)+(.4 if any(hit(q,o) for o in vs) else 0)
                d+=.6*sum(1 for o in oth if dist(q,o)<gap-.05)                  # another part is nearer to the text than its own: misleading
                L.append((d,gap,ang,dx,dy,q))
    cand[r]=sorted(L)
cand0={r:list(L) for r,L in cand.items()}; placed={}; todo=set(FP); left=[]
def setat(r,u):
    t,l,c,own=tx[r]; t.SetTextAngle(pcbnew.EDA_ANGLE(u[2],pcbnew.DEGREES_T)); t.SetPosition(pcbnew.VECTOR2I(c.x+mm(u[3]),c.y+mm(u[4]))); placed[r]=u
while todo:
    r=min(todo,key=lambda r:(sum(1 for q in cand[r] if q[0]<1.2),len(cand[r]),r)); todo.discard(r)
    if not cand[r]: left.append(r); continue
    setat(r,cand[r][0]); q=cand[r][0][5]
    for k in todo:
        if tx[k][1]==tx[r][1] and dist(tx[k][3],q)<LIM+3: cand[k]=[u for u in cand[k] if not hit(u[5],q)]
# a part left without a place: move one or two neighbours' labels to another of their places to make room
def clash(r,u): return [k for k,v in placed.items() if k!=r and tx[k][1]==tx[r][1] and hit(u[5],v[5])]
def relocate(k,chain,frozen):
    """put the (unplaced) label k at a free place of its own; with chain>0 it may push one more label along"""
    v=next((v for v in cand0[k] if not clash(k,v)),None)
    if v is not None: placed[k]=v; return True
    if chain<=0: return False
    for v in cand0[k][:200]:
        ks=clash(k,v)
        if len(ks)!=1 or ks[0] in frozen: continue
        m=ks[0]; old=placed.pop(m); placed[k]=v
        if relocate(m,chain-1,frozen|{k}): return True
        placed.pop(k); placed[m]=old
    return False
far_=lambda g:max(0,g-1.5)**2                                         # how bad a label's distance from its part is
def make_room(r,depth=2,chain=0,was=None):
    """put r at one of its places, moving up to `depth` labels out of the way.
    was: r's present distance; then the move must leave the labels nearer their parts overall"""
    snap=dict(placed)
    for u in cand0[r][:400]:
        ks=clash(r,u)
        if len(ks)>depth: continue
        for k in ks: placed.pop(k)
        placed[r]=u
        if all(relocate(k,chain,{r,*ks}) for k in ks):
            moved=[k for k,v in placed.items() if snap.get(k) is not v]
            if was is None or sum(far_(placed[k][1]) for k in moved)<far_(was)+sum(far_(snap[k][1]) for k in moved if k in snap)-.05:
                for k in moved: setat(k,placed[k])
                return True
        placed.clear(); placed.update(snap)
    return False
left=[r for r in left if not make_room(r)]
left=[r for r in left if not make_room(r,chain=1)]                    # still none: a neighbour that moves may push one more along
for _ in range(3):                                                    # a label that ended far from its part: bring it nearer,
    for r in sorted(placed,key=lambda r:-placed[r][1]):               #   when that leaves the labels nearer their parts overall
        if placed[r][1]>1.5:
            old=placed.pop(r); cut=cand0[r]; cand0[r]=[u for u in cut if u[1]<old[1]-.4]
            if not make_room(r,2,chain=1,was=old[1]): setat(r,old)
            cand0[r]=cut
for r,u in placed.items(): hard[tx[r][1]].append(u[5])
far={r:round(u[1],1) for r,u in placed.items() if u[1]>2.0}; miss=[]
for r in left:                                                        # no place within LIM: look further out, never on a part
    t,l,c,own=tx[r]; g=spot(t,l,own,6.0,vias=False)
    if g is None: t.SetVisible(False); miss.append(r)
    elif g>2.0: far[r]=round(g,1)
# ---- title block: two texts, each at the free place nearest the bottom centre; back first, else the front ----
def block(s,size,th,home,l):
    t=text(s,l,size); t.SetTextThickness(mm(th)); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    t.SetPosition(pcbnew.VECTOR2I(0,0)); t0=R(t.GetBoundingBox(),.3); obs=hard[l]+list(crt[l].values()); best=None
    for i in range(int((E[2]-E[0])*2)):
        for j in range(int((E[3]-E[1])*2)):
            x,y=E[0]+i*.5,E[1]+j*.5; d=math.hypot(x-home[0],y-home[1]); u=[t0[0]+x,t0[1]+y,t0[2]+x,t0[3]+y]
            if (best is None or d<best[0]) and u[0]>E[0] and u[1]>E[1] and u[2]<E[2] and u[3]<E[3] and not any(hit(u,o) for o in obs): best=(d,x,y,u)
    if not best: b.Remove(t); gone.append(t); return None
    t.SetPosition(pcbnew.VECTOR2I(mm(best[1]),mm(best[2]))); hard[l].append(best[3]); return best[1],best[2]
home=((E[0]+E[2])/2,E[3]-6)
for s_,size,th in((TITLE+"  "+REV,1.0,.16),(BODY,.8,.12)):
    for l in(B_,F_):
        at=block(s_,size,th,home,l)
        if at: home=(at[0],at[1]+3); print(f"  '{s_.splitlines()[0]}' on the {'back' if l==B_ else 'front'} at ({at[0]-50:.1f}, {at[1]-30:.1f})"); break
    else: notes.append(f"no room for '{s_.splitlines()[0]}'")
PRO=PCB.with_suffix('.kicad_pro'); pro=PRO.read_bytes() if PRO.exists() else None
pcbnew.SaveBoard(str(PCB),b)
if pro is not None: PRO.write_bytes(pro)            # SaveBoard rewrites the project file: keep the one gen_pcb.py wrote
STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
print(f"silk: {len(FP)-len(miss)} of {len(FP)} references beside their part")
print("  more than 2 mm from its part (mm):",dict(sorted(far.items(),key=lambda a:-a[1])) or "none")
print("  no room, reference hidden:",miss or "none"); print("  notes:",notes or "none")
