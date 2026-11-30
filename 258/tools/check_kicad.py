"""Prove kicad/258.kicad_sch (root + osc1 + osc2) equals docs/netlist.csv pin by pin.

ERC, references, connectivity, net names, values, footprints (every pin has a pad), Part/Origin fields.
Sheet-local net "/OSC1/TRI" is netlist "O1_TRI"; root-local "/+12V_IN" is "+12V_IN".
Run: python3 -I 258/tools/check_kicad.py
"""
import csv, pathlib, re, subprocess, sys, tempfile, xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
SCH = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "kicad/258.kicad_sch"
FPL = pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
bad = 0


def ok(c, m):
    global bad
    bad += not c
    print("PASS" if c else "FAIL", m)


with tempfile.TemporaryDirectory() as d:
    x = pathlib.Path(d) / "n.xml"
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", str(SCH), "-o", str(x)],
                   check=True, capture_output=True)
    T = ET.parse(x)
    e = pathlib.Path(d) / "e.rpt"
    subprocess.run([CLI, "sch", "erc", str(SCH), "-o", str(e), "--severity-all"], check=True, capture_output=True)
    rpt = e.read_text()
m = re.search(r"ERC messages: (\d+)\s+Errors (\d+)\s+Warnings (\d+)", rpt)
ok(m and m[1] == "0", f"ERC {m[0] if m else rpt}")

rows = {r["ref"]: r for r in csv.DictReader((ROOT / "docs/netlist.csv").open())}
comps = {c.get("ref"): c for c in T.iter("comp")}
ok(set(rows) == set(comps), f"{len(rows)} references match; only csv {sorted(set(rows) - set(comps))} "
   f"only kicad {sorted(set(comps) - set(rows))}")


def netname(n):
    m = re.match(r"/OSC(\d)/(.+)$", n)
    return f"O{m[1]}_{m[2]}" if m else n.lstrip("/")


want = {}
for ref, r in rows.items():
    for kv in r["pins"].split():
        k, n = kv.split("=")
        want[(ref, k)] = n
got = {}
for net in T.iter("net"):
    for nd in net.iter("node"):
        got[(nd.get("ref"), nd.get("pin"))] = net.get("name")
nc = {k for k, v in got.items() if v.startswith("unconnected-")}
got2 = {k: v for k, v in got.items() if k not in nc}
ok(set(want) == set(got2), f"{len(want)} connected pins match; diff {sorted(set(want) ^ set(got2))}")
ok(all(k[0].startswith("J") and k[1] == "TN" for k in nc), f"only output-jack switch pins unconnected ({len(nc)})")
f, b = {}, {}
for k, n in want.items():
    g = got2.get(k)
    f.setdefault(n, set()).add(g)
    b.setdefault(g, set()).add(n)
ok(all(len(v) == 1 for v in f.values()), f"no csv net is split: {[(n, v) for n, v in f.items() if len(v) > 1]}")
ok(all(len(v) == 1 for v in b.values()), f"no kicad net merges csv nets: {[(n, v) for n, v in b.items() if len(v) > 1]}")
wrong = [(n, next(iter(g))) for n, g in f.items() if netname(str(next(iter(g)))) != n]
ok(not wrong, f"all {len(f)} nets named as in the csv {wrong[:8]}")
vb = [(k, r["value"], comps[k].findtext("value")) for k, r in rows.items()
      if k in comps and not r["package"].startswith("2x5") and r["value"] != comps[k].findtext("value")]
ok(not vb, f"values match {vb}")
fb = []
for k, c in comps.items():
    fp = c.findtext("footprint") or ""
    lib, _, n = fp.partition(":")
    p = FPL / f"{lib}.pretty" / f"{n}.kicad_mod"
    if not p.exists():
        fb.append((k, fp, "missing"))
        continue
    pads = set(re.findall(r'\(pad "([^"]+)"', p.read_text()))
    need = {q for r, q in got if r == k}
    if not need <= pads:
        fb.append((k, fp, need - pads))
ok(not fb, f"every footprint exists and has every pin {fb}")
fld = lambda c, n: next((x.text or "" for x in c.iter("field") if x.get("name") == n), "")  # noqa: E731
sb = [k for k, r in rows.items() if k in comps and (fld(comps[k], "Part"), fld(comps[k], "Origin"), fld(comps[k], "Package"))
      != (r["part"], r["tag"], r["package"])]
ok(not sb, f"Part, Origin and Package fields match {sb}")
pk = {"0805": "0805", "1206": "1206", "0603": "0603", "SOT-23": "SOT-23", "SOIC-8": "SOIC-8", "SOIC-14": "SOIC-14",
      "SOD-123": "SOD-123", "SOD-323": "SOD-323", "D5": "CP_Elec_5x5", "Bourns 3224W": "3224W",
      "Alpha 9mm vertical": "RD901F", "Thonkiconn": "PJ398SM", "2.54 mm header": "1x03", "2x5 2.54 mm shrouded": "2x05",
      "2x6 2.54 mm socket": "PinSocket_2x06", "film 7.5 mm": "C_Rect_L9.0mm_W9.8mm_P7.50mm", "2x6 2.54 mm header": "PinHeader_2x06"}
mb = [k for k, r in rows.items() if k in comps and pk[r["package"]] not in (comps[k].findtext("footprint") or "")]
ok(not mb, f"footprint matches the netlist package {mb}")
print("\nRESULT:", "ALL PASS" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
