"""SPICE (ngspice) checks for one 258 oscillator cell.

Usage: python3 -I 258/tools/sim_258.py [orig15|euro] [saw|square]
"""
import math, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cell258 import cell

# R18 PTC: Vishay TFPT0603L1001F, about +4110 ppm/K (2026-12-03; was Panasonic ERA-V33J102V, 3300 ppm/K, not found on Taobao)
PTC_TC = 0.00411

# NPN_X: the expo pair (BCM847BS); RE = 1 ohm assumed (2026-12-04): its bulk emitter resistance sets the HF trim R19
MODELS = """
.model NPN NPN(IS=15f BF=400 VAF=80 RB=50 CJE=8p CJC=4p TF=0.4n)
.model PNP PNP(IS=15f BF=250 VAF=60 RB=50 CJE=8p CJC=6p TF=0.5n)
.model NPN_X NPN(IS=12f BF=200 VAF=100 RB=20 RE=1 CJE=5p CJC=3p TF=0.5n)
.model PNP_X PNP(IS=12f BF=120 VAF=80 RB=20 CJE=5p CJC=4p TF=0.6n)
.model NJF_4339 NJF(VTO=-1.2 BETA=0.7m LAMBDA=0.005 CGS=5p CGD=2p)
.model NJF_4339S NJF(VTO=-1.13 BETA=0.75m LAMBDA=0.005 CGS=5p CGD=2p)
.model NJF_4341 NJF(VTO=-3.0 BETA=0.67m LAMBDA=0.005 CGS=5p CGD=2p)
.model Z6V D(BV=6.0 IBV=0.5m RS=10 IS=1n)
.model Z68 D(BV=6.8 IBV=0.5m RS=10 IS=1n)
.model D D(IS=2n RS=2 CJO=2p)
.subckt OA p n o vp vn
E1 a 0 p n 1
Ra a b 1
Ca b 0 15.9u
Bo c 0 V = max(min(2e5*v(b), v(vp)-1.5), v(vn)+1.5)
Ro c o 50
.ends
"""


def deck(parts, rails, src, pots, temp=27, tstop=None, extra="", fm=False, override=None):
    vp, vn = rails
    override = override or {}
    parts = [(p[0], p[1], override.get(p[0], p[2])) + tuple(p[3:]) for p in parts]
    L = ["* 258 cell", MODELS,
         f"VP VP 0 {vp}", f"VN VN 0 {-vn}",
         "VREFP REFP 0 10", "VREFN REFN 0 -10"]
    for n, v in src.items():
        L.append(f"V{n} {n} 0 {v}")
    for ref, kind, val, nd, tag, note in parts:
        if kind == "R":
            L.append(f"R{ref} {nd[0]} {nd[1]} {val}")
        elif kind == "PTC":
            L.append(f"R{ref} {nd[0]} {nd[1]} {val} tc1={PTC_TC}")
        elif kind == "VAR":
            x = pots.get(ref, 0.5)
            L.append(f"R{ref} {nd[0]} {nd[1]} {max(val*x,1)}")
        elif kind == "POT":
            x = pots.get(ref, 0.5)  # x = wiper position from nd[0] end
            L.append(f"R{ref}a {nd[0]} {nd[2]} {max(val*x,1)}")
            L.append(f"R{ref}b {nd[2]} {nd[1]} {max(val*(1-x),1)}")
        elif kind == "C":
            if ref == "C1" and not fm:
                val = 1e-15  # FM coupling: tau 0.5 s start-up transient is not of interest here
            L.append(f"C{ref} {nd[0]} {nd[1]} {val}")
        elif kind in ("D", "Z6V", "Z68"):
            L.append(f"D{ref} {nd[0]} {nd[1]} {kind}")
        elif kind in ("NPN", "PNP", "NPN_X", "PNP_X"):
            L.append(f"Q{ref} {nd[0]} {nd[1]} {nd[2]} {kind}")
        elif kind.startswith("NJF"):
            L.append(f"J{ref} {nd[0]} {nd[1]} {nd[2]} {kind}")
        elif kind == "U":
            L.append(f"X{ref} {nd[0]} {nd[1]} {nd[2]} VP VN OA")
        else:
            raise ValueError(kind)
    # Guide the operating point to the running state: with C1 (FM coupling,
    # tau ~0.5 s) uncharged the expo loop sits in a start-up transient for seconds
    L.append(f".nodeset v(N16)={vp-6.6} v(RC)={vp-6.6} v(EE)=-0.6 v(NQ1)=0")
    L.append(f".options temp={temp} tnom=27 reltol=1e-4 method=gear")
    L.append(extra)
    L.append(".end")
    return "\n".join(L)


def run(text):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "c.cir")
        open(f, "w").write(text)
        r = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True, cwd=d)
        out = r.stdout + r.stderr
        data = {}
        p = os.path.join(d, "out.txt")
        if os.path.exists(p):
            rows = [l.split() for l in open(p) if l.strip()]
            data = rows
        return out, data


def transient(parts, rails, src, pots, f_guess, temp=27, ncyc=12, nodes=("TRI", "OUT"), override=None):
    T = 1.0 / f_guess
    tstop = T * ncyc
    step = T / 400
    extra = (f".tran {step} {tstop} 0 {step} \n.control\nrun\n"
             f"wrdata out.txt {' '.join('v('+n+')' for n in nodes)}\n.endc")
    out, rows = run(deck(parts, rails, src, pots, temp, extra=extra, override=override))
    if not rows:
        raise RuntimeError(out[-2000:])
    t = [float(r[0]) for r in rows]
    cols = [[float(r[2*i+1]) for r in rows] for i in range(len(nodes))]
    return t, cols


def measure(t, y, skip=0.4):
    n0 = int(len(t) * skip)
    t, y = t[n0:], y[n0:]
    mid = (max(y) + min(y)) / 2
    xs = [t[i] + (t[i+1]-t[i]) * (mid-y[i]) / (y[i+1]-y[i])
          for i in range(len(y)-1) if y[i] < mid <= y[i+1]]
    f = (len(xs)-1) / (xs[-1]-xs[0]) if len(xs) > 2 else 0.0
    return f, min(y), max(y)


def thd(t, y, f, skip=0.4, nh=9):
    n0 = int(len(t)*skip); t, y = t[n0:], y[n0:]
    # integrate over whole cycles
    ncy = int((t[-1]-t[0])*f)
    if ncy < 2:
        return float('nan')
    tend = t[0] + ncy / f
    idx = [i for i in range(len(t)) if t[i] <= tend]
    def amp(k):
        c = s = 0.0
        for i in idx[:-1]:
            dt = t[i+1]-t[i]
            w = 2*math.pi*k*f*t[i]
            c += y[i]*math.cos(w)*dt; s += y[i]*math.sin(w)*dt
        T = t[idx[-1]]-t[idx[0]]
        return 2*math.hypot(c, s)/T
    a = [amp(k) for k in range(1, nh+1)]
    return math.sqrt(sum(x*x for x in a[1:]))/a[0]


if __name__ == "__main__":
    variant = sys.argv[1] if len(sys.argv) > 1 else "euro"
    shape = sys.argv[2] if len(sys.argv) > 2 else "saw"
    rails = (15, 15) if variant == "orig15" else (12, 12)
    parts = cell(variant, shape)
    src = {"CV1": 0, "CV2": 0, "FMIN": 0, "SHIN": 0, "VOCT": 0}
    pots = {"RV7": 0.0, "RV3": 0.5}
    t, (tri, out) = transient(parts, rails, src, pots, 1000)
    f, lo, hi = measure(t, tri)
    print(variant, shape, "f=%.1f Hz tri %.2f..%.2f V" % (f, lo, hi))


def expo_current(parts, rails, src, pots, temp=27, override=None):
    """Expo output current (Q3B collector) after the op settles; fast proxy for f."""
    extra = (".tran 0.2u 4u 0 0.2u\n.save @qQ3B[ic] v(TRI) v(H)\n.control\nrun\n"
             "let k=length(time)-1\nprint @qQ3B[ic][k]\n.endc")
    out, _ = run(deck(parts, rails, src, pots, temp, extra=extra, override=override))
    for l in out.splitlines():
        if "@qq3b[ic]" in l and "=" in l:
            return float(l.split("=")[1])
    raise RuntimeError(out[-1500:])
