"""Synthetic checks for the C1 insertion and finite-ray measurements."""

import unittest
from types import SimpleNamespace

import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector

from check_assembly import solid
from fitting import transform_matrix
from light_study import Trial, cast, slide, twist_path


class Trials(unittest.TestCase):
    def test_detects_obstruction_between_clear_endpoints(self):
        parts = {name: SimpleNamespace(mesh=trimesh.creation.box()) for name in ('lens', 'edge')}
        solids = {name: solid(part.mesh) for name, part in parts.items()}
        trial = Trial('pass through edge', ('lens',), ('edge',),
                      [(str(x), transform_matrix((x, 0, 0))) for x in (-2, 0, 2)])
        result = trial.check(solids, parts)
        self.assertFalse(result['cleared'])
        self.assertEqual(result['overlaps'][0]['sample'], 2)
        self.assertAlmostEqual(result['overlaps'][0]['overlapMm3'], 1.0)

    def test_contact_gap_does_not_claim_interference(self):
        parts = dict(lens=SimpleNamespace(mesh=trimesh.creation.box().apply_translation((0, 0, 1))),
                     edge=SimpleNamespace(mesh=trimesh.creation.box()))
        solids = {name: solid(part.mesh) for name, part in parts.items()}
        result = Trial('seat', ('lens',), ('edge',), slide((0, 0, 1), 2)).check(solids, parts)
        self.assertTrue(result['cleared'])
        self.assertEqual(result['nearby'][0]['gapMm'], 0)
        self.assertEqual(result['stations'], 5)

    def test_twist_reaches_final_registration(self):
        poses = twist_path(np.array([3, 1, 4]), np.array([0, -1, 0]))
        self.assertEqual(len(poses), 89)
        np.testing.assert_allclose(poses[-1][1], np.eye(4), atol=1e-10)


class Rays(unittest.TestCase):
    def test_obstruction_behind_screen_does_not_block_finite_path(self):
        for x, expected in ((0.5, [0]), (2.0, [1])):
            obstruction = trimesh.creation.box((.2, .2, .2)).apply_translation((x, 0, 0))
            probe = cast([[0, 0]], np.array([[0., 0., 0.]]), np.array([[1., 0., 0.]]),
                         RayMeshIntersector(obstruction), [])
            self.assertEqual(probe['counts'], expected)


if __name__ == '__main__':
    unittest.main()
