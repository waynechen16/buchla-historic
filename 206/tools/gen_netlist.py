"""Single source for docs/netlist.csv (206, Eurorack 3U). origin: 1970 = on drawing B2060, new = added here."""
import csv, pathlib
rows=[]
def add(ref,val,origin,**p): rows.append([ref,val,origin,";".join(f"{k.lstrip('p')}={v}" for k,v in p.items())])
for n in range(1,7):
    s="SUMA" if n<4 else "SUMB"; r13=f"R{12+n}" if n<4 else f"R{14+n}"
    add(f"J{n}","3.5mm jack","new",pT=f"IN{n}",pTN="AGND",pS="AGND")
    add(f"C{n}","470n","1970",p1=f"IN{n}",p2=f"AC{n}")
    add(f"R{n}","68k","1970",p1=f"MS{n}",p2="MONSUM")
    add(f"R{6+n}","100k","1970",p1=f"AC{n}",p2="AGND")
    add(f"SWM{n}","SPDT","1970",p1=f"MS{n}",p2=f"AC{n}",p3="NC")
    add(f"SWP{n}","SPDT","1970",p1=f"AC{n}",p2=f"PS{n}",p3="AGND")
    add(r13,"33k","1970",p1=f"PS{n}",p2=f"W{n}")
    add(f"RV{20+n}","50k lin","1970",p1="AGND",p2=f"W{n}",p3=s,pMP="AGND")
for r,v,a,b in [("R16","10k","PA","AGND"),("R17","10k","PB","AGND"),("R27","33k","SUMA","OA"),("R28","470","OA","OUT13"),
 ("R29","15k","OA","SUMC"),("R30","15k","SUMC","OC"),("R31","4k7","PC","AGND"),("R32","470","OC","OUTALL"),("R33","15k","OB","SUMC"),
 ("R34","33k","SUMB","OB"),("R35","470","OB","OUT46"),("R36","68k","MONSUM","OD"),("R37","15k","OD","MON_L"),("R38","15k","OD","MON_R"),
 ("R39","10k","PD","AGND"),("C7","100p","SUMA","OA"),("C8","100p","SUMC","OC"),("C9","100p","SUMB","OB"),("C10","47p","MONSUM","OD")]:
    add(r,v,"1970",p1=a,p2=b)
add("R40","0R (1970: 2.2R)","1970",p1="AGND",p2="PGND")
add("U1","TL074H","new",p1="OA",p2="SUMA",p3="PA",p4="V+",p5="PB",p6="SUMB",p7="OB",p8="OC",p9="SUMC",p10="PC",p11="V-",p12="PD",p13="MONSUM",p14="OD")
add("R41","470","new",p1="OD",p2="MONJ")
for j,n in [("J7","OUT13"),("J8","OUT13"),("J9","OUTALL"),("J10","OUTALL"),("J11","OUT46"),("J12","OUT46")]: add(j,"3.5mm jack","new",pT=n,pTN="NC",pS="AGND")
add("J14","1x4 header (rear monitor out)","new",p1="MON_L",p2="AGND",p3="MON_R",p4="MONJ")
add("J13","2x5 Eurorack power","new",**{f"p{i}":("-12V" if i<3 else "+12V" if i>8 else "PGND") for i in range(1,11)})
add("D1","B5819W","new",pA="+12V",pK="P12F"); add("D2","B5819W","new",pA="N12F",pK="-12V")
add("R42","10R","new",p1="P12F",p2="V+"); add("R43","10R","new",p1="N12F",p2="V-")
for c,v,a,b in [("C11","10u","V+","PGND"),("C12","10u","PGND","V-"),("C13","1u","V+","AGND"),("C14","1u","AGND","V-")]: add(c,v,"new",p1=a,p2=b)   # C13/C14 1 uF (was 100n; SI/PI review 2026-11-26: damps the long V+ trace)
add("J15","2x2 header (panel slot lights)","new",p1="V-",p2="NC",p3="V+",p4="NC")   # slot lights (2026-11-27): feeds the LEDs on the back of the PCB panel, rail to rail so no LED current flows in a ground
for i,n in enumerate(("V+","V-","AGND","PGND","OA","OB","OC","OD"),1): add(f"TP{i}",n,"new",p1=n)
# purchasing spec and confirmed part numbers (blank mpn = still to be chosen, see SPEC 7)
def spec(ref,val):
    if ref in("R28","R32","R35","R41"): return "1% 1206 >=0.25W (output short)",""
    if ref in("R42","R43"): return "1% 1206 >=0.25W (inrush pulse)",""
    if ref=="R40": return "0R only; do not fit 2.2R (crosstalk)",""
    if ref.startswith("RV"): return "50k linear, 45 mm travel, no centre detent, ~15 mm lever, 4 snap tabs, body 60x9x6.5","PTA4543-2015CPB503"
    if ref[0]=="R": return "1% 0805",""
    if val=="470n": return "PET film 63V, 5 mm pitch, body 3.5x8.5x7.2","WIMA MKS2C034701C00"
    if ref in("C7","C8","C9","C10"): return "C0G/NP0 50V 0805",""
    if ref in("C11","C12"): return "aluminium electrolytic 35V SMD 5x5.4","UWT1V100MCL1GB"
    if ref in("C13","C14"): return "X7R 50V 0805 (1 uF)",""
    if ref=="U1": return "SOIC-14; not TL074 / TL074C, not TSSOP","TL074HIDR"
    if val=="3.5mm jack": return "mono, switched, vertical THT (= PJ398SM); buy nuts separately","WQP518MA"
    if val=="SPDT": return "sub-miniature on-on, 2.54 mm pitch, 9.4 mm lever","Dailywell 2MS1T1B1M2QES"
    if ref=="J15": return "2x2 male pin header 2.54 mm, THT, long pins 13 mm total (7.5 mm above the plastic), fitted from the board back: plastic under the board, 5.9 mm of pin above the front; pins 2/4 NC (retention only); mates the 8.5 mm SMD socket on the panel back",""
    if ref[0]=="D": return "Schottky 40V 1A SOD-123, IFSM >=9A","B5819W"
    return "",""
for r in rows: r+=list(spec(r[0],r[1]))
p=pathlib.Path(__file__).resolve().parents[1]/"docs/netlist.csv"
with p.open("w",newline="") as f: w=csv.writer(f); w.writerow(["ref","value","origin","pins","spec","mpn"]); w.writerows(rows)
print(len(rows),"parts ->",p)
