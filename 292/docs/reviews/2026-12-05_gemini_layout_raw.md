# Gemini 佈線與面板審查原文（2026-12-05）

模型 gemini-4-neon-xhigh（`agy --mode plan`），只讀。送審資料：主板與面板 KiCad 檔、各層圖、零件／網路統計、SPEC、網表、產生與檢查腳本、下單說明（作者名已移除）。核實結果見 [`2026-12-05_gemini_layout.md`](2026-12-05_gemini_layout.md)。

---

Pre-fabrication review of the Buchla 292C Eurorack main board (`292.kicad_pcb`) and faceplate PCB (`292-panel.kicad_pcb`). All coordinates below are in **panel mm** (`KiCad mm - (50, 30)`). Component mechanical dimensions were checked against online datasheets where available (WQP-PJ398SM/WQP518MA, Taiwan Alpha RD901F-40, Dailywell 2MS3T1B1M2QES, PerkinElmer/Xvive VTL5C3/2, Bourns 3314J); where a footprint's internal pad/drill record in the 87k-line `.kicad_pcb` was not opened directly, that is stated explicitly.

---

### Findings

**L-01 — Broken AGND/PGND split at power entry (`R148` bottleneck, `AGND_B` flooding inside `PGND`, `R13` inside `PGND`, `C143`/`TP6` outside `PGND`)**
- **Severity:** must fix before fab
- **Where:** `R148` `(9.35, 110.20)`, `R13` `(20.00, 111.00)`, `C143` `(28.65, 107.30)`, `TP6` `(26.75, 98.85)`, `J14` `(16.58, 105.17)`; nets `AGND`, `PGND`, `+12V`, `/INJ_A`; `PGND` zone `x = 0.9–22.9, y = 97.5–118.4`.
- **What is wrong and evidence:**
  1. `R148` (0R `AGND`–`PGND` star tie) sits deep inside `PGND`. Its `AGND` pad exits `PGND` through a single **0.25 mm wide, 13.74 mm long** `B.Cu` track (`292.kicad_pcb`, KiCad `(58.55,140.2)->(58.55,139.1)->(57.75,138.3)->(57.75,131.8)->(58.25,131.3)->(58.25,127.0)`) to a single 0.3 mm via at `(8.25, 97.0)`. All analog ground return is forced through ~55 squares of 1 oz copper (~27 mOhm) plus one via plus the 0603 jumper.
  2. Because `AGND` (priority 0) spans the entire board underneath `PGND` (priority 1) (`gen_pcb.py`) and `PGND` removes disconnected islands, the pocket cut off by `J14` pins 9/10 (`+12V`) on `B.Cu` is filled by **`AGND_B` right inside the `PGND` box** (`panel x ≈ 4.8–10.8, y ≈ 97.5–110.2`, wrapping directly around raw `+12V` pins 9/10 and `R148`; visible in `main_back_copper.png` and zone polygons at `292.kicad_pcb`).
  3. Ch A's 100k audio input load resistor `R13` (`1=/INJ_A, 2=AGND`) was placed at `(20.00, 111.00)` **inside `PGND`** (`parts.csv`), forcing an `AGND` repair track to cut 2.85 mm inside `PGND_B` out to a via at `(23.45, 112.7)` (`292.kicad_pcb`).
  4. Conversely, `C143` (22 uF `/V-` bulk cap, `1=PGND`) and `TP6` (`PGND`) were pushed **outside `PGND`** (`x = 28.65` and `26.75`, 5.75 mm and 3.85 mm into `AGND`, `parts.csv`).
- **Fix:** Cut the `PGND` rectangle out of the `AGND` zone polygon (or add a copper keepout for `AGND` over `PGND`) so `AGND` can never intrude into `PGND`. Place `R148` straddling the `AGND`/`PGND` boundary (e.g., along `y = 97.5` or `x = 22.9`, using 1206 or wide ≥1.5 mm copper stub + multiple stitching vias on the `AGND` pad, right next to `J14`'s `PGND` pins 3–8). Move `C143` and `TP6` inside `PGND` (near `J14` and `R147`), and move `R13` outside `PGND` next to `J1` (`x >= 24 mm`).

**L-02 — Bulk filter capacitors `C143` and `C142` wired on long dead-end stubs bypassed by the rail feeds**
- **Severity:** must fix before fab
- **Where:** `C143` `(28.65, 107.30)` on `/V-` & `PGND`; `C142` `(15.10, 113.55)` on `/V+` & `PGND`; `R146` `(12.15, 96.75)`, `R147` `(3.90, 97.10)`.
- **What is wrong and evidence:**
  - `/V-` (`292.kicad_pcb`): From `R147` pad 2 (KiCad `(55.45, 127.1)`), `/V-` immediately splits at `(56.05, 126.5)` to feed `U5`/`U1` and splits again at `(66.45, 128.0)` to feed `U2`/`U6`/`U3`/`U4`. `C143` pad 2 hangs off a **30.50 mm dead-end branch + 2 vias** from `(56.05, 126.5)` (`19.48 mm + 1 via` after the second split), and its `PGND` pad returns to `J14` across `AGND` via **21.3 mm of 0.6 mm track + 1 via** (~52 mm total loop, 3 vias).
  - `/V+` (`292.kicad_pcb`): From `R146` pad 2 (KiCad `(63.75, 126.8)`), `/V+` splits at `(64.95, 126.8)` up to the board first, while `C142` pad 1 hangs off a **21.48 mm dead-end stub** down to `(65.15, 145.8)`.
  - With the 2.2 ohm + 22 uF RC entry filter intended to absorb ~15 mA/ch vactrol pulses (`SPEC.md` §10 F5), putting both bulk caps on 21–30 mm side stubs degrades supply filtering and injects pulse return current from `C143` across `AGND`.
- **Fix:** Re-lay the power entry linearly inside `PGND`: `J14` -> `D142`/`D143` -> `R146`/`R147` -> **`C142`/`C143` pads first** (both grounded directly on the `PGND` pour beside `J14` pins 3–8) -> then branch `/V+` and `/V-` out to the board from the capacitor pads.

**L-03 — Alpha `RD901F-40` standard bushing will not protrude through the 1.6 mm panel across the 10.0 mm gap (plus toggle rear gap and pot `MP` slot verification)**
- **Severity:** must fix before fab
- **Where:** `RV1` `(16.40, 42.00)`, `RV31` `(30.80, 55.80)`, `RV61` `(45.20, 69.60)`, `RV91` `(59.60, 83.40)`; `SW1–SW4` `(23.9–67.1, 99.0)`; `SPEC.md`, `fab_order_notes.md`.
- **What is wrong and evidence:**
  1. `WQP518MA` / `WQP-PJ398SM` jacks set PCB-to-panel spacing to **10.0 mm**, placing the front face of the 1.6 mm faceplate at **11.6 mm** above `F.Cu`.
  2. Per the Taiwan Alpha `RD901F-40` vertical 9 mm pot datasheet, PCB-to-bushing shoulder height is **6.5 mm** and the standard bushing length is **5.0 mm** (`6.5 + 5.0 = 11.5 mm < 11.6 mm`). A standard bushing will sit **0.1 mm recessed inside the faceplate** with zero thread for the M7 nut (even the 7.0 mm bushing leaves only 1.9 mm proud, barely engaging one thin nut with no washer). The pot MPN is still blank in `netlist.csv` and `SPEC.md`.
  3. Similarly, Dailywell `2MS3T1B1M2QES` has an **8.64 mm** body height (`1.36 mm` gap behind the panel) and a **5.59 mm** `B1` (`10-48`) bushing (`8.64 + 5.59 = 14.23 mm`, **2.63 mm** proud of the panel). Tightening its front nut without a rear dress nut/spacer will pull the 3 solder joints across the 1.36 mm gap.
  4. Visually in `main_front_copper.png` and `main_front_silk.png`, `RV1/31/61/91`'s `MP` mounting pads are oval plated slots, yet `fab_order_notes.md` states *"474 plated holes, max 1.43 mm, no NPTH"* without mentioning plated slots. *(Note: I did not inspect the raw `RV1` footprint s-expression lines in `292.kicad_pcb`, so I cannot confirm the exact major/minor slot dimensions.)*
- **Fix:** Lock the exact pot MPN before fab: specify a 10 mm extended-bushing Alpha 9 mm pot (or a bushingless/PCB-mounted 9 mm pot such as the standard Eurorack Alpha RD901F-40-15F with a 6.5 mm-height shaft that passes through a clearance hole without a panel nut — if bushingless, shrink the panel hole or keep it concentric under the 16 mm knob skirt, and verify shaft height for the chosen knob). For `SW1–SW4`, specify installing a rear nut/washer behind the panel (1.36 mm stack) or raising the toggle 1.36 mm before soldering. Verify in the generated `292_jlcpcb.zip` Excellon drill file that `RV1/31/61/91` `MP` plated slots are emitted as `G85` routed slots and match the physical pot bracket tab width (typically ~1.8–2.0 mm).

**L-04 — Vactrol height conflicts with the 10.0 mm gap if socketed (or even unsocketed for CXD5C3/2)**
- **Severity:** must fix before fab
- **Where:** `VC1` `(18.10, 67.25)`, `VC2` `(35.10, 81.00)`, `VC3` `(37.50, 42.10)`, `VC4` `(60.50, 60.10)` on `F.Cu`; `SPEC.md`.
- **What is wrong and evidence:** `SPEC.md` recommends mounting `VC1–VC4` in machined SIP/IC sockets (and enlarged the drills to 0.9 mm specifically for sockets, G-01). A PerkinElmer/Xvive `VTL5C3/2` body is **7.62–8.13 mm** in diameter/height; adding a typical 3.0–4.0 mm machined SIP socket gives **10.6–12.1 mm**, exceeding the **10.0 mm** PCB-to-panel gap and crashing into the back of the faceplate. The alternative Taobao `CXD5C3/2` (`SPEC.md`) is **7.5 x 10.5 mm**, which exceeds 10.0 mm even unsocketed unless its 7.5 mm axis is vertical.
- **Fix:** Either (a) move `VC1–VC4` to the **back** (`B.Cu`) where Eurorack depth is unconstrained (only requires clearing SMD parts underneath, easy if socketed), (b) solder Xvive `VTL5C3/2` flush on `F.Cu` without sockets (8.1 mm body + ~0.5 mm lead bend = ~8.6 mm, leaving ~1.4 mm clearance to the panel; match them on an external breadboard/jig first), or (c) use flush press-fit Mill-Max PCB pin receptacles (0.5 mm protrusion above PCB, requires checking receptacle barrel OD vs the 0.9 mm drill).

**L-05 — Catastrophic `/INJ_C` audio input detour (164.4 mm, 11 vias) with broadside `/VL` and parallel `/CVJ_D` crosstalk**
- **Severity:** must fix before fab
- **Where:** Net `/INJ_C` (`J7` `(52.70, 117.28)`, `R73` `(48.75, 106.50)`, `C63` `(33.00, 50.50)`); aggressors `/VL` and `/CVJ_D`; `nets.csv`, `292.kicad_pcb`.
- **What is wrong and evidence:** Although `J7` to `C63` is 69.6 mm Euclidean, `/INJ_C` is routed **164.4 mm** (`52.4 mm F.Cu + 112.0 mm B.Cu`) through **11 vias**. It runs left across the bottom past Ch B and Ch A, runs **parallel to `/CVJ_D`** on `F.Cu` at KiCad `y = 113.8` vs `113.3` (**0.25 mm edge-to-edge gap for 7.6 mm**), climbs the far left edge on `F.Cu` (`x = 1.35 mm`, KiCad `51.35, y = 77.3–97.0`) **directly broadside over `/VL`** on `B.Cu` (KiCad `x = 51.25, y = 79.2–96.0`) for **16.8 mm**, then loops across the top of Ch A back down to `C63`. Because `/INJ_C` is an unbuffered 100k input node directly before the input cap, this invites CV-D bleed, mode-switch `/VL` transients, and ground-return pickup.
- **Fix:** Move `C63` closer to column C (`x ≈ 48–52 mm`, below `U7`/`SW3`) or open a direct vertical corridor from `J7` (`x = 52.7`) straight up to `C63` on `B.Cu`, keeping `/INJ_C` under ~65–75 mm with 0–2 vias and well clear of `/CVJ_*` and `/VL`.

**L-06 — F7 10 uF caps (`C166–C169`) and 100 nF caps (`C157`, `C151`) defeated by long routed detours and vias**
- **Severity:** should fix
- **Where:** `C166` `(22.25, 44.50)` -> `U1` pin 11 `(21.95, 61.30)`; `C167` `(38.50, 60.00)` -> `U2` pin 11; `C168` `(60.25, 38.00)` -> `U3` pin 11; `C169` `(73.75, 31.50)` -> `U4` pin 11; `C157` `(35.78, 94.14)` -> `U6` pin 4; `C151` `(55.47, 44.75)` -> `U3` pin 11; `C152`, `C158`, `C160`; `292.kicad_pcb` and `check_pcb.py`.
- **What is wrong and evidence:** `check_pcb.py` only measures straight-line Euclidean pad distance (up to 7 mm for 100 nF, 20 mm for 10 uF) and completely omits `C162–C165` (`/VL` 100 nF) and `C144`/`C145` (`U9` 1 uF). Tracing the actual routed `/V-` copper:
  - `C166` -> `U1` pin 11 (15.2 mm Euclidean): routed **91.2 mm through 6 vias**, detouring up-left to `TP2`, down the far left edge, through `C155`/`U5`, and back up to `U1`. This completely defeats F7's purpose of shunting 15 mA vactrol LED pulses locally between `U1` pin 11 and `LGND`.
  - `C167` -> `U2` pin 11 (15.4 mm Euclidean): routed **22.7 mm, 2 vias**.
  - `C168` -> `U3` pin 11 (11.0 mm Euclidean): routed **20.5 mm, 4 vias**.
  - `C169` -> `U4` pin 11 (12.0 mm Euclidean): routed **14.7 mm, 0 vias** (the only reasonable one).
  - `C157` (`U6` `V-` 100 nF, 6.0 mm Euclidean): routed via a leftward hairpin of **14.4 mm and 2 vias**.
  - `C151` (`U3` `V-` 100 nF, 4.8 mm Euclidean): routed via a U-turn of **11.3 mm and 2 vias**.
  - `C158` (`U7` `V+`) and `C160` (`U8` `V+`) are **6.3–6.4 mm with 2 vias**; `C152` (`U4` `V+`) hops to `F.Cu` for 1.27 mm with **2 vias** (`4.4 mm` total). `C145` (`U9` `/VL` 1 uF) is **6.9 mm** Euclidean from `U9` pin 1.
- **Fix:** Tighten the placer cost for `C166–C169` (`<= 5–6 mm` from `U1–U4` pin 11) and route each directly on `B.Cu` (0 vias) to pin 11 before joining the `/V-` trunk. Place `C151`, `C157`, `C158`, `C160`, and `C145` within `<= 3 mm` of their respective supply pins on `B.Cu` with 0 vias, and add routed-length checks (plus `C162–C165`, `C144`, `C145`) to `check_pcb.py`.

**L-07 — Heavy `AGND` pour fragmentation under op-amps/vactrols (`LGND` omitted from placer cost, >1 m of 0.6 mm tracks, minimal stitching vias)**
- **Severity:** should fix
- **Where:** Whole board, especially under `U1–U8` and `VC1–VC4`; nets `AGND`, `LGND`, `/V+`, `/V-`; `gen_pcb.py`, `gen_pcb.py`, `nets.csv`, `main_front_copper.png`, `main_back_copper.png`.
- **What is wrong and evidence:**
  1. `gen_pcb.py` includes `"LGND"` in `POUR = {"AGND", "LGND", "PGND"}`, giving `LGND` zero placement weight even though `LGND` is routed as tracks, not poured. As a result, `LGND` spans **373.4 mm** (`120.3 F + 253.1 B`, **20 vias**) of 0.6 mm copper, combined with `/V+` (`331.4 mm`, 27 vias) and `/V-` (`314.7 mm`, 23 vias) = **1,019.5 mm of 0.6 mm tracks** slicing both layers.
  2. In `main_front_copper.png` and `main_back_copper.png`, both `AGND_F` and `AGND_B` have large voids and narrow strips directly under `U1–U8` and `VC1–VC4` (especially around `U3`/`VC3`, `U4`/`U8`/`VC4`, and `U2`/`U6`/`VC2`). `AGND` itself needed **135.2 mm of 0.25 mm repair tracks** just to keep stranded pads connected.
  3. `stitch()` (`gen_pcb.py`) only places a via when an `F.Cu` and `B.Cu` island are in *different* connected components (`f_(fs[0]) != f_(bs[0])`). Once connected, it adds zero stitching vias along track splits, around IC ground pins, or across long return paths.
- **Fix:** Remove `"LGND"` from `POUR` so the placer keeps `LGND` consumers (`D1/31/61/91`, `R10/40/70/100`, `C166–C169`, `R130–R143`) clustered along clean trunks, and keep `F.Cu` primarily as a quiet `AGND` reference plane (restricting `F.Cu` to short jumpers instead of long parallel buses under `U1–U8`). Add a post-pour stitching pass targeting a ~5–8 mm grid on overlapping `AGND_F`/`AGND_B` plus dedicated ground vias right beside every 100 nF decoupling cap's `AGND` pad and every `DG412` ground cluster. (Alternatively, a 4-layer JLCPCB stackup at 80 x 109 mm is only a few dollars more and gives an unbroken internal `AGND` plane.)

**L-08 — Sensitive high-Z / summing / feedback nodes routed long and near aggressors (plus `D144` placed across the board from `U9`)**
- **Severity:** should fix
- **Where:** `/SUMN`, `/SUMP`, `/ALLO`, `/NB_A..D`, `/SC_A`, `/SC_C`, `/NA_C..D`, `/FB7_A..D`, `/FB8_B..C`, `/LK_D`, `/INJ_D`; `R124`/`R128`, `R29/59/89/119`, `R101`, `D144` `(76.25, 99.00)` vs `U9` `(18.50, 94.30)`; `nets.csv`, `parts.csv`.
- **What is wrong and evidence:**
  1. **`/SUMN` (inverting input of `U4D` ALL summer):** `R124` `(74.25, 68.25)` and `R128` `(72.00, 68.25)` are ~23 mm below `U4` `(70.00, 45.00)`, yielding a **23.7 mm, 2-via** track that runs on `F.Cu` at KiCad `x = 123.35, y = 80.2–95.0` (**14.8 mm**) **directly parallel to `/ALLO` (its own output)** at `x = 122.75, y = 79.7–98.3` (**0.35 mm edge-to-edge gap**). **`/SUMP`** is **44.6 mm (5 vias)** because `R29/59/89/119` sit 15–20 mm below `U4`.
  2. **Ultra-high-Z nodes (`/NB_*` 4.7 MOhm / 910 pF; `/SC_*` 10 MOhm; `/NA_*`):** `/NB_A..D` are **28.9–38.0 mm with 2–3 vias each** (`NB_A` 37.3, `NB_B` 38.0, `NB_C` 33.1, `NB_D` 28.9 mm). `/SC_A` is **28.1 mm (2 vias)** and `/SC_C` is **26.1 mm**, with `/SC_C` (`B.Cu`, KiCad `x = 103.05–104.75, y = 63.3–85.6`) running **~9 mm broadside directly underneath `/V-`** (`F.Cu`, `x = 103.85, y = 76.6–87.9`, `292.kicad_pcb`). `/NA_C` (`22.9 mm`) and `/NA_D` (`29.9 mm`) are 3–5x longer than `/NA_A` (`5.6 mm`) and `/NA_B` (`8.7 mm`).
  3. **Op-amp inverting inputs:** `/FB7_A..D` run **24.2–33.5 mm**; `/FB8_B` runs **34.2 mm (2 vias)** vs 7.0–7.4 mm on Ch A/D; `/FB8_C` runs **22.4 mm (2 vias)**.
  4. **Ch D LED drive (`/LK_D`):** `R101` `(60.50, 33.75)` is 26.4 mm from `VC4` `(60.50, 60.10)` (vs 2.9–8.6 mm on Ch A–C), sending up to **15 mA pulsed vactrol LED current** **29.6 mm** vertically down `B.Cu` right beside `/INJ_D` (~1.0 mm edge gap), `/SUM_D` (`36.1 mm`), `/DRV_D` (`35.9 mm`, 4 vias), and `/X_D` (`43.3 mm`).
  5. **`D144` (`VL->V+` protection Schottky for `U9` 78L05):** Placed at `(76.25, 99.00)`, **57.9 mm Euclidean** (~65+ mm routed on 0.25 mm `/VL` + 2 vias) from `U9` `(18.50, 94.30)` because `ncost` assigns zero penalty for moving a 2-pin part anywhere inside the global `/V+`/`/VL` bounding box.
- **Fix:** Cluster `R124`, `R128`, and `R29/59/89/119` tightly beside `U4` pins 12–14 (`SUMN`/`SUMP` < 8–10 mm, 0 vias). Move `R101` adjacent to `VC4` pin 1 (`LK_D` < 8 mm) and `D144` directly beside `U9` (add a distance term in `DEC` or fix `D144` near `U9`). Tighten placement of `C4/C5/C6/R26/R151/R158` (and +30/+60/+90 copies) around each `VCn`, `Un` pins 8–10, and `U5–U8` pins 11/14 so high-Z nodes stay short (< 10–15 mm) and do not cross power rails broadside.

**L-09 — Power lamp `D145` vias sit immediately against the front 0805 hand-solder pads**
- **Severity:** should fix
- **Where:** `D145` `(77.50, 109.25)` (`F.Cu`), vias at `(76.55, 108.10)` (`LGND`) and `(78.45, 108.10)` (`/PWRL`); `main_front_copper.png`, `292.kicad_pcb`, `292.kicad_pcb`.
- **What is wrong and evidence:** Both vias from the local patch router sit only **1.15 mm** above `D145`'s pad centers (`y = 108.10` vs `109.25`). With 0.6 mm via pads (bottom edge `108.40`) and standard `LED_0805_2012Metric` pads (~1.3–1.45 mm tall, top edge `~108.52–108.60`), the via annular rings sit within ~0.12–0.20 mm of the pad edges (visible nearly tangent in `main_front_copper.png`; note I did not read `D145`'s raw footprint pad lines in `292.kicad_pcb`). Even with tented vias, hand-soldering a front-side 0805 LED that close to two vias risks solder-mask breach, solder wicking, and tombstoning. (By contrast, `R162`'s `/V+` route to `D144` is clean: 9.0 mm on `B.Cu`, 0 vias.)
- **Fix:** Pull the two `D145` vias at least 0.6–1.0 mm further away (e.g., to `y = 107.2–107.5`, where the corner is wide open) with clean 0.25 mm dog-bones.

**L-10 — Missing bottom-side SMT fiducials, misplaced `"-12V RED STRIPE"` label, and detached 0603 refdes**
- **Severity:** should fix
- **Where:** Whole `B.Cu` side; `J14` silk `"-12V RED STRIPE"` at `(27.08, 112.15)` and `"+12V"` at `(6.42, 110.5)`; `C160` `(78.47, 59.14)`; `main_back_silk.png`, `SPEC.md`.
- **What is wrong and evidence:**
  1. There are **no fiducial marks** on `B.Cu` for JLCPCB's 176 bottom-side SMT placements (0603, SOIC-14/16, SOT-89, 3314J). Without board fiducials, JLCPCB adds rails or aligns off pads/holes, which can trigger a pre-assembly query or hurt placement registration.
  2. `"-12V RED STRIPE"` on `B.SilkS` is placed at `(27.08, 112.15)` — **10.5 mm right and 7.0 mm below** `J14` pin 1 `(16.58, 105.17)`, sitting underneath `C143` beside `J1` (`main_back_silk.png`). Meanwhile `"+12V"` sits right beside `D143` (which is on `-12V`!).
  3. 10 back-side refdes sit 2.4–4.4 mm away from their 0603 parts without leader lines (worst: `C160` 4.4 mm away, sitting beside `R116`), complicating bench debug and hand rework.
- **Fix:** Add 3 global fiducials on `B.Cu` (1.0 mm copper disc, 2.0 mm mask opening, copper pour pulled back 2.0 mm, asymmetric near three board corners, >= 5 mm from edges). Move `"-12V RED STRIPE"` directly beside `J14` pins 1–2 (and `"+12V"` directly beside pins 9–10, clear of `D143`). After fixing placement/routing, tighten `gen_silk.py` so refdes sit adjacent to their own parts (or add short silk tick marks for displaced labels).

**L-11 — Faceplate ergonomics/clearance: `SW4` bat in LOPASS (up) position interferes with `POT D` knob skirt; `CONTROL VOLTAGE INPUTS` crowds `CV C` nut**
- **Severity:** should fix
- **Where:** `POT D` `(67.1, 85.9)` vs `SW4` `(67.1, 99.0)`; `"INPUTS"` baseline `y = 70.4` vs `CV C` `(8.0, 74.5)`; `gen_panel.py`, `gen_panel.py`, `gen_panel.py`, `292_review.png`, `panel_front_layers.png`.
- **What is wrong and evidence:**
  1. `gen_panel.py` checks front clearance using only `SW4`'s nut (`r = 4.0 mm` -> top at `y = 95.0 mm`), giving `1.10 mm` to `POT D`'s 16.0 mm knob skirt (`y = 85.9 + 8.0 = 93.9 mm`). However, Dailywell's `T1` toggle lever is **9.4–10.4 mm** long and tilts ~25–30° upward in LOPASS, projecting **~4.4–5.2 mm** above center to **`y ≈ 93.8–94.6 mm`** — leaving **0 to 0.7 mm** (or physical contact) with the knob skirt and making it awkward to flip `SW4` down from LOPASS.
  2. `"INPUTS"` (baseline `y = 64.0 + 3.2 * 2 = 70.4 mm`) sits right on top of `CV C`'s nut (`y = 74.5 - 4.0 = 70.5 mm` for an 8.0 mm round nut, or **`69.9 mm`** for a 8 mm hex nut across corners). In `panel_front_layers.png`, `CV C`'s gold ring is visibly clipped flat at the top to clear `"INPUTS"`, confirming the nut will sit directly on or scratch the bottom of `"INPUTS"`.
- **Fix:** Compress the knob vertical pitch slightly (e.g., `Y_KNOB` ending at `y = 83.0–83.5` instead of `85.9`, or use a 14–15 mm knob) so `SW4`'s up-tilted bat has >= 3 mm finger clearance to `POT D`. Shift `CONTROL VOLTAGE INPUTS` up by ~1.0–1.5 mm (or tighten its line spacing from 3.2 to 2.8 mm) so `"INPUTS"` baseline clears `y = 69.5 mm` (below `CV B` nut bottom `61.5 mm`, above `CV C` nut top `70.5 mm`).

**L-12 — Faceplate PCB copper/grounding flaws: ripples shatter `F.Cu` into floating islands, razor-thin jack-nut contact, `F.Cu` under rack screws, and ungrounded `B.Cu` sheet**
- **Severity:** should fix
- **Where:** `F.Cu`, `F.Mask`, `B.Cu` of `292-panel.kicad_pcb`; `panel_front_layers.png`, `panel_back_layers.png`, `check_panel_pcb.py`.
- **What is wrong and evidence:**
  1. **Floating `F.Cu` islands:** The 0.42 mm etched copper ripple gaps around all four knobs completely slice `F.Cu` in the middle section (`y = 36.5–94.0`) into >100 isolated polygons (`panel_front_layers.png`). Contrary to `PANEL_STYLE.md`, none of the middle islands (including the knob gold rings, rays, pinched staff, and segments around `CV A–C`) are electrically connected to the jack nuts — they float.
  2. **Marginal jack-nut grounding overlap:** Measured directly from `292-panel.kicad_pcb`, each jack `F.Mask` gold ring runs from **`r = 3.702 mm` to `5.003 mm`** (hole `r = 3.10`, copper pullback `0.50` -> `3.60`, mask inset `0.10` -> `3.70`). A standard WQP-PJ398SM knurled dress nut is **8.0 mm OD (`r = 4.00 mm`)**, with flat seating radius ~3.8–3.9 mm after chamfer, leaving only **0.10–0.30 mm** nominal radial contact (and easily 0 mm on one side with ±0.15 mm jack play in the 6.2 mm hole + mask registration). Note `check_panel_pcb.py` line 171 checks `r = 3.9–4.6 mm`, which mostly lies *outside* an 8.0 mm round nut.
  3. **Rack screws over `AGND`-tied copper + thin top/bottom sliver:** The top (`y = 0–36.5`) and bottom (`y = 94–128.5`) `F.Cu` regions *are* continuous with the jack gold rings (`AGND`), and extend to 0.50 mm from the 4 rack slots (`y = 3.0, 125.5`, leaving a **1.40 mm** FR4 web and a **0.40 mm** copper sliver between each slot and the top/bottom panel edge). An M3 metal rack screw (5.5–6.0 mm head) or washer (7 mm) bears directly on black solder mask over `AGND`-connected copper and can cut through it, shorting `AGND` to Eurorack case rails (ground loop).
  4. **Ungrounded floating `B.Cu` sheet:** `gen_panel_pcb.py` puts a single ~6,900 mm^2 floating copper sheet on `B.Cu` (`y = 10.5–118.3`, 0.50 mm from every hole, covered only by black solder mask). Metal jack shoulders, toggle rear nuts/lockwashers, and pot faces clamp directly onto this mask edge (risking abrasion into floating copper), and a large ungrounded metal sheet ~2 mm in front of the 4.7 MOhm / 10 MOhm vactrol LDR leads adds stray coupling rather than shielding.
- **Fix:**
  - Pull `F.Cu` back at least **4.0 mm** from the rack slot centers (eliminating both the 0.40 mm copper sliver and M3 screw-to-`AGND` short risk; still use nylon rack washers on 1.6 mm FR4 to protect the 1.40 mm web).
  - Add vias (tented under black mask) tying `F.Cu` and `B.Cu` together near the jack rings (and grounding `B.Cu` directly to jack sleeves via rear ENIG lands or front-to-back vias), or break the ripple tone lines with small copper bridges/reduce `B.Cu` to light-blocking patches behind the LEDs if you want zero front-back stitching.
  - For reliable jack-nut grounding, use an **8 mm hex nut** (4.62 mm across corners) or add **9.0–10.0 mm flat washers**, or reduce jack-hole copper pullback to 0.30 mm (`r_inner ≈ 3.45–3.50 mm`, still above JLCPCB's 0.25–0.30 mm NPTH-to-copper min) if using 8.0 mm knurled nuts.

**L-13 — Manufacturing & assembly order notes: 34 milled panel holes with an empty drill file, OSP finish on a heavily hand-soldered main board, and `3314J` omitted from placement checklist**
- **Severity:** should fix
- **Where:** `fab_order_notes.md`, `fab_order_notes.md`, `fab_order_notes.md`, `fab_order_notes.md`; `gen_panel_pcb.py`.
- **What is wrong and evidence:**
  1. **Panel empty drill file / milled round holes:** All 34 round holes (including the **2.0 mm** power light-pipe hole and eight **3.2 mm** LED holes) are drawn on `Edge.Cuts`, leaving an empty Excellon drill file. While 2.0 mm exceeds JLCPCB's 1.0 mm minimum routed cutout width, routing 34 small holes gives poorer roundness/diameter tolerance (especially for a press/slip-fit 2.0 mm light pipe) and commonly triggers JLCPCB CAM queries on empty drill files or extra milling charges.
  2. **Main board surface finish:** Line 41 allows *"OSP or HASL"*. With **42 THT parts and 9 hand-fit SMD parts** to solder manually (and potential storage delay while matching vactrols per `SPEC.md` §7.1), OSP oxidizes quickly and wets poorly during hand soldering.
  3. **`3314J` omitted from Confirm Parts Placement checklist & missing assembly order:** Line 63 documents a custom 270° rotation and swapped pin 1/3 for `RV8/38/68/98` (Bourns `3314J` — electrically safe as a rheostat since pins 2 & 3 are tied, *provided* pin 2 lands on pad 2!), yet lines 66–70 omit `RV8/38/68/98` from the visual verification list. Also, the notes do not state the mandatory hand-solder sequence: back-side THT film caps `C63` `(33.00, 50.50)` (tucked between `RV1`, `RV31`, `VC3`), `C93` `(61.00, 55.50)` (next to `VC4`), and `C33` `(30.00, 92.50)` (next to `D131`) must be soldered from `F.Cu` *before* front parts are installed, and `D145` / hand-fit `B.Cu` SMD caps should go on first while the board is flat.
- **Fix:** Emit the 34 round panel holes as standard NPTH drill footprints (Excellon NPTH file), keeping only the 4 rack slots on `Edge.Cuts`. Change main-board finish in `fab_order_notes.md` to **Lead-Free HASL** (or **ENIG**, not OSP). Add `RV8/38/68/98` (verify single wiper lead on pad 2) to the JLCPCB placement checklist, and add the 4-step hand-assembly order (1: hand-fit SMD incl. `D145` -> 2: back THT `C3/33/63/93` & `J14` -> 3: `VC1–VC4` -> 4: panel-aligned front hardware).

**L-14 — Autorouter artifacts: long detours, excessive vias, tiny layer hops, and `AGND_F` copper slivers**
- **Severity:** nice to have
- **Where:** `/OUT_B` (`105.8 mm`, 8 vias), `/OUT_A` (`94.6 mm`, 2 vias), `/CVJ_D` (`72.3 mm`, 5 vias), `/LP_C` (`54.7 mm`, 6 vias); 1–2 mm `F.Cu` hops on `/W_D` (`1.5 mm`, 2 vias), `/FB7_D` (`1.3 mm`, 2 vias), `/INJ_D` (`1.7 mm`, 2 vias), `/SUM_A` (`1.6 mm`, 2 vias), `/LP_D` (`2.1 mm`); `AGND_F` fingers around `VC1–VC4` and `SW1`; `nets.csv`, `main_front_copper.png`.
- **What is wrong and evidence:** Numerous nets take avoidable multi-via layer hops just to jump 1.3–2.1 mm, and `/OUT_B` bounces between layers 8 times over 105.8 mm. These extra `F.Cu` snippets fragment `AGND_F` and leave thin dead-end copper peninsulas (e.g., around `VC1–VC4` and between `SW1` and `D131`).
- **Fix:** When re-routing after L-01/L-02/L-05/L-06/L-07/L-08, increase the via penalty in `route.cpp` (especially for short `F.Cu` hops) and hand-clean the remaining critical analog nets in KiCad.

**L-15 — Minor project/documentation discrepancies (`292.kicad_pro` netclass patterns, stale panel renders, silk layer note, `J14` edge proximity)**
- **Severity:** nice to have
- **Where:** `292.kicad_pro`, `gen_pcb.py`, `292_panel_pcb_front.png`, `292_panel_pcb_back.png`, `SPEC.md`, `J14` `(16.58, 105.17)`.
- **What is wrong and evidence:**
  1. `292.kicad_pro` lists Power netclass patterns `"V+"`, `"V-"`, `"P12F"`, `"N12F"` without the leading `/` used by the actual nets (`"/V+"`, `"/V-"`, `"/P12F"`, `"/N12F"`). Existing tracks are already 0.6 mm, but any manual edit or DRC width rule check in KiCad will silently classify them as `Default` (0.25 mm).
  2. `img/292_panel_pcb_front.png` and `_back.png` are stale renders missing the 2.0 mm power light-pipe hole at `(77.5, 109.25)` (it *is* present in `292-panel.kicad_pcb` and `panel_front_layers.png`).
  3. `SPEC.md` line 328 states the copyright/license silkscreen is on the front, whereas `main_back_silk.png` and `292.kicad_pcb` place it on `B.SilkS`.
  4. `J14`'s left shroud wall sits at `x ≈ 1.34 mm` (`0.89 mm` from the left PCB edge `x = 0.45 mm`, `1.34 mm` inside the 16 HP panel edge). A standard 2x5 IDC plug fits inside the shroud, so this does not collide unless the ribbon cable folds sharply left past the module boundary.
- **Fix:** Prefix the local nets with `/` in `gen_pcb.py` line 689 (`"/*"`, or exact `"/V+"`, etc.), regenerate the panel 3D renders, update `SPEC.md` line 328, and fold the Eurorack power cable straight back or to the right (or nudge `J14` 2–3 mm right when re-laying the power entry for L-01/L-02).

---

### Checked and Found Correct

- **Panel-to-PCB alignment & orientations:** All 17 jacks, 4 pots, 4 toggles, 8 mode LEDs, and `D145` align to the panel holes within 0.05 mm (`check_panel_pcb.py`). Toggle orientation (`pin 1 = LP` down so lever UP = `lopass`, matching `D131/134/137/140` above `D132/135/138/141`), pot wiring (`1=AGND, 3=/V+` so CW = `max`), jack `S` down, and LED cathode left are all consistent.
- **Polarity & keying marks:** `J14` pinout and box-shroud keying notch are standard Eurorack (viewed from the back, pin 1 `-12V` square pad is bottom-left and the keying notch is on the odd-pin bottom side); `J14` shroud clears neighboring SMD parts (`R146`, `R147`, `R148`, `C142`, `D143`) by >= 1.3 mm. `C142` (`+` on `/V+`), `C143` (`+` on `PGND`), `U1–U8` pin-1 marks, `U9` tab, all SOD-123 cathode bars, front 3 mm LED flats, front `D145` cathode bracket, and `VC1–VC4` chamfered pin-1 outlines are all clearly marked.
- **Clearances & basic PCB DFM:** Track/clearance (`0.25/0.20 mm`), via (`0.60/0.30 mm`, 0.15 mm annular ring), copper-to-edge (`0.50 mm`), jack center keepouts (`r = 1.55 mm`), back SMD to THT pad clearance (`>= 0.50 mm`), octilinear routing (no acute acid traps), thermal reliefs on front THT ground pads, and front hand-solder spacing around `D145` (4.4 mm clear of `J10` and `D141`) are all sound.
- **Local decoupling (except L-06):** `C146–C150`, `C153–C156`, `C159`, `C161`, and `C144` are all routed cleanly on `B.Cu` within 2.4–3.8 mm and 0 vias of their IC supply pins.
- **Faceplate hole diameters, webs, and silk legibility:** Hole diameters (`6.2` jack, `7.2` pot, `5.0` toggle for Dailywell B1 `10-48` bushing, `3.2` LED, `2.0` light pipe, `5.6 x 3.2` rack slots) fit their respective components; minimum hole-to-hole and light-pipe-to-edge FR4 webs are healthy (`>= 1.9 mm` between mode LEDs, `2.40 mm` light pipe to right edge); exposed gold stays `>= 0.60 mm` off hole edges and `>= 0.30 mm` off silk; panel labels match `SPEC.md` §6 (`QUAD LOPASS GATE MODEL 292C`, `SIGNAL OUTPUTS`, `all`, `CONTROL VOLTAGE INPUTS`, `A–D`, `zero`/`max`, `MODE`, `lopass`/`combo`/`gate`, `SIGNAL INPUTS`) and are legible at 3U (`1.5–2.3 mm` cap height, `0.45 mm` lines).
