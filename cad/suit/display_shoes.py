"""Create an unfitted companion display. Deliberately accept no profile or mesh inputs."""
from pathlib import Path
import sys
import json

import trimesh

from display_form import DisplayForm
from build import style, scene_export
from fitting import ROOT
from footwear import frame

sys.path.append(str(ROOT / 'cad' / 'footwear'))
from uppers import IDS, prototype_enclosed
from source_view import REMOVE
from shoe_parts import LABELS, FINISHES


def export_sample():
    form = DisplayForm()
    directory = ROOT / 'build' / 'studio' / 'demo' / 'geometry'
    directory.mkdir(parents=True, exist_ok=True)
    pieces = []
    model = trimesh.Scene()
    for side in ('left', 'right'):
        worn = prototype_enclosed(form, side, roomier=True)[3]
        placement = frame(form, side)
        for key, mesh in worn.items():
            name = f"C-{IDS[key]}-{side[0].upper()}"
            color = FINISHES[key]
            mesh = style(mesh.copy().apply_transform(placement), color)
            model.add_geometry(mesh, node_name=name, geom_name=name)
            pieces.append(dict(id=name, mark="Common", name=LABELS[key], region="Boots", side=side,
                               movement="", finish=color, mount="printed-footwear-trial",
                               filament="TPU 95A", printable=True, optional=True))
    if len(pieces) != 20 or len({p['id'] for p in pieces}) != 20:
        raise ValueError("Incomplete shoe pair")
    scene_export(model, directory / 'Footwear.glb')
    option = dict(addedParts=pieces, excludedPartIds=sorted(REMOVE), physicalWearHold=True)
    (directory / 'Footwear.json').write_text(json.dumps(option, separators=(",", ":")), encoding="utf8")
    print("Sample footwear assembled with the independent display form.")


if __name__ == '__main__':
    export_sample()
