# 292 Quad Lopass Gate：JLCPCB 發包檔（卡片版，2026-12-10）

一套模組 = 面板 1 片 + 控制板 1 片 + 通道卡 4 片（四張相同）。板子改過就要重跑：

```
python3 -I 292/tools/gen_fab.py                       # → 292-control_jlcpcb.zip、292-card_jlcpcb.zip、292-panel_jlcpcb.zip（可加 control／card／panel 只做其中幾個）
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 292/tools/gen_jlc_smt.py
                                                      # → 292-card_bom.csv、292-card_cpl.csv、292_handfit.csv、292_parts.csv
```

| 檔案 | 內容 |
|---|---|
| `292-control_jlcpcb.zip` | 控制板 Gerber + Excellon 鑽孔（每套 1 片） |
| `292-card_jlcpcb.zip` | 通道卡 Gerber + 鑽孔（**每套 4 片**） |
| `292-card_bom.csv`、`292-card_cpl.csv` | 通道卡 SMT 貼片：BOM 25 種、39 個位置／片，**全部在背面（Bottom）** |
| `292-panel_jlcpcb.zip` | PCB 面板 Gerber（每套 1 片；開孔全在 Edge.Cuts，鑽孔檔是空的） |
| `292_handfit.csv` | 要自己焊的貼片件：卡片上 JLCPCB 沒庫存的 2 顆，加上控制板全部貼片件 |
| `292_parts.csv` | 一套模組的完整零件表（控制板 ×1 + 卡片 ×4，共 250 個）：規格、MPN、LCSC 料號、由誰焊 |

舊的單板版（`kicad/292.kicad_pcb`，2026-12-10 停用）的發包檔移到 `292/fallback/`，不要下單。

## 面板下單選項

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2 |
| 尺寸 | 80.90 × 128.50 mm（16 HP） |
| 板厚 | 1.6 mm，FR-4 |
| 防焊／絲印 | **黑色防焊、白色絲印**（系列風格「樂譜」） |
| 表面處理 | **ENIG（沉金）**：金色圖案是防焊開窗露出的銅，噴錫會變銀色 |
| Mark on PCB | **Remove Mark**（正面是面板，不能印訂單編號） |
| 開孔 | 圓孔（插孔、旋鈕、撥桿、8 個 Ø3.1 導光柱、電源燈 Ø2）與 4 個機架長孔都畫在外框層，由銑刀切出；沒有鑽孔 |
| SMT 組裝 | 不需要 |

## 控制板下單選項

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2 |
| 尺寸 | 80.00 × 108.80 mm（四角 R 1 mm） |
| 板厚 | 1.6 mm，FR-4，1 oz 銅 |
| 最小線寬／間距 | 0.25 / 0.2 mm（電源 0.6 mm） |
| 過孔／孔徑 | 過孔 0.6 / 0.3 mm；共 334 個鍍通孔，0.30–4.20 mm（4.2 是螺柱的定位銷孔），沒有非鍍通孔 |
| 防焊／絲印 | **待選** |
| 表面處理 | OSP 或噴錫都可以 |
| Mark on PCB | **Remove Mark** |
| SMT 組裝 | **不需要**：背面全部手焊（使用者 2026-12-10），正面只有 9 顆 0805 燈（導光柱下方），也手焊 |

## 通道卡下單選項（每套 4 片）

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2 |
| 尺寸 | 39.00 × 44.00 mm（四角 R 1 mm） |
| 數量 | 模組數 × 4（例如 5 套 = 20 片） |
| 板厚 | 1.6 mm，FR-4，1 oz 銅 |
| 最小線寬／間距 | 0.25 / 0.2 mm（電源 0.6 mm） |
| 過孔／孔徑 | 過孔 0.6 / 0.3 mm；88 個鍍通孔（0.30 mm 起），1 個非鍍通孔 Ø3.2（M3 螺絲孔） |
| 防焊／絲印 | **待選** |
| 表面處理 | OSP 或噴錫都可以 |
| Mark on PCB | **Remove Mark** |
| SMT 組裝 | **只貼背面（Bottom）**，Assembly Side 選 Bottom；SMT 數量 = 卡片數量 |

## SMT 貼片（通道卡）

- 料號沿用 2026-12-04 依 2026-11-22 JLCPCB 料號快照挑的（有庫存的先選基本庫，再選優選庫，最後選庫存最多的）。下單時 JLCPCB 會再核對庫存。
- 庫存較少的：TL074HIDR（C2878713，531 顆）、DG412DY-T1-E3（C553989，2417 顆）、MMSZ5228B（C513125，3847 顆）、3314J（C55069，2611 顆）。每片卡各 1 顆，20 片卡就是各 20 顆，目前夠。
- 和網表 MPN 不同的同級品：C6 220 pF 用 YAGEO NP0 200 V（C527298），C4 4.7 nF 用 YAGEO NP0 50 V（C113886），都是 ±5% C0G/NP0；4.7 MΩ 用 FOJAN（基本庫那顆只剩 9 顆）。
- **卡片上自己焊**（每片卡各一顆）：
  - C1：2 nF C0G 0603，JLCPCB 只有 0805。
  - C5：910 pF C0G 1206，JLCPCB 只有 0603，另購 KEMET C1206C911J5GACTU。
- 卡片上的插件自己焊：vactrol VC1、WIMA 1 µF C3、上下兩排 1x8 排針 J27／J28。

## 控制板（全部手焊）

- 背面：八顆 SMD 1x8 母座 J19–J26（使用者自購，與卡片排針插合高度 11 mm）、電源座 J14、四顆 M3 焊接螺柱 H1–H4、TL071H（U10，ALL 加總）、78L05（U9）、電源保護與退耦等，清單見 `292_handfit.csv`。
- 正面：插孔 ×17、旋鈕 ×4、撥桿 ×4；模式燈 0805 ×8（顏色待定，上方 3 mm 導光柱 LEP3.0，柱長 7 mm）、電源燈白色 0805 ×1（2 mm 導光柱）。

## 旋轉方向（下單時一定要看預覽）

CPL 的寫法和 258 相同（照 Bouni 的 kicad-jlcpcb-tools）：中心 = 焊盤中心、Y 取負，背面零件鏡像（180 − 角度），再加上每種封裝的修正。這些修正是拿 KiCad 封裝和 LCSC 自己的 EasyEDA 封裝比對算出來的；用同樣的方法算 258 已量過的封裝，結果和 258 一樣。

| 封裝 | 修正 |
|---|---|
| SOIC-14（TL074H）、SOIC-16（DG412） | 270 |
| Bourns 3314J 微調 | 270。LCSC 封裝的腳 1、腳 3 和 KiCad 左右相反，所以微調的旋轉方向會反過來（仍是 0–20 kΩ，校正照 SPEC 以 CV 8 V 全開為準，不受影響） |
| SOD-123、0603／1206 | 0 |

還沒在實際訂單上確認過。下單時 Confirm Parts Placement 選 **Yes**，並在預覽裡逐一核對 U1、U5 的腳 1 圓點，以及 D1（稽納）、D130（1N4148W）的陰極線。
