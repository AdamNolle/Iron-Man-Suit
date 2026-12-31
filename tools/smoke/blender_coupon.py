"""Model the 60 × 26 × 6 mm calibration coupon in Blender."""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def add_box(dimensions, location=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def material(name, color, metallic=0, roughness=0.5):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    return mat


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def model():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = 'MILLIMETERS'
    coupon = add_box((60, 26, 6))
    coupon.name = '60 mm calibration coupon'
    for x, diameter in [(-18, 8), (0, 10), (18, 12)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=diameter / 2, depth=8, location=(x, 0, 0))
        cutter = bpy.context.object
        bpy.context.view_layer.objects.active = coupon
        cut = coupon.modifiers.new('Bore', 'BOOLEAN')
        cut.object = cutter
        cut.operation = 'DIFFERENCE'
        bpy.ops.object.modifier_apply(modifier=cut.name)
        bpy.data.objects.remove(cutter, do_unlink=True)
    assert tuple(round(value, 4) for value in coupon.dimensions) == (60, 26, 6)
    assert len(coupon.data.vertices) > 8
    return coupon


def render(coupon, output):
    scene = bpy.context.scene
    coupon.location.z = 0.6
    coupon.rotation_euler.z = math.radians(11)
    coupon.data.materials.append(material('Anodized copper', (0.55, 0.095, 0.038), 0.72, 0.31))
    bevel = coupon.modifiers.new('Edge highlights', 'BEVEL')
    bevel.width = 0.55
    bevel.segments = 4
    coupon.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')

    floor = add_box((400, 400, 1), (0, 0, -3))
    floor.data.materials.append(material('Graphite', (0.027, 0.032, 0.041), roughness=0.72))
    scene.world = bpy.data.worlds.new('Ambient')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.27, 0.32, 0.44, 1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value = 0.25

    for location, energy, size, color in [
        ((-25, -40, 65), 115000, 52, (1, 0.79, 0.59)),
        ((15, 40, 38), 160000, 50, (1, 0.40, 0.21)),
        ((38, -5, 22), 28000, 31, (0.48, 0.65, 1)),
    ]:
        bpy.ops.object.light_add(type='AREA', location=location)
        light = bpy.context.object
        light.data.energy = energy
        light.data.size = size
        light.data.color = color
        aim(light, (0, 0, 0))

    bpy.ops.object.camera_add(location=(38, -76, 64))
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = 80
    aim(scene.camera, (0, 0, 0))
    scene.render.engine = 'CYCLES'
    scene.view_settings.exposure = -1.65
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1040
    scene.render.resolution_y = 630
    scene.render.image_settings.file_format = 'WEBP'
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    target = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
    part = model()
    if target.suffix == '.webp':
        render(part, target)
    else:
        bpy.ops.wm.save_as_mainfile(filepath=str(target))
