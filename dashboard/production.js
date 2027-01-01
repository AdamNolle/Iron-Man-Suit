// Scope totals count a shared plate once. A single-piece estimate includes its own brim.
const $ = id => document.getElementById(id);
const make = (tag, text, style) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (style) node.className = style;
  return node;
};
const format = value => Number(value).toLocaleString(undefined, {maximumFractionDigits:1});
const add = (items, key) => items.reduce((total, item) => total + (item[key] ?? 0), 0);
const link = (file, label, style) => {
  const node = make("a", label, style);
  node.href = file;
  return node;
};
export function printChecks(p) {
  const flags = [];
  const paths = p.paths;
  if (p.printSize?.[2] >= 150) flags.push("Tall print. Check stability over the entire travel.");
  if (paths?.firstObjectLayer > .21) {
    flags.push("The model starts on support. Inspect the first support layers.");
  } else if (paths && paths.baseModel[2] < 40) {
    flags.push("Small direct bed contact. Inspect the brim and support bases.");
  }
  if (paths?.interface?.nearFace) flags.push("Possible support marks on a visible face. Check the interface preview.");
  if (paths?.supportFraction > .4) flags.push("Support-heavy part. Check access from behind before slicing.");
  if (p.warnings || p.plate?.warnings?.length) flags.push("PrusaSlicer reported a warning. Review the project.");
  return flags;
}

export function setupPrinting(model, actions) {
  const {mark, select, getState, getFinish, shortTime} = actions;
  const rack = $("plate-rack");
  const drawer = $("plate-drawer");
  const visible = model.parts.filter(p => p.printable);
  const batches = new Map();
  for (const p of visible) {
    if (!p.plate) continue;
    if (!batches.has(p.plate.id)) batches.set(p.plate.id, {...p.plate, parts:[]});
    batches.get(p.plate.id).parts.push(p);
  }
  const complete = p => getState(p.id) !== "pending";
  let queued = [];
  const tools = $("print-actions");
  tools.append(link("/project-file/cad/finish/fit-calibration-kit.3mf","Fit samples ↓"),
    link("/project-file/cad/finish/finish-test-kit.3mf","Paint samples ↓"));
  for (const [path, title] of [["Print-plan.pdf","Print book ↗"],["Plates.zip","All plates ↓"]]) {
    if (model.assets.includes(path)) tools.append(link("/workshop/"+path,title));
  }
  const renderRack = () => {
    if (!drawer.open) return;
    const query = $("find-plate").value.trim().toLowerCase().split(/\s+/);
    const unfinished = $("unfinished").checked;
    const list = queued.filter(q => {
      const haystack = [q.id,q.region,q.mark,...q.parts.map(p=>p.id+" "+p.name+" "+p.side+" "+p.finish)].join(" ").toLowerCase();
      return (!unfinished || !q.parts.every(complete)) && query.every(word=>haystack.includes(word));
    });
    $("plate-count").textContent = list.length+" of "+queued.length+" plates";
    const rows = list.map(q => {
      const row = make("li");
      const thumb = make("img");
      thumb.loading = "lazy";
      thumb.alt = "";
      thumb.width = 90;
      thumb.height = 76;
      thumb.src = "/workshop/"+q.preview;
      const group = make("div");
      const done = q.parts.filter(complete).length;
      const title = make("span", q.id+"  ·  "+done+"/"+q.parts.length+" made");
      group.append(title);
      const pieces = make("div",null,"plate-parts");
      for (const p of q.parts) {
        const pick = make("button",p.id);
        pick.title = p.name;
        pick.setAttribute("aria-label","Inspect "+p.id+" "+p.name);
        pick.classList.toggle("made",complete(p));
        pick.onclick = () => {
          select(p.id);
          $("assembly").scrollIntoView({block:"start"});
          $("part-details").focus({preventScroll:true});
        };
        pieces.append(pick);
      }
      group.append(pieces);
      const cost = make("div",shortTime(q.estimatedSeconds)+" · "+format(q.filamentGrams)+" g","plate-time");
      const project = link("/workshop/"+q.file,"3MF ↓","plate-get");
      project.setAttribute("aria-label","Download "+q.id+" as a 3MF project");
      row.append(thumb,group,cost,project);
      return row;
    });
    if (!rows.length) rows.push(make("li","No matches. Clear the search or change the scope.","empty"));
    rack.replaceChildren(...rows);
  };
  const update = () => {
    const current = mark();
    const scope = $("scope");
    scope.options[0].textContent = "Mark "+current;
    scope.options[3].textContent = "Mark "+current+" extras";
    const parts = visible.filter(p => ({
      current:p.mark==="Common" || p.mark===current, both:true, common:p.mark==="Common", skin:p.mark===current
    })[scope.value]);
    const ids = new Set(parts.map(p=>p.plate?.id));
    queued = [...batches.values()].filter(q=>ids.has(q.id)).sort((a,b)=>a.id.localeCompare(b.id));
    const grouped = parts.length > 0 && parts.every(p => p.plate?.status==="verified");
    const measured = parts.filter(p => p.seconds != null);
    const weight = grouped ? add(queued,"filamentGrams") : add(measured,"grams");
    const duration = grouped ? add(queued,"estimatedSeconds") : add(measured,"seconds");
    const data = [["Pieces",parts.length],["Plates",grouped?queued.length:"—"],
      ["PETG",weight?(weight/1000).toFixed(2)+" kg":"—"],["Print time",duration?format(Math.round(duration/3600))+" h":"—"]];
    $("production-stats").replaceChildren(...data.map(([label,value])=>{
      const node = make("div");
      node.append(make("dt",label),make("dd",value));
      return node;
    }));
    $("plan-method").textContent = (grouped ?
      "Saved 3MF projects, including brims and supports. " :
      "Individual slices available for "+measured.length+" of "+parts.length+" pieces. ") +
      "Allow extra time and material for tests, reprints, changeovers and finishing.";
    const review = model.qa;
    const checked = review?.status==="no sampled interference";
    $("sim-check").textContent = checked ?
      format(review.sampled)+" motion samples across both suits, plus "+format(review.entry)+" entry positions. Test the real range of motion with a spotter." :
      "Review clearance and movement on a mock-up with a spotter.";
    const finished = parts.filter(p => getFinish(p.id)==="cured").length;
    const bare = parts.filter(p => getFinish(p.id)==="skip").length;
    $("finish-progress").textContent = parts.filter(complete).length+" of "+parts.length+" made  ·  "+finished+" cured  ·  "+bare+" left bare";
    drawer.hidden = !queued.length;
    renderRack();
  };
  drawer.addEventListener("toggle",renderRack);
  $("scope").onchange = update;
  $("find-plate").oninput = $("unfinished").onchange = () => {renderRack();rack.scrollTop=0;};
  $("printing").hidden = $("print-nav").hidden = false;
  return {update, batch:id=>batches.get(id)};
}

export function projectDetail(panel, plate, piece, actions) {
  const {shortTime, go} = actions;
  const img = make("img",null,"plate-preview");
  img.src = "/workshop/"+plate.preview;
  img.alt = "Build plate layout for "+plate.id;
  const title = make("h3",plate.id);
  const summary = make("p",shortTime(plate.estimatedSeconds)+" · "+format(plate.filamentGrams)+" g for the whole plate.");
  const related = make("div",null,"mates");
  for (const p of plate.parts) {
    const button = make("button",p.id+" · "+p.name);
    button.disabled = p.id === piece.id;
    button.onclick = ()=>go(p.id);
    related.append(button);
  }
  panel.append(img,title,summary,related,link("/workshop/"+plate.file,"Download 3MF ↓","button primary"));
  panel.append(make("p","Open as a project in PrusaSlicer. Verify MK3S+, nozzle, material, supports and the first layer. Slice locally after previewing every object."));
  for(const flag of printChecks(piece))panel.append(make("p",flag,"flag"));
}
