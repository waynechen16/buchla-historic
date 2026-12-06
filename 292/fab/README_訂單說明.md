# 292 Quad Lopass Gate：JLCPCB 發包檔

板子改過就要重跑：

```
python3 -I 292/tools/gen_fab.py                       # → 292_jlcpcb.zip、292-panel_jlcpcb.zip（Gerber + 鑽孔；可加 main／panel 只做其中一個）
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 292/tools/gen_jlc_smt.py
                                                      # → 292_bom.csv、292_cpl.csv、292_handfit.csv
```

| 檔案 | 內容 |
|---|---|
| `292_jlcpcb.zip` | 主板 Gerber + Excellon 鑽孔（每套 1 片） |
| `292_bom.csv`、`292_cpl.csv` | SMT 貼片：BOM 32 種、176 個位置，**全部在背面（Bottom）** |
| `292_handfit.csv` | 貼片件中 JLCPCB 沒有庫存、要自己焊的 9 顆（含正面的電源燈） |
| `292-panel_jlcpcb.zip` | PCB 面板 Gerber（每套 1 片；開孔全在 Edge.Cuts，鑽孔檔是空的） |

## 面板下單選項

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2 |
| 尺寸 | 80.90 × 128.50 mm（16 HP） |
| 板厚 | 1.6 mm，FR-4 |
| 防焊／絲印 | **黑色防焊、白色絲印**（系列風格「樂譜」） |
| 表面處理 | **ENIG（沉金）**：金色圖案是防焊開窗露出的銅，噴錫會變銀色 |
| Mark on PCB | **Remove Mark**（正面是面板，不能印訂單編號） |
| 開孔 | 34 個圓孔（含電源燈導光柱 Ø2）與 4 個機架長孔都畫在外框層，由銑刀切出；沒有鑽孔 |
| SMT 組裝 | 不需要 |

## 主板下單選項

| JLCPCB 選項 | 設定 |
|---|---|
| 層數 | 2 |
| 尺寸 | 80.00 × 108.80 mm（四角 R 1 mm） |
| 板厚 | 1.6 mm，FR-4，1 oz 銅 |
| 最小線寬／間距 | 0.25 / 0.2 mm（電源 0.6 mm） |
| 過孔／最小孔 | 0.6 / 0.3 mm；共 474 個鍍通孔，最大 1.43 mm，沒有非鍍通孔 |
| 防焊／絲印 | **待選**（258 主板用藍色防焊、白色絲印；面板才用黑色） |
| 表面處理 | OSP 或噴錫都可以（主板沒有露銅圖案） |
| Mark on PCB | **Remove Mark**（不印訂單編號） |
| SMT 組裝 | **只貼背面（Bottom）**，Assembly Side 選 Bottom |

## SMT 貼片

- 18 種基本庫、1 種優選庫、13 種擴充庫（每種擴充庫零件 JLCPCB 收一次換料費）。料號是 2026-12-04 依 2026-11-22 的 JLCPCB 料號快照挑的：有庫存的先選基本庫，再選優選庫，最後選庫存最多的。下單時 JLCPCB 會再核對庫存。
- 庫存較少的：TL074HIDR（C2878713，531 顆）、DG412DY-T1-E3（C553989，2417 顆）、MMSZ5228B（C513125，3847 顆）、3314J（C55069，2611 顆）。打 5 片每種要 20 顆，目前夠。
- 和網表 MPN 不同的同級品：C6 等 220 pF 用 YAGEO NP0 200 V（C527298），C4 等 4.7 nF 用 YAGEO NP0 50 V（C113886），都是 ±5% C0G/NP0；4.7 MΩ 用 FOJAN（基本庫那顆只剩 9 顆）。
- **自己焊**（`292_handfit.csv`）：
  - C1、C31、C61、C91：2 nF C0G 0603，JLCPCB 只有 0805。
  - C5、C35、C65、C95：910 pF C0G 1206，JLCPCB 只有 0603，另購 KEMET C1206C911J5GACTU。
  - D145：電源燈，白色 0805 LED，在主板**正面**（導光柱下方），JLCPCB 只貼背面，所以自己焊。
- 插件全部自己焊（42 個）：插孔 J1–J13、J15–J18，電源座 J14，旋鈕 RV1／31／61／91，撥桿 SW1–SW4，模式燈 ×8，vactrol VC1–VC4，WIMA 1 µF C3／33／63／93。

## 旋轉方向（下單時一定要看預覽）

CPL 的寫法和 258 相同（照 Bouni 的 kicad-jlcpcb-tools）：中心 = 焊盤中心、Y 取負，背面零件鏡像（180 − 角度），再加上每種封裝的修正。這些修正是拿 KiCad 封裝和 LCSC 自己的 EasyEDA 封裝比對算出來的。用同樣的方法算 258 已量過的封裝，得到 SOT-23 180、SOIC-8 270、3224W 180，和 258 一樣。

| 封裝 | 修正 |
|---|---|
| SOIC-14（TL074H）、SOIC-16（DG412） | 270 |
| Bourns 3314J 微調 | 270。LCSC 封裝的腳 1、腳 3 和 KiCad 左右相反，所以貼上去後微調的旋轉方向會反過來（仍是 0–20 kΩ，校正照 SPEC 以 CV 8 V 全開為準，不受影響） |
| SOT-89（78L05）、SOD-123、5×5.4 電解、0603／1206 | 0 |

還沒在實際訂單上確認過。下單時 Confirm Parts Placement 選 **Yes**，並在預覽裡逐一核對：
- U1–U4、U5–U8 的腳 1 圓點；
- U9 的散熱片；
- D1 等稽納、D130 等 1N4148W、D142–D144 的陰極線；
- C142／C143 的正極。
