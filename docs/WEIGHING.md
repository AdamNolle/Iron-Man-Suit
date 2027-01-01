# Suit mass and balance worksheet

The private weighing packet is a planning aid for assembling and balancing the fitted suit and its display dock. Its estimates describe the current workshop revision. They are not physical measurements or a dock load rating.

## Files

- `private/Workshop/Weighing.pdf` is a US Letter packet with regional print estimates, Mark 43 and Mark 46 totals, printed-only torso open/closed centroid comparisons, an assembly scale log, and a dock ballast log.
- `private/Workshop/Weighing.csv` has the same aggregate sections and blank scale fields, plus one private row per fitted printable for isolated-job mass estimates.
- `private/Workshop/Weighing.json` contains the revision, assumptions, source counts, grouped plate totals, per-piece slice estimates, section volumes, and model-derived centroid/balance numbers.

The outputs are ignored private workshop files. Keep them local; do not copy their part inventory or fitted data into public documents.

## Read the mass columns correctly

The worksheet keeps three different values apart:

1. **Grouped plate mass** is the PrusaSlicer filament estimate summed from verified packed plates. It is the batch total for wearable parts and includes the supports and brim reported on each plate. Generic calibration and finish-test plates remain separate.
2. **Isolated per-piece order mass** comes from one PrusaSlicer job for each fitted printable. The per-piece support estimate is recorded separately. The primary **remaining print estimate** subtracts that job's estimated support filament but keeps brim and other printed plastic. It can still overstate polymer left on some cleaned parts. It is an ordered-print estimate, not a scale reading. Isolated jobs use their own brim and supports, so their sum does not reproduce the packed-plate total. Do not add per-piece values to the grouped total.
3. **Solid geometry mass** multiplies fitted mesh volume by the installed PrusaSlicer Generic PETG density of 1.27 g/cm³. This assumes a completely solid mesh. Actual prints use walls, infill, supports, and local reinforcement, so this is a material-volume reference rather than a predicted assembly weight.

Primary whole-variant and torso centroids and side-split values use the support-adjusted remaining print estimate. Support-included centroids and side splits remain in JSON for comparison. The torso calculation includes Chest, Entry, Back, Abdomen, and Reactor printables, but excludes C-R04, C-R05, C-R06, C-R07, C-R71, C-R72, and C-R73 when present. This keeps the cloth-mounted lamp, reactor tray/guard/window, and associated stock fasteners out of the moving dock torso. Weigh the lamp separately at its actual mounting location. The rear-open comparison applies the fitted 94° left/right wing transforms; the modeled remainder stays constant while its centroid shifts.

Coordinates use the fitted GLB frame: +X is wearer left per `cad/suit/fitting.py`'s `SIDES` mapping; -X is wearer right; +Y is height; +Z is forward. In a front view, wearer left appears on the viewer's right. Confirm the handedness while holding the actual assembly before using a balance figure to place ballast. Centroids use each closed mesh's volume centroid, with a mesh-centroid fallback for non-watertight parts.

## Record actual masses

Use a scale with enough capacity for the assembled item and note its resolution, tare, and date. Weigh the actual assembled parts in a repeatable order:

- Printed parts after support and brim removal.
- Removed support/brim waste, if useful for comparing against the slicer estimate.
- Joining hardware, rails, hinges, fasteners, buckles, and other metal stock.
- Battery, lighting, wiring, controller, switchgear, audio hardware, and a temporary lamp.
- Undersuit, straps, foam, fabric, and other soft goods.
- Filler/primer separately from color/clear finish, before and after the intended process has cured.
- Dock/stand without costume, the costume load, and each ballast item as separate readings.

Avoid double-counting an item across CSV categories. Use the dock log to record the stand's mass, actual support readings at consistent points, panel-open state, ballast mass and location, and observed movement. The forms do not assign a trial weight or allowable load. A physical stand and assembly test is still required.

The printed-only suit and torso centers omit physical fasteners, joining materials, electronics, clothing, finish, and ballast. They do not predict wearer balance, fit, stability, structural capacity, or real dock behavior.

## Regenerate

From the repository root, run:

```powershell
build/engineering/venv/Scripts/python.exe cad/suit/load_sheet.py
```

The script reads the fitted `manifest.json` and `armor.glb`, per-piece `slicing.json`, and packed `plates.json`. It checks that the manifest and grouped plate revisions match, every packed plate is verified without warnings, each printable has exactly one grouped plate and one current slice record, and the grouped counts match the fitted printable count. It writes PDF, CSV, and JSON in ignored `private/Workshop/` and stores review renders under ignored `build/weighing/`.
