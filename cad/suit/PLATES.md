# MK3S+ projects by assembly

The C1 plate builder reads the private Workshop manifest and already oriented STLs in `Print/Common`, `Print/43` and `Print/46`. It groups parts by mark, body region and assigned PETG color. It preserves scale and tilt, using rotation around the bed's vertical axis and translation to pack the bed. Each plate index and thumbnail carries matching part IDs. Read the current `wearableParts` count in `plates.json`. The sample beds are separate from the wearable count.

## Build and open

After exporting the current Workshop, run from the repository root with the engineering environment and the installed PrusaSlicer 2.9.8 console. Use `--slicer PATH` for an alternate installation. The run uses at most two console processes and two slicer threads per process.

```powershell
.\build\engineering\venv\Scripts\python.exe cad\suit\plates.py
.\build\engineering\venv\Scripts\python.exe cad\suit\print_book.py
```

| File | Use |
| --- | --- |
| `private/Workshop/plates.json` | Local manifest revision, profile fingerprint, ordered plate and part IDs, figures and verification results |
| `private/Workshop/Plates/<id>.3mf` | Project with every part on an editable bed and the embedded slicer settings |
| `private/Workshop/Plates/<id>.png` | Top-view preview with part callouts. Use the slicer for layer and support inspection |
| `private/Workshop/Plates.zip` | Verified group projects, thumbnails and index for transfer to another authorized local machine |
| `private/Workshop/Print-plan.pdf` | Job order, verified placement thumbnails, review flags and both sample beds |
| `private/Workshop/Print-register.csv` | Fitted part IDs, single-object estimates, actual lace pair counts and bare contact surfaces |
| `private/Workshop/Plate-queue.csv` | Plate sequence, filenames, assigned color, checks and actual print record |
| `private/Workshop/Parts.zip` | Wearable STLs, print packet and both generic 3MF projects |
| [Hand-assembly gauge project](../finish/fit-calibration-kit.3mf) | Printed rear pin and three bores, brow pin and keeper, yoke with tie eyes and matching twist lug and socket sectors |
| [Optional finish test project](../finish/finish-test-kit.3mf) | Crimson, metallic and control tiles plus a clearance gauge and blade |

The print book also reads `slicing.json` from the pre-oriented comparison slices and the C1 lacing records in `Sew-lines.json` and `Stitches.json`. If `Mounting.json` is available it adds the tab trial counts. Re-export and rerun these sources when the fitted geometry changes.

## First print and physical checks

1. Work through the paper fitting before printing gauges or armor. Open `fit-calibration-kit.3mf` **as a project** in PrusaSlicer. Print the whole gauge bed using the actual PETG and sheet planned for your first assemblies. Confirm the rear pin slides into its intended bore, the brow keeper seats, soft ties thread through the printed eyes and the lug twists into its socket by hand.
2. Verify `Original Prusa i3 MK3S & MK3S+`, a 0.4 mm nozzle, `0.20mm QUALITY @MK3`, `Generic PETG`, snug supports and a 3 mm brim. Use a calibrated textured or satin sheet for PETG. Use the cleaning instructions for that sheet and the drying instructions for the actual filament. [Prusa PETG](https://help.prusa3d.com/article/petg_2059) · [Prusa steel sheets](https://help.prusa3d.com/article/flexible-steel-sheets-guidepost_2195)
3. Open the chosen wearable 3MF as a project. Verify the part IDs and spool color against the thumbnail and queue. Keep the saved position, orientation and 100% scale. Inspect the sliced base, brim, first object islands, support access, last layer and functional apertures. A top view shows placement. Use the layer view to check the toolpaths.
4. Check the full moving-bed path, watch the first layer and stop if the brim or support shifts. Let the sheet cool, remove it from the printer and flex it gently to free the parts. Label each piece by ID and side. Peel accessible support and brim by hand. Hold a print if support is trapped or leaves damage on a bore, cord guide, lace opening, clip or lens seat. Review support settings or the orientation with a new slice before retrying.
5. Dry-fit neighbor parts with the printed pins, prefinished ties or removable textile support specified in the build packet. Keep closures, overlaps, slots, lacing and motion seats bare. The optional finish-test bed can compare bare geometry with finished swatches while the wearable assembly stays tool-free. The scripts create local projects and estimates. Print only after inspecting the chosen project on the machine you will use.

## Packing and validation

The 250 × 210 mm bed uses a 7 mm model margin. The model height limit is 203 mm. The planner rotates the original XY hull through tested 15-degree yaw increments and gives adjacent model rectangles at least 12 mm separation. The nominal 3 mm brims have at least 6 mm of remaining gap between their modeled footprints. Snug supports and skirt still need review. The planner puts larger work on dedicated beds, with criteria based on preferred span, height and footprint. Smaller new groups have at most eight pieces. Start with the dedicated trial piece or small job before committing to a long bed.

The generator embeds settings under `Metadata/Slic3r_PE.config`. Validation reopens each saved 3MF using `--dont-arrange`, checks the effective printer, filament, brim and support values, and confirms every expected object produces a perimeter. It scans actual extrusion moves for XYZ bounds outside startup purge and custom commands, records time and mass and deletes temporary G-code. The print book checks archive membership, model object order, profile and preview hashes and each STL hash against the active index. Slice verification covers geometry and toolpaths. Adhesion, support removal, finish and hand-fit still need the real sample prints.

`--plan-only` writes an ignored placement plan without building or slicing projects. `--extras-only` regenerates and verifies the two generic projects. `--force` recomputes validation, keeping the prior placements. `--repack` starts a fresh geometry-only plan. A routine refresh preserves published plates for matching STL hashes and appends plates for new or changed parts. It reuses verified results when the projects and thumbnails still match their recorded hashes, placements, embedded profile and slicer version. New packing decisions are independent of per-part estimate updates. The cache and failure logs live under `build/plates/`. If an input changes, re-export the private STL and its manifest together. The script detects mismatched hashes before packing.

The loopback dashboard can expose only `plates.json`, `Plates.zip`, and the exact `Plates/<id>.3mf` and `Plates/<id>.png` paths referenced in the current index. Each plate includes its mark, region, sequence number, status and source part IDs. Fitted projects and thumbnails stay outside the static dashboard export.
