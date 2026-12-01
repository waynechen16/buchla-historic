# Buchla Historic

Buchla 歷史模組的 Eurorack 3U 重建系列。純類比硬體專案，**與 eurorack-blocks 無關**（不使用 erbb / erbui / Daisy）。

- 系列慣例與模組清單：`README.md`；各模組規格：`<編號>/docs/SPEC.md`
- 206 網表的來源是 `206/tools/gen_netlist.py`；不要手改 `docs/netlist.csv`
- 改完跑 `python3 -I 206/tools/gen_netlist.py && python3 -I 206/tools/check_206.py`，必須 ALL PASS
- 206 電路圖由 `206/tools/gen_kicad.py` 產生（會覆蓋 `206/kicad/206.kicad_sch`；使用者手改後不可再跑）；改完跑 `python3 -I 206/tools/check_kicad.py` 和 `check_placement.py`，必須 ALL PASS
- 206 PCB 由 `206/tools/gen_pcb.py` 產生（會覆蓋 `206/kicad/206.kicad_pcb`；手改後會拒絕覆蓋，勿加 `--force`）；改完跑 `206/tools/check_pcb.py`，必須 ALL PASS。兩者都用 `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` 執行
- 206 PCB 面板由 `206/tools/gen_panel_pcb.py` 產生 `206/kicad/206-panel.kicad_pcb`（與主板同資料夾，各自的 .kicad_pro；先跑 `python3 -I 206/tools/gen_panel.py` 匯出 `panel/206_panel_ink.json`；手改後會拒絕覆蓋）；改完跑 `206/tools/check_panel_pcb.py`，必須 ALL PASS（同樣用 KiCad 內附 python3）
- 206 互動式 HTML BOM：`206/tools/gen_ibom.py`（KiCad 內附 python3）→ `206/docs/bom/206_ibom.html`；用 KiCad 7 已安裝的 InteractiveHtmlBom，在暫存資料夾修補後執行，不動到外掛本身
- 292 網表的來源是 `292/tools/gen_netlist.py`；不要手改 `292/docs/netlist.csv`。改完跑 `python3 -I 292/tools/gen_netlist.py && python3 -I 292/tools/check_292.py`，必須 ALL PASS（需要 numpy）
- 292 電路圖由 `292/tools/gen_kicad.py` 產生（會覆蓋 `292/kicad/292.kicad_sch`；使用者手改後不可再跑）；改完跑 `python3 -I 292/tools/check_kicad.py`，必須 ALL PASS
- 292 PCB 由 `292/tools/gen_pcb.py` 產生（會覆蓋 `292/kicad/292.kicad_pcb`；手改後會拒絕覆蓋，勿加 `--force`；完整佈線約 1 小時，放背景跑）；改完跑 `292/tools/check_pcb.py`，必須 ALL PASS。兩者都用 KiCad 內附 python3。選項：`seed=`（預設 5）、`gap=`（背面零件間距，預設 0.5 mm）、`out=`（試繞板寫到別處）、`tracks=`（沿用同一 seed/gap 舊板的走線，略過首次佈線）
- `reference/` 唯讀
- KiCad CLI：`/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`
