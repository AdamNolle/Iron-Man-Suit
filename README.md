# Armory · Mark 43 and Mark 46

[Open the interactive dashboard](https://adamnolle.github.io/Iron-Man-Suit/) · [Build references](docs/REFERENCE-MODELS.md) · [Printed footwear study](cad/footwear/README.md)

Two wearable costume studies share an underlayer, mechanical interfaces and optional plug-in lighting. The outer panels change between the red and gold Mark 43 and the more heavily segmented Mark 46. Mechanical parts target the Original Prusa i3 MK3S+.

**Prototype stage.** Start with paper templates and bench checks. A digital clearance calculation cannot establish fit, traction, sight, electrical safety or unaided escape. Whole-suit printing and wear remain on hold.

The public viewer uses a separate sample figure. Pick either suit, drag it to turn, select a part or use **Fit** to compare the armor with its base. The build log you edit on Pages stays in that browser. Completed measurement sheets, scan data, wearer-specific CAD, camera studies and local service settings stay outside the repository.

## Resume the project

Read the [current handoff](docs/HANDOFF.md) for progress, decisions, open questions and the next prototype. The [conversation log](docs/CHAT.md) records the requests and outcomes so a new session can pick up the work.

## Build Workbench

Open the [localhost dashboard](http://localhost:48046/) for build progress, activity, project files, and CAD and MCP reports. Start it from the repository root with `python tools/workbench.py serve`. The [workbench setup](docs/WORKBENCH.md) covers tool checks, CAD paths, and the sample-only GitHub Pages build.

## Start with one sheet

Send the [Excel workbook](outputs/mark46-fitting/Mark%2046%20Suit%20Measurements.xlsx) to the wearer. In Excel, fill the yellow measurement cells in millimeters, using the wearer’s own left and right. Start with **01 First fitting** and **02 Helmet**. Leave the glasses rows blank if they do not apply. Save a separate copy to return. The workbook counts entries on each tab.

Open [the offline worksheet](fit/measurements.html) in a browser after downloading or cloning the repo, or use the [printable US Letter sheets](output/pdf/mark46-measurements.pdf). Page 1 gives us initial proportions in 12 numbers. Add page 2 before designing the helmet. Fill the other pages as you reach each assembly.

| Sheet | What it determines |
| --- | --- |
| 01 · First fitting | Overall proportions, head envelope, eye line and torso scale |
| 02 · Helmet & faceplate | Head shape, jaw travel, ear positions, eyewear and collar clearance |
| 03 · Chest, back & waist | Rib cage shape, breathing room, torso length and seated overlap |
| 04 · Arms & gauntlets | Elbow alignment, cuff shapes and flexed arm space |
| 05 · Gloves & fingers | Hand entry, finger plates and space for a palm light |
| 06 · Hips, thighs & shins | Joint locations, thigh space while seated and knee movement |
| 07 · Boot covers | Shell shape around the actual shoes and where the toes bend |

In the offline HTML worksheet, **Save JSON** downloads a partial or completed fitting. **Load file** restores it. The page works offline and has no automatic storage. Save before closing. For local work, move the download to `private/mark46-fit.json` in this repo. Git ignores that folder and the default export filename. Keep personal data, scans and any photos out of version control. No photos, name or weight are needed.

The JSON stores positive measurements in millimeters under `measurements` and free text under `notes`. Paired keys end in `_left` or `_right` from the wearer's perspective. Blank fields are omitted. Preserve raw measurements and track design allowances separately.

## How to get repeatable measurements

Gather a flexible non-stretch tape, a rigid ruler, two flat books, a waist ribbon, removable tape, a straight wall and a helper. Use the intended undersuit, gloves, shoes and hairstyle as directed on each sheet. Note the date, glasses, head covering and any change in layers. If he's growing, recheck each section before printing it.

- **Loops** follow the body. Keep the tape level around the torso or square to the limb. It should touch without compressing.
- **Widths and depths** are straight gaps between parallel surfaces. Two people with the same head circumference can have very different widths. Measuring around the head alone can leave the ears squeezed or the nose against the faceplate.
- **Vertical drops** are differences between two heights above the same floor. For example, subtract floor-to-pupil height from floor-to-crown height. Have a helper sight across to a wall from eye level. Keep measuring tools away from the eyes.
- **Repeat** after removing and repositioning the tape. If results disagree, check landmarks and posture, then measure again. Leave uncertain fields blank and add a note. If using inches, multiply by 25.4 before entry.
- **Motion** matters. Record which activities he wants to do in costume, such as sitting, stairs, reaching forward or raising his arms. Record the intended wear time and whether he needs to put it on alone.

## First prototypes

1. **Helmet.** Mock up the eye openings in card at the proposed distance from his face. Check forward, side and downward vision with glasses if worn. Test speech, jaw movement and the path for putting it on and taking it off. Use an open, split test band and a side profile before printing a full shell. Reserve space for padding, airflow, a microphone, speakers and wiring.
2. **Faceplate.** Start with an unpowered hinge mockup on a stand. Check the entire sweep against the nose, chin, glasses and hair. Design a manual release operable without power, voice commands or a network. Keep moving joints isolated from the wearer. Test removal, visibility and ventilation with a helper before use. This is costume hardware and offers no protective rating.
3. **Body.** Check inexpensive cardboard templates at the collar, shoulders, elbows, hips and knees while moving. Plan chest light depth outside the full-inhale envelope. Keep the original shoe soles on the ground.
4. **Print layout.** The installed PrusaSlicer profile for Original Prusa i3 MK3S & MK3S+ uses a 250 × 210 mm bed and 210 mm maximum height. Check each oriented part with supports and brim in the slicer. Divide large shells along armor seams and test the joints on small prints.

## Design tools

Use Blender for the body reference and outer surfaces, Fusion 360 for panel interfaces and hinges, OpenSCAD for adjustable fit gauges and test pieces, and KiCad for lighting and audio electronics. Keep the server responsible for local Jarvis conversation. The faceplate must remain independently operable. No server credentials belong in this repository.
