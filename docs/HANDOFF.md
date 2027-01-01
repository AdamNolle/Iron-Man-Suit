# Current handoff

Updated January 1, 2027

**Prototype only.** Both marks have digital assemblies. No complete print, wearer fitting, verified escape or walking trial has taken place. Start with the paper gauges and a second person nearby. Keep the lift-up faceplate unpowered. Remove display lenses before any fitting. Stop a trial immediately if sight, breathing, cooling, balance or removal is compromised.

## Which dashboard

- [GitHub Pages](https://adamnolle.github.io/Iron-Man-Suit/) uses the independent display form from `cad/suit/display_form.py`. This is the public repository. It includes blank templates. Completed sheets, measured bodies, scans, fitted CAD, photos, G-code and workstation configuration must stay local. Keep the local and public output directories separate when rebuilding.
- [Local workbench](http://localhost:48046/) can show the private assembly. Check the data source in **Fit** before comparing shapes. Start it using the [workbench instructions](WORKBENCH.md). Browser progress belongs to that browser and origin. Export the log before switching devices.
- Full suit, Portrait, Helmet and Rear ¾ share registered room cameras with **Live 3D**. Select a piece in the render or turn the model in Live 3D. In **Fit**, use **Size** for model extents in millimeters. Straight views also have rulers. These values describe the current model and pose. The open visor, rear entry and apron views are inspection configurations. Eye and palm light effects in a still are illustrative.
- The sample viewer and local study use different geometries. A fitted release must be checked and regenerated independently. The staged photograph is a presentation of the assembly revision that generated it. It cannot certify a later CAD change.

## Fit and mechanical direction

1. A completed workbook has been received. Keep an immutable original under the ignored `private/` directory and preserve the mapping from workbook fields to model dimensions. Measurements are in millimeters. Record clearances, foam, shell wall and fitting choices separately.
2. Favor tape lengths and circumferences. Exclude the shorts flare and other scan artifacts. Use paper trials for the unresolved shoulder, upper arm, forearm and ankle landmarks. The seated waist still needs remeasurement. Keep the belt adjustable.
3. Share the base parts between Mark 43 and Mark 46. Use separate shoulder, chest, helmet and limb panels where the two designs differ. Printed fittings should release by hand. Real soft garments and removable electronics are allowed.
4. Target the 250 × 210 × 210 mm Original Prusa i3 MK3S+ envelope. Recheck every changed bed with the intended profile, supports and brim. Check a finish coupon and the tolerance gauges before a large run.
5. The wearer should be able to open the back from the front without a stand, including with the battery disconnected. Check releases on a bench before any supervised fitting. The apron detaches independently. Remove the belt before testing sitting.
6. Start on ordinary trainers. The optional [printed footwear](../cad/footwear/README.md) is a separate bench study. Its slicing and static checks do not establish flex life, grip, retention or suitability for walking.

## Work completed and checks

- The workbench has a part index, finish notes, per-part tracking, measured and sample review paths, a printed shoe study, motion controls and Blender Cycles images. The full assembly view uses an original room with a physical floor, a shared projection and a neutral lighting option.
- The project has run OpenSCAD parts, native Fusion interface exports, a Blender 5.3.1 scene, PrusaSlicer studies and KiCad checks on the removable lighting design. Recheck the fitted Fusion import after changing the shell meshes. The computer tests cannot establish strength or thermal safety.
- The project MCP, Kinectic and Headroom answered local checks. Voice uses a local Ollama persona with push-to-talk. Releases and electrical disconnects always operate independently of voice. Keep local network details out of the repository.
- The Pages build is restricted to the sample site. Run `python tools/check_pages.py` and the workbench tests, inspect what Git stages and review the asset source before every publication. Public repository history was reviewed before the visibility change.

### January 1 visual and clearance checks

- Regenerated the independent display model, including upper arms, collar, helmet, gauntlets and textile ankle returns. Kept the sample scene independent of the fitting. Sampling with the two suit switches, desktop and phone viewports and four room images returned the correct IDs for all 16 picks. The reviewer also exercised Size and checked narrow views down to 320 px.
- The private collar follows the shirt during pickup. The collar, shoulder pads and clavicle guards are pre-worn. The same list is used for the entry and load studies. Both suits cleared the first 21 pickup stations. The helmet grip, visor motion, cap returns and release access still need the detailed checks and then a real bench test.
- CAD and workbench tests passed. The sample photos show an intermediate revision. The subsequent fit changes and knee channel study need a fresh export before relying on the part sheets.

## Next actions

The current assembly is still being refined. Check the open areas at the collar, elbow, hip and knee from several angles. Recheck hard parts against the body during reaching and the visor pull. Preserve finger access to both releases. Repeat the movement, connection, build plate, support and fit studies on the same geometry revision. Then refresh both photographs and the build estimates. Earlier estimates and older mechanism instructions are provisional.

## Continue on another computer

Clone `https://github.com/AdamNolle/Iron-Man-Suit.git`. For a clean existing checkout use `git pull --ff-only`. Read [README](../README.md) and [the project log](CHAT.md). The checkout can show the example without any personal data. Only move private work through a separate, private transfer if a fitted build is needed.

## Rebuilding the blank templates

The source is the `sheets` array in [fit/measurements.html](../fit/measurements.html). Run the optional scripts from the repository root. Both write to ignored `build/` paths. Review the results before replacing the distributed templates.

- `node tools/build-pdf.cjs` uses `playwright-core` (tested with 1.66.1) and a Chromium browser. Set `CHROMIUM_PATH` to the browser executable if needed. It creates the blank PDF, tests narrow and wide layouts, validates input and checks the JSON round trip. The filled test PDF contains synthetic data only.
- `node tools/build-workbook.mjs` needs a Node environment with `@oai/artifact-tool` available, such as the Codex spreadsheet runtime. It exports a blank XLSX, reopens it, checks names and counts, renders the tabs and tests progress formulas in memory. The committed workbook opens in Excel without those dependencies.
