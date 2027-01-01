# C1 chest and palm optics

C1 uses one printed translucent chest disc and two smaller printed translucent palm discs. The round Mark 43 and trapezoid Mark 46 bezels share the C-C01 socket and C-R03 chest lens. Two commercial white emitters stay in the separate undersuit bib. Each glove has a removable palm sled, guard, disc and one matching emitter. Connect the three separate branches using the [C1 lighting guide](../electronics/TOOL-FREE.md).

## Replay the local fit study

```powershell
.\build\engineering\venv\Scripts\python.exe cad\suit\light_study.py --output-dir build\engineering\C1-optics
.\build\engineering\venv\Scripts\python.exe -m unittest discover -s cad\suit -p test_light_study.py
```

The script reads the fitted assembly, validates the current stock and printed part IDs, and writes `Light-and-trim.pdf` and `Light-and-trim.json` to the named local folder. The default output folder is the ignored `private/Workshop`. The PDF includes a hand-assembly order, clearance results, optical coverage maps and a physical trial record. This C1 packet covers the plug-in optics. Earlier cut-film templates are separate from the C1 installation.

The chest trial follows the source socket's –32° indexed approach and then samples its seated twist to the upright position. Each handheld stack has explicit moving and stationary parts. The palm disc seats from the back of its detached guard, then the guard and disc lower together over the stock emitter and sled. Four perimeter lands in the D10 sled support the disc independently of the emitter. The interference check uses rigid fitted meshes at nominal 0.5 mm or 0.5° stations with a 0.015 mm³ overlap threshold. Zero gap at an intended seat is recorded as contact. The lens capture check moves each disc axially in 0.05 mm steps to find its first backing and retaining contacts. Separate trial gauges probe the Belt plug exits and the anti-turn holes. Printed-surface variation, actual plug protrusion, finger access and keeper force still need physical checks.

The ray maps trace a small number of straight paths from estimated points in each frosted window to the open portions of the diffuser plane. Samples are 2 mm apart. These are geometric predictions of obstruction. Diffuser scattering, light output, brightness uniformity, glare, and heat depend on measured hardware and prints. Keep the seats and apertures free of finish buildup. Test the actual cover retention, wearer's reach, wiring, and independent torso release before powered use.
