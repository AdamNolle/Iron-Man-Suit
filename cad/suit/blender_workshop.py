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
parser.add_argument("--workshop",default="Workshop",choices=("Workshop","C1-trial","C1-fit","SurfaceReview","MicroReview","ContourReview","PrecisionReview","FlexReview","BenchReview","ReturnReview","FasciaReview","ExitReview","SupportReview","ContourFitReview","AtelierReview","LustreReview","AlloyReview","AsterReview","FigureReview","ArcReview","ForgeReview","FoundryReview","UpdatedReview","CoverageReview","DetailReview"))
parser.add_argument("--draft",action="store_true")
parser.add_argument("--stage",action="store_true",help="Render the full-scale bay in addition to the neutral inspection shots.")
parser.add_argument("--stage-only",action="store_true",help="Only render the bay camera for a lighting trial.")
parser.add_argument("--no-archive",action="store_true",help="Skip the neutral Blender archive for a study.")
parser.add_argument("--cpu",action="store_true",help="Leave the GPU free for interactive apps")
parser.add_argument("--check",action="store_true")
parser.add_argument("--only-save",action="store_true")
parser.add_argument("--samples",type=int,default=36)
parser.add_argument("--resolution",type=int,default=0,help="Horizontal render pixels; 0 uses the scene default")
parser.add_argument("--output-dir",type=Path,help="Local render destination, for isolated material reviews")
parser.add_argument("--marks",nargs="+",choices=("43","46"),default=["46","43"])
parser.add_argument("--renders",nargs="+",default=["Studio","Portrait","Helmet","Front","Back","Rear","Entry","Lift",
    "Reactor","Yoke","Hinge","Cuff","Glove","Waist","Knee","Boot","BackDetail","Side","ChestDetail"])
opts=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
home=ROOT/"dashboard"/"reference" if opts.demo else ROOT/"private"/opts.workshop
draft_dir=ROOT/"build"/"studio"/("demo" if opts.demo else "fitted")
draft_dir.mkdir(exist_ok=True,parents=True)
raw=draft_dir/"geometry" if opts.demo else home
catalog=json.loads((raw/("catalog.json" if opts.demo else "manifest.json")).read_text(encoding="utf-8"))
out=opts.output_dir.resolve() if opts.output_dir else (draft_dir if opts.draft else home)
out.mkdir(exist_ok=True,parents=True)
scene_path=(draft_dir/"Study.blend" if opts.demo else out/"Workshop.blend")
parts={p["id"]:p for p in catalog["parts"]}
DISPLAY="Shelf inserts • remove before wear"


def check():
    bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False)
    meshes={ob.get("Inventory"):ob for ob in bpy.data.objects if ob.get("Inventory")}
    assert set(meshes)==set(parts)
    if catalog.get("ribbonTabs"):
        ribbons={ob["Ribbon on"]:ob for ob in bpy.data.objects if ob.get("Ribbon on")}
        assert set(ribbons)==set(catalog["ribbonTabs"]["bridges"])
        assert all(ob.parent==meshes[k] and ob.data.uv_layers for k,ob in ribbons.items())
    assert all(ob.type=="MESH" and len(ob.data.polygons) and len(ob.data.materials) for ob in meshes.values())
    for key in ("C-R03","C-D12-L","C-D12-R"):
        assert "Frost" in meshes[key].data.materials[0].name
    assert bpy.data.images["R03 • measured wall reduction"].packed_file
    assert bpy.context.scene.unit_settings.length_unit=="MILLIMETERS"
    assert bpy.data.collections["Mark 43"].hide_render and not bpy.data.collections["Mark 46"].hide_render
    assert bpy.data.objects["46-H10"].parent.name.startswith("Lift")
    assert bpy.data.objects["C-B01-L"].parent.name.startswith("Left")
    assert bpy.data.objects["C-B01-R"].parent.name.startswith("Right")
    display_ids={k for k,p in parts.items() if p["mount"]=="display"}
    if display_ids:
        display=bpy.data.collections[DISPLAY]
        assert {o.get("Inventory") for o in display.objects}==display_ids
        assert not display.hide_render and not display.hide_viewport
    if not opts.demo:
        assert (Vector(meshes["46-H10"].dimensions)*1000.0-Vector([hi-lo for hi,lo in
               zip(parts["46-H10"]["bounds"][1],parts["46-H10"]["bounds"][0])])).length<.05
        assert bpy.data.collections["Open reference"].hide_render
    else:
        assert "Reference" not in bpy.data.objects
    if bpy.context.scene.get("Exterior textile bridges"):
        ties=[o for o in bpy.data.objects if o.get("On panel")]
        assert all(o.parent==meshes[o["On panel"]] and o.type=="CURVE" for o in ties)
        assert sum(len(o.data.splines) for o in ties)==bpy.context.scene["Exterior textile bridges"]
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
    material.use_nodes=True
    bsdf=next(n for n in material.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    fabric=name in {"Liner","Carbon","Matte","Base layer"} or name.startswith("Knit ")
    precious=name in {"Gold","Champagne"}
    coolmetal=name in {"Pewter","Steel"}
    lacquered=not fabric and not glow and name not in {"Opal display insert","Reference"}
    if precious:
        metal,rough,coat=.856,.308,.329
    elif coolmetal:
        metal,rough,coat=.755,.328,.25
    elif lacquered:
        metal,rough,coat=.765,.293,.414
    if name.startswith("Foil stretch"):
        metal,rough,coat=.425,.384,.254
    elif fabric:
        metal,rough,coat=(.018,.64,.018) if name.startswith("Knit ") else (0.,.79,0.)
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    weights={"Base Color":rgba,"Metallic":metal,"Roughness":rough,
             "Coat Weight":coat,"Coat Roughness":.187 if lacquered else .23,
             "Emission Color":rgba,"Emission Strength":glow}
    for label,value in weights.items():
        if label in bsdf.inputs:
            bsdf.inputs[label].default_value=value
    if fabric:
        bsdf.inputs["IOR"].default_value=1.32
        bsdf.inputs["Sheen Weight"].default_value=.038
        bsdf.inputs["Sheen Roughness"].default_value=.66
        bsdf.inputs["Specular IOR Level"].default_value=.32
    if name=="Opal display insert":
        for label,value in {"Transmission Weight":.18,"IOR":1.48,"Subsurface Weight":.035}.items():
            if label in bsdf.inputs:
                bsdf.inputs[label].default_value=value
    if precious or coolmetal:
        if "Anisotropic IOR Level" in bsdf.inputs:
            bsdf.inputs["Anisotropic IOR Level"].default_value=.27 if precious else .32
        if "Anisotropic Rotation" in bsdf.inputs:
            bsdf.inputs["Anisotropic Rotation"].default_value=.08
    if not glow and name not in {"Reference","Base layer"}:
        coord=nodes.new("ShaderNodeTexCoord")
        coord.location=(-1080,260)
        grain=nodes.new("ShaderNodeTexNoise")
        grain.location=(-810,260)
        grain.inputs["Scale"].default_value=1750 if fabric else (1050 if precious or coolmetal else 850)
        grain.inputs["Detail"].default_value=2.0
        grain.inputs["Roughness"].default_value=.68
        links.new(coord.outputs["Object"],grain.inputs["Vector"])
        if lacquered:
            flakes=nodes.new("ShaderNodeTexVoronoi")
            flakes.location=(-800,-180)
            flakes.distance="EUCLIDEAN"
            flakes.feature="F1"
            flakes.inputs["Scale"].default_value=3600
            flakes.inputs["Randomness"].default_value=.82
            links.new(coord.outputs["Object"],flakes.inputs["Vector"])
            fleckmask=nodes.new("ShaderNodeValToRGB")
            fleckmask.location=(-520,-180)
            fleckmask.color_ramp.elements[0].position=.025
            fleckmask.color_ramp.elements[0].color=(1,1,1,1)
            fleckmask.color_ramp.elements[1].position=.075
            fleckmask.color_ramp.elements[1].color=(0,0,0,1)
            links.new(flakes.outputs["Distance"],fleckmask.inputs["Fac"])
            fleckcolor=nodes.new("ShaderNodeMixRGB")
            fleckcolor.blend_type="MIX"
            fleckcolor.inputs[1].default_value=rgba
            fleckcolor.inputs[2].default_value=tuple(min(1.0,c*1.055+.004) for c in rgba[:3])+(1.0,)
            links.new(fleckmask.outputs["Color"],fleckcolor.inputs[0])
            links.new(fleckcolor.outputs["Color"],bsdf.inputs["Base Color"])
        if lacquered or precious or coolmetal:
            band=nodes.new("ShaderNodeMapRange")
            band.location=(-490,310)
            band.inputs["To Min"].default_value=max(.12,rough-.018)
            band.inputs["To Max"].default_value=rough+.024
            links.new(grain.outputs["Fac"],band.inputs["Value"])
            links.new(band.outputs["Result"],bsdf.inputs["Roughness"])
        bump=nodes.new("ShaderNodeBump")
        bump.location=(-220,-220)
        bump.inputs["Distance"].default_value=.000035 if fabric else (.000010 if lacquered else .000012)
        bump.inputs["Strength"].default_value=.16 if fabric else .11
        if precious or coolmetal:
            brush=nodes.new("ShaderNodeTexWave")
            brush.location=(-810,-500)
            brush.wave_type="BANDS"
            brush.bands_direction="X"
            brush.inputs["Scale"].default_value=2050
            brush.inputs["Distortion"].default_value=.055
            brush.inputs["Detail"].default_value=2.0
            links.new(coord.outputs["Object"],brush.inputs["Vector"])
            links.new(brush.outputs["Fac"],bump.inputs["Height"])
        else:
            links.new(grain.outputs["Fac"],bump.inputs["Height"])
        links.new(bump.outputs["Normal"],bsdf.inputs["Normal"])
        if bevel and bpy.context.scene.render.engine=="CYCLES" and not fabric:
            b=nodes.new("ShaderNodeBevel")
            b.location=(-460,0)
            b.inputs["Radius"].default_value=.00040
            b.samples=3
            links.new(b.outputs["Normal"],bump.inputs["Normal"])
        if lacquered or precious or coolmetal:
            # This FLOAT attribute comes from the actual machined floor
            # vertices. It is absent on the backs, webs and flat pieces.
            source=nodes.new("ShaderNodeAttribute")
            source.location=(-440,600)
            source.attribute_name="_WASH"
            source.label="Optional recess wash"
            mask=nodes.new("ShaderNodeMixRGB")
            mask.location=(-180,510)
            mask.label="Satin graphite"
            mask.inputs[1].default_value=rgba
            mask.inputs[2].default_value=rgb("211e25")
            if bsdf.inputs["Base Color"].is_linked:
                links.new(bsdf.inputs["Base Color"].links[0].from_socket,mask.inputs[1])
            links.new(source.outputs["Fac"],mask.inputs[0])
            links.new(mask.outputs["Color"],bsdf.inputs["Base Color"])
            dry=nodes.new("ShaderNodeMapRange")
            dry.location=(-160,790)
            dry.inputs["To Min"].default_value=coat
            dry.inputs["To Max"].default_value=.06
            links.new(source.outputs["Fac"],dry.inputs["Value"])
            links.new(dry.outputs["Result"],bsdf.inputs["Coat Weight"])
    return material
def trim_paint(base,fields,finishes):
    """Apply the physically masked crest color on the same printed mesh."""
    material=base.copy()
    material.name=f"{base.name} / integral detail"
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    bsdf=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    color=bsdf.inputs["Base Color"]
    for i,field in enumerate(fields):
        source=nodes.new("ShaderNodeAttribute")
        source.attribute_name="_TRIM" if i==0 else f"_TRIM{i}"
        source.label="Integral crest paint"
        source.location=(-360,840+i*295)
        shade=nodes.new("ShaderNodeMixRGB")
        shade.location=(0,550+i*295)
        shade.inputs[1].default_value=color.default_value
        shade.inputs[2].default_value=finishes[field["finish"]].diffuse_color
        if color.is_linked:
            links.new(color.links[0].from_socket,shade.inputs[1])
        amount=source.outputs["Fac"]
        if field["mark"]!="Common":
            scene=bpy.context.scene
            if "Trim Mark" not in scene:
                scene["Trim Mark"]=46.
            active=nodes.new("ShaderNodeValue")
            active.label="Current suit ID"
            curve=active.outputs[0].driver_add("default_value")
            variable=curve.driver.variables.new()
            variable.name="active_mark"
            variable.targets[0].id_type="SCENE"
            variable.targets[0].id=scene
            variable.targets[0].data_path='["Trim Mark"]'
            curve.driver.expression="active_mark"
            check=nodes.new("ShaderNodeMath")
            check.operation="COMPARE"
            check.inputs[1].default_value=float(field["mark"])
            check.inputs[2].default_value=.25
            links.new(active.outputs[0],check.inputs[0])
            visible=nodes.new("ShaderNodeMath")
            visible.operation="MULTIPLY"
            links.new(amount,visible.inputs[0])
            links.new(check.outputs[0],visible.inputs[1])
            amount=visible.outputs[0]
        links.new(amount,shade.inputs[0])
        links.new(shade.outputs["Color"],color)
    return material


def measured_relief(lens, nodes, links, coord):
    """Map the imported rear cut geometry onto the lens in local space.

    Cast from both sides of the actual neutral GLB. The resulting scalar is
    the thickness reduction in units of 0.4 mm. Contrast is illustrative.
    """
    from mathutils.bvhtree import BVHTree
    import numpy as np
    box=np.asarray([tuple(p) for p in lens.bound_box])
    lo=box.min(axis=0)
    hi=box.max(axis=0)
    extent=hi-lo
    axis=int(np.argmin(extent))
    if abs(extent[axis]-.0016)>.00005:
        raise ValueError("R03 is not on its 1.60 mm print datum")
    x,y=(i for i in range(3) if i!=axis)
    tree=BVHTree.FromPolygons([v.co for v in lens.data.vertices],
                              [tuple(p.vertices) for p in lens.data.polygons])
    size=384
    levels=np.zeros((size,size,4),dtype=np.float32)
    levels[:,:,3]=1
    forward=Vector()
    forward[axis]=1.
    q=Vector(lo)
    maximum=float(extent[axis])
    for j in range(size):
        q[y]=float(lo[y]+extent[y]*(j+.5)/size)
        for i in range(size):
            q[x]=float(lo[x]+extent[x]*(i+.5)/size)
            q[axis]=float(lo[axis]-.002)
            lower=tree.ray_cast(q,forward,.01)[0]
            if lower is None: continue
            q[axis]=float(hi[axis]+.002)
            upper=tree.ray_cast(q,-forward,.01)[0]
            if upper is None: continue
            thickness=upper[axis]-lower[axis]
            if thickness>.00115:
                levels[j,i,:3]=max(0.,min(1.,(maximum-thickness)/.0004))
    embossed=int((levels[:,:,0]>.8).sum())
    if embossed<500:
        raise ValueError(f"Check R03 reverse light pattern, only {embossed} samples")
    print("Measured reverse lens relief",embossed,"high points on",size,"px map",flush=True)
    image=bpy.data.images.new("R03 • measured wall reduction",width=size,height=size,alpha=False)
    image.colorspace_settings.name="Non-Color"
    image.pixels.foreach_set(levels.ravel())
    image.update()
    image.pack()
    split=nodes.new("ShaderNodeSeparateXYZ")
    split.location=(-900,-170)
    links.new(coord.outputs["Generated"],split.inputs[0])
    join=nodes.new("ShaderNodeCombineXYZ")
    join.location=(-700,-170)
    links.new(split.outputs[x],join.inputs[0])
    links.new(split.outputs[y],join.inputs[1])
    stamp=nodes.new("ShaderNodeTexImage")
    stamp.image=image
    stamp.extension="EXTEND"
    stamp.location=(-500,-170)
    links.new(join.outputs[0],stamp.inputs["Vector"])
    return stamp.outputs["Color"]


def diffuser(lens, emitters):
    """Preview the uncalibrated light pool on a frosted disc.

    Use the neutral lamp centres in lens coordinates. Both glove lights
    retain their own pattern in the relaxed hand pose. Optical scattering
    adds a finite blur radius to the simple distance and cosine falloff.
    Units are metres. The display eyes have their own passive material.
    """
    def middle(ob):
        return sum((Vector(c) for c in ob.bound_box),Vector())/8
    center=middle(lens)
    sources=[lens.matrix_world.inverted() @ ob.matrix_world @ middle(ob) for ob in emitters]
    chest=len(sources)>1
    name="Frost • "+lens.name
    material=paint(name,"b3d4ea",.05,.40,.12,1.0,bevel=False)
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    bsdf=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    bsdf.inputs["Emission Color"].default_value=rgb("bee6ff")
    coord=nodes.new("ShaderNodeTexCoord")
    coord.location=(-1120,150)
    def math_node(op,a,b,x,y):
        n=nodes.new("ShaderNodeMath")
        n.operation=op
        n.location=(x,y)
        for i,v in enumerate([a,b]):
            if isinstance(v,(int,float)):
                n.inputs[i].default_value=v
            else:
                links.new(v,n.inputs[i])
        return n.outputs[0]
    strength=None
    blur=.016 if chest else .009
    for index,pos in enumerate(sources):
        y=340-230*index
        node=nodes.new("ShaderNodeVectorMath")
        node.operation="DISTANCE"
        node.location=(-940,y)
        node.label=emitters[index].name
        links.new(coord.outputs["Object"],node.inputs[0])
        node.inputs[1].default_value=pos
        distance=node.outputs["Value"]
        radius=math_node("MULTIPLY_ADD",distance,distance,-767,y)
        radius.node.inputs[2].default_value=blur*blur
        ratio=math_node("DIVIDE",(pos-center).length_squared+blur*blur,radius,-591,y)
        pool=math_node("POWER",ratio,1.5,-420,y)
        strength=pool if strength is None else math_node("ADD",strength,pool,-236,253)
    gain=math_node("MULTIPLY_ADD",strength,(1.32 if chest else 4.25),-63,298)
    gain.node.inputs[2].default_value=.28
    if chest:
        relief=measured_relief(lens,nodes,links,coord)
        transmission=math_node("MULTIPLY_ADD",relief,.82,-162,-82)
        transmission.node.inputs[2].default_value=1.
        gain=math_node("MULTIPLY",gain,transmission,154,317)
    links.new(gain,bsdf.inputs["Emission Strength"])
    return material


def tailor(ob,web=False):
    # Use the embedded joint pattern and its seam coordinates in both viewers.
    cloth=ob.data.materials[0] if ob.data.materials else None
    if cloth is None or not cloth.use_nodes:
        return False
    nodes=cloth.node_tree.nodes
    tex=next((n for n in nodes if n.type=="TEX_IMAGE" and n.image),None)
    if tex is None:
        return False
    if not tex.image.packed_file:
        tex.image.pack()
    shader=next(n for n in nodes if n.type=="BSDF_PRINCIPLED")
    shader.inputs["Sheen Weight"].default_value=.086
    shader.inputs["Specular IOR Level"].default_value=.28
    shader.inputs["Sheen Roughness"].default_value=.63
    if not web:
        shader.inputs["Roughness"].default_value=.575
    # The same woven textile can occur on both gloves. Apply its bump once.
    if shader.inputs["Normal"].is_linked:
        return True
    bump=nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value=.00013 if web else .00072
    bump.inputs["Strength"].default_value=.55
    bump.location=(-170,-390)
    cloth.node_tree.links.new(tex.outputs["Color"],bump.inputs["Height"])
    cloth.node_tree.links.new(bump.outputs["Normal"],shader.inputs["Normal"])
    if web:
        ob["Sewn detail"]="Premade textile. Illustrative edge seams and finish."
    else:
        ob["Base garment"]="Two overlapping stretch garments. Illustrative joint folds only."
    return True


def load(file):
    original=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(raw/file),merge_vertices=False)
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
    source.energy=power*.68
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
        if not opts.cpu and any(d.type=="OPTIX" for d in prefs.devices):
            for d in prefs.devices:d.use=(d.type=="OPTIX")
            scene.cycles.device="GPU"
    except (RuntimeError,TypeError,KeyError):
        scene.cycles.device="CPU"
    scene.render.film_transparent=True
    scene.render.image_settings.file_format="WEBP"
    scene.render.image_settings.color_mode="RGBA"
    scene.render.image_settings.quality=95
    scene.render.resolution_percentage=100
    scene.render.resolution_x=opts.resolution if opts.resolution>0 else (420 if opts.draft else 1152)
    scene.render.resolution_y=round(scene.render.resolution_x*1.875)
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - High Contrast"
    scene.view_settings.exposure=-.35
    world=bpy.data.worlds.new("Silk studio")
    world.use_nodes=True
    bg=world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value=(.56,.61,.76,1)
    bg.inputs[1].default_value=.146
    scene.world=world


def dress_eyelets(objects):
    """Short outer bridges in the cut eyes. No knots or hidden return paths."""
    from mathutils.bvhtree import BVHTree
    if opts.demo:
        path=draft_dir/"swatch.json"
    else:
        path=home/"Stitches.json"
    if not path.is_file():
        print("No current tie chart, leaving holes open",flush=True)
        return
    guides=json.loads(path.read_text(encoding="utf-8"))
    identity=guides.get("shapeId")
    if identity is not None and identity!=catalog.get("shapeId"):
        raise ValueError("Regenerate the current tie chart before dressing the panels")
    if not identity and path.stat().st_mtime_ns<(raw/("catalog.json" if opts.demo else "manifest.json")).stat().st_mtime_ns:
        raise ValueError("Older tie chart. Run the registration check again.")
    count=0
    shader={name:paint("Knit tie • "+name,c,.07,.56,bevel=False) for name,c in
            {"red":"6a0f19","wine":"420e17","gold":"9a713c","iron":"383b43"}.items()}
    for bucket,source,radius in (("base","ports",.855),("trims","trimPorts",.44)):
        for key,rows in guides[bucket].items():
            records=[row[source] for row in rows if row['clear']]
            if not records:continue
            owner=objects[key]
            mat=owner.matrix_world.copy()
            tree=BVHTree.FromPolygons([mat@v.co for v in owner.data.vertices],
                                       [p.vertices[:] for p in owner.data.polygons],all_triangles=True)
            title="Tie" if bucket=="base" else "Stitch"
            arc=bpy.data.curves.new(title+" • "+key,type="CURVE")
            arc.dimensions="3D"
            arc.bevel_depth=radius*.001
            arc.bevel_resolution=2
            arc.use_fill_caps=True
            sleeve=bpy.data.objects.new(arc.name,arc)
            owner.users_collection[0].objects.link(sleeve)
            sleeve.parent=owner
            sleeve.matrix_parent_inverse=mat.inverted()
            sleeve["On panel"]=key
            sleeve["Design note"]="Illustrative removable textile routing only. Ends and retention are not modeled."
            col=parts[key]["finish"]
            tone=("gold" if col in {"Gold","Champagne"} else "red" if col in {"Crimson","Scarlet"}
                  else "wine" if col=="Garnet" else "iron")
            arc.materials.append(shader[tone])
            for pair in records:
                a,b=[Vector(p["outsideMm"]) for p in pair]
                ai,bi=[Vector(p["insideMm"]) for p in pair]
                na,nb=(a-ai).normalized(),(b-bi).normalized()
                # The fiber exits a real aperture. Bend it above the outer
                # skin and lay it back on the local contour between mouths.
                height=radius+.10
                alpha=min(.305,(radius+.5)/(b-a).length)
                def bridge(t):
                    n=na.lerp(nb,t).normalized()
                    base=a.lerp(b,t)
                    probe=tree.ray_cast((base+n*4.5)*.001,-n,.006)
                    if probe[0] is not None:
                        level=(probe[0]*1000-base).dot(n)
                        base+=n*max(-.18,min(2.5,level))
                    return base+n*height
                start=a-na*min(.8,(a-ai).length*.65)
                end=b-nb*min(.8,(b-bi).length*.65)
                pts=[start,a]
                for t in (alpha,.5,1-alpha):
                    mid=bridge(t)
                    if t==alpha:
                        pts.extend([(a+na*(height*2*u*(1-u))+ (mid-a)*(u*u)) for u in (.25,.5,.75)])
                    pts.append(mid)
                    if t==1-alpha:
                        pts.extend([(b+nb*(height*2*u*(1-u))+ (mid-b)*(u*u)) for u in (.75,.5,.25)])
                pts.extend([b,end])
                spline=arc.splines.new('POLY')
                spline.points.add(len(pts)-1)
                for node,point in zip(spline.points,pts):
                    node.co=(*(.001*point),1.)
                count+=1
    bpy.context.scene["Exterior textile bridges"]=count
    print("Dressed",count,"registered outer spans",flush=True)


def webbing_shader(name, tint):
    """Fine crossed yarns. Web coordinates are actual millimeters along each strip."""
    mat=paint("Knit "+name,tint,.05,.65,bevel=False)
    nodes,links=mat.node_tree.nodes,mat.node_tree.links
    coord=nodes.new("ShaderNodeTexCoord")
    coord.location=(-1510,-380)
    split=nodes.new("ShaderNodeSeparateXYZ")
    split.location=(-1310,-380)
    links.new(coord.outputs["UV"],split.inputs[0])
    courses=[]
    for i,pitch in enumerate((.34,.41)):
        repeat=nodes.new("ShaderNodeMath")
        repeat.location=(-1100,-350-i*190)
        repeat.operation='MULTIPLY'
        repeat.inputs[1].default_value=math.tau/pitch
        links.new(split.outputs[i],repeat.inputs[0])
        arc=nodes.new("ShaderNodeMath")
        arc.location=(-900,-350-i*190)
        arc.operation="SINE"
        links.new(repeat.outputs[0],arc.inputs[0])
        courses.append(arc.outputs[0])
    cross=nodes.new("ShaderNodeMath")
    cross.label="Alternating warp and weft"
    cross.location=(-675,-435)
    cross.operation="MULTIPLY"
    for i,socket in enumerate(courses):
        links.new(socket,cross.inputs[i])
    bump=next(node for node in nodes if node.type=="BUMP")
    bump.inputs["Strength"].default_value=.41
    bump.inputs["Distance"].default_value=.000042
    links.new(cross.outputs[0],bump.inputs["Height"])
    return mat


def dress_ribbons(objects):
    tabs=catalog.get("ribbonTabs",{})
    if not tabs:
        return
    owners={key for key,p in parts.items() if p["mount"]=="digit"}
    if set(tabs["bridges"])!=owners:
        raise ValueError("Check the two as-built slots on every digit scale")
    shader=webbing_shader("glove tab","731929")
    for key,row in tabs["bridges"].items():
        owner=objects[key]
        data=bpy.data.meshes.new("Ribbon • "+key)
        path=[Vector(p) for p in row["verticesMm"]]
        data.from_pydata([point*.001 for point in path],[],tabs["triangles"])
        data.update()
        strip=bpy.data.objects.new(data.name,data)
        owner.users_collection[0].objects.link(strip)
        strip.parent=owner
        strip.matrix_parent_inverse=owner.matrix_world.inverted()
        strip["Ribbon on"]=key
        strip["Gap (mm)"]=row["gapMm"]
        strip["Design note"]="Ribbon bridge through both slots. Soft tails continue onto a removable glove tab."
        selvedge=8
        centers=[sum(path[n:n+selvedge],Vector())/selvedge for n in range(0,len(path),selvedge)]
        lengths=[0.]
        for start,end in zip(centers,centers[1:]):
            lengths.append(lengths[-1]+(end-start).length)
        u=(0,.14,3.86,4,4,3.86,.14,0)
        uv=data.uv_layers.new(name="Woven mm")
        for loop in data.loops:
            section,edge=divmod(loop.vertex_index,selvedge)
            uv.data[loop.index].uv=(u[edge],lengths[section])
        for poly in data.polygons:
            poly.use_smooth=True
        data.materials.append(shader)
    print("Glove ribbons",len(owners),flush=True)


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
    colors=dict(catalog["colors"],Crimson="961017",Garnet="650d16",Scarlet="b71f1d",Gold="be9458",Champagne="dfbc86",Steel="71818e",Pewter="abb4bd",Matte="272930",Amber="cc762d")
    finishes={k:paint(k,v,.05 if k in textile else .8 if k in metal else .62,
                       .74 if k in textile else .245 if k in metal else .26,.0 if k in textile else .58,
                       .22 if k=="Ice" else 0., k not in textile) for k,v in colors.items()}
    finishes["Opal"]=paint("Opal display insert","97dcff",.04,.31,.18,1.32)
    knit={name:paint("Knit "+name,col,.09,.52,bevel=False) for name,col in
          {"Garnet":"520e16","Crimson":"851620","Steel":"60626e","Pewter":"969699","Scarlet":"9d1723"}.items()}
    stretch={name:paint("Foil stretch "+name,col,.36,.43,.21,bevel=True) for name,col in
             {"Garnet":"57111b","Crimson":"87121c","Steel":"666f7a","Pewter":"909399","Scarlet":"a6151f","Gold":"c59548"}.items()}
    base=paint("Base layer","1b2028",.0,.83,bevel=False)
    stock=paint("Reference","817d76",0.,.86,bevel=False)
    mechanics=group("01  •  Manual pivots")
    suits={"Common":group("Common"),"43":group("Mark 43"),"46":group("Mark 46")}
    display=group(DISPLAY,suits["Common"])
    sections={}
    controls=build_rig(mechanics)
    scene.view_layers[0].update()
    objects={}
    sources=catalog.get("meshFiles",["shells.glb"]) if opts.demo else ["armor.glb"]
    for source in sources:
        objects.update(load(source))
    if set(objects)!=set(parts):
        raise ValueError("Catalog and loaded assembly differ",sorted(set(objects)^set(parts))[:12])
    missing=set(parts)-set(objects)
    if missing or len(objects)!=len(parts):raise ValueError("Import mismatch "+str(sorted(missing)[:7]))
    for key,obj in objects.items():
        p=parts[key]
        section=(p["mark"],p["region"])
        if section not in sections:
            sections[section]=group(" • ".join(section),suits[p["mark"]])
        move(obj,display if p["mount"]=="display" else sections[section])
        obj["Inventory"]=key
        obj["Name"]=p["name"]
        obj["Surface"]=p["finish"]
        if p.get("filament"):obj["PETG"]=p["filament"]
        obj["Process"]="Print" if p["printable"] else "Soft good or lamp module"
        obj["Mount"]=catalog["installation"][p["mount"]]
        obj.data.name=key+"  •  "+p["name"]
        cloth=p.get("mount") in ("textile","toe-knit","rib-strap","web-end") and not p["printable"]
        if not (cloth and tailor(obj,web=True)):
            obj.data.materials.clear()
            surface=p["finish"]
            if surface=="Ice" and p["mount"]=="display":surface="Opal"
            foil=cloth and key.startswith(("C-E","C-YF","C-YR","C-KN","C-NK","C-KF","C-FX","C-O25","C-O26","C-O27"))
            textile_surface=stretch if foil else knit
            medium=textile_surface[surface] if cloth and surface in textile_surface else finishes[surface]
            fields=p.get("trimFields") or ([dict(finish=p["trimFinish"],mark="Common")] if p.get("trimFinish") else ())
            if fields:
                medium=trim_paint(medium,fields,finishes)
            obj.data.materials.append(medium)
        if p["movement"] in ("wing","visor"):
            pivot=controls["wing-"+p["side"] if p["movement"]=="wing" else "visor"]
            obj.parent=pivot
            obj.matrix_parent_inverse=pivot.matrix_world.inverted()
    bpy.context.view_layer.update()
    dress_eyelets(objects)
    dress_ribbons(objects)
    for k,lamps in (("C-R03",("C-R04","C-R08")),("C-D12-L",("C-D13-L",)),("C-D12-R",("C-D13-R",))):
        lens=objects[k]
        lens.data.materials[0]=diffuser(lens,[objects[lamp] for lamp in lamps])
    forms=load("stock.glb" if opts.demo else "forms.glb")
    mannequin=group("Fit form")
    alternate=group("Open reference")
    for k,ob in forms.items():
        garment=k in ("Neutral","Stance")
        move(ob,mannequin if garment else alternate)
        if k.startswith("Cloth_"):
            ob.data.materials.clear()
            ob.data.materials.append(objects[k[6:]].data.materials[0])
        elif not garment or not tailor(ob):
            ob.data.materials.clear()
            ob.data.materials.append(base if garment else stock)
    # Convert each calibrated glTF Y-up motion into Blender world axes. Keep
    # the mechanisms editable in neutral in the native file. These transforms
    # are only applied for stills and reset between camera changes.
    stance=catalog.get("presentation",{})
    swap=Matrix.Rotation(math.radians(90),4,"X")
    transforms={k:swap@Matrix(m)@swap.inverted() for k,m in stance.get("matrices",{}).items()}
    binding={k:(transforms[group],objects[k].matrix_basis.copy(),objects[k].data)
             for k,group in stance.get("groups",{}).items()}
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
    # A high rectangular key, two vertical cards and a low floor bounce.
    place_light(studio,"Window",(-2.4,-1.8,3.25),294,2.54,"fff4df",focus=(0,0,1.45),width=2.24)
    place_light(studio,"Top return",(-.72,-.68,3.57),118,2.62,"eff7ff",focus=(0,0,1.39),width=.65)
    place_light(studio,"Cold rim",(1.23,.58,1.72),83,.28,"b5d5ff",width=2.84)
    place_light(studio,"Warm rim",(-1.4,1.18,1.68),93,.48,"ffdfb7",width=2.54)
    place_light(studio,"Silver card",(1.34,-2.32,1.20),75,1.39,"c8dfff",width=2.45)
    place_light(studio,"Dorsal strip",(0,2.28,2.71),101,2.91,"ffebdd",focus=(0,0,1.41),width=1.05)
    place_light(studio,"Kicker",(1.5,-1.5,.37),42,.48,"dbebfb",focus=(0,0,.33),width=.83)
    place_light(studio,"Sole return",(-1.24,-1.05,.39),29,.68,"eee5dd",focus=(0,0,.4),width=1.42)
    place_light(studio,"Low card",(-.28,-2.64,.45),24,2.22,"d0e4ff",focus=(0,0,.78),width=.54)
    place_light(studio,"Narrow card",(2.3,-.78,1.9),22,.175,"f9f3e9",focus=(0.,0.,1.32),width=2.18)
    place_light(studio,"Box return",(.17,-2.55,1.71),16,1.14,"eef5ff",focus=(0,0,1.42),width=.46)
    bpy.ops.mesh.primitive_plane_add(size=30,location=(0,0,-.0243))
    ground=bpy.context.object
    ground.name="Contact shadows"
    move(ground,studio)
    ground.is_shadow_catcher=True
    ground.data.materials.append(paint("Floor","676c73",.06,.6,bevel=False))
    camera_data=bpy.data.cameras.new("Assembly camera")
    camera=bpy.data.objects.new("Assembly camera",camera_data)
    studio.objects.link(camera)
    camera_data.type="ORTHO"
    camera_data.ortho_scale=2.07
    scene.camera=camera
    projections={}
    def choose(mark,view,use_stance=False):
        scene["Trim Mark"]=float(mark)
        if "Stance" in forms:
            forms["Stance"].hide_render=forms["Stance"].hide_viewport=not use_stance
        forms["Neutral"].hide_render=forms["Neutral"].hide_viewport=use_stance
        for k,(motion,rest,mesh) in binding.items():
            ob=objects[k]
            if "Cloth_"+k in forms:
                ob.data=forms["Cloth_"+k].data if use_stance else mesh
            else:
                ob.matrix_basis=motion@rest if use_stance else rest
        for number in ("43","46"):
            suits[number].hide_render=suits[number].hide_viewport=(mark!=number)
        alternate.hide_render=alternate.hide_viewport=True
        display.hide_render=display.hide_viewport=view in ("Entry","Lift")
        full.hide_render=full.hide_viewport=(view!="Entry")
        closed.hide_render=closed.hide_viewport=(view=="Entry")
        for key,obj in controls.items():
            index=0 if key=="visor" else 2
            obj.rotation_euler[index]=(math.radians(obj["Open angle in degrees"]) if (
                (view=="Entry" and key.startswith("wing")) or (view=="Lift" and key=="visor")) else 0.)
        angle={"Front":0,"Back":180,"Entry":141,"Lift":-24,"Side":90,"Studio":-21.,"ChestDetail":-18,
               "Portrait":-18,"Helmet":-33,"Profile":75,"BackDetail":141,"Reverse":153,"Rear":160}
        # Close-ups use the catalog object's actual pivot in this build.
        # Keep them on the neutral fixture so a browser ray can select the
        # same shell through the Cycles photograph at any zoom setting.
        detail={
            # part, yaw, camera depth, frame height, elevation, ratio, z trim
            "Reactor": ("C-R03",-11.,.83,.225,.036,1.26,0.),
            "Yoke": ("C-S01-L",40.,1.28,.43,.15,1.12,-.044),
            "Hinge": ("C-G44-L",147.,1.14,.408,.09,1.03,-.004),
            "Cuff": ("C-F05-L",75.,1.12,.455,.1,.98,-.014),
            "Glove": ("C-D01-L",79.,1.04,.324,.096,.94,-.051),
            "Waist": ("C-P01",-8.,1.62,.63,.075,1.19,.046),
            "Knee": ("C-K01-L",19.,1.15,.448,.082,1.04,-.035),
            "Boot": ("C-O03-L",58.,1.23,.372,.31,1.25,.027),
        }
        # Vertical sensor fit gives a physical field height in meters for every crop.
        dist,height,target_z,elevation,rw={
            "Studio":(3.52,2.068,.928,-.091,.61),
            "Portrait":(2.58,.958,1.480,-.031,1.02),
            "ChestDetail":(1.8,.76,1.29,.12,.98),
            "Helmet":(1.95,.444,1.706,-.006,1.15),
            "BackDetail":(2.27,.88,1.49,.058,.92),
            "Rear":(4.88,2.065,.922,.01,.63)
        }.get(view,(6.8,2.08,.911,.014,.54))
        target=Vector((0,0,target_z))
        if view in detail:
            key,yaw,dist,height,elevation,rw,trim=detail[view]
            angle[view]=yaw
            ob=objects[key]
            target=ob.matrix_world @ (sum((Vector(c) for c in ob.bound_box),Vector())/8)
            target.z+=trim
        a=math.radians(angle[view])
        camera_data.type="PERSP" if view in detail or view in ("Studio","Portrait","ChestDetail","Helmet","BackDetail","Rear") else "ORTHO"
        camera_data.sensor_fit="VERTICAL"
        camera_data.sensor_height=36
        camera_data.lens=math.hypot(1,elevation)*dist*36/height
        camera_data.ortho_scale=height
        camera.location=target+Vector((dist*math.sin(a),-dist*math.cos(a),elevation*dist))
        camera.rotation_euler=(target-camera.location).to_track_quat("-Z","Y").to_euler()
        h=round(1.875*opts.resolution) if opts.resolution else (890 if opts.draft else 2304)
        if view in detail and opts.resolution:
            h=round(1.4*opts.resolution)
        scene.render.resolution_y=h
        scene.render.resolution_x=round(h*rw)
        projections[view]=dict(yaw=angle[view],height=height,center=target.z,x=target.x,forward=-target.y,depth=dist,tilt=elevation,
                              ratio=scene.render.resolution_x/h, stance=use_stance, perspective=camera_data.type=="PERSP")
        ground.hide_render=ground.hide_viewport=view not in ("Studio","Rear","Back","Front","Side")
        bpy.context.view_layer.update()
    choose("46","Studio")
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
        "The open reference excludes the shorts flare. Hide the Fit form before viewing it. The pose and mechanical stops are studies. Fit on card before printing. "
        "This file uses no external scripts or linked assets.\n")
    for collection in list(bpy.data.collections):
        if not collection.all_objects and collection!=alternate:
            bpy.data.collections.remove(collection)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    scene.render.filepath="//Study"
    scene.render.use_persistent_data=False
    if not opts.no_archive:
        bpy.ops.wm.save_as_mainfile(filepath=str(scene_path),compress=True)
    print("Prepared" if opts.no_archive else "Saved",len(parts),"items",scene_path.name,scene.cycles.device,flush=True)
    if not opts.only_save:
        scene.render.use_persistent_data=True
        for view in ([] if opts.stage_only else opts.renders):
            for mark in opts.marks:
                choose(mark,view,bool(stance) and view in {"Studio","Portrait","Helmet","Rear"})
                scene.render.filepath=str(out/(view+"-"+mark+".webp"))
                bpy.ops.render.render(write_still=True)
        if opts.stage or opts.stage_only:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from film_stage import render_bay
            choose("46","Studio",True)
            render_bay(scene,objects,projections,choose,opts,out,ROOT)
        if not opts.stage_only:
            (out/"Cameras.json").write_text(json.dumps({v:projections[v] for v in opts.renders},indent=2)+"\n",encoding="utf8")


if opts.check:
    check()
else:
    create_scene()
