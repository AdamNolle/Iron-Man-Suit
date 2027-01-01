"""Fail a Pages upload if it contains unexpected files or a fitted payload."""
import json
from pathlib import Path
import re
import struct

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"dashboard"
EXAMPLE=SITE/"reference"
VIEW={"Studio","Portrait","Helmet","Front","Back","Rear","Entry","Lift","Reactor",
      "Yoke","Hinge","Cuff","Glove","Waist","Knee","Boot","BackDetail","Side","ChestDetail"}
ROOM={"Studio":"Stage","Helmet":"StageHelmet","Portrait":"StagePortrait","Rear":"StageRear"}
PUBLIC={"index.html","app.js","assembly.js","scene.js","photography.js","production.js","studio.js",
        "project.json","style.css","assembly.css","studio.css","vendor/viewer.js",
        "vendor/three-LICENSE.txt","vendor/meshoptimizer-LICENSE.txt","assets/archivo.woff2",
        "assets/instrument-serif.woff2","assets/instrument-serif-italic.woff2",
        "assets/Archivo-OFL.txt","assets/InstrumentSerif-OFL.txt","assets/coupon.webp","assets/bay.webp","assets/mark.svg"}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def read_json(path):
    return json.loads(path.read_text(encoding="utf8"))


def check_mesh(path, identity):
    with path.open("rb") as fp:
        head=struct.unpack("<4sIII4s",fp.read(20))
        require(head[:2]==(b"glTF",2) and head[-1]==b"JSON",path.name)
        require(head[2]==path.stat().st_size<48_000_000,path.name)
        doc=json.loads(fp.read(head[3]))
    require(doc["asset"]["extras"]["sampleId"]==identity,"Mesh from a different figure")
    require("EXT_meshopt_compression" in doc["extensionsRequired"],"Only sample display meshes are public")
    require(all("uri" not in r for key in ("images","buffers") for r in doc.get(key,[])),path.name)
    return [m["name"] for m in doc["nodes"]]


def run():
    model=read_json(EXAMPLE/"catalog.json")
    require(model["demo"] is True and not model["assets"],"Expected only the unfitted mannequin")
    require(set(model)=={"ribbonTabs","footwear","parts","meshFiles","shapeId","belt","poses","presentation",
                        "colors","installation","assets","demo","revision","fitMethod","preview"},
            "Unexpected fields on the public catalog")
    fields={"id","name","mark","side","region","movement","mount","printable","finish","filament",
            "details","trimFinish","trimFields","stockGroup"}
    require(all(set(p)<=fields for p in model["parts"]),"Unexpected part data")
    identity=model["shapeId"]
    require(re.fullmatch("[0-9a-f]{64}",identity) and model["preview"]["shapeId"]==identity,
            "Incomplete sample identity")
    photos=read_json(EXAMPLE/"Cameras.json")
    require(set(photos)==VIEW,"Missing camera settings")
    camera_keys={"yaw","height","center","x","forward","depth","tilt","ratio","stance","perspective"}
    for name,shot in photos.items():
        require(set(shot)==camera_keys|({"room"} if name in ROOM else set()), "Unexpected camera field")
        if name in ROOM:
            room=shot["room"]
            require(shot["stance"] and shot["perspective"] and
                    set(room)=={"aspect","overscan"} and 1. <= room["overscan"] <= 2. and
                    1. <= room["aspect"] <= 4., "Check studio field of view")
    mesh_files=model["meshFiles"]
    require(mesh_files and all(re.fullmatch(r"shells-\d+\.glb",m) for m in mesh_files),"Shell file name")
    names=sorted(p["id"] for p in model["parts"])
    displayed=sorted(name for m in mesh_files for name in check_mesh(EXAMPLE/m,identity))
    require(names==displayed and len(names)==len(set(names)),"Part index differs from display")
    require(set(check_mesh(EXAMPLE/"cords.glb",identity))<=set(names),"Unknown laces")
    for key in check_mesh(EXAMPLE/"stock.glb",identity):
        require(key in ("Neutral","Stance") or key.startswith("Cloth_") and key[6:] in names,key)
    trial=model["footwear"]
    require(set(trial)=={"physicalWearHold","excludedPartIds","addedParts"} and
            trial["physicalWearHold"] is True,"Shoe safety status")
    trainers={f"C-O{i:02}-{side}" for side in "LR" for i in (8,9)}
    require(set(trial["excludedPartIds"])==trainers<=set(names),"Trainer substitution")
    expected=sorted(f"C-WF{i:02}-{side}" for i in (1, 2, *range(10, 18)) for side in "LR")
    require(sorted(p["id"] for p in trial["addedParts"])==expected and
            sorted(check_mesh(EXAMPLE/"Footwear.glb",identity))==expected,"Printed shoe inventory")
    require(all(set(p)=={"id","name","side","mark","region","finish","mount","movement",
                        "filament","printable","optional"} and p["optional"] is True
                for p in trial["addedParts"]),"Unexpected shoe data")
    thumbs=read_json(EXAMPLE/"Thumbs.json")
    require(thumbs["parts"]==names and thumbs["grid"]==10,"Mismatched thumbnail sheet")
    cells=len(names)+len(thumbs["mark46"])
    assets=set(mesh_files)|{"Footwear.glb","cords.glb","stock.glb","catalog.json","Cameras.json","Thumbs.json"}
    assets.update(f"Thumbs-{n}.webp" for n in range((cells+99)//100))
    assets.update(f"{name}-{mark}.webp" for name in VIEW|set(ROOM.values()) for mark in (43,46))
    allowed=PUBLIC|{"reference/"+s for s in assets}
    items=list(SITE.rglob("*"))
    require(not any(path.is_symlink() for path in items),"No links to other folders")
    actual={p.relative_to(SITE).as_posix() for p in items if p.is_file()}
    require(actual==allowed,"Unexpected or missing site files: "+str(sorted(actual^allowed)))
    for s in allowed:
        p=SITE/s
        require(p.stat().st_size,s+" is empty")
        if p.suffix==".webp":
            raw=p.read_bytes()
            require(raw[:4]==b"RIFF" and raw[8:12]==b"WEBP",s)
        if p.suffix==".json":
            require(not any(x in p.read_bytes().lower() for x in
                    (b'"measurements":',b'"rawscan"',b'"fittedprofile"',b'"printpose"',b'users\\\\',b'private/')),s)
    read_json(SITE/"project.json")
    print(f"{len(names)} sample objects, {len(allowed)} checked public files. No fitted exports.")


if __name__=="__main__":
    run()
