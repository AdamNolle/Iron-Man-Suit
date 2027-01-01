// The reflected strip lights describe the shape of each panel. The stage
// is independent of the shell and is never part of a print or measurement.
import * as T from "./vendor/viewer.mjs";

export function studioLights(renderer,scene){
  const room=new T.Scene();
  room.background=new T.Color(0x393e48);
  const strip=(at,w,h,lux,tint=0xffffff,roll=0)=>{
    const panel=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({
      color:new T.Color(tint).multiplyScalar(lux),side:T.DoubleSide,toneMapped:false
    }));
    panel.position.set(...at);panel.lookAt(0,0,0);panel.rotateZ(roll);
    room.add(panel);
  };
  strip([-4,4.5,3],3.25,6,6.5,0xfff1df,.15);
  strip([3.8,2.6,4.3],1.5,7.5,4.1,0xe0efff,-.38);
  strip([3.9,1,-4],2.4,9,6.9,0xc1d9ff);
  strip([-4.4,.9,-3.7],1.2,7.7,8.2,0xffecce);
  strip([.2,5,-.8],6,2.3,5.5,0xf3f5ff);
  strip([.35,1.25,4.5],.75,3.2,1.18,0xfff0df,-.15);
  strip([-2.3,-2.3,4],1.0,4,.97,0xffe7d5,-.8);
  strip([.7,-4.8,-.2],9,8,.34,0xb5c3d7);
  const target=new T.PMREMGenerator(renderer);
  scene.environment=target.fromScene(room,.025).texture;
  scene.environmentIntensity=.88;
  target.dispose();
  for(const mesh of room.children){mesh.geometry.dispose();mesh.material.dispose()}
  const light=(pos,color,intensity)=>{
    const source=new T.DirectionalLight(color,intensity);
    source.position.set(...pos);scene.add(source);
  };
  light([-2.8,3.8,3.7],0xfff1e3,1.15);
  light([3,1.6,-3.5],0xe0edff,2.0);
  light([-2.1,.4,-3.8],0xffecdd,.88);
  scene.add(new T.HemisphereLight(0xe5efff,0xa09a94,.28));
}

const finishColors={
  Crimson:0xae1118,Garnet:0x720d16,Scarlet:0xc3181e,Gold:0xf2c37c,Champagne:0xf2d495,
  Ice:0xc3efff,Pewter:0xb6b6ba,Steel:0x565963,Carbon:0x242528,Liner:0x121315,Matte:0x34383f,Amber:0xda6923
};
export function finish(part,colors){
  const id=part.finish;
  const fabric=["Liner","Carbon","Matte"].includes(id)||part.mount==="textile";
  const alloy=["Gold","Champagne","Pewter","Steel"].includes(id);
  const lamp=["C-R03","C-D12-L","C-D12-R"].includes(part.id);
  const red=["Scarlet","Crimson","Garnet"].includes(id);
  const opt={
    color:finishColors[id]??new T.Color("#"+colors[id]),
    roughness:fabric?.68:alloy?.34:.325,metalness:fabric?.07:alloy?.85:red?.76:.29,
    emissive:lamp?0xc3f2ff:id==="Ice"?(part.mount==="display"?0x000000:0x5196b8):0x000000,
    emissiveIntensity:lamp?2.7:.6,side:T.DoubleSide
  };
  if(red||alloy)return new T.MeshPhysicalMaterial({...opt,clearcoat:red?.5:.2,clearcoatRoughness:red?.18:.29});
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
  obj.material.customProgramCacheKey=()=>[wash?"engraving-wash-v1":"closed-contact-v1",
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
