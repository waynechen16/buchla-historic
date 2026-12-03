#!/usr/bin/env python3
"""JLCPCB fabrication packages for the 258 boards (bare PCB: Gerbers + Excellon drill).

  fab/258-control_jlcpcb.zip   control board, 1 per module
  fab/258-vco-oneside_jlcpcb.zip  the VCO card (one-side, 80 x 44 mm), 2 per module (the same board twice)
  fab/258-panel_jlcpcb.zip     faceplate, 1 per module: 1.6 mm, black mask, white silkscreen, ENIG; every hole and slot is on
                               Edge.Cuts (milled), so its drill files are empty; order with "Remove Order Number"

Gerbers with Protel extensions, no X2 / netlist attributes, soldermask subtracted from silk; drill in mm, absolute
origin, PTH and NPTH separate, oval holes as G85 slots (all as JLCPCB asks for KiCad). Also prints the board size,
smallest drill and hole counts read back from the files, for the order form.
Run:  python3 -I 258/tools/gen_fab.py [control] [vco-oneside] [panel]      (no name = these three)
The two-sided VCO card (the fallback) is made only when named, into fallback/ (not fab/: 2026-12-03, not ordered):
      python3 -I 258/tools/gen_fab.py vco   -> fallback/258-vco_jlcpcb.zip
"""
import pathlib, re, subprocess, sys, tempfile, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
OUT = ROOT / "fab"
OUT.mkdir(exist_ok=True)

ALL = ("control", "vco", "vco-oneside", "panel")
which = [a for a in sys.argv[1:] if not a.startswith("-")] or [a for a in ALL if a != "vco"]
assert set(which) <= set(ALL), f"boards: {ALL}"
for name in which:
    pcb = ROOT / f"kicad/258-{name}.kicad_pcb"
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([CLI, "pcb", "export", "gerbers", "-o", d, "-l", LAYERS, "--no-x2", "--no-netlist",
                        "--subtract-soldermask", str(pcb)], check=True, capture_output=True)
        subprocess.run([CLI, "pcb", "export", "drill", "-o", d + "/", "--format", "excellon", "--drill-origin", "absolute",
                        "--excellon-units", "mm", "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate",
                        "--excellon-separate-th", str(pcb)], check=True, capture_output=True)
        files = sorted(pathlib.Path(d).iterdir())
        z = (OUT if name != "vco" else ROOT / "fallback") / f"258-{name}_jlcpcb.zip"
        z.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(f, f.name)
        # read back: outline size, drills
        edge = next(f for f in files if f.suffix.lower() in (".gm1", ".gko") or "Edge_Cuts" in f.name).read_text()
        pts = [(int(x), int(y)) for x, y in re.findall(r"^X(-?\d+)Y(-?\d+)", edge, re.M)]   # end points (arcs bulge 1 mm at most)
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
        drills = f"{sum(hits.values())} holes, drills {sizes[0]:.2f} .. {sizes[-1]:.2f} mm" if sizes else \
            f"no drilled holes; {len(re.findall(r'^G0?[23]', edge, re.M))} arcs on the outline layer (holes and slots are milled)"
        print(f"{z.relative_to(ROOT)}: {len(files)} files; board {(max(xs) - min(xs)) * scale:.2f} x {(max(ys) - min(ys)) * scale:.2f} mm; {drills}")
        for f in files:
            print("   ", f.name)
