# PETG armor finishing and color trials

## Status and scope

This is a workshop process for the Mark 43 and Mark 46 costume shells printed on the Original Prusa i3 MK3S+. The paint stack is **not yet proven on the project's PETG**. Rust-Oleum's 2X enamel TDS says “most plastic,” and its plastic primer TDS names several plastic substrates, but neither names PETG. No maker document found verifies the complete primer, color, metallic, and clear stack together. Test every layer on the same filament before using it on suit parts.

Use this for appearance and costume parts only. It does not create protective equipment or replace a product label, TDS, or SDS. Do not use 2K or isocyanate-cured paint in a home spray setup. “1K” means a single component product; it does not, by itself, certify the product or process as isocyanate-free. Check the current SDS for each exact can before use. This guide does not certify the candidate stack as non-isocyanate: reject any product whose label/SDS identifies an isocyanate or 2K hardener, and do not spray if the safety status is unclear.

Printable companion map: [private/Workshop/Finish.pdf](../private/Workshop/Finish.pdf). Regenerate it from the B2 printable manifest with `build/engineering/venv/Scripts/python.exe cad/suit/finish_map.py`.

## Printer and printed coupons

The saved `cad/finish/finish-test-kit.3mf` contains five pieces generated from `cad/finish/finish-test.scad`: three marked curved color tiles, a clearance gauge, and a separate blade witness. The plate was sliced with the installed PrusaSlicer 2.9.8 profile:

- Printer: Original Prusa i3 MK3S & MK3S+, 0.4 mm nozzle.
- Print profile: `0.20mm QUALITY @MK3`; material profile: `Generic PETG`.
- Supports: enabled, snug; brim: 3 mm; XY edge margin: 7 mm; supplied STL orientations preserved.
- Plate gap: 12 mm. The saved 3MF and `private/Workshop/plates.json` both report five verified parts.
- Slicer reported no errors or warnings. The combined plate estimate is **58.28 g and 5 h 32 min 52 s**. The reported G-code bounds are 244.486 × 204.459 × 8.8 mm including the brims, inside the 250 × 210 × 210 mm printer envelope. Estimates are not physical-print guarantees.

| Piece | Use in the finish trial |
| --- | --- |
| `01-crimson` | Red color and clear-coat trial |
| `02-gold` | Gold accent, masking edge, and metallic reflection trial |
| `03-control` | Black/dark color control |
| `04-clearance-gauge` | Compare four clearance slots before and after finish |
| `05-blade` | Separate trim/color boundary and clear-edge witness |

The tiles have a curved wall nominally 2.4 mm thick, raised side strips around 2.55 mm, and witness lines 0.5, 0.8, and 1.2 mm wide. The blade is a separate piece. The suit design target is about 2.0 mm shell and 1.6 mm trim. These pieces test reflections, masking, support cleanup, paint bridging and fit checks; they are not thickness-equivalent substitutes for suit panels. Do not scale the coupon or the armor to make finishing easier.

Print the supplied coupon STLs face-up in the saved orientation. Keep the supports inside the coupon where the slicer places them. Check the first layer and support interface in Preview before printing. The files and measured slice report are local scratch material under `build/finish/`.

## Candidate products and budget

These are named, single-can product examples for a same-filament test. They are not a manufacturer-approved PETG system. Current listings and planning allowances were checked January 1, 2027; retailer prices can change and exclude tax, freight, and local availability.

| Role | Example product and SKU | What the maker documents | Planning price |
| --- | --- | --- | ---: |
| Plastic adhesion primer | Rust-Oleum Specialty Plastic Primer Spray, white, 12 oz, **209460**. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/specialty/plastic-primer-spray/sku/209460) · [SPC-26 TDS](https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Specialty/SPC-26_Specialty_Plastic_Primer_Spray_TDS_1.ashx) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/209460.PDF) | TDS is for plastic substrates; it does not name PETG. | $7.99/can, [FarmStore](https://farmstore.com/product/home-outdoor-living/tools-hardware-diy/paint-coating/rust-oleum-209460-specialty-plastic-primer-spray-paint-plastic-primer-white-12-oz-aerosol-can-15643) |
| Red | Rust-Oleum Automotive Acrylic Enamel 2X Coverage, Gloss Red, 12 oz, **271920**. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271920) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/271920.PDF) | TDS claims coverage on most plastic; PETG is not named. | $10.41/can, [McCoy's](https://www.mccoys.com/shop/p/4730594-052303-26/rust-oleum-271920-automotive-spray-paint-gloss-red-12-oz-can) |
| Black | Rust-Oleum Automotive Acrylic Enamel 2X Coverage, Gloss Black, 12 oz, **271903**. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271903) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/271903.pdf) | Same TDS as red; it does not name PETG. | $8.27/can, [Walmart](https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Black-12-oz/44685934) |
| Silver/gray accent | Rust-Oleum Automotive Acrylic Enamel 2X Coverage, Aluminum, 12 oz, **314030**. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/314030) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/314030.pdf) | Same product family as red and black; PETG and complete primer/color/clear stack remain coupon-gated. Shared Aluminum shade does not preserve separate Steel/Pewter CAD shades. | $9.99/can, [Theisens](https://www.theisens.com/products/rust-oleum-acrylic-enamel-2x-spray-paint-in-aluminum-12-oz) |
| Clear for red/black test only | Rust-Oleum Automotive Acrylic Enamel 2X Coverage, Gloss Clear, 12 oz, **271913**. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271913) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/271913.pdf) | Same TDS family; compatibility over the other colors and PETG still needs a coupon. | $8.27/can, [Walmart](https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Clear-12-oz/44689465) |
| Gold accent, keep separate from clear until tested | Rust-Oleum Universal Metallic, Pure Gold, 11 oz, **245221**. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/universal/universal-metallic-spray-paint/sku/245221) · [UNI-02 TDS](https://www.rustoleum.com/-/media/7966B68BCEC247EFB450E5FF742751F6.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/245221.pdf) | TDS names plastic, not PETG, and does not recommend clear coating the metallic finish. Keep it isolated unless a new product with documented clear compatibility is chosen. | $10.48/can, [Home Depot](https://www.homedepot.com/p/Rust-Oleum-Universal-11-oz-All-Surface-Metallic-Pure-Gold-Spray-Paint-and-Primer-in-One-245221/100623088) |
| Local pinholes only, if coupon passes | 3M Bondo Glazing and Spot Putty, **907SRP**, 4.5 oz. [3M product page](https://www.3m.com/3M/en_US/p/d/v100837004/) · [Product information](https://multimedia.3m.com/mws/media/2394072O/bondo-glazing-and-spot-putty.pdf) · [SDS](https://multimedia.3m.com/mws/mediawebserver?mwsId=SSSSSuUn_zu8l00xM8tv48mxmv70k17zHvu9lxtD7SSSSSS--) | For small scratches, pinholes and nicks on listed substrates; PETG is not listed. Product information states 3 minutes workable and sandable in 20 minutes. | $7–$16/tube planning range; use the current local listing |

One planning allowance for two suit sets is four plastic-primer cans, four red, two black, two aluminum, four clear, three gold, and two spot-putty tubes. At the listed snapshot prices, the priced spray items total **$174.64** before putty; adding the putty allowance gives about **$189–$207** before tax and shipping. The aluminum addition is the shared silver-family allowance for printable Steel/Pewter parts; it is not a coverage forecast. This is a budget allowance, not a measured coverage calculation. `Rust-Oleum Automotive Filler & Sandable Primer #249279` is not the plastic primer: its [ATO-58 TDS](https://www.rustoleum.com/-/media/7B715EE3EF78417095100637C06D1E42.pdf) lists metal, wood, and fiberglass, not plastic or PETG. Keep it out of the base shopping list; add it only as a separate, coupon-tested high-build layer if needed.

For the Automotive Acrylic Enamel 2X colors, the [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) states application at 50–90°F (10–32°C) and below 65% RH. Its dry/recoat schedule is based on 70°F (21°C) and 50% RH: touch-dry 20 minutes, handle 1 hour, fully dry 24 hours; recoat within 1 hour or after 48 hours. It states maximum paint adhesion and durability in 5–7 days. The TDS calls for two or more light color coats a few minutes apart and 2–3 light clear coats a few minutes apart. These are exact product-family statements, not proof of PETG adhesion or a cross-product stack. Use the can's current label if it differs.

Before buying several cans, get one primer, one red, one black, one clear, and one gold for coupons. The exact aerosol label and current SDS in hand take precedence over this price snapshot and any product-page summary.

## Spray safety and workspace

1. Read the current label and SDS for every can and putty product before opening it. Check that the products are the exact SKUs in the table and remain single-component products. Never mix a hardener into these products.
2. Do not spray indoors, in a basement, or in an attached garage without a properly designed and operating spray-exhaust system. NIOSH documents organic-solvent vapor and aerosol exposure from spray painting and recommends local exhaust and a respiratory-protection program when respiratory protection is required. Use an outdoor location only where the product label and local fire rules permit; keep people and animals away from the mist.
3. Eliminate flames, pilot lights, heaters, sparks, smoking, and other ignition sources. Aerosol paint and solvent putty are flammable. Do not store or spray cans near a running printer, hot end, space heater, or appliance.
4. A disposable N95/FFP-style particle mask is not a solvent-vapor respirator. Follow the product SDS and applicable respiratory-protection rules; do not guess a cartridge, fit, or change interval. If the label/SDS requires protection you cannot provide, do not spray.
5. Do not use 2K/isocyanate automotive clear at home. HSE says isocyanate spray mist can be invisible and that filtering respirators are not suitable for isocyanate spraying; that work needs controlled extraction and air-fed breathing apparatus. This does not mean every product called 1K is automatically isocyanate-free.
6. Sand with wet hand-sanding where practical, catch the slurry, and wipe it up. Prusa permits wet or dry PETG sanding; its chemical-smoothing discussion identifies dichloromethane as dangerous and for skilled laboratory workers. Do not chemically smooth PETG at home.

See [NIOSH paint-spray hazard controls](https://www.cdc.gov/niosh/docs/hazardcontrol/hc2.html), [NIOSH ventilation guidance](https://www.cdc.gov/niosh/engcontrols/ecd/detail30.html), [HSE isocyanate spray guidance](https://www.hse.gov.uk/mvr/bodyshop/isocyanates.htm), [CDC/NIOSH filtering facepiece scope](https://www.cdc.gov/niosh/ppe/respirators/ffr.html), and Prusa's [PETG material guidance](https://help.prusa3d.com/article/petg_2059).

## Shop sequence

### 1. Print, identify, and dry-fit

- Use the printed coupon from the same PETG make, color, nozzle and layer profile planned for that armor batch. If red and gold shells use different PETG, print one coupon from each roll/color.
- Remove the brim and supports with flush cutters. Save the outer shell face; take supports from the back first. Cut off support nibs a little at a time and finish them with a hard sanding block.
- Before paint, mark each suit part on the hidden side with painter's tape: mark (43/46), left/right, part ID, front/rear, and neighbor/seam IDs. Add hinge or slider orientation arrows on moving parts. Never write on a finished visible face.
- Dry-fit both sides and all mating panels with the intended fasteners. Mark edge-to-edge contact, slide paths, pin holes, threads, and places that must remain bare. Photograph each dry fit for reference.
- Use the clearance gauge on printed pins, slots, and overlap samples. Write down which slot accepts each mating sample without forcing. Repeat after the full paint stack and its label-directed drying period.

### 2. Wash and inspect

- Remove dust and handling oils with warm water and plain dish detergent, rinse well, and let the part dry completely. Keep silicone polish, wax, oily release agents, and hand lotion away from the bench.
- Under a bright light, mark support scars, blobs, stringing, seam steps, pinholes, and any visible gap with pencil on the hidden side or adjacent tape.
- Check that both seam edges meet before filling. Do not bridge a designed split with putty or primer. A coating bridge across a seam can crack when the suit flexes or when the panel is removed.

### 3. Sand PETG without erasing the design

- Start with a flat, hard block and 180–220 grit only on high support marks, raised seam ridges, or a local layer defect. Move to 240, then 320–400 grit to remove the previous scratch pattern. Use flexible backing for broad curves so the reflection stays fair.
- Test this progression on the coupons first. Stop when the surface has an even scratch pattern and no projecting ridge; do not chase every visible layer line by thinning the shell.
- The design wall is about 2.0 mm and fine trim about 1.6 mm. Keep sanding away from edges, lips, holes, hinge lands, and thin detail. If a seam can be corrected by aligning the print or the mating part, correct that instead of sanding through a trim.
- Sand witness lines on the coupon only enough to see which primer coat begins to soften their edges. Compare the printed 0.5, 0.8, and 1.2 mm lines after each stage. This reveals when a thick coat is hiding detail or bridging a narrow groove.
- Wet-sand by hand when it works for the shape. Keep water out of bearings, inserts, seams, and electronics. Do not use wet sanding with powered tools.

### 4. Spot-fill only defects that need filling

- First decide whether the defect is a print problem or a joint: keep intentional seams, slots, vent openings, text, and mechanical fits open.
- `907SRP` is a solvent-containing putty and its product information does not list PETG. Use only a pinhead-sized coupon test for an isolated pinhole or scratch. The 3M product page states about 3 minutes of work time and sanding after 20 minutes; use the label for actual conditions. Watch for softening, crazing, shrinkage, lifted edges, or a halo under primer.
- If it passes, press a very thin amount into a local void with a flexible spreader. Do not skim the whole shell. Feather by hand after the label's sandable point, using 220–320 grit and stopping before the PETG surface is exposed unevenly.
- Do not use #249279 as an assumed plastic-safe primer. Its TDS is for metal, wood and fiberglass. It is an optional separate test only if a high-build filler is genuinely needed.

### 5. Prime the coupon, then inspect

- Use the plastic primer (#209460) on a clean, scuffed coupon exactly as its current SPC-26 TDS and can label direct. The TDS is plastic-rated but does not name PETG, so the first coat is still a compatibility test.
- Apply light, even passes with the can moving before and after each edge. Do not try to fill layer lines with one heavy wet coat. Keep coupon, can, and spray conditions within the TDS range. Use only its recoat and topcoat window.
- After the stated dry/recoat interval, inspect in glancing light. Look for lifting, wrinkle, crackle, fisheyes, pinholes, and softened detail. Flex the coupon gently by hand. Stop if the primer wrinkles, stays tacky beyond label conditions, or peels at an edge.
- If lines remain, sand the primed coupon only when the TDS allows it. Follow the primer's own grit and recoat directions. Do not carry primer residue into the red/gold cans.

### 6. Apply color by suit and keep the metallic separate

- Keep Mark 43 red and gold parts, Mark 46 red and gold parts, and the black undersuit/control parts in separate labeled trays. Match left/right items by ID rather than by appearance.
- Use the coupon tiles to pick the color before spraying armor: `01-crimson` for red, `02-gold` for metallic gold, and `03-control` for black/dark. Compare the actual samples under the same daylight and warm indoor lighting. Do not rely on phone-screen color. Record can SKU, lot, spray sequence, and which side of each coupon was tested.
- For repeatable color across Mark 43 and Mark 46, use the same exact SKU and preferably the same purchase lot for each shared red, black, and gold color. Apply the same number of label-directed coats and the same clear only on surfaces that passed the coupon. Compare the cured swatches beside each other before committing. Lighting, film thickness, metallic orientation, and a clear coat can all change the apparent color; this is a repeatable costume palette, not a guaranteed match to a movie frame.
- Use each part's Mark 43/46 ID and CAD finish assignment to keep the red, gold, dark, and metallic areas on the intended panels. CAD display colors are a guide, not a measured paint standard; make the actual paint choice from the physical coupons.
- Apply red #271920 and black #271903 as thin uniform coats per the ROC-89 TDS and exact can label. At the TDS basis of 70°F/50% RH, it states touch-dry 20 minutes, handle 1 hour, fully dry 24 hours, and recoat within 1 hour or after 48 hours. It states maximum paint adhesion/durability in 5–7 days. Follow those product windows; do not substitute them with an arbitrary overnight wait. Keep can distance, motion, overlap, and coat count consistent across both suits. Do not stop mid-face or overlap a wet band on the visible curved center.
- Apply gold #245221 as an isolated trim/detail test. The UNI-02 TDS names plastic, but not PETG, and does not prove a clear coat over this metallic. Leave the gold un-cleared unless a separate test with the exact clear passes and the product instructions permit it. Do not assume the clear used on red/black is compatible with metallic gold.
- For the red/black clear test, use #271913 only after the color coat is within the exact ROC-89 recoat window. If that window is missed, follow the TDS's later-recoat preparation instead of adding a coat by guess.
- Avoid mask lines across the center of a faceplate or a curved pectoral reflection. Put masking edges on design breaks and panel seams. Use a test strip of the same tape on a cured coupon first. Press the tape edge with a clean plastic card; do not burnish hard into a fresh color coat. Pull tape back over itself at a low angle at the time recommended by the product system.

### 7. Cure, assemble, and check clearances

- Use the exact product label/TDS recoat and handling instructions for the conditions in the shop. Do not substitute a generic “overnight” or “fully cured” claim. “Touch dry” is not permission to flex, tape, stack, or wear a part.
- Keep coated pieces separated on padded supports so they do not touch. Do not put soft foam, elastic, or adhesive-backed trim on a finish until that finish meets the product's handling instructions and the coupon passes a rub test.
- After the last label-directed handling period, retest the clearance gauge, panel seams, hinge slots, and removable fasteners. Scrape paint from fit surfaces only with a controlled hand tool after marking the original fit; do not force painted joints together.
- Use the red and black clear only where the coupon confirms adhesion, appearance, and flex. Keep gold separate if the actual finish needs clear protection; select a metallic product with documented clear compatibility before painting suit parts.

## Coupon pass/fail gate

Do not scale this process to armor until all of these checks pass on the same PETG and full proposed layer sequence:

1. No PETG softening, swelling, crazing, or deformation after each primer, putty, color, metallic, and clear test area.
2. No lifting, wrinkling, crackle, tackiness beyond the product's stated condition, fisheyes, or intercoat separation.
3. After the product's stated handling interval, a moderate fingernail rub and a small piece of the chosen masking tape do not lift the coating. Run this on the coupon, not on a suit shell.
4. The curved reflection is even from a low-angle light, with no heavy bands, dry-spray texture, obvious sanding scratches, or clear ridges at the tape edge.
5. The 0.5, 0.8, and 1.2 mm witness lines remain legible, and the gauge still accepts the mating pin/slot without forcing after the complete stack.
6. A gently flexed coupon shows no cracking or whitening. Do not bend a rigid armor shell beyond its normal fit range to manufacture this test.

If one coat fails, stop and identify which interface failed. Do not bury it under more coats. Strip only the coupon using a method the product and PETG makers permit, or change one product at a time and print another coupon. Record the passing product labels and process for the next session.

## Troubleshooting

| Symptom | Likely cause to check | Shop response |
| --- | --- | --- |
| Primer beads or fisheyes | Oil, detergent residue, silicone, or incompatible surface | Let it reach the product's stated condition; stop, clean the coupon, and retest. Do not spray over contamination. |
| Primer wrinkles or PETG softens | Solvent attack, heavy coat, or incompatible layer | Stop. Do not proceed to color. Discard that stack and test a thinner label-compliant coat or a different product on a fresh coupon. |
| Paint lifts with masking tape | Fresh coat, incorrect recoat window, or weak substrate/intercoat adhesion | Follow the exact TDS window and tape test. Move mask lines to a design edge and test again. |
| Metallic looks blotchy | Uneven overlap, angle, or coat thickness | Keep the gold sample flat and use uniform passes per TDS. Do not try to hide it with an unverified clear. |
| Layer lines still show | Primer not filling a deep ridge, or sanding scratches remain | Sand the coupon fairly, then add only the label-directed light primer coats. Recheck the witness lines before proceeding. |
| Seam or slot sticks after paint | Coating on a fit face or excess build at a joint | Stop before forcing. Mask fit surfaces on future parts; clear only the marked interference surface by hand. Retest the gauge. |
| Orange peel or dry, rough spray | Conditions, distance, motion, or coat thickness outside the TDS | Do not polish a fresh film. Wait only as directed, then test the maker's permitted sanding/recoat procedure on the coupon. |

## Product and safety references

- Prusa, [PETG material guide](https://help.prusa3d.com/article/petg_2059) and [post-processing of 3D prints](https://blog.prusa3d.com/postprocessing-of-3d-prints-step-by-step_29270/).
- Rust-Oleum product-specific TDS/SDS links are listed with each SKU above; use the documents corresponding to the exact can in hand.
- 3M, [Bondo Glazing and Spot Putty #907SRP](https://www.3m.com/3M/en_US/p/d/v100837004/), [product information](https://multimedia.3m.com/mws/media/2394072O/bondo-glazing-and-spot-putty.pdf), and [SDS](https://multimedia.3m.com/mws/mediawebserver?mwsId=SSSSSuUn_zu8l00xM8tv48mxmv70k17zHvu9lxtD7SSSSSS--).
- NIOSH, [paint-spray hazard controls](https://www.cdc.gov/niosh/docs/hazardcontrol/hc2.html), [ventilation for coatings](https://www.cdc.gov/niosh/engcontrols/ecd/detail30.html), and [filtering facepiece respirator limits](https://www.cdc.gov/niosh/ppe/respirators/ffr.html).
- UK HSE, [spraying isocyanate paints](https://www.hse.gov.uk/mvr/bodyshop/isocyanates.htm).
