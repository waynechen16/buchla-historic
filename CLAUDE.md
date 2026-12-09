# Buchla Historic

Buchla 歷史模組的 Eurorack 3U 重建系列。純類比硬體專案，**與 eurorack-blocks 無關**（不使用 erbb / erbui / Daisy）。

- 系列慣例與模組清單：`README.md`；各模組規格：`<編號>/docs/SPEC.md`
- 206 網表的來源是 `206/tools/gen_netlist.py`；不要手改 `docs/netlist.csv`
- 改完跑 `python3 -I 206/tools/gen_netlist.py && python3 -I 206/tools/check_206.py`，必須 ALL PASS
- 206 電路圖由 `206/tools/gen_kicad.py` 產生（會覆蓋 `206/kicad/206.kicad_sch`；使用者手改後不可再跑）；改完跑 `python3 -I 206/tools/check_kicad.py` 和 `check_placement.py`，必須 ALL PASS
- 206 PCB 由 `206/tools/gen_pcb.py` 產生（會覆蓋 `206/kicad/206.kicad_pcb`；手改後會拒絕覆蓋，勿加 `--force`）；改完跑 `206/tools/check_pcb.py`，必須 ALL PASS。兩者都用 `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` 執行
- 206 PCB 面板由 `206/tools/gen_panel_pcb.py` 產生 `206/kicad/206-panel.kicad_pcb`（與主板同資料夾，各自的 .kicad_pro；先跑 `python3 -I 206/tools/gen_panel.py` 匯出 `panel/206_panel_ink.json`；手改後會拒絕覆蓋）；改完跑 `206/tools/check_panel_pcb.py`，必須 ALL PASS（同樣用 KiCad 內附 python3）
- 206 互動式 HTML BOM：`206/tools/gen_ibom.py`（KiCad 內附 python3）→ `206/docs/bom/206_ibom.html`；用 KiCad 7 已安裝的 InteractiveHtmlBom，在暫存資料夾修補後執行，不動到外掛本身
- 281 網表的來源是 `281/tools/gen_netlist.py`；改完跑 `python3 -I 281/tools/gen_netlist.py && python3 -I 281/tools/check_281.py`，必須 ALL PASS（用 KiCad 內附的 libngspice 模擬，約 40 秒）
- 281 電路圖由 `281/tools/gen_kicad.py` 產生（會覆蓋 `281/kicad/281.kicad_sch`；使用者手改後不可再跑）；符號/封裝/腳位對照在 `281/tools/kicad_map.py`；改完跑 `python3 -I 281/tools/check_kicad.py`，必須 ALL PASS
- 281 是兩片 2 層板（control 板 + 主板，0603，主板零件全在背面，2026-12-03 決定，見 `281/docs/SPEC.md` §6）。擺放由 `281/tools/place_boards.py`（KiCad 內附 python3）產生 `281/docs/281_place_*.png` 與 `281_placement.json`，必須印出 header mechanical check: clear 與兩板 overlaps: none；板對板排針 J31–J34／排母 J41–J44 的腳位在 `gen_netlist.py` 的 B2B（H1/H2 腳號照 KiCad 封裝：2k−1 在右），上角 SMT 銅柱 MH1/MH2（control 板背面）與主板 M3 孔 MH11/MH12 在 STANDOFF；place_boards 用真實封裝檢查排針與排母逐腳對位；只加零件時用 `--keep`（JSON 裡已有的零件不動，只放新零件，主板不會變）
- 281 PCB 由 `281/tools/gen_pcb.py` 產生兩片板 `281/kicad/281-control.kicad_pcb`、`281-main.kicad_pcb`（KiCad 內附 python3；位置照 `281_placement.json`（T812 直接焊在 control 板上，無挖孔；封裝 T812／RV09 由 `281/tools/fp_281.py` 產生；T812 的 3D 模型由 `281/tools/gen_t812_step.py` 從 T80-T 原廠 STEP 改出，需要暫存 venv 裡的 cadquery-ocp，見該檔說明），佈線用 `281/tools/route.cpp`，主板約 6 分鐘；`board=control|main`、`--place-only`、`--silk-only` 只重做絲印、`--pictures` 只從現有板檔重畫圖、`fc=` 正面銅成本；手改後會拒絕覆蓋，勿刪 .sha256 硬蓋）；改完跑 `281/tools/check_pcb.py`，必須 ALL PASS。改了 place_boards 的結果要先重跑 place_boards 再跑 gen_pcb。**2026-12-09 起主板的 A/B、C/D 區塊是沿用舊位置的（全新擺放佈不通），`place_boards.py` 一律加 `--keep`，除非使用者同意整片重排。**2026-12-09 兩片板經使用者同意重新產生（舊的手改絲印版備份在 `281/kicad/archive/2026-12-08_hand_silk/`），目前是產生器輸出；**使用者再手改之後就不可再用 gen_pcb 覆蓋**（含 `board=`、`--silk-only`），只能 `--pictures`；走線圖 `_tracks.png` 不在 gen_pcb 裡（複製板檔、刪鋪銅、kicad-cli 匯出 svg）
- 281 互動式 HTML BOM：`281/tools/gen_ibom.py`（KiCad 內附 python3）→ `281/docs/bom/281_control_ibom.html`、`281_main_ibom.html`；做法同 206，頁面「存檔」腳本是 `281/tools/ibom_user.js`（同 258）。重新產生前先看 ~/Downloads 有沒有使用者存過的版本，把它的 erb-edits 併進新頁
- 281 JLCPCB 發包檔在 `281/fab/`：`python3 -I 281/tools/gen_fab.py`（三片板 Gerber + 鑽孔 zip）、`281/tools/gen_jlc_smt.py`（KiCad 內附 python3；兩片板背面 BOM／CPL 與 `281_handfit.csv`）；兩支都只讀板檔，板子改過就重跑；下單選項見 `281/fab/README_訂單說明.md`
- 281 三片板組合 3D：`281/tools/gen_assembly.py`（KiCad 內附 python3，只讀板檔）→ `281/docs/3d/281_3d_assembly_*.png` 與 `281_assembly.step.zip`；kicad-cli render 要加 `--use-board-stackup-colors` 面板才是黑底金字
- 281 面板模擬圖由 `281/tools/gen_panel.py` 產生 `281/panel/281_review.svg/.png`（含零件 courtyard 與面板正面的重疊檢查，必須印出 overlaps: none），同時匯出 `281/panel/281_panel_ink.json`
- 281 PCB 面板由 `281/tools/gen_panel_pcb.py` 產生 `281/kicad/281-panel.kicad_pcb`（KiCad 內附 python3；先跑 gen_panel.py；系列風格「樂譜」，共用 `series/panel_art.py`；主題 envelope，`theme=` 加 `out=` 產生試作板；`--render` 重畫 `281_panel_pcb_front/back.png`；手改後拒絕覆蓋）；改完跑 `281/tools/check_panel_pcb.py`，必須 ALL PASS
- 系列共用 3D 模型在 `series/3dshapes/`，對照表在 `series/models3d.py` 的 `MODELS`（KiCad 內建庫沒有 WQP-PJ398SM 插孔的模型）。**每個模組**的 gen_pcb 載入封裝後要呼叫 `models3d.attach(fp)`，check_pcb 要檢查 `models3d.missing(板檔)` 為空；隨時可跑 `python3 -I series/models3d.py <板檔>` 列出缺模型的零件。新零件沒有模型就把 STEP 放進 `series/3dshapes/` 並加一行 `MODELS`。206 仍用自己的 `206.3dshapes`
- `reference/` 唯讀
- KiCad CLI：`/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`
