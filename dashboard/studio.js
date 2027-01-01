// The reflected strip lights describe the shape of each panel. The stage
// is independent of the shell and is never part of a print or measurement.
import * as T from "./vendor/viewer.mjs";

export function studioLights(renderer,scene){
  const room=new T.Scene();
  room.background=new T.Color(0x444856);
  const strip=(at,w,h,lux,tint=0xffffff,roll=0)=>{
    const panel=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({
      color:new T.Color(tint).multiplyScalar(lux),side:T.DoubleSide,toneMapped:false
    }));
    panel.position.set(...at);panel.lookAt(0,0,0);panel.rotateZ(roll);
    room.add(panel);
  };
  strip([-4,4.5,3],5,6,7,0xfff1df,.15);
  strip([3.8,2.6,4.3],1.35,7.5,4.6,0xe0efff,-.38);
  strip([3.9,1,-4],2.4,9,10,0xc1d9ff);
  strip([-4.4,.9,-3.7],1.1,8,11,0xffecce);
  strip([.2,5,-.8],6,3,6,0xf3f5ff);
  strip([-2.3,-2.3,4],1.0,4,.97,0xffe7d5,-.8);
  strip([.7,-4.8,-.2],9,8,.46,0xb5c3d7);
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
  Crimson:0xa51019,Garnet:0x660b13,Scarlet:0xbe1920,Gold:0xddae63,Champagne:0xead095,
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
    roughness:fabric?.68:alloy?.31:.3,metalness:fabric?.07:alloy?.88:red?.71:.29,
    emissive:lamp?0xbfefff:id==="Ice"?0x579dcc:0x000000,
    emissiveIntensity:lamp?2.7:.6,side:T.DoubleSide
  };
  if(red||alloy)return new T.MeshPhysicalMaterial({...opt,clearcoat:red?.62:.25,clearcoatRoughness:red?.205:.32});
  return new T.MeshStandardMaterial(opt);
}
