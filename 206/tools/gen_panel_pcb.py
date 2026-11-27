"""Build kicad/206-panel.kicad_pcb (beside the main board, own .kicad_pro): the 206 faceplate made as a PCB (2.0 mm FR4, no copper).
Geometry and lettering come from tools/gen_panel.py (run it first: it writes panel/206_panel_ink.json).
Ink -> F.Silkscreen (filled glyph outlines + rules), holes and fader slots -> Edge.Cuts, a small fab note on B.Silkscreen.
Run with KiCad's own python3. Coordinates are panel mm seen from the front; KiCad = panel + (50, 30), same as the main board.
Refuses to overwrite a board edited by hand (use --force)."""
import hashlib, json, math, pathlib, sys
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; OUT=ROOT/"kicad"
PCB=OUT/"206-panel.kicad_pcb"; STAMP=OUT/".206-panel_pcb.sha256"; PRO=OUT/"206-panel.kicad_pro"
if PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest()):
    sys.exit("206-panel.kicad_pcb was edited after generation; not overwriting (--force to override)")
D=json.loads((ROOT/"panel/206_panel_ink.json").read_text()); W,H=D["W"],D["H"]
THICK=2.0                                                   # same as the aluminium panel the mechanical stack (SPEC §7.7) was worked out for
OFF=(50.0,30.0); mm=pcbnew.FromMM
def V(x,y): return pcbnew.VECTOR2I(mm(x+OFF[0]),mm(y+OFF[1]))
b=pcbnew.CreateEmptyBoard(); ds=b.GetDesignSettings(); ds.SetCopperLayerCount(2); ds.SetBoardThickness(mm(THICK))
def shape(kind,layer,w=.1):
    s=pcbnew.PCB_SHAPE(b,kind); s.SetLayer(layer); s.SetWidth(mm(w)); b.Add(s); return s
# ---- outline and cut-outs ----
def seg(x1,y1,x2,y2,layer=pcbnew.Edge_Cuts,w=.1):
    s=shape(pcbnew.SHAPE_T_SEGMENT,layer,w); s.SetStart(V(x1,y1)); s.SetEnd(V(x2,y2))
for a in((0,0,W,0),(W,0,W,H),(W,H,0,H),(0,H,0,0)): seg(*a)
def arc(cx,cy,sx,sy,deg,side,ax=1):
    """half circle from (sx,sy) around (cx,cy), bulging towards -/+ (side) along y (ax 1) or x (ax 0)"""
    for px,py in((sx,sy),(2*cx-sx,2*cy-sy)):               # KiCad folds -180 into +180, so try the other end instead of the other sign
        s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_ARC); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); s.SetCenter(V(cx,cy)); s.SetStart(V(px,py)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(deg,pcbnew.DEGREES_T))
        m=s.GetArcMid(); off=(pcbnew.ToMM(m.y)-OFF[1]-cy) if ax else (pcbnew.ToMM(m.x)-OFF[0]-cx)
        if off*side>0: b.Add(s); return
    raise SystemExit("slot arc")
for c in D["cuts"]:
    if c[0]=="c":
        s=shape(pcbnew.SHAPE_T_CIRCLE,pcbnew.Edge_Cuts); s.SetCenter(V(c[1],c[2])); s.SetEnd(V(c[1]+c[3],c[2]))
    elif c[4]>=c[3]:                                        # fader slot: vertical stadium, round ends (router bit <= slot width)
        _,x,y,w_,h_=c; r=w_/2; t,u=y-h_/2+r,y+h_/2-r
        seg(x-r,t,x-r,u); seg(x+r,t,x+r,u); arc(x,t,x-r,t,180,-1); arc(x,u,x+r,u,180,1)
    else:                                                   # rack slot: horizontal stadium
        _,x,y,w_,h_=c; r=h_/2; l,rr=x-w_/2+r,x+w_/2-r
        seg(l,y-r,rr,y-r); seg(l,y+r,rr,y+r); arc(l,y,l,y-r,180,-1,0); arc(rr,y,rr,y+r,180,1,0)
# ---- lettering: filled outlines on F.Silkscreen ----
def poly(c):
    p=pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    for x,y in c: q=V(x,y); p.Append(q.x,q.y)
    return p
def inside(pt,c):
    x,y=pt; n=False
    for (x1,y1),(x2,y2) in zip(c,c[1:]+c[:1]):
        if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1: n=not n
    return n
glyphs=0
for bold,cs in D["glyphs"]:
    if not cs: continue
    solid=pcbnew.SHAPE_POLY_SET(); holes=pcbnew.SHAPE_POLY_SET()
    for i,c in enumerate(cs):                               # even-odd nesting: depth 0/2 = ink, depth 1 = counter (hole in O, A, 0 ...)
        depth=sum(inside(c[0],o) for j,o in enumerate(cs) if j!=i)
        (holes if depth%2 else solid).BooleanAdd(poly(c))
    if holes.OutlineCount(): solid.BooleanSubtract(holes)
    if bold: solid.Inflate(mm(bold/2),pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,mm(.005))   # the SVG strokes each glyph with this width
    solid.Fracture()
    s=shape(pcbnew.SHAPE_T_POLY,pcbnew.F_SilkS,0); s.SetPolyShape(solid); s.SetFilled(True); glyphs+=1
HOLE=[(c[1],c[2],c[3]) for c in D["cuts"] if c[0]=="c"]
def clip(x1,x2,y,w):
    """split a horizontal ink line where it would run into a hole: keep 0.25 mm of board between ink and hole edge (the nuts hide the gap)"""
    cuts=sorted((cx-math.sqrt(m*m-(y-cy)**2),cx+math.sqrt(m*m-(y-cy)**2)) for cx,cy,r in HOLE for m in[r+.25+w/2] if abs(y-cy)<m)
    out=[]; a=x1
    for l,r in cuts:
        if r<=a or l>=x2: continue
        if l>a: out.append((a,l))
        a=max(a,r)
    if a<x2: out.append((a,x2))
    return [(p,q) for p,q in out if q-p>.05]
for x1,y1,x2,y2,w in D["lines"]:                            # rules end flush with the panel edge (round caps), interconnects run between jack holes
    e=w/2 if x1==0 else 0
    for p,q in clip(x1+e,x2-e,y1,w): seg(p,y1,q,y2,pcbnew.F_SilkS,w)
# ---- back: fab note ----
def note(s,x,y,size=1.0):
    t=pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(V(x,y)); t.SetLayer(pcbnew.B_SilkS); t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size),mm(size))); t.SetTextThickness(mm(.15)); b.Add(t)
note("206 DUAL MIXER PANEL rev A",W/2,123.9); note(f"FR4 {THICK} mm, no copper",W/2,126.0)   # bottom rail strip, between the rack holes
# ---- rules: no copper on this board, so only the fab limits for edges and silk matter ----
ds.m_MinClearance=mm(.2); ds.m_CopperEdgeClearance=mm(.5); ds.m_HoleClearance=mm(.25); ds.m_HoleToHoleMin=mm(.25)
INK,MASK="Black","White"                                   # 2026-11-26: white mask, standard black silkscreen (no colour print)
pcbnew.SaveBoard(str(PCB),b)
# the stackup is not reachable from KiCad's python API: write it into (setup) so the 3D view and the fab drawing carry the colours
stk=f"""\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen") (color "{INK}"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "{MASK}") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "core") (thickness {THICK-.09:.2f}) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "{MASK}") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen") (color "Black"))
\t\t\t(copper_finish "None")
\t\t\t(dielectric_constraints no)
\t\t)
"""
t=PCB.read_text(); assert "(stackup" not in t and "\t(setup\n" in t; PCB.write_text(t.replace("\t(setup\n","\t(setup\n"+stk,1))
STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
d=json.loads(PRO.read_text()) if PRO.exists() else {"meta":{"filename":PRO.name,"version":3}}
d.setdefault("board",{}).setdefault("design_settings",{})["rules"]={"min_clearance":.2,"min_copper_edge_clearance":.5,"min_hole_clearance":.25,"min_hole_to_hole":.25}
PRO.write_text(json.dumps(d,indent=2)+"\n")
print(f"wrote {PCB.relative_to(ROOT)}: {W} x {H} mm, {THICK} mm, {len(D['cuts'])} cut-outs, {glyphs} glyphs, {len(D['lines'])} rules")
