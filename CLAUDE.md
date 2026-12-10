# Buchla Historic

Buchla 歷史模組的 Eurorack 3U 重建系列。純類比硬體專案，**與 eurorack-blocks 無關**（不使用 erbb / erbui / Daisy）。

- 系列慣例與模組清單：`README.md`；各模組規格：`<編號>/docs/SPEC.md`
- 系列面板風格「樂譜」（黑防焊、沉金圖案、白絲印）：規則 `series/PANEL_STYLE.md`，共用程式 `series/panel_art.py`（各模組的 `gen_panel_pcb.py` 匯入；改它等於改整個系列）。258 已套用
- 206 網表的來源是 `206/tools/gen_netlist.py`；不要手改 `docs/netlist.csv`
- 改完跑 `python3 -I 206/tools/gen_netlist.py && python3 -I 206/tools/check_206.py`，必須 ALL PASS
- 206 電路圖由 `206/tools/gen_kicad.py` 產生（會覆蓋 `206/kicad/206.kicad_sch`；使用者手改後不可再跑）；改完跑 `python3 -I 206/tools/check_kicad.py` 和 `check_placement.py`，必須 ALL PASS
- 206 PCB 由 `206/tools/gen_pcb.py` 產生（會覆蓋 `206/kicad/206.kicad_pcb`；手改後會拒絕覆蓋，勿加 `--force`）；改完跑 `206/tools/check_pcb.py`，必須 ALL PASS。兩者都用 `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` 執行
- 206 PCB 面板由 `206/tools/gen_panel_pcb.py` 產生 `206/kicad/206-panel.kicad_pcb`（與主板同資料夾，各自的 .kicad_pro；先跑 `python3 -I 206/tools/gen_panel.py` 匯出 `panel/206_panel_ink.json`；手改後會拒絕覆蓋）；改完跑 `206/tools/check_panel_pcb.py`，必須 ALL PASS（同樣用 KiCad 內附 python3）
- 206 互動式 HTML BOM：`206/tools/gen_ibom.py`（KiCad 內附 python3）→ `206/docs/bom/206_ibom.html`；用 KiCad 7 已安裝的 InteractiveHtmlBom，在暫存資料夾修補後執行，不動到外掛本身
- 206 BOM CSV：`206/tools/gen_bom.py`（KiCad 內附 python3）→ `206/docs/206_bom.csv`（主板）與 `206/docs/206_panel_bom.csv`（面板背面的推桿槽燈）；改完電路圖或面板 PCB 後重跑
- 258 網表來源是 `258/tools/cell258.py`（單張振盪器卡，網表與 SPICE 共用）→ `258/tools/gen_netlist.py`；改完跑 `python3 -I 258/tools/gen_netlist.py && python3 -I 258/tools/check_258.py`，必須 ALL PASS（需 ngspice）
- 258 電路圖由 `258/tools/gen_kicad.py` 產生（root `258/kicad/258.kicad_sch` + `osc1`／`osc2` 子頁；手改後會拒絕覆蓋，勿加 `--force`）；改完跑 `python3 -I 258/tools/check_kicad.py`，必須 ALL PASS
- 258 面板由 `258/tools/gen_panel.py` 產生（`258/panel/`；需 fontTools；機構檢查有重疊時結束碼為 1）
- 258 PCB 面板由 `258/tools/gen_panel_pcb.py` 產生 `258/kicad/258-panel.kicad_pcb`（先跑 `python3 -I 258/tools/gen_panel.py` 匯出 `panel/258_panel_ink.json`；手改後會拒絕覆蓋）；改完跑 `258/tools/check_panel_pcb.py`，必須 ALL PASS（都用 KiCad 內附 python3）
- 258 PCB 是一張控制板 + 兩張相同的 VCO 卡（都 2 層），由 `258/tools/gen_pcb.py control|vco` 產生（`258/kicad/258-control.kicad_pcb`、`258-vco.kicad_pcb`；Freerouting 1.9 佈線，會開視窗；手改後會拒絕覆蓋）；改完跑 `258/tools/check_pcb.py`，必須 ALL PASS。兩者都用 KiCad 內附 python3；先跑 control（它寫出母座焊盤位置供 VCO 卡對齊）。標題塊（名稱、版本、版權）只更新用 `--title-only`（不動走線）。只看擺放用 `--plot-only`（只出 `docs/pcb/258_*_placement` 圖與重疊檢查，不動板檔；`--place-only` 會把未佈線的板存檔）。小改動用 `gen_pcb.py vco --update`（增量：保留現有走線，只重佈有變動零件的網路）；改之前先 commit。VCO 卡的零件 = 網表中振盪器 1（1xx）不在控制板上的那些
- 258 VCO 卡有兩版，**單面版為優選**（2026-12-02）：`258/kicad/258-vco-oneside.kicad_pcb`（80 × 44 mm，貼片全在背面；由 `258/tools/oneside/` 的擺放最佳化 + `gen_pcb.py vco --one-side --from-board` + `oneside/silk.py` 產生，配色（藍色防焊、白色絲印、OSP）與五線譜圖案由 `oneside/style.py` 加上（板子改過要重跑）；手調過，不要整片重新產生；改完跑 `258/tools/check_pcb.py vco-oneside`，必須 ALL PASS）。雙面版 `258-vco.kicad_pcb` 是備案
- 258 JLCPCB 發包檔：`python3 -I 258/tools/gen_fab.py` → `258/fab/258-control_jlcpcb.zip`、`258-vco-oneside_jlcpcb.zip`、`258-panel_jlcpcb.zip`（裸板 Gerber + 鑽孔；板子改過就要重跑；可加 `control`／`vco-oneside`／`panel` 只做其中幾個；`fab/` 只放要下單的檔案，雙面版 VCO 卡要明寫 `vco`，輸出到 `258/fallback/`；下單選項見 `258/fab/README_訂單說明.md`）
- 258 JLCPCB SMT 貼片檔：`258/tools/gen_jlc_smt.py`（KiCad 內附 python3；旋轉修正表 ROT 在腳本裡） → `258/fab/258-*_bom.csv`、`_cpl.csv`、`258_handfit.csv`（料號表在腳本裡；板子改過就要重跑）
- 258 互動式 HTML BOM：`258/tools/gen_ibom.py`（KiCad 內附 python3；修補方式同 206）→ `258/docs/bom/258_control_ibom.html`、`258_vco_oneside_ibom.html`；「Fit」欄標示 JLCPCB 貼或手焊（刻意不選的料號表 UNSELECTED 在腳本裡）；「JLCPCB Quote」（購物車報價，`258/docs/bom/258_vco_oneside_jlc_quote.csv` + 腳本裡的 CART）、「Unit price」（JLCPCB 零件 = 行金額 ÷ 5 片 ÷ 每片用量，其他零件在頁面上填）、「Total」（頁面上算：單價 × 該列數量；頁首加總成每片總價，依幣別分開）、可編輯的「Sourced website」與「存檔」按鈕（`258/tools/ibom_user.js`，下載含編輯內容的同名 HTML）；板子或 `fab/258-vco-oneside_bom.csv` 改過要重跑（重跑會清掉頁面裡存的單價、網址與勾選，先備份）
- 292 網表的來源是 `292/tools/gen_netlist.py`；不要手改 `292/docs/netlist.csv`。改完跑 `python3 -I 292/tools/gen_netlist.py && python3 -I 292/tools/check_292.py`，必須 ALL PASS（需要 numpy）
- 292 電路圖由 `292/tools/gen_kicad.py` 產生（會覆蓋 `292/kicad/292.kicad_sch`；使用者手改後不可再跑）；改完跑 `python3 -I 292/tools/check_kicad.py`，必須 ALL PASS
- 292 卡片版（2026-12-10 起，取代單板）：面板 + 控制板 + 四張相同通道卡（39 × 44 mm，上下各一排 1x8 排針，控制板背面貼片母座＋每卡一顆 M3 螺柱）。擺放 `292/tools/gen_place_card.py`（約 10 分鐘）→ `292/kicad/292-control.kicad_pcb`、`292-card.kicad_pcb`、`292-place-card.json`（圖：`python3 292/tools/plot_place_card.py 292/kicad/292-place-card.json 292/docs/pcb/292_place_card.png "<標題>"`）；佈線 `292/tools/gen_route_card.py card|control`（卡約 3 分鐘、控制板約 30 分鐘，最後自動跑 gen_silk）；改完跑 `292/tools/check_card_pcb.py`，必須 ALL PASS。三者都用 KiCad 內附 python3；手改過的板會拒絕覆蓋。螺柱孔落在正面零件外框下是使用者核准的（只對螺柱孔寫 DRC 例外，檢查程式只接受這種例外）；母座焊盤交錯方向表 SOCK_RIGHT 在 gen_kicad.py。3D 模型：專案封裝（`292/kicad/292.pretty`）改了模型後跑 `292/tools/sync_3d.py`（KiCad 內附 python3；只同步模型，不動擺放與走線）；VC1 的模型 `292/kicad/292.3dshapes/VTL5C3-2.step` 由 `python3 -I 292/tools/gen_vtl_step.py` 依 XL-VTL5C3/2 尺寸圖產生（KiCad 沒有這顆的模型）
- （單板，已停用）292 PCB 由 `292/tools/gen_pcb.py` 產生（會覆蓋 `292/kicad/292.kicad_pcb`；手改後會拒絕覆蓋，勿加 `--force`；完整佈線約 1 小時，放背景跑）；改完跑 `292/tools/check_pcb.py`，必須 ALL PASS。兩者都用 KiCad 內附 python3。選項：`seed=`（預設 8；0603 版）、`gap=`（背面零件間距，預設 0.5 mm）、`out=`（試繞板寫到別處）、`tracks=`（沿用同一 seed/gap 舊板的走線，略過首次佈線）、`place=`（沿用某塊舊板的擺放，只放新零件，配 `tracks=` 同一塊板：新零件的焊盤各接一條就近走線，不重新退火；加零件用這個）、`--fields-only`（只把電路圖的 Spec／MPN 等欄位抄到現有板子，不動擺放與走線；值或封裝改了會拒絕）
- 292 gen_pcb 最後一步是 DRC 清理（kicad-cli DRC → 拆掉附近網路重佈，DRC 變少才保留；同網路相鄰過孔合併）
- 292 JLCPCB 發包檔：`python3 -I 292/tools/gen_fab.py [main] [panel]` → `292/fab/292_jlcpcb.zip`、`292-panel_jlcpcb.zip`；SMT 貼片檔 `292/tools/gen_jlc_smt.py`（KiCad 內附 python3；料號表 LCSC 與旋轉修正表 ROT 在腳本裡）→ `292/fab/292_bom.csv`、`_cpl.csv`、`292_handfit.csv`；板子改過兩者都要重跑；下單選項見 `292/fab/README_訂單說明.md`
- 292 PCB 面板由 `292/tools/gen_panel_pcb.py` 產生 `292/kicad/292-panel.kicad_pcb`（先跑 `python3 -I 292/tools/gen_panel.py` 匯出 `panel/292_panel_ink.json`；手改後會拒絕覆蓋）；改完跑 `292/tools/check_panel_pcb.py`，必須 ALL PASS（都用 KiCad 內附 python3）；主題預設 `pinch`（使用者選定），`theme=`／`out=` 只用來做試作板；發包檔 `python3 -I 292/tools/gen_fab.py panel` → `292/fab/292-panel_jlcpcb.zip`
- 292 絲印由 `292/tools/gen_silk.py` 產生（KiCad 內附 python3；`gen_pcb.py` 最後一步會自動跑，也可單獨重跑，約 1 分鐘；只改絲印文字，不動擺放與走線；手改過的板會拒絕）：編號放零件旁、不壓零件；改完跑 `292/tools/check_pcb.py`
- `reference/` 唯讀
- KiCad CLI：`/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`
