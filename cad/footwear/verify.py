"""Verify paired optional footwear artifacts without loading armor geometry."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
import struct
from zipfile import ZipFile

import numpy as np


def checksum(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def render_bounds(path):
    with path.open('rb') as file:
        magic,v,size,n,kind=struct.unpack('<4sIII4s',file.read(20))
        if (magic,v,size,kind)!=(b'glTF',2,path.stat().st_size,b'JSON'):
            raise ValueError('Invalid GLB header in '+path.name)
        data=json.loads(file.read(n))
    result={}
    for node in data['nodes']:
        if 'mesh' not in node:
            continue
        instructions=data['meshes'][node['mesh']]['primitives']
        if len(instructions)!=1:
            raise ValueError('Expected one renderer mesh per shoe component')
        ref=data['accessors'][instructions[0]['attributes']['POSITION']]
        name=node['name']
        if name in result or set(node)-{'name','mesh','extras'}:
            raise ValueError('Shoe vertices must be in the recorded common viewer frame')
        result[name]=np.array([ref['min'],ref['max']])
    return result


def validate(workshop, directory):
    garment=read_json(workshop/'manifest.json')
    views=read_json(directory/'Footwear-view.json')
    doc=read_json(directory/'Footwear-manifest.json')
    proofs=read_json(directory/'Footwear-proof.json')
    evidence=views['source']
    if (evidence['manifestSha256']!=checksum(workshop/'manifest.json') or
            evidence['armorSha256']!=checksum(workshop/'armor.glb') or
            evidence['shapeId']!=garment['shapeId'] or doc['source']!=evidence or proofs['source']!=evidence):
        raise ValueError('Footwear and base armor exports differ')
    original={p['id'] for p in garment['parts']}
    replacement=set(views['excludedPartIds'])
    assert len(replacement)==4 and replacement<=original
    added={p['id']:p for p in views['addedParts']}
    if len(added)!=20 or original&added.keys() or set(added)!={d['id'] for d in doc['parts']}:
        raise ValueError('Changed footwear viewer ID mapping')
    bounds=render_bounds(directory/'Footwear.glb')
    if set(bounds)!=set(added):
        raise ValueError('GLB and view metadata name different parts')
    for identity,row in added.items():
        view=np.asarray(row['bounds'])[:,[0,2,1]]/1000
        view[:,2]*=-1
        expected=np.sort(view,axis=0)
        if not np.allclose(bounds[identity],expected,atol=1e-6):
            raise ValueError('GLB and fitted world bounds differ '+identity)
        if checksum(directory/row['sourceFile'])!=row['sha256']:
            raise ValueError('Print changed for '+identity)
    for side in ('left','right'):
        visible=render_bounds(directory/(side+'-on-suit.glb'))
        expected={k for k,v in added.items() if v['side']==side}
        if set(visible)!=expected or any(not np.array_equal(visible[k],bounds[k]) for k in expected):
            raise ValueError('Separate and combined GLB differ for '+side)
    for row in views['artifacts'].values():
        if row['sha256']!=checksum(directory/row['path']):
            raise ValueError('View artifact hash differs')
    if doc['projects']:
        seen=Counter()
        for project in doc['projects']['projects']:
            f=directory/project['project']
            if checksum(f)!=project['projectSha256'] or project['verifiedPartCount']!=len(project['parts']):
                raise ValueError('Saved checked 3MF changed '+f.name)
            with ZipFile(f) as bundle:
                if bundle.testzip() is not None:
                    raise ValueError('Damaged 3MF archive '+f.name)
            for part in project['parts']:
                if part['id'] in added:
                    if part['sha256']!=added[part['id']]['sha256']:
                        raise ValueError('Mismatched printable part on '+f.name)
                    seen[part['id']]+=1
        if seen!=Counter(added.keys()):
            raise ValueError('Each footwear print needs exactly one 3MF project')
    return {'pairedShapeId':evidence['shapeId'],'footwearMeshes':len(added),
            'printBeds':len(doc['projects']['projects']) if doc['projects'] else 0}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workshop',type=Path,required=True)
    p.add_argument('--output-dir',type=Path)
    args=p.parse_args()
    print(json.dumps(validate(args.workshop,args.output_dir or args.workshop/'Footwear'),indent=2))
