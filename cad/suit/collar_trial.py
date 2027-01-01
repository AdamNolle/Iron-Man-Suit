"""Screen the draped shirt folds against the helmet and the stationary hard shells.

Uses the same millimeter geometry and skinning weights as the still and
live fitted views. This is a sampled digital check. It cannot characterize
a real textile, clearance to hair or the paths the wearer will actually take.
"""
import numpy as np
import trimesh
from trimesh.collision import CollisionManager
from collar import neck_field, STOCK

class CollarTrial:
    def __init__(self, reg):
        self.fit=reg.fit
        self.fixed=CollisionManager()
        self.helmet=CollisionManager()
        self.links=[]
        self.folds=[]
        for key,p in reg.parts.items():
            if p.mesh.metadata.get("stockGroup")==STOCK:
                self.folds.append(p.mesh)
            elif p.region=="Helmet" and p.mount!="display":
                self.helmet.add_object(key,p.mesh)
                self.links.append(key)
            elif p.printable and p.mesh.bounds[1,2]>self.fit.notch-35.:
                self.fixed.add_object(key,p.mesh)
        self.mesh=trimesh.util.concatenate(self.folds)
        self.source=self.mesh.vertices.copy()

    def sample(self, matrix):
        """Nearest triangle distances in mm and min local volume change at a mesh vertex."""
        points,det=neck_field(self.fit,self.source,matrix,gradients=True)
        self.mesh.vertices=points
        for key in self.links:
            self.helmet.set_transform(key,matrix)
        def gap(manager):
            distance,key=manager.min_distance_single(self.mesh,return_name=True)
            return [round(float(distance),4),key]
        return dict(helmet=gap(self.helmet),fixed=gap(self.fixed),jacobian=round(float(det.min()),5))
