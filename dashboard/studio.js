// Light cards and the steel floor use the same metre scale as the Blender room.
import * as T from "./vendor/viewer.js";

export function studioLights(renderer,scene){
  const room=new T.Scene();
  room.background=new T.Color(0x222932);
  const strip=(at,w,h,lux,tint=0xffffff,roll=0)=>{
    const panel=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({
      color:new T.Color(tint).multiplyScalar(lux),side:T.DoubleSide,toneMapped:false
    }));
    panel.position.set(...at);panel.lookAt(0,0,0);panel.rotateZ(roll);
    room.add(panel);
  };
  // Warm key and black flags form one broad shape on the chest, with hard
  // breaks at the shoulder, the brow and the return under each cheek.
  strip([-4,4.5,3],3.45,6.8,7.6,0xffe9cf,.13);
  strip([-4.5,.08,2.1],.68,6.1,4.2,0xe3f3ff,.06);
  strip([3.8,2.6,4.3],1.43,6.8,4.7,0xe6f1ff,-.37);
  strip([4.2,1,-4],2.45,8.3,9.34,0xb7d7ff);
  strip([-4.4,1.52,-3.7],1.25,9,8.5,0xffebd3);
  strip([.18,5,-.8],6.2,1.68,6.8,0xe8f5ff);
  strip([.35,1.25,4.5],.54,3.2,1.42,0xfff0df,-.15);
  strip([-2.3,-2.3,4],1.0,4,1.34,0xffe7d5,-.8);
  strip([.7,-4.8,-.2],9,8,.40,0x9eb2c4);
  for(const d of [-1,1]){
    strip([3.4*d,-1.73,-2.5],3.9,.19,3.2,0xff8736);
    strip([2.45*d,.1,-3.95],.163,5.35,11.8,0xdcf0ff,d*.19);
    strip([1.44*d,-1.42,4.3],2.1,.38,1.4,0xb5d0e2,.17*d);
    for(let i=0;i<5;i++)strip([4.3*d,1.4,.88*i-1.4],.52,1.15,1.12,0xcee5fa,.09*d);
  }
  const target=new T.PMREMGenerator(renderer);
  scene.environment=target.fromScene(room,.013).texture;
  target.dispose();
  for(const mesh of room.children){mesh.geometry.dispose();mesh.material.dispose()}
  const light=(xyz,tint,intensity)=>{
    const source=new T.DirectionalLight(tint,intensity);
    source.target.position.y=1.05;
    source.position.set(...xyz);scene.add(source,source.target);
    return source;
  };
  const key=light([-2.45,4.81,3.29],0xffead1,1.62);
  const rim=light([3,2.68,-3.44],0xcde2ff,2.45);
  const side=light([-2.1,1.4,-3.8],0xffe1c9,.85);
  const low=light([1.65,-.27,-2.33],0xff8540,.32);
  const sky=new T.HemisphereLight(0xe5efff,0xa39181,.31);
  scene.add(sky);
  // Reuse one directional depth map until the pose changes. The camera and
  // mouse can move independently of these shadows.
  const shadow=key.shadow;
  renderer.shadowMap.type=T.PCFShadowMap;
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.autoUpdate=false;
  key.castShadow=true;
  const res=matchMedia("(max-width:725px)").matches?1024:2048;
  shadow.mapSize.set(res,res);
  Object.assign(shadow.camera,{left:-1.18,right:1.18,top:1.23,bottom:-1.23,near:2.4,far:9.6});
  shadow.camera.updateProjectionMatrix();
  shadow.normalBias=.0014;
  shadow.bias=-.00016;
  shadow.radius=2.75;
  shadow.intensity=.72;
  const fallback=new T.Mesh(new T.PlaneGeometry(2.2,2.74),
    new T.ShadowMaterial({color:0x020308,opacity:.19,depthWrite:false,transparent:true}));
  fallback.rotation.x=-Math.PI/2;
  fallback.position.y=-.0247;
  fallback.name="Floor contact";
  fallback.receiveShadow=true;
  fallback.material.onBeforeCompile=shader=>{
    shader.vertexShader="varying vec3 floorDistance;\n"+shader.vertexShader.replace(
      "#include <project_vertex>","#include <project_vertex>\nfloorDistance=(modelMatrix*vec4(transformed,1.)).xyz;");
    shader.fragmentShader="varying vec3 floorDistance;\n"+shader.fragmentShader.replace(
      "#include <tonemapping_fragment>","gl_FragColor.a*=1.-smoothstep(.27,.72,length(floorDistance.xz));\n#include <tonemapping_fragment>");
  };
  scene.add(fallback);
  return {
    pose(){renderer.shadowMap.needsUpdate=true;},
    set(bay,floor){
      fallback.visible=bay&&floor;
      scene.environmentIntensity=bay?.916:.98;
      renderer.toneMappingExposure=bay?1.00:1.03;
      key.intensity=bay?1.62:1.22;
      rim.intensity=bay?2.45:1.52;
      side.intensity=bay?.85:.72;
      low.intensity=bay?.32:0;
      sky.intensity=bay?.31:.65;
      shadow.intensity=bay?.72:.46;
    }
  };
}

const finishColors={
  Crimson:0xa80914,Garnet:0x690910,Scarlet:0xd0181a,Gold:0xf4bd66,Champagne:0xf6d58b,
  Ice:0xc3efff,Pewter:0xc9c9c7,Steel:0x737980,Carbon:0x242528,Liner:0x121315,Matte:0x34383f,Amber:0xd6802b
};
export function finish(part,colors){
  const id=part.finish;
  const fabric=["Liner","Carbon","Matte"].includes(id)||part.mount==="textile"||!!part.optional;
  const alloy=["Gold","Champagne","Pewter","Steel"].includes(id);
  const foil=["textile","toe-knit"].includes(part.mount)&&!part.printable&&/^C-(E|Y[FR]|KN|NK|KF|FX|O2[5-7])/.test(part.id);
  const lamp=["C-R03","C-D12-L","C-D12-R"].includes(part.id);
  const red=["Scarlet","Crimson","Garnet"].includes(id);
  const opt={
    color:finishColors[id]??new T.Color("#"+colors[id]),
    roughness:fabric?.70:alloy?.293:red?.271:.345,metalness:fabric?.042:alloy?.824:red?.70:.29,
    emissive:lamp?0xc3f2ff:id==="Ice"?(part.mount==="display"?0x9aceef:0x5196b8):0x000000,
    emissiveIntensity:lamp?3.8:part.mount==="display"&&id==="Ice"?1.45:.6,side:T.DoubleSide
  };
  if(foil){
    const tint={Garnet:0x57111b,Crimson:0x87121c,Steel:0x666f7a,Pewter:0x909399,Scarlet:0xa6151f,Gold:0xc59548};
    if(tint[id])return new T.MeshPhysicalMaterial({...opt,color:tint[id],roughness:.384,metalness:.425,
        clearcoat:.254,clearcoatRoughness:.235});
  }
  if((red||alloy)&&!fabric)return new T.MeshPhysicalMaterial({...opt,clearcoat:red?.61:.23,clearcoatRoughness:red?.145:.225,ior:1.49});
  return new T.MeshStandardMaterial(opt);
}

// glTF _ACCESS is a pair of independent closed-shell visibility estimates.
// Open poses, inspection views and exploded surfaces use room lighting alone.
export function contactLight(obj){
  const attr=obj.geometry.getAttribute("_access");
  if(!attr || attr.itemSize!==4 || obj.userData.part.movement==="cord" || obj.userData.part.finish==="Ice")return;
  const mix={value:new T.Vector2(0,0)};
  const wash=obj.geometry.getAttribute("_wash")?.itemSize===1;
  const mark={value:46};
  const fields=obj.userData.part.trimFields??
    (obj.userData.part.trimFinish?[{finish:obj.userData.part.trimFinish,mark:"Common"}]:[]);
  const trims=fields.map((field,i)=>({...field,slot:i,attr:i===0?"_trim":"_trim"+i}))
    .filter(field=>finishColors[field.finish]&&obj.geometry.getAttribute(field.attr)?.itemSize===1);
  if(trims.length)obj.userData.trimMark=mark;
  obj.userData.light=mix;
  obj.material.onBeforeCompile=shader=>{
    shader.uniforms.visibilityMix=mix;
    // Derivative-limited flake highlights are visible at detail scale only.
    // Use object space so they stay attached while rotating a part.
    if(obj.material.isMeshPhysicalMaterial){
      shader.vertexShader="varying vec3 surfacePos;\n"+shader.vertexShader.replace(
        "#include <begin_vertex>", "#include <begin_vertex>\n surfacePos=position;");
      shader.fragmentShader="varying vec3 surfacePos;\n"+shader.fragmentShader.replace(
        "#include <roughnessmap_fragment>",`#include <roughnessmap_fragment>
        vec3 grid=surfacePos * 2820.;
        vec3 grain=fract(floor(grid)*vec3(.1031,.1030,.0973));
        grain+=dot(grain,grain.yzx+33.33);
        float flake=fract((grain.x+grain.y)*grain.z)-.5;
        float subpixel=1.-smoothstep(.42,2.26,length(fwidth(grid)));
        roughnessFactor+=flake*subpixel*.07;
        diffuseColor.rgb*=1.+subpixel*flake*.075;`);
    }
    shader.vertexShader="attribute vec4 _access; varying float ambientAccess; uniform vec2 visibilityMix;\n"+
      shader.vertexShader.replace("#include <begin_vertex>", `#include <begin_vertex>
        ambientAccess = 1. - dot(1. - _access.xy * ${attr.normalized?"1.0":"(1./255.)"}, visibilityMix);`);
    shader.fragmentShader="varying float ambientAccess;\n"+shader.fragmentShader.replace(
      "#include <opaque_fragment>",`
      outgoingLight *= mix(.14, 1., pow(clamp(ambientAccess,0.,1.),1.38));
      #include <opaque_fragment>`);
    // The dark wash belongs to the engraved floors, including when the
    // helmet lifts. Never bake the ambient field into this pigment.
    if(wash){
      shader.vertexShader="attribute float _wash; varying float floorWash;\n"+shader.vertexShader.replace(
        "#include <begin_vertex>", "#include <begin_vertex>\n floorWash=clamp(_wash,0.,1.);");
      shader.fragmentShader="varying float floorWash;\n"+shader.fragmentShader.replace(
        "#include <color_fragment>", `#include <color_fragment>
        diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.0152,.013,.0185),floorWash);`);
    }
    if(trims.length){
      shader.uniforms.trimMark=mark;
      shader.fragmentShader="uniform float trimMark;\n"+shader.fragmentShader;
    }
    for(const field of trims){
      const i=field.slot;
      const mask="trimMask"+i;
      const tone="trimTint"+i;
      const applies=field.mark==="Common"?"1.":("(1.-step(.5,abs(trimMark-"+Number(field.mark)+".)))");
      shader.uniforms[tone]={value:new T.Color(finishColors[field.finish])};
      shader.vertexShader="attribute float "+field.attr+"; varying float "+mask+";\n"+
        shader.vertexShader.replace("#include <begin_vertex>",
          "#include <begin_vertex>\n"+mask+"=clamp("+field.attr+",0.,1.);");
      shader.fragmentShader="uniform vec3 "+tone+"; varying float "+mask+";\n"+
        shader.fragmentShader.replace("#include <color_fragment>",
          "#include <color_fragment>\n diffuseColor.rgb=mix(diffuseColor.rgb,"+tone+","+mask+"*"+applies+");");
    }
  };
  obj.material.customProgramCacheKey=()=>[obj.material.isMeshPhysicalMaterial?"flake":"matte",wash?"engraving-wash-v1":"closed-contact-v1",
    ...trims.map(field=>field.slot+":"+field.mark)].join("-");
}

// Raking inspection uses the actual face normals of the isolated object.
// A neutral surface keeps low relief visible on both gold and red pieces.
export function inspectionFinish(){
  const material=new T.MeshStandardMaterial({color:0xc1cbd6,roughness:.7,side:T.DoubleSide});
  material.onBeforeCompile=shader=>{
    shader.fragmentShader=shader.fragmentShader.replace("#include <opaque_fragment>",`
      vec3 key=normalize(vec3(-.83,.57,.22));
      float rake=max(0.,dot(normal,key));
      float rim=pow(clamp(1.-abs(normal.z),0.,1.),2.);
      float glint=pow(max(0.,dot(normal,normalize(key+vec3(0.,0.,1.)))),32.);
      outgoingLight=vec3(.72,.79,.86)*(.115+.95*rake+.15*rim)
        +vec3(.47,.58,.76)*max(0.,dot(normal,vec3(.37,-.29,0.)))
        +glint*vec3(.29,.26,.22);
      #include <opaque_fragment>`);
  };
  material.customProgramCacheKey=()=>"raking-light";
  return material;
}

// Soft footprints follow the actual articulated boot, independent of the
// camera. A low-opacity shadow catcher still receives the whole assembly.
export function opticalEffects(scene,pieces){
  function radialMap(kind){
    const c=document.createElement("canvas");
    c.width=256;c.height=256;
    const g=c.getContext("2d");
    const grad=g.createRadialGradient(128,128,0,128,128,128);
    const steps=kind==="shadow"?[[0,.96],[.37,.84],[.6,.44],[.78,.11],[1,0]]:
      [[0,.83],[.12,.53],[.22,.248],[.385,.09],[.61,.033],[1,0]];
    for(const [at,v] of steps)grad.addColorStop(at,"rgba(255,255,255,"+v+")");
    g.fillStyle=grad;g.fillRect(0,0,256,256);
    const tex=new T.CanvasTexture(c);tex.generateMipmaps=true;return tex;
  }
  const shadow=radialMap("shadow"),glow=radialMap("glow");
  const feet=[],signals=[];
  for(const sign of ["L","R"]){
    const sole=pieces.get("C-O09-"+sign);
    if(!sole)continue;
    const foot=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({
      color:0x010307,map:shadow,transparent:true,depthWrite:false,opacity:.88,toneMapped:false}));
    foot.rotation.x=-Math.PI/2;foot.visible=false;
    scene.add(foot);feet.push({foot,sole});
  }
  for(const [name,w,h,energy] of [["C-H17-L",.116,.051,.52],["C-H17-R",.116,.051,.52],["C-R03",.188,.188,.38]]){
    const obj=pieces.get(name);
    if(!obj)continue;
    const mat=new T.SpriteMaterial({color:0x9bdafa,map:glow,opacity:.39,transparent:true,blending:T.AdditiveBlending,
      depthTest:true,depthWrite:false,toneMapped:false});
    const sprite=new T.Sprite(mat);
    sprite.renderOrder=8;
    sprite.scale.set(w,h,1);sprite.visible=false;scene.add(sprite);
    signals.push({sprite,obj,energy});
  }
  const head=new T.Vector3(),side=new T.Vector3();
  return function optics(camera,lit,ground){
    for(const {sole,foot} of feet){
      foot.visible=ground&&sole.visible&&camera.position.y>.02;
      if(!foot.visible)continue;
      const box=sole.geometry.boundingBox;
      box.getCenter(foot.position).applyMatrix4(sole.matrixWorld);
      const axis=side.set(0,0,1).transformDirection(sole.matrixWorld);
      const size=box.getSize(head);
      foot.scale.set(size.x*1.93,size.z*1.42,1);
      foot.position.y=-.0241;
      foot.rotation.order="YXZ";
      foot.rotation.y=Math.atan2(axis.x,axis.z);
    }
    for(const {obj,sprite,energy} of signals){
      sprite.visible=lit&&obj.visible;
      if(!sprite.visible)continue;
      const box=obj.geometry.boundingBox;
      box.getCenter(sprite.position);
      sprite.position.z=box.max.z+.003;
      sprite.position.applyMatrix4(obj.matrixWorld);
      head.set(0,0,1).transformDirection(obj.matrixWorld);
      const dot=side.copy(camera.position).sub(sprite.position).normalize().dot(head);
      sprite.material.opacity=energy*Math.min(1,Math.max(0,(dot-.38)*1.65));
      sprite.visible=dot>.38;
    }
  };
}
