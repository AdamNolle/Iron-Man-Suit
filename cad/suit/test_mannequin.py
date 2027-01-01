"""Regressions for the shared fitting geometry. All measurements are fictional."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import trimesh

from assembly import assembly, populate, shape_id
from controls import GUIDE_POST, route
from display_form import DisplayForm
from fitting import Fit, SIDES
from footwear import register_to_trainer
from mannequin import perimeter, trunk, upper_limb
from stance import Stance


class FittingFormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = DisplayForm()
        cls.registry = populate(cls.example)

    def test_one_closed_skin_in_three_poses(self):
        fit = self.example
        body = fit.body()
        rig = Stance(fit, self.registry.parts)
        for mesh in (body, fit._reach, rig.model(body)):
            self.assertTrue(mesh.is_volume)
            self.assertEqual(mesh.body_count, 1)
            self.assertTrue(mesh.is_winding_consistent)
            self.assertTrue(np.isfinite(mesh.vertices).all())
        for ident, matrix in rig.moves.items():
            rotation = matrix[:3, :3]
            np.testing.assert_allclose(rotation.T @ rotation, np.eye(3), atol=1e-10, err_msg=ident)
            self.assertAlmostEqual(np.linalg.det(rotation), 1.)

    def test_torso_loops_survive_meshing(self):
        fit = self.example
        core = trunk(fit)
        for key, section in fit.outline.items():
            mesh = core.section(plane_normal=[0,0,1], plane_origin=[0,0,section["z"]])
            self.assertEqual(len(mesh.discrete), 1, key)
            # The stitched surface is polygonal. Limit discretization loss
            # independently of the equation that solves the ideal section.
            self.assertAlmostEqual(mesh.length, fit.mm[key+"_loop"], delta=1., msg=key)
            inhaled = perimeter(section["inhaledWidth"],section["inhaledDepth"],section["power"])
            target = fit.mm["chest_full"] if key=="chest" else fit.mm[key+"_loop"]
            self.assertAlmostEqual(inhaled,target,places=6)
        for sign,side in SIDES.items():
            for i, key in [(4,"ankle_loop"), (8,"calf_loop"),(-1,"knee_loop")]:
                _,rx,ry,*_ = fit.legs[sign][i]
                self.assertAlmostEqual(perimeter(2*rx,2*ry),fit.mm[key+"_"+side],places=5)

    def test_both_arms_and_feet(self):
        f = self.example
        for side in SIDES.values():
            sign = 1 if side=="left" else -1
            self.assertEqual(f.arm_info[side]["upper_mockup"], f.mm["upper_arm_"+side])
            self.assertEqual(f.arm_info[side]["lower_mockup"], f.mm["forearm_"+side])
            self.assertGreaterEqual(len(upper_limb(f, sign)),7)
            sole = self.registry.parts["C-O09-"+side[0].upper()]
            self.assertTrue(register_to_trainer(f,side,sole.mesh)["trainerFrameMatches"])
            self.assertGreater(f.mannequin.shoes[side]["assumedOutlineInsetMm"],0)
            self.assertTrue(self.registry.parts["C-KN01-"+side[0].upper()].mesh.is_volume)
        self.assertFalse(any(key.startswith(("C-KF","C-YK")) for key in self.registry.parts))

    def test_tape_input_and_shapes_independent_of_scan(self):
        f = self.example
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"fit.json"
            payload = json.dumps(dict(unit="mm",format="mark46-fit-v1",measurements=f.mm))
            path.write_text(payload,encoding="utf-8")
            with patch("assembly.source_scan",side_effect=AssertionError("No implicit scan lookup")):
                result = assembly(measurement=path,detailed=False)
            archive = Path(tmp)/"comparison.ply"
            # This Y-up sample has an intentionally implausible waist and hip.
            mesh = trimesh.creation.box([1.21,f.stature/1000.,1.1])
            mesh.visual.vertex_colors = [136,72,225,255]
            mesh.export(archive)
            with_scan = Fit(path, archive)
            self.assertTrue(len(with_scan.raw))
            self.assertFalse(with_scan.report()["scan_used_for_cad"])
            np.testing.assert_array_equal(with_scan.body().vertices, f.body().vertices)
            self.assertEqual(shape_id(result),shape_id(populate(with_scan)))
            self.assertEqual(path.read_text(encoding="utf-8"),payload)
            self.assertEqual(f.mm,with_scan.mm)

    def test_open_and_close_paths_match_manufactured_guide_posts(self):
        reg = self.registry
        # The post cylinder is 11 mm in diameter. Intersect its mid-plane
        # in the same hinge frame used by route(), independently of the SCAD.
        from hardware import hand
        bracket = hand("gate-foot")
        stop = reg.fit.a["rear_open_degrees"]
        for opening in (True,False):
            paths = [route(reg.fit,opening,d) for d in range(stop+1)]
            xy = np.array(GUIDE_POST[opening])
            for path in paths:
                np.testing.assert_allclose(np.linalg.norm(path.cord[1:-1,:2]-xy,axis=1),6.65,atol=1e-5)
                self.assertGreaterEqual(path.lever,15.)
                self.assertGreater(path.bend,20.)
                self.assertTrue(3.<path.wrap<180.)
            height = paths[0].cord[0,2]
            ring = bracket.section(plane_origin=[0,0,height],plane_normal=[0,0,1])
            radii = [np.linalg.norm(loop[:,:2]-xy,axis=1) for loop in ring.discrete]
            self.assertTrue(any(np.max(np.abs(dist-5.5))<.08 for dist in radii))
            slope = np.diff([p.length for p in paths])
            self.assertTrue(np.all(slope<0) if opening else np.all(slope>0))


if __name__ == "__main__":
    unittest.main()
