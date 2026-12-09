"""Interactive HTML BOMs for the two 206 boards -> docs/bom/206_main_ibom.html, 206_panel_ibom.html
(run with KiCad's own python3; add `main` or `panel` to make only one). The same columns as 258's (258/tools/gen_ibom.py).

Uses the InteractiveHtmlBom plugin installed for KiCad 7 (v2.8). That version predates KiCad 10, so a copy is patched in a
temp dir: SWIG sequences are indexed instead of iterated, sub-shapes are cast to their real type, and PCB_FIELD (KiCad 8+
reference text) is drawn. The installed plugin itself is not touched.
Spec and MPN come from the schematic netlist (kicadxml) for the main board, from docs/206_panel_bom.csv for the faceplate
(it has no schematic). A "Fit" field says who fits each part: "JLCPCB" for what fab/206-<board>_bom.csv places and is
selected in the order, "hand" for the rest (fab/206_handfit.csv, UNSELECTED below, every through-hole part).
Checkboxes Sourced and Placed. "JLCPCB Quote" is each JLCPCB line's extended price for the order: from the cart once it is
read into docs/bom/206_<board>_jlc_quote.csv (columns LCSC, Type, Qty ordered, Ext. Price USD, MPN, as 258's; set CART),
until then the catalogue estimate tools/gen_jlc_smt.py writes (docs/bom/206_<board>_jlc_estimate.csv, marked 目錄價).
"Unit price" is what one fitted part costs (extended price / boards ordered / parts on one board) and, for every other
part, a price filled in on the page; "Total" is worked out on the page as Unit price x Quantity, and the header bar adds
them up into a price per board (one sum per currency, with the count of parts that have no price yet).
"Sourced website" is filled in on the page; its Save button (tools/ibom_user.js) downloads the page with the ticks, the
prices and the websites written into it.
Run it again whenever a board or fab/206-*_bom.csv changes (a regenerated page starts again with no websites)."""
import csv, html, os, pathlib, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PLUGIN = pathlib.Path.home() / "Documents/KiCad/7.0/3rdparty/plugins/org_openscopeproject_InteractiveHtmlBom"
BOARDS = {"main": "206", "panel": "206-panel"}
# the JLCPCB cart per board, once read (date, boards ordered, PCB and PCBA subtotals in USD); None = not quoted yet
CART = {"main": None, "panel": None}
ORDER = 5                                      # boards per order, for the estimate (as gen_jlc_smt.py BOARDS)
# on the JLCPCB BOM but left unselected in the order on purpose (fitted by hand)
UNSELECTED = set()
# parts with a known source, written into "Sourced website" (the page can still change them)
SOURCED = {f"PD{i}": "https://item.taobao.com/item.htm?id=732322020518" for i in range(1, 13)}   # XINGLIGHT XL-1606UWC white, 50 pcs (2026-12-06)

which = sys.argv[1:] or list(BOARDS)
if bad := [w for w in which if w not in BOARDS]:
    sys.exit(f"unknown board {bad}; choose from {list(BOARDS)}")
if not PLUGIN.exists():
    sys.exit(f"InteractiveHtmlBom not found at {PLUGIN}")


def refs_of(s):
    """'R1-R3,R7' -> R1 R2 R3 R7"""
    out = []
    for part in s.split(","):
        part = part.strip()
        m = re.fullmatch(r"([A-Z]+)(\d+)-([A-Z]+)(\d+)", part)
        out += [f"{m[1]}{i}" for i in range(int(m[2]), int(m[4]) + 1)] if m else [part]
    return out


def pricing(board):
    """refs placed by JLCPCB, ref -> quote text, ref -> unit price, header text"""
    with open(ROOT / f"fab/206-{board}_bom.csv", newline="") as f:
        lines = {r["JLCPCB Part #"]: [d.strip() for d in r["Designator"].split(",")] for r in csv.DictReader(f)}
    jlc = {ref for refs in lines.values() for ref in refs} - UNSELECTED
    cart = CART[board]
    src = ROOT / f"docs/bom/206_{board}_jlc_{'quote' if cart else 'estimate'}.csv"
    with open(src, newline="") as f:
        q = list(csv.DictReader(f))
    boards = cart["boards"] if cart else ORDER
    tag = "" if cart else "（目錄價）"
    stale = [r["LCSC"] for r in q if r["LCSC"] not in lines]
    quote, unit = {}, {}
    for r in q:
        if r["LCSC"] in stale:
            continue
        for ref in lines[r["LCSC"]]:
            quote[ref] = f'${r["Ext. Price USD"]} / {r["Qty ordered"]} pcs{tag}'
            unit[ref] = f'${float(r["Ext. Price USD"]) / boards / len(lines[r["LCSC"]]):.4f}'
    missing = sorted(jlc - set(quote))
    for ref in missing:
        quote[ref] = "不在購物車（重新上傳 BOM／CPL 後再報價）"
    total = sum(float(r["Ext. Price USD"]) for r in q if r["LCSC"] not in stale)
    ext = sum(r["Type"] == "Extended" for r in q if r["LCSC"] not in stale)
    if cart:
        info = (f"JLCPCB 報價（購物車 {cart['date']}，{boards} 片）：零件 {len(q) - len(stale)} 種 ${total:.2f}；"
                f"PCBA 小計 ${cart['pcba']:.2f}（含零件、貼片與工程費）；PCB ${cart['pcb']:.2f}")
    else:
        info = (f"尚未向 JLCPCB 報價：JLCPCB Quote 是目錄價估算（{boards} 片，本機料號資料庫 2026-11-22）："
                f"零件 {len(q) - len(stale)} 種 ${total:.2f}，其中擴充零件 {ext} 種（每種另收約 $3 換料費，未計入）；"
                f"上傳 BOM／CPL 後把購物車讀進 docs/bom/206_{board}_jlc_quote.csv 並設定 CART")
    info += (f"；不在報價裡：{', '.join(missing)}" if missing else "") + (f"；已不用的料號：{', '.join(stale)}" if stale else "")
    return jlc, quote, unit, info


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


def netlist_xml(board, d):
    """component fields for the board: the schematic netlist (main) or the faceplate BOM csv (panel)"""
    raw = d / f"{board}-raw.xml"
    if board == "main":
        subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(raw), str(ROOT / "kicad/206.kicad_sch")],
                       check=True, capture_output=True)
        return ET.parse(raw)
    root = ET.Element("export"); comps = ET.SubElement(root, "components")
    with open(ROOT / "docs/206_panel_bom.csv", newline="") as f:
        for r in csv.DictReader(f):
            for ref in refs_of(r["Refs"]):
                c = ET.SubElement(comps, "comp", ref=ref); fl = ET.SubElement(c, "fields")
                ET.SubElement(fl, "field", name="Spec").text = r["Spec"]
                ET.SubElement(fl, "field", name="MPN").text = r["MPN"]
    return ET.ElementTree(root)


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
    web = p / "web"
    (web / "user.js").write_text((ROOT / "tools/ibom_user.js").read_text())
    (web / "user.css").write_text(CSS)
    for board in which:
        jlc, quote, unit, info = pricing(board)
        (web / "userheader.html").write_text(
            f'<div id="erb-bar"><span>{html.escape(info)}</span><span id="erb-board-total"></span>'
            '<button id="erb-save">存檔</button><span id="erb-status"></span></div>\n'
            '<script id="erb-edits" type="application/json">null</script>\n')
        tree = netlist_xml(board, d)
        for c in tree.iter("comp"):
            fields = c.find("fields")
            if fields is None:
                fields = ET.SubElement(c, "fields")
            j = c.get("ref") in jlc
            ET.SubElement(fields, "field", name="Fit").text = "JLCPCB" if j else "hand"
            ET.SubElement(fields, "field", name="JLCPCB Quote").text = quote.get(c.get("ref"), "") if j else ""
            ET.SubElement(fields, "field", name="Unit price").text = unit.get(c.get("ref"), "") if j else ""
            ET.SubElement(fields, "field", name="Total").text = ""          # filled on the page: Unit price x Quantity
            ET.SubElement(fields, "field", name="Sourced website").text = SOURCED.get(c.get("ref"), "")
        xml = d / f"{board}.xml"; tree.write(xml, encoding="utf-8", xml_declaration=True)
        name = f"206_{board}_ibom"
        r = subprocess.run([sys.executable, str(p / "generate_interactive_bom.py"), "--no-browser", "--dest-dir", str(out), "--name-format", name,
                            "--include-tracks", "--include-nets", "--highlight-pin1", "all", "--extra-data-file", str(xml),
                            "--show-fields", "Value,Footprint,MPN,Fit,JLCPCB Quote,Unit price,Total,Sourced website,Spec",
                            "--group-fields", "Value,Footprint,MPN,Fit,JLCPCB Quote,Unit price", "--checkboxes", "Sourced,Placed",
                            "--blacklist", "TP*", str(ROOT / f"kicad/{BOARDS[board]}.kicad_pcb")],
                           env={**os.environ, "INTERACTIVE_HTML_BOM_NO_DISPLAY": "1"}, capture_output=True, text=True)
        if r.returncode or not (out / f"{name}.html").exists():
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        print("wrote", (out / f"{name}.html").relative_to(ROOT))
