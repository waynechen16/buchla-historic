# Buchla Historic

A series of Eurorack 3U rebuilds of historic Buchla modules.

| Module | Function | Status |
|---|---|---|
| [206](206/README.md) | Dual three-channel mixer (16 HP) | Schematic, main PCB rev B and PCB faceplate rev A done; not yet fabricated |

## Series conventions

- **Circuit:** topology and component values follow the original schematic. Parts are modern, mostly SMT. Every departure is recorded in the module's SPEC.
- **Power:** ±12 V on a 2×5 Eurorack header (pins 1/2 = −12 V, red stripe side). Each rail has a series Schottky + 10 Ω + 10 µF.
- **Interface:** 3.5 mm jacks. Reference designators start from the original schematic's; new parts are numbered after the original's highest number.
- **Traceability:** every part in the netlist is tagged `1970` (original schematic) or `new` (added).
- **Panel:** the original's proportions and lettering are reproduced at 3U, without Buchla or MEMS trademarks.
- **reference/:** original scans and other people's build documents. They are for local reference only, are not distributed with the project, and are never edited.

## Adding a module

Copy `_template/` to a folder named after the module number and fill in `docs/SPEC.md`. The workflow is: source documents → cross-check discrepancies → netlist and calculations → **spec review** → KiCad schematic → PCB → panel.

Module specs and review notes are written in Traditional Chinese.
