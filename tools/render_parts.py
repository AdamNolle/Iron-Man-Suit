"""Render fixed-index 10x10 transparent WebP part sheets in Blender 5.3.1."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
WORKSHOP = ROOT / "private" / "Workshop"
DEMO = ROOT / "dashboard" / "reference"
TILE = 4.0
GRID = 10
PER_SHEET = GRID * GRID
FILL = 0.82
VIEW_DIR = np.array([0.18, -0.16, 0.971], dtype=np.float64)
VIEW_DIR /= np.linalg.norm(VIEW_DIR)
WORLD_UP = np.array([0.0, 1.0, 0.0], dtype=np.float64)
SCREEN_RIGHT = np.cross(WORLD_UP, VIEW_DIR)
SCREEN_RIGHT /= np.linalg.norm(SCREEN_RIGHT)
SCREEN_UP = np.cross(VIEW_DIR, SCREEN_RIGHT)
SCREEN_UP /= np.linalg.norm(SCREEN_UP)
SCREEN_BASIS = np.column_stack((SCREEN_RIGHT, SCREEN_UP, VIEW_DIR))


RED = {
    "Garnet": "#870E20", "Crimson": "#BF1A2B", "Scarlet": "#E93746",
    "red": "#B21A2B", "default": "#AC1B2B",
}
GOLD = {"Gold": "#DFAE38", "Champagne": "#E9D09A", "Amber": "#D8952C", "default": "#DFAE38"}
SILVER = {
    "Steel": "#98AAB8", "Pewter": "#BDCBD2", "Ice": "#D1E9EF",
    "Silver": "#A6B9C5", "default": "#A8B8C3",
}
OTHER = {"Carbon": "#303740", "Liner": "#4C756E", "Matte": "#66727B"}


def cli_args() -> argparse.Namespace:
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-only", action="store_true")
    parser.add_argument("--review", nargs="?", const="SurfaceReview", choices=["SurfaceReview","MicroReview","UpdatedReview","CoverageReview","ContourReview","PrecisionReview","FlexReview","BenchReview","ReturnReview","FasciaReview","ExitReview","SupportReview","ContourFitReview","AtelierReview","LustreReview","AlloyReview","AsterReview","FigureReview","ArcReview","ForgeReview","FoundryReview","DetailReview"], help="Use a local geometry review folder only")
    parser.add_argument("--demo-only", action="store_true")
    parser.add_argument("--limit-sheets", type=int, default=0, help="Smoke-test leading sheets only; default renders all")
    parser.add_argument("--resolution", type=int, default=2000, help="Square sheet pixels; default gives 200 px cells")
    parser.add_argument("--output-root", type=Path, default=None, help="Optional scratch output root for validation")
    args = parser.parse_args(raw)
    if args.review and (args.private_only or args.demo_only):
        parser.error("Use --review on its own")
    if args.private_only and args.demo_only:
        parser.error("Choose at most one source mode")
    if args.resolution <= 0 or args.resolution % GRID:
        parser.error("Resolution must be a positive multiple of 10")
    if args.limit_sheets < 0:
        parser.error("--limit-sheets cannot be negative")
    if args.output_root is not None:
        args.output_root = args.output_root.resolve()
    return args


def read_source(mode: str) -> tuple[list[Path], list[dict]]:
    if mode == "private":
        manifest = json.loads((WORKSHOP / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("revision") != "C1":
            raise RuntimeError(f"Private renderer requires C1 manifest, found {manifest.get('revision')}")
        glb = [WORKSHOP / "armor.glb"]
    else:
        manifest = json.loads((DEMO / "catalog.json").read_text(encoding="utf-8"))
        if not manifest.get("demo") or manifest.get("revision") != "C1":
            raise RuntimeError("Dashboard source must be the synthetic C1 reference catalog")
        glb = [ROOT / "build" / "studio" / "demo" / "geometry" / filename for filename in manifest.get("meshFiles", ["shells.glb"])]
    parts = manifest.get("parts")
    if not isinstance(parts, list) or not parts:
        raise RuntimeError(f"No parts are listed for {mode} source")
    ids = [str(part.get("id", "")) for part in parts]
    if any(not item for item in ids) or len(ids) != len(set(ids)):
        raise RuntimeError(f"Missing or duplicate part IDs in {mode} source")
    parts = sorted(parts, key=lambda part: str(part["id"]))
    for filename in glb:
        if not filename.is_file():
            raise FileNotFoundError(filename)
    return glb, parts


def linear_color(hex_value: str) -> tuple[float, float, float, float]:
    rgb = [int(hex_value[index:index + 2], 16) / 255.0 for index in (1, 3, 5)]
    rgb = [component / 12.92 if component <= 0.04045 else ((component + 0.055) / 1.055) ** 2.4 for component in rgb]
    return (*rgb, 1.0)


def finish_color(part: dict) -> tuple[str, str]:
    finish = str(part.get("finish") or "")
    filament = str(part.get("filament") or "")
    if finish in RED or filament == "Red":
        return RED.get(finish, RED["default"]), "red"
    if finish in GOLD or filament == "Gold":
        return GOLD.get(finish, GOLD["default"]), "gold"
    if finish in SILVER or filament == "Silver" or filament == "Translucent":
        return SILVER.get(finish, SILVER["default"]), "silver"
    if finish in OTHER:
        return OTHER[finish], "other"
    if filament == "Black":
        return "#303740", "other"
    return "#8996A1", "other"


def trim_fields(part: dict) -> list:
    if part.get("trimFields"):
        return part["trimFields"]
    if part.get("trimFinish"):
        return [{"finish": part["trimFinish"], "mark": "Common"}]
    return []


def has_two_skins(part: dict) -> bool:
    return part.get("mark") == "Common" and any(field["mark"] != "Common" for field in trim_fields(part))


def swatches(part: dict):
    yield "_WASH", "#271D24"
    active = part.get("studioMark", part["mark"] if part["mark"] != "Common" else "43")
    for i, field in enumerate(trim_fields(part)):
        if field["mark"] in ("Common", active):
            yield "_TRIM" + (str(i) if i else ""), finish_color(field)[0]


def material_for(part: dict) -> bpy.types.Material:
    hex_value, group = finish_color(part)
    name = f"Thumb-{group}-{hex_value.lstrip('#')}"
    name += "".join(f"/{field[5:]}{tint}" for field, tint in swatches(part) if field != "_WASH")
    material = bpy.data.materials.get(name)
    if material is not None:
        return material
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = linear_color(hex_value)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader:
        base_rgba = linear_color(hex_value)
        shader.inputs["Base Color"].default_value = base_rgba
        shader.inputs["Metallic"].default_value = {"red": 0.76, "gold": 0.9, "silver": 0.82, "other": 0.28}[group]
        shader.inputs["Roughness"].default_value = {"red": 0.27, "gold": 0.23, "silver": 0.24, "other": 0.34}[group]
        if group == "silver":
            nodes = material.node_tree.nodes
            links = material.node_tree.links
            view_angle = nodes.new("ShaderNodeLayerWeight")
            view_angle.inputs["Blend"].default_value = 0.28
            ramp = nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position = 0.0
            ramp.color_ramp.elements[0].color = linear_color("#566B9B")
            ramp.color_ramp.elements[1].position = 1.0
            ramp.color_ramp.elements[1].color = linear_color("#88B8B7")
            mid = ramp.color_ramp.elements.new(0.52)
            mid.color = linear_color("#9C75AC")
            mix = nodes.new("ShaderNodeMixRGB")
            mix.blend_type = "MIX"
            mix.inputs[0].default_value = 0.29
            mix.inputs[1].default_value = base_rgba
            links.new(view_angle.outputs["Facing"], ramp.inputs["Fac"])
            links.new(ramp.outputs["Color"], mix.inputs[2])
            links.new(mix.outputs["Color"], shader.inputs["Base Color"])
        nodes, links = material.node_tree.nodes, material.node_tree.links
        color = shader.inputs["Base Color"]
        for field, tint in swatches(part):
            attr = nodes.new("ShaderNodeAttribute")
            attr.attribute_name = field
            shade = nodes.new("ShaderNodeMixRGB")
            shade.inputs[1].default_value = color.default_value
            shade.inputs[2].default_value = linear_color(tint)
            if color.is_linked:
                links.new(color.links[0].from_socket, shade.inputs[1])
            links.new(attr.outputs["Fac"], shade.inputs[0])
            links.new(shade.outputs["Color"], color)
    return material


def world_bounds(objects: list[bpy.types.Object]) -> tuple[np.ndarray, np.ndarray]:
    corners = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        corners.extend(np.array(obj.matrix_world @ Vector(corner), dtype=np.float64) for corner in obj.bound_box)
    points = np.vstack(corners)
    return points.min(axis=0), points.max(axis=0)


def oriented_vertices(obj: bpy.types.Object, body_center: np.ndarray) -> tuple[np.ndarray, list[list[int]]]:
    mesh = obj.data
    world = np.array([obj.matrix_world @ vertex.co for vertex in mesh.vertices], dtype=np.float64)
    if len(world) < 3 or len(mesh.polygons) == 0:
        raise RuntimeError(f"Empty mesh: {obj.name}")
    center = (world.min(axis=0) + world.max(axis=0)) / 2.0
    centered = world - center
    covariance = centered.T @ centered / max(1, len(centered))
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    order = np.argsort(eigenvalues)[::-1]
    eigenvalues = np.maximum(eigenvalues[order], 1e-12)
    axes = eigenvectors[:, order]
    outward = center - body_center
    outward[2] = 0.0
    outward_length = np.linalg.norm(outward)
    if outward_length > 1e-6:
        outward /= outward_length
    is_flat = eigenvalues[2] / eigenvalues[1] < 0.22
    normal = axes[:, 2] if is_flat or outward_length <= 1e-6 else outward
    if outward_length > 1e-6 and np.dot(normal, outward) < 0:
        normal = -normal
    normal /= max(np.linalg.norm(normal), 1e-9)
    up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    up -= np.dot(up, normal) * normal
    if np.linalg.norm(up) < 0.18:
        up = axes[:, 0] - np.dot(axes[:, 0], normal) * normal
    up /= max(np.linalg.norm(up), 1e-9)
    if up[2] < 0:
        up = -up
    right = np.cross(up, normal)
    right /= max(np.linalg.norm(right), 1e-9)
    up = np.cross(normal, right)
    source_basis = np.column_stack((right, up, normal))
    rotation = SCREEN_BASIS @ source_basis.T
    transformed = centered @ rotation.T
    faces = [list(poly.vertices) for poly in mesh.polygons]
    return transformed, faces


def configure_scene(resolution: int, thread_count: int) -> bpy.types.Object:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.preview_samples = 4
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 0
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.quality = 92
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = thread_count
    scene.render.use_file_extension = True
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.camera = None
    scene.render.filepath = "//Thumbs-0.webp"
    world = bpy.data.worlds.new("Sprite transparent studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.055, 0.07, 0.085, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.18
    scene.world = world

    camera_data = bpy.data.cameras.new("Sprite orthographic camera")
    camera = bpy.data.objects.new("Sprite orthographic camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (0.0, 0.0, 65.0)
    camera.rotation_euler = (0.0, 0.0, 0.0)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = TILE * GRID
    camera_data.lens = 58.0
    camera_data.clip_start = 0.1
    camera_data.clip_end = 140.0
    scene.camera = camera

    def area(name: str, location: tuple[float, float, float], energy: float, size: float, color: tuple[float, float, float]) -> None:
        light_data = bpy.data.lights.new(name, "AREA")
        light_data.energy = energy
        light_data.shape = "DISK"
        light_data.size = size
        light_data.color = color
        light = bpy.data.objects.new(name, light_data)
        scene.collection.objects.link(light)
        light.location = location
        direction = Vector((0.0, 0.0, 0.0)) - light.location
        light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    area("Soft key", (-13.0, -17.0, 24.0), 2350.0, 17.0, (1.0, 0.85, 0.73))
    area("Cool fill", (17.0, -1.0, 20.0), 1800.0, 19.0, (0.72, 0.84, 1.0))
    area("Top rim", (0.0, 19.0, 20.0), 2050.0, 15.0, (1.0, 0.92, 0.76))
    scene.render.image_settings.color_mode = "RGBA"
    return camera


def import_scene(glb_path: list[Path]) -> dict[str, bpy.types.Object]:
    for path in glb_path:
        bpy.ops.import_scene.gltf(filepath=str(path))
    objects = {obj.name: obj for obj in bpy.context.scene.objects if obj.type == "MESH"}
    if not objects:
        raise RuntimeError(f"GLB import returned no mesh objects: {glb_path}")
    return objects


def add_tile_object(part: dict, source: bpy.types.Object, body_center: np.ndarray,
                    row: int, col: int, collection: bpy.types.Collection) -> bpy.types.Object:
    vertices, faces = oriented_vertices(source, body_center)
    min_xy = vertices[:, :2].min(axis=0)
    max_xy = vertices[:, :2].max(axis=0)
    span = np.maximum(max_xy - min_xy, 1e-9)
    scale = (TILE * FILL) / max(float(span.max()), 1e-9)
    tile_center = np.array([(col - (GRID - 1) / 2.0) * TILE, ((GRID - 1) / 2.0 - row) * TILE, 0.0])
    normalized = vertices * scale
    normalized[:, 0] += tile_center[0] - (min_xy[0] + max_xy[0]) * 0.5 * scale
    normalized[:, 1] += tile_center[1] - (min_xy[1] + max_xy[1]) * 0.5 * scale
    normalized[:, 2] -= (vertices[:, 2].min() + vertices[:, 2].max()) * 0.5 * scale
    mesh = bpy.data.meshes.new(f"Sprite mesh {part['id']}")
    mesh.from_pydata(normalized.tolist(), [], faces)
    mesh.update()
    # Only a rotation, scale and translation separate the two meshes. Retain
    # the single-precision vertex fields used by the full suit under studio light.
    for field, _ in swatches(part):
        old = source.data.attributes.get(field)
        if old is None:
            if field != "_WASH":
                raise ValueError(f"{part['id']}: lost {field} on import")
            continue
        if old.domain != "POINT" or old.data_type != "FLOAT" or len(old.data) != len(mesh.vertices):
            raise ValueError(f"{part['id']}: incompatible attribute {field}")
        values = np.empty(len(old.data), dtype=np.float32)
        old.data.foreach_get("value", values)
        mesh.attributes.new(field, "FLOAT", "POINT").data.foreach_set("value", values)
    material = material_for(part)
    mesh.materials.clear()
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    item = bpy.data.objects.new(f"Sprite {part['id']}", mesh)
    collection.objects.link(item)
    return item


def render_source(mode: str, resolution: int, thread_count: int, limit_sheets: int, output_root: Path | None) -> dict:
    glb_path, parts = read_source(mode)
    configure_scene(resolution, thread_count)
    source_objects = import_scene(glb_path)
    missing = [str(part["id"]) for part in parts if str(part["id"]) not in source_objects]
    if missing:
        raise RuntimeError(f"{mode} GLB misses {len(missing)} parts: {missing[:12]}")
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    source_meshes = [source_objects[str(part["id"])] for part in parts]
    low, high = world_bounds(source_meshes)
    body_center = (low + high) * 0.5
    for source in source_meshes:
        source.hide_render = True
    collection = bpy.data.collections.new("Sprite tile batch")
    scene.collection.children.link(collection)
    output = output_root / mode if output_root else (WORKSHOP if mode == "private" else DEMO)
    output.mkdir(parents=True, exist_ok=True)
    # The 43 finish of a shared base stays in the normal index. Append only
    # pieces that need a second thumbnail. The UI uses the same ASCII order.
    secondary = [dict(part, studioMark="46") for part in parts if has_two_skins(part)]
    items = parts + secondary
    total_sheets = math.ceil(len(items) / PER_SHEET)
    sheets_to_render = min(total_sheets, limit_sheets) if limit_sheets else total_sheets
    for sheet_index in range(sheets_to_render):
        batch = items[sheet_index * PER_SHEET:(sheet_index + 1) * PER_SHEET]
        batch_objects = []
        for offset, part in enumerate(batch):
            row, col = divmod(offset, GRID)
            batch_objects.append(add_tile_object(part, source_objects[str(part["id"])], body_center, row, col, collection))
        bpy.context.view_layer.update()
        target = output / f"Thumbs-{sheet_index}.webp"
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        for obj in batch_objects:
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        print(json.dumps({"mode": mode, "sheet": sheet_index, "count": len(batch), "path": str(target), "px": resolution}))
    if sheets_to_render == total_sheets:
        meta = {"grid": GRID, "parts": [p["id"] for p in parts],
                "mark46": {p["id"]: len(parts)+i for i,p in enumerate(secondary)}}
        (output/"Thumbs.json").write_text(json.dumps(meta,separators=(",",":")),encoding="utf-8")
    return {"mode": mode, "ids": len(parts), "alternate": len(secondary), "total_sheets": total_sheets, "rendered_sheets": sheets_to_render, "px": resolution, "glb": str(glb_path)}


def main() -> None:
    global WORKSHOP
    args = cli_args()
    if args.review:
        WORKSHOP=WORKSHOP.with_name(args.review)
        args.private_only=True
    resolution = args.resolution
    if resolution // GRID < 180 or resolution // GRID > 220:
        if args.limit_sheets == 0:
            raise RuntimeError("Full output needs 180-220 pixels per tile; use the 2000 px default")
    modes = ["private", "demo"]
    if args.private_only:
        modes = ["private"]
    elif args.demo_only:
        modes = ["demo"]
    results = [render_source(mode, resolution, 6, args.limit_sheets, args.output_root) for mode in modes]
    print(json.dumps({"complete": True, "results": results, "sort": "Python binary lexical ID order matching JavaScript default ASCII sort", "grid": "10x10, row-major 0..99, blank slots transparent", "transparent": True}, indent=2))


if __name__ == "__main__":
    main()
