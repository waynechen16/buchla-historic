"""281 product renders in Blender (2026-12-27, as 258/tools/render_blender.py): the faceplate, control board and main board stacked
as in gen_assembly.py, with Buchla-style knobs (blue skirt, aluminium cap, as gen_panel.py's mock-up), nickel jack nuts, toggle nuts,
the nine 2 mm light pipes (lit as in the mock-up), studio lights, white background.
    python3 -I 281/tools/render_blender.py [--quick] [--blend] [view ...]
Views: front back left right top iso back_iso and hero (front and back three-quarter views side by side, like a product photo).
Steps: kicad-cli exports each board to GLB (panel coordinates, with copper, mask and silk), Blender 3.6 (/Applications/Blender.app)
builds the scene (blender_scene.py) and renders with Cycles to RGBA, then Pillow puts it on white and crops.
Writes docs/3d/render/281_render_<view>.png (--blend also saves docs/3d/render/281_scene.blend). Only reads the board files."""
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

# panel geometry, copied from gen_panel.py (importing it would rewrite the panel files); panel origin is KiCad (50, 30)
ORIGIN = (50.0, 30.0)
DJ, P = 6.25, 23.2
YC = [21.5 + P * i for i in range(4)]                  # channel rows
XI, XI2, XK, XO = (8.9, 22.4), 22.4, (36.1, 58.9), 72.0
DSW = -5.35
XL = (69.0, 75.0)                                      # amber quadrature lamp, red channel lamp
XQ, YQ = (5.5, 16.5), 114.0                            # quadrature toggles (Dailywell 2MS1)
KB, KD = (44.4, 109.2), (31.4, 113.2)                  # OR'S level knobs
JAB, JCD = (72.0, 108.6), (58.9, 114.0)                # OR'S outputs
PWRL = (23.7, 108.0)                                   # power lamp
SKIRT, SMALL = 6.3, 5.0
# knobs (name, x, y, skirt radius, cap radius, angle in degrees clockwise from up), angles as the mock-up (gen_panel.py parts())
KNOBS = []
for i, y in enumerate(YC):
    c = "ABCD"[i]
    KNOBS += [(f"ATK_{c}", XK[0], y, SKIRT, 4.0, (-150, -40, 25, 110)[i]), (f"DEC_{c}", XK[1], y, SKIRT, 4.0, (-10, 95, -120, 40)[i])]
KNOBS += [("OR_B", *KB, SMALL, 3.6, -35), ("OR_D", *KD, SMALL, 3.6, 20)]
# jacks (all nickel hex nuts on the PCB panel; the coloured rings are mock-up only)
JACKS = []
for c, y in zip("ABCD", YC):
    JACKS += [(f"TRIG_{c}", XI[0], y + DSW), (f"ATKCV_{c}", XI[0], y + DJ), (f"DECCV_{c}", XI[1], y + DJ),
              (f"PULSE_{c}", XO, y - DJ), (f"OUT_{c}", XO, y + DJ)]
JACKS += [("AB", *JAB), ("CD", *JCD)]
TOGGLES = [(f"Q{i}", x, YQ) for i, x in enumerate(XQ)]  # the T812 mode switches bring their own washer and nut
# light pipes (name, x, y, lit colour or None), lit as the mock-up: amber (1,1,0,0), red (1,0,1,0) per row, power white
AMBER, RED, WHITE = (1.0, 0.45, 0.05), (1.0, 0.05, 0.03), (1.0, 0.95, 0.9)
PIPES = []
for i, y in enumerate(YC):
    PIPES += [(f"QL_{i}", XL[0], y, AMBER if (1, 1, 0, 0)[i] else None), (f"CL_{i}", XL[1], y, RED if (1, 0, 1, 0)[i] else None)]
PIPES += [("PWR", *PWRL, WHITE)]
# board stack (gen_assembly.py): panel 0..1.6, its back 10 mm above the control board front, M3 standoffs 11 mm;
# each exported board has its back at z 0 and front copper at z 1.6, so a board's offset is (its front) - 1.6
Z_CONTROL = -10.0 - 1.6
Z_MAIN = Z_CONTROL - 11.0 - 1.6


def export(tmp):
    for n in ("panel", "control", "main"):
        subprocess.run([CLI, "pcb", "export", "glb", "-f", "--user-origin", "0x0mm", "--include-tracks", "--include-pads",
                        "--include-zones", "--include-silkscreen", "--include-soldermask", "-o", str(tmp / f"{n}.glb"),
                        str(ROOT / f"kicad/281-{n}.kicad_pcb")], check=True, capture_output=True)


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
        cfg = {"tmp": str(t), "views": views, "quick": quick, "knobs": KNOBS, "jacks": JACKS, "toggles": TOGGLES, "pipes": PIPES,
               "origin": ORIGIN, "z_control": Z_CONTROL, "z_main": Z_MAIN,
               "blend": str(OUT / "281_scene.blend") if "--blend" in sys.argv else ""}
        (t / "cfg.json").write_text(json.dumps(cfg))
        r = subprocess.run([BLENDER, "-b", "--factory-startup", "-P", str(pathlib.Path(__file__).with_name("blender_scene.py")),
                            "--", str(t / "cfg.json")], capture_output=True, text=True)
        if r.returncode or "Traceback" in r.stdout + r.stderr:
            print(r.stdout[-4000:], r.stderr[-4000:]); sys.exit(1)
        for v in views:
            dst = OUT / f"281_render_{v}.png"
            subprocess.run([PIL_PY, "-I", "-c", FINISH, str(t / f"{v}.png"), str(dst)], check=True)
            print("wrote", dst.relative_to(ROOT.parent))


if __name__ == "__main__":
    main()
