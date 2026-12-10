#!/usr/bin/env python3
"""JLCPCB fabrication packages for the 292 boards (bare PCB: Gerbers + Excellon drill), as 258/tools/gen_fab.py.

  fab/292-control_jlcpcb.zip control board kicad/292-control.kicad_pcb, 80.0 x 108.8 mm, 2 layers, 1 per module
  fab/292-card_jlcpcb.zip    channel card kicad/292-card.kicad_pcb, 39.0 x 44.0 mm, 2 layers, 4 per module
  fab/292-panel_jlcpcb.zip   faceplate kicad/292-panel.kicad_pcb, 1 per module: 1.6 mm, black mask, white silkscreen,
                             ENIG; every hole and slot is on Edge.Cuts (milled), so its drill files are empty

Gerbers with Protel extensions, no X2 / netlist attributes, soldermask subtracted from silk; drill in mm, absolute
origin, PTH and NPTH separate, oval holes as G85 slots (all as JLCPCB asks for KiCad). Prints the board size,
smallest drill and hole counts read back from the files, for the order form. The SMT files (BOM / CPL) next to it
come from tools/gen_jlc_smt.py. Re-run after any change to the board. fab/ holds only what is ordered: the old single
board (kicad/292.kicad_pcb, dropped 2026-12-10) is made only when named, into fallback/292_jlcpcb.zip.
Run:  python3 -I 292/tools/gen_fab.py [control] [card] [panel] [main]      (no name = control, card, panel)
"""
import pathlib, re, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
OUT = ROOT / "fab"
OUT.mkdir(exist_ok=True)

BOARDS = {"control": ("kicad/292-control.kicad_pcb", "fab/292-control_jlcpcb.zip"),
          "card": ("kicad/292-card.kicad_pcb", "fab/292-card_jlcpcb.zip"),
          "panel": ("kicad/292-panel.kicad_pcb", "fab/292-panel_jlcpcb.zip"),
          "main": ("kicad/292.kicad_pcb", "fallback/292_jlcpcb.zip")}
which = [a for a in sys.argv[1:] if not a.startswith("-")] or ["control", "card", "panel"]
assert set(which) <= set(BOARDS), "boards: " + ", ".join(BOARDS)
for name in which:
    pcb = ROOT / BOARDS[name][0]
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([CLI, "pcb", "export", "gerbers", "-o", d, "-l", LAYERS, "--no-x2", "--no-netlist",
                        "--subtract-soldermask", str(pcb)], check=True, capture_output=True)
        subprocess.run([CLI, "pcb", "export", "drill", "-o", d + "/", "--format", "excellon", "--drill-origin", "absolute",
                        "--excellon-units", "mm", "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate",
                        "--excellon-separate-th", str(pcb)], check=True, capture_output=True)
        files = sorted(pathlib.Path(d).iterdir())
        z = ROOT / BOARDS[name][1]
        z.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(f, f.name)
        # read back: outline size, drills
        edge = next(f for f in files if f.suffix.lower() in (".gm1", ".gko") or "Edge_Cuts" in f.name).read_text()
        pts = [(int(x), int(y)) for x, y in re.findall(r"^X(-?\d+)Y(-?\d+)", edge, re.M)]   # end points (corner arcs: R 1 mm)
        xs = [x for x, _ in pts]; ys = [y for _, y in pts]
        scale = 1e-6 if "%FSLAX46Y46*%" in edge else 1e-5
        tools, hits = {}, {}
        for f in files:
            if f.suffix.lower() != ".drl":
                continue
            cur = None
            for line in f.read_text().splitlines():
                m = re.match(r"T(\d+)C([\d.]+)", line)
                if m:
                    tools[(f.name, m[1])] = float(m[2])
                elif re.fullmatch(r"T\d+", line):
                    cur = (f.name, line[1:])
                elif cur and line.startswith("X"):
                    hits[cur] = hits.get(cur, 0) + 1
        sizes = sorted({v for k, v in tools.items() if hits.get(k)})
        per = {f.name: sum(n for (fn, _), n in hits.items() if fn == f.name) for f in files if f.suffix.lower() == ".drl"}
        drills = f"{sum(hits.values())} holes, drills {sizes[0]:.2f} .. {sizes[-1]:.2f} mm {per}" if sizes else \
            f"no drilled holes; {len(re.findall(r'^G0?[23]', edge, re.M))} arcs on the outline layer (holes and slots are milled)"
        print(f"{z.relative_to(ROOT)}: {len(files)} files; board {(max(xs) - min(xs)) * scale:.2f} x {(max(ys) - min(ys)) * scale:.2f} mm; {drills}")
        for f in files:
            print("   ", f.name)
