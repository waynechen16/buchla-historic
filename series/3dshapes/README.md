# Series 3D models

STEP models shared by every module, for parts KiCad's own library has no model for (KiCad 10 ships no STEP for the
WQP-PJ398SM jack, so a board built from the library footprint shows bare pads). A board refers to them relative to its
KiCad project folder (`<module>/kicad/`), so no KiCad path variable is needed:

    ${KIPRJMOD}/../../series/3dshapes/<file>.step

The table of which footprint gets which model, with offset and rotation, is `MODELS` in `series/models3d.py`:

| File | Part | Footprint | Offset (mm) | Rotate (deg) | Made by |
|---|---|---|---|---|---|
| `PJ398SM_WQP518MA.step` | Thonkiconn / QingPu WQP-PJ398SM 3.5 mm jack (body 9 + shoulder 1 = 10.0) | `Connector_Audio:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles` | 0, -6.48, 0 | -90, 0, 180 | from 206's maker model; pins moved 0.87 mm onto the datasheet by `series/gen_step_jack.py` (2026-12-09) |
| `Standoff_SMT_M3_D5.5_L11_Pin4.step` | SMT standoff M3, D5.5 x 11, pin D4 x 1.5 | `Standoff_SMT_M3_D5.5_Pin4` (281) | 0, 0, 0 | 0, 0, 0 | `series/gen_step_standoff.py` |

## Every module

- `gen_pcb.py`: call `models3d.attach(fp)` on each footprint right after loading it (281 does).
- `check_pcb.py`: fail when `models3d.missing(<board>)` is not empty (281 does). Alone:
  `python3 -I series/models3d.py <module>/kicad/*.kicad_pcb`
- A part with no model anywhere: put its STEP here, add a `MODELS` line and a row above.

206 (2026-12-09) and 258 (2026-12-10) take the jack from here too; its fader and toggle models stay in `206/kicad/206.3dshapes/`, where the maker's original jack STEP is kept as the source for `series/gen_step_jack.py`.
