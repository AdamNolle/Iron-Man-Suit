"""The inspection mesh can split a vertex for shading, never move it."""
import unittest
import numpy as np
import trimesh
from polish import polish


class InspectionGeometry(unittest.TestCase):
    def test_cube_has_flat_reflections_and_every_triangle_is_preserved(self):
        original=trimesh.creation.box(extents=[12,20,2.4])
        before=original.triangles.copy()
        display=polish(original)
        self.assertEqual(len(display.vertices),24)
        self.assertTrue(original.is_volume)
        self.assertTrue(np.array_equal(before,display.triangles))
        self.assertTrue(np.allclose(display.vertex_normals[display.faces],original.face_normals[:,None,:]))
        self.assertTrue(np.array_equal(before,original.triangles))

    def test_round_sides_keep_smooth_normals_up_to_the_cut(self):
        original=trimesh.creation.cylinder(radius=6,height=5,sections=48)
        display=polish(original)
        self.assertTrue(np.array_equal(display.triangles,original.triangles))
        a=display.vertex_normals
        side=abs(a[:,2])<.8
        self.assertTrue(np.allclose(a[side,2],0))
        self.assertTrue(np.allclose(np.abs(a[~side,2]),1))
        self.assertTrue(np.allclose(np.linalg.norm(a,axis=1),1))
        self.assertTrue(np.all(np.einsum('ij,ij->i',a[side,:2],display.vertices[side,:2])>5.95))

    def test_separate_lands_and_single_face(self):
        plate=trimesh.Trimesh(vertices=[[0,0,0],[2,0,0],[2,1,0]],faces=[[0,1,2]],process=False)
        self.assertTrue(np.array_equal(plate.triangles,polish(plate).triangles))
        self.assertTrue(np.allclose(polish(plate).vertex_normals,[0,0,1]))


if __name__=="__main__":
    unittest.main()
