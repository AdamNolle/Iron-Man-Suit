# C1 printed color and finish plan

## Scope

The current local C1 manifest has **571 catalog parts and 543 printable parts**. The finish map groups every `printable: true` row by its assigned filament: Red, Gold, Black, Silver, and Translucent. The user-facing map calls Translucent **Clear**; the source label remains unchanged. The other 28 catalog rows are not printable in this manifest. No plate project, slicer result, or print-time estimate is used here.

C1 is planned for **tool-free assembly**. Surface finishing is optional. Do a dry, no-tool fit check before deciding whether any visible shell needs paint. A printed jig or coupon that appears in a later manifest is optional and does not become an assembly requirement.

The C1 finish map is a generated color and interface reference, not a paint approval or assembly guide: `build/engineering/finish-map-C1-preview.pdf`. The adjacent audit JSON records the exact manifest revision and color counts.

## Current color assignment

| Printed color | Manifest filament | Parts | Common | Mark 43 | Mark 46 | CAD finish labels |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Red | Red | 280 | 174 | 44 | 62 | Crimson 159, Garnet 97, Scarlet 24 |
| Gold | Gold | 85 | 23 | 37 | 25 | Gold 75, Champagne 8, Amber 2 |
| Black | Black | 22 | 14 | 0 | 8 | Carbon 20, Matte 2 |
| Silver | Silver | 125 | 60 | 39 | 26 | Pewter 64, Steel 61 |
| Clear | Translucent | 31 | 3 | 0 | 28 | Ice 31 |
| **Total** |  | **543** | **274** | **120** | **149** | Common pieces are counted once |

The CAD finish labels are appearance cues. Several labels share one filament and do not imply a measured movie-color match. Red PETG supplies the three red families, gold PETG supplies Gold/Champagne/Amber, silver PETG supplies Pewter/Steel, black PETG supplies Carbon/Matte, and Translucent PETG supplies Ice. Keep translucent optical parts bare so an opaque primer or clear film does not cloud them.

## Optional smoothing

First clean a coupon with mild detergent and water, rinse it, and let it dry completely. Keep silicone, wax, oily cleaner, and lotion away from the surface. Use a clean bare coupon as the control.

If surface cleanup is desired, test light **hand sanding** on the coupon only. Start with a fine abrasive and a flexible backing on a local raised mark. Stop before rounding an edge, changing a seam, thinning a shell, or changing a no-tool fit. Compare under a low-angle light. PETG is not solvent-smoothed in this process. Do not use chemical smoothing, flame treatment, or aggressive powered abrasion.

Do not fill, glue, or bridge C1 seams as part of finish preparation. This plan has no putty step. Paint buildup can change a tool-free connection, so preserve every contact and clearance surface.

## Optional spray trials

Use the printed filament color as the default. Aerosol examples below are **coupon candidates only**. No source establishes a complete primer/color/clear stack as PETG-approved. The makers' broad plastic claims do not name PETG, and a 1K label alone does not establish that a coating is isocyanate-free or safe to spray in a home shop.

| Role | Candidate example | Source limit |
| --- | --- | --- |
| Plastic primer | Rust-Oleum Specialty Plastic Primer, #209460. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/specialty/plastic-primer-spray/sku/209460) · [SPC-26 TDS](https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Specialty/SPC-26_Specialty_Plastic_Primer_Spray_TDS_1.ashx) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/209460.PDF) | Plastic substrates are listed; PETG is not. Test primer alone on the same filament. |
| Red | Rust-Oleum Automotive Acrylic Enamel 2X Gloss Red, #271920. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271920) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/271920.PDF) | TDS says most plastic; it does not name PETG. |
| Gold | Rust-Oleum Universal Metallic Pure Gold, #245221. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/universal/universal-metallic-spray-paint/sku/245221) · [UNI-02 TDS](https://www.rustoleum.com/-/media/611D89035C15495CAE694A62C7B82D94.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/245221.pdf) | Plastic is named but PETG is not. TDS does not recommend clear over the metallic. |
| Black | Rust-Oleum Automotive Acrylic Enamel 2X Gloss Black, #271903. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271903) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/271903.pdf) | Same product family as red; PETG and the full stack are not validated. |
| Silver | Rust-Oleum Automotive Acrylic Enamel 2X Aluminum, #314030. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/314030) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/314030.pdf) | Candidate silver appearance; PETG and the full stack are not validated. |
| Clear over red/black only | Rust-Oleum Automotive Acrylic Enamel 2X Gloss Clear, #271913. [Product page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271913) · [ROC-89 TDS](https://www.rustoleum.com/-/media/110B1A3B3A66491AA7D5D2BC276565DC.pdf) · [SDS](https://www.rustoleum.com/MSDS/ENGLISH/271913.pdf) | Test only where the exact product instructions permit. Do not assume compatibility with Gold or Translucent. |

Do not invent paint mixes to make Garnet, Pewter, or Steel from the listed cans. The printed filament is the planned difference between these CAD appearance labels. Do not add a clear coat to metallic gold or translucent clear parts without a separate product-supported coupon result.

## Coupon gate

Make or select a small coupon from the **same filament family** and the same surface profile as the part being considered. Test one printed color at a time. A practical set of zones is:

1. Bare filament control.
2. Primer only.
3. Primer plus one color coat system.
4. The same color with a candidate clear only where the product TDS permits that test.
5. A masked boundary and a narrow witness line to reveal bridging or loss of detail.

For gold, compare primer-plus-gold with gold directly on PETG, and leave both without clear. For translucent material, keep the sample uncoated and use it to check clarity and light transmission. Use the exact can label for cleaning, application, recoat, handling, and cure conditions; this guide gives no generic flash-time or cure-time substitute.

Stop if PETG softens, swells, crazes, curls, or changes shape; a layer wrinkles, lifts, remains tacky outside the product's stated condition, or hides detail; or the clear alters the metallic or translucent appearance. Keep a failed trial separate and change one material interface at a time. Do not extend a failed stack to a suit part.

## Bare interfaces and spray safety

Mask all mating faces, overlap lands, slots, openings, flex/hinge/slider interfaces, textile attachment areas, electrical contacts, and optical windows. Keep coating off edges that define the C1 no-tool fit. Place mask boundaries on intended seams, not across broad reflective faces. Never use paint to join pieces or close a gap.

Read the exact product label and SDS before opening any can. Follow the specified application location, ventilation, temperature, humidity, PPE, and fire precautions. Do not spray indoors or in an attached garage without a correctly designed and operating spray-exhaust system. Keep aerosols away from flames, heaters, sparks, a running printer, and other ignition sources. A disposable N95 or similar particulate mask does not protect against solvent vapor. Do not use 2K/isocyanate products at home. If the product hazard or required protection is unclear, do not spray.

Prusa's [PETG material guide](https://help.prusa3d.com/article/petg_2059) and [post-processing guide](https://blog.prusa3d.com/postprocessing-of-3d-prints-step-by-step_29270/) cover PETG cleanup and sanding. NIOSH provides [paint-spray hazard controls](https://www.cdc.gov/niosh/docs/hazardcontrol/hc2.html), [coating ventilation guidance](https://www.cdc.gov/niosh/engcontrols/ecd/detail30.html), and the [limits of filtering facepiece respirators](https://www.cdc.gov/niosh/ppe/respirators/ffr.html). HSE explains [isocyanate spray hazards](https://www.hse.gov.uk/mvr/bodyshop/isocyanates.htm).

## Rebuild the map

The generator reads only the selected manifest; it does not open plate projects or slicer output. Current C1 preview and audit are written only under ignored `build/engineering/`:

```powershell
build/engineering/venv/Scripts/python.exe cad/suit/finish_map.py `
  --manifest private/C1-trial/manifest.json `
  --output build/engineering/finish-map-C1-preview.pdf `
  --audit build/engineering/finish-map-C1-audit.json
```

The mapping validates every printable part's CAD finish against its assigned filament and fails if a new or changed color has no explicit mapping. When the C1 manifest changes, rerun the generator and tests; do not assume the counts above still apply.
