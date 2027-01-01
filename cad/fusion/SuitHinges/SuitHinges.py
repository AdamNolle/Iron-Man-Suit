"""Create the reversible A1 hinge rail in Fusion using the desktop Fusion API."""
import json
import math
from pathlib import Path
import traceback

import adsk.core as core
import adsk.fusion as fusion

# Manufacturer N139-659 nominal spacing. Measure actual fittings before cutting.
DIMENSIONS = {
    "railLength": (300, "Length of each strip"),
    "railWidth": (25, "Stock, flat aluminum"),
    "railThickness": (3, "Stock thickness"),
    "endRadius": (3.5, "Dress and round both faces after cutting"),
    "boltHole": (4.5, "M4 clearance, confirm against actual hinge countersink"),
    "hingeSpan": (172, "Upper to lower hinge centers"),
    "holePitch": (34.925, "N139-659 vertical pitch"),
    "hingeOffset": (17.4625, "Axis to through-hole column"),
    "edgeSpace": (5, "Axis to inside rail edge"),
    "slotWidth": (4.8, "Thickness plus installation slack for flat webbing"),
    "slotRun": (23.2, "End center distance, giving 28 overall"),
}


def point(x, y):
    # The Fusion API stores distances internally in centimeters.
    return core.Point3D.create(x/10, y/10, 0)


def rail(design):
    root = design.rootComponent
    val = core.ValueInput.createByString
    for name,(mm,comment) in DIMENSIONS.items():
        design.userParameters.add(name, val(f"{mm} mm"), "mm", comment)
    sketch = root.sketches.add(root.xYConstructionPlane)
    sketch.name = "Rail blank · pivot holes and retention slots"
    dims = sketch.sketchDimensions
    horizontal = fusion.DimensionOrientations.HorizontalDimensionOrientation
    vertical = fusion.DimensionOrientations.VerticalDimensionOrientation
    origin = sketch.originPoint
    lines = sketch.sketchCurves.sketchLines.addTwoPointRectangle(origin,point(25,300))

    def set_dimension(p, q, direction, label, expression):
        dim = dims.addDistanceDimension(p,q,direction,point(*label))
        dim.parameter.expression = expression

    diagonal = max([l.startSketchPoint for l in lines], key=lambda p:p.geometry.x+p.geometry.y)
    set_dimension(origin,diagonal,horizontal,(13,-12),"railWidth")
    set_dimension(origin,diagonal,vertical,(-12,150),"railLength")
    x = 17.4625 - 5
    for i,(y,expression) in enumerate([
        (12,"12 mm"),(32,"32 mm"),
        (46.5375,"(railLength - hingeSpan - holePitch) / 2"),
        (81.4625,"(railLength - hingeSpan + holePitch) / 2"),
        (218.5375,"(railLength + hingeSpan - holePitch) / 2"),
        (253.4625,"(railLength + hingeSpan + holePitch) / 2"),
    ]):
        hole = sketch.sketchCurves.sketchCircles.addByCenterRadius(point(x,y),.225)
        center = hole.centerSketchPoint
        set_dimension(origin,center,horizontal,(13,y-6),"hingeOffset - edgeSpace")
        set_dimension(origin,center,vertical,(33+i*6,y/2),expression)
        dims.addDiameterDimension(hole,point(24,y+5)).parameter.expression="boltHole"

    for i,(y,expression) in enumerate([(150,"railLength / 2"),(278,"railLength - 22 mm")]):
        p = sketch.sketchPoints.add(point(12.5,y-11.6))
        set_dimension(origin,p,horizontal,(10,y-15),"railWidth / 2")
        set_dimension(origin,p,vertical,(-24-i*8,y/2),"("+expression+") - slotRun / 2")
        sketch.addCenterToCenterSlot(p,point(12.5,y+11.6),val("slotWidth"),True,
                                     val("slotRun"),val("90 deg"))
    profiles = sorted(list(sketch.profiles), key=lambda p:p.areaProperties().area, reverse=True)
    profile = profiles[0]
    if profile.profileLoops.count != 9:
        raise ValueError(f"Expected 1 perimeter + 8 cuts, saw {profile.profileLoops.count}")
    extrude=root.features.extrudeFeatures.addSimple(profile,val("railThickness"),
                                    fusion.FeatureOperations.NewBodyFeatureOperation)
    extrude.name="Cut from 3 mm aluminum"
    body=extrude.bodies.item(0)
    edges = core.ObjectCollection.create()
    for edge in body.edges:
        box=edge.boundingBox
        if (box.maxPoint.z-box.minPoint.z>.29 and
            (box.minPoint.x<.01 or box.minPoint.x>2.49) and
            (box.minPoint.y<.01 or box.minPoint.y>29.99)):
            edges.add(edge)
    if edges.count!=4:
        raise ValueError(f"Expected four end edges, saw {edges.count}")
    fillets=root.features.filletFeatures
    feature=fillets.createInput()
    feature.edgeSetInputs.addConstantRadiusEdgeSet(edges,val("endRadius"),False)
    fillets.add(feature)
    body=root.bRepBodies.item(0)
    body.name="A1 · hinge rail · aluminum · four required"
    sketch.isVisible=False
    cut = root.sketches.add(root.xYConstructionPlane)
    cut.name="A1 · cutting profile · 1 to 1"
    cut.project2([body],True)
    cut.isVisible=False
    expected = (25*300 - (4-math.pi)*3.5**2 - 6*math.pi*2.25**2
                - 2*(23.2*4.8+math.pi*2.4**2))*3
    if not body.isSolid or abs(body.volume*1000-expected) > 2:
        raise ValueError(f"Wrong volume {body.volume*1000:.4f} mm3, expected {expected:.4f}")
    return body,cut,expected


def run(context):
    app = core.Application.get()
    doc = None
    root = Path(__file__).resolve().parents[3]
    report = root / "build" / "workbench" / "fusion-rail.json"
    report.parent.mkdir(exist_ok=True,parents=True)
    dest = root / "cad" / "fusion" / "rail"
    dest.mkdir(exist_ok=True,parents=True)
    try:
        doc = app.documents.add(core.DocumentTypes.FusionDesignDocumentType)
        design = fusion.Design.cast(app.activeProduct)
        design.designType = fusion.DesignTypes.ParametricDesignType
        design.fusionUnitsManager.distanceDisplayUnits = fusion.DistanceUnits.MillimeterDistanceUnits
        body,cut,expected = rail(design)
        app.activeViewport.fit()
        export = design.exportManager
        for ext,factory in [
            ("f3d",lambda path:export.createFusionArchiveExportOptions(path)),
            ("step",lambda path:export.createSTEPExportOptions(path)),
            ("stl",lambda path:export.createSTLExportOptions(body,path)),
            ("dxf",lambda path:export.createDXFSketchExportOptions(path,cut))
        ]:
            file=dest/f"A1-rail.{ext}"
            opts=factory(str(file))
            if ext=="stl":
                opts.meshRefinement=fusion.MeshRefinementSettings.MeshRefinementHigh
                opts.sendToPrintUtility=False
            if not export.execute(opts) or file.stat().st_size<100:
                raise RuntimeError(f"Could not export {ext} file")
        result=dict(success=True,fusion=app.version,volume_mm3=body.volume*1000,
                    analytical_mm3=expected,parameters=design.userParameters.count)
    except Exception:
        result=dict(success=False,error=traceback.format_exc())
    finally:
        report.write_text(json.dumps(result,indent=2),encoding="utf8")
        if doc and doc.isValid:
            doc.close(False)
