# Passive rear-entry torso dock

The stand carries the bare open torso at its front, **120 mm below its worn position**. It uses a floor-anchored, braced timber frame and two upward-opening padded seats. The rear doorway and the wearer's feet stay clear. The same fixture serves either suit. Use it with the Chest, Reactor, Back, Entry and Abdomen assemblies. Set the helmet, limb pieces, shoulder caps, belt and electronics power hardware aside during docking.

![Plan and side views of the passive dock](Setup.svg)

The geometric model covers the rigid stock, the open torso and a staged body proxy. Sewn load paths, actual reach and foot placement, material strength and the ability to complete a solo entry require a physical trial. The stand carries the torso assembly. The wearer stays on the floor throughout and keeps body weight off the stand.

## Files and setup

| File | Use |
| --- | --- |
| [Dock source](dock.py) | Generate stock solids, a cut sheet and registered clearance checks |
| [Neutral stand model](stand-template.glb) | Inspect the stock layout in Blender or a GLB viewer |
| [Shared cut list](CUT-LIST.csv) | Buy standard stock before selecting the fitted bearing height |
| `private/Workshop/Dock.csv` | Local fitted heights, base-to-post datums and blank lengths |
| `private/Workshop/Dock.glb` | Fitted stand only |
| `private/Workshop/Dock.Mark43.glb` and `Dock.Mark46.glb` | Fitted stand beside each open torso at the lowered docking height |
| `private/Workshop/Dock.json` | Local clearances and collision results by stage and mark |

Use the project engineering environment with NumPy, trimesh, manifold3d and the suit CAD dependencies. From the repository root, run the fitted generator after updating wearer geometry. The first command uses generic stock dimensions and writes only to ignored build files. The second uses the fitted CAD and keeps all results in the local Workshop.

```powershell
python cad/dock/dock.py
python cad/dock/dock.py --fitted
```

The fitted template references the forward-most torso envelope and low scan vertices to leave room in front of the feet. The fit-specific pad height comes from the torso datum, with a 120 mm drop. Transfer the pad height with the actual empty harness suspended at the worn position. Check the chosen docking height with a tape and level before drilling. `.glb` uses meters and Y-up on export. The cut list and fit report use millimeters.

The stand and open-torso previews exclude the scan unless `--preview-scan` is requested for local review. To add a separate preview in the loopback dashboard, allowlist the four view/download assets you use by exact name, such as `Dock.glb`, `Dock.Mark43.glb`, `Dock.Mark46.glb` and `Dock.csv`. Use the existing Workshop GLB loader against `/workshop/Dock.Mark43.glb` or `/workshop/Dock.Mark46.glb` and keep the menu separate from the wearable torso viewer. Leave the private preview files out of the static Pages artifact. [Workshop route definition](../../tools/workshop_api.py)

## Build the floor fixture

1. **Set the base first.** Cut the 900 × 650 × 18 mm front deck and place the two sleepers below it. The deck ends in front of the planned foot corridor. Leave the approach floor bare and level. Draw the registered torso center and align the center of the frame to it. The support structure stays in front of the carrier. Keep anchors, braces, soft straps and any ballast out of the approach and escape paths.
2. **Frame and anchor it.** Use straight, sound structural timber for the paired uprights, two side diagonals and front-plane anti-rack brace. Connect all braces to the fixed post and base structure below the adjustable head. Through-bolt the brackets, gussets and diagonals with flat washers and locking nuts, keeping protruding ends capped. Place the two hardwood shelf beams above both head rails. Mechanically anchor the deck and sleepers into a verified structural substrate through properly selected brackets. On a fixed workbench variant, establish the same bearing height from the wearer's floor and check the attachment to both bench and building. Have the installer check substrate, anchors, fastener edge distances, and effects of timber defects before loading. [American Wood Council guidance for bolted wood joints](https://awc.org/wp-content/uploads/2026/08/AWC_NDS2018-withCommentary_20240204_AWCWebsite_Chapter-12-Dowel-Type-Fasteners.pdf)
3. **Use positive bearing.** The rails sit on four removable cleats. Secure each cleat and the paired head rails with aligned through-bolts into the uprights. Do not rely on screw head friction, clamps or a slot to carry the vertical load. Start with a level pair of seats. If adjustment is needed, index both sides to a new set of sound holes with the carrier removed. Have the installer confirm the hole spacing and end distance for the actual timber and screws. Adjust lateral position along the front head rail before drilling the final matching through-holes for the landing beams. Lock each beam to both head rails. Cap, ease or pad any exposed stock or hardware that remains in reach.
4. **Fit the textile landing shoes.** Sew two closed, padded pockets into load-bearing webbing that runs to the structural front shoulder risers. Use 50 mm polyester webbing and a smooth, radiused nonprinted insert around 55 × 60 × 5 mm inside each shoe. Capture the insert in the pocket and cover all edges. Fit and load-check the sewing on scrap before assembly. Keep the two bearing surfaces level, broad and forward of the decorative armor. The shallow foam stop pads locate the shoe fore-aft and laterally while leaving the entire top open. The shoes lift vertically without passing underneath a lip, pin or hook. Keep connections clear of the reactor lens and all cosmetic shells. Strip off or fold away the soft docking shoes after release if needed for comfort.
5. **Check balance before wear.** Set the empty carrier in the dock, with both leaves open to the established stop. Both shoes should carry load together, with room under all rigid panels and around the visor-free entry. Keep the mechanism's manual release reachable. Shield bare hardware and check it cannot touch the wearer. The fixture should also retain seat registration when the carrier sways slightly before settling. A slipping stand, rising deck corner, part that bears on the lens, strap that stretches or an unstable load calls for rework before any wearer trial.

## Entry and lift-off trial

1. **Fixture and ballast.** With nobody in the entry path, anchor the base and add a height indicator on each post. First use a stable test carrier with ballast distributed to reproduce the actual bare torso mass and balance. Lower it onto both seats, shift it carefully in the directions expected during dressing and lift it straight off several times. Watch the brackets, floor anchors, wood, cleats, seams and both shoes. The ballast tests the brace and seat assembly. It adds no substitute for fixed anchoring or a load rating. Stop on any movement, splitting, rocking, foam rollover or failed release.
2. **Helper and cardboard fit.** Try the sequence first with a soft or cardboard mock-up and a helper at the side. Verify the rear leaves are captured at the open stop, the front apron and armor extras are removed and the manual release moves freely. Approach the shell from the rear with arms raised and extended clear of the leaves. Slide toward the setback position, around 80 mm back from the reference. Flex the knees and move toward center as the shoulders settle into the harness. Do not recreate the scan's vertical translation by shifting the feet off the floor. Use a comfortable motion and retreat if the carrier catches.
3. **Clear the seats.** Once centered, lower the arms through their checked rear-leaf clearance if the wearer can do so comfortably. Straighten the legs with the shoulders supporting the torso. The two shoes should rise cleanly through the open tops. Confirm a vertical rise of at least 60 mm clears the soft guides and puts the shoulders in control. The digital sweep also checks the full 120 mm rise. Only then step back from the front fixture. Complete the rear closure away from the stand and verify the wearer can reopen it without help. Keep a helper for the first physical entries, recovery and emergency release practice.
4. **Repeat separately for both variants.** Practice entry, lift-off and retreat with the real Mark 43 and Mark 46 shells, using the bare carrier. Check the rear hinge sleeves and manual release at all stages, with the helper able to catch the torso rather than letting the wearer support the fixture. Log adjustment positions locally after each pass. Advance to a solo trial only after repeated supported entries and releases work without snag, forced posture, bracing on the stand or obstruction of the exit.

### What the geometry check covers

The rigid fixture is checked independently against the open set for each mark and against the raised-arm approach, settle, arm-lowering, vertical lift and initial retreat poses. The front base stops before the nominal foot zone. The report records sampled distances and mesh intersections. The scan proxy does not model knee flex with feet planted, the wearing harness and sewn landing shoes do not have a force simulation, and the report does not cover dynamic strength or unmodelled motion. Follow the ballast and helper checks even when the report passes.
