"""Render orthographic working proofs directly from the current assembly, in mm.

Optional review utility. Requires embreex. Does not change the build or its QC data.
Example: draft.py --region head --yaw 0 40 --out private/Reviews
"""
from pathlib import Path
import argparse
import re
import numpy as np
import trimesh
from PIL import Image
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

from assembly import assembly, movement, populate, finish_form
from geometry import COLORS, BOTH
from fitting import ROOT


def bounds(f, region):
    z = f.stature
    x = f.arm_root
    a = f.waist
    return {
        'all': ((0, 0, z/2), .68*z, z + 158),
        'head': ((0, 0, f.eye-15), 405, 385),
        'mantle': ((0, 0, f.notch-41), 962, 780),
        'torso': ((0, 0, (f.notch+a)/2), 745, f.notch-a+325),
        'waist': ((0, 0, a), 687, 588),
        'legs': ((0, 0, f.joint/2), 690, f.joint+310),
        'boot': ((0, 0, 194), 596, 480),
        'knee': ((0, 0, f.joint/2+35), 550, 520),
        'arm': ((x+88, 0, f.shoulder_height-350), 520, 1070),
        'hand': ((x+135, 0, f.shoulder_height-703), 380, 415),
        'shoulder': ((x-18, 0, f.shoulder_height-60), 440, 405),
    }[region]


def unit(v):
    return (v/np.linalg.norm(v,axis=-1,keepdims=True).clip(.00001)).astype('f')


def scene_parts(reg, args, mark):
    xyz, normals, triangles, inks, n = [], [], [], [], 0
    for p in reg.parts.values():
        if p.mark not in (BOTH, mark) or (args.only and not re.search(args.only,p.id)):
            continue
        if args.skip and re.search(args.skip,p.id):
            continue
        mesh = p.mesh
        if args.lift and p.movement == "visor" or args.open and p.movement == "wing":
            mesh = p.mesh.copy().apply_transform(movement(reg,p))
        if not args.flat:
            mesh = trimesh.graph.smooth_shade(mesh, angle=np.deg2rad(28), facet_minarea=None)
            normals.append(mesh.vertex_normals.astype('f'))
        xyz.append(mesh.vertices.astype('f'))
        triangles.append((mesh.faces+n).astype('i'))
        inks.append(np.full(len(mesh.faces), list(COLORS).index(p.finish), dtype='i'))
        n += len(mesh.vertices)
    if not args.only and not args.no_form:
        b = reg.fit.mesh() if args.display else reg.fit.body()
        xyz.append(b.vertices.astype('f'))
        triangles.append((b.faces+n).astype('i'))
        inks.append(np.full(len(b.faces), list(COLORS).index('Liner'), dtype='i'))
        if not args.flat:
            normals.append(b.vertex_normals.astype('f'))
    s = EmbreeScene()
    ids = np.concatenate(triangles)
    tree = TriangleMesh(s,vertices=np.concatenate(xyz), indices=ids)
    return s, tree, (np.concatenate(normals) if normals else None), ids, np.concatenate(inks)


def render(scene, window, args, yaw):
    center, w, h=window
    nu,nv=int(w*args.size/max(w,h)),int(h*args.size/max(w,h))
    az,el=np.deg2rad([yaw,args.pitch])
    eye=np.array([np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)],'f')
    u=np.array([np.cos(az),np.sin(az),0],'f')
    v=np.cross(eye,u)
    row,col=np.mgrid[:nv,:nu].astype('f')
    rays=np.asarray(center,'f') + (col.reshape(-1,1)/nu-.5)*u*w + (.5-row.reshape(-1,1)/nv)*v*h + eye*2400
    s,tree,normals,ids,inks=scene
    hit=s.run(rays.astype("f"),np.tile(-eye,(len(rays),1)),output=1)
    mask=hit["primID"]>=0
    idx=hit["primID"][mask]
    points=rays[mask].astype('f')-eye*hit["tfar"][mask,None]
    if normals is not None:
        bx,by=hit['u'][mask,None],hit['v'][mask,None]
        a,b,c=ids[idx].T
        N=unit(normals[a]*(1-bx-by)+normals[b]*bx+normals[c]*by)
    else:
        N=unit(hit['Ng'][mask])
    P=points+unit(hit['Ng'][mask])*.04
    palette=(np.array([list(bytes.fromhex(c)) for c in COLORS.values()],'f')/255)**2.1
    ink=inks[idx]
    base=palette[ink]
    spec=np.where(np.isin(ink,[list(COLORS).index(i) for i in ('Matte','Carbon','Liner')]),.04,1.).astype('f')[:,None]
    dark=(.25+.15*(N[:,2:3]+1))*base
    white=np.full_like(dark,0.0)
    R=2*np.sum(N*eye,axis=1,keepdims=True)*N-eye
    for dx,dy,dz,power,size,tone in (
        (-.73,1.1,.8,1.15,22,(1,.9,.82)),(.4,.65,1.25,.85,50,(.83,.93,1.0)),
        (.94,.3,-.12,.65,38,(.8,.88,1)),(-.8,-.5,.6,1.25,13,(1,.76,.59)),
        (.2,-.9,.74,1.6,22,(.73,.88,1)),(.05,.65,-.67,.21,16,(.98,.78,.84))):
        L=unit(u*dx+v*dz+eye*dy)
        lum=(N*L).sum(1).clip(0)
        live=lum>.001
        lum[live]*=s.run(P[live],np.tile(L,(live.sum(),1)))<0
        irradiance=lum[:,None]*power*np.asarray(tone,'f')
        dark+=.45*base*irradiance
        white+=irradiance*(np.sum(R*L,axis=1,keepdims=True).clip(0)**size)
    rgb=dark+white*(.028+spec*(base**.56*.54+.175))
    rgb[ink==list(COLORS).index("Ice")]=[.85,1.14,1.2]
    dst=np.zeros((nv,nu,3),'f')
    dst[:]=np.array([.146,.17,.20],'f')
    dst.reshape(-1,3)[mask]=np.clip(rgb,0,1)**.45
    return Image.fromarray(np.round(255*dst).astype('uint8'))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mark",nargs="+",choices=["43","46"],default=["46"])
    p.add_argument("--region",nargs="+",default=["all"])
    p.add_argument("--window",nargs=5,type=float,help="Custom center x y z width height in mm")
    p.add_argument("--yaw",nargs="+",type=float,default=[0])
    p.add_argument("--pitch",type=float,default=4.)
    p.add_argument("--size",type=int,default=950)
    p.add_argument("--out",type=Path,default=ROOT/"private"/"Reviews")
    p.add_argument("--tag",default="proof")
    p.add_argument("--only",help="Include IDs matching a regex")
    p.add_argument("--skip",help="Exclude IDs matching a regex")
    for name in ("full","flat","no-form","display","lift","open"):
        p.add_argument("--"+name,action="store_true")
    args=p.parse_args()
    if args.display:
        from display_form import DisplayForm
        r=(finish_form if args.full else populate)(DisplayForm())
    else:
        r=assembly(detailed=args.full)
    args.out.mkdir(parents=True,exist_ok=True)
    for mark in args.mark:
        scene=scene_parts(r,args,mark)
        for region in args.region:
            win=(args.window[:3],*args.window[3:]) if args.window else bounds(r.fit,region)
            for yaw in args.yaw:
                proof=render(scene,win,args,yaw)
                path=args.out/f"{args.tag}-{mark}-{region}-{yaw:g}.png"
                proof.save(path)
                print(path,flush=True)


if __name__=="__main__":
    main()
