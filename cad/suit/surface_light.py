"""Compact per-mark contact shading, calculated on assembled CAD surfaces.

No print, feature, dimension or pose data is modified. The GLB stores two
independent ambient-access samples on the same vertices. The viewer discards
this closed-suit information when the pose or set of visible parts changes.
The non-fitted export uses its own mannequin exclusively.
"""
from __future__ import annotations
import math
import time
import numpy as np
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

# Geometry has already been transformed to metres in the GLB coordinate frame.
RADIUS=.049
LIFT=.000155
BLOCK=86000


def unit(v):
    return v/np.maximum(1.e-9,np.sqrt((v*v).sum(axis=1,keepdims=True)))


def occlusion(scene,points,normals,samples):
    """Cosine-weighted hemisphere with an independent spin at every point."""
    rng=np.random.default_rng(82)
    shade=np.empty(len(points),dtype='f')
    for j in range(0,len(points),BLOCK):
        n=unit(normals[j:j+BLOCK])
        seed=np.where((np.abs(n[:,1:2])<.92),np.array([0,1,0],'f'),np.array([0,0,1],'f'))
        a=unit(np.cross(seed,n))
        b=np.cross(n,a)
        phase=rng.random((len(n),1),dtype='f')*math.tau
        base=points[j:j+BLOCK]+n*LIFT
        dark=np.zeros(len(n),dtype='f')
        for k in range(samples):
            # Stratify radius to avoid sampling the same ring repeatedly.
            r2=(k+.5)/samples
            phi=phase+k*2.39996323
            v=n*math.sqrt(1-r2)+math.sqrt(r2)*(np.sin(phi)*a+np.cos(phi)*b)
            span=np.full(len(n),RADIUS,dtype='f')
            d=scene.run(base,v.astype('f',copy=False),span,query='DISTANCE')
            dark+=(1-d/RADIUS)**1.5
        shade[j:j+len(n)]=dark/samples
    return shade


def bake(scene,names,samples=20):
    """Filter ray noise along edges of each smooth island. Never mix plates."""
    start=time.monotonic()
    if samples<1:
        raise ValueError("Need at least one ray per vertex")
    for index,mark in enumerate(('43','46')):
        keys=[k for k in scene.geometry if k in names and names[k] in ('Common',mark)]
        xyz=[]
        indices=[]
        nn=[]
        startpoints=[0]
        for k in keys:
            mesh=scene.geometry[k]
            xyz.append(np.ascontiguousarray(mesh.vertices,dtype='f'))
            indices.append(mesh.faces.astype('i')+startpoints[-1])
            nn.append(np.ascontiguousarray(mesh.vertex_normals,dtype='f'))
            startpoints.append(startpoints[-1]+len(mesh.vertices))
        geom=EmbreeScene()
        v=np.concatenate(xyz)
        faces=np.concatenate(indices)
        # Keep the triangle owner alive until the last ray has finished.
        surface=TriangleMesh(geom,vertices=v,indices=faces)
        dark=occlusion(geom,v,np.concatenate(nn),samples)
        del surface,geom
        pairs=np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]))
        src,dst=pairs.T
        width=np.sqrt(((v[src]-v[dst])**2).sum(axis=1))
        w=1/(1+(width/.009)**2)
        weight=np.maximum(1.e-8,np.bincount(src,weights=w,minlength=len(v)))
        for _ in range(2):
            mean=np.bincount(src,weights=dark[dst]*w,minlength=len(v))/weight
            dark=.49*dark+.51*mean
        values=np.rint(np.clip(1-dark,0,1)*255).astype('u1')
        for k,j,h in zip(keys,startpoints,startpoints[1:]):
            mesh=scene.geometry[k]
            attrs=mesh.vertex_attributes
            # Four-component unsigned bytes give the required 4-byte stride.
            data=attrs.get('_ACCESS')
            if data is None:
                data=attrs['_ACCESS']=np.full((len(mesh.vertices),4),255,dtype='u1')
            data[:,index]=values[j:h]
        print('Light study',mark,len(v),'vertices',round(time.monotonic()-start,2),'s',flush=True)
