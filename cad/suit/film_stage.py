"""Full-scale Cycles workshop photography. Keep all transforms in metres.

The mechanical scene stays editable in its neutral pose. The photo session
appends the independent room after the drawing cameras have finished.
"""
from pathlib import Path
import math

import bpy
from mathutils import Matrix, Vector


def output_nodes(scene):
    """Add highlight diffusion before the AgX view transform. No lens warp."""
    tree=bpy.data.node_groups.new("Assembly negative","CompositorNodeTree")
    scene.compositing_node_group=tree
    scene.render.use_compositing=True
    tree.interface.new_socket(name="Image",in_out="OUTPUT",socket_type="NodeSocketColor")
    def node(label,kind,x,inputs=()):
        n=tree.nodes.new(kind)
        n.label=label
        n.location=(x,150)
        for name,val in inputs:
            n.inputs[name].default_value=val
        return n
    source=node("Camera","CompositorNodeRLayers",0)
    mist=node("Lens diffusion","CompositorNodeGlare",320,(
        ("Type","Fog Glow"),("Quality","High"),("Threshold",3.2),
        ("Smoothness",.48),("Size",.52),("Strength",.51),("Saturation",.76)))
    grade=node("Negative","CompositorNodeHueSat",635,(("Saturation",.998),))
    out=node("Final print","NodeGroupOutput",944)
    for a,b in ((source,mist),(mist,grade),(grade,out)):
        tree.links.new(a.outputs["Image"],b.inputs["Image"])


def light(group,rotation,title,origin,focus,width,height,power,tint):
    lamp=bpy.data.lights.new(title,"AREA")
    lamp.shape="RECTANGLE"
    lamp.size, lamp.size_y=width,height
    lamp.energy=power
    lamp.color=tint
    obj=bpy.data.objects.new(title,lamp)
    group.objects.link(obj)
    pos=Vector(origin)
    obj.location=pos
    obj.rotation_euler=(Vector(focus)-pos).to_track_quat("-Z","Y").to_euler()
    obj.matrix_world=rotation@obj.matrix_basis
    return obj


def mount(scene, bay, yaw, floor_level):
    """Put the actual stage lip under the lower of the two soles."""
    rotation=Matrix.Rotation(math.radians(yaw),4,"Z")
    world=Matrix.Translation((0.,0.,floor_level))@rotation
    stage=bpy.data.collections.new("Photographic set")
    scene.collection.children.link(stage)
    # Studio lamp rig and shadow catcher have already supplied the neutral drawings.
    for ob in list(scene.objects):
        if ob.type=="LIGHT" or ob.is_shadow_catcher:
            ob.hide_render=True
    with bpy.data.libraries.load(str(bay),link=False) as (src,dst):
        dst.objects=[name for name in src.objects if name!="Bay survey"]
    for ob in dst.objects:
        if not ob:
            continue
        stage.objects.link(ob)
        ob.matrix_world=world@ob.matrix_basis
        if ob.type=="LIGHT":
            if ob.name.startswith(("Key","Angle","Rim")):
                ob.hide_render=True
            elif ob.name.startswith("Cove"):
                ob.data.energy*=.39
            else:
                ob.data.energy*=.61
    # One soft key on the faceplate and long rails behind the sides.
    # Place a narrow kick on the trailing arm, away from the chest key.
    neutral=(1.,.909,.835)
    sky=(.51,.73,1.)
    cool=(.31,.67,1.)
    warm=(1.,.56,.28)
    for item in (
        ("Hangar softbox",(-1.98,-1.72,3.29),(0,0,1.39),1.38,2.73,227,neutral),
        ("Glass wall",(2.39,-.88,2.61),(0,0,1.25),.73,3.42,56,sky),
        ("Upper slot",(.28,.37,3.49),(0,0,1.40),2.70,.45,79,(.68,.83,1.)),
        ("Rail left",(-1.45,.80,1.58),(0.,0.,.98),.18,2.33,82,warm),
        ("Rail right",(1.39,.79,1.72),(0.,0.,1.12),.24,2.73,127,cool),
        ("Bench bounce",(-.61,-1.69,.39),(0.,0.,.9),1.38,.66,15,(.70,.82,.91)),
        ("Deck edge",(1.32,-1.43,.47),(.23,-.11,.34),.34,.90,20,neutral),
        ("Eye light",(-.42,-1.82,1.8),(.12,0,1.51),1.15,.33,19.,(.90,.96,1.)),
        ("Kicker",(-.87,1.53,2.26),(0.,0.,1.14),.49,1.73,61.,(1.,.79,.59)),
        ("Blade",(.27,-2.4,1.20),(.19,0,1.14),.12,2.,6.8,(.80,.91,1.)),
    ):
        light(stage,rotation,*item)
    scene.world=bpy.data.worlds.new("Unlit surrounds")
    scene.world.color=(.036,.043,.076)
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=-.835
    scene.render.film_transparent=False
    scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.quality=97
    scene.cycles.sample_clamp_indirect=8.
    scene.cycles.adaptive_threshold=.025
    # The display inserts are an optical study. Keep lamp modules and
    # physical lighting estimates independent from this camera treatment.
    for ob in scene.objects:
        key=ob.get("Inventory","")
        if key.startswith("C-H17-"):
            m=ob.data.materials[0]
            bs=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            bs.inputs['Emission Color'].default_value=(.32,.79,1.,1.)
            bs.inputs['Emission Strength'].default_value=23.
        elif key in {"C-R03","C-D12-L","C-D12-R"}:
            m=ob.data.materials[0]
            bs=next(n for n in m.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
            bs.inputs["Emission Color"].default_value=(.32,.75,1.,1.)
            gain=bs.inputs["Emission Strength"]
            if gain.is_linked:
                value=m.node_tree.nodes.new("ShaderNodeMath")
                value.operation="MULTIPLY"
                value.inputs[1].default_value=4.3
                m.node_tree.links.new(gain.links[0].from_socket,value.inputs[0])
                m.node_tree.links.new(value.outputs[0],gain)
    output_nodes(scene)
    bpy.context.view_layer.update()
    return stage


def optics(scene,profile,pixels, *, overscan=1.34,wide=2.08):
    """The 3D picker and both stills share a frustum. Overscan reveals only the room."""
    cam=scene.camera
    a=math.radians(profile["yaw"])
    dist=profile["depth"]
    target=Vector((profile.get("x",0.),-profile.get("forward",0.),profile["center"]))
    cam.location=target+Vector((dist*math.sin(a),-dist*math.cos(a),profile["tilt"]*dist))
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type="PERSP"
    cam.data.sensor_fit="VERTICAL"
    cam.data.sensor_height=36.
    distance=(target-cam.location).length
    cam.data.lens=36.*distance/(profile["height"]*overscan)
    cam.data.dof.use_dof=True
    cam.data.dof.focus_distance=distance-.115
    cam.data.dof.aperture_fstop=.86
    cam.data.dof.aperture_blades=9
    scene.render.resolution_y=round(pixels*overscan)
    scene.render.resolution_x=round(scene.render.resolution_y*wide)
    scene.render.resolution_percentage=100
    bpy.context.view_layer.update()
    return dict(overscan=overscan,aspect=scene.render.resolution_x/scene.render.resolution_y)


def lowest(objects):
    return min((ob.matrix_world@Vector(pt)).z for key,ob in objects.items()
               if key.startswith("C-O") for pt in ob.bound_box)


# Overscan, sensor aspect, focus advance and aperture. Long lenses on the
# two close cameras need a smaller aperture to hold both cheeks in focus.
# All four use the same projection as the CAD selector in the dashboard.
PROFILES={
    "Studio":(1.34,2.08,.132,1.18),
    "Portrait":(1.36,2.03,.155,3.15),
    "Helmet":(1.56,2.04,.142,6.3),
    "Rear":(1.34,2.08,.117,1.22)
}

def render_bay(scene,objects,projections,choose,opts,out,root):
    source=root/"build"/"studio"/"Bay.blend"
    if not source.exists():
        raise FileNotFoundError("Run tools/render_bay.py before producing the full set.")
    scene.render.use_persistent_data=False
    stage=mount(scene,source,0.,lowest(objects))
    basis=[(o,o.matrix_world.copy()) for o in stage.objects]
    views=[view for view in opts.renders if view in PROFILES]
    if not views:
        return
    for view in views:
        over,wide,focus,aperture=PROFILES[view]
        for mark in opts.marks:
            choose(mark,view,True)
            profile=projections[view]
            scene.cycles.samples=opts.samples
            bpy.data.objects["Contact shadows"].hide_render=True
            pixels=round(1.875*opts.resolution) if opts.resolution else 2112
            info=optics(scene,profile,min(pixels,2112),overscan=over,wide=wide)
            cam=scene.camera.data
            cam.dof.focus_distance+=.115-focus
            cam.dof.aperture_fstop=aperture
            # Pivot the set about the same plinth. Offset the room's own
            # vanishing point on the portraits so a vertical rib never
            # splits the face. The suit and its camera stay on their marks.
            angle=profile["yaw"]+{"Portrait":8.,"Helmet":15.}.get(view,0.)
            turn=Matrix.Rotation(math.radians(angle),4,"Z")
            for o,m in basis:
                o.matrix_world=turn@m
            bpy.context.view_layer.update()
            if not any(o.type=="LIGHT" and not o.hide_render for o in stage.objects):
                raise ValueError("No active bay lighting")
            profile["room"]=info
            tag="Stage" if view=="Studio" else "Stage"+view
            scene.render.filepath=str(out/(tag+"-"+mark+".webp"))
            bpy.ops.render.render(write_still=True)
