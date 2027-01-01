# Local workstation readiness

Checked December 31, 2026 on the Windows build workstation for both suit variants.

## CAD tools

| Tool | Detected build | Local check | WinGet update |
| --- | --- | --- | --- |
| Autodesk Fusion | 2707.1.38 | Native Fusion evidence matched the detected executable and its exported solid | None offered |
| OpenSCAD | 2021.01 | Rendered a 60 × 26 × 6 mm coupon to STL | None offered |
| Blender | 5.1.2 | Created and saved the millimeter coupon scene | 5.3.1 offered |
| PrusaSlicer | 2.9.8 | Sliced the coupon with extrusion moves in the MK3S+ envelope | None offered |
| KiCad | 10.0.9 | Responded to the CLI version check | None offered |

[Workbench setup](WORKBENCH.md) describes the native Fusion check and command-line synthetic checks. [OpenSCAD stable downloads](https://openscad.org/downloads.html) separates production releases from development snapshots.

### Blender 5.3.1 distribution

WinGet lists Blender 5.3.1 for x64. Its Foundation MSI and ZIP URLs both returned HTTP 403 on this workstation. The Berkeley OCF and NLUUG mirror MSI URLs returned HTTP 200. Both mirror checksum listings reported the same MSI SHA-256 as the WinGet manifest. The mirror checks were metadata-only. See the [WinGet package manifest](https://github.com/microsoft/winget-pkgs/tree/master/manifests/b/BlenderFoundation/Blender/5.3.1), [Berkeley OCF MSI](https://mirrors.ocf.berkeley.edu/blender/release/Blender5.3/blender-5.3.1-windows-x64.msi), [Berkeley checksum listing](https://mirrors.ocf.berkeley.edu/blender/release/Blender5.3/blender-5.3.1.sha256), [NLUUG MSI](https://ftp.nluug.nl/pub/graphics/blender/release/Blender5.3/blender-5.3.1-windows-x64.msi) and [NLUUG checksum listing](https://ftp.nluug.nl/pub/graphics/blender/release/Blender5.3/blender-5.3.1.sha256).

Before installing through a permitted workstation route, compare the downloaded MSI to this Windows x64 checksum. Recheck the Blender coupon after the update. Blender 5.1.2 remains usable for the project’s CAD checks.

```text
7fee8f729b655c758097c70800d0e9c582f7308b6c619647d1cf0bfbe423e8b0
```

## MCP connections

| Enabled local server | Evidence |
| --- | --- |
| `mark46` | Initialized and returned the project, CAD and aggregate Workshop status |
| `headroom` | Initialized and listed three tools |
| `kinectic` | Initialized and listed ten tools |
| `node_repl` | Ran a live read-only probe from the Codex session |
| `cua_repl` | Enumerated native Windows windows. Browser selection returned `The browser access host is unavailable` |

`codex_app` is disabled in the user’s local configuration. The three standalone servers were checked through their configured stdio transports. A separate Codex session check verified the managed Node and native Computer Use surfaces. Restore the Codex browser connection through its normal desktop setup before relying on Computer Use for browser tabs.

Run the standard report from the repository root. Pass `--output` to keep a separate diagnostic copy under the ignored build directory.

```powershell
uv run --script tools/mark46_mcp.py check
uv run --script tools/mark46_mcp.py check --output build/readiness/mcp.json
```

The command writes connection names and statuses. Managed services appear as `limited` in that standalone report and require a live Codex session check. The `mark46` registration name stays valid for both variants. Its `project_status` tool includes the Workshop summary, and `workshop_status` returns the same aggregate view on its own. It reports manifest availability, total parts and printable flags grouped under Common, 43, 46 and unclassified. The synthetic check covered missing and malformed files, both string and numeric mark values, and exclusion of identifying metadata. The expected local manifest had yet to be exported when these checks ran.
