"""3D pictures of the assembled module: panel + control board + four channel cards -> docs/3d/292_assembly_*.png.
Run with KiCad's python3 (about 2 minutes). Nothing in kicad/ is changed: in a temporary folder the card and the panel are
exported as STEP and put on a copy of the control board as models of board-only footprints.
Stack (series rule / parts): panel back 10 mm above the control board front; card front 11 mm below the control board back
(mated header + socket, = the standoff); all boards 1.6 mm. Cards sit at gen_place_card.py's CORG, same orientation
(the card's coordinates are seen from the front, like the control board's).
The panel STEP is exported without copper, its board body coloured gold under an opaque black mask (KiCad writes the mask
17 % transparent over the pour, which renders olive): the ENIG art shows through the mask openings as on the real panel."""
import pathlib, re, shutil, subprocess, tempfile
import pcbnew
ROOT = pathlib.Path(__file__).resolve().parent.parent; K = ROOT / "kicad"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
src = (ROOT / "tools/gen_place_card.py").read_text()
CORG = eval(re.search(r"^CORG=(\[.*?\])", src, re.M).group(1))
GAP_PANEL, GAP_CARD, T = 10.0, 11.0, 1.6
tmp = pathlib.Path(tempfile.mkdtemp())
for n in ("292-control.kicad_pcb", "292-control.kicad_pro", "fp-lib-table"): shutil.copy(K / n, tmp / n)
shutil.copytree(K / "292.3dshapes", tmp / "292.3dshapes"); shutil.copytree(K / "292.pretty", tmp / "292.pretty")
run = lambda *a: subprocess.run([CLI, *map(str, a)], check=True, capture_output=True)
run("pcb", "export", "step", K / "292-card.kicad_pcb", "-o", tmp / "card.step", "--user-origin", "50x30mm", "--subst-models", "--force")
run("pcb", "export", "step", K / "292-panel.kicad_pcb", "-o", tmp / "panel.step", "--user-origin", "50x30mm",
    "--include-soldermask", "--include-silkscreen", "--force")
p = tmp / "panel.step"; t = p.read_text()
cols = re.findall(r"COLOUR_RGB\('',([0-9.]+),([0-9.]+),([0-9.]+)\)", t)
body = [c for c in cols if not c[0] == c[1] == c[2]]                         # FR4 body: the only non-grey colour
mask = min((c for c in cols if c[0] == c[1] == c[2]), key=lambda c: float(c[0]))
t = t.replace("COLOUR_RGB('',%s,%s,%s)" % body[0], "COLOUR_RGB('',0.83,0.66,0.28)").replace("COLOUR_RGB('',%s,%s,%s)" % mask, "COLOUR_RGB('',0.02,0.02,0.02)")
p.write_text(re.sub(r"SURFACE_STYLE_TRANSPARENT\([0-9.]+\)", "SURFACE_STYLE_TRANSPARENT(0.)", t))
b = pcbnew.LoadBoard(str(tmp / "292-control.kicad_pcb"))
def add(name, x, y, step, z):
    f = pcbnew.FOOTPRINT(b); f.SetReference(name); f.Reference().SetVisible(False); f.Value().SetVisible(False)
    f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY)
    m = pcbnew.FP_3DMODEL(); m.m_Filename = str(step); m.m_Offset = pcbnew.VECTOR3D(0, 0, z); f.Models().push_back(m)
    b.Add(f); f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
for k, (ox, oy) in enumerate(CORG): add(f"CARD{'ABCD'[k]}", 50 + ox, 30 + oy, tmp / "card.step", -T - GAP_CARD - 1.55)
add("PANEL", 50, 30, tmp / "panel.step", GAP_PANEL)
pcbnew.SaveBoard(str(tmp / "assembly.kicad_pcb"), b)
OUT = ROOT / "docs/3d"; OUT.mkdir(exist_ok=True)
VIEWS = {"front": ("top", "-55,0,35", 0.9), "back": ("bottom", "55,0,-35", 0.9), "side": ("left", None, 1.2), "edge": ("top", "-80,0,60", 1.0)}
procs = []
for name, (side, rot, zoom) in VIEWS.items():
    a = [CLI, "pcb", "render", str(tmp / "assembly.kicad_pcb"), "-o", str(OUT / f"292_assembly_{name}.png"), "--side", side,
         "--width", "1600", "--height", "1300" if rot else "1000", "--quality", "high", "--zoom", str(zoom),
         "--use-board-stackup-colors"]                    # control board: blue mask, white silk (tools/set_colours.py)
    if rot: a += ["--perspective", "--rotate", rot]
    procs.append(subprocess.Popen(a, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
for q in procs: q.wait()
print("wrote", ", ".join(f"docs/3d/292_assembly_{n}.png" for n in VIEWS))
