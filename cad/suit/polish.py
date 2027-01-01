"""Shading for cut metal faces. The triangulated build remains unchanged."""
from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import trimesh


def polish(mesh, angle=25., weight=.23):
    """Split sharp edges locally and recover a normal for each smooth fan.

    A groove or countersink can be connected to the main plate at a distant
    vertex. A connected-component test on whole faces softens those corners.
    Link the *corners* adjoining each edge so that a polished plane keeps
    its reflection right up to the bevel. No vertices move. This is for the
    preview and the stills only. The manufacturing mesh stays watertight.
    """
    f=np.asarray(mesh.faces)
    n=mesh.face_normals
    total=f.size
    if not total:
        return mesh.copy()
    first,second=mesh.face_adjacency.T
    keep=np.einsum("ij,ij->i",n[first],n[second])>np.cos(np.deg2rad(angle))
    left,right=first[keep],second[keep]
    ends=mesh.face_adjacency_edges[keep]

    def corners(face):
        return (face[:,None]*3+np.argmax(f[face,None,:]==ends[:,:,None],axis=2)).ravel()

    a,b=corners(left),corners(right)
    arcs=coo_matrix((np.ones(len(a),dtype=np.int8),(a,b)),shape=(total,total))
    count,labels=connected_components(arcs,directed=False)
    # One original vertex per fan. Preserve triangle and winding order.
    index=np.empty(count,dtype=np.int32)
    index[labels]=f.ravel()
    if not np.array_equal(index[labels],f.ravel()):
        raise ValueError("Adjacent fan spans unrelated corners")
    w=(np.maximum(mesh.area_faces,1.e-12)**weight)[:,None]*mesh.face_angles
    avg=np.empty((count,3))
    for i in range(3):
        avg[:,i]=np.bincount(labels,(w*n[:,i,None]).ravel(),minlength=count)
    size=np.linalg.norm(avg,axis=1)
    bad=size<1.e-10
    avg/=np.maximum(1.e-10,size[:,None])
    if bad.any():
        incident=np.empty(count,dtype=np.int32)
        incident[labels]=np.arange(total,dtype=np.int32)//3
        avg[bad]=n[incident[bad]]
    result=trimesh.Trimesh(vertices=mesh.vertices[index],faces=labels.reshape((-1,3)),
                          vertex_normals=avg,process=False)
    if "webUV" in mesh.metadata:
        result.metadata.update(webUV=mesh.metadata["webUV"][index],
                               webWidth=mesh.metadata["webWidth"],webCode=mesh.metadata["webCode"])
    wash=mesh.metadata.get("wash")
    if wash is not None and len(mesh.vertices)==2*len(wash):
        # First layer of vertices is always the untouched inner skin.
        result.vertex_attributes["_WASH"]=np.concatenate((np.zeros_like(wash),wash))[index]
    fields=mesh.metadata.get("integratedTrimFields",())
    if not fields and (trim:=mesh.metadata.get("integratedTrimMask")) is not None:
        fields=((None,trim),)
    for i,(_,trim) in enumerate(fields):
        if len(mesh.vertices)!=2*len(trim):
            raise ValueError("Integral trim mask must describe the outer skin")
        name="_TRIM" if i==0 else f"_TRIM{i}"
        result.vertex_attributes[name]=np.concatenate((np.zeros_like(trim),trim))[index]
    return result
