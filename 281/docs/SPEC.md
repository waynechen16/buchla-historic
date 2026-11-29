# 281 四組函數產生器 規格

狀態：**rev 0.3，網表、模擬驗證與 KiCad 電路圖完成，待審查**（2026-11-29）。§8 的六項決定已於 2026-11-29 由使用者全部採用建議。網表 `docs/netlist.csv` 由 `tools/gen_netlist.py` 產生（343 個零件：238 個原圖、105 個新增），`tools/check_281.py` 全部通過。電路圖見 §9；尚未畫 PCB。

規格沿用系列慣例：Eurorack 3U、3.5 mm、只用 ±12V、原電路拓樸加現代 SMT 零件，每個偏離原圖之處都記在 §5。

```bash
python3 -I 281/tools/gen_netlist.py && python3 -I 281/tools/check_281.py
```

`check_281.py` 用 KiCad 內附的 libngspice（ctypes）做暫態模擬，約 40 秒。電晶體、二極體用 SPICE 元件模型；IC 用行為模型：op-amp 為單極點、輸出距電源軌 0.12V 飽和；OTA = Iabc·tanh(Vd/2VT)；CMOS 以 VL/2 為門檻，含箝位二極體。

## 1. 原始資料

| 檔案（`reference/`，不進 git） | 內容 |
|---|---|
| `Buchla_2810_1_200.jpg` | Buchla & Associates 手繪原圖 **B2810A**，標題「Quad Function Generator Model 281A」，revised 10/16/78，200 dpi，取自 [Magnus Danielson 收集頁](https://rubidium.se/~magnus/synths/companies/buchla/)。**本案的電路依據**。圖上註明「1/2 circuit shown」：一張圖畫兩個聲道（top / bottom section），原機用兩片相同的板組成四聲道 |
| `Buchla_281_Final_Mods.pdf` | 同一張 B2810A 的較清晰掃描，加上 Dave Brown 2024 年的紅字修改（[modularsynthesis.com 281 頁](https://modularsynthesis.com/roman/buchla281/281_qfg.htm)）。面板 quadrature 開關畫成 local / quadrature / remote 三段，與 Magnus 版不同，應為另一版面板圖 |

其他參考（只讀網頁，未存檔）：

| 來源 | 用途 |
|---|---|
| [modularsynthesis.com 281 組裝頁](https://modularsynthesis.com/roman/buchla281/281_qfg.htm) | 實作問題與修改（見 §2）；實測：最高循環約 160 Hz，Pulse Out +15V、半高寬約 150 µs；0.001–10 s 的校正方法 |
| [Tiptop/Buchla 281t 說明書](https://analoguehaven.com/tiptop-audio/281t/manual.pdf) | 官方 Eurorack 版：28 HP，+12V 160 mA／−12V 55 mA，Attack/Decay 0.001–10 s，輸出固定 10V，另加 Cycle gate 插孔與手動 Trigger 鍵。電路未公開 |
| [Toppobrillo 281 DIY](https://modulargrid.net/e/toppobrillo-281-dual-function-generator-black-panel)、[Electro-music 討論串](https://electro-music.org/forum/post-202729.html)、[另一串](https://electro-music.org/forum/post-315071.html) | 復刻板的已知問題：CD4016 改 4066 後 CV 才通；某些電壓下不循環；LM317L 從 +12V 壓差不足 |
| [Electric Druid OTA 比較](https://electricdruid.net/comparing-otas/) | CA3080 的替代品 |

## 2. 資料差異與結論

| # | 差異 | 本案採用 |
|---|---|---|
| 1 | R69：Toppobrillo BOM 寫 20k（邏輯約 12.5V），原圖 49.9k 1%（10.0V） | 邏輯電壓 10.0V，改由基準 IC 產生（§5） |
| 2 | R22／R55：Toppobrillo BOM 寫 22k，原圖 ∞（不裝） | 不裝。Attack 頂點 = VL × 48/47 = 10.21V |
| 3 | IC1c 比較器經 D3 直接驅動 CD4001，會讓 quadrature 在峰值前提早翻轉 | 採用 Dave Brown 的修法：D3 到另一聲道 NOR pin 1 之間串 47k（R411、R423） |
| 4 | 長 Decay 時 Pulse Out 從 15V 掉到約 11.5V | 採用 Dave Brown 的修法：IC1 pin 8 → pin 10 加 2M2（R401、R406、R413、R418） |
| 5 | Transient 模式依賴 Buchla 的 15/7.5V 脈衝格式；R101/R104 會讓一個聲道的 Pulse Out 反向鎖住另一聲道 | 採用 Dave Brown「Alternative 3」：拿掉 R101/R104，改用二極體 + 1M ∥ 10nF 交流耦合 |
| 6 | Toppobrillo 版另有 peak/OR 混合器，B2810A 上沒有 | 不做 |
| 7 | 有一台在 Attack 最長時停住，R9 改 910R 後解決 | 不改 R9；10 s 點已校到修整電阻中段（§4） |
| 8 | 原圖右下兩行手寫註記（R23、R105 相關）看不清 | 不影響電路：R23 與 R105 圖上都有值，已照用 |
| 9 | 原圖面板的 trans 接點經二極體接 R102 4.7M ∥ C101 到 +15。標題欄註明「remote control dropped」，此網路疑似遙控的殘留 | 照原圖保留，改接 +12V。模擬中它不影響觸發 |

## 3. 電路說明（每聲道）

```
旋鈕 A ─ R107 ┐                          ┌─ 4066(attack, 控制=L) ──┐
CV A ── R109 ─┤ NA (R9 1k 到地)           │                         ├─ VB ─ Q1 控制管基極
旋鈕 D ─ R111 ┐                          └─ 4066(decay, 控制=G1) ──┘        (R8 到地)
CV D ── R113 ─┤ ND (R10 1k 到地)
                                       Q1 匹配 PNP 對做指數轉換，Q2 JFET 伺服參考電流
                                       控制管集極 ─ R17 ─► OTA Iabc
目標 L (0 / 10V) ─ R21 ─► IC1a (+)；IC1a = 48·L − 47·OUT ─ R19/R18 (1/70) ─► OTA (−)
                    OTA 輸出電流 ─► IC1b 積分器 (C1 0.18µ) ─► OUT
OUT ─► IC1c 比較器（遲滯：0.71V / 9.3V）─ C2 微分 ─ D2 ─► PULSE（Decay 結束）
TRIG ─► 模式開關 ─► R1/R2 ─► IC1d (門檻約 0.67V，從插孔算約 3.4V) ─ R7 ─► T
CD4001：G1 = NOR(L,T)，G2 = NOR(A,T)，L = NOR(G1,G2) = T + L·A
```

- **波形**：IC1a 飽和時 OTA 也飽和，輸出以 Iabc/C1 線性爬升（模擬的形狀係數 0.995）。接近 10.2V 時 IC1a 退出飽和，A 降到 VL/2 以下，L 歸零，開始 Decay。
- **時間**：Iabc = Iref·exp((VBR − VB)/VT)。Iref 由 Q2 + R11 4.7M 伺服，約 1.5 µA。旋鈕愈大，基極電壓愈高，電流愈小，時間愈長。CV 經 49.9k 進入，每 +1V 時間約 ×2.0。
- **模式**（每聲道一個三段開關，切的是節點 20）：cycle 時自己的 PULSE 經 D101 回授觸發；trans 時只經交流耦合輸入，單次觸發；sust 時插孔直通，Gate 高的期間停在頂點。
- **Quadrature**（A–B、C–D 兩對）：開關切到 quadrature（Q = 0V）後兩聲道互鎖。上聲道經 D1/R6/R5 吃下聲道的比較器狀態；下聲道經 G4 + R41 吃上聲道的比較器狀態。順序：A 到頂 → B 開始爬升，A 停在頂點；B 到頂 → A 開始 Decay；A 結束 → B 開始 Decay（§4 模擬）。
- **燈號**：Q3 依輸出電壓點亮聲道 LED；quadrature 開啟時亮兩顆串聯的 LED（D411/D412、D423/D424）。

完整接線見 `netlist.csv`，網路名稱以聲道開頭（`A_OUT`、`B_L` …）。

## 4. 計算結果（`check_281.py`，±12V，RV14 校在 54%）

| 旋鈕 | 0 | 0.3 | 0.5 | 0.7 | 0.9 | 1.0 |
|---|---|---|---|---|---|---|
| Attack 或 Decay | 1.15 ms（電流上限） | 9.6 ms | 51 ms | 0.27 s | 2.3 s | **10.0 s**（直接以暫態模擬量得 9.98 s） |

| 項目 | 結果 |
|---|---|
| VREF / VL | 5.008 V / 10.016 V；電源 11.4–12.6V 時 10 s 點變動 < 0.3% |
| 最大 Iabc（旋鈕 0、CV −10V） | 1.62 mA，低於 LM13700 的 2 mA |
| 頂點電壓 | 10.21V |
| CV 靈敏度 | 每 +1V 時間 ×2.03（原圖算得 ×2.1） |
| 修整範圍 | RV14 在 0–100% 時，10 s 點落在 1.5–27 s 之間（JFET Vp −0.5V）或 2.3–41 s 之間（Vp −3V），兩種極端 JFET 都校得到 |
| Pulse Out | 峰值 10.0V（齊納箝位），高於 5V 的時間 0.90 ms，出現在 OUT 降到約 0.7V 時 |
| 觸發 | 5V、10V 會觸發，2.5V 不會（插孔門檻約 3.4V）。transient 模式下 200 ms 的 Gate 不會延長 Attack |
| Sustain | 停在頂點直到 Gate 結束（203.7 ms 時降到 9V 以下，Gate 長 200 ms） |
| Cycle | 旋鈕全小時 471 Hz（原機實測約 160 Hz：本案最短時間較短），旋鈕 0.45 時 16 Hz |
| Quadrature | A 到頂 32.6 → B 起動 32.2；B 到頂 62.1 → A 開始 Decay 62.3；A 結束 92.3 → B 開始 Decay 94.0 ms。關掉 quadrature 時 B 不動 |
| 耗電（粗估，未模擬） | +12V 約 70 mA、−12V 約 30 mA |

模擬沒有涵蓋的部分：溫度漂移（指數轉換沒有溫度補償，同原機）、PCB 漏電、LM13700 偏移、TL074H 在實際負載下的擺幅、上電瞬間的狀態。模擬在上電後 5 ms 內強制重置鎖存器，quadrature 開關也在上電後才切入。C/D 聲道與 A/B 相同，只做了結構檢查。

## 5. Eurorack 改動與優化

### 5.1 電源與基準

| 項目 | 原設計 | 本案 | 理由 |
|---|---|---|---|
| 電源 | ±15V | ±12V，2×5 接頭，B5819W + 10R + 10 µF（同 206） | Eurorack 標準 |
| 基準 | +15V 分壓 + 741 → 10V（R68/R69/IC9/R70/C3） | **LM4040A-5.0** → TL072H(A) 隨耦得 **VREF 5.0V**；TL072H(B) ×2 得 **VL 10.0V**（R70 1k + R429 1k）。兩路輸出各串 100Ω，並由 10 nF 從輸出回授到反相端；C3 1 µF 保留在 VL | +12V 分壓做不出穩定的 10V；Toppobrillo V3 用 LM317L 從 +12V 壓差不足而不循環。VREF 取 5V 讓緩衝器有餘裕、旋鈕耗電減半 |
| 旋鈕、偏壓、門檻 | 直接取 +15V | 取 VREF，電阻按 5/15 縮放（見 §5.4 表） | 時間與電壓成指數關係：直接吃電源軌時，電源偏 1% 時間就差約 25% |
| Iabc 上限 | R12/R45 4.7k（約 3 mA，已超過 CA3080 的 2 mA） | **6.8k**（1.62 mA） | 保護 OTA；最短時間 1.15 ms |
| D4/D7 齊納 | 1N5240（10V） | BZT52C7V5 | 讓 Q2 的 Vds 在 −12V 下回到約 5V |

### 5.2 停產零件

| 原件 | 本案 | 說明 |
|---|---|---|
| CA3080 ×4 | **LM13700** ×2（IC4、IC204，每對聲道一顆） | 線性化二極體不接，緩衝器輸入接 V− |
| AD821 匹配雙電晶體 ×4（原圖箭頭為 PNP） | **PMP5201Y**（Nexperia PNP/PNP 匹配對，兩管隔離，SOT-363） | 同晶片可熱耦合。**接腳順序須對資料表確認**。BCM62B 不可用（兩管基極在內部相連） |
| 2N4340 ×4 | **MMBF4393**（Idss ≥ 5 mA） | 閒置時 Q2 要吸收全部 R12 電流（約 1.65 mA）。Vp −0.5 與 −3V 兩個極端都模擬過 |
| 2N1711 ×4 | MMBT3904 | LED 驅動 |
| 1N457 | BAS416（低漏電） | — |
| CD4016B ×4 | **CD4066B ×2**（IC2、IC202；每顆 4 個開關供兩聲道） | 腳位相容、導通電阻較低 |
| CD4001B ×4 | CD4001B（SOIC-14），每聲道一顆 | — |
| TL064 ×4 | TL074H | 同 206 |
| 741 | TL072H ×1（IC9，全模組共用） | 見 §5.1 |

### 5.3 已採用的決定（2026-11-29）

| # | 決定 | 落實方式 |
|---|---|---|
| 1 | 輸出峰值 10V | VL 10.0V，R22/R55 不裝，頂點 10.21V |
| 2 | Trigger 交流耦合（Dave Brown Alt 3） | 每聲道 BAS416 + 1M + 10 nF（A 聲道為 D404/R402/C401），R101/R104 不裝 |
| 3 | Pulse 加寬到約 1 ms | C2/C5 0.05 → 0.22 µF，R27/R60 22k → 33k，R28/R61 10k → 15k（靜止偏壓仍為 −8.25V）。另加 BAS416 + BZT52C9V1，把 C2 的負向擺動箝在約 −9.7V。若不加箝位，最快檔位下 C2 來不及恢復，不會產生脈衝、不能循環（模擬確認） |
| 4 | 面板 16 HP | 見 §6 |
| 5 | 不加 Cycle 插孔與手動 Trigger 鍵 | — |
| 6 | R8/R40 5.6k → 100k | CD4066 導通電阻對時間的影響降為約 1/20 |

### 5.4 數值變更一覽（原圖 → 本案，C/D 聲道 +200 同改）

| 零件 | 原值 | 本案 | 原因 |
|---|---|---|---|
| R107/R111/R115/R119 | 49.9k | 16.5k | 旋鈕改接 5V VREF |
| R108/R112/R116/R120 | 47k | 15.8k | 同上（旋鈕曲線不變） |
| R13/R46 | 47k | 12.1k | VREF 5V；讓 10 s 點落在修整電阻中段 |
| R14/R47 | 20k 修整 | RV14/RV47 5k 修整 | 範圍約 ×0.3–×6 |
| R4/R38 | 100k（接 +15） | 30.1k（接 VREF） | 觸發比較門檻維持 0.67V |
| R31/R64 | 1M（接 +15） | 215k（接 VREF） | 加了 2M2 後，Decay 結束門檻仍維持 0.71V |
| R29/R62 | 20k | 9.76k | 上門檻維持約 9.3V |
| R12/R45 | 4.7k | 6.8k | Iabc 上限 |
| R8/R40 | 5.6k | 100k | 決定 6 |
| R27/R60、R28/R61 | 22k、10k | 33k、15k | 決定 3 |
| C2/C5 | 0.05 µ | 0.22 µ | 決定 3 |
| R34/R67 | 470 | 2.2k | LED 電流從約 16 mA 降到約 3 mA |
| R103/R303 | 1.5k | 3.3k | 兩顆 LED 串聯接 +12V |
| D4/D7 | 1N5240 | BZT52C7V5 | §5.1 |
| R102/R105、R28/R61 | 接 +15 / −15 | 接 +12 / −12 | — |

### 5.5 新增零件（每聲道）

- 輸出串 470R（R403 等）。
- Pulse：100k 下拉，串 1k 後由 BZT52C10 箝到 10V（避免 +15V 級的脈衝送進 Eurorack）。
- Quadrature：Q 線串 47k（R412、R424），把 12V 開關電位接進 10V 的 CMOS。
- 每顆 IC 加 100 nF 去耦。

### 5.6 時間精度與 layout 要求

| 項目 | 要求 |
|---|---|
| C1/C4 0.18 µF、C2/C5、C101/C102、10 nF | C0G（1206/1210），5% |
| 積分節點 | `*_INT`（OTA 輸出 / C1 / R26）周圍加保護環接 AGND。10 s 時 Iabc 只有 0.18 µA |
| 高阻抗節點 | `*_QG`（R11 4.7M）、`*_TR`（4.7M）、`*_ACC`（1M）：不加阻焊開窗、遠離電源走線，板子清洗乾淨 |
| PMP5201Y | 遠離 LED 驅動與電源零件 |
| 校正 | 每聲道一個 RV14 類修整電阻：Attack 旋鈕最大、CV 0V 時調到 10 s（同 Dave Brown） |

## 6. 面板與機構（16 HP，待原機照片）

- **16 HP**（決定 4）。281 與 206 同為 Buchla 單寬面板，原機寬高比約 0.605，16 HP × 3U 為 0.630，最接近。
- 每聲道：Attack、Decay 旋鈕；Attack CV、Decay CV、Trigger、Pulse、Out 五個插孔；模式三段開關；LED。另有兩個 quadrature 開關與各兩顆 LED。全模組共 20 個插孔、8 個旋鈕、6 個撥桿、8 顆 LED（4 顆聲道燈 D403/D408/D415/D420；quadrature 燈每對兩顆串聯，D411/D412、D423/D424）。
- 密度估算：四欄各約 20 mm，直向約 2 × 20（旋鈕）+ 12（撥桿）+ 3 × 11（插孔兩兩並排）≈ 85 mm，3U 可用約 108 mm。旋鈕須用小型（Ø 約 12 mm）。
- 建議兩片板：面板元件板 + 電路板，以排針對接。
- 模式開關須為 **ON-ON-ON 三段**，料號待定。Quadrature 開關用 ON-ON（同 206 的 Dailywell 2MS1T1B1M2QES）。
- 字樣：照原機文字與線條，不放 Buchla 商標。

## 7. 編號

- A/B 聲道沿用原圖編號（板上 R1–R70、C1–C5、IC1–IC9、Q1–Q6、D1–D7；面板 R101–R121、C101–C102）。旋鈕與修整電阻改為 RV 開頭（RV106/110/114/118、RV14/47）。面板上沒有編號的二極體記為 D101–D104。
- C/D 聲道為原編號 + 200（R201–R267、RV306…、IC201–IC207…）。
- 原圖每段一顆的 CD4016（IC2、IC6）與 CA3080（IC4、IC8），本案改為每對一顆：保留 IC2/IC4（IC202/IC204），IC6/IC8 不用。
- 新增零件從 400 開始（R401+、C401+、D401+），插孔 J1–J21、開關 SW1–SW6，LM4040 為 IC10。

## 8. 待查證

1. PMP5201Y 的 SOT-363 接腳順序（網表用邏輯腳名 B1/E1/C1/B2/E2/C2）。電路圖暫用 Nexperia 雙電晶體常見排列（同 BC857BS：1 E1、2 B1、3 C2、4 E2、5 B2、6 C1，定義在 `tools/kicad_map.py`）；Nexperia 網站擋自動下載，請以型錄確認後再畫 PCB。
2. 模式開關 ON-ON-ON 的料號與尺寸。Dailywell 2M 系列只有 ON-ON；E-Switch 100 系列有 DPDT ON-ON-ON（100DP6…），但各段接點表與腳距尚未取得。電路圖的 SW1/SW2/SW4/SW5 暫不指定封裝（`check_kicad.py` 明確列出這四顆）。
3. TL074H 在 ±11.6V 下帶實際負載的正向擺幅（頂點需要 10.21V；模擬假設距電源軌 0.12V，TI 型錄的典型值為 0.115V，未註明負載）。
4. 原機面板照片（比例、文字、插孔顏色）：**請提供**，如同 206。
5. 上電狀態：模擬在上電時強制重置；實機上電時可能跑一次波形（尤其 quadrature 開著時），須實測。

## 9. 電路圖（rev 0.1）

```bash
python3 -I 281/tools/gen_kicad.py && python3 -I 281/tools/check_kicad.py
```

- `kicad/281.kicad_sch`（A0，單頁）由 `tools/gen_kicad.py` 從 `docs/netlist.csv` 產生，做法同 292：每支腳都是短線加網路標籤（或電源符號、不連接記號），名稱與網表一致，所以圖不會和網表脫節。**重跑會覆蓋電路圖，手改之後就不要再跑。**
- 版面：四個聲道框（A/B 上排、C/D 下排），每框依功能分六列：旋鈕與 CV、指數轉換、OTA 與積分器、循環結束與脈衝、觸發與模式、輸出與燈；每對聲道一個框放 CD4001 栓鎖、CD4066、電源單元與 quadrature；底部是基準電壓、電源與去耦。零件依所接的網路找出，不靠編號；每個零件的每個單元恰好放一次，否則產生器直接報錯。
- 符號、封裝、腳位對照集中在 `tools/kicad_map.py`（網表保留邏輯腳名，例如二極體 A/K、電晶體 B/C/E、JFET D/G/S）。
- `check_kicad.py`：ERC 0 則訊息；匯出的 KiCad 網表與 `netlist.csv` 逐腳相同（902 支連接腳、21 支不連接腳、網路名稱、數值、Spec/MPN/Origin 欄位）；每個封裝存在且有每支腳；1206/1210 規格對應正確；8 顆面板旋鈕外殼（MP）接 AGND。全部通過。
- 封裝：電阻 0805（10R 為 1206）、C0G 10n/50n 1206、180n/220n 1210、BAS416 SOD-323、齊納與 B5819W SOD-123、PMP5201Y SOT-363、MMBF4393/MMBT3904/LM4040 SOT-23、TL074H/CD4001/CD4066 SOIC-14、LM13700 SOIC-16、TL072H SOIC-8、修整電阻 Bourns 3296W（25 圈）、旋鈕 Alpha 9 mm（外殼腳命名 MP）、插孔同 206、quadrature 開關用 206 的 Dailywell 2MS1 封裝與 3D 檔。
- 本版對網表的小改動：面板旋鈕加外殼腳 MP 接 AGND（同 292）；修整電阻規格改為 3296W；C0G 電容的尺寸寫明。`check_281.py` 重跑仍全部通過。

## 10. 下一步

審查電路圖 → 確認 §8.1、§8.2 → PCB → 面板（流程同 206）。
