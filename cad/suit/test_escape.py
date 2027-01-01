"""Regression cases for the emergency exit translation proof."""
import unittest

import manifold3d as md
import numpy as np

from escape import LinearScreen
from check_assembly import overlaps


class TranslationTests(unittest.TestCase):
    def test_volume_at_every_station(self):
        fixed=md.Manifold.cube([125.,124.,90.],center=True)
        for a,b,step in [(-140,140,5),(0,140,10),(130,-140,-10)]:
            part=md.Manifold.cube([12.,15.,6.],center=True)
            screen=LinearScreen(fixed)
            history={}
            for offset in range(a,b,step):
                position=np.array([offset,0.,2.])
                obj=part.translate(position)
                result=screen.clear(history,"p",position,part,obj,fixed)
                self.assertAlmostEqual(result,overlaps(obj,fixed),places=7)
            self.assertGreater(screen.certified,0)

    def test_pass_through_thin_wall(self):
        block=md.Manifold.sphere(20.,48)
        shell=block-md.Manifold.sphere(19.,48)
        probe=md.Manifold.cube([.8,.9,.7],center=True)
        screen=LinearScreen(shell)
        history={}
        for offset in (40.,30.,22.,19.6,16.,-16.,-22.,-19.5,-10.,19.,21.):
            location=np.array([offset,0.,0.])
            placed=probe.translate(location)
            result=screen.clear(history,"p",location,probe,placed,shell)
            self.assertAlmostEqual(result,overlaps(placed,shell),places=7)


if __name__=="__main__":
    unittest.main()
