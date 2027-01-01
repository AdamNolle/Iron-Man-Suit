# C1 tool-free lights

C1 uses three independent Light My Bricks 2.0 branches. Two compact white emitters light the chest through its passive diffuser. Each palm has one matching emitter. Every branch uses a ready-made rechargeable USB bank, plug-in cables and one distribution dock. Assembly is by hand. The chest lights and their power bank stay on the undersuit bib. Each palm branch stays on its glove and corresponding soft forearm sleeve. No lighting cable runs across the torso, shoulder or elbow.

## Buy one set for one wearable suit

| Ordered item | Retailer SKU | Quantity | Unit price | Placement |
| --- | --- | ---: | ---: | --- |
| Meteor Light Micro White, two pack | `2.0-MMLW-2PK` | 2 | $11.99 | Two chest emitters and one in each palm. [Meteor Micro White](https://www.lightmybricks.com/products/lmb-2-0-meteor-light-micro-white-2-pack) |
| 3,350 mAh USB Power Bank | `2.0usb-powerbank-3350` | 3 | $24.99 | One for each branch. Charging lead included. [USB Power Bank](https://www.lightmybricks.com/products/lmb-2-0-usb-power-bank-3350-mah) |
| Flux Belt, 300 mm | `2.0-FLXB30` | 3 | $12.99 | USB-A from each power bank to its Dock 3. [Flux Belt 300 mm](https://www.lightmybricks.com/products/lmb-2-0-flux-belt-30cm) |
| Dock 3, two pack | `2.0-D3-2PK` | 2 | $10.99 | Three docks installed with one spare. [Dock 3](https://www.lightmybricks.com/products/lmb-2-0-dock-3-2-pack) |
| Belt, 150 mm, two pack | `2.0-BELT15-2PK` | 1 | $5.99 | Two chest links. [Belt 150 mm](https://www.lightmybricks.com/products/lmb-2-0-belt-15cm-2-pack) |
| Belt, 300 mm, two pack | `2.0-BELT30-2PK` | 1 | $7.99 | One wrist link per arm. [Belt 300 mm](https://www.lightmybricks.com/products/lmb-2-0-belt-30cm-2-pack) |

The six lines total **$173.88 USD** before tax and shipping. Prices and stock were checked Jan 1, 2027 UTC. Use the manufacturer’s matched Light My Bricks 2.0 source and components. Its system supply specification is 5 V and 2.4 A. Measure actual branch current and runtime with the installed lamps. [Manufacturer troubleshooting guide](https://guides.lightmybricks.com/wp-content/uploads/2025/04/LMB-2.0-Troubleshooting.pdf)

## Fit and orient the parts

| Part | Published body envelope | Mounting and access |
| --- | --- | --- |
| Meteor Micro | 23.8 × 8 × 6.4 mm | The frosted emitting window is centered on the broad face. Aim it at the diffuser. The two Belt ports exit opposite short ends. Point a palm lamp’s connected end toward the wrist and keep both ends accessible on the chest. |
| Dock 3 | 32 × 8 × 6.4 mm | The five sockets run along one long face. The outer two sockets marked with arrows take Belt plugs. Leave the entire socket face visible and accessible through the hand-opened cover. |
| USB Power Bank | 103 × 23 × 23 mm | Expose the entire port and control end through the soft pocket opening. Verify you can press ON/Standby and grasp and unplug the USB-A connector body with gloves on. |

The published sizes cover the bodies. Start with about 12 mm of open straight relief in front of the dock sockets and about 25 mm at the bank end for the plug and a comfortable bend. These are prototype allowances. Measure plug protrusion and grip space on the sample kit before closing the pockets or printing the other mounts. Keep emitter and dock pockets open along the connector exits. If using a Tether as part of the mount, measure it with the module in place.

## Connect the three branches

Use the [C1 KiCad schematic](c1-harness/exports/C1-Harness-Schematic.pdf) or its [connection list](c1-harness/exports/C1-Harness-Links.csv) to match the three branches and their factory plugs.

1. Disconnect all bank USB-A leads. Identify the two broad fork-style Belt sockets at the ends of the Dock 3 socket row. Keep the three narrow Astro sockets in the middle unused. Hold the connectors straight, align by shape and use light finger pressure to seat them fully. The standard 150 mm and 300 mm Belts are reversible. A fork plug belongs in an arrowed Belt socket. [Manufacturer troubleshooting guide](https://guides.lightmybricks.com/wp-content/uploads/2025/04/LMB-2.0-Troubleshooting.pdf)
2. For each branch, connect the USB-A end of one 300 mm Flux Belt to its bank. Plug the fork end into either Belt socket on that branch’s Dock 3. Keep the dock and surplus Flux Belt beside the bank on the same soft support.
3. For the chest, run one 150 mm Belt from the other Dock 3 Belt socket to either end of the first Meteor. Run the second 150 mm Belt from the first Meteor’s free end to the second Meteor. Leave the second Meteor’s free port covered by its housing. Clip both emitters to the undersuit bib behind the passive chest lens, with the bank and dock on the same bib. Use a soft, accessible bank pocket. The rigid chest shell carries its light tube and diffuser alone.
4. For each arm, run one 300 mm Belt from the remaining Dock 3 Belt socket to the palm emitter. Keep the bank and dock on the outer soft forearm support, between elbow and wrist. Route the flexible lead down the sleeve and over the wrist in a broad, flat slack loop. End the fixed sleeve guides before the joint and avoid skin pressure and the shell edge. Keep the glove removable by unplugging the palm branch at the dock by its reinforced plug end. Leave enough room at the dock to withdraw the plug straight. Use the soft guide to hold the cable with its plug installed and to park the loose end after unplugging.
5. Close the pockets by hand. Use the reachable bank button for routine on/off. With power off, grasp and unplug the USB-A connector body to isolate that branch. Disconnect all three branches and remove their banks before charging. Keep charged banks outside the armor while charging.

## Place the soft service loops

Use the updated local Harness sheet to set three short service returns. Each sleeve's Flux feed turns on the forearm sleeve between the two wrist-facing outlets. Leave the first straight length at the Dock clear to seat and remove the molded end. Keep this loop on the forearm clear of the wrist crease. At the bib, let the lower end of the second 150 mm Belt drop into the broader side loop before returning to the upper lamp. Support it on the same soft bib. Both palm leads keep their existing moving wrist guides.

Use an unpowered sample with the actual covers, plug heads and soft keepers in place. Hold spare Flux feed in broad loops on its own carrier where it cannot press the cut releases or lift a plug. Check the glove bends and strength of the soft attachment by hand before finalizing the pockets.

## Chest cutoff and backup access

Keep the chest bank and plug on the independent bib. Keep the plug head free of webbing, with its first bend clear of the bank end and an untensioned loop on the bib. Fit the largest opening that still retains the bank, and mark the rigid USB-A connector body with a contrasting soft tab on the adjacent pocket edge so the wearer can find it by touch. The tab marks the grip, without pulling the cable. Check that an inserted plug leaves ON/Standby reachable.

1. With a helper and the finished armor closed, test the bank button and pull the USB-A head straight out using thumb and finger. Steady the bank by its pocket. Repeat with gloves, both variant shells and the independent abdomen band attached, standing and seated. Check that all nearby peel tabs still have full reach.
2. If there is insufficient access, leave the bank unplugged for closed-torso wear. If the branch needs isolation during a rehearsal, have a helper support the chest, peel both lower G54s, then both upper G53s, and move the chest straight forward off the bib. Hold the bank and withdraw the USB-A head straight. The socket, lamp and entire cable path remain on the bib.
3. Before any powered fitting, mount the real unpowered bank-sized dummy with the real USB-A cable connected, lift the torso away, and verify that no shell, pocket or lead pulls on the wearer. Include a half-peeled trial and remove the abdomen band first for standard exit. Record pass separately for each outer shell. During an emergency, use the armor releases immediately. Isolate power once the wearer is clear and the bank is accessible.

The unpowered CAD sweep measured at least 8 mm to the independent bib and shoulder pads across the 420 mm front move. The backup withdrawal check found at least 0.5 mm at the cradle edge with the provisional finger gauge. Measure the complete stock plug and repeat that check before fitting the enclosure. Paper, real textile, actual connectors and clearance while breathing still need the physical checks above. Keep the manufacturer’s stock 300 mm Flux Belt and the existing three branches for this bench sequence.

## First fit and bench acceptance

The local C1 worksheet is `private/Workshop/Harness.pdf`, with a matching `Harness.json`. Generate both from the fitted assembly after moving a tray or changing a guide. The sheet includes stock cable reach, a string-measure record and independent controls and runtime fields for all three banks.

```powershell
.\build\engineering\venv\Scripts\python.exe cad\suit\plug_lights.py
```

- **One branch first.** With it flat on a bench, check both Dock 3 Belt sockets, the single lamp, the power button, and removal of the USB-A plug with the pocket closed. Verify a steady white light and repeat for the chest’s two-light chain. The bank has a power-saving function. Record current and exercise the one-light load through the intended session before buying the remaining banks or finalizing their mounts. Hold a combination that turns itself off unexpectedly. [Manufacturer power-saving note](https://www.lightmybricks.com/products/lmb-2-0-remote-control-pack)
- **Stretch and strain.** String the full sleeve route before printing the final pockets. With the arm glove held through full wrist motion, the 300 mm Belt must keep a relaxed curve and stay clear of joints and released armor. Stock has no published cyclic flex rating for this use. Route with a broad bend, protect it from rubbing, and avoid folding it sharply or trapping the ribbon under a plug or guide. Replace a damaged lead as a module. If the 300 mm part falls short on a fitted route, use the compatible 500 mm Belt and support the extra slack on the sleeve. [Belt 500 mm](https://www.lightmybricks.com/products/lmb-2-0-belt-50cm-2-pack)
- **Heat and glare.** Run all branches for the planned session on the bench with the finished covers fitted. Inspect the batteries, plugs and pockets for heating, flicker, discoloration or deformation. Check brightness through the opal diffusers and keep direct beam from faces. Test the button and USB isolation with gloves at rest and in the seated position.
- **Torso release.** Remove all banks for the dummy trial and leave the chest and wrist parts in place. Check both G53 shoulder releases and G54 peel tabs in both orders, including a pause with only one side released. The torso must clear the chest lights and leave no trapped strap or lead. Check both suit shells. Rehearse assisted and unpowered before wearing a powered suit. Hold powered wear if anything slows or catches a release.

The [A0 KiCad build](lighting/BUILD.md) is an archived wired alternate. C1 uses the commercial modules and leads listed above.
