#!/usr/bin/env python3
"""Studio renders of the assembled 292 module in Blender (Cycles): panel + control board + four channel cards
-> docs/3d/292_blender_<view>.png, and docs/3d/292_blender_hero.png (front and back 3/4 side by side on white, as a
product shot).

Stage 1 (here, system python3): kicad-cli exports the three boards as GLB (components, copper, mask, silkscreen) into a
temporary folder. Stage 2: Blender in the background runs tools/blender_scene.py, which builds the stack, sets the materials
and renders. The stack comes from render_assembly.py (panel back 10 mm above the control board front, card front 11 mm
below the control board back, boards 1.6 mm) and the card positions from gen_place_card.py's CORG.
Knobs are placeholders (no knob has been chosen; the pots are bare-shaft stand-ins), as are the simplified jack and
toggle models (gen_front_steps.py). Nothing in kicad/ is changed.
Run:  python3 -I 292/tools/render_blender.py [quick] [views=front,back,...] [samples=N]
      quick = 800 px, 32 samples (framing check); default 2000 px, 128 samples (denoised), about 30 minutes on an M2 Max."""
import json, pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent; K = ROOT / "kicad"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
ARG = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
quick = "quick" in sys.argv[1:]
src = (ROOT / "tools/render_assembly.py").read_text()
GAP_PANEL, GAP_CARD, T = (float(v) for v in re.search(r"^GAP_PANEL, GAP_CARD, T = ([\d.]+), ([\d.]+), ([\d.]+)", src, re.M).groups())
CORG = eval(re.search(r"^CORG=(\[.*?\])", (ROOT / "tools/gen_place_card.py").read_text(), re.M).group(1))
ink = json.loads((ROOT / "panel/292_panel_ink.json").read_text())
POTS = [(c[1], c[2]) for c in ink["cuts"] if c[0] == "c" and abs(c[3] - 3.6) < 0.01]   # 7.2 mm pot holes (panel mm)
assert len(POTS) == 4, POTS
tmp = pathlib.Path(tempfile.mkdtemp())
for b in ("control", "card", "panel"):
    subprocess.run([CLI, "pcb", "export", "glb", str(K / f"292-{b}.kicad_pcb"), "-o", str(tmp / f"{b}.glb"), "--user-origin", "50x30mm",
                    "--subst-models", "--include-tracks", "--include-pads", "--include-zones", "--include-silkscreen",
                    "--include-soldermask", "--force"], check=True, capture_output=True)
OUT = ROOT / "docs/3d"; OUT.mkdir(exist_ok=True)
cfg = dict(dir=str(tmp), out=str(OUT), corg=CORG, pots=POTS, gap_panel=GAP_PANEL, gap_card=GAP_CARD, t=T,
           panel_w=ink["W"], panel_h=ink["H"],
           views=ARG["views"].split(",") if "views" in ARG else None,
           res=800 if quick else 2000, samples=int(ARG.get("samples", 32 if quick else 128)))
(tmp / "cfg.json").write_text(json.dumps(cfg))
r = subprocess.run([BLENDER, "-b", "--factory-startup", "-P", str(ROOT / "tools/blender_scene.py"), "--", str(tmp / "cfg.json")],
                   capture_output=True, text=True)
print("\n".join(l for l in r.stdout.splitlines() if l.startswith(("292:", "wrote", "Error", "Traceback"))))
if r.returncode:
    print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit(r.returncode)
