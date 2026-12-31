# Current handoff

Updated December 31, 2026

**Next step** — Adam plans to send the blank Excel template to his brother. No completed measurements have been received. Start by reviewing the returned first fitting and helmet tabs. The seven sheets, instructions and 134 entry fields are ready. Wearable CAD, production print files, circuit boards, firmware, and Jarvis integration are pending.

## Workbench and verification

- The [local workbench](http://localhost:48046/) tracks the build, project files, CAD checks, and MCP health. See [setup and replay instructions](WORKBENCH.md) for a fresh checkout. Use `dashboard/project.json` to record new milestones and catalog files for the Pages snapshot.
- Fusion 2707.1.38 modeled and exported a 60 × 26 × 6 mm solid. OpenSCAD 2021.01 exported a drilled coupon. Blender 5.1.2 modeled the coupon and saved a scene. PrusaSlicer 2.9.8 produced G-code within the MK3S+ build envelope. KiCad 10.0.9 passed a CLI check. There is no circuit board or physical print yet.
- WinGet installed OpenSCAD and KiCad and upgraded PrusaSlicer. Fusion is current in WinGet. Blender 5.3.1 is offered by WinGet, but the installer URL returned HTTP 403 and the direct mirror installation command was blocked by execution policy. Blender 5.1.2 passed the project checks.
- The Mark 46, Headroom, and Kinectic MCP servers initialized and listed tools. Mark 46 also returned project and CAD data. Node REPL ran the native Fusion check. Computer Use listed native windows, and its browser host was unavailable. Codex app tools are disabled in local configuration. Jarvis integration is still open.
- GitHub rejected Pages for this private repository on the current plan. Adam chose to keep the dashboard private. GitHub Actions successfully packaged `dashboard/`. The deployment job was skipped and can be enabled on a supported plan.
- Desktop and phone browser checks covered navigation and layout, file search and category filters, the blank workbook download, report refresh and the static Pages layout under a repository subpath.

## Continue on a different computer

With GitHub access to this private repository, run the following once.

```sh
git clone https://github.com/AdamNolle/Iron-Man-Suit.git
cd Iron-Man-Suit
```

For an existing checkout, check `git status` and run `git pull --ff-only` when the working tree is clean. Open the folder in Codex. The [README](../README.md) links to the Excel, HTML and PDF versions. They work without running a build. The [conversation log](CHAT.md) gives project context.

A useful prompt for a new session is

> Read docs/HANDOFF.md and docs/CHAT.md. Check the current files. If the returned workbook is available, review tabs 01 and 02 in millimeters, flag missing or inconsistent values and propose a small helmet fit test for the MK3S+. Keep measurements separate from design allowances. If the workbook is still pending, do not invent measurements.

## Fitting workflow

1. Keep the blank workbook intact. Put the returned copy in `private/` for local use. This folder is ignored, so transfer that file separately if needed on another computer. No wearer data is included in the initial handoff.
2. Compare the eye drop with the overall head height, the skull width with the ear span, and the relaxed chin height with the talking height. Recheck surprising values with the wearer. Note glasses, hair, base layers, expected growth and any difficulties reaching or moving.
3. Use the HTML form's measurement keys for CAD inputs. The Excel workbook and HTML share row order and labels. The HTML can load its own JSON exports. There is no automatic Excel importer yet.
4. Try a cardboard eye opening, an open split fit band and a side profile first. Check sight lines, entry, jaw space and removal with the actual wearer before a full helmet print. Check tabs 03 through 07 before sizing the rest of the suit.

## Design decisions and open choices

- **Fit comes first.** The Mark 46 movie silhouette is the visual target. Use independent widths, depths and lengths because uniform scaling can misplace the eyes and joints. Treat padding, wall thickness, movement space and hardware volume as separate parameters.
- **Printer.** The installed Original Prusa i3 MK3S+ profile allows 250 × 210 × 210 mm. Check each part with brim and supports in PrusaSlicer. Use armor lines for splits when possible.
- **Helmet.** The wearer wants a lifting faceplate. Motorization is proposed. First test an unpowered hinge on a stand. Preserve manual release and removal with the power off. Check airflow, vision, hearing, mouth clearance and pinch points. This is a costume.
- **Local Jarvis.** The existing server is intended to handle voice conversation. Plan space for microphones, speakers and wiring. Server capabilities, audio interface, controls, power and network behavior are undecided. Keep faceplate release independent of Jarvis.
- **Lighting.** Chest lighting is requested. Eyes, palms and small armor lights are options. Component selection, electrical design, battery location, finish and materials remain open.
- **Tools.** Proposed roles are Blender for shape, Fusion 360 for interfaces and mechanisms, OpenSCAD for gauges and KiCad for electronics. No specific versions or components have been chosen.

## Rebuilding the blank templates

The source is the `sheets` array in [fit/measurements.html](../fit/measurements.html). Run the optional scripts from the repository root. Both write to ignored `build/` paths. Review the results before replacing the distributed templates.

- `node tools/build-pdf.cjs` uses `playwright-core` (tested with 1.66.1) and a Chromium browser. Set `CHROMIUM_PATH` to the browser executable if needed. It creates the blank PDF, tests narrow and wide layouts, validates input and checks the JSON round trip. The filled test PDF contains synthetic data only.
- `node tools/build-workbook.mjs` needs a Node environment with `@oai/artifact-tool` available, such as the Codex spreadsheet runtime. It exports a blank XLSX, reopens it, checks names and counts, renders the tabs and tests progress formulas in memory. The committed workbook opens in Excel without those dependencies.
