# Workshop assembly atlas

The private B2 atlas is a visual index for the shared Mark 43 / Mark 46 assembly. It draws the named parts from `private/Workshop/armor.glb` and uses `private/Workshop/manifest.json` for IDs, region, side, finish, mark, mount and printed-versus-stock status.

## Current output

- `private/Workshop/Atlas.pdf` — 49-page US Letter landscape atlas.
- `private/Workshop/Atlas.json` — PDF page number arrays keyed by every manifest ID for dashboard linking.
- `build/atlas/` — generated previews and intermediate renders; ignored.

The current B2 index covers 625 entries: 500 printed parts and 125 bought or cut items. The first page compares the complete Mark 43 and Mark 46 assemblies. Region pages show a numbered outside view plus a reverse-facing interface view, with the shell layers faded in the latter. The bought/cut stock register and full ID index keep every part discoverable. Mark 43 and Mark 46 region pages each include the shared Common parts with their own variant parts.

## Regenerate

Run from the repository root with the engineering environment:

```powershell
build/engineering/venv/Scripts/python.exe tools/assembly_atlas.py
```

The generator requires a B2 manifest and an `armor.glb` geometry node for every manifest ID. It checks that all entries map to pages and searchable PDF text, verifies the saved PDF page count, and renders page previews under `build/atlas/`. It does not read fitting measurements or photos.

The atlas gives assembly context and part lookup. Use the source B2 STLs, fit packet, harness notes, hardware callouts and current fitting review for dimensions and final clearances.
