// Import only the known form cells. No macros or external data connections are run.
import fs from "node:fs/promises";
import path from "node:path";
import vm from "node:vm";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const source = process.argv[2];
if (!source) throw new Error("Pass the completed XLSX or XLSM path.");
const html = await fs.readFile("fit/measurements.html", "utf8");
const sections = vm.runInNewContext(
  html.slice(html.indexOf("const sheets ="), html.indexOf("const get = id")) + "sheets",
  {},
  { timeout: 500 }
);
const names = ["01 First fitting", "02 Helmet", "03 Torso", "04 Arms", "05 Hands", "06 Legs", "07 Boots"];
const book = await SpreadsheetFile.importXlsx(await FileBlob.load(source));
const data = { format: "mark46-fit-v1", unit: "mm", measurements: {}, notes: {} };
const index = {};
for (const [i, section] of sections.entries()) {
  const sheet = book.worksheets.getItem(names[i]);
  const mixed = section.rows.some(row => row[3]) && section.rows.some(row => !row[3]);
  const cell = addr => sheet.getRange(addr).values[0][0];
  for (const [j, [key, label, , pair]] of section.rows.entries()) {
    const row = j + 8;
    if (cell("B" + row) !== label) throw new Error(`Unexpected label at ${sheet.name} B${row}`);
    const columns = pair ? (mixed ? ["E", "F"] : ["D", "E"]) : ["D"];
    for (const [side, col] of columns.entries()) {
      const address = col + row;
      const id = key + (pair ? ["_left", "_right"][side] : "");
      const value = cell(address);
      index[id] = { sheet: names[i], address, label };
      if (value == null || value === "") continue;
      if (!Number.isFinite(value) || value <= 0 || sheet.getRange(address).formulas[0][0]) {
        throw new Error(`Check the input in ${sheet.name} ${address}`);
      }
      data.measurements[id] = value;
    }
  }
  const note = cell("C" + (9 + section.rows.length));
  if (note) data.notes[section.id + "_notes"] = String(note);
}
const count = Object.keys(data.measurements).length;
if (!count || Object.keys(index).length !== 134) throw new Error("Check the fitting template and content");
await fs.mkdir("private", {recursive: true});
for (const [name, content] of [["mark46-fit", data], ["cell-map", index]]) {
  const file = path.join("private", name + ".json");
  const encoded = JSON.stringify(content, null, 2) + "\n";
  try {
    await fs.writeFile(file, encoded, {flag: "wx"});
  } catch (error) {
    if (error.code !== "EEXIST" || (await fs.readFile(file, "utf8")) !== encoded) throw error;
  }
}
console.log(count, "entries read without rounding. Missing fields:", Object.keys(index).filter(k => !(k in data.measurements)));
