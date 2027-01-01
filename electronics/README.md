# Shared chest and palm lights

## Active C1 build

Use the [tool-free lighting guide](TOOL-FREE.md) and its [parts data](tool-free.json). C1 uses three independent Light My Bricks 2.0 branches with commercial USB power banks and plug-in white lights. The rigid torso carries a passive lens and trim. The three powered branches stay on the undersuit and arm sleeves.

The [active C1 KiCad project](c1-harness/c1-harness.kicad_pro), [printable schematic](c1-harness/exports/C1-Harness-Schematic.pdf) and [connection list](c1-harness/exports/C1-Harness-Links.csv) follow the three factory plug-in harnesses. [Project verification](c1-harness/README.md) checks the catalog, KiCad graph and fitted route IDs.

## Archived A0 KiCad alternate

The following circuit, case, firmware and wired harness are retained as a prototype alternate. The generic 8.50 mm Pico sockets combined with standard 2.54 mm male-header shoulders place the USB center at approximately Z=23.9 mm in the case frame. The opening ends at Z=22.3 mm. Before ordering that alternate, prove the actual low-profile socket and USB overmold together or revise the case opening. The modeled direct-header fit is only a reference for the lower datum.

The same lighting assembly fits the Mark 43 and Mark 46 armor. One controller drives the chest ring and two independently wired palm lights. Each armor version can use its own diffuser and housing. The always-accessible master switch cuts light power at the battery harness. The momentary switch cycles the display modes locally.

This is Rev A0, an unbuilt bench prototype. KiCad 10.0.9 passed electrical rules, PCB design rules, connectivity and schematic-to-PCB parity. The board still needs fabrication, electrical bring-up, an enclosure fit check and a supervised wear test.

| File | Use |
| --- | --- |
| [Build and test guide](lighting/BUILD.md) | Order parts, assemble the board and harnesses, then check the system on the bench |
| [Printable wiring diagram](lighting/exports/shared-lighting-wiring.pdf) | Connect battery power, the three lights and the mode button |
| [Harness cut and bench worksheet](lighting/Harness-template.pdf) | Print a blank copy for each suit, then record measured routes, final cuts and electrical checks |
| [Pin map and first-article record](lighting/exports/shared-lighting-bench-record.pdf) | Check cavity numbering and record the prototype's sign-off |
| [Integration and bench acceptance](lighting/INTEGRATION.md) | Check enclosure, pouch, connectors, cutoff access and loaded electrical margin |
| [Parts list](lighting/bom.csv) | Quantities for one complete lighting subsystem |
| [KiCad project](lighting/lighting.kicad_pro) | Open and edit the board and schematic together in KiCad 10 |
| [Schematic PDF](lighting/exports/shared-lighting-schematic.pdf) | Print or inspect circuit and connector details |
| [Top assembly PDF](lighting/exports/shared-lighting-assembly.pdf) | Place and orient parts before soldering |
| [Fabrication ZIP](lighting/exports/shared-lighting-fabrication-A0.zip) | Order a bare prototype with plated and nonplated drills |
| [Verification report](lighting/exports/shared-lighting-verification.txt) | Review the KiCad checks |
| [Firmware](../firmware/lighting/README.md) | Install MicroPython, load the application and run the bench test |

The assembly uses the original Raspberry Pi Pico and a socketed SN74AHCT125N. The power belt carries the removable bank, fuse, switches and controller. On B4, the Adafruit RGB 16-pixel chest pod stays on an undersuit bib, behind the passive rigid lens and trim. Each palm uses a seven-pixel RGB Jewel with shoulder and cuff plugs. Three labeled manual waist plugs let the power belt come away while the lamps stay on the undersuit. The rigid torso and its releases carry zero lighting wiring. Helmet lights, faceplate release and Jarvis have their own instructions in the main build documentation.

Use the [worksheet generator](lighting/harness.py) from the repository root. The first command rebuilds the blank worksheet. The second reads the local Workshop CAD anchors and creates the fitted planning copy at the ignored `private/Workshop/Harness.pdf`. String-measure the actual routes before cutting.

```powershell
uv run --script electronics/lighting/harness.py
uv run --script electronics/lighting/harness.py --manifest private/Workshop/manifest.json
```

During an enclosure iteration, `--anchors` accepts local manifest-format centered bounds for the two modeled repeater centers under IDs `C-X03-L` and `C-X03-R` when those anchors are pending in the Workshop export. The fitted print remains a planning sheet with blank final-cut fields.
