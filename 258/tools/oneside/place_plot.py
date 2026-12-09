import json, sys, math, collections, subprocess
S, name = sys.argv[1], sys.argv[2]
PARTS = json.load(open(S + "/parts.json")); L = json.load(open(f"{S}/opt/{name}.json"))
CELL, XS = 1.5, 1.2; ROWY = [13.2] + [18.6 + 5.2 * k for k in range(7)]
BLK = {"summing": "IC101 R101 R102 R103 R104 R109 R110 R111 R112 R113 R114 R115 R117 R169 R170 C107 C108", "expo": "IC103 R116 R118 R119 R120 R120B R121 R123 R124 R125 R126 R128 R129 R130 R168 C101 C102 C103 C111 C112 D101 Q101 Q102 Q103 Q105 Q112",
       "core": "Q106 Q107 Q108 Q109 R127 R131 R132 R133 R135 R136 R138 R139", "power": "C105 C106 R166 R167 U101 U102 R174 R175 C115 C116"}
blk = {r: k for k, v in BLK.items() for r in v.split()}
col = {"summing": "#4c9be8", "expo": "#e8794c", "core": "#58b368", "shaper": "#b07cd8", "power": "#d8b23c"}
def kind(r):
    f = PARTS[r]["fp"]
    return "trim" if f.startswith("Potentiometer") else "jp" if f.startswith("PinHeader_1x03") else "ic14" if f.startswith("SOIC-14") else "ic8" if f.startswith("SOIC-8") else "sot" if f.startswith("SOT") else "two"
W = {"trim": 4, "jp": 6, "ic14": 6, "ic8": 6, "sot": 3, "two": 2}
def geom(r):
    p = PARTS[r]; w, h = p["w"], p["h"]; flip = 0; offs = p["offs"]
    if r in L["fix"]:
        x, y = L["fix"][r]
        if r in ("C101", "C105", "C106"): w, h = h, w; offs = {k: (v[1], -v[0]) if r == "C101" else (v[1], v[0]) for k, v in offs.items()}
        if r == "C101" and offs["1"][0] > offs["2"][0]: offs = {k: (-v[0], -v[1]) for k, v in offs.items()}
    else:
        row, c, flip = L["pos"][r]; x = XS + CELL * (c + W[kind(r)] / 2); y = ROWY[row] if kind(r) != "ic14" else (ROWY[row] + ROWY[row + 1]) / 2
    s = -1 if flip else 1
    return x, y, w, h, {k: (x + s * v[0], y + s * v[1]) for k, v in offs.items()}
G = {r: geom(r) for r in PARTS}
M = lambda x: 80.9 - x                                      # seen from the back
o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 7 83 83" width="2400" height="2400" font-family="Helvetica"><rect x="-1" y="7" width="83" height="83" fill="#fff"/>',
     '<rect x="0.45" y="10" width="80" height="44" rx="1" fill="#f4f1e8" stroke="#333" stroke-width=".15"/>']
nets = collections.defaultdict(list)
for r, p in PARTS.items():
    x, y, w, h, pads = G[r]; c = col[blk.get(r, "shaper")]; front = r in ("J110", "J113")
    o.append(f'<rect x="{M(x) - w / 2:.2f}" y="{y - h / 2:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{"#bbb" if front else c}" fill-opacity=".45" stroke="{"#888" if front else c}" stroke-width=".1"/>')
    for k, (px, py) in pads.items():
        o.append(f'<circle cx="{M(px):.2f}" cy="{py:.2f}" r=".32" fill="{"#d00" if k == "1" and len(pads) > 2 else "#999"}"/>')
        if p["pins"][k] != "AGND": nets[p["pins"][k]].append((px, py))
    fs = min(1.3, max(.8, max(w, h) / (len(r) * .62))); rot = f' transform="rotate(-90 {M(x):.2f} {y:.2f})"' if h > w * 1.3 else ""
    o.append(f'<text x="{M(x):.2f}" y="{y + fs * .35:.2f}" font-size="{fs:.2f}" text-anchor="middle" font-weight="bold"{rot}>{r}</text>')
tot = 0
for n, pl in nets.items():
    done, rest = [pl[0]], pl[1:]
    while rest:
        d, a, c = min((math.hypot(a[0] - c[0], a[1] - c[1]), a, c) for a in done for c in rest); done.append(c); rest.remove(c); tot += d
        sw = ".16" if n in ("+12V_F", "-12V_F") else ".08"
        o.append(f'<line x1="{M(a[0]):.2f}" y1="{a[1]:.2f}" x2="{M(c[0]):.2f}" y2="{c[1]:.2f}" stroke="{"#c00" if n in ("+12V_F", "-12V_F") else "#333"}" stroke-opacity=".45" stroke-width="{sw}"/>')
o.append(f'<text x="1" y="9" font-size="1.6">VCO card 80 x 44 mm, seen from the back - {name} - net length {tot:.0f} mm</text></svg>')
open(f"{S}/opt/{name}.svg", "w").write("\n".join(o))
subprocess.run(["qlmanage", "-t", "-s", "2400", "-o", f"{S}/opt", f"{S}/opt/{name}.svg"], capture_output=True)
subprocess.run(["sips", "-c", "1420", "2400", "--cropOffset", "1", "1", f"{S}/opt/{name}.svg.png", "--out", f"{S}/opt/{name}.png"], capture_output=True)
print(name, round(tot))
