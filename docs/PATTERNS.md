# Private full-size practice patterns

`private/Workshop/Patterns.pdf` contains full-size US Letter pages developed from the locally fitted Mark 43 and Mark 46 CAD assembly. Small patterns share sheets at true scale; larger patterns use tiled pages. The set includes accepted digit fit samples, modeled soft textile pieces, overlays, and segmented armor practice blanks. A matching `Patterns.zip` contains one true-size millimeter SVG for each included part. `Patterns.json` records the private part inventory, PDF page numbers, tile counts, distortion metrics, and panels skipped by the flattening checks. These outputs remain under the ignored `private/` folder.

## Rebuild

From the repository root in PowerShell:

```powershell
build\engineering\venv\Scripts\python.exe cad\suit\patterns.py
```

The builder reads `assembly()` and its default local fitting and reference scan. Optional `--fit PATH` and `--scan PATH` arguments select other private inputs. Output paths can be changed with `--pdf PATH` and `--zip PATH`. The code only reads the local assembly inputs and writes the named pattern outputs; it does not alter CAD or printer files.

## Print and assemble

Print PDF pages at **100% / Actual size** with “fit to page” disabled. Measure the 100 mm bar on each page before cutting. Follow the part ID and tile coordinates in the page header. Multi-page patterns are cut at the page boundary and aligned by matching adjacent tile edges. Keep the small alignment information and part labels until the pattern is taped together.

Start with the fit samples and soft textile pieces. Cut paper, thin card, or fabric only after confirming the scale bar. Multi-page tiles have 10 mm overlap; align the matching `+` marks and the pattern outline before taping. Treat armor patterns as flat practice blanks for seam, coverage, and mounting checks. A surface with compound curvature cannot become a rigid flat sheet; the flat drawing is a development of the triangulated CAD surface and does not claim that paper or fabric will reproduce the shell's shape when laid flat. Use a pattern only for the purpose named on its page and confirm it against the corresponding CAD part before making material.

## Flattening checks

The builder uses the CAD panel's paired surface vertices and `uv_faces` triangle topology. It averages each inner/outer vertex pair to get a reference mid-surface, then solves a least-squares conformal map from the 3D triangle metric. Every candidate is checked for absolute 3D-edge to 2D-edge strain, triangle area strain, flipped triangles, and overlap between non-adjacent flattened triangles.

Fit samples and soft textile pieces use limits of 5% edge-strain 95th percentile, 10% maximum edge strain, and 8% area-strain 95th percentile. Armor overlays and segmented armor practice blanks use 8%, 12%, and 15%, respectively. All pattern classes also require no more than 1% flattened overlap and zero flipped triangles. Candidates beyond their limit are omitted from the cut pages and listed with the reason and measured values in `Patterns.json`. These limits bound local metric distortion; they do not replace a taped fit check, material test, or review of the full 3D shape. `Patterns.json` is private because its exact outlines and dimensions come from the local fitted assembly.
