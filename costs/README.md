# Mark 43 and Mark 46 suit budget

Price review 2027-01-01. The [editable workbook](../outputs/mark43-46-budget/Mark%2043%20and%2046%20Suit%20Budget.xlsx) shows an itemized, editable BOM and both the printed-color baseline and optional painted finish. Prices are USD. The estimates are planning snapshots, not quotes.

| Scenario | Print-color low | Print-color budget | Print-color high | Sprayed low | Sprayed budget | Sprayed high | PETG kg | Printer hours | Printer electricity | 1 kg rolls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mark 43 alone | $1,041 | **$1,521** | $2,248 | $1,437 | **$2,096** | $3,240 | 9.811 | 1002.7 h | $18 | 14 |
| Mark 46 alone | $1,067 | **$1,554** | $2,298 | $1,463 | **$2,129** | $3,289 | 9.804 | 1000.7 h | $18 | 13 |
| One shared base + both panel sets | $1,218 | **$1,786** | $2,660 | $1,625 | **$2,382** | $3,686 | 12.829 | 1314.1 h | $24 | 17 |
| Two complete sets | $2,104 | **$3,069** | $4,535 | $2,896 | **$4,219** | $6,518 | 19.538 | 1996.1 h | $36 | 25 |

The single-variant cases include one common base, one panel set and both generic test kits counted once. The shared wardrobe case includes one common base, both panel sets and tests. The two-complete-set case counts two common bases, one set of each alternate panels and tests once. Roll counts round up separately for each color after the 10% spool allowance. Printer hours are modeled for one MK3S+ and exclude idle/repair time.

## C1 sliced inputs

C1 grouped PrusaSlicer data contains 601 wearable parts over 328 verified plates and 12 generic test parts over 2 plates, with no warnings. Totals by group (supports and brim included): Common 6709.07 g / 682.03 h; Mark 43 3024.88 g / 313.40 h; Mark 46 3017.74 g / 311.45 h; tests 76.97 g / 7.23 h. The test set includes the black hand-fit kit and red finish coupon kit once per scenario.

| Color | Observed US 1 kg price | Rolls in scenarios (43 / 46 / shared / two suits) |
| --- | ---: | ---: |
| Red | 25.49 | 9 / 9 / 11 / 18 |
| Gold | 25.49 | 2 / 1 / 2 / 3 |
| Silver | 25.49 | 1 / 1 / 2 / 2 |
| Black | 25.49 | 1 / 1 / 1 / 1 |
| Translucent | 25.49 | 1 / 1 / 1 / 1 |

Color choices use Prusament PETG Carmine Red, Yellow Gold, Urban Grey (silver/pewter), Jet Black and Clear. Official US listings show 1.75 mm filament, 1 kg rolls, supported Prusa FDM profiles and a 0.4 mm brass nozzle. The observed official US price is $25.49 per roll with free US delivery; the high band uses a $32.29 Printed Solid listing snapshot. Product links: [Red](https://www.prusa3d.com/product/prusament-petg-carmine-red-1kg/?country=US&currency=usd), [Gold](https://www.prusa3d.com/product/prusament-petg-yellow-gold-1kg/?country=US&currency=usd), [Silver](https://www.prusa3d.com/product/prusament-petg-urban-grey-1kg/?country=US&currency=usd), [Black](https://www.prusa3d.com/product/prusament-petg-jet-black-1kg/?country=US&currency=usd), [Translucent Clear](https://www.prusa3d.com/en/product/prusament-petg-clear-1kg/), and [Printed Solid $32.29 example](https://www.printedsolid.com/products/prusament-petg-jet-black-1kg-nfc).

## Printed-color baseline

The active build is PETG printed in the five color groups on the owned MK3S+. It includes one plug-together Light My Bricks electronics kit per suit. Its six purchase lines total $173.88: 2 Meteor Micro White two-packs, 3 USB Power Banks (3350 mAh), 3 Flux Belts 30 cm, 2 Dock 3 two-packs (3 installed), 1 Belt 15 cm two-pack and 1 Belt 30 cm two-pack. Direct listings: [Meteor Micro](https://www.lightmybricks.com/products/lmb-2-0-meteor-light-micro-white-2-pack), [USB bank](https://www.lightmybricks.com/products/lmb-2-0-usb-power-bank-3350-mah), [Flux Belt 30 cm](https://www.lightmybricks.com/products/lmb-2-0-flux-belt-30cm), [Dock 3](https://www.lightmybricks.com/products/lmb-2-0-dock-3-2-pack), [Belt 15 cm](https://www.lightmybricks.com/products/lmb-2-0-belt-15cm-2-pack), and [Belt 30 cm](https://www.lightmybricks.com/products/lmb-2-0-belt-30cm-2-pack). Source status says product specs and stock checked; installed fit, runtime, flex and release tests remain pending.

Soft kit includes a ready-made front-zip union suit with rear zip access flap, lightweight lace-up trainers, removable clip suspenders, soft belt/support allowance, pre-cut comfort pads and guards, low-force peel tabs, prefinished soft loops, 12/25/50 mm textile keepers and low-profile cosmetic dots. Fit and peel force need an on-body check. The refresh joins each local plate part ID to its manifest entry, then aggregates 2 mm pieces from details.eyeletPairs, 1 mm pieces from details.stitches.length, and three soft mated dot tabs per stitch-free overlay part and per digit part. IDs and per-part locations are not written to public estimates.

| Mark group | 2 mm lace pieces | 1 mm stitch pieces | 100-piece tie packs | Stitch-free overlays | Digit / glove parts | Overlay dot sets | Digit / glove dot sets | Total mated sets | 140-set dot packs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Common | 480 | 114 | 2 | 36 | 28 | 108 | 84 | 192 | 2 |
| Mark 43 | 146 | 112 | 2 | 38 | 0 | 114 | 0 | 114 | 1 |
| Mark 46 | 156 | 110 | 2 | 67 | 0 | 201 | 0 | 201 | 2 |

2 mm lace unit costs use [Bead World’s 2 mm braided polyester at $0.25/ft](https://beadworld.com/red-2mm-braided-polyester-cord-sold-by-the-foot/) plus an explicit planning allowance for supplier cutting, bundling and shipping; a ready-cut 150–200 mm SKU was not found. The 1 mm unit costs use [1 mm black polyester cord at $0.35/yd](https://fancysangerman.com/products/korean-polyester-cord-1mm-black-per-yard) plus the same kind of pre-cut processing allowance. These are estimates for soft lengths with no metal or hard ends. Low-profile tabs use [VELCRO Brand 140-set pre-cut dots, observed $20.32](https://www.amazon.com/VELCRO-Brand-Adhesive-Classroom-Organization/dp/B0D4VVG1X3). These tabs are for cosmetic positioning; do not rely on them for structural or load-bearing retention.

Jarvis audio includes one removable open-ear Bluetooth boom-mic headset allowance per suit. The Shokz OpenComm2 UC product page lists $199.95 and a swivel boom microphone; keep the boom clear of the faceplate sweep. The optional 8BitDo Micro HID item is quantity zero; keyboard mode can map buttons, but the manufacturer store listing was sold out when checked. Confirm foreground Enter behavior before adding one.

## Optional painted finish

The full-finish column adds an optional DIY single-component 1K stack and supplies: four Rust-Oleum Specialty Plastic Primer #209460, two 2X gloss black #271903, four gloss red #271920, two Aluminum #314030, three Universal Metallic Pure Gold #245221, one Champagne Mist #261415, four 2X gloss clear #271913, two 3M glazing/spot putty tubes, abrasives, masking, cleaners and PPE. Metallic Pure Gold and Champagne Mist are separate color options. Primer SPC-26 lists plastic substrates but not PETG; 2X ROC-89 says most plastic but does not name PETG. ATO-63 metallic instructions do not recommend clear over #245221. Print and fully cure a coupon in each filament, follow each current label/SDS and test the entire intended stack before spraying wearable parts. No 2K isocyanate products are included. A suitable ventilated spray location is required; PPE is not a substitute for ventilation.

## Model assumptions and exclusions

Tax defaults to 8.25%, non-filament spare allowance to 10%, contingency to 15%, average printer draw to 0.10 kW and electricity to $0.18/kWh. Shipping allowances are $35 for one suit, $50 for the shared-base configuration and $65 for two sets; replace them with destination-specific cart values. Whole PETG rolls are rounded separately by color after the 10% material reserve. The budget never charges both fractional kilogram PETG and full rolls.

The scope has no required metal, screws, nuts, printed inserts, sewing, custom wiring/soldering, stand, anchors, workshop tools, fan or powered visor. The existing PC/server, owned MK3S+, labor, footwear already owned and software/CAD are excluded. Base garments, laces, peel tabs and consumer electronics need fit and use trials. The suit has no safety rating or certified load-bearing component.

## Regenerate

From the repository root run `node costs/refresh-estimates.mjs` with the project-selected Node runtime. It requires matching C1 revisions in `private/Workshop/plates.json` and `private/Workshop/manifest.json`; every wearable and test plate must be verified, warning-free, assigned to Red/Gold/Silver/Black/Translucent, and counts must reconcile. It writes only aggregate values to `costs/estimates.json`, generates/reopens/tests the workbook and refreshes this README. No private plate IDs, names, paths or per-part data are published. It joins the private per-plate part references to manifest entries only to total lacing and soft-tab counts. `node costs/build-budget.mjs` rebuilds from aggregate estimates without reading private inputs. For isolated testing, `BUDGET_PLATES_FILE`, `BUDGET_MANIFEST_FILE`, `BUDGET_ESTIMATES_FILE`, `BUDGET_OUTPUT_DIR` and `BUDGET_PREVIEW_DIR` redirect temporary files into ignored scratch.
