# C1 soft torso carrier

The Mark 43 and Mark 46 share a removable front and two independent rear side assemblies. Each side has a padded G43 backing, a 50 mm shoulder riser, a 25 mm lower sling and one hinged leaf. The front has two red upper G53 peels and two red lower G54 peels. The abdomen and lumbar armor use a separate soft band. Lights, leads and banks stay on the wearer.

## Fit sheets and finished textile order

Use the fitted `private/Workshop/Carrier.pdf` for the actual joint views, sleeve paths, carry diagram, release order and checks. Use `Carrier.csv` to specify finished lengths to a supplier. The width, provisional route and reserves are in millimeters. Route references are modeled chords or sampled centerlines and allowances are preparation estimates. Check each route with string on the supported assembly, including padding, fabric thickness, ties and fold locations. Enter actual lengths separately. Size the hips and preserve at least 150 mm of usable belt adjustment until the seated waist is remeasured.

- Order prefinished low-stretch polyester webbing, soft braided ties, smooth fabric guide sleeves, padded sleeves, removable textile keepers and matched hook-and-loop fabric closures. A made-to-length backing can arrive with finished edges, captive fabric loops and closure faces. Source these features on the ready-made piece itself, with terminations prepared before hand assembly.
- The upper peels use 50 mm textile tabs and matched fabric faces. The lower peels and G49 carrying folds use 25 mm textile. The two P16 apron tabs use their own 12 mm grips. The two P17 handles use separate 25 mm belt peels. The chest release has four complete peel connections. Keep their red ends free even when the rest of the slack is parked.
- Use the 2 mm soft ties through the existing stile slots and G31/G32 flag eyes. Broad 25 mm and 50 mm webbing lies across the soft backing and bears on the padding. Use the part-specific pair positions in `Stitches.pdf` for the separate 2 mm base ties and 1 mm registered trim ties. Use `Mounting.pdf` for the prefinished textile pocket or tab method on trim without those eyes.
- Use printed pins, sleeves, stays, stops and grips, with removable textile capture and folds. Optional finish stays clear of hand interfaces, eyelets, optical seats and guide surfaces. Mechanical assembly uses the existing printed features and finished soft goods.

## Make the three sections

1. **Front.** Use the reversible soft backing for C02 shoulder yokes, C04 side carriers, C05 covers and the chest shell. Clip the G53 and G54 red tongues onto the front's own backing through the printed grips. Leave the matching soft closure landings on their corresponding side modules. Orient the overlap so normal support pulls along the contact face and the free end lifts it forward. Keep the chest opening free of the independent light bib.
2. **Side modules.** Fit each broad padded R1 shoulder support and R3 underarm return to its own G43 sling behind G40. Seat fixed G01 and G11 in G03. Seat moving G02 and G12 in G13. Capture the parts with the separate soft R4 and R5 ties through the printed slots. Fit the printed G31 and G32 pins by hand and tether each flag to its fixed side. Keep textile away from barrel ends, horns, stop faces and the two moving lines.
3. **Guide and guard.** Run G71 from the lower G02 eye over its smooth molded G01 post to the ribbed G51 OPEN grip. Run G72 from the upper G02 eye over its own post to the smooth G52 CLOSE grip. Route each cord through its own stationary sleeve on G43. Keep each end clear of the moving throat and arrange easy pay-out of the idle line. Fit the G44 hard guard and a compliant guard with its fixed edge on the stationary backing and its other edge free over the hinge. Limit opening with an independent R7 nonelastic stop between the two local supports. Confirm its real span open with the wing supported.
4. **Detail the removable backing.** Put the fabric pockets for G46/G47 deflectors, G48 rail and other trim on the assigned stationary backing. Keep moving fins on their own leaf or lower carrier. Leave every working seam clear. Park separate tails at their own side, with clear exits for G51/G52/G49. Check the front peels before any trim is captured.

## Pickup and manual release

- **Stand-free pickup.** With both leaves open, route each continuous 25 mm carry strip from its own G43 through G47. Fold the free end through G49. Hold the folded textile itself with bare hands. Aim for the modeled 180 mm hand-grip radius from the G47 textile exit. Leave the folds open for immediate release by hand. Lift the bare torso into the shoulder pads with a helper. Lower the arms, park both G49 folds on their own G47 and close the leaves with the smooth pulls. Fit the separate abdomen/lumbar band afterward.
- **Standard exit.** Remove the abdomen/lumbar band and other bulky pieces. Open both rear leaves, redeploy the open G49 folds, reverse the pickup and set the empty torso down with a helper. P16 apron and P17 belt remain independent of the upper carrier and its release train.
- **Jammed rear.** Peel both lower red G54 ends first, then both upper red G53 ends. Move the chest straight forward and clear of the lamp bib. Raise the arms forward about 75 degrees and let the left and right modules separate horizontally. Each one carries its own G43, wing, guards, G51/G52 and G71/G72. Any cord, belt, loose tail, guard or light lead that tethers a separated piece calls for a revised textile route.

Test the complete hand assembly and all four peels on a padded dummy with representative printed mass, including a stalled left wing, stalled right wing and both stalled. Sweep the independent lines while the opposite line can return. Check carry balance, fabric migration, sharp edges, the opening stops and the normal exit. Repeat with a helper before wearing and for both marks. The geometry and length estimates do not measure seam strength, loaded peel force, padding compression or fatigue.

## Replay

Generate the current C1 fitted Workshop manifest and entry and escape studies first. Run from the repository root.

```powershell
.\build\engineering\venv\Scripts\python.exe cad\carrier\carrier.py
```

The script checks the live assembly landmarks against the Workshop export and writes the fitted PDF and CSV locally. Use `--output private/C1-carrier-trial` to write a proof to a separate private folder.
