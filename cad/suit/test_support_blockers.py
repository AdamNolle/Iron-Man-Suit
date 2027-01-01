"""Small fixtures for support-blocker transforms, 3MF edits and G-code checks."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import trimesh

try:
    from . import support_blockers as blockers
except ImportError:
    import support_blockers as blockers


class SupportBlockerTests(unittest.TestCase):
    def test_yaw_and_translation_preserve_the_port_axis(self):
        ends = np.array([[1., 2., 3.], [1., 2., 5.]])
        pose = np.eye(4)
        shifted = blockers._transform_ends(ends, pose, 90, np.array([10., 20., 0.]), 1.)
        np.testing.assert_allclose(shifted, [[8., 21., 2.], [8., 21., 4.]], atol=1e-8)

    def test_support_centerline_probe_rejects_crossing_and_accepts_clear(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tiny.gcode"
            path.write_bytes(b"""G90
M83
;TYPE:Support material
G1 X0 Y0 Z.2 E1
G1 X10 Y0 Z.2 E1
;TYPE:External perimeter
G1 X10 Y4 Z.2 E1
""")
            eye = {"ends": np.array([[5., -1., .1], [5., 1., .1]])}
            result = blockers.verify_support_clearance(path, [eye], radius=1.35)
            self.assertFalse(result["passed"])
            self.assertEqual(result["eyeletsWithSupportCrossings"], 1)

            path.write_bytes(b"""G90
M83
;TYPE:Support material
G1 X0 Y5 Z.2 E1
G1 X10 Y5 Z.2 E1
""")
            result = blockers.verify_support_clearance(path, [eye], radius=1.35)
            self.assertTrue(result["passed"])
            self.assertEqual(result["eyeletsWithSupportCrossings"], 0)

    def test_blockers_are_added_to_matching_3mf_object_and_config(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            stl = folder / "C-D23-L.stl"
            mesh = trimesh.creation.box(extents=[10., 10., 4.])
            mesh.apply_translation([0., 0., 2.])
            stl.write_bytes(mesh.export(file_type="stl"))
            digest = sha256(stl.read_bytes()).hexdigest()
            part = SimpleNamespace(id="C-D23-L", digest=digest, source=stl, z_min_mm=0.)
            pose = SimpleNamespace(angle=0, width=10., depth=10., x_min=-5., y_min=-5.)
            item = SimpleNamespace(part=part, pose=pose, x=120., y=100.)
            plate = SimpleNamespace(items=[item])
            eye = {"insideMm": [0., 0., 1.], "outsideMm": [0., 0., 3.],
                   "insideRimRadiusMm": 1.5, "outsideRimRadiusMm": 1.5}
            manifest = {"units": "mm", "revision": "C1", "shapeId": "fixture",
                        "parts": [{"id": part.id, "printable": True, "sha256": digest,
                                   "printPose": np.eye(4).tolist()}]}
            stitches = {"units": "mm", "revision": "C1", "shapeId": "fixture",
                        "base": {part.id: [{"pair": 1, "clear": True, "ports": [eye]}]}}
            context = blockers.Context(manifest, stitches, "m", "s")
            source, target = folder / "source.3mf", folder / "blocked.3mf"
            core = "{" + blockers.CORE + "}"
            model = (f'<model xmlns="{blockers.CORE}"><resources><object id="1" type="model">'
                     '<mesh><vertices><vertex x="0" y="0" z="0"/>'
                     '<vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/></vertices>'
                     '<triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh>'
                     '</object></resources><build><item objectid="1"/></build></model>')
            config = '<config><object id="1"><volume firstid="0" lastid="0">'
            config += '<metadata type="volume" key="volume_type" value="ModelPart"/>'
            config += '</volume></object></config>'
            with ZipFile(source, "w", ZIP_DEFLATED) as archive:
                archive.writestr(blockers.MODEL, model)
                archive.writestr(blockers.CONFIG, config)
            result = blockers.add_blockers(source, target, plate, context)
            self.assertEqual(result["eyeletCount"], 1)
            with ZipFile(target) as archive:
                saved_model = ET.fromstring(archive.read(blockers.MODEL))
                saved_config = ET.fromstring(archive.read(blockers.CONFIG))
                volumes = saved_config.findall("./object/volume")
                self.assertEqual(len(saved_model.findall(f"./{core}resources/{core}object")), 1)
                self.assertEqual(len(volumes), 2)
                blocker_volume = volumes[-1]
                self.assertEqual(blocker_volume.get("firstid"), "1")
                self.assertTrue(any(row.get("key") == "volume_type" and
                                    row.get("value") == "SupportBlocker"
                                    for row in blocker_volume.findall("./metadata")))


if __name__ == "__main__":
    unittest.main()
