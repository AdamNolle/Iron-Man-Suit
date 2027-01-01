"""Check the six dead-fitting tools as one local MK3S+ PETG project."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"cad/suit"))
from plates import (Plate,discover_slicer,process,slicer_profile,read_part,
                    check_profile,make_project,inspect_gcode)
import plates

files=list(sorted((HERE/"Parts").glob("*.stl")))
assert len(files)==6
with TemporaryDirectory(dir=HERE,prefix="slice-") as folder:
    data=Path(folder)
    plates.SCRATCH=data
    exe=discover_slicer()
    project=HERE/"Dead-fit-gauges.3mf"
    profile=slicer_profile(exe)
    batch=Plate("dead-fit-gauges","Common","Inert workshop gauges",1,filament="Red")
    pieces=[read_part(f.stem,"Common","Inert workshop gauges",f,filament="Red") for f in files]
    pieces.sort(key=lambda p:p.preferred.width*p.preferred.depth,reverse=True)
    for piece in pieces:
        if (candidate:=batch.offer(piece)) is None:
            raise ValueError("Cannot fit "+piece.id)
        batch.insert(piece,candidate)
    batch.center()
    batch.validate()
    make_project(project,batch,profile)
    gcode=data/"proof.gcode"
    ini=data/"proof.ini"
    result=process((exe,"--threads","1","--dont-arrange","--export-gcode","--save",ini,"--output",gcode,project))
    if result.returncode or not gcode.is_file():
        raise ValueError(result.stderr)
    check_profile(ini.read_text(encoding="utf-8-sig"))
    record=inspect_gcode(gcode,batch)
    record["warnings"]=[x for x in (result.stdout+result.stderr).splitlines() if "warn" in x.lower()]
    assert record["verifiedPartCount"]==6
    assert not record["warnings"],record
    (HERE/"Dead-fit-slice.json").write_text(json.dumps(record,indent=2),encoding="utf-8")
    print(record)
