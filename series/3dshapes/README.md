# Series 3D models

STEP models shared by every module. A board refers to them relative to its own KiCad project folder
(`<module>/kicad/`), so no KiCad path variable is needed:

    ${KIPRJMOD}/../../series/3dshapes/<file>.step

| File | Part | Footprint | Offset (mm) | Rotate (deg) |
|---|---|---|---|---|
| `PJ398SM_WQP518MA.step` | Thonkiconn / QingPu WQP-PJ398SM 3.5 mm jack | `Connector_Audio:Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles` | 0, -7.35, 0 | -90, 0, 180 |

The jack model and its placement come from 206 (`206/tools/gen_pcb.py`, `M3D`); 206 still uses its own copy in
`206/kicad/206.3dshapes/`. 281 uses this one since 2026-12-09.
