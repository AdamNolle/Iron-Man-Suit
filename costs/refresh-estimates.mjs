import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, 'build', 'cost-review');
const preview = process.env.BUDGET_PREVIEW === '1';
const input = (variable, fallback) => path.resolve(process.env[variable] || path.join(root, fallback));
const estimatesPath = input('BUDGET_ESTIMATES_FILE', preview ? 'build/cost-review/preview-estimates.json' : 'costs/estimates.json');
const outputDir = input('BUDGET_OUTPUT_DIR', preview ? 'build/cost-review/preview' : 'outputs/mark43-46-budget');
const previewDir = input('BUDGET_PREVIEW_DIR', preview ? 'build/cost-review/preview' : 'outputs/mark43-46-budget');
const colors = ['Red', 'Gold', 'Silver', 'Black', 'Translucent'];
const marks = new Map([['Common','common'], ['43','mark43'], ['46','mark46']]);
const json = async name => JSON.parse(await fs.readFile(name, 'utf8'));
const [plates, manifest, catalog] = await Promise.all([
  json(input('BUDGET_PLATES_FILE', 'private/Workshop/plates.json')),
  json(input('BUDGET_MANIFEST_FILE', 'private/Workshop/manifest.json')),
  json(path.join(root, 'costs', 'catalog.json')),
]);
if (preview && [estimatesPath, outputDir, previewDir].some(p => {
  const relative = path.relative(scratch, p);
  return relative === '..' || relative.startsWith('..'+path.sep) || path.isAbsolute(relative);
})) throw new Error('Budget rehearsals must write under build/cost-review.');
if (plates.manifestRevision !== 'C1' || manifest.revision !== 'C1' || !Array.isArray(plates.plates) ||
    !Array.isArray(plates.extras) || !Array.isArray(manifest.parts) || !plates.plates.length ||
    !['Generic PETG','Prusament PETG'].includes(plates.profile?.material)) {
  throw new Error('Budget refresh requires a matched C1 wearable manifest and verified PETG plate run.');
}
const blank = () => ({ plateCount: 0, partCount: 0, filamentGrams: 0, estimatedSeconds: 0 });
const groups = Object.fromEntries([...marks.values()].map(mark => [mark, blank()]));
const groupsByColor = Object.fromEntries(colors.map(color => [color, Object.fromEntries([...marks.values()].map(mark => [mark, blank()]))]));
const consumables = Object.fromEntries([...marks.keys()].map(mark => [mark, {
  primary2mmPieces: 0, overlay1mmPieces: 0, softTabSets: 0, stitchFreeOverlayTabSets: 0, digitTabSets: 0,
}]));
const manifestById = new Map(manifest.parts.map(p => [p.id, p]));
if (manifestById.size !== manifest.parts.length) throw new Error('The C1 manifest contains duplicate part references.');
const seen = new Set();
const plateIds = new Set();

function integer(n) {
  return Number.isSafeInteger(n) && n >= 0;
}
function measured(plate) {
  if (typeof plate.filamentGrams !== 'number' || !Number.isFinite(plate.filamentGrams) || plate.filamentGrams <= 0 ||
      !integer(plate.estimatedSeconds) || !plate.estimatedSeconds || !integer(plate.verifiedPartCount) || !plate.verifiedPartCount) {
    throw new Error('A slice measurement is missing or invalid.');
  }
  return { plateCount: 1, partCount: plate.verifiedPartCount, filamentGrams: plate.filamentGrams, estimatedSeconds: plate.estimatedSeconds };
}
function checkPlate(plate) {
  if (!plate.id || plateIds.has(plate.id) || plate.status !== 'verified' || !Array.isArray(plate.warnings) || plate.warnings.length ||
      !colors.includes(plate.filament) || !Array.isArray(plate.parts) || plate.parts.length !== plate.verifiedPartCount) {
    throw new Error('A plate is duplicate, unverified, has warnings, or has inconsistent stock/part counts.');
  }
  plateIds.add(plate.id);
}
function sum(target, value) {
  for (const key of Object.keys(target)) target[key] += value[key];
}
for (const plate of plates.plates) {
  checkPlate(plate);
  const mark = marks.get(plate.mark);
  if (!mark) throw new Error('One wearable plate has an unsupported mark.');
  const stats = measured(plate);
  sum(groups[mark], stats);
  sum(groupsByColor[plate.filament][mark], stats);
  for (const ref of plate.parts) {
    const part = manifestById.get(ref.id);
    if (!part || seen.has(ref.id) || !part.printable || part.mark !== plate.mark || typeof part.mount !== 'string' ||
        typeof ref.sha256 !== 'string' || !/^[a-f0-9]{64}$/i.test(ref.sha256) || part.sha256 !== ref.sha256) {
      throw new Error('Wearable plate membership does not match the manifest.');
    }
    seen.add(ref.id);
    const detail = part.details ?? {};
    const eyeletPairs = detail.eyeletPairs ?? 0;
    const stitches = detail.stitches ?? [];
    if (!integer(eyeletPairs) || !Array.isArray(stitches)) throw new Error('A part has inconsistent lacing counts.');
    if (part.mount === 'overlay' && (detail.eyeletPairs === undefined || !Array.isArray(detail.stitches))) {
      throw new Error('An overlay is missing the detailed attachment record.');
    }
    const row = consumables[part.mark];
    row.primary2mmPieces += eyeletPairs;
    row.overlay1mmPieces += stitches.length;
    if (part.mount === 'overlay' && stitches.length === 0 && eyeletPairs === 0) row.stitchFreeOverlayTabSets += 3;
    if (part.mount === 'digit') row.digitTabSets += 3;
    row.softTabSets = row.stitchFreeOverlayTabSets + row.digitTabSets;
  }
}
if (seen.size !== plates.wearableParts || [...manifestById.values()].filter(p => p.printable).length !== seen.size) {
  throw new Error('Wearable part counts differ between the manifest and verified plate run.');
}
const received = new Map();
for (const plate of plates.extras) {
  checkPlate(plate);
  received.set(plate.id, plate);
}
const testTickets = [];
for (const ticket of catalog.solidPrintTickets) {
  const plate = received.get(ticket.id);
  let stats;
  if (plate) {
    if (plate.filament !== ticket.color) throw new Error('A generic ticket color differs from its verified plate.');
    stats = measured(plate);
    received.delete(ticket.id);
  } else if (ticket.id === 'engraving-coupon-mk3s') {
    const evidence = await json(path.join(root, 'cad', 'detail-test', 'slice-proof.json'));
    stats = measured(evidence);
  } else if (ticket.id === 'dead-fit-gauges') {
    const proof = process.env.BUDGET_DEAD_FIT_SLICE_FILE;
    const evidence = proof ? await json(path.resolve(proof)) : ticket.standalone;
    if (evidence.warnings?.length) throw new Error('The dead-fit gauge slice reports warnings.');
    stats = measured({ ...evidence, verifiedPartCount: evidence.verifiedPartCount ?? evidence.partCount });
  } else throw new Error('The C1 plate run lacks an expected fit or finish test kit.');
  testTickets.push({
    id: ticket.id, name: ticket.name, color: ticket.color, scope: ticket.scope, copies: ticket.copies,
    source: ticket.source, ...stats,
  });
}
if (received.size) throw new Error('The plate run contains an unclassified extra; give it a single ticket and multiplier.');
const tidy = stats => ({ ...stats, filamentGrams: Math.round(stats.filamentGrams * 100) / 100,
                         printHours: stats.estimatedSeconds / 3600 });
for (const key of Object.keys(groups)) groups[key] = tidy(groups[key]);
for (const group of Object.values(groupsByColor)) for (const key of Object.keys(group)) group[key] = tidy(group[key]);

const shoeOption = catalog.optionalFootwear;
if (!shoeOption || !Number.isFinite(shoeOption.rollPriceUsd) || shoeOption.rollPriceUsd <= 0 ||
    shoeOption.reserveRate < 0 || !shoeOption.wearablePairAndLatchCoupon || !shoeOption.splitLastPair) {
  throw new Error('The optional TPU footwear aggregate is missing or invalid.');
}
const optionalFootwear = (() => {
  const pairGrams = shoeOption.wearablePairAndLatchCoupon.pairFilamentGrams +
                    shoeOption.wearablePairAndLatchCoupon.couponFilamentGrams;
  const pairHours = shoeOption.wearablePairAndLatchCoupon.pairPrintHours +
                    shoeOption.wearablePairAndLatchCoupon.couponPrintHours;
  const lastsGrams = shoeOption.splitLastPair.filamentGrams;
  const lastsHours = shoeOption.splitLastPair.printHours;
  const reserve = shoeOption.reserveRate;
  const rollKg = catalog.assumptions.petgRollKg;
  const energy = hours => hours * catalog.assumptions.printAverageKw * catalog.assumptions.electricityUsdPerKwh;
  const round2 = n => Math.round(n * 100) / 100;
  return {
    material: shoeOption.material, rollPriceUsd: shoeOption.rollPriceUsd,
    reviewDate: catalog.reviewDate, optional: true,
    trainerIncludedOnce: true,
    shoePairAndLatchCoupon: {
      rawFilamentGrams: round2(pairGrams), printHours: round2(pairHours),
      reserveRate: reserve, reservedGrams: round2(pairGrams * (1 + reserve)),
      wholeRolls: Math.ceil(pairGrams * (1 + reserve) / (rollKg * 1000)),
      printerEnergyUsd: round2(energy(pairHours)),
    },
    splitLastPair: {
      rawFilamentGrams: round2(lastsGrams), printHours: round2(lastsHours),
      reserveRate: reserve, reservedGrams: round2(lastsGrams * (1 + reserve)),
      wholeRolls: Math.ceil(lastsGrams * (1 + reserve) / (rollKg * 1000)),
      printerEnergyUsd: round2(energy(lastsHours)),
      scope: shoeOption.lastsScope,
    },
    combinedWithLasts: {
      reservedGrams: round2(pairGrams * (1 + reserve)) + round2(lastsGrams * (1 + reserve)),
      wholeRolls: Math.ceil((round2(pairGrams * (1 + reserve)) +
                             round2(lastsGrams * (1 + reserve))) / (rollKg * 1000)),
    },
  };
})();

const snapshot = {
  schemaVersion: 3,
  currency: 'USD',
  updatedAt: new Date().toISOString().slice(0,10),
  source: {
    revision: 'C1', preview, printer: 'Original Prusa i3 MK3S+',
    profile: plates.profile.print, material: plates.profile.material, supportStyle: plates.profile.supportStyle,
    slicerVersion: plates.profile.slicerVersion, plateCount: plates.plates.length, wearablePartCount: seen.size,
    warningCount: 0, aggregateOnly: true,
  },
  groups, groupsByColor, testTickets, consumables: { byMark: consumables }, optionalFootwear,
};
await fs.mkdir(scratch, { recursive: true });
const temporary = await fs.mkdtemp(path.join(scratch, 'budget-'));
const staged = path.join(temporary, 'aggregates.json');
await fs.writeFile(staged, JSON.stringify(snapshot, null, 2) + '\n');
if (process.env.BUDGET_DATA_ONLY !== '1') {
  const child = spawnSync(process.execPath, [path.join(root, 'costs', 'build-budget.mjs')], {
    cwd: root, stdio: 'inherit', env: { ...process.env, BUDGET_ESTIMATES_FILE: staged, BUDGET_OUTPUT_DIR: outputDir,
      BUDGET_PREVIEW_DIR: previewDir },
  });
  if (child.error) throw child.error;
  if (child.status !== 0) throw new Error('Workbook generation failed; the previous aggregate remains intact.');
}
await fs.mkdir(path.dirname(estimatesPath), { recursive: true });
await fs.copyFile(staged, estimatesPath);
console.log('C1 budget ' + (preview ? 'rehearsal' : 'refresh') + ' validated ' +
            snapshot.source.wearablePartCount + ' wearable parts and ' + testTickets.length + ' test tickets.');
