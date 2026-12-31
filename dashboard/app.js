const repo = "https://github.com/AdamNolle/Iron-Man-Suit";
const cadNames = {
  fusion: "Autodesk Fusion",
  openscad: "OpenSCAD",
  blender: "Blender",
  prusa: "PrusaSlicer",
  kicad: "KiCad",
};
const mcpNames = {
  mark46: "Mark 46",
  cua_repl: "Computer Use",
  node_repl: "Node REPL",
  headroom: "Headroom",
  kinectic: "Kinectic",
  codex_app: "Codex app tools",
};
const statusNames = {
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
const local = ["127.0.0.1", "localhost"].includes(location.hostname);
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

function fileRow(file) {
  const li = el("li");
  const link = el("a");
  const path = file.path.split("/").map(encodeURIComponent).join("/");
  link.href = localPaths.has(file.path)
    ? `/project-file/${path}`
    : `${repo}/blob/main/${path}`;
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

async function start() {
  const response = await fetch("project.json", { cache: "no-cache" });
  if (!response.ok) throw new Error("Project file unavailable");
  project = await response.json();
  get("updated").textContent =
    `Updated ${dayFormat.format(new Date(project.updated))}`;
  get("next-title").textContent = project.next.title;
  get("next-detail").textContent = project.next.detail;
  get("workstreams").replaceChildren(...project.workstreams.map(row));
  get("activity").replaceChildren(
    ...project.activity.map(({ date, name }) => {
      const item = el("li", "row");
      const when = el("time", "", dayFormat.format(new Date(date)));
      when.dateTime = date;
      item.append(el("span", "row-title", name), when);
      return item;
    }),
  );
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
