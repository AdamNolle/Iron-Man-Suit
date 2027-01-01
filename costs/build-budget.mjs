import fs from 'node:fs/promises';
import path from 'node:path';
import { SpreadsheetFile, Workbook } from '@oai/artifact-tool';

const estimatesFile = process.env.BUDGET_ESTIMATES_FILE || 'costs/estimates.json';
const outputDir = process.env.BUDGET_OUTPUT_DIR || 'outputs/mark43-46-budget';
const outputFile = path.join(outputDir, 'Mark 43 and 46 Suit Budget.xlsx');
const estimates = JSON.parse(await fs.readFile(estimatesFile, 'utf8'));
if (estimates.source?.revision !== 'C1' || !estimates.groupsByColor) throw new Error('Budget builder accepts C1 color-grouped estimates only; run refresh after C1 plates are verified.');
const colors = ['Red', 'Gold', 'Silver', 'Black', 'Translucent'];
const groups = estimates.groups;
const assumptions = estimates.assumptions;
const sources = {
  red: 'https://www.prusa3d.com/product/prusament-petg-carmine-red-1kg/?country=US&currency=usd',
  gold: 'https://www.prusa3d.com/product/prusament-petg-yellow-gold-1kg/?country=US&currency=usd',
  silver: 'https://www.prusa3d.com/product/prusament-petg-urban-grey-1kg/?country=US&currency=usd',
  black: 'https://www.prusa3d.com/product/prusament-petg-jet-black-1kg/?country=US&currency=usd',
  translucent: 'https://www.prusa3d.com/en/product/prusament-petg-clear-1kg/',
  lightKit: 'https://www.lightmybricks.com/products/lmb-2-0-usb-power-bank-3350-mah',
  tights: 'https://www.32degrees.com/products/mens-lightweight-baselayer-legging',
  trainers: 'https://www.walmart.com/ip/RBX-Active-Men-s-Sneaker-Air-Mesh-Lightweight-Training-Shoe/5045972695',
  suspenders: 'https://www.amazon.com/CTM-Elastic-Clip-End-Compliant-Suspenders/dp/B00191P8JC',
  cord: 'https://shellycragimports.com/products/waxed-polyester-braided-cord-black?variant=32714500669484',
  lace: 'https://beadworld.com/red-2mm-braided-polyester-cord-sold-by-the-foot/',
  thinTies: 'https://fancysangerman.com/products/korean-polyester-cord-1mm-black-per-yard',
  softTabs: 'https://www.amazon.com/VELCRO-Brand-Adhesive-Classroom-Organization/dp/B0D4VVG1X3',
  softTies: 'https://www.nomartirechanger.com/ml-soft-tie-18x1-sold-in-a-set.html',
  keepers: 'https://www.amazon.com/Plastic-Keeper-Square-Backpack-Webbing/dp/B075ZPZ3KK',
  dots: 'https://www.amazon.com/VELCRO-Brand-Adhesive-Classroom-Organization/dp/B0D4VVG1X3',
  headset: 'https://shokz.com/products/opencomm2uc-2025-upgrade',
  hid: 'https://www.8bitdo.com/micro/',
  primer: 'https://farmstore.com/product/home-outdoor-living/tools-hardware-diy/paint-coating/rust-oleum-209460-specialty-plastic-primer-spray-paint-plastic-primer-white-12-oz-aerosol-can-15643',
  redPaint: 'https://www.mccoys.com/shop/p/4730594-052303-26/rust-oleum-271920-automotive-spray-paint-gloss-red-12-oz-can',
  blackPaint: 'https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Black-12-oz/44685934',
  silverPaint: 'https://www.theisens.com/products/rust-oleum-acrylic-enamel-2x-spray-paint-in-aluminum-12-oz',
  goldPaint: 'https://www.homedepot.com/p/Rust-Oleum-Universal-11-oz-All-Surface-Metallic-Pure-Gold-Spray-Paint-and-Primer-in-One-245221/100623088',
  paleGold: 'https://www.amazon.com/Rust-Oleum-261415-Universal-Metallic-Champagne/dp/B00L3WBCME',
  clearPaint: 'https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Clear-12-oz/44689465',
  primerTds: 'https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Specialty/SPC-26_Specialty_Plastic_Primer_Spray_TDS_1.ashx',
  enamelTds: 'https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Rust-Oleum/ROC-89_Acrylic_Enamel_2X_Coverage_TDS_1.ashx',
  goldTds: 'https://www.rustoleum.com/-/media/611D89035C15495CAE694A62C7B82D94.pdf',
  putty: 'https://www.3m.com/3M/en_US/p/d/b40069425/',
  sanding: 'https://www.3m.com/3M/en_US/p/c/abrasives/sanding/sanding-sheets/',
  mask: 'https://www.grainger.com/search?searchQuery=3M%206502QL',
  misc: 'Planning allowance; exact compatible size/fit depends on physical fitting.',
};
const row = (category, item, scope, qty, unit, low, budget, high, url, note, kind = 'Base') => ({ category, item, scope, qty, unit, low, budget, high, url, note, kind });
const bomRows = [];
for (const color of colors) {
  const sourceUrl = sources[color.toLowerCase()];
  const colorLabel = { Red: 'Carmine Red', Gold: 'Yellow Gold', Silver: 'Urban Grey (silver/pewter)', Black: 'Jet Black', Translucent: 'Clear' }[color];
  bomRows.push(row('Filament', `Prusament PETG ${colorLabel}, 1 kg / 1.75 mm`, color, 1, 'whole 1 kg roll', 25.49, 25.49, 32.29, sourceUrl,
    'One roll is purchased per color group after 10% spool allowance and scenario-specific rounding. Prusa lists 1.75 mm PETG, supports all Prusa FDM profiles, and recommends a 0.4 mm brass nozzle. High is the observed Printed Solid $32.29 PETG retail snapshot; standard official US price is $25.49 with free US delivery.'));
}
bomRows.push(
  row('Plug-in electronics', 'Light My Bricks C1 plug-together electronics kit', 'Common', 1, 'kit / suit', 156.49, 173.88, 226.04, 'https://www.lightmybricks.com/', 'C1 tool-free list: 2× Meteor Micro White two-packs; 3× 3350 mAh USB banks; 3× Flux Belt 30 cm; 2× Dock 3 two-packs (3 docks installed); 1× Belt 15 cm two-pack; 1× Belt 30 cm two-pack. Parts subtotal exactly $173.88. Stock and physical fit/runtime still require build trials.'),
  row('Soft layers', 'Ready-made front-access torso base layer, polymer-only closure', 'Common', 1, 'top / wearer', 25, 55, 100, sources.misc, 'Category-level retail allowance for a washable front-access soft layer. Exact product remains fit-dependent; verify zipper/closure and pull are polymer so this purchase introduces no metal.'),
  row('Soft layers', 'Functional-fly lightweight baselayer leggings', 'Common', 1, 'pair / wearer', 6, 6.99, 18, sources.tights, '32 Degrees product listing describes a functional fly. The functional fly supports bathroom access with the back armor opened.'),
  row('Footwear', 'Lightweight lace-up trainers', 'Common', 1, 'pair / wearer', 25, 30.99, 55, sources.trainers, 'RBX mesh trainer listing example, $30.99. Choose actual size and stable sole with the wearer; suit parts are shoe covers and do not replace footwear.'),
  row('Garment support', 'Ready-made metal-free plastic-clip shoulder suspenders', 'Common', 1, 'set / wearer', 20, 24.94, 40, sources.suspenders, 'CTM product listing describes plastic clips and adjusters. Removable garment support only, not rated armor load-bearing gear.'),
  row('Garment support', 'Soft adjustable waist belt and removable garment clips', 'Common', 1, 'kit / wearer', 8, 18, 35, sources.misc, 'Planning allowance for a commercial soft belt and nonmetal garment clips. Select low-profile polymer components; no sewing or tools assumed.'),
  row('Padding and guards', 'Pre-cut soft edge guards and closed-cell comfort pads', 'Common', 1, 'kit / wearer', 12, 28, 55, sources.misc, 'Allowance for replaceable foam/edge padding at contact points. No load rating is implied; trim and fit by hand.'),
  row('Closures', 'Low-force hook-and-loop peel tabs, pre-cut', 'Common', 1, 'kit / wearer', 10, 22, 40, sources.misc, 'Planning allowance for broad soft hand-release tabs and rear access. Confirm peel force and movement retention in a fit trial; not structural hardware.'),
  row('Closures', 'Prefinished soft loop ties, 25 mm', 'Common', 2, 'pair', 10, 12.95, 20, sources.softTies, 'Commercial sewn loop ties, two pairs per suit. Price example is a two-piece set; use only as removable garment/retention aids, not load-rated hardware.'),
  row('Closures', 'Textile keeper assortment, 12 / 25 / 50 mm', 'Common', 1, 'assortment', 6, 16, 30, sources.keepers, 'Allowance for plastic keepers at small, standard and shoulder-webbing widths. Exact assortment depends on stock; do not force a keeper onto the garment.'),
  row('Jarvis audio', 'Open-ear Bluetooth boom-mic headset, Shokz OpenComm2 UC example', 'Common', 1, 'headset / wearer', 130, 199.95, 230, sources.headset, 'Source-backed price snapshot $199.95. Open-ear frame and swiveling DSP boom mic; choose placement clear of the faceplate sweep and keep headset removable with armor.'),
  row('Jarvis controls', 'Optional Bluetooth HID button for foreground Enter PTT', 'Common', 0, 'device / wearer', 15, 24.99, 40, sources.hid, '8BitDo Micro supports Keyboard Mode and button mapping; manufacturer store snapshot is sold out. Baseline quantity is zero; set to one only after current availability and foreground Enter behavior are confirmed.'),
  row('Finish option', 'Rust-Oleum Specialty Plastic Primer #209460, 12 oz', 'Common', 4, 'can', 7, 7.99, 15, sources.primer, 'Optional DIY 1K finish only. SPC-26 lists plastic, not PETG; same-filament swatch and full cure required. No claim of proven PETG adhesion.', 'Finish'),
  row('Finish option', 'Rust-Oleum Acrylic Enamel 2X gloss black #271903, 12 oz', 'Common', 2, 'can', 7, 8.27, 17, sources.blackPaint, 'Optional 1K black. Manufacturer ROC-89 says most plastics but does not name PETG; test coupon.', 'Finish'),
  row('Finish option', 'Rust-Oleum Acrylic Enamel 2X gloss red #271920, 12 oz', 'Common', 4, 'can', 8, 10.41, 17, sources.redPaint, 'Optional 1K red, source price $10.41. Complete adhesion and compatibility stack remains a coupon gate.', 'Finish'),
  row('Finish option', 'Rust-Oleum Acrylic Enamel 2X Aluminum #314030, 12 oz', 'Common', 2, 'can', 8, 9.99, 17, sources.silverPaint, 'Optional 1K aluminum/silver, source price $9.99. ROC-89 does not name PETG.', 'Finish'),
  row('Finish option', 'Rust-Oleum Universal Metallic Pure Gold #245221, 11 oz', 'Common', 3, 'can', 8, 10.48, 18, sources.goldPaint, 'Optional metallic gold, separate from filament gold. Manufacturer sheet does not recommend clear coat; isolate it or test complete stack.', 'Finish'),
  row('Finish option', 'Rust-Oleum Universal Metallic Champagne Mist #261415, 11 oz', 'Common', 1, 'can', 9, 11.29, 18, sources.paleGold, 'Second, paler metallic gold finish; apply as an isolated detail unless coupon verifies stack.', 'Finish'),
  row('Finish option', 'Rust-Oleum Acrylic Enamel 2X gloss clear #271913, 12 oz', 'Common', 4, 'can', 7, 8.27, 17, sources.clearPaint, 'Optional 1K clear. Do not clear Pure Gold without a successful same-filament compatibility swatch.', 'Finish'),
  row('Finish option', '3M glazing and spot putty #907SRP, 4.5 oz', 'Common', 2, 'tube', 7, 10, 16, sources.putty, 'Optional finish consumable, two small tubes for shallow print defects after a coupon test.', 'Finish'),
  row('Finish option', 'Sanding and finishing abrasive assortment', 'Common', 1, 'kit', 24, 42, 70, sources.sanding, 'Optional finish supply allowance for progressive hand sanding and cured primer preparation.', 'Finish'),
  row('Finish option', 'Masking tape and film', 'Common', 2, 'kit', 8, 14, 24, 'https://www.3m.com/3M/en_US/p/c/automotive-aftermarket/paint-preparation/masking/', 'Optional masking for color breaks and moving interfaces.', 'Finish'),
  row('Finish option', 'Cleaning wipes, detergent and tack cloths', 'Common', 1, 'kit', 8, 16, 28, 'https://www.3m.com/3M/en_US/p/d/b40069679/', 'Use PETG-safe cleaning only; avoid untested aggressive solvents.', 'Finish'),
  row('Finish option', 'Half-mask respirator and OV/P100 cartridges', 'Common', 1, 'kit', 48, 75, 120, sources.mask, 'Optional PPE planning allowance; follow product labels and current SDS. Suitable ventilation remains necessary.', 'Finish'),
  row('Finish option', 'Eye protection, nitrile gloves and disposable coverall', 'Common', 1, 'kit', 20, 38, 65, 'https://www.grainger.com/', 'Optional spray and sanding PPE allowance.', 'Finish'),
  row('Finish option', 'Extra Mark 43 panel color supplies', 'Mark 43', 1, 'kit', 8, 15, 25, sources.redPaint, 'Incremental color masking/material allowance for alternate panels.', 'Finish'),
  row('Finish option', 'Extra Mark 46 panel color supplies', 'Mark 46', 1, 'kit', 8, 15, 25, sources.redPaint, 'Incremental color masking/material allowance for alternate panels.', 'Finish'),
  row('Operations', 'MK3S+ electricity for estimated print time', 'Common', 1, 'suit base', 0, 0, 0, 'Planning input; 0.10 kW × $0.18/kWh default.', 'Calculated from the aggregate print hours and editable energy assumptions.')
);
for (const [mark, scope] of [['Common','Common'],['43','Mark 43'],['46','Mark 46']]) {
  const c = estimates.consumables?.byMark?.[mark] ?? { primary2mmPieces:0, overlay1mmPieces:0, softTabSets:0 };
  if (c.primary2mmPieces > 0) bomRows.push(row('Primary panel lacing', `2 mm soft polyester lace, pre-cut 150–200 mm, ${scope}`, scope, c.primary2mmPieces, 'supplier-prepped piece', 0.29, 0.42, 0.60, sources.lace, 'Quantity is the aggregate details.eyeletPairs count. Base material is sourced at $0.25/ft in continuous 2 mm braided polyester; unit bands include a clearly marked supplier cutting/packaging allowance because an exact 150–200 mm cut SKU was not found. No end clips; confirm finished length on physical panel before ordering.'));
  if (c.overlay1mmPieces > 0) bomRows.push(row('Overlay stitching', `1 mm soft polyester tie, pre-cut 100–150 mm, ${scope}`, scope, Math.ceil(c.overlay1mmPieces / 100), '100-piece supplier-prepped pack', 20, 35, 60, sources.thinTies, `Quantity is ROUNDUP(details.stitches.length / 100). Cord base source is $0.35/yd; unit band includes supplier cutting/packaging allowance for flexible 100–150 mm pieces, without metal or hard clip ends.`));
  if (c.softTabSets > 0) bomRows.push(row('Overlay and digit soft tabs', `Pre-cut low-profile adhesive hook-and-loop dots, ${scope}`, scope, Math.ceil(c.softTabSets / 140), '140-set pack', 16, 20.32, 30, sources.softTabs, `Quantity is ROUNDUP(${c.softTabSets} required mated sets / 140 per pack): ${c.stitchFreeOverlayTabSets ?? 0} sets for stitch-free overlays and ${c.digitTabSets ?? 0} sets for digit/glove interfaces, three each. The separate general cosmetic-dot line was removed to avoid duplicate packs. These are supplemental cosmetic/positioning closures; do not use for load-bearing retention.`));
}

const scenarioDefs = [
  { key: 'mark43Alone', name: 'Mark 43 alone', mult: { common: 1, mark43: 1, mark46: 0, extras: 1 }, shipping: 'oneSuit' },
  { key: 'mark46Alone', name: 'Mark 46 alone', mult: { common: 1, mark43: 0, mark46: 1, extras: 1 }, shipping: 'oneSuit' },
  { key: 'sharedBaseBothPanels', name: 'One shared base + both panel sets', mult: { common: 1, mark43: 1, mark46: 1, extras: 1 }, shipping: 'sharedBaseBothPanels' },
  { key: 'twoCompleteSets', name: 'Two complete sets: one Mark 43 + one Mark 46', mult: { common: 2, mark43: 1, mark46: 1, extras: 1 }, shipping: 'twoSuits' },
];
const colorPrice = assumptions.colorFilamentUsdPerRoll;
const massForScenarioColor = (scenario, color) => {
  const c = estimates.groupsByColor[color];
  const m = scenario.mult;
  return (m.common * c.common.filamentGrams + m.mark43 * c.mark43.filamentGrams + m.mark46 * c.mark46.filamentGrams + m.extras * c.extras.filamentGrams) / 1000;
};
const hoursForScenario = s => s.mult.common * groups.common.printHours + s.mult.mark43 * groups.mark43.printHours + s.mult.mark46 * groups.mark46.printHours + s.mult.extras * groups.extras.printHours;
const kgForScenario = s => colors.reduce((n, color) => n + massForScenarioColor(s, color), 0);
const rollsForScenario = s => Object.fromEntries(colors.map(color => [color, Math.ceil(massForScenarioColor(s, color) * (1 + assumptions.spareAllowanceRate) / assumptions.petgRollKg)]));

const workbook = Workbook.create({ defaultFont: 'Aptos' });
const summary = workbook.worksheets.add('Summary');
const bom = workbook.worksheets.add('Detailed BOM');
const sheet = workbook.worksheets.add('Assumptions');
const palette = { navy: '#18324B', blue: '#DCEBFA', amber: '#FFF0C2', pale: '#EEF3F7', gray: '#5B6570', white: '#FFFFFF', red: '#A33138' };
const start = 6;
const last = start + bomRows.length - 1;
const baseCols = ['L','M','N','O','P','Q','R','S','T','U','V','W'];
const scenariosColumns = scenarioDefs.map((s, i) => ({ scenario: s, cols: baseCols.slice(i * 3, i * 3 + 3) }));
const scopeMultipliers = (scope, scenario) => {
  if (scope === 'Common') return scenario.mult.common;
  if (scope === 'Mark 43') return scenario.mult.mark43;
  if (scope === 'Mark 46') return scenario.mult.mark46;
  if (scope === 'Wardrobe') return 1;
  return 0;
};

// Assumptions sheet carries aggregate-only mass/time inputs and editable order/energy assumptions.
sheet.showGridLines = false;
sheet.getRange('B2').values = [['C1 print and purchase assumptions']];
sheet.getRange('B2:F2').format.font = { bold: true, size: 20, color: palette.navy };
sheet.getRange('B3').values = [['Yellow cells are editable. C1 grouped estimates are aggregate only; no private plate names or locations are included.']];
sheet.getRange('B3:F3').merge();
sheet.getRange('B3:F3').format.font = { italic: true, color: palette.gray };
sheet.getRange('B5:D5').values = [['Input','Value','Basis']];
sheet.getRange('B5:D5').format.fill = palette.navy;
sheet.getRange('B5:D5').format.font = { bold: true, color: palette.white };
const assumptionRows = [
  ['Sales tax rate', assumptions.salesTaxRate, 'Placeholder; replace with actual delivery location rate.'],
  ['Non-filament spare allowance', assumptions.spareAllowanceRate, 'Other material lines only. PETG spare mass is built into whole-roll rounding per color.'],
  ['Contingency', assumptions.contingencyRate, 'Applied after purchased inputs, shipping and tax.'],
  ['Shipping, one suit', assumptions.shippingUsd.oneSuit, 'Low/base/high use 60% / 100% / 170% of the allowance.'],
  ['Shipping, shared base + both panels', assumptions.shippingUsd.sharedBaseBothPanels, 'One order allowance.'],
  ['Shipping, two complete suits', assumptions.shippingUsd.twoSuits, 'One order allowance.'],
  ['Printer average draw, kW', assumptions.printerAverageDrawKw, 'Planning estimate until measured at the wall.'],
  ['Electricity price, $/kWh', assumptions.electricityUsdPerKwh, 'Editable local utility rate.'],
  ['PETG roll mass, kg', assumptions.petgRollKg, 'Whole roll quantity calculated separately for each filament color.'],
];
sheet.getRange(`B6:D${5 + assumptionRows.length}`).values = assumptionRows;
sheet.getRange(`C6:C${5 + assumptionRows.length}`).format.fill = palette.amber;
sheet.getRange('C6:C6').format.numberFormat = '0.00%';
sheet.getRange('C7:C8').format.numberFormat = '0.0%';
sheet.getRange('C9:C11').format.numberFormat = '$#,##0.00';
sheet.getRange('C12:C13').format.numberFormat = '0.00';
sheet.getRange('C14').format.numberFormat = '0.00';
sheet.getRange('B16:F16').values = [['Filament group','Common kg','Mark 43 kg','Mark 46 kg','Extras kg']];
sheet.getRange('B16:F16').format.fill = palette.navy;
sheet.getRange('B16:F16').format.font = { bold: true, color: palette.white };
const massRows = colors.map(color => {
  const c = estimates.groupsByColor[color];
  return [color, c.common.filamentGrams / 1000, c.mark43.filamentGrams / 1000, c.mark46.filamentGrams / 1000, c.extras.filamentGrams / 1000];
});
sheet.getRange('B17:F21').values = massRows;
sheet.getRange('C17:F21').format.fill = palette.amber;
sheet.getRange('C17:F21').format.numberFormat = '0.000';
sheet.getRange('B23:D23').values = [['Print group','Print hours','Plate count']];
sheet.getRange('B23:D23').format.fill = palette.navy;
sheet.getRange('B23:D23').format.font = { bold: true, color: palette.white };
sheet.getRange('B24:D27').values = [
  ['Common', groups.common.printHours, groups.common.plateCount],
  ['Mark 43', groups.mark43.printHours, groups.mark43.plateCount],
  ['Mark 46', groups.mark46.printHours, groups.mark46.plateCount],
  ['Extras (count once)', groups.extras.printHours, groups.extras.plateCount],
];
sheet.getRange('C24:C27').format.fill = palette.amber;
sheet.getRange('C24:C27').format.numberFormat = '#,##0.000';
sheet.getRange('D:D').format.columnWidth = 40;
sheet.getRange('B:B').format.columnWidth = 34;
sheet.getRange('C:C').format.columnWidth = 18;
sheet.getRange('E:F').format.columnWidth = 16;
sheet.getRange('B6:D27').format.wrapText = true;
sheet.getRange('B6:D14').format.rowHeight = 31;

// Detailed BOM with four editable scenario subtotals; optional coating rows are separate.
bom.showGridLines = false;
bom.getRange('B2').values = [['Detailed bill of materials']];
bom.getRange('B2:K2').format.font = { bold: true, size: 20, color: palette.navy };
bom.getRange('B3').values = [['Edit quantities and unit-price bands. The five color rows use rounded whole-roll purchases per color and scenario. Gold and the spray system are optional finish inputs.']];
bom.getRange('B3:K3').merge();
bom.getRange('B3:K3').format.wrapText = true;
bom.getRange('B3:K3').format.font = { italic: true, color: palette.gray, size: 10 };
bom.getRange('A5:W5').values = [[
  'Category','Item','Scope','Qty / suit','Unit','Low unit $','Budget unit $','High unit $','Vendor listing','Estimate basis / limitations','Cost type',
  '43 low','43 budget','43 high','46 low','46 budget','46 high','Shared low','Shared budget','Shared high','Two low','Two budget','Two high'
]];
bom.getRange('A5:W5').format.fill = palette.navy;
bom.getRange('A5:W5').format.font = { bold: true, color: palette.white, size: 9 };
bom.getRange('A5:W5').format.wrapText = true;
bom.getRange('A5:W5').format.rowHeight = 44;
bom.getRange(`A${start}:K${last}`).values = bomRows.map(r => [r.category,r.item,r.scope,r.qty,r.unit,r.low,r.budget,r.high,r.url,r.note,r.kind]);
bom.getRange(`I${start}:I${last}`).formulas = bomRows.map(r => r.url.startsWith('https://') ? `=HYPERLINK("${r.url}","Vendor page")` : `="${r.url.replaceAll('"','""')}"`);
bom.getRange(`F${start}:H${last}`).format.fill = palette.amber;
bom.getRange(`D${start}:D${last}`).format.fill = palette.amber;
bom.getRange(`D${start}:H${last}`).format.numberFormat = '$#,##0.00;($#,##0.00);-';
bom.getRange(`D${start}:D${last}`).format.numberFormat = '0.00';
bom.getRange(`A${start}:W${last}`).format.wrapText = true;
bom.getRange(`A${start}:W${last}`).format.verticalAlignment = 'center';
for (let i=0;i<bomRows.length;i++) {
  const r = start + i;
  const noteLines = Math.ceil(bomRows[i].note.length / 76);
  const itemLines = Math.ceil(bomRows[i].item.length / 34);
  bom.getRange(`A${r}:W${r}`).format.rowHeight = Math.min(96, Math.max(39, 16 + 12 * Math.max(noteLines, itemLines)));
}
bom.getRange(`F${start}:W${last}`).format.numberFormat = '$#,##0.00;($#,##0.00);-';
bom.getRange(`I${start}:I${last}`).format.font = { color: '#0563C1', underline: 'single', size: 9 };
for (let i = 0; i < bomRows.length; i++) {
  const r = start + i;
  const item = bomRows[i];
  const colorIndex = colors.indexOf(item.scope);
  for (const { scenario, cols } of scenariosColumns) {
    const [lowCol,budgetCol,highCol] = cols;
    if (item.kind === 'Filament') {
      const massRow = 17 + colorIndex;
      const m = scenario.mult;
      const expr = `(${m.common}*Assumptions!$C$${massRow}+${m.mark43}*Assumptions!$D$${massRow}+${m.mark46}*Assumptions!$E$${massRow}+${m.extras}*Assumptions!$F$${massRow})`;
      const roll = `ROUNDUP(${expr}*(1+Assumptions!$C$7)/Assumptions!$C$14,0)`;
      bom.getRange(`${lowCol}${r}:${highCol}${r}`).formulas = [[`=${roll}*F${r}*D${r}`,`=${roll}*G${r}*D${r}`,`=${roll}*H${r}*D${r}`]];
    } else {
      const multiplicity = scopeMultipliers(item.scope, scenario);
      if (multiplicity === 0) bom.getRange(`${lowCol}${r}:${highCol}${r}`).values = [[0,0,0]];
      else bom.getRange(`${lowCol}${r}:${highCol}${r}`).formulas = [[`=${multiplicity}*D${r}*F${r}`,`=${multiplicity}*D${r}*G${r}`,`=${multiplicity}*D${r}*H${r}`]];
    }
  }
}
bom.freezePanes.freezeRows(5);
const widths = {A:18,B:42,C:14,D:12,E:16,F:13,G:14,H:13,I:21,J:68,K:13,L:13,M:14,N:13,O:13,P:14,Q:13,R:14,S:15,T:14,U:13,V:14,W:13};
for (const [col,w] of Object.entries(widths)) bom.getRange(`${col}:${col}`).format.columnWidth = w;

// Summary uses separate print-only and sprayed-finish totals. Blue/yellow values remain spreadsheet inputs.
summary.showGridLines = false;
summary.getRange('B2').values = [['Mark 43 + Mark 46 | C1 printed-color budget']];
summary.getRange('B2:R2').format.font = { bold: true, size: 21, color: palette.navy };
summary.getRange('B3').values = [[`USD planning estimate | Price review ${estimates.updatedAt} | ${estimates.source.revision} verified color-grouped slice totals | MK3S+ / PETG`]];
summary.getRange('B3:R3').merge();
summary.getRange('B3:P3').format.font = { italic: true, color: palette.gray };
summary.getRange('B5:R5').values = [['Scenario','Print-color low','Print-color budget','Print-color high','Fully sprayed low','Fully sprayed budget','Fully sprayed high','What is counted','PETG kg','Print hours','1 kg rolls','Red','Gold','Silver','Black','Translucent','Printer energy $']];
summary.getRange('B5:R5').format.fill = palette.navy;
summary.getRange('B5:R5').format.font = { bold: true, color: palette.white, size: 9 };
summary.getRange('B5:R5').format.wrapText = true;
summary.getRange('B5:R5').format.rowHeight = 40;
summary.getRange('B6:B9').values = scenarioDefs.map(s => [s.name]);
summary.getRange('I6:I9').values = [
  ['One shared base, Mark 43 panels and both generic test kits'],
  ['One shared base, Mark 46 panels and both generic test kits'],
  ['One shared base, both panel sets and both generic test kits'],
  ['Two common bases, one panel set each and test kits counted once'],
];
const allBOMRange = (col) => `'Detailed BOM'!$${col}$${start}:$${col}$${last}`;
const kindRange = allBOMRange('K');
const scenarioCols = ['L','M','N','O','P','Q','R','S','T','U','V','W'];
const energyFormula = s => `${(hoursForScenario(s) * assumptions.printerAverageDrawKw * assumptions.electricityUsdPerKwh).toFixed(6)}`;
for (let si=0; si<scenarioDefs.length; si++) {
  const s = scenarioDefs[si];
  const summaryRow = 6 + si;
  const scenarioStart = si * 3;
  const shipRow = s.shipping === 'oneSuit' ? 9 : (s.shipping === 'sharedBaseBothPanels' ? 10 : 11);
  for (let priceBand=0; priceBand<3; priceBand++) {
    const bomCol = scenarioCols[scenarioStart + priceBand];
    const summaryCol = String.fromCharCode(67 + priceBand); // C:E
    const fullSummaryCol = String.fromCharCode(70 + priceBand); // F:H
    const baseRows = `SUMIF(${kindRange},"Base",${allBOMRange(bomCol)})`;
    const filmRows = `SUMIF(${kindRange},"Filament",${allBOMRange(bomCol)})`;
    const finishRows = `SUMIF(${kindRange},"Finish",${allBOMRange(bomCol)})`;
    const shipMultiplier = priceBand === 0 ? '0.6' : (priceBand === 1 ? '1' : '1.7');
    const ship = `Assumptions!$C$${shipRow}*${shipMultiplier}`;
    const energy = energyFormula(s);
    summary.getRange(`${summaryCol}${summaryRow}`).formulas = [[`=((${baseRows}*(1+Assumptions!$C$7)+${filmRows}+${ship})*(1+Assumptions!$C$6)*(1+Assumptions!$C$8)+${energy})`]];
    summary.getRange(`${fullSummaryCol}${summaryRow}`).formulas = [[`=((${baseRows}*(1+Assumptions!$C$7)+${filmRows}+${finishRows}*(1+Assumptions!$C$7)+${ship})*(1+Assumptions!$C$6)*(1+Assumptions!$C$8)+${energy})`]];
  }
  summary.getRange(`J${summaryRow}`).formulas = [[`=${colors.map((color, ci) => {
    const rowNum=17+ci, m=s.mult;
    return `(${m.common}*Assumptions!$C$${rowNum}+${m.mark43}*Assumptions!$D$${rowNum}+${m.mark46}*Assumptions!$E$${rowNum}+${m.extras}*Assumptions!$F$${rowNum})`;
  }).join('+')}`]];
  summary.getRange(`K${summaryRow}`).values = [[hoursForScenario(s)]];
  summary.getRange(`R${summaryRow}`).formulas = [[`=K${summaryRow}*Assumptions!$C$12*Assumptions!$C$13`]];
  const rollCols = ['M','N','O','P','Q'];
  for (let ci=0;ci<colors.length;ci++) {
    const rowNum=17+ci, m=s.mult;
    const expr = `(${m.common}*Assumptions!$C$${rowNum}+${m.mark43}*Assumptions!$D$${rowNum}+${m.mark46}*Assumptions!$E$${rowNum}+${m.extras}*Assumptions!$F$${rowNum})`;
    summary.getRange(`${rollCols[ci]}${summaryRow}`).formulas = [[`=ROUNDUP(${expr}*(1+Assumptions!$C$7)/Assumptions!$C$14,0)`]];
  }
  summary.getRange(`L${summaryRow}`).formulas = [[`=SUM(M${summaryRow}:Q${summaryRow})`]];
}
summary.getRange('C6:H9').format.numberFormat = '$#,##0.00';
summary.getRange('J6:J9').format.numberFormat = '0.000';
summary.getRange('K6:K9').format.numberFormat = '#,##0.0';
summary.getRange('L6:Q9').format.numberFormat = '0';
summary.getRange('R6:R9').format.numberFormat = '$#,##0.00';
summary.getRange('I6:I9').format.wrapText = true;
summary.getRange('I6:I9').format.rowHeight = 34;
summary.getRange('B12').values = [['Print-color totals are the no-spray baseline. Fully sprayed totals add the optional DIY single-component 1K finish stack, sanding and PPE. Metallic Pure Gold has no recommended clear coat; printed/sprayed PETG adhesion is not established, so use a full-process coupon gate. Roll totals are whole 1 kg purchases, rounded separately by color after the 10% filament allowance.']];
summary.getRange('B12:R12').merge();
summary.getRange('B12:R12').format.wrapText = true;
summary.getRange('B12:R12').format.fill = palette.pale;
summary.getRange('B12:R12').format.rowHeight = 58;
summary.getRange('B14:F14').values = [['Input scope','Current model','Source / limitation','','']];
summary.getRange('B14:F14').format.fill = palette.navy;
summary.getRange('B14:F14').format.font = { bold: true, color: palette.white };
summary.getRange('B15:F20').values = [
  ['Printed materials', 'Five colors of 1.75 mm PETG', '', 'Prusament official US listings; all list 0.4 mm brass nozzle.', ''],
  ['Electronics', '$173.88 plug-in kit per suit', '', 'electronics/tool-free.json; 3 branches; runtime/fit checks remain pending.', ''],
  ['Garment fit', 'Front/rear-opening base layer + soft removable supports', '', 'Ready-made products and allowances; wearer fit remains to validate.', ''],
  ['Optional Jarvis PTT', 'Set BOM quantity to 1 if selected', '', '8BitDo Micro supports keyboard mode, but current official listing was sold out.', ''],
  ['Not included', 'Metal, sewing, soldering, stand, anchors or tools', '', 'Active scope is hand-assembled. Server/PC, labor and owned MK3S+ excluded.', ''],
  ['Not safety-rated', 'Cosmetic / retention accessories only', '', 'No load rating or protective certification is claimed.', ''],
];
for (let rr=15;rr<=20;rr++) { summary.getRange(`C${rr}:D${rr}`).merge(); summary.getRange(`E${rr}:F${rr}`).merge(); }
summary.getRange('B15:F20').format.wrapText = true;
summary.getRange('B15:F20').format.rowHeight = 36;
summary.getRange('B:B').format.columnWidth = 43;
summary.getRange('C:H').format.columnWidth = 16;
summary.getRange('H:H').format.columnWidth = 16;
summary.getRange('I:I').format.columnWidth = 43;
summary.getRange('J:L').format.columnWidth = 12;
summary.getRange('M:Q').format.columnWidth = 11;
summary.getRange('R:R').format.columnWidth = 16;
summary.freezePanes.freezeRows(5);
for (const ws of [summary,bom,sheet]) { ws.getUsedRange().format.font.name = 'Aptos'; ws.getUsedRange().format.verticalAlignment = 'center'; }
workbook.recalculate();
await fs.mkdir(outputDir,{recursive:true});
const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(outputFile);

// Reopen saved workbook and verify formula outputs before the estimate JSON is updated.
const { FileBlob } = await import('@oai/artifact-tool');
const reopened = await SpreadsheetFile.importXlsx(await FileBlob.load(outputFile));
const errors = await reopened.inspect({ kind:'match', searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!', options:{useRegex:true,maxResults:100}, summary:'budget formula error scan' });
if (!errors.ndjson.includes('0 entries')) throw new Error(`Formula scan failed: ${errors.ndjson.slice(0,500)}`);
const summarySheet = reopened.worksheets.getItem('Summary');
const summaryValues = summarySheet.getRange('B6:R9').values;
for (let i=0;i<summaryValues.length;i++) {
  const r=summaryValues[i];
  if (!(Number(r[1]) > 0 && Number(r[2]) >= Number(r[1]) && Number(r[3]) >= Number(r[2]))) throw new Error(`Invalid print-only band in saved workbook row ${i+6}: ${JSON.stringify(r.slice(0,4))}`);
  if (!(Number(r[4]) >= Number(r[1]) && Number(r[5]) >= Number(r[2]) && Number(r[6]) >= Number(r[3]))) throw new Error(`Invalid finished band in saved workbook row ${i+6}: ${JSON.stringify(r.slice(1,7))}`);
}
// Verify input quantity is live in the saved file, then restore in memory only.
const detailSheet = reopened.worksheets.getItem('Detailed BOM');
const sensitivityRow = start + bomRows.findIndex(r => r.kind === 'Base' && r.qty > 0 && r.scope === 'Common');
const savedQty = detailSheet.getRange(`D${sensitivityRow}`).values[0][0];
const savedBudget = summarySheet.getRange('C6').values[0][0];
detailSheet.getRange(`D${sensitivityRow}`).values = [[Number(savedQty) + 1]];
reopened.recalculate();
const changedBudget = summarySheet.getRange('C6').values[0][0];
console.log(JSON.stringify({ sensitivityRow, savedQty, changedQty: detailSheet.getRange(`D${sensitivityRow}`).values[0][0], detailFormula: detailSheet.getRange(`L${sensitivityRow}`).formulas[0][0], detailValue: detailSheet.getRange(`L${sensitivityRow}`).values[0][0], savedBudget, changedBudget }));
detailSheet.getRange(`D${sensitivityRow}`).values = [[savedQty]];
reopened.recalculate();
if (!(changedBudget > savedBudget)) throw new Error(`Editable quantity sensitivity failed: ${savedBudget} -> ${changedBudget}`);

const scenarioOutput = {};
for (let i=0;i<scenarioDefs.length;i++) {
  const s = scenarioDefs[i];
  const r = summaryValues[i];
  const rolls = Object.fromEntries(colors.map((c,ci)=>[c,Number(r[11+ci])]));
  scenarioOutput[s.key] = {
    printColor: { lowUsd:Number(r[1]), budgetUsd:Number(r[2]), highUsd:Number(r[3]) },
    fullyFinished: { lowUsd:Number(r[4]), budgetUsd:Number(r[5]), highUsd:Number(r[6]) },
    filamentKg: Number(r[8]), printHours: Number(r[9]), rollsByColor: rolls,
    petgRolls: Object.values(rolls).reduce((a,b)=>a+b,0), printedEnergyUsd:Number(r[16]), includesGenericTestsOnce:true,
  };
}
estimates.scenarios = scenarioOutput;
estimates.budgetMethod = {
  printColorOnly: 'raw PETG masses by color, 10% spare per color, rounded to whole 1 kg rolls',
  fullyFinished: 'print-color baseline plus optional DIY 1K supplies and PPE',
  nonFilamentSpareAllowanceRate: assumptions.spareAllowanceRate,
  salesTaxRate: assumptions.salesTaxRate,
  contingencyRate: assumptions.contingencyRate,
  sourceDetailExcluded: true,
};
await fs.writeFile(estimatesFile,`${JSON.stringify(estimates,null,2)}\n`,'utf8');
const previewDir = process.env.BUDGET_PREVIEW_DIR || outputDir;
await fs.mkdir(previewDir,{recursive:true});
for (const [sheetName,range,fileName,scale] of [
  ['Summary','B2:R20','summary.png',1],
  ['Assumptions','B2:F27','assumptions.png',1],
  ['Detailed BOM','A5:K25','bom-top.png',0.8],
  ['Detailed BOM',`A${Math.max(26,start+20)}:K${last}`,'bom-bottom.png',0.8],
]) {
  const image=await reopened.render({sheetName,range,scale,format:'png'});
  await fs.writeFile(path.join(previewDir,fileName),new Uint8Array(await image.arrayBuffer()));
}
const inspected = await reopened.inspect({kind:'table',sheetId:'Summary',range:'B5:R9',include:'values,formulas',tableMaxRows:8,tableMaxCols:17,maxChars:6000});
console.log(inspected.ndjson);
console.log(JSON.stringify({ outputFile, scenarioOutput, quantitySensitivity:{savedBudget,changedBudget},formulaErrors:0 },null,2));
