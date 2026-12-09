"""281 assembly in 3D (2026-12-09): faceplate, control board and main board stacked as built.
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 281/tools/gen_assembly.py [--no-step]
Heights from the panel front: panel 1.6, then 10 mm to the control board front (the jack body 9 + shoulder 1 and the T812
body 8.89 + 1.1 meet the panel back), control board 1.6, the M3 standoffs 11 mm, main board front 24.2 below the panel front.
The two boards are exported to STEP (with their parts) and hung as 3D models under a copy of the faceplate, so the faceplate
renders with its stackup colours (black mask, ENIG, white silk). Writes docs/3d/281_3d_assembly_{iso,back_iso,side,front}.png,
and docs/3d/281_assembly.step.zip (one STEP of everything; KiCad's default colours) unless --no-step.
Only reads the board files."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]; K = ROOT / "kicad"; D3 = ROOT / "docs/3d"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PANEL, GAP, BOARD, STANDOFF = 1.6, 10.0, 1.6, 11.0
Z = {"control": -(PANEL + GAP + BOARD), "main": -(PANEL + GAP + BOARD + STANDOFF + BOARD)}   # model offsets; exported boards have their front at z 1.6
VIEWS = {"iso": ("2400", "2000", "-55,0,35", "0.85"), "back_iso": ("2400", "2000", "125,0,35", "0.85"),
         "side": ("2400", "1300", "-90,0,90", "1.1"), "front": ("1700", "2000", None, None)}


def run(*a):
    subprocess.run([CLI, *a], check=True, capture_output=True)


PY = "/opt/homebrew/bin/python3"                       # KiCad's python has no Pillow: crop with the system one
CROP = ("import sys\nfrom PIL import Image\nim=Image.open(sys.argv[1]).convert('RGBA'); bb=im.getchannel('A').point(lambda a:255 if a>8 else 0).getbbox()\n"
        "im.crop((max(0,bb[0]-24),max(0,bb[1]-24),min(im.width,bb[2]+24),min(im.height,bb[3]+24))).save(sys.argv[2])")


def crop(src, dst):
    subprocess.run([PY, "-I", "-c", CROP, str(src), str(dst)], check=True); print("wrote", dst)


with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t); step = {}
    for n in ("control", "main"):
        step[n] = t / f"{n}.step"
        run("pcb", "export", "step", "-f", "--user-origin", "0x0mm", "--include-soldermask", "--include-silkscreen", "--include-pads",
            "-o", str(step[n]), str(K / f"281-{n}.kicad_pcb"))
    b = pcbnew.LoadBoard(str(K / "281-panel.kicad_pcb"))
    fp = pcbnew.FOOTPRINT(b); fp.SetReference("ASM"); fp.SetPosition(pcbnew.VECTOR2I(0, 0)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    for n in ("control", "main"):
        m = pcbnew.FP_3DMODEL(); m.m_Filename = str(step[n]); m.m_Offset = pcbnew.VECTOR3D(0, 0, Z[n]); fp.Models().append(m)
    b.Add(fp); asm = t / "281-assembly.kicad_pcb"; pcbnew.SaveBoard(str(asm), b); shutil.copy(K / "281-panel.kicad_pro", t / "281-assembly.kicad_pro")
    for v, (w, h, rot, zoom) in VIEWS.items():
        png = t / f"{v}.png"
        run("pcb", "render", "--quality", "high", "--use-board-stackup-colors", "--width", w, "--height", h,
            *(["--rotate", rot, "--zoom", zoom] if rot else ["--side", "top"]), "-o", str(png), str(asm))
        crop(png, D3 / f"281_3d_assembly_{v}.png")
    if "--no-step" not in sys.argv:
        out = t / "281_assembly.step"
        run("pcb", "export", "step", "-f", "--user-origin", "0x0mm", "--include-silkscreen", "--include-soldermask", "-o", str(out), str(asm))
        z = D3 / "281_assembly.step.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as f:
            f.write(out, out.name)
        print(f"wrote {z} ({z.stat().st_size / 1e6:.1f} MB; STEP {out.stat().st_size / 1e6:.0f} MB)")
