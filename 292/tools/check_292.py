"""Check docs/netlist.csv (292): connectivity, channel symmetry, parts vs drawing B2920C,
ideal-op-amp AC response of the three modes, CV driver DC behaviour, logic levels, power budget."""
import csv, math, pathlib, re, sys
from collections import defaultdict, Counter
import numpy as np
P=pathlib.Path(__file__).resolve().parents[1]/"docs/netlist.csv"
parts=[(r["ref"],r["value"],r["origin"],dict(x.split("=") for x in r["pins"].split(";"))) for r in csv.DictReader(P.open())]
byref={p[0]:p for p in parts}
bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
def val(s):
    m=re.match(r"([\d.]+)([kMRpnu])?(\d)?",s)
    return float(m[1]+("."+m[3] if m[3] else ""))*{"k":1e3,"M":1e6,"R":1,"p":1e-12,"n":1e-9,"u":1e-6,None:1}[m[2]]
V=lambda ref:val(byref[ref][1])
CH="ABCD"
# ---------- connectivity ----------
nets=defaultdict(list)
for ref,_,_,pins in parts:
    for p,n in pins.items(): nets[n].append(f"{ref}.{p}")
ok(len(byref)==len(parts),"unique references")
single=[n for n,v in nets.items() if n!="NC" and len(v)<2]; ok(not single,f"no single-pin nets {single}")
# ---------- drawing parts per channel, and channel symmetry ----------
DRAW_R=[2,3,4,7,9,10,11,12,13,14,15,16,25,26,27,28,29]; DRAW_C=[1,3,4,5,6]
for k,c in enumerate(CH):
    o=30*k
    have=all(f"R{i+o}" in byref for i in DRAW_R) and all(f"C{i+o}" in byref for i in DRAW_C) and \
         all(x in byref for x in (f"RV{1+o}",f"RV{8+o}",f"D{1+o}",f"VC{k+1}"))
    ok(have,f"ch {c}: all B2920C section parts present ({len(DRAW_R)} R, {len(DRAW_C)} C, 2 RV, D, VC)")
def norm(c):
    """pins of every discrete part touching a net of channel c, channel suffix removed (ICs and TPs are checked separately)"""
    out=Counter()
    for ref,v,o,p in parts:
        kind=re.match(r"[A-Z]+",ref)[0]
        if kind in("U","TP") or not any(n.endswith("_"+c) for n in p.values()): continue
        out[(kind,v,tuple(sorted((k,re.sub(r"_[ABCD]$","",n)) for k,n in p.items())))]+=1
    return out
base=norm("A")
for c in "BCD": ok(norm(c)==base,f"ch {c} topology identical to ch A")
cnt=Counter(v for r,v,o,_ in parts if o=="1977")
print("  1977 parts by value:",dict(sorted(cnt.items())))
ok(sum(cnt.values())==4*(len(DRAW_R)+len(DRAW_C)+4)+3,"1977 part count = 4 sections + R124/R126/R128")
# ---------- op-amp and switch pinning ----------
for k,c in enumerate(CH):
    u=byref[f"U{k+1}"][3]
    ok((u["1"],u["2"],u["3"],u["7"],u["6"],u["5"],u["8"],u["9"],u["10"],u["4"],u["11"])==
       (f"DRV_{c}",f"SUM_{c}",f"NI9_{c}",f"BUF_{c}",f"FB7_{c}",f"INB_{c}",f"OUT_{c}",f"FB8_{c}",f"NB_{c}","V+","V-"),f"U{k+1} = ch {c} IC9/IC7/IC8")
ok(byref["U10"][3]["3"]=="SUMP" and byref["U10"][3]["2"]=="SUMN" and byref["U10"][3]["6"]=="ALLO","U10 = IC13 sum (control board)")
# ---------- card version: four identical cards, connected only through their headers, each header mated by a socket ----------
HDR={c:(f"J{27+2*k}",f"J{28+2*k}") for k,c in enumerate(CH)}; SOK={c:(f"J{19+2*k}",f"J{20+2*k}") for k,c in enumerate(CH)}
gen=lambda n,c:re.sub(f"_{c}$","_*",n)
def card(c):
    sp={"R29","R59","R89","R119"}
    return {r for r,v,o,p in parts if r not in sp and not r.startswith("J") and (any(n.endswith("_"+c) for n in p.values()) or v==f"X_{c}")}
cards={c:card(c) for c in CH}
pw={c:[r for r,v,o,p in parts if v=="100n" or v=="10u"] for c in CH}
def ctx(c):   # supply decoupling belongs with the IC it sits at: the k-th pair of each kind
    k=CH.index(c); d=[r for r,v,o,p in parts if v=="100n"]; t=[r for r,v,o,p in parts if v=="10u"]
    return {d[2*k],d[2*k+1],d[8+2*k],d[8+2*k+1],d[16+k],t[k]}
for c in CH: cards[c]|=ctx(c)|set(HDR[c])
lines={c:{n for r in cards[c] if not r.startswith("J") for n in byref[r][3].values()}&{n for r,v,o,p in parts if r not in cards[c] and not r.startswith("J") for n in p.values()} for c in CH}
for c in CH:
    hn={n for r in HDR[c] for n in byref[r][3].values()}
    ok(lines[c]<=hn,f"card {c}: every line to the rest of the module is on its headers {sorted(lines[c]-hn)}")
    ok(all(byref[h][3]==byref[s][3] for h,s in zip(HDR[c],SOK[c])),f"card {c}: socket {SOK[c]} pin for pin = header {HDR[c]}")
sig=lambda c:sorted((byref[r][1].replace(f"X_{c}","X_*"),tuple(sorted((k,gen(n,c)) for k,n in byref[r][3].items()))) for r in cards[c] if r[0]!="U" and not r.startswith("J"))
ok(all(sig(c)==sig("A") for c in CH),"the four cards are the same circuit (values and connections, channel suffix aside)")
ok(all(len(cards[c])==len(cards["A"]) for c in CH),f"cards have {len(cards['A'])} parts each")
ok(all(byref[f"U{i}"][3]["13"]==byref[f"U{i}"][3]["14"] and byref[f"U{i}"][3]["12"]=="AGND" for i in (1,2,3,4)),"U1-U4 D spare = follower to AGND (every card the same)")
SWP={1:("3","2","1"),2:("14","15","16"),3:("11","10","9"),4:("6","7","8")}
switches=[]   # (S, D, IN)
for u in (5,6,7,8):
    p=byref[f"U{u}"][3]
    ok((p["4"],p["5"],p["12"],p["13"])==("V-","AGND","VL","V+"),f"U{u} DG412 supplies V-/GND/VL/V+")
    switches+=[(p[s],p[d],p[g]) for s,d,g in SWP.values()]
for c in CH:
    want={(f"SG_{c}","AGND",f"GATE_{c}"),(f"SS_{c}","AGND",f"GATE_{c}"),(f"SC_{c}",f"OUT_{c}",f"LP_{c}")}
    ok(want<=set(switches),f"ch {c}: GATE -> R15 and R16 to AGND, LOPASS -> C4 to OUT")
    u=byref[f"U{5+CH.index(c)}"][3]
    ok({(u[s],u[d],u[g]) for s,d,g in list(SWP.values())[:3]}==want and (u["6"],u["7"],u["8"])==("AGND","AGND","AGND"),f"ch {c}: all three switches in U{5+CH.index(c)}, switch 4 spare (off, to AGND)")
# ---------- AC: audio path, ideal op-amps ----------
CTRL=re.compile(r"^(DRV|SUM|NI9|T|X|LK|W|CVJ|CVC|LP|GATE|LPL|GATEL|SPARE\d)(_[ABCD])?$")
GND={"AGND","LGND","PGND","V+","V-","VL","+12V","-12V","P12F","N12F"}
RON=30.0
def solve(f,src,R,mode):
    """src: channel driven with 1 V at its IN jack (others normalled to AGND); R: each LDR (ohm); mode per channel."""
    w=2j*math.pi*f; E=[]
    for ref,v,o,p in parts:
        ns=list(p.values())
        if any(CTRL.match(n) for n in ns) and not ref.startswith("VC"): continue
        if ref.startswith("VC"): E+=[(p["3"],p["4"],1/R),(p["4"],p["5"],1/R)]
        elif ref[0]=="R" and not ref.startswith("RV") and v!="0R": E.append((p["1"],p["2"],1/val(v)))
        elif ref[0]=="C" and v not in("22u","1u","100n") or ref[0]=="C" and o=="1977": E.append((p["1"],p["2"],w*val(v)))
    for S,D,IN in switches:
        c=IN[-1]; on=(mode=="gate" and IN.startswith("GATE")) or (mode=="lopass" and IN.startswith("LP"))
        if on: E.append((S,D,1/RON))
    N=sorted({n for a,b,_ in E for n in(a,b)}-GND); ix={n:i for i,n in enumerate(N)}
    amps=[(f"INB_{c}",f"FB7_{c}",f"BUF_{c}") for c in CH]+[(f"NB_{c}",f"FB8_{c}",f"OUT_{c}") for c in CH]+[("SUMP","SUMN","ALLO")]
    n=len(N); src_nodes=[f"INJ_{c}" for c in CH]; m=n+len(src_nodes)+len(amps)
    A=np.zeros((m,m),complex); b=np.zeros(m,complex)
    for a,bb,g in E:
        for u,v2 in((a,bb),(bb,a)):
            if u in ix:
                A[ix[u],ix[u]]+=g
                if v2 in ix: A[ix[u],ix[v2]]-=g
    for i,s in enumerate(src_nodes):
        r=n+i; A[ix[s],r]+=1; A[r,ix[s]]=1; b[r]=1 if s[-1]==src else 0
    for i,(pp,nn,o) in enumerate(amps):
        r=n+len(src_nodes)+i; A[ix[o],r]+=1; A[r,ix[pp]]+=1; A[r,ix[nn]]-=1
    x=np.linalg.solve(A,b); return {k:x[i] for k,i in ix.items()}
dB=lambda v:20*math.log10(max(abs(v),1e-15))
fs=np.logspace(0,5.3,400)
def resp(c,R,mode,out=None):
    """gain from IC7 input (after the 1.6 Hz input high-pass) to the output jack"""
    out=out or f"OJ_{c}"; h=np.array([abs((s:=solve(f,c,R,mode))[out]/s[f"INB_{c}"]) for f in fs]); dc=abs((s:=solve(1e-3,c,R,mode))[out]/s[f"INB_{c}"])
    i=np.where(h<dc/math.sqrt(2))[0]; return dB(dc),(fs[i[0]] if len(i) else float("inf")),dB(h.max()/dc)
# Parker & D'Angelo DC gain: g * Ra/(Ra+2Rf); Ra = R26 (combo/lopass) or R26 || (R16+Ron) (gate); g = 1 or 1+R14/R15
R26,R16,R14,R15=V("R26"),V("R16"),V("R14"),V("R15")
def dc_formula(R,mode):
    Ra=R26 if mode!="gate" else 1/(1/R26+1/(R16+RON)); g=1+R14/(R15+RON) if mode=="gate" else 1
    return dB(g*Ra/(Ra+2*R))
print("\nR(each LDR)   LOPASS dc/-3dB/peak        COMBO dc/-3dB/peak         GATE dc/-3dB/peak")
tab={}; worst=0
for R in (1e3,3e3,6e3,10e3,30e3,100e3,300e3,1e6,3e6,10e6):
    row=[resp("A",R,m) for m in("lopass","combo","gate")]; tab[R]=row
    print(f"{R:10.0f}  "+"  ".join(f"{d:+6.1f} {f:8.0f} {p:+4.1f}" for d,f,p in row))
    worst=max(worst,*(abs(d-dc_formula(R,m)) for (d,_,_),m in zip(row,("lopass","combo","gate"))))
ok(worst<0.05,f"DC gain matches Parker & D'Angelo divider formula in all modes (worst {worst:.3f} dB)")
ok(all(tab[R][0][2]>0.9 for R in (3e3,10e3,100e3)),"LOPASS has the Sallen-Key bump (>0.9 dB) at 3k-100k (VTL5C3/2 full open is about 3-5k; at 1k the G-03 150R trims it as the LF13331 did)")
ok(all(any(v=="150" and set(p.values())=={f"C4S_{c}",f"SC_{c}"} for r,v,o,p in parts) for c in CH) and all(any(r==f"C{4+30*k}" and set(p.values())=={f"NA_{c}",f"C4S_{c}"} for r,v,o,p in parts) for k,c in enumerate(CH)),"G-03: C4 reaches its DG412 switch through 150R (IC8 not loaded by C4||C6 through 25 ohm alone)")
ok(all(tab[R][1][2]<0.1 for R in tab),"COMBO has no peak")
g1k={m:dB((s:=solve(1000,"A",10e6,m))["OJ_A"]/s["INB_A"]) for m in("lopass","combo","gate")}
ok(all(v<-40 for v in g1k.values()),"dark (10 Mohm, datasheet minimum) at 1 kHz: "+", ".join(f"{m} {v:.0f} dB" for m,v in g1k.items()))
ok(tab[10e6][2][0]<-60,"GATE at 10 Mohm (dark): < -60 dB")
ok(abs(tab[6e3][2][0])<1.5,f"GATE at 6 kohm (VTL5C3/2 at about 7 mA, PerkinElmer curve): {tab[6e3][2][0]:+.1f} dB, within 1.5 dB of unity")
for c in CH:
    s=solve(1000,c,1e3,"combo"); oth=[dB(s[f"OJ_{d}"]) for d in CH if d!=c]
    ok(abs(dB(s["ALLJ"])-dB(s[f"OJ_{c}"]))<0.05 and (s["ALLJ"]/s[f"OJ_{c}"]).real>0 and max(oth)<-200,
       f"ch {c}: ALL = own output ({dB(s['ALLJ']):+.2f} dB, same polarity), no leak into other outputs")
    ok(abs(s[f"OJ2_{c}"]-s[f"OJ_{c}"])<1e-9*abs(s[f"OJ_{c}"]),f"ch {c}: OUT 2 (R28 1k) = OUT 1 (R27 1k), open-circuit")
# input impedance at 1 kHz: Z = 1 V / I(source) via the R13 || (C3 + R12) network (IC7 input ideal)
w=2j*math.pi*1000; Zin=1/(1/V("R13")+1/(V("R12")+1/(w*V("C3")))); print(f"\nZin 1 kHz: {abs(Zin)/1e3:.1f} k; input HPF: {1/(2*math.pi*V('C3')*V('R12')):.1f} Hz")
# ---------- CV driver (DC): ideal op-amp, LED Vf, ideal zener, op-amp swing ----------
# VF: VTL5C3/2 LED 1.65 V typ / 2.0 V max at 20 mA (PerkinElmer). SW: IC9 sinking ~15 mA; TI SLOS080W gives
# only 0.5 V (2k) headroom, so 10.5 V from a -11.5 V rail (after D143) is an estimate: bench-check V(DRV) (G-07)
VF,VZ,SW,VCC=1.65,3.9,10.5,12.0
R2,R4,R9,R10,R11=V("R2"),V("R4"),V("R9"),V("R10"),V("R11")
def led(vcv,knob,trim):
    """LED current (A) for CV vcv (V) and knob 0..1, trimmer trim (ohm)."""
    iin=vcv/R4+knob*VCC/R2; Rf=R9+trim
    if iin<=0: return 0.0
    vx=iin*Rf
    if vx<VZ: return iin+vx/R10                         # linear region (current feedback)
    return max(0.0,(SW-VF-VZ)/R11)                      # zener clamps X: loop opens, op-amp at the rail
print("\ntrim   knee CV   I@knee   I full open")
for t in(0,10e3,20e3):
    knee=VZ/(R9+t)*R4; print(f"{t/1e3:4.0f}k  {knee:6.2f} V  {led(knee*0.999,0,t)*1e3:5.2f} mA  {led(knee*1.01,0,t)*1e3:5.1f} mA")
k0,k1=VZ/R9*R4,VZ/(R9+20e3)*R4
ok(k1<8<k0 and k1<10<k0,f"trimmer puts the knee anywhere in {k1:.1f}-{k0:.1f} V (covers 8 V and 10 V)")
ifull=(SW-VF-VZ)/R11; ok(10e-3<ifull<20e-3 and (SW-2.0-VZ)/R11>10e-3,f"full-open LED current at +-12 V: {ifull*1e3:.1f} mA (LED Vf max 2.0 V: {(SW-2.0-VZ)/R11*1e3:.1f} mA; VTL5C3/2 LED max 40 mA)")
VP=VCC-0.6-0.4   # worst V+: -12/+12 rail low 0.6 V, D142 + R146 drop 0.4 V (G-06)
kmax=VP*R4/R2; ok(kmax>=10.0,f"OFFSET knob alone (V+ {VP:.1f} V) reaches {kmax:.1f} V equivalent: 10 V and past the mid-trim knee {VZ/(R9+10e3)*R4:.1f} V")
# negative CV: D130.. clamp holds IC9 output at +0.6 V, so LED reverse bias <= 0.6 V
cl=[r for r,v,o,p in parts if v=="1N4148W"]
ok(len(cl)==4 and all(byref[r][3]["A"].startswith("DRV_") and byref[r][3]["K"].startswith("SUM_") for r in cl),"IC9 output clamp diode per channel (LED reverse bias <= 0.6 V on negative CV)")
# ---------- mode logic ----------
VL=5.0; rled=[r for r,v,o,p in parts if v=="1k5"]
ok(VL>=2.4,"logic high = VL 5 V >= DG412 VIH 2.4 V"); print(f"mode LED current {(VL-2.0)/val('1k5')*1e3:.1f} mA each; open line held at 0 V by 10k")
# ---------- design review 2026-11-30 (SPEC 10) ----------
ok(all(byref[f"RV{1+30*k}"][3]["3"]=="V+" and byref[f"RV{1+30*k}"][3]["1"]=="AGND" for k in range(4)),"OFFSET pots: pin 3 (CW end) = V+, clockwise = max as on the panel")
ok(any(p.get("A")=="VL" and p.get("K")=="V+" for r,v,o,p in parts),"VL clamp diode to V+ (VL never above V+ at power-down)")
ok(all(sum(1 for r,v,o,p in parts if v=="100n" and set(p.values())=={"VL","AGND"})==4 for _ in [0]),"one 100n on VL per DG412")
ok(all(any(v=="10M" and set(p.values())=={f"SC_{c}","AGND"} for r,v,o,p in parts) for c in CH),"C4 switch side has a DC path to AGND while LOPASS is off")
ok(all(any(v=="2k2" and set(p.values())=={f"INC_{c}",f"INB_{c}"} for r,v,o,p in parts) for c in CH),"2k2 in series into each IC7 input")
rser=[val(v) for r,v,o,p in parts if set(p.values()) in({"P12F","V+"},{"N12F","V-"})]
ineg=4*4*1.4e-3+4*(SW-VF-VZ)/R11; drop=0.35+ineg*max(rser)
ok(drop<0.6,f"-12 V rail at full load: {ineg*1e3:.0f} mA -> drop {drop:.2f} V (Schottky 0.35 V + {max(rser):.1f} ohm)")
ok(sum(1 for r,v,o,p in parts if v=="10u" and set(p.values())=={"LGND","V-"})==4,"F7: one 10u V- to LGND per TL074H (LED current step returns through LGND)")
# ---------- headroom ----------
SWA=VCC-0.5-0.2   # audio op-amps: rail after D142/D143 about 11.5 V, TL074H output 0.21 V max from the rail at 10k (SLOS080W)
print(f"\nGATE: IC7 gain {1+R14/R15:.0f} -> input clips above +-{SWA/(1+R14/R15):.2f} V (TL074H swing +-{SWA:.1f} V)")
# ---------- power budget (estimate) ----------
iop=4*4*1.4e-3; ipot=4*VCC/10e3; ireg=1e-3+4*(VL-2.0)/1.5e3+4*VL/10e3
pw=[(r,p) for r,v,o,p in parts if v=="PWR LED"]; pr=[val(v) for r,v,o,p in parts if set(p.values())=={"V+","PWRL"}]
ok(len(pw)==1 and pw[0][1]=={"A":"PWRL","K":"LGND"} and len(pr)==1,"power lamp: V+ -> resistor -> LED -> LGND (series power lamp)")
ipwr=(VCC-0.35-3.0)/pr[0]; ok(0.5e-3<ipwr<2e-3,f"power lamp current {ipwr*1e3:.2f} mA (white LED Vf ~3 V)"); ireg+=ipwr
print(f"power (worst case, 4 vactrols full open, one LED per channel, power lamp): +12 V {(iop+ipot+ireg)*1e3:.0f} mA, -12 V {(iop+4*ifull)*1e3:.0f} mA"
      " (LED current returns through IC9 into -12 V)")
print("\nRESULT:", "ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
