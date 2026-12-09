#!/usr/bin/env python3
"""JLCPCB fabrication packages for the 206 boards (bare PCB: Gerbers + Excellon drill), as 258/tools/gen_fab.py.

  fab/206-main_jlcpcb.zip    main board, 2 layers, 1.6 mm
  fab/206-panel_jlcpcb.zip   faceplate: 2.0 mm, black mask, white silkscreen, ENIG; holes and slots on Edge.Cuts (milled);
                             order number at the JLCJLCJLCJLC text on the back ("Specify a location")

Gerbers with Protel extensions, no X2 / netlist attributes, soldermask subtracted from silk; drill in mm, absolute
origin, PTH and NPTH separate, oval holes as G85 slots. Also prints the board size, smallest drill and hole counts read
back from the files, for the order form. The SMT files next to them come from tools/gen_jlc_smt.py.
Run:  python3 -I 206/tools/gen_fab.py [main] [panel]      (no name = both)
"""
import pathlib, re, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
PCB = {"main": "206", "panel": "206-panel"}
OUT = ROOT / "fab"
OUT.mkdir(exist_ok=True)

which = sys.argv[1:] or list(PCB)
assert set(which) <= set(PCB), f"boards: {list(PCB)}"
for name in which:
    pcb = ROOT / f"kicad/{PCB[name]}.kicad_pcb"
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([CLI, "pcb", "export", "gerbers", "-o", d, "-l", LAYERS, "--no-x2", "--no-netlist",
                        "--subtract-soldermask", str(pcb)], check=True, capture_output=True)
        subprocess.run([CLI, "pcb", "export", "drill", "-o", d + "/", "--format", "excellon", "--drill-origin", "absolute",
                        "--excellon-units", "mm", "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate",
                        "--excellon-separate-th", str(pcb)], check=True, capture_output=True)
        files = sorted(pathlib.Path(d).iterdir())
        z = OUT / f"206-{name}_jlcpcb.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(f, f.name)
        edge = next(f for f in files if f.suffix.lower() in (".gm1", ".gko") or "Edge_Cuts" in f.name).read_text()
        pts = [(int(x), int(y)) for x, y in re.findall(r"^X(-?\d+)Y(-?\d+)", edge, re.M)]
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
        drills = f"{sum(hits.values())} holes, drills {sizes[0]:.2f} .. {sizes[-1]:.2f} mm" if sizes else "no drilled holes"
        print(f"{z.relative_to(ROOT)}: {len(files)} files; board {(max(xs) - min(xs)) * scale:.2f} x {(max(ys) - min(ys)) * scale:.2f} mm; {drills}")
        for f in files:
            print("   ", f.name)
