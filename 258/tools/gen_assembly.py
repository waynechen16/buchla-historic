"""258 assembly in 3D (2026-12-09): faceplate, control board and the two one-side VCO cards stacked as built.
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 258/tools/gen_assembly.py [--no-step]
Heights from the panel front (as 281/tools/gen_assembly.py; same PJ398SM jacks): panel 1.6, then 10 mm to the control board
front (the jack body 9 + shoulder 1 meet the panel back), control board 1.6, then 11 mm to the VCO cards' front (8.5 mm
sockets + the headers' plastic; SPEC section 8, an estimate not yet checked on parts), cards 1.6. The cards are the one-side
version (kicad/258-vco-oneside.kicad_pcb, drawn at card 1's place); card 2 is the same board 57 mm lower.
All three boards are drawn in the panel's coordinates, so each is exported to STEP (with its parts) at the absolute origin
and hung as a 3D model under a copy of the faceplate, which then renders with its stackup colours (black mask, ENIG,
white silk). Writes docs/3d/258_3d_assembly_{iso,back_iso,side,front,back}.png and docs/3d/258_assembly.step.zip
(one STEP of everything; KiCad's default colours) unless --no-step. Only reads the board files."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[1]; K = ROOT / "kicad"; D3 = ROOT / "docs/3d"
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PANEL, GAP, BOARD, CARDS, DY = 1.6, 10.0, 1.6, 11.0, 57.0
Z_CONTROL = -(PANEL + GAP + BOARD)                  # model offsets; an exported board has its front at z 1.6
Z_CARD = Z_CONTROL - CARDS - BOARD
MODELS = (("control", (0, 0, Z_CONTROL)), ("vco-oneside", (0, 0, Z_CARD)), ("vco-oneside", (0, -DY, Z_CARD)))
VIEWS = {"iso": ("2400", "2000", "-55,0,35", "0.85"), "back_iso": ("2400", "2000", "125,0,35", "0.85"),
         "side": ("2400", "1300", "-90,0,90", "1.1"), "front": ("1700", "2000", None, "top"),
         "back": ("1700", "2000", None, "bottom")}


def run(*a):
    subprocess.run([CLI, *a], check=True, capture_output=True)


PY = "/opt/homebrew/bin/python3"                       # KiCad's python has no Pillow: crop with the system one
CROP = ("import sys\nfrom PIL import Image\nim=Image.open(sys.argv[1]).convert('RGBA'); bb=im.getchannel('A').point(lambda a:255 if a>8 else 0).getbbox()\n"
        "im.crop((max(0,bb[0]-24),max(0,bb[1]-24),min(im.width,bb[2]+24),min(im.height,bb[3]+24))).save(sys.argv[2])")


def crop(src, dst):
    subprocess.run([PY, "-I", "-c", CROP, str(src), str(dst)], check=True); print("wrote", dst.relative_to(ROOT))


D3.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t); step = {}
    for n in {n for n, _ in MODELS}:
        step[n] = t / f"{n}.step"
        run("pcb", "export", "step", "-f", "--user-origin", "0x0mm", "--include-soldermask", "--include-silkscreen", "--include-pads",
            "-o", str(step[n]), str(K / f"258-{n}.kicad_pcb"))
    b = pcbnew.LoadBoard(str(K / "258-panel.kicad_pcb"))
    fp = pcbnew.FOOTPRINT(b); fp.SetReference("ASM"); fp.SetPosition(pcbnew.VECTOR2I(0, 0)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    for n, off in MODELS:
        m = pcbnew.FP_3DMODEL(); m.m_Filename = str(step[n]); m.m_Offset = pcbnew.VECTOR3D(*off); fp.Models().append(m)
    b.Add(fp); asm = t / "258-assembly.kicad_pcb"; pcbnew.SaveBoard(str(asm), b); shutil.copy(K / "258-panel.kicad_pro", t / "258-assembly.kicad_pro")
    for v, (w, h, rot, zoom) in VIEWS.items():
        png = t / f"{v}.png"
        run("pcb", "render", "--quality", "high", "--use-board-stackup-colors", "--width", w, "--height", h,
            *(["--rotate", rot, "--zoom", zoom] if rot else ["--side", zoom]), "-o", str(png), str(asm))
        crop(png, D3 / f"258_3d_assembly_{v}.png")
    if "--no-step" not in sys.argv:
        out = t / "258_assembly.step"
        run("pcb", "export", "step", "-f", "--user-origin", "0x0mm", "--include-silkscreen", "--include-soldermask", "-o", str(out), str(asm))
        z = D3 / "258_assembly.step.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as f:
            f.write(out, out.name)
        print(f"wrote {z.relative_to(ROOT)} ({z.stat().st_size / 1e6:.1f} MB; STEP {out.stat().st_size / 1e6:.0f} MB)")
