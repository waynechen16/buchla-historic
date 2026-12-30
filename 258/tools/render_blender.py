"""258 product renders in Blender (2026-12-25): the faceplate, control board and two one-side VCO cards stacked as in
gen_assembly.py, with Buchla-style black knobs (15 mm, FREQ 23 mm, FINE 7 mm, as gen_panel.py), studio lights, white background.
    python3 -I 258/tools/render_blender.py [--quick] [view ...]
Views: front back left right top iso back_iso and hero (front and back three-quarter views side by side, like a product photo).
Steps: kicad-cli exports each board to GLB (panel coordinates, with copper, mask and silk), Blender 3.6 (/Applications/Blender.app)
builds the scene and renders with Cycles to RGBA, then Pillow puts it on white and crops. Writes docs/3d/render/258_render_<view>.png
and keeps the .blend (docs/3d/render/258_scene.blend is not written; pass --blend to save one). Only reads the board files."""
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
PIL_PY = "/opt/homebrew/bin/python3"
OUT = ROOT / "docs/3d/render"
VIEWS = ["hero", "iso", "back_iso", "front", "back", "left", "right", "top"]

# panel geometry (gen_panel.py): panel origin is KiCad (50, 30); pots per oscillator, osc 2 is 57 mm lower
ORIGIN = (50.0, 30.0)
DY = 57.0
POTS = [("FM", 22.1, 34.3, 7.5, -100), ("SHAPE", 42.9, 34.3, 7.5, -110), ("CV1", 11.3, 52.3, 7.5, 0),
        ("CV2", 32.4, 52.3, 7.5, 0), ("FREQ", 64.4, 49.6, 11.5, -40), ("FINE", 63.9, 30.2, 3.5, 0)]
# jacks per oscillator (gen_panel.py) and their nut finish (SPEC: CV1, CV2, WAVE SHAPE black, FM and outputs nickel, V/oct grey)
JACKS = [("CV1", 11.3, 17.0, "black"), ("FM", 22.1, 17.0, "nickel"), ("CV2", 32.4, 17.0, "black"), ("SHAPE", 42.9, 17.0, "black"),
         ("OUT1", 53.6, 17.0, "nickel"), ("OUT2", 63.9, 17.0, "nickel"), ("OUT3", 74.2, 17.0, "nickel"), ("VOCT", 7.0, 38.5, "grey")]
# board stack (gen_assembly.py), mm; each exported board (panel too) spans z 0..1.6, so the
# panel back is z 0 and the control board's front sits 10 mm below it
Z_CONTROL = -10.0 - 1.6
Z_CARD = Z_CONTROL - 11.0 - 1.6


def export(tmp):
    for n in ("panel", "control", "vco-oneside"):
        subprocess.run([CLI, "pcb", "export", "glb", "-f", "--user-origin", "0x0mm", "--include-tracks", "--include-pads",
                        "--include-zones", "--include-silkscreen", "--include-soldermask", "-o", str(tmp / f"{n}.glb"),
                        str(ROOT / f"kicad/258-{n}.kicad_pcb")], check=True, capture_output=True)


FINISH = r'''
import sys
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGBA")
bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
a = im.getchannel("A").point(lambda v: 255 if v > 6 else 0); bb = a.getbbox(); m = int(0.04 * max(im.size))
bg.crop((max(0, bb[0] - m), max(0, bb[1] - m), min(im.width, bb[2] + m), min(im.height, bb[3] + m))).convert("RGB").save(dst)
'''


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    views = args or VIEWS
    quick = "--quick" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        export(t)
        cfg = {"tmp": str(t), "views": views, "quick": quick, "pots": POTS, "jacks": JACKS, "origin": ORIGIN, "dy": DY,
               "z_control": Z_CONTROL, "z_card": Z_CARD, "blend": str(OUT / "258_scene.blend") if "--blend" in sys.argv else ""}
        (t / "cfg.json").write_text(json.dumps(cfg))
        r = subprocess.run([BLENDER, "-b", "--factory-startup", "-P", str(pathlib.Path(__file__).with_name("blender_scene.py")),
                            "--", str(t / "cfg.json")], capture_output=True, text=True)
        if r.returncode or "Traceback" in r.stdout + r.stderr:
            print(r.stdout[-4000:], r.stderr[-4000:]); sys.exit(1)
        for v in views:
            dst = OUT / f"258_render_{v}.png"
            subprocess.run([PIL_PY, "-I", "-c", FINISH, str(t / f"{v}.png"), str(dst)], check=True)
            print("wrote", dst.relative_to(ROOT.parent))


if __name__ == "__main__":
    main()
