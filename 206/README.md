<h1 align="center">206 · Dual Mixer</h1>

<p align="center">
  <b>Buchla Model 206（1970）雙 3 聲道混音器的 Eurorack 3U 重建</b><br>
  <sub>16 HP · ±12 V · 純類比 · 依 1970-07-02 原圖 B2060 逐件復刻</sub>
</p>

<p align="center">
  <img src="panel/206_panel_pcb_3d.png" alt="206 PCB 面板 3D 預覽" height="420">
  &nbsp;&nbsp;
  <img src="docs/pcb/206_3d.png" alt="206 主板 3D 預覽" height="420">
</p>

<p align="center">
  <a href="docs/SPEC.md">規格書</a> ·
  <a href="docs/bom/206_ibom.html">互動式 BOM</a> ·
  <a href="kicad/206_schematic.pdf">電路圖 PDF</a> ·
  <a href="docs/reviews/">審查紀錄</a>
</p>

---

> [!NOTE]
> **狀態：設計完成，尚未送廠。** 網表、電路圖、主板 PCB rev B、PCB 面板 rev A 全部由程式產生，並通過五支自動檢查。送廠前還要對實物確認的項目，見[送廠前](#送廠前)。

## 這是什麼

六路輸入分成 **1–3** 與 **4–6** 兩組，各自加總輸出；兩組再合成 **ALL**。每個聲道都有一支推桿和兩個撥桿：

| 控制 | 作用 |
|---|---|
| **LEVEL** 推桿 | 送進該組匯流排的音量，推到頂為 0 dB |
| **PROGRAM** 撥桿 | 這個聲道進不進混音（關閉時輸入接地） |
| **MONITOR** 撥桿 | 推桿之前（PFL）送到獨立的 Monitor 匯流排，從板後 J14 接出 |

1970 年的 206 用推桿**滑臂注入**的拓樸：訊號從滑臂灌入，兩端分別接地與運放虛地。這樣一支**線性**推桿就能得到接近對數的手感，不需要 A taper 推桿。

<p align="center">
  <img src="docs/206_gain_curve.svg" alt="推桿位置與增益曲線" width="680">
</p>

## 規格

| 項目 | 數值 |
|---|---|
| 格式 | Eurorack 3U，**16 HP**（80.9 × 128.5 mm） |
| 電源 | ±12 V，2×5 排針；每軌串聯 B5819W + 10 Ω + 10 µF |
| 運放 | TL074H ×1（SOIC-14） |
| 輸入 | 6 × 3.5 mm，交流耦合（470 nF 薄膜，−3 dB @ 13.6 Hz）；未插時接地 |
| 輸出 | 1–3 ×2、ALL ×2、4–6 ×2；470 Ω 輸出電阻 |
| 最大增益 | 0 dB（任一輸入到任一輸出，與原機相同） |
| 頻寬 | 1–3／4–6：48 kHz；ALL：41 kHz；MON：50 kHz（−3 dB） |
| 輸入阻抗 | 100 kΩ（全關）至 18.2 kΩ（推桿頂 + Monitor 開） |
| 推桿 | Bourns PTA4543，50 kΩ 線性，**45 mm 行程** |
| 撥桿 | Dailywell 2MS1 SPDT ×12（藍套 PROGRAM、黃套 MONITOR） |
| 面板 | 2.0 mm FR4 PCB 面板，白色防焊 + 黑色絲印，無螺絲裝飾 |
| 電源燈 | 白光 0805 LED，經 Ø1.0 mm 導光柱 |
| 零件 | 88 件（另有 8 個測試點）；62 件照原圖，34 件為 Eurorack 新增 |

> [!WARNING]
> **極性與削波**：1–3、4–6、MON 為**反相**輸出，ALL 為同相。±12 V 供電下，兩路 ±5 V 同相滿幅只剩約 0.4 dB 餘裕，三路同時滿幅會削波——原機設計給 ±15 V 和 1 Vrms 的線路電平。輸入交流耦合，**不能混 CV**。

## 面板

<p align="center">
  <img src="panel/206_review.png" alt="面板配置與尺寸" width="760">
</p>

照原機 4U 面板的比例縮到 3U：六條分區線、插孔之間的連線、斜體功能字都保留，但**不使用 Buchla 商標**。原機的六顆裝飾螺絲不做，面板只靠 12 個插孔螺帽和 12 個撥桿螺帽和主板固定，主板沒有安裝孔。

上圖左邊是原機配色的鋁板版本，實際製作的是白底黑字 PCB 面板（最上方 3D 圖）。

## 和原機的差異

每一處偏離原圖都記錄在 [SPEC §2、§5](docs/SPEC.md)。重點：

- **電源**：±15 V 邊緣連接器 → ±12 V Eurorack 排針，加防反接與濾波。
- **插孔**：Tini-Jax → 3.5 mm；未插的輸入接地，避免拾取雜訊。
- **運放**：原圖未標型號（206M 用 RC4136）→ TL074H。接腳不同，不能直接替換到 206M 板上。
- **R40**：原圖 2.2 Ω → **0 Ω**。有人在 205 上實測，2.2 Ω 會造成約 −51 dB 的通道串音，3U 也沒有獨立機殼地。
- **Monitor**：原機接機箱的 L/R 匯流排 → 板後 J14（L／GND／R／低阻），3U 面板不放 MON 孔。
- **新增**：電源指示燈、8 個測試點。

## 檔案

| 類別 | 檔案 | 產生者 → 檢查者 |
|---|---|---|
| 規格 | [docs/SPEC.md](docs/SPEC.md) | 手寫 |
| 網表 | [docs/netlist.csv](docs/netlist.csv) | `gen_netlist.py` → `check_206.py` |
| 電路圖 | [kicad/206.kicad_sch](kicad/206.kicad_sch)、[PDF](kicad/206_schematic.pdf) | `gen_kicad.py` → `check_kicad.py`、`check_placement.py` |
| 主板 PCB | [kicad/206.kicad_pcb](kicad/206.kicad_pcb)（2 層 80 × 108.8 mm） | `gen_pcb.py` + `route.cpp` → `check_pcb.py` |
| PCB 面板 | [kicad/206-panel.kicad_pcb](kicad/206-panel.kicad_pcb) | `gen_panel.py` → `gen_panel_pcb.py` → `check_panel_pcb.py` |
| BOM | [互動式 HTML](docs/bom/206_ibom.html)、[CSV](docs/206_bom.csv)、[機構零件](docs/206_hardware.csv) | `gen_ibom.py` |
| 板圖 | [正面銅箔](docs/pcb/206_copper_front.png)、[背面銅箔](docs/pcb/206_copper_back.png)、[正面](docs/pcb/206_top.png)、[背面](docs/pcb/206_bottom.png) | KiCad 匯出 |
| 簡報 | [專案審查（繁中）](docs/presentation/Buchla206_Project_Review_TC.pptx)、[英文](docs/presentation/Buchla206_Project_Review.pptx) | — |
| 審查 | [Gemini 電路](docs/reviews/2026-11-25_gemini.md)、[Gemini PCB](docs/reviews/2026-11-26_gemini_pcb.md)、[SI/PI](docs/reviews/2026-11-26_si_pi.md)、[SC-208N 推桿評估](docs/reviews/2026-11-27_fader_sc208n.md) | — |

`panel/alt_*` 是評估過但沒採用的面板版本（黑面板、鋁板、MTS-102 撥桿、30 mm 推桿）。

## 重新產生與驗證

所有設計檔都由 `tools/` 裡的程式產生，**不要手改** `docs/netlist.csv`。產生器若發現檔案被手改過，會拒絕覆蓋——不要加 `--force`。**執行前先關閉 KiCad**，否則 KiCad 會把記憶中的專案設定寫回檔案。

從 `Buchla Historic/` 執行：

```bash
python3 -I 206/tools/gen_netlist.py && python3 -I 206/tools/check_206.py
```

```bash
python3 -I 206/tools/check_kicad.py && python3 -I 206/tools/check_placement.py
```

PCB 相關工具要用 KiCad 內附的 Python：

```bash
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"$KPY" 206/tools/check_pcb.py && "$KPY" 206/tools/check_panel_pcb.py && "$KPY" 206/tools/gen_ibom.py
```

五支檢查都必須印出 `RESULT: ALL PASS`。

## 送廠前

- [ ] 機箱軌道淨距：PCB 上下緣假設在 10.0／118.8 mm（SPEC §7.1）
- [ ] 推桿柄長：料號標 15 mm，資料表圖面標 10.4 mm（SPEC §7.7）
- [ ] 撥桿方向與自繪封裝，對實物確認
- [ ] 導光柱長度 L 是否含圓頭
- [ ] 推桿帽料號（標稱 4 × 8 mm）

## 致謝與聲明

- 電路依據：Buchla Associates 手繪原圖 B2060（1970-07-02）。206M 的 BOM 與組裝圖作為交叉比對。這些原始資料是他人的著作，只在本機 `reference/` 查閱，**不包含在本專案中**。
- R40 的分析參考 [modularsynthesis.com 的 205 頁面](https://www.modularsynthesis.com/roman/buchla205/205dmm.htm)。
- 這是個人的復刻研究，與 Buchla & Associates 及其商標持有人無關。
