"""Shared by gen_pcb.py and check_pcb.py: panel geometry (from gen_panel.py), the front parts at their panel holes with the
pads they must show, and the decoupling cap -> IC supply pin ties. Coordinates: panel mm seen from the front."""
import csv, pathlib, re
ROOT=pathlib.Path(__file__).resolve().parents[1]
g={}
for line in (ROOT/"tools/gen_panel.py").read_text().splitlines():
    if re.match(r"(W,H=|DJ=|XI,|DSW=|XL=|RULES=|YB=|XQ=|KB,|JAB,|BOARD=|PWRL=)",line): exec(line,g)
W,YC,DJ,XI,XI2,XK,XO,DSW,XL,RULES,YB=(g[k] for k in("W","YC","DJ","XI","XI2","XK","XO","DSW","XL","RULES","YB"))
X0,X1=1.0,W-1.0; Y0,Y1=g["BOARD"]
NET={r["ref"]:r for r in csv.DictReader((ROOT/"docs/netlist.csv").open())}
PIN={k:dict(p.split("=") for p in r["pins"].split(";")) for k,r in NET.items()}
# ---------------- front parts: (kind, x, y, angle) at their panel holes ----------------
def rot(p,a): x,y=p; return {0:(x,y),90:(-y,x),180:(-x,-y),270:(y,-x)}[a]
EXP={"jack":[("S",-6.48,0),("TN",-3.38,0),("T",4.92,0)],                                 # angle 0 = S pad to the left
     "pot":[("1",-7.0,-2.5),("2",-7.0,0),("3",-7.0,2.5),("MP",0,-4.4),("MP",0,4.4)],  # angle 0 = pins to the left; Alpha RV09: shaft on the leg line, 7.0 from the pins (datasheet + STEP, 2026-12-09)
     "t812":[("3",2.415,0),("1",-2.415,4.7),("2",-2.415,-4.7),("4",2.415,-4.7),("5",-2.415,0),("5",2.415,4.7)],   # soldered, keyway down (fp_281.py)
     "tog":[("1",0,-2.54),("2",0,0),("3",0,2.54)]}
FRONT={}; ROW=dict(zip("ABCD",YC))
for r,p in PIN.items():
    v=NET[r]["value"]
    if v=="3.5mm jack":
        t=p["T"]; c=t[0]; y=ROW.get(c)
        FRONT[r]={"JTRIG":("jack",XI[0],(y or 0)+DSW,0),"CVA":("jack",XI[0],(y or 0)+DJ,0),"CVD":("jack",XI[1],(y or 0)+DJ,180),
                  "PJ":("jack",XO,(y or 0)-DJ,180),"OJ":("jack",XO,(y or 0)+DJ,180)}.get(t[2:]) if y else \
                 ("jack",*g["JAB"],180) if t=="ORAB_J" else ("jack",*g["JCD"],0)   # A|B S pad right, C|D left (as gen_panel, 2026-12-09)
    elif v=="10k lin":
        w=p["2"]; FRONT[r]=("pot",XK[0],ROW[w[0]],180) if w.endswith("_WA") else ("pot",XK[1],ROW[w[0]],90) if w.endswith("_WD") else \
                            ("pot",*(g["KB"] if w=="ORAB_W" else g["KD"]),90)
    elif v=="SP3T on-on-on": FRONT[r]=("t812",XI2,ROW[p["C"][0]]+DSW,0)
    elif v=="SPDT": FRONT[r]=("tog",g["XQ"][0 if p["2"]=="QAB14" else 1],g["YQ"],180)   # lever up = common to pin 1 (AGND) = quadrature on, lamps lit
    elif v=="LED" and p["A"]=="PWRL": FRONT[r]=("led",*g["PWRL"],90)                     # power lamp at the original CONTROL "remote" lamp spot (2026-12-08)
    elif v=="LED":
        k=p["K"]; c={"QABLM":"A","QABLK":"B","QCDLM":"C","QCDLK":"D"}.get(k)
        FRONT[r]=("led",XL[0],ROW[c],0) if c else ("led",XL[1],ROW[k[0]],0)
assert len(FRONT)==22+10+6+8+1,len(FRONT)
TIE={}                                                    # decoupling cap -> (IC, supply pin)
for grp,ics in((range(403,412),("IC1","IC5","IC4","IC2","IC3","IC7")),(range(414,423),("IC201","IC205","IC204","IC202","IC203","IC207"))):
    cs=[f"C{n}" for n in grp]; t=[(ics[0],"4"),(ics[0],"11"),(ics[1],"4"),(ics[1],"11"),(ics[2],"11"),(ics[2],"6"),(ics[3],"14"),(ics[4],"14"),(ics[5],"14")]
    TIE.update(dict(zip(cs,t)))
TIE.update({"C430":("IC11","4"),"C431":("IC11","11"),"C432":("IC9","8"),"C433":("IC9","4"),"C428":("R430","2"),"C429":("R431","2"),
            "C426":("R430","2"),"C427":("R431","2"),"C3":("R428","2"),"C424":("R426","2")})
for c,(ic,pn) in TIE.items(): assert PIN[c].get("1") in (PIN[ic].get(pn),"AGND") and PIN[ic].get(pn)!="AGND",(c,ic,pn)
