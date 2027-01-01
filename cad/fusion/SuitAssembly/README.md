# Fusion suit mesh assembly

This Fusion desktop script imports every `printable: true` item from the local
`private/Workshop/manifest.json`. It preserves each STL's triangles, imports
the unitless STL explicitly as millimeters, and places a part component with
the inverse of that item's `printPose`. The resulting tree is grouped by
`Common`, Mark `43` or Mark `46`, then region, with one named mesh body per
piece. Common and Mark 46 start visible; Mark 43 starts hidden.

The manifest's STL SHA-256, source print-pose bounds, imported Fusion bounds,
and inverse-pose model bounds are checked for every piece. On a complete run,
the script exports a local Fusion archive to
`private/Workshop/SuitAssembly.f3d` and writes item-by-item evidence to the
ignored `build/workbench/fusion-suit.json`. A failed run leaves the report with
per-item errors and does not claim success. Geometry stays mesh reference
geometry: this script does not add parametric features or change tessellation.

## Run in Fusion

1. Keep the repository and its ignored `private/Workshop/` folder on this PC.
2. In Fusion, open **Utilities → Scripts and Add-Ins → Scripts**.
3. Add or select this folder: `cad/fusion/SuitAssembly`.
4. Select **SuitAssembly** and choose **Run**. Fusion may take several minutes
   to import the complete current printable set.
5. Review `build/workbench/fusion-suit.json`. Confirm `success` is true,
   `importedParts` equals `expectedPrintableParts`, and each entry has
   `fusionImportBoundsErrorMm` at or below 0.1 mm. Open the local
   `private/Workshop/SuitAssembly.f3d` archive to inspect the named hierarchy
   and initial visibility.

This script creates a new unsaved Fusion document, exports only to the local
archive path above, and closes its working document without saving it as a
separate cloud document. It does not invoke a printer, access the network, or
modify source STL files.
