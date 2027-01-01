"""Check the physical slot centers, visible outline and MK3S+ side in the shipped grip solids."""
from pathlib import Path
import unittest
import numpy as np
import trimesh
from shapely.geometry import LineString, Point

PARTS=Path(__file__).resolve().parent/"parts"


def stencil(name,z=1.2):
    mesh=trimesh.load_mesh(PARTS/(name+".stl"))
    mid=mesh.section(plane_origin=[0.,0.,z],plane_normal=[0.,0.,1.])
    from shapely.geometry import Polygon
    loops=sorted((Polygon(o[:,:2]) for o in mid.discrete),key=lambda r:-r.area)
    return Polygon(loops[0].exterior,[l.exterior for l in loops[1:]])


class Controls(unittest.TestCase):
    def test_datums(self):
        for name,dims in {"open":(21,60,4.8),"close":(21,60,3.2),
                          "peel-12":(22,32,4.55),"peel-25":(34,32,4.55),
                          "peel-50":(59,32,4.55),"peel-25-chest":(34,32,4.55),
                          "peel-50-chest":(59,32,4.55)}.items():
            with self.subTest(grip=name):
                solid=trimesh.load_mesh(PARTS/(name+".stl"))
                self.assertTrue(solid.is_volume and solid.body_count==1)
                self.assertTrue(np.allclose(solid.extents,dims,atol=.022))
                self.assertAlmostEqual(solid.bounds[0,2],0.,places=3)
                self.assertTrue(np.allclose(solid.bounds.mean(axis=0)[:2],[0,0],atol=.012))

    def test_round_lead_eyes(self):
        for name in ("open","close"):
            for z in (.1,1.,2.25):
                with self.subTest(grip=name,z=z):
                    s=stencil(name,z)
                    # The thin closing tab has two flank engravings and an
                    # arrow visible at 2.25 mm. They stop above the flat base.
                    self.assertEqual(len(s.interiors),5 if name=="close" and z>2.06 else 2)
                    for y in (18,24):
                        self.assertTrue(s.disjoint(Point(0,y).buffer(1.88)))
                        self.assertTrue(s.intersects(Point(0,y).buffer(1.92)))

    def test_web_throats(self):
        for name,width,breadth in (("peel-50",59,50),("peel-25",34,25),
                                   ("peel-50-chest",59,50),("peel-25-chest",34,25),("peel-12",22,12)):
            for z in (.10,1.2,2.72):
                with self.subTest(grip=name,z=z):
                    s=stencil(name,z)
                    self.assertEqual(len(s.interiors),2)
                    for y in (1,9):
                        axis=LineString([(-width/2+6,y),(width/2-6,y)])
                        self.assertTrue(s.disjoint(axis.buffer(2.03)))
                        self.assertTrue(s.intersects(axis.buffer(2.07)))
                        self.assertTrue(s.disjoint(LineString([(-breadth/2,y),(breadth/2,y)]).buffer(.60,cap_style=2)))


if __name__=="__main__":
    unittest.main()
