# Optional printed TPU footwear

This bench prototype replaces the visible trainer proxies with enclosed printed footwear shared by Mark 43 and Mark 46. It keeps existing O-series armor, fitting measurements and assembly interfaces. It uses two lapped flexible sole sections, printed links, a vented toe vamp, separate toe bumper and heel cup, independent quarters and a lateral instep release. All parts print full scale on the MK3S+ without support. Keep the original trainer fit available during prototyping.

## Build and check the local package

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
& build/engineering/venv/Scripts/python.exe cad/footwear/build.py --workshop private/FigureReview
& build/engineering/venv/Scripts/python.exe cad/footwear/verify.py --workshop private/FigureReview
```

Set `--workshop` to the local export that owns the fitted `manifest.json` and `armor.glb`. The default is `private/Workshop`. The generator places results under its `Footwear/` folder. Use `--output-dir` to place the same package elsewhere inside the repository's ignored `private/` or `build/` directories. Use `--measurement` for the exact local fitting associated with a different fitted export. `--geometry-only` makes the meshes and paper pack without re-slicing them. `--skip-motion` omits the shell sweep and thumb access test. These are separate quick review modes. The initial enclosed version and the version with more vamp and instep clearance are selectable with `--variant enclosed` or `--variant roomier`. Keep parts from a single output together.

`Footwear-view.json` describes the optional viewer scene. Check its source shape ID and source manifest hash against the base fitted model before loading `Footwear.glb`. Hide the four IDs in `excludedPartIds`, which are only the display trainer proxies C-O08/C-O09. Append `addedParts` to the visible inventory. Those descriptors and the combined and side GLB mesh names agree exactly. Optional `left-assembly-mm.glb` and `right-assembly-mm.glb` remain Z-up in the engineering millimetre frame. The `*-on-suit.glb` files and `Footwear.glb` use the same Y-up meter frame as `armor.glb`, applying the shared `VIEW` transform once. The original armor, fit reports and wearable manifest stay intact.

`Footwear-manifest.json` indexes the 20 full-scale wearable STLs, additional fitting last halves, reusable coupon, printed bed masses and expected spool outlay, effective preset and source hashes. The eight-page Letter packet has two overlapping 1:1 tiles per side, heel and ball landmarks, and a separate crown check. `Footwear-proof.json` records the geometry gates against the actual exported boot meshes and the independently constructed trial foot. `Footwear.zip` contains the full package after slicing. All generated fitted files stay in the ignored destination. The command creates no printer jobs and discards temporary G-code.

## Fit and finish holds

The only footwear inputs in the original form are outer trainer measurements. Check both real feet in their intended socks, trace the outlines at the marked heel centre and ball crease, and record the loaded instep and toe heights. Rebuild the last if these differ. Print and hand-fit the lug coupon before the panels. The molded forepart must flex without the midfoot joint opening or the sole shifting. Fit the independent O shells only after the footwear lugs can be released by hand. Use the lateral end for worn instep adjustment. Expose the covered medial and toe lugs before servicing them. Keep lace tails, shell edges and full tread clear of the bend throughout the motion.

The optional footwear stays on a physical fit and load hold. Confirm practical grip, material behavior, traction and independent sole, foot and shell movement before considering any supervised wear. Keep ordinary shoes available. Use a dry and level floor during the supervised evaluation.

The starting material is Overture matte black TPU 95A, 1.75 mm, 1 kg, SKU `VFTBLK17511`. Its Jan 1, 2027 list price was USD $22.99 before tax and shipping, and its nozzle range is 210–230 °C. The checked 3MFs use 0.20 mm layers, 0.4 mm nozzle, 225 °C nozzle, 50 °C bed, no retraction or Z lift and a 1.2 mm³/s volumetric limit from the Prusa Generic FLEX starting profile. The first-layer, outside perimeter and nominal perimeter speeds are 20, 25 and 45 mm/s before material flow limits. Use the actual spool instructions and test it on the correct sheet. Prusa's textured sheet guidance avoids the separation layer needed for flexible materials on some other surfaces. [Prusa flexible materials guide](https://help.prusa3d.com/article/flexible-materials_2057) [Overture TPU listing](https://overture3d.com/products/overture-tpu)
