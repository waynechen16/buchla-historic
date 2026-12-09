"""Check docs/netlist.csv for the 281: structure, part counts vs drawing B2810A, and behaviour.

Behaviour is simulated with KiCad's bundled libngspice (ctypes). Transistors and diodes are
SPICE device models; the ICs are behavioural (single-pole op-amp clamped 0.12 V from the rails
with 50 ohm output and real supply current (quiescent + load, so the 2R2/Schottky drop shows),
OTA = Iabc*tanh(Vd/2VT), CMOS gates and switches with VL/2 thresholds and clamp diodes).
Usage: python3 -I 281/tools/check_281.py [--quick]
"""
import csv, ctypes, math, pathlib, re, sys, tempfile, os
from collections import defaultdict, Counter
P=pathlib.Path(__file__).resolve().parents[1]/"docs/netlist.csv"
LIB="/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib"
parts=[(r["ref"],r["value"],r["origin"],dict(x.split("=") for x in r["pins"].split(";"))) for r in csv.DictReader(P.open())]
bad=0
def ok(c,m):
    global bad; bad+=not c
    if "--worker" not in sys.argv: print("PASS" if c else "FAIL",m)
    return c

# ---------------- structure ----------------
nets=defaultdict(list)
for ref,_,_,pins in parts:
    for p,n in pins.items(): nets[n].append(f"{ref}.{p}")
ok(len({p[0] for p in parts})==len(parts),"unique references")
single=[n for n,v in nets.items() if n!="NC" and len(v)<2]; ok(not single,f"no single-pin nets {single}")
for ic,pv,pg in(("TL074H","4","11"),("CD4001B","14","7"),("CD4066B","14","7")):
    sup={(p[pv],p[pg]) for r,v,_,p in parts if v==ic}
    ok(sup=={("V+","V-")} if ic=="TL074H" else sup=={("VL","AGND")},f"{ic} supply pins {sup}")
def val(s):
    m=re.fullmatch(r"([\d.]+)([pnumkMR]?)(\d*)",s.split()[0])
    num=float(m[1]+("."+m[3] if m[3] else "")); return num*{"p":1e-12,"n":1e-9,"u":1e-6,"m":1e-3,"k":1e3,"M":1e6,"R":1,"":1}[m[2]]
# drawing B2810A per section (x2 sections x2 pairs): resistor/cap counts of parts still fitted
orig=Counter(r[0] for r,v,o,_ in parts if o=="1978")
nR=sum(1 for r,v,o,_ in parts if o=="1978" and r[0]=="R" and not r.startswith("RV"))
nC=sum(1 for r,v,o,_ in parts if o=="1978" and r[0]=="C")
# per pair: board R1-R67 minus R22,R55 (not fitted) and trims R14,R47 (RV) = 63; R68/R69 replaced by LM4040, R70 kept once
# panel R101-R121 minus R101,R104 (removed, Alt 3) and the 4 pots (now RV) = 15
ok(nR==2*63+1+2*15,f"drawing resistors fitted: {nR} (2x63 board + R70 + 2x15 panel; trims R14/R47 are RV)")
ok(nC==2*4+1+2*2,f"drawing capacitors fitted: {nC} (C1,C2,C4,C5 x2 + C3 + C101,C102 x2)")
ok(sum(1 for r,v,o,_ in parts if r.startswith("RV") and "lin" in v)==10,"10 panel pots (8 attack/decay + 2 OR'S level)")
PT={r:(v,p) for r,v,o,p in parts}; hs=sorted(r for r,(v,p) in PT.items() if v.endswith("pin header"))
bb=[r for r in hs if PT.get(f"J{int(r[1:])+10}")!=(PT[r][0].replace("pin header","socket"),PT[r][1])]
ok(hs==[f"J{30+h}" for h in range(1,5)] and not bb,f"board to board: pin headers {hs}, each with socket J(n+10) on the same nets pin for pin; wrong {bb}")
jt=Counter(p["TN"] for r,v,_,p in parts if v=="3.5mm jack"); ok(jt=={"AGND":12,"NC":10},f"22 jacks: 12 inputs (normalled to AGND), 8 channel outputs + 2 OR'S {dict(jt)}")

# ---------------- SPICE ----------------
class Ng:
    def __init__(s):
        s.L=ctypes.CDLL(LIB); s.out=[]
        F=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_void_p)
        E=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_int,ctypes.c_bool,ctypes.c_bool,ctypes.c_int,ctypes.c_void_p)
        s.cb=(F(lambda t,i,p:s.out.append(t.decode(errors="replace")) or 0),F(lambda t,i,p:0),E(lambda *a:0))
        s.L.ngSpice_Init(s.cb[0],s.cb[1],s.cb[2],None,None,None,None)
    def run(s,lines,vecs,f):
        s.out.clear(); s.L.ngSpice_Command(b"remcirc"); s.L.ngSpice_Command(b"destroy all")
        arr=(ctypes.c_char_p*(len(lines)+1))(*[l.encode() for l in lines],None); s.L.ngSpice_Circ(arr)
        s.L.ngSpice_Command(b"run"); s.L.ngSpice_Command(("wrdata "+f+" "+" ".join(vecs)).encode())
        err=[o for o in s.out if ("rror" in o and "Warning" not in o) or "too small" in o]
        if err or not os.path.exists(f): raise RuntimeError("ngspice: "+" | ".join(err[-4:] or s.out[-6:]))
        rows=[list(map(float,l.split())) for l in open(f) if l.strip()]; os.remove(f)
        if not rows: raise RuntimeError("ngspice: no data")
        t=[r[0] for r in rows]; return t,{v:[r[2*i+1] for r in rows] for i,v in enumerate(vecs)}
import json, subprocess
if "--worker" in sys.argv:          # child: read {"lines","vecs","f"} from stdin, write the data as JSON
    q=json.load(sys.stdin); t,d=Ng().run(q["lines"],q["vecs"],q["f"]); json.dump({"t":t,"d":d},sys.stdout); sys.exit(0)
TMP=tempfile.mkdtemp()
class NgProc:
    def run(s,lines,vecs,f,timeout=45):
        try: r=subprocess.run([sys.executable,"-I",__file__,"--worker"],input=json.dumps({"lines":lines,"vecs":vecs,"f":f}),
                              capture_output=True,text=True,timeout=timeout)
        except subprocess.TimeoutExpired: raise RuntimeError("ngspice: timeout")
        if r.returncode: raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "ngspice: worker failed")
        o=json.loads(r.stdout); return o["t"],o["d"]
ng=NgProc()

MODELS="""
.model DSW D(IS=1e-11 N=1.5 RS=1 CJO=2p BV=80)
.model DZ75 D(IS=1e-12 N=1.5 RS=5 BV=7.5 IBV=5m)
.model DZ10 D(IS=1e-12 N=1.5 RS=5 BV=10 IBV=5m)
.model DZ91 D(IS=1e-12 N=1.5 RS=5 BV=9.1 IBV=5m)
.model DREF D(IS=1e-14 N=1 RS=0.1 BV=5.0 IBV=1m NBV=0.2)
.model DLED D(IS=1e-19 N=2 RS=5)
.model DSCH D(IS=1e-6 N=1.1 RS=0.05)
.model DCL D(IS=1e-12 N=1)
.model DX D(IS=1e-15 N=1)
.model QP PNP(IS=1.41f XTI=3 EG=1.11 VAF=18.7 BF=180.7 NE=1.5 IKF=80m XTB=1.5 BR=4.977 NC=2 RC=2.5 CJC=9.728p MJC=.5776 VJC=.75 FC=.5 CJE=8.063p MJE=.3677 VJE=.75 TR=33.42n TF=179.3p ITF=.4 VTF=4 XTF=6 RB=10)
.model QN NPN(IS=6.734f XTI=3 EG=1.11 VAF=74.03 BF=416.4 NE=1.259 ISE=6.734f IKF=66.78m XTB=1.5 BR=.7371 NC=2 RC=1 CJC=3.638p MJC=.3085 VJC=.75 FC=.5 CJE=4.493p MJE=.2593 VJE=.75 TR=239.5n TF=301.2p ITF=.4 VTF=4 XTF=2 RB=10)
.subckt OPA inp inn out vp vn
B1 0 x I=0.064*tanh(1.5625*(V(inp)-V(inn)))
R1 x 0 1e6
C1 x 0 3.2n
Eh hi 0 vp 0 1
Vh hi hl 0.82
El lo 0 vn 0 1
Vl ll lo 0.82
Dh x hl DX
Dl ll x DX
E1 o 0 x 0 1
Vs o o2 0
Ro o2 out 50
* supply current: TL07xH quiescent 0.94 mA per amplifier, output current taken from the rail it flows from
Iq vp vn 0.94m
Bp vp 0 I=max(i(Vs),0)
Bn 0 vn I=max(-i(Vs),0)
.ends
* same amplifier without supply current: used when nets are forced (a forced op-amp output would fight
* the force source and pull its rail, which the real circuit never does)
.subckt OPAI inp inn out vp vn
B1 0 x I=0.064*tanh(1.5625*(V(inp)-V(inn)))
R1 x 0 1e6
C1 x 0 3.2n
Eh hi 0 vp 0 1
Vh hi hl 0.82
El lo 0 vn 0 1
Vl ll lo 0.82
Dh x hl DX
Dl ll x DX
E1 o 0 x 0 1
Ro o out 50
.ends
.subckt OTA inp inn out iabc vn
Dab iabc ya DCL
Vb ya vn 1.2
Bo 0 out I=i(Vb)*tanh((V(inp)-V(inn))/0.0514)
.ends
.subckt NOR a b y vdd
Da1 a vdd DCL
Da2 0 a DCL
Db1 b vdd DCL
Db2 0 b DCL
By yi 0 V=V(vdd)*(1-0.5*(1+tanh((V(a)-V(vdd)/2)/0.15)))*(1-0.5*(1+tanh((V(b)-V(vdd)/2)/0.15)))
Ro yi y 300
Cy y 0 10p
.ends
.subckt ASW a b ctl vdd
Dc1 ctl vdd DCL
Dc2 0 ctl DCL
Bs a b I=(V(a)-V(b))*(1e-10+0.008*0.5*(1+tanh((V(ctl)-V(vdd)/2)/0.2)))
.ends
"""
GATES={"CD4001B":[("1","2","3"),("5","6","4"),("8","9","10"),("12","13","11")]}
AMPS={"TL074H":[("3","2","1"),("5","6","7"),("10","9","8"),("12","13","14")],"TL072H":[("3","2","1"),("5","6","7")]}
SUP={"TL074H":("4","11"),"TL072H":("8","4")}
IQ_OTA=0.6e-3     # LM13700 supply current per amplifier besides Iabc (datasheet ~1.3 mA per package at low Iabc)
SWS=[("1","2","13"),("4","3","5"),("8","9","6"),("11","10","12")]
def nn(n): return "0" if n=="AGND" else n.replace("+","P").replace("-","N").lower()
def spice(knob=None,trim=None,mode=None,quad=None,drive=None,load=True,vsup=12.0,jfet=(-1.5,4e-3),tran=("50u",0,"200u"),force=None,ramp="1m",extra=()):
    """knob: {pot ref: 0..1 (1 = CW = slow)}; trim: {trim ref: 0..1 of its resistance in circuit};
    mode: {chan: 'cycle'|'trans'|'sust'}; quad: {'AB':bool,'CD':bool}; drive: {net: spice source spec}."""
    knob=knob or {}; trim=trim or {}; mode=mode or {}; quad=quad or {}; drive=drive or {}
    L=["* 281",".option rshunt=1e12 method=gear reltol=1e-3 abstol=1e-11 itl4=200",*MODELS.strip().splitlines(),
       f".model JF NJF(VTO={jfet[0]} BETA={jfet[1]} LAMBDA=0.01 CGS=3p CGD=3p)",
       f"Vp p12v 0 pwl(0 0 {ramp} {vsup})",f"Vn n12v 0 pwl(0 0 {ramp} {-vsup})"]
    k=0
    for ref,v,o,p in parts:
        k+=1; P={a:nn(b) for a,b in p.items()}
        if ref.startswith("RV"):
            R=val(v)
            if "trim" in v: L.append(f"R{ref} {P['1']} {P['2']} {max(R*trim.get(ref,.5),1)}")
            else:
                t=knob.get(ref,.5); L+= [f"R{ref}a {P['1']} {P['2']} {max(R*t,1)}",f"R{ref}b {P['2']} {P['3']} {max(R*(1-t),1)}"]
        elif ref[0]=="R": L.append(f"{ref} {P['1']} {P['2']} {val(v)}")
        elif ref[0]=="C": L.append(f"{ref} {P['1']} {P['2']} {val(v)}")
        elif ref[0]=="D":
            m={"BAS416":"DSW","BZT52C7V5":"DZ75","BZT52C10":"DZ10","BZT52C9V1":"DZ91","LED":"DLED","B5819W":"DSCH"}[v]
            L.append(f"{ref} {P['A']} {P['K']} {m}")
        elif v=="PMP5201Y": L+= [f"Q{ref}a {P['C1']} {P['B1']} {P['E1']} QP",f"Q{ref}b {P['C2']} {P['B2']} {P['E2']} QP"]
        elif v=="MMBT3904": L.append(f"Q{ref} {P['C']} {P['B']} {P['E']} QN")
        elif v=="MMBF4393": L.append(f"J{ref} {P['D']} {P['G']} {P['S']} JF")
        elif v=="LM4040-5.0": L.append(f"D{ref} {P['A']} {P['K']} DREF")
        elif v in AMPS:
            for i,(a,b,c) in enumerate(AMPS[v]): L.append(f"X{ref}_{i} {P[a]} {P[b]} {P[c]} {P[SUP[v][0]]} {P[SUP[v][1]]} {'OPAI' if force else 'OPA'}")
        elif v=="LM13700":
            L+= [f"X{ref}a {P['3']} {P['4']} {P['5']} {P['1']} {P['6']} OTA",f"X{ref}b {P['14']} {P['13']} {P['12']} {P['16']} {P['6']} OTA",
                 f"I{ref}q {P['11']} {P['6']} {2*IQ_OTA}"]
        elif v=="CD4001B":
            for i,(a,b,c) in enumerate(GATES[v]): L.append(f"X{ref}_{i} {P[a]} {P[b]} {P[c]} {P['14']} NOR")
        elif v=="CD4066B":
            for i,(a,b,c) in enumerate(SWS): L.append(f"X{ref}_{i} {P[a]} {P[b]} {P[c]} {P['14']} ASW")
        elif v=="3.5mm jack":
            t=p["T"]
            if t in drive: L.append(f"V{ref} {P['T']} 0 {drive[t]}")
            elif p["TN"]=="AGND": L.append(f"R{ref} {P['T']} 0 1")
            elif load: L.append(f"R{ref} {P['T']} 0 100k")
        elif v=="SP3T on-on-on":
            ch=p["C"][0]; th={"cycle":"1","trans":"2","sust":"3"}[mode.get(ch,"trans")]; L.append(f"R{ref} {P['C']} {P[th]} 1")
        elif v=="SPDT":
            pr="AB" if p["2"].startswith("QAB") else "CD"
            if quad.get(pr):     # switched to quadrature 5 ms before T0, after the power-up reset (like flipping it at rest)
                L+= [f"S{ref}q {P['2']} {P['1']} qon 0 SWRST",f"S{ref}l {P['2']} {P['3']} qoff 0 SWRST"]
            else: L.append(f"R{ref} {P['2']} {P['3']} 1")
        elif v=="2x5 Eurorack power": L+= [f"R{ref}a {P['1']} n12v 0.05",f"R{ref}b {P['10']} p12v 0.05"]
        elif v.endswith(("pin header","socket","standoff hole","SMT standoff")): pass          # board to board: both halves on the same nets
        else: raise SystemExit(f"no model for {ref} {v}")
    for i,(n_,v_) in enumerate((force or {}).items()): L.append(f"VF{i} {nn(n_)} 0 dc {v_}")
    # simulation only: hold every latch reset (G2 high) for the first 5 ms of the power-up ramp so each run starts at rest
    L+= [".model SWRST SW(VT=0.5 VH=0.1 RON=10 ROFF=1e12)","Vrst rst 0 pwl(0 1 5m 1 5.1m 0)",
         f"Vqon qon 0 pwl(0 0 {T0-5e-3} 0 {T0-4.9e-3} 1)",f"Vqoff qoff 0 pwl(0 1 {T0-5e-3} 1 {T0-4.9e-3} 0)"]+[f"S{c}rst {c.lower()}_g2 vl rst 0 SWRST" for c in "ABCD" if f"{c}_G2" not in (force or {})]
    L+= list(extra)
    L.append(f".tran {tran[0]} {tran[1]+T0} 0 {tran[2]} uic")   # power-up transient: supplies ramp, stimuli start at T0
    L.append(".end"); return L
T0=0.04
def sim(vecs,f,**k):
    """power-up transient; if ngspice gives up during the supply ramp, retry with another ramp time"""
    for r in("1m","3m","0.5m","7m","2m"):
        try:
            if os.environ.get("CHECK281_TRACE"): print("   sim",r,{x:y for x,y in k.items() if x!="drive"},file=sys.stderr,flush=True)
            return ng.run(spice(ramp=r,**k),vecs,os.path.join(TMP,f))
        except RuntimeError as e: err=e
    raise err
def op(vecs,**k):
    """settled values: power-up transient of T0, last sample (more robust than .op with the CMOS latches)"""
    t,d=sim(vecs,"op.txt",**k); return {v:d[v][-1] for v in vecs}
def tr(vecs,step,stop,maxstep,**k):
    t,d=sim(vecs,"tr.txt",tran=(step,stop,maxstep),**k)
    i0=next(i for i,x in enumerate(t) if x>=T0-1e-3); return [x-T0 for x in t[i0:]],{v:y[i0:] for v,y in d.items()}
def pulse(amp,width,delay=1e-3): return f"pulse(0 {amp} {T0+delay} 1u 1u {width} 1)"
def cross(t,y,lev,rising=True,after=0):
    for i in range(1,len(t)):
        if t[i]<after: continue
        if (y[i-1]<lev<=y[i]) if rising else (y[i-1]>lev>=y[i]):
            return t[i-1]+(lev-y[i-1])*(t[i]-t[i-1])/(y[i]-y[i-1])
    return None
R17=val(next(v for r,v,o,p in parts if r=="R17"))
C1=val(next(v for r,v,o,p in parts if r=="C1"))
quick="--quick" in sys.argv
print("\n--- static (DC) ---")
V=op(["v(vref)","v(vl)","v(vp)","v(vn)"])
ok(abs(V["v(vref)"]-5)<.05 and abs(V["v(vl)"]-10)<.15,f"VREF {V['v(vref)']:.3f} V, VL {V['v(vl)']:.3f} V (rails {V['v(vp)']:.2f} / {V['v(vn)']:.2f})")
def ia(**k):
    """attack-phase Iabc of channel A: latch forced to attack (L=VL, G1=0), output settles at the top"""
    d=op(["v(a_qc)","v(a_iabc)","v(a_out)","v(a_l)"],force={"A_L":"{V}".format(V=10.0),"A_G1":"0","A_T":"10"},**k); return (d["v(a_qc)"]-d["v(a_iabc)"])/R17,d
i0,d=ia(knob={"RV106":0},drive={"A_CVA":"dc -10"})
ok(i0<1.8e-3,f"Iabc max (attack 0, CV -10 V) {i0*1e3:.2f} mA < 1.8 mA (LM13700 2 mA)")
ok(10.0<d["v(a_out)"]<10.35,f"top level {d['v(a_out)']:.3f} V (target VL x 48/47)")
r=[ia(knob={"RV106":.6},drive={"A_CVA":f"dc {c}"})[0] for c in(0,1)]
ok(1.9<r[0]/r[1]<2.3,f"CV: +1 V lengthens time x{r[0]/r[1]:.2f} (drawing x2.1)")
# calibrate RV14 so attack knob CW = 10 s, from Iabc (k = measured/ideal ratio found below)
def trim_for(target_i,**k):
    lo,hi=0.0,1.0
    for _ in range(14):
        m=(lo+hi)/2; i=ia(knob={"RV106":1},trim={"RV14":m},**k)[0]
        lo,hi=(m,hi) if i>target_i else (lo,m)      # more trim resistance -> lower ref base -> less current
    return round((lo+hi)/2,3),i
print("\n--- transient: transient mode, timing vs knob (channel A) ---")
# shape factor: attack time / (C1*Vpeak/Iabc), from a fast run
tt,_=trim_for(C1*10.21/10.0)
kn=.45; ia45=ia(knob={"RV106":kn,"RV110":kn},trim={"RV14":tt})[0]; tp=C1*10.21/ia45
t,d=tr(["v(a_out)","v(a_pj)"],"20u",3*tp+.01,"50u",knob={"RV106":kn,"RV110":kn},trim={"RV14":tt},drive={"A_JTRIG":pulse(5,"2m")})
ta=next(t[i] for i in range(len(t)) if d["v(a_out)"][i]==max(d["v(a_out)"]))-1e-3
kf=ta/(C1*10.21/ia45); print(f"     attack {ta*1e3:.2f} ms at knob {kn}, Iabc {ia45*1e6:.1f} uA, shape factor {kf:.3f}")
ok(.9<kf<1.15,"attack is a near-linear ramp (time ~ C1*V/Iabc)")
tt,i10=trim_for(C1*10.21*kf/10.0); ok(.15<tt<.85,f"RV14 sets 10 s at {tt*100:.0f}% of its range (room both ways)")
TR={"RV14":tt}
for x in(0,.3,.5,.7,.9):
    i=ia(knob={"RV106":x},trim=TR)[0]; print(f"     knob {x:.1f}: Iabc {i*1e6:9.3f} uA -> attack {kf*C1*10.21/i*1e3:9.2f} ms")
imin=ia(knob={"RV106":0},trim=TR)[0]; ok(kf*C1*10.21/imin<1.5e-3,f"shortest attack {kf*C1*10.21/imin*1e3:.2f} ms (drawing spec 1 ms)")
t10,d10=tr(["v(a_out)"],"1m",11,"5m",knob={"RV106":1,"RV110":0},trim=TR,drive={"A_JTRIG":pulse(5,"2m")})
y=d10["v(a_out)"]; i=max(range(len(y)),key=lambda j:y[j])
ok(abs(t10[i]-1e-3-10)<.3,f"full transient: attack at knob CW = {t10[i]-1e-3:.2f} s")
# end-of-decay pulse, comparator thresholds
pk=max(d["v(a_pj)"]); t1=cross(t,d["v(a_pj)"],5); t2=cross(t,d["v(a_pj)"],5,False,t1 or 0)
ok(t1 is not None and t2 and .7e-3<t2-t1<1.4e-3 and 9<pk<10.8,f"pulse out {pk:.2f} V peak, {((t2 or 0)-(t1 or 0))*1e3:.2f} ms above 5 V")
td=cross(t,d["v(a_out)"],.75,False,ta)
ok(td and t1 and abs(t1-td)<2e-3,f"pulse at end of decay (out crosses 0.75 V at {td*1e3 if td else 0:.1f} ms, pulse at {t1*1e3 if t1 else 0:.1f} ms)")
# pulse into a 10k Eurorack input (the jack model already has 100k; 11.1k in parallel makes 10k)
t,d=tr(["v(a_pj)"],"10u",.08,"20u",knob={"RV106":.3,"RV110":.3},trim=TR,drive={"A_JTRIG":pulse(5,"2m")},extra=["Rload a_pj 0 11.11k"])
y=d["v(a_pj)"]; w=lambda lev:(lambda a:((cross(t,y,lev,False,a) or 0)-a) if a else 0)(cross(t,y,lev))
ok(max(y)>9.5 and w(5)>.5e-3 and w(2.5)>.9e-3,f"pulse into 10k: {max(y):.2f} V peak, {w(5)*1e3:.2f} ms above 5 V, {w(2.5)*1e3:.2f} ms above 2.5 V")
print("\n--- trigger input (AC coupled) ---")
for amp,want in((5,True),(10,True),(2.5,False)):
    t,d=tr(["v(a_out)"],"20u",.03,"50u",knob={"RV106":.3,"RV110":.3},trim=TR,drive={"A_JTRIG":pulse(amp,"5m")})
    ok((max(d["v(a_out)"])>9)==want,f"{amp} V gate {'triggers' if want else 'ignored'} (peak {max(d['v(a_out)']):.2f} V)")
t,d=tr(["v(a_out)"],"50u",.4,"200u",knob={"RV106":.4,"RV110":.4},trim=TR,drive={"A_JTRIG":pulse(10,"200m")})
tf=cross(t,d["v(a_out)"],5,False); ok(tf and tf<.1,f"transient ignores a long gate: decay starts at {tf*1e3 if tf else 0:.1f} ms (gate 200 ms)")
print("\n--- sustain ---")
t,d=tr(["v(a_out)"],"50u",.4,"200u",mode={"A":"sust"},knob={"RV106":.4,"RV110":.4},trim=TR,drive={"A_JTRIG":pulse(5,"200m")})
tf=cross(t,d["v(a_out)"],9,False); ok(tf and .2<tf<.215,f"sustain holds until gate ends: falls below 9 V at {tf*1e3 if tf else 0:.1f} ms")
print("\n--- cycle ---")
for x,lo,hi in((0,250,700),(.45,1/(3*ta)*.7,1/(2*ta)*1.3)):
    t,d=tr(["v(a_out)"],"10u",.5 if x else .05,"20u",mode={"A":"cycle"},knob={"RV106":x,"RV110":x},trim=TR,drive={"A_JTRIG":pulse(5,"1m")})
    y=d["v(a_out)"]; c=[t[i] for i in range(1,len(t)) if y[i-1]<5<=y[i]]
    f=(len(c)-2)/(c[-1]-c[1]) if len(c)>3 else 0
    ok(lo<f<hi,f"cycle at knobs {x}: {f:.1f} Hz over {len(c)} periods (vintage unit measured just over 160 Hz)")
t,d=tr(["v(a_out)"],"10u",.05,"20u",mode={"A":"cycle"},knob={"RV106":0,"RV110":0},trim=TR,drive={"A_JTRIG":pulse(5,"1m")},extra=["Rload a_pj 0 100"])
y=d["v(a_out)"]; c=[t[i] for i in range(1,len(t)) if y[i-1]<5<=y[i]]
ok(len(c)>15,f"cycle unaffected by a shorted PULSE jack (100 ohm): {len(c)} periods in 50 ms (feedback taken before the 1k)")
print("\n--- quadrature A/B (both transient, trigger A once) ---")
t,d=tr(["v(a_out)","v(b_out)"],"50u",.6,"200u",quad={"AB":True},knob={k:.45 for k in("RV106","RV110","RV114","RV118")},
       trim={"RV14":tt,"RV47":tt},drive={"A_JTRIG":pulse(5,"2m")})
A,B=d["v(a_out)"],d["v(b_out)"]
aT=cross(t,A,9.5); bS=cross(t,B,.5); bT=cross(t,B,9.5); aD=cross(t,A,9.5,False,aT or 0); aE=cross(t,A,.5,False,aD or 0); bD=cross(t,B,9.5,False,bT or 0)
ev=[aT,bS,bT,aD,aE,bD]; print("     A top %.1f, B starts %.1f, B top %.1f, A decays %.1f, A ends %.1f, B decays %.1f ms"%tuple((x or 0)*1e3 for x in ev))
ok(None not in ev and abs(bS-aT)<3e-3 and abs(aD-bT)<5e-3 and abs(bD-aE)<5e-3,"sequence: A top -> B rises; B top -> A decays; A ends -> B decays")
t,d=tr(["v(b_out)"],"50u",.3,"200u",quad={"AB":False},knob={k:.45 for k in("RV106","RV110","RV114","RV118")},trim={"RV14":tt,"RV47":tt},drive={"A_JTRIG":pulse(5,"2m")})
ok(max(d["v(b_out)"])<.5,"quadrature off: B stays idle")
print("\n--- OR'S: out = max(A, level x B) ---")
KO=100e3/(100e3+val(next(v for r,v,o,p in parts if r=="R433")))
for a_,b_,k_ in((7,3,1),(2,8,1),(2,8,.5),(0,0,1),(10.2,0,1),(1,10.2,1)):
    want=max(a_,k_*b_)*KO          # output resistor into the 100k jack load
    g=op(["v(orab_j)","v(orcd_j)"],knob={"RV401":k_,"RV402":k_},force={"A_OUT":a_,"B_OUT":b_,"C_OUT":b_,"D_OUT":a_})
    ok(abs(g["v(orab_j)"]-want)<.03 and abs(g["v(orcd_j)"]-max(b_,k_*a_)*KO)<.03,
       f"A {a_}, B {b_}, level {k_}: A|B {g['v(orab_j)']:.3f} V (want {want:.3f}), C|D {g['v(orcd_j)']:.3f} V")
t,d=tr(["v(a_out)","v(b_out)","v(orab_j)"],"50u",.6,"200u",quad={"AB":True},knob={**{k:.45 for k in("RV106","RV110","RV114","RV118")},"RV401":1},
       trim={"RV14":tt,"RV47":tt},drive={"A_JTRIG":pulse(5,"2m")})
e=max(abs(o-max(a,b)*KO) for a,b,o in zip(d["v(a_out)"],d["v(b_out)"],d["v(orab_j)"]))
ok(e<.05,f"quadrature A/B envelope: A|B follows max(A, B) within {e*1e3:.1f} mV")
print("\n--- supply and references (review 2026-11-30, SPEC 5.8) ---")
d=op(["v(vp)","v(vn)"]); print(f"     at rest: V+ {d['v(vp)']:.2f} V, V- {d['v(vn)']:.2f} V")
g5={f"{c}_JTRIG":f"pwl(0 0 {T0} 0 {T0+1e-5} 5)" for c in "ABCD"}
for vs in(11.4,12.0):
    t,d=tr(["v(vp)","v(vl)","v(a_out)","v(d_out)","v(orab_j)","v(orcd_j)"],"1m",.08,"1m",mode={c:"sust" for c in "ABCD"},
           knob={"RV106":.2,"RV114":.2,"RV306":.2,"RV314":.2},trim=TR,drive=g5,vsup=vs)
    e={k:v[-1] for k,v in d.items()}
    ok(abs(e["v(vl)"]-10)<.1 and e["v(a_out)"]>10 and e["v(d_out)"]>10 and e["v(orab_j)"]>10*KO and e["v(orcd_j)"]>10*KO,
       f"rails {vs} V, all four channels held at the top: V+ {e['v(vp)']:.2f}, VL {e['v(vl)']:.3f}, A {e['v(a_out)']:.2f}, D {e['v(d_out)']:.2f}, "
       f"A|B {e['v(orab_j)']:.2f}, C|D {e['v(orcd_j)']:.2f} V")
for net,nom in(("vl",10),("vref",5)):
    t,d=tr([f"v({net})"],"2u",.004,"5u",extra=[f"Istep {net} 0 pulse(0 3m {T0+1e-3} 1u 1u 1m 1)"])
    y=d[f"v({net})"]; seg=[b for a,b in zip(t,y) if 1e-3<=a<=1.9e-3]; fin=seg[-1]; i=seg.index(min(seg))
    dip=fin-seg[i]; over=max(seg[i:])-fin
    ok(dip<.1 and over<.1*dip,f"{net.upper()} under a 3 mA load step: dip {dip*1e3:.1f} mV, overshoot on recovery {over*1e3:.1f} mV (no ringing)")
print("\n--- quadrature with A in sust (gate gone, A_N20 at 0 V: least hold margin) ---")
rv=lambda ref:val(next(v for r,v,o,p in parts if r==ref)); TN=5*rv("R3")/(rv("R3")+rv("R4"))
for vs in(11.4,12.6):
    t,d=tr(["v(a_out)","v(b_out)","v(a_tp)"],"50u",.25,"200u",mode={"A":"sust"},quad={"AB":True},knob={k:.3 for k in("RV106","RV110","RV114","RV118")},
           trim={"RV14":tt,"RV47":tt},drive={"A_JTRIG":pulse(5,"2m")},vsup=vs)
    A,B=d["v(a_out)"],d["v(b_out)"]; aT=cross(t,A,9.5); bT=cross(t,B,9.5); b8=cross(t,B,8); aD=cross(t,A,9.5,False,aT or 0)
    hold=min(x for q,x in zip(t,d["v(a_tp)"]) if aT+2e-3<q<b8) if aT and b8 else 0
    # aD vs bT: B's upper comparator threshold follows V+ (8.4 V at 11.4 V rails .. 9.4 V at 12.6 V, as on the drawing), SPEC 5.8
    ok(aT and bT and aD and hold-TN>.15 and abs(aD-bT)<2e-3,f"rails {vs} V: A_TP holds {hold:.3f} V vs threshold {TN:.3f} V; A leaves the top {((aD or 0)-(bT or 0))*1e3:+.1f} ms from B top")
print("\n--- retrigger (trigger coupling cap reset by its clamp diode) ---")
for per in("4m","8m"):
    t,d=tr(["v(a_out)"],"10u",.1,"20u",knob={"RV106":0,"RV110":0},trim=TR,drive={"A_JTRIG":f"pulse(0 5 {T0+1e-3} 1u 1u 2m {per})"})
    y=d["v(a_out)"]; n=sum(1 for i in range(1,len(y)) if y[i-1]<5<=y[i]); want=int(.099/float(per[:-1])/1e-3)+1
    ok(n==want,f"5 V, 2 ms pulses every {per}: {n} envelopes for {want} pulses")
print("\n--- corners ---")
for js,(vto,beta) in(("JFET Vp -0.5 V, Idss 5 mA",(-0.5,20e-3)),("JFET Vp -3 V, Idss 30 mA",(-3,3.3e-3))):
    lo=ia(knob={"RV106":1},trim={"RV14":0},jfet=(vto,beta))[0]; hi=ia(knob={"RV106":1},trim={"RV14":1},jfet=(vto,beta))[0]
    want=C1*10.21*kf/10
    ok(hi<want<lo,f"{js}: 10 s reachable (trim range {kf*C1*10.21/lo:.1f}-{kf*C1*10.21/hi:.1f} s)")
for vs in(11.4,12.6):
    d=op(["v(vref)","v(vl)"],vsup=vs); i=ia(knob={"RV106":1},trim=TR,vsup=vs)[0]
    ok(abs(kf*C1*10.21/i/10-1)<.05,f"supply {vs} V: VREF {d['v(vref)']:.3f}, VL {d['v(vl)']:.3f}, 10 s setting -> {kf*C1*10.21/i:.2f} s")
print("\nRESULT:", "ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
