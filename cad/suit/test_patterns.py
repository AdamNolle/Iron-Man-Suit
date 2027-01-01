"""Geometry and page checks on small analytic surfaces without private inputs."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import numpy as np

from patterns import (_fit_pages, _lscm, _tile_origin, flatten_part,
                      TILE_OVERLAP, TILE_H, TILE_W, make_pdf, write_svg)


def rolled(sign=1):
    # Lead with a sliver, then span more than a half-turn. The developed
    # width is the sum of the polygon chords, not the diameter of the arc.
    angles=np.r_[0., .0009, np.linspace(.16,4.35,33)]
    h=len(angles)
    t=np.tile(angles,5)
    z=np.repeat([0.,.052,12.,27.,50.],h)
    normal=np.column_stack((sign*np.cos(t),np.sin(t),np.zeros(len(t))))
    surface=31.*normal+np.column_stack((np.zeros((len(t),2)),z))
    grid=np.arange(5*h).reshape(5,h)
    a=grid[:-1,:-1].ravel()
    faces=np.vstack((np.c_[a,a+1,a+h],np.c_[a+1,a+h+1,a+h]))
    mesh=SimpleNamespace(vertices=np.vstack((surface-normal,surface+normal)),
                         metadata=dict(inner_count=len(surface),uv_faces=faces))
    return (SimpleNamespace(mesh=mesh,id="C-Shield",name="Brow & <outer>",mark="Common",mount="cap"),
            sum(62*np.sin(np.diff(angles)/2.)))


class PracticeBlanks(unittest.TestCase):
    def test_first_sliver_does_not_set_scale(self):
        part,width=rolled()
        blank=flatten_part(part)
        self.assertEqual(blank.metrics["flipped_triangles"],0)
        self.assertLess(blank.metrics["edge_abs_max_pct"],.002)
        self.assertLess(blank.metrics["overlap_pct"],.0001)
        np.testing.assert_allclose(sorted(blank.bounds[2:]),[50.,width],atol=.003)

    def test_printed_face_is_outside_after_reflection(self):
        a,b=[flatten_part(rolled(s)[0]) for s in (1,-1)]
        self.assertFalse(a.metrics["mirrored_for_exterior"])
        self.assertTrue(b.metrics["mirrored_for_exterior"])
        for blank,s in ((a,1),(b,-1)):
            u,v,w=blank.points[blank.faces[-1]]
            self.assertGreater(s*np.linalg.det(np.stack((v-u,w-u))),0.)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"outside.svg"
            write_svg(b,path)
            root=ET.parse(path).getroot()
            self.assertEqual(root.attrib["width"][-2:],"mm")
            self.assertIn("Brow & <outer>",root[0].text)

    def test_disconnected_sheets_cannot_share_one_chart(self):
        pt=np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]])
        with self.assertRaisesRegex(ValueError,"Disconnected"):
            _lscm(np.vstack((pt,pt+3.)),np.array([[0,1,2],[3,4,5]]))

    def test_registration_marks_coincide_across_both_seams(self):
        panel=flatten_part(rolled()[0])
        panel.bounds=(0.,0.,1.27*TILE_W,1.9*TILE_H)
        self.assertEqual(_fit_pages(panel),(2,2))
        a,b=_tile_origin(panel,0,0)
        x,y=_tile_origin(panel,1,1)
        mid=TILE_OVERLAP/2.
        self.assertAlmostEqual(a+TILE_W-mid,x+mid)
        self.assertAlmostEqual(b+TILE_H-mid,y+mid)
        self.assertAlmostEqual(a+x+TILE_W,panel.bounds[2])
        self.assertAlmostEqual(b+y+TILE_H,panel.bounds[3])
        with tempfile.TemporaryDirectory() as folder:
            doc=Path(folder)/"tile.pdf"
            stats=make_pdf([panel],[],doc)
            self.assertEqual(stats["pdf_pages_by_id"][panel.part.id],[2,3,4,5])
            self.assertEqual(stats["tiled_pattern_pages"],4)


if __name__=="__main__":
    unittest.main()
