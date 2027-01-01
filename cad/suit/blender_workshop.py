"""Blender 5.x background script. Assemble the real, indexed surfaces and render stills.

Private mode uses the fitted workshop. --demo reads only the separate synthetic
form package. No wearer reference or project environment variables are required
to open either saved scene. All hinge controls are manual.
"""
from pathlib import Path
import argparse
import json
import math
import sys

import bpy
from mathutils import Vector,Matrix

ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--demo",action="store_true")
parser.add_argument("--workshop",default="Workshop",choices=("Workshop","C1-trial","C1-fit"))
parser.add_argument("--draft",action="store_true")
parser.add_argument("--check",action="store_true")
parser.add_argument("--only-save",action="store_true")
parser.add_argument("--samples",type=int,default=36)
parser.add_argument("--renders",nargs="+",default=["Front","Back"])
opts=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
home=ROOT/"dashboard"/"reference" if opts.demo else ROOT/"private"/opts.workshop
draft_dir=ROOT/"build"/"studio"/("demo" if opts.demo else "fitted")
draft_dir.mkdir(exist_ok=True,parents=True)
catalog=json.loads((home/("catalog.json" if opts.demo else "manifest.json")).read_text(encoding="utf-8"))
out=draft_dir if opts.draft else home
scene_path=(draft_dir/"Study.blend" if opts.demo else out/"Workshop.blend")
parts={p["id"]:p for p in catalog["parts"]}


def check():
    bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False)
    meshes={ob.get("Inventory"):ob for ob in bpy.data.objects if ob.get("Inventory")}
    assert set(meshes)==set(parts)
    assert all(ob.type=="MESH" and len(ob.data.polygons) and len(ob.data.materials) for ob in meshes.values())
    assert bpy.context.scene.unit_settings.length_unit=="MILLIMETERS"
    assert bpy.data.collections["Mark 43"].hide_render and not bpy.data.collections["Mark 46"].hide_render
    assert bpy.data.objects["46-H10"].parent.name.startswith("Lift")
    assert bpy.data.objects["C-B01-L"].parent.name.startswith("Left")
    assert bpy.data.objects["C-B01-R"].parent.name.startswith("Right")
    if not opts.demo:
        assert (Vector(meshes["46-H10"].dimensions)*1000.0-Vector([hi-lo for hi,lo in
               zip(parts["46-H10"]["bounds"][1],parts["46-H10"]["bounds"][0])])).length<.05
        assert bpy.data.collections["Scan reference"].hide_render
    else:
        assert "Reference" not in bpy.data.objects
    print("Verified",len(meshes),"catalog objects, assignments, pose controls and units",flush=True)


def rgb(code):
    def linear(q):
        return q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4
    return tuple(linear(int(code[i:i+2],16)/255) for i in (0,2,4))+(1.,)


def group(name,parent=None):
    c=bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def move(obj,dest):
    if obj.name not in dest.objects:
        dest.objects.link(obj)
    for q in list(obj.users_collection):
        if q!=dest:
            q.objects.unlink(obj)


def paint(name,code,metal,rough,coat=0.,glow=0.,bevel=True):
    material=bpy.data.materials.new("Workshop • "+name)
    rgba=rgb(code)
    material.diffuse_color=rgba
    material.metallic=metal
    material.roughness=rough
    material.use_nodes=True
    bsdf=next(n for n in material.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    weights={"Base Color":rgba,"Metallic":metal,"Roughness":rough,
             "Coat Weight":coat,"Coat Roughness":.2,"Emission Color":rgba,"Emission Strength":glow}
    for label,value in weights.items():
        if label in bsdf.inputs:bsdf.inputs[label].default_value=value
    # Spatial texture in object metres, independent of UV seams. Tiny variations
    # in gloss keep the large curved highlights legible without faking grooves.
    if not glow:
        nodes=material.node_tree.nodes
        links=material.node_tree.links
        coord=nodes.new("ShaderNodeTexCoord")
        coord.location=(-1040,260)
        flake=nodes.new("ShaderNodeTexNoise")
        flake.location=(-805,250)
        flake.inputs["Scale"].default_value=460 if metal<.1 else 1060
        flake.inputs["Detail"].default_value=2.5
        links.new(coord.outputs["Object"],flake.inputs["Vector"])
        band=nodes.new("ShaderNodeMapRange")
        band.location=(-485,280)
        band.inputs["To Min"].default_value=max(.05,rough-.075)
        band.inputs["To Max"].default_value=rough+.065
        links.new(flake.outputs["Fac"],band.inputs["Value"])
        links.new(band.outputs["Result"],bsdf.inputs["Roughness"])
        bump=nodes.new("ShaderNodeBump")
        bump.location=(-210,-235)
        bump.inputs["Distance"].default_value=.000115 if metal<.1 else .000029
        bump.inputs["Strength"].default_value=.22
        links.new(flake.outputs["Fac"],bump.inputs["Height"])
        links.new(bump.outputs["Normal"],bsdf.inputs["Normal"])
    if bevel and bpy.context.scene.render.engine=="CYCLES":
        b=material.node_tree.nodes.new("ShaderNodeBevel")
        b.location=(-460,0)
        b.inputs["Radius"].default_value=.00023
        b.samples=3
        material.node_tree.links.new(b.outputs["Normal"],bsdf.inputs["Normal"] if glow else bump.inputs["Normal"])
    return material


def load(file):
    original=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(home/file),merge_vertices=False)
    objects=[ob for ob in bpy.data.objects if ob not in original]
    result={}
    for ob in objects:
        if ob.type!="MESH":continue
        ob.parent=None
        result[ob.name]=ob
    for ob in objects:
        if ob.type!="MESH":bpy.data.objects.remove(ob,do_unlink=True)
    return result


def place_light(collection,name,location,power,size,color,focus=(0,0,1),width=None):
    source=bpy.data.lights.new(name,"AREA")
    source.energy=power
    source.color=rgb(color)[:3]
    source.shape="RECTANGLE" if width else "DISK"
    source.size=size
    if width:source.size_y=width
    obj=bpy.data.objects.new(name,source)
    collection.objects.link(obj)
    obj.location=location
    obj.rotation_euler=(Vector(focus)-obj.location).to_track_quat("-Z","Y").to_euler()
    return obj


def build_rig(handles):
    # Matrices in the delivery GLB are in meters, Y up. The Blender scene is
    # Z up. Recover the axis location directly from the exported mechanical pose.
    swap=Matrix.Rotation(math.radians(90),4,"X")
    controls={}
    for key,label,index,sign in [("wing-left","Left door",2,-1),("wing-right","Right door",2,1),
                                 ("visor","Lift brow",0,-1)]:
        frame=swap@Matrix(catalog["poses"][key])@swap.inverted()
        basis=Matrix.Identity(3)-frame.to_3x3()
        basis[index][index]=1
        pivot=basis.inverted()@frame.translation
        if key!="visor":
            p=parts["C-G03-L"]
            pivot[2]=sum(bound[2] for bound in p["bounds"])*.0005 if "bounds" in p else 1.26
        angle=frame.to_quaternion().angle
        obj=bpy.data.objects.new(label+"  "+str(round(math.degrees(angle)))+"°",None)
        handles.objects.link(obj)
        obj.empty_display_type="CIRCLE"
        obj.empty_display_size=.05
        obj.location=pivot
        obj.lock_rotation=[i!=index for i in range(3)]
        obj.lock_location=(True,True,True)
        obj.lock_scale=(True,True,True)
        obj["Axis"]="XYZ"[index]
        obj["Open angle in degrees"]=round(math.degrees(angle)*sign,2)
        rule=obj.constraints.new("LIMIT_ROTATION")
        rule.owner_space="LOCAL"
        axis="xyz"[index]
        setattr(rule,"use_limit_"+axis,True)
        setattr(rule,"min_"+axis,min(angle*sign,0))
        setattr(rule,"max_"+axis,max(angle*sign,0))
        controls[key]=obj
    return controls


def render_studio(scene):
    scene.render.engine="CYCLES"
    scene.cycles.samples=6 if opts.draft else opts.samples
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=3
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.034
    try:
        prefs=bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type="OPTIX"
        prefs.refresh_devices()
        if any(d.type=="OPTIX" for d in prefs.devices):
            for d in prefs.devices:d.use=(d.type=="OPTIX")
            scene.cycles.device="GPU"
    except (RuntimeError,TypeError,KeyError):
        scene.cycles.device="CPU"
    scene.render.film_transparent=True
    scene.render.image_settings.file_format="WEBP"
    scene.render.image_settings.color_mode="RGBA"
    scene.render.image_settings.quality=95
    scene.render.resolution_percentage=100
    scene.render.resolution_x=420 if opts.draft else 1152
    scene.render.resolution_y=800 if opts.draft else 2160
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=0
    world=bpy.data.worlds.new("Silk studio")
    world.use_nodes=True
    bg=world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value=(.56,.61,.72,1)
    bg.inputs[1].default_value=.45
    scene.world=world


def create_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.name="43 + 46  |  Workshop"
    scene.unit_settings.system="METRIC"
    scene.unit_settings.length_unit="MILLIMETERS"
    scene.unit_settings.scale_length=1.
    render_studio(scene)
    metal={"Gold","Champagne","Pewter","Steel"}
    textile={"Liner","Carbon","Matte"}
    colors=dict(catalog["colors"],Crimson="a70e21",Gold="e4ae5c",Matte="33333a")
    finishes={k:paint(k,v,.05 if k in textile else .8 if k in metal else .62,
                       .74 if k in textile else .245 if k in metal else .26,.0 if k in textile else .58,
                       .22 if k=="Ice" else 0., k not in textile) for k,v in colors.items()}
    finishes["Light"]=paint("Illuminated diffuser","bcf4ff",.08,.33,.08,2.4)
    base=paint("Base layer","2e3037",.0,.83,bevel=False)
    stock=paint("Reference","817d76",0.,.86,bevel=False)
    mechanics=group("01  •  Manual pivots")
    suits={"Common":group("Common"),"43":group("Mark 43"),"46":group("Mark 46")}
    sections={}
    controls=build_rig(mechanics)
    scene.view_layers[0].update()
    objects=load("shells.glb" if opts.demo else "armor.glb")
    missing=set(parts)-set(objects)
    if missing or len(objects)!=len(parts):raise ValueError("Import mismatch "+str(sorted(missing)[:7]))
    for key,obj in objects.items():
        p=parts[key]
        section=(p["mark"],p["region"])
        if section not in sections:
            sections[section]=group(" • ".join(section),suits[p["mark"]])
        move(obj,sections[section])
        obj["Inventory"]=key
        obj["Name"]=p["name"]
        obj["Surface"]=p["finish"]
        if p.get("filament"):obj["PETG"]=p["filament"]
        obj["Process"]="Print" if p["printable"] else "Soft good or lamp module"
        obj["Mount"]=catalog["installation"][p["mount"]]
        obj.data.name=key+"  •  "+p["name"]
        obj.data.materials.clear()
        obj.data.materials.append(finishes["Light"] if key in {"C-R03","C-D12-L","C-D12-R"} else finishes[p["finish"]])
        if p["movement"] in ("wing","visor"):
            pivot=controls["wing-"+p["side"] if p["movement"]=="wing" else "visor"]
            obj.parent=pivot
            obj.matrix_parent_inverse=pivot.matrix_world.inverted()
    forms=load("stock.glb" if opts.demo else "forms.glb")
    mannequin=group("Fit form")
    alternate=group("Scan reference")
    for k,ob in forms.items():
        move(ob,mannequin if k=="Neutral" else alternate)
        ob.data.materials.clear()
        ob.data.materials.append(base if k=="Neutral" else stock)
    # Cord assemblies flex. Separate still shapes avoid a rigid rotating cord.
    closed=group("Lines • shut",mechanics)
    full=group("Lines • open",mechanics)
    for k,p in parts.items():
        if p["movement"]=="cord":move(objects[k],closed)
    for key,ob in load("cords.glb").items():
        k=key.split(".")[0]
        ob.name=k+" open"
        ob.data.name=k+" • open lead path"
        move(ob,full)
        ob.data.materials.clear()
        ob.data.materials.append(finishes[parts[k]["finish"]])
    studio=group("Studio")
    place_light(studio,"Warm key",(-1.85,-2.3,3.2),245,2.0,"fff2e5",width=1.1)
    place_light(studio,"Side strip",(1.75,-.65,1.35),82,.43,"d1e3ff",width=2.4)
    place_light(studio,"Shoulder rim",(-1.7,1.2,2.55),248,1.7,"dce7ff",width=.56)
    place_light(studio,"Crown ribbon",(.72,.2,3.4),145,2.3,"fff2dd",width=.37)
    place_light(studio,"Back key",(.4,2.7,1.5),110,1.3,"fff0df")
    camera_data=bpy.data.cameras.new("Assembly camera")
    camera=bpy.data.objects.new("Assembly camera",camera_data)
    studio.objects.link(camera)
    camera_data.type="ORTHO"
    camera_data.ortho_scale=2.07
    scene.camera=camera
    def choose(mark,view):
        for number in ("43","46"):
            suits[number].hide_render=suits[number].hide_viewport=(mark!=number)
        alternate.hide_render=alternate.hide_viewport=True
        full.hide_render=full.hide_viewport=(view!="Entry")
        closed.hide_render=closed.hide_viewport=(view=="Entry")
        for key,obj in controls.items():
            index=0 if key=="visor" else 2
            obj.rotation_euler[index]=(math.radians(obj["Open angle in degrees"]) if (
                (view=="Entry" and key.startswith("wing")) or (view=="Lift" and key=="visor")) else 0.)
        a=math.radians({"Front":-12,"Back":168,"Entry":142,"Lift":-38,"Side":90}.get(view,0))
        target=Vector((0,0,.91))
        camera.location=target+Vector((5*math.sin(a),-5*math.cos(a),.23))
        camera.rotation_euler=(target-camera.location).to_track_quat("-Z","Y").to_euler()
        bpy.context.view_layer.update()
    choose("46","Front")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=objects["46-H10"]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                v=area.spaces.active
                v.overlay.show_overlays=False
                v.shading.color_type="MATERIAL"
                v.shading.light="STUDIO"
                v.shading.show_cavity=True
                v.shading.cavity_type="BOTH"
                v.region_3d.view_perspective="CAMERA"
                v.region_3d.view_camera_zoom=12
    instructions=bpy.data.texts.new("START HERE.txt")
    instructions.write("MARK 43 / MARK 46\n\nKeep Common visible. Show one Mark collection at a time using both monitor and camera toggles. "
        "Every inventory object has an ID, finish and mounting note in Custom Properties. Meshes are in physical scale. "
        "Use the three manual pivots in collection 01, select a pivot and enter its signed open angle about the indicated axis. "
        "For fully open doors hide Lines • shut and show Lines • open. For intermediate angles hide both cord collections. "
        "Hide the Fit form before viewing a reference pose. The pose and mechanical stops are studies. Fit on card before printing. "
        "This file uses no external scripts or linked assets.\n")
    for collection in list(bpy.data.collections):
        if not collection.all_objects and collection!=alternate:
            bpy.data.collections.remove(collection)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    scene.render.filepath="//Study"
    scene.render.use_persistent_data=False
    bpy.ops.wm.save_as_mainfile(filepath=str(scene_path),compress=True)
    print("Saved",len(parts),"items",scene_path.name,scene.cycles.device,flush=True)
    if not opts.only_save:
        scene.render.use_persistent_data=True
        for view in opts.renders:
            for mark in ("46","43"):
                choose(mark,view)
                scene.render.filepath=str(out/(view+"-"+mark+".webp"))
                bpy.ops.render.render(write_still=True)


if opts.check:
    check()
else:
    create_scene()
