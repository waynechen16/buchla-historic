"""Board colours for the 292 control board and channel card: blue solder mask, white silkscreen, OSP, as 258's control
board and VCO card (user, 2026-12-10; the panel stays black / ENIG, series style). Writes KiCad's (stackup) block, which
JLCPCB does not read (pick the colours on the order form, fab/README_訂單說明.md) but the 3D view and renders use.
gen_place_card.py runs it after writing the boards; pcbnew keeps the block through routing and gen_silk.
Refuses a board edited by hand (sha256 stamp) and renews the stamp.
Run with KiCad's own python3 (panel_art imports pcbnew):  .../python3 292/tools/set_colours.py [control] [card]   (no name = both)"""
import hashlib, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "series"))
import panel_art as art_                                   # the series stackup block (black / white / ENIG)
MASK, FINISH = "Blue", "OSP"
stk = art_.stackup(1.6).replace(f'(color "{art_.MASK}")', f'(color "{MASK}")').replace(f'(copper_finish "{art_.FINISH}")', f'(copper_finish "{FINISH}")')
for k in [a for a in sys.argv[1:] if not a.startswith("-")] or ["control", "card"]:
    p = ROOT / f"kicad/292-{k}.kicad_pcb"; st = p.parent / f".{p.stem}_pcb.sha256"
    if not st.exists() or st.read_text() != hashlib.sha256(p.read_bytes()).hexdigest():
        sys.exit(f"{p.name} was edited after generation; not changing it")
    t = p.read_text()
    if "\t\t(stackup" in t:                                # replace an earlier block
        a = t.index("\t\t(stackup"); z = t.index("\n\t\t)\n", a) + 5
        t = t[:a] + stk + t[z:]
    else:
        assert "\t(setup\n" in t; t = t.replace("\t(setup\n", "\t(setup\n" + stk, 1)
    p.write_text(t); st.write_text(hashlib.sha256(p.read_bytes()).hexdigest())
    print(f"{p.name}: {MASK} mask, {art_.SILK} silk, {FINISH}")
