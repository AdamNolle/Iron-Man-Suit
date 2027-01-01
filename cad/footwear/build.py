"""Build the optional registered TPU footwear kit for a local suit export."""
from __future__ import annotations

import argparse
import json
from math import ceil
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import numpy as np
import trimesh


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SUIT=ROOT/'cad'/'suit'
sys.path.insert(0,str(SUIT))

from assembly import VIEW
from fitting import Fit, PRIVATE
from footwear import frame, manifold, solid_shape, trimesh_solid
from geometry import COLORS
from shapely.geometry import box

from bootsole import strap, stud
from fabrication import slice_projects
from layout import last_surrogate, qualify, ready_to_print
from proof import release_checks, shell_clearance
from source_view import REMOVE, assets, digest
from uppers import IDS, prototype_enclosed


FINISHES={'heel-sole':'Carbon','toe-sole':'Carbon','heel-cup':'Crimson','vented-toe-vamp':'Crimson',
          'medial-quarter':'Garnet','lateral-quarter':'Garnet','instep-band':'Carbon',
          'medial-seam-link':'Pewter','lateral-seam-link':'Pewter','toe-bumper':'Garnet'}
LABELS={'heel-sole':'Heel sole and receiving ramp','toe-sole':'Forefoot sole and scarf tongue',
        'vented-toe-vamp':'Vented vamp and tongue','heel-cup':'Low heel cup','medial-quarter':'Medial quarter',
        'lateral-quarter':'Lateral quarter','instep-band':'Adjustable lateral release band',
        'medial-seam-link':'Medial sole lap link','lateral-seam-link':'Lateral sole lap link','toe-bumper':'Rounded toe bumper'}
OFFSETS={'heel-sole':(-55,-29,-12),'toe-sole':(39,12,-13),'vented-toe-vamp':(68,15,15),
         'heel-cup':(-91,-45,19),'medial-quarter':(-123,3,12),'lateral-quarter':(114,9,6),
         'instep-band':(8,4,35),'medial-seam-link':(-76,-3,-1),'lateral-seam-link':(73,-1,-6),
         'toe-bumper':(51,64,6)}
STOCK={'product':'Overture TPU 95A Matte Black, 1.75 mm, 1 kg','sku':'VFTBLK17511',
       'manufacturer':'Overture','checkedAt':'2027-01-01','listUSD':22.99,
       'url':'https://overture3d.com/products/overture-tpu','manufacturerNozzleC':[210,230]}


def json_out(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def location(path,root):
    return {'path':path.relative_to(root).as_posix(),'sha256':digest(path)}


def export_scene(path,scene):
    path.write_bytes(trimesh.exchange.gltf.export_glb(scene,include_normals=True))


def stl(path,mesh,root):
    placed,yaw=ready_to_print(mesh)
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(placed.export(file_type='stl'))
    reopened=trimesh.load_mesh(path,process=True)
    if (not reopened.is_volume or reopened.body_count!=1 or
            not np.allclose(reopened.extents,placed.extents,atol=.0005)):
        raise ValueError('Invalid full-scale print geometry for '+path.stem)
    return dict(file=path.relative_to(root).as_posix(),sha256=digest(path),yawDeg=yaw,
                sizeMm=np.round(placed.extents,3).tolist(),solidVolumeMm3=round(float(reopened.volume),3))


def add_shape(scene,mesh,name):
    scene.add_geometry(mesh,node_name=name,geom_name=name)


def decorate(mesh, finish):
    mesh.visual.face_colors=trimesh.visual.color.hex_to_rgba('#'+COLORS[finish].lstrip('#'))
    return mesh


def fit_checks(fit, side, model):
    from foot_proxy import provisional_foot
    from mannequin import leg_stations
    foot,assumptions=provisional_foot(fit,side,leg_stations)
    local=foot.copy().apply_transform(np.linalg.inv(frame(fit,side)))
    body=manifold(local)
    details={}
    for name in ('vented-toe-vamp','instep-band'):
        solid=manifold(model[name])
        details[name]={'minGapMm':round(float(solid.min_gap(body,5.)),4),
                       'overlapVolumeMm3':round(float((solid^body).volume()),6)}
    return assumptions,details


def footwear_sides(fit, roomier, destination):
    catalog={}
    additions=[]
    combined=trimesh.Scene()
    books={}
    details={}
    for side in ('left','right'):
        dim,shape,flat,formed,seats,seam,connections=prototype_enclosed(fit,side,roomier=roomier)
        pos=frame(fit,side)
        side_scene=trimesh.Scene()
        separate=trimesh.Scene()
        world=trimesh.Scene()
        side_records={}
        suffix=side[0].upper()
        for name,mesh in formed.items():
            label='C-'+IDS[name]+'-'+suffix
            bill=stl(destination/'Print'/side/(label+'.stl'),flat[name],destination)
            side_records[label]=dict(bill,kind=name,connections=connections.get(name,{}))
            worn=decorate(mesh.copy(),FINISHES[name])
            view=worn.copy().apply_transform(pos)
            bounds=view.bounds.round(3).tolist()
            add_shape(world,view.copy(),label)
            view.apply_transform(VIEW)
            add_shape(side_scene,view,label)
            add_shape(combined,view.copy(),label)
            sep=worn.apply_translation(OFFSETS[name]).apply_transform(VIEW)
            add_shape(separate,sep,label)
            additions.append(dict(id=label,name=LABELS[name],mark='Common',side=side,region='Boots',
                                  finish=FINISHES[name],mount='printed-footwear-trial',movement='',
                                  optional=True,printable=True,bounds=bounds,printSize=bill['sizeMm'],
                                  sourceFile=bill['file'],sha256=bill['sha256'],
                                  filament='TPU 95A',volume=bill['solidVolumeMm3']))
        last,forms=last_surrogate(dim,shape,seam)
        for name,mesh in zip(('last-heel-trial','last-toe-trial'),forms,strict=True):
            side_records[name]=dict(stl(destination/'Print'/side/(name+'.stl'),mesh,destination),kind=name)
        export_scene(destination/(side+'-on-suit.glb'),side_scene)
        export_scene(destination/(side+'-assembly-mm.glb'),world)
        export_scene(destination/(side+'-exploded.glb'),separate)
        catalog[side]={'parts':side_records}
        book_fit, clearance=fit_checks(fit,side,formed)
        books[side]={'dim':dim,'shape':shape,'seats':seats,'seam':seam,'last':last,'forms':formed,
                     'crown':list(zip(book_fit['crownStationsProportion'],book_fit['trialCrownHeightsMm'],strict=True))}
        names=['vented-toe-vamp','toe-bumper','heel-cup','medial-quarter','lateral-quarter']
        solids={name:manifold(formed[name]) for name in names}
        overlaps=[]
        for i,a in enumerate(names):
            for b in names[i+1:]:
                overlap=float((solids[a]^solids[b]).volume())
                if overlap>.01:
                    overlaps.append({'parts':[a,b],'overlapVolumeMm3':round(overlap,5)})
        details[side]=dict(vampAndBand=clearance,upperFreeLaps=overlaps,
                           **qualify(formed['heel-sole'],formed['toe-sole']))
    export_scene(destination/'Footwear.glb',combined)
    return catalog,additions,books,details


def add_coupon(destination):
    base=box(-10,-13,10,13).buffer(-2.5).buffer(2.5)
    lug=trimesh_solid(solid_shape(base,0.,5.0)+stud(np.array([0.,0.]),5.))
    link,_=strap(36.,18.,1,'latch-link')
    return {'parts':{n:dict(stl(destination/'Print'/'coupon'/(n+'.stl'),m,destination),kind=n)
                     for n,m in {'latch-platform':lug,'latch-link':link}.items()}}


def totals(projects):
    by={}
    for label, select in [('pair',lambda r:r['profile']!='last' and not r['id'].startswith('coupon-')),
                          ('lasts',lambda r:r['profile']=='last'),('coupon',lambda r:r['id'].startswith('coupon-'))]:
        rows=[r for r in projects if select(r)]
        by[label]={'grams':round(sum(r['filamentGrams'] for r in rows),2),
                   'hours':round(sum(r['estimatedSeconds'] for r in rows)/3600,2),'beds':len(rows)}
    grams=round((by['pair']['grams']+by['coupon']['grams'])*1.15,2)
    return dict(**by,spool={'minimumGramsWith15PctReserve':grams,'oneKgSpools':ceil(grams/1000),
                            'purchaseUSD':round(ceil(grams/1000)*STOCK['listUSD'],2)},
                source=STOCK)


def archive_release(root):
    members=[p for p in sorted(root.rglob('*')) if p.is_file() and p.suffix in {'.pdf','.json','.stl','.3mf','.glb','.png'}]
    archive=root/'Footwear.zip'
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=2) as out:
        for member in members:
            out.write(member,member.relative_to(root).as_posix(),
                      compress_type=ZIP_STORED if member.suffix=='.3mf' else ZIP_DEFLATED)
    with ZipFile(archive) as out:
        if out.testzip() is not None:
            raise ValueError('Could not reopen the optional footwear package')


def build(args, stage, fit, reg, source):
    roomier=args.variant=='roomier'
    catalog,additions,books,proof=footwear_sides(fit,roomier,stage)
    catalog['coupon']=add_coupon(stage)
    if not args.skip_motion:
        for side in ('left','right'):
            proof[side]['shell']=shell_clearance(reg,side,roomier=roomier)
            armor={p.id:(p.mesh.bounds,manifold(p.mesh)) for p in reg.parts.values()
                   if p.printable and p.side==side}
            access=release_checks(fit,side,roomier,armor)
            proof[side]['thumb']={k:{'nearestSearchMm':min(p['gapMm'] for p in v),
                                      'count':len(v),'contactCount':sum(bool(p['armorContacts']) for p in v)}
                                  for k,v in access['sampledThumbPullPaths'].items()}
    from fit_book import packet
    packet(stage/'Footwear-fit.pdf',books,proof)
    json_out(stage/'Footwear-proof.json',dict(source=source,fits=proof,physicalWearHold=True))
    paths=['Footwear.glb','left-on-suit.glb','right-on-suit.glb','left-exploded.glb','right-exploded.glb']
    view_meta=dict(schema='iron-suit-footwear-view-v1',source=source,variant=args.variant,
                   sceneUnits='m',engineeringUnits='mm',axis='x,z,-y',metersPerMm=.001,
                   assembly='Footwear.glb',artifacts={p:location(stage/p,stage) for p in paths},
                   excludedPartIds=sorted(REMOVE),addedParts=additions,physicalWearHold=True)
    json_out(stage/'Footwear-view.json',view_meta)
    production=slice_projects(stage,catalog,args.hotend) if not args.geometry_only else None
    if production:
        part_beds={p['id']:r['id'] for r in production['projects'] for p in r['parts'] if p['id'].startswith('C-WF')}
        if set(part_beds)!={p['id'] for p in additions}:
            raise ValueError('Incomplete optional footwear print inventory')
        for p in additions:
            p['project']=part_beds[p['id']]
    details=dict(schema='iron-suit-footwear-inventory-v1',source=source,variant=args.variant,
                 parts=additions,auxiliary=catalog,proof=location(stage/'Footwear-proof.json',stage),
                 fittingPacket=location(stage/'Footwear-fit.pdf',stage),
                 projects=production,stock=STOCK,estimate=totals(production['projects']) if production else None,
                 physicalWearHold=True)
    json_out(stage/'Footwear-manifest.json',details)
    if production:
        archive_release(stage)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workshop',type=Path,default=PRIVATE/'Workshop')
    parser.add_argument('--output-dir',type=Path)
    parser.add_argument('--measurement',type=Path,default=PRIVATE/'mark46-fit.json')
    parser.add_argument('--variant',choices=('enclosed','roomier'),default='roomier')
    parser.add_argument('--hotend',type=int,default=225,metavar='210..230')
    parser.add_argument('--geometry-only',action='store_true')
    parser.add_argument('--skip-motion',action='store_true',help='Skip shell sweep and thumb test; retain the form gap check')
    args=parser.parse_args()
    destination=(args.output_dir or args.workshop/'Footwear').resolve()
    allowed=[(ROOT/'private').resolve(),(ROOT/'build').resolve()]
    if not any(destination!=root and destination.is_relative_to(root) for root in allowed):
        parser.error('Fitted footwear output must remain under private/ or build/')
    if not 210<=args.hotend<=230:
        parser.error('Use a starting hotend temperature for the quoted 210–230 C material')
    fit=Fit(args.measurement)
    reg,_,source=assets(args.workshop,fit)
    source['cadSourceSha256']={p.name:digest(p) for p in (
        HERE/'bootsole.py', HERE/'uppers.py', HERE/'layout.py', SUIT/'footwear.py', SUIT/'foot_proxy.py')}
    destination.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='shoe-stage-',dir=destination) as tmp:
        stage=Path(tmp)
        build(args,stage,fit,reg,source)
        order={'Footwear-view.json':1,'Footwear-manifest.json':2}
        files=sorted([p for p in stage.rglob('*') if p.is_file()],key=lambda p:order.get(p.name,0))
        for file in files:
            to=destination/file.relative_to(stage)
            to.parent.mkdir(parents=True,exist_ok=True)
            file.replace(to)
    print('Footwear:',destination,flush=True)


if __name__=='__main__':
    main()
