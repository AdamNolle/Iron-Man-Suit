import fs from 'node:fs/promises';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const sourcePath = path.resolve(process.env.BUDGET_PLATES_FILE || path.join(root, 'private', 'Workshop', 'plates.json'));
const manifestPath = path.resolve(process.env.BUDGET_MANIFEST_FILE || path.join(root, 'private', 'Workshop', 'manifest.json'));
const estimatesPath = path.resolve(process.env.BUDGET_ESTIMATES_FILE || path.join(root, 'costs', 'estimates.json'));
const source = JSON.parse(await fs.readFile(sourcePath, 'utf8'));
const manifest = JSON.parse(await fs.readFile(manifestPath, 'utf8'));
const expectedColors = ['Red', 'Gold', 'Silver', 'Black', 'Translucent'];
if (source.manifestRevision !== 'C1') throw new Error(`C1 refresh stopped: expected manifestRevision C1, received ${source.manifestRevision ?? 'missing'}`);
if (manifest.revision !== 'C1' || !Array.isArray(manifest.parts)) throw new Error('C1 refresh stopped: expected matching C1 manifest.json with a parts array');
if (!Array.isArray(source.plates) || !Array.isArray(source.extras)) throw new Error('C1 refresh stopped: plates and extras arrays are required');
if (!source.plates.length) throw new Error('C1 refresh stopped: no wearable plates found');
if (source.extras.length !== 2) throw new Error(`C1 refresh stopped: expected two Generic test beds, found ${source.extras.length}`);

function validatePlate(p, groupName) {
  if (p.status !== 'verified') throw new Error(`${groupName}: plate has non-verified status`);
  if ((p.warnings?.length ?? 0) !== 0) throw new Error(`${groupName}: warning present; budget refresh stopped`);
  if (!expectedColors.includes(p.filament)) throw new Error(`${groupName}: unsupported filament group ${p.filament ?? 'missing'}`);
  for (const key of ['verifiedPartCount', 'filamentGrams', 'estimatedSeconds']) {
    if (!Number.isFinite(Number(p[key])) || Number(p[key]) < 0) throw new Error(`${groupName}: invalid ${key}`);
  }
}
for (const p of source.plates) {
  validatePlate(p, 'wearable');
  if (!['Common', '43', '46'].includes(p.mark)) throw new Error(`C1 refresh stopped: unsupported wearable mark ${p.mark}`);
}
for (const p of source.extras) {
  validatePlate(p, 'generic extra');
  if (p.mark !== 'Generic') throw new Error(`C1 refresh stopped: generic test plate has mark ${p.mark}`);
}
const extraColors = source.extras.map(p => p.filament).sort();
if (extraColors.join(',') !== 'Black,Red') throw new Error(`C1 refresh stopped: expected one Black fit kit and one Red finish kit, found ${extraColors.join(',')}`);
const allowIncomplete = process.env.BUDGET_ALLOW_INCOMPLETE === '1';
const materialTotals = Object.fromEntries(['Common', '43', '46'].map(mark => [mark, { primary2mmPieces: 0, overlay1mmPieces: 0, softTabSets: 0, stitchFreeOverlayTabSets: 0, digitTabSets: 0, overlayCount: 0, digitCount: 0, detailsPresent: true }]));
const manifestById = new Map(manifest.parts.map(part => [part.id, part]));
if (manifestById.size !== manifest.parts.length) throw new Error('C1 refresh stopped: manifest.json contains duplicate part IDs');
const referencedIds = new Set();
for (const p of source.plates) {
  const record = materialTotals[p.mark];
  if (!Array.isArray(p.parts) || p.parts.length !== Number(p.verifiedPartCount)) throw new Error('C1 detail join stopped: plate part references do not match verifiedPartCount');
  for (const partRef of p.parts) {
    const item = manifestById.get(partRef.id);
    if (!item) throw new Error('C1 detail join stopped: a plate part is missing from manifest.json');
    if (referencedIds.has(partRef.id)) throw new Error('C1 detail join stopped: wearable part ID appears on more than one plate');
    referencedIds.add(partRef.id);
    const d = item.details ?? {};
    const hasEyeletPairs = d.eyeletPairs !== null && d.eyeletPairs !== undefined && Number.isFinite(Number(d.eyeletPairs));
    const hasStitches = Array.isArray(d.stitches);
    const needsEyeletCount = item.mount === 'overlay' || item.mount === 'lace' || d.eyeletPairs !== undefined;
    const needsStitchCount = item.mount === 'overlay';
    if ((needsEyeletCount && !hasEyeletPairs) || (needsStitchCount && !hasStitches) || typeof item.mount !== 'string') record.detailsPresent = false;
    if (hasEyeletPairs) record.primary2mmPieces += Number(d.eyeletPairs);
    if (hasStitches) record.overlay1mmPieces += d.stitches.length;
    if (item.mount === 'overlay' && (!hasStitches || d.stitches.length === 0)) {
      record.overlayCount += 1;
      record.softTabSets += 3;
      record.stitchFreeOverlayTabSets += 3;
    }
    if (item.mount === 'digit') {
      record.digitCount += 1;
      record.softTabSets += 3;
      record.digitTabSets += 3;
    }
  }
}
if (!allowIncomplete && Object.values(materialTotals).some(v => !v.detailsPresent)) {
  throw new Error('C1 refresh stopped: manifest.json entries must include details.eyeletPairs, details.stitches and mount. Set BUDGET_ALLOW_INCOMPLETE=1 only for isolated scratch testing.');
}
for (const value of Object.values(materialTotals)) delete value.detailsPresent;

const aggregate = (plates) => ({
  plateCount: plates.length,
  partCount: plates.reduce((n, p) => n + Number(p.verifiedPartCount), 0),
  filamentGrams: Number(plates.reduce((n, p) => n + Number(p.filamentGrams), 0).toFixed(2)),
  estimatedSeconds: plates.reduce((n, p) => n + Number(p.estimatedSeconds), 0),
  printHours: Number((plates.reduce((n, p) => n + Number(p.estimatedSeconds), 0) / 3600).toFixed(6)),
  verifiedPlateCount: plates.length,
  warningCount: 0,
});
const groupsByColor = Object.fromEntries(expectedColors.map(color => [color, {
  common: aggregate(source.plates.filter(p => p.filament === color && p.mark === 'Common')),
  mark43: aggregate(source.plates.filter(p => p.filament === color && p.mark === '43')),
  mark46: aggregate(source.plates.filter(p => p.filament === color && p.mark === '46')),
  extras: aggregate(source.extras.filter(p => p.filament === color)),
}]));
const allWearableByMark = {
  common: aggregate(source.plates.filter(p => p.mark === 'Common')),
  mark43: aggregate(source.plates.filter(p => p.mark === '43')),
  mark46: aggregate(source.plates.filter(p => p.mark === '46')),
};
const groups = { ...allWearableByMark, extras: aggregate(source.extras) };
const countedParts = groups.common.partCount + groups.mark43.partCount + groups.mark46.partCount;
if (countedParts !== Number(source.wearableParts)) throw new Error(`Wearable count mismatch: aggregates ${countedParts}, source ${source.wearableParts}`);
if (groups.common.plateCount + groups.mark43.plateCount + groups.mark46.plateCount !== source.plates.length) throw new Error('Per-mark plate counts do not reconcile with source');
const expectedCountsByColor = expectedColors.reduce((acc, color) => {
  const g = groupsByColor[color];
  acc[color] = g.common.partCount + g.mark43.partCount + g.mark46.partCount + g.extras.partCount;
  return acc;
}, {});
if (Object.values(expectedCountsByColor).reduce((a, b) => a + b, 0) !== countedParts + groups.extras.partCount) throw new Error('Per-color counts do not reconcile with all wearable and extra parts');

const previous = await fs.readFile(estimatesPath, 'utf8').then(JSON.parse).catch(() => ({}));
const assumptions = {
  salesTaxRate: 0.0825,
  spareAllowanceRate: 0.10,
  contingencyRate: 0.15,
  shippingUsd: { oneSuit: 35, sharedBaseBothPanels: 50, twoSuits: 65 },
  printerAverageDrawKw: 0.10,
  electricityUsdPerKwh: 0.18,
  petgRollKg: 1,
  colorFilamentUsdPerRoll: {
    low: { Red: 25.49, Gold: 25.49, Silver: 25.49, Black: 25.49, Translucent: 25.49 },
    budget: { Red: 25.49, Gold: 25.49, Silver: 25.49, Black: 25.49, Translucent: 25.49 },
    high: { Red: 32.29, Gold: 32.29, Silver: 32.29, Black: 32.29, Translucent: 32.29 },
  },
  ...(previous.assumptions ?? {}),
};
const output = {
  schemaVersion: 2,
  updatedAt: new Date().toISOString().slice(0, 10),
  currency: 'USD',
  source: {
    revision: 'C1',
    printer: source.printer?.name,
    profile: source.profile?.print,
    material: source.profile?.material,
    supportStyle: source.profile?.supportStyle,
    slicerVersion: source.profile?.slicerVersion,
    plateCount: source.plates.length,
    wearablePartCount: Number(source.wearableParts),
    verifiedWearablePlateCount: source.plates.length,
    extraPlateCount: source.extras.length,
    warningCount: 0,
    extraDescription: 'Hand-test fit kit (Black) plus finish coupon kit (Red); counted once per scenario.',
  },
  groups,
  groupsByColor,
  consumables: { byMark: materialTotals, rule: 'Join each plate part ID to manifest.json; count details.eyeletPairs for 2 mm pieces, details.stitches.length for 1 mm pieces, and three pre-cut soft tabs per stitch-free overlay part and per digit part.' },
  assumptions,
  scenarios: {},
};

// Keep private plate names, ids, paths and per-part detail out of the public aggregate.
await fs.writeFile(estimatesPath, `${JSON.stringify(output, null, 2)}\n`, 'utf8');
console.log(JSON.stringify({ revision: 'C1', colors: expectedColors.map(color => ({ color, ...groupsByColor[color] })), groups, warningCount: 0 }, null, 2));
const run = spawnSync(process.execPath, [path.join(root, 'costs', 'build-budget.mjs')], { cwd: root, stdio: 'inherit', env: { ...process.env, BUDGET_ESTIMATES_FILE: estimatesPath } });
if (run.status !== 0) throw new Error(`build-budget.mjs failed with exit status ${run.status}`);
const refreshed = JSON.parse(await fs.readFile(estimatesPath, 'utf8'));
const money = n => `$${Math.round(n).toLocaleString('en-US')}`;
const fmt = n => Number(n).toFixed(3);
const scenarioRows = [
  ['Mark 43 alone', refreshed.scenarios.mark43Alone],
  ['Mark 46 alone', refreshed.scenarios.mark46Alone],
  ['One shared base + both panel sets', refreshed.scenarios.sharedBaseBothPanels],
  ['Two complete sets', refreshed.scenarios.twoCompleteSets],
].map(([name,s]) => `| ${name} | ${money(s.printColor.lowUsd)} | **${money(s.printColor.budgetUsd)}** | ${money(s.printColor.highUsd)} | ${money(s.fullyFinished.lowUsd)} | **${money(s.fullyFinished.budgetUsd)}** | ${money(s.fullyFinished.highUsd)} | ${fmt(s.filamentKg)} | ${s.printHours.toFixed(1)} h | ${money(s.printedEnergyUsd)} | ${s.petgRolls} |`).join('\n');
const colorRows = ['Red','Gold','Silver','Black','Translucent'].map(color =>
  `| ${color} | ${refreshed.assumptions.colorFilamentUsdPerRoll.budget[color].toFixed(2)} | ${Object.values(refreshed.scenarios).map(s => s.rollsByColor[color]).join(' / ')} |`).join('\n');
const consumableRows = [['Common','Common'],['43','Mark 43'],['46','Mark 46']].map(([mark,label]) => {
  const c = refreshed.consumables.byMark[mark];
  return `| ${label} | ${c.primary2mmPieces} | ${c.overlay1mmPieces} | ${Math.ceil(c.overlay1mmPieces/100)} | ${c.overlayCount} | ${c.digitCount} | ${c.stitchFreeOverlayTabSets} | ${c.digitTabSets} | ${c.softTabSets} | ${Math.ceil(c.softTabSets/140)} |`;
}).join('\n');
const g = refreshed.groups;
const readme = `# Mark 43 and Mark 46 suit budget

Price review ${refreshed.updatedAt}. The [editable workbook](../outputs/mark43-46-budget/Mark%2043%20and%2046%20Suit%20Budget.xlsx) shows an itemized, editable BOM and both the printed-color baseline and optional painted finish. Prices are USD. The estimates are planning snapshots, not quotes.

| Scenario | Print-color low | Print-color budget | Print-color high | Sprayed low | Sprayed budget | Sprayed high | PETG kg | Printer hours | Printer electricity | 1 kg rolls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
${scenarioRows}

The single-variant cases include one common base, one panel set and both generic test kits counted once. The shared wardrobe case includes one common base, both panel sets and tests. The two-complete-set case counts two common bases, one set of each alternate panels and tests once. Roll counts round up separately for each color after the 10% spool allowance. Printer hours are modeled for one MK3S+ and exclude idle/repair time.

## C1 sliced inputs

${refreshed.source.revision} grouped PrusaSlicer data contains ${g.common.partCount + g.mark43.partCount + g.mark46.partCount} wearable parts over ${refreshed.source.plateCount} verified plates and ${g.extras.partCount} generic test parts over ${g.extras.plateCount} plates, with no warnings. Totals by group (supports and brim included): Common ${g.common.filamentGrams.toFixed(2)} g / ${g.common.printHours.toFixed(2)} h; Mark 43 ${g.mark43.filamentGrams.toFixed(2)} g / ${g.mark43.printHours.toFixed(2)} h; Mark 46 ${g.mark46.filamentGrams.toFixed(2)} g / ${g.mark46.printHours.toFixed(2)} h; tests ${g.extras.filamentGrams.toFixed(2)} g / ${g.extras.printHours.toFixed(2)} h. The test set includes the black hand-fit kit and red finish coupon kit once per scenario.

| Color | Observed US 1 kg price | Rolls in scenarios (43 / 46 / shared / two suits) |
| --- | ---: | ---: |
${colorRows}

Color choices use Prusament PETG Carmine Red, Yellow Gold, Urban Grey (silver/pewter), Jet Black and Clear. Official US listings show 1.75 mm filament, 1 kg rolls, supported Prusa FDM profiles and a 0.4 mm brass nozzle. The observed official US price is $25.49 per roll with free US delivery; the high band uses a $32.29 Printed Solid listing snapshot. Product links: [Red](https://www.prusa3d.com/product/prusament-petg-carmine-red-1kg/?country=US&currency=usd), [Gold](https://www.prusa3d.com/product/prusament-petg-yellow-gold-1kg/?country=US&currency=usd), [Silver](https://www.prusa3d.com/product/prusament-petg-urban-grey-1kg/?country=US&currency=usd), [Black](https://www.prusa3d.com/product/prusament-petg-jet-black-1kg/?country=US&currency=usd), [Translucent Clear](https://www.prusa3d.com/en/product/prusament-petg-clear-1kg/), and [Printed Solid $32.29 example](https://www.printedsolid.com/products/prusament-petg-jet-black-1kg-nfc).

## Printed-color baseline

The active build is PETG printed in the five color groups on the owned MK3S+. It includes one plug-together Light My Bricks electronics kit per suit. Its six purchase lines total $173.88: 2 Meteor Micro White two-packs, 3 USB Power Banks (3350 mAh), 3 Flux Belts 30 cm, 2 Dock 3 two-packs (3 installed), 1 Belt 15 cm two-pack and 1 Belt 30 cm two-pack. Direct listings: [Meteor Micro](https://www.lightmybricks.com/products/lmb-2-0-meteor-light-micro-white-2-pack), [USB bank](https://www.lightmybricks.com/products/lmb-2-0-usb-power-bank-3350-mah), [Flux Belt 30 cm](https://www.lightmybricks.com/products/lmb-2-0-flux-belt-30cm), [Dock 3](https://www.lightmybricks.com/products/lmb-2-0-dock-3-2-pack), [Belt 15 cm](https://www.lightmybricks.com/products/lmb-2-0-belt-15cm-2-pack), and [Belt 30 cm](https://www.lightmybricks.com/products/lmb-2-0-belt-30cm-2-pack). Source status says product specs and stock checked; installed fit, runtime, flex and release tests remain pending.

Soft kit includes a ready-made front-zip union suit with rear zip access flap, lightweight lace-up trainers, removable clip suspenders, soft belt/support allowance, pre-cut comfort pads and guards, low-force peel tabs, prefinished soft loops, 12/25/50 mm textile keepers and low-profile cosmetic dots. Fit and peel force need an on-body check. The refresh joins each local plate part ID to its manifest entry, then aggregates 2 mm pieces from details.eyeletPairs, 1 mm pieces from details.stitches.length, and three soft mated dot tabs per stitch-free overlay part and per digit part. IDs and per-part locations are not written to public estimates.

| Mark group | 2 mm lace pieces | 1 mm stitch pieces | 100-piece tie packs | Stitch-free overlays | Digit / glove parts | Overlay dot sets | Digit / glove dot sets | Total mated sets | 140-set dot packs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
${consumableRows}

2 mm lace unit costs use [Bead World’s 2 mm braided polyester at $0.25/ft](https://beadworld.com/red-2mm-braided-polyester-cord-sold-by-the-foot/) plus an explicit planning allowance for supplier cutting, bundling and shipping; a ready-cut 150–200 mm SKU was not found. The 1 mm unit costs use [1 mm black polyester cord at $0.35/yd](https://fancysangerman.com/products/korean-polyester-cord-1mm-black-per-yard) plus the same kind of pre-cut processing allowance. These are estimates for soft lengths with no metal or hard ends. Low-profile tabs use [VELCRO Brand 140-set pre-cut dots, observed $20.32](https://www.amazon.com/VELCRO-Brand-Adhesive-Classroom-Organization/dp/B0D4VVG1X3). These tabs are for cosmetic positioning; do not rely on them for structural or load-bearing retention.

Jarvis audio includes one removable open-ear Bluetooth boom-mic headset allowance per suit. The Shokz OpenComm2 UC product page lists $199.95 and a swivel boom microphone; keep the boom clear of the faceplate sweep. The optional 8BitDo Micro HID item is quantity zero; keyboard mode can map buttons, but the manufacturer store listing was sold out when checked. Confirm foreground Enter behavior before adding one.

## Optional painted finish

The full-finish column adds an optional DIY single-component 1K stack and supplies: four Rust-Oleum Specialty Plastic Primer #209460, two 2X gloss black #271903, four gloss red #271920, two Aluminum #314030, three Universal Metallic Pure Gold #245221, one Champagne Mist #261415, four 2X gloss clear #271913, two 3M glazing/spot putty tubes, abrasives, masking, cleaners and PPE. Metallic Pure Gold and Champagne Mist are separate color options. Primer SPC-26 lists plastic substrates but not PETG; 2X ROC-89 says most plastic but does not name PETG. ATO-63 metallic instructions do not recommend clear over #245221. Print and fully cure a coupon in each filament, follow each current label/SDS and test the entire intended stack before spraying wearable parts. No 2K isocyanate products are included. A suitable ventilated spray location is required; PPE is not a substitute for ventilation.

## Model assumptions and exclusions

Tax defaults to 8.25%, non-filament spare allowance to 10%, contingency to 15%, average printer draw to 0.10 kW and electricity to $0.18/kWh. Shipping allowances are $35 for one suit, $50 for the shared-base configuration and $65 for two sets; replace them with destination-specific cart values. Whole PETG rolls are rounded separately by color after the 10% material reserve. The budget never charges both fractional kilogram PETG and full rolls.

The scope has no required metal, screws, nuts, printed inserts, sewing, custom wiring/soldering, stand, anchors, workshop tools, fan or powered visor. The existing PC/server, owned MK3S+, labor, footwear already owned and software/CAD are excluded. Base garments, laces, peel tabs and consumer electronics need fit and use trials. The suit has no safety rating or certified load-bearing component.

## Regenerate

From the repository root run \`node costs/refresh-estimates.mjs\` with the project-selected Node runtime. It requires matching C1 revisions in \`private/Workshop/plates.json\` and \`private/Workshop/manifest.json\`; every wearable and test plate must be verified, warning-free, assigned to Red/Gold/Silver/Black/Translucent, and counts must reconcile. It writes only aggregate values to \`costs/estimates.json\`, generates/reopens/tests the workbook and refreshes this README. No private plate IDs, names, paths or per-part data are published. It joins the private per-plate part references to manifest entries only to total lacing and soft-tab counts. \`node costs/build-budget.mjs\` rebuilds from aggregate estimates without reading private inputs. For isolated testing, \`BUDGET_PLATES_FILE\`, \`BUDGET_MANIFEST_FILE\`, \`BUDGET_ESTIMATES_FILE\`, \`BUDGET_OUTPUT_DIR\` and \`BUDGET_PREVIEW_DIR\` redirect temporary files into ignored scratch.
`;
const scratchMode = ['BUDGET_ESTIMATES_FILE','BUDGET_OUTPUT_DIR','BUDGET_PREVIEW_DIR'].some(key => Boolean(process.env[key]));
if (!scratchMode) await fs.writeFile(path.join(root, 'costs', 'README.md'), readme, 'utf8');
