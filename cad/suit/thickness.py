"""Local face-normal wall separation for paired-panel surfaces."""
import numpy as np


def separation(mesh):
    if "inner_count" not in mesh.metadata:
        return None
    n=mesh.metadata["inner_count"]
    indices=mesh.metadata["uv_faces"]
    v=mesh.vertices
    delta=(v[n:]-v[:n])[indices].mean(axis=1)
    a=mesh.face_normals[:len(delta)]
    b=mesh.face_normals[len(delta):2*len(delta)]
    walls=np.minimum(-np.sum(a*delta,axis=1),np.sum(b*delta,axis=1))
    return dict(minimum=round(float(walls.min()),3),p05=round(float(np.percentile(walls,5)),3),
                median=round(float(np.median(walls)),3),folded=int(np.sum(walls<=0)))


if __name__=="__main__":
    from assembly import assembly
    for p in assembly().parts.values():
        w=separation(p.mesh)
        if w and p.printable and p.side!="right" and (w["minimum"]<1 or w["p05"]<1.15):
            print(p.id,w)
