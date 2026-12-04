"""Interactive HTML BOMs for the two 281 boards -> docs/bom/281_control_ibom.html, 281_main_ibom.html
(run with KiCad's own python3; add `control` or `main` to make only one).

Uses the InteractiveHtmlBom plugin installed for KiCad 7 (v2.8), patched in a temp dir as 206 / 258 gen_ibom.py do (SWIG sequences
indexed, sub-shapes cast, PCB_FIELD drawn; the installed plugin is not touched). Value, Footprint, MPN, Spec and Origin come from the
schematic netlist (kicadxml). "Fit" says who fits each part: everything by hand for now (no JLCPCB assembly files for 281 yet).
Checkboxes Sourced and Placed. "Unit price" and "Sourced website" are filled in on the page; "Total" = Unit price x Quantity, and
the header bar adds the totals up per board. The Save button (tools/ibom_user.js, the 258 one) downloads the page with the ticks,
prices and websites written into it: those edits live in the saved copy (~/Downloads), not in this file, and a regenerated page
starts blank, so carry a saved copy's erb-edits over before replacing it.
The main board silkscreen was edited by hand (15 references hidden): click a row and the page shows where the part is."""
import html, os, pathlib, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PLUGIN = pathlib.Path.home() / "Documents/KiCad/7.0/3rdparty/plugins/org_openscopeproject_InteractiveHtmlBom"
BOARDS = {"control": "281-control", "main": "281-main"}
INFO = {"control": "281 control 板：面板零件（正面）與觸發、輸出、燈驅動零件（背面），全部手焊",
        "main": "281 主板：零件全在背面，目前全部列為手焊（尚未決定 JLCPCB 貼片）；15 個位號沒有印在板上，點表格的列看位置"}
CSS = """
#erb-bar { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 6px 10px; font-size: 13px;
           background: #eef3f8; color: #222; border-bottom: 1px solid #ccd; }
.dark #erb-bar { background: #2a3038; color: #ddd; border-color: #444; }
#erb-save { white-space: nowrap; flex: none; padding: 3px 14px; font-size: 13px; cursor: pointer; }
#erb-board-total { font-weight: bold; }
#erb-status.erb-dirty { color: #c33; font-weight: bold; }
.erb-webcell { min-width: 10em; }
.erb-pricecell { min-width: 6em; }
td.erb-total { white-space: nowrap; text-align: right; }
span.erb-text { display: block; white-space: pre-line; }
a.erb-link { display: block; overflow-wrap: anywhere; word-break: break-all; }
button.erb-edit { width: auto; height: auto; min-width: 0; background-image: none; font-size: 11px; line-height: 1.4;
                  padding: 0 5px; margin: 2px 0 0; cursor: pointer; opacity: .6; }
button.erb-edit:hover { opacity: 1; }
textarea.erb-web { width: 100%; box-sizing: border-box; font-size: 12px; resize: vertical; background: transparent; color: inherit; border: 1px solid #9997; }
.bom td { user-select: text; -webkit-user-select: text; }
"""

which = sys.argv[1:] or list(BOARDS)
if bad := [w for w in which if w not in BOARDS]:
    sys.exit(f"unknown board {bad}; choose from {list(BOARDS)}")
if not PLUGIN.exists():
    sys.exit(f"InteractiveHtmlBom not found at {PLUGIN}")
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
    raw = d / "281.xml"
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(raw), str(ROOT / "kicad/281.kicad_sch")], check=True, capture_output=True)
    web = p / "web"
    (web / "user.js").write_text((ROOT / "tools/ibom_user.js").read_text())
    (web / "user.css").write_text(CSS)
    for board in which:
        (web / "userheader.html").write_text(
            f'<div id="erb-bar"><span>{html.escape(INFO[board])}</span><span id="erb-board-total"></span>'
            '<button id="erb-save">存檔</button><span id="erb-status"></span></div>\n'
            '<script id="erb-edits" type="application/json">null</script>\n')
        tree = ET.parse(raw)
        for c in tree.iter("comp"):
            fields = c.find("fields")
            if fields is None:
                fields = ET.SubElement(c, "fields")
            for name, text in (("Fit", "hand"), ("Unit price", ""), ("Total", ""), ("Sourced website", "")):
                ET.SubElement(fields, "field", name=name).text = text
        xml = d / f"{board}.xml"; tree.write(xml, encoding="utf-8", xml_declaration=True)
        name = f"281_{board}_ibom"
        r = subprocess.run([sys.executable, str(p / "generate_interactive_bom.py"), "--no-browser", "--dest-dir", str(out), "--name-format", name,
                            "--include-tracks", "--include-nets", "--highlight-pin1", "all", "--extra-data-file", str(xml),
                            "--show-fields", "Value,Footprint,MPN,Spec,Fit,Unit price,Total,Sourced website,Origin",
                            "--group-fields", "Value,Footprint,MPN,Spec,Fit,Unit price", "--checkboxes", "Sourced,Placed",
                            str(ROOT / f"kicad/{BOARDS[board]}.kicad_pcb")],
                           env={**os.environ, "INTERACTIVE_HTML_BOM_NO_DISPLAY": "1"}, capture_output=True, text=True)
        if r.returncode or not (out / f"{name}.html").exists():
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        print("wrote", (out / f"{name}.html").relative_to(ROOT))
