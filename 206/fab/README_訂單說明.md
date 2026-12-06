# 206 Dual Mixer：JLCPCB 估價包（2026-12-06）

主板 rev C、面板 rev C（系列風格「樂譜」），提交 `27ded12` 之後。五項檢查都 ALL PASS。板子改過就要重跑下面三支程式。這個資料夾只放要下單的檔案；舊的估價包（2026-11-27，面板 rev B 白底）留在 git 歷史裡。

> **這是估價用的包，不是最終生產檔。** 送廠前還有幾項要對實物確認（見最後一節）。

| 檔案 | 用途 | 產生程式 |
|---|---|---|
| `206-main_jlcpcb.zip` | 主板 Gerber + 鑽孔 | `python3 -I 206/tools/gen_fab.py` |
| `206-panel_jlcpcb.zip` | 面板 Gerber + 鑽孔（鑽孔檔是空的，孔都在外框層） | 同上 |
| `206-main_bom.csv`、`206-main_cpl.csv` | 主板 SMT 的 BOM 與座標：15 種、48 個位置，全在背面 | `tools/gen_jlc_smt.py`（KiCad 內附 python3） |
| `206-panel_bom.csv`、`206-panel_cpl.csv` | 面板 SMT 的 BOM 與座標：3 種、19 個位置，全在背面 | 同上 |
| `206_handfit.csv` | 刻意不給 JLCPCB 貼的貼片零件（目前沒有） | 同上 |

BOM 的「JLCPCB Part #」已填好 LCSC 料號（2026-12-06 從 JLCPCB 目錄挑選：有庫存、優先 Basic）。擴充零件（Extended）每種另收約 $3 換料費：主板 3 種（TL074HIDR、10 µF 35 V 電解、470 Ω 1206），面板 2 種（側發光 LED、2×2 排母）。

其他檔案不在這裡：
- 互動式 BOM：`docs/bom/206_main_ibom.html`、`206_panel_ibom.html`（`tools/gen_ibom.py`）。欄位與 258 相同：Fit（JLCPCB 貼或手焊）、JLCPCB Quote、Unit price、Total、可編輯的 Sourced website 與「存檔」按鈕。**還沒有購物車報價**，JLCPCB Quote 目前是目錄價估算（5 片：主板零件 $7.49、面板 $4.86，未含換料費與貼片費）。上傳 BOM／CPL 後，把購物車讀進 `docs/bom/206_<board>_jlc_quote.csv`（欄位同 `258/docs/bom/258_vco_oneside_jlc_quote.csv`），在 `gen_ibom.py` 的 CART 填日期、片數、PCB 與 PCBA 小計再重跑。
- 完整零件表（含插件件）：`docs/206_bom.csv`、`docs/206_panel_bom.csv`；機構零件 `docs/206_hardware.csv`。
- 壓克力導光片雷切圖：`panel/206_light_guide.dxf`／`.svg`（6 片，7 × 55.2 mm，另找壓克力加工，不是 JLCPCB）。

## 主板（206 main, rev C）

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2 |
| 尺寸 | 80.0 × 108.8 mm |
| 板厚 | 1.6 mm，FR-4，1 oz |
| 防焊／絲印 | 任意（建議綠色防焊、白色絲印） |
| 表面處理 | 無鉛噴錫（HASL lead-free） |
| 最小線寬／間距 | 0.2 / 0.2 mm |
| 最小孔徑 | 0.3 mm（過孔 0.6 / 0.3），共 339 孔、0.30–1.70 mm |
| 訂單編號 | Remove Order Number |
| SMT 組裝 | **只有背面（Bottom）**，48 個位置。插件件（插孔、推桿、撥桿、薄膜電容 C1–C6、J13–J15）自己手焊 |

## 面板（206 panel, rev C）

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2（正面是圖案用的銅，不接網路；背面是推桿槽燈的走線與不接網路的遮光銅） |
| 尺寸 | 80.9 × 128.5 mm（16 HP × 3U） |
| **板厚** | **2.0 mm** |
| 材質 | FR-4 |
| **防焊顏色** | **黑色** |
| **絲印顏色** | **白色** |
| **表面處理** | **沉金 ENIG**（正面金色圖案是開窗露銅；噴錫會是銀色而且不平） |
| 開孔 | 全部畫在外框層（Edge.Cuts），需要銑：6 條推桿槽 3.5 × 52.5（兩端半圓）、4 個機架長孔、12 個 Ø6.2、12 個 Ø5.0。鑽孔檔是空的，這是正常的 |
| **訂單編號** | **Specify a location**：背面絲印已放 `JLCJLCJLCJLC`（否則選 Remove Order Number）。絕不能印在正面 |
| SMT 組裝 | **只有背面（Bottom）**，19 個零件（12 顆側發光 LED、6 顆 10k、PJ1 排母） |

上傳後在預覽確認：6 條槽與 28 個孔都被辨識成開孔；正面的金色圖案（五線譜、U 形框與刻度、撥桿金環、插孔金環、放射線）都在防焊開窗層。

## SMT 組裝注意

- **背面零件的旋轉角度**沒有在實際訂單上確認過。下單時「Confirm Parts Placement」選 Yes，在預覽裡核對 U1（SOIC-14，套用 258 量過的 SOIC 修正 270°）、D1／D2、C11／C12 的極性，以及**側發光 LED 的透鏡要朝向推桿槽**（PD1–PD6 朝下、PD7–PD12 朝上；LED 的角度沒有量過）。
- **側發光 LED 選 MEIHUA MHS190WDT-C1（C409795）**，1.6 × 0.6 mm 側發光白光，取代沒有白光庫存的 Kingbright APA1606。要對規格書確認：焊盤與 APA1606 封裝相同、透鏡高度（SPEC 假設 0.6 mm）、極性標記、最大電流。
- **PJ1 選 XDM254-2-02-S-8.5-G0（C19268771）**，2×2、2.54 mm、8.5 mm 高的貼片排母；庫存只有 158 顆，下單前再看一次。
- TL074HIDR（C2878713）庫存 531 顆；不要換成 TL074／TL074C。

## 送廠前還要確認（見 SPEC §6、§7）

1. 推桿 RV21–RV26 樣品：柄長、固定腳距、腳位對上封裝。
2. 撥桿：自繪封裝、撥上去時導通的是哪兩腳、面板下螺帽的厚度（決定 10 mm 板距）。
3. 面板母座 PJ1 實際高度 8.5 mm；J15 用 13 mm 加長排針，從主板背面插入。
4. 側發光 LED 的實際出光位置；壓克力導光片的厚度與縫寬。
5. 插孔螺牙是金屬還是塑膠（SPEC §11 C1）。
6. 機箱導軌淨距：主板上下緣假設在 10.0／118.8 mm。
