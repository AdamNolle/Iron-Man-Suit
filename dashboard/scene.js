import * as T from "./vendor/viewer.js";

const orbit = (angle, pitch) => new T.Vector3(
  Math.sin(angle)*Math.cos(pitch), Math.sin(pitch), Math.cos(angle)*Math.cos(pitch)
);
const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
const cameraHeadings={hero:-.33,front:0, left:Math.PI/2, back:Math.PI, right:-Math.PI/2};
import {studioLights,finish,contactLight,inspectionFinish,opticalEffects} from "./studio.js";

export async function loadScene(host,data,callbacks) {
  const canvas=host.querySelector("canvas");
  const renderer = new T.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:false,powerPreference:"high-performance"});
  // Supersample low-DPI screens for the narrow bevels and lacing holes.
  const density=Math.min(Math.max(window.devicePixelRatio||1,1.45),2);
  renderer.setPixelRatio(density);
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=.96;
  renderer.outputColorSpace=T.SRGBColorSpace;
  const scene=new T.Scene();
  const flat=new T.OrthographicCamera(-1,1,1,-1,.01,14);
  const portrait=new T.PerspectiveCamera(34,1,.01,14);
  let camera=portrait, studio=true;
  const lights=studioLights(renderer,scene);
  let bay=host.closest("#assembly")?.classList.contains("showroom")??true;
  function lighting(enabled){bay=enabled;frame()}
  const loader=new T.GLTFLoader().setMeshoptDecoder(T.MeshoptDecoder);
  const base=data.demo?"reference/":"/workshop/";
  const names=data.demo&&data.meshFiles?.length?[...data.meshFiles]:[data.demo?"shells.glb":"armor.glb"];
  const trainers=new Set(data.footwear?.excludedPartIds);
  if(data.footwear)names.push(data.demo?"Footwear.glb":"Footwear/Footwear.glb");
  const [assemblies,forms,cords]=await Promise.all([
    Promise.all(names.map(n=>loader.loadAsync(base+n))),
    loader.loadAsync(base+(data.demo?"stock":"forms")+".glb"),
    loader.loadAsync(base+"cords.glb"),
  ]);
  const alternate=new Map();
  cords.scene.traverse(obj=>{
    if(obj.isMesh){
      obj.geometry.computeBoundingBox();
      alternate.set(obj.name,obj.geometry);
    }
  });
  scene.add(...assemblies.map(asset=>asset.scene),forms.scene);
  const gauging=inspectionFinish();
  const scale=host.parentElement.querySelector("#scale");
  const lookup=new Map([...data.parts,...(data.footwear?.addedParts??[])].map(p=>[p.id,p]));
  const pieces=new Map(), bodies=new Map(), drapes=new Map();
  const stance=new Map(Object.entries(data.presentation?.matrices??{}).map(([id,m])=>[id,new T.Matrix4().set(...m.flat())]));
  let lastState,usingStance=false,shoePhase=-1;
  for(const armor of assemblies)armor.scene.traverse(obj=>{
    if(!obj.isMesh)return;
    const part=lookup.get(obj.name);
    if(!part) throw Error("Unknown item in assembly "+obj.name);
    if(["web-end","textile","toe-knit","rib-strap"].includes(part.mount)&&obj.material.map){
      // Color, roughness and the open edge details come from the garment chart.
      // Independent copies keep selection and isolation local to one glove.
      obj.material=obj.material.clone();
      obj.material.map.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
      obj.material.side=T.DoubleSide;
    }else obj.material=finish(part,data.colors);
    obj.userData.paint=obj.material;
    obj.userData.base=obj.material.emissive.getHex();
    obj.userData.part=part;
    obj.castShadow=part.finish!=="Ice";
    obj.receiveShadow=true;
    // The precomputed neutral light field has no physical correspondence on bent cloth.
    if(part.mount!=="textile" || part.printable)contactLight(obj);
    obj.geometry.computeBoundingBox();
    obj.matrixAutoUpdate=false;
    obj.userData.closed=obj.matrix.clone();
    if(part.movement==="cord"){
      obj.userData.original=obj.geometry;
      obj.userData.open=alternate.get(part.id);
      if(!obj.userData.open) throw Error("Missing open run for "+part.id);
    }
    pieces.set(part.id,obj);
  });
  // Dorsal ribbon is fitted through both slots and follows its finger plate.
  // Keep it out of isolated print inspection and the selectable part count.
  const ribbons=data.ribbonTabs;
  const web=new T.MeshStandardMaterial({color:0x731929,roughness:.72,metalness:.04});
  for(const [key,row] of Object.entries(ribbons?.bridges??{})){
    const owner=pieces.get(key);
    if(owner?.userData.part.mount!=="digit")throw Error("Unknown finger tab "+key);
    const geo=new T.BufferGeometry();
    geo.setAttribute("position",new T.Float32BufferAttribute(row.verticesMm.flatMap(([x,y,z])=>[.001*x,.001*z,-.001*y]),3));
    geo.setIndex(ribbons.triangles.flat());
    geo.computeVertexNormals();
    const tab=new T.Mesh(geo,web);
    tab.name="Ribbon "+key;
    owner.add(tab);
    owner.userData.ribbon=tab;
  }
  forms.scene.traverse(obj=>{
    if(!obj.isMesh)return;
    if(obj.name.startsWith("Cloth_")){
      const key=obj.name.slice(6);
      const sleeve=pieces.get(key);
      if(!sleeve)throw Error("Missing sleeve "+key);
      obj.geometry.computeBoundingBox();
      drapes.set(key,{relaxed:obj.geometry,rest:sleeve.geometry});
      obj.visible=false;
      return;
    }
    if(["Stance","Neutral"].includes(obj.name) && obj.material.map){
      obj.material.map.anisotropy=Math.min(8,renderer.capabilities.getMaxAnisotropy());
      obj.material.side=T.DoubleSide;
    }else{
      obj.material=new T.MeshStandardMaterial({color:obj.name==="Reference"?0x81796d:0x171922,metalness:.04,roughness:.78,side:T.DoubleSide});
    }
    obj.castShadow=obj.receiveShadow=true;
    obj.userData.paint=obj.material;
    bodies.set(obj.name,obj);
  });
  if(pieces.size!==lookup.size)throw Error("Part count mismatch.");
  // Match the ray survey's neutral classification. The head form extends up
  // from the lowest helmet edge and is limited to the central 304 mm.
  const optics=opticalEffects(scene,pieces);
  const flatInk=color=>new T.MeshBasicMaterial({color,side:T.DoubleSide,toneMapped:false});
  const layer={print:flatInk(0x952930),soft:flatInk(0x286c75),base:flatInk(0xe0a441)};
  const chin={value:0};
  layer.base.onBeforeCompile=shader=>{
    shader.uniforms.chin=chin;
    shader.uniforms.headInk={value:new T.Color(0x363d48)};
    shader.vertexShader="varying vec2 layerXY;\n"+shader.vertexShader.replace(
      "#include <project_vertex>",
      "#include <project_vertex>\nlayerXY = (modelMatrix * vec4(transformed, 1.0)).xy;");
    shader.fragmentShader="varying vec2 layerXY; uniform float chin; uniform vec3 headInk;\n"+shader.fragmentShader.replace(
      "#include <color_fragment>",
      "#include <color_fragment>\nif(layerXY.y >= chin && abs(layerXY.x) < 0.152) diffuseColor.rgb = headInk;");
  };
  const probe=new T.Raycaster(),target=new T.Vector3();
  let zoom=1, heading=cameraHeadings.hero, pitch=-.063, span=2.06, aspect=1;
  let lens=data.cameras?.hero;
  function preset(id){
    lens=data.cameras?.[id];
    studio=lens?lens.perspective:["hero","home"].includes(id);
    heading=lens?lens.yaw*Math.PI/180:cameraHeadings[id]??cameraHeadings.hero;
    pitch=lens?Math.atan(lens.tilt):studio?-.063:0;
  }
  preset("hero");
  let selected,isolated=false,view="suit",mark="46",pivot={},focusMode=false,emphasize=false;
  let visible=[],hoverId=null, pending=false, annotations=[];
  const dots=new T.MeshBasicMaterial({color:0xff6627,depthTest:false});
  const bounds=(obj)=>obj.geometry.boundingBox.clone().applyMatrix4(obj.matrixWorld);
  const getCenter=(obj)=>bounds(obj).getCenter(new T.Vector3());
  const focused=()=>pieces.get(selected);
  const pointer=host.querySelector(".part-flag");
  function frame(){
    if(!pending){
      pending=true;
      requestAnimationFrame(draw);
    }
  }
  function flip(){
    if(!isolated)return;
    callbacks.camera(null);
    heading+=Math.PI;pitch=-pitch;frame();
  }
  function setRake(on){
    const obj=focused();
    if(!isolated||!obj)return;
    obj.material=on?gauging:obj.userData.paint;
    frame();
  }
  // Use a single camera and one registered fitting form for both halves.
  // Draw only the garment a second time. Scissoring keeps its edges matched
  // at all zoom levels, including fractional device pixel ratios.
  const cloth=new T.MeshStandardMaterial({color:0x526574,roughness:.69,metalness:.07,side:T.DoubleSide});
  let split=50;
  function reveal(value){
    split=Math.min(100,Math.max(0,value));
    frame();
  }
  const bufferSize=new T.Vector2();
  function drawComparison(){
    renderer.getDrawingBufferSize(bufferSize);
    const px=renderer.getPixelRatio(), seam=Math.round(bufferSize.x*split/100);
    const w=bufferSize.x,h=bufferSize.y/px;
    const form=bodies.get(usingStance?"Stance":"Neutral");
    const keep=form?.material;
    renderer.setScissorTest(true);
    try{
      if(seam){
        renderer.setScissor(0,0,seam/px,h);
        renderer.render(scene,camera);
      }
      if(seam<w){
        for(const armor of assemblies)armor.scene.visible=false;
        if(form)form.material=cloth;
        renderer.setScissor(seam/px,0,(w-seam)/px,h);
        renderer.render(scene,camera);
      }
    }finally{
      for(const armor of assemblies)armor.scene.visible=true;
      if(form)form.material=keep;
      renderer.setScissorTest(false);
    }
  }
  // Read the assembled geometry in its active pose. Rotating each part's
  // original box would overstate spans, particularly across the fingers.
  const measured=new WeakMap();
  const guides=host.querySelector("#drawing-lines");
  const sheet=document.getElementById("dimensions");
  let assemblyBox,formBox;
  function exactBox(mesh){
    const previous=measured.get(mesh);
    if(previous?.geometry===mesh.geometry && previous.matrix.equals(mesh.matrixWorld))return previous.box;
    const box=new T.Box3().setFromObject(mesh,true);
    measured.set(mesh,{geometry:mesh.geometry,matrix:mesh.matrixWorld.clone(),box});
    return box;
  }
  function dimensions(){
    assemblyBox=formBox=null;
    if(!sheet || sheet.hidden || !guides || view!=="compare" || isolated)return;
    const body=bodies.get(usingStance?"Stance":"Neutral");
    if(!body)return;
    formBox=exactBox(body);
    assemblyBox=formBox.clone();
    for(const obj of visible)assemblyBox.union(exactBox(obj));
    const mm=(row,label,box)=>{
      const cells=sheet.querySelector("#"+row).cells;
      cells[0].textContent=label;
      const size=box.getSize(new T.Vector3());
      [size.y,size.x,size.z].forEach((value,i)=>cells[i+1].textContent=String(Math.round(value*1000)));
    };
    const mode=usingStance?"Relaxed stance":"Fitting stance";
    sheet.querySelector("#dimensions-source").textContent=data.demo?"Sample geometry":"Local fitting";
    sheet.querySelector("#pose-source").textContent=mode+" · "+(lastState.hidden.size?"Visible parts only":"Assembled spans");
    mm("base-dim","Base suit",formBox);
    mm("armor-dim","Mk "+mark,assemblyBox);
    const obj=focused();
    sheet.querySelector("#part-dim").hidden=!obj?.visible;
    if(obj?.visible)mm("part-dim",selected,exactBox(obj));
    sheet.querySelector("#measured-part").textContent=obj?.visible?obj.userData.part.name+" · in place":"Selected part hidden";
  }
  function drawingLines(){
    if(!guides)return;
    guides.hidden=true;
    if(!assemblyBox || sheet.hidden || camera!==flat || Math.abs(pitch)>.0001 || Math.abs(Math.sin(2*heading))>.0001)return;
    const bodyOnly=split===0;
    const box=bodyOnly?formBox:assemblyBox;
    const a=box.min.clone().project(camera),b=box.max.clone().project(camera);
    const w=canvas.clientWidth,h=canvas.clientHeight;
    const y=h*(1-b.y)/2,boot=h*(1-a.y)/2;
    const left=w*(1+Math.min(a.x,b.x))/2,right=w*(1+Math.max(a.x,b.x))/2;
    const label=bodyOnly?"Base":"Mk "+mark;
    const height=guides.querySelector("#span-height"),across=guides.querySelector("#span-width");
    const size=box.getSize(new T.Vector3());
    const side=Math.abs(Math.cos(heading))<.5;
    const vertical=right+Math.min(55,(w-right)*.25);
    const horizontal=y-20;
    // Reserve the edges for camera controls and limit annotations to
    // orthographic axis views. Free orbit still has the numeric table.
    height.hidden=vertical>w-86 || y<10 || boot>h-14 || w<490;
    across.hidden=y<(w<700?151:49) || left<84 || right>w-68;
    if(height.hidden && across.hidden)return;
    guides.hidden=false;
    if(!height.hidden){
      Object.assign(height.style,{left:vertical+"px",top:y+"px",height:(boot-y)+"px"});
      height.firstElementChild.textContent=label+"   "+Math.round(1000*size.y)+" mm";
    }
    if(!across.hidden){
      Object.assign(across.style,{left:left+"px",top:horizontal+"px",width:(right-left)+"px"});
      across.firstElementChild.textContent=Math.round(1000*(side?size.z:size.x))+" mm";
    }
  }
  function draw(){
    pending=false;
    const half=span/(2*zoom);
    camera=studio && !focusMode && !isolated && !["scan","coverage","compare","entry","shoes","belt","helmet","grip-left","grip-right"].includes(view)?portrait:flat;
    let distance=4;
    if(camera===flat){
      camera.left=-half*aspect;camera.right=half*aspect;camera.top=half;camera.bottom=-half;
    }else{
      distance=lens?lens.depth*Math.hypot(1,lens.tilt):3.55;
      camera.fov=2*Math.atan(half/distance)*180/Math.PI;
      camera.aspect=aspect;
    }
    camera.near=Math.max(.021,distance-half*1.34-1.25);
    camera.position.copy(target).addScaledVector(orbit(heading,pitch),distance);
    camera.lookAt(target);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    const closeup=span/zoom<1.92 || focusMode || isolated;
    host.classList.toggle("closeup",closeup);
    const showFloor=!closeup&&Math.abs(pitch)<.29&&["suit","show","armor"].includes(view);
    lights.set(bay,showFloor);
    optics(camera,!isolated&&["suit","show","armor"].includes(view)&&!pivot.visor&&!pivot.off,showFloor&&bay);
    if(view==="compare"&&!isolated)drawComparison();
    else renderer.render(scene,camera);
    drawingLines();
    if(isolated){
      const mmPerPixel=2*half*1000/Math.max(1,canvas.clientHeight);
      const goal=mmPerPixel*(canvas.clientWidth<560?64:90);
      const decade=10**Math.floor(Math.log10(goal));
      const n=[5,2,1].find(v=>v*decade<=goal)??1;
      const width=n*decade;
      scale.style.width=(width/mmPerPixel).toFixed(2)+"px";
      scale.firstElementChild.textContent=+width.toPrecision(3)+" mm";
    }
    const obj=focused();
    const show=obj?.visible && emphasize && !isolated;
    pointer.hidden=!show;
    if(show){
      const xy=getCenter(obj).project(camera);
      const left=(xy.x+1)*50, top=(1-xy.y)*50;
      pointer.hidden=left<1 || left>99 || top<1 || top>99 || (view==="compare" && left>=split);
      pointer.style.left=left+"%";
      pointer.style.top=top+"%";
      pointer.classList.toggle("opposite",left>58);
      pointer.querySelector("span").textContent=selected;
    }
    host.classList.toggle("on-ground",!isolated && !focusMode && view!=="scan" && view!=="coverage" &&
        !["entry","shoes","belt","helmet","grip-left","grip-right"].includes(view) && zoom===1 && Math.abs(pitch)<.35);
  }
  function reset(){
    const raw=view==="scan";
    zoom=1;
    callbacks.scale?.(zoom);
    if(view==="shoes"&&!isolated){
      const box=new T.Box3();
      for(const mesh of visible)box.union(bounds(mesh));
      if(box.isEmpty())return;
      box.getCenter(target);
      const size=box.getSize(new T.Vector3());
      const width=Math.hypot(size.x,size.z);
      span=shoePhase===3?Math.max(2.53,1.21/aspect):Math.max(.57,size.y*1.8,width*1.12/aspect);
      focusMode=false;
      return;
    }
    if(lastState?.grip && !isolated){
      const sign=view==="grip-left"?1:-1;
      const close=lastState.step>=4;
      target.set(sign*(close?.055:.12),close?1.61:1.35,close?.186:.095);
      span=close?Math.max(.89,.93/aspect):Math.max(1.49,1.38/aspect);
      focusMode=false;
      return;
    }
    if(view==="helmet"&&!isolated){
      const part=pieces.get("C-H03-L");
      part.geometry.boundingBox.clone().applyMatrix4(part.userData.closed).getCenter(target);
      target.set(0,target.y-.015,.07);
      span=Math.max(1.01,1.02/aspect);
      focusMode=false;
      return;
    }
    if(view==="belt"){
      target.fromArray(data.belt.center);
      span=Math.max(1.04,1.39/aspect);
      focusMode=false;
      return;
    }
    if(view==="compare" && !isolated){
      target.set(0,.936,0);
      span=Math.max(2.38,1.36/aspect);
      focusMode=false;
      return;
    }
    if(lens&&!raw&&view!=="entry"&&!isolated){
      target.set(lens.x??0,lens.center,lens.forward??0);
      span=lens.height*Math.max(1,lens.ratio/aspect);
      focusMode=false;
      return;
    }
    span=view==="entry"?Math.max(2.44,2.52/aspect):raw?Math.max(2.13,2.09/aspect):Math.max(2.09,1.12/aspect);
    target.set(0,view==="entry"?.94:.91,view==="entry"?-.1:0);
    focusMode=false;
  }
  function fitObject(){
    const obj=focused();
    if(!obj.visible)return;
    const box=bounds(obj), sphere=box.getBoundingSphere(new T.Sphere());
    target.copy(sphere.center);
    zoom=1;
    span=clamp(sphere.radius*(isolated?2.7:4.3)*Math.max(1,1/aspect),.05,2.1);
    focusMode=true;
  }
  function resize(){
    const {width,height}=canvas.getBoundingClientRect();
    if(!width || !height)return;
    aspect=width/height;
    const dpi=Math.max(1,Math.min(density,Math.sqrt(3600000/(width*height))));
    if(Math.abs(renderer.getPixelRatio()-dpi)>.03)renderer.setPixelRatio(dpi);
    renderer.setSize(width,height,false);
    if(focusMode)fitObject();
    else reset();
    frame();
  }
  function orientPart(obj,step){
    const p=obj.userData.part;
    const key=p.movement==="wing"?"wing-"+p.side:p.movement;
    obj.matrix.copy(obj.userData.closed);
    const cloth=drapes.get(p.id);
    const anchor=p.optional?"C-O09-"+p.id.slice(-1):p.id;
    const transform=stance.get(data.presentation?.groups[anchor]);
    if(p.optional && view==="shoes" && step===1 && !isolated){
      const [x,y,z]={
        WF01:[0,-55,-37], WF02:[0,-55,43], WF10:[0,71,60], WF11:[0,31,-82],
        WF12:[-75,40,-8], WF13:[77,40,-8], WF14:[0,136,-20], WF15:[-61,-44,0],
        WF16:[61,-44,0], WF17:[0,29,123]
      }[p.id.split("-")[1]];
      obj.matrix.premultiply(new T.Matrix4().makeTranslation((p.side==="left"?1:-1)*(x+50)/1000,y/1000,z/1000));
    }
    if(cloth)obj.geometry=usingStance?cloth.relaxed:cloth.rest;
    else if(usingStance && transform)obj.matrix.premultiply(transform);
    if(pivot[p.movement] && data.poses[key])obj.matrix.premultiply(new T.Matrix4().set(...data.poses[key].flat()));
    if(p.movement==="cord")obj.geometry=pivot.wing?obj.userData.open:obj.userData.original;
    if(lastState.helmet && p.region==="Helmet"){
      const delta=lastState.helmet[data.helmet.rear.includes(p.id)?"nape":"cap"];
      if(delta)obj.matrix.premultiply(new T.Matrix4().makeTranslation(...delta));
    }
    const g=lastState.grip;
    const move=g?g.position[g.groups[p.id]]:lastState.belt?.position[p.id];
    if(move)obj.matrix.premultiply(new T.Matrix4().set(...move.flat()));
    if(view==="entry"){
      const {back,rise,grips}=data.approach.frames[step];
      const worn=data.approach.onShirt.includes(p.id);
      const [x,y,z]=grips[p.id]??[0,0,0];
      obj.matrix.elements[12]+=x/1000;
      obj.matrix.elements[13]+=(z-(worn?0:rise))/1000;
      obj.matrix.elements[14]-=(y+(worn?back:0))/1000;
    }
    obj.matrixWorldNeedsUpdate=true;
  }
  function change(s){
    lights.pose();
    lastState=s;
    const old=selected, one=isolated, previous=view, oldMark=mark;
    const gripZoom=s.grip && (s.step>=4)!==host.classList.contains("grip-close");
    host.classList.toggle("grip-close",!!s.grip && s.step>=4);
    ({selected,isolated,view,mark,emphasize}=s);
    const entry=view==="entry";
    const footwear=view==="shoes", changeShoe=footwear&&shoePhase!==s.step;
    shoePhase=footwear?s.step:-1;
    const phase=entry?data.approach.frames[s.step]:null;
    pivot=entry?{wing:true}:s.belt||s.grip||s.helmet?{}:s.pose;
    if(!isolated && (one || previous!==view || changeShoe)){
      if(footwear){lens=null;heading=shoePhase===3?-.42:shoePhase===1?-.84:-.72;pitch=shoePhase===3?.055:.43;callbacks.camera(null);}
      else if(entry){lens=null;heading=2.38;pitch=.135;callbacks.camera(null);}
      else if(s.grip){lens=null;heading=view==="grip-left"?.47:-.47;pitch=.11;callbacks.camera(null);}
      else if(s.helmet){lens=null;heading=1.41;pitch=.07;callbacks.camera(null);}
      else if(s.belt){lens=null;heading=.84;pitch=.48;callbacks.camera(null);}
      else if(view==="coverage" || view==="compare"){lens=null;heading=0;pitch=0;callbacks.camera("front");}
      else if(one || ["entry","coverage","compare","shoes","scan","belt","helmet","grip-left","grip-right"].includes(previous)){preset("hero");callbacks.camera("hero");}
    }
    usingStance=(shoePhase===3 || view==="compare" || (view==="show" && !!lens?.stance)) &&
      stance.size>0 && bodies.has("Stance") && !isolated && !s.pads && !Object.values(pivot).some(Boolean);
    const layers=view==="coverage"&&!isolated;
    if(layers)chin.value=Infinity;
    visible=[];
    for(const obj of pieces.values()){
      const p=obj.userData.part,chosen=p.id===selected;
      obj.visible=(p.mark==="Common"||p.mark===mark) && view!=="scan" &&
        (footwear?p.optional||(!trainers.has(p.id)&&(shoePhase===3||shoePhase===2&&p.region==="Boots")):!p.optional) &&
        (p.mount!=="display" || view==="show") &&
        (!s.helmet || p.region!=="Helmet" || (data.helmet.rear.includes(p.id)?s.helmet.nape:s.helmet.cap)) &&
        (!s.grip || p.printable) &&
        (!s.belt || (s.belt.regions.includes(p.region)&&!s.belt.hidden.includes(p.id))) &&
        (!entry || data.approach.regions.includes(p.region)) &&
        !(pivot.off && p.movement==="visor" && p.mount!=="lift-arm") &&
        (isolated?chosen:!s.hidden.has(p.id)&&!(p.movement==="access" && pivot.access));
      obj.material=obj.userData.paint;
      if(layers && p.region==="Helmet" && (p.mark===mark||p.mark==="Common") && p.mount!=="display"){
        const lowest=obj.geometry.boundingBox.clone().applyMatrix4(obj.userData.closed).min.y;
        chin.value=Math.min(chin.value,lowest);
      }
      if(!obj.visible)continue;
      orientPart(obj,s.step);
      const shaded=["show","suit","compare"].includes(view) && !isolated && !s.hidden.size && !pivot.wing && !pivot.access && !pivot.visor && !pivot.off;
      obj.userData.light?.value.set(shaded&&mark==="43"?1:0,shaded&&mark==="46"?1:0);
      if(obj.userData.trimMark)obj.userData.trimMark.value=Number(mark);
      visible.push(obj);
      const ghost=(view==="ghost" && !chosen && !isolated);
      if(obj.userData.ribbon)obj.userData.ribbon.visible=!layers&&!ghost&&!isolated;
      obj.material.opacity=ghost?.15:1;
      obj.material.transparent=ghost;
      obj.material.depthWrite=!ghost;
      obj.material.emissive.setHex(chosen&&emphasize&&!isolated?0x922908:obj.userData.base);
      if(layers)obj.material=p.printable?layer.print:layer.soft;
      if(isolated&&s.rake)obj.material=gauging;
    }
    for(const [name,obj] of bodies){
      obj.visible=!isolated && name===(view==="scan"?"Reference":phase?.form??(usingStance?"Stance":"Neutral")) && s.body;
      obj.material=layers?layer.base:obj.userData.paint;
      obj.position.z=-(phase?.back??0)/1000;
    }
    scene.updateMatrixWorld(true);
    dimensions();
    for(const dot of annotations)scene.remove(dot);
    if(annotations.length)annotations[0].geometry.dispose();
    annotations=[];
    if(s.pads && focused()?.visible){
      const rad=bounds(focused()).getSize(new T.Vector3()).length()*.015;
      const marker=new T.SphereGeometry(clamp(rad,.0012,.005),12,8);
      for(const pad of (lookup.get(selected).pads??[])){
        const [x,y,z]=pad.point;
        const dot=new T.Mesh(marker,dots);
        dot.position.set(x/1000,z/1000,-y/1000).applyMatrix4(focused().matrixWorld);
        dot.renderOrder=999;
        scene.add(dot);
        annotations.push(dot);
      }
    }
    if(isolated){
      if(!one || old!==selected || mark!==oldMark){
        callbacks.camera(null);
        const c=getCenter(focused());
        heading=Math.atan2(c.x,c.z)+.08;
        if(lookup.get(selected).region==="Helmet" && Math.abs(c.x)<.04)heading=-.27;
        pitch=.18;
        fitObject();
      }
    }else if(one || previous!==view || gripZoom || changeShoe){
      reset();
    }else if(focusMode)fitObject();
    frame();
  }
  function pick(e){
    const r=canvas.getBoundingClientRect();
    if(view==="compare" && !isolated && (e.clientX-r.left)*100>=r.width*split)return;
    probe.setFromCamera(new T.Vector2(((e.clientX-r.left)/r.width)*2-1,1-((e.clientY-r.top)/r.height)*2),camera);
    const hit=probe.intersectObjects(visible,false)[0];
    if(!hit)return;
    const body=[...bodies.values()].find(item=>item.visible);
    if(body && view!=="ghost"){
      const bodyHit=probe.intersectObject(body,false)[0];
      if(bodyHit && bodyHit.distance+.001<hit.distance)return;
    }
    return hit.object.userData.part;
  }
  function moveZoom(factor){
    zoom=clamp(zoom*factor,.62,16);
    callbacks.scale?.(zoom);
    frame();
  }
  function rotate(dx,dy,pan){
    callbacks.camera(null);
    if(pan){
      const d=span/(zoom*canvas.clientHeight);
      target.addScaledVector(new T.Vector3().setFromMatrixColumn(camera.matrixWorld,0),-dx*d);
      target.addScaledVector(new T.Vector3().setFromMatrixColumn(camera.matrixWorld,1),dy*d);
    }else{
      heading-=dx*.009;
      pitch=clamp(pitch+dy*.007,-1.45,1.45);
    }
    frame();
  }
  let down=null;
  canvas.addEventListener("pointerdown",e=>{
    if(!e.isPrimary || e.button>1)return;
    down={x:e.clientX,y:e.clientY,id:e.pointerId,moved:0,pan:e.shiftKey||e.button===1};
    canvas.setPointerCapture(e.pointerId);
    canvas.focus({preventScroll:true});
    canvas.style.cursor="grabbing";
  });
  canvas.addEventListener("pointermove",e=>{
    if(down && down.id===e.pointerId){
      let x=e.clientX-down.x, y=e.clientY-down.y;
      down.moved+=Math.abs(x)+Math.abs(y);
      if(down.moved>3)rotate(x,y,down.pan);
      down.x=e.clientX;
      down.y=e.clientY;
    }else if(!down && e.pointerType==="mouse"){
      const part=pick(e);
      if(part?.id!==hoverId){
        canvas.style.cursor=part?"pointer":"grab";
        hoverId=part?.id;
        callbacks.hover(part);
      }
    }
  });
  canvas.addEventListener("pointerleave",()=>{callbacks.hover();hoverId=null;});
  canvas.addEventListener("pointercancel",()=>{down=null;canvas.style.cursor="grab";});
  canvas.addEventListener("pointerup",e=>{
    if(!down||down.id!==e.pointerId)return;
    const tap=down.moved<6;
    down=null;
    canvas.style.cursor="grab";
    if(tap){
      const part=pick(e);
      if(part)callbacks.pick(part.id);
    }
  });
  canvas.addEventListener("wheel",e=>{
    if(document.activeElement!==canvas || e.ctrlKey)return;
    e.preventDefault();
    moveZoom(Math.exp(-clamp(e.deltaY,-150,150)*.0028));
  },{passive:false});
  canvas.addEventListener("keydown",e=>{
    const maps={ArrowLeft:[20,0],ArrowRight:[-20,0],ArrowUp:[0,16],ArrowDown:[0,-16]};
    if(e.key in maps) rotate(...maps[e.key],e.shiftKey);
    else if(e.key==="+" || e.key==="=")moveZoom(1.25);
    else if(e.key==="-")moveZoom(.8);
    else if(e.key==="Home")viewAt("home");
    else return;
    e.preventDefault();
  });
  function viewAt(which){
    if(!["in","out"].includes(which))callbacks.camera(which==="home"?"hero":which);
    if(which==="focus"){
      if(!focused()?.visible)return;
      const p=focused().userData.part;
      const mid=getCenter(focused());
      heading=["Entry","Back"].includes(p.region)?Math.PI-.34:Math.atan2(mid.x,mid.z)*.80;
      if(["Hands","Forearms","Upper arms","Shoulders"].includes(p.region)){
        heading=mid.z<-.015?Math.PI:0;
      }
      pitch=.05;
      fitObject();
    }else if(which==="in" || which==="out")moveZoom(which==="in"?1.3:1/1.3);
    else{
      if(view==="compare" && ["front","back","left","right"].includes(which)){
        lens=null;heading=cameraHeadings[which];pitch=0;studio=false;
      }else preset(which==="home"?"hero":which);
      if(lastState)change(lastState);
      if(isolated)fitObject();
      else reset();
    }
    frame();
  }
  const observer=new ResizeObserver(resize);
  observer.observe(host);
  resize();
  return {change,viewAt,flip,reveal,setRake,lighting,hasEntry:!!data.approach?.frames?.every(f=>bodies.has(f.form)),stats:()=>({items:data.parts.length,optional:data.footwear?.addedParts.length??0,shown:visible.length})};
}
