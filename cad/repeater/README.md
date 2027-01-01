# Inline repeater pixel enclosure

Shared two-piece opaque housing for either upper arm. Model units are millimeters; origin is centered on the enclosure, X is transverse, Y follows the arm harness, and +Z faces outward toward the cover. The tray underside is Z=0.

## Envelope and cavity

- Assembled outside: **28.0 W × 56.0 L × 16.6 H mm**.
- Tray outside: 28.0 × 56.0 × 14.8 mm, with a 1.8 mm continuous floor and solid side strips with key recesses.
- Opaque lid: 1.8 mm outer roof with inward side alignment keys and two cable-compression ribs.
- Main central clear electronics chamber: **17.6 mm across X × 34.6 mm along Y × 13.0 mm clear Z**. The two cable throats and their clamp ribs sit beyond the chamber ends. The cavity corners have 2 mm radii.
- Two radiused end tunnels are 8.0 mm wide × 4.4 mm high for a three-conductor 22 AWG harness. They open into the central cavity and out through the two Y ends.

The chamber clears the selected **Adafruit #1260 Flora RGB Smart NeoPixel v3** board (12.5 mm diameter × 2.5 mm), a 330 Ω series data resistor, a compact 47 µF / 10 V capacitor, and insulated taps/splices. Place the board near the center of the floor. Pass red/black power and ground through with short insulated taps to the repeater. Route data into DIN and onward from DOUT. Keep every solder joint and bare conductor inside the opaque enclosure; insulate joins with heat-shrink or equivalent.

Each cover rib has a shallow pad seat over its cable throat. Fit soft closed-cell EPDM/silicone foam or flexible TPU pads, about 8 × 6 × 1.5 mm, at the two cable exits. The pad stands slightly proud of its 0.8 mm seat and gently retains a bundled insulated cable without crushing it. Round tunnel edges are part of the molded/printed geometry; the pads provide compliant anti-chafe strain relief.

## Lid hardware and placement

Use four **M2 × 10 mm pan-head screws** in the corner bosses. The tray has 1.65 mm blind pilots intended for M2 thread-forming screws; the 2.25 mm lid clearances and 4.25 mm × 0.3 mm head seats keep heads on the outward face. The blind pilots do not break through the 1.15 mm of material above the smooth tray floor.

Allow 2 mm beyond the lid for the screw heads. Place the closed housing in a removable textile pocket over the biceps cuff on fixed front/lateral upper-arm webbing, **30–60 mm downstream of the shoulder disconnect**. Keep it out of the hinge, disconnect release, and pinch zones. The flat uninterrupted underside sits against the pocket lining; no hard screw end or wire should face the wearer.

## Export the two separate solids

From the repository root in PowerShell:

```powershell
New-Item -ItemType Directory -Force build\repeater | Out-Null
& 'C:\Program Files\OpenSCAD\openscad.com' -o build\repeater\inline-repeater-tray.stl -D 'part="tray"' cad\repeater\inline_repeater.scad
& 'C:\Program Files\OpenSCAD\openscad.com' -o build\repeater\inline-repeater-cover.stl -D 'part="cover"' cad\repeater\inline_repeater.scad
```

Print the tray with the smooth Z=0 underside on the bed. Orient the separate cover with its outer roof against the bed; that leaves the cable ribs and alignment keys growing upward. The screw recesses are shallow 4.25 mm openings; inspect the first layers for bridging. Preview the cable passages and cover clearance before using the part. The SCAD `part="assembly"` option is for a visual assembly preview only.

The STL exports are build artifacts under ignored `build/repeater/`. They are checked for separate, watertight, single-component meshes with positive volume and matching 28 × 56 mm XY envelopes.
