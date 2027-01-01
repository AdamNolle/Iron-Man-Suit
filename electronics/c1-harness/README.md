# C1 stock harness schematic

Open [c1-harness.kicad_pro](c1-harness.kicad_pro) in KiCad 10. The editable drawing follows the three independent Light My Bricks 2.0 branches fitted on the chest bib, left sleeve and right sleeve.

- [Printable A4 schematic](exports/C1-Harness-Schematic.pdf) shows the assembly IDs, each factory cable, and the three unused far emitter sockets.
- [Factory-cable links](exports/C1-Harness-Links.csv) lists the physical connector ends, stock SKUs and nominal cable lengths.
- [Verification record](exports/C1-Harness-Verification.txt) records KiCad ERC, schematic connectivity and the fitted route comparison.

Each KiCad net represents one complete stock cable between factory connectors. The stock symbol terminals identify connector roles. Use the [tool-free assembly guide](../TOOL-FREE.md) for actual seating, retention and fit. The local `private/Workshop/Harness.pdf` identifies the fitted route and provides a physical test record.

Run the verification from the repository root. Give the full executable path if `kicad-cli` is outside your command path.

```powershell
python electronics/c1-harness/verify.py --routing private/Workshop/Harness.json
```

The verifier reads the editable sheet and the catalog. The optional fitted route input confirms endpoint IDs and cable lengths after placement changes. ERC validates the abstract graph. Flex, run time, USB cutoff access and connector retention need physical checks. The [A0 wired alternate](../lighting/BUILD.md) is a separate archived design.
