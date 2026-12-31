import fs from "node:fs/promises";
import vm from "node:vm";
import assert from "node:assert/strict";
import { Workbook, SpreadsheetFile, FileBlob } from "@oai/artifact-tool";
const dir = "build/workbook";
await fs.mkdir(dir, { recursive: true });
const html = await fs.readFile("fit/measurements.html", "utf8");
const sheets = vm.runInNewContext(
  html.slice(html.indexOf("const sheets ="), html.indexOf("const get = id")) +
    "sheets",
  {},
  { timeout: 500 },
);
const wb = Workbook.create({ defaultFont: "Helvetica Neue" });
const folder = dir;
const file = folder + "/Mark 46 Suit Measurements.xlsx";
const names = [
  "First fitting",
  "Helmet",
  "Torso",
  "Arms",
  "Hands",
  "Legs",
  "Boots",
];
const plans = [];
for (const [i, s] of sheets.entries()) {
  const name = "0" + (i + 1) + " " + names[i];
  const sh = wb.worksheets.add(name);
  sh.showGridLines = false;
  sh.printLayout = {
    ...sh.printLayout,
    orientation: "landscape",
    fitToPage: true,
    fitToWidth: 1,
    fitToHeight: 1,
  };
  const r = (a) => sh.getRange(a);
  const put = (a, t) => (r(a).values = [[t]]);
  const height = (j, h) => (r("B" + j).format.rowHeight = h);
  const font = (a, color, bold = false, size = 10) =>
    (r(a).format.font = { name: "Helvetica Neue", size, color, bold });
  const mix = s.rows.some((v) => v[3]) && s.rows.some((v) => !v[3]);
  const both = s.rows.every((v) => v[3]);
  const end = mix ? "F" : both ? "E" : "D";
  const last = s.rows.length + 7;
  const total = last + 2;
  const all = "B2:" + end + total;
  font(all, "#292D33");
  r(all).format.verticalAlignment = "center";
  r("A1").format.columnWidth = 2;
  r("B1").format.columnWidth = 34;
  r("C1").format.columnWidth = 73;
  r("D1:" + end + "1").format.columnWidth = 14;
  height(1, 8);
  height(2, 28);
  height(3, 19);
  height(4, 5);
  height(5, 76);
  height(6, 8);
  height(7, 24);
  put("B2", "Mark 46 suit measurements");
  font("B2", "#84291E", true, 14);
  r("B2:" + end + "2").format.borders = {
    bottom: { style: "thin", color: "#C99474" },
  };
  put("B3", name);
  font("B3", "#84291E", true);
  put(
    "C3",
    i
      ? "Enter millimeters. Use your own left and right. Leave uncertain values blank."
      : "Start here, then work through the next six tabs. Enter numbers in millimeters.",
  );
  font("C3", "#46505B");
  put("B5", i ? s.name : "Before you start");
  font("B5", "#84291E", true);
  put(
    "C5",
    s.intro
      .replace(
        "Leave padding and movement room for CAD.",
        "Do not add space for padding.",
      )
      .replaceAll("the wearer’s own", "your own")
      .replaceAll("sheet 01", "tab 01")
      .replaceAll("sheet 06", "tab 06"),
  );
  r("C5").format.wrapText = true;
  const hdr = "B7:" + end + "7";
  r(hdr).values = [
    [
      "Measurement",
      "How to measure",
      ...(!both ? ["Value (mm)"] : []),
      ...(both || mix ? ["Left (mm)", "Right (mm)"] : []),
    ],
  ];
  r(hdr).format.fill = "#7D2A21";
  font(hdr, "#FFFFFF", true);
  r(hdr).format.horizontalAlignment = "center";
  r(hdr).format.borders = {
    insideVertical: { style: "thin", color: "#FFFFFF" },
  };
  const addresses = [];
  for (const [j, [key, label, desc, pair]] of s.rows.entries()) {
    const n = 8 + j;
    const row = "B" + n + ":" + end + n;
    r(row).format.fill = j % 2 ? "#F6F5F1" : "#FFFFFF";
    r(row).format.borders = { bottom: { style: "thin", color: "#DFDFDC" } };
    put("B" + n, label);
    put(
      "C" + n,
      desc
        .replace("sheet 06", "tab 06")
        .replace("sheet 01", "tab 01")
        .replace("Use the wearer’s own left and right throughout.", ""),
    );
    r("B" + n + ":C" + n).format.wrapText = true;
    font("B" + n, "#242C33", true);
    height(n, desc.length > 128 ? 58 : desc.length > 65 ? 44 : 35);
    const cols = pair ? (mix ? ["E", "F"] : ["D", "E"]) : ["D"];
    if (mix) r("D" + n + ":F" + n).format.fill = "#EBEDEF";
    for (const col of cols) {
      const a = col + n;
      addresses.push(a);
      r(a).format.fill = j % 2 ? "#FFE9AD" : "#FFF1C9";
      font(a, "#164B7B", true);
      r(a).setNumberFormat("0.0");
      r(a).format.horizontalAlignment = "right";
      r(a).dataValidation = {
        rule: { type: "decimal", operator: "greaterThan", formula1: 0 },
        ignoreBlanks: true,
        errorAlert: {
          title: "Check the measurement",
          message:
            "Enter a positive number in millimeters or leave the cell blank.",
          show: true,
          style: "stop",
        },
      };
    }
    if (pair)
      r(end + n).format.borders = {
        left: { style: "thin", color: "#D8BD77" },
        bottom: { style: "thin", color: "#DFDFDC" },
      };
  }
  height(last + 1, 9);
  height(total, 62);
  put("B" + total, "Notes (optional)\n" + s.notes);
  r("B" + total + ":C" + total).format.wrapText = true;
  r("C" + total).format.fill = "#FFF1C9";
  font("C" + total, "#164B7B");
  for (const n of [5, 7, total]) {
    put("A" + n, "x");
    font("A" + n, "#CDCDCD");
  }
  const count = "D3";
  const ranges = [];
  for (const col of ["D", "E", "F"]) {
    let from = 0;
    for (let k = 8; k <= last + 1; k++) {
      if (addresses.includes(col + k)) {
        if (!from) from = k;
      } else if (from) {
        ranges.push(col + from + ":" + col + (k - 1));
        from = 0;
      }
    }
  }
  r(count).formulas = [
    ["=" + ranges.map((x) => "COUNTIF(" + x + ',">0")').join("+")],
  ];
  r(count).setNumberFormat('0" of ' + addresses.length + '"');
  font(count, "#7D2A21", true);
  r(count).format.horizontalAlignment = "right";
  plans.push({ name, total, addresses, end });
}
wb.recalculate();
await (await SpreadsheetFile.exportXlsx(wb)).save(file);
const check = await SpreadsheetFile.importXlsx(await FileBlob.load(file));
assert.equal(plans.flatMap((x) => x.addresses).length, 134);
for (const [i, plan] of plans.entries()) {
  const { name, total, addresses, end } = plan;
  const sh = check.worksheets.getItemAt(i);
  assert.equal(sh.name, name);
  for (const [j, row] of sheets[i].rows.entries())
    assert.equal(sh.getRange("B" + (8 + j)).values[0][0], row[1]);
  for (const addr of addresses)
    assert.ok(sh.getRange(addr).values[0][0] == null);
  assert.equal(sh.getRange("D3").values[0][0], 0);
  const view = await check.render({
    sheetName: name,
    range: "A1:" + end + total,
    scale: 1,
    format: "png",
  });
  await fs.writeFile(
    dir + "/sheet" + i + ".png",
    new Uint8Array(await view.arrayBuffer()),
  );
  console.log(name, addresses.length, sh.getRange("D3").formulas[0][0]);
}
for (const { name, addresses } of plans) {
  const sh = check.worksheets.getItem(name);
  for (const addr of addresses) sh.getRange(addr).values = [[102.5]];
  sh.getRange(addresses[0]).values = [[0]];
}
check.recalculate();
for (const { name, addresses } of plans)
  assert.equal(
    check.worksheets.getItem(name).getRange("D3").values[0][0],
    addresses.length - 1,
  );
console.log("Verified");
