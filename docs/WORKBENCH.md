# Armory · Mark 43 and Mark 46

Run these commands from the repository root on Windows. The dashboard uses Python 3.11 or later and no Python web dependencies.

```powershell
python tools/workbench.py check
python tools/workbench.py serve
```

Open [http://localhost:48046/](http://localhost:48046/). The server binds to loopback. Use `Ctrl+C` to stop it or `--port 48047` to use a different port. **Refresh report** reads the latest completed checks. Run the check command again when you update a tool. CAD paths are discovered from the standard Windows install directories. Set `MARK46_FUSION_EXE`, `MARK46_BLENDER_EXE`, `MARK46_OPENSCAD_EXE`, `MARK46_PRUSA_EXE`, or `MARK46_KICAD_EXE` for other locations. Use `openscad.com` and `prusa-slicer-console.exe` on Windows for their CLI output.

## Verify Fusion

In a Fusion design, open **Utilities → Scripts and Add-Ins** with `Shift+S`. If `Mark46Smoke` is absent, use the add menu to add it from `tools/smoke/Mark46Smoke`. Run it and dismiss the result. The script creates a disposable design, extrudes a 60 × 26 × 6 mm solid and exports it to ignored `build/workbench/`. Run `python tools/workbench.py check` to verify the STL dimensions and refresh the local report. On this workstation, a junction already makes the script visible in Fusion.

The other CAD checks model or slice synthetic test parts. The PrusaSlicer check uses the MK3S+ build envelope, a 0.4 mm nozzle and Marlin flavor. Use the actual printer and filament profiles for physical prints. KiCad's check confirms that the CLI starts. Project circuit verification begins when schematics exist.

## Verify MCP

Use [uv](https://docs.astral.sh/uv/) to run the project server. Register it once for the current checkout.

```powershell
codex mcp add mark46 -- (Get-Command uv.exe).Source run --script (Resolve-Path tools/mark46_mcp.py).Path
uv run --script tools/mark46_mcp.py check
```

Start a new Codex session to use the server. Its three tools read project status, read the latest CAD results, and run the CAD checks. The connectivity command initializes enabled local stdio servers and lists tools. It calls the two Mark 46 read tools and records Codex-managed servers as partial checks. Verify the latter from an active Codex app session. The report covers the local Codex configuration. Account connectors, Jarvis, and physical hardware have their own verification paths.

## Update project progress and files

Update `dashboard/project.json` as milestones change or files are ready to catalog. Sheets, models, or other tracked artifacts in `fit/`, `output/`, `outputs/`, `cad/`, `prints/`, `electronics/` and `firmware/` also appear automatically on localhost. The local file route serves tracked files under those directories. Keep completed fittings and scans under ignored `private/`. Store synthetic check outputs in ignored `build/`.

The dashboard uses Instrument Serif and Archivo under the SIL Open Font License. The hero image is a Blender render of the synthetic coupon. The [Blender script](../tools/smoke/blender_coupon.py) builds both the check scene and the render.

## GitHub Pages

[Open the sample dashboard](https://adamnolle.github.io/Iron-Man-Suit/). The public site uses the example in `cad/suit/display_form.py`. Every wearer-specific export and the editable master scene belong under a Git-ignored directory. The Pages version writes changes to the current browser only. Use the loopback workbench for the fitted model, shared local status and print files.

The Build dashboard workflow checks a list of allowed site files, the identities embedded in the lightweight display meshes, the part and thumbnail names and all 19 camera views for each suit. GitHub Actions publishes only `dashboard/` on the public project's main branch. Run `python tools/check_pages.py` before a push. Check the full staged file list too. Keeping a file outside the Pages package does not make a tracked file private.

Build the display with `cad/suit/display_form.py`, then `node tools/mesh-preview.mjs`. The original sample meshes stay in `build/studio/demo/geometry` for Blender and the manual illustrations. Use Blender's background mode to run `cad/suit/blender_workshop.py -- --demo` and `tools/render_parts.py -- --demo-only`. The sample preview encoder uses meshoptimizer 1.3.0 installed under `build/viewer`. Bundle `tools/viewer-entry.mjs` against Three.js 0.188.0 with esbuild for `dashboard/vendor/viewer.js`. No CDN or login is needed to use the viewer.
