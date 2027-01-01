"""Export the C1 dry fitting gauges and confirm the inert interfaces and print envelope."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import trimesh

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"cad"/"suit"))
from banks import cradle,FLOOR,BANK_SIZE,DOCK_SIZE
from check_assembly import solid,overlaps

names=("Dead-Bank","Wide-Dead-USB-Head","Glove-Grip-Envelope","Meteor-Body-Envelope",
       "Dock-Body-Envelope","Bend-Reference","Wide-Dead-USB-Seated")
OUT=HERE/"Parts"
exe=os.environ.get("MARK46_OPENSCAD_EXE") or shutil.which("openscad.com") or (
    "C:/Program Files/OpenSCAD/openscad.com" if os.name=="nt" else "openscad")
OUT.mkdir(exist_ok=True)
data={}
geometry={}
with TemporaryDirectory(dir=HERE,prefix="openscad-") as folder:
    for i,name in enumerate(names,1):
        scratch=Path(folder)/(name+".stl")
        run=subprocess.run([str(exe),"-D",f"part={i}","-o",str(scratch),str(HERE/"Dead-fit.scad")],
                           capture_output=True,check=True,text=True,timeout=100)
        if "WARNING" in run.stderr or "ERROR" in run.stderr:
            raise RuntimeError(run.stderr)
        mesh=trimesh.load_mesh(scratch)
        assert mesh.is_volume and mesh.body_count==1 and np.all(mesh.extents<[236.,196.,210.]),name
        if i!=len(names):
            mesh.apply_translation((0.,0.,-mesh.bounds[0,2]))
            mesh.export(OUT/(name+".stl"))
        geometry[name]=mesh
        data[name]=dict(in3mf=(i!=len(names)),extentMm=np.round(mesh.extents,4).tolist(),singleVolume=True)

bank=solid(geometry["Dead-Bank"])
head=solid(geometry["Wide-Dead-USB-Seated"])
tray=solid(cradle(BANK_SIZE,bank=True))
cradle_dock=solid(cradle(DOCK_SIZE,bank=False))
dock=solid(geometry["Dock-Body-Envelope"]).translate([0,0,FLOOR])
travel=np.arange(21)
heads=[head.translate([0.,float(t),0.]) for t in travel]
dummy_bank=bank.translate([0.,0.,FLOOR])
checks=dict(
    bankToTrayMaxOverlapMm3=max(overlaps(dummy_bank.translate([0,0,float(lift)]),tray) for lift in range(21)),
    dockToTrayMaxOverlapMm3=max(overlaps(dock.translate([0,0,float(lift)]),cradle_dock) for lift in range(10)),
    headToDummyMaxOverlapMm3=max(overlaps(m,bank) for m in heads),
    headToTrayMaxOverlapMm3=max(overlaps(m.translate([0.,0.,FLOOR]),tray) for m in heads),
    sections=dict(headWithdraw=len(heads),bankLift=21,dockLift=10))
assert all(v<1.e-5 for k,v in checks.items() if k.endswith("OverlapMm3")),checks
(OUT/"Gauge-verification.json").write_text(json.dumps(dict(mm=True,parts=data,check=checks),indent=2),encoding="utf-8")
print(json.dumps(checks,indent=2))
