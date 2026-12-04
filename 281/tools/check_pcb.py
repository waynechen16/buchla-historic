"""Checks kicad/281.kicad_pcb (one board behind the panel; front = panel parts, rear = everything else).
Run with KiCad's own python3. Optional argument: another .kicad_pcb (a trial board; its .kicad_sch must sit beside it)."""
import json, math, pathlib, re, subprocess, sys, tempfile
import pcbnew
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); from pcb_front import *
PCB=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"kicad/281.kicad_pcb"
CLI="/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"; OFF=(50.0,30.0); bad=[]
def nn(x): return x.GetNetname().lstrip("/")
def ok(c,m): print(("PASS " if c else "FAIL ")+m); c or bad.append(m)
def XY(p): return pcbnew.ToMM(p.x)-OFF[0],pcbnew.ToMM(p.y)-OFF[1]
b=pcbnew.LoadBoard(str(PCB)); F={f.GetReference():f for f in b.GetFootprints()}
def pad(r,n): return [XY(p.GetPosition()) for p in F[r].Pads() if p.GetNumber()==n]
# rules and layers
pro=json.loads(PCB.with_suffix(".kicad_pro").read_text()); ru=pro["board"]["design_settings"]["rules"]
want={"min_clearance":.15,"min_track_width":.15,"min_via_diameter":.45,"min_through_hole_diameter":.25,"min_copper_edge_clearance":.3}
ok(all(ru.get(k)==v for k,v in want.items()) and b.GetCopperLayerCount()==4,f"JLCPCB 4-layer rules {ru} layers {b.GetCopperLayerCount()}")
# DRC with schematic parity
with tempfile.TemporaryDirectory() as t:
    js=pathlib.Path(t)/"drc.json"
    subprocess.run([CLI,"pcb","drc","--schematic-parity","--severity-all","--format","json","-o",str(js),str(PCB)],capture_output=True)
    D=json.loads(js.read_text())
ok(not D["unconnected_items"],f"unconnected {len(D['unconnected_items'])} {[' / '.join(i['description'] for i in v['items']) for v in D['unconnected_items'][:3]]}")
ok(not D["schematic_parity"],f"schematic parity issues {len(D['schematic_parity'])} {[v['description'] for v in D['schematic_parity'][:3]]}")
sil=[v for v in D["violations"] if v["type"] in("silk_overlap","silk_over_copper","silk_edge_clearance")]
oth=[v["type"]+": "+" / ".join(i["description"] for i in v["items"]) for v in D["violations"] if v not in sil]
ok(not oth,f"DRC findings {len(oth)} {oth[:4]}"); print(f"     (silkscreen notes {len(sil)})")
# panel parts at their panel holes, pads where the panel needs them (pcb_front.EXP), on F; everything else on B
e=[]
for r,(k,x,y,a) in FRONT.items():
    if k=="led":
        c=XY(F[r].GetPosition()); e+=[r] if math.dist(c,(x,y))>.01 else []; continue
    for n,dx,dy in EXP[k]:
        px,py=rot((dx,dy),a); px+=x; py+=y
        if not any(math.dist(q,(px,py))<.02 for q in pad(r,n)): e.append(f"{r}.{n}")
ok(not e,f"{len(FRONT)} panel parts at panel coordinates (jacks, knobs, T812, toggles, lamps); wrong {e[:4]}")
side=[r for r,f in F.items() if f.IsFlipped()==(r in FRONT)]; ok(not side,f"panel parts on F, the {len(F)-len(FRONT)} others on B; wrong {side[:4]}")
# rear through-hole pins never under a front courtyard (they would hit the panel part from behind)
FC=[(r,F[r].GetCourtyard(pcbnew.F_CrtYd).BBox()) for r in FRONT]
def inbb(p,bb,m=0): x0,y0=XY(bb.GetOrigin()); x1,y1=XY(bb.GetEnd()); return x0-m<=p[0]<=x1+m and y0-m<=p[1]<=y1+m
v=[f"{r}.{p.GetNumber()} in {fr}" for r,f in F.items() if f.IsFlipped() for p in f.Pads() if p.GetDrillSize().x for fr,bb in FC if inbb(XY(p.GetPosition()),bb)]
ok(not v,f"rear through-hole pins clear of front part courtyards {v[:3]}")
# metal knob / toggle bodies: no F copper but AGND within 0.3 mm of the body
body=[(x-4.9,y-5.5,x+4.9,y+5.5) for k,x,y,a in FRONT.values() if k=="pot"]+[(x-2.6,y-4.1,x+2.6,y+4.1) for k,x,y,a in FRONT.values() if k=="tog"]
def inr(p,q,m): return q[0]-m<=p[0]<=q[2]+m and q[1]-m<=p[1]<=q[3]+m
T=list(b.GetTracks()); v=[]
for t in T:
    if t.GetNetname().lstrip("/")=="AGND": continue
    if t.Type()==pcbnew.PCB_VIA_T: pts=[XY(t.GetPosition())]
    elif t.GetLayer()==pcbnew.F_Cu:
        s,en=XY(t.GetStart()),XY(t.GetEnd()); L=max(1,int(math.dist(s,en)/.1)); pts=[(s[0]+(en[0]-s[0])*i/L,s[1]+(en[1]-s[1])*i/L) for i in range(L+1)]
    else: continue
    w=pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu) if t.Type()==pcbnew.PCB_VIA_T else t.GetWidth())/2
    if any(inr(p,q,.3+w-.01) for p in pts for q in body): v.append(t.GetNetname().lstrip("/"))
ok(not v,f"no front signal copper or signal vias under knob / toggle bodies {sorted(set(v))[:4]}")
# outline: 78.9 mm wide, the BOARD span tall, with the row-A notch and three closed T812 cutouts
bb=b.GetBoardEdgesBoundingBox(); w_,h_=pcbnew.ToMM(bb.GetWidth())-.1,pcbnew.ToMM(bb.GetHeight())-.1
ok(abs(w_-(X1-X0))<.02 and abs(h_-(Y1-Y0))<.02,f"outline {w_:.2f} x {h_:.2f} mm (want {X1-X0:.2f} x {Y1-Y0:.2f})")
ss=pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ss,False); holes=ss.HoleCount(0) if ss.OutlineCount()==1 else -1
ok(ss.OutlineCount()==1 and holes==3,f"one outline with 3 T812 cutouts (rows B-D) and the row-A notch: outlines {ss.OutlineCount()}, holes {holes}")
# T812 pads clear of their cutout's edge
ed=[s for s in b.GetDrawings() if s.GetLayer()==pcbnew.Edge_Cuts]
def segs(s):
    if s.GetShape()==pcbnew.SHAPE_T_SEGMENT: return [(XY(s.GetStart()),XY(s.GetEnd()))]
    if s.GetShape()==pcbnew.SHAPE_T_ARC:
        c=XY(s.GetCenter()); r=pcbnew.ToMM(s.GetRadius()); a0=math.atan2(XY(s.GetStart())[1]-c[1],XY(s.GetStart())[0]-c[0]); da=math.radians(s.GetArcAngle().AsDegrees())
        return [((c[0]+r*math.cos(a0+da*i/8),c[1]+r*math.sin(a0+da*i/8)),(c[0]+r*math.cos(a0+da*(i+1)/8),c[1]+r*math.sin(a0+da*(i+1)/8))) for i in range(8)]
    if s.GetShape()==pcbnew.SHAPE_T_POLY:
        o=s.GetPolyShape().Outline(0); P=[XY(o.CPoint(i)) for i in range(o.PointCount())]; return list(zip(P,P[1:]+P[:1]))
    return []
SG=[q for s in ed for q in segs(s)]
def dseg(p,a,c):
    dx,dy=c[0]-a[0],c[1]-a[1]; L=dx*dx+dy*dy or 1e-9; u=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L)); return math.dist(p,(a[0]+u*dx,a[1]+u*dy))
mn=min(dseg(XY(p.GetPosition()),*q)-pcbnew.ToMM(max(p.GetSize().x,p.GetSize().y))/2 for f in b.GetFootprints() for p in f.Pads() for q in SG)
ok(mn>=.3,f"every pad >= 0.3 mm from the board edge and cutouts (min {mn:.2f})")
# decoupling (pcb_front.TIE): 100n within 6 mm of its supply pin (TL074 / LM13700 supply pins sit mid-row, where the IC's own
# resistors take the nearest spots; In1 AGND is right under every cap); the 10u filter electrolytics within 20 mm of R430 / R431
far=[]; dd=[]
for c,(ic,pn) in TIE.items():
    net=PIN[ic][pn]; cp=[XY(p.GetPosition()) for p in F[c].Pads() if p.GetNetname().lstrip("/")==net]; ip=pad(ic,pn)
    d=min(math.dist(x,y) for x in cp for y in ip); dd.append(d); far+=[f"{c}->{ic}.{pn} {d:.1f}"] if d>(20 if NET[c]["value"]=="10u" else 6) else []
ok(not far,f"{len(TIE)} decoupling caps near their supply pin (100n <= 6 mm, 10u <= 20 mm; median {sorted(dd)[len(dd)//2]:.1f} mm) {far[:4]}")
# power widths, AGND pours on all four layers
P={"+12V","-12V","P12F","N12F"}; v=[t.GetNetname().lstrip("/") for t in T if t.Type()!=pcbnew.PCB_VIA_T and t.GetNetname().lstrip("/") in P and t.GetWidth()<pcbnew.FromMM(.6)]
ok(not v,f"supply input tracks >= 0.6 mm {sorted(set(v))}")
z={b.GetLayerName(q.GetFirstLayer()):q.GetFilledArea()/1e12 for q in b.Zones() if q.GetNetname().lstrip("/")=="AGND"}
# In1 is the solid AGND reference plane; In2 also carries signals (2026-12-03), F/B fills are what the parts leave
ok(len(z)==4 and min(z.values())>1500 and z.get("In1.Cu",0)>6000,f"AGND pours mm2 (In1 > 6000, others > 1500) { {k:round(x) for k,x in z.items()} }")
print("RESULT:","ALL PASS" if not bad else f"{len(bad)} FAIL")
sys.exit(bool(bad))
