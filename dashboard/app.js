const repo = "https://github.com/AdamNolle/Iron-Man-Suit";
const cadNames = {
  fusion: "Autodesk Fusion",
  openscad: "OpenSCAD",
  blender: "Blender",
  prusa: "PrusaSlicer",
  kicad: "KiCad",
};
const mcpNames = {
  mark46: "Suit workbench",
  cua_repl: "Computer Use",
  node_repl: "Node REPL",
  headroom: "Headroom",
  kinectic: "Kinectic",
  codex_app: "Codex app tools",
};
const statusNames = {
  running: "Checking",
  fitting: "Paper trial",
  bench: "Bench trial",
  model: "Modeled",
  waiting: "Awaiting input",
  ready: "Ready",
  planned: "Planned",
  verified: "Verified",
  connected: "Connected",
  installed: "Installed",
  failed: "Check failed",
  missing: "Missing",
  unchecked: "Pending check",
  limited: "Partial check",
  disabled: "Disabled",
};
const local = ["127.0.0.1", "localhost"].includes(location.hostname) && ["/","/index.html"].includes(location.pathname);
const get = (id) => document.getElementById(id);
const search = get("search");
const category = get("category");
const refresh = get("refresh");
const dayFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeZone: "UTC",
});
const timeFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});
let project;
let files = [];
let localPaths = new Set();

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function row({ name, state, detail, version }) {
  const item = el("li", "row");
  const copy = el("div");
  copy.append(el("div", "row-title", version ? `${name} ${version}` : name));
  if (detail) copy.append(el("p", "row-detail", detail));
  const badge = el("span", "row-status", statusNames[state] ?? state);
  badge.dataset.state = state;
  item.append(copy, badge);
  return item;
}

function fileURL(file) {
  const path = file.path.split("/").map(encodeURIComponent).join("/");
  return localPaths.has(file.path) ? `/project-file/${path}` : `${repo}/blob/main/${path}`;
}

function fileRow(file) {
  const li = el("li");
  const link = el("a");
  link.href = fileURL(file);
  const copy = el("div");
  copy.append(
    el("div", "row-title", file.name),
    el("div", "row-detail", `${file.category} · ${file.format}`),
  );
  const arrow = el("span", "", "↗");
  arrow.setAttribute("aria-hidden", "true");
  link.append(copy, arrow);
  li.append(link);
  return li;
}

function renderFiles() {
  const query = search.value.trim().toLowerCase();
  const matching = files.filter(
    (file) =>
      (!category.value || category.value === file.category) &&
      `${file.name} ${file.format} ${file.path}`.toLowerCase().includes(query),
  );
  const count = matching.length;
  get("file-count").textContent = `${count} ${count === 1 ? "file" : "files"}`;
  get("file-list").replaceChildren(
    ...(count
      ? matching.map(fileRow)
      : [el("li", "notice", "No files match.")]),
  );
}

function updateFiles(paths) {
  localPaths = new Set(paths);
  const labels = {
    cad: "CAD",
    electronics: "Electronics",
    firmware: "Firmware",
    prints: "Printing",
    fit: "Fitting",
    output: "Output",
    outputs: "Output",
    tools: "Workshop tools",
    docs: "Guides",
    costs: "Budget",
    jarvis: "Jarvis",
  };
  const known = new Set(project.files.map(({ path }) => path));
  const additional = paths
    .filter((path) => !known.has(path))
    .map((path) => {
      const [root] = path.split("/");
      const name = path.split("/").at(-1);
      return {
        name,
        path,
        category: labels[root],
        format: name.includes(".")
          ? name.split(".").at(-1).toUpperCase()
          : "File",
      };
    });
  for (const [id,key] of [["shop-manual","manual"],["cost-file","budget"]]) {
    const target = project.files.find(f => f.key === key);
    if (target) {
      const link = get(id);
      link.href = fileURL(target);
      link.target = "_blank";
      link.rel = "noopener";
    }
  }
  files = [...project.files, ...additional];
  const selected = category.value;
  const categories = [...new Set(files.map((file) => file.category))].sort();
  category.replaceChildren(
    new Option("All files", ""),
    ...categories.map((name) => new Option(name, name)),
  );
  category.value = categories.includes(selected) ? selected : "";
  renderFiles();
}

function renderReport(type, report, names) {
  get(`${type}-date`).textContent = report.checkedAt
    ? `Checked ${timeFormat.format(new Date(report.checkedAt))}`
    : "No recorded check";
  get(`${type}-list`).replaceChildren(
    ...report.rows.map((entry) =>
      row({ ...entry, name: names[entry.id] ?? entry.id }),
    ),
  );
}

async function loadLocal() {
  refresh.disabled = true;
  try {
    const response = await fetch("/api/workbench", { cache: "no-store" });
    if (!response.ok) throw new Error("Local report unavailable");
    const report = await response.json();
    renderReport("cad", report.cad ?? project.cad, cadNames);
    renderReport("mcp", report.mcp ?? project.mcp, mcpNames);
    updateFiles(report.files);
    get("report-mode").textContent =
      report.cad || report.mcp
        ? "Local results from the latest checks on this workstation."
        : "Run the workstation checks to populate the local report.";
  } catch {
    get("report-mode").textContent =
      "Local report unavailable. Showing the published snapshot.";
    renderReport("cad", project.cad, cadNames);
    renderReport("mcp", project.mcp, mcpNames);
    updateFiles([]);
  } finally {
    refresh.disabled = false;
  }
}

function setupCost() {
  const prices = project.scenarios;
  if (!prices) return;
  const money = new Intl.NumberFormat("en-US", {style:"currency",currency:"USD",maximumFractionDigits:0});
  const scenario = get("scenario");
  const why = {
    sharedBaseBothPanels: "One wearable suit with a shared base and both sets of interchangeable panels.",
    mark43Alone: "One shared base and the Mark 43 panels. The second set of panels is excluded.",
    mark46Alone: "One shared base and the Mark 46 panels. The second set of panels is excluded.",
    twoCompleteSets: "Two wearable suits with separate bases and electronics. Fit the second wearer independently."
  };
  const show = () => {
    const row = prices[scenario.value];
    const painted = get("with-paint").checked;
    const q = painted ? row.fullyFinished : row.printColor;
    get("price").textContent = money.format(q.budgetUsd);
    get("range").textContent = money.format(q.lowUsd)+" – "+money.format(q.highUsd)+" USD";
    get("price-basis").textContent = why[scenario.value];
    get("stock-needed").textContent = row.filamentKg.toFixed(2)+" kg of PETG · "+Math.round(row.printHours).toLocaleString("en-US")+" estimated printer hours including two sample plates.";
    const split = Object.entries(row.rollsByColor).map(([key,n])=>n+" "+key.toLowerCase()).join(", ");
    get("roll-counts").textContent = row.petgRolls+" one-kg rolls with spares · "+split+".";
    get("cost-method").textContent = (painted?"Includes surface preparation and paint. ":"Uses the filament colors. ")+"Includes soft goods, electronics, spares, shipping, tax and contingency. Labor, printer and major tools are excluded.";
  };
  scenario.addEventListener("change",show);
  get("with-paint").addEventListener("change",show);
  get("price-grid").hidden = false;
  show();
}

// An untouched, open workshop may follow a newly released model. Leave an
// interactive session alone, especially notes, tracking edits and inspections.
let touched=false;
if(local) for(const event of ["pointerdown","keydown","input","wheel","touchstart","drop"]){
  window.addEventListener(event,()=>{touched=true;},{capture:true,once:true,passive:true});
}
let displayedTime;
function refreshLog(data) {
  if (displayedTime === data.updated) return;
  const revised=local && displayedTime && data.previewRevision && data.previewRevision!==project.previewRevision;
  if(revised && !touched && !location.hash && !document.hidden){
    location.reload();
    return;
  }
  get("updated").textContent =
    `Updated ${timeFormat.format(new Date(data.updated))}`;
  get("next-title").textContent = data.next.title;
  get("next-detail").textContent = data.next.detail;
  get("workstreams").replaceChildren(...data.workstreams.map(row));
  get("activity").replaceChildren(
    ...data.activity.map(({ date, name }) => {
      const item = el("li", "row");
      const when = el("time", "", date.includes("T") ? timeFormat.format(new Date(date)) : dayFormat.format(new Date(date)));
      when.dateTime = date;
      item.append(el("span", "row-title", name), when);
      return item;
    }),
  );
  const when = new Date(data.updated);
  get("build-now").hidden = !data.news;
  get("build-topic").textContent = (revised?"Reload for the latest models. ":"")+(data.news || "");
  get("build-clock").dateTime = data.updated;
  get("build-clock").textContent = timeFormat.format(when);
  displayedTime = data.updated;
}
async function refreshLogIfVisible() {
  if (document.hidden) return;
  try {
    const response = await fetch("project.json", {cache:"no-store"});
    if (response.ok) refreshLog(await response.json());
  } catch { /* Keep the last timestamped log visible if the workstation is offline. */ }
}

async function start() {
  const response = await fetch("project.json", { cache: "no-cache" });
  if (!response.ok) throw new Error("Project file unavailable");
  project = await response.json();
  setupCost();
  refreshLog(project);
  if (local) {
    window.setInterval(refreshLogIfVisible, 20000);
    document.addEventListener("visibilitychange", refreshLogIfVisible);
  }
  search.addEventListener("input", renderFiles);
  category.addEventListener("change", renderFiles);
  if (local) {
    refresh.hidden = false;
    refresh.addEventListener("click", loadLocal);
    await loadLocal();
  } else {
    get("report-mode").textContent =
      "Published snapshot. Live checks are available on the workstation.";
    renderReport("cad", project.cad, cadNames);
    renderReport("mcp", project.mcp, mcpNames);
    updateFiles([]);
  }
}

start().catch(() => {
  get("load-error").hidden = false;
  get("load-error").textContent =
    "Project data could not load. Reload the dashboard to try again.";
  get("report-mode").textContent = "Report unavailable.";
});
