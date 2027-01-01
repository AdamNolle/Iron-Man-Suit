# C1 hand-pin visor pivot

The C1 trial replaces the two M3 screw-and-nut axles with printed PETG hand pins and removable pinch keepers. Each side keeps the existing H31 crown support and H32 peel-away visor arm. H33 is the pin; H34 is its retainer. The mechanism has no metal hardware, tool-operated fastener, detent or motor. It does not form a rigid ring around the head.

## Parts and nominal fit

| ID | Qty | Part | Nominal detail |
| --- | ---: | --- | --- |
| H31 | 2 | Crown support fixed to H04 | Existing conformal support; 4.1 mm pivot bore |
| H32 | 2 | Lift arm attached to H10 | Existing peel-away arm; 4.1 mm pivot bore |
| H33 | 2 | Printed axial hand pin | 3.5 mm journal, 2.7 mm keeper groove, 10 mm hand head |
| H34 | 2 | Open C-shaped pinch keeper | 3.1 mm inside diameter, 1.6 mm thick, pinch tabs |

The pin has 0.30 mm nominal radial clearance in the H31/H32 bores. The keeper has 0.20 mm radial clearance over the pin groove and 0.20 mm radial shoulder engagement. Its 2.7 mm mouth is narrower than the 3.5 mm pin shaft, so installation and removal require keeper flex. The pin has a 0.25 mm thrust land inside the nominal 0.6 mm yoke gap, leaving 0.35 mm axial clearance. These are CAD dimensions; confirm the actual printer’s hole and flex behavior with the coupon before making wearable parts.

## Printing and assembly

Use the project’s Generic PETG, 0.4 mm nozzle and 0.20 mm layers. Print each part as one solid. H33 prints standing on its broad pin head with the journal vertical; the current snug-support slice estimates about 0.069 g of support per pin. H34 prints flat on its 1.6 mm face with no support. H31 and H32 retain their current print datums. The latest coupon slice completed all eight left/right H31–H34 STLs inside the MK3S+ envelope with no warnings; H31, H32 and H34 had zero estimated support. Inspect the pin and keeper for clean perimeters, a fully open keeper mouth, and no fused clearance. Remove H33 support without scraping its journal, land or groove.

Make a C1 trial set before final parts. The script exports left and right `sample-C-H31-*.stl` through `sample-C-H34-*.stl` files and writes a digital report under ignored `build/visor-test/`:

```powershell
build/engineering/venv/Scripts/python.exe cad/suit/visor_trial.py --output build/visor-test
```

On the coupon, slide the H33 pin through H31 and H32 without forcing the yokes together. Check for smooth motion without rubbing the pin head or clip. Press H34 over the reduced groove until it seats; its tabs must remain reachable. Remove it by pinching the tabs and lift the H33 head out by hand. Do not pry against the helmet shell. Reject a keeper that cracks, needs a tool, or takes a permanent set. Check for looseness and keeper retention after repeated cycles; no cycle-life result is available yet.

Assemble both sides with H31 on the crown supports and H32 fitted to the faceplate pivots. Insert H33 from each outside face, then fit H34 on the inside shoulder. Check that neither keeper nor pin end touches the wearer. With the helmet on a stand, move the faceplate slowly through the full 0–102° sweep and check the 43 and 46 faceplates individually.

## Soft faceplate release

Keep the faceplate’s front safety release soft and pre-cut. Fit a thin compliant pad to the H32-to-H10 contact footprint and use a matching hook-and-loop peel patch there. Trace the fitted footprint on paper, cut the patch to that outline, and keep its edge clear of the faceplate seam and the H10 sight openings. Peel the front free by hand for emergency removal; the rotating arms remain attached to the crown. Do not connect the two sides with a strap or rigid head ring. Verify that the release works with the faceplate closed and partly raised, and that the loose faceplate can be held safely before use.

The H31-to-H04 support also needs a compliant layer matching its conformal pad. Keep this backing soft, inspect it for peel or compression set, and do not use a rigid shim that can bridge the shell and support. No adhesive or backing strength has been physically established.

## Digital check and limits

`visor_trial.py` builds the fitted geometry from the local fit and a separate synthetic DisplayForm, then checks the full range at 3° intervals including both endpoints. The C1 run found no unexpected overlap; minimum non-pivot gaps were 2.79 mm in the private Fit and 5.85 mm in DisplayForm. The H31–H34 pivot members had zero measured pairwise overlap at rest on both forms. These figures describe the meshes only. They do not account for print shrink, elephant foot, paint, padding compression, wear, hand force, or a wearer moving inside the helmet.

Print and fit a coupon before printing final parts. Then inspect both marks with the actual faceplates and soft release patches. Recheck the sweep after finishing and after repeated hand-release cycles. Stop if the faceplate binds, the keeper can be dislodged during ordinary handling, a printed edge contacts the wearer, or the soft release cannot be reached and peeled by hand. This costume mechanism has no protective rating or tested load capacity.
