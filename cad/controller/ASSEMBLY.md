# Lighting controller enclosure

## Coordinate frame and fit envelope

- Units are millimeters. X and Y are centered on the PCB. +Y points toward the board's top edge. +Z points from the board's component side toward the outside cover.
- PCB center is at `(0, 0)`. The 85 × 55 × 1.6 mm board occupies X `-42.5…+42.5`, Y `-27.5…+27.5`, and Z `9.0…10.6` mm. The closed-cover inner roof is Z `42.6` mm, giving 32.0 mm over the board top. The main rear floor is Z `0`; the floor is 3 mm thick and there is 6 mm from its inside surface (Z=3) to the PCB underside (Z=9).
- The four board holes are modeled at `(±38.5, ±23.5)`, with 3.4 mm NPTH clearance. This assumes the 4 mm dimension is to the hole center from each board edge.
- The closed enclosure body's outer rectangle is 101 × 71 mm, rounded to 9 mm corners. The cover reaches Z `45.6`. The rigid assembly envelope is 101 × 71 × 45.6 mm. Two replaceable 25 mm webbing loops attach through four 4.5 × 28.5 mm slots, with the slots in each pair spaced 31 mm apart vertically. The textile loops are separate from the printed envelope.
- Suggested placement in a larger suit model: translate the enclosure's PCB-centered origin to the chosen controller mount; the PCB itself remains at X/Y `0,0`, lower face Z `9`. Put the wearer-side stand-off/back plane at the host placement Z. The closed outside cover is then at local Z `45.6`; rear belt bridges extend to local Z `-5`.

## Board connector alignment

The board supplier's current component-side top-left KiCad anchor coordinates are converted as `Xcentered = Xtop-left - 42.5` and `Yup = 27.5 - Ytop-left`.

| Interface | Board anchor | Centered enclosure coordinate | Case opening |
| --- | ---: | ---: | --- |
| Pico USB, left edge | center Y 34.6 mm | X exits at `-50.5`, Y `-7.1`, Z center `15.8` | 18 mm along Y × 13 mm along Z |
| J1 VH power | p1 `(11.2, 8.0)` | p1 `(-31.3, +19.5)` | Rounded +Y wall passage centered X `-29.0` |
| J2 XH | p1 `(29, 9.5)` | p1 `(-13.5, +18.0)` | Rounded +Y wall passage centered X `-11.0` |
| J3 XH | p1 `(46, 9.5)` | p1 `(+3.5, +18.0)` | Rounded +Y wall passage centered X `+6.0` |
| J4 XH | p1 `(63, 9.5)` | p1 `(+20.5, +18.0)` | Rounded +Y wall passage centered X `+23.0` |
| J5 XH mode | p1 `(75, 10.7)` | p1 `(+32.5, +16.8)` | 14 mm-wide top-loading notch in right wall |

The four +Y wall notches are 10.5–12.5 mm wide and load from above with the lid off. The notch floors start at Z=28.75 mm. The closed lid leaves a path to Z=42.6 mm. The JST housings remain inside the enclosure. Lay finished cables into the notches with the cover removed. The USB opening is recessed relative to the outer edge. Dry-fit the selected Micro-B lead with the PCB seated, including its connector overmold and required insertion depth, before building the loom. The USB port is for bench use and should remain unplugged when wearing the suit.

## Printed parts and assembly

Export the source using OpenSCAD 2021.01 or newer. `controller-base.stl` is the tray with the rear webbing slot pairs. `controller-cover-red.stl` is the screw-closed upper cover with a shallow grille recess. `controller-grill.stl` is local to its own part origin; place it at `(0,0,44.0)` in the enclosure frame to seat it in the cover recess. Print it in a contrasting metallic gray or black. Print the cover in red if the desired finish is red. The complete main shell is 101 × 71 × 45.6 mm, within the MK3S+ envelope.

1. Print the base with its broad closed floor (Z=0) on the bed. Flip the cover in the slicer so the broad outside roof face is on the bed; this leaves the short internal lip and screw bosses growing upward. Print the grille flat. Use PETG or another validated enclosure filament. A 0.2 mm layer height and at least four perimeters are a reasonable first pass. Use enough top/bottom layers to close the tray floor and cover roof. Do not bridge over the cable slots with support.
2. Deburr the ports and all four webbing slots. For each 25 mm strap, route one end through the upper slot from the rear toward the board cavity and the other end through the lower slot from the board cavity to the rear. Join the ends inside the empty tray with stitching, a bar tack, or a low-profile hook-and-loop overlap. Shape the rear segment into a removable belt loop with enough stand-off for the selected belt. Secure strap ends before installing the PCB and check the webbing is not pinched.
3. Fit four M3 heat-set inserts into the board standoffs. The 4.2 mm pocket is 4.4 mm deep. Match insert size and installation depth on a printed coupon before touching the case. Seat the board on the supports with its component side toward +Z. Attach it with four M3 × 6 mm pan-head machine screws and approximately 0.5 mm-thick washers no larger than 7 mm OD. Each screw projects about 3.9 mm below the 1.6 mm PCB and washer. Check the threads start freely and the board seats before the screw bottoms.
4. Route the Pico USB lead through the left opening, J1–J4 leads out the +Y top edge, and the J5 mode lead to the right. Leave a service loop in every cable. The right- and top-edge windows have rounded internal edges but still need a soft grommet or printed TPU edge guard if a wire can rub during movement. Keep the separate 10,000 mAh power bank in its own soft pouch as planned.
5. Place the vent plate at `(0,0,44.0)` in the cover's 1.6 mm recess. Use four M2 × 6 mm 90-degree countersunk screws with heads up to 4.0 mm OD. They seat in the grille recesses and enter the 1.7 mm plastic pilots in the cover. Check flushness and bite on a coupon and use low hand torque. The vents are passive.
6. Fit four M3 heat-set inserts in the cover bosses at `(±45.4, ±29.1)` mm. Use an insert with a matching 4.5 mm hole recommendation and a body under 6.4 mm long. Close the case with four M3 × 8 mm low-profile button-head screws through the cover's outside recesses. Check the selected heads fit the 6.1 mm diameter, 1.6 mm-deep recesses. Verify thread engagement and free closure before final tightening. Remove these screws to service the box.
7. Before wearing, validate board retention, full cable bend, USB access, release-tab access, closure without wire pinch, heat under the maximum LED load, and removal from the belt loops. Test the enclosure empty and with the actual assembled harness first. The printable enclosure does not provide impact, water, or electrical-safety certification.

### Hardware allowance list for later workbook update

- 4 × M3 × 6 pan-head screws and washers, washer OD ≤7 mm, for the PCB.
- 8 × M3 heat-set inserts total: 4 for the PCB supports and 4 for the cover screws. Confirm two OD/length sizes against purchased inserts before finalizing CAD pockets.
- 4 × M3 × 8 mm low-profile button-head cover screws.
- 4 × M2 × 6 mm 90-degree countersunk grille screws.
- 2 lengths of 25 mm webbing for the sewn belt loops. Length depends on the selected belt and finished loop circumference.
- Optional TPU grommets or edge guards for the USB, harness and mode openings.

Run `python cad/controller/verify.py` in the project engineering environment after exporting new STLs. The check verifies solid mounting posts, blind insert pockets, all four M3 lid shaft clearances, all four M2 grille pilots through to the grille landing, PCB insertion, mating surfaces and the six service paths. Check the selected hardware and cable on the first print. [Electronics fit and bench acceptance](../../electronics/lighting/INTEGRATION.md)
