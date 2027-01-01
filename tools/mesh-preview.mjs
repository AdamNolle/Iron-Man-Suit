// Produce lighter display meshes only from the independent sample mannequin.
// Keep the fitted GLB, pose checks, toolpaths and drawings off the public site.
import {MeshoptEncoder as E,MeshoptSimplifier as S,MeshoptDecoder as D} from "../build/viewer/node_modules/meshoptimizer/index.js";
import {readFileSync as read,writeFileSync as write,mkdirSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {join} from "node:path";
import assert from "node:assert/strict";

const home=fileURLToPath(new URL("../build/studio/demo/geometry/",import.meta.url));
const out=fileURLToPath(new URL("../dashboard/reference/",import.meta.url));
const ref=JSON.parse(read(join(home,"catalog.json"),"utf8"));
assert.equal(ref.demo,true);
assert(ref.parts.length && ref.meshFiles.every(n=>/^shells-\d+\.glb$/.test(n)));
const all=new Set(ref.parts.map(p=>p.id));
const left=new Set(all);
const footwear=JSON.parse(read(join(home,"Footwear.json"),"utf8"));
const shoes=new Set(footwear.addedParts.map(p=>p.id));
assert.equal(shoes.size,20);
assert(footwear.physicalWearHold && [...shoes].every(id=>/^C-WF(0[12]|1[0-7])-[LR]$/.test(id)));
mkdirSync(out,{recursive:true});
await Promise.all([E.ready,S.ready,D.ready]);
const stride={SCALAR:1,VEC2:2,VEC3:3,VEC4:4};
const comp={5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array};
const align=n=>(n+3)&~3;
const extension="EXT_meshopt_compression";
let triangles=0,retained=0,sourceBytes=0,siteBytes=0;
function compact(name) {
  const bytes=read(join(home,name));
  assert.equal(bytes.readUInt32LE(0),0x46546c67);
  const end=20+bytes.readUInt32LE(12);
  const model=JSON.parse(bytes.toString("utf8",20,end));
  assert.equal(model.buffers.length,1);
  assert(!model.buffers[0].uri);
  const bin=bytes.subarray(end+8);
  const chunks=[];
  const views=[],accessors=[];
  let length=0,unpacked=0;
  function put(data){
    const info={buffer:0,byteOffset:length,byteLength:data.byteLength};
    chunks.push(data,Buffer.alloc(align(data.byteLength)-data.byteLength));
    length+=align(data.byteLength);
    return info;
  }
  function array(i){
    const a=model.accessors[i];
    const v=model.bufferViews[a.bufferView];
    const Type=comp[a.componentType];
    const span=stride[a.type];
    assert(!v.byteStride || v.byteStride===Type.BYTES_PER_ELEMENT*span);
    return new Type(bin.buffer,bin.byteOffset+(v.byteOffset||0)+(a.byteOffset||0),span*a.count);
  }
  function record(data,count,type,componentType,step,mode="ATTRIBUTES",filter="NONE",normalized=false){
    const encoded=E.encodeGltfBuffer(data,count,step,mode);
    const info={...put(encoded),byteStride:step,count,mode,filter};
    const view={buffer:1,byteOffset:unpacked,byteLength:step*count,extensions:{[extension]:info}};
    if(mode==="ATTRIBUTES")view.byteStride=step;
    const a={bufferView:views.length,componentType,count,type};
    if(normalized)a.normalized=true;
    const v=new Uint8Array(count*step);
    D.decodeGltfBuffer(v,count,step,encoded,mode,filter);
    if(filter==="EXPONENTIAL" && type==="VEC3"){
      const points=new Float32Array(v.buffer);
      a.min=[Infinity,Infinity,Infinity];a.max=[-Infinity,-Infinity,-Infinity];
      for(let i=0;i<points.length;i++){
        assert(Number.isFinite(points[i]));
        const j=i%3;
        a.min[j]=Math.min(a.min[j],points[i]);a.max[j]=Math.max(a.max[j],points[i]);
      }
    }
    unpacked+=align(view.byteLength);
    views.push(view);
    return accessors.push(a)-1;
  }
  for(const image of model.images??[]){
    assert(!image.uri);
    const v=model.bufferViews[image.bufferView];
    image.bufferView=views.push(put(bin.slice(v.byteOffset,v.byteOffset+v.byteLength)))-1;
  }
  assert(model.nodes.length===model.meshes.length);
  for(const node of model.nodes){
    if(name.startsWith("shells"))assert(left.delete(node.name),node.name);
    else if(name==="Footwear.glb")assert(shoes.delete(node.name),node.name);
    else if(name==="cords.glb")assert(all.has(node.name));
    else assert(["Stance","Neutral","Form","Body","Stock","Base"].includes(node.name)||
        node.name.startsWith("Cloth_")&&all.has(node.name.slice(6)),node.name);
    const mesh=model.meshes[node.mesh];
    assert.equal(mesh.primitives.length,1);
    const p=mesh.primitives[0],attrs=p.attributes;
    let index=new Uint32Array(array(p.indices));
    const pos=array(attrs.POSITION);
    const original=index.length;
    if(original>4200){
      const profile=name==="stock.glb";
      const target=3*Math.floor(original/3*(profile?.38:.30));
      // Display-only LOD with original normal seams and recessed paint masks.
      const fields=Object.keys(attrs).filter(k=>k.startsWith("_TRIM")||k==="_WASH");
      if(fields.length){
        const paint=new Float32Array(pos.length/3*fields.length);
        fields.forEach((key,j)=>{
          const a=array(attrs[key]);
          for(let i=0;i<a.length;i++)paint[i*fields.length+j]=a[i];
        });
        [index]=S.simplifyWithAttributes(index,pos,3,paint,fields.length,fields.map(()=>.0007),
          null,target,.00048,["ErrorAbsolute","Permissive","PreserveFolds"]);
      }else{
        [index]=S.simplify(index,pos,3,target,profile?.00038:.00046,["ErrorAbsolute","PreserveFolds"]);
      }
    }
    assert(index.length && index.length%3===0);
    triangles+=original/3;retained+=index.length/3;
    const [mapping,count]=E.reorderMesh(index,true,true);
    assert(count>0&&count<=pos.length/3);
    const ix=count<65535?Uint16Array.from(index):index;
    p.indices=record(new Uint8Array(ix.buffer,ix.byteOffset,ix.byteLength),ix.length,"SCALAR",
        ix.BYTES_PER_ELEMENT===2?5123:5125,ix.BYTES_PER_ELEMENT,"TRIANGLES");
    for(const [key,id] of Object.entries(attrs)){
      const a=model.accessors[id];
      const components=stride[a.type];
      const before=array(id);
      const step=key==="NORMAL"?4:components;
      const after=new before.constructor(count*step);
      for(let i=0;i<mapping.length;i++){
        const j=mapping[i];
        if(j>=count)continue;
        for(let k=0;k<components;k++)after[j*step+k]=before[i*components+k];
      }
      if(key==="NORMAL"){
        attrs[key]=record(E.encodeFilterOct(after,count,4,8),count,"VEC3",5120,4,"ATTRIBUTES","OCTAHEDRAL",true);
      }else if(key==="_ACCESS"){
        attrs[key]=record(after,count,"VEC4",5121,4);
      }else{
        assert(after instanceof Float32Array);
        // Keep all user-space values and eyelet positions on one view scale.
        const bits=key==="POSITION"?15:key==="TEXCOORD_0"?14:8;
        attrs[key]=record(E.encodeFilterExp(after,count,step*4,bits,"SharedComponent"),
          count,a.type,5126,step*4,"ATTRIBUTES","EXPONENTIAL");
      }
    }
  }
  model.extensionsRequired=[extension,"KHR_mesh_quantization"];
  model.extensionsUsed=[...model.extensionsRequired];
  model.asset={version:"2.0",generator:"Armory sample display",extras:{sampleId:ref.shapeId}};
  model.accessors=accessors;
  model.bufferViews=views;
  model.buffers=[{byteLength:length},{byteLength:unpacked,extensions:{[extension]:{fallback:true}}}];
  const header=Buffer.from(JSON.stringify(model));
  const size=align(header.length);
  const words=(...numbers)=>Buffer.from(Uint32Array.from(numbers).buffer);
  const result=Buffer.concat([words(0x46546c67,2,28+size+length,size,0x4e4f534a),
    header,Buffer.alloc(size-header.length,32),words(length,0x004e4942),...chunks]);
  assert.equal(result.length,28+size+length);
  sourceBytes+=bytes.length;siteBytes+=result.length;
  assert(result.length<48e6);
  write(join(out,name),result);
  console.log(name,Math.round(bytes.length/1000),"=>",Math.round(result.length/1000),"kB");
}
for(const name of [...ref.meshFiles,"stock.glb","cords.glb","Footwear.glb"])compact(name);
assert.equal(shoes.size,0);
assert.equal(left.size,0);
const report={shapeId:ref.shapeId,sourceBytes,siteBytes,triangles,retained};
console.log(report);
write(join(out,"catalog.json"),JSON.stringify({...ref,footwear,preview:report}));
