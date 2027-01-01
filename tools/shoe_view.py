"""Verify the optional local shoe overlay against the assembly currently on screen."""
from functools import lru_cache
from hashlib import file_digest
import json


REFERENCE = {f"C-O{i:02}-{s}" for i in (8, 9) for s in "LR"}
SHOES = {f"C-WF{i:02}-{s}" for i in (1, 2, *range(10, 18)) for s in "LR"}
MESH = "Footwear/Footwear.glb"
PAPER = "Footwear/Footwear-fit.pdf"
KIT = "Footwear/Footwear.zip"
FIELDS = ("id", "name", "side", "mark", "region", "finish", "mount",
          "movement", "printable", "optional", "filament", "printSize")


@lru_cache(maxsize=24)
def _digest(path, mtime, ctime, size, inode):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _signed(root, name, sha):
    path = root / name
    if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        return False
    stat = path.stat()
    return sha == _digest(path, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)


def _read(root, name):
    path = root / "Footwear" / name
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Unregistered link")
    return json.loads(path.read_bytes())


def overlay(root, manifest, *, review):
    """A partial rebuild or an outdated option must leave the normal boots usable."""
    try:
        view = _read(root, "Footwear-view.json")
        source = view["source"]
        rows = view["addedParts"]
        model = {p["id"] for p in manifest["parts"]}
        if not (view["schema"] == "iron-suit-footwear-view-v1" and view["sceneUnits"] == "m"
                and view["axis"] == "x,z,-y" and view["physicalWearHold"] is True
                and view["assembly"] == "Footwear.glb" and source["revision"] == manifest["revision"]
                and source["shapeId"] and source["shapeId"] == manifest["shapeId"]
                and set(view["excludedPartIds"]) == REFERENCE <= model and SHOES.isdisjoint(model)
                and len(rows) == len(SHOES) and {r["id"] for r in rows} == SHOES
                and all(r["mark"] == "Common" and r["region"] == "Boots" and r["optional"] is True
                        and r["side"] == ("left" if r["id"].endswith("-L") else "right")
                        and r["printable"] is True for r in rows)
                and _signed(root, "manifest.json", source["manifestSha256"])
                and _signed(root, "armor.glb", source["armorSha256"])
                and _signed(root, MESH, view["artifacts"]["Footwear.glb"]["sha256"])):
            return None
        info = dict(addedParts=[{k: r[k] for k in FIELDS if k in r} for r in rows],
                    excludedPartIds=sorted(REFERENCE), physicalWearHold=True, assets=[MESH])
        bill = _read(root, "Footwear-manifest.json")
        if not (bill["source"] == source and bill["variant"] == view["variant"]
                and bill["physicalWearHold"] is True and
                {p["id"]: p["sha256"] for p in bill["parts"]} == {p["id"]: p["sha256"] for p in rows}):
            return None
        if _signed(root, PAPER, bill["fittingPacket"]["sha256"]):
            info["assets"].append(PAPER)
        projects = (bill.get("projects") or {}).get("projects", [])
        if (projects and len(projects) == 21 and bill.get("estimate")
                and all(not p["slicerWarnings"] and p["verifiedPartCount"] == len(p["parts"]) for p in projects)
                and SHOES <= {p["id"] for q in projects for p in q["parts"]}):
            info["estimate"] = {k: bill["estimate"][k] for k in ("pair", "coupon", "lasts")}
            if not review and PAPER in info["assets"] and _kit_matches(root):
                info["assets"].append(KIT)
        return info
    except (AttributeError, KeyError, ValueError, TypeError, OSError):
        return None


def _kit_matches(root):
    """Allow the archive only if its checksum and the two manifests still match."""
    try:
        stamp = _read(root, "Footwear-checksums.json")
        return all(_signed(root, "Footwear/" + name, stamp[name])
                   for name in ("Footwear-manifest.json", "Footwear-view.json", "Footwear.zip"))
    except (KeyError, ValueError, TypeError, OSError):
        return False
