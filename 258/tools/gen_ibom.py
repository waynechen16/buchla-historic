"""Interactive HTML BOMs for the boards that are ordered -> docs/bom/258_control_ibom.html, 258_vco_oneside_ibom.html
(run with KiCad's own python3; add `control` or `vco-oneside` to make only one).

Uses the InteractiveHtmlBom plugin installed for KiCad 7 (v2.8), patched in a temp dir exactly as 206/tools/gen_ibom.py does
(the installed plugin is not touched). Part, Package and Note come from the schematic netlist (kicadxml). A "Fit" field says who
fits each part: on the one-side VCO card "JLCPCB" for what the JLCPCB files place and is selected in the order, "hand" for the rest
(fab/258_handfit.csv, the parts left unselected on purpose below, and every through-hole part); the control board is all by hand.
Run it again whenever a board or fab/258-vco-oneside_bom.csv changes."""
import csv, os, pathlib, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PLUGIN = pathlib.Path.home() / "Documents/KiCad/7.0/3rdparty/plugins/org_openscopeproject_InteractiveHtmlBom"
BOARDS = {"control": "258-control", "vco-oneside": "258-vco-oneside"}
# on the JLCPCB BOM but left unselected in the order on purpose (2026-12-03): too dear there, fitted by hand
UNSELECTED = {"IC101", "U101", "U102", "Q111", "R116", "R120B", "R124", "R132", "R110", "R119", "R145", "R161", "R170"}

which = sys.argv[1:] or list(BOARDS)
if bad := [w for w in which if w not in BOARDS]:
    sys.exit(f"unknown board {bad}; choose from {list(BOARDS)}")
if not PLUGIN.exists():
    sys.exit(f"InteractiveHtmlBom not found at {PLUGIN}")

jlc = set()
with open(ROOT / "fab/258-vco-oneside_bom.csv", newline="") as f:
    for row in csv.DictReader(f):
        jlc |= {d.strip() for d in row["Designator"].split(",")}
jlc -= UNSELECTED


def fit(board, ref):
    return "JLCPCB" if board == "vco-oneside" and ref in jlc else "hand"


out = ROOT / "docs/bom"
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d); p = d / "ibom"; shutil.copytree(PLUGIN, p)
    k = p / "ecad/kicad.py"; s = k.read_text()
    for a, b in (("for s in shape.GetSubshapes():", "for s in _seq(shape.GetSubshapes()):"), ("for s in d.GetShapes():", "for s in _seq(d.GetShapes()):"),
                 ('elif d.GetClass() in ["PTEXT", "MTEXT", "FP_TEXT", "PCB_TEXT"]:', 'elif d.GetClass() in ["PTEXT", "MTEXT", "FP_TEXT", "PCB_TEXT", "PCB_FIELD"]:'),
                 ("import pcbnew\n", "import pcbnew\n\n\ndef _seq(v):\n    return [(x.Cast() if hasattr(x, 'Cast') else x) for x in (v[i] for i in range(len(v)))]\n")):
        if a not in s:
            sys.exit(f"InteractiveHtmlBom changed, patch point missing: {a[:50]}")
        s = s.replace(a, b, 1)
    k.write_text(s)
    raw = d / "258.xml"
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(raw), str(ROOT / "kicad/258.kicad_sch")], check=True, capture_output=True)
    for board in which:
        tree = ET.parse(raw)
        for c in tree.iter("comp"):
            fields = c.find("fields")
            if fields is None:
                fields = ET.SubElement(c, "fields")
            ET.SubElement(fields, "field", name="Fit").text = fit(board, c.get("ref"))
        xml = d / f"{board}.xml"; tree.write(xml, encoding="utf-8", xml_declaration=True)
        name = f"258_{board.replace('-', '_')}_ibom"
        r = subprocess.run([sys.executable, str(p / "generate_interactive_bom.py"), "--no-browser", "--dest-dir", str(out), "--name-format", name,
                            "--include-tracks", "--include-nets", "--highlight-pin1", "all", "--extra-data-file", str(xml),
                            "--show-fields", "Value,Footprint,Part,Fit,Note", "--group-fields", "Value,Footprint,Part,Fit",
                            "--checkboxes", "Sourced,Placed", "--blacklist", "TP*", str(ROOT / f"kicad/{BOARDS[board]}.kicad_pcb")],
                           env={**os.environ, "INTERACTIVE_HTML_BOM_NO_DISPLAY": "1"}, capture_output=True, text=True)
        if r.returncode or not (out / f"{name}.html").exists():
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        print("wrote", (out / f"{name}.html").relative_to(ROOT))
