"""206 product renders in Blender (2026-12-27), same method as 258/tools/render_blender.py: the 2 mm faceplate and the main board
stacked 10 mm apart (SPEC 7.7), plus the parts that are not in the board files: jack nuts, toggle nuts, toggle caps (PROGRAM dark blue,
MONITOR yellow), slot light guides and fader caps.
    python3 -I 206/tools/render_blender.py [--quick] [--blend] [--lever=delta|pta] [--mask=green|black|blue] [view ...]
Views: hero (front and back three-quarter views side by side, plain white; also written with a transparent background), iso back_iso
front back left right top.
--lever=delta (default): the DELTA fader that was bought: its lever top is 11.5 mm above the board, with the 3D-printed cap
(fab/fader_cap/206_fader_cap_fit1.85.stl, docs/reviews/2026-12-25_fader_delta_cap.md). The fader body is still the PTA4543 STEP
of the board file, only the lever is replaced. --lever=pta: the PTA4543 lever as in the board file, with a plain 4 x 8 mm cap (SPEC 6).
--mask: main board solder mask; green is what fab/README suggests (any colour can be ordered), pads are HASL (tin).
Steps: kicad-cli exports both boards to GLB, Blender 3.6 renders with Cycles to RGBA, Pillow puts it on white and crops.
Writes docs/3d/render/206_render_<view>.png (--quick: to the folder given by --out=). Only reads the board files."""
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
PIL_PY = "/opt/homebrew/bin/python3"
VIEWS = ["hero", "iso", "back_iso", "front", "back", "left", "right", "top"]

INK = json.loads((ROOT / "panel/206_panel_ink.json").read_text())     # panel geometry exported by gen_panel.py
ORIGIN = (50.0, 30.0)                                                 # panel origin in the KiCad files
PANEL_T, GAP, BOARD_T = 2.0, 10.0, 1.6
Y_OUT, Y_PRG, Y_MON, Y_IN = 16.5, 88.9, 99.9, 110.8                   # gen_panel.py
# fader positions, mm from the middle of the 45 mm travel (up is positive), just for the picture
LEVELS = [14.0, 5.0, -4.0, 9.0, -9.0, 0.0]
ON = {"program": [1, 1, 1, 1, 0, 1], "monitor": [0, 0, 1, 0, 1, 0]}       # toggles up (1) or down (0), also just for the picture

FINISH = r'''
import sys
from PIL import Image
src, dst, clear = sys.argv[1], sys.argv[2], sys.argv[3]
im = Image.open(src).convert("RGBA")
a = im.getchannel("A").point(lambda v: 255 if v > 6 else 0); bb = a.getbbox(); m = int(0.04 * max(im.size))
box = (max(0, bb[0] - m), max(0, bb[1] - m), min(im.width, bb[2] + m), min(im.height, bb[3] + m))
if clear: im.crop(box).save(clear)
bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im); bg.crop(box).convert("RGB").save(dst)
'''


def opt(name, default):
    return next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith(f"--{name}=")), default)


def main():
    views = [a for a in sys.argv[1:] if not a.startswith("--")] or VIEWS
    quick = "--quick" in sys.argv
    out = pathlib.Path(opt("out", str(ROOT / "docs/3d/render"))); out.mkdir(parents=True, exist_ok=True)
    cuts = [c for c in INK["cuts"] if c[0] == "c"]
    jacks = [c[1:3] for c in cuts if c[2] in (Y_OUT, Y_IN)]
    togs = {"program": [c[1:3] for c in cuts if c[2] == Y_PRG], "monitor": [c[1:3] for c in cuts if c[2] == Y_MON]}
    assert (len(jacks), len(togs["program"]), len(togs["monitor"])) == (12, 6, 6), "panel cut-outs changed: check the Y_ values"
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        ps = [subprocess.Popen([CLI, "pcb", "export", "glb", "-f", "--user-origin", "0x0mm", "--include-tracks", "--include-pads",
                                "--include-zones", "--include-silkscreen", "--include-soldermask", "-o", str(t / f"{n}.glb"),
                                str(ROOT / f"kicad/{f}.kicad_pcb")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
              for n, f in (("panel", "206-panel"), ("main", "206"))]
        if any([p.wait() for p in ps]):
            sys.exit("GLB export failed")
        cfg = {"tmp": str(t), "views": views, "quick": quick, "origin": ORIGIN, "jacks": jacks, "togs": togs, "ch": INK["ch"],
               "y_fad": INK["y_fad"], "guide": INK["guide"], "slot": INK["slot"], "levels": LEVELS, "on": ON, "panel_t": PANEL_T,
               "z_main": -(GAP + BOARD_T), "board_t": BOARD_T, "lever": opt("lever", "delta"), "mask": opt("mask", "green"),
               "cap": str(ROOT / "fab/fader_cap/206_fader_cap_fit1.85.stl"),
               "blend": str(out / "206_scene.blend") if "--blend" in sys.argv else ""}
        for i, v in enumerate(views):                       # one Blender per view: several in one run fill the GPU memory; each picture is saved at once
            (t / "cfg.json").write_text(json.dumps({**cfg, "views": [v], "blend": cfg["blend"] if i == 0 else ""}))
            r = subprocess.run([BLENDER, "-b", "--factory-startup", "-P", str(pathlib.Path(__file__).with_name("blender_scene.py")),
                                "--", str(t / "cfg.json")], capture_output=True, text=True)
            if i == 0:
                print("\n".join(l for l in r.stdout.splitlines() if l.startswith("check")))
            if r.returncode or "Traceback" in r.stdout + r.stderr:
                print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
            dst = out / f"206_render_{v}.png"
            clear = str(out / "206_render_hero_transparent.png") if v == "hero" else ""
            subprocess.run([PIL_PY, "-I", "-c", FINISH, str(t / f"{v}.png"), str(dst), clear], check=True)
            print("wrote", dst, flush=True)


if __name__ == "__main__":
    main()
