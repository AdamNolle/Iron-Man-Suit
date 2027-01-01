# Local suit slicing estimates

`printing.py` chooses a print orientation for one STL. `slice_batch.py` applies it to the private Common, Mark 43 and Mark 46 STL folders, asks the installed PrusaSlicer to estimate each part, and writes a resumable JSON report. It does not send anything to a printer.

## Assumptions

- Printer: Original Prusa i3 MK3S & MK3S+, 0.4 mm nozzle, rectangular bed 250 × 210 mm and 210 mm nominal Z.
- Model envelope: 7 mm clearance at both X edges and both Y edges, giving a 236 × 196 mm usable rectangle; maximum model height is held to 203 mm. The 7 mm edge allowance leaves room for the configured 3 mm brim.
- Slicer profile: built-in `0.20mm QUALITY @MK3`, `Generic PETG`, one extruder, grid supports, 3 mm brim. `--support-style snug` and `--support-style organic` select PrusaSlicer's alternate support styles for measured comparisons. Support is enabled by default; review every support-heavy shell before printing.
- Orientation score: test dominant face normals, then principal/world-axis fallbacks. Prefer orientations that fit, put a broad face on the bed, reduce downward-facing unsupported area, and keep the Z stack short. Choose the best in-plane hull-edge angle for each candidate. For a shape where no orientation meets the requested envelope, keep its least-overflowing orientation and report the axis overflow.

The optimizer is a fast geometric estimate, not a support-path or adhesion simulation. A part can fit by its STL extents and still be a poor real print because of support access, brim, cable clearance, bed texture or the wearer's intended seam. Inspect the actual preview before printing. Oversized parts are reported; they are not scaled or split automatically.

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
.\build\engineering\venv\Scripts\python.exe cad\suit\slice_batch.py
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

## Local tests

Tests and fixtures are kept in ignored build output:

```powershell
.\build\engineering\venv\Scripts\python.exe -m unittest build.printing.test_printing -v
```

To exercise the real slicer without private wearer input, generate or place a few disposable sample STLs under `build/printing/<fixture>/Common`, `43`, and `46`, then call `slice_batch.py --source build/printing/<fixture> --output build/printing/<fixture>-report.json`. Verify non-null time and grams, inspect warnings and check that a second identical invocation reports cache hits. This creates only local temporary files and never contacts a printer.
