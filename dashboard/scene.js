import * as T from "./vendor/viewer.mjs";

const orbit = (angle, pitch) => new T.Vector3(
  Math.sin(angle)*Math.cos(pitch), Math.sin(pitch), Math.cos(angle)*Math.cos(pitch)
);
const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
const cameraHeadings={front:0, left:Math.PI/2, back:Math.PI, right:-Math.PI/2};
const gem = {Crimson:0x9c1720, Garnet:0x640e20, Scarlet:0xb32227, Gold:0xe3ad60, Champagne:0xedd09b,
  Ice:0xc3efff,Pewter:0xb1aca6,Steel:0x595c62,Carbon:0x27272c,Liner:0x171719,Matte:0x313236,Amber:0xe56f25};

export async function loadScene(host,data,callbacks) {
  const canvas=host.querySelector("canvas");
  const renderer = new T.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:false,powerPreference:"high-performance"});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2));
  renderer.toneMapping=T.ACESFilmicToneMapping;
  renderer.toneMappingExposure=.91;
  renderer.outputColorSpace=T.SRGBColorSpace;
  const scene=new T.Scene(),camera=new T.OrthographicCamera(-1,1,1,-1,.01,14);
  const env = new T.RoomEnvironment(), generator=new T.PMREMGenerator(renderer);
  scene.environment=generator.fromScene(env,.03).texture;
  scene.environmentIntensity=.65;
  env.dispose();
  generator.dispose();
  const light=(pos,color,intensity)=>{
    const source=new T.DirectionalLight(color,intensity);
    source.position.set(...pos);
    scene.add(source);
  };
  light([-3.8,4.9,2.8],0xffeedf,2.05);
  light([3,1.6,-2.5],0xe8eeff,2.4);
  light([.8,3,4],0xfff4e7,.15);
  scene.add(new T.HemisphereLight(0xfff5e9,0xc6b8b3,.38));
  const loader=new T.GLTFLoader();
  const base=data.demo?"reference/":"/workshop/";
  const [armor,forms,cords,rack]=await Promise.all([
    loader.loadAsync(base+(data.demo?"shells":"armor")+".glb"),
    loader.loadAsync(base+(data.demo?"stock":"forms")+".glb"),
    loader.loadAsync(base+"cords.glb"),
    data.approach?loader.loadAsync(base+"Dock.glb").catch(()=>null):null,
  ]);
  const rig=rack?.scene;
  if(rig){
    rig.visible=false;
    scene.add(rig);
  }
  const alternate=new Map();
  cords.scene.traverse(obj=>{
    if(obj.isMesh){
      obj.geometry.computeBoundingBox();
      alternate.set(obj.name,obj.geometry);
    }
  });
  scene.add(armor.scene,forms.scene);
  const lookup=new Map(data.parts.map(p=>[p.id,p]));
  const pieces=new Map(), bodies=new Map();
  const uniforms=(part)=>{
    const color=part.finish;
    const textile=["Liner","Carbon","Matte"].includes(color)||part.mount==="textile";
    const metal=["Gold","Champagne","Pewter","Steel"].includes(color);
    const powered=color==="Ice" && ["C-R03","46-R11","C-D12-L","C-D12-R"].includes(part.id);
    return new T.MeshStandardMaterial({
      color:gem[color]??new T.Color("#"+data.colors[color]),roughness:textile?.72:metal?.28:.315,
      metalness:textile?.04:metal?.76:.62,
      emissive:powered?0xa1eaff:color==="Ice"?0x578190:0x000000,
      emissiveIntensity:powered?1.4:.6,side:T.DoubleSide
    });
  };
  armor.scene.traverse(obj=>{
    if(!obj.isMesh)return;
    const part=lookup.get(obj.name);
    if(!part) throw Error("Unknown item in assembly "+obj.name);
    obj.material=uniforms(part);
    obj.userData.base=obj.material.emissive.getHex();
    obj.userData.part=part;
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
  forms.scene.traverse(obj=>{
    if(!obj.isMesh)return;
    obj.material=new T.MeshStandardMaterial({color:obj.name==="Reference"?0x81796d:0x272831,metalness:.04,roughness:.78,side:T.DoubleSide});
    bodies.set(obj.name,obj);
  });
  if(pieces.size!==lookup.size)throw Error("Part count mismatch.");
  const probe=new T.Raycaster(),target=new T.Vector3();
  let zoom=1, heading=-.21, pitch=.045, span=2.06, aspect=1;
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
  function draw(){
    pending=false;
    const half=span/(2*zoom);
    camera.left=-half*aspect; camera.right=half*aspect;camera.top=half;camera.bottom=-half;
    camera.position.copy(target).addScaledVector(orbit(heading,pitch),4);
    camera.lookAt(target);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    renderer.render(scene,camera);
    const obj=focused();
    const show=obj?.visible && emphasize && !isolated;
    pointer.hidden=!show;
    if(show){
      const xy=getCenter(obj).project(camera);
      const left=(xy.x+1)*50, top=(1-xy.y)*50;
      pointer.hidden=left<1 || left>99 || top<1 || top>99;
      pointer.style.left=left+"%";
      pointer.style.top=top+"%";
      pointer.classList.toggle("opposite",left>58);
      pointer.querySelector("span").textContent=selected;
    }
    host.classList.toggle("on-ground",!isolated && !focusMode && view!=="scan" && view!=="dock" && zoom===1 && Math.abs(pitch)<.35);
  }
  function reset(){
    const raw=view==="scan";
    zoom=1;
    span=view==="dock"?Math.max(2.44,2.52/aspect):raw?Math.max(2.13,2.09/aspect):Math.max(2.09,1.12/aspect);
    target.set(0,view==="dock"?.94:.91,view==="dock"?-.1:0);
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
    renderer.setSize(width,height,false);
    if(focusMode)fitObject();
    else reset();
    frame();
  }
  function orientPart(obj,step){
    const p=obj.userData.part;
    const key=p.movement==="wing"?"wing-"+p.side:p.movement;
    obj.matrix.copy(obj.userData.closed);
    if(pivot[p.movement] && data.poses[key])obj.matrix.premultiply(new T.Matrix4().set(...data.poses[key].flat()));
    if(p.movement==="cord")obj.geometry=pivot.wing?obj.userData.open:obj.userData.original;
    if(view==="dock" && step<2){
      if(data.approach.onShirt?.includes(p.id))obj.matrix.elements[14]-=(step?data.approach.setback:data.approach.start)/1000;
      else obj.matrix.elements[13]-=data.approach.drop/1000;
    }
    obj.matrixWorldNeedsUpdate=true;
  }
  function change(s){
    const old=selected, one=isolated, previous=view, oldMark=mark;
    ({selected,isolated,view,mark,emphasize}=s);
    const dock=view==="dock";
    if(rig)rig.visible=dock;
    pivot=dock?{wing:true}:s.pose;
    visible=[];
    for(const obj of pieces.values()){
      const p=obj.userData.part,chosen=p.id===selected;
      obj.visible=(p.mark==="Common"||p.mark===mark) && view!=="scan" &&
        (!dock || data.approach.regions.includes(p.region)) &&
        !(pivot.off && p.movement==="visor" && p.mount!=="lift-arm") &&
        (isolated?chosen:!s.hidden.has(p.id)&&!(p.movement==="access" && pivot.access));
      if(!obj.visible)continue;
      orientPart(obj,s.step);
      visible.push(obj);
      const ghost=(view==="ghost" && !chosen && !isolated);
      obj.material.opacity=ghost?.15:1;
      obj.material.transparent=ghost;
      obj.material.depthWrite=!ghost;
      obj.material.emissive.setHex(chosen&&emphasize&&!isolated?0xc4420e:obj.userData.base);
    }
    for(const [name,obj] of bodies){
      obj.visible=!isolated && name===(view==="scan"?"Reference":dock&&s.step<2?"Approach":"Neutral") && s.body;
      obj.position.z=dock&&s.step<2?-(s.step?data.approach.setback:data.approach.start)/1000:0;
    }
    scene.updateMatrixWorld(true);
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
        const c=getCenter(focused());
        heading=Math.atan2(c.x,c.z)+.08;
        if(lookup.get(selected).region==="Helmet" && Math.abs(c.x)<.04)heading=-.27;
        pitch=.18;
      }
      fitObject();
    }else if(one || previous!==view){
      reset();
      if(dock){heading=2.38;pitch=.135;}
      else if(one || previous==="dock"){heading=-.21;pitch=.045;}
    }else if(focusMode)fitObject();
    frame();
  }
  function pick(e){
    const r=canvas.getBoundingClientRect();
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
    frame();
  }
  function rotate(dx,dy,pan){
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
      heading=cameraHeadings[which]??-.21;
      pitch=which==="home"?.045:0;
      if(isolated)fitObject();
      else reset();
    }
    frame();
  }
  const observer=new ResizeObserver(resize);
  observer.observe(host);
  resize();
  return {change,viewAt,hasDock:!!rig && bodies.has('Approach'),stats:()=>({items:pieces.size,shown:visible.length})};
}
