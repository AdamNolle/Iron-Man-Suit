"""Fusion desktop smoke script; run from Scripts and Add-Ins."""

import ctypes
from datetime import datetime, timezone
import json
from pathlib import Path
import traceback

import adsk.core
import adsk.fusion


def run(context):
    app = adsk.core.Application.get()
    document = None
    try:
        root = Path(__file__).resolve().parents[3]
        report_dir = root / 'build' / 'workbench'
        report_dir.mkdir(parents=True, exist_ok=True)
        document = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        component = design.rootComponent
        units = design.unitsManager
        internal = units.internalUnits
        length, width, height = (units.convert(number, 'mm', internal) for number in (60, 26, 6))

        sketch = component.sketches.add(component.xYConstructionPlane)
        point = adsk.core.Point3D.create
        sketch.sketchCurves.sketchLines.addTwoPointRectangle(point(0, 0, 0), point(length, width, 0))
        distance = adsk.core.ValueInput.createByReal(height)
        extrude = component.features.extrudeFeatures.addSimple(
            sketch.profiles.item(0), distance, adsk.fusion.FeatureOperations.NewBodyFeatureOperation
        )
        body = extrude.bodies.item(0)
        bounds = body.boundingBox
        dimensions = [round(units.convert(getattr(bounds.maxPoint, axis) - getattr(bounds.minPoint, axis), internal, 'mm'), 4)
                      for axis in 'xyz']
        if dimensions != [60, 26, 6]:
            raise RuntimeError(f'Unexpected dimensions {dimensions}')

        export = design.exportManager
        stl = report_dir / 'fusion-coupon.stl'
        options = export.createSTLExportOptions(body, str(stl))
        if not export.execute(options) or stl.stat().st_size <= 84:
            raise RuntimeError('Fusion STL export failed')
        executable = ctypes.create_unicode_buffer(32768)
        ctypes.windll.kernel32.GetModuleFileNameW(None, executable, len(executable))
        evidence = {
            'dimensions': dimensions,
            'version': app.version,
            'executable': executable.value,
            'checkedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        }
        temporary = report_dir / 'fusion.tmp'
        temporary.write_text(json.dumps(evidence), encoding='utf-8')
        temporary.replace(report_dir / 'fusion.json')
        app.userInterface.messageBox('Mark 46 check passed. Modeled and exported a 60 × 26 × 6 mm solid.')
    except Exception:
        app.userInterface.messageBox(traceback.format_exc())
    finally:
        if document and document.isValid:
            document.close(False)
