"""Render true-size finish swatches, a slotted fit gauge and a reference blade."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import trimesh

HERE=Path(__file__).resolve().parent
OUT=HERE/"parts"
FILES=("01-crimson","02-gold","03-control","04-clearance-gauge","05-blade")


def render(pair):
    i,name=pair
    command=os.getenv("MARK46_OPENSCAD_EXE") or shutil.which("openscad.com") or (
           shutil.which("openscad") if os.name!="nt" else "C:/Program Files/OpenSCAD/openscad.com")
    with tempfile.TemporaryDirectory() as sandbox:
        target=Path(sandbox)/(name+".stl")
        proc=subprocess.run([command,"-D","part="+str(i),"-o",str(target),str(HERE/"finish-test.scad")],
                             check=True,timeout=150,text=True,capture_output=True)
        if any(word in proc.stderr for word in ["WARNING","ERROR"]):
            raise RuntimeError(proc.stderr)
        stock=trimesh.load_mesh(target)
        if not stock.is_volume or stock.body_count!=1 or abs(stock.bounds[0,2])>.001:
            raise ValueError(f"Unsuitable coupon {name} {stock.is_volume=} {stock.body_count=} {stock.bounds=}")
        stock.export(OUT/target.name)
        print(name,np.round(stock.extents,3).tolist(),flush=True)


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as jobs:
        list(jobs.map(render,enumerate(FILES,1)))
