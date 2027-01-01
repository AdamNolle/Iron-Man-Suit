"""Private-data-free checks on attachment geometry. Run from cad/suit."""
import json
import unittest
from types import SimpleNamespace

import numpy as np
import trimesh
from shapely import Polygon

from arms import build_arms
from check_assembly import solid
from display_form import DisplayForm
from geometry import Registry
from legs import build_legs
from machined import plan
from recess import Pen, cut_depth
from ribbon_tabs import chart
from stitches import all_holds, survey
from thickness import separation


class WovenReturn(unittest.TestCase):
    def test_all_display_slots_have_watertight_paired_ribbons(self):
        pilot = Registry(DisplayForm())
        build_arms(pilot)
        data = json.loads(json.dumps(chart(pilot)))
        bridges = data["bridges"]
        self.assertEqual(len(bridges), 28)
        self.assertEqual({k for k,p in pilot.parts.items() if p.mount=="digit"}, set(bridges))
        for k, row in bridges.items():
            with self.subTest(plate=k):
                via = trimesh.Trimesh(row["verticesMm"], data["triangles"], process=False)
                self.assertTrue(via.is_volume)
                plate = pilot.parts[k].mesh
                self.assertGreater(solid(via).min_gap(solid(plate), 1.), .04)
                self.assertAlmostEqual(np.linalg.norm(via.vertices[0]-via.vertices[3]), 4., places=3)

    def test_each_knit_finger_reaches_its_backing_without_piercing_a_plate(self):
        from fitting import SIDES
        from glove_layer import finger
        from stance import Stance
        from trimesh.collision import CollisionManager

        pilot=Registry(DisplayForm())
        build_arms(pilot)
        rig=Stance(pilot.fit,pilot.parts)
        for sign,side in SIDES.items():
            sleeves=[finger(pilot,sign,j) for j in range(5)]
            for relaxed in (False,True):
                body=CollisionManager()
                form=pilot.fit.mesh()
                body.add_object("palm",rig.model(form) if relaxed else form)
                hard=CollisionManager()
                foundation=CollisionManager()
                for key,p in pilot.parts.items():
                    if p.side!=side or p.region!="Hands":
                        continue
                    obj=p.mesh.copy().apply_transform(rig.moves[rig.links[key]]) if relaxed else p.mesh
                    if p.printable:
                        hard.add_object(key,obj)
                    elif p.mesh.metadata.get("digitLink"):
                        foundation.add_object(key,obj)
                for j,sleeve in enumerate(sleeves):
                    shell=rig.model(sleeve) if relaxed else sleeve
                    with self.subTest(side=side,digit=j,relaxed=relaxed):
                        self.assertTrue(sleeve.is_volume)
                        self.assertTrue(body.in_collision_single(shell))
                        self.assertTrue(foundation.in_collision_single(shell))
                        self.assertGreater(hard.min_distance_single(shell),.25)


class KneeAttachment(unittest.TestCase):
    def test_each_frame_and_shield_has_separate_clear_tie_stations(self):
        f = DisplayForm()
        draft = Registry(f)
        build_legs(draft)
        for key,p in draft.parts.items():
            if not key.split("-")[1].startswith("K"):
                p.printable=False
        reg=Registry(f,plan(draft))
        build_legs(reg)
        _, result=survey(reg)
        self.assertFalse(list(all_holds(result)))
        for variant in ("43", "46"):
            for side in ("L", "R"):
                for code in ("K10", "K11"):
                    k=f"{variant}-{code}-{side}"
                    with self.subTest(panel=k):
                        self.assertGreaterEqual(len(result["trims"][k]), 2)
                        self.assertTrue(all(x["mate"]==f"C-K01-{side}" for x in result["trims"][k]))
                        self.assertGreaterEqual(separation(reg.parts[k].mesh)["minimum"],1.1)
                        if code=="K11":
                            blades=[row for row in reg.details[k]["reliefCuts"] if row.get("height")]
                            self.assertEqual(len(blades),3)

    def test_pressed_rib_gains_stock_without_pigment(self):
        feature={"code":"K11", "groove":False}
        pen=Pen(SimpleNamespace(mark="46"), Polygon([(-25,-20),(25,-20),(25,20),(-25,20)]), feature)
        pen.raised([(-12.,0.),(12.,0.)],7.,1.9,2.1,"Continuous rib")
        uv=np.array([(0.,0.),(0.,3.49),(0.,7.)])
        wash=np.zeros(3)
        result=cut_depth(uv,feature,wash=wash)
        self.assertAlmostEqual(result[0],-1.9)
        self.assertLess(abs(result[1]),.04)
        self.assertEqual(result[2],0.)
        self.assertFalse(wash.any())
        with self.assertRaises(ValueError):
            pen.raised([(0.,7.),(4.,7.)],3.,2.,.6,"Too steep")


if __name__=="__main__":
    unittest.main()
