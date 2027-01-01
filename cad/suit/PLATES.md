# MK3S+ projects by assembly

The plate builder reads the private Workshop manifest and the already oriented STL files under `Print/Common`, `Print/43` and `Print/46`. It groups them by variant and assembly, keeps each part ID in the project and thumbnail, and changes only the rotation about the bed's vertical axis and the translation needed to place it. The private B1 revision contains 496 wearable print files. The calibration and finish projects are separate.

## Build and open

After exporting the current Workshop, run from the repository root with the engineering environment and the installed PrusaSlicer 2.9.8 console. Use `--slicer PATH` for an alternate installation. The run uses at most two console processes and two slicer threads per process.

```powershell
.\build\engineering\venv\Scripts\python.exe cad\suit\plates.py
```

| File | Use |
| --- | --- |
| `private/Workshop/plates.json` | Local manifest revision, profile fingerprint, ordered plate and part IDs, figures and verification results |
| `private/Workshop/Plates/<id>.3mf` | Project with every part on an editable bed and the embedded slicer settings |
| `private/Workshop/Plates/<id>.png` | Top-view preview with part callouts. Use the slicer for layer and support inspection |
| `private/Workshop/Plates.zip` | Verified group projects, thumbnails and index for transfer to another authorized local machine |
| [Finish test project](../finish/finish-test-kit.3mf) | Generic five-piece finish practice kit on one plate |
| [Fit calibration project](../finish/fit-calibration-kit.3mf) | Generic hole card and rail jig on one plate |

Open a 3MF **as a project** in PrusaSlicer. Confirm `Original Prusa i3 MK3S & MK3S+`, a 0.4 mm nozzle, `0.20mm QUALITY @MK3`, `Generic PETG`, snug support and a 3 mm brim. Verify the chosen physical sheet and filament, then inspect the layer preview, support access, brim separation and unsupported edges. Avoid pressing Arrange unless you intend to revise the packed placement. This workflow produces project files for inspection and estimates. It does not send jobs to a printer.

## Packing and validation

The 250 × 210 mm bed uses a 7 mm model margin. The model height limit is 203 mm. The planner rotates the original XY hull through tested 15-degree yaw increments and gives adjacent model rectangles at least 12 mm separation. The nominal 3 mm brims therefore have at least 6 mm of remaining gap between their modeled footprints. Snug supports and skirt still need review. New single-part plates isolate models with a preferred span of at least 145 mm, height of at least 85 mm, or a height of at least 48 mm combined with a footprint of at least 6,700 mm². Smaller new groups contain at most eight pieces. Use the measured runtime in the index when scheduling the longest grouped jobs.

The generator writes the settings explicitly under `Metadata/Slic3r_PE.config`. A plain console `--export-3mf` may leave those settings out. The validation reopens the saved 3MF using `--dont-arrange`, checks the effective printer, filament, brim and support values and confirms every expected object produces a perimeter. It scans actual extrusion moves for XYZ bounds, ignoring the startup purge and other custom commands. It records time and mass from the finished slice. It deletes each temporary G-code file. The optional project export archive is created only after all of its plates and both generic projects verify.

`--plan-only` writes an ignored placement plan without building or slicing projects. `--extras-only` regenerates and verifies the two generic projects. `--force` recomputes validation, keeping the prior placements. `--repack` starts a fresh geometry-only plan. A routine refresh preserves published plates for matching STL hashes and appends plates for new or changed parts. It reuses verified results when the projects and thumbnails still match their recorded hashes, placements, embedded profile and slicer version. New packing decisions are independent of per-part estimate updates. The cache and failure logs live under `build/plates/`. If an input changes, re-export the private STL and its manifest together. The script detects mismatched hashes before packing.

The loopback dashboard can expose only `plates.json`, `Plates.zip`, and the exact `Plates/<id>.3mf` and `Plates/<id>.png` paths referenced in the current index. Each plate includes its mark, region, sequence number, status and source part IDs. Fitted projects and thumbnails stay outside the static dashboard export.
