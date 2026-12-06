"""Build kicad/206-panel.kicad_pcb (beside the main board, own .kicad_pro): the 206 faceplate made as a PCB (2.0 mm FR4).
Geometry and lettering come from tools/gen_panel.py (run it first: it writes panel/206_panel_ink.json).
Ink -> F.Silkscreen (filled glyph outlines + rules), holes and fader slots -> Edge.Cuts, a small fab note on B.Silkscreen.
Back (B.Cu, 2026-11-27): slot lights. Per slot a side-view white LED at each end of the acrylic light guide, both in series with one 10k,
rail to rail (V+ bus along the top, V- bus along the bottom), fed by a 2x2 SMD socket (2 pins power, 2 NC) that mates header J15 on the main board.
A copper pour on the back (no net since 2026-12-06: it touches no rail, so a jack or nut that wears through the mask shorts nothing) keeps LED light out of the FR4.
Back silkscreen: corner marks for the six light guides and the JLCPCB order-number spot (JLCJLCJLCJLC).
Front (2026-12-05, rev C): the series panel style "score" (series/PANEL_STYLE.md): black mask, ENIG, white silk. F.Cu pour without
a net (grounded through the jack nuts) with tone lines left out, F.Mask openings = gold. 206 theme "confluence": a five-line staff
from each side (channels 1-3 from the left, 4-6 from the right) meets between faders 3 and 4 and rises as one line towards ALL;
a gold U round every fader slot with scale ticks, a ring round every toggle, tone ripples from the meeting point, notes, gold dust,
a land under every jack nut. Option out=<file>: a trial board written elsewhere (no stamp; the real board is not touched).
Run with KiCad's own python3. Coordinates are panel mm seen from the front; KiCad = panel + (50, 30), same as the main board.
Refuses to overwrite a board edited by hand (use --force)."""
import hashlib, json, math, pathlib, sys
import pcbnew
ROOT=pathlib.Path(__file__).resolve().parents[1]; OUT=ROOT/"kicad"
sys.path.insert(0,str(ROOT.parent/"series"))
import panel_art as art_  # noqa: E402
PCB=OUT/"206-panel.kicad_pcb"; STAMP=OUT/".206-panel_pcb.sha256"; PRO=OUT/"206-panel.kicad_pro"
ARG=dict(a.split("=",1) for a in sys.argv[1:] if "=" in a); TRIAL="out" in ARG
if TRIAL: PCB=pathlib.Path(ARG["out"]).resolve(); STAMP=None; PRO=PCB.with_suffix(".kicad_pro")
if not TRIAL and PCB.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text()!=hashlib.sha256(PCB.read_bytes()).hexdigest()):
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
# ---- back: slot lights ----
FPL="/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
GW,GH,GS,GT=D["guide"]; SW,SL=D["slot"]; CHs=D["ch"]; YF=D["y_fad"]; HX,HY=D["hdr"]
YT,YB=YF-GH/2,YF+GH/2                                       # guide ends
LENS=.35                                                    # gap from the LED lens to the guide end face (0.15 until 2026-12-06: a laser-cut guide 0.2 mm long would press on the LEDs)
BUS_T,BUS_B=23.0,YB+.9+LENS+1.0                               # V+ along the top (below the output-jack bodies), V- along the bottom (above the PROGRAM nuts)
TW=.3                                                       # LED current is ~1.7 mA: signal-width tracks
nets={}
def net(n):
    if n not in nets: ni=pcbnew.NETINFO_ITEM(b,n); b.Add(ni); nets[n]=ni
    return nets[n]
def load(lib,name): fp=pcbnew.FootprintLoad(f"{FPL}/{lib}.pretty",name); fp.SetFPID(pcbnew.LIB_ID(lib,name)); return fp
P=lambda q:(pcbnew.ToMM(q.x)-OFF[0],pcbnew.ToMM(q.y)-OFF[1])
def back(ref,lib,name,val,x,y,rot,spec=""):
    fp=load(lib,name); fp.SetReference(ref); fp.SetValue(val); b.Add(fp)          # flip only once it is on the board
    fp.SetPosition(V(0,0)); fp.Flip(V(0,0),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot); fp.SetPosition(V(x,y)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    if spec: fp.SetField("Spec",spec); fp.GetField("Spec").SetVisible(False)
    return fp
def lens(fp):
    """direction the side-view LED shines (seen from the front): from the pad centre towards the lens drawn on the fab layer"""
    c=P(fp.GetPosition()); q=[P(e) for g in fp.GraphicalItems() if g.GetLayer()==pcbnew.B_Fab and isinstance(g,pcbnew.PCB_SHAPE) for e in(g.GetStart(),g.GetEnd())]
    far=[z for z in q if math.dist(z,c)>.95]                # the lens corners stand out beyond the 1.6 x 0.6 body
    return (sum(z[0] for z in far)/len(far),sum(z[1] for z in far)/len(far))
LEDN="LED_Kingbright_APA1606_1.6x0.6mm_Horizontal"
def led(ref,x,yend,down):
    """LED whose lens faces the guide end at yend: down=True shines +y (top LED), False shines -y (bottom LED)"""
    for rot in(0,90,180,270):
        fp=back(ref,"LED_SMD",LEDN,"white side-view",x,0,rot,"white right-angle LED 1.6x0.6x1.2 (Kingbright APA1606 footprint), lens 0.6 mm high")
        dx,dy=(lambda l,c:(l[0]-c[0],l[1]-c[1]))(lens(fp),P(fp.GetPosition()))
        if abs(dx)<.05 and (dy>0)==down:
            tip=max(abs(dy),.9); fp.SetPosition(V(x,yend-(tip+LENS) if down else yend+tip+LENS)); return fp
        b.Remove(fp)
    raise SystemExit("LED orientation")
def track(pts,n,w=TW):
    for a,c in zip(pts,pts[1:]):
        if math.dist(a,c)<1e-6: continue
        t=pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetLayer(pcbnew.B_Cu); t.SetWidth(mm(w)); t.SetNet(net(n)); b.Add(t)
padxy=lambda fp,num:P(fp.FindPadByNumber(num).GetPosition())
LEDS=[]
for i,x in enumerate(CHs):
    n=i+1; top=led(f"PD{n}",x,YT,True); bot=led(f"PD{n+6}",x,YB,False); LEDS+= [top,bot]
    k1,a1=padxy(top,"1"),padxy(top,"2"); k2,a2=padxy(bot,"1"),padxy(bot,"2")    # pad 1 = cathode
    s=1 if a1[0]>x else -1                                  # resistor on the anode side, series link on the cathode side
    r=back(f"PR{n}","Resistor_SMD","R_0805_2012Metric_Pad1.20x1.40mm_HandSolder","10k",x+s*3.75,a1[1],0,"1% 0805")
    rp=sorted((padxy(r,q) for q in("1","2")),key=lambda z:abs(z[0]-x)); near,far=rp
    for q in("1","2"):
        r.FindPadByNumber(q).SetNet(net("V+" if math.dist(padxy(r,q),far)<1e-6 else f"/A{n}"))
    top.FindPadByNumber("2").SetNet(net(f"/A{n}")); top.FindPadByNumber("1").SetNet(net(f"/M{n}"))
    bot.FindPadByNumber("2").SetNet(net(f"/M{n}")); bot.FindPadByNumber("1").SetNet(net("V-"))
    track([near,a1],f"/A{n}"); track([far,(far[0],BUS_T)],"V+")
    xs=x-s*3.9                                              # series link runs just outside the guide edge
    track([k1,(xs,k1[1]),(xs,a2[1]-1.2),(a2[0],a2[1]-1.2),a2],f"/M{n}")
    track([k2,(k2[0],BUS_B)],"V-")
# socket for header J15 (2x2, 2026-11-27): contacts on the J15 pin grid; HDR = pin 1 (V-), pin 3 (V+) below it, pins 2/4 (NC, retention) to the right.
# Turned 90 deg so the SMD pads run up and down: across, they would reach past the panel edge.
SPEC_SK="2x2 female socket 2.54 mm, SMD, standard 8.5 mm body (mates J15 fitted from the board back: 5.9 mm of pin above the board, 4.4 mm engaged); pins 2/4 NC"
G={(HX,HY):"V-",(HX,HY+2.54):"V+",(HX+2.54,HY):None,(HX+2.54,HY+2.54):None}
cx,cy=HX+1.27,HY+1.27
for rot in(90,270):
    sk=back("PJ1","Connector_PinSocket_2.54mm","PinSocket_2x02_P2.54mm_Vertical_SMD","2x2 socket",cx,cy,rot,SPEC_SK)
    cont={}
    for q in("1","2","3","4"):
        px,py=padxy(sk,q); dx,dy=px-cx,py-cy
        c=(cx+(1.27 if dx>0 else -1.27),cy+dy) if abs(dx)>abs(dy) else (cx+dx,cy+(1.27 if dy>0 else -1.27))   # contact = inner end of the pad, on the pin grid
        cont[q]=min(G,key=lambda z:(z[0]-c[0])**2+(z[1]-c[1])**2)
    if all(abs(padxy(sk,q)[0]-cx)<1.5 for q in cont): break
    b.Remove(sk)
for q,c in cont.items():
    if G[c]: sk.FindPadByNumber(q).SetNet(net(G[c]))
inv={G[c]:q for q,c in cont.items() if G[c]}
pm,pp=padxy(sk,inv["V-"]),padxy(sk,inv["V+"])
assert pm[1]<HY<HY+2.54<pp[1], "socket: V- pad runs up, V+ pad runs down"
xe=.9                                                       # V+ riser along the left edge, outside the V- bus
track([(pm[0],pm[1]-1.3),(pm[0],BUS_B)],"V-"); track([pm,(pm[0],pm[1]-1.3)],"V-")
track([pp,(pp[0],pp[1]+1.3),(xe,pp[1]+1.3),(xe,BUS_T)],"V+")
xr=[padxy(f,"1")[0] for f in LEDS]+[x for x in CHs]
vp=[pcbnew.ToMM(t.GetEnd().x)-OFF[0] for t in b.GetTracks() if t.GetNetname()=="V+" and abs(pcbnew.ToMM(t.GetEnd().y)-OFF[1]-BUS_T)<1e-6]
vm=[pcbnew.ToMM(t.GetEnd().x)-OFF[0] for t in b.GetTracks() if t.GetNetname()=="V-" and abs(pcbnew.ToMM(t.GetEnd().y)-OFF[1]-BUS_B)<1e-6]
track([(min(vp),BUS_T),(max(vp),BUS_T)],"V+"); track([(min(vm),BUS_B),(max(vm),BUS_B)],"V-")
# light shield: a pour without a net over the back between the rails, kept off the toggle nuts that sit under the panel.
# (V- until 2026-12-06: the pour came to 0.55 mm from every jack hole, so a jack shoulder through the mask would short V- to ground.)
TOG=[(x,y) for x in CHs for y in(88.9,99.9)]
z=pcbnew.ZONE(b); z.SetLayer(pcbnew.B_Cu); z.SetLocalClearance(mm(.3)); z.SetMinThickness(mm(.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_NONE)
z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER); z.SetZoneName("light_shield"); o=z.Outline(); o.NewOutline()
for x,y in((1.0,11.0),(W-1.0,11.0),(W-1.0,117.5),(1.0,117.5)): q=V(x,y); o.Append(q.x,q.y)
b.Add(z)
for i,(x,y) in enumerate(TOG):
    k=pcbnew.ZONE(b); k.SetIsRuleArea(True); k.SetDoNotAllowZoneFills(True); k.SetDoNotAllowTracks(True); k.SetDoNotAllowVias(True); k.SetDoNotAllowPads(True); k.SetDoNotAllowFootprints(False)
    k.SetLayer(pcbnew.B_Cu); k.SetZoneName(f"nut{i+1}"); ol=k.Outline(); ol.NewOutline()
    for j in range(32): q=V(x+4.5*math.cos(j*math.pi/16),y+4.5*math.sin(j*math.pi/16)); ol.Append(q.x,q.y)
    b.Add(k)
# ---- back: fab note ----
def note(s,x,y,size=1.0):
    t=pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(V(x,y)); t.SetLayer(pcbnew.B_SilkS); t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size),mm(size))); t.SetTextThickness(mm(.15)); b.Add(t)
note("JLCJLCJLCJLC",W/2,121.7)                              # order number goes here ("Specify a location"), not on the front
for x in CHs:                                               # light-guide corner marks, 0.15 mm outside the guide, 1.5 mm legs
    gx,gt,gb=GW/2+.15,YT-.15,YB+.15
    for sx in(-1,1):
        for yy,sy in((gt,1),(gb,-1)):
            seg(x+sx*gx,yy,x+sx*(gx-1.5),yy,pcbnew.B_SilkS,.15); seg(x+sx*gx,yy,x+sx*gx,yy+sy*1.5,pcbnew.B_SilkS,.15)
note("206 DUAL MIXER PANEL rev C",W/2,123.9); note(f"FR4 {THICK} mm, black mask, ENIG",W/2,126.0)   # bottom rail strip, between the rack holes
# ---- front art: series style "score" ----
gp={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if line.startswith(("RULES=","Y_OUT,","CH=","W,H=")): exec(line,gp)
RULES=gp["RULES"]; YP,YM=gp["Y_PRG"],gp["Y_MON"]
HOLES=[(c[1],c[2],c[3]) for c in D["cuts"] if c[0]=="c"]
SLOTS=[]
for c in D["cuts"]:
    if c[0]=="slot":
        _,x,y,w_,h_=c
        SLOTS.append((x,y-h_/2+w_/2,x,y+h_/2-w_/2,w_/2) if h_>w_ else (x-w_/2+h_/2,y,x+w_/2-h_/2,y,h_/2))
JACKS=[(x,y) for x,y,r in HOLES if abs(r-3.1)<.01]; TOGS=[(x,y) for x,y,r in HOLES if abs(r-2.5)<.01]
CXc,YC=(CHs[2]+CHs[3])/2,60.0                               # the confluence: between faders 3 and 4
FR=SW/2+1.0                                                 # gold U round each slot: 1.0 mm outside the slot edge
A=art_.Art()
THEME=ARG.get("theme","confluence")
assert THEME in("confluence","taper","interference","meter","quiet"),f"theme={THEME}?"
# THEMES (what the series staff becomes on the 206; option theme=..., default confluence):
#   confluence    a staff from each side (1-3, 4-6) meets between faders 3 and 4 and rises as one line towards ALL
#   taper         beside every fader, the 206's own gain law (wiper injection, 0 dB at the top) drawn as a flaring gold curve
#   interference  two sets of rings from the 1-3 and 4-6 groups overlap, as the two sums do in ALL
#   meter         a ladder of gold dots beside every fader, growing towards the top, like a level meter
#   quiet         no staff and no ripples: the fader frames, toggle rings, jack lands and dust only
y0f,y1f=YF-SL/2+SW/2,YF+SL/2-SW/2                          # slot capsule centres (top, bottom)
def frame(x):                                               # a gold U round a slot, open at the top under its number
    A.line([(x-FR,y0f),(x-FR,y1f)]+[(x-FR*math.cos(math.pi*k/24),y1f+FR*math.sin(math.pi*k/24)) for k in range(25)]+[(x+FR,y0f)],"gold")
def ticks(x,side=1):                                        # 45 mm travel, every 4.5 mm; long ticks at the ends and the middle
    for k in range(11):
        y=YF-22.5+4.5*k; L=1.5 if k in(0,5,10) else .9
        A.line([(x+side*(FR+.5),y),(x+side*(FR+.5+L),y)],"gold",art_.RAY_W)
gain=lambda t:20*math.log10(33*t/(33+50*t*(1-t))) if t>0 else -99   # 206 fader law (SPEC 3), t = 0 bottom .. 1 top
NOTES=[]; ripple_keep=[]
if THEME=="confluence":
    art_.ripples(A,CXc,YC,6.0,2.6,26)                       # tone: ripples from the meeting point
    def staff_in(side):
        """five lines from the panel edge to the confluence, wide and gently waving at the edge, closing to one point"""
        xe=0.0 if side<0 else W
        for j in range(5):
            pts=[]
            for i in range(181):
                s_=i/180; x=xe+(CXc-xe)*s_; k=(1-s_)**1.35
                yc=YC+7.0*(1-s_)**2                         # the staffs come in a little lower and rise to the meeting point
                pts.append((x,yc+(j-2)*2.3*k+1.6*k*math.sin(2*math.pi*abs(x-xe)/11.5+j*.45)))
            A.line(pts,"gold")
    staff_in(-1); staff_in(1)
    A.line([(CXc,YC),(CXc,30.2)],"gold")                    # one line on, up towards ALL (it stops below LEVEL)
    art_.rays(A,CXc,YC,2.2,4.0,3.2); A.dot(CXc,YC,.6)       # a small burst where the channels meet (starts at r 2.2: nearer in, the mask between the rays is < 0.15 mm)
    for i,x in enumerate(CHs): frame(x); ticks(x,-1 if i<3 else 1)   # ticks face away from the confluence (2026-12-06: fader 3's ran into the burst)
    NOTES=[(14.5,66.5,.6),(27.5,71.0,.45),(55.0,64.0,.5),(66.5,69.5,.55),(43.6,41.0,.45),(5.0,48.0,.4)]; ripple_keep=[(CXc,YC,4.0)]
elif THEME=="taper":
    art_.ripples(A,CXc,RULES[2]+2,8.0,2.6,24)               # tone: ripples rising from the bottom of the fader field
    for x in CHs:
        frame(x)
        pts=[]
        for i in range(121):                                # the curve leaves the frame at the bottom and flares out to 0 dB at the top
            t=i/120; d=max(gain(t),-40); pts.append((x+FR+.6+3.6*(d+40)/40,y1f-(y1f-y0f)*t))
        A.line(pts,"gold")
        for d in(-20,-12,-6,0):                             # notes on the curve at -20, -12, -6 and 0 dB
            t=next(i/400 for i in range(1,401) if gain(i/400)>=d); A.dot(x+FR+.6+3.6*(d+40)/40,y1f-(y1f-y0f)*t,.45 if d else .6)
    NOTES=[(5.0,40.0,.45),(43.0,36.0,.5),(76.6,70.0,.4)]
elif THEME=="interference":
    SRC=[(CHs[1],YF),(CHs[4],YF)]                           # the 1-3 and the 4-6 group
    for x,y in SRC:
        art_.ripples(A,x,y,4.0,2.3,24)                      # tone: two ripple sets that cross in the middle
        for r in(9.5,15.0,20.5,26.0): A.ring(x,y,r)         # gold wave fronts
    for x in CHs: frame(x)
    NOTES=[(CXc,YF,.7),(CXc,YF-12,.45),(CXc,YF+12,.45)]; ripple_keep=[(CXc,YF,2.0)]
elif THEME=="meter":
    art_.ripples(A,CXc,RULES[1]+4,8.0,2.6,22)               # tone: ripples spreading down from below LEVEL
    for x in CHs:
        frame(x)
        for k in range(12):                                 # a ladder of dots up the right of the slot, larger towards the top
            A.dot(x+FR+1.3,y1f-(y1f-y0f)*k/11,.25+.035*k)
    NOTES=[(5.0,62.0,.45),(43.0,72.0,.5)]
else:                                                       # quiet
    for x in CHs: frame(x)
for x,y in TOGS: A.ring(x,y,4.4)                            # a ring round every toggle nut
for x,y,r in NOTES: A.dot(x,y,r)
keep=[(x,y,6.2) for x,y in JACKS]+[(x,y,5.2) for x,y in TOGS]+[(x,yy,FR+1.6) for x in CHs for yy in [YF-SL/2+2.5*i for i in range(22)]]+ripple_keep
NDUST=art_.dust(A,W,H,130,206,keep,RULES)
RACKCLR=[(c[1]-c[3]/2+c[4]/2,c[2],c[1]+c[3]/2-c[4]/2,c[2],art_.RACK_CLEAR) for c in D["cuts"] if c[0]=="slot" and c[3]>c[4]]   # rack screw head + washer anywhere along the slot
FIG=art_.build(b,W,H,HOLES,SLOTS,A,[(RULES[1],RULES[2]),(RULES[2],RULES[4])],JACKS,clear=RACKCLR)
# ---- rules ----
ds.m_MinClearance=mm(.2); ds.m_TrackMinWidth=mm(.2); ds.m_CopperEdgeClearance=mm(.5); ds.m_HoleClearance=mm(.25); ds.m_HoleToHoleMin=mm(.25)
nc=ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(.2)); nc.SetTrackWidth(mm(TW))
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(str(PCB),b)
# the stackup is not reachable from KiCad's python API: write it into (setup) so the 3D view and the fab drawing carry the colours
stk=art_.stackup(THICK)                                     # series colours: black mask, white silk, ENIG
t=PCB.read_text(); assert "(stackup" not in t and "\t(setup\n" in t; PCB.write_text(t.replace("\t(setup\n","\t(setup\n"+stk,1))
if not TRIAL: STAMP.write_text(hashlib.sha256(PCB.read_bytes()).hexdigest())
d=json.loads(PRO.read_text()) if PRO.exists() else {"meta":{"filename":PRO.name,"version":3}}
d.setdefault("board",{}).setdefault("design_settings",{})["rules"]={"min_clearance":.2,"min_track_width":.2,"min_copper_edge_clearance":.5,"min_hole_clearance":.25,"min_hole_to_hole":.25}
d["board"]["design_settings"].setdefault("rule_severities",{})["isolated_copper"]="ignore"   # the light shield has no net on purpose (check_panel_pcb.py checks it is the only zone)
PRO.write_text(json.dumps(d,indent=2)+"\n")
print(f"wrote {PCB.name}: {W} x {H} mm, {THICK} mm, {len(D['cuts'])} cut-outs, {glyphs} glyphs, {len(D['lines'])} rules, {len(LEDS)} slot LEDs; front copper {FIG['copper_mm2']:.0f} mm2, gold {FIG['gold_mm2']:.0f} mm2, tone {FIG['tone_mm2']:.0f} mm2, {NDUST} dust dots")
