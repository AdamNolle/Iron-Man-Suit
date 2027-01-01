// Blender writes lens, framing and viewpoint with each set of Cycles stills.
// Use that exact projection in the interactive camera so a visible part can be
// picked straight through the photograph, even when the viewport changes size.
const $=id=>document.getElementById(id);
const names={hero:"Studio",portrait:"Portrait",helmet:"Helmet",rear:"Rear",front:"Front",back:"Back"};
const labels={hero:"Full assembly",portrait:"Upper body",helmet:"Faceplate",rear:"Rear three-quarter view",front:"Front view",back:"Back view"};
export const closeups={
  "reactor": {
    "view": "Reactor",
    "name": "Reactor",
    "id": "C-R03"
  },
  "yoke": {
    "view": "Yoke",
    "name": "Shoulder",
    "id": "C-S01-L"
  },
  "hinge": {
    "view": "Hinge",
    "name": "Hinge",
    "id": "C-G44-L"
  },
  "cuff": {
    "view": "Cuff",
    "name": "Cuff",
    "id": "C-F05-L"
  },
  "glove": {
    "view": "Glove",
    "name": "Hand",
    "id": "C-D01-L"
  },
  "waist": {
    "view": "Waist",
    "name": "Belt",
    "id": "C-P01"
  },
  "knee": {
    "view": "Knee",
    "name": "Knee",
    "id": "C-K01-L"
  },
  "boot": {
    "view": "Boot",
    "name": "Boot",
    "id": "C-O03-L"
  },
  "backDetail": {
    "view": "BackDetail",
    "name": "Spine",
    "id": "C-B01-L"
  }
};
for(const [key,detail] of Object.entries(closeups)){
  names[key]=detail.view;
  labels[key]=detail.name;
}
const isDetail=key=>["portrait","helmet"].includes(key)||Object.hasOwn(closeups,key);
export async function setupPhotography(model,state) {
  const root=$("assembly"), image=$("still"), source=$("source-view");
  const base=model.demo?"reference/":"/workshop/";
  const available=name=>model.demo||model.assets.includes(name);
  const cameras={};
  if(available("Cameras.json")){
    try{
      const response=await fetch(base+"Cameras.json",{cache:"no-store"});
      if(response.ok){
        const spec=await response.json();
        for(const [id,name] of Object.entries(names)){
          const c=spec[name];
          if(!c||!["yaw","height","center","depth","tilt","ratio"].every(k=>Number.isFinite(c[k]))||
            c.height<=0||c.ratio<=0||c.depth<=0)continue;
          if(![c.x??0,c.forward??0].every(Number.isFinite))continue;
          if(["43","46"].every(mark=>available(name+"-"+mark+".webp")))cameras[id]=c;
        }
      }
    }catch{ /* Interactive inspection is independent of offline rendering. */ }
  }
  const menu=$("detail-view");
  for(const [key,detail] of Object.entries(closeups)){
    if(cameras[key])menu.add(new Option(detail.name,key));
  }
  let angle="hero",enabled=true,zoom=1;
  model.cameras=cameras;
  const validPose=()=>state.view===(model.hasDisplay?"show":"suit")&&!state.isolated&&!state.pads&&
      !state.emphasize&&!state.hidden.size&&!Object.values(state.pose).some(Boolean);
  const show=on=>{
    root.classList.toggle("photographic",on);
    root.classList.toggle("photo-detail",on&&isDetail(angle));
    root.classList.toggle("full-set",on&&image.dataset.scene==="stage");
    image.hidden=!on;
    $("ray").setAttribute("aria-pressed",String(on));
    $("live").setAttribute("aria-pressed",String(!on && state.view!=="compare"));
  };
  let pending="";
  function update(){
    const fallback=root.dataset.mode==="still";
    const active=enabled&&cameras[angle]&&(validPose()||fallback);
    menu.parentElement.hidden=menu.options.length===1||state.isolated||["entry","shoes","scan","compare","belt","grip-left","grip-right"].includes(state.view);
    menu.value=Object.hasOwn(closeups,angle)?angle:"";
    menu.classList.toggle("is-active",!!menu.value);
    const name=active?names[angle]:fallback?(cameras.hero?"Studio":"Front"):null;
    source.hidden=!cameras.hero||state.isolated||["entry","shoes","belt","grip-left","grip-right"].includes(state.view)||fallback;
    root.querySelectorAll("[data-photo]").forEach(b=>{b.hidden=!cameras[b.dataset.camera]||state.isolated||["entry","shoes","belt","grip-left","grip-right"].includes(state.view)||state.view==="scan"||state.view==="compare";});
    root.classList.toggle("close-shot",!!cameras[angle]&&isDetail(angle)&&!state.isolated);
    if(!name){
      pending="";
      show(false);
      return;
    }
    const shot=cameras[angle];
    const room=shot?.room;
    const frame=name==="Studio"?"Stage":"Stage"+name;
    const stage=room && root.classList.contains("showroom") && available(frame+"-"+state.mark+".webp")
      && Number.isFinite(room.overscan)&&room.overscan>=1&&room.overscan<=2&&room.aspect>1&&room.aspect<4;
    const file=base+(stage?frame:name)+"-"+state.mark+".webp";
    image.dataset.scene=stage?"stage":"paper";
    if(stage){
      image.style.setProperty("--set-over",String(room.overscan));
      image.style.setProperty("--set-aspect",String(room.aspect));
    }
    image.alt=(labels[angle]||"Assembly")+" of Mark "+state.mark+" · Blender Cycles · "+(cameras[angle]?.stance?"relaxed stance":"fitting position")+" · display eye inserts";
    image.style.setProperty("--film-ratio",String(cameras[angle]?.ratio??.54));
    image.style.transform="scale("+zoom+")";
    if(pending===file)return;
    pending=file;
    show(false);
    image.onload=()=>{if(pending===file&&image.naturalWidth)show(true);};
    image.onerror=()=>{
      if(pending!==file)return;
      pending="";show(false);
      if(stage){delete shot.room;update();}
    };
    image.src=file;
    if(image.complete&&image.naturalWidth)show(true);
  }
  function camera(id){
    if(id==="home")id="hero";
    angle=id;
    zoom=1;
    update();
  }
  function scale(factor){
    zoom=factor;
    image.style.transform="scale("+factor+")";
  }
  function live(){
    enabled=false;
    update();
  }
  function reset(id="hero"){
    enabled=true;
    camera(cameras[id]?id:"hero");
    return angle;
  }
  return {camera,update,scale,live,reset,current:()=>angle};
}
