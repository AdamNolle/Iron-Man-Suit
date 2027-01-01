"""Read just the paired boot meshes from the active Workshop-format GLB."""
from hashlib import file_digest
import json
from pathlib import Path
import struct
from types import SimpleNamespace

import numpy as np
import trimesh

from assembly import VIEW
from footwear import register_to_trainer


REMOVE = frozenset(f'C-O{i:02}-{side}' for i in (8, 9) for side in ('L','R'))
MODES = {5123:'<u2',5125:'<u4',5126:'<f4'}


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def decode(stream, model, p, binary_offset, width):
    accessor = model['accessors'][p]
    view = model['bufferViews'][accessor['bufferView']]
    dtype = np.dtype(MODES[accessor['componentType']])
    if (view['buffer'] != 0 or 'sparse' in accessor or accessor.get('normalized')
            or int(view.get('byteStride',width*dtype.itemsize)) != width*dtype.itemsize):
        raise ValueError('Unsupported Workshop GLB accessor')
    stream.seek(binary_offset+int(view.get('byteOffset',0))+int(accessor.get('byteOffset',0)))
    n=int(accessor['count'])*width
    data=stream.read(n*dtype.itemsize)
    if len(data)!=n*dtype.itemsize:
        raise ValueError('Unexpected end of GLB binary')
    return np.frombuffer(data,dtype=dtype).reshape((-1,width))


def assets(workshop, fit):
    """Associate footwear with the exported armor, without loading the whole suit."""
    path=Path(workshop)
    manifest_path=path/'manifest.json'
    armor_path=path/'armor.glb'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    if manifest.get('units')!='mm' or not manifest.get('shapeId'):
        raise ValueError('A complete millimetre Workshop manifest with shapeId is required')
    rows={p['id']:p for p in manifest['parts']}
    if not REMOVE <= rows.keys():
        raise ValueError('Could not find all four reference shoe nodes')
    nodes={}
    with armor_path.open('rb') as stream:
        magic,version,total,used,kind=struct.unpack('<4sIII4s',stream.read(20))
        if (magic,version,kind)!=(b'glTF',2,b'JSON') or total!=armor_path.stat().st_size:
            raise ValueError('Expected a GLB v2 Workshop assembly')
        model=json.loads(stream.read(used))
        size,kind=struct.unpack('<I4s',stream.read(8))
        at=stream.tell()
        if kind!=b'BIN\x00' or size!=total-at:
            raise ValueError('Expected one self-contained Workshop GLB buffer')
        root_ids=model['scenes'][model.get('scene',0)]['nodes']
        want={k for k,row in rows.items() if row['region']=='Boots' and (row['printable'] or k in REMOVE)}
        world=np.linalg.inv(VIEW)
        for key in root_ids:
            node=model['nodes'][key]
            name=node.get('name')
            if name not in want:
                continue
            if set(node)-{'name','mesh'} or name in nodes:
                raise ValueError('Unexpected transforms or ambiguity in boot node '+name)
            primitives=model['meshes'][node['mesh']]['primitives']
            if len(primitives)!=1 or primitives[0].get('mode',4)!=4:
                raise ValueError('Unsupported boot mesh primitive '+name)
            mesh=primitives[0]
            vertices=decode(stream,model,mesh['attributes']['POSITION'],at,3)
            indices=decode(stream,model,mesh['indices'],at,1).reshape(-1,3)
            part=trimesh.Trimesh(vertices,indices,process=True).apply_transform(world)
            side=rows[name]['side']
            if rows[name]['printable']:
                if not part.is_volume:
                    raise ValueError('Exported boot geometry is not solid '+name)
                declared=np.asarray(rows[name]['bounds'],dtype=float)
                if not np.allclose(part.bounds,declared,atol=.035):
                    raise ValueError('Armor GLB disagrees with manifest bounds for '+name)
            nodes[name]=SimpleNamespace(id=name,side=side,region='Boots',printable=rows[name]['printable'],mesh=part)
    if nodes.keys()!=want:
        raise ValueError('Boot nodes are missing from the selected armor GLB')
    registration={side:register_to_trainer(fit,side,nodes['C-O09-'+side[0].upper()].mesh)
                  for side in ('left','right')}
    if not all(v['trainerFrameMatches'] for v in registration.values()):
        raise ValueError('Exported armor and current fitting differ at the trainer anchor')
    evidence=dict(armorSha256=digest(armor_path),manifestSha256=digest(manifest_path),
                  shapeId=manifest['shapeId'],revision=manifest['revision'],registration=registration)
    return SimpleNamespace(fit=fit,parts=nodes),manifest,evidence
