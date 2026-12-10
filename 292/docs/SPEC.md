# 292 四聲道 Lopass Gate 規格（實作提案，待審）

狀態：**rev 0.3，§8 建議全部採用（使用者 2026-11-29 核准）；網表與 KiCad 電路圖 rev 0.1 已完成**（§9）。`tools/gen_netlist.py` → `docs/netlist.csv`（235 個：含 10 個測試點），`tools/check_292.py` ALL PASS；`kicad/292.kicad_sch` ERC 0、與網表逐腳相符。2026-11-30 依設計審查（§10）修正 OFFSET 旋鈕方向並加入 5 項小改動；2026-12-04 第二次審查（§10.1）後改 vactrol 孔徑、WIMA 封裝寬度、C4 串 150 Ω，被動元件改 0603。PCB rev 0.1 已佈線、絲印完成（§11），`tools/check_pcb.py` ALL PASS；尚未發包、未做實體驗證。

```
python3 -I 292/tools/gen_netlist.py && python3 -I 292/tools/check_292.py
python3 -I 292/tools/gen_kicad.py && python3 -I 292/tools/check_kicad.py
```

## 0. 提案摘要

| 項目 | 提案 |
|---|---|
| 依據版本 | **292C（圖號 B2920C，9/25/77）** 的單聲道電路 ×4 + ALL 加法器 |
| 不採用 | 292B（B2920B，10/12/70）只作 CV 驅動器的交叉比對；1970-07-01 的 B2920 是二極體濾波器（無 vactrol、無衰減尾巴），不是 lopass gate |
| 移除 | Buchla 300 遙控介面：LF13331 的 local/remote 段、P12 遙控線、local/remote 按鈕、74LS05、+5V |
| 模式切換 | 每聲道 1 個 ON-OFF-ON 撥桿（LOPASS / COMBO / GATE）+ 類比開關 IC 取代 LF13331；保留原機兩顆模式燈 |
| Vactrol | 每聲道 1 顆雙 LDR vactrol（VTL5C3/2 級），4 顆配對；料號見 §7.1 |
| 電源 | ±12V；R11 470 → 330 Ω、R2 150k → 110k 以補回 ±15V → ±12V 與 V+ 保護二極體的損失（§5，G-06） |
| 面板 | 16 HP，照 292C Classic Reissue 排法；4 聲道 × {IN、2 × OUT、CV、OFFSET 旋鈕、MODE 撥桿、2 燈} + ALL 輸出（第 2 個 OUT 經 R28 1 k，見 §6） |
| 已知原圖問題 | 輸出 op-amp 振盪（加 22 pF）、模式段 TTL 下拉值錯誤（整段移除，問題不存在） |

## 1. 原始資料

全部放在 `292/reference/`（不進 git、唯讀）。

| 檔案 | 內容 | 來源 |
|---|---|---|
| `Buchla_2920C_200.jpg` | **B2920C**「Quad Lopass Gate Model 292C」，9/25/77，畫「Section C」，註明「This section repeats 3 times」。**本案的電路依據** | [Magnus Danielson](https://rubidium.se/~magnus/synths/companies/buchla/) |
| `Buchla_2920B_200.jpg` | **B2920B**「Mod 292B Quad Lo Pass」，10/12/70；改版 5/71「LED drive mod / add sum amp」；手註 7-76 | 同上 |
| `292B_schematic_cleaned_MEMS.pdf` | 同 B2920B，他人清理後較清楚 | [modularsynthesis.com 292M-B](https://modularsynthesis.com/mems/292qlpg/292qlpg.htm) |
| `B2920_1970-07-01_lopass_filter.pdf` | B2920「Lopass Filter Model 292」7-1-70，二極體版 | [fluxmonkey](http://fluxmonkey.com/historicBuchla/292-lopassgate.htm) |
| `ThomasWhite_LPG_rev3.0_2008.jpg` | Thomas White 單聲道「Resonant Lopass Gate」Rev 3.0（10/07/2008，註明經 Don Buchla 同意），292C 衍生、重繪清楚，用來核對 292C 拓樸 | [modularsynthesis.com nrm](https://www.modularsynthesis.com/nrm/lopass/lopass.htm) |
| `292C_mode_section_Roman.jpg`、`292C_extra_parts_Roman.jpg` | 292C 模式段放大、另一版原圖多出的零件（紅筆） | [Roman 的 292C 頁](https://www.modularsynthesis.com/roman/buchla292c/292qlpg.htm) |
| `Tiptop_292t_manual.pdf` | Tiptop Buchla 292t（Eurorack，參考 292C）面板說明：16 HP、45 mm 深、+12V 87 mA / −12V 36 mA | [Analogue Haven](https://analoguehaven.com/tiptop-audio/292t/manual.pdf) |

論文：[Parker & D'Angelo, "A Digital Model of the Buchla Lowpass-Gate", DAFx-13](https://www.dafx.de/paper-archive/2013/papers/44.dafx2013_submission_56.pdf)。控制路徑用的值（R6 20 k 微調、R7 33 k、R8 4.7 k、R9 470 Ω、Cc 2 nF、R4 470 k、R5 100 k、偏移 150 k、3.9 V 稽納）與本案判讀 B2920C 的結果一致；音訊路徑 C1 1 nF / C2 220 pF / C3 4.7 nF，也與本案相同（原圖 910 pF）。vactrol 以約 12 ms 上升、250 ms 釋放的非對稱一階延遲建模。

其他讀過的：[Buchla 292 Classic Reissue（rev C）](https://buchla.com/product/292/)、[electro-music 292 clone 討論](https://electro-music.org/forum/topic-69710.html)（只有一張未經證實的第三方圖，不採用）、[Nonlinearcircuits LPG](https://www.nonlinearcircuits.com/modules/p/low-pass-gate)（「大致依 Buchla 版」，用黑盒自製 LDR 與 DG202/DG212 類比開關切模式，與本案 §5.2 思路相同）、[Doepfer A-101-2](https://doepfer.de/a1012.htm)（受 292 啟發，加共振，非忠實復刻）、Make Noise Optomix（無公開電路圖）、[GitLab OpenModular Buchla292](https://gitlab.com/OpenModular/Buchla200/Buchla292-LowPassGate)（MIT，2018 年後沒有更新，未細看）、[wotwot/rlpg](https://github.com/wotwot/rlpg)（只有 Thomas White 版的面板）。ModWiggler 討論串被擋（403），只看到搜尋摘要。

### 版本關係

| 版本 | 圖號 / 日期 | 光耦 | 模式 | 備註 |
|---|---|---|---|---|
| 292（無字尾） | B2920，7-1-70 | 無，二極體 | gate / 6 dB/oct / 20 dB/oct | 沒有 LPG 的衰減尾巴 |
| 292B | B2920B，10/12/70 | VTL2C3 ×2（LED 串聯） | FILT / GATE（DPDT） | 741 + N5556V、JFET 緩衝 Q1 ITE4399、±15V 與 −24V |
| **292C** | **B2920C，9/25/77** | **雙 LDR vactrol ×1** | **lopass / both(combo) / gate** | TL082/084、LF13331、可由 Buchla 300 遙控 |

選 292C 的理由：它是 Buchla 官方復刻、Tiptop 292t、Thomas White 版共同參考的版本；一顆雙 LDR vactrol 只需配對 4 顆（292B 要 8 顆）；三種模式；元件（TL08x）與 Eurorack 相容。

## 2. 原圖之間的差異與結論

| # | 問題 | 結論 |
|---|---|---|
| 1 | 模式段：Roman 實測 74LS05 輸入停在約 1.6 V，判為 high，燈永遠亮；1 M 下拉對 LSTTL 太大（上限約 2 k）。他推測原本是 CMOS（CD4069）後改 LSTTL 但圖沒改 | **整段（LF13331 控制、74LS05、遙控線）不照做**，改用 §5.3 的撥桿 + 類比開關。問題因此不存在 |
| 2 | 輸出 op-amp（IC8）振盪：Roman 量到 4 個聲道都有，820 ns（1.22 MHz） | 在 R25（10k 回授）並 **22 pF**；輸出串 1 k（R27） |
| 3 | 另一版原圖多出 2 × 100 pF（IC9、IC7 回授）與 220 pF + 30 k + 180 k；Roman 說這些在原廠 PCB 上有焊盤；220 p/180 k 在 combo 模式會讓高頻漏過 | 2 × 100 pF **採用**（穩定性）；220 p/30 k/180 k **不採用**（漏音，用途不明）。待審 |
| 4 | 圖中兩種地：`o`/`a`（安靜地）與 `N`（LED 電流回流，Roman 稱 Noisy ground） | 保留：`AGND` 與 `LGND` 兩個網，只在電源座匯合（§5） |
| 5 | C2「.002」掃描讀成「.802」 | 判讀為 **2 nF**（Thomas White 版 C5 = 2.0 n，同位置） |
| 6 | R10（D1 旁）4.7 k；Thomas White 版同位置 R17 = 100 k | **依 292C 原圖 4.7 k**。TW 的 100 k 讓膝點前 LED 電流降為約 1/7，是他自己的改動 |
| 7 | 輸出兩路：R28 100 Ω（P12 sig out）、R27 1 k（2-2 sig out） | 面板 OUT 用 **R27 1 k**（隔離線材電容，也有助 #2 的穩定）；R28 改 **1 k** 接面板第 2 個輸出（照 292C 面板每通道 2 個輸出，§6） |
| 8 | MEMS 量 292B 與 292C：15 V 包絡會讓 292C 過驅 | 本案以 R8 微調把「全開膝點」對到 8 V 或 10 V（§4.1） |

## 3. 電路說明（單聲道，位號照 B2920C 的 C 段）

```
CV IN ─ R6 100k ─────────────┐
       └ R5 470k ─ C2 2n ────┤
OFFSET(R1 10k, 0~+12) ─ R2 ─┤(R4 100k ‖（R3 470k 串 C1 2n）加速網路)
                             ├─(−)IC9 ─ R11 ─► VC1 LED ─► 節點 X ─ R10 4.7k ‖ D1 3.9V ─ LGND
                    R7 10k ─(+)          └──────── R9 33k + R8 20k 微調 ◄── 節點 X（電流回授）

SIG IN ─ C3 1µ ─(+)IC7（R14 15k 回授；GATE 時 R15 15k 接地 → 增益 2）
                    └ LDR1 ─ 節點 A ─ LDR2 ─ 節點 B ─(+)IC8 隨耦（R25 10k ‖ 22p）─ R27 1k ─ OUT
                              │C3' 220p→地     │C5 910p ‖ R26 4.7M → 地
                              │                └ GATE：R16 10k → 地
                              └ LOPASS：C4 4.7n → IC8 輸出（Sallen-Key 正回授）
IC8 輸出 ─ R29 33k ─► ALL 加法器（IC13 非反相，R124 10k / R128 30k，增益 4）─ R126 1k ─ ALL
```

- **CV 驅動器**：IC9 反相加法器，LED 在回授迴路內，LED 電流 ∝ CV。R8+R9 把節點 X 的電壓回授到加法點；當 X 到 3.9 V（D1 稽納）時回授被鉗住，op-amp 衝到軌，LED 電流跳到只受 R11 限制，vactrol 全開——這就是 MEMS 量到的「膝點」，也是打擊（ping）時的「啪」。
- **CV 輸入的對應**：B2920C 有兩組相同的加速網路。R5 470k / C2 / R6 100k 接 P12 第 11 腳（遙控 CV），R3 470k / C1 / R4 100k 接面板 CV 插孔，與旋鈕（R2）在面板側相加後經 2-11、K1（local enable）進 IC9。本案保留面板那組（R1–R4、C1），不裝 R5、R6、C2，K1 視為常通。
- **模式**（Roman 證實 combo 時三個開關全開、IC7 為隨耦器；與 Thomas White 的 S1–S6 一致）：

| 模式 | IC7 增益 | R16 10k（節點 B→地） | C4 4.7n（節點 A→輸出） | 行為 |
|---|---|---|---|---|
| LOPASS | 1 | 開 | **接** | 2 階 Sallen-Key 低通，Q ≈ 1.1，截止隨 LDR 改變 |
| COMBO | 1 | 開 | 開 | 經典 LPG：低通，暗時再被 4.7 M 分壓衰減 |
| GATE | **2** | **接** | 開 | LDR 與 10 k 分壓，近似 VCA（仍有少量高頻損失） |

### 3.1 網表與位號

- 欄位同 206：`ref, value, origin, pins, spec, mpn`。origin：`1977` = B2920C 上有；`alt` = Roman 描述的另一版 B2920C（IC9、IC7 回授的 100 pF）；`new` = 本案新增。
- B2920C 只畫一個 section（R1–R29、C1–C5、D1、VC1）並註明重複 3 次。本案通道 A–D 用「圖上編號 + 30 × k」（A 0、B 30、C 60、D 90），例如 R11 / R41 / R71 / R101；vactrol 為 VC1–VC4。圖上旁邊的小草圖出現 R30、R60、R90，與「每段 30 號」相符。
- 原圖有兩顆都標「C3」：1 µF 輸入電容保留 C3，220 pF 改稱 **C6**。
- 面板旋鈕 R1 → RV1，微調 R8 → RV8（各通道 +30）。ALL 加法器沿用圖上的 R124 / R126 / R128。新增零件從 R130、C130、D130 起編。
- IC：U1–U4 TL074H（每顆 = 一個通道的 IC9 / IC7 / IC8，A/B/C 段；U4 D 段 = IC13，U1–U3 D 段為空接隨耦器）；U5–U8 DG412（每通道一顆，第 4 路空接）；U9 78L05。
- 插孔：J1–J12 每通道 IN / CV / OUT，J13 ALL，J14 電源，J15–J18 每通道第 2 個 OUT（經 R28 1 k）。模式撥桿 SW1–SW4。
- 測試點：TP1–TP10 = V+、V−、VL、AGND、LGND、PGND、X_A–X_D（節點 X 電壓 = 膝點前 LED 電流的指標，校正用）。

## 4. 計算結果（`tools/check_292.py`，理想 op-amp，讀 `netlist.csv` 做節點分析；DG412 導通 30 Ω）

### 4.1 CV 驅動器

| R8+R9 | 膝點 CV | 膝點 LED 電流 | 膝點前斜率 |
|---|---|---|---|
| 33 k（R8 = 0） | 11.8 V | 0.95 mA | 80 µA/V |
| 43 k | 9.1 V | 0.92 mA | 101 µA/V |
| 53 k（R8 = 20 k） | 7.4 V | 0.90 mA | 123 µA/V |

R8 的範圍可涵蓋 Eurorack 8 V 包絡與 Buchla 10 V 包絡。

膝點後全開電流（LED 壓降取 1.9 V；2026-12-04 G-07/G-08 依資料表重算見表下）：

| 電源 | R11 = 470 | 330 | 270 |
|---|---|---|---|
| ±15V（原機） | 16.4 mA | 23.3 | 28.5 |
| ±12V | 10.0 mA | **14.2** | 17.4 |

依資料表重算（2026-12-04，G-07/G-08）：VTL5C3/2 LED 壓降 20 mA 時 1.65 V typ / 2.0 V max（[PerkinElmer VTL5C2/2, 5C3/2 資料表](https://www.farnell.com/datasheets/232545.pdf)）；TL074H 吸 15 mA 時離 −11.5 V 軌多遠，TI 資料表沒給（只給 2 kΩ 負載 0.5 V typ / 1.03 V max），仍以 IC9 輸出 −10.5 V 估。R11 330 Ω 時全開 **15.0 mA**（Vf 2.0 V 時 13.9 mA），原機約 16–17 mA。Gemini 估的 15.5–16.7 mA 假設輸出擺到 −10.8 V，資料表無法證實。**打樣時量** V(DRV) 與 I_LED（單通道與四通道全開、熱機後）。不要把 R11 再調低到 330 Ω 以下：TL074H 短路電流 typ 只有 ±26 mA。

OFFSET 旋鈕：原機 +15 V 經 150 k，等效 CV 最大 10 V（= 膝點附近）。±12V 時只剩 8 V，**到不了 9 V 膝點**，因此 R2 改 120 k（最大等效 10 V）；V+ 經 D142 與 R146 再少約 0.4 V，最差 11.0 V，2026-12-04 再改 **110 k**（G-06），V+ 11.0 V 時仍到 10 V（`check_292` 用最差 V+ 檢查）。

### 4.2 音訊路徑（每顆 LDR 同為 R；增益自 IC7 輸入算起，不含 1.6 Hz 輸入高通）

| R（每顆） | LOPASS 增益 / −3 dB / 峰值 | COMBO 增益 / −3 dB | GATE 增益 / −3 dB |
|---|---|---|---|
| 1 k | 0 dB / 96 kHz / +1.3 dB | 0 / 82 kHz | **+4.4** / 73 kHz |
| 3 k | 0 / 33 kHz / +1.4 | 0 / 28 kHz | +1.9 / 39 kHz |
| 6 k（VTL5C3/2 約 7 mA） | 0 / 16 kHz / +1.4 | 0 / 14 kHz | −0.8 / 28 kHz |
| 10 k | 0 / 10 kHz / +1.4 | 0 / 8.3 kHz | −3.5 / 23 kHz |
| 100 k | −0.4 / 1.0 kHz / +1.3 | −0.4 / 860 Hz | −20 / 10 kHz |
| 1 M | −3.1 / 104 Hz / +0.3 | −3.1 / 118 Hz | −40 / 1.5 kHz |
| 10 M（暗阻下限） | −14 / 8 Hz | −14 / 40 Hz | −60 / 146 Hz |

- 直流增益與 Parker & D'Angelo 的分壓公式 g·Rα/(Rα+2Rf) 完全一致（差 0.000 dB）。
- 全暗（10 MΩ）時 1 kHz：LOPASS −85 dB、COMBO −58 dB、GATE −77 dB。COMBO 最差，因為只靠 R26 4.7 M 分壓與電容；實際 vactrol 熄燈一段時間後暗阻遠高於 10 MΩ。
- ALL：每通道到 ALL 為 0.00 dB、同相，不漏到其他通道輸出。輸入阻抗 1 kHz 50 k。
- GATE 全開時增益取決於 vactrol 的導通電阻：R_on ≈ 5 k 時約 0 dB；更低就 > 0 dB。
- **餘裕**：GATE 模式 IC7 增益 2。TL074H 輸出 10 kΩ 負載時離軌 0.1–0.21 V（TI SLOS080W），電源經 D142／D143 後約 ±11.5 V，可擺約 ±11.3 V，輸入超過約 **±5.65 V** 就會在 IC7 削波（G-07；舊版以 ±10.5 V 估為 ±5.2 V）。原機 ±15V 時可到約 ±6.7 V。見 §8-4。
- **Vactrol 實際工作點**（[PerkinElmer VTL5C2/2, 5C3/2 資料表](https://www.farnell.com/datasheets/232545.pdf) 曲線，G-08）：0.5 mA 約 100 kΩ、1 mA 約 55 kΩ（資料表 typ；1 mA 以下個體差異大，可能更高）、約 7 mA 6 kΩ、15 mA 約 3–4 kΩ、40 mA 約 2 kΩ（表上印「2 Ω」是誤植，曲線為 2 kΩ）。所以膝點（約 0.9 mA）前 LDR 仍在 55 kΩ 以上，GATE 約 −15 dB；濾波器上段與 GATE 最後約 16 dB 都發生在稽納軟膝區（1–15 mA）。全開 15 mA 時 3–4 kΩ，GATE 約 0 至 +2 dB。

## 5. Eurorack 改動（原設計 → 本案 → 理由）

| 項目 | 292C | 本案 | 理由 |
|---|---|---|---|
| 電源 | ±15V、+5V、P12 | ±12V、2×5；Schottky + **2.2 Ω** + **22 µF**（系列慣例是 10 Ω + 10 µF） | Eurorack；−12 V 滿載約 79 mA，10 Ω 會掉 0.8 V（§10 F5；292B 原機用 2.2 Ω） |
| R11（LED 限流） | 470 Ω | **330 Ω，1206** | ±12V 下全開電流約 15 mA（§4.1；原機約 16 mA；VTL5C3/2 LED 上限 40 mA）；約 75 mW，用 1206（§10 F10） |
| R1/R2（OFFSET） | 10 k 由 +15 V；150 k | 10 k 由 +12 V；**110 k**（G-06） | 旋鈕仍可單獨全開 |
| 模式切換 | LF13331（已停產）由 P12 / 面板邏輯控制 | 撥桿 → 類比開關（§5.3） | LF13331 停產；不把高阻抗的節點 A/B 拉到面板 |
| 遙控 | Buchla 300 遙控、local/remote 按鈕 | 移除 | 3U 系統沒有 300 |
| 模式燈 | 74LS05 → LED 到 +5 V | 由撥桿邏輯線直接驅動 LED（各串電阻） | 不需 +5V 與 TTL |
| 地 | `o`/`a` 與 `N` | `AGND` / `LGND`，只在 J（電源座）匯合 | LED 電流（每聲道最多約 14 mA，打擊時是脈衝）不流過音訊地 |
| Op-amp | TL082/084（IC7、IC8、IC9 ×4 + IC13） | TL074H ×4（13 段，剩 3 段） | 與 206 相同；IC8 輸入有 4.7 M，必須是 FET 輸入。TL07xH 是新晶粒（TI 產品頁標 CMOS）：輸入偏壓 1 pA typ / 120 pA max、不會相位反轉、共模範圍 V− + 1.5 V 到 V+、輸入對兩軌有二極體鉗位（上限 ±10 mA）、雜訊 37 nV/√Hz @1 kHz（舊 TL074 18 nV/√Hz，開閘雜訊高約 6 dB）、GBW 5.25 MHz、短路電流 ±26 mA（[TI SLOS080W](https://www.ti.com/lit/ds/symlink/tl074h.pdf)，G-07）。若寧可要低雜訊，舊 TL074IDR 腳位相容，但輸出少擺約 1.5 V，LED 全開電流降到約 13.5 mA |
| 穩定性 | — | R25 ‖ 22 pF；IC9、IC7 回授各 100 pF | §2 #2、#3 |
| 輸入插孔 | — | SIG IN 未插時接地；CV IN 未插時接地 | 避免雜訊 |
| IC7 輸入 | C3 直接進 op-amp | C3 / R12 節點（INC）經 **2.2 k**（R150 起，G-12）進 IC7 + | 熱插拔、模組未上電時限制輸入鉗位電流（§10 F6） |
| C4 開關端 | LF13331 | DG412 開關端（SC）加 **10 M** 到 AGND（G-05） | 非 LOPASS 時 SC 無直流路徑，漏電流會把 C4 充電，切回 LOPASS 時爆音（§10 F4a） |
| VL | — | **B5819W VL→V+**（D144）；每顆 DG412 的 VL 腳 100 nF（C162–C165） | 斷電時 VL 不會高於 V+（DG412 上限 V+ + 0.3 V，78L05 不耐反向）（§10 F3） |
| 輸出 | R27 1 k / R28 100 Ω | 每聲道 R27 1 k + R28 1 k（兩個面板輸出）；ALL R126 1 k | §2 #7 |
| 負 CV 保護 | 無（Buchla CV 只有正電壓） | 每通道 1N4148W（D130 起），IC9 輸出 → 加法點 | Eurorack 有雙極性 CV；負 CV 會讓 IC9 衝到 +10 V，反偏 vactrol LED（約 10 V）。鉗住後輸出只到 +0.6 V，不耗電流 |
| 邏輯電源 | +5 V（機箱） | U9 78L05 由 V+ 產生 VL，供 DG412 VL 與模式線 | DG412 的 VL 不可高於 V+，邏輯門檻以 VL = 5 V 為準 |

### 5.0 電源預算（估計，4 顆 vactrol 全開、每通道一顆模式燈）

+12 V 約 38 mA，−12 V 約 79 mA。LED 電流經 IC9 輸出流入 −12 V，所以負電源較大（Tiptop 292t 標 +87 / −36 mA，方向相反，電路不同）。

### 5.1 不改的部分

C3 1 µF（改薄膜）、C4 4.7 nF / C5 910 pF / C3' 220 pF（C0G，這三顆決定音色；±2% 料源少，2026-12-04 G-09 放寬為 ±5%，有貨就用 ±1%：vactrol 本身差 ±15–30%，5% 只移截止頻率 < 3%）、R3/C1 加速網路、D1 1N5228B（3.9 V）、R26 4.7 M、R29 33 k 加法器全部照原圖。

### 5.2 模式切換

原機用 LF13331（四路 JFET 類比開關）由邏輯線控制。本案提案：

- 每聲道一個 **ON-OFF-ON SPDT** 撥桿（同 206 的 Dailywell 系列）：上 = LOPASS、中 = COMBO、下 = GATE。兩個擲點即 `LP_n` 與 `GATE_n` 邏輯線（共點、下拉與燈見下）。COMBO 時兩燈皆不亮（同 Tiptop 292t 說明書）。
- 3 路開關 / 聲道 × 4 = 12 路 → **4 顆 DG412**，每通道一顆（2026-11-30 使用者核准：原本 3 顆時 D 通道的三路開關分散在三顆 IC，節點走線約 45 mm；改 4 顆後四個通道相同，第 4 路 IN／S／D 接 AGND，常斷）（四路 SPST，邏輯 1 導通；已核對 [Renesas FN3282 資料表](https://www.renesas.com/us/en/document/dst/dg411-dg412-dg413-datasheet)：腳位 1–16 = IN1 D1 S1 V− GND S4 D4 IN4 IN3 D3 S3 VL V+ S2 D2 IN2；±5～±20 V；VIH 2.4 V；r_on 25 Ω typ / 35 Ω max；VL ≤ V+ + 0.3 V）。導通電阻對 R15 15 k、R16 10 k、C4 4.7 n 的影響 < 0.3%。
  - 撥桿共點接 VL（+5 V，U9 78L05）。每條模式線 10 k 下拉到 LGND（燈和電阻不能當下拉：熄燈時線會浮在 LED 壓降附近，正是 Roman 遇到的問題），另以 1.5 k 推一顆模式燈（約 2 mA）。
  - 分配：U5 / U6 / U7 / U8 = 通道 A / B / C / D；每顆的開關 1 = 增益、2 = 分流、3 = LOPASS，開關 4 空接。
- 替代方案（不建議）：3PDT 撥桿直接切。缺點是節點 B（MΩ 阻抗）要拉線到面板，容易拾取雜訊；燈還要第 4 極。

## 6. 面板與機構

**2026-11-29 面板模擬圖 rev 2（待審）**：`tools/gen_panel.py` → `panel/292_review.png`。比對過三個版本後，使用者選定**照 292C Classic Reissue**（[buchla.com/product/292](https://buchla.com/product/292/)，與 1977 原機同配置）縮到 16 HP。其他版本僅供參考：1970 原始 292（[fluxmonkey](https://fluxmonkey.com/historicBuchla/292-lopassgate.htm)）每通道 2 個上下疊的輸出、無 ALL、兩段 frequency / amplitude 撥桿、無燈、CV 與旋鈕同高；Tiptop 292t 是 1970 排法（CV 與旋鈕同高、min / max、無箭頭）加 292C 的三模式、燈與 ALL，每通道 1 個輸出。

- 輸出兩排錯開（同復刻版）：上排 y 16.5 在通道線左 3.6 mm，下排 y 29.5 在右 3.6 mm，ALL 在下排最左（x 8.0）。PJ398 背面本體要錯開 ≥ 12.5 mm，所以兩排距 13 mm，比原機寬。通道線向上穿過分隔線，箭頭停在下排插孔下方。
- 控制區因此壓縮到 y 36.5–94：旋鈕 44.5 / 58.3 / 72.1 / 85.9，CV 插孔 43.5 / 57.5 / 74.5 / 88.5（上下相鄰的插孔 PCB 焊盤要 ≥ 0.5 mm，所以間距 ≥ 14 mm）；MODE 撥桿 y 99、輸入 y 110.8（2026-11-30 為 PCB 調整：插孔焊盤離板緣 ≥ 0.4 mm，同 206）（B、C 之間留給 CONTROL VOLTAGE INPUTS），字母 A–D 在水平線上方；zero / max 放在旋鈕 D 兩側。
- 不做：CONTROL SOURCE（遙控已移除，右上留白）、面板固定螺絲；CV 用 3.5 mm 插孔（原機香蕉插孔）。
- 背面本體最小間距 0.50 mm（OUT A1–A2），插孔 PCB 焊盤最小 0.56 mm（ALL–CV A），正面最小 1.10 mm（SW D–旋鈕 D），皆在板高 10.0–118.8 內。
- **第 2 個輸出（使用者 2026-11-29 選定獨立 1 k）**：每通道用原圖 R28 那一路（R28/58/88/118，100 Ω → 1 k，1206）接 J15–J18（OUT A–D 2）。兩個插孔各自串 1 k，一路短路或接長線不影響另一路。網表與電路圖已更新（§9）。


- **16 HP**（同 Tiptop 292t）。
- 依系列慣例：復刻原機比例與文字、不放 Buchla 商標。
- **PCB 面板**（2026-12-04）：`tools/gen_panel_pcb.py` 由 `panel/292_panel_ink.json`（`gen_panel.py` 匯出）產生 `kicad/292-panel.kicad_pcb`（rev 0.1，自己的 `.kicad_pro`），`tools/check_panel_pcb.py` 驗證（ALL PASS），兩者都用 KiCad 內附 python3。發包檔 `fab/292-panel_jlcpcb.zip`（`gen_fab.py panel`）。
  - **系列風格「樂譜」**（[`series/PANEL_STYLE.md`](../../series/PANEL_STYLE.md)）：1.6 mm FR4、黑色防焊、沉金、白色絲印。
  - 白色絲印：`gen_panel.py` 的所有文字、分隔線、通道線、CV 線、箭頭，位置不變。
  - 正面圖案（不接網路的鋪銅 + 防焊開窗）：主題「捏細再放開」（2026-12-04 使用者選定，與 258 並排比較過；另外 4 個提案：B 敲擊後衰減 `ping`、C 低通曲線 `bode`、D 燈光 `glow`、E 極簡 `quiet`，用 `gen_panel_pcb.py theme=… out=…` 產生試作板，`check_panel_pcb.py <板檔>` 檢查）——五線譜從 CONTROL VOLTAGE 旁開始，在約 0.42 處收成一個腰，再放開成衰減的波紋；4 顆 OFFSET 旋鈕各有金環、24 條放射線（指向相鄰旋鈕的省略）與漣漪暗紋；音符、金塵；17 個插孔下各有金環（螺帽壓在上面，正面銅經插孔外殼接地）。
  - 開孔（Edge.Cuts）：17 個插孔 6.2 mm、4 個電位器 7.2 mm、4 個撥桿 5.0 mm、8 顆模式燈導光柱 3.1 mm（2026-12-10 起，原 3.2 mm 給 3 mm LED）、電源燈導光柱 2.0 mm、4 個機架長孔 5.6 × 3.2 mm。`check_panel_pcb` 也比對控制板（`292-control.kicad_pcb`，卡片版）：每個孔下都有對應的零件（插孔由 S/T 焊盤推算螺紋中心、電位器取兩個固定腳中點、撥桿取腳 2、燈取兩腳中點），誤差 < 0.05 mm。
  - 背面：導軌之間一整片不接網路的實心銅（離每個孔 ≥ 0.5 mm），擋模式燈的光；下緣印 `292 QUAD LOPASS GATE PANEL rev 0.1`、`FR4 1.6 mm, black mask, ENIG`，不印商標。
  - 沒有零件、沒有走線。效果圖：`panel/292_panel_pcb_front.png`、`292_panel_pcb_back.png`（KiCad 把沉金畫成鮮黃色）。
- **電源燈**（2026-12-04 使用者決定，系列統一）：258、281、292 放在面板同一個位置 **(77.5, 109.25)**，右緣、底部導軌上方，三片都不壓字。主板正面一顆白色 0805 LED（D145）在 Ø2 導光柱下方，R162 10 k 從 V+ 供電、回 LGND，約 0.9 mA（`check_292` 檢查）。D145 在正面，JLCPCB 只貼背面，所以手焊。導光柱長度約 11 mm（板距 10 mm + 面板 1.6 mm − LED 高），料號同 281（待補）。
- 插孔、撥桿、旋鈕沿用 206 用過的零件系列（WQP518MA、Dailywell 2M…）。撥桿要 **2MS3**（SPDT ON-OFF-ON），2MS1 是 ON-NONE-ON，會少掉 COMBO（G-09）。

## 7. Vactrol 與待查證

### 7.1 Vactrol

每聲道 1 顆雙 LDR（一顆 LED 照兩顆光敏電阻），4 顆要配對。

| 選項 | 現況（2026-11 查） | 評估 |
|---|---|---|
| Excelitas / PerkinElmer **VTL5C3/2** | 約 2015 年停產（[Holmes](https://richardsholmes.com/topics/synth/vactrol-information/)、[Farnell](https://no.farnell.com/en-NO/excelitas-tech/vtl5c2/optocoupler-single-channel/dp/1652518)）；只剩 NOS（如 [Reverb](https://reverb.com/item/60668553-8x-perkin-elmer-excelitas-vactrol-vtl5c3-2-nos-for-lpg-qmmg-buchla-music-easel-292-etc)） | 原廠規格，貴，真偽要自行判斷 |
| **Xvive VTL5C3/2**（復刻） | 量產中，約 €10／顆（[Banzai](https://www.banzaimusic.com/xvive/?sort=price)），Thonk、SynthCube 有賣 | **建議**。規格（PerkinElmer 原廠 [PerkinElmer VTL5C2/2, 5C3/2 資料表](https://www.farnell.com/datasheets/232545.pdf)，Xvive 復刻照抄）：1 mA 時 55 kΩ typ、40 mA 約 2 kΩ、10 秒後暗阻 ≥10 MΩ、上升到 63% 3 ms、降到 100 kΩ ≤50 ms；LED 1.65 V typ / 2.0 V max @20 mA、上限 40 mA、反向崩潰 3.0 V；腳 1 = LED−（本體有陰極標記）、腳 2 = LED+，與 KiCad `VTL5Cx2` 一致；本體長 9.1–9.9 mm、LDR 腳徑 0.51 mm。（舊版寫「0.5 mA 時約 6 kΩ」是錯的，G-08。）有人指出 Xvive 各型號共用同一張時間曲線，時間數據不可全信 |
| 2 × VTL5C3（單 LDR） | Xvive / Coolaudio 有 | 可用（Thomas White 版即如此，兩顆 LED 串聯），配對工作加倍；LED 串聯多 1.9 V 壓降，±12V 下全開電流變小 |
| VTL5C4 | 有 | **不可用**：暗阻只有 2 MΩ、衰減 1.5 s |
| Advanced Photonix NSL-32SR3 | DigiKey 有現貨 | 不建議：衰減約 10 ms，太快，沒有 LPG 的尾巴 |
| 自製 LED + GL5537 等 | 便宜 | 不建議：社群實測一致性差、衰減太快、GL55 料源不明 |
| Tiptop／Buchla 自製 vactrol | 只裝在 292t 上，不零售 | 買不到 |
| 淘寶 CXD「XL-VTL5C3/2」（國產仿製） | 2026-12-04 查：深圳新雷时代实体店 [商品 558172349778](https://item.taobao.com/item.htm?id=558172349778) ¥20／顆；诚鑫达科技实体店「CXD5C3 … 3/2」¥12 | 沒有原廠 Xvive。外形圖：本體 12.4 mm、截面 7.5 × 10.5 mm、腳徑 0.5 mm（0.9 mm 孔可用）；無特性曲線。¥2 的「VTL5C DIP-4」不是 VTL5C 封裝，不要買。若要試，買 8–10 顆挑 4 顆，並另買幾顆 Xvive 比對衰減尾巴 |

**定案（使用者 2026-12-10）**：用淘寶 CXD **XL-VTL5C3/2**（深圳新雷时代实体店，商品 558172349778）。網表 MPN、VC1 的 3D 模型（`gen_vtl_step.py`，照賣家尺寸圖）都依這顆。沒有特性曲線，所以打樣後照下面的配對方法量 0.5 / 1 / 15 mA 阻值與熄燈後的回升時間，和本節 Xvive／PerkinElmer 數字比對；差太多再換 Xvive。

- 光敏電阻含鎘：RoHS 對專業音訊光耦的豁免（Annex III 第 40 項）2013 年底到期，**含鎘 vactrol 不能在 EU 以 RoHS 合規產品販售**（Tiptop 因此另出無 vactrol 的 292t RHS）。本案是自用／開源硬體，不受影響，但 README 要註明。
- **配對**：建議買 6–8 顆挑 4 顆，用 IC 座或單排圓孔座裝（0.9 mm 孔可插，G-01），壞的或漂的可以換。量法：LED 串電阻定電流，量兩顆 LDR 在 0.5 / 1 / 15 mA 的阻值（LED 會熱漂，取剛通電的值，Roman 的方法），再量關燈後回到 100 kΩ 與 1 MΩ 的時間（這段尾巴就是 Buchla 的「bongo」聲，四通道之間聽得出差異）。同一顆的兩個 LDR 也要相近（決定 Sallen-Key 的 Q）。
- 量測治具可以做成小板（`tools/` 另寫），等使用者決定是否需要。

### 7.2 其他待查證

1. ~~類比開關料號與邏輯電位~~：DG412，已核對資料表（§5.2）。
2. ~~原機 R28 100 Ω 那一路接到面板還是 P12~~：本案改 1 k 接面板第 2 個輸出（§6）。
3. ~~原機面板照片~~：已比對 1970 原始、292C 復刻、Tiptop 292t 三版（§6）。

## 8. 決定紀錄（2026-11-29，使用者核准建議方案）

1. 依據版本：**292C**。
2. 模式切換：**撥桿 + 類比開關**（DG412 × 4）。
3. 另一版原圖的零件：2 × 100 pF **採用**；220 p / 30 k / 180 k **不採用**。
4. GATE 模式餘裕：**維持 TL074H**（輸入上限約 ±5.25 V，照原拓樸）。
5. 全開膝點：RV8 可調 7.4–11.8 V；校正預設 **8 V**（Eurorack 包絡），網表不受影響。
6. Vactrol：**Xvive VTL5C3/2**。
7. 面板 **16 HP**。

### 8.1 仍待決定（不影響網表）

- 模式燈顏色（型式已定：0805 貼片在控制板正面，上面是 3 mm 導光柱 LEP3.0、柱長 7 mm，面板孔 Ø3.1；2026-12-10）、面板旋鈕料號（RV1 系列）、撥桿 ON-OFF-ON 的確切 Dailywell 型號。
- 原機面板照片（§6）。

## 9. KiCad 電路圖 rev 0.1（2026-11-29）

- `tools/gen_kicad.py` 由 `docs/netlist.csv` 產生 `kicad/292.kicad_sch`（A1 一頁），**會覆蓋**；手改電路圖後不可再跑。`tools/check_kicad.py` 用 kicad-cli 匯出網表並跑 ERC：ERC 0 訊息（全部嚴重度）、235 個位號、609 個接腳逐腳相符（2026-12-04 G-03 後）、9 個空接腳、每個網名與網表相同、數值 / 封裝 / Spec / MPN / Origin 欄位相同，全部通過。PDF：`kicad/292_schematic.pdf`。
- 畫法：每個接腳拉一小段線接**網路標籤**（名稱 = 網表網名），地與電源用電源符號。這樣電路圖不可能和網表不一致；代價是電路要看標籤追，不像 206 全部連線。版面：四個通道 2 × 2，每通道三列（CV / LED 驅動、音訊、模式），下方是 DG412、op-amp 電源與空段、ALL 加法器、電源。
- 地：AGND = GNDA 符號、LGND = GNDD 符號（B2920C 的 N）、PGND = GND 符號；三者只經 0R（R148、R149）接在一起。V+、V−、VL 用標籤。
- 符號：全部用 KiCad 10 內建庫。vactrol 用 `Isolator:VTL5Cx2`（1 = LED−、2 = LED+、3/5 = 兩顆 LDR 外端、4 = 中點，正好是 292C 的節點 A），網表已改為這個腳號；DG412 用 `Analog_Switch:DG412xY`；78L05 用 `L78L05_SOT89`（1 OUT、2 GND、3 IN）。
- 封裝（**layout 前要對實物**）：

| 零件 | 封裝 | 待確認 |
|---|---|---|
| VC1–VC4 | `292:PerkinElmer_VTL5Cx2_Drill0.9`（KiCad 原廠封裝複製，孔 0.55 → 0.9、焊盤 1.6；平躺軸向，LED 端與 LDR 端相距 15 mm；G-01） | 實物腳距（仿製品本體 12.4 mm，原廠 9.1–9.9 mm）。極性已對資料表：腳 1 = LED−（方形焊盤，對本體陰極標記）、腳 2 = LED+（G-08） |
| RV1/31/61/91 | `292:Potentiometer_Alpha_RD901F-40_Single_Vertical_MP`（KiCad Alpha 9 mm 直立，兩個固定腳改名 MP 接 AGND） | 旋鈕料號 |
| RV8/38/68/98 | `Potentiometer_SMD:Potentiometer_Bourns_3314J_Vertical`（Bourns 3314J-1-203E） | — |
| SW1–SW4 | `292:SW_Toggle_Dailywell_2MS1_SPDT`（沿用 206；2M 系列 2MS1／2MS3 同本體與腳位） | — 型號 **Dailywell 2MS3T1B1M2QES**（ON-OFF-ON、PCB 腳；G-09）。收到料先量一次撥桿往上時共點接哪一腳 |
| C3/33/63/93 | `C_Rect_L7.2mm_W5.5mm_P5.00mm`（WIMA MKS2 1 µF 63 V，本體寬 5.0 mm；G-02） | — |
| 模式燈 | `292:LED_0805_LightPipe_LEP3.0`（0805 貼片燈＋3 mm 導光柱，2026-12-10 使用者決定） | 顏色（§6） |
| C4/C5/C6 | 1206 C0G 50 V ±5%（決定音色；有貨就 ±1%；KEMET C1206C472J5GACTU／C911／C221，G-09） | LCSC 有無 1206 910 pF 待查，沒有就另購手焊 |
| 其餘 | 電阻電容 0603（2026-12-04 由 0805 改，JLCPCB 貼片；1206 的 R11 等 15 顆電阻與 C4/C5/C6、F7 10 µF 不變）／SOIC-14／SOIC-16／SOT-89／SOD-123 | — |

## 10. 設計審查（2026-11-30，Gemini 4 Neon 獨立審查，Claude 核實）

審查資料：網表、電路圖、本規格、`reference/` 全部原圖。Gemini 逐顆核對 B2920C，CV 驅動器、音訊路徑、ALL 加法器的值與接法與原圖一致；§5 的偏離都判為有理由。核實後處理如下（使用者 2026-11-30 核准修正與小改動）：

| # | 問題 | 處理 |
|---|---|---|
| F1 | **錯誤**：OFFSET 旋鈕 RV1/31/61/91 接成 1 = V+、3 = AGND，順時針反而關門，與面板「左 zero、右 max」相反 | **已改**：1 = AGND、3 = V+（Alpha 腳 3 = 順時針端）。`check_292` 加檢查 |
| F3 | 斷電時 VL 可能高於 V+；DG412 VL 腳沒有去耦 | **已加** D144 B5819W（VL→V+）、C162–C165 100 nF |
| F4a | SC 節點在非 LOPASS 時浮接 | **已加** SC→AGND（R151/153/155/157），2026-12-04 由 4.7 M 改 10 M（G-05） |
| F5 | 10 Ω 在 −12 V 79 mA 掉 0.8 V；打擊時拉低電源 | **已改** 2.2 Ω、22 µF（同 5×5.4 封裝；壓降 1.14 → 0.52 V）。`check_292` 加檢查（< 0.6 V） |
| F6 | 音訊輸入沒有限流 | **已加** R150/152/154/156，2026-12-04 由 1 k 改 2.2 k（G-12） |
| F10 | R11 用 0805 偏緊 | **已改** 1206 |
| F14 | §3 圖把 R3、C1 寫成並聯 | **已改**（網表本來就是串聯） |
| F7 | LED 驅動與音訊 op-amp 同一顆 TL074H，V− 去耦接 AGND，LED 電流突波經 AGND 回流 | **已加**（使用者 2026-12-03 選折衷）：每顆 TL074H 一顆 10 µF V−→LGND（C166–C169，1206 X5R/X7R 25 V），V− 端靠 V− 腳、LGND 端靠該通道稽納 D1。估計原本的突波只有約 0.1–0.3 mV、微秒級（strike 時）；沒有採用根本解（四個 IC9 集中一顆 IC），因為 DRV 與加法點要跨板走線。`check_292`、`check_pcb` 加檢查 |
| F4b | LOPASS 全暗時 IC8 經 DG412（25 Ω，原機 LF13331 約 200 Ω）推約 210 pF | **已加**（2026-12-04，§10.1 G-03）：C4 串 150 Ω（R158–R161） |
| F2 | ON-OFF-ON 撥桿型號（Gemini 指 Dailywell 2MS3） | 方向已由 `check_pcb` 驗證；**型號定為 2MS3T1B1M2QES**（2026-12-04，G-09：2MS1 是 ON-NONE-ON，會少掉 COMBO） |
| F8 | Gemini 指 VTL5C3/2 資料表 1 mA 時 55 kΩ，與 §4.2 / §7.1 的「0.5 mA 時 6 kΩ」不符；建議 vactrol 用 IC 座 | **已查證**（2026-12-04，PerkinElmer 資料表）：1 mA 55 kΩ 正確，6 kΩ 是錯的；§4.1、§4.2、§7.1 已改，配對建議用 IC 座（G-08） |
| F9、F11–F13 | TL074H 輸入型式與雜訊（2026-12-04 已查 TI SLOS080W，§5 Op-amp 列，G-07）；稽納膝點在低電流較軟（校正以 8 V CV 全開為準，不以 TP 讀 −3.9 V）；DG412 料號定為 Vishay DG412DY-T1-E3（G-09）；ALL 多路大訊號會削波 | 文件事項 |


### 10.1 第二次審查（2026-12-04，Gemini 4 Neon，對照 1970 年代原圖；報告 [`reviews/2026-12-04_gemini_circuit.md`](reviews/2026-12-04_gemini_circuit.md)）

| # | 問題 | 處理 |
|---|---|---|
| G-01 | vactrol 孔 0.55 mm 太緊（腳 0.5 mm，用 IC 座更緊） | **已改**：本地封裝孔 0.9、焊盤 1.6 |
| G-02 | WIMA MKS2 1 µF 63 V 本體寬 5.0 mm，封裝只有 4.5 | **已改**：封裝 W5.5 |
| G-03 | = F4b，IC8 經 DG412 直接推 C4 | **已加** 150 Ω（R158–R161），C4 → C4S → 150 Ω → SC。`check_292`：LOPASS 峰值 3k–100k +1.1–1.4 dB、1k +0.7 dB，加檢查 |
| G-04 | F7 10 µF 改 2.2–4.7 µF 50 V | **不採用**：開機突波由 2.2 Ω 決定，不是電容值 |
| G-05 | R151 等 4.7 MΩ 改 10 MΩ（COMBO 暗時低頻） | **已改** 10 MΩ（使用者 2026-12-04） |
| G-06 | R2 等 120 k 改 110 k（V+ 經二極體與 2.2 Ω 少 0.4 V） | **已改** 110 k（使用者 2026-12-04）；`check_292` 改用最差 V+ 11.0 V 檢查 |
| G-12 | R150 等 1 k 改 2.2 k（輸入保護餘裕） | **已改** 2.2 k（使用者 2026-12-04） |
| G-07 | TL074H 規格（FET 輸入、37 nV/√Hz、輸出擺幅、短路 26 mA） | **已改**（使用者 2026-12-04）：查 TI SLOS080W 後更新 §4.1、§4.2、§5 與網表說明；`check_292` LED 壓降改 1.65 V（全開 15.0 mA，Vf 2.0 V 時 13.9 mA）、GATE 削波 ±5.65 V。Gemini 的「16 mA 時輸出 −10.8 V」資料表沒有，留待打樣量 |
| G-08 | VTL5C3/2 規格（= F8） | **已改**（使用者 2026-12-04）：查 PerkinElmer 原廠資料表，§4.1、§4.2、§7.1 改正；腳 1 = LED−、腳 2 = LED+ 與 KiCad 一致；配對改量 0.5／1／15 mA 與回到 100 kΩ／1 MΩ 的時間，用 IC 座 |
| G-09 | 料號 | **已改**（使用者 2026-12-04）：撥桿 Dailywell 2MS3T1B1M2QES；DG412 → Vishay DG412DY-T1-E3（LCSC C553989）；78L05 → ST L78L05ABUTR（SOT-89 1 OUT、2 GND、3 IN，已對 ST 資料表；JLCPCB C42738，擴充庫）；C4/C5/C6 ±2% → ±5%（KEMET C1206C…J5GACTU）。22 µF 電解與模式燈料號仍空白（燈色未定，§6） |
| G-10、G-11、G-13、G-14 | R9/RV8 順序未記錄、LGND 經 C162–C165 耦合、D143 漏電、§5.1 筆誤 | 文件事項；§5.1 已改 |

## 11. PCB rev 0.1（2026-12-02 佈線完成，2026-12-03 絲印定稿，2026-12-04 改 0603 重佈）

一片 2 層 1.6 mm 板 `kicad/292.kicad_pcb`，80.00 × 108.80 mm（面板座標 x 0.45–80.45、y 10.0–118.8，四角 R 1 mm）。由 `tools/gen_pcb.py` 產生（擺放、佈線、鋪銅、補地、專案規則，最後自動跑 `tools/gen_silk.py`），`tools/check_pcb.py` 驗證；三者都用 KiCad 內附 python3。面板座標 (x, y) = KiCad (x+50, y+30)。

```
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
$PY 292/tools/gen_pcb.py            # 完整重做約 1 小時；手改過的板會拒絕覆蓋
$PY 292/tools/gen_silk.py           # 只重排絲印，約 1 分鐘
$PY 292/tools/gen_pcb.py --fields-only   # 只更新零件欄位（Spec、MPN），擺放與走線不動
$PY 292/tools/gen_pcb.py place=OLD tracks=OLD   # 加零件：舊板擺放與走線全留，只放新零件並就近補線
$PY 292/tools/check_pcb.py
```

- **正面（朝面板，38 個）**：17 個插孔、4 個 OFFSET 電位器、4 個模式撥桿、8 顆模式燈、電源燈 D145（白色 0805，在系列固定的面板位置 (77.5, 109.25) 的 2 mm 導光柱下方），都由 `gen_panel.py` 的座標放置（`check_pcb` 逐顆比對到 0.02 mm）；4 顆 vactrol 也在正面，躺在板子與面板之間的空位（本體不碰面板零件的 courtyard）。
- **背面（199 個）**：其餘全部（含電源燈限流 R162 10 kΩ），含 5 個穿孔件（電源座 J14、4 顆 WIMA 1 µF）。
  - 電源入口固定在左下角（不參與最佳化）：J14 橫放在 (16.6, 105.2)，旁邊是串聯蕭特基 D142／D143（B5819W）、2.2 Ω R146／R147、22 µF C142／C143 與兩顆 0R 地線連接（R148 AGND–PGND、R149 LGND–PGND）。
  - 其他背面零件先依功能給目標位置，再用模擬退火最佳化：成本 = 各網路半周長（地網路走鋪銅，不計）+ 每顆去耦電容到 IC 電源腳的距離；限制 = courtyard 不重疊、離穿孔焊盤 ≥ 0.45 mm（貼片焊盤因此 ≥ 0.5 mm）、背面零件之間留 0.5 mm 走線通道（`gap=`，沒有這條通道佈不通）。使用者選擇保留自動擺放，不改成照訊號流手排。
- **佈線**：`tools/route.cpp`（同 206 的自寫協商式佈線器，gen_pcb 執行時用 clang++ 編譯），預設 `seed=8`（0603 版只有 seed 8 能全部通過；5、6、7 都留下交叉或 AGND 碎塊）、`ITER=200`。佈完鋪銅、打地過孔（新孔離既有過孔 ≥ 0.9 mm），鋪銅接不到的 AGND 碎塊再由佈線器補真正的 AGND 走線（局部拆線重佈，全部網路無衝突才保留）。最後一步用 kicad-cli 跑 DRC 清理：多餘的短線刪掉；走線交叉、間距不足、短路處把附近網路拆掉重佈，DRC 變少才保留；同網路兩個過孔太近就合併成一個。同一組 seed / gap 重跑會得到同樣的板子；`tracks=` 可沿用舊板走線略過第一次佈線。
- **地**：AGND 兩面整片鋪銅；PGND 只在電源入口（x 0.9–22.9、y 97.5–118.4，兩面）；LGND（燈與 LED 驅動的回流）走線。三者只經 R148、R149 相連（`check_pcb` 檢查）。
- **規則**照 206：間距 ≥ 0.2 mm、走線 0.25 mm、電源網路（±12V、濾波後、V+、V−、PGND、LGND）0.6 mm、過孔 0.6 / 0.3 mm、銅到板邊 ≥ 0.5 mm、孔間距 ≥ 0.25 mm。規則寫在 `292.kicad_pro`，KiCad 與 kicad-cli 用同一組數字。
- **插孔封裝**：`292:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_TightCourtyard`。KiCad 原廠封裝的 courtyard 是整個外框，相鄰插孔會重疊（10 項 DRC）；本地版改成 T 形（本體外擴 0.5 mm，加上 sleeve 腳外擴 0.07 mm），焊盤與孔不變（2026-12-02）。
- **絲印**（`tools/gen_silk.py`，只動絲印文字，不動擺放與走線）：
  - 每個位號放在自己零件那一面、零件旁邊，**不壓在任何零件本體上**（使用者要求）；也不壓焊盤、封裝絲印與其他文字，盡量避開過孔。字高 0.8 mm、字寬 0.6 mm、線寬 0.12 mm。
  - 排法：先列出每個位號所有可放的位置，空位最少的先放；放不下時把一兩個鄰居的位號移到它們的其他位置（必要時鄰居再推一個）；最後再一輪把離零件遠的位號拉近，只在整體距離變短時才接受。
  - 位號離零件最遠 4.5 mm（`lim=`，2026-12-04 由 3.5 放寬；3.5 時 R161、C165 放不下）。
  - 結果：235 個位號全部顯示（2026-12-04；加電源燈後 237 個，`check_pcb` 通過）；離零件超過 2 mm 的 10 個（C160 4.4 mm，其餘 2.4–3.4 mm）。
  - 另外印：J14 的「-12V RED STRIPE」與「+12V」、10 個測試點的網名、4 顆微調的「TRIM A–D」；標題「292 QUAD LOPASS GATE  rev 0.1」在背面，「2026-12  recreation of the Buchla 292C / (c) 2026 Wayne Chen  CERN-OHL-S-2.0」在正面（背面沒有空位）。
- **結果**（`check_pcb.py` ALL PASS，2026-12-04）：DRC 0（全部嚴重度）、未連線 0、與電路圖逐腳一致；面板零件位置、撥桿／插孔／燈的方向、vactrol 本體、背面貼片離穿孔焊盤 ≥ 0.5 mm、鋪銅只有 AGND／PGND、地線只經兩顆 0R 相連、位號不壓零件且沒有隱藏、標題與 −12V 標示都在。237 個零件、走線 4.19 m（正面 1.25 m、背面 2.94 m）、339 個過孔。2026-12-05 加電源燈 D145／R162：用 `place=`／`tracks=` 沿用原板，其他 235 個零件位置不變、走線沿用原板，只就近補三條線（R162 V+、D145 兩腳），再跑一次 DRC 清理。去耦：100 nF 離電源腳最遠 6.0 mm，F7 10 µF 離 V− 腳最遠 15.4 mm（上限 20 mm，使用者 2026-12-04 放寬）。
- **圖**：擺放 [合成](pcb/292_placement.png)（2026-12-01 舊版，0805）、[KiCad 正面](pcb/292_placement_kicad_F.png)、[背面](pcb/292_placement_kicad_B.png)；走線 [全部](pcb/292_route_all.png)、[正面](pcb/292_route_front.png)、[背面](pcb/292_route_back.png)；絲印 [正面](pcb/292_silk_front.png)、[背面](pcb/292_silk_back.png)（背面圖是鏡像，從背面看）。
- **發包檔**（2026-12-04）：`tools/gen_fab.py` → `fab/292_jlcpcb.zip`（Gerber + 鑽孔）；`tools/gen_jlc_smt.py`（KiCad 內附 python3）→ `fab/292_bom.csv`、`292_cpl.csv`（背面 176 個位置、32 種料號）與 `292_handfit.csv`（C1 等 2 nF ×4、C5 等 910 pF ×4，JLCPCB 無貨；正面電源燈 D145）。下單選項與旋轉修正見 [`fab/README_訂單說明.md`](../fab/README_訂單說明.md)。
- **還沒做**：3D 檢查與深度估計、實體打樣。下單前仍待處理：22 µF 電解與模式燈的料號；1206 910 pF C0G 的 LCSC 料源；§9 封裝表中標「待確認」的零件（vactrol 實物腳距、旋鈕等）；打樣時量 LED 全開電流（G-07）。
