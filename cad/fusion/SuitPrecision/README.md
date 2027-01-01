# Suit Precision export checks

`cad/fusion/check_source_parts.py` validates the eight local editable Fusion hardware exports without loading Fusion or calling an Autodesk service. It uses the engineering Python environment and reads only the matching `.f3d`, `.step`, `.stl`, and canonical STL files.

Run it from the repository root:

```powershell
build/engineering/venv/Scripts/python.exe cad/fusion/check_source_parts.py
```

The command prints one result per export and exits nonzero if any check fails. To save a machine-readable copy, add `--json-out build/engineering/fusion-source-parts.json`.

## Source correspondence

| Fusion export | Canonical local mesh |
| --- | --- |
| `C1-D12` | `cad/hand/parts/palm-disc.stl` |
| `C1-G31-32` | `cad/hand/parts/pin.stl` |
| `C1-G53` | `cad/hand/parts/peel-50.stl` |
| `C1-G54-P17` | `cad/hand/parts/peel-25.stl` |
| `C1-H33` | `cad/hand/gauges/brow-pin.stl` |
| `C1-journal-test` | `cad/hand/gauges/three-bores.stl` and `cad/hand/parts/pin-gauge.stl` |
| `C1-P16` | `cad/hand/parts/peel-12.stl` |
| `C1-R03` | `cad/hand/parts/disc.stl` |

## Checks and scope

- Each Fusion STL must load as one nonempty, watertight, winding-consistent positive-volume mesh.
- The sorted three-axis extents must match at most 0.05 mm per axis. Sorting makes the bounds check insensitive to rigid export rotation. STL volume must be within 0.25% of at least one declared canonical source.
- Each STEP export must have a valid ISO-10303-21 envelope, AP214 schema, advanced B-rep representation, exactly one named manifold solid, and an expected part code. The paired STL is the numeric geometry compared to the canonical source; the checker does not import or independently evaluate STEP B-rep geometry.
- Each Fusion archive must have a readable ZIP directory, the active Fusion asset layout, design/browser/ACT streams, preview, and B-rep payload records. Stored entries are read and CRC checked. Fusion uses ZIP method 93 for compressed payloads; Python's standard `zipfile` module cannot decode or CRC-check those payload bytes, so the checker reports this limitation rather than claiming full archive-content verification.

The checks compare export representation and dimensions. They do not prove editability in the Fusion UI, timeline quality, fit on a physical part, or printer performance.
