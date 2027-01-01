# PETG engraving coupon

Print two identical **74 × 50 × 2.4 mm** coupons before printing the detailed armor. Leave one bare and prime the other. The pattern tests the same chamfered recesses used on the suit. A clipped corner identifies the top right. Use the numbered diagram to identify each cut.

PrusaSlicer 2.9.8 estimates **20.06 g of PETG and 1 hour 29 minutes** for the pair.

- [Two-up PrusaSlicer project](engraving-coupon-mk3s.3mf)
- [Single flat STL](engraving-coupon.stl)
- [Slice proof and filament estimate](slice-proof.json)

![Numbered engraving coupon with four lines, three ribs, three hex cells and two blind seats](engraving-diagram.svg)

| Mark | Feature to compare | Nominal design dimensions in mm |
| --- | --- | --- |
| 1 | Fine line | 1.15 wide × 0.40 deep |
| 2 | Typical panel seam | 1.45 wide × 0.40 deep |
| 3 | Wider seam | 1.80 wide × 0.40 deep |
| 4 | Broad seam | 2.20 wide × 0.50 deep |
| 5 | Three ribs | 1.80 wide × 0.49 deep, 4.50 pitch |
| 6 | Three honeycomb cells | 7.20 corner to corner, 0.32 and 0.38 deep on upper row, 0.46 deep below |
| 7 | Two blind seats | Outer diameters 7.40 and 9.20, shallow rings with hexagon centers |

## Print and compare

1. Open the 3MF in PrusaSlicer. Check **Original Prusa i3 MK3S & MK3S+**, a **0.4 mm** nozzle, **0.20 mm QUALITY @MK3** and **Generic PETG**. Keep both coupons flat, recesses up. The project uses the suit's 3 mm brim and snug support settings. Inspect the top layers in Preview before printing.
2. Use the PETG, sheet and conditions intended for the suit. Let the sheet cool before lifting the prints. Keep the left coupon bare. Apply the intended primer to the right coupon using the product instructions, including its ventilation, flash and cure times. Keep the recesses free of sanding and fillers during the first comparison.
3. Compare under a light held low across the surface, then under the lighting expected for the suit. Trace each line by eye through its angled end. Check that all three ribs remain separate, each cell has a continuous rim and each ring is distinct from its hex center. Take a photo with the two coupons side by side or record the narrowest accepted line on paper.
4. Apply the intended color and clear coat to the primed coupon only after the primer comparison. Use the same test once the full finish has cured. If a detail bridged while bare, inspect the sliced layers and the printed surface. If primer or paint hid a detail, repeat on another coupon using the coating maker's coat schedule and compare again before finishing armor.

## What the slice check covers

The generator reopens the saved 3MF, checks the effective printer and material profiles and reads the classified extrusion moves. It checks for a filled top witness next to the cuts and an open recess above each floor. It records the highest sampled lower layer that fills at least 75% of the floor. The estimate uses a 0.45 mm trace footprint. PETG flow, primer buildup and the appearance on curved or tilted armor still need a physical print. The proof retains no G-code.

To regenerate with the promoted machining engine, run this from the repo root in the engineering environment.

```powershell
build/engineering/venv/Scripts/python.exe cad/detail-test/build.py
```

During development, add `--engine build/engineering/study` to select the matching experimental machining engine. The STL and 3MF are generic and contain no fitting measurements.
