"""Interactive HTML BOMs for the two 281 boards -> docs/bom/281_control_ibom.html, 281_main_ibom.html
(run with KiCad's own python3; add `control` or `main` to make only one). Same page and columns as 258/tools/gen_ibom.py.

Uses the InteractiveHtmlBom plugin installed for KiCad 7 (v2.8), patched in a temp dir as 206 / 258 gen_ibom.py do (SWIG sequences
indexed, sub-shapes cast, PCB_FIELD drawn; the installed plugin is not touched). Columns as 258: Value, Footprint, Part, Fit,
JLCPCB Quote, Unit price, Total, Sourced website, Note. Part = the netlist Spec with its MPN; Note = the LCSC part JLCPCB fits, or why a part is
fitted by hand (fab/281_handfit.csv), and "new" parts (not on the 1978 drawing). "Fit" = "JLCPCB" for what fab/281-<board>_bom.csv places, "hand"
for the rest (281_handfit.csv and every through-hole part). Checkboxes Sourced and Placed.
"JLCPCB Quote" is each JLCPCB line's extended price for BOARDS_ORDERED boards: from the JLCPCB cart once it has been read into
docs/bom/281_<board>_jlc_quote.csv (columns as 258: LCSC, Type, Qty ordered, Ext. Price USD, MPN); until then an estimate from the
catalogue snapshot (kicad-mcp jlcpcb_parts.db, price break for the quantity), marked as such. "Unit price" is what one fitted part
costs (extended price / boards / parts on one board) and, for every other part, a price filled in on the page; "Total" is worked out
on the page as Unit price x Quantity, and the header bar adds them up into a price per board.
The Save button (tools/ibom_user.js, the 258 one) downloads the page with the ticks, prices and websites written into it: those
edits live in the saved copy (~/Downloads), not in this file, and a regenerated page starts blank, so carry a saved copy's
erb-edits over before replacing it. The main board silkscreen was edited by hand (15 references hidden): click a row and the page
shows where the part is. Run it again whenever a board or the fab/ BOMs change."""
import csv, html, json, os, pathlib, shutil, sqlite3, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
PLUGIN = pathlib.Path.home() / "Documents/KiCad/7.0/3rdparty/plugins/org_openscopeproject_InteractiveHtmlBom"
BOARDS = {"control": "281-control", "main": "281-main"}
BOARDS_ORDERED = 5
DB = pathlib.Path.home() / "Library/Application Support/kicad-mcp/jlcpcb_parts.db"   # JLCPCB catalogue snapshot (2026-11-22)
SPEC = {r["ref"]: r for r in csv.DictReader(open(ROOT / "docs/netlist.csv"))}
HANDFIT = {(r["Board"], r["Designator"]): r["Why it is not on the JLCPCB files"] for r in csv.DictReader(open(ROOT / "fab/281_handfit.csv"))}


def jlc_lines(board):
    """LCSC -> (refs, quote text, extended price) for the board's JLCPCB BOM; the cart if read, else the catalogue."""
    with open(ROOT / f"fab/281-{board}_bom.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    lines = {r["JLCPCB Part #"]: [x.strip() for x in r["Designator"].split(",")] for r in rows}
    bought = {x.strip(): f'LCSC {r["JLCPCB Part #"]}: {r["Comment"]}' for r in rows for x in r["Designator"].split(",")}
    cart = ROOT / f"docs/bom/281_{board}_jlc_quote.csv"
    out, src = {}, None
    if cart.exists():
        src = "cart"
        for r in csv.DictReader(open(cart, newline="")):
            if r["LCSC"] in lines:
                out[r["LCSC"]] = (lines[r["LCSC"]], f'${r["Ext. Price USD"]} / {r["Qty ordered"]} pcs', float(r["Ext. Price USD"]))
    else:
        src = "catalogue"
        db = sqlite3.connect(DB)
        for lcsc, refs in lines.items():
            n = len(refs) * BOARDS_ORDERED
            breaks = json.loads(db.execute("select price_json from components where lcsc=?", (lcsc,)).fetchone()[0])
            price = [b["price"] for b in breaks if b["qty"] <= n][-1]
            out[lcsc] = (refs, f"≈${n * price:.4f} / {n} pcs（目錄價）", n * price)
    missing = [lcsc for lcsc in lines if lcsc not in out]
    for lcsc in missing:
        out[lcsc] = (lines[lcsc], "不在購物車（重新上傳 BOM／CPL 後再報價）", None)
    return out, src, missing, bought


def board_info(board, lines, src, missing):
    total = sum(e for _, _, e in lines.values() if e)
    head = {"control": "281 control 板：面板零件在正面（手焊），其餘貼片在背面",
            "main": "281 主板：貼片全在背面；15 個位號沒有印在板上，點表格的列看位置"}[board]
    if src == "cart":
        q = f"JLCPCB 報價（購物車，{BOARDS_ORDERED} 片）：{len(lines) - len(missing)} 種零件 ${total:.2f}"
    else:
        q = (f"JLCPCB 零件估價（2026-11-22 目錄快照，{BOARDS_ORDERED} 片）：{len(lines)} 種 ≈${total:.2f}，"
             "不含貼片、換料與工程費；上傳 BOM／CPL 後讀購物車存成 docs/bom/281_" + board + "_jlc_quote.csv 再重跑")
    return head + "；" + q + (f"；不在購物車：{', '.join(missing)}" if missing else "")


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
        lines, src, missing, bought = jlc_lines(board)
        jlc = {ref: (txt, e, len(refs)) for refs, txt, e in lines.values() for ref in refs}
        (web / "userheader.html").write_text(
            f'<div id="erb-bar"><span>{html.escape(board_info(board, lines, src, missing))}</span><span id="erb-board-total"></span>'
            '<button id="erb-save">存檔</button><span id="erb-status"></span></div>\n'
            '<script id="erb-edits" type="application/json">null</script>\n')
        tree = ET.parse(raw)
        for c in tree.iter("comp"):
            ref = c.get("ref")
            fields = c.find("fields")
            if fields is None:
                fields = ET.SubElement(c, "fields")
            n = SPEC.get(ref, {})
            part = n.get("spec", "")
            if n.get("mpn") and n["mpn"] not in part:
                part = f'{part} ({n["mpn"]})' if part else n["mpn"]
            note = [HANDFIT[(board, ref)]] if (board, ref) in HANDFIT else [bought[ref]] if ref in bought else []
            if n.get("origin") == "new":
                note.append("new: not on the 1978 drawing")
            txt, e, k = jlc.get(ref, ("", None, 1))
            for name, text in (("Part", part), ("Fit", "JLCPCB" if ref in jlc else "hand"), ("JLCPCB Quote", txt),
                               ("Unit price", f"${e / BOARDS_ORDERED / k:.4f}" if e else ""), ("Total", ""),
                               ("Sourced website", ""), ("Note", "; ".join(note))):
                ET.SubElement(fields, "field", name=name).text = text
        xml = d / f"{board}.xml"; tree.write(xml, encoding="utf-8", xml_declaration=True)
        name = f"281_{board}_ibom"
        r = subprocess.run([sys.executable, str(p / "generate_interactive_bom.py"), "--no-browser", "--dest-dir", str(out), "--name-format", name,
                            "--include-tracks", "--include-nets", "--highlight-pin1", "all", "--extra-data-file", str(xml),
                            "--show-fields", "Value,Footprint,Part,Fit,JLCPCB Quote,Unit price,Total,Sourced website,Note",
                            "--group-fields", "Value,Footprint,Part,Fit,JLCPCB Quote,Unit price", "--checkboxes", "Sourced,Placed",
                            str(ROOT / f"kicad/{BOARDS[board]}.kicad_pcb")],
                           env={**os.environ, "INTERACTIVE_HTML_BOM_NO_DISPLAY": "1"}, capture_output=True, text=True)
        if r.returncode or not (out / f"{name}.html").exists():
            sys.exit(r.stdout[-2000:] + r.stderr[-2000:])
        print("wrote", (out / f"{name}.html").relative_to(ROOT))
