# 281 Quad Function Generator：JLCPCB 發包檔

板子改過就要重跑。兩支都只讀板檔，不會改動手改過的主板絲印：

```
python3 -I 281/tools/gen_fab.py                       # → 281-control／281-main／281-panel_jlcpcb.zip（Gerber + 鑽孔；可只做 control／main／panel）
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 281/tools/gen_jlc_smt.py
                                                      # → 281-control_bom/cpl.csv、281-main_bom/cpl.csv、281_handfit.csv
```

| 檔案 | 內容 |
|---|---|
| `281-control_jlcpcb.zip` | control 板 Gerber + Excellon 鑽孔（每套 1 片） |
| `281-main_jlcpcb.zip` | 主板 Gerber + Excellon 鑽孔（每套 1 片） |
| `281-control_bom.csv`、`_cpl.csv` | control 板 SMT：15 種料、73 個位置，**全部在背面（Bottom）** |
| `281-main_bom.csv`、`_cpl.csv` | 主板 SMT：40 種料、238 個位置，**全部在背面（Bottom）** |
| `281_handfit.csv` | 不貼、要自己焊的 20 顆貼片零件 |
| `281-panel_jlcpcb.zip` | PCB 面板 Gerber（每套 1 片；開孔全在外框層，鑽孔檔是空的） |

## 面板下單選項

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2 |
| 尺寸 | 80.90 × 128.50 mm（16 HP） |
| 板厚 | 1.6 mm，FR-4 |
| 防焊／絲印 | **黑色防焊、白色絲印**（系列風格「樂譜」） |
| 表面處理 | **ENIG（沉金）**：金色圖案是防焊開窗露出的銅，噴錫會變銀色 |
| Mark on PCB | **Remove Mark**（正面是面板，不能印訂單編號） |
| 開孔 | 47 個圓孔（含 9 個 Ø2 導光柱孔）與 4 個機架長孔都畫在外框層，由銑刀切出；沒有鑽孔 |
| SMT 組裝 | 不需要 |

## control 板、主板下單選項

| JLCPCB 選項 | control 板 | 主板 |
|---|---|---|
| 層數 | 2 | 2 |
| 尺寸 | 78.90 × 109.50 mm | 78.90 × 109.50 mm |
| 板厚 | 1.6 mm，FR-4，1 oz 銅 | 同左 |
| 最小線寬／間距 | 0.25 / 0.15 mm（電源 0.4 mm） | 0.25 / 0.15 mm（電源 0.4–0.6 mm） |
| 過孔 | 0.6 / 0.3 mm | 0.6 / 0.3 mm |
| 鑽孔 | 561 個鍍通孔 0.30–4.20 mm、2 個非鍍通孔 | 699 個鍍通孔 0.30–3.20 mm，沒有非鍍通孔 |
| 防焊／絲印 | **待選**（258 用藍色防焊、白色絲印；面板才用黑色） | 同左 |
| 表面處理 | 噴錫或 OSP 都可以 | 同左 |
| Mark on PCB | **Remove Mark** | **Remove Mark** |
| SMT 組裝 | **只貼背面（Bottom）** | **只貼背面（Bottom）** |

主板的絲印有 40 個位號縮到 0.6–0.7 mm（使用者 2026-12-04 手改決定保留），JLCPCB 建議 ≥ 0.8 mm，可能偏糊；下單時 DFM 可能提醒，不影響電路。

control 板也可以不交給 JLCPCB 貼（258 的 control 板就是全部自己焊）：那就只上傳 Gerber，不上傳 control 的 BOM／CPL。

## SMT 貼片

- 兩片共 48 種料：基本庫 25 種、優選庫 4 種、擴充庫 19 種（每種擴充庫零件 JLCPCB 收一次換料費，control 板 5 種、主板 17 種，兩片板分開下單各自計算）。料號是 2026-12-06 依 2026-11-22 的 JLCPCB 料號快照挑的：庫存 ≥ 200 的，先選基本庫，再選優選庫，最後選庫存最多的。下單時 JLCPCB 會再核對庫存。
- 庫存較少的：TL074HIDR（C2878713，531 顆；每片主板 5 顆）、LM4040AIM3-5.0（C140239，1975 顆）、BAS416 Nexperia（C89953，3214 顆；每套 34 顆）。打 5 套都夠。
- BAS416 用 Nexperia 原廠（同 258），不用基本庫的相容品：它取代 1N457，靠的就是低漏電。
- 和網表 MPN 不同的同級品：C2／C5／C202／C205 的 220 nF PPS 用 2% 的 ECHU1H224GX9（網表寫 5% 的 JX9，JLCPCB 沒有）；10 nF 1206 用 YAGEO NP0、47 nF 1206 用 Murata C0G，都是 ±5%、50 V。
- **自己焊**（`281_handfit.csv`）：
  - 主板 Q1、Q4、Q201、Q204：PMP5201Y 匹配對，JLCPCB 沒有（BCM857BS 腳位不同，不能代）。向 Mouser／DigiKey 買。
  - 主板 IC9：TL072HIDR，JLCPCB 沒有。向 Mouser／DigiKey 買；TL072IDR（C6962）焊得上，但是舊晶片（失調電壓較大）。
  - 主板 C1、C4、C201、C204：180 nF PPS ECHU1H184GX9，JLCPCB 沒有（貨源見 SPEC §8.9）。
  - control 板 D403 等 9 顆燈：在**正面**導光柱下方，JLCPCB 只貼背面。紅、琥珀、白色 0805，型號待定（SPEC §8.7），檔案裡附了 LCSC 參考料號。
  - control 板 MH1、MH2：SMT 銅柱（淘寶），組裝後自己焊。
- 插件全部自己焊：control 板 42 個（插孔 22、旋鈕 10、T812 4、撥桿 2、排針 4），主板 11 個（排母 4、修整電阻 4、電源座 1、M3 孔 2）。

## 旋轉方向（下單時一定要看預覽）

CPL 的寫法和 258、292 相同（照 Bouni 的 kicad-jlcpcb-tools）：中心 = 焊盤中心、Y 取負，背面零件鏡像（180 − 角度），再加上每種封裝的修正。修正值用的是 258、292 拿 KiCad 封裝和 LCSC 的 EasyEDA 封裝比對量出來的。

| 封裝 | 修正 |
|---|---|
| SOIC-14（TL074H、CD4001B、CD4066B）、SOIC-16（LM13700） | 270 |
| SOT-23（MMBT3904、MMBF4393、LM4040） | 180 |
| SOD-123、SOD-323、5×5.4 電解、PPS 6041、0603／0805／1206 | 0 |

還沒在實際訂單上確認過。下單時 Confirm Parts Placement 選 **Yes**，並在預覽裡逐一核對：
- IC1–IC5、IC11、IC201–IC207 的腳 1 圓點；
- IC10（LM4040）、Q2／Q5 等 JFET、Q3／Q6 等 MMBT3904 的方向；
- 所有 BAS416、齊納、B5819W 的陰極線；
- C426／C427 的正極。

## 下單前還沒定的事

- SPEC §8.2：T812 撥柄方向與 cycle 端（要等樣品）。如果方向要反過來，control 板與面板可能要改，發包檔要重做。
- SPEC §8.7：導光柱尺寸、LED 型號（不影響 PCB，燈是自己焊）。
