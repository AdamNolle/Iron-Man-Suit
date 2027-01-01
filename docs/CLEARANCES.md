# Moving clearances for the fitted suits

The clearance study measures the space between parts on different moving links. It uses the fitted Workshop assembly, including the installed fastener envelopes, and the existing [motion definitions](../cad/suit/check_assembly.py). It adds a clearance measurement to those motions without changing a part or its travel. The results are local because the motion is fitted to the wearer.

## Run the clearance sweep

```powershell
.\build\engineering\venv\Scripts\python.exe cad\suit\clearances.py
```

The default run checks the rear leaves and moving cords, visor yokes, lift-off apron, and the existing head, shoulder, elbow, wrist, knee, ankle, toe, seated, reach, walking and finger studies. It uses a single process. The rear and visor use 3-degree stations by default, including their exact end angles. The apron uses the existing 5 mm stations. Mobility keeps the resolution set in [mobility.py](../cad/suit/mobility.py). Use `--step 1` for a denser rear and visor pass, or `--skip-mobility` for a shorter mechanism-only report.

| Local output | What it contains |
| --- | --- |
| `private/Workshop/Clearances.csv` | One row per neighboring pair in each motion, its tightest sampled gap, material allowance and overlap review |
| `private/Workshop/Clearances.json` | All CSV rows plus sampling information and separate top pairs for rigid parts, flexible proxies and intended hardware interfaces |

Start with `review-overlap`, then `near-touch` and positive gaps whose `remainingAfterAllowanceMm` is negative. `atMin` and `atMaxOverlap` use degrees except for the apron, which uses millimeters. The reported gap is a surface-to-surface distance. An overlapping pair therefore has a zero gap and a separate intersection volume. Zero or negligible solid intersection still leaves a potential rub or pinch point. `restGapMm` is available when the pair was found within the query radius at station 0. Marks 43 and 46 are assessed only with their own parts and shared hardware. Normal docking and body entry have separate checks.

## How to interpret the categories

- **Intended interface.** Individual axle, hinge half, roller, guide or cord contacts are identified by their mating IDs and side. A modeled overlap at one of these interfaces still needs a seat, fastener or travel check. In particular, compare hinges and axle washers with the actual installed stack. The tag applies to the named pair only.
- **Moving neighbor.** Separate hardware or shell parts that may approach or touch during travel. Inspect both IDs and the indicated angle before deciding if this is an acceptable nesting seam. Hardware head, washer, liner and adjacent moving cover all contribute to the real clearance.
- **Flexible envelope.** Cord paths, fabric, flexible trim and finger strips can occupy more or less space when assembled. A modeled intersection is a fit-trial location. Check that the actual sleeve or tab cannot be drawn between moving parts while slack, stretched or folded.

The query radius is 8 mm. Larger gaps are omitted, which keeps the list focused. The minimum is measured only at the sampled poses. A pair can still approach or contact between stations, under load or during a combined motion outside the study. The calculations do not establish a safe anatomical clearance or a permitted pinch force.

## B2 first-fit priorities

| Area | Check on the unpainted assembly |
| --- | --- |
| Rear leaves | Watch the moving A1 rail `C-G02` beside the hinge barrels `C-G31/G32`. Keep sleeves and loose stop tails outside the sweep. The CLOSE sleeve and front tab `C-G72/G52` sit close together at rest, so leave room for the sewn hem and tether. |
| Visor | Check the moving arm `C-H32` against the ear cowls `C-H04` near closed. Check the intended `C-H31/C-H32` hinge faces separately with the actual axle and washer. Keep finish away from the seats. |
| Apron | Keep the front lift-off apron `C-P01` clear of the hip scales `C-P11` at the start of travel. Fit the belt and peel tab with sufficient space for their folded ends. |
| Lower body | Check the right thigh-to-pelvis pair `C-T02A2-R/C-P13-R` during stride and the left shin-to-thigh pair `C-L03-L/C-T01A1-L` near the deepest knee sample. Both had less than 1 mm of positive clearance in the model. |
| Arms and hands | Check the forearm shields against the elbow cups when bent. Fold and secure the left small-finger strap away from its nearest hard hand-shield edge. Use the support padding and trim fitted to the wearable. |

## Allow for the real build

The report reserves 0.20 mm per printed face for finish and 0.30 mm per printed face for alignment and print variation. It also includes 1.0 mm shared movement allowance and a 3.0 mm soft routing trial where a strap, seam, guard or cord may enter a modeled interface. These are first-fit reserves. Measure the actual painted coupon and assembled soft stack. Some locations will need more space for seams, retainers or the selected trim.

1. Test the unpainted mechanism with the actual hardware on a stand. Use a removable witness strip or gauge with nobody in the load path. Concentrate on the station and neighbors for each flagged pair. Ease edges within the part's wall allowance. Change alignment or the soft route when clearance requires removing meaningful material.
2. Keep hinge bores, load seats, flap slides and the actual contact patches free of paint build-up. Use the [finish coupon and clearance gauge](FINISH.md) before coating mating surfaces. Repeat through the full motion after the finish has cured.
3. Recheck rear guides and the visor with the actual guards and textile channels installed. Recheck the apron with the independent hip belt and release tabs. Repeat with gloves and a helper once hardware is smooth and loose cords are secured. Keep assembly supported so a release does not pull on the wearer.
4. Where a layer conflicts, move the fabric attachment or make a paper fit revision before changing production parts. Record the physical result with the fitted Workshop notes.
