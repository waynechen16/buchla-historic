"""Interactive HTML BOMs for the boards that are ordered -> docs/bom/258_control_ibom.html, 258_vco_oneside_ibom.html
(run with KiCad's own python3; add `control` or `vco-oneside` to make only one).

Uses the InteractiveHtmlBom plugin installed for KiCad 7 (v2.8), patched in a temp dir exactly as 206/tools/gen_ibom.py does
(the installed plugin is not touched). Part, Package and Note come from the schematic netlist (kicadxml). A "Fit" field says who
fits each part: on the one-side VCO card "JLCPCB" for what the JLCPCB files place and is selected in the order, "hand" for the rest
(fab/258_handfit.csv, the parts left unselected on purpose below, and every through-hole part); the control board is all by hand.
Checkboxes Sourced, 備料 (parts kitted for the build; 2026-12-12) and Placed. "JLCPCB Quote" is each JLCPCB line's
extended price for the order as the cart showed it (docs/bom/258_vco_oneside_jlc_quote.csv, CART below); "Unit price" is what one
fitted part costs (extended price / boards ordered / parts on one board) and, for every other part, a price filled in on the
page; "Total" is worked out on the page as Unit price x Quantity (the parts in that row, on one board), and the header
bar adds them up into a price per board (one sum per currency, with the count of parts that have no price yet).
"Sourced website" is filled in on the page; its Save button (tools/ibom_user.js) downloads the page with the ticks, the prices
and the websites written into it.
Run it again whenever a board or fab/258-vco-oneside_bom.csv changes (a regenerated page starts again with no websites)."""
import csv, html, os, pathlib, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PLUGIN = pathlib.Path.home() / "Documents/KiCad/7.0/3rdparty/plugins/org_openscopeproject_InteractiveHtmlBom"
BOARDS = {"control": "258-control", "vco-oneside": "258-vco-oneside"}
# the JLCPCB cart (read 2026-12-04, after the new BOM / CPL upload): one-side VCO card, 5 boards;
# parts per line in docs/bom/258_vco_oneside_jlc_quote.csv
CART = {"date": "2026-12-06", "boards": 5, "pcb": 2.00, "pcba": 127.90}
# on the JLCPCB BOM but left unselected in the order on purpose: too dear there, fitted by hand;
# IC103 / IC106 (the matched pairs) bought on Taobao and fitted by hand as well (2026-12-03).
# As the cart of 2026-12-04 shows it: R116 / R132 33k now placed by JLCPCB; R117 37.4k 0.1% left unselected
UNSELECTED = {"IC101", "U101", "U102", "Q111", "R110", "R117", "R119", "R145", "R161", "R170",
              "IC103", "IC106"}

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
quote, unit = {}, {}                        # ref -> "$ext / qty pcs" of its JLCPCB line, and ext / qty
with open(ROOT / "fab/258-vco-oneside_bom.csv", newline="") as f:
    lines = {r["JLCPCB Part #"]: [d.strip() for d in r["Designator"].split(",")] for r in csv.DictReader(f)}
with open(ROOT / "docs/bom/258_vco_oneside_jlc_quote.csv", newline="") as f:
    q = list(csv.DictReader(f))
stale = [r["LCSC"] for r in q if r["LCSC"] not in lines]   # in the cart that was read, no longer on the BOM (a part changed since)
for r in q:
    if r["LCSC"] in stale:
        continue
    for ref in lines[r["LCSC"]]:
        quote[ref] = f'${r["Ext. Price USD"]} / {r["Qty ordered"]} pcs'
        # what one fitted part costs: the line's total over the boards ordered and the parts one board uses
        unit[ref] = f'${float(r["Ext. Price USD"]) / CART["boards"] / len(lines[r["LCSC"]]):.4f}'
parts_total = sum(float(r["Ext. Price USD"]) for r in q)
# placed by JLCPCB but not in the cart that was read (a part changed since): no price yet, the page lets one be typed in;
# read the cart again into docs/bom/258_vco_oneside_jlc_quote.csv once the new BOM / CPL are uploaded
missing = sorted(jlc - set(quote))
for ref in missing:
    quote[ref] = "不在購物車（重新上傳 BOM／CPL 後再報價）"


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
    # a reference with a letter suffix (R120B, from the original drawing) gets no unit and lands in its own row: allow it
    u = p / "core/units.py"; s = u.read_text()
    a = 'REFERENCE_REGEX = re.compile("^(r|rv|c|l)(\\\\d+)$")'
    if a not in s:
        sys.exit("InteractiveHtmlBom changed, patch point missing: REFERENCE_REGEX")
    u.write_text(s.replace(a, 'REFERENCE_REGEX = re.compile("^(r|rv|c|l)(\\\\d+[a-z]?)$")', 1))
    raw = d / "258.xml"
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(raw), str(ROOT / "kicad/258.kicad_sch")], check=True, capture_output=True)
    web = p / "web"
    (web / "user.js").write_text((ROOT / "tools/ibom_user.js").read_text())
    (web / "user.css").write_text(CSS)
    for board in which:
        if board == "vco-oneside":
            info = (f"JLCPCB 報價（購物車 {CART['date']}，{CART['boards']} 片）：已選零件 {len(q)} 種 ${parts_total:.2f}；"
                    f"PCBA 小計 ${CART['pcba']:.2f}（含零件、貼片與工程費）；PCB ${CART['pcb']:.2f}"
                    + (f"；不在這次購物車：{', '.join(missing)}" if missing else "")
                    + (f"；購物車裡已不用的料號：{', '.join(stale)}" if stale else ""))
        else:
            info = "控制板不由 JLCPCB 貼片，全部手焊"
        (web / "userheader.html").write_text(
            f'<div id="erb-bar"><span>{html.escape(info)}</span><span id="erb-board-total"></span>'
            '<button id="erb-save">存檔</button><span id="erb-status"></span></div>\n'
            '<script id="erb-edits" type="application/json">null</script>\n')
        tree = ET.parse(raw)
        for c in tree.iter("comp"):
            fields = c.find("fields")
            if fields is None:
                fields = ET.SubElement(c, "fields")
            ET.SubElement(fields, "field", name="Fit").text = fit(board, c.get("ref"))
            j = fit(board, c.get("ref")) == "JLCPCB"
            ET.SubElement(fields, "field", name="JLCPCB Quote").text = quote.get(c.get("ref"), "") if j else ""
            ET.SubElement(fields, "field", name="Unit price").text = unit.get(c.get("ref"), "") if j else ""
            ET.SubElement(fields, "field", name="Total").text = ""          # filled on the page: Unit price x Quantity
            ET.SubElement(fields, "field", name="Sourced website").text = ""
        xml = d / f"{board}.xml"; tree.write(xml, encoding="utf-8", xml_declaration=True)
        name = f"258_{board.replace('-', '_')}_ibom"
        r = subprocess.run([sys.executable, str(p / "generate_interactive_bom.py"), "--no-browser", "--dest-dir", str(out), "--name-format", name,
                            "--include-tracks", "--include-nets", "--highlight-pin1", "all", "--extra-data-file", str(xml),
                            "--show-fields", "Value,Footprint,Part,Fit,JLCPCB Quote,Unit price,Total,Sourced website,Note",
                            "--group-fields", "Value,Footprint,Part,Fit,JLCPCB Quote,Unit price", "--checkboxes", "Sourced,備料,Placed", "--blacklist", "TP*", str(ROOT / f"kicad/{BOARDS[board]}.kicad_pcb")],
                           env={**os.environ, "INTERACTIVE_HTML_BOM_NO_DISPLAY": "1"}, capture_output=True, text=True)
        if r.returncode or not (out / f"{name}.html").exists():
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        print("wrote", (out / f"{name}.html").relative_to(ROOT))
