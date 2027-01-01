"""Editable Fusion counterparts to C1 tool-free details. No cloud save.

Run via Scripts and Add-Ins. Each output is a fresh local design with one
solid and timeline. The separate SuitAssembly script reconstructs the wardrobe.
"""
from pathlib import Path
import json
import math
import time
import traceback

import adsk.core as core
import adsk.fusion as fusion


ROOT = Path(__file__).resolve().parents[3]
DEST = ROOT / "cad" / "fusion" / "C1"
LOG = ROOT / "build" / "workbench" / "fusion-precision.json"
NEW = fusion.FeatureOperations.NewBodyFeatureOperation
JOIN = fusion.FeatureOperations.JoinFeatureOperation
CUT = fusion.FeatureOperations.CutFeatureOperation


def val(expr):
    return core.ValueInput.createByString(str(expr))


def point(x,y,z=0):
    return core.Point3D.create(x/10.,y/10.,z/10.)


def par(d,name,mm,comment):
    d.userParameters.add(name,val(f"{mm} mm"),"mm",comment)


def plane(c,name,z=None):
    support=c.xYConstructionPlane
    if z is not None:
        info=c.constructionPlanes.createInput()
        info.setByOffset(support,val(z))
        support=c.constructionPlanes.add(info)
        support.name=name+" • offset"
        support.isLightBulbOn=False
    sketch=c.sketches.add(support)
    sketch.name=name
    return sketch


def line(s,p,q):
    return s.sketchCurves.sketchLines.addByTwoPoints(point(*p),point(*q))


def arc(s,p,through,q):
    return s.sketchCurves.sketchArcs.addByThreePoints(point(*p),point(*through),point(*q))


def rounded(s,x,y,w,h,r):
    ax,ay=w*.5-r,h*.5-r
    x0,x1=x-ax,x+ax
    y0,y1=y-ay,y+ay
    d=r/math.sqrt(2)
    line(s,(x0,y0-r),(x1,y0-r))
    arc(s,(x1,y0-r),(x1+d,y0-d),(x1+r,y0))
    line(s,(x1+r,y0),(x1+r,y1))
    arc(s,(x1+r,y1),(x1+d,y1+d),(x1,y1+r))
    line(s,(x1,y1+r),(x0,y1+r))
    arc(s,(x0,y1+r),(x0-d,y1+d),(x0-r,y1))
    line(s,(x0-r,y1),(x0-r,y0))
    arc(s,(x0-r,y0),(x0-d,y0-d),(x0,y0-r))


def slot(s,x,y,r,span,vertical=False):
    def p(u,v):
        return (x-v,y+u) if vertical else (x+u,y+v)
    k=span*.5
    line(s,p(-k,-r),p(k,-r))
    arc(s,p(k,-r),p(k+r,0),p(k,r))
    line(s,p(k,r),p(-k,r))
    arc(s,p(-k,r),p(-k-r,0),p(-k,-r))


def circle(s,x,y,d,expr):
    ring=s.sketchCurves.sketchCircles.addByCenterRadius(point(x,y),d/20)
    dim=s.sketchDimensions.addDiameterDimension(ring,point(x+4,y+d*.65))
    dim.parameter.expression=expr


def profile(s,loops=1):
    candidates=[p for p in s.profiles if p.profileLoops.count==loops]
    if not candidates:raise ValueError(s.name+" has no profile with "+str(loops)+" loops.")
    return max(candidates,key=lambda p:p.areaProperties().area)


def feature(s,op,thickness,title,loops=1,symmetric=False):
    f=s.parentComponent.features.extrudeFeatures
    p=profile(s,loops)
    if symmetric:
        opt=f.createInput(p,op)
        opt.setSymmetricExtent(val(thickness),True)
        obj=f.add(opt)
    else:
        obj=f.addSimple(p,val(thickness),op)
    obj.name=title
    s.isVisible=False
    return obj


def lens(d,code,diameter):
    par(d,"seatDiameter",diameter,"Free diameter inside the corresponding socket")
    par(d,"lensThickness",1.6,"Keep the keyed bezel and retaining surfaces bare")
    s=plane(d.rootComponent,"Window • "+code)
    circle(s,0,0,diameter,"seatDiameter")
    feature(s,NEW,"lensThickness","Translucent PETG window")


def flag(d):
    par(d,"pinLength",46.05,"Round bearing length including overlap with the handle")
    par(d,"flagGauge",4.3,"Flag thickness matches the D flat")
    c=d.rootComponent
    s=plane(c,"Six millimeter pin with D flat")
    x=math.sqrt(3**2-2.15**2)
    line(s,(-x,-2.15),(x,-2.15))
    arc(s,(x,-2.15),(0,3),(-x,-2.15))
    feature(s,NEW,"pinLength","D journal")
    s=c.sketches.add(c.xZConstructionPlane)
    s.name="Finger flag and soft keeper port"
    direction=s.modelToSketchSpace(point(0,0,1)).y/.1
    rounded(s,0,50.65*direction,9.4,11.2,2.4)
    slot(s,0,51.35*direction,1.8,.1,True)
    feature(s,JOIN,"flagGauge","Flag through both sides",loops=2,symmetric=True)


def lift(d):
    c=d.rootComponent
    s=plane(c,"Set journal • 3.5 mm with 2.7 mm clip groove")
    coords=[(0,3.6),(1.18,3.6),(1.75,4.17),(1.75,5.65),
            (1.35,5.65),(1.35,7.85),(1.75,7.85),(1.75,22.9),
            (4.65,22.9),(5,23.25),(5,25.1),(0,25.1)]
    for p,q in zip(coords,coords[1:]):line(s,p,q)
    axis=line(s,coords[-1],coords[0])
    revolver=c.features.revolveFeatures
    spec=revolver.createInput(profile(s),axis,NEW)
    spec.setAngleExtent(False,val("360 deg"))
    rev=revolver.add(spec)
    rev.name="Lift-off pin • head, clip seat and lead"
    s.isVisible=False


def gauge(d):
    par(d,"nominalPin",6,"Match G31 and G32")
    par(d,"fitStep",.2,"Diametral increment")
    par(d,"gaugeLength",9,"Bore length")
    s=plane(d.rootComponent,"Notch points to the smallest bore")
    rounded(s,0,0,49,17,3.5)
    for n in range(3):
        circle(s,-15+n*15,0,6.5+.2*n,"nominalPin + 0.5 mm + "+str(n)+" * fitStep")
    feature(s,NEW,"gaugeLength","Three test bores",loops=4)
    cut=plane(d.rootComponent,"Orientation witness")
    cut.sketchCurves.sketchLines.addTwoPointRectangle(point(-26,4),point(-17,12))
    feature(cut,CUT,"gaugeLength + 1 mm","Small-bore end")


def peel(d,w):
    par(d,"tabThickness",3.2,"Printed base")
    par(d,"fingerStep",1.6,"Raised grip above the base")
    s=plane(d.rootComponent,"Twin soft-web slots")
    rounded(s,0,0,w,32,4)
    for y in (1,9):slot(s,0,y,2.05,w-12.)
    feature(s,NEW,"tabThickness","Tab with returns",loops=3)
    rib=plane(d.rootComponent,"Slip lip","tabThickness")
    slot(rib,0,-9,3,w-12.)
    feature(rib,JOIN,"fingerStep","Index ridge")


def run(context):
    app=core.Application.get()
    LOG.parent.mkdir(exist_ok=True,parents=True)
    DEST.mkdir(exist_ok=True,parents=True)
    result=dict(success=False,version=app.version,items={})
    pieces=[("G31-32",flag),("journal-test",gauge),("H33",lift),
            ("R03",lambda d:lens(d,"R03",56.8)),("D12",lambda d:lens(d,"D12",26)),
            ("G53",lambda d:peel(d,59)),("G54-P17",lambda d:peel(d,34)),
            ("P16",lambda d:peel(d,22))]
    for name,build in pieces:
        doc=None
        record={"ok":False}
        result["items"][name]=record
        try:
            doc=app.documents.add(core.DocumentTypes.FusionDesignDocumentType)
            d=fusion.Design.cast(app.activeProduct)
            d.designType=fusion.DesignTypes.ParametricDesignType
            d.fusionUnitsManager.distanceDisplayUnits=fusion.DistanceUnits.MillimeterDistanceUnits
            build(d)
            d.computeAll()
            if d.rootComponent.bRepBodies.count!=1:raise ValueError("Expected one BRep body.")
            body=d.rootComponent.bRepBodies.item(0)
            if not body.isSolid or body.volume<=0:raise ValueError("Feature did not form a solid.")
            body.name="C1 • "+name
            app.activeViewport.fit()
            export=d.exportManager
            for ext,factory in (("f3d",export.createFusionArchiveExportOptions),
                                ("step",export.createSTEPExportOptions),
                                ("stl",lambda p:export.createSTLExportOptions(body,p))):
                file=DEST/("C1-"+name+"."+ext)
                opt=factory(str(file))
                if ext=="stl":
                    opt.meshRefinement=fusion.MeshRefinementSettings.MeshRefinementHigh
                    opt.sendToPrintUtility=False
                if not export.execute(opt) or file.stat().st_size<100:
                    raise ValueError("Export failed "+name+"."+ext)
            record.update(ok=True,volume=round(body.volume*1000.,5),
                          parameters=d.userParameters.count,features=d.rootComponent.features.count)
        except Exception:
            record["error"]=traceback.format_exc()
        finally:
            if doc and doc.isValid:doc.close(False)
            LOG.write_text(json.dumps(result,indent=2),encoding="utf-8")
    result["success"]=all(rec["ok"] for rec in result["items"].values())
    LOG.write_text(json.dumps(result,indent=2),encoding="utf-8")
