import { setupPhotography,closeups } from "./photography.js";
import { loadScene } from "./scene.js";
import { setupPrinting, projectDetail, printChecks } from "./production.js";

const $ = id => document.getElementById(id);
const local = ["localhost","127.0.0.1"].includes(location.hostname) && ["/","/index.html"].includes(location.pathname);
const el = (tag, text, style) => {
  const e=document.createElement(tag);
  if(text!==undefined)e.textContent=text;
  if(style)e.className=style;
  return e;
};
const sides={left:"Left",right:"Right","":"Center"};
const regions=["Helmet","Chest","Reactor","Back","Entry","Shoulders","Upper arms","Elbows","Forearms","Hands","Abdomen","Power","Pelvis","Thighs","Knees","Shins","Boots"];
const stateLabels={pending:"To make",made:"Made / sourced",checked:"Fit checked",installed:"Installed"};
const finishLabels={raw:"Unfinished",smoothed:"Smoothed",primed:"Primed",color:"Color applied",cured:"Cured",skip:"Leave bare"};
const books=[
  ["Paper fitting",{"Fit-check.pdf":"Full-size gauges","Fit-sources.pdf":"Fit sources & allowances","Sections.pdf":"Body sections","Patterns.pdf":"Paper patterns","Patterns.zip":"SVG patterns","Reach.pdf":"Release reach","Visor.pdf":"Visor grip","Helmet-entry.pdf":"Helmet removal","Hand-controls.pdf":"Gloved controls","Shoes.pdf":"Trainer checks","Footwear/Footwear-fit.pdf":"Printed shoe gauges","Belt.pdf":"Belt removal","Coverage.pdf":"Layer coverage"}],
  ["Assembly",{"Atlas.pdf":"Assembly atlas","Stitches.pdf":"Lacing diagrams","Mounting.pdf":"Attachment maps","Weighing.pdf":"Weight & balance","Carrier.pdf":"Straps & releases","Harness.pdf":"Wiring lengths","Chest-cutoff.pdf":"Power cutoff","Light-and-trim.pdf":"Lamp & reflectors","Finish.pdf":"Finish map","Labels.pdf":"Bin labels"}],
  ["Fabrication",{"catalog.csv":"Cut & print list","Carrier.csv":"Textile list","Clearances.csv":"Moving gaps","Mounting.csv":"Pad worksheet","Weighing.csv":"Weigh-in sheet","Print-register.csv":"Print register","Plate-queue.csv":"Plate queue","Reflectors.svg":"Reflector cuts","Finish-masks.pdf":"Finish placement","Finish-masks.zip":"Finish mask SVGs","Torso-Templates.pdf":"Chest paint masks","Torso-Templates.zip":"Chest mask SVGs","Parts.zip":"Armor STLs","Footwear/Footwear.zip":"TPU shoe trial"}],
  ["Design files",{"Workshop.blend":"Blender assembly","SuitAssembly.f3d":"Fusion assembly"}]
];
const s={mark:"46",selected:"46-H10",view:"suit",body:true,isolated:false,emphasize:false,
  rake:false,step:0,hidden:new Set(),pose:{wing:false,visor:false,access:false},pads:false};
let photo,production,model,registry,parts,progress={},scene,saving=0,loadProblem="";
const root = $("assembly");
const selected=()=>registry.get(s.selected);
const inSuit=p=>p.mark==="Common"||p.mark===s.mark;
const getState=id=>progress[id]?.state??"pending";
const getFinish=id=>progress[id]?.finish??"raw";
const press=(button,enabled)=>button.setAttribute("aria-pressed",String(enabled));
const shortTime=d=>{
  const mins=Math.max(1,Math.round(d/60));
  return [Math.floor(mins/60)?Math.floor(mins/60)+" h":"",mins%60?(mins%60)+" min":""].filter(Boolean).join(" ");
};
function explain(message) {
  $("view-alert").textContent=message;
  $("view-alert").hidden=!message;
}
const capFirst=()=>model.helmet?.order==="front-first";
const helmetPart=()=> (capFirst()?s.step>=4:s.step<3)?"C-H01-L":s.mark+"-H10";
const beltParts=["C-P16-L","C-P01","C-P03","C-P05-L","C-P08-L","C-P07-L"];
const beltRegions=["Pelvis","Thighs","Abdomen"];
const isGrip=()=>s.view.startsWith("grip-");
const gripPiece=()=>[s.mark+"-H10","C-D01","C-S02","C-E01","C-D21","C-D42",s.mark+"-H10"][s.step]+
  ([0,6].includes(s.step)?"":s.view==="grip-left"?"-L":"-R");
const isShoes=()=>s.view==="shoes";
const studyModes=["shoes","entry","coverage","compare","scan","belt","helmet","grip-left","grip-right"];
function notice() {
  if(isShoes()&&!s.isolated)return [
    "TPU 95A · Bench sample only. Test the paper gauges first.",
    "Ten pieces per foot · Spacing shown for inspection only",
    "The armor covers the printed shoe. Check the toe bend and release.",
    "Printed shoe trial · Keep trainers for wear until the fit and traction pass."
  ][s.step];
  if(isGrip())return [
    "Printed parts only · start with display eyes removed",
    "Move the elbow out to clear the hip",
    "Check the cap at the rear shoulder overlap",
    "Fold the elbow · check the sleeve on paper",
    "Approach the pull with the thumb open",
    "Pinch the 24 mm fabric tab against the index finger",
    "First 9° only · support the visor and remove it before walking"
  ][s.step];
  if(s.view==="helmet"&&capFirst())return [
    "Head form only · remove both display eye packs",
    "Peel both sides · support the front cap with both hands",
    "Guide the chin forward and up about 50°",
    "Set the front cap aside · do not press on the jaw",
    "Slide the soft nape pad back and up about 25°",
    "Keep the neck free · rehearse in reverse on a fixture"
  ][s.step];
  if(s.view==="helmet")return [
    "Head form only · remove both sets of display lenses before fitting",
    "Release both soft tabs · draw the nape back and up about 25°",
    "Set the complete rear pad aside · support the front cap",
    "Bring the cap forward and up about 50° · keep the chin clear",
    "Hold the cap level · check both ear returns and the brow",
    "Keep the helmet off the wearer · reverse on a paper form first"
  ][s.step];
  if(s.view==="belt")return [
    "Stand with support · release both P16 apron tabs",
    "Draw the apron forward for standing access · stay upright",
    "Support the belt · release P17 and take the front straight off",
    "Spread both rear belt ends 28° at the soft P08 folds",
    "Keep the folds open · lower the rear section 12 mm",
    model.belt?.seatedHold?"Belt off · seated fit is on hold. Stay upright.":"Draw the belt back 360 mm · check seat clearance with paper first"
  ][s.step];
  if(s.view==="entry")return [
    "Put on the bib and abdominal band first · support the open shell",
    "Guide the chest up and toward you · clear both shoulders",
    "Seat the soft carrier and check all four front peels",
    "Park the grips and close the wings · the abdominal band stays on"
  ][s.step];
  return loadProblem || (s.view==="scan"? "Extended fitting position · provisional arm lengths":s.pads?"Orange points show suggested attachment sites":
    s.isolated?"":s.pose.wing?"Open doors · bench study only":
    s.pose.visor?"Support the open visor by hand":s.pose.off?"Mask removed · check sight before walking":s.pose.access?"Front apron removed · release belt to sit":"");
}
function hint(p){
  $("view-hint").textContent=p?[p.id,p.name].join("   ·   "):s.view==="compare"?"Drag the divider to compare · Drag the suit to turn":"Drag to turn · Select a piece";
}
// Each Blender sheet is a 10 × 10 grid in ASCII order across both marks.
let cells;
function thumbnail(id,node=el("span",undefined,"piece-thumb")){
  const secondary=s.mark==="46" ? model.alternateThumbs?.[id] : undefined;
  const index=secondary??cells.get(id);
  const file="Thumbs-"+Math.floor(index/100)+".webp";
  node.hidden=!Number.isInteger(index) || (!model.demo && !model.assets.includes(file));
  node.setAttribute("aria-hidden","true");
  if(!node.hidden){
    node.style.backgroundImage='url("'+(model.demo?"reference/":"/workshop/")+file+'")';
    node.style.backgroundPosition=((index%10)*100/9)+"% "+(Math.floor(index/10)%10)*100/9+"%";
  }
  return node;
}
function cameraMark(which){
  photo?.camera(which);
  document.querySelectorAll("[data-camera][aria-pressed]").forEach(button=>
    press(button,button.dataset.camera===which));
}
function shoeInstructions(p) {
  const helper={
    WF01:"Seat the tapered tongue of the front sole in the rear ramp. Check from both sides.",
    WF02:"Slide the front taper into the heel sole. The tread should lie flat.",
    WF10:"Curve the toe roof on the trial form. Keep the vents open.",
    WF11:"Press the cup onto the heel seats. Check the edge of the collar.",
    WF12:"Connect the inside panel between the toe and heel. Keep the tongue free.",
    WF13:"Close the outside panel from heel to toe. Keep the release band accessible.",
    WF14:"Test the band by hand with the boot in place. Keep the tab clear.",
    WF15:"Join the sole halves at the inside seam. Check that the link sits flush.",
    WF16:"Join the sole halves at the outside seam. Check that the link sits flush.",
    WF17:"Check the bumper edge against the curved toe roof and the boot shell."
  };
  return helper[p.id.split("-")[1]]+" Bench trial only.";
}
function renderInspector() {
  const p=selected(), had=s.hidden.has(p.id);
  $("part-code").textContent=p.id;
  thumbnail(p.id,$("piece-preview"));
  $("part-name").textContent=p.name;
  $("compat").textContent=p.mark==="Common"?"Shared · 43 + 46":"Mark "+p.mark+" only";
  let swatch=el("span",undefined,"paint");
  swatch.style.backgroundColor="#"+model.colors[p.finish];
  $("part-meta").replaceChildren(el("span",[p.side?sides[p.side]:"",p.region].filter(Boolean).join(" · ")),swatch,el("span",p.finish));
  const accents=new Set((p.trimFields??[]).filter(t=>t.mark==="Common"||t.mark===s.mark)
    .map(t=>t.finish).filter(t=>t!==p.finish));
  for(const finish of accents){
    const dot=el("span",undefined,"paint");
    dot.style.backgroundColor="#"+model.colors[finish];
    dot.title=finish+" detail";
    $("part-meta").append(dot,el("span",finish));
  }
  $("part-notes").textContent=p.optional?shoeInstructions(p):p.mount==="brow"?s.view==="show"?"Remove the opal inserts before wear. Lift or peel away the mask by hand.":"Peel-away visor. Use the closed mask for stationary photos only. Remove it before walking.":model.installation[p.mount];
  if(/^C-O2[567]/.test(p.id)){
    const placement=p.textileDecoration?.placementRule || "Trace the fold on its garment panel.";
    $("part-notes").textContent=placement+" Leave this soft. A woven stripe or flexible fabric ink is optional.";
  }
  if(getFinish(p.id)!=="raw")$("part-meta").append(el("span",finishLabels[getFinish(p.id)],"coat-name"));
  const engraving=p.details?.engravingCount;
  $("engraved").hidden=!engraving;
  if(engraving){
    $("engraved").textContent=s.isolated?"Surface details ↗":"Inspect "+engraving+(engraving===1?" recess":" recesses");
    $("engraved").title=p.details.reverseCount?p.details.reverseCount+" on the inside · flip the part to see them":"Inspect the modeled surface under raking light";
  }
  $("show-plate").hidden=!p.plate;
  $("part-size").textContent=p.printable ? (p.printSize?[p.printSize.map(x=>+x.toFixed(1)).join(" × ")+" mm",
    p.grams!=null?Math.round(p.grams*10)/10+" g":"",p.seconds?shortTime(p.seconds):"",p.warnings?"Review slice":""].filter(Boolean).join("  ·  "):"Printed shell · display model") :
    "Buy or cut · reference geometry";
  if(p.optional){
    $("part-size").textContent="TPU 95A · "+(p.printSize?$("part-size").textContent:"Optional shoe");
    const link=el("a","Open paper gauges ↗","shoe-fit");
    if(model.assets?.includes("Footwear/Footwear-fit.pdf")){
      link.href="/workshop/Footwear/Footwear-fit.pdf";
      link.target="_blank";link.rel="noopener";
      $("part-notes").append(" ",link);
    }
  }
  const link=$("print");
  link.hidden=!!p.optional || !p.printable || !!model.demo || !!model.review;
  if(link.hidden)link.removeAttribute("href");
  else{
    link.href="/workshop/piece/"+encodeURIComponent(p.id)+".stl";
    link.download=p.id+".stl";
  }
  $("isolate").lastElementChild.textContent=s.isolated?(isShoes()?"Rejoin":"Full suit"):"Isolate";
  $("hide").lastElementChild.textContent=had?"Unhide":"Hide";
  press($("hide"),had);
  press($("isolate"),s.isolated);
  $("piece-state").value=getState(p.id);
  $("notes").textContent=progress[p.id]?.note?"Edit log":"Finish & note";
  $("state-caption")?.remove();
  $("save-state").textContent=saving?"Saving…":model.demo?"Status saved in this browser only.":"Saved on this computer · both suits share common parts.";
}
function clearFilters(){
  $("find-part").value="";
  $("region").value="";
  $("filter-kind").value="";
  $("filter-state").value="";
  $("filter-finish").value="";
}
function match(p) {
  let q=$("find-part").value.toLowerCase().trim().split(/\s+/);
  const haystack=[p.name,p.id,p.side,p.region,p.finish,p.mark,p.plate?.id].join(" ").toLowerCase();
  const region=$("region").value,k=$("filter-kind").value,st=$("filter-state").value;
  const coat=$("filter-finish").value;
  return (!coat || getFinish(p.id)===coat) && (!region || p.region===region) && (!st||getState(p.id)===st)
    && q.every(word=>haystack.includes(word))
    && (!k || (k==="hidden"?s.hidden.has(p.id): k==="print"?p.printable:k==="buy"?!p.printable:k==="shared"?p.mark==="Common":p.mark===s.mark));
}
function renderList(ensure=false){
  parts=isShoes()?model.footwear.addedParts:model.parts.filter(inSuit);
  const shown=parts.filter(match);
  const list=$("parts");
  const before=list.scrollTop;
  const buttons=shown.map(p=>{
    const li=el("li"), btn=el("button");
    const status=getState(p.id);
    btn.type="button";
    btn.dataset.id=p.id;
    btn.setAttribute("aria-current",String(p.id===s.selected));
    if(s.hidden.has(p.id))btn.className="hidden-part";
    const chip=el("span",undefined,"status-dot");
    chip.dataset.state=status;
    chip.title=stateLabels[status];
    btn.append(chip,thumbnail(p.id),el("span",p.name,"part-label"),el("span",p.id,"list-ref"));
    btn.setAttribute("aria-label",[p.id,p.name,p.side,p.region,stateLabels[status],s.hidden.has(p.id)?"Hidden":""].filter(Boolean).join(", "));
    li.append(btn);
    return li;
  });
  if(!shown.length)buttons.push(el("li","No matching pieces. Clear the filters or try a different name.","empty"));
  list.replaceChildren(...buttons);
  const installed=parts.filter(p=>getState(p.id)==="installed").length;
  const made=parts.filter(p=>getState(p.id)!=="pending").length;
  const prints=parts.filter(p=>p.printable).length;
  $("piece-count").textContent=shown.length===parts.length?parts.length:shown.length+" / "+parts.length;
  $("record-progress").textContent=made+" made or sourced · "+installed+" installed";
  $("part-meter").style.width=(100*made/parts.length)+"%";
  const stock=new Set(parts.filter(p=>!p.printable).map(p=>p.stockGroup||p.id)).size;
  $("platform").textContent=prints+" prints  /  "+stock+" stock";
  if(isShoes()){
    const load=model.footwear.estimate?.pair;
    $("platform").textContent=load?Math.round(load.grams)+" g  /  "+shortTime(load.hours*3600):"20 pieces  /  TPU trial";
  }
  $("reset").hidden=shown.length===parts.length&&!s.hidden.size;
  $("reset").textContent=s.hidden.size?("Restore "+s.hidden.size):"Clear";
  list.scrollTop=before;
  if(ensure){
    const btn=list.querySelector('[aria-current="true"]');
    if(btn){
      const r=btn.getBoundingClientRect(),l=list.getBoundingClientRect();
      if(r.top<l.top || r.bottom>l.bottom)list.scrollTop+=r.top-l.top-l.height*.28;
    }
  }
}
function refresh(ensure=true) {
  if(!isShoes()&&selected()?.optional){s.selected="C-O01-"+s.selected.slice(-1);s.emphasize=false;}
  $("shoe-steps").hidden=!isShoes()||s.isolated;
  document.querySelectorAll("[data-shoe]").forEach(el=>press(el,s.step===Number(el.dataset.shoe)));
  $("mark-number").textContent=s.mark;
  $("display").value=s.view;
  s.body=s.view!=="armor"&&!isGrip()&&!isShoes();
  document.querySelectorAll("[data-mark]").forEach(el=>press(el,el.dataset.mark===s.mark));
  document.querySelectorAll("[data-pose]").forEach(el=>{
    const a=el.dataset.pose;
    press(el,s.pose[a] || (a==="visor" && s.pose.off));
    el.querySelector("span").textContent=({wing:s.pose.wing?"Close back":"Rear entry",visor:s.pose.visor?"Remove":s.pose.off?"Refit visor":"Lift visor",access:s.pose.access?"Fit apron":"Apron"})[a];
  });
  if(!s.isolated)s.rake=false;
  $("poses").hidden=s.isolated||studyModes.includes(s.view);
  const comparing=s.view==="compare"&&!s.isolated;
  $("fit-reveal").hidden=$("fit-layers").hidden=!comparing;
  press($("fit-open"),comparing);
  const measuring=comparing&&s.dimensions!==false&&!!scene;
  $("dimensions").hidden=!measuring;
  $("part-inspector").hidden=measuring;
  press($("fit-dims"),measuring);
  $("coverage-legend").hidden=s.view!=="coverage"||s.isolated;
  $("surface-tools").hidden=!s.isolated;
  $("scale").hidden=!s.isolated;
  root.classList.toggle("single-piece",s.isolated);
  root.classList.toggle("study-view",studyModes.includes(s.view)||s.view==="scan"||s.view==="ghost");
  press($("rake"),s.rake);
  s.helmet=s.view==="helmet"?model.helmet.frames[s.step]:null;
  $("helmet-steps").hidden=!s.helmet;
  document.querySelectorAll("[data-don]").forEach(el=>press(el,s.step===Number(el.dataset.don)));
  s.belt=s.view==="belt"?{...model.belt.frames[s.step],regions:beltRegions}:null;
  s.grip=null;
  if(isGrip()){
    const grip=model.grips[s.mark+"-"+s.view.slice(5)];
    s.grip={groups:grip.links,position:grip.views[s.step].links};
  }
  $("grip-steps").hidden=!s.grip;
  document.querySelectorAll("[data-grip]").forEach(el=>press(el,s.step===Number(el.dataset.grip)));
  $("belt-steps").hidden=!s.belt;
  document.querySelectorAll("[data-belt]").forEach(el=>press(el,s.step===Number(el.dataset.belt)));
  $("steps").hidden=s.view!=="entry";
  document.querySelectorAll("[data-step]").forEach(el=>press(el,s.step===Number(el.dataset.step)));
  $("model-mode").textContent=isShoes()?"Printed shoes · Fit on hold":comparing?(model.demo?"Sample form · Compare fit":model.fitMethod==="tape"?"Tape fit · Paper trial":"Compare fit · Study"):s.view==="coverage"?"Neutral · visible layers":isGrip()?"Printed parts · paper trial":model.review?"Shape review · Print on hold":s.view==="show"?"Display only · opal eyes":model.demo?"Display form":"Private fitting";
  photo?.update();
  renderInspector();
  renderList(ensure);
  if(s.isolated){
    const d=selected().details;
    $("platform").textContent=d?.engravingCount ? d.engravingCount+" recesses"+(d.reverseCount?" · "+d.reverseCount+" inside":"") : selected().id;
    $("view-hint").textContent="Drag to orbit · Shift-drag to pan";
  }else hint();
  production?.update();
  scene?.change(s);
  explain(notice());
}
function select(id,fromScene=false,keyboard=false){
  if(!registry.has(id))return;
  const p=registry.get(id);
  if(p.optional&&!isShoes()){s.view="shoes";s.step=0;}
  if(isShoes()&&!p.optional){s.view="suit";s.step=0;}
  if(p.mark!=="Common")s.mark=p.mark;
  if(fromScene&&!match(p))clearFilters();
  s.selected=id;
  if(s.view==="scan" || (isGrip()&&!p.printable) || (s.view==="entry" && !model.approach.regions.includes(p.region)) ||
     (s.helmet && !(model.helmet.rear.includes(id)?s.helmet.nape:s.helmet.cap) && p.region==="Helmet") ||
     (s.belt && (!beltRegions.includes(p.region)||s.belt.hidden.includes(id))))s.view="suit";
  if(p.mount==="display"){s.view="show";s.pose.visor=false;s.pose.off=false;}
  s.emphasize=true;
  s.pads=false;
  if(p.movement==="access")s.pose.access=false;
  if(p.movement==="visor" && p.mount!=="lift-arm")s.pose.off=false;
  if($("filter-kind").value!=="hidden")s.hidden.delete(id);
  refresh();
  if(keyboard)$("parts").querySelector('[aria-current="true"]')?.focus({preventScroll:true});
}
async function save(id,change){
  const prev=progress[id]??{revision:0,state:"pending",note:""};
  const update={id,revision:prev.revision,state:prev.state,finish:getFinish(id),note:prev.note,...change};
  saving++;
  $("piece-state").disabled=true;
  $("notes").disabled=true;
  $("save-state").textContent="Saving…";
  try{
    if(model.demo){
      const next={...progress,[id]:{...update,revision:update.revision+1,updated:new Date().toISOString()}};
      localStorage.setItem("workshop-demo-v1",JSON.stringify(next));
      progress=next;
    }else{
      const res=await fetch("/api/progress",{method:"POST",headers:{"Content-Type":"application/json","X-Workshop":"1"},body:JSON.stringify(update)});
      if(!res.ok)throw Error(res.status===409?"Piece changed in another window. Reload to review.":"Save failed. Check the local workbench.");
      progress[id]=await res.json();
    }
    renderList(false);
    production?.update();
    if(id===s.selected)renderInspector();
    $("save-state").textContent="Saved "+id+(model.demo?" in this browser.":" on this computer.");
    return true;
  }catch(e){
    $("save-state").textContent=e.message;
    if(id===s.selected)$("piece-state").value=getState(id);
    return false;
  }finally{
    saving--;
    $("piece-state").disabled=!!saving;
    $("notes").disabled=!!saving;
  }
}
function showFitChecks(){
  const study=model.evidence;
  if(model.demo||!study?.rows?.length)return;
  const statuses={clear:"CAD clear",review:"Review",pending:"Pending"};
  const tested=study.rows.filter(r=>r.state==="clear").length;
  const held=study.rows.filter(r=>r.state==="review").length;
  $("fit-tally").textContent=tested+" of "+study.rows.length+" clear in CAD"+(held?" · "+held+" to review":"");
  $("fit-caption").textContent="Local model "+study.model+" · These checks cover digital geometry. Each still needs a physical trial with an adult helper.";
  $("layer-map").hidden=!model.assets.includes("Coverage.pdf");
  $("show-layers").onclick=()=>{
    $("display").value="coverage";
    $("display").dispatchEvent(new Event("change"));
    photo.live();
    root.scrollIntoView({block:"start"});
    $("display").focus({preventScroll:true});
  };
  const tests=$("fit-tests");
  tests.replaceChildren();
  for(const row of study.rows){
    const li=el("li"),studyText=el("div"),more=el("div"),links=el("div",undefined,"study-actions");
    li.dataset.result=row.state;
    studyText.append(el("h4",row.title),el("p",row.result));
    more.append(el("p",row.verify));
    if(row.part&&registry.has(row.part)){
      const item=registry.get(row.part);
      const locate=el("button","Locate "+item.id);
      locate.type="button";
      locate.title="Locate "+item.name+" on the suit";
      locate.onclick=()=>{
        s.hidden.clear();s.pose={};s.belt=null;
        go(item.id);
        photo.live();
        $("focus").click();
        root.scrollIntoView({block:"start"});
        $("focus").focus({preventScroll:true});
      };
      links.append(locate);
    }
    const mode=({"Helmet-entry.pdf":"helmet","Belt.pdf":"belt","Visor.pdf":"grip-left"})[row.sheet];
    if(mode && (mode==="grip-left"?model.grips:model[mode])){
      const path=el("button","View steps");
      path.type="button";
      path.setAttribute("aria-label",row.title+" steps in 3D");
      path.onclick=()=>{
        $("display").value=mode;
        $("display").dispatchEvent(new Event("change"));
        photo.live();
        root.scrollIntoView({block:"start"});
        $("display").focus({preventScroll:true});
      };
      links.append(path);
    }
    if(row.sheet&&model.assets.includes(row.sheet)){
      const link=el("a","Fitting sheet ↗");
      link.href="/workshop/"+row.sheet;
      link.target="_blank";link.rel="noopener";
      link.setAttribute("aria-label",row.title+" fitting sheet (PDF)");
      links.append(link);
    }
    more.append(links);
    li.append(el("span",statuses[row.state]),studyText,more);
    tests.append(li);
  }
  $("fit-results").hidden=false;
}

function go(id){
  if($("detail-dialog").open)$("detail-dialog").close();
  clearFilters();s.isolated=false;s.pads=false;s.view="suit";select(id);
}
function dialog(mode){
  const p=selected();
  $("detail-id").textContent=[p.id,p.region,p.side].filter(Boolean).join("  ·  ");
  $("detail-name").textContent=p.name;
  const area=$("detail-panel");
  area.replaceChildren();
  if(mode==="plate"){
    projectDetail(area,production.batch(p.plate.id),p,{shortTime,go});
  }else if(mode==="note"){
    const form=el("form"),note=el("textarea"),coat=el("select");
    const label=el("label","Surface finish");
    label.htmlFor="coat";coat.id="coat";
    for(const [value,name] of Object.entries(finishLabels))coat.add(new Option(name,value));
    coat.value=getFinish(p.id);
    const target=el("p","Planned finish · "+p.finish+". Keep bearing surfaces, attachment pads and diffuser contacts clean.");
    form.append(label,coat,target);
    note.maxLength=800;note.value=progress[p.id]?.note??"";note.placeholder="Fit, finish or a change for the next print…";
    note.setAttribute("aria-label","Build note");
    const submit=el("button","Save log","button primary");
    const alert=el("p","");
    alert.setAttribute("role","status");
    form.append(note,el("p",model.demo?"Stored only in this browser.":"Stored in the local build log."),submit,alert);
    form.onsubmit=async e=>{
      e.preventDefault();
      submit.disabled=true;
      if(await save(p.id,{note:note.value,finish:coat.value}))$("detail-dialog").close();
      else alert.textContent=$("save-state").textContent;
      submit.disabled=false;
    };
    area.append(form);
  }else{
    area.append(el("p",p.optional?shoeInstructions(p):model.installation[p.mount]));
    const refs=el("div",undefined,"page-links");
    for(const [file,caption,pages] of [
      ["Atlas","Atlas",p.atlasPages],["Stitches","Lace",p.stitchPages],["Mounting","Mounts",p.mountPages],["Patterns","Pattern",p.pages],
      ["Sections","Section",p.sectionPages],["Print-plan","Print book",p.printPages],["Reach","Reach study",p.reachPages],["Light-and-trim","Lighting",p.lightPages]
    ]){
      if(!pages?.length || !model.assets?.includes(file+".pdf"))continue;
      const link=el("a",caption+" · p. "+pages[0]+" ↗","quiet");
      link.href="/workshop/"+file+".pdf#page="+pages[0];
      link.target="_blank";link.rel="noopener";
      link.title="All pages · "+pages.join(", ");
      refs.append(link);
    }
    for(const field of p.masks??[]){
      if(!model.assets?.includes("Finish-masks.pdf")||!["Common",s.mark].includes(field.mark))continue;
      const link=el("a",field.finish+" mask · p. "+field.page+" ↗","quiet");
      link.href="/workshop/Finish-masks.pdf#page="+field.page;
      link.target="_blank";link.rel="noopener";
      link.title=field.grade?"Test the full stencil in paper":"Check the card for individual cuts or a placement guide";
      refs.append(link);
    }
    if(refs.children.length)area.append(refs);
    if(p.distorted)area.append(el("p","Flat tracing withheld for distortion. Form a paper or tape mock-up in place."));
    function connected(title,ids){
      const buttons=el("div",undefined,"mates");
      ids.map(k=>registry.get(k)).filter(q=>q&&inSuit(q)).forEach(q=>{
        const button=el("button",q.id+" · "+q.name);
        button.onclick=()=>{$("detail-dialog").close();clearFilters();select(q.id);};
        buttons.append(button);
      });
      if(buttons.children.length)area.append(el("h3",title),buttons);
    }
    if(p.details?.engravingCount){
      const d=p.details;
      const reserve=d.reverseCount?" Flip to inspect "+d.reverseCount+" on the inside.":"";
      area.append(el("h3","Surface details"),el("p",d.engravingCount+" recessed features · up to "+d.engravingPeakMm+" mm deep in CAD."+reserve),
        el("p",d.tooling.map(t=>t.name+" × "+t.count).join("  ·  "),"engraving-list"),
        el("p","The slots and hexagons in this list are molded details. Check the sample after priming. Keep tie ports and hardware seats clear."));
    }
    if(p.carrier)area.append(el("h3","Mount"),el("p",p.carrier+(p.gap!=null?" · "+p.gap+" mm median model gap":"")));
    connected("Backing pieces",p.mates??[]);
    if(p.sites?.length){
      const flagged=flag=>p.sites.some(site=>site.flags.includes(flag));
      if(flagged("swap"))area.append(el("p","This trim sits over a common part. Use a removable attachment for a suit change.","flag"));
      if(flagged("thin"))area.append(el("p","Under 1 mm of bare space at one or more points. Try a paper feeler before adding tape.","flag"));
      const edge=p.sites.filter(site=>site.flags.includes("rim")).map(site=>site.number);
      if(edge.length)area.append(el("p","Under 3 mm to an edge at "+(edge.length===1?"point ":"points ")+edge.join(", ")+". Move or omit the attachment if it overhangs.","flag"));
    }
    if(p.pads?.length && scene){
      const view=el("button",s.pads?"Hide attachment points":"Show "+p.pads.length+" attachment points","button secondary");
      view.onclick=()=>{
        $("detail-dialog").close();
        s.pads=!s.pads;s.isolated=s.pads;s.hidden.delete(p.id);
        if(!isShoes()&&studyModes.includes(s.view))s.view="suit";
        refresh();
      };
      area.append(view,el("p","Use these trial locations on the mock-up. They are not drill marks."));
    }
    const grips=p.controls?.[s.mark]??[];
    if(grips.length){
      area.append(el("h3","Reach trial"));
      const viable=grips.filter(t=>!t.flags.length);
      const grip=viable[0];
      if(!grip)area.append(el("p","No clear approach in the reach study. Keep this off the wearer until refitted.","flag"));
      else{
        const hand=viable.length>1?"Both hands checked":grip.hand==="right"?"Use the right hand":"Use the left hand";
        const note=grip.cord?"Allow "+grip.stroke.toFixed(1)+" mm of hand travel for "+grip.cord.toFixed(1)+" mm of cord movement. Let the other line pay out.":grip.fingers!=null?"The 22 mm fingertip probes cleared other pieces by "+grip.fingers.toFixed(1)+" mm.":p.movement==="visor"?"Try the lower outer rim bare-handed or the low center with the cuff on.":"Test access with all nearby parts installed.";
        area.append(el("p",hand+". "+note+" Confirm on a supported mock-up."));
        if(grips.length>viable.length)area.append(el("p","Cross-body reach failed in the fitted study. Keep the switch accessible to the wearer and a helper.","flag"));
      }
    }
    const motion=(p.motion??[]).filter(pair=>pair.marks.includes(s.mark));
    if(motion.length){
      const list=el("div",undefined,"motion-links");
      const tight=motion.some(pair=>pair.risk==="finish-and-flex");
      const soft=motion.some(pair=>pair.risk==="soft-stack-check");
      area.append(el("h3","Moving clearances"));
      if(tight)area.append(el("p","Close fit. Keep contact areas bare. Try the full motion on a dummy with real hardware, fabric and pads.","flag"));
      else if(soft)area.append(el("p","Allow for layers of fabric, padding and moving cables. Test where the parts come closest.","flag"));
      for(const pair of motion){
        const other=registry.get(pair.partner);
        if(!other || !inSuit(other))continue;
        const move=pair.study+" · "+pair.atMin+(pair.unit==="degrees"?"°":" mm");
        const title=pair.risk==="intended-contact-check"?"Designed contact":"Nearest gap";
        const button=el("button");
        button.append(el("strong",other.id+" · "+other.name),el("span",title+" · "+pair.minGapMm.toFixed(2)+" mm at "+move));
        button.onclick=()=>go(other.id);
        list.append(button);
      }
      area.append(list,el("p","Sampled values before finish. Select a row to inspect the neighboring part."));
    }
    if(p.region==="Helmet"){
      area.append(el("h3","Visibility"),el("p","The faceplate limits peripheral and downward sight. Leave the eye and ear openings clear. For walking, take off the faceplate and confirm full visibility, or remove the helmet."));
    }
    if(p.check?.wall){
      area.append(el("h3","Digital fit"),el("p","The minimum sampled wall-normal separation is "+p.check.wall.minimum+" mm. Physical fit and strength still need testing."));
    }
    if(p.seconds)area.append(el("h3","Print estimate"),el("p",shortTime(p.seconds)+" · "+p.grams+" g PETG, including about "+Math.round(p.support*10)/10+" g of supports. Check the preview and orientation before printing."));
    for(const check of printChecks(p))area.append(el("p",check,"flag"));
    connected("Nearby parts within 4 mm",p.check?.neighbors??[]);
    if(model.demo)area.append(el("p","This is an unfitted display form. The private workbench contains dimensioned parts and fit checks."));
  }
  $("detail-dialog").showModal();
  area.scrollTop=0;
  $("detail-dialog").scrollTop=0;
  if(mode==="note")area.querySelector("select").focus();
}
function exportLog(){
  const cell=v=>{
    const text=String(v??"");
    const plain=/^[\s]*[=+@-]/.test(text)?"'"+text:text;
    return '"'+plain.replaceAll('"','""')+'"';
  };
  const rows=[["ID","Name","Mark","Region","Side","Source","Status","Planned finish","Surface progress","Note","Edited","Grams","Minutes","Plate","Paper pages","Atlas pages","Section pages","Print book","Mounting pages","Reach pages","Lighting pages","Lacing pages"]];
  for(const p of registry.values()){
    const item=progress[p.id]??{};
    rows.push([p.id,p.name,p.mark,p.region,p.side,p.optional?"Optional shoe":p.printable?"Print":"Buy or cut",stateLabels[getState(p.id)],p.finish,finishLabels[getFinish(p.id)],item.note,item.updated,p.grams,p.seconds?Math.round(p.seconds/60):"",p.plate?.id,p.pages?.join(", "),p.atlasPages?.join(", "),p.sectionPages?.join(", "),p.printPages?.join(", "),p.mountPages?.join(", "),p.reachPages?.join(", "),p.lightPages?.join(", "),[p.stitchPages??[]].flat().join(", ")]);
  }
  const data=rows.map(a=>a.map(cell).join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob(["\ufeff",data],{type:"text/csv;charset=utf-8"}));
  const link=el("a");
  link.href=url;link.download="Mark-43-46-progress.csv";link.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
function connectFit(){
  const slider=$("fit-reveal"), options=document.querySelectorAll("[data-fit]");
  let split=50, active=null;
  function reveal(amount){
    split=Math.max(0,Math.min(100,Math.round(amount)));
    slider.style.setProperty("--cut",split+"%");
    slider.setAttribute("aria-valuenow",String(split));
    slider.setAttribute("aria-valuetext",split===0?"Base suit":split===100?"Armor":split+"% armor from left");
    for(const b of options)press(b,split===Number(b.dataset.fit));
    scene?.reveal(split);
  }
  function drag(e){
    if(e.pointerId!==active)return;
    const row=$("viewport").getBoundingClientRect();
    reveal((e.clientX-row.left)*100/row.width);
  }
  slider.onpointerdown=e=>{
    if(e.button!==0 || active!==null)return;
    active=e.pointerId;
    slider.setPointerCapture(active);
    slider.focus({preventScroll:true});
  };
  slider.onpointermove=drag;
  slider.onlostpointercapture=()=>{active=null;};
  slider.onkeydown=e=>{
    const step=e.shiftKey?10:2;
    const keys={ArrowLeft:split-step,ArrowDown:split-step,ArrowRight:split+step,ArrowUp:split+step,
                PageUp:split+10,PageDown:split-10,Home:0,End:100};
    if(Object.hasOwn(keys,e.key)){
      e.preventDefault();
      reveal(keys[e.key]);
    }
  };
  for(const b of options)b.onclick=()=>reveal(Number(b.dataset.fit));
  function enter(){
    reveal(50);
    $("display").value="compare";
    $("display").dispatchEvent(new Event("change"));
  }
  $("fit-dims").onclick=()=>{
    s.dimensions=$("dimensions").hidden;
    refresh(false);
    if(s.dimensions)$("dimensions").parentElement.scrollTop=0;
  };
  $("inspect-in-fit").onclick=()=>{
    s.dimensions=false;
    refresh(false);
    $("focus").focus({preventScroll:true});
  };
  $("fit-open").onclick=()=>{
    if(s.view==="compare"){
      $("display").value="suit";
      $("display").dispatchEvent(new Event("change"));
    }else enter();
  };
  $("show-fit").onclick=()=>{
    enter();
    root.scrollIntoView({block:"start"});
    slider.focus({preventScroll:true});
  };
  reveal(50);
}
function connect(){
  connectFit();
  $("parts").addEventListener("click",e=>{
    const button=e.target.closest("button[data-id]");
    if(button)select(button.dataset.id,false,e.detail===0);
  });
  document.querySelectorAll("[data-mark]").forEach(b=>b.onclick=()=>{
    const p=selected();
    s.mark=b.dataset.mark;
    if(p.mark!=="Common"){
      const twin=registry.get(s.mark+p.id.slice(2))??model.parts.find(q=>q.region===p.region&&q.mark===s.mark&&q.side===p.side)
        ??model.parts.find(q=>q.region===p.region&&inSuit(q))??registry.get(s.mark+"-H10");
      s.selected=twin.id;
    }
    s.pads=false;
    if(!match(selected()))clearFilters();
    refresh();
  });
  document.querySelectorAll("[data-pose]").forEach(b=>b.onclick=()=>{
    const q=b.dataset.pose;
    if(q==="visor"){
      const lifted=s.pose.visor;
      s.pose.visor=!lifted&&!s.pose.off;
      s.pose.off=!!lifted;
    }else s.pose[q]=!s.pose[q];
    s.isolated=false;s.pads=false;
    if(studyModes.includes(s.view) || (q==="visor" && s.view==="show"))s.view="suit";
    s.emphasize=false;
    const id={wing:"C-B01-L",visor:s.pose.off?"C-H32-L":s.mark+"-H10",access:s.pose.access?"C-P03":"C-P01"}[q];
    s.selected=id;
    clearFilters();
    s.hidden.delete(id);
    refresh();
    scene?.viewAt(q==="wing"?"back":"front");
  });
  function photograph(which,home=false){
    Object.assign(s,{view:model.hasDisplay?"show":"suit",isolated:false,pads:false,emphasize:false,pose:{},hidden:new Set()});
    if(home)clearFilters();
    refresh();
    const angle=photo.reset(which);
    if(scene)scene.viewAt(angle);
    else cameraMark(angle);
  }
  $("detail-view").onchange=ev=>{
    const key=ev.target.value,part=closeups[key]?.id;
    if(part&&registry.has(part)){
      s.selected=part;
      clearFilters();
    }
    photograph(key||"hero");
  };
  const room=$("room-toggle");
  function showRoom(on){
    root.classList.toggle("showroom",on);
    press(room,on);
    scene?.lighting(on);
    photo?.update();
  }
  try{showRoom(localStorage.getItem("armory-bay")!=="off");}catch{showRoom(true);}
  room.onclick=()=>{
    const enabled=!root.classList.contains("showroom");
    showRoom(enabled);
    try{localStorage.setItem("armory-bay",enabled?"on":"off");}catch{ /* Tab-local setting */ }
  };
  $("ray").onclick=()=>photograph(photo.current());
  $("live").onclick=()=>{
    if(s.view==="compare"){
      $("display").value="suit";
      $("display").dispatchEvent(new Event("change"));
    }
    photo.live();
  };
  document.querySelectorAll("[data-camera]").forEach(b=>b.onclick=()=>{
    const id=b.dataset.camera;
    if(id==="home")photograph("hero",true);
    else if((id==="hero"||b.hasAttribute("data-photo"))&&!s.isolated&&!studyModes.includes(s.view))photograph(id);
    else if(scene)scene.viewAt(id);
    else if(!["in","out"].includes(id))cameraMark(id);
  });
  document.querySelectorAll("[data-step]").forEach(b=>b.onclick=()=>{
    s.step=Number(b.dataset.step);s.pads=false;s.isolated=false;s.emphasize=false;
    refresh(false);
  });
  document.querySelectorAll("[data-don]").forEach(b=>b.onclick=()=>{
    s.step=Number(b.dataset.don);s.pads=false;s.isolated=false;s.emphasize=false;
    s.selected=helmetPart();clearFilters();refresh();
  });
  document.querySelectorAll("[data-belt]").forEach(b=>b.onclick=()=>{
    s.step=Number(b.dataset.belt);s.pads=false;s.isolated=false;s.emphasize=false;
    s.selected=beltParts[s.step];clearFilters();refresh();
  });
  document.querySelectorAll("[data-grip]").forEach(b=>b.onclick=()=>{
    s.step=Number(b.dataset.grip);s.pads=false;s.isolated=false;s.emphasize=false;
    s.selected=gripPiece();clearFilters();refresh();
  });
  document.querySelectorAll("[data-shoe]").forEach(b=>b.onclick=()=>{
    s.step=Number(b.dataset.shoe);s.pads=false;s.isolated=false;s.emphasize=false;
    s.hidden.clear();refresh();
  });
  $("display").onchange=e=>{
    s.view=e.target.value;s.isolated=false;s.pads=false;
    if(s.view==="compare")s.dimensions=true;
    if(s.view!=="show"&&selected().mount==="display"){s.selected=s.mark+"-H10";s.emphasize=false;clearFilters();}
    if(isShoes()){
      s.step=0;s.selected="C-WF10-L";s.emphasize=false;s.pose={};s.hidden.clear();clearFilters();
    }
    if(s.view==="show"){s.pose.off=false;s.pose.visor=false;}
    if(s.view==="coverage"||s.view==="compare"){s.pose={};s.hidden.clear();s.emphasize=false;clearFilters();}
    if(["entry","belt","helmet"].includes(s.view)||isGrip()){
      s.step=0;s.selected=s.view==="entry"?"C-G49-L":isGrip()?gripPiece():s.view==="helmet"?helmetPart():beltParts[0];s.emphasize=false;
      s.pose={};s.hidden.clear();clearFilters();
    }
    refresh();
    if(["scan","coverage","compare"].includes(s.view))scene?.viewAt("front");
  };
  $("focus").onclick=()=>{
    if(!isShoes()&&studyModes.includes(s.view))s.view="suit";
    s.emphasize=true;s.isolated=false;s.hidden.delete(s.selected);
    if(selected().movement==="access")s.pose.access=false;
    refresh();
    scene?.viewAt("focus");
  };
  $("flip").onclick=()=>scene?.flip();
  $("rake").onclick=()=>{
    s.rake=!s.rake;press($("rake"),s.rake);scene?.setRake(s.rake);
  };
  $("return-suit").onclick=()=>$("isolate").click();
  $("engraved").onclick=()=>{
    if(s.isolated){dialog("checks");return;}
    s.rake=true;
    $("isolate").click();
    if(matchMedia("(max-width: 940px)").matches)root.scrollIntoView({block:"start"});
  };
  $("isolate").onclick=()=>{
    if(!isShoes()&&studyModes.includes(s.view))s.view="suit";
    s.isolated=!s.isolated;s.hidden.delete(s.selected);s.pads=false;
    if(selected().movement==="access")s.pose.access=false;
    s.emphasize=true;refresh();
  };
  $("hide").onclick=()=>{
    s.isolated=false;s.pads=false;
    if(!isShoes()&&studyModes.includes(s.view))s.view="suit";
    if(s.hidden.has(s.selected))s.hidden.delete(s.selected);
    else s.hidden.add(s.selected);
    refresh();
  };
  $("reset").onclick=()=>{s.hidden.clear();clearFilters();refresh();};
  for(const kind of ["region","find-part","filter-kind","filter-state","filter-finish"]){
    $(kind).addEventListener("input",()=>{renderList();$("parts").scrollTop=0;});
  }
  $("index-filter").onclick=()=>{
    const bar=$("more-filter");
    bar.hidden=!bar.hidden;
    $("index-filter").setAttribute("aria-expanded",String(!bar.hidden));
    $("index-filter").textContent=bar.hidden?"Filter":"Less";
  };
  $("notes").onclick=()=>dialog("note");
  $("show-plate").onclick=()=>dialog("plate");
  $("piece-state").onchange=e=>save(s.selected,{state:e.target.value});
  $("part-details").onclick=()=>dialog("checks");
  $("export").onclick=exportLog;
}
async function getJSON(url){
  const response=await fetch(url,{cache:"no-store"});
  if(!response.ok)throw Error("Connection failed");
  return response.json();
}
async function start(){
  if(local)try{model=await getJSON("/api/assembly");}catch{model=null;}
  if(!model?.parts)model=await getJSON("reference/catalog.json");
  if(model.demo){
    const thumbs=await getJSON("reference/Thumbs.json").catch(()=>null);
    if(thumbs?.grid===10 && thumbs.parts?.join("|")===model.parts.map(p=>p.id).sort().join("|")){
      model.alternateThumbs=thumbs.mark46;
    }
  }
  // Older local reviews used a different body and cannot support this comparison.
  if(model.fitMethod!=="tape"){
    $("fit-open").hidden=$("show-fit").hidden=true;
    $("display").querySelector('[value="compare"]').remove();
  }
  model.hasDisplay=model.parts.some(p=>p.mount==="display");
  if(model.hasDisplay)s.view="show";
  else $("display").querySelector('[value="show"]').remove();
  photo=await setupPhotography(model,s);
  photo.update();
  if(!model.grips)$("display").querySelectorAll('[value^="grip-"]').forEach(el=>el.remove());
  if(!model.helmet)$("display").querySelector('[value="helmet"]').remove();
  if(capFirst())document.querySelectorAll("[data-don]").forEach(el=>{
    el.textContent=["Start","Peel","Lift","Cap","Nape","Off"][Number(el.dataset.don)];
  });
  if(!model.belt)$("display").querySelector('[value="belt"]').remove();
  if(!model.footwear)$("display").querySelector('[value="shoes"]').remove();
  if(!model.approach)$("display").querySelector('[value="entry"]').remove();
  if(model.demo){
    if(local){
      loadProblem="Private fitting unavailable · showing the display model";
      const warning=el("p","The fitted project could not be loaded. Changes here stay in this browser and do not update the workshop log.","notice-fallback");
      warning.setAttribute("role","status");
      root.before(warning);
    }
    $("display").querySelector('[value="scan"]').remove();
    try{progress=JSON.parse(localStorage.getItem("workshop-demo-v1")||"{}");}catch{progress={};}
  }else{
    progress=(await getJSON("/api/progress")).parts;
    $("shop-manual").hidden=!!model.review;
    for(const [title,entries] of books){
      const column=el("section");
      column.append(el("h3",title));
      for(const [id,label] of Object.entries(entries)){
        if(!model.assets.includes(id))continue;
        const open=id.endsWith(".pdf");
        const link=el("a",label+(open?" ↗":" ↓"));
        link.href="/workshop/"+id;
        if(open){link.target="_blank";link.rel="noopener";}
        else link.download=id;
        column.append(link);
      }
      if(column.children.length>1)$("local-files").append(column);
    }
    $("shop-links").hidden=!$("local-files").childElementCount;
    if(model.assets.includes("Fit-check.pdf")){
      const next=$("next-link");
      next.href="/workshop/Fit-check.pdf";next.target="_blank";next.rel="noopener";
      next.textContent="Open fitting packet ↗";
    }
    $("local-disclaimer").textContent=model.review?"Current study · For private paper and fit review. Hardware, loaded motion and release trials are pending.":"Private fitting · "+model.revision+" · The base suit follows the fitting form. Arm and shoe profiles need a paper trial. Check the paper fit and practice the release before printing complete sections.";
  }
  model.parts.sort((a,b)=>regions.indexOf(a.region)-regions.indexOf(b.region)||a.id.localeCompare(b.id));
  cells=new Map(model.parts.map(p=>p.id).sort().map((id,i)=>[id,i]));
  model.footwear?.addedParts.sort((a,b)=>a.side.localeCompare(b.side)||a.id.localeCompare(b.id));
  registry=new Map([...model.parts,...(model.footwear?.addedParts??[])].map(p=>[p.id,p]));
  for(const area of regions)$("region").add(new Option(area,area));
  for(const [value,name] of Object.entries(finishLabels))$("filter-finish").add(new Option(name,value));
  if(model.review){
    const banner=el("p","Shape review · The log is live. Print files will return after validation.","notice-fallback");
    banner.setAttribute("role","status");
    $("build").prepend(banner);
    $("model-mode").title=banner.textContent;
  }
  if(!model.demo&&!model.review)production=setupPrinting(model,{mark:()=>s.mark,select:go,getState,getFinish,shortTime});
  connect();
  showFitChecks();
  refresh();
  root.querySelector(".inspector").setAttribute("aria-busy","false");
  try{
    scene=await loadScene($("viewport"),model,{pick:id=>select(id,true),hover:hint,camera:cameraMark,scale:photo.scale});
    if(!scene.hasEntry)$("display").querySelector('[value="entry"]')?.remove();
    scene.reveal(Number($("fit-reveal").getAttribute("aria-valuenow")));
    scene.change(s);
    if(photo.current()&&photo.current()!=="hero")scene.viewAt(photo.current());
    $("loading").hidden=true;
    root.dataset.mode="3d";
  }catch(e){
    console.error("3D view could not be loaded",e);
    root.dataset.mode="still";
    $("show-fit").hidden=$("show-layers").hidden=true;
    photo.update();
    $("loading").hidden=true;
    loadProblem="3D unavailable · use the part index";
    explain(loadProblem);
  }
}
start().catch(e=>{
  console.error(e);
  $("loading").textContent="Couldn’t read this assembly. Reload or use the build files below.";
});
