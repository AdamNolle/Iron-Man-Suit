# C1 load, carry, and material-cost worksheet

## Current grouped print estimate

The C1 load sheet reads the manifest, grouped plate index, and per-piece slicing report from `private/Workshop/`. This aligned snapshot contains 601 printable parts on 328 verified grouped plates. The common printed base is shared; the Mark 43 and Mark 46 outer kits are alternatives.

| Set | Parts | Plates | Common base | Removable outer kit | Grouped PETG estimate | Grouped print time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Common base | 320 | 161 | 6,709.07 g | — | 6,709.07 g | 682.03 h |
| Mark 43 alternative | 446 | 241 | 6,709.07 g | 3,024.88 g | 9,733.95 g | 995.43 h |
| Mark 46 alternative | 475 | 248 | 6,709.07 g | 3,017.74 g | 9,726.81 g | 993.48 h |

The 9.727–9.734 kg span compares the two grouped print plans. It is not an uncertainty range or a measured carried mass. Grouped PETG includes support and brim as reported by PrusaSlicer. Cleanup can reduce retained shell mass, so weigh the cleaned physical parts.

The isolated per-piece slicer has 601 of 601 matching source-hash records. Its 4,079.11 g support estimate applies to those separate jobs. Isolated jobs have separate support and brim context; do not add their totals to grouped plate totals.

## Stand-free pickup reference

The entry projection follows `cad/suit/entry.py` `open_torso()`: Chest, Reactor, Entry, and Back, excluding WORN parts and `mount=carry`. Abdomen is not part of the reverse-entry lift projection. The reference multiplies nominal CAD volume by the local PrusaSlicer Generic PETG density of 1.27 g/cm³ and assumes 100% solid material. It is separate from sliced consumption and does not predict printed or carried mass.

| Pickup set | Open-torso parts | Open-torso CAD solid reference | Two G49 grips | Combined solid reference |
| --- | ---: | ---: | ---: | ---: |
| Mark 43 | 123 | 1,722.106 g | 19.986 g | 1,742.092 g |
| Mark 46 | 136 | 1,669.846 g | 19.986 g | 1,689.832 g |

Both G49 parts and their CAD volumes are present in this C1 manifest. They are included only in the pickup set. Fit the flexible abdominal and lumbar band after pickup, then remove it before reversing the entry sequence. Those flexible bands have no CAD-solid PETG projection and remain unweighed soft goods. These figures assign no strength, balance, or safe-lift rating.

## Read the mass fields

- **Grouped plate estimate** is the packed plate material plan. It counts each current wearable printable once and includes the support and brim material reported for those plates.
- **Isolated per-piece estimate** reports only matching estimated records. Each part is sliced separately with its own support and brim context.
- **Removable outer kit split** is the shared Common set plus one mark-specific printed set. Mark 43 and Mark 46 are alternatives; do not add both kits to one suit.
- **Physical carry mass** stays unknown until the cleaned printed kit and selected real additions are weighed. No textiles, lighting, wiring, power, joining materials, finish, or hardware mass is inferred from the print estimates.

All mass values use grams, dimensions use millimeters, and print time uses hours. The generator checks manifest and grouped-plate revision agreement, unique plate membership for each printable, plate status/warnings, and slice source hashes when present.

## Physical weighing and cost estimate

No dock, stand, anchor, or ballast is included. No previous clip, battery, webbing, or hardware mass is assumed. Weigh the cleaned printed base and selected outer kit separately. Record actual textile including the flexible abdominal and lumbar band, lighting/wiring/power, selected hardware, and cured finish as separate tare-aware values with date and scale resolution.

There is no verified per-color roll price in this sheet. Material-only cost is:

`grouped grams for that color ÷ 1000 × actual price per kg`

| Filament | Common base | Mark 43 outer | Mark 46 outer | Mark 43 total | Mark 46 total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Black | 181.84 g | 0.00 g | 1.92 g | 181.84 g | 183.76 g |
| Gold | 185.71 g | 1,193.30 g | 398.77 g | 1,379.01 g | 584.48 g |
| Red | 5,726.56 g | 1,605.70 g | 2,378.34 g | 7,332.26 g | 8,104.90 g |
| Silver | 607.16 g | 225.88 g | 227.82 g | 833.04 g | 834.98 g |
| Translucent | 7.80 g | 0.00 g | 10.89 g | 7.80 g | 18.69 g |

This is a filament material estimate only; it excludes tax, shipping, failed prints, test material, coatings, textiles, electronics, and unselected hardware. Add the Common colors to only the selected Mark 43 or Mark 46 kit.

## Rebuild the C1 preview

From the repository root:

```powershell
build/engineering/venv/Scripts/python.exe cad/suit/load_sheet.py `
  --workshop private/Workshop `
  --output-dir private/C1-stage/load-carry
```

This creates the PDF, CSV, and JSON locally under the ignored C1 stage folder. The command reads its selected workshop directory and writes only to `--output-dir`. If a future manifest and plate index do not agree, the generator stops rather than carrying stale figures forward.
