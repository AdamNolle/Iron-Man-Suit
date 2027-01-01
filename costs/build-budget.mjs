import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, 'build', 'cost-review');
const input = (name, fallback) => path.resolve(process.env[name] || path.join(root, fallback));
const estimatesFile = input('BUDGET_ESTIMATES_FILE', 'costs/estimates.json');
const outputDir = input('BUDGET_OUTPUT_DIR', 'outputs/mark43-46-budget');
const previewDir = path.resolve(process.env.BUDGET_PREVIEW_DIR || outputDir);
const fromJson = async name => JSON.parse(await fs.readFile(name, 'utf8'));
const [estimates, catalog, lighting] = await Promise.all([
  fromJson(estimatesFile), fromJson(path.join(root, 'costs', 'catalog.json')),
  fromJson(path.join(root, 'electronics', 'tool-free.json')),
]);
if (estimates.schemaVersion !== 3 || estimates.source?.revision !== 'C1') {
  throw new Error('Refresh verified C1 costs before generating the workbook.');
}
const colors = ['Red', 'Gold', 'Silver', 'Black', 'Translucent'];
const colorVariants = ['Carmine Red', 'Yellow Gold', 'Urban Grey', 'Jet Black', 'Clear'];
const groups = ['common','mark43','mark46'];
const levels = ['low','budget','high'];
const srcLight = lighting.parts.reduce((sum, item) => sum + item.purchases * item.pricePerPurchaseCents, 0);
const purchasedLeads = lighting.parts.filter(p => p.nominalCableLengthMm).reduce((n,p)=>n+p.installed,0);
if (srcLight !== lighting.partsSubtotalCents || lighting.parts.length !== 6 || purchasedLeads !== 7) {
  throw new Error('The C1 lighting kit and its seven-link shopping list need review.');
}
const requireTool = createRequire(path.join(process.env.BUDGET_RUNTIME_ROOT || scratch, 'budget-runtime.cjs'));
const { Workbook, FileBlob, SpreadsheetFile } =
  await import(pathToFileURL(requireTool.resolve('@oai/artifact-tool')).href);

const wb = Workbook.create({ defaultFont: 'Aptos' });
const summary = wb.worksheets.add('Summary');
const bom = wb.worksheets.add('Detailed BOM');
const inputs = wb.worksheets.add('Assumptions');
const colorset = { text:'#203345', head:'#18324B', paper:'#EEF3F7', note:'#4E5D69', edit:'#FFF0C2', rule:'#D4DEE8', source:'#145DA0' };
const USD = '$#,##0.00;($#,##0.00);–';
const rule = { bottom: { style:'thin', color:colorset.rule } };
const scenarios = [
  { key:'sharedBaseBothPanels', name:'One wearer · both marks', common:1, mark43:1, mark46:1, wearers:1, work:1, ship:'sharedSkins' },
  { key:'mark43Alone', name:'Mark 43 standalone', common:1, mark43:1, mark46:0, wearers:1, work:1, ship:'single' },
  { key:'mark46Alone', name:'Mark 46 standalone', common:1, mark43:0, mark46:1, wearers:1, work:1, ship:'single' },
  { key:'twoCompleteSets', name:'Two independent suits', common:2, mark43:1, mark46:1, wearers:2, work:1, ship:'twoSets' },
];
const a = catalog.assumptions;
const drv = {
  tax:6, contingency:7, spare:8, petg:9, roll:10, kw:11, utility:12, shipLow:13, shipHigh:14,
  lightLow:15, lightHigh:16,
};
const av = key => `'Assumptions'!$C$${drv[key]}`;
const assign = (s, cell, value) => { s.getRange(cell).values = [[value]]; };
const formula = (s, cell, value) => { s.getRange(cell).formulas = [[value]]; };
const widths = (s, widths) => {
  for (const [letter,n] of Object.entries(widths)) s.getRange(`${letter}:${letter}`).format.columnWidth = n;
};
const header = (s, range, vals) => {
  const tip = s.getRange(range);
  tip.values = [vals];
  tip.format.fill = colorset.head;
  tip.format.font = { name:'Aptos', size:10, bold:true, color:'#FFFFFF' };
  tip.format.wrapText = true;
  tip.format.rowHeight = 31;
  tip.format.horizontalAlignment = 'center';
  tip.format.verticalAlignment = 'center';
};
function title(s, headline, subtitle, end) {
  s.showGridLines = false;
  assign(s,'B2',headline);
  s.getRange(`B2:${end}2`).format.font = {name:'Aptos',size:20,bold:true,color:colorset.head};
  s.getRange(`B2:${end}2`).format.borders = rule;
  s.getRange('B2').format.rowHeight = 31;
  assign(s,'B3',subtitle);
  s.getRange(`B3:${end}3`).merge();
  s.getRange(`B3:${end}3`).format.font = {name:'Aptos',size:10,color:colorset.note};
}
function note(s,row,end,text,height) {
  const range = s.getRange(`B${row}:${end}${row}`);
  range.merge();
  assign(s,`B${row}`,text);
  range.format.wrapText = true;
  range.format.rowHeight = height;
  range.format.fill = colorset.paper;
  range.format.font = {name:'Aptos',size:10,color:colorset.note};
  range.format.verticalAlignment = 'center';
}
const col = n => (n < 26 ? String.fromCharCode(65+n) :
  String.fromCharCode(64+Math.floor(n/26))+String.fromCharCode(65+n%26));
const fmt = (s, range, style) => { s.getRange(range).format.numberFormat = style; };
const emphasizes = (s,range) => {
  const q=s.getRange(range);
  q.format.fill=colorset.paper;
  q.format.font = {name:'Aptos',size:10,bold:true,color:colorset.head};
};
const fitTest = row => row.scope==='wearer' ? 'Per wearer' : 'Once per workshop';

title(inputs,'C1 print and order assumptions','Assumptions  /  Prices in USD and aggregate prints in PETG.', 'L');
widths(inputs,{A:2,B:35,C:16,D:22,E:22,F:17,G:16,H:16,I:16,J:18,K:20,L:34});
header(inputs,'B5:D5',['Order driver','Value','Basis']);
const variables = [
  ['Estimated sales tax',a.salesTaxRate,'Planning rate'],
  ['Contingency',a.contingencyRate,'After tax'],
  ['Non-PETG spare allowance',a.nonFilamentSpareRate,'Purchased soft goods/add-ons'],
  ['PETG waste and spare mass',a.petgWasteRate,'Each color before rounding'],
  ['PETG roll mass, kg',a.petgRollKg,'Whole-roll purchase'],
  ['Average printer draw, kW',a.printAverageKw,'Planning assumption'],
  ['Electricity, USD/kWh',a.electricityUsdPerKwh,'Planning tariff'],
  ['Low shipping multiplier',0.6,'Relative to budget'],
  ['High shipping multiplier',1.7,'Relative to budget'],
  ['Lighting low-price factor',0.9,'Relative to basket snapshot'],
  ['Lighting high-price factor',1.3,'Relative to basket snapshot'],
];
inputs.getRange('B6:D16').values=variables;
inputs.getRange('B6:D16').format.rowHeight=19;
inputs.getRange('C6:C16').format.fill=colorset.edit;
for (const k of ['tax','contingency','spare','petg','shipLow','shipHigh','lightLow','lightHigh']) fmt(inputs,`C${drv[k]}`,'0.00%');
fmt(inputs,'C10:C12','0.00');
header(inputs,'B19:H19',['Purchase case','Common bases','Mark 43 skins','Mark 46 skins','Wearers','Workshop sets','Ship, budget']);
inputs.getRange('B20:H23').values=scenarios.map(s => [s.name,s.common,s.mark43,s.mark46,s.wearers,s.work,a.shippingUsd[s.ship]]);
inputs.getRange('C20:H23').format.fill=colorset.edit;
inputs.getRange('B20:H23').format.rowHeight=20;
fmt(inputs,'H20:H23',USD);

header(inputs,'B26:E26',['Verified color mass, kg','Common','Mark 43','Mark 46']);
inputs.getRange('B27:E31').values=colors.map(color => [
  color,...groups.map(mark=>estimates.groupsByColor[color][mark].filamentGrams/1000),
]);
fmt(inputs,'C27:E31','0.000');
header(inputs,'B33:E33',['Verified wearable totals','Common','Mark 43','Mark 46']);
inputs.getRange('B34:E37').values=[
  ['Print hours',...groups.map(k=>estimates.groups[k].printHours)],
  ['Wearable pieces',...groups.map(k=>estimates.groups[k].partCount)],
  ['Verified plates',...groups.map(k=>estimates.groups[k].plateCount)],
  ['Slice warnings',0,0,0],
];
fmt(inputs,'C34:E34','#,##0.0');

const ticketStart=40;
const ticketEnd=ticketStart+estimates.testTickets.length-1;
header(inputs,'B39:L39',['Test ticket','Color','Scope','Print copies','Parts / ticket','PETG g','Print hours','Consumed PETG $','Electricity $','Raw cost / ticket','Slice evidence']);
inputs.getRange(`B${ticketStart}:H${ticketEnd}`).values=estimates.testTickets.map(t=>
  [t.name,t.color,fitTest(t),t.copies,t.partCount,t.filamentGrams,t.estimatedSeconds/3600]);
inputs.getRange(`L${ticketStart}:L${ticketEnd}`).values=estimates.testTickets.map(t=>[t.source]);
inputs.getRange(`B${ticketStart}:L${ticketEnd}`).format.wrapText=true;
inputs.getRange(`B${ticketStart}:L${ticketEnd}`).format.rowHeight=34;
inputs.getRange(`E${ticketStart}:E${ticketEnd}`).format.fill=colorset.edit;
fmt(inputs,`G${ticketStart}:H${ticketEnd}`,'0.00');
fmt(inputs,`I${ticketStart}:K${ticketEnd}`,USD);

header(inputs,'B46:E46',['Fit-derived counts by mark','Common','Mark 43','Mark 46']);
const consumableData=['Common','43','46'].map(mark=>estimates.consumables.byMark[mark]);
inputs.getRange('B47:E50').values=[
  ['2 mm laces',...consumableData.map(x=>x.primary2mmPieces)],
  ['1 mm registered stitches',...consumableData.map(x=>x.overlay1mmPieces)],
  ['Cosmetic dot sets for overlays',...consumableData.map(x=>x.stitchFreeOverlayTabSets)],
  ['Cosmetic dot sets for glove tabs',...consumableData.map(x=>x.digitTabSets)],
];
note(inputs,52,'H','Test ticket charges already flow through the common per-color PETG roll purchases and machine time. Each raw ticket cost is informational.',28);
note(inputs,53,'H','Carry the fitted textile schedule to a supplier for a finished carrier quote. Keep private lengths and the separate standing/seated belt fitting in the local build packet.',33);
inputs.freezePanes.freezeRows(5);

const pricebook = new Map(catalog.lines.map(r=>[r.id,r]));
const petg = pricebook.get('petg-roll');
const rows = colors.map((color,i)=>({
  id:color, type:'Filament', item:'Prusament PETG · '+colorVariants[i], scope:color,
  qty:1, unit:'whole 1 kg roll', low:petg.low, budget:petg.budget, high:petg.high,
  url:petg.urlsByColor[color], note:'Earlier US listing price and high-case retailer allowance. Whole rolls rounded per color.',
}));
function row(id, type, scope, qty, note) {
  const item=pricebook.get(id);
  return { ...item, type, scope, qty, item:item.name, note:note || item.evidence };
}
rows.push(
  row('shirt','Wearable','Wearer',1,'Pull-on soft shell base layer. Official listing snapshot. Fit soft garment before ordering armor.'),
  row('leggings','Wearable','Wearer',1,'Functional fly baseline. Confirm physical seated access before choosing size.'),
  row('trainers','Wearable','Wearer',1,'Mesh lace-up trainer example. Choose the actual stable sole, closure materials and fit.'),
  row('tpu-footwear-roll','Wearable','Wearer',0,'Optional TPU 95A printed footwear trial. Uses the existing trainer pair once and adds no second trainer; TPU roll is a separate optional purchase.'),
  row('tpu-footwear-energy','Wearable','Wearer',0,'Optional TPU shoe-pair and latch-coupon electricity; enable together with the TPU footwear roll.'),
  row('tpu-lasts-roll','Wearable','Workshop',0,'Optional reusable split-last pair for the selected size. One additional TPU roll when selected; not worn and not a trainer.'),
  row('tpu-lasts-energy','Wearable','Workshop',0,'Optional split-last print electricity; enable together with the split-last roll.'),
  row('gloves','Wearable','Wearer',1,'Knit glove option. Verify finger tabs, palm pod, and touch through intended costume glove.'),
  row('textile-kit','Wearable','Wearer',1,'Quote finished carrier, K4/K5 keepers, pads, red peels, stretch sleeves and hip textile. Allowance only.'),
  row('soft-hip-belt','Wearable','Wearer',1,'Quote two finished 50 mm sections per wearer. Retain both adjustment tails for standing and seated fit.'),
  row('carrier-cord','Wearable','Wearer',1,'Finished carrier, pull, and pose-control ties. Panel lacing is itemized separately.'),
  { ...row('panel-lace-2mm','Wearable','Derived',1,'Prepared 2 mm ties from panel eyelet pairs. Allowance includes supplier cutting and finished ends.'), unit:'finished tie' },
  { ...row('panel-stitch-1mm','Wearable','Derived',1,'Prepared 1 mm tie packs from registered stitches. Round total requirements once per shopping scenario.'), unit:'100-tie pack' },
  row('soft-dots','Wearable','Derived',1,'Precut cosmetic mated dots for the eligible free trims and glove tabs. Round total once after group selection.'),
  row('test-supplies','Wearable','Wearer',1,'Soft test patches and small expendable peel samples. Printed gauge material is in PETG rolls.'),
);
for (const item of lighting.parts) {
  rows.push({
    id:item.id,type:'Lighting',item:item.name,scope:'Wearer',qty:item.purchases,
    unit:item.perPurchase===2 ? 'two-pack' : 'piece',budget:item.pricePerPurchaseCents/100,
    url:item.url,light:true,
    note:item.retailerSku+' · '+item.installed+' installed per wearer. Full US price snapshot earlier on 2027-01-01; the later basket refresh was rate-limited.',
  });
}
rows.push(
  row('usb-meter','Lighting','Workshop',0,'Optional bench-only instrument; default purchased quantity zero. Borrow or use the meter you own.'),
  row('headset','Jarvis','Wearer',1,'Manufacturer price snapshot. Listed sold out at review; validate a substitute and visor clearance.'),
  row('hid-optional','Jarvis','Wearer',0,'Optional foreground PTT button. Default purchased quantity zero. Check actual availability and behavior.'),
  row('finish-kit','Finish','Wearer',1,'Optional 1K paint, abrasives, masking, prep and PPE allowance. Swatch adhesion and entire finish stack before coating.'),
  {id:'specialty-masks',type:'Finish',item:'Supplier-cut stencils and removable swap accents',scope:'Workshop',
   qty:0,unit:'quote',low:0,budget:0,high:0,url:'https://www.orafol.com/en/americas/products/oramask-810-stencil-film',
   note:'Dry stencil sample and removable accent quote. Default purchased quantity zero. Enter a supplier quote once tested.'},
);

const start = 6;
const last = start + rows.length - 1;
const markCols = ['C','D','E'];
const ticketScopes = estimates.testTickets.map(t => t.scope==='wearer' ? 'F' : 'G');
const mult = (scenario, letter) => `'Assumptions'!$${letter}$${20+scenario}`;
function coloredMass(scope, ci) {
  const noteRow = 27+ci;
  const grouped = markCols.map(letter=>`${mult(scope,letter)}*'Assumptions'!$${letter}$${noteRow}`);
  const tests = estimates.testTickets.flatMap((ticket,i) => ticket.color===colors[ci] ?
    [`${mult(scope,ticketScopes[i])}*'Assumptions'!$E$${ticketStart+i}*'Assumptions'!$G$${ticketStart+i}/1000`] : []);
  return 'SUM(' + [...grouped,...tests].join(',') + ')';
}
function machineHours(scope) {
  const regular = markCols.map(letter=>`${mult(scope,letter)}*'Assumptions'!$${letter}$34`);
  const tickets = estimates.testTickets.map((_,i)=>
    `${mult(scope,ticketScopes[i])}*'Assumptions'!$E$${ticketStart+i}*'Assumptions'!$H$${ticketStart+i}`);
  return 'SUM(' + [...regular,...tickets].join(',') + ')';
}
function qtyFor(item, scope, rownum) {
  if (item.type==='Filament') {
    return `ROUNDUP(${coloredMass(scope,colors.indexOf(item.scope))}*(1+${av('petg')})/${av('roll')},0)*$E${rownum}`;
  }
  if (item.scope==='Wearer' || item.scope==='Workshop') {
    return `${mult(scope,item.scope==='Wearer'?'F':'G')}*$E${rownum}`;
  }
  const aggregate = lacingRow => markCols.map(letter=>`${mult(scope,letter)}*'Assumptions'!$${letter}$${lacingRow}`);
  if (item.id==='panel-lace-2mm') return `SUM(${aggregate(47).join(',')})*$E${rownum}`;
  if (item.id==='panel-stitch-1mm') return `ROUNDUP(SUM(${aggregate(48).join(',')})/100,0)*$E${rownum}`;
  return `ROUNDUP(SUM(${[...aggregate(49),...aggregate(50)].join(',')})/140,0)*$E${rownum}`;
}

title(bom,'Costed bill of materials','Detailed BOM  /  Edit the highlighted quantities or prices. Rows are scaled to the four purchase cases.', 'L');
widths(bom,{A:2,B:16,C:43,D:15,E:12,F:14,G:13,H:13,I:13,J:16,K:64,L:14});
const qtyCols=['Y','Z','AA','AB'];
const scopeNames=['Both marks','43 only','46 only','Two suits'];
for (let i=12;i<28;i++) widths(bom,{[col(i)]:13});
header(bom,'B5:AB5',['Group','Item','Scope','Qty factor','Order unit','Low / unit','Budget / unit','High / unit',
                     'Price source','Basis and pre-order checks','Source status',
                     ...scopeNames.flatMap(s=>[s+' low',s+' budget',s+' high']),
                     ...scopeNames.map(s=>s+' qty')]);
bom.getRange('B5:AB5').format.rowHeight=37;
for (let i=0;i<rows.length;i++) {
  const item=rows[i];
  const r=start+i;
  bom.getRange(`B${r}:L${r}`).values=[[item.type,item.item,item.scope,item.qty,item.unit,
     item.low ?? null,item.budget,item.high ?? null,null,item.note,
     item.light ? 'US snapshot' : item.type==='Filament' ? 'US snapshot' :
       item.id==='specialty-masks' ? 'Quote needed' : item.id==='headset' ? 'Sold out at review' :
       item.sourceStatus?.includes('allowance') ? 'Allowance' : 'Price snapshot']];
  if (item.url?.startsWith('https://')) {
    formula(bom,`J${r}`,`=HYPERLINK("${item.url}","Source")`);
    bom.getRange(`J${r}`).format.font={name:'Aptos',size:10,color:colorset.source,underline:'single'};
  } else assign(bom,`J${r}`,'Allowance');
  if (item.light) {
    formula(bom,`G${r}`,`=$H${r}*${av('lightLow')}`);
    formula(bom,`I${r}`,`=$H${r}*${av('lightHigh')}`);
    bom.getRange(`H${r}`).format.fill=colorset.edit;
  } else bom.getRange(`G${r}:I${r}`).format.fill=colorset.edit;
  bom.getRange(`E${r}`).format.fill=colorset.edit;
  const noteLines=Math.ceil(item.note.length/68);
  const itemLines=Math.ceil(item.item.length/35);
  const lineHeight=Math.max(32, Math.min(76, 6+15*Math.max(noteLines,itemLines)));
  bom.getRange(`B${r}:AB${r}`).format.rowHeight=lineHeight;
  for (let j=0;j<scenarios.length;j++) {
    formula(bom,qtyCols[j]+r,'='+qtyFor(item,j,r));
    const first=12+j*3;
    bom.getRange(`${col(first)}${r}:${col(first+2)}${r}`).formulas=[['G','H','I'].map(p=>`=$${qtyCols[j]}${r}*$${p}${r}`)];
  }
}
bom.getRange(`B${start}:AB${last}`).format.wrapText=true;
bom.getRange(`B${start}:AB${last}`).format.verticalAlignment='center';
fmt(bom,`G${start}:I${last}`,USD);
fmt(bom,`M${start}:X${last}`,USD);
fmt(bom,`Y${start}:AB${last}`,'#,##0');
bom.freezePanes.freezeRows(5);
for (let i=0;i<estimates.testTickets.length;i++) {
  const row=ticketStart+i;
  const ci=colors.indexOf(estimates.testTickets[i].color);
  formula(inputs,`I${row}`,`=G${row}/1000/'Assumptions'!$C$10*'Detailed BOM'!$H$${start+ci}`);
  formula(inputs,`J${row}`,`=H${row}*${av('kw')}*${av('utility')}`);
  formula(inputs,`K${row}`,`=SUM(I${row}:J${row})`);
}

title(summary,'Mark 43 + Mark 46 · C1 build budget',
      (estimates.source.preview ? 'Budget rehearsal' : 'Verified plate snapshot') +
      '  /  USD planning ranges  /  Price sources reviewed ' + catalog.reviewDate, 'K');
widths(summary,{A:2,B:38,C:15,D:16,E:15,F:15,G:22,H:15,I:15,J:16,K:15});
header(summary,'B5:K5',['Purchase case','Base low','Base budget','Base high','Add lighting','Add Jarvis','Add 1K finish',
                       'All options low','All options budget','All options high']);
header(summary,'B14:K14',['Print schedule','PETG kg','Hours','Whole rolls','Red','Gold','Silver','Black','Clear','Energy USD']);
header(summary,'B23:E23',['With lighting + Jarvis','Low','Budget','High']);
header(summary,'G23:J23',['Painted base','Low','Budget','High']);
const lineTotals = (letter,type) =>
  `SUMIF('Detailed BOM'!$B$${start}:$B$${last},"${type}",'Detailed BOM'!$${letter}$${start}:$${letter}$${last})`;
const uplift = `(1+${av('tax')})*(1+${av('contingency')})`;
const partsReserve = `(1+${av('spare')})`;
for (let i=0;i<scenarios.length;i++) {
  const s=scenarios[i], result=6+i, print=15+i, audio=24+i;
  assign(summary,`B${result}`,s.name);
  assign(summary,`B${print}`,s.name);
  assign(summary,`B${audio}`,s.name);
  assign(summary,`G${audio}`,[ 'Both marks', 'Mark 43', 'Mark 46', 'Two suits' ][i]);
  const shipWeights=[av('shipLow'),'1',av('shipHigh')];
  for (let b=0;b<levels.length;b++) {
    const letter=col(12+i*3+b);
    const base=col(2+b);
    const equipped=col(8+b);
    formula(summary,base+result,`=(${lineTotals(letter,'Wearable')}*${partsReserve}+${lineTotals(letter,'Filament')}+${mult(i,'H')}*${shipWeights[b]})*${uplift}+K${print}`);
    const power=lineTotals(letter,'Lighting');
    const audioItems=lineTotals(letter,'Jarvis');
    const finish=lineTotals(letter,'Finish');
    const loaded=amount=>`=${amount}*${partsReserve}*${uplift}`;
    if (b===1) {
      formula(summary,'F'+result,loaded(power));
      formula(summary,'G'+result,loaded(audioItems));
      formula(summary,'H'+result,loaded(finish));
    }
    formula(summary,base+audio,`=${base}${result}+(${power}+${audioItems})*${partsReserve}*${uplift}`);
    formula(summary,equipped+result,`=${base}${audio}+${finish}*${partsReserve}*${uplift}`);
    formula(summary,col(7+b)+audio,`=${base}${result}+${finish}*${partsReserve}*${uplift}`);
  }
  formula(summary,'C'+print,'='+colors.map((_,k)=>coloredMass(i,k)).join('+'));
  formula(summary,'D'+print,'='+machineHours(i));
  for (let k=0;k<colors.length;k++) {
    formula(summary,col(5+k)+print,`=ROUNDUP(${coloredMass(i,k)}*(1+${av('petg')})/${av('roll')},0)`);
  }
  formula(summary,'E'+print,`=SUM(F${print}:J${print})`);
  formula(summary,'K'+print,`=D${print}*${av('kw')}*${av('utility')}`);
}
emphasizes(summary,'B6:K6');
emphasizes(summary,'B15:K15');
emphasizes(summary,'B24:E24');
emphasizes(summary,'G24:J24');
summary.getRange('B6:K9').format.rowHeight=23;
summary.getRange('B15:K18').format.rowHeight=22;
summary.getRange('B24:E27').format.rowHeight=22;
fmt(summary,'C6:K9',USD);
fmt(summary,'C15:C18','0.000');
fmt(summary,'D15:D18','#,##0.0');
fmt(summary,'E15:J18','0');
fmt(summary,'K15:K18',USD);
fmt(summary,'C24:E27',USD);
fmt(summary,'H24:J27',USD);
note(summary,11,'K','Base includes wearable goods, standard printed tests and printer energy. Optional TPU shoe and last rows start at quantity zero; setting them adds their roll and separate print-energy allowances to the base. The existing trainer is counted once.',42);
assign(summary,'B12','Stock lighting parts per wearer');
const firstKit = start + rows.findIndex(r=>r.light);
const lastKit = firstKit + lighting.parts.length - 1;
formula(summary,'C12',`=SUMPRODUCT('Detailed BOM'!$E$${firstKit}:$E$${lastKit},'Detailed BOM'!$H$${firstKit}:$H$${lastKit})`);
fmt(summary,'C12',USD);
summary.getRange('D12:K12').merge();
assign(summary,'D12','Six purchase lines, seven factory leads. The parts subtotal uses the last complete retailer snapshot before order allowances.');
summary.getRange('D12:K12').format.wrapText=true;
summary.getRange('B12:K12').format.rowHeight=29;
summary.getRange('B12:C12').format.font.bold=true;
summary.getRange('C12').format.horizontalAlignment='center';
note(summary,20,'K','One shared wearer buys the common base once. Standalone sets each require a common base and a hand-fit test kit. The engraving, coating and inert connector gauges are shared workshop checks.',33);
note(summary,29,'K','Light and sound remain optional. Supplier stock and fitted release, plug access, battery runtime, heat and cable flex still need checking. Fit-derived textile cut lengths remain in the local build packet.',33);
note(summary,30,'K','The price snapshot uses a rate and shipping allowance, not a checkout quote. Print hours are cumulative machine time. A finishing coupon still needs to pass on the chosen PETG.',31);
summary.freezePanes.freezeRows(5);
for (const s of [summary,bom,inputs]) {
  s.getUsedRange().format.font.name='Aptos';
  s.getUsedRange().format.verticalAlignment='center';
}
wb.recalculate();
await fs.mkdir(outputDir,{recursive:true});
await fs.mkdir(previewDir,{recursive:true});
const outputFile=path.join(outputDir,'Mark 43 and 46 Suit Budget.xlsx');
const xlsx=await SpreadsheetFile.exportXlsx(wb);
await fs.mkdir(scratch,{recursive:true});
const workbookStage = path.join(await fs.mkdtemp(path.join(scratch,'workbook-')), 'verified-budget.xlsx');
await xlsx.save(workbookStage);

const reopened=await SpreadsheetFile.importXlsx(await FileBlob.load(workbookStage));
const verify = await reopened.inspect({
  kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',
  options:{useRegex:true,maxResults:32},summary:'Saved formula error audit',
});
if (!verify.ndjson.includes('0 entries')) throw new Error('Saved workbook contains an invalid formula result: ' + verify.ndjson.slice(0,320));
const actualSummary=reopened.worksheets.getItem('Summary');
const actualBom=reopened.worksheets.getItem('Detailed BOM');
const actualInputs=reopened.worksheets.getItem('Assumptions');
const saved=actualSummary.getRange('C6:K9').values;
const print=actualSummary.getRange('C15:K18').values;
const equipped=actualSummary.getRange('C24:E27').values;
const painted=actualSummary.getRange('H24:J27').values;
const usd = (v,digits) => Number(Number(v).toFixed(digits));
const costBand = (r,startIndex=0) => Object.fromEntries(levels.map((band,i)=>[band+'Usd',usd(r[startIndex+i],2)]));
for (const [i,row] of saved.entries()) {
  if (!(Number(row[0])>0 && row[1]>=row[0] && row[2]>=row[1] && row[7]>=row[6] && row[8]>=row[7] &&
      row[7]>=row[1] && Math.abs(row[1]+row[3]+row[4]+row[5]-row[7])<0.00001 && Number(print[i][2])>0)) {
    throw new Error('Saved market bands or add-ons failed reconciliation.');
  }
}
function value(sheet,cell) {
  return Number(sheet.getRange(cell).values[0][0]);
}
function sensitivity(sheet,cell,replacement,target,expected) {
  const original=value(sheet,cell);
  const before=value(actualSummary,target);
  assign(sheet,cell,replacement(original));
  reopened.recalculate();
  const after=value(actualSummary,target);
  if (!expected(before,after)) throw new Error('Saved input does not update '+target+' as expected.');
  assign(sheet,cell,original);
  reopened.recalculate();
  if (Math.abs(value(actualSummary,target)-before)>0.00001) throw new Error('Workbook sensitivity did not restore '+target);
}
const firstLight=start+rows.findIndex(r=>r.light);
sensitivity(actualBom,`H${firstLight}`,n=>n+1,'F6',(before,after)=>after>before);
sensitivity(actualBom,`H${firstLight}`,n=>n+1,'D6',(before,after)=>before===after);
sensitivity(actualInputs,'C12',n=>n*2,'K15',(before,after)=>Math.abs(after-2*before)<0.00001);
sensitivity(actualInputs,'E40',()=>0,'C18',(before,after)=>before-after>0.001);
sensitivity(actualInputs,'C20',n=>n+1,'D6',(before,after)=>after>before);
const firstWearable=start+rows.findIndex(r=>r.id==='shirt');
sensitivity(actualBom,`E${firstWearable}`,n=>n+1,'D6',(before,after)=>
  Math.abs(after-before-pricebook.get('shirt').budget*(1+a.nonFilamentSpareRate)*(1+a.salesTaxRate)*(1+a.contingencyRate))<.01);
if (Math.abs(value(actualSummary,'C12')-srcLight/100)>.001) throw new Error('Saved six-line lighting subtotal changed.');

const results = {};
for (const [i,s] of scenarios.entries()) {
  const p=print[i], b=saved[i];
  results[s.key]={
    printColor:costBand(b), equippedPrintColor:costBand(equipped[i]), paintedBase:costBand(painted[i]), fullyFinished:costBand(b,6),
    optionalBudgetUsd:{lighting:usd(b[3],2),jarvis:usd(b[4],2),finish:usd(b[5],2)},
    filamentKg:usd(p[0],5), printHours:usd(p[1],5), petgRolls:Number(p[2]),
    rollsByColor:Object.fromEntries(colors.map((color,k)=>[color,Number(p[k+3])])),
    printedEnergyUsd:usd(p[8],2), wearerCopies:s.wearers,
  };
}
estimates.scenarios=results;
estimates.assumptions={
  ...a, spareAllowanceRate:a.petgWasteRate, printerAverageDrawKw:a.printAverageKw,
  colorFilamentUsdPerRoll:Object.fromEntries(levels.map(band=>[band,Object.fromEntries(colors.map(c=>[c,petg[band]]))])),
};
estimates.budgetMethod={
  printColorOnly:'Wearables, rolled PETG, shared or wearer-scoped test stock, electricity and estimated order charges.',
  equippedPrintColor:'Print-color baseline plus lighting and Jarvis add-ons.',
  paintedBase:'Print-color baseline plus the optional single-component finishing supplies.',
  fullyFinished:'Equipped print-color plus optional single-component finishing supplies.',
  nonFilamentSpareAllowanceRate:a.nonFilamentSpareRate, salesTaxRate:a.salesTaxRate, contingencyRate:a.contingencyRate,
  sourceDetailExcluded:true,
};
await fs.writeFile(estimatesFile,JSON.stringify(estimates,null,2)+'\n','utf8');
const lines=[
  '# C1 budget readback','',
  (estimates.source.preview ? 'Preview using the current aggregate rehearsal.' : 'Verified aggregate plate snapshot.'),
  '', '| Case | Wearable base | With light/audio | Painted base | All options | PETG kg | Print hours | Rolls |',
  '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
];
const money=n=>'$'+Math.round(n).toLocaleString('en-US');
for (const scenario of scenarios) {
  const s=results[scenario.key];
  lines.push(`| ${scenario.name} | ${money(s.printColor.budgetUsd)} | ${money(s.equippedPrintColor.budgetUsd)} | ${money(s.paintedBase.budgetUsd)} | ${money(s.fullyFinished.budgetUsd)} | ${s.filamentKg.toFixed(3)} | ${s.printHours.toFixed(1)} | ${s.petgRolls} |`);
}
await fs.writeFile(path.join(previewDir,'Readback.md'),lines.join('\n')+'\n','utf8');
for (const [sheetName,range,name,scale] of [
  ['Summary','B2:K30','summary.png',1],
  ['Detailed BOM',`B2:L${Math.min(21,last)}`,'bom-top.png',0.87],
  ['Detailed BOM',`B22:L${last}`,'bom-bottom.png',0.87],
  ['Assumptions','B2:L53','assumptions.png',0.83],
]) {
  const render=await reopened.render({sheetName,range,scale,format:'png'});
  await fs.writeFile(path.join(previewDir,name),new Uint8Array(await render.arrayBuffer()));
}
await fs.copyFile(workbookStage,outputFile);
console.log(JSON.stringify({outputFile,scenarios:results,formulaErrors:0,editableChecksPassed:6},null,2));
