import fs from 'node:fs/promises';
import { SpreadsheetFile, Workbook } from '@oai/artifact-tool';

const outDir = 'outputs/mark43-46-budget';
const outFile = `${outDir}/Mark 43 and 46 Suit Budget.xlsx`;
const estimatesFile = 'costs/estimates.json';
const estimates = JSON.parse(await fs.readFile(estimatesFile, 'utf8'));
const sliceGroups = estimates.groups;
const extrasKg = sliceGroups.extras.filamentGrams / 1000;
const extrasHours = sliceGroups.extras.printHours;
const commonKg = sliceGroups.common.filamentGrams / 1000;
const mark43Kg = sliceGroups.mark43.filamentGrams / 1000;
const mark46Kg = sliceGroups.mark46.filamentGrams / 1000;
const commonHours = sliceGroups.common.printHours;
const mark43Hours = sliceGroups.mark43.printHours;
const mark46Hours = sliceGroups.mark46.printHours;
const settings = estimates.assumptions;
const petgPrice = settings.petgPriceUsdPerKg;
const workbook = Workbook.create({ defaultFont: 'Aptos' });
const summary = workbook.worksheets.add('Summary');
const bom = workbook.worksheets.add('Detailed BOM');
const assumptions = workbook.worksheets.add('Assumptions');

const palette = { navy: '#18324B', blue: '#DCEBFA', gold: '#D8A23A', pale: '#EEF3F7', gray: '#5B6570', amber: '#FFF0C2', white: '#FFFFFF' };
const sources = {
  prusa: 'https://www.prusa3d.com/product/prusament-petg-jet-black-1kg/',
  ring: 'https://www.adafruit.com/product/1463',
  jewel: 'https://www.adafruit.com/product/2226',
  pico: 'https://www.adafruit.com/product/4864',
  shifter: 'https://www.adafruit.com/product/1787',
  pack: 'https://www.adafruit.com/product/1566',
  led: 'https://www.adafruit.com/product/754',
  flora: 'https://www.adafruit.com/product/1260',
  disconnect: 'https://www.adafruit.com/product/1663',
  hinge: 'https://www.dkhardware.com/national-hardware-5006009-broad-hinge-2-l-product-5561207.html',
  hingeDrawing: 'https://nationalhardwarestorage.blob.core.windows.net/documents/nh_td_504bc_n139-659.pdf',
  aluminum: 'https://www.fusion.mcmaster.com/products/aluminum/flat-bars/thickness~1-8/width~1/length~12/',
  opal: 'https://www.tapplastics.com/product/plastics/cut_to_size_plastic/acrylic_sheets/508',
  webbing: 'https://www.strapworks.com/1-inch-heavy-polypropylene-webbing',
  sideBuckle: 'https://www.hudson4supplies.com/usen/index.php/itw-world-sr-50-body-ladderloc-black.html?___from_store=default&___store=us_website_en_manufacturing',
  usbPowerPigtail: 'https://www.amazon.com/HCFeng-Pigtail-Extension-Connector-2PacK-1M/dp/B0F8V1B91Y',
  axialFuse: 'https://www.digikey.com/en/products/detail/littelfuse-inc/025101-5mxl/700725',
  buckles: 'https://www.strapworks.com/1-inch-side-release-buckle',
  hookLoop: 'https://www.strapworks.com/1-inch-sew-on-hook-loop',
  elastic: 'https://www.strapworks.com/1-inch-elastic',
  fasteners: 'https://www.mcmaster.com/products/screws/',
  inserts: 'https://www.mcmaster.com/heat-set-inserts/',
  retail: 'https://www.mcmaster.com/',
  fabric: 'https://www.joann.com/fabric/',
  finishRetail: 'https://www.homedepot.com/b/Paint-Spray-Paint/Rust-Oleum/N-5yc1vZc5bzZ1z0vuv1',
  primerSku: 'https://www.rustoleum.com/product-catalog/consumer-brands/automotive/automotive-filler-primer',
  enamelSku: 'https://www.rustoleum.com/product-catalog/consumer-brands/automotive/automotive-enamel',
  metallicSku: 'https://www.rustoleum.com/product-catalog/consumer-brands/specialty/metallic-spray',
  clearSku: 'https://www.rustoleum.com/product-catalog/consumer-brands/automotive/automotive-enamel',
  puttySku: 'https://www.3m.com/3M/en_US/p/d/b40069425/',
  abrasiveSku: 'https://www.3m.com/3M/en_US/p/c/abrasives/sanding/sanding-sheets/',
  maskingSku: 'https://www.3m.com/3M/en_US/p/c/automotive-aftermarket/paint-preparation/masking/',
  respiratorSku: 'https://www.grainger.com/search?searchQuery=3M%206502QL',
  cartridgeSku: 'https://www.grainger.com/search?searchQuery=3M%2060921',
  goggleSku: 'https://www.grainger.com/search?searchQuery=3M%20protective%20goggles%20anti-fog',
  glovesSku: 'https://www.grainger.com/search?searchQuery=6%20mil%20nitrile%20disposable%20gloves',
  coverallSku: 'https://www.grainger.com/search?searchQuery=disposable%20paint%20coveralls',
  boothService: 'https://www.3m.com/3M/en_US/auto-care-us/',
  primerRetail: 'https://www.homedepot.com/p/Rust-Oleum-Automotive-12-oz-Flat-Gray-Filler-Primer-Spray-249279/202097276',
  plasticPrimerRetail: 'https://farmstore.com/product/home-outdoor-living/tools-hardware-diy/paint-coating/rust-oleum-209460-specialty-plastic-primer-spray-paint-plastic-primer-white-12-oz-aerosol-can-15643',
  redRetail: 'https://www.mccoys.com/shop/p/4730594-052303-26/rust-oleum-271920-automotive-spray-paint-gloss-red-12-oz-can',
  aluminumRetail: 'https://www.theisens.com/products/rust-oleum-acrylic-enamel-2x-spray-paint-in-aluminum-12-oz',
  goldRetail: 'https://www.homedepot.com/p/Rust-Oleum-Universal-11-oz-All-Surface-Metallic-Pure-Gold-Spray-Paint-and-Primer-in-One-245221/100623088',
  clearRetail: 'https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Clear-12-oz/44689465',
  blackRetail: 'https://www.walmart.com/ip/Rust-Oleum-Automotive-Gloss-Acrylic-Enamel-2X-Spray-Paint-Black-12-oz/44685934',
  primerTds: 'https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Automotive/ATO-58_2_in_1_Filler_and_Sandable_Primer_TDS.ashx',
  plasticPrimerTds: 'https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Specialty/SPC-26_Specialty_Plastic_Primer_Spray_TDS_1.ashx',
  plasticPrimerSds: 'https://www.rustoleum.com/MSDS/ENGLISH/209460.PDF',
  redTds: 'https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Rust-Oleum/ROC-89_Acrylic_Enamel_2X_Coverage_TDS_1.ashx',
  goldTds: 'https://www.rustoleum.com/-/media/611D89035C15495CAE694A62C7B82D94.pdf',
  primerProduct: 'https://www.rustoleum.com/product-catalog/consumer-brands/auto/primers/filler-primer-spray/sku/249279',
  plasticPrimerProduct: 'https://www.rustoleum.com/product-catalog/consumer-brands/specialty/plastic-primer-spray',
  redProduct: 'https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271920',
  aluminumProduct: 'https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/314030',
  blackProduct: 'https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271903',
  clearProduct: 'https://www.rustoleum.com/product-catalog/consumer-brands/auto/general-purpose-paints/acrylic-enamel-2x/sku/271913',
  goldProduct: 'https://www.rustoleum.com/product-catalog/consumer-brands/universal/universal-metallic-spray-paint/sku/245221',
  headset: 'https://www.jabra.com/bluetooth-headsets',
  hid: 'https://www.8bitdo.com/micro/',
  stand: 'https://www.homedepot.com/b/Lumber-Composites/N-5yc1vZc3q4',
  opal: 'https://www.tapplastics.com/product/plastics/cut_to_size_plastic/acrylic_sheets/508',
  fan: 'https://www.adafruit.com/product/4468',
  primer: 'https://www.rustoleum.com/product-catalog/consumer-brands/automotive/automotive-filler-primer',
  paint: 'https://www.rustoleum.com/product-catalog/consumer-brands/automotive/automotive-enamel',
  finish: 'https://www.3m.com/3M/en_US/p/d/b40069679/',
  misc: 'Allowance only; no product price quote selected',
};

// Per-suit line quantities. Shared rows are used once for a single suit and twice for two complete suits.
// Low/base/high unit costs are editable planning inputs; source-backed observations and allowances are explained on each row.
const rows = [
  ['Printing', 'Prusament PETG, shared base and modules', 'Common', commonKg, 'kg', petgPrice.low, petgPrice.budget, petgPrice.high, sources.prusa, `Verified ${estimates.source.revision} grouped audit: ${sliceGroups.common.partCount} printable parts across ${sliceGroups.common.plateCount} plates, ${sliceGroups.common.filamentGrams.toFixed(2)} g including supports and ${sliceGroups.common.estimatedSeconds} s. Profile: ${estimates.source.profile}, ${estimates.source.material}, ${estimates.source.supportStyle}; ${sliceGroups.common.warningCount} warnings.`],
  ['Printing', 'Prusament PETG, Mark 43 panels', 'Mark 43', mark43Kg, 'kg', petgPrice.low, petgPrice.budget, petgPrice.high, sources.prusa, `Verified ${estimates.source.revision} grouped audit: ${sliceGroups.mark43.partCount} printable parts across ${sliceGroups.mark43.plateCount} plates, ${sliceGroups.mark43.filamentGrams.toFixed(2)} g including supports and ${sliceGroups.mark43.estimatedSeconds} s; ${sliceGroups.mark43.warningCount} warnings.`],
  ['Printing', 'Prusament PETG, Mark 46 panels', 'Mark 46', mark46Kg, 'kg', petgPrice.low, petgPrice.budget, petgPrice.high, sources.prusa, `Verified ${estimates.source.revision} grouped audit: ${sliceGroups.mark46.partCount} printable parts across ${sliceGroups.mark46.plateCount} plates, ${sliceGroups.mark46.filamentGrams.toFixed(2)} g including supports and ${sliceGroups.mark46.estimatedSeconds} s; ${sliceGroups.mark46.warningCount} warnings.`],
  ['Printing', 'Prusament PETG, fit and paint-test extras', 'Wardrobe', extrasKg, 'kg', petgPrice.low, petgPrice.budget, petgPrice.high, sources.prusa, `Verified ${estimates.source.revision} extras: ${sliceGroups.extras.partCount} generic calibration/finish-test parts across ${sliceGroups.extras.plateCount} plates, ${sliceGroups.extras.filamentGrams.toFixed(2)} g including supports and ${sliceGroups.extras.estimatedSeconds} s. Counted once for the project.`],
  ['Mechanical', 'Removable-pin broad hinge N139-659', 'Common', 4, 'ea', 3.80, 3.80, 4.64, sources.hinge, 'Four physical hinges. DK Hardware listed $3.80 each; saved National Hardware listing metadata was $4.64. Verify flat-head clearance and pin removal. Drawing: ' + sources.hingeDrawing],
  ['Mechanical', 'Aluminium flat bar 300 × 25 × 3 mm', 'Common', 4, 'ea', 6, 9, 15, sources.aluminum, 'Four blanks: two vertical side rails and two wing rails. Allowance; verify exact 3 mm stock and cut charges.'],
  ['Mechanical', 'M4 hinge flat-head through-bolt sets', 'Common', 16, 'set', 0.30, 0.55, 1.00, sources.fasteners, 'Sixteen M4 × 12 bolts through eight hinge leaves, each with washer and locknut. Match countersink to actual leaf.'],
  ['Mechanical', 'M4 additional rail/mount through-bolt sets', 'Common', 8, 'set', 0.30, 0.55, 1.00, sources.fasteners, 'Four M4 × 16 at the pull arms and four M4 × 20 at the guides, with washers and locking nuts. Check the real stack.'],
  ['Mechanical', 'M3 armor joining screw and insert assortment', 'Common', 1, 'kit', 25, 42, 72, sources.inserts, 'Include four M3 × 10 bridge sets, three M3 × 16 and three M3 × 25 bezel sets, nuts, 1.7 and 1.6 mm shim sets, and three 6.7 mm spacers. Check heads and hardware on scrap.'],
  ['Mechanical', 'Peel-away visor interface pads', 'Common', 2, 'ea', 4, 8, 16, sources.fasteners, 'Two removable 2 mm interfaces on C-H32. Include backing for C-H31. Hinges themselves are printed.'],
  ['Mechanical', 'Removable visor pivot M3 × 20 fastener sets', 'Common', 2, 'set', 0.30, 0.75, 1.50, sources.fasteners, 'Two M3 × 20 screws with M3 nyloc nuts and nylon thrust washers for the visor trial. Verify sweep and retention before final print.'],
  ['Mechanical', 'Flexible edge trim and wear guards', 'Common', 3, 'm', 2, 3.5, 6, sources.retail, 'Three metres soft trim for wearer-facing edges and cable contact points.'],
  ['Mechanical', 'G04 pull arms and G05/G06 guides', 'Common', 1, 'set', 0, 0, 0, sources.misc, 'Printed module material is in shared PETG mass. Purchased roller/cord hardware is itemized below.'],
  ['Mechanical', 'G07/G08 acetal rollers, 11 OD × 4.6 ID × 9.6 mm', 'Common', 4, 'ea', 1.00, 2.50, 6.00, sources.retail, 'Allowance for four smooth, bored and deburred roller sleeves. Check the actual shaft and side play.'],
  ['Mechanical', 'G07/G08 roller axle screws, M4 × 25 mm', 'Common', 4, 'ea', 0.45, 1.25, 2.50, sources.fasteners, 'Two roller axles per side. Keep the smooth shank under the sleeve. Confirm free rotation and actual screw grip.'],
  ['Mechanical', 'Roller axle nyloc nuts and washers', 'Common', 4, 'set', 0.10, 0.20, 0.40, sources.fasteners, 'One low-profile nyloc and two smooth washers per axle; confirm washers clear moving sleeve.'],
  ['Mechanical', '2 mm braided draw cord in soft sheath', 'Common', 5, 'm', 1, 2, 4, sources.retail, 'Five metres total for two side pull controls and service loops. Open/close cord path is still being trialed.'],
  ['Mechanical', 'Control cord stops and soft terminations', 'Common', 1, 'kit', 5, 12, 24, sources.fasteners, 'Allowance for eyelets, end stops and replaceable G04–G08 cord anchors.'],
  ['Mechanical', '50 mm hook-and-loop safety peel patches', 'Common', 4, 'ea', 1.5, 2.5, 4, sources.hookLoop, 'Four large peel-away patches for rear opening. Separate from 25 mm sew-on tape.'],
  ['Fit and harness', '25 mm webbing', 'Common', 12, 'm', 1.00, 1.60, 2.80, sources.webbing, '12,000 mm planning allowance for armor harness, short pull loops and spares. Cut lengths remain fit-dependent.'],
  ['Fit and harness', '25 mm quick-release buckles', 'Common', 10, 'ea', 1.00, 1.75, 3.00, sources.buckles, 'Ten total 25 mm buckles include two belt-release buckles; remaining placements cover shoulder and waist harness points. Locate rear/waist releases for unassisted standing and seated access.'],
  ['Fit and harness', '25 mm sew-on hook-and-loop tape', 'Common', 10, 'm', 1.20, 2.00, 3.50, sources.hookLoop, '10,000 mm planning quantity; sew-on tape.'],
  ['Fit and harness', '25 mm elastic', 'Common', 6, 'm', 0.80, 1.40, 2.50, sources.elastic, '6,000 mm planning quantity.'],
  ['Fit and harness', '50 mm low-stretch polyester webbing', 'Common', 3.5, 'm', 1.50, 2.80, 5.00, sources.webbing, '3,500 mm rounds carrier cuts to stock lengths and provides 15% workshop scrap allowance. Covers two shoulder risers, front tabs and dock shoes; fitted cuts stay private.'],
  ['Fit and harness', 'ITW World SR 50 mm side-release buckle', 'Common', 2, 'ea', 3.50, 6.00, 12.00, sources.sideBuckle, 'Two matching 50 mm buckles for the shoulder carrier with sewn red backings. Hudson4 listing is an example source; $3.50/$6/$12 remains a unit-price planning range until cart confirmation.'],
  ['Fit and harness', 'Red webbing/twill for release surrounds and peel tabs', 'Common', 1, 'm', 2.00, 5.00, 10.00, sources.fabric, 'Short red length for two release surrounds and two peel tabs; purchased cut length is an allowance.'],
  ['Fit and harness', '10 mm elastic', 'Common', 4, 'm', 0.50, 1.00, 1.80, sources.elastic, '4,000 mm planning quantity.'],
  ['Fit and harness', 'Spacer mesh contact panels', 'Common', 0.5, 'm²', 12, 20, 34, sources.fabric, '0.5 m² allowance for replaceable shoulder, torso and hip contact panels.'],
  ['Fit and harness', 'EVA foam 5 mm and 10 mm', 'Common', 2, 'sheet', 7, 12, 20, sources.retail, 'One sheet of each thickness for replaceable load-spreading pads.'],
  ['Fit and harness', 'Nylon fabric and 25 mm reinforcement tape', 'Common', 1, 'kit', 12, 22, 40, sources.fabric, 'One-yard-equivalent black fabric plus 3 m reinforcement tape and spare strap loop stock.'],
  ['Fit and harness', '50 mm hook-and-loop safety peel patches', 'Common', 0, 'ea', 1.50, 2.50, 4.00, sources.hookLoop, 'Quantity is in the rear-control hardware row above; set to zero here to prevent double count.'],
  ['Fit and harness', 'Two-piece black base layer with usable front fly', 'Common', 1, 'set', 40, 70, 120, sources.fabric, 'One washable base garment. Check front-fly use, rear access and solo doffing on the wearer.'],
  ['Fit and harness', 'Low-profile trainers with accessible laces', 'Common', 1, 'pair', 25, 50, 90, sources.retail, 'Allowance for a pair to fit and test. Set the quantity to zero if reusing suitable shoes. The printed caps leave the entire outsole uncovered.'],
  ['Fit and harness', 'Open-backed finger plate bands', 'Common', 1, 'kit', 8, 18, 32, sources.retail, 'Simple bands only; no gloves. Fingertips stay open.'],
  ['Finish and PPE', 'Rust-Oleum Universal Metallic Champagne Mist #261415', 'Common', 1, 'can', 10, 11.29, 16, 'https://www.amazon.com/Rust-Oleum-261415-Universal-Metallic-Champagne/dp/B00L3WBCME', 'One pale metallic for the eight Champagne highlights. Allow a separate coupon on black PETG and isolate from clear.'],
  ['Finish and PPE', 'Rust-Oleum Specialty Plastic Primer #209460, 12 oz', 'Common', 4, 'can', 7, 7.99, 15, sources.plasticPrimerRetail, 'Four 1K cans as the plastic adhesion primer. SPC-26 names plastic substrates but not PETG; test on same-filament, fully cured coupon stack.'],
  ['Finish and PPE', 'Rust-Oleum Automotive Filler Primer #249279, 12 oz (optional high-build)', 'Common', 0, 'can', 8, 8.98, 16, sources.primerRetail, 'Optional only after coupon confirms the whole stack. ATO-58 names metal, wood and fiberglass, not plastic; not the baseline adhesion primer. Price is observed Home Depot $8.98.'],
  ['Finish and PPE', 'Rust-Oleum Automotive Acrylic Enamel gloss black, 12 oz #271903', 'Common', 2, 'can', 7, 8.27, 17, sources.blackRetail, 'Two cans, single-component 1K black base. Confirm PETG compatibility on a printed coupon before coating the suit.'],
  ['Finish and PPE', 'Rust-Oleum Automotive Acrylic Enamel gloss red, 12 oz', 'Common', 4, 'can', 8, 11, 17, sources.enamelSku, 'Four cans shared across common armor and both variants. Choose the red color SKU at checkout; verify the product label and compatibility on a cured coupon stack.'],
  ['Finish and PPE', 'Rust-Oleum Automotive Acrylic Enamel 2X Aluminum #314030, 12 oz', 'Common', 2, 'can', 8, 9.99, 17, sources.aluminumRetail, 'Two single-component 1K aerosol cans for Steel/Pewter silver finish areas. ROC-89 says most plastic, not PETG, and cautions polyethylene; test full cured stack.'],
  ['Finish and PPE', 'Rust-Oleum Universal Metallic Pure Gold #245221, 11 oz', 'Common', 3, 'can', 8, 10.48, 18, sources.goldRetail, 'Three single-component metallic cans. UNI-02 does not recommend clear coat; treat gold as a separate detail or validate complete stack on a coupon before clear.'],
  ['Finish and PPE', 'Rust-Oleum Automotive Acrylic Enamel clear, 12 oz, 1K', 'Common', 4, 'can', 8, 11, 17, sources.clearSku, 'Four 1K clear cans. Confirm the exact clear SKU and technical sheet over the chosen metallics; spray the fully cured coupon stack first.'],
  ['Finish and PPE', '3M Bondo Glazing and Spot Putty #907SRP, 4.5 oz', 'Common', 2, 'tube', 7, 10, 16, sources.puttySku, '3M stock 7100158705, UPC 00076308009076. Two small tubes for pinholes and shallow defects after coupon testing. Sand fully and reprime with compatible 1K primer.'],
  ['Finish and PPE', 'Abrasive assortment, 180/220/320/400/600/800 grit', 'Common', 1, 'kit', 24, 42, 70, sources.abrasiveSku, 'Allowance for support marks, smoothing putty and primer sanding between coats. Start finer than 180 only when geometry needs it; use dust and eye controls.'],
  ['Finish and PPE', '3M automotive masking tape and masking film', 'Common', 2, 'kit', 8, 14, 24, sources.maskingSku, 'Two tape/film sets for visor edges, joints and color boundaries. Confirm tape adhesive releases cleanly from the cured primer.'],
  ['Finish and PPE', 'Lint-free wipes, mild detergent and tack cloths', 'Common', 1, 'kit', 8, 16, 28, sources.finish, 'Non-aggressive surface cleaning and final dust pickup. Avoid acetone, MEK and untested strong solvents on PETG.'],
  ['Finish and PPE', '3M 6502QL half-mask respirator, medium-large', 'Common', 1, 'ea', 28, 38, 55, sources.respiratorSku, 'Reusable half mask. Fit-test and follow the product instructions and each coating SDS. Respirator use does not replace required ventilation.'],
  ['Finish and PPE', '3M 60921 organic-vapor/P100 filter pair', 'Common', 1, 'pair', 24, 36, 55, sources.cartridgeSku, 'Organic-vapor cartridges with P100 particulate filtration. Confirm solvent class and replacement schedule against every product SDS.'],
  ['Finish and PPE', 'Anti-fog chemical-splash goggles', 'Common', 1, 'ea', 7, 14, 25, sources.goggleSku, 'ANSI-rated splash goggles for sanding and spraying.'],
  ['Finish and PPE', '6 mil disposable nitrile glove box', 'Common', 1, 'box', 10, 18, 30, sources.glovesSku, 'Chemical-resistant disposable glove allowance; verify coating SDS glove-material guidance.'],
  ['Finish and PPE', 'Disposable paint coveralls', 'Common', 1, 'set', 8, 15, 28, sources.coverallSku, 'One paint suit with hood for spray work and dusty sanding cleanup.'],
  ['Finish and PPE', 'Optional professional spray-booth finish, 1K system only', 'Common', 0, 'service', 250, 600, 1400, sources.boothService, 'Not in DIY baseline. Price is an unquoted planning allowance. If chosen, request a ventilated booth and single-component coating system; do not substitute 2K isocyanate clear. Set DIY coating/respirator quantities to zero to avoid double-counting.'],
  ['Finish', 'Mark 43 extra red/gold panel paint allowance', 'Mark 43', 1, 'kit', 8, 15, 25, sources.paint, 'Incremental alternate panel finish.'],
  ['Finish', 'Mark 46 extra red/gold panel paint allowance', 'Mark 46', 1, 'kit', 8, 15, 25, sources.paint, 'Incremental alternate panel finish.'],
  ['Finish', 'Flexible contact adhesive for foam and textile', 'Common', 1, 'tube', 7, 12, 20, sources.retail, 'One small tube for replaceable foam and fabric edges; keep adhesive away from direct skin contact.'],
  ['Finish', 'Two-part epoxy for hard nonmoving joints', 'Common', 1, 'kit', 8, 14, 25, sources.retail, 'One small kit for permanent subassemblies only; retain screws at service joints.'],
  ['Finish', 'Medium cyanoacrylate and accelerator', 'Common', 1, 'kit', 6, 11, 18, sources.retail, 'Small amount for detail work and test coupons.'],
  ['Lighting', 'Protected USB power bank, 10,000 mAh', 'Common', 1, 'ea', 39.95, 39.95, 49.95, sources.pack, 'Adafruit #1566, one per suit. Use a single 5 V / 2 A output; keep it in a removable soft pouch.'],
  ['Lighting', 'Raspberry Pi Pico RP2040 #4864', 'Common', 1, 'ea', 4.00, 4.00, 6.00, sources.pico, 'Adafruit #4864 observed at $4.00.'],
  ['Lighting', 'NeoPixel RGB 16 ring #1463', 'Common', 1, 'ea', 9.95, 9.95, 12.00, sources.ring, 'Adafruit #1463 observed at $9.95.'],
  ['Lighting', 'NeoPixel Jewel 7 RGB #2226', 'Common', 2, 'ea', 5.95, 5.95, 7.00, sources.jewel, 'Two Adafruit #2226 Jewels observed at $5.95 each, one per palm.'],
  ['Lighting', 'Flora RGB NeoPixel v3 #1260 four-pack', 'Common', 1, 'pack', 6.50, 6.50, 8.00, sources.flora, 'Two units per suit; two spare units in one pack. One pack covers two suits without spares and is counted once per wardrobe.'],
  ['Lighting', 'SN74AHCT125N level buffer #1787', 'Common', 1, 'ea', 1.50, 3.00, 6.00, sources.shifter, 'Adafruit #1787 saved page showed $1.50 and out of stock. Budget/high are substitute allowances.'],
  ['Lighting', 'Shared lighting carrier PCB and order freight', 'Common', 1, 'ea', 15, 25, 45, sources.misc, 'Electronics estimate: $5–15 bare domestic board, or $15–35 order minimum plus shipping.'],
  ['Lighting', 'Pico socket strips and male headers', 'Common', 1, 'kit', 2, 4, 7, sources.retail, 'Two 20-position female sockets and two 20-position male strips.'],
  ['Lighting', '14-pin low-profile DIP socket', 'Common', 1, 'ea', 0.25, 0.60, 1.50, sources.retail, 'Socketed AHCT buffer.'],
  ['Lighting', 'JST board headers, VH and XH series', 'Common', 1, 'kit', 2, 4, 8, sources.retail, 'One B2P-VH, three B3B-XH, and one B2B-XH board header. Match PCB footprints.'],
  ['Lighting', 'JST cable housings and crimp terminals', 'Common', 1, 'kit', 4, 8, 16, sources.retail, 'One VHR-2N, two SVH contacts, three XHP-3, one XHP-2 and eleven XH contacts plus a few crimp spares.'],
  ['Lighting', 'Adafruit #1663 polarized 3-pin disconnect pairs', 'Common', 7, 'pair', 1.50, 1.50, 2.00, sources.disconnect, 'Two shoulder, two cuff and three waist plugs per set. All seven stay on the soft harness during torso release. Saved vendor price $1.50 each.'],
  ['Lighting', 'Littelfuse 025101.5MXL axial fuse', 'Common', 2, 'ea', 1.25, 2.50, 5.00, sources.axialFuse, 'One inline 1.5 A axial fuse plus one spare per suit. This part is axial; it uses insulated axial splices and strain relief, not a blade fuse holder. Distributor quote is a planning range.'],
  ['Lighting', 'Insulated axial splice, heat-shrink and strain-relief set', 'Common', 1, 'kit', 2, 5, 10, sources.retail, 'Fuses are wired with insulated axial splices and independent strain relief. General harness sleeving/soft clamps are also budgeted in the separate wiring-protection row.'],
  ['Lighting', 'C&K 7101SYZQE cutoff and APEM 9533CD mode button', 'Common', 1, 'kit', 6, 11, 20, sources.retail, 'Named lighting-BOM parts; distributor allowance pending a stocked cart.'],
  ['Lighting', '22 AWG USB-A bare-lead power pigtail two-pack', 'Common', 1, 'pack', 4, 7, 14, sources.usbPowerPigtail, 'Listing specifies 22 AWG, 5 V / 2 A; one installed and one spare pigtail per suit. Verify listing construction and polarity before use.'],
  ['Lighting', 'PCB passives and local lamp capacitors', 'Common', 1, 'kit', 4, 8, 14, sources.retail, '470 µF 10 V, three 100 nF, three 100 µF, four 10 kΩ, two 22 kΩ, five 330 Ω resistors, Schottky and local decouplers.'],
  ['Lighting', '22 AWG red and black power/return wire', 'Common', 12, 'm', 0.20, 0.38, 0.70, sources.retail, '6,000 mm red and 6,000 mm black per suit including service/trim margin.'],
  ['Lighting', '22–24 AWG signal and mode wire', 'Common', 6.5, 'm', 0.15, 0.30, 0.55, sources.retail, '5,000 mm colored signal plus 1,500 mm two-core mode wire, with trim margin. Check crimp insulation OD.'],
  ['Lighting', 'Sleeving, heat shrink, strain relief and soft clamps', 'Common', 1, 'kit', 8, 15, 28, sources.retail, 'Per-suit wiring protection and service loops.'],
  ['Lighting', 'Controller enclosure M3 heat-set inserts', 'Common', 8, 'ea', 0.20, 0.35, 0.65, sources.inserts, 'Eight inserts total across two pocket sizes: four PCB and four cover. Confirm against printed 4.2 / 4.5 mm pockets.'],
  ['Lighting', 'Controller PCB screws, M3 × 6 pan head with washers', 'Common', 4, 'set', 0.12, 0.25, 0.50, sources.fasteners, 'Four pan-head screws and 0.5 mm washers, OD ≤7 mm. Final controller update supersedes older M3 × 8 callout.'],
  ['Lighting', 'Controller lid screws, M3 × 8 button head', 'Common', 4, 'ea', 0.12, 0.25, 0.50, sources.fasteners, 'Four low-profile button-head screws into cover inserts.'],
  ['Lighting', 'Controller grille screws, M2 × 6 countersunk', 'Common', 4, 'ea', 0.08, 0.18, 0.40, sources.fasteners, 'Four 90° countersunk screws into printed grille pilots.'],
  ['Lighting', 'Controller 25 mm belt loop webbing', 'Common', 0.5, 'm', 1, 1.6, 2.8, sources.webbing, 'Separate allowance for two enclosure loops; verify finished belt clearance.'],
  ['Lighting', 'Controller port grommets and edge guards', 'Common', 1, 'kit', 3, 7, 15, sources.retail, 'Soft guards for USB/JST openings if flex testing shows cable rub.'],
  ['Lighting', 'C-R07 clear PETG, 1 mm window stock', 'Common', 1, 'sheet', 2.99, 2.99, 6, 'https://makerstock.com/products/petg-clear?variant=51208948056161', 'MakerStock 203 × 305 mm, nominal 1.016 mm. Cut one Ø49 disc and check the 1.2 mm recess. Price observed at $2.99.'],
  ['Lighting', 'C-R71–73 lamp guard screws, M2 × 10', 'Common', 3, 'ea', 0.08, 0.18, 0.40, sources.fasteners, 'Pan head, forming pilot. Test on the print coupon. Sew C-R05 to a padded bib with two 25 mm webbing tabs from the harness stock.'],
  ['Lighting', 'Opaque inline repeater capsules and covers', 'Common', 2, 'set', 0, 0, 0, sources.misc, 'Two printed 28 × 56 × 16.6 mm capsules are covered by shared PETG mass.'],
  ['Lighting', 'Repeater capsule M2 × 10 pan-head screws', 'Common', 8, 'ea', 0.08, 0.18, 0.40, sources.fasteners, 'Four screws per each of two capsules.'],
  ['Lighting', 'Repeater silicone/EPDM anti-chafe pads', 'Common', 4, 'ea', 0.15, 0.40, 1.00, sources.retail, 'Two approx. 8 × 6 × 1.5 mm pads per capsule.'],
  ['Lighting', 'Repeater resistors and capacitors', 'Common', 1, 'kit', 0.30, 0.80, 2.00, sources.retail, 'Two extra 330 Ω resistors and two 47 µF ≥10 V compact radial capacitors.'],
  ['Lighting', '2 mm opal diffuser sheet for chest and palms', 'Common', 1, 'sheet', 10, 18, 32, sources.opal, 'One 305 × 305 mm sheet covers R03, R11 and two palm diffusers. Verify optical transmission.'],
  ['Finish', 'White reflective trim film for 28 Ice panels', 'Mark 46', 1, 'sheet', 4, 9, 18, sources.retail, 'Allow one 210 × 297 mm self-adhesive trial sheet. Only the external reflector faces. Keep optics and seating lands clear.'],
  ['Lighting', 'Passive silver reflective helmet eye accents', 'Common', 1, 'kit', 5, 12, 22, sources.retail, 'Cool-white reflective trim only. Preserve clear eye apertures and usable vision.'],
  ['Lighting', 'Optional stand display light, twin USB 5 V LEDs', 'Common', 0, 'kit', 8, 18, 35, sources.led, 'Off-head, detachable light under stand brow. Set qty zero to omit.'],
  ['Lighting', 'Separate USB power bank for stand display light', 'Common', 0, 'ea', 12, 20, 35, sources.pack, 'Separate off-head bank; not shared with wearable lighting.'],
  ['Lighting', 'Optional helmet ventilation fans and guards', 'Common', 0, 'ea', 8, 14, 24, sources.fan, 'Zero in baseline; add only after wear testing.'],
  ['Lighting', 'Optional faceplate actuator hardware', 'Common', 0, 'kit', 35, 75, 160, sources.misc, 'No powered visor in this design. Keep the pivots independent of power.'],
  ['Jarvis audio', 'Open-ear Bluetooth headset with boom / near-mouth mic', 'Common', 1, 'ea', 35, 70, 130, sources.headset, 'Category allowance, not a selected quote. Fit under removable armor; boom stays clear of faceplate sweep and hinge pinch area.'],
  ['Jarvis audio', 'Optional Bluetooth HID button / keyboard for foreground Enter PTT', 'Common', 1, 'ea', 15, 25, 45, sources.hid, 'Category allowance. Verify paired key sends foreground Enter to the Jarvis client; set qty zero if unused.'],
  ['Jarvis audio', 'USB audio or Bluetooth range extension', 'Common', 1, 'kit', 0, 12, 35, sources.retail, 'Only if the existing server needs improved audio or radio range.'],
  ['Stand and safety', 'Visor insert material, test allowance', 'Common', 1, 'kit', 12, 25, 45, sources.opal, 'Prototype-dependent material only; verify clear usable vision and faceplate travel.'],
  ['Stand and safety', 'One shared padded valet/docking fixture', 'Wardrobe', 1, 'set', 80, 120, 160, sources.stand, 'One shared fixture: 900 × 650 × 18 mm deck, about 9 m 38 × 89 mm timber, two 245 mm hardwood landing beams, steel angles/gussets, M8/M10 bolts, 50 mm webbing, foam and mock-up weights. Anchor allowance separate. Final fit heights stay local.'],
  ['Stand and safety', 'Fixture anchoring hardware allowance', 'Wardrobe', 1, 'lot', 15, 35, 90, sources.retail, 'Site-dependent hardware only. Have the installer select the anchors for the actual substrate. Installation labor excluded.'],
  ['Operations', 'MK3S+ energy: shared base print hours', 'Common', commonHours, 'printer hr', 0.0144, 0.0180, 0.0270, sources.misc, `Verified ${estimates.source.revision} grouped audit: ${sliceGroups.common.estimatedSeconds} s = ${commonHours.toFixed(3)} h across ${sliceGroups.common.plateCount} plates. Electricity only; editable 0.10 kW × $0.18/kWh budget draw. Use one opaque black PETG through the project before coating.`],
  ['Operations', 'MK3S+ energy: Mark 43 print hours', 'Mark 43', mark43Hours, 'printer hr', 0.0144, 0.0180, 0.0270, sources.misc, `Verified ${estimates.source.revision} grouped audit: ${sliceGroups.mark43.estimatedSeconds} s = ${mark43Hours.toFixed(3)} h across ${sliceGroups.mark43.plateCount} plates. Owned MK3S+ purchase price excluded.`],
  ['Operations', 'MK3S+ energy: Mark 46 print hours', 'Mark 46', mark46Hours, 'printer hr', 0.0144, 0.0180, 0.0270, sources.misc, `Verified ${estimates.source.revision} grouped audit: ${sliceGroups.mark46.estimatedSeconds} s = ${mark46Hours.toFixed(3)} h across ${sliceGroups.mark46.plateCount} plates. Owned MK3S+ purchase price excluded.`],
  ['Operations', 'MK3S+ energy: shared fit and paint-test extras', 'Wardrobe', extrasHours, 'printer hr', 0.0144, 0.0180, 0.0270, sources.misc, `Verified ${estimates.source.revision} generic extras: ${sliceGroups.extras.estimatedSeconds} s = ${extrasHours.toFixed(3)} h across ${sliceGroups.extras.plateCount} plates. Test print energy is counted once per scenario.`],
];

// Product-specific finish links and observed retail prices. The manufacturer pages are retained separately from vendor price links.
const finishPriceDetails = new Map([
  ['Rust-Oleum Specialty Plastic Primer #209460, 12 oz', {
    name: 'Rust-Oleum Specialty Plastic Primer #209460, 12 oz', price: sources.plasticPrimerRetail, low: 7, budget: 7.99, high: 15,
    note: 'FarmStore observed $7.99. SPC-26 names plastic substrates but not PETG. Apply only after a same-filament coupon stack and follow the current product label.',
  }],
  ['Rust-Oleum Automotive Filler Primer #249279, 12 oz (optional high-build)', {
    name: 'Rust-Oleum Automotive Filler Primer #249279, 12 oz (optional high-build)', price: sources.primerRetail, low: 8, budget: 8.98, high: 16,
    note: 'Home Depot observed $8.98. ATO-58 lists metal, wood and fiberglass, not plastic or PETG. Optional only if couponed as part of the whole layer stack.',
  }],
  ['Rust-Oleum Automotive Acrylic Enamel gloss black, 12 oz #271903', {
    name: 'Rust-Oleum Automotive Acrylic Enamel 2X gloss black #271903, 12 oz', price: sources.blackRetail, low: 7, budget: 8.27, high: 17,
    note: 'Walmart observed $8.27. Single-component 1K aerosol; 2X is coverage branding, not a 2K system. ROC-89 TDS says most plastic, not PETG, and cautions polyethylene. Test.',
  }],
  ['Rust-Oleum Automotive Acrylic Enamel gloss red, 12 oz', {
    name: 'Rust-Oleum Automotive Acrylic Enamel 2X gloss red #271920, 12 oz', price: sources.redRetail, low: 8, budget: 10.41, high: 17,
    note: 'McCoy’s observed $10.41. Single-component 1K aerosol; 2X is coverage branding, not a 2K system. ROC-89 TDS says most plastic, not PETG, and cautions polyethylene. Test.',
  }],
  ['Rust-Oleum Automotive Acrylic Enamel 2X Aluminum #314030, 12 oz', {
    name: 'Rust-Oleum Automotive Acrylic Enamel 2X Aluminum #314030, 12 oz', price: sources.aluminumRetail, low: 8, budget: 9.99, high: 17,
    note: 'Theisens observed $9.99. Single-component 1K aerosol; ROC-89 says most plastic, not PETG, and cautions polyethylene. Test on complete cured coupon stack.',
  }],
  ['Rust-Oleum Universal Metallic Pure Gold #245221, 11 oz', {
    name: 'Rust-Oleum Universal Metallic Pure Gold #245221, 11 oz', price: sources.goldRetail, low: 8, budget: 10.48, high: 18,
    note: 'Home Depot observed $10.48. UNI-02 names plastic but not PETG, cautions polyethylene and does not recommend clear coat. Isolate gold or validate the full stack on a cured coupon.',
  }],
  ['Rust-Oleum Automotive Acrylic Enamel clear, 12 oz, 1K', {
    name: 'Rust-Oleum Automotive Acrylic Enamel 2X gloss clear #271913, 12 oz', price: sources.clearRetail, low: 7, budget: 8.27, high: 17,
    note: 'Walmart observed $8.27. Single-component 1K aerosol; not a 2K clear. ROC-89 TDS says most plastic, not PETG, and cautions polyethylene. Test over fully cured metallic.',
  }],
]);
for (const item of rows) {
  const detail = finishPriceDetails.get(item[1]);
  if (detail) {
    item[1] = detail.name;
    item[5] = detail.low;
    item[6] = detail.budget;
    item[7] = detail.high;
    item[8] = detail.price;
    item[9] = detail.note;
  }
}
const manufacturerRefs = new Map([
  ['Rust-Oleum Universal Metallic Champagne Mist #261415', 'https://www.rustoleum.com/-/media/DigitalEncyclopedia/Documents/RustoleumUSA/TDS/English/CBG/Universal/UNI-15_Universal_Mist_Metallic_Sprays_TDS_2.ashx'],
  ['Rust-Oleum Specialty Plastic Primer #209460, 12 oz', sources.plasticPrimerTds],
  ['Rust-Oleum Automotive Filler Primer #249279, 12 oz (optional high-build)', sources.primerTds],
  ['Rust-Oleum Automotive Acrylic Enamel gloss black, 12 oz #271903', sources.redTds],
  ['Rust-Oleum Automotive Acrylic Enamel 2X gloss black #271903, 12 oz', sources.redTds],
  ['Rust-Oleum Automotive Acrylic Enamel 2X gloss red #271920, 12 oz', sources.redTds],
  ['Rust-Oleum Automotive Acrylic Enamel 2X Aluminum #314030, 12 oz', sources.redTds],
  ['Rust-Oleum Universal Metallic Pure Gold #245221, 11 oz', sources.goldTds],
  ['Rust-Oleum Automotive Acrylic Enamel 2X gloss clear #271913, 12 oz', sources.redTds],
]);

// BOM title, guide, rows
bom.showGridLines = false;
bom.getRange('A1').format.columnWidth = 2;
bom.getRange('B2').values = [['Detailed bill of materials']];
bom.getRange('B2:J2').format.font = { bold: true, size: 20, color: palette.navy };
bom.getRange('B3').values = [['Edit yellow quantity and unit-cost cells. Source links or allowance basis are beside each line. Common quantities are per suit; Wardrobe rows are counted once for the whole project. USD.']];
bom.getRange('B3:J3').merge();
bom.getRange('B3:J3').format.wrapText = true;
bom.getRange('B3:J3').format.font = { italic: true, color: palette.gray, size: 10 };
bom.getRange('A5:U5').values = [['Category','Item','Scope','Qty / suit','Unit','Low unit $','Budget unit $','High unit $','Retail price link','Estimate basis / notes','Manufacturer TDS','', 'Mark 43 low','Mark 43 budget','Mark 43 high','Mark 46 low','Mark 46 budget','Mark 46 high','One base + both panel sets low','One base + both panel sets budget','One base + both panel sets high']];
bom.getRange('A5:U5').format.fill = palette.navy;
bom.getRange('A5:U5').format.font = { bold: true, color: palette.white, size: 9 };
bom.getRange('A5:U5').format.wrapText = true;
bom.getRange('A5:U5').format.verticalAlignment = 'center';
bom.getRange('A5:U5').format.rowHeight = 42;
const start = 6;
const values = rows.map(r => [...r, '', '']);
bom.getRange(`A${start}:J${start + rows.length - 1}`).values = values.map(r => r.slice(0, 10));
// Use actual Excel HYPERLINK formulas so source cells open the listed manufacturer or retailer pages.
bom.getRange(`I${start}:I${start + rows.length - 1}`).formulas = rows.map(r => [
  String(r[8]).startsWith('https://') ? `=HYPERLINK("${String(r[8]).replaceAll('"','""')}","Vendor reference")` : `="${String(r[8]).replaceAll('"','""')}"`,
]);
bom.getRange(`K${start}:K${start + rows.length - 1}`).formulas = rows.map(r => {
  const url = manufacturerRefs.get(r[1]);
  return [url ? `=HYPERLINK("${url}","Manufacturer / TDS")` : '=""'];
});
for (let i = 0; i < rows.length; i++) {
  const r = start + i;
  const scopeRef = `C${r}`;
  bom.getRange(`M${r}:U${r}`).formulas = [[
`=IF(OR(${scopeRef}="Common",${scopeRef}="Mark 43",${scopeRef}="Wardrobe"),D${r}*F${r},0)`,
`=IF(OR(${scopeRef}="Common",${scopeRef}="Mark 43",${scopeRef}="Wardrobe"),D${r}*G${r},0)`,
`=IF(OR(${scopeRef}="Common",${scopeRef}="Mark 43",${scopeRef}="Wardrobe"),D${r}*H${r},0)`,
`=IF(OR(${scopeRef}="Common",${scopeRef}="Mark 46",${scopeRef}="Wardrobe"),D${r}*F${r},0)`,
`=IF(OR(${scopeRef}="Common",${scopeRef}="Mark 46",${scopeRef}="Wardrobe"),D${r}*G${r},0)`,
`=IF(OR(${scopeRef}="Common",${scopeRef}="Mark 46",${scopeRef}="Wardrobe"),D${r}*H${r},0)`,
    `=IF(${scopeRef}="Common",D${r}*F${r},IF(OR(${scopeRef}="Mark 43",${scopeRef}="Mark 46"),D${r}*F${r},0))`,
    `=IF(${scopeRef}="Common",D${r}*G${r},IF(OR(${scopeRef}="Mark 43",${scopeRef}="Mark 46"),D${r}*G${r},0))`,
    `=IF(${scopeRef}="Common",D${r}*H${r},IF(OR(${scopeRef}="Mark 43",${scopeRef}="Mark 46"),D${r}*H${r},0))`,
  ]];
}
// Set all three scenarios' calculation columns for the shared-base-plus-both-alternates view.
// The combined scenario is shared base + both variants, so its individual rows total all scoped lines exactly once.
const last = start + rows.length - 1;
for (const [item, assumptionCell] of [
  ['MK3S+ energy: shared base print hours', 'C14'],
  ['MK3S+ energy: Mark 43 print hours', 'C15'],
  ['MK3S+ energy: Mark 46 print hours', 'C16'],
  ['MK3S+ energy: shared fit and paint-test extras', 'C20'],
]) {
  const r = start + rows.findIndex(x => x[1] === item);
  bom.getRange(`D${r}`).formulas = [[`=Assumptions!$${assumptionCell[0]}$${assumptionCell.slice(1)}`]];
  bom.getRange(`F${r}:H${r}`).formulas = [[`=Assumptions!$C$12*Assumptions!$C$13*0.8`, `=Assumptions!$C$12*Assumptions!$C$13`, `=Assumptions!$C$12*Assumptions!$C$13*1.5`]];
}
for (const [item, assumptionCell] of [
  ['Prusament PETG, shared base and modules', 'C17'],
  ['Prusament PETG, Mark 43 panels', 'C18'],
  ['Prusament PETG, Mark 46 panels', 'C19'],
  ['Prusament PETG, fit and paint-test extras', 'C21'],
]) {
  const r = start + rows.findIndex(x => x[1] === item);
  bom.getRange(`D${r}`).formulas = [[`=Assumptions!$${assumptionCell[0]}$${assumptionCell.slice(1)}`]];
}
const commonPriceRow = start + rows.findIndex(x => x[1] === 'Prusament PETG, shared base and modules');
for (const item of ['Prusament PETG, Mark 43 panels', 'Prusament PETG, Mark 46 panels', 'Prusament PETG, fit and paint-test extras']) {
  const r = start + rows.findIndex(x => x[1] === item);
  bom.getRange(`F${r}:H${r}`).formulas = [[`=F${commonPriceRow}`, `=G${commonPriceRow}`, `=H${commonPriceRow}`]];
}
bom.getRange(`S${start}:U${last}`).formulas = rows.map((_, i) => {
  const r = start + i;
  return [`=IF(OR(C${r}="Common",C${r}="Mark 43",C${r}="Mark 46",C${r}="Wardrobe"),D${r}*F${r},0)`, `=IF(OR(C${r}="Common",C${r}="Mark 43",C${r}="Mark 46",C${r}="Wardrobe"),D${r}*G${r},0)`, `=IF(OR(C${r}="Common",C${r}="Mark 43",C${r}="Mark 46",C${r}="Wardrobe"),D${r}*H${r},0)`];
});
bom.getRange(`F${start}:H${last}`).format.fill = palette.amber;
bom.getRange(`D${start}:D${last}`).format.fill = palette.amber;
bom.getRange(`A${start}:U${last}`).format.verticalAlignment = 'center';
bom.getRange(`A${start}:U${last}`).format.wrapText = true;
bom.getRange(`D${start}:H${last}`).format.numberFormat = '$#,##0.00;($#,##0.00);-';
bom.getRange(`D${start}:D${last}`).format.numberFormat = '0.0';
// Keep sliced filament masses at gram-level precision in the kilogram input rows.
for (const item of ['Prusament PETG, shared base and modules', 'Prusament PETG, Mark 43 panels', 'Prusament PETG, Mark 46 panels', 'Prusament PETG, fit and paint-test extras']) {
  const r = start + rows.findIndex(x => x[1] === item);
  bom.getRange(`D${r}`).format.numberFormat = '0.000';
}
for (const item of ['MK3S+ energy: shared base print hours', 'MK3S+ energy: Mark 43 print hours', 'MK3S+ energy: Mark 46 print hours']) {
  const r = start + rows.findIndex(x => x[1] === item);
  bom.getRange(`D${r}`).format.numberFormat = '0.000';
}
bom.getRange(`F${start}:U${last}`).format.numberFormat = '$#,##0.00;($#,##0.00);-';
bom.getRange(`I${start}:I${last}`).format.font = { color: '#0563C1', underline: 'single', size: 9 };
bom.getRange(`K${start}:K${last}`).format.font = { color: '#0563C1', underline: 'single', size: 9 };
bom.getRange(`J${start}:J${last}`).format.font = { color: palette.gray, size: 9 };
bom.getRange(`A${start}:U${last}`).format.rowHeight = 32;
const wardrobeRow = start + rows.findIndex(x => x[2] === 'Wardrobe');
if (wardrobeRow >= start) bom.getRange(`A${wardrobeRow}:U${wardrobeRow}`).format.rowHeight = 46;
bom.freezePanes.freezeRows(5);
const widths = { A: 17, B: 37, C: 13, D: 11, E: 12, F: 13, G: 14, H: 13, I: 44, J: 63, K: 19, L: 3, M: 15, N: 16, O: 15, P: 15, Q: 16, R: 15, S: 20, T: 22, U: 20 };
for (const [col, width] of Object.entries(widths)) bom.getRange(`${col}:${col}`).format.columnWidth = width;

// Assumptions are editable and feed each case; low/base/high order/shipping inputs are explicit.
assumptions.showGridLines = false;
assumptions.getRange('A1').format.columnWidth = 2;
assumptions.getRange('B2').values = [['Budget assumptions and update notes']];
assumptions.getRange('B2:E2').format.font = { bold: true, size: 20, color: palette.navy };
assumptions.getRange('B3').values = [['Change blue/yellow inputs when the print plan, selected vendors or local tax/shipping are known.']];
assumptions.getRange('B3:D3').merge();
assumptions.getRange('B3:E3').format.font = { italic: true, color: palette.gray };
assumptions.getRange('B5:D5').values = [['Input','Current value','Range / source basis']];
assumptions.getRange('B5:D5').format.fill = palette.navy;
assumptions.getRange('B5:D5').format.font = { bold: true, color: palette.white };
const aRows = [
  ['Sales tax rate', settings.salesTaxRate, 'Editable planning placeholder; replace with destination rate. Applied to purchased materials, spools, contingency and shipping.'],
  ['Spare parts allowance', settings.spareAllowanceRate, 'PETG procurement adds whole rolls after applying this spare allowance; other materials add the same percentage before contingency.'],
  ['Contingency rate', settings.contingencyRate, 'Percentage added after spares and operating electricity.'],
  ['Shipping per order, one complete suit', settings.shippingUsd.oneSuit, 'Scenario uses 60% / 100% / 170% of this editable budget allowance for low / budget / high. Replace with actual cart totals.'],
  ['Shipping per order, base plus both variant sets', settings.shippingUsd.sharedBaseBothPanels, 'Scenario uses 60% / 100% / 170% of this editable budget allowance.'],
  ['Shipping for two complete suits', settings.shippingUsd.twoSuits, 'Scenario uses 60% / 100% / 170% of this editable budget allowance.'],
  ['MK3S+ average draw (kW)', settings.printerAverageDrawKw, 'Planning rate for printer electricity only. Replace with metered value if available.'],
  ['Electricity price ($/kWh)', settings.electricityUsdPerKwh, 'Editable local utility rate placeholder.'],
  ['Common base and module print time (hours)', commonHours, `Verified ${estimates.source.revision} grouped plates, ${sliceGroups.common.plateCount} total; updates from costs/estimates.json.`],
  ['Mark 43 panel print time (hours)', mark43Hours, `Verified ${estimates.source.revision} grouped plates, ${sliceGroups.mark43.plateCount} total; updates from costs/estimates.json.`],
  ['Mark 46 panel print time (hours)', mark46Hours, `Verified ${estimates.source.revision} grouped plates, ${sliceGroups.mark46.plateCount} total; updates from costs/estimates.json.`],
  ['Common PETG mass including supports (kg)', commonKg, `Verified ${estimates.source.revision} aggregate, ${sliceGroups.common.filamentGrams.toFixed(2)} g; updates from costs/estimates.json.`],
  ['Mark 43 PETG mass including supports (kg)', mark43Kg, `Verified ${estimates.source.revision} aggregate, ${sliceGroups.mark43.filamentGrams.toFixed(2)} g; updates from costs/estimates.json.`],
  ['Mark 46 PETG mass including supports (kg)', mark46Kg, `Verified ${estimates.source.revision} aggregate, ${sliceGroups.mark46.filamentGrams.toFixed(2)} g; updates from costs/estimates.json.`],
  ['Fit and paint-test extras print time (hours)', extrasHours, `Verified ${estimates.source.revision} generic extras, ${sliceGroups.extras.plateCount} plates; counted once in all cases.`],
  ['Fit and paint-test extras PETG mass (kg)', extrasKg, `Verified ${estimates.source.revision} generic extras, ${sliceGroups.extras.filamentGrams.toFixed(2)} g; counted once in all cases.`],
  ['Nominal PETG spool mass (kg)', settings.petgRollKg, 'Whole-spool procurement rounds each scenario upward after the PETG spare allowance. The observed price is per 1 kg roll.'],
];
assumptions.getRange(`B6:D${5+aRows.length}`).values = aRows;
assumptions.getRange(`C6:C${5+aRows.length}`).format.fill = palette.amber;
assumptions.getRange(`C6:C8`).format.numberFormat = '0.0%';
assumptions.getRange('C9:C11').format.numberFormat = '$#,##0.00';
assumptions.getRange('C12:C13').format.numberFormat = '0.00';
assumptions.getRange('C14:C20').format.numberFormat = '#,##0.000';
assumptions.getRange('C21').format.numberFormat = '0.000';
assumptions.getRange('C22').format.numberFormat = '0.00';
assumptions.getRange(`C6:C${5+aRows.length}`).format.font = { color: '#1D4ED8' };
assumptions.getRange(`D6:D${5+aRows.length}`).format.font = { color: palette.gray, size: 9 };
assumptions.getRange(`B6:D${5+aRows.length}`).format.wrapText = true;
assumptions.getRange(`B6:D${5+aRows.length}`).format.rowHeight = 30;
const updateHeaderRow = 6 + aRows.length;
const updateStart = updateHeaderRow + 1;
const updateEnd = updateStart + 4;
assumptions.getRange(`B${updateHeaderRow}:E${updateHeaderRow}`).values = [['Update when','Edit','','Then check']];
assumptions.getRange(`B${updateHeaderRow}:E${updateHeaderRow}`).format.fill = palette.navy;
assumptions.getRange(`B${updateHeaderRow}:E${updateHeaderRow}`).format.font = { bold: true, color: palette.white };
assumptions.getRange(`C${updateHeaderRow}:D${updateHeaderRow}`).merge();
assumptions.getRange(`B${updateStart}:E${updateEnd}`).values = [
  ['Final slicer plate plan and test plates', 'Assumptions C14:C22', '', 'Mass, time, energy, 1 kg roll counts and costs recalculate.'],
  ['Hardware and electronics choices', 'Detailed BOM: qty and low/budget/high unit cost', '', 'Scenario totals and range update.'],
  ['Tax / utility / shipping location', 'Assumptions C6, C9:C13', '', 'Review all four scenario totals.'],
  ['Optional fans, PTT or actuator', 'Detailed BOM: set quantity to 0 or selected count', '', 'Confirm harness/power and optional BOM is intentional.'],
  ['Two-suit purchase logistics', 'Assumptions C11', '', 'This remains a single-order shipping allowance; change to actual cart estimate.'],
];
for (let r = updateStart; r <= updateEnd; r++) assumptions.getRange(`C${r}:D${r}`).merge();
assumptions.getRange(`B${updateStart}:E${updateEnd}`).format.wrapText = true;
assumptions.getRange(`B${updateStart}:E${updateEnd}`).format.rowHeight = 38;
assumptions.getRange('B:B').format.columnWidth = 34;
assumptions.getRange('C:C').format.columnWidth = 18;
assumptions.getRange('D:D').format.columnWidth = 76;
assumptions.getRange('E:E').format.columnWidth = 52;
assumptions.freezePanes.freezeRows(5);

// Summary cases use low / budget / high input stacks. Shared base is counted twice only in the two-complete-sets case.
summary.showGridLines = false;
summary.getRange('A1').format.columnWidth = 2;
summary.getRange('B2').values = [['Mark 43 + Mark 46 wearable suit budget']];
summary.getRange('B2:E2').format.font = { bold: true, size: 22, color: palette.navy };
summary.getRange('B3').values = [[`USD planning estimate | Price review ${estimates.updatedAt} | ${estimates.source.revision} verified grouped slices | Shared shell/electronics base with alternate panel sets`]];
summary.getRange('B3:E3').format.font = { italic: true, color: palette.gray };
summary.getRange('B5:F5').values = [['Scenario','Low estimate','Budget estimate','High estimate','What is counted']];
summary.getRange('B5:F5').format.fill = palette.navy;
summary.getRange('B5:F5').format.font = { bold: true, color: palette.white };
summary.getRange('B6:B9').values = [['Mark 43 alone'], ['Mark 46 alone'], ['One shared base + both alternate panel sets'], ['Two complete suits: one Mark 43 + one Mark 46']];
summary.getRange('F6:F9').values = [
  ['One common base, Mark 43 panels, test prints and one shared dock'],
  ['One common base, Mark 46 panels, test prints and one shared dock'],
  ['One common base, both panel sets, tests and one shared dock'],
  ['Two common bases, one of each variant, tests and one shared dock'],
];
const totalRefs = { low43: `'Detailed BOM'!M${start}:M${last}`, base43: `'Detailed BOM'!N${start}:N${last}`, high43: `'Detailed BOM'!O${start}:O${last}`, low46: `'Detailed BOM'!P${start}:P${last}`, base46: `'Detailed BOM'!Q${start}:Q${last}`, high46: `'Detailed BOM'!R${start}:R${last}`, lowCombo: `'Detailed BOM'!S${start}:S${last}`, baseCombo: `'Detailed BOM'!T${start}:T${last}`, highCombo: `'Detailed BOM'!U${start}:U${last}` };
const scenarios = [
  { r: 6, vals: [totalRefs.low43, totalRefs.base43, totalRefs.high43], ship: 'Assumptions!$C$9' },
  { r: 7, vals: [totalRefs.low46, totalRefs.base46, totalRefs.high46], ship: 'Assumptions!$C$9' },
  { r: 8, vals: [totalRefs.lowCombo, totalRefs.baseCombo, totalRefs.highCombo], ship: 'Assumptions!$C$10' },
  { r: 9, vals: [
    `SUM(${totalRefs.low43},${totalRefs.low46})-SUMIF('Detailed BOM'!$C$${start}:$C$${last},"Wardrobe",'Detailed BOM'!$M$${start}:$M$${last})`,
    `SUM(${totalRefs.base43},${totalRefs.base46})-SUMIF('Detailed BOM'!$C$${start}:$C$${last},"Wardrobe",'Detailed BOM'!$N$${start}:$N$${last})`,
    `SUM(${totalRefs.high43},${totalRefs.high46})-SUMIF('Detailed BOM'!$C$${start}:$C$${last},"Wardrobe",'Detailed BOM'!$O$${start}:$O$${last})`,
  ], ship: 'Assumptions!$C$11' },
];
const commonPetgRow = start + rows.findIndex(x => x[1] === 'Prusament PETG, shared base and modules');
const mark43PetgRow = start + rows.findIndex(x => x[1] === 'Prusament PETG, Mark 43 panels');
const mark46PetgRow = start + rows.findIndex(x => x[1] === 'Prusament PETG, Mark 46 panels');
const extrasPetgRow = start + rows.findIndex(x => x[1] === 'Prusament PETG, fit and paint-test extras');
const commonHoursRow = start + rows.findIndex(x => x[1] === 'MK3S+ energy: shared base print hours');
const mark43HoursRow = start + rows.findIndex(x => x[1] === 'MK3S+ energy: Mark 43 print hours');
const mark46HoursRow = start + rows.findIndex(x => x[1] === 'MK3S+ energy: Mark 46 print hours');
const extrasHoursRow = start + rows.findIndex(x => x[1] === 'MK3S+ energy: shared fit and paint-test extras');
const dRef = row => `'Detailed BOM'!$D$${row}`;
const scenarioMassExpr = {
  6: `${dRef(commonPetgRow)}+${dRef(mark43PetgRow)}+${dRef(extrasPetgRow)}`,
  7: `${dRef(commonPetgRow)}+${dRef(mark46PetgRow)}+${dRef(extrasPetgRow)}`,
  8: `${dRef(commonPetgRow)}+${dRef(mark43PetgRow)}+${dRef(mark46PetgRow)}+${dRef(extrasPetgRow)}`,
  9: `2*${dRef(commonPetgRow)}+${dRef(mark43PetgRow)}+${dRef(mark46PetgRow)}+${dRef(extrasPetgRow)}`,
};
const scenarioHoursExpr = {
  6: `${dRef(commonHoursRow)}+${dRef(mark43HoursRow)}+${dRef(extrasHoursRow)}`,
  7: `${dRef(commonHoursRow)}+${dRef(mark46HoursRow)}+${dRef(extrasHoursRow)}`,
  8: `${dRef(commonHoursRow)}+${dRef(mark43HoursRow)}+${dRef(mark46HoursRow)}+${dRef(extrasHoursRow)}`,
  9: `2*${dRef(commonHoursRow)}+${dRef(mark43HoursRow)}+${dRef(mark46HoursRow)}+${dRef(extrasHoursRow)}`,
};
for (const s of scenarios) {
  const base = s.vals.map(v => v.startsWith('SUM(') ? `=${v}` : `=SUM(${v})`);
  summary.getRange(`G${s.r}`).formulas = [[`=${scenarioHoursExpr[s.r]}`]];
  // hidden helper columns G:K keep business calculations visible and auditable if unhidden.
  for (let j = 0; j < 3; j++) {
    const col = ['C','D','E'][j];
    const ship = s.ship;
    const materials = base[j];
    // Overtly show ranges on accessory order shipping: low/base/high multiplier by scenario.
    const shipMult = j === 0 ? 0.60 : j === 1 ? 1 : 1.70;
    const energyFactor = [0.8, 1, 1.5][j];
    const energy = `G${s.r}*Assumptions!$C$12*Assumptions!$C$13*${energyFactor}`;
    const unitPriceCol = ['F', 'G', 'H'][j];
    const rollPrice = `'Detailed BOM'!$${unitPriceCol}$${commonPetgRow}`;
    const rawPetgCost = `(${scenarioMassExpr[s.r]})*${rollPrice}`;
    const wholeRollCost = `$I${s.r}*${rollPrice}`;
    summary.getRange(`${col}${s.r}`).formulas = [[`=(((${materials.slice(1)}-${energy}-${rawPetgCost})*(1+Assumptions!$C$7)+${wholeRollCost})*(1+Assumptions!$C$8)+${ship}*${shipMult})*(1+Assumptions!$C$6)+${energy}*(1+Assumptions!$C$8)*(1+Assumptions!$C$6)`]];
  }
}
summary.getRange('G5:J5').values = [['Print hours','Printed energy $','1 kg rolls','Filament kg incl tests']];
for (const s of scenarios) {
  summary.getRange(`I${s.r}`).formulas = [[`=ROUNDUP(((${scenarioMassExpr[s.r]})*(1+Assumptions!$C$7))/Assumptions!$C$22,0)`]];
  summary.getRange(`J${s.r}`).formulas = [[`=${scenarioMassExpr[s.r]}`]];
}
summary.getRange('H6:H9').formulas = scenarios.map(s => [`=G${s.r}*Assumptions!$C$12*Assumptions!$C$13`]);
summary.getRange('G5:J5').format.font = { color: palette.gray, size: 9 };
summary.getRange('G5:G9').format.numberFormat = '0.0';
summary.getRange('H6:H9').format.numberFormat = '$#,##0.00';
summary.getRange('I6:I9').format.numberFormat = '0';
summary.getRange('J6:J9').format.numberFormat = '0.000';
summary.getRange('G:G').format.columnWidth = 13;
summary.getRange('H:H').format.columnWidth = 15;
summary.getRange('I:I').format.columnWidth = 12;
summary.getRange('J:J').format.columnWidth = 19;
summary.getRange('G5:J5').format.wrapText = true;
summary.getRange('G5:J9').format.fill = '#F7F9FB';
summary.getRange('B6:F9').format.wrapText = true;
summary.getRange('B6:F9').format.rowHeight = 34;
summary.getRange('C6:E9').format.numberFormat = '$#,##0;($#,##0);-';
summary.getRange('B6:B9').format.font = { bold: true, color: palette.navy };
summary.getRange('C6:E9').format.font = { bold: true, size: 12 };
summary.getRange('B11:F11').merge();
summary.getRange('B11').values = [['How to read the estimate']];
summary.getRange('B11:F11').format.fill = palette.pale;
summary.getRange('B11:F11').format.font = { bold: true, color: palette.navy };
summary.getRange('B12:F14').merge();
summary.getRange('B12').values = [['The budget column is a planning figure, not a checkout quote. Low and high columns carry the line-item ranges plus separate spares, contingency, shipping, tax and printer electricity assumptions. The complete-set case counts the shared shell and electronics base twice. A common base plus both panel sets counts the shared base once. Includes shoes and an anchoring allowance. Excludes the printer, major tools, server, installation labor and software licenses.']];
summary.getRange('B12:F14').format.wrapText = true;
summary.getRange('B12:F14').format.verticalAlignment = 'top';
summary.getRange('B12:F14').format.rowHeight = 24;
summary.getRange('B18:F18').values = [['Main unresolved cost drivers','Current treatment','','Update location','']];
summary.getRange('B18:F18').format.fill = palette.navy;
summary.getRange('B18:F18').format.font = { bold: true, color: palette.white };
summary.getRange('C18:D18').merge();
summary.getRange('E18:F18').merge();
summary.getRange('B19:F24').values = [
  ['Printed mass and time','Verified grouped totals plus shared test plates','','Assumptions C14:C22',''],
  ['Whole PETG rolls','Rounded per case after 10% spare allowance','','Summary I6:I9; Assumptions C22',''],
  ['Rear opening / toilet access','Release reach and seated fit need physical validation','','Detailed BOM rear hinge, roller, cord and harness rows',''],
  ['Jarvis audio','Headset and optional HID category allowances','','Detailed BOM, Jarvis audio rows',''],
  ['Tax and shipping','Placeholder rates pending destination/vendor carts','','Assumptions C6 and C9:C11',''],
  ['Paint system and finish service','DIY 1K stack with coupon checks; booth option is excluded','','Detailed BOM finish and PPE rows',''],
];
for (let r = 19; r <= 24; r++) {
  summary.getRange(`C${r}:D${r}`).merge();
  summary.getRange(`E${r}:F${r}`).merge();
}
summary.getRange('B19:F24').format.wrapText = true;
summary.getRange('B19:F24').format.rowHeight = 38;
summary.getRange('B:B').format.columnWidth = 42;
summary.getRange('C:C').format.columnWidth = 17;
summary.getRange('D:D').format.columnWidth = 18;
summary.getRange('E:E').format.columnWidth = 17;
summary.getRange('F:F').format.columnWidth = 44;
summary.freezePanes.freezeRows(5);

// Keep order logical. Standard titles and section formatting.
for (const sheet of [summary, bom, assumptions]) {
  sheet.getUsedRange().format.font.name = 'Aptos';
  sheet.getUsedRange().format.verticalAlignment = 'center';
}
workbook.recalculate();
await fs.mkdir(outDir, { recursive: true });
const file = await SpreadsheetFile.exportXlsx(workbook);
await file.save(outFile);

// Reopen the actual XLSX and inspect outputs/formulas before delivery.
const { FileBlob } = await import('@oai/artifact-tool');
const reopened = await SpreadsheetFile.importXlsx(await FileBlob.load(outFile));
const previewDir = process.env.TEMP || process.cwd();
for (const [sheetName, range, fileName, scale] of [
  ['Summary', 'B2:J24', 'ironman-budget-summary.png', 1.05],
  ['Assumptions', 'B2:E29', 'ironman-budget-assumptions.png', 1.0],
  ['Detailed BOM', 'B2:J28', 'ironman-budget-bom-start.png', 0.72],
  ['Detailed BOM', `B${Math.max(29, start + 25)}:J${last}`, 'ironman-budget-bom-end.png', 0.72],
]) {
  const image = await reopened.render({ sheetName, range, scale, format: 'png' });
  await fs.writeFile(`${previewDir}/${fileName}`, new Uint8Array(await image.arrayBuffer()));
}
const out = await reopened.inspect({ kind: 'table', sheetId: 'Summary', range: 'B5:F9', include: 'values,formulas', tableMaxRows: 8, tableMaxCols: 6, maxChars: 3000 });
const outputRows = JSON.parse(out.ndjson.trim().split('\n').at(-1));
console.log(JSON.stringify(outputRows));
console.log(JSON.stringify({rolls: reopened.worksheets.getItem('Summary').getRange('I6:J9').values,
  rollFormulas: reopened.worksheets.getItem('Summary').getRange('I6:J9').formulas,
  spoolKg: reopened.worksheets.getItem('Assumptions').getRange('C22').values}));
const errorScan = await reopened.inspect({ kind: 'match', searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!', options: { useRegex: true, maxResults: 100 }, summary: 'budget formula error scan' });
if (!errorScan.ndjson.includes('0 entries')) throw new Error(`Formula error scan did not pass: ${errorScan.ndjson.slice(0, 500)}`);
// Verify that an editable BOM quantity flows through to the live case total, then restore it in memory.
const detail = reopened.worksheets.getItem('Detailed BOM');
const savedQty = detail.getRange('D6').values[0][0];
const summarySheet = reopened.worksheets.getItem('Summary');
const savedBudget = summarySheet.getRange('C6').values[0][0];
detail.getRange('D6').values = [[savedQty + 1]];
reopened.recalculate();
const changedBudget = summarySheet.getRange('C6').values[0][0];
detail.getRange('D6').values = [[savedQty]];
reopened.recalculate();
const restoredBudget = summarySheet.getRange('C6').values[0][0];
if (!(changedBudget > savedBudget) || Math.abs(restoredBudget - savedBudget) > 0.01) throw new Error(`Quantity sensitivity failed: ${savedBudget}, ${changedBudget}, ${restoredBudget}`);
console.log(JSON.stringify({ quantitySensitivity: 'passed', savedBudget, changedBudget, restoredBudget }));
const costRows = summarySheet.getRange('C6:E9').values;
const operatingRows = summarySheet.getRange('G6:J9').values;
const scenarioKeys = ['mark43Alone', 'mark46Alone', 'sharedBaseBothPanels', 'twoCompleteSets'];
estimates.scenarios = Object.fromEntries(scenarioKeys.map((key, i) => {
  const costs = costRows[i];
  const [printHours, printedEnergyUsd, petgRolls, filamentKg] = operatingRows[i];
  return [key, { lowUsd: costs[0], budgetUsd: costs[1], highUsd: costs[2], filamentKg,
    printHours, petgRolls, includesSharedFitAndPaintTests: true,
    wearableFilamentKg: Number((filamentKg - extrasKg).toFixed(5)),
    wearablePrintHours: Number((printHours - extrasHours).toFixed(6)), printedEnergyUsd }];
}));
estimates.financialRangesUsd = Object.fromEntries(scenarioKeys.map((key, i) => [key, estimates.scenarios[key]]));
await fs.writeFile(estimatesFile, `${JSON.stringify(estimates, null, 2)}\n`, 'utf8');
await fs.rm(`${outFile}.inspect.ndjson`, { force: true });
