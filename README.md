# Buchla Historic

A series of Eurorack 3U rebuilds of historic Buchla modules.

| Module | Function | Status |
|---|---|---|
| [206](206/README.md) | Dual three-channel mixer (16 HP) | Schematic, main PCB rev C and lit PCB faceplate rev C (series "score" style) done; not yet fabricated |
| [258](258/docs/SPEC.md) | Dual oscillator (16 HP) | Netlist, SPICE, schematic, panel rev 0.1; PCBs rev 0.1 routed (one control board + two identical VCO cards, 2-layer; the one-side VCO card is the preferred version); panel as a PCB; not yet fabricated |
| [292](292/docs/SPEC.md) | Quad lopass gate, based on 292C (16 HP) | Netlist and schematic rev 0.1 with review fixes; PCB routed with silkscreen; PCB panel; JLCPCB files; not yet fabricated |

## Series conventions

- **Circuit:** topology and component values follow the original schematic. Parts are modern, mostly SMT. Every departure is recorded in the module's SPEC.
- **Power:** ±12 V on a 2×5 Eurorack header (pins 1/2 = −12 V, red stripe side). Each rail has a series Schottky + 10 Ω + 10 µF.
- **Interface:** 3.5 mm jacks. Reference designators start from the original schematic's; new parts are numbered after the original's highest number.
- **Traceability:** every part in the netlist is tagged with the original drawing's year (`1970` for 206, `1977` for 292; 292 also uses `alt` for parts from a later copy of the drawing) or `new` (added).
- **Panel:** the original's proportions and lettering are reproduced at 3U, without Buchla or MEMS trademarks. Panels are 1.6 mm PCBs (the 206 panel: 2.0 mm) in the series style "score" (black mask, ENIG gold art, white silkscreen; see [series/PANEL_STYLE.md](series/PANEL_STYLE.md)): the white silkscreen carries only the original's functional marks; the decoration is copper and gold.
- **Power lamp:** one white 0805 LED on the board behind the panel, under a 2 mm light pipe, at the same panel spot on every module: **(77.5, 109.25) mm** from the panel's top-left corner, near the right edge just above the bottom rail (decided 2026-12-04 for 258, 281 and 292; it clears the lettering on all three). About 1 mA from V+. The 206 has no separate lamp: its slider-slot lights show that it is powered.
- **reference/:** original scans and other people's build documents. They are for local reference only, are not distributed with the project, and are never edited.

## Adding a module

Copy `_template/` to a folder named after the module number and fill in `docs/SPEC.md`. The workflow is: source documents → cross-check discrepancies → netlist and calculations → **spec review** → KiCad schematic → PCB → panel.

Module specs and review notes are written in Traditional Chinese.

## License

Copyright 2026 Wayne Chen.

The hardware designs in this repository are licensed under the [CERN Open Hardware Licence Version 2 – Strongly Reciprocal](LICENSE) (CERN-OHL-S-2.0). This covers the schematics, PCB and panel files, netlists, BOMs, documentation and the generator scripts that produce them. You may study, modify, make and distribute them, but modified versions you distribute must be released under the same licence with their source.

These files are **not** covered by this licence:

- Third-party 3D models such as `*/kicad/*.3dshapes/*.step`. They are the manufacturers' models (Bourns, Thonk, Dailywell, …), included only for KiCad 3D views, and remain under their owners' terms.
- Original Buchla schematics and other people's build documents. They are not in this repository.

"Buchla" is a trademark of its respective owner and is used here only to identify the historic modules these designs are based on.
