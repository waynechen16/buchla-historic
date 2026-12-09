"""Single source for docs/netlist.csv (281, Eurorack 3U).

origin: 1978 = on drawing B2810A (rev 10/16/78, see SPEC 1), new = added here.
Channel A = drawing "top section", B = "bottom section" (original reference numbers);
channels C/D are the same two sections again with every number + 200 (SPEC 7).
New parts are numbered from 400 (R400+, C400+, D400+, J1+, SW1+).
Values changed from the drawing are listed in CHANGED and SPEC 5.
"""
import re, csv, pathlib
rows=[]
def add(ref,val,origin,**p): rows.append([ref,val,origin,";".join(f"{k.lstrip('p')}={v}" for k,v in p.items())])
cnt={"R":400,"C":400,"D":400,"J":0,"SW":0}
def new(k): cnt[k]+=1; return f"{k}{cnt[k]}"

# drawing value -> value used here (SPEC 5); key = drawing ref in the A/B pair
CHANGED={"R8":"100k","R40":"100k",            # 5.6k: CD4066 Ron no longer matters (decision 6)
 "R12":"6k8","R45":"6k8",                       # 4.7k: caps Iabc at ~1.65 mA (< LM13700 2 mA)
 "R4":"30k1","R38":"30k1",                      # 100k from +15 -> from VREF 5 V, same 0.67 V trigger threshold
 "R13":"12k1","R46":"12k1",                     # 47k from +15 -> from VREF 5 V; with the 5k trim, 10 s sits mid-range (check_281)
 "R29":"9k76","R62":"9k76",                     # 20k: keeps the 9.3 V upper threshold at +-12 V with the 2M2 added
 "R31":"215k","R64":"215k",                     # 1M from +15 -> from VREF, keeps 0.71 V end-of-decay threshold with the 2M2
 "R34":"2k2","R67":"2k2",                       # 470: LED current 16 mA -> ~3 mA
 "C2":"220n","C5":"220n",                       # .05: pulse ~150 us -> ~1 ms (decision 3), with R27/R28 below
 "R27":"33k","R60":"33k","R28":"15k","R61":"15k",   # 22k/10k: same -8.25 V rest bias, longer time constant
 "D4":"BZT52C7V5","D7":"BZT52C7V5",             # 1N5240 10 V: restores Q2 Vds at -12 V
 "R107":"16k5","R111":"16k5","R115":"16k5","R119":"16k5",   # 49.9k from a 15 V pot -> 5 V pot
 "R108":"15k8","R112":"15k8","R116":"15k8","R120":"15k8",   # 47k
 "R103":"3k3",                                  # 1.5k: two LEDs from +12 V
 "RV14":"5k trim","RV47":"5k trim",             # 20k: about x0.3..x6 around the 10 s setting
 "R5":"68k",                                    # 100k: quadrature hold margin at +-12 V in sust mode (B_CMP ~10 V, not ~13.5 V)
 "C101":"47n","C102":"47n"}                     # .05: nearest E-series value

def pair(o):
    """o = 0 for channels A/B (drawing numbers), 200 for C/D."""
    X,Y=("A","B") if o==0 else ("C","D")
    n=lambda r:f"{r[0:2] if r.startswith(('RV','IC')) else r[0]}{int(''.join(c for c in r if c.isdigit()))+o}"
    def a(ref,val,origin="1978",**p):
        v=CHANGED.get(ref,val) if origin=="1978" else val
        add(n(ref) if origin=="1978" else ref,v,origin,**p)
    Q=f"Q{X}{Y}"                                  # quadrature enable (low = quadrature)
    IC2,IC3,IC4,IC7=n("IC2"),n("IC3"),n("IC4"),n("IC7")
    # ---- per-channel core: s = drawing refs for this section ----
    def chan(c,s,top):
        p=lambda x:f"{c}_{x}"
        # knob + CV summing (panel), VREF replaces +15
        a(s["pA"],"10k lin",p1="AGND",p2=p("WA"),p3="VREF",pMP="AGND")     # MP = bushing tabs (shell to AGND)
        a(s["rA_w"],"49.9k",p1=p("WA"),p2=p("NA")); a(s["rA_b"],"47k",p1="VREF",p2=p("WA")); a(s["rA_cv"],"49.9k",p1=p("CVA"),p2=p("NA"))
        a(s["pD"],"10k lin",p1="AGND",p2=p("WD"),p3="VREF",pMP="AGND")
        a(s["rD_w"],"49.9k",p1=p("WD"),p2=p("ND")); a(s["rD_b"],"47k",p1="VREF",p2=p("WD")); a(s["rD_cv"],"49.9k",p1=p("CVD"),p2=p("ND"))
        a(s["R9"],"1k",p1=p("NA"),p2="AGND"); a(s["R10"],"1k",p1=p("ND"),p2="AGND")
        a(s["R8"],"5.6k",p1=p("VB"),p2="AGND")
        # exponential converter + servo
        a(s["Q1"],"PMP5201Y",pB1=p("VB"),pE1=p("E"),pC1=p("QC"),pB2=p("BR"),pE2=p("E"),pC2=p("QG"))
        a(s["Q2"],"MMBF4393",pG=p("QG"),pD=p("E"),pS=p("ZS"))
        a(s["D4"],"1N5240",pA="V-",pK=p("ZS"))
        a(s["R11"],"4.7M",p1=p("QG"),p2="V-"); a(s["R12"],"4.7k",p1="V+",p2=p("E"))
        a(s["R14"],"20k trim",p1="VREF",p2=p("TRW"),p3=p("TRW"))   # end tied to wiper: a lifting wiper cannot open the reference
        a(s["R13"],"47k",p1=p("TRW"),p2=p("BR")); a(s["R15"],"680",p1=p("BR"),p2="AGND")
        a(s["R17"],"4.7k",p1=p("QC"),p2=p("IABC"))
        # OTA input network, error amp, integrator
        a(s["R16"],"680",p1=p("OP"),p2="AGND"); a(s["R18"],"680",p1=p("ON"),p2="AGND")
        a(s["R19"],"47k",p1=p("A"),p2=p("ON")); a(s["R20"],"47k",p1=p("A"),p2=p("AL"))
        a(s["R21"],"4.7k",p1=p("L"),p2=p("P3"))
        a(s["R23"],"470k",p1=p("A"),p2=p("N2")); a(s["R24"],"10k",p1=p("OUT"),p2=p("N2"))
        a(s["R25"],"4.7k",p1=p("P5"),p2="AGND"); a(s["R26"],"4.7k",p1=p("INT"),p2=p("N6"))
        a(s["C1"],"180n",p1=p("INT"),p2=p("OUT"))
        # end-of-cycle comparator, pulse
        a(s["R27"],"22k",p1=p("PD"),p2="AGND"); a(s["R28"],"10k",p1=p("PD"),p2="V-")
        a(s["C2"],"50n",p1=p("CR"),p2=p("PD"))      # series R to *_C added at the end of the file (review F5)
        a(s["D2"],"BAS416",pA=p("PD"),pK=p("PULSE")); a(s["D3"],"BAS416",pA=p("C"),pK=p("CMP"))
        # clamp the negative swing of C2 at about -9.7 V (rest -8.25 V): with the 1 ms pulse the coupling cap
        # would otherwise still be recovering from the end-of-attack edge when a fast decay ends (no pulse, no cycling)
        add(new("D"),"BAS416","new",pA="AGND",pK=p("PDK")); add(new("D"),"BZT52C9V1","new",pA=p("PD"),pK=p("PDK"))
        a(s["R29"],"20k",p1=p("CMP"),p2=p("P10")); a(s["R30"],"49.9k",p1=p("P10"),p2="AGND"); a(s["R31"],"1M",p1="VREF",p2=p("P10"))
        add(new("R"),"2M2","new",p1=p("C"),p2=p("P10"))                       # Dave Brown 2024: clean pulse at long decay
        # LED driver
        a(s["R32"],"22k",p1=p("OUT"),p2=p("LB")); a(s["R33"],"100k",p1=p("LB"),p2="AGND")
        a(s["Q3"],"MMBT3904",pB=p("LB"),pE=p("LE"),pC=p("LED")); a(s["R34"],"470",p1=p("LE"),p2="AGND")
        add(new("D"),"LED","1978",pA="V+",pK=p("LED"))                           # channel lamp (drawn, unnumbered)
        # trigger comparator
        a(s["R1"],"47k",p1=p("N20"),p2=p("TP")); a(s["R2"],"15k",p1=p("TP"),p2="AGND")
        a(s["R3"],"4.7k",p1=p("TN"),p2="AGND"); a(s["R4"],"100k",p1="VREF",p2=p("TN"))
        a(s["R7"],"47k",p1=p("TO"),p2=p("T"))
        # TL074H: A error amp, B integrator, C comparator, D trigger
        a(s["IC1"],"TL074H",p1=p("A"),p2=p("N2"),p3=p("P3"),p4="V+",p5=p("P5"),p6=p("N6"),p7=p("OUT"),
          p8=p("C"),p9=p("OUT"),p10=p("P10"),p11="V-",p12=p("TP"),p13=p("TN"),p14=p("TO"))
        # panel: mode switch, cycle/trans diodes, AC-coupled trigger (Dave Brown Alternative 3)
        sw=new("SW"); add(sw,"SP3T on-on-on","1978",pC=p("N20"),p1=p("SWC"),p2=p("SWT"),p3=p("JTRIG"))
        a(s["Dcyc"],"BAS416",pA=p("PULSE"),pK=p("SWC")); a(s["Dtr"],"BAS416",pA=p("TR"),pK=p("SWT"))
        a(s["R102"],"4.7M",p1=p("TR"),p2="V+"); a(s["C101"],"50n",p1=p("TR"),p2="V+")
        add(new("D"),"BAS416","new",pA=p("ACC"),pK=p("N20"))
        add(new("R"),"1M","new",p1=p("JTRIG"),p2=p("ACC")); add(new("C"),"10n","new",p1=p("JTRIG"),p2=p("ACC"))
        # outputs
        add(new("R"),"1k","new",p1=p("OUT"),p2=p("OJ"))        # 1k: 0805 survives a shorted output (review F6)
        add(new("R"),"100k","new",p1=p("PULSE"),p2="AGND"); add(new("R"),"1k","new",p1=p("PULSE"),p2=p("PJ"))
        add(new("D"),"BZT52C10","new",pA="AGND",pK=p("PJ"))
        for nm,tn in(("JTRIG","AGND"),("CVA","AGND"),("CVD","AGND"),("OJ","NC"),("PJ","NC")):
            add(new("J"),"3.5mm jack","new",pT=p(nm),pTN=tn,pS="AGND")
    top=dict(pA="RV106",rA_w="R107",rA_b="R108",rA_cv="R109",pD="RV110",rD_w="R111",rD_b="R112",rD_cv="R113",
             R9="R9",R10="R10",R8="R8",Q1="Q1",Q2="Q2",D4="D4",R11="R11",R12="R12",R14="RV14",R13="R13",R15="R15",R17="R17",
             R16="R16",R18="R18",R19="R19",R20="R20",R21="R21",R23="R23",R24="R24",R25="R25",R26="R26",C1="C1",
             R27="R27",R28="R28",C2="C2",D2="D2",D3="D3",R29="R29",R30="R30",R31="R31",R32="R32",R33="R33",Q3="Q3",R34="R34",
             R1="R1",R2="R2",R3="R3",R4="R4",R7="R7",IC1="IC1",Dcyc="D101",Dtr="D102",R102="R102",C101="C101")
    bot=dict(pA="RV114",rA_w="R115",rA_b="R116",rA_cv="R117",pD="RV118",rD_w="R119",rD_b="R120",rD_cv="R121",
             R9="R42",R10="R43",R8="R40",Q1="Q4",Q2="Q5",D4="D7",R11="R44",R12="R45",R14="RV47",R13="R46",R15="R48",R17="R50",
             R16="R49",R18="R51",R19="R52",R20="R53",R21="R54",R23="R56",R24="R57",R25="R58",R26="R59",C1="C4",
             R27="R60",R28="R61",C2="C5",D2="D5",D3="D6",R29="R62",R30="R63",R31="R64",R32="R65",R33="R66",Q3="Q6",R34="R67",
             R1="R35",R2="R36",R3="R37",R4="R38",R7="R39",IC1="IC5",Dcyc="D103",Dtr="D104",R102="R105",C101="C102")
    chan(X,top,True); chan(Y,bot,False)
    x=lambda s:f"{X}_{s}"; y=lambda s:f"{Y}_{s}"
    # quadrature cross-coupling: top gets partner state through R6 gated by its G4 (D1);
    # bottom G4 is fed the top state (47k added, Dave Brown) and injects through R41
    a("R5","100k",p1=x("TP"),p2=x("QJ")); a("R6","47k",p1=y("CMP"),p2=x("QJ"))
    a("D1","BAS416",pA=x("QJ"),pK=x("G4")); a("R41","100k",p1=y("G4"),p2=y("TP"))
    add(new("R"),"47k","new",p1=x("CMP"),p2=y("QX"))
    # CD4001 per channel: G1=NOR(L,T) G2=NOR(A,T) G3=NOR(G1,G2)=L G4=NOR(quad,.)
    a("IC3","CD4001B",p1=Q,p2=x("G1"),p3=x("G4"),p4=x("G1"),p5=x("L"),p6=x("T"),p7="AGND",
      p8=x("AL"),p9=x("T"),p10=x("G2"),p11=x("L"),p12=x("G1"),p13=x("G2"),p14="VL")
    a("IC7","CD4001B",p1=y("QX"),p2=Q,p3=y("G4"),p4=y("G1"),p5=y("L"),p6=y("T"),p7="AGND",
      p8=y("AL"),p9=y("T"),p10=y("G2"),p11=y("L"),p12=y("G1"),p13=y("G2"),p14="VL")
    # one CD4066B per pair (drawing: one CD4016B per section): A=decay X, B=attack X, C=attack Y, D=decay Y
    add(IC2,"CD4066B","new",p1=x("ND"),p2=x("VB"),p3=x("VB"),p4=x("NA"),p5=x("L"),p6=y("L"),p7="AGND",
        p8=y("NA"),p9=y("VB"),p10=y("VB"),p11=y("ND"),p12=y("G1"),p13=x("G1"),p14="VL")
    # one LM13700 per pair (drawing: CA3080 per section)
    add(IC4,"LM13700","new",p1=x("IABC"),p2="NC",p3=x("OP"),p4=x("ON"),p5=x("INT"),p6="V-",p7="V-",p8="NC",
        p9="NC",p10="V-",p11="V+",p12=y("INT"),p13=y("ON"),p14=y("OP"),p15="NC",p16=y("IABC"))
    # quadrature switch (local/quadrature; remote dropped) and its two lamps
    sw=new("SW"); add(sw,"SPDT","1978",p1="AGND",p2=f"{Q}14",p3="V+")
    a("R103","1.5k",p1=f"{Q}LK",p2=f"{Q}14")
    l1,l2=new("D"),new("D"); add(l1,"LED","1978",pA="V+",pK=f"{Q}LM"); add(l2,"LED","1978",pA=f"{Q}LM",pK=f"{Q}LK")
    add(new("R"),"47k","new",p1=f"{Q}14",p2=Q)          # 12 V switch level into 10 V CMOS
    for ic in(n("IC1"),n("IC5"),IC4): add(new("C"),"100n","new",p1="V+",p2="AGND"); add(new("C"),"100n","new",p1="AGND",p2="V-")
    for ic in(IC2,IC3,IC7): add(new("C"),"100n","new",p1="VL",p2="AGND")

pair(0); pair(200)
# shared references (replace the drawing's +15 V divider R68/R69 + 741 IC9 + R70/C3 -> 10 V)
add("IC10","LM4040-5.0","new",pK="VR",pA="AGND")
add(new("R"),"1k5","new",p1="V+",p2="VR")
add("IC9","TL072H","new",p1="VRO",p2="VREFN",p3="VR",p4="V-",p5="VR",p6="VLN",p7="VLO",p8="V+")
# isolation R + in-loop feedback: R(fb)*C(fb) = 100 us > 2 x R(iso)*C(load) keeps both buffers well damped (review F3)
r=new("R"); add(r,"33","new",p1="VRO",p2="VREF"); add(new("R"),"10k","new",p1="VREF",p2="VREFN"); add(new("C"),"10n","new",p1="VRO",p2="VREFN")
add(new("C"),"1u","new",p1="VREF",p2="AGND")
add(new("R"),"22","new",p1="VLO",p2="VL")
add("R70","10k","1978",p1="VL",p2="VLN"); add(new("R"),"10k","new",p1="VLN",p2="AGND")   # gain 2 -> VL = 10.0 V; 10k keeps the divider at 0.5 mA
add(new("C"),"10n","new",p1="VLO",p2="VLN"); add("C3","1u","1978",p1="VL",p2="AGND")
# power (206 scheme, 2R2 instead of 10R: ~70 mA would drop 0.7 V and leave too little headroom for VL and the 10.2 V peak)
add(new("J"),"2x5 Eurorack power","new",**{f"p{i}":("-12V" if i<3 else "+12V" if i>8 else "AGND") for i in range(1,11)})
add(new("D"),"B5819W","new",pA="+12V",pK="P12F"); add(new("D"),"B5819W","new",pA="N12F",pK="-12V")
add(new("R"),"2R2","new",p1="P12F",p2="V+"); add(new("R"),"2R2","new",p1="N12F",p2="V-")
add(new("C"),"10u","new",p1="V+",p2="AGND"); add(new("C"),"10u","new",p1="AGND",p2="V-")
add(new("C"),"100n","new",p1="V+",p2="AGND"); add(new("C"),"100n","new",p1="AGND",p2="V-")
# OR'S (original faceplate, bottom right; not on drawing B2810A, designed here, SPEC 2 #6 and 5.5):
# OR_XY = max(X, k*Y), k = level knob on Y. Two precision "super diodes" per pair share one output node,
# feedback from that node, 100k pull-down to V- keeps the winning loop conducting, 1k to the jack like the other outputs.
cnt["RV"]=400; orp={}
for (X,Y),(sx,sy) in zip((("A","B"),("C","D")),((("3","2","1"),("5","6","7")),(("10","9","8"),("12","13","14")))):
    o=f"OR{X}{Y}"
    add(new("RV"),"10k lin","new",p1="AGND",p2=f"{o}_W",p3=f"{Y}_OUT",pMP="AGND")      # level of Y (CW = full)
    for (i_p,i_n,i_o),src,tag in((sx,f"{X}_OUT",X),(sy,f"{o}_W",Y)):
        orp.update({i_p:src,i_n:o,i_o:f"{o}_{tag}"}); add(new("D"),"BAS416","new",pA=f"{o}_{tag}",pK=o)
    add(new("R"),"100k","new",p1=o,p2="V-"); add(new("R"),"1k","new",p1=o,p2=f"{o}_J")
    add(new("J"),"3.5mm jack","new",pT=f"{o}_J",pTN="NC",pS="AGND")
add("IC11","TL074H","new",**{f"p{k}":v for k,v in sorted({**orp,"4":"V+","11":"V-"}.items(),key=lambda kv:int(kv[0]))})
add(new("C"),"100n","new",p1="V+",p2="AGND"); add(new("C"),"100n","new",p1="AGND",p2="V-")
# added after the 2026-11-30 design review (SPEC 5.8); appended here so earlier reference numbers do not move
add(new("C"),"100n","new",p1="V+",p2="AGND"); add(new("C"),"100n","new",p1="AGND",p2="V-")     # IC9 local decoupling
for c in "ABCD":
    add(new("R"),"470","new",p1=f"{c}_C",p2=f"{c}_CR")          # keeps IC1c out of current limit when C2 hits the clamp
    add(new("D"),"BAS416","new",pA="AGND",pK=f"{c}_ACC")        # resets the trigger coupling cap on each falling edge

# board to board (2026-12-03, SPEC 6; pins revised after the 2026-12-04 review): control board (panel parts, trigger network,
# cycle diodes, output / lamp parts, pot loads) and main board (everything else) joined by four 2.54 mm connectors H1-H4 and
# three M2.5 x 11 mm standoffs. Pin header J31-J34 on the control board rear, socket J41-J44 on the main board front; header Jn
# and socket Jn+10 carry the same nets pin for pin. Tables below are seen from the front:
#   H1, H2 (2-row vertical): row k from the top as (left, right). KiCad's PinSocket on F (and PinHeader on B) puts pin 1 on the
#     RIGHT at 0 deg, so row k is pins (2k, 2k-1): 2k-1 right, 2k left (the mirror cannot be built, review F1).
#   H3, H4 (2-row horizontal): column k from the left as (top, bottom) = pins (2k-1, 2k) (socket at 90 deg).
# Every PULSE pin has AGND above, below and across; N20 and WD are apart (review F3). KEY = H3 pin 7: pin pulled from the
# header, socket hole plugged; with H3 6 columns wide any 2.54 mm shift or a 180 deg turn hits it (review F2).
def half(c,pw): return [(f"{c}_N20","AGND"),("AGND",f"{c}_PULSE"),(f"{c}_WA","AGND"),(f"{c}_CVA",f"{c}_WD"),(f"{c}_CVD",f"{c}_OUT"),("AGND",pw)]
B2B={1:half("A","VREF")+half("B","V+"),2:half("C","VREF")+half("D","V+"),
     3:[("AGND","V+"),("AGND","QAB14"),("AGND","AGND"),("NC","AGND"),("AGND","QCD14"),("B_OUT","ORAB_W")],
     4:[("AGND","ORAB_J"),("ORCD_W","AGND"),("D_OUT","AGND"),("AGND","AGND"),("AGND","ORCD_J")]}
VERT={1,2}
for h,tab in B2B.items():
    pins={f"p{i+1}":n for i,n in enumerate(n for t in tab for n in (t[::-1] if h in VERT else t))}
    for base,kind in((30,"pin header"),(40,"socket")): add(f"J{base+h}",f"2x{len(tab)} {kind}","new",**pins)
# standoffs (review F6, user 2026-12-04): the bottom corners are held by H3 / H4 and the middle by H1 / H2, so the two top corners
# get one SMT standoff each: brass nickel-plated M3 x D5.5 x 11 with a D4 x 1.5 locating pin, soldered on the control board rear
# under jack J1 / J5 (pin shorter than the board, nothing reaches the front), M3 x 6 screw from the main board rear. Pads on AGND.
STANDOFF={1:(4.75,20.25),2:(76.25,32.3)}                     # panel mm seen from the front
for k in STANDOFF:
    add(f"MH{k}","M3 SMT standoff","new",p1="AGND"); add(f"MH{10+k}","M3 standoff hole","new",p1="AGND")
# control board V+ decoupling (review F10): lamps and the trigger caps C101.. switch V+ there; one 100n beside each V+ pin of H1 / H2
CTLDEC=[new("C"),new("C")]
for c in CTLDEC: add(c,"100n","new",p1="V+",p2="AGND")
# power lamp (series convention 2026-12-04, README: every module at panel (77.5, 109.25), right edge above the bottom rail):
# white 0805 on the control board front under the same 2 mm light pipe as the channel lamps, 10k from V+ (about 0.9 mA), cathode to AGND
PWRLAMP=[new("R"),new("D")]
add(PWRLAMP[0],"10k","new",p1="V+",p2="PWRL"); add(PWRLAMP[1],"LED","new",pA="PWRL",pK="AGND")

def spec(ref,val):
    if val=="TL074H": return "SOIC-14","TL074HIDR"
    if val=="TL072H": return "SOIC-8","TL072HIDR"
    if val=="LM13700": return "SOIC-16, dual OTA (replaces 2x CA3080)","LM13700MX/NOPB"
    if val=="CD4001B": return "SOIC-14","CD4001BM96"
    if val=="CD4066B": return "SOIC-14 (replaces CD4016B, pin compatible)","CD4066BM96"
    if val=="LM4040-5.0": return "SOT-23, 0.1% (A grade)","LM4040AIM3-5.0"
    if val=="PMP5201Y": return "PNP/PNP matched pair (VBE +-2 mV, hFE +-2%), SOT363-3, pins 1 B1 2 B2 3 C2 4 E2 5 E1 6 C1 (replaces AD821)","PMP5201Y"
    if val=="MMBF4393": return "N-JFET SOT-23, Idss >= 5 mA (replaces 2N4340)","MMBF4393"
    if val=="MMBT3904": return "SOT-23 (replaces 2N1711)","MMBT3904"
    if val=="BAS416": return "low-leakage diode SOD-323 (replaces 1N457)","BAS416"
    if val.startswith("BZT52"): return "zener SOD-123",val
    if val=="B5819W": return "Schottky 40V 1A SOD-123","B5819W"
    if val=="10k lin": return "9 mm vertical pot, 10k linear, 6 mm D shaft, Alpha RV09AF-40-20F-B10K","RV09AF-40-20F-B10K"
    if val=="5k trim": return "25-turn cermet trimmer, top adjust (3296W)","3296W-1-502LF"
    if val=="3.5mm jack": return "mono, switched, vertical THT (= PJ398SM)","WQP518MA"
    if val=="SPDT": return "sub-miniature on-on","Dailywell 2MS1T1B1M2QES"
    if val=="SP3T on-on-on": return ("Salecom T80-T SP3T on-on-on, 1/4-40 bushing, solder lugs soldered through slots in the control board "
                                     "(lug 2 = C, 6 = cycle, 4 = trans, 1 = sust, lugs 3-5 bridged on the board); red cap T1-3"),"T812-SEBQ-T1-3-H"
    if val=="2x5 Eurorack power": return "2x5 2.54 mm shrouded",""
    if val.endswith("pin header"): return f"H{int(ref[1:])-30}: 2.54 mm pin header, vertical THT; control board rear, soldered on its front"+("; pull pin 7 (key)" if ref=="J33" else ""),""
    if val.endswith("socket"): return f"H{int(ref[1:])-40}: 2.54 mm female socket, 8.5 mm body, vertical THT; main board front (stack 11 mm with the header)"+("; plug hole 7 (key)" if ref=="J43" else ""),""
    if val=="M3 SMT standoff": return "control board rear: SMT standoff, brass nickel-plated, M3 internal thread, D5.5 x 11, locating pin D4 x 1.5 (Taobao 655855111684)",""
    if val=="M3 standoff hole": return "main board: M3 hole, M3 x 6 screw into the control board standoff",""
    if ref.startswith("C"):
        # C1/C4 integrator, C2/C5 pulse: PPS film (50V C0G MLCC this large in 1210 is not stocked; C2 sits at ~20 V)
        if val=="180n": return "PPS film 50V, Panasonic ECHU(X) 6041 (2416) SMD, 2%","ECHU1H184GX9"     # the 5% JX9 is not sold
        if val=="220n": return "PPS film 50V, Panasonic ECHU(X) 6041 (2416) SMD, 5%","ECHU1H224JX9"
        if val in("47n","10n"): return "C0G 50V 1206, 5%",""
        if val=="1u": return "X7R 50V 0805 (1u in the smaller size keeps only ~30-50 % at 10 V DC bias)",""
        if ref in CTLDEC: return "X7R 50V 0603 (control board, beside the V+ pin of H1 / H2)",""
        if val=="10u": return "aluminium electrolytic 35V SMD",""
        return "X7R 50V 0603",""
    if ref.startswith("R"):
        if val in("10R","2R2"): return "1% 1206 >=0.25W",""
        if val=="4.7M": return "1% 0805 (expo reference current: keep the area clean, wash the flux)",""
        if val=="2M2": return "1% 0603 (keep the area clean: high impedance)",""
        if val=="470": return "1% 0805 thick film (C2 clamp pulse: ~0.7 W for ~0.1 ms each falling edge)",""
        if ref in OUTR: return "1% 0805 thick film >= 0.125 W (105 mW into a shorted jack)",""
        return "1% 0603",""
    return "",""
def ledspec(pins):   # original faceplate: amber quadrature lamp and red output lamp beside each channel letter
    # 0805 on the panel board between the two OUTS jacks, under a 2 mm light pipe (no room for a 3 mm LED body, SPEC 6)
    if "A=PWRL" in pins: return "white 0805 LED under 2 mm light pipe, power lamp (series position, panel 77.5 / 109.25)",""
    return ("amber 0805 LED under 2 mm light pipe, quadrature lamp (one per channel of the pair)" if "LM" in pins
            else "red 0805 LED under 2 mm light pipe, channel output lamp"),""
OUTR={r[0] for r in rows if r[0][0]=="R" and re.search(r"=(\w_OJ|\w_PJ|OR\w\w_J)(;|$)",r[3])}   # series resistors at the output jacks
for r in rows: r+=list(ledspec(r[3]) if r[1]=="LED" else spec(r[0],r[1]))
p=pathlib.Path(__file__).resolve().parents[1]/"docs/netlist.csv"
with p.open("w",newline="") as f: w=csv.writer(f); w.writerow(["ref","value","origin","pins","spec","mpn"]); w.writerows(rows)
print(len(rows),"parts ->",p)
