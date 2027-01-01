# Fit the torso accents by hand

The supplier cut paths and paper guides follow the same exterior development as Patterns. Look up the printed parent ID before fitting. An SVG ending in “cut” contains the actual accent outlines for the supplier. A matching “guide” adds the panel silhouette, current apertures and a 50 mm scale bar. Print the guide at actual size or tile it at 100% on ordinary paper. Measure the 50 mm bar against a rule before aligning the guide. The PDF maps each finish to its parent and labels its drawing scale.

## Shared-shell accents

Use removable, pre-cut matte adhesive film for Mark 43 Pewter steps on C-A01, C-A02 and C-A03 and Mark 46 pale discs on C-B02-L/R. The physical abdomen and rear hosts stay common. Apply the accent only on its designated mark. Peel it off to switch the common shell. A replacement piece may be needed after peeling. Do not apply permanent color to a common host at these positions.

ORACAL 631 is one commercial material to bench-test, sold as a 3 mil film with a water-based removable adhesive. Its published use is primarily flat, short-term graphics. The supplier lists color 074 Silver Grey and 056 Ice Blue. Ask for small swatches on the actual red finish before committing to those colors. Request one made-to-order, weeded sample set on a release carrier. Finish and compound curve adhesion must be checked before putting the film on the fitted suit. This project does not claim residue-free removal from painted PETG or repeated reuse. [ORAFOL Americas ORACAL 631 specifications](https://www.orafol.com/en/americas/products/oracal-631-exhibition-cal).

1. Start with the specific plate off the body. Align the paper guide to its outer profile and at least two existing panel features. Hold the unpeeled supplier carrier over the mark. Reject a footprint that wrinkles, bridges a forming gap, approaches an opening or moves with the paired seam.
2. Peel back the carrier from the center toward one side. Press the dry pre-backed film by hand over the matching skin and progress outward. Make repeated gentle passes with a clean fingertip or thumbnail covered in a soft fabric swatch. This needs no blade, heat gun, special squeegee or wet adhesive.
3. Trial the actual finished PETG on an offcut first. After the supplier's application interval, lift one edge by hand and peel slowly toward itself. Reject residue, lifted paint, a torn film edge, or attachment that unexpectedly pulls on a neighboring strap. Use a fresh ready-made piece on returning to that mark.
4. Check the abdomen across the supported seated bend and the wing throughout its movement. A lifting film comes off. An accent is optional and can remain off if its paper review flags contour distortion or the actual coated surface fails.

## Same-mark crests

Ask the supplier for the “crest” series as pre-weeded negative masks on a lightly held carrier, cut to the outlines in millimeters. Use one alignment sheet only when the full cut passes. A “piece” cut is one small stencil to place independently against its raised crest. Obtain a separate low-tack carrier for each piece. “Hold” files are placement references. Ask the supplier to leave them out of the order. ORAMASK 810 is a low-tack removable stencil film listed by the maker. Try it on the finished test print first. [ORAFOL Americas ORAMASK 810 Stencil Film](https://www.orafol.com/en/americas/products/oramask-810-stencil-film).

Place the paper guide against the silhouette first. Use the raised chamfer and two fixed outline features to place the transfer carrier. Set and peel by hand. Protect all lace holes, printed tabs, sight and vent paths from finish. Test the planned finish on the actual material and keep the coating thin. Do this optional finishing off the wearer and let it cure as directed before refitting. Color a crest only where clearance and the sample show a clean result. The two concentric Mark 46 chest accents are purely visual and remain separate from the actual lighting.

## Reading the audit

The geometric prescreen uses each contour's actual 3D skin perimeter and its flat counterpart. It asks for less than 4% discrepancy at the 95th percentile of segment lengths, less than 0.05 mm chart mapping error, no crossed or flipped development and at least 1 mm between the marked contour and the nearest receiving-shell opening or cut edge. The packet identifies which shapes require a local stencil or physical placement only. Rehearse the order on a loose print with a paper guide. Confirm the exact transfer and coating stack on coated PETG before ordering the full set.

## Generate the local packet

From the repository root, using the project engineering Python.

```powershell
& build/engineering/venv/Scripts/python.exe cad/suit/paint_templates.py
```

The private output folder is `private/Workshop/Torso-Templates`. Use `--swap-only` to generate just the five common-shell exchange accents. Run after the torso trim geometry changes and keep the resulting guides and vector art local. Compare the report shape ID to the current Workshop manifest.
