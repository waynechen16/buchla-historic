# Pre-Fabrication Independent Fidelity & Risk Review — Buchla 292C Eurorack Quad Lopass Gate (rev 0.1)

**Reviewed files:** `SPEC.md`, `netlist.csv`, `gen_netlist.py`, `schematic_p1.png` (and 3×3 tiles `schematic_tile_r1c1.png`–`r3c3.png`), against `Buchla_2920C_200.jpg`, `292C_mode_section_Roman.jpg`, `292C_extra_parts_Roman.jpg`, `Buchla_2920B_200.jpg`, `292B_MEMS_p1.png`, `B2920_1970_p1.png`, `ThomasWhite_LPG_rev3.0_2008.jpg`, and `Tiptop_292t_manual.txt`.

**Overall verdict:** The core 292C electrical topology, pin assignments, and net connectivity are remarkably clean — zero dangling nets, zero op-amp/switch pinout errors, and authentic CV/audio/ALL-summer architecture. **Do NOT send to fabrication yet**, however: there are **three high-severity pre-fab blockers** (`VC1–VC4` `0.55 mm` drill & pin-1/2 polarity hazard, `WIMA MKS2 1 µF 63 V` `5.0 mm` vs `4.5 mm` body collision, and unresolved `IC8`/`DG412` LOPASS capacitive-load stability from §10 F4b), plus **six medium-severity findings** (including a flaw in the §10 F4a claim, oversized/asymmetric F7 `10 µF` ceramics, underestimated `V+` drop on `OFFSET` `R2`, unverified `TL074H` datasheet differences, `VTL5C3/2` datasheet error in §4.2, and wrong/incomplete BOM MPNs).

---

## 1. Summary Table of Findings

Items already cleanly resolved in `SPEC.md` §10 (F1 pot reversal, F5 `2.2 Ω`/`22 µF`, F10 `1206` `R11`, F14 ASCII doc fix) are omitted unless their resolution is incomplete or incorrect (explained below).

| ID | Severity | Category | Parts Involved | One-Line Recommendation |
|---|---|---|---|---|
| **G-01** | **high** | error | `VC1`–`VC4` (`PerkinElmer_VTL5Cx2`) | Increase PCB drill from `0.55 mm` to `0.85–1.0 mm` (for `0.51 mm` leads/sockets), check `15 mm` pitch vs `12.3 mm` body, and verify Pad 1/2 LED silkscreen polarity against physical Xvive units. |
| **G-02** | **high** | error | `C3`, `C33`, `C63`, `C93` (`WIMA MKS2 1u`) | Change BOM spec from `63 V` (`5.0 mm` wide) to `50 V` (`4.5 mm` wide, `MKS2B041001E00...`), or widen the PCB footprint to `≥5.0 mm` before fab. |
| **G-03** | **high** | risky modification | `U1C`–`U4C`, `U5C`–`U8C`, `C4/34/64/94`, `C6/36/66/96` | Resolve §10 F4b **before** fab: insert a `150–180 Ω` 0805 resistor in series with `C4` (`SC_x` to `DG412` pin 11) to restore original `LF13331` damping on the `~250 pF` load. |
| **G-04** | **medium** | risky modification | `C166`–`C169` (F7 `10 µF`), `C142`, `C143`, `R147`, `D143` | Downsize `C166`–`C169` from `10 µF` to `2.2–4.7 µF` **50 V X7R** (ban X5R) to halve `5.3 A` `-12 V` inrush and power-down asymmetry; optionally raise `C142` to `47 µF`. |
| **G-05** | **medium** | risky modification | `R151`, `R153`, `R155`, `R157` (`4.7 MΩ`, §10 F4a) | Raise to `10 MΩ` (or `22 MΩ`) and correct SPEC §10 F4a: `4.7 MΩ` + `C4 4.7 nF` (`7.2 Hz`) attenuates dark COMBO bass (`20–150 Hz`) by `1.7–8 dB`. |
| **G-06** | **medium** | risky modification | `RV1/31/61/91`, `R2/32/62/92`, `D142`, `R146` | Lower `R2/32/62/92` from `120 kΩ` to `110 kΩ` 1% so `OFFSET` still crosses a `10 V` knee despite `D142 + R146` `0.4 V` drop (`V+ = 11.0–11.6 V`). |
| **G-07** | **medium** | risky modification | `U1`–`U4` (`TL074H`), `R11/41/71/101` | Correct `netlist.csv`/`SPEC.md` (`TL074H` is CMOS, `37 nV/√Hz`, rail-to-rail out -> `I_LED ≈ 15.5–16.7 mA`, GATE clip `±5.65 V`), and bench-check `V_OL` at `17 mA` vs `26 mA` typ `I_SC`. |
| **G-08** | **medium** | risky modification | `VC1`–`VC4` (`Xvive VTL5C3/2`) | Fix SPEC §4.2/§7.1 (`VTL5C3/2` is `55 kΩ @ 1 mA`, not `6 kΩ @ 0.5 mA`); match 4 of 6–8 units at `1 mA`, `15 mA`, and decay time using sockets. |
| **G-09** | **medium** | error | `SW1`–`SW4`, `U5`–`U8`, `U9`, `C142`–`C143`, `C4/C5/C6`, `D131`–`D141` | Lock BOM before ordering: change `SW1–4` `2MS1` -> `2MS3`, `DG412DY` -> `DG412DY-T1-E3`/`DYZ`, `78L05` -> exact SOT-89 MPN, and relax `1206 C0G 2%` to `1%/5%`. |
| **G-10** | **low** | unrecorded departure | `R9/39/69/99`, `RV8/38/68/98` | Keep the netlist's swapped `R9`/`RV8` order (better stray C on `SUM`), but record the departure in SPEC §5 and note `3314J` CW = lower knee CV. |
| **G-11** | **low** | risky modification | `U5`–`U8`, `U9`, `C144`–`C145`, `C162`–`C165`, `R148`–`R149` | Note AC coupling of `LGND` bounce into `AGND` via `C162`–`C165` (`VL`–`AGND`); widen `LGND` trace where possible and verify closed-gate dark bleed with mode LEDs lit. |
| **G-12** | **low** | risky modification | `R150`, `R152`, `R154`, `R156` (`1 kΩ`, §10 F6) | Raise from `1 kΩ` to `2.2–4.7 kΩ` (drop-in BOM change) for `>2×` margin under `TL074H`'s `±10 mA` clamp rating on hot `±12 V` unpowered inputs. |
| **G-13** | **low** | risky modification | `D143` (`B5819W`), `C143` (`22 µF`) | Accept `~0.6 V` clamp or add an optional `10 kΩ` bleed across `C143` so `D143` reverse leakage cannot slightly reverse-bias `C143` under reversed power. |
| **G-14** | **note** | documentation | `SPEC.md`, `schematic_p1.png`, `Buchla_2920C_200.jpg` | Fix SPEC §5.1 `R5/C2` typo (should be `R3/C1`), reconcile §11 F7 status, clean up `R149`/`J14` schematic label overlaps, and note unreadable `R30/R60/R90` B2920C doodle. |

---

## 2. Detailed Findings

### G-01 — `VC1–VC4` (`PerkinElmer_VTL5Cx2`): `0.55 mm` drill will reject leads, tight `15 mm` pitch, and inverted Pin 1/2 convention
- **Severity:** High | **Category:** Error
- **Evidence:**
  - `SPEC.md` specifies symbol `Isolator:VTL5Cx2` (`1 = LED−, 2 = LED+, 3/5 = LDR outer, 4 = LDR common`) and footprint `OptoDevice:PerkinElmer_VTL5Cx2` with **`15 mm` LED-to-LDR pitch and `0.55 mm` hole**.
  - `netlist.csv` wires `VC1`: `1=LK_A` (LED cathode, via `R11` to `IC9` out), `2=X_A` (LED anode, to `D1` anode / `R10`). `schematic_tile_r1c2.png` confirms Pin 1 is drawn as cathode (bar) and Pin 2 as anode (triangle), which is electrically **correct** for the 292C circuit.
  - PerkinElmer / Excelitas / Xvive `VTL5C3/2` datasheets specify **`0.020"` (`0.51 mm`) nominal lead diameter** (up to `0.55–0.60 mm` tinned; some batches quote `0.025"` square = `0.90 mm` diagonal) and **`~12.0–12.3 mm` epoxy body length**.
- **What goes wrong:**
  1. **Assembly failure:** Standard PCB fab finished-hole tolerance is `±0.08` to `±0.10 mm`. A `0.55 mm` nominal drill can arrive at **`0.45–0.47 mm`**, making it physically impossible to insert `0.51 mm` vactrol leads without drilling out plated barrels (and impossible to use SIP sockets as suggested in §10 F8).
  2. **Epoxy stress:** `15.0 mm` pitch leaves only `~1.35 mm` per side outside a `12.3 mm` body — bending axial leads tight against the epoxy seal risks cracking the potting and admitting ambient light into the CdS cells (destroying dark resistance).
  3. **Polarity reversal trap:** Datasheet drawings of `VTL5C3/2` typically number **Pin 1 = Anode (`+`, longer lead)** and **Pin 2 = Cathode (`−`, body flat/notch)** — the **exact opposite** of KiCad's `Isolator:VTL5Cx2` (`1 = Cathode, 2 = Anode`). If the `PerkinElmer_VTL5Cx2` footprint silkscreen puts a `+` or dot on Pad 1, or if the builder follows the datasheet pin numbering, all four vactrols will be soldered backwards (and reverse-biased when driven, risking LED breakdown above `3.0 V`!).
- **Recommendation:** Enlarge `VC1–VC4` finished drills to **`0.85–1.0 mm`** (accepts bare leads and machined SIP socket pins), measure actual Xvive `VTL5C3/2` body length/lead diameter first (consider `16–18 mm` pitch), and explicitly verify Pad 1 = cathode (`LK_x`, short lead / notch) and Pad 2 = anode (`X_x`, long lead / `+`) on the PCB silkscreen before Gerber export.

---

### G-02 — `C3/33/63/93` (`WIMA MKS2 1 µF 63 V`): Physical body width (`5.0 mm`) exceeds footprint (`4.5 mm`)
- **Severity:** High | **Category:** Error
- **Evidence:**
  - `netlist.csv` specifies `PET film 63V, 5 mm pitch, body 7.2x4.5 max` / `WIMA MKS2 1u (body to confirm)`.
  - `SPEC.md` lists footprint `C_Rect_L7.2mm_W4.5mm_P5.00mm (WIMA MKS2 1 µF 63 V)`, and `SPEC.md` places `C3/33/63/93` on the densely packed back side (`gap = 0.5 mm` between components).
  - Official WIMA MKS 2 catalog dimensions: **`1.0 µF / 63 VDC`** is **`5.0 × 10.0 × 7.2 mm`** (width = `5.0 mm`, not `4.5 mm`). Only the **`1.0 µF / 50 VDC`** variant (`MKS2B041001E00...`) is **`4.5 × 9.5 × 7.2 mm`**.
- **What goes wrong:** Ordering the specified `63 V` WIMA MKS 2 part overhangs the footprint by `0.25 mm` per side and can physically collide with adjacent back-side 0805/1206 parts.
- **Recommendation:** Change the BOM spec and MPN to **WIMA MKS 2 `1.0 µF / 50 VDC`** (`4.5 × 9.5 × 7.2 mm`, >4× voltage margin for ±12 V Eurorack audio — zero PCB change required), or widen the footprint to `W5.0mm` / `W5.5mm` and re-check clearances.

---

### G-03 — `U1C–U4C` (`IC8`) driving `~250 pF` via `DG412` (`25 Ω`) in LOPASS mode (§10 F4b still open before fab)
- **Severity:** High | **Category:** Risky modification
- **Evidence:**
  - On `Buchla_2920C_200.jpg` and `292C_mode_section_Roman.jpg`, `IC8` (`TL082/084`, `GBW ≈ 3 MHz`) drove `C4 (4.7 nF)` through `IC2` (`LF13331`, `R_ON ≈ 150–200 Ω`), which naturally isolated `IC8` from `C4 ||_series C6 (220 pF) = 210 pF`.
  - In `netlist.csv` and `netlist.csv`, `DG412` (`R_ON = 25 Ω` typ, `35 Ω` max; `C_D(on) + C_S(on) ≈ 30–35 pF`) replaces `LF13331`, and `TL074H` (`GBW = 5.25 MHz`) replaces `TL084`.
  - `SPEC.md` deferred this to post-fab bench verification ("必要時 C4 串 100–220 Ω").
- **Why §10's deferral is risky:**
  - In LOPASS mode when dark (and at 1–5 MHz even when bright, because `|X_C6(5 MHz)| = 145 Ω << R_LDR`), `U1C` sees `210 pF + ~35 pF (DG412) + ~10 pF (PCB) ≈ 255 pF` behind only `25 Ω` — right next to `TL074H`'s `300 pF` unity-gain capacitive-load ceiling (`SLOS080`), where phase margin degrades sharply and small-signal overshoot peaks.
  - Because the back side is tightly auto-routed (`gap = 0.5 mm`, 190 parts), having to cut a trace and bodge 4 series resistors after PCB fab is painful and avoidable.
  - Adding **`150–180 Ω`** in series with `C4` directly restores the original `1977` `LF13331` resistance (`25 Ω + 160 Ω = 185 Ω`). Its corner with `C4 (4.7 nF)` is `188 kHz` — **zero audible effect** on cutoff or `Q` (<0.02 dB at 20 kHz), while guaranteeing unconditional stability across temperature and process spread.
- **Recommendation:** Add four 0805 resistors (`150 Ω` or `180 Ω`, `1%`) between `C4/34/64/94` and `U5–U8` pin 11 (or between pin 10 and `OUT_x`) **before** generating Gerbers.

---

### G-04 — F7 `C166–C169` (`4 × 10 µF` `V-` to `LGND`): Inrush surge, asymmetric power-down thump, and `X5R 25 V` derating
- **Severity:** Medium | **Category:** Risky modification
- **Evidence:**
  - `netlist.csv` adds `C166–C169`: four `10 µF` `X5R/X7R 25V 1206` MLCCs between `LGND` and `V-`, one per `TL074H`.
  - `SPEC.md` added these on 2026-12-03 so fast `IC9` LED current steps return locally to `LGND` instead of `AGND`.
- **What goes wrong (with numbers):**
  1. **Inrush spike on `-12 V`:** Adding `40 µF` nominal (`~24–30 µF` effective at `-12 V`) of ultra-low-ESR (`~5–10 mΩ`) ceramic capacitance behind `R147 (2.2 Ω)` and `D143 (B5819W)` raises peak power-on inrush to `(12 - 0.35) / 2.2 = 5.3 A` (`τ ≈ 100 µs`, pulse energy `~4.2 mJ`). While `B5819W` (`I_FSM = 25 A`) and 1206 `R147` survive, sensitive Eurorack switching PSUs with fast current-limit foldback can glitch neighboring modules or fail to start on hot-plug.
  2. **Asymmetric rail power-down (3×–5× slower `V-` decay):** Effective bulk capacitance is now `~46–52 µF` on `V-` vs `~24 µF` on `V+`. At idle (all gates closed), `I(V-) ≈ 15.2 mA` (`4 × TL074H` quiescent) vs `I(V+) ≈ 23–34 mA` (with `78L05`, `RV1` pots, mode LEDs). At power-off, `V+` collapses in **`~8–12 ms`** while `V-` stays live for **`~36–45 ms`** — a `25–35 ms` window where `V+ = 0 V` and `V- ≈ -6 to -9 V`. Because `TL074H` `V_CM` includes `V+`, `IC9` stays active and any small negative offset flashes the vactrol LEDs while `IC7/IC8/IC13` clip asymmetrically to `0 V`, producing a louder power-down thump.
  3. **Class-II MLCC DC bias & microphonics:** Allowing `X5R 25 V` in `1206` loses **50–60%** capacitance at `12 V` DC bias (`< 4.5 µF` actual) and exhibits piezoelectric microphonics when nearby panel toggles (`SW1–SW4`) are snapped (attenuated by `TL074H` PSRR, but unnecessary).
  4. **Audio-band `V-` tracking `LGND`:** Above `~1 kHz`, `C166–C169` couple `V-` more tightly to the `0.6 mm` `LGND` trace (`~10–15 mV` drop under 4-ch strike) than to `PGND` (`C143 22 µF` + `R147 2.2 Ω`). `TL074H` PSRR (`>70 dB`) makes audio impact negligible (`<5 µV`), so this is minor compared to #1–#3.
- **Recommendation:** Keep the F7 concept (it genuinely keeps HF LED edges out of `AGND` — a `2.2–4.7 µF` cap is still `22×–47×` larger than `C147 = 100 nF`!), but downsize `C166–C169` to **`2.2 µF` or `4.7 µF` 50 V X7R 1206** (forbid X5R) to halve inrush and asymmetry, and optionally bump `C142` (`V+`) to `47 µF` (`5×5.4 mm` SMD 25 V exists, e.g., Panasonic FK/FC) to equalize power-down time constants.

---

### G-05 — `R151/153/155/157` (`4.7 MΩ` on `SC_x`, §10 F4a): Shunts Node `A` above `7.2 Hz` in COMBO/GATE, invalidating SPEC's "unchanged" claim
- **Severity:** Medium | **Category:** Risky modification
- **Evidence:**
  - `Buchla_2920C_200.jpg` has **no resistor** from the `C4` switch side (`IC2` pin 3) to ground.
  - `netlist.csv` adds `R151/153/155/157 = 4.7 MΩ` from `SC_x` to `AGND`.
  - `SPEC.md` claims: *"各模式響應不變（`check_292` 表格同前）"* (responses unchanged across all modes).
- **Why §10 F4a's verification claim is wrong:**
  - When `U5C` (`DG412`) is **OPEN** (COMBO and GATE modes), `C4 (4.7 nF)` is in series with `R151 (4.7 MΩ)` from **Node `A` (`NA_x`)** to `AGND`.
  - The series corner is `f = 1 / (2π × 4.7 MΩ × 4.7 nF) = 7.2 Hz`. Thus, across the **entire audio band (`>20 Hz`)**, `C4` acts as a short and **`R151` places a `4.7 MΩ` shunt directly on Node `A`**!
  - At `0 Hz` DC (where `C4` is open) and `1 kHz` (where `X_C6(220 pF) = 723 kΩ << 4.7 MΩ`), the effect is negligible — which explains why a DC / 1 kHz check missed it.
  - However, in **COMBO mode during the vactrol decay tail (`R_LDR = 1–10 MΩ`)**, at `20–150 Hz`:
    - At `R_LDR = 1 MΩ`: `R151` loads Node `A` (`R_Th ≈ 1 MΩ`), adding **`~1.7 dB` extra attenuation** in the low-bass decay tail.
    - At `R_LDR = 10 MΩ`: `R151` (`4.7 MΩ`) divides against `R_Th ≈ 5.5 MΩ`, adding **`~6–8 dB` extra attenuation** at `20–100 Hz` and dragging the `10 MΩ` COMBO `-3 dB` cutoff down from `40 Hz` to **`~10 Hz`**.
  - Audibly, this slightly trims low-end sustain at the very end of a COMBO "bongo" tail (and slightly improves dark shutoff in COMBO/GATE).
- **Recommendation:** Increase `R151/153/155/157` to **`10 MΩ`** (or **`22 MΩ`**) 0805. Even at `22 MΩ`, `DG412` off-leakage (`0.1 nA` typ / `0.25 nA` max @ 25 °C) produces only `2.2–5.5 mV` on `SC_x` (completely inaudible when switching to LOPASS), while reducing Node `A` low-frequency COMBO loading by nearly 5×. Update SPEC §10 F4a and §4.2.

---

### G-06 — `R2/32/62/92` (`120 kΩ`) OFFSET resistor ignores `D142 + R146` `0.4 V` rail drop
- **Severity:** Medium | **Category:** Risky modification
- **Evidence:**
  - `Buchla_2920C_200.jpg`: `R1 (10 kΩ)` connects to `+15 V` and `0`, feeding `R2 (150 kΩ)` -> max equivalent CV at `R4 (100 kΩ)` = `15 V × 100/150 = 10.0 V`.
  - `SPEC.md` scaled `R2` to `120 kΩ` assuming `V+ = +12.0 V` (`12 × 100/120 = 10.0 V`), omitting the voltage drop of `D142 (B5819W)` + `R146 (2.2 Ω)`.
- **What goes wrong (with numbers):**
  - At nominal `+12.0 V` and `38 mA` load, `V+ = 12.0 - 0.32 - 0.08 = 11.60 V` -> max OFFSET equiv CV = **`9.67 V`**.
  - On a `-5%` loaded Eurorack PSU (`+11.4 V`), `V+ = 11.00 V` -> max OFFSET equiv CV = **`9.17 V`**.
  - This still opens fully if `RV8` is calibrated to `8 V` (`SPEC.md` §8.5), **but** fails to reach full open if a user calibrates to a `10 V` Buchla-compatible knee (or gets `+5%` `4.10 V` `MMSZ5228B` zeners).
- **Recommendation:** Change `R2/32/62/92` to **`110 kΩ` 1% 0805** (standard E24 value; gives `10.55 V` equiv at `+12.0 V` and `10.00 V` even at `+11.4 V`).

---

### G-07 — `U1–U4` (`TL074H`): Unverified datasheet differences (CMOS, `37 nV/√Hz`, RRO swing, `26 mA` typ `I_SC`)
- **Severity:** Medium | **Category:** Risky modification
- **Evidence:**
  - `Buchla_2920C_200.jpg` specifies `TL082 or 084`.
  - `netlist.csv` specifies `TL074HIDR` with note `JFET input required (4.7M at IC8 input)`.
  - `SPEC.md` explicitly left `TL074H` input architecture and noise unverified (`未查證`).
  - TI `TL074H` datasheet (`SLOS080`): **CMOS** (high-voltage FET) input stage (`I_bias ≈ 1 pA` typ, `120 pA` max — *better* than classic JFET TL074/TL084 for `R26 = 4.7 MΩ`, immune to phase reversal, `V_CM` = `V- + 1.5 V` to `V+`, no back-to-back differential input diodes); **voltage noise `37 nV/√Hz` @ 1 kHz** (vs `18 nV/√Hz` for classic TL074/TL084); **rail-to-rail output** (`~0.11 V` headroom @ `10 kΩ`, `~0.5 V` @ `2 kΩ`); **`GBW = 5.25 MHz`**; **`I_SC = ±26 mA` typ**.
- **Concrete behavioral impacts:**
  1. **Open-gate noise floor (+6.3 dB vs original):** When the gate is open (`LDR ≈ 3–5 kΩ`), `TL074H`'s `37 nV/√Hz` dominates `IC7`, `IC8`, and `IC13` (`ALL` out ≈ `150 nV/√Hz` -> `~21 µV` RMS in 20 kHz, roughly `-90 dBu` ref 10 Vpp). Still quiet for modular synth levels, but ~2× noisier than classic `TL074IDR`/`TL084`.
  2. **LED drive math in SPEC §4.1 is based on wrong assumptions that accidentally cancel:** SPEC assumed `V_OL = -10.5 V`, `V_LED = 1.9 V`, and ignored `D143 + R147` (`0.48 V`) to get `14.2 mA`. In reality, with `V- = -11.5 to -11.7 V`, `TL074H` RRO `V_OL ≈ -10.7 to -10.9 V` at `16 mA`, `V_Z ≈ 3.85 V`, and `VTL5C3/2` `V_F ≈ 1.65 V`, actual full-open LED current is **`15.5–16.7 mA`** (up to `~18 mA` on low-tolerance `V_Z`/`V_F`) — actually an *even closer* match to a real 292C's `17.0 mA`!
  3. **Output current margin (`I_SC = 26 mA` typ):** Sinking `16–18 mA` is `~65–70%` of typical `I_SC` (and could hit `TL074H`'s current-limit knee at elevated case temperatures if `I_SC(min)` is lower, limiting full-open brightness; do NOT lower `R11` below `330 Ω`). Package dissipation is safe (`~115 mW` max in SOIC-14 -> `ΔT ≈ +10 °C`).
  4. **GATE headroom:** Because `TL074H` swings to `±11.3 V` into `15 kΩ`, `IC7` clips at **`±5.65 V`** input (slightly better than SPEC §4.2's `±5.2 V`).
- **Recommendation:** Correct `netlist.csv` and `SPEC.md` §4.1/§4.2/§5 to reflect TI `SLOS080`. Bench-verify `V(DRV)` and `I_LED` at full open (both 1-ch and 4-ch, warm) on the prototype. If lower open-gate noise is preferred over phase-reversal immunity, classic JFET `TL074IDR` is pin-compatible (though its `~1.5 V` rail loss reduces `I_LED` to `~13.5 mA`).

---

### G-08 — `Xvive VTL5C3/2` datasheet error in SPEC §4.2/§7.1 (`55 kΩ @ 1 mA`, not `6 kΩ @ 0.5 mA`) & tonal sensitivity
- **Severity:** Medium | **Category:** Risky modification
- **Evidence:**
  - `SPEC.md` and `SPEC.md` state `6 kΩ @ 0.5 mA` (`SPEC.md` left this unverified).
  - Official PerkinElmer / Excelitas / Xvive `VTL5C3/2` datasheets specify **`R_ON = 55 kΩ` typ at `1 mA`**, **`~2 kΩ` at `40 mA`**, **`≥10 MΩ` dark** (10 s after turn-off), **`3.0 ms` rise**, **`50 ms` max decay to `100 kΩ`**, and **`V_R(max) = 3.0 V`**.
- **Behavioral impact vs a real 292C:**
  - Just below the `D1` knee (`I_LED ≈ 0.92 mA`), `R_LDR` is still `~55–65 kΩ` (`f_c ≈ 1.5–1.8 kHz`, GATE gain **`-15.6 dB`**!). Almost the entire upper filter sweep (`1.8 kHz -> >25 kHz`) and the top `16 dB` of GATE mode occur **inside the soft breakdown region of `D1 (MMSZ5228B)` (`1 mA -> 16 mA`)**!
  - At full-open `I_LED ≈ 16 mA`, `VTL5C3/2` reaches roughly `~3–5 kΩ` (`GATE` gain `~0 to +1.9 dB`), confirming `R11 = 330 Ω` is right in the sweet spot.
  - **Sallen-Key `Q` vs intra-package LDR mismatch:** Even a `50%` mismatch (`R1 = 1.5 × R2`) inside one Xvive unit shifts Sallen-Key `Q` (`≈ 1.1`) by only **`-2%`** (`-0.2 dB` peak), because `Q` is stationary at `R1 = R2`. However, **channel-to-channel spread** in `R_ON(I)` and logarithmic decay tail (`100 kΩ -> 10 MΩ`, typically `200–600 ms`, which creates the Buchla "bongo" ring) is very audible across 4 channels, and Xvive batches are known for wider spread than vintage Vactec.
- **Recommendation:** Update SPEC §4.2 and §7.1 with real `VTL5C3/2` specs; buy 6–8 units and match 4 at `0.5 mA`, `1 mA`, `15 mA`, and decay time to `100 kΩ` / `1 MΩ`; mount via SIP sockets (after fixing G-01 hole size) so bad or drifting units can be swapped cleanly.

---

### G-09 — Incomplete/erroneous BOM MPNs and scarce `±2%` capacitor tolerance in `netlist.csv`
- **Severity:** Medium | **Category:** Error
- **Evidence:** `netlist.csv`, `netlist.csv`, `netlist.csv`, `netlist.csv`.
- **Specific BOM errors / blockers:**
  1. **`SW1–SW4` still lists `Dailywell 2MS1 family`:** `2MS1` is **2-position ON-NONE-ON** — installing it eliminates COMBO mode! The 3-position ON-OFF-ON part is **`2MS3`** (e.g., `2MS3T1B1M1QES`). Also double-check mechanical seesaw orientation on the PCB: lever **UP** (`LOPASS`) closes common Pin 2 to the **bottom** pin — so `Pin 1 (LP_x)` must be physically **DOWN** and `Pin 3 (GATE_x)` physically **UP**.
  2. **`U5–U8` lists `DG412DY (Renesas/Vishay/Maxim)`:** Bare `DG412DY` is leaded/obsolete, and Maxim/ADI does not manufacture `DG412DY`. Lock to active RoHS MPN **`DG412DY-T1-E3`** / `DG412DY-E3` (Vishay) or **`DG412DYZ`** (Renesas).
  3. **`U9` lists generic `78L05`:** Specify an exact SOT-89 MPN (e.g., ST `L78L05ABUTR` or TI `LM78L05ACPK`) to guarantee `1=OUT, 2=GND, 3=IN`.
  4. **`C4/C5/C6` (`4n7`, `910p`, `220p`) require `1206 C0G 50V 2% (G)`:** `910 pF 1206 C0G ±2%` is thinly stocked at major distributors (KEMET `C1206C911G5GACTU` / `C1206C472G5GACTU` exist but often have low stock). Because vactrol LDR spread is `±15–30%`, `±5% (J)` or `±1% (F)` C0G shifts filter cutoff by `<3%` (inaudible) and is universally stocked.
  5. **`C142–C143` (`22 µF` SMD 5×5.4) and `D131–D141` (3 mm LEDs):** Still have blank MPNs. Verify `R132/133 = 1.5 kΩ` (`2.1 mA` for red/amber `V_F ≈ 1.9 V`; `1.2 mA` for blue/green `V_F ≈ 3.2 V`) against the chosen LED's luminous intensity so daylight visibility matches across colors.
- **Recommendation:** Lock every MPN in `gen_netlist.py` / `netlist.csv` before ordering parts or PCBA.

---

### G-10 — Unrecorded Departure: Series order of `R9 (33 kΩ)` and `RV8 (20 kΩ trim)` swapped vs B2920C
- **Severity:** Low | **Category:** Unrecorded departure
- **Evidence:**
  - On `Buchla_2920C_200.jpg` and `292C_extra_parts_Roman.jpg`, `R8 (20 kΩ)` connects directly to `IC9` pin 2 (`SUM`), with its wiper tied to its right end feeding `R9 (33 kΩ)` -> node `X`.
  - In `netlist.csv`, `R9 (33 kΩ)` is on `SUM_A` (`SUM_A`–`T_A`) and `RV8 (20 kΩ)` is on `X_A` (`1=T_A, 2=X_A, 3=X_A`). Neither `SPEC.md` §5 nor §10 records this swap.
- **Assessment:** Electrically identical at DC and **slightly better** at HF/trimming (keeps the bulky trimmer body off the high-impedance virtual ground `SUM_A`). Note on `Bourns 3314J` (`1=CCW`, `2=wiper`, `3=CW` tied to wiper): turning **CW** increases `R(1–2)` -> increases `R9+RV8` -> **lowers** knee CV (increases CV sensitivity).
- **Recommendation:** Keep the netlist order, record it in SPEC §5, and note trimmer rotation sense in calibration docs.

---

### G-11 — Ground-domain crossing at `DG412` (`AGND` vs `LGND`) & `LGND` trace drop effects
- **Severity:** Low | **Category:** Risky modification
- **Evidence:**
  - `netlist.csv` and `netlist.csv`: `U9 (78L05)` GND, `C144–C145`, `R130–R145`, and `D131–D141` return to **`LGND`**; `U5–U8 (DG412)` pin 5 (`GND`) and `C162–C165 (100 nF, VL–AGND)` connect to **`AGND`**.
  - `SPEC.md` routes `LGND` as a `0.6 mm` trace (`0.83 mΩ/mm` on 1 oz Cu) across the 80×108 mm board to `R149 (0R)`.
- **Quantitative analysis:**
  - Estimated `LGND` trace + `R149` resistance: `~0.15–0.20 Ω`.
  - Under 4-channel strike (`~65 mA` pulled out of `PGND` into `LGND` by `D1/R10`, offset by `~12 mA` mode-LED/`78L05` current into `PGND` -> `~53 mA` net): `V_LGND ≈ -8 to -12 mV` vs `AGND`. Safe for `DG412` logic thresholds (`V_IL = 0.8 V`, `V_IH = 2.4 V`), and harmlessly biases closed channels slightly *more* off.
  - At idle with all 4 mode LEDs ON (`~14 mA` into `PGND`): `V_LGND ≈ +2 to +3 mV` vs `AGND`. Combined with worst-case `RV1` pot end-resistance (`100–200 Ω` -> `116–232 mV` wiper -> `9–18 µA` LED current) and `TL074H` `-4 mV` max `V_OS` (`1.5 µA`), up to **`~12–20 µA`** trickle can reach a closed vactrol LED, slightly softening dark shutoff on unusually sensitive vactrols (note original 292C had the same `RV1`/`R2` end-resistance mechanism).
  - Because `VL` rides on `LGND` (`U9` + `C145 = 1 µF`), `C162–C165` (`400 nF` total from `VL` to `AGND`) AC-couple `LGND` steps straight into `AGND` right next to `U5–U8` (total AC coupling across all three rails between `LGND` and `AGND` is `~1.5 µF`). On a solid 2-sided `AGND` pour, induced `AGND` bounce is `<5 µV` (inaudible), though it undermines strict AC isolation.
  - Also note `D144 (B5819W)` from `VL` to `V+` drops `~0.25–0.35 V` during fast `V+` collapse — right at `DG412`'s `VL ≤ V+ + 0.3 V` abs max (acceptable with `B5819W`, far safer than a silicon diode).
- **Recommendation:** Route `LGND` as wide/direct as possible; verify dark audio bleed at `OFFSET = 0` with all 4 mode LEDs lit on the prototype.

---

### G-12 — `R150/152/154/156` (`1 kΩ`, §10 F6) sits right at `TL074H`'s `±10 mA` input-clamp limit
- **Severity:** Low | **Category:** Risky modification
- **Evidence:** `netlist.csv`, TI `SLOS080` (`I_IK = ±10 mA` max when input exceeds rails by `>0.5 V`).
- **Calculation:** If the module is unpowered (`V+ = V- = 0 V`) and receives a hot low-Z `±10 V` to `±12 V` AC transient at `IN`, `C3 (1 µF)` passes `9.5–11.5 mA` into `U1B` pin 5 for `~1 ms` — brushing against the `10 mA` abs max.
- **Recommendation:** Raise `R150/152/154/156` to **`2.2 kΩ` or `4.7 kΩ` 1% 0805** (drop-in BOM change; cuts peak clamp current to `<5 mA` / `<2.5 mA`, `0.00 dB` gain effect, thermal noise `6–9 nV/√Hz` negligible next to `TL074H`'s `37 nV/√Hz`).

---

### G-13 — Reverse-power leakage through `D143` (`B5819W`) slightly reverse-biases `C143` (`22 µF`)
- **Severity:** Low | **Category:** Risky modification
- **Evidence:** `netlist.csv`.
- **Analysis:** If `J14` is plugged in reversed 180°, `D142`/`D143` block `-12 V` / `+12 V` cleanly (`V_RRM = 40 V`). On `V+`, `RV1–RV91` (`2.5 kΩ` net) absorb `D142` leakage (`~20–100 µA` at 25 °C). On `V-`, there is no resistive bleed to ground, so `D143` reverse leakage pulls `V-` slightly positive until `TL074H`/`DG412` ESD diodes clamp `V-` around `+0.5–0.6 V`, lightly reverse-biasing electrolytic `C143`. Aluminum electrolytics survive `~0.6 V` reverse briefly, so this is non-destructive for accidental mis-plugging.
- **Recommendation:** Acceptable as-is, or add a `10 kΩ` bleed across `C143` on a future rev if sustained reverse-power tolerance is desired.

---

### G-14 — Documentation, Schematic Cosmetics & Scan Readability Notes
- **Severity:** Note | **Category:** Documentation
- **Evidence:**
  1. `SPEC.md` states `R5/C2 加速網路` is kept unchanged — typo; `R5/R6/C2` (remote CV) were dropped and **`R3/C1`** (panel CV) is what is kept in `netlist.csv`.
  2. `SPEC.md` still lists `F7` under pending pre-order items, conflicting with `SPEC.md` and `SPEC.md`.
  3. `schematic_tile_r2c3.png`: cosmetic text overlap between `R149` and `U9` pin 3, and on `J14` pin labels (`-12V`/`+12V`/`PGND`); electrical connectivity is clean.
  4. **Scan readability limitations on `Buchla_2920C_200.jpg` (stated honestly, not guessed):**
     - `C2` (remote CV speed-up cap) is smudged and reads like `.802`; panel-side `C1` clearly reads `.002` (confirmed by `ThomasWhite_LPG_rev3.0_2008.jpg` `C5 = 2.0n`).
     - An unlabeled op-amp sketch between `IC13` and `D1 1N5228B` shows three resistors labeled `R30`, `R60`, `R90` and a ground `0`, with **no values, IC number, pin numbers, or connections** to the rest of the circuit — cannot be read as a populated circuit block.
     - No part number is printed for `VC1` on B2920C, and no power-entry filtering/decoupling is drawn on B2920C (only on `Buchla_2920B_200.jpg`).
     - The left margin of the handwritten `cable note` and the top-right tally (`R's 120`, `C's 20`) are partially faint/abraded.
     - `IC9` `+`/`-` symbols are faint, confirmed via standard TL082 pinout (`2 = -`, `3 = +`) and circuit physics.

---

## 3. Task 2 — Risk Review of Every Modification & Substituted Device

| Modification / Part | Origin | Sound / Behavior Risk vs Real 292C | Likelihood | Severity | Action / Bench Test |
|---|---|---|---|---|---|
| **`TL074H` (`U1–U4`)** replacing `TL082/084` | `new` (sub) | CMOS input (`I_bias ~1 pA`, better on `R26 4.7 MΩ`), no phase reversal, `37 nV/√Hz` (+6.3 dB open-gate noise), RRO gives `I_LED ≈ 15.5–16.7 mA` and `±5.65 V` GATE clip, `5.25 MHz` GBW tightens LOPASS stability, `26 mA` typ `I_SC` leaves modest sink margin (G-03, G-07). | Medium | Medium–High (stability) | Implement G-03 (`150–180 Ω`); measure `V(DRV)` and `I_LED` at 1-ch & 4-ch full open and open-gate noise floor. |
| **`DG412` (`U5–U8`)** replacing `LF13331` | `new` (sub) | `R_ON = 25 Ω` vs `~200 Ω` removes LOPASS damping (G-03); `R_ON` on `R15`/`R16` shifts GATE gain `<0.15 dB` (inaudible); `C_S(off) ≈ 9 pF` adds `<1%` to `C5 910 pF`; `I_S(off) ≤ 0.25 nA` -> `<1.2 mV` offset at 25 °C; `Q_inj ≈ 5–10 pC` -> tiny switching click; epitaxial process = latch-up immune. | High (G-03) / Low (other) | High (G-03) | Add `150–180 Ω` series R on `C4`; lock MPN to `DG412DY-T1-E3`/`DG412DYZ` (G-09). |
| **`Xvive VTL5C3/2` (`VC1–VC4`)** | `1977` (sub) | `55 kΩ @ 1 mA`, `~3–5 kΩ @ 16 mA`, `≥10 MΩ` dark. Decay tail & `R_ON(I)` vary widely unit-to-unit; single-unit LDR1/LDR2 mismatch up to 50% alters Sallen-Key `Q` by only `-2%`. Physical drill/polarity hazard (G-01, G-08). | High | High (G-01) / Med (spread) | Fix drill (`0.85–1.0 mm`) & silkscreen polarity; match 4 of 6–8 units; use sockets. |
| **`MMSZ5228B` (`D1/31/61/91`)** replacing `1N5228B` | `1977` (SMD) | Same die (`3.9 V ±5% @ 20 mA`, soft knee `Z_ZK = 1900 Ω @ 0.25 mA`). Soft knee is authentic to 292C; `±5%` spreads knee CV by `±0.4 V`, easily trimmed by `RV8`. Dissipation `~66 mW` (<< `500 mW`). | Low | Low | Calibrate `RV8` by sweeping CV to `8 V` full open (not by reading `-3.9 V` on `TP7–10`). |
| **`1N4148W` (`D130/133/136/139`)** neg-CV clamp | `new` | Essential for Eurorack bipolar CV: limits `VC1` LED reverse bias to `~0.45–0.6 V` (`<< 3.0 V` abs max) and speeds recovery from negative CV. Reverse leakage `≤25 nA` @ 25 °C -> `~1 mV` at `X` (negligible). | Very low | Low | Test with `±10 V` LFO & fast negative steps into CV IN; confirm `V(LK) ≤ +0.6 V`. |
| **`R11` `470 Ω -> 330 Ω`** (1206) | changed | Compensates `±15 V -> ±12 V`; with `TL074H` RRO + `V_F = 1.65 V`, delivers `15.5–16.7 mA` (matches original `17.0 mA`). `P ≈ 95 mW` (max `223 mW` at `26 mA` `I_SC` -> safe for 1206 `0.25 W`). | Low | Low | Confirm `I_LED` and GATE full-open unity gain (`~0 dB`) on bench. |
| **`R2` `150 kΩ -> 120 kΩ`** | changed | Under-compensated by `~4%` due to `D142 + R146` drop (`V+ = 11.0–11.6 V` -> max `9.17–9.67 V` equiv CV, G-06). | Medium | Medium | Change to `110 kΩ` 1% 0805. |
| **`R28` `100 Ω -> 1 kΩ` + `J15–J18`** | changed / `new` | Independent second panel output per channel; shorting OUT 2 does not load OUT 1 or `ALL`. Dual short = `500 Ω` (`22.6 mA`, safe for `TL074H` & 1206 `R27/R28`). | Very low | Low | Verify both outputs match within `<0.1 dB` and shorting OUT 2 doesn't droop OUT 1. |
| **`C130/C131` (`100 pF`, `alt`) + `C132` (`22 pF`)** | `alt` / `new` | `C130` stabilizes `IC9` across LED turn-on deadzone (`37 kHz`, zero effect on 3 ms vactrol); `C131` stabilizes `IC7` (`-0.08 dB` at 20 kHz in GATE); `C132` cancels `R25 10 kΩ` pole (`723 kHz`), fixing Roman's `1.22 MHz` oscillation. | Very low | Low | Scope `OUT_x`, `BUF_x`, `DRV_x` across all 3 modes (dark & bright) for zero HF oscillation. |
| **`R150/152/154/156` (`1 kΩ`, F6)** | `new` | Protects `IC7 (+)` on hot-plug/unpowered input; `1 kΩ` sits right on `10 mA` limit for `±12 V` (G-12). Zero audio impact. | Low | Low | Bump to `2.2–4.7 kΩ`. |
| **`R151/153/155/157` (`4.7 MΩ`, F4a)** | `new` | Prevents LOPASS switch pop, but loads Node `A` above `7.2 Hz` in COMBO/GATE, cutting dark COMBO bass `1.7–8 dB` (G-05). | High | Medium | Change to `10–22 MΩ` and test COMBO-to-LOPASS switch pop after 1 min idle. |
| **`C3` `1 µF` film (`WIMA MKS2`)** | changed | Non-polarized PET film matches B2920C `1.59 Hz` HPF cleanly, but `63 V` body (`5.0 mm`) collides with `4.5 mm` footprint (G-02). | High | High | Switch BOM to `WIMA MKS2 1 µF 50 V` (`4.5 mm`) or widen footprint. |
| **`SW1–SW4`, `R130–R145`, `D131–D141`** | `new` | Fixes original `74LS05`/`1 MΩ` bug cleanly (`10 kΩ` pulls logic `<10 mV` when off). Mechanical bounce creates brief switch click (normal). Wrong `2MS1` placeholder in BOM (G-09). | High (BOM) | Medium | Lock MPN to `2MS3`, confirm toggle seesaw orientation, check LED brightness at `1.5 kΩ`. |
| **`U9` (`78L05`) + `C144–C145` + `D144`** | `new` | Generates `+5 V` `VL` (`~15 mA`, `~120 mW` in SOT-89 -> ~10–15 °C rise, stable with `1 µF` X7R). `D144 (B5819W)` clamps `VL ≤ V+ + 0.3 V` at power-down (G-11). | Low | Low | Lock SOT-89 MPN (`1=OUT, 2=GND, 3=IN`); scope `V+` and `VL` during power-down. |
| **`0R` ties (`R148`, `R149`) & `C162–C165`** | `new` | Clean star ground at DC; `C162–C165` (`VL–AGND`) AC-couples `LGND` steps into `AGND` (minor on solid AGND pour, G-11). | Low | Low | Check `AGND` noise floor while pulsing all 4 channels and toggling mode switches. |
| **`F7` `C166–C169` (`4 × 10 µF` `V-`–`LGND`)** | `new` | Keeps HF LED strike edge out of `AGND`, **but** causes `5.3 A` `-12 V` inrush, 3×–5× slower `V-` power-down thump/flash, and `X5R 25 V` derating/microphonics (G-04). | Medium | Medium | Change to `2.2–4.7 µF` **50 V X7R 1206**; optionally bump `C142` to `47 µF`. |
| **Power entry (`J14`, `D142–D143`, `R146–R147`, `C142–C143`, `C146–C161`)** | `new` | `2.2 Ω` + `B5819W` limits `-12 V` full-load drop to `0.51 V` (`178 mV` 4-ch strike sag -> `<18 µV` audio bleed via PSRR). Reversed power safely blocked (`~0.6 V` reverse clamp on `C143`, G-13). `100 nF` per rail per IC is solid. | Low | Low | Scope `V+`/`V-` during 4-ch simultaneous strike and power-on/off; test reversed cable briefly. |

---

## 4. Task 3 — Plain Error Audit Checklist

- **IC pin numbers:** Verified 100% of pins on `U1–U4` (`TL074H` SOIC-14), `U5–U8` (`DG412` SOIC-16), `U9` (`78L05` SOT-89: `1=OUT, 2=GND, 3=IN` — lock MPN per G-09), `RV1/31/61/91` (`1=AGND, 2=W, 3=V+`, CW = max), `RV8/38/68/98` (`Bourns 3314J`), `J1–J18`. **PASS** (except `VC1–VC4` KiCad-vs-datasheet Pin 1/2 silkscreen hazard in **G-01**).
- **Net connectivity:** Audited all 231 components and every net across Channels A–D, ALL summer, mode switches, power, and test points (`netlist.csv` vs `schematic_tile_r1c1.png`–`r3c3.png`). **Zero** dangling nets, **zero** misnamed nets, **zero** wrong connections, **zero** schematic-vs-netlist mismatches. **PASS**.
- **Unused sections:** `U1D`, `U2D`, `U3D` configured as unity-gain followers with `+` on `AGND`. `U5B`, `U6B`, `U7B`, `U8B` (Switch 4) have `S4`, `D4`, `IN4` tied to `AGND` (OFF). Output jack switch contacts (`J3/6/9/12/13/15–18` `TN`) properly `NC`. **PASS**.
- **Polarity of electrolytics, diodes, LEDs:**
  - `C142` (`+` = `V+`, `-` = `PGND`) and `C143` (`+` = `PGND`, `-` = `V-`): **CORRECT**.
  - `D1/31/61/91` (`1N5228B`: `A=X_x, K=LGND`): **CORRECT**.
  - `D130/133/136/139` (`1N4148W`: `A=DRV_x, K=SUM_x`): **CORRECT**.
  - `D142` (`A=+12V, K=P12F`), `D143` (`A=N12F, K=-12V`), `D144` (`A=VL, K=V+`): **CORRECT**.
  - `D131–D141` (mode LEDs: `A=LPL/GATEL, K=LGND`): **CORRECT**.
  - `VC1–VC4` LED schematic polarity (`1=K=LK_x, 2=A=X_x`): **CORRECT in schematic**; verify physical footprint silkscreen per **G-01**.
- **Pull-downs & floating nodes:** All 8 `DG412` control lines have `10 kΩ` pull-downs (`R130–R143`) to `LGND`; `J1`/`J2` inputs normalled to `AGND` with `R12`/`R13` `100 kΩ` DC references; `SC_x` has `4.7 MΩ` bleed (`R151/153/155/157`, recommend raising to `10–22 MΩ` per **G-05**). **PASS**.
- **Buyability & mechanical fit:** **FAIL** on three BOM/footprint items: `VC1–VC4` `0.55 mm` drill (**G-01**), `WIMA MKS2 1 µF 63 V` `5.0 mm` vs `4.5 mm` footprint (**G-02**), and `SW1–SW4` `2MS1` / `DG412DY` / `78L05` / `910 pF 1206 C0G 2%` BOM specs (**G-09**). All other resistor (`E24`/`E96`, including `30 kΩ` `R128`) and capacitor (`2.0 nF`, `220 pF`, `910 pF`, `4.7 nF`) values are standard and buyable.

---

## 5. Task 1 — Complete Part-by-Part Comparison & Departures Table (Channel A + Shared Sections)

Comparison basis: **B2920C** (`Buchla_2920C_200.jpg`, Section C = Channel A; Channels B/C/D add `+30/+60/+90` identically) + Roman's crops (`292C_mode_section_Roman.jpg`, `292C_extra_parts_Roman.jpg`). Historical cross-check: **B2920 (1970-07-01)** is a diode filter with no vactrols (correctly excluded); **B2920B (292B)** uses dual series `VTL2C3`, `741` on `+15/-24 V`, `N5556V`, `ITE4399` JFET follower, DPDT FILT/GATE switch, `R15 = 2.2 MΩ`, `R14 = 15 kΩ`, inverting `IC13` (`-0.67×`), and `2.2 Ω` + `15 µF` supply filters (the `2.2 Ω` value informed §10 F5).

### 5.1 Single Channel (Section C / Channel A)

| B2920C Original (Part / Value / Connection) | This Design (Part / Value / Connection) | Match? | Recorded & Justified in SPEC §5/§10? | Notes / Finding |
|---|---|---|---|---|
| `R1` `10k` pot (`+15` to `0`, wiper -> `R2`) | `RV1` `10k lin` (`3=V+`, `1=AGND`, `2=W_A`, `MP=AGND`) | **Departs** (rail) | Yes (§5, §10 F1) | `V+` is `11.0–11.6 V`, not `12.0 V` (**G-06**). |
| `R2` `150k` (wiper -> `2-11` -> `K1` -> `IC9-2`) | `R2` `120k` (`W_A` -> `SUM_A`) | **Departs** (val, direct) | Yes (§3, §5) | `110 kΩ` recommended (**G-06**). |
| Panel CV banana jack -> `R3`/`R4` | `J2` 3.5 mm jack (`T=CVJ_A`, `TN=AGND`, `S=AGND`) | **Departs** (normalled) | Yes (§5, §6) | Unplugged grounded cleanly. |
| `R3` `470k` (CV jack -> `C1`) | `R3` `470k` (`CVJ_A` -> `CVC_A`) | **Exact match** | — | SPEC §5.1 mislabels as `R5/C2` (**G-14**). |
| `C1` `.002` (2 nF, `R3` -> `2-11` -> `K1` -> `IC9-2`) | `C1` `2n0` C0G (`CVC_A` -> `SUM_A`) | **Exact match** (direct) | Yes (`K1` removed, §3) | — |
| `R4` `100k` (CV jack -> `2-11` -> `K1` -> `IC9-2`) | `R4` `100k` (`CVJ_A` -> `SUM_A`) | **Exact match** (direct) | Yes (`K1` removed, §3) | — |
| `R5 470k`, `C2 .002` [scan `.802`], `R6 100k` (P12-11 remote CV -> `IC9-2`) | **Omitted** | **Missing** (dropped) | Yes (§3, §5) | Remote 300 interface removed; zero audio/CV impact. |
| `IC1` (`K1` pins 6-7-8, `LF13331` local-enable switch) | **Omitted** (shorted direct) | **Missing** (dropped) | Yes (§0, §3, §5) | Panel CV/OFFSET always connected to `SUM_A`. |
| `R7` `10k` (`IC9-3` -> `a`) | `R7` `10k` (`NI9_A` -> `AGND`) | **Exact match** | — | — |
| `IC9` (`TL082/084`, 2=`-`, 3=`+`, 1=`OUT`) | `U1A` (`TL074H`, 2=`SUM_A`, 3=`NI9_A`, 1=`DRV_A`) | **Departs** (IC) | Partial (§5; §10 F9 unverified) | CMOS, `37 nV/√Hz`, RRO, `26 mA` `I_SC` (**G-07**). |
| *None* (Buchla CV unipolar positive) | `D130` `1N4148W` (`A=DRV_A`, `K=SUM_A`) | **Added (`new`)** | Yes (§5) | Essential Eurorack LED reverse-bias clamp. |
| `alt` Roman copy: `100p` (`IC9-2` to `IC9-1`) | `C130` `100p` (`SUM_A` to `DRV_A`) | **Matches `alt`** | Yes (§2 #3, §5, §8.3) | Stabilizes `IC9` at LED turn-on threshold. |
| `R8` `20k` trim (`IC9-2` -> wiper/right -> `R9`) | `RV8` `20k trim` (`1=T_A`, `2=X_A`, `3=X_A`) | **Departs** (series order) | **NO — UNRECORDED** | Swapped order with `R9`; benign/better (**G-10**). |
| `R9` `33k` (`R8` -> node `X`) | `R9` `33k` (`SUM_A` -> `T_A`) | **Departs** (series order) | **NO — UNRECORDED** | Swapped order with `RV8` (**G-10**). |
| `R10` `4.7k` (node `X` -> `N`) | `R10` `4k7` (`X_A` -> `LGND`) | **Exact match** | — | — |
| `D1` `1N5228B` (`A=X`, `K=N`) | `D1` `1N5228B` / `MMSZ5228B` (`A=X_A`, `K=LGND`) | **Exact match** (SMD) | Yes (§5.1) | Soft low-I knee is authentic to 292C. |
| `R11` `470 Ω` (`IC9-1` -> `VC1` LED cathode) | `R11` `330 Ω` 1206 (`DRV_A` -> `LK_A`) | **Departs** (val) | Yes (§5, §10 F10) | Delivers `~15.5–16.7 mA` with `TL074H` (**G-07**). |
| `VC1` dual-LDR vactrol [no MPN on B2920C; hist. `VTL5C3/2`] | `VC1` `Xvive VTL5C3/2` (`1=LK_A`, `2=X_A`, `3=BUF_A`, `4=NA_A`, `5=NB_A`) | **Departs** (modern sub) | Yes (§7.1, §10 F8 open) | `0.55 mm` drill & Pin 1/2 trap (**G-01**); §4.2 spec wrong (**G-08**). |
| Panel `SIG IN` (`1-2`, normalled via `1-13` to P12 remote `SIG IN`) | `J1` 3.5 mm (`T=INJ_A`, `TN=AGND`, `S=AGND`) | **Departs** (normalled) | Yes (§5) | Unplugged grounded instead of remote P12. |
| `R13` `100k` (`1-2` -> `a`) | `R13` `100k` (`INJ_A` -> `AGND`) | **Exact match** | — | — |
| `C3` `1 µfd` (`1-2` -> `IC7-3`) | `C3` `1u` PET film (`INJ_A` -> `INC_A`) | **Departs** (dielectric) | Yes (§5.1) | `63 V` WIMA width `5.0 mm > 4.5 mm` footprint (**G-02**). |
| `R12` `100k` (`C3` -> `a`) | `R12` `100k` (`INC_A` -> `AGND`) | **Exact match** | — | — |
| *None* (`C3/R12` direct to `IC7-3`) | `R150` `1k` (`INC_A` -> `INB_A`) | **Added (`new`)** | Yes (§5, §10 F6) | Recommend `2.2–4.7 kΩ` for clamp margin (**G-12**). |
| `IC7` (`TL082/084`, 3=`+`, 2=`-`, 1=`OUT`) | `U1B` (`TL074H`, 5=`INB_A`, 6=`FB7_A`, 7=`BUF_A`) | **Departs** (IC) | Partial (§5; §10 F9) | See **G-07**. |
| `R14` `15k` (`IC7-1` -> `IC7-2`) | `R14` `15k` (`BUF_A` -> `FB7_A`) | **Exact match** | — | — |
| `alt` Roman copy: `100p` (`IC7-1` to `IC7-2`) | `C131` `100p` (`BUF_A` to `FB7_A`) | **Matches `alt`** | Yes (§2 #3, §5, §8.3) | `-0.08 dB` @ 20 kHz in GATE; improves HF stability. |
| `R15` `15k` (`IC7-2` -> `IC1-2`) | `R15` `15k` (`FB7_A` -> `SG_A`) | **Exact match** | — | — |
| `IC1` pins 2–3, ctrl 1 (`LF13331`, `R15` -> `a` in GATE) | `U5A` (`DG412`, `3=SG_A`, `2=AGND`, `1=GATE_A`) | **Departs** (IC) | Yes (§5.2) | `R_ON` diff `0.05 dB` (negligible). |
| `alt` Roman copy: `220p` + `30k` + `180k` (`IC7-1` -> `IC1-2` & `IC8-2`) | **Omitted** | **Missing** (`alt` dropped) | Yes (§2 #3, §8.3) | Intentionally omitted (causes HF bleed in COMBO). |
| `C3` [duplicate ref] `220pF` (node `A` -> `0`) | `C6` `220p` 1206 C0G (`NA_A` -> `AGND`) | **Exact match** (renamed) | Yes (§3.1, §5.1) | Tolerance spec `2%` scarce (**G-09**). |
| `C4` `.0047` (4.7 nF, node `A` -> `IC2-3`) | `C4` `4n7` 1206 C0G (`NA_A` -> `SC_A`) | **Exact match** | — | Tolerance spec `2%` scarce (**G-09**). |
| *None* (`IC2-3` floats when LOPASS off) | `R151` `4M7` (`SC_A` -> `AGND`) | **Added (`new`)** | **Disputed** (§10 F4a claim wrong) | Loads Node `A` >7.2 Hz in COMBO; raise to `10–22 MΩ` (**G-05**). |
| `IC2` pins 3–2, ctrl 1 (`LF13331`, `C4` -> `IC8-1` in LOPASS) | `U5C` (`DG412`, `11=SC_A`, `10=OUT_A`, `9=LP_A`) | **Departs** (IC) | Partial (§5.2; §10 F4b open) | `25 Ω` vs `~200 Ω` risks `IC8` ringing; add `150–180 Ω` (**G-03**). |
| `R16` `10k` (node `B` -> `IC2-7`) | `R16` `10k` (`NB_A` -> `SS_A`) | **Exact match** | — | — |
| `IC2` pins 7–6, ctrl 8 (`LF13331`, `R16` -> `a` in GATE) | `U5D` (`DG412`, `14=SS_A`, `15=AGND`, `16=GATE_A`) | **Departs** (IC) | Yes (§5.2) | `R_ON` diff `0.15 dB`; `I_S(off)` negligible. |
| `C5` `910pF` (node `B` -> `a`) | `C5` `910p` 1206 C0G (`NB_A` -> `AGND`) | **Exact match** | — | `910p 1206 C0G 2%` scarce (**G-09**). |
| `R26` `4.7 meg` (node `B` -> `a`) | `R26` `4M7` (`NB_A` -> `AGND`) | **Exact match** | — | — |
| `IC8` (`TL082/084`, 3=`+`, 2=`-`, 1=`OUT`) | `U1C` (`TL074H`, 10=`NB_A`, 9=`FB8_A`, 8=`OUT_A`) | **Departs** (IC) | Partial (§5; §10 F4b/F9) | See **G-03** and **G-07**. |
| `R25` `10k` (`IC8-1` -> `IC8-2`) | `R25` `10k` (`OUT_A` -> `FB8_A`) | **Exact match** | — | — |
| *None* (oscillated at `1.22 MHz` per Roman) | `C132` `22p` (`OUT_A` -> `FB8_A`) | **Added (`new`)** | Yes (§2 #2, §5) | Essential feedback zero (`723 kHz`). |
| `R27` `1k` (`IC8-1` -> `2-2` panel `sig out`) | `R27` `1k` 1206 (`OUT_A` -> `OJ_A` -> `J3`) | **Exact match** | — | — |
| `R28` `100 Ω` (`IC8-1` -> P12 `sig out`) | `R28` `1k` 1206 (`OUT_A` -> `OJ2_A` -> `J15` OUT 2) | **Departs** (val & dest) | Yes (§2 #7, §5, §6) | Gives isolated second panel output. |
| `R29` `33k` (`IC8-1` -> ALL bus `a`) | `R29` `33k` (`OUT_A` -> `SUMP`) | **Exact match** | — | — |

### 5.2 Mode Control, ALL Summer, Spares, and Power/Grounding

| B2920C Original (Part / Value / Connection) | This Design (Part / Value / Connection) | Match? | Recorded & Justified in SPEC §5/§10? | Notes / Finding |
|---|---|---|---|---|
| `R17 1M`, `R18 100k`, `R19 1k` (P12-2), `R20 1k` (P12-9), `R21 1M`, `R22 100k`, `R23 470`, `R24 470`, `IC5/IC6` (`74LS05`), panel mode switches & LEDs to `+5` | **Replaced** by `SW1–SW4` (SPDT ON-OFF-ON), `R130–R145` (`10k` pull-downs, `1k5` LED Rs), `D131–D141` (LEDs) | **Departs** (redesigned) | Yes (§0, §2 #1, §5.2) | Fixes `74LS05`/`1 MΩ` bug; lock `2MS3` MPN (**G-09**). |
| `R122 470`, `R123 470`, P12-26 `(remote enable)`, `2-3`, `2-13`, local-enable switch & LEDs (`+5` / `N`) | **Omitted** | **Missing** (dropped) | Yes (§0, §5) | Buchla 300 remote control not used in 3U. |
| `IC13` (`TL082/084`, 5=`+` from 4×`R29`, 6=`-`, 7=`OUT`) | `U4D` (`TL074H`, 12=`SUMP`, 13=`SUMN`, 14=`ALLO`) | **Departs** (IC) | Yes (§3.1, §5) | Unity non-inverting sum; see **G-07** on noise. |
| `R124 10k` (`IC13-6` -> `a`), `R128 30k` (`IC13-7` -> `IC13-6`), `R126 1k` (`IC13-7` -> `2-16 all out`) | `R124 10k`, `R128 30k`, `R126 1k` -> `J13` (`ALL`) | **Exact match** | — | — |
| Unlabeled op-amp doodle (`R30`, `R60`, `R90`, `0`, no values/pins/nets) | **Not built** (`U1D–U3D` spare followers to `AGND`) | **Unreadable / N/A** | Partially (§3.1 mentions numbers) | Cannot confirm intent from scan (**G-14**). |
| *Unused analog switch sections:* none (4×4 = 16 used) | `U5B–U8B` (`DG412` sw 4: `S4=D4=IN4=AGND`) | **Added (`new`)** | Yes (§5.2) | Properly terminated OFF. |
| Power rails `±15 V`, `+5 V` [no entry filter/bypass drawn on B2920C; B2920B used `2.2 Ω 1/2W`, `15 µF/20V`, `9×10 nF`] | `J14` 2×5 `±12 V`, `D142–D143` (`B5819W`), `R146–R147` (`2R2`), `C142–C143` (`22 µF`), `U9` (`78L05`), `C144–C145` (`1 µF`), `D144` (`B5819W`), `C146–C161` (`16×100 nF`), `C162–C165` (`4×100 nF`), `C166–C169` (`4×10 µF`) | **Departs** (Eurorack power) | Yes (§5, §10 F3/F5/F7) | See **G-04** (`C166–C169`), **G-11** (`C162–C165`), **G-13** (`C143`). |
| Grounds `0`/`a` (quiet) & `N` (noisy LED return) | `AGND`, `LGND`, `PGND` joined via `R148`, `R149` (`0R`) | **Matches intent** | Yes (§2 #4, §5, §9) | AC isolation crossed by `C162–C169` (**G-04**, **G-11**). |
| *None* | `TP1`–`TP10` (`V+`, `V-`, `VL`, `AGND`, `LGND`, `PGND`, `X_A`–`X_D`) | **Added (`new`)** | Yes (§3.1) | Helpful for bring-up and knee trimming. |

---

## 6. Recommended Pre-Fabrication Action List (In Priority Order)

1. **Fix `VC1–VC4` footprint (`G-01`):** Enlarge drill to `0.85–1.0 mm`, check pitch (`16–18 mm`) against physical Xvive `VTL5C3/2` samples, and verify Pad 1 (`−` cathode) / Pad 2 (`+` anode) silkscreen markings.
2. **Fix `C3/33/63/93` (`G-02`):** Change BOM to `WIMA MKS2 1.0 µF 50 V` (`4.5 mm` wide) or widen the PCB footprint to `≥5.0 mm`.
3. **Resolve F4b before fab (`G-03`):** Add `150–180 Ω` 0805 in series with `C4/34/64/94` (`SC_x` -> `DG412` pin 11).
4. **Right-size F7 (`G-04`):** Change `C166–C169` to `2.2–4.7 µF` **50 V X7R** 1206 (forbid X5R) and optionally raise `C142` to `47 µF`.
5. **BOM tweaks (zero layout impact):** `R2/32/62/92` -> `110 kΩ` (**G-06**); `R151/153/155/157` -> `10–22 MΩ` (**G-05**); `R150/152/154/156` -> `2.2–4.7 kΩ` (**G-12**); lock MPNs for `SW1–SW4` (`2MS3`), `U5–U8` (`DG412DY-T1-E3`/`DYZ`), `U9` (`L78L05ABUTR`/`LM78L05ACPK`), `C142–C143`, mode LEDs, and allow `1%/5%` on `1206 C0G` `C4/C5/C6` (**G-09**).
6. **Update documentation (`G-07`, `G-08`, `G-10`, `G-14`):** Correct `TL074H` and `VTL5C3/2` specs in `SPEC.md` and `netlist.csv`, record the `R9`/`RV8` swap, and fix the §5.1 `R5/C2` typo and §11 F7 status.
