# Mark 43 and Mark 46 suit budget

The [editable Excel budget](../outputs/mark43-46-budget/Mark%2043%20and%2046%20Suit%20Budget.xlsx) compares one shared base with both skin sets, each standalone mark, and two independent suits. The print-color base covers PETG, prefinished soft supports, ordinary fit-test supplies and printer energy. Separate columns show the stock lights, removable Jarvis headset and 1K finish option. All prices are USD.

## Purchase rules

- One shared wearer uses one common base, one apparel and carrier set, and both sets of variant prints. Two independent suits use two common bases and two wearer sets.
- Buy whole 1 kg PETG rolls by color after applying the editable mass allowance. The source slice already includes supports and brims. Add the generic hand-assembly fit kit once per wearer and the finish, engraving and inert electrical gauge tickets once per workshop. Ticket materials and machine time flow into those totals.
- The supplier-prepared 2 mm ties follow verified panel eyelet pairs. Add 1 mm registered stitches and cosmetic dots from the selected marks before rounding to order packs. The carrier allowance covers the finished soft support assembly, keepers and peel tabs, with a separate two-section 50 mm soft-belt allowance. Keep both adjustment tails and establish the final length in the local standing and seated fitting.
- The optional C1 lighting basket has six order lines, ten active modules and seven installed factory leads. Its last complete manufacturer subtotal was **$173.88** before tax and shipping. The latest full US stock refresh was rate-limited. Keep the catalog in [tool-free.json](../electronics/tool-free.json) as the unit-price source and verify the actual plugs, controls, flex, runtime, heat and releases on the bench. The optional USB meter and HID PTT device start at zero purchased quantity. The headset price is a snapshot from a sold-out manufacturer listing.
- The optional **$407.93** budget-band 1K finish package is a planning allowance before order charges. It covers four Specialty Plastic Primer #209460, two 2X gloss black #271903, four gloss red #271920, two Aluminum #314030, three Universal Metallic Pure Gold #245221, one Champagne Mist #261415, four 2X gloss clear #271913 and optional putty, abrasives, masking, cleaning supplies and PPE. Establish the full stack on a PETG coupon and use the product labels and SDS. Check the gold's clear-coat compatibility separately. Price commissioned, pre-cut specialty masks separately after reviewing an actual dry-fit sample.
- Shipping, tax, contingencies and true energy consumption are editable planning inputs. The owned MK3S+, server and PC, labor, tools, custom soldering, metal hardware, stands and fans are outside the modeled spend.

## Optional TPU footwear

The default budget keeps the TPU option off: the four optional TPU BOM quantity factors start at zero, so the existing trainer pair is counted exactly once. The optional TPU footwear pair and latch coupon use a provisional 1 kg OVERTURE TPU 95A matte black roll at $22.99, with a 15% material reserve. The reviewed aggregate is 822.32 g for the pair plus 6.62 g for its coupon, or 953.28 g after reserve: one roll. At the current 0.10 kW and $0.18/kWh inputs, its 138.86 print hours add about $2.50 electricity.

The split-last pair is a separate optional, reusable workshop item for the selected size. Its 339.56 g plus reserve rounds to one additional 1 kg roll ($22.99); 56.88 print hours add about $1.02 electricity. Selecting both means two rolls total. These TPU rows add only material and print energy; the regular trainer remains one pair per wearer and the ordinary O-series parts remain in the suit print totals. The last pair is a tooling option, not another shoe.

To include the option in a rebuilt workbook, set the applicable highlighted `Qty factor` cells for the TPU roll and its electricity row to `1`. For a reusable split-last pair, also set its roll and electricity rows to `1`. Leave the option rows at `0` for the default PETG suit budget. The report in `estimates.json` carries only aggregate plate counts, grams, hours, reserve rolls and electricity; it contains no fitted geometry or personal dimensions. Verify the TPU coupon and latch, wear each printed shell over the actual trainer, and check flex, retention and sole contact before treating the estimate as a production cost.

## Refresh after the production slice

Run from the repository root using the bundled Node.js runtime. On this Windows machine the selected runtime records its installed path here. The junction is only a local dependency reference.

```powershell
$runtime = Get-Content "$env:USERPROFILE/.cache/codex-runtimes/codex-primary-runtime/selected-framework"
$node = Join-Path $runtime 'dependencies/node/bin/node.exe'
$work = 'build/cost-review'
New-Item -ItemType Directory -Force $work | Out-Null
if (-not (Test-Path "$work/node_modules")) {
    New-Item -ItemType Junction -Path "$work/node_modules" -Target "$runtime/dependencies/node/node_modules" | Out-Null
}
& $node costs/refresh-estimates.mjs
```

The refresh reads the paired final C1 files `private/Workshop/plates.json` and `manifest.json`, verifies unique part coverage, matching STL checksums and slice status, and publishes only aggregate counts, print mass and time to `costs/estimates.json`. The workbook is exported, reopened and validated before the previous aggregate is replaced. The Excel workbook and rendered previews default to `outputs/mark43-46-budget`.

Use `BUDGET_PLATES_FILE` and `BUDGET_MANIFEST_FILE` to select a different verified pair. The engraving ticket reads [its separate slice proof](../cad/detail-test/slice-proof.json). The dead-fit gauge ticket uses the recorded verified 42.71 g / 13,587 s slice or a new aggregate proof supplied through `BUDGET_DEAD_FIT_SLICE_FILE`. Both tickets use the existing PETG stock. They are counted once by ticket identity if the final plate index later includes them.

## Rehearse and verify locally

Set `BUDGET_PREVIEW=1` to label the workbook a budget rehearsal and keep all writes under ignored `build/cost-review`. Verify the saved file using `costs/test-budget.py` with the workspace's engineering Python. It independently recalculates the four scenarios and three price bands, checks the saved worksheet values, and rejects fitted source paths.

```powershell
$env:BUDGET_PREVIEW = '1'
& $node costs/refresh-estimates.mjs
& build/engineering/venv/Scripts/python.exe costs/test-budget.py
Remove-Item Env:BUDGET_PREVIEW
```

The preview workbook is at `build/cost-review/preview/Mark 43 and 46 Suit Budget.xlsx`. For a final verification after production, pass `--estimates costs/estimates.json --workbook "outputs/mark43-46-budget/Mark 43 and 46 Suit Budget.xlsx"`. `BUDGET_OUTPUT_DIR`, `BUDGET_PREVIEW_DIR` and `BUDGET_ESTIMATES_FILE` select alternate outputs. The workbook generator accepts the refreshed aggregate without reading the private fitting files. Update the pricing catalog when you want revised unit rates or allowances to carry forward into a regeneration.
