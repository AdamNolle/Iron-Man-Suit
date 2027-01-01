# Inert C1 fitting prints

The optional one-plate Prusa project contains a bank dummy, a keyed plug-envelope dummy, a glove-grip block, a Meteor body block, a Dock 3 body block and a radius reference. The manufacturer lists the stock bank at 103 × 23 × 23 mm, the Meteor at 23.8 × 8 × 6.4 mm, and the Dock 3 at 32 × 8 × 6.4 mm. These are body gauges for hand fitting. They contain no contacts and have no electrical purpose. Keep the square dummy key away from any real connector.

Print the six generic files as one MK3S+ PETG project for a stock dry-run. The recorded sliced build uses 42.71 g and takes about 3 hours 46 minutes. Select just the bank, dead head and grip block if that is the only fitting you need. The head stows at the broad end and slides along the dry bank's open slot so the helper can test the exact direction of withdrawal from a real C-Q01 tray. Use the other two body coupons in their own removable strap-in tray. Refer to the three-page dead-fit book for the release sequence and record fields.

The head is 22 × 14 mm across the projected body and models 42 mm projection before its extra dummy key. The generic grip block is 26 × 20 × 26 mm. These are generous provisional access envelopes. Measure the actual stock plug before specifying the final use. The bend card gives 4, 6, 8, and 10 mm examples across its four upper cutouts. It helps place an unpowered sample loosely on the bench. The chosen cable's physical behavior and the supplier's own directions drive acceptance.

Replay the exports with the project's engineering Python and OpenSCAD on the machine. The MK3S+ project is verified by slicing and the scratch G-code is removed after each replay.

```powershell
$py = 'build/engineering/venv/Scripts/python.exe'
& $py cad/hand/electrical/build_gauges.py
& $py cad/hand/electrical/slice_gauges.py
& $py cad/hand/electrical/bench_cards.py
```
