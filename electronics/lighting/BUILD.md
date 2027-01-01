# Lighting carrier A0 build guide

Build one board and one harness set per suit. Use the [parts list](bom.csv), [schematic](exports/shared-lighting-schematic.pdf), [top assembly drawing](exports/shared-lighting-assembly.pdf) and [wiring diagram](wiring.svg) together. The instructions apply to both suit versions. All board measurements use the component side and the **wearer’s** left and right for the hand branches.

## Order the board and parts

1. Upload the [bare-board fabrication ZIP](exports/shared-lighting-fabrication-A0.zip). Select **85 × 55 mm, two copper layers, 1.6 mm FR-4, 0.035 mm copper** per side, solder mask both sides, and the shop’s standard lead-free finish. The board uses only through-hole parts. Order a small prototype lot for hand assembly.
2. Check the fabricator’s viewer before ordering. Verify the closed outline with four rounded corners, then check that both drill sets align with the copper. Confirm that the **four 3.4 mm mounting holes** in the NPTH file are nonplated, with one in each corner. Keep the plated component and via holes in the PTH file.
3. Order the original Raspberry Pi Pico RP2040 and the **AHCT** DIP buffer listed in the BOM. The carrier expects a TTL-compatible input threshold at 5 V. Buy the exact header and matching housings or pre-crimped leads. Microscopic misseating of a loose contact can cause an intermittent light even when the housing appears seated.
4. The LED branch uses a protected, unmodified Adafruit #1566 pack, one 5 V/2 A USB-A port, and a 1.5 A fast inline fuse. Leave the pack’s second output free within this assembly. Use the USB pigtail, enclosed fused pigtail and maintained switch specified in the parts list.

Open [lighting.kicad_pro](lighting.kicad_pro) with KiCad 10 to edit the hardware. Project library tables include the custom mounting hole and reference the standard KiCad libraries. After refilling zones, run the command below with Python 3.10 or later and KiCad 10 on the command path. [Export script](export.py)

```text
python electronics/lighting/export.py
```

Pass `--cli PATH` if the KiCad executable is installed outside `PATH`. The exporter stages the generated files in `build/electronics/export` by default and checks ERC, DRC and schematic parity before exporting. The [DXF](exports/shared-lighting-outline.dxf) is the outer profile in millimeters. Use the mounting coordinates below to add the holes in CAD. The [IPC-D-356 file](exports/shared-lighting-netlist.d356) is available for electrical fabrication checks.

## Solder the carrier

1. Inspect the bare board first. Check mounting holes and edges for burrs. Use eye protection when clipping leads. Work on a stable, unpowered surface with ventilation for the soldering operation.
2. Fit R1–R4 (10 kΩ), R5–R6 (22 kΩ) and D1. Its painted **cathode band** goes at the PCB **K** mark next to the board’s left side, toward the Pico USB end. Install C2–C4 (100 nF ceramics), which can face either way.
3. Install the 14-pin socket at U2 with its **notch toward the Pico**. Leave the IC out for the first power test. Fit J1–J5 with the keyed side aligned to the silkscreen and the housings seated flat against the PCB.
4. Fit the two 20-pin Pico sockets. A temporary header or the unplugged Pico can serve as a parallel alignment jig while tacking a corner of each socket. Fit the matching headers to the Pico with the long pins down. Leave the Pico out for the first power test.
5. Solder C1 last. Its positive lead goes to the PCB **+** and square pad. Its stripe-marked negative lead goes to the ground pad. TP1 and TP2 are plated meter-probe points. Use the holes directly in bench testing or remove temporary test wires before wearing.
6. Inspect both sides under magnification. Check for solder bridges, incomplete fillets, clipped lead fragments and loose fibers. Trim leads below the board to roughly 1 mm above the solder fillet. The enclosure floor must clear every point when the board is tightened down.

## Make the harnesses

The schematic and wiring diagram show electrical endpoints. Use the [cut worksheet](Harness-template.pdf) for the B4 segment layout, including the three service plugs at the waist.

Read pin numbering on the PCB from the component side. Identify the **square pad** or printed pin-1 triangle before loading the crimp housings. When looking into the mating plug, preserve cavity numbers rather than visually copying the board’s left-to-right order. Use red for +5 V, black for GND, and a third color for signal. Verify every pin end-to-end with a multimeter. Harness kits may use different colors, including the glove disconnect pigtails.

| PCB connector | Pin 1 | Pin 2 | Pin 3 | Destination |
| --- | --- | --- | --- | --- |
| J1 POWER | GND | Fused, switched +5 V | | Battery harness, JST VH |
| J2 CHEST | GND | +5 V | Data | Adafruit 1463 ring, JST XH |
| J3 L PALM | GND | +5 V | Data | Adafruit 2226 Jewel in wearer’s left hand, JST XH |
| J4 R PALM | GND | +5 V | Data | Adafruit 2226 Jewel in wearer’s right hand, JST XH |
| J5 MODE | GP6 switch input | GND | | Normally open pushbutton, JST XH |

1. **Power.** Meter the USB-A pigtail’s positive and ground conductors first, then unplug it from the pack. Fit the enclosed inline fuse close to the USB-A plug on **+5 V**. Clamp both jackets so the fuse leads carry no pull. Wire the master switch in series after the fuse and route its output to J1 pin 2. Run ground directly to J1 pin 1. Cap each unused USB conductor individually. Cover every splice and exposed terminal. Trap cable motion with strain relief on both the pouch and carrier case.
2. **Each lamp.** Route all three conductors together. In the lamp pocket, solder the data conductor through a 330 Ω resistor to the pad marked **DIN** or **IN**. Keep this resistor within about 25 mm of the LED input and insulate its leads individually. Solder +5 V and ground to the marked power pads with a 100 µF capacitor in parallel. The capacitor’s positive lead goes to +5 V and its stripe-marked lead to GND. Insulate both terminals and support the capacitor next to the module. Leave **DOUT** open with the pad covered if it could touch hardware. Use the PCB pad markings to orient the ring and Jewels.
3. **Waist service plugs.** Fit three #1663 pairs in an accessible soft service row on the front-left of the removable power belt. Label both halves `CHEST`, `L-BELT` and `R-BELT`. Put recessed contacts on the belt half and meter each cavity before mating. The chest half leads up the independent undersuit bib. The arm halves lead to their respective shoulder plugs on the undersuit. Add a soft parking loop to each side of the plugs. See the [harness worksheet](Harness-template.pdf) for cut segments and the [release and removal test](INTEGRATION.md#torso-release-and-power-belt-removal).
4. **Arm disconnects and repeaters.** Fit a labeled three-pin inline pair at each shoulder and cuff. Support the jacket at the exits and keep the latches accessible. Put one Adafruit #1260 Flora RGB NeoPixel v3 in each detachable arm extension, 30–60 mm downstream of the shoulder plug. Mount the 28 × 56 × 16.6 mm opaque capsule on the exterior upper-arm sleeve webbing, with its wire clear of the shroud edge. Keep +5 V and ground continuous past the Flora, with short supply taps and a polarized 47 µF / 10 V or higher capacitor. Put 330 Ω within 25 mm of Flora DIN and another 330 Ω at the palm Jewel DIN. Follow the marked DIN/DOUT. Firmware keeps the first slot black. [Repeater enclosure source](../../cad/repeater/inline_repeater.scad)
5. **Mode.** Connect a momentary normally open pushbutton across J5 pins 1 and 2. Label it `MODE`. Keep it easy to reach and recessed enough to avoid accidental presses. The button is a logic control. Use the separate maintained `LIGHT POWER` switch for physical cutoff. [Enclosure and cutoff fit checks](INTEGRATION.md)

Use 22 AWG (about 0.33 mm²) stranded copper for power and ground and 22–24 AWG (about 0.33–0.20 mm²) stranded copper for signals. The documented XH crimp takes 0.9–1.9 mm insulation OD. The VH power crimp takes 1.7–3.0 mm. Inspect each conductor and insulation crimp, do a gentle pull test, and verify the terminal cannot back out of the housing. Target **1,200 mm or less for each data link** with all tails included. Chest runs from the carrier to ring DIN. Each palm runs from the carrier to Flora DIN and from Flora DOUT to Jewel DIN. The PCB contributes 50.2 mm for chest, 45.0 mm for left palm and 26.5 mm for right palm on the first links. Confirm the lengths with cord and scope the downstream waveform with the real harness flexed. Switch off and unplug power before changing branches.

## Test on the bench

Use a multimeter and a regulated, current-limited 5 V supply. A scope is useful for diagnosing flicker and checking rail dips. Start with loose modules on a nonconductive surface and the USB cable out unless the step calls for it. Record all values with the case open before moving to a worn test.

1. **Cold check.** Remove the Pico and U2. With no power and no lamp cables, check continuity from J1 pin 1 to TP2 and J1 pin 2 to TP1. Verify the positive lamp ports are connected to TP1, their pin 1 grounds to TP2, and data pins isolated from each other. After C1 settles on the meter, TP1 to TP2 should read roughly the 44 kΩ divider instead of a short. Check D1 using the multimeter’s diode mode. Meter every lamp pigtail separately before mating it.
2. **First power.** Feed 5.00 V into J1 through the verified harness. Start with a 0.10 A current limit and no IC, Pico or lamp installed. Confirm 4.90–5.10 V from TP1 to TP2. A short charging pulse is normal. Sustained draw of 5 mA or above in this state needs investigation. Confirm U2 socket pin 14 is +5 V and pin 7 is ground before placing the IC.
3. **Logic check.** Switch off, unplug, and install the Pico with USB toward the left edge and U2 with its notch toward the Pico. Connect the 5 V source again with a 0.15 A limit and no lamps. Confirm 3.15–3.45 V at Pico pin 36 (3V3) and approximately 4.5–5.0 V at pin 39 (VSYS) on a 5.00 V supply. The unused buffer output at U2 pin 11 is floating by design. Switch off and unplug J1. Temporarily connect a 1 kΩ test resistor between TP1 and TP2, then power the Pico from its USB port alone. Wait about two seconds and confirm TP1 is below 0.2 V under this test load. Remove the resistor after unplugging USB.
4. **Flash and identify.** Load the current [firmware](../../firmware/lighting/README.md) before plugging in the revised palm harnesses. With power off and USB unplugged, connect the chest, then test its red, green and blue with `bench.py`. Repeat for each entire arm chain at a 0.30 A bench limit. Check that the open repeater capsule stays dark and all seven pixels after it light correctly. Switch off and unplug before changing branches. Use the wired bench procedure when both the current-limited supply and USB are temporarily connected.
5. **Combined load.** Test the complete set at a 0.65 A bench limit. Run the capped white phase of `bench.py`, measure total current and read TP1 and the local capacitor pads at all three lamps and both arm repeaters. Require **less than 0.60 A steady**, **4.75–5.25 V at TP1**, and **at least 4.5 V at each lamp and repeater**. Scope each palm segment from DIN to its local ground with the rest of the harness connected and moving. At capped white the 30 visible pixels account for about 0.34 A under a conservative model. The two extra pixels stay dark and add idle current. Sustained current-limit reading, visible flicker or distorted data needs diagnosis before closing the capsule or armor.
6. **Controls and supply.** Test the actual battery with the programming lead removed. Verify dark power-up, all display modes, blackout on hold, and that a button held while switching on does not activate lights on release. Check dark and chest-only modes for battery auto-sleep. If the pack shuts down at low draw, cycle the master switch and wake the pack if required. With a current-limited bench supply and the Pico on USB, drop the rail slightly below the firmware threshold and restore it. Oscilloscope or logic-analyzer checks should show data updates pause at low rail and resume with an all-dark frame after recovery. The nominal thresholds are about 4.69 V to enable and 4.57 V to inhibit. Component tolerance and the Pico ADC shift these values. Do not judge rail cutoff solely by the last color showing on a lamp, since a pixel can retain its latched color during a voltage dip. The master switch remains the cutoff.
7. **Stability.** Let the assembled lighting run on the actual pack for the intended wear duration in the brightest normal mode, with the full harness connected and case closed. During the test check the pack, PCB, fused pigtail, switches and lamps for unexpected heat, smells, swelling, flicker or loose connections. Stop and disconnect the pack if any appear. Record runtime, switch behavior, observed current and any voltage drops before moving to a wearer test.

| Symptom | Check |
| --- | --- |
| All lights stay dark | TP1 with the master switch on, Pico orientation, C1 and D1 polarity, the inline fuse, J5 button continuity and whether the bank slept |
| One branch stays dark | J2/J3/J4 port identity, power and ground at the lamp, resistor continuity, DIN versus DOUT and the plug’s pin order |
| Color order is wrong | Confirm genuine RGB modules and run the red, green, blue bench sequence. Record any different pixel revision before changing firmware |
| Flicker when flexing an arm | Flex the harness on the bench, then check crimp retention, local capacitor, a tight bend and the far-end data waveform |
| Reboots on startup | Measure rail dip and source current. Check shorted outputs, fused pigtail, switch and USB lead voltage drop before trying the suit |

## Mount and fit the electronics

The board outline is **85 × 55 × 1.6 mm** with a 2 mm corner radius. Mounting holes are **3.4 mm** diameter and centered at `(4, 4)`, `(81, 4)`, `(4, 51)` and `(81, 51)` from the upper left corner when looking down on the board. Leave at least **6 mm** underneath on insulating standoffs and use M3 pan-head screws with washers at most **7 mm OD**. Reserve **32 mm above** the carrier for vertical plugs and relaxed cable bends. The Pico USB exits the left edge at approximately **Y=34.6 mm**. Reserve at least **15 mm of side access**, plus enough room for the actual cable shell. Place the enclosed, vented carrier on a removable mount separate from the battery pouch.

On both suits, keep the controller, bank, switch wiring and belt halves of all three waist plugs on the removable power belt. Support the chest pod and arm risers on the undersuit and the arm extensions on soft sleeves. Keep wiring out of the rigid torso, G53/G54 releases, rear hinge sweeps and apron. Cover solder joints and circuit backs and keep them clear of skin. Leave helmet wiring local to the helmet and clear of the release path.

Bench-fit the bank’s 90.3 × 63 × 23 mm envelope with a gentle USB cable bend. Remove the bank before charging. The 44.5 mm OD × 31.7 mm ID × 6.7 mm chest ring goes in the independent B4 C-R05/C-R06 pod on a soft undersuit bib. Use the housing’s lead relief and strain-relieve on the bib. Keep the outer chest light tube and diffuser passive. Each Jewel is 23 mm diameter and 2 mm thick as published. Dry-fit the capacitors, resistors and padded pigtails before soldering. Check sightlines and diffuser retention after assembly.

Use the [unpowered dummy and helper tests](INTEGRATION.md#torso-release-and-power-belt-removal) before wearing the lights. With power off, use the cuff plugs to remove the gloves and shoulder plugs to remove the arm modules. The rigid torso must clear every connected lead and the chest pod. Switch off and unplug the three labeled waist pairs to remove the power belt for seated access. Hold powered wear if a cable, plug, pod or keeper interferes with either release or follows the shell during removal.

## Component references

- Pico physical pins, module dimensions and Schottky-OR supply guidance. [Raspberry Pi Pico datasheet](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf)
- Buffer pinout, input thresholds and decoupling. [TI SN74AHCT125 datasheet](https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf)
- Pixel current planning, signal resistors and supply wiring. [Adafruit NeoPixel best practices](https://learn.adafruit.com/adafruit-neopixel-uberguide/best-practices) · [Powering NeoPixels](https://learn.adafruit.com/adafruit-neopixel-uberguide/powering-neopixels)
- Published lamp and pack dimensions. [16-pixel chest ring](https://www.adafruit.com/product/1463) · [Seven-pixel Jewel](https://www.adafruit.com/product/2226) · [USB battery pack](https://www.adafruit.com/product/1566) · [Flora RGB v3 repeater](https://www.adafruit.com/product/1260)
