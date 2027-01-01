"""Regenerate the shared OpenSCAD modules and two bench gauges."""
from pathlib import Path
import concurrent.futures
import os
import shutil
import subprocess
import tempfile

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
LIBRARY = HERE / "parts"
CODES = ["reactor", "retainer", "palm", "palm-bezel", "horn", "guide-open",
         "guide-close", "hole-card", "rail-jig", "inline-repeater-tray", "inline-repeater-cover",
         "shirt-light", "shirt-guard"]


def render(item):
    code,name = item
    command = os.environ.get("MARK46_OPENSCAD_EXE") or shutil.which("openscad.com") or (
        shutil.which("openscad") if os.name!="nt" else "C:/Program Files/OpenSCAD/openscad.com")
    with tempfile.TemporaryDirectory() as folder:
        dest = Path(folder) / (name+".stl")
        scad,selector=HERE/"modules.scad",str(code)
        if name.startswith("inline-repeater-"):
            scad=HERE.parent/"repeater"/"inline_repeater.scad"
            selector='"'+name.split("-")[-1]+'"'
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
        for row in pool.map(render,enumerate(CODES,1)):
            print(*row)
