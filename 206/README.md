# 206 雙 3 聲道混音器

6 路輸入分成 1–3 與 4–6 兩組，另有 ALL 總和與獨立的 Monitor 匯流排。每聲道有推桿、Program 開關、Monitor 開關。

- [規格](docs/SPEC.md)
- [網表](docs/netlist.csv)（由 `tools/gen_netlist.py` 產生，`tools/check_206.py` 驗證）
- [PCB rev B](kicad/206.kicad_pcb)、[背面銅箔](docs/pcb/206_copper_back.png)、[正面銅箔](docs/pcb/206_copper_front.png)、[背面 3D](docs/pcb/206_bottom.png)、[正面立體圖](docs/pcb/206_3d.png)（未送廠；SPEC §9）
- [PCB 面板 rev A](kicad/206-panel.kicad_pcb)、[3D 預覽](panel/206_panel_pcb_3d.png)（2.0 mm FR4、白底黑字、機架長孔；由 `tools/gen_panel_pcb.py` 產生，`tools/check_panel_pcb.py` 驗證；未送廠）
- [互動式 HTML BOM](docs/bom/206_ibom.html)（由 `tools/gen_ibom.py` 產生）、[SI/PI 審查](docs/reviews/2026-11-26_si_pi.md)
- [KiCad 專案](kicad/206.kicad_pro)、[BOM](docs/206_bom.csv)、[機構零件](docs/206_hardware.csv)、[電路圖 PDF](kicad/206_schematic.pdf)（由 `tools/gen_kicad.py` 產生，`tools/check_kicad.py` 驗證；面板零件間距由 `tools/check_placement.py` 驗證；**手改電路圖後就不要再跑 gen_kicad**）
- `reference/`：1970-07-02 原圖 B2060、206M BOM、206M 組裝圖
