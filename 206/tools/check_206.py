"""Check docs/netlist.csv: connectivity, part counts vs drawing B2060, and ideal-op-amp AC response."""
import csv, math, pathlib, re, sys
from collections import defaultdict, Counter
P=pathlib.Path(__file__).resolve().parents[1]/"docs/netlist.csv"
parts=[(r["ref"],r["value"],r["origin"],dict(x.split("=") for x in r["pins"].split(";"))) for r in csv.DictReader(P.open())]
bad=0
def ok(c,m):
    global bad; bad+=not c; print("PASS" if c else "FAIL",m)
nets=defaultdict(list)
for ref,_,_,pins in parts:
    for p,n in pins.items(): nets[n].append(f"{ref}.{p}")
ok(len({p[0] for p in parts})==len(parts),"unique references")
single=[n for n,v in nets.items() if n!="NC" and len(v)<2]; ok(not single,f"no single-pin nets {single}")
jk=Counter(p["T"] for r,_,_,p in parts if "T" in p and not p["T"].startswith("IN"))
ok(jk=={"OUT13":2,"OUTALL":2,"OUT46":2},f"output jacks {dict(jk)}")
cnt=Counter(v for r,v,o,_ in parts if o=="1970" and r[0] in"RC" and not r.startswith("RV"))
exp={"68k":7,"100k":6,"33k":8,"10k":3,"15k":5,"4k7":1,"470":3,"470n":6,"100p":3,"47p":1,"0R (1970: 2.2R)":1}
ok(dict(cnt)==exp,f"part counts match drawing {dict(cnt)}")
def val(s):
    m=re.match(r"([\d.]+)(k|p|n|u)?(\d)?",s); return float(m[1]+("."+m[3] if m[3] else ""))*{"k":1e3,"p":1e-12,"n":1e-9,"u":1e-6,None:1}[m[2]]
def solve(src,f,x,prog,mon):
    """src: channels driven at 1 V; x: fader position per channel (1 = top); all other inputs grounded (normalled)."""
    E=[]
    for ref,v,_,p in parts:
        if ref.startswith("RV"):
            t=x[int(ref[2:])-21]; E+= [(p["1"],p["2"],1/max(50e3*t,1e-3)),(p["2"],p["3"],1/max(50e3*(1-t),1e-3))]
        elif ref.startswith("SWP"): E.append((p["2"],p["1" if int(ref[3:]) in prog else "3"],1e6))
        elif ref.startswith("SWM"):
            if int(ref[3:]) in mon: E.append((p["1"],p["2"],1e6))
        elif ref=="R40": E.append((p["1"],p["2"],1e6))
        elif ref[0]=="R": E.append((p["1"],p["2"],1/val(v)))
        elif ref[0]=="C" and ref not in("C11","C12","C13","C14"): E.append((p["1"],p["2"],2j*math.pi*f*val(v)))
    drop={"AGND","PGND","P12F","N12F","V+","V-"}
    N=sorted({n for a,b,_ in E for n in(a,b)}-drop); ix={n:i for i,n in enumerate(N)}
    amps=[("SUMA","PA","OA"),("SUMB","PB","OB"),("SUMC","PC","OC"),("MONSUM","PD","OD")]
    n=len(N); m=n+6+4; A=[[0j]*(m+1) for _ in range(m)]
    for a,b,g in E:
        for u,w in((a,b),(b,a)):
            if u in ix:
                A[ix[u]][ix[u]]+=g
                if w in ix: A[ix[u]][ix[w]]-=g
    for i in range(n): A[i][i]+=1e-12
    for k in range(6):
        c=n+k; A[ix[f"IN{k+1}"]][c]+=1; A[c][ix[f"IN{k+1}"]]=1; A[c][m]=1 if k+1 in src else 0
    for k,(i,p,o) in enumerate(amps):
        c=n+6+k; A[ix[o]][c]+=1; A[c][ix[i]]+=1; A[c][ix[p]]-=1
    for c in range(m):
        q=max(range(c,m),key=lambda r:abs(A[r][c])); A[c],A[q]=A[q],A[c]
        for r in range(m):
            if r!=c and A[r][c]:
                k=A[r][c]/A[c][c]
                for j in range(c,m+1): A[r][j]-=k*A[c][j]
    V={nn:A[i][m]/A[i][i] for nn,i in ix.items()}; V["_i"]={k+1:-A[n+k][m]/A[n+k][n+k] for k in range(6)}
    return V
dB=lambda v:20*math.log10(max(abs(v),1e-12))
full=[1]*6; off=[0]*6; allc={1,2,3,4,5,6}
for ch in range(1,7):
    V=solve({ch},1000,full,allc,allc); own,oth=("OUT13","OUT46") if ch<4 else("OUT46","OUT13")
    ok(abs(dB(V[own]))<.1 and abs(dB(V["OUTALL"]))<.1 and abs(dB(V["MONJ"]))<.1 and dB(V[oth])<-120 and V[own].real<0<V["OUTALL"].real and V["MONJ"].real<0,
       f"ch{ch}: {own} {dB(V[own]):+.2f} dB(inv) ALL {dB(V['OUTALL']):+.2f} dB MON {dB(V['MONJ']):+.2f} dB(inv) {oth} {dB(V[oth]):.0f} dB")
ok(dB(solve({1},1000,full,set(),set())["OUT13"])<-120,"program switch off mutes"); ok(dB(solve({1},1000,off,allc,set())["OUT13"])<-90,"fader down mutes")
ok(abs(dB(solve({1},1000,off,set(),{1})["MONJ"]))<.1,"monitor is pre-fader and pre-program")
print("\nfader x  sim dB  formula dB")
for t in(.1,.25,.5,.75,.9,1):
    g=dB(solve({1},1000,[t]*6,allc,set())["OUT13"]); h=dB(33*t/(33+50*t*(1-t)))
    print(f"{t:6.2f} {g:8.2f} {h:8.2f}"); ok(abs(g-h)<.1,"taper")
def edge(out,hi,**k):
    ref=abs(solve({1},1000,full,**k)[out]); a,b=(1000,1e6) if hi else(1000,.1)
    for _ in range(50):
        c=math.sqrt(a*b)
        if abs(solve({1},c,full,**k)[out])>ref/math.sqrt(2): a=c
        else: b=c
    return a
print("\n-3 dB low : prog only %.1f Hz, prog+mon %.1f Hz"%(edge("OUT13",0,prog={1},mon=set()),edge("OUT13",0,prog={1},mon={1})))
print("-3 dB high: 1-3 %.1f kHz, ALL %.1f kHz, MON %.1f kHz"%tuple(edge(o,1,prog=allc,mon=allc)/1e3 for o in("OUT13","OUTALL","MONJ")))
for nm,x,pr,mo in[("prog off, mon off",full,set(),set()),("prog on, fader top",full,{1},set()),("prog on, fader mid",[.5]*6,{1},set()),("prog+mon, fader top",full,{1},{1})]:
    print(f"Zin 1 kHz {nm}: {abs(1/solve({1},1000,x,pr,mo)['_i'][1])/1e3:.1f} k")
for h in(5,):print(f"headroom +-{h} V in, ~10.5 V op-amp swing (assumed): {20*math.log10(10.5/h):.1f} dB over one full-level channel")
print("\nRESULT:", "ALL PASS" if not bad else f"{bad} FAILED"); sys.exit(bool(bad))
