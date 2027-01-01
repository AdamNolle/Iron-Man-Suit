"""Build and validate the tool-free rear and lamp parts with OpenSCAD."""
from pathlib import Path
import concurrent.futures
import os
import shutil
import subprocess
import tempfile
import sys

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
LIBRARY = HERE / "parts"
CODES = ["gate-foot","wing-foot","gate-top","wing-top","pin","open","close",
         "peel-50","peel-25","peel-12","pin-gauge",
       "bridge","round","trap","disc","bib","bib-guard","palm","palm-guard","palm-disc","gate-splice","wing-splice","carry",
       "peel-25-chest","peel-50-chest"]


def render(item):
    code,name = item
    command = os.environ.get("MARK46_OPENSCAD_EXE") or shutil.which("openscad.com") or (
        shutil.which("openscad") if os.name!="nt" else "C:/Program Files/OpenSCAD/openscad.com")
    with tempfile.TemporaryDirectory() as folder:
        dest = Path(folder) / (name+".stl")
        scad,selector=HERE/"Rear.scad",str(code)
        if 11<code<21:scad,selector=HERE/"Lights.scad",str(code-11)
        if code>20: selector=str(code-9)
        result = subprocess.run([command,"-D",f"part={selector}","-o",str(dest),str(scad)],
                                text=True,capture_output=True,timeout=180,check=True)
        if "WARNING" in result.stderr or "ERROR" in result.stderr:
            raise ValueError(name+" "+result.stderr)
        solid=trimesh.load_mesh(dest)
        if not solid.is_volume or solid.body_count!=1 or not np.isfinite(solid.volume):
            raise ValueError(f"Non-solid {name}. Check the OpenSCAD output")
        # Remove machine-specific facet comments and standardize binary STL.
        solid.export(LIBRARY / dest.name)
        return name, np.round(solid.extents,3).tolist(), round(solid.volume,1)


if __name__=="__main__":
    LIBRARY.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        jobs=[(i,s) for i,s in enumerate(CODES,1) if len(sys.argv)==1 or s in sys.argv[1:]]
        for row in pool.map(render,jobs):
            print(*row)
