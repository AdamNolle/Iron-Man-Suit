"""Model a lit assembly bay behind the fitting cameras, in metres.

This file builds only scenery. It has no imports from the fitting or parts pipeline.
Blender --background --factory-startup --python tools/render_bay.py
"""
import argparse
import bpy
import math
from mathutils import Vector
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument("--width",type=int,default=2720)
p.add_argument("--samples",type=int,default=64)
p.add_argument("--draft",action="store_true")
p.add_argument("--name",default="bay")
opt=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.samples=opt.samples
scene.cycles.use_denoising=True
scene.cycles.use_adaptive_sampling=True
scene.cycles.adaptive_threshold=.024
scene.cycles.max_bounces=5
scene.cycles.diffuse_bounces=2
scene.cycles.glossy_bounces=3
scene.cycles.sample_clamp_indirect=6.
try:
    prefs=bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type="OPTIX"
    prefs.refresh_devices()
    if any(d.type=="OPTIX" for d in prefs.devices):
        for d in prefs.devices:d.use=d.type=="OPTIX"
        scene.cycles.device="GPU"
except Exception:
    scene.cycles.device="CPU"
scene.render.resolution_percentage=100
scene.render.resolution_x=opt.width
scene.render.resolution_y=round(opt.width/2.22)
scene.render.image_settings.file_format="WEBP"
scene.render.image_settings.quality=94
scene.render.film_transparent=False
scene.view_settings.view_transform="AgX"
scene.view_settings.look="AgX - Medium High Contrast"
scene.view_settings.exposure=-.67
world=bpy.data.worlds.new("Steel ambient")
scene.world=world
world.color=(.021,.028,.038)
rng=random.Random(2470)

def finish(name,rgb,metal=.74,rough=.36,lit=0.,grain=False):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    links=mat.node_tree.links
    br=nodes.get("Principled BSDF")
    def set_color(key,c):br.inputs[key].default_value=(*c,1)
    set_color("Base Color",rgb)
    br.inputs["Metallic"].default_value=metal
    br.inputs["Roughness"].default_value=rough
    if lit:
        set_color("Emission Color",rgb)
        br.inputs["Emission Strength"].default_value=lit
    if grain:
        pos=nodes.new("ShaderNodeTexCoord")
        texture=nodes.new("ShaderNodeTexNoise")
        texture.inputs["Scale"].default_value=63.
        texture.inputs["Detail"].default_value=4.
        texture.inputs["Roughness"].default_value=.76
        links.new(pos.outputs["Object"],texture.inputs["Vector"])
        ramp=nodes.new("ShaderNodeMapRange")
        ramp.inputs["To Min"].default_value=rough-.095
        ramp.inputs["To Max"].default_value=rough+.065
        links.new(texture.outputs["Fac"],ramp.inputs["Value"])
        links.new(ramp.outputs["Result"],br.inputs["Roughness"])
        bump=nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value=.052
        bump.inputs["Distance"].default_value=.0006
        links.new(texture.outputs["Fac"],bump.inputs["Height"])
        links.new(bump.outputs[0],br.inputs["Normal"])
    return mat

iron=finish("Gunmetal",(.063,.074,.081),rough=.36)
black=finish("Black ceramic",(.013,.017,.021),.31,.43)
inset=finish("Acoustic rubber",(.004,.006,.008),.11,.61)
satin=finish("Brushed alloy",(.148,.17,.188),.9,.35)
frame=finish("Frame",(.038,.046,.052),.78,.225)
bronze=finish("Aged champagne",(.4,.218,.096),.87,.33)
floor=finish("Oiled steel",(.046,.056,.064),.68,.27,grain=True)
service=finish("Service deck",(.064,.077,.088),.72,.37,grain=True)
steel=finish("Machined edge",(.246,.257,.287),.94,.19)
stencil=finish("Markings",(.48,.39,.247),.34,.35)
white=finish("Fluorescent",(.83,.928,1.),.31,.29,4.)
pale=finish("Skylight",(.70,.859,1.),.26,.21,1.92)
amber=finish("Feed", (1.,.344,.09),.25,.23,3.3)
standby=finish("Standby",(1.,.059,.013),.25,.24,2.26)

def obj(mesh,name,mat,pos,b=.0):
    ob=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(ob)
    ob.location=pos
    mesh.materials.append(mat)
    if b:
        bevel=ob.modifiers.new("Soft edge","BEVEL")
        bevel.width=b
        bevel.segments=3 if b>.005 else 2
        bevel.harden_normals=True
        bevel.limit_method="ANGLE"
        ob.modifiers.new("Plate normals","WEIGHTED_NORMAL")
    return ob

def box(name,x,y,z,w,d,h,mat,b=.002,tilt=0,yaw=0):
    v=[(w*a*.5,d*c*.5,h*e*.5) for e in (-1,1) for a,c in ((-1,-1),(1,-1),(1,1),(-1,1))]
    faces=[(3,2,1,0),(4,5,6,7)]+[(k,(k+1)%4,(k+1)%4+4,k+4) for k in range(4)]
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(v,[],faces)
    ob=obj(mesh,name,mat,(x,y,z),b)
    ob.rotation_euler[1]=math.radians(tilt)
    ob.rotation_euler[2]=math.radians(yaw)
    return ob

def arc(name,r1,r2,z,h,mat,a0=0,a1=360,b=.001,segments=300):
    sides=max(3,round((a1-a0)*segments/360))
    pts=[];faces=[]
    loop=a1-a0>=359.9999
    for n in range(sides+int(not loop)):
        a=math.radians(a0+(a1-a0)*n/sides)
        pts.extend((r*math.cos(a),r*math.sin(a),dz) for r,dz in ((r1,0),(r2,0),(r2,h),(r1,h)))
    for k in range(sides):
        a=4*k
        c=4*((k+1)%sides) if loop else 4*(k+1)
        for i in range(4):
            j=(i+1)%4
            faces.append((a+i,c+i,c+j,a+j))
    if not loop:
        faces.extend([(0,1,2,3),tuple(4*sides+i for i in (3,2,1,0))])
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(pts,[],faces)
    return obj(mesh,name,mat,(0,0,z),b)

def area(name,xyz,aim,power,tint,w,h):
    lamp=bpy.data.lights.new(name,"AREA")
    lamp.energy=power
    lamp.color=tint
    lamp.shape="RECTANGLE"
    lamp.size=w;lamp.size_y=h
    ob=bpy.data.objects.new(name,lamp)
    scene.collection.objects.link(ob);ob.location=xyz
    ob.rotation_euler=(Vector(aim)-Vector(xyz)).to_track_quat("-Z","Y").to_euler()
    return ob
cool=(.69,.81,1.)
gold=(1.,.57,.29)
neutral=(.99,.945,.845)
# Floor plates, drain and removable sections of the shallow platform.
box("Ground",0,0,-.125,14,16,.1,inset)
for i in range(-4,5):
    for j in range(-2,5):
        box("Deck",i*1.5,j*1.5,-.072,1.497,1.496,.074,floor,.0015)
box("Bed",0.,0.,-.015,.32,.32,.027,service,.002)
arc("Rotor",.11,.717,-.046,.046,service)
for i in range(12):
    a=i*30.-15.
    arc("Plate",.72,.807,-.036,.034,frame,a+.12,a+29.88,b=.0013)
    arc("Lip",.810,.823,-.03,.027,steel,a+.17,a+29.83)
    arc("Trim",.838,.867,-.034,.024,iron,a+.24,a+29.76)
    arc("Drain",.874,.989,-.034,.009,black,a+.12,a+29.88)
    for j in range(5):
        u=a+2.6+j*6.
        arc("Drain slot",.883,.971,-.024,.0005,inset,u-1.22,u+1.22,b=0)
    if i in [0,1,5,6,7,9,11]:
        arc("Back edge",.826,.832,-.031,.019,amber if i in [0,6] else white,a+7,a+23,b=0)
    else:
        arc("Back edge",.826,.832,-.031,.018,bronze,a+.5,a+29.5,b=0)
    for s in [-1,1]:
        d=math.radians(a+15+s*12)
        box("Peg",.754*math.cos(d),.754*math.sin(d),-.0019,.008,.008,.001,inset,0,yaw=a)
arc("Brass line",.699,.703,-.002,.0023,bronze,b=0)
for i in range(36):
    a=i*10
    arc("Relief",1.,1.029,-.035,.004,steel,a+.13,a+9.87)
    if i%3==0:
        arc("Datum",1.072,1.156,-.035,.0006,stencil,a-.59,a+.59,b=0)
for s in (-1,1):
    for x in (1.4,2.6,3.95):
        box("Service slot",x*s,1.1,-.035,.072,7.,.003,black,0)
        for y in (0.,2.23,4.38):
            box("Guide lamp",x*s,y,-.032,.009,1.74,.002,pale,0)
# A broad grey illuminated volume is visible through the center screen.
box("End wall",0,6.85,1.90,13,.32,4.94,iron)
box("Recess",0,6.55,1.98,4.38,.15,3.89,black,.02)
for i in range(-9,10):
    box("Fins",i*.209,6.28,2.,.202,.15,3.95,iron,.012)
for i in range(14):
    z=.12+i*.279
    box("Screen",0,6.153,z,3.96,.036,.006,iron,.001)
area("Cove",(0,4.25,1.47),(0,6.59,1.37),325,cool,3.05,3.20)
for s in (-1,1):
    box("Flank",s*4.3,4.7,1.8,4.7,.36,4.8,black,.02)
    box("Throat",s*2.26,4.33,1.94,.393,.25,4.24,iron,.033)
    box("Insulator",s*2.139,4.164,1.94,.144,.19,4.21,inset,.018)
    box("Glass",s*2.088,4.051,1.803,.019,.021,3.466,pale,.002)
    box("Knife",s*2.299,4.116,1.92,.093,.26,4.1,satin,.006)
    # Slanted spine. The two lit seams come in and out of view under the guard.
    for i,(x,mat) in enumerate(((1.54,iron),(1.637,steel),(1.72,frame),(1.88,iron))):
        box("Fly brace",s*x,2.818,1.7,.077,.38,4.11,mat,.008,tilt=-s*12.4)
    for j,(z,h) in enumerate(((.442,.60),(1.56,1.416),(2.652,.501))):
        xp=1.607-(z-1.7)*.22
        box("Diffuser",s*xp,2.610,z,.029,.034,h,white if j==1 else pale,.004,tilt=-s*12.4)
        for b in (-1,1):
            box("End stops",s*(xp-b*(h/2+.018)*.214),2.597,z+b*(h/2+.018)*.977,.182,.076,.028,frame,.003,tilt=-s*12.4)
    box("Beam",s*1.361,2.493,.161,.543,.5,.272,frame,.02)
    box("Cap",s*1.361,2.493,.312,.617,.56,.039,satin,.006)
    for j in range(6):
        box("Slots",s*1.357,2.238,.088+j*.027,.481,.009,.014,inset,.002)
    # Deep side walls with recessed service equipment.
    for i in range(4):
        x=2.31+.768*i
        box("Shroud",s*x,3.133,1.666,.742,.42,3.5,frame,.024)
        box("Glass screen",s*x,2.877,1.595,.679,.086,1.865,inset,.011)
        box("Header",s*x,2.77,2.613,.588,.243,.072,steel,.009)
        for j in range(14):
            z=.71+j*.128
            box("Louver",s*x,2.745,z,.604,.164,.104,iron if j%4 else black,.006)
            if rng.random()<.29:
                for k in range(rng.randint(2,5)):
                    box("Power",s*(x-.22+k*.041),2.651,z+.005,.022,.014,.009,amber if rng.random()<.68 else standby,.002)
        for side in (-1.,1.):
            box("Guide",s*(x+.34*side),2.722,1.605,.023,.183,2.11,satin,.002)
        box("Drawer",s*x,2.778,.365,.72,.519,.521,iron,.038)
        box("Insert",s*x,2.505,.428,.638,.037,.298,black,.006)
        for j in range(3):
            box("Draw pull",s*x,2.46,.31+j*.092,.18,.066,.034,frame,.005)
        box("Warm reveal",s*x,2.56,.062,.64,.012,.014,amber,.003)
    # Environment visible in plate reflections.
    box("Window",s*4.9,.4,1.723,.04,7.8,3.8,black,.01)
    for i in range(10):
        box("Window fins",s*4.86,-3.48+i*.80,1.95,.35,.15,4.3,iron,.009)
    for i in range(5):
        box("Clerestory",s*4.80,-2.9+i*1.69,2.44,.063,1.52,.694,pale,.008)
    area("Floor ribbon",(2.48*s,2.,1.67),(.48*s,-.31,.02),57,cool,.114,2.12)
    area("Warm side fill",(3.22*s,.88,.94),(2.921*s,2.65,.61),24,gold,1.23,.38)
    area("Wash",(1.07*s,1.89,1.99),(2.62*s,3.24,1.08),117,cool,.8,2.24)
    area("Warm low bounce",(2.669*s,2.471,.1),(2.46*s,1.,0),5,gold,1.73,.045)
    box("Pedestal",s*1.06,4.53,.078,2.047,.67,.24,iron,.017)
    box("Level",s*1.,4.11,.194,1.84,.012,.013,pale,.003)
    for z in [.341,.402]:
        box("Rear rail",s*1.357,4.779,z,1.304,.07,.05,steel,.006)
box("Lintel",0.,3.785,3.245,8,.63,.31,iron,.03)
box("Upper glass",0.,3.434,3.276,6.9,.022,.023,white,.003)
for k in range(7):
    box("Ceiling",0.,3.371-k*.785,3.684,8,.746,.074,black,.01)
    box("Bar",0.,3.371-k*.785,3.626,2.33,.124,.023,white,.003)
area("Key",(-1.812,-1.93,3.25),(-.15,0,0),144,neutral,1.83,1.16)
area("Rim",(.728,1.87,3.3),(.042,0,.4),128,cool,1.51,.64)
area("Angle",(.91,-1.172,2.38),(.31,.12,.15),49,cool,.64,1.73)
# Frame the room around the same vertical field as the studio camera.
cam=bpy.data.cameras.new("Bay lens")
view=bpy.data.objects.new("Bay survey",cam)
scene.collection.objects.link(view);scene.camera=view
cam.sensor_fit="VERTICAL";cam.sensor_height=36.
cam.lens=36*4.75/(2.066*1.34)
view.location=(0,-4.75,.796)
target=Vector((0,0,.932))
view.rotation_euler=(target-view.location).to_track_quat("-Z","Y").to_euler()
cam.dof.use_dof=True
cam.dof.focus_distance=(target-view.location).length
cam.dof.aperture_fstop=.70
cam.dof.aperture_blades=9
folder=(ROOT/"build"/"studio" if opt.draft else ROOT/"dashboard"/"assets")
folder.mkdir(parents=True,exist_ok=True)
scene.render.filepath=str(folder/(opt.name+".webp"))
if not opt.draft:
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"build"/"studio"/"Bay.blend"),compress=True)
bpy.ops.render.render(write_still=True)
