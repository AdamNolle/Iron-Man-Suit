import fs from 'node:fs/promises';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const privatePlates = path.join(root, 'private', 'Workshop', 'plates.json');
const estimatesPath = path.join(root, 'costs', 'estimates.json');
const previous = await fs.readFile(estimatesPath, 'utf8').then(JSON.parse).catch(() => ({}));
const source = JSON.parse(await fs.readFile(privatePlates, 'utf8'));

if (source.manifestRevision !== 'B4') throw new Error(`Expected plates.json revision B4; found ${source.manifestRevision ?? 'unknown'}`);
if (source.wearableParts !== 502) throw new Error(`Expected 502 wearable parts; found ${source.wearableParts}`);

function aggregate(plates, label) {
  const failed = plates.filter(p => p.status !== 'verified');
  const warningCount = plates.reduce((n, p) => n + (p.warnings?.length ?? 0), 0);
  if (failed.length || warningCount) throw new Error(`${label}: ${failed.length} non-verified plates and ${warningCount} warnings; budget refresh stopped`);
  return {
    plateCount: plates.length,
    partCount: plates.reduce((n, p) => n + Number(p.verifiedPartCount ?? 0), 0),
    filamentGrams: Number(plates.reduce((n, p) => n + Number(p.filamentGrams ?? 0), 0).toFixed(2)),
    estimatedSeconds: plates.reduce((n, p) => n + Number(p.estimatedSeconds ?? 0), 0),
    printHours: Number((plates.reduce((n, p) => n + Number(p.estimatedSeconds ?? 0), 0) / 3600).toFixed(6)),
    verifiedPlateCount: plates.length,
    warningCount,
  };
}

const plateGroups = {
  common: source.plates.filter(p => p.mark === 'Common'),
  mark43: source.plates.filter(p => p.mark === '43'),
  mark46: source.plates.filter(p => p.mark === '46'),
};
const groups = {
  common: aggregate(plateGroups.common, 'Common'),
  mark43: aggregate(plateGroups.mark43, 'Mark 43'),
  mark46: aggregate(plateGroups.mark46, 'Mark 46'),
  extras: aggregate(source.extras ?? [], 'Extras'),
};
if (groups.common.partCount + groups.mark43.partCount + groups.mark46.partCount !== source.wearableParts) {
  throw new Error('Verified per-mark wearable part counts do not sum to wearableParts');
}
if (groups.common.partCount !== 242 || groups.mark43.partCount !== 115 || groups.mark46.partCount !== 145) {
  throw new Error(`Unexpected per-mark counts: ${groups.common.partCount}/${groups.mark43.partCount}/${groups.mark46.partCount}`);
}
if (groups.common.plateCount + groups.mark43.plateCount + groups.mark46.plateCount !== source.plates.length) {
  throw new Error('Per-mark plate counts do not sum to the source plate count');
}

const settings = {
  salesTaxRate: 0.0825,
  spareAllowanceRate: 0.10,
  contingencyRate: 0.15,
  shippingUsd: { oneSuit: 35, sharedBaseBothPanels: 50, twoSuits: 65 },
  printerAverageDrawKw: 0.10,
  electricityUsdPerKwh: 0.18,
  petgRollKg: 1,
  petgPriceUsdPerKg: { low: 25.49, budget: 25.49, high: 27.99 },
  ...(previous.assumptions ?? {}),
};

const output = {
  schemaVersion: 1,
  updatedAt: new Date().toISOString().slice(0, 10),
  currency: 'USD',
  source: {
    revision: source.manifestRevision,
    printer: source.printer?.name,
    profile: source.profile?.print,
    material: source.profile?.material,
    supportStyle: source.profile?.supportStyle,
    slicerVersion: source.profile?.slicerVersion,
    plateCount: source.plates.length,
    wearablePartCount: source.wearableParts,
    verifiedWearablePlateCount: Object.values(groups).slice(0, 3).reduce((n, g) => n + g.verifiedPlateCount, 0),
    warningCount: Object.values(groups).reduce((n, g) => n + g.warningCount, 0),
  },
  groups,
  assumptions: settings,
  scenarios: previous.scenarios ?? {},
};
await fs.writeFile(estimatesPath, `${JSON.stringify(output, null, 2)}\n`, 'utf8');

console.log(JSON.stringify({ revision: output.source.revision, plateCount: output.source.plateCount,
  wearablePartCount: output.source.wearablePartCount, groups, warningCount: output.source.warningCount }, null, 2));
const run = spawnSync(process.execPath, [path.join(root, 'costs', 'build-budget.mjs')], { cwd: root, stdio: 'inherit' });
if (run.status !== 0) throw new Error(`build-budget.mjs failed with exit status ${run.status}`);

const refreshed = JSON.parse(await fs.readFile(estimatesPath, 'utf8'));
const money = n => `$${Math.round(n).toLocaleString('en-US')}`;
const fmt = n => Number(n).toFixed(3);
const scenarioRows = [
  ['Mark 43 alone', refreshed.scenarios.mark43Alone],
  ['Mark 46 alone', refreshed.scenarios.mark46Alone],
  ['One shared base plus both panel sets', refreshed.scenarios.sharedBaseBothPanels],
  ['Two complete sets, one in each variant', refreshed.scenarios.twoCompleteSets],
].map(([name, s]) => `| ${name} | ${money(s.lowUsd)} | **${money(s.budgetUsd)}** | ${money(s.highUsd)} | ${fmt(s.filamentKg)} | ${s.printHours.toFixed(1)} h | ${s.petgRolls} |`).join('\n');
const g = refreshed.groups;
const readme = `# Mark 43 and Mark 46 suit budget

Price review ${refreshed.updatedAt}. [Editable workbook](../outputs/mark43-46-budget/Mark%2043%20and%2046%20Suit%20Budget.xlsx) contains the itemized BOM, editable quantities and low/budget/high unit prices, vendor links, scenario formulas, tax/shipping inputs and printer energy. Prices are USD.

| Scenario | Low | Budget | High | PETG kg incl. tests | Print time | 1 kg rolls incl. spares |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
${scenarioRows}

Single-variant scenarios count one common base and that variant’s panels. The shared-wardrobe scenario counts the common base once with both panel sets. The two-suit case counts two common bases, both panel sets, one shared fit/paint-test set and one shared dock. Roll counts include the 10% spare allowance and round up to whole 1 kg PETG spools.

## ${refreshed.source.revision} print estimate

The ${refreshed.source.revision} PrusaSlicer aggregate uses ${refreshed.source.profile}, ${refreshed.source.material} and ${refreshed.source.supportStyle} supports. It covers ${g.common.partCount} common printed parts on ${g.common.plateCount} plates, ${g.mark43.partCount} Mark 43 parts on ${g.mark43.plateCount} plates, and ${g.mark46.partCount} Mark 46 parts on ${g.mark46.plateCount} plates. There are ${refreshed.source.wearablePartCount} wearable parts and ${refreshed.source.warningCount} plate warnings.

Common: ${g.common.filamentGrams.toFixed(2)} g, ${g.common.estimatedSeconds.toLocaleString('en-US')} s (${g.common.printHours.toFixed(3)} h). Mark 43: ${g.mark43.filamentGrams.toFixed(2)} g, ${g.mark43.estimatedSeconds.toLocaleString('en-US')} s (${g.mark43.printHours.toFixed(3)} h). Mark 46: ${g.mark46.filamentGrams.toFixed(2)} g, ${g.mark46.estimatedSeconds.toLocaleString('en-US')} s (${g.mark46.printHours.toFixed(3)} h). Fit/calibration/finish-test extras add ${g.extras.filamentGrams.toFixed(2)} g and ${g.extras.estimatedSeconds.toLocaleString('en-US')} s (${g.extras.printHours.toFixed(3)} h); every scenario counts this shared test set once.

Edit print masses and hours on **Assumptions**, rows C14:C22. These inputs feed the detailed BOM and summary. The summary shows printed kilograms, whole 1 kg roll counts after spares, printer hours and electricity. The generic test prints have their own Wardrobe BOM rows, so they are not added to wearable panel mass.

## Finish plan

The baseline is a single-component 1K aerosol system: Rust-Oleum Specialty Plastic Primer #209460 (four cans), Automotive Acrylic Enamel 2X gloss black #271903 (two), gloss red #271920 (four), Aluminum #314030 (two), Universal Metallic Pure Gold #245221 (three), and Acrylic Enamel 2X gloss clear #271913 (four). Observed unit prices are primer $7.99, black $8.27, red $10.41, aluminum $9.99, gold $10.48, and clear $8.27. The The six coating lines total **$174.64 before putty**. The #245221 TDS does not recommend a clear coat; isolate gold or test the complete layer stack on a separate cured coupon.

Rust-Oleum SPC-26 lists plastic substrates but does not name PETG. The 2X enamel ROC-89 TDS says “most plastic” and cautions against polyethylene; it does not name PETG. Print coupons from the same filament, clean and abrade them, then test every intended layer through full cure before coating suit parts. Automotive Filler Primer #249279 is quantity zero and optional high-build only; ATO-58 does not list plastic. The The estimate includes 3M #907SRP putty, abrasives, masking, cleaners, a half-mask OV/P100 respirator, goggles, gloves and coveralls. It No 2K isocyanate spray is included. Spray only in a suitable ventilated location; PPE does not replace ventilation. A quantity-zero professional booth finish remains an unquoted 1K-only alternative. Zero the DIY coating and PPE quantities if using that service.

## What the budget includes

Mechanical rows include four National Hardware N139-659 removable-pin hinges, four 300 × 25 × 3 mm aluminum blanks, M4 and M3 fasteners/inserts, four G07/G08 roller axles and sleeves, and 5 m of 2 mm sheathed draw cord. Harness quantities include 12 m of 25 mm webbing, ten 25 mm buckles, 10 m of sew-on hook-loop, 6 m of 25 mm elastic, 4 m of 10 mm elastic, 3.5 m of 50 mm low-stretch webbing, two 50 mm side-release buckles, red release-tab stock, mesh, EVA, pads and fabric. The allowance includes a two-piece black base layer with a front fly, rear release patches and removable pull straps for solo dressing and bathroom access, plus one shared padded/weighted dock.

Electronics includes one controller and wearable light circuit per suit, shoulder/cuff disconnects, repeaters, diffusers, reflective eye accents, off-head stand lights and separate batteries. The power BOM specifies one 22 AWG USB-A bare-lead two-pack per suit (one installed, one spare), two Littelfuse 025101.5MXL axial fuses (one installed, one spare), insulated axial splices and strain relief, plus the named cutoff switch and mode button. No blade-fuse holder is budgeted. Jarvis has category allowances for an open-ear boom-mic headset and optional foreground-Enter Bluetooth HID; fit and PTT behavior remain to verify.

## Assumptions and exclusions

Editable defaults are 10% spare allowance, 15% contingency, 8.25% placeholder tax, shipping allowances of $35 for either single configuration, $50 for the shared base plus both panels, and $65 for two complete suits. Low/high shipping uses 60%/170% of those inputs. Printer energy uses an editable 0.10 kW average draw and $0.18/kWh. PETG roll prices use the observed $25.49 page price and $27.99 high metadata value per 1 kg spool. Roll procurement is rounded after the spare allowance; the budget does not charge both fractional kilograms and whole spools.

The owned MK3S+, PC/server/network, labor, licensed CAD, bought shoes and gloves are excluded. Fans and a faceplate actuator are quantity zero. All unquoted metal stock, textile, electronics kits, PPE and service amounts remain planning allowances.

## Price references

Paint retailer snapshots: [Plastic Primer #209460, FarmStore $7.99](https://farmstore.com/product/home-outdoor-living/tools-hardware-diy/paint-coating/rust-oleum-209460-specialty-plastic-primer-spray-paint-plastic-primer-white-12-oz-aerosol-can-15643), [black #271903, Walmart $8.27](https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Black-12-oz/44685934), [red #271920, McCoy’s $10.41](https://www.mccoys.com/shop/p/4730594-052303-26/rust-oleum-271920-automotive-spray-paint-gloss-red-12-oz-can), [Aluminum #314030, Theisens $9.99](https://www.theisens.com/products/rust-oleum-acrylic-enamel-2x-spray-paint-in-aluminum-12-oz), [gold #245221, Home Depot $10.48](https://www.homedepot.com/p/Rust-Oleum-Universal-11-oz-All-Surface-Metallic-Pure-Gold-Spray-Paint-and-Primer-in-One-245221/100623088), and [clear #271913, Walmart $8.27](https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Clear-12-oz/44689465). Manufacturer sources: [SPC-26 plastic-primer TDS](https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Specialty/SPC-26_Specialty_Plastic_Primer_Spray_TDS_1.ashx), [ROC-89 acrylic-enamel TDS](https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Rust-Oleum/ROC-89_Acrylic_Enamel_2X_Coverage_TDS_1.ashx), [Aluminum #314030 page](https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/314030), [Universal Metallic #245221 TDS](https://www.rustoleum.com/-/media/611D89035C15495CAE694A62C7B82D94.pdf), and [Filler Primer #249279 ATO-58 TDS](https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Automotive/ATO-58_2_in_1_Filler_and_Sandable_Primer_TDS.ashx).

Other observed references: [Adafruit #1463 ring $9.95](https://www.adafruit.com/product/1463), [#2226 Jewel $5.95 each](https://www.adafruit.com/product/2226), [#4864 Pico $4.00](https://www.adafruit.com/product/4864), [#1260 Flora four-pack $6.50](https://www.adafruit.com/product/1260), [#1663 disconnect $1.50 per pair](https://www.adafruit.com/product/1663), and [#1566 power bank $39.95](https://www.adafruit.com/product/1566). [Adafruit #1787](https://www.adafruit.com/product/1787) showed $1.50 but was out of stock; higher workbook prices are substitute allowances. [N139-659 DK Hardware](https://www.dkhardware.com/national-hardware-5006009-broad-hinge-2-l-product-5561207.html) was budgeted at $3.80 each; verify clearance and cart price. The [ITW World SR 50 example](https://www.hudson4supplies.com/usen/index.php/itw-world-sr-50-body-ladderloc-black.html?___from_store=default&___store=us_website_en_manufacturing) and [22 AWG USB-A pigtail example](https://www.amazon.com/HCFeng-Pigtail-Extension-Connector-2PacK-1M/dp/B0F8V1B91Y) support the hardware specifications; their prices remain allowances. Current prices can change.

## Regenerate and update

From the repository root, run **node costs/refresh-estimates.mjs** using the selected Node runtime. It reads only aggregate totals from ignored **private/Workshop/plates.json**, requires B4 and zero errors/warnings, checks verified wearable counts, updates **costs/estimates.json**, runs the workbook builder and refreshes this table and print summary. The public JSON contains aggregate counts, mass, time and budget ranges, without part IDs or plate locations. **node costs/build-budget.mjs** rebuilds the workbook from **costs/estimates.json** without reading private inputs. The builder reopens the XLSX, scans formula errors, checks a linked source, and verifies that adding 1 kg to the editable PETG mass increases the roll count and scenario cost.
`;
await fs.writeFile(path.join(root, 'costs', 'README.md'), readme, 'utf8');
