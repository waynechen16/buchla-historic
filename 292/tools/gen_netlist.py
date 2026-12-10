"""Single source for docs/netlist.csv (292, Eurorack 3U).

origin: 1977 = on drawing B2920C (9/25/77); alt = on the later copy of B2920C described by
modularsynthesis.com/roman (not on our scan); new = added here.

Reference designators: B2920C draws one section with R1-R29, C1-C5, D1, VC1 and says it repeats three
times. Channel A..D use the drawing number + 30*k (A 0, B 30, C 60, D 90) for R/RV/C/D; VC1-VC4.
The drawing labels two capacitors "C3" (1 uF input, 220 pF at the LDR junction); the 220 pF is C6 here.
Sum amp keeps the drawing's R124/R126/R128. R28 (drawing: 100R to P12) feeds the panel's second output
(two outputs per channel, as on the 292C panel), raised to 1k like R27. Its jacks are J15-J18 (J1-J14 unchanged). New parts start at 130 (R), 130 (C), 130 (D).
Card version (2026-12-10): each channel is a plug-in card behind the control board; the ALL sum (drawing IC13) has its own
op-amp U10 on the control board so the four cards are identical (U1-U4 section D are all spare). Card headers J27-J34 and
control-board sockets J19-J26 carry 15 lines per card (CARD_TOP / CARD_BOT below; pin n = n-th from the left seen from the front).
Dropped from B2920C: R5/R6/C2 (P12 remote CV), R17-R24 + IC5/6 74LS05 (mode logic, LEDs),
R19/R20/R122/R123 (remote lines), LF13331 local-enable section (K1 6-7-8).
"""
import csv, pathlib
rows=[]
def add(ref,val,origin,**p): rows.append([ref,val,origin,";".join(f"{k.lstrip('p')}={v}" for k,v in p.items())])
nxt={"R":130,"C":130,"D":130}
def new(kind):
    n=nxt[kind]; nxt[kind]+=1; return f"{kind}{n}"
CH="ABCD"
# ---- per channel (drawing section) ----
for k,c in enumerate(CH):
    o=30*k; n=lambda s:f"{s}_{c}"
    # control path: panel OFFSET + CV jack -> IC9 inverting summer with the LED inside the loop
    add(f"RV{1+o}","10k lin","1977",p1="AGND",p2=n("W"),p3="V+",pMP="AGND")          # 1977: from +15 V. Pin 3 = CW end: clockwise = max (panel zero left, max right)
    add(f"R{2+o}","110k (1977: 150k)","1977",p1=n("W"),p2=n("SUM"))                  # knob at V+ (11.0 V after D142/R146) still reaches 10 V (G-06)
    add(f"R{3+o}","470k","1977",p1=n("CVJ"),p2=n("CVC"))
    add(f"C{1+o}","2n0","1977",p1=n("CVC"),p2=n("SUM"))                              # scan reads ".002" (TW redraw: 2.0n)
    add(f"R{4+o}","100k","1977",p1=n("CVJ"),p2=n("SUM"))
    add(f"R{7+o}","10k","1977",p1=n("NI9"),p2="AGND")
    add(f"R{9+o}","33k","1977",p1=n("SUM"),p2=n("T"))
    add(f"RV{8+o}","20k trim","1977",p1=n("T"),p2=n("X"),p3=n("X"))                  # rheostat: sets the full-open knee
    add(f"R{10+o}","4k7","1977",p1=n("X"),p2="LGND")
    add(f"D{1+o}","1N5228B","1977",pA=n("X"),pK="LGND")                               # 3.9 V zener: the knee
    add(f"R{11+o}","330 (1977: 470)","1977",p1=n("DRV"),p2=n("LK"))                  # +-12 V: ~14 mA full open
    add(f"VC{1+k}","VTL5C3/2","1977",p1=n("LK"),p2=n("X"),p3=n("BUF"),p4=n("NA"),p5=n("NB"))   # KiCad VTL5Cx2: 1 LED-, 2 LED+, 3/5 LDR ends, 4 common
    # audio path
    add(f"C{3+o}","1u","1977",p1=n("INJ"),p2=n("INC"))
    add(f"R{13+o}","100k","1977",p1=n("INJ"),p2="AGND")
    add(f"R{12+o}","100k","1977",p1=n("INC"),p2="AGND")
    add(f"R{14+o}","15k","1977",p1=n("BUF"),p2=n("FB7"))
    add(f"R{15+o}","15k","1977",p1=n("FB7"),p2=n("SG"))                               # GATE: to AGND -> IC7 gain 2
    add(f"C{6+o}","220p","1977",p1=n("NA"),p2="AGND")                                 # drawn as a second "C3"
    add(f"C{4+o}","4n7","1977",p1=n("NA"),p2=n("C4S"))                                # LOPASS: to OUT (Sallen-Key), through the G-03 150R to the switch
    add(f"R{16+o}","10k","1977",p1=n("NB"),p2=n("SS"))                                # GATE: to AGND
    add(f"C{5+o}","910p","1977",p1=n("NB"),p2="AGND")
    add(f"R{26+o}","4M7","1977",p1=n("NB"),p2="AGND")
    add(f"R{25+o}","10k","1977",p1=n("OUT"),p2=n("FB8"))
    add(f"R{27+o}","1k","1977",p1=n("OUT"),p2=n("OJ"))
    add(f"R{28+o}","1k (1977: 100)","1977",p1=n("OUT"),p2=n("OJ2"))                   # second panel output, own 1k
    add(f"R{29+o}","33k","1977",p1=n("OUT"),p2="SUMP")
    # later B2920C copy (Roman): 100 pF across IC9 and IC7
    add(new("C"),"100p","alt",p1=n("SUM"),p2=n("DRV"))
    add(new("C"),"100p","alt",p1=n("BUF"),p2=n("FB7"))
    # new
    add(new("C"),"22p","new",p1=n("OUT"),p2=n("FB8"))                                 # Roman: IC8 oscillates at 1.22 MHz
    add(new("D"),"1N4148W","new",pA=n("DRV"),pK=n("SUM"))                             # clamps IC9 at +0.6 V: no LED reverse bias from negative CV
    add(f"SW{1+k}","SPDT on-off-on","new",p1=n("LP"),p2="VL",p3=n("GATE"))            # up LOPASS / mid COMBO / down GATE
    add(new("R"),"10k","new",p1=n("LP"),p2="LGND")
    add(new("R"),"10k","new",p1=n("GATE"),p2="LGND")
    for m in("LP","GATE"):
        r=new("R"); d=new("D")
        add(r,"1k5","new",p1=n(m),p2=n(m+"L")); add(d,"LED","new",pA=n(m+"L"),pK="LGND")
    for j,(nm,t,tn) in enumerate((("IN",n("INJ"),"AGND"),("CV",n("CVJ"),"AGND"),("OUT",n("OJ"),"NC"))):
        add(f"J{3*k+j+1}","3.5mm jack","new",pT=t,pTN=tn,pS="AGND")
    add(f"J{15+k}","3.5mm jack","new",pT=n("OJ2"),pTN="NC",pS="AGND")              # OUT 2
# ---- op-amps: U1-U4 TL074H; section A = IC9 (LED driver), B = IC7 (input), C = IC8 (output) of channel A-D;
#      section D spare (follower to AGND) on every card; the ALL sum (IC13) is U10 on the control board ----
for k,c in enumerate(CH):
    d=dict(p4="V+",p11="V-",p1=f"DRV_{c}",p2=f"SUM_{c}",p3=f"NI9_{c}",p5=f"INB_{c}",p6=f"FB7_{c}",p7=f"BUF_{c}",
           p8=f"OUT_{c}",p9=f"FB8_{c}",p10=f"NB_{c}")
    d.update(dict(p12="AGND",p13=f"SPARE{k+1}",p14=f"SPARE{k+1}"))
    add(f"U{k+1}","TL074H","new",**d)
add("U10","TL071H","new",p1="NC",p2="SUMN",p3="SUMP",p4="V-",p5="NC",p6="ALLO",p7="V+",p8="NC")   # IC13: SOIC-8 (1, 5, 8 not connected on the H part)
add("R124","10k","1977",p1="SUMN",p2="AGND"); add("R128","30k","1977",p1="ALLO",p2="SUMN"); add("R126","1k","1977",p1="ALLO",p2="ALLJ")
add("J13","3.5mm jack","new",pT="ALLJ",pTN="NC",pS="AGND")
# ---- mode switches: U5-U8 DG412 (quad SPST, on = logic high), one per channel (A-D); switch 4 spare: IN, S and D to AGND (off) ----
#   per channel: gain (S=SG, D=AGND, IN=GATE), shunt (S=SS, D=AGND, IN=GATE), lopass (S=SC, D=OUT, IN=LP)
sw=lambda c:[(f"SG_{c}","AGND",f"GATE_{c}"),(f"SS_{c}","AGND",f"GATE_{c}"),(f"SC_{c}",f"OUT_{c}",f"LP_{c}")]
pinS={1:(3,2,1),2:(14,15,16),3:(11,10,9),4:(6,7,8)}   # switch n: (S, D, IN) pins, SOIC-16
for u,c in zip((5,6,7,8),CH):
    s=sw(c)+[("AGND","AGND","AGND")]; d=dict(p4="V-",p5="AGND",p12="VL",p13="V+")
    for i,(S,D,IN) in enumerate(s,1):
        a,b,g=pinS[i]; d[f"p{a}"]=S; d[f"p{b}"]=D; d[f"p{g}"]=IN
    add(f"U{u}","DG412","new",**dict(sorted(d.items(),key=lambda t:int(t[0][1:]))))
# ---- power: series convention (Schottky + 10R + 10u per rail); three grounds meet only at the connector ----
add("J14","2x5 Eurorack power","new",**{f"p{i}":("-12V" if i<3 else "+12V" if i>8 else "PGND") for i in range(1,11)})
add(new("D"),"B5819W","new",pA="+12V",pK="P12F"); add(new("D"),"B5819W","new",pA="N12F",pK="-12V")
add(new("R"),"2R2","new",p1="P12F",p2="V+"); add(new("R"),"2R2","new",p1="N12F",p2="V-")   # review F5: 10R dropped 0.8 V at -12 V (LED current); 292B used 2.2R
add(new("C"),"22u","new",p1="V+",p2="PGND"); add(new("C"),"22u","new",p1="PGND",p2="V-")
add(new("R"),"0R","new",p1="AGND",p2="PGND")      # star tie: audio ground
add(new("R"),"0R","new",p1="LGND",p2="PGND")      # star tie: B2920C "N" (LED currents, mode logic)
add("U9","78L05","new",p1="VL",p2="LGND",p3="V+")   # SOT-89: 1 OUT, 2 GND, 3 IN   # +5 V logic for DG412 VL and the mode lines
add(new("C"),"1u","new",p1="V+",p2="LGND"); add(new("C"),"1u","new",p1="VL",p2="LGND")
for u in range(1,9):
    add(new("C"),"100n","new",p1="V+",p2="AGND"); add(new("C"),"100n","new",p1="AGND",p2="V-")
# ---- design review 2026-11-30 (SPEC 10): added after the first layout, numbered after the power parts so earlier refs stay ----
for c in CH:
    add(new("R"),"2k2","new",p1=f"INC_{c}",p2=f"INB_{c}")     # F6: into IC7 (+); limits clamp current (hot-plug, unpowered module); 2k2 G-12
    add(new("R"),"10M","new",p1=f"SC_{c}",p2="AGND")          # F4a: DC path for the C4 switch side while LOPASS is off (no pop); 10M G-05
add(new("D"),"B5819W","new",pA="VL",pK="V+")                   # F3: VL never above V+ at power-down (DG412 abs max, 78L05 reverse)
for u in range(5,9): add(new("C"),"100n","new",p1="VL",p2="AGND")   # F3: DG412 VL pin (GND pin = AGND)
for u in range(1,5): add(new("C"),"10u","new",p1="LGND",p2="V-")    # F7: at each TL074H V- pin; the LED current step (IC9 sinks it to V-) returns through LGND, not the AGND decoupling
# ---- Gemini review 2026-12-04 (SPEC 10, reviews/2026-12-04_gemini_circuit.md) ----
for c in CH: add(new("R"),"150","new",p1=f"C4S_{c}",p2=f"SC_{c}")   # G-03: C4 to the DG412 (25 ohm) in series 150R = about the LF13331's 175 ohm, IC8 not driving C4||C6 bare
# ---- series power lamp 2026-12-04: same panel spot as 258 / 281 (77.5, 109.25); 0805 on the front under a 2 mm light pipe ----
add(new("R"),"10k","new",p1="V+",p2="PWRL"); add(new("D"),"PWR LED","new",pA="PWRL",pK="LGND")   # about 1 mA (white, Vf ~3 V), returns through LGND
for i,nn in enumerate(("V+","V-","VL","AGND","LGND","PGND","X_A","X_B","X_C","X_D"),1): add(f"TP{i}",nn,"new",p1=nn)
# ---- card version 2026-12-10: ALL-sum op-amp decoupling, card connectors ----
add(new("C"),"100n","new",p1="V+",p2="AGND"); add(new("C"),"100n","new",p1="AGND",p2="V-")   # U10
CARD_TOP=["OJ","OJ2","AGND","OUT","CVJ","W","V+","V-"]      # top edge of the card, left to right seen from the front
CARD_BOT=["INJ","AGND","LP","GATE","LPL","GATEL","VL","LGND"]
cn=lambda n,c:n if n in("AGND","V+","V-","VL","LGND") else f"{n}_{c}"
for k,c in enumerate(CH):
    for j,row in enumerate((CARD_TOP,CARD_BOT)):
        pins={f"p{i+1}":cn(n,c) for i,n in enumerate(row)}
        add(f"J{19+2*k+j}","1x8 socket","new",**pins)       # control board back, SMD
        add(f"J{27+2*k+j}","1x8 header","new",**pins)       # card front, THT
# ---- purchasing spec (blank mpn = still to choose) ----
def spec(ref,val,org):
    if ref.startswith("VC"): return "dual-LDR vactrol, one LED (pin 1 LED-, 2 LED+); 55k @1 mA, ~2k @40 mA; buy 6-8, match 4 (SPEC 7.1, G-08); user's pick 2026-12-10: Taobao CXD, body 12.4 x 10.5 x 7.5, no curves","CXD XL-VTL5C3/2"
    if ref.startswith("RV") and "trim" in val: return "20k cermet trimmer, SMD 4 mm, top adjust","Bourns 3314J-1-203E"
    if ref.startswith("RV"): return "10k linear panel pot, 9 mm vertical, metal bushing (Alpha RD901F footprint)",""
    if val=="0R": return "0R 0603 net tie",""
    if ref in("R27","R57","R87","R117","R28","R58","R88","R118","R126") or val=="2R2" or ref in("R11","R41","R71","R101"): return "1% 1206 >=0.25W (output short / inrush / LED current)",""
    if ref[0]=="R": return "1% 0603",""
    if val in("220p","4n7","910p"): return "C0G/NP0 50V 1206, 5% (sets the tone; 1% if stocked, G-09)",{"220p":"KEMET C1206C221J5GACTU","4n7":"KEMET C1206C472J5GACTU","910p":"KEMET C1206C911J5GACTU"}[val]
    if val in("100p","22p","2n0"): return "C0G/NP0 50V 0603",""
    if val=="1u" and org=="1977": return "PET film 63V, 5 mm pitch, body up to 7.2x5.5 (footprint W5.5, G-02)","WIMA MKS2 1u 63V"
    if val=="22u": return "aluminium electrolytic 25V+ SMD 5x5.4 (part to choose)",""
    if val=="1u": return "X7R 25V 0603",""
    if val=="100n": return "X7R 50V 0603",""
    if val=="10u": return "X5R/X7R 25V 1206",""
    if val=="TL074H": return "SOIC-14; FET input, IB 1 pA typ (4.7M at IC8 input); 37 nV/rtHz; output 0.1-0.2 V from rail at 10k (TI SLOS080W, G-07)","TL074HIDR"
    if val=="DG412": return "SOIC-16, on = logic high, VL = +5 V (LCSC C553989, G-09)","Vishay DG412DY-T1-E3"
    if val=="78L05": return "SOT-89: 1 OUT, 2 GND (tab), 3 IN (ST DS0424; JLCPCB C42738, G-09)","ST L78L05ABUTR"
    if val=="3.5mm jack": return "mono, switched, vertical THT (= PJ398SM)","WQP518MA"
    if val.startswith("SPDT"): return "sub-miniature SPDT ON-OFF-ON, PCB pins, 2.54 mm pitch (2MS3 = ON-OFF-ON; 2MS1 is ON-NONE-ON, G-09)","Dailywell 2MS3T1B1M2QES"
    if val=="1N5228B": return "3.9 V 5% zener, SOD-123","MMSZ5228B"
    if val=="1N4148W": return "SOD-123, low leakage","1N4148W"
    if val=="B5819W": return "Schottky 40V 1A SOD-123","B5819W"
    if val=="1x8 socket": return "1x8 female header 2.54 mm, SMD, vertical; mates with the card header at 11.0 mm board gap (= M3 standoff)",""
    if val=="1x8 header": return "1x8 male pin header 2.54 mm, THT, vertical; plugs into the control board socket at 11.0 mm board gap",""
    if val=="TL071H": return "SOIC-8; FET input (ALL sum, IC13)","TL071HIDR"
    if val=="LED": return "0805 LED on the board front under a 3 mm light pipe (LEP3.0 flat head with step, rod 7 mm; colour TBD, SPEC 6; user, 2026-12-10)",""
    if val=="PWR LED": return "white 0805 LED on the board front under a 2 mm light pipe (series power lamp, as 258)",""
    return "",""
for r in rows: r+=list(spec(r[0],r[1],r[2]))
p=pathlib.Path(__file__).resolve().parents[1]/"docs/netlist.csv"
with p.open("w",newline="") as f: w=csv.writer(f); w.writerow(["ref","value","origin","pins","spec","mpn"]); w.writerows(rows)
print(len(rows),"parts ->",p)
