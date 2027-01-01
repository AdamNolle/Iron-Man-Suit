# Local suit slicing estimates

`printing.py` chooses a print orientation for one STL. `slice_batch.py` asks PrusaSlicer to estimate each private Common, Mark 43 and Mark 46 part and writes a resumable JSON report. For exported C1 parts, use `--preoriented` to keep the orientation already applied to the STLs. [PLATES.md](PLATES.md) covers the grouped projects and physical fit checks.

## Assumptions

- Printer: Original Prusa i3 MK3S & MK3S+, 0.4 mm nozzle, rectangular bed 250 × 210 mm and 210 mm nominal Z.
- Model envelope: 7 mm clearance at both X edges and both Y edges, giving a 236 × 196 mm usable rectangle; maximum model height is held to 203 mm. The 7 mm edge allowance leaves room for the configured 3 mm brim.
- Slicer profile: built-in `0.20mm QUALITY @MK3`, `Generic PETG`, one extruder, snug supports and 3 mm brim. This is the same starting profile used by the C1 3MF projects. `--support-style grid` and `--support-style organic` run separate comparisons. Read the final grouped layer preview with the selected physical sheet, filament color and spool.
- Orientation score: test dominant face normals, then principal/world-axis fallbacks. Prefer orientations that fit, put a broad face on the bed, reduce downward-facing unsupported area, and keep the Z stack short. Choose the best in-plane hull-edge angle for each candidate. For a shape where no orientation meets the requested envelope, keep its least-overflowing orientation and report the axis overflow.

The optimizer scores geometry. The slicer then estimates actual toolpaths, including supports. A plate within the envelope can still fail sheet adhesion or trap support in a contact surface. Inspect brim, height and short first-layer islands, and review working bores, twist slots, lens seats, tie eyes and plug exits. Hold a part if support cannot be removed by hand after cooling without damaging those interfaces. Oversized parts are reported at their original scale.

## Input and output

Put files directly in these folders, using stable names such as `C-C01.stl`, `43-H10.stl`, or `46-B10A1-L.stl`:

```text
private/Workshop/Print/
  Common/*.stl
  43/*.stl
  46/*.stl
```

The default report is `private/Workshop/slicing.json`. It contains each relative path, STL SHA-256, profile fingerprint, orientation transform and extents in millimeters, bed-fit result, PrusaSlicer time and total filament estimates, warnings, and an aggregate summary. It also estimates support filament by the support extrusion length in G-code, weighted against PrusaSlicer's total filament length and mass metadata; this split is approximate. Keep this output under `private/`; it is local build data.

Toolpaths are created in a temporary directory below ignored `build/printing/`, parsed for their metadata, and deleted as each part completes. Failures are recorded in the JSON and a per-part log under `build/printing/logs/`. A later run retries failed parts and reuses successful estimates only when both the STL hash and complete profile/version fingerprint still match. `--force` skips this cache.

## Run

Use the existing suit engineering virtual environment from the repository root:

```powershell
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py --preoriented --jobs 2 --threads 2
```

Options:

```powershell
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py --dry-run
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py --limit 3 --force
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py --jobs 2 --threads 2
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py --margin 7 --brim 3 --no-supports
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py --support-style organic
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py --preoriented
```

`--dry-run` calculates orientation and bed fit without starting PrusaSlicer. `--preoriented` preserves each input STL's supplied transform and checks only its AABB against the usable bed envelope; its separate flag and orientation revision are part of the cache key. Use it when the source STLs already contain orientation from `orient_for_print`. `--limit` takes the first N input paths in Common/43/46 order. Keep concurrency bounded: at most two parts and four total slicer threads. `--keep-oriented` preserves oriented scratch STL files under `build/printing/oriented/` for preview; they are scratch artifacts and are not inputs to the normal pipeline. `--source`, `--output`, and `--slicer` override the default paths/executable.

`--no-supports` still produces an estimate so you can compare time and grams, but every successful row is marked `manual_review_required`, counted separately, and makes the CLI return exit code 3. There is no print/export-to-device command. Review the support and no-support layer preview, overhangs, wall continuity and islands by hand before adopting a no-support result. An estimate is not a release gate for physical printing.

## Read the result

- Use per-part estimates to find where support is concentrated, the model starts off the bed, contact area is small or the support interface approaches a visible face. `Print-plan.pdf` groups these reviews by plate and gives the estimated time and mass of the grouped jobs. Use grouped totals for buying material and planning time.
- The reports describe model and toolpaths in millimeters. First object height and direct bed bead area do not measure adhesion. The support fraction is estimated from extrusion lengths. Check the actual project preview for each new plate and preserve the printed color, orientation and scale when comparing jobs.
- Print the C1 hand-assembly gauges first on the selected PETG and calibrated sheet. Keep the working seats bare. Successful previews and estimates are followed by a hand check of the real pin, keeper, ties and twist joint on cooled parts.

## Local tests

Tests and fixtures are kept in ignored build output:

```powershell
.\build\engineering\venv\Scripts\python.exe -m unittest build.printing.test_printing -v
```

To exercise the real slicer without private wearer input, generate or place a few disposable sample STLs under `build/printing/<fixture>/Common`, `43`, and `46`, then call `slice_batch.py --source build/printing/<fixture> --output build/printing/<fixture>-report.json`. Verify non-null time and grams, inspect warnings and check that a second identical invocation reports cache hits. This creates only local temporary files and never contacts a printer.
