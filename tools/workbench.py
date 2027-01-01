"""Run the loopback-only dashboard and verify the dual suit desktop toolchain."""

import argparse
import ast
from datetime import datetime, timezone
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from math import isfinite
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

try:
    from workshop_api import WorkshopRoutes
except ImportError:
    from .workshop_api import WorkshopRoutes


ROOT = Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / 'dashboard'
BUILD = ROOT / 'build' / 'workbench'
CAD_REPORT = BUILD / 'cad.json'
MCP_REPORT = BUILD / 'mcp.json'
SMOKE = ROOT / 'tools' / 'smoke'


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def read_json(path, default=None):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(value, handle, indent=2)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def candidates():
    program = Path(os.environ.get('ProgramFiles', 'C:/Program Files'))
    appdata = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local'))
    return {
        'fusion': (appdata, 'Autodesk/webdeploy/production/*/Fusion360.exe'),
        'blender': (program, 'Blender Foundation/Blender */blender.exe'),
        'openscad': (program, 'OpenSCAD/openscad.com'),
        'prusa': (program, 'Prusa3D/PrusaSlicer/prusa-slicer-console.exe'),
        'kicad': (program, 'KiCad/*/bin/kicad-cli.exe'),
    }


def installed_executable(tool):
    override = os.environ.get(f'MARK46_{tool.upper()}_EXE')
    if override:
        path = Path(override)
        return path if path.is_file() else None
    if tool == "blender":
        portable = ROOT / "build/tools/blender-5.3.1-windows-x64/blender.exe"
        if portable.is_file():
            return portable
    base, pattern = candidates()[tool]
    paths = list(base.glob(pattern))
    if tool == 'kicad':
        local = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local'))
        paths.extend((local / 'Programs').glob(pattern))
    return max(paths, key=lambda path: path.stat().st_mtime, default=None)


def command(*args, timeout=90):
    proc = subprocess.run([str(arg) for arg in args], cwd=ROOT, capture_output=True,
                          text=True, encoding='utf-8', errors='replace', timeout=timeout)
    output = proc.stdout + '\n' + proc.stderr
    if proc.returncode:
        raise RuntimeError(output.strip()[-1200:] or f'Process exited with code {proc.returncode}')
    return output


def version_from(output):
    match = re.search(r'\b\d+\.\d+(?:\.\d+)?\b', output)
    return match.group() if match else ''


def stl_dimensions(path):
    data = path.read_bytes()
    count = struct.unpack_from('<I', data, 80)[0] if len(data) >= 84 else 0
    if count and len(data) == 84 + count * 50:
        vertices = [struct.unpack_from('<fff', data, 84 + i * 50 + offset)
                    for i in range(count) for offset in (12, 24, 36)]
    else:
        vertices = [tuple(map(float, values)) for values in re.findall(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)', data)]
    if not vertices or len(vertices) % 3 or not all(isfinite(value) for v in vertices for value in v):
        raise ValueError('STL has no complete finite triangle data')
    return [round(max(axis) - min(axis), 3) for axis in zip(*vertices)]


def engineering_python():
    bundled = ROOT / 'build' / 'engineering' / 'venv' / 'Scripts' / 'python.exe'
    return bundled if bundled.is_file() else Path(sys.executable)


def hand_part_codes():
    source = ROOT / 'cad' / 'hand' / 'build.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == 'CODES' for target in node.targets):
            value = ast.literal_eval(node.value)
            if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
                return value
    raise ValueError('OpenSCAD production part list was not found in cad/hand/build.py.')


def fusion_c1_status(executable, precision, source_proofs, assembly, *, root=None):
    """Require current C1 export proofs and a count-matched full mesh archive."""
    root = Path(root or ROOT)
    if not isinstance(source_proofs, dict):
        return False, 'C1 editable-source export proofs are incomplete or failed.'
    precision = precision if isinstance(precision, dict) else {}
    source_rows = source_proofs.get('results')
    export_count = source_proofs.get('exportCount')
    if (source_proofs.get('status') != 'PASS' or not isinstance(source_rows, list)
            or type(export_count) is not int or export_count < 1 or len(source_rows) != export_count):
        return False, 'C1 editable-source export proofs are incomplete or failed.'
    ids = [row.get('id') for row in source_rows if isinstance(row, dict)]
    if (len(ids) != export_count or not all(isinstance(key, str) for key in ids)
            or len(set(ids)) != export_count
            or any(not isinstance(row, dict) or row.get('status') != 'PASS'
                   or not isinstance(row.get('checks'), dict) or not row['checks']
                   or not all(row['checks'].values()) for row in source_rows)):
        return False, 'C1 editable-source export proofs are incomplete or failed.'

    precision_items = precision.get('items') if isinstance(precision, dict) else None
    if (precision.get('success') is not True or not isinstance(precision_items, dict)
            or set(precision_items) != set(ids)
            or any(not isinstance(row, dict) or row.get('ok') is not True
                   for row in precision_items.values())):
        return False, 'Fusion precision evidence does not match the current C1 source-proof set.'
    install = read_json(root / 'build' / 'workbench' / 'fusion.json', {})
    if not isinstance(install, dict):
        return False, 'Local Fusion installation evidence is invalid.'
    try:
        same_executable = Path(install.get('executable', '')).resolve() == Path(executable).resolve()
    except (OSError, RuntimeError, TypeError):
        same_executable = False
    if not same_executable or install.get('version') != precision.get('version'):
        return False, 'The installed Fusion executable does not match the available precision evidence.'

    if (not isinstance(assembly, dict) or assembly.get('success') is not True
            or assembly.get('manifestRevision') != 'C1'):
        return False, 'The separate full C1 mesh archive has no successful current Fusion assembly report.'
    expected = assembly.get('expectedPrintableParts')
    imported = assembly.get('importedParts')
    items = assembly.get('items')
    if (type(expected) is not int or expected < 1 or imported != expected
            or not isinstance(items, list) or len(items) != expected
            or any(not isinstance(item, dict) or not isinstance(item.get('id'), str)
                   or not isinstance(item.get('sourceStlSha256'), str) for item in items)
            or assembly.get('errors')):
        return False, 'The full C1 mesh archive report has an incomplete or mismatched inventory.'
    manifest_path = root / 'private' / 'Workshop' / 'manifest.json'
    try:
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes.decode('utf-8'))
    except (OSError, UnicodeDecodeError, ValueError):
        return False, 'The current private C1 manifest is unavailable for archive comparison.'
    parts = manifest.get('parts') if isinstance(manifest, dict) else None
    if not isinstance(parts, list) or any(not isinstance(part, dict) for part in parts):
        return False, 'The private C1 manifest has an invalid parts inventory.'
    current_parts = [part for part in parts if part.get('printable') is True]
    if any(not isinstance(part.get('id'), str) or not isinstance(part.get('sha256'), str)
           for part in current_parts):
        return False, 'The private C1 manifest has incomplete printable part records.'
    current_hashes = {part.get('id'): part.get('sha256') for part in current_parts}
    archive_hashes = {item.get('id'): item.get('sourceStlSha256') for item in items if isinstance(item, dict)}
    if (manifest.get('revision') != 'C1' or len(current_parts) != expected
            or len(current_hashes) != expected or assembly.get('manifestSha256') != hashlib.sha256(manifest_bytes).hexdigest()
            or len(archive_hashes) != expected or archive_hashes != current_hashes):
        return False, 'The full C1 mesh archive does not match the current manifest and STL inventory.'
    archive = root / 'private' / 'Workshop' / 'SuitAssembly.f3d'
    try:
        reported = Path(assembly.get('archive', '')).resolve()
        archive = archive.resolve()
        size = archive.stat().st_size
    except (OSError, RuntimeError, TypeError):
        return False, 'The separate full C1 mesh archive is missing or unreadable.'
    if reported != archive or size < 1000 or assembly.get('archiveBytes') != size:
        return False, 'The separate full C1 mesh archive is missing or does not match its report.'
    return True, 'C1 editable-source proofs and the separate count-matched full mesh archive are verified.'


def verify_fusion_c1(exe, run_dir):
    precision_path = BUILD / 'fusion-precision.json'
    precision = read_json(precision_path, {})
    assembly = read_json(BUILD / 'fusion-suit.json', {})
    version = str(precision.get('version') or '') if isinstance(precision, dict) else ''
    if not (ROOT / 'cad' / 'fusion' / 'check_source_parts.py').is_file():
        return 'installed', version, 'C1 editable-source proof checker is unavailable.'
    exports = [path for path in (ROOT / 'cad' / 'fusion' / 'C1').glob('C1-*') if path.is_file()]
    try:
        if not exports or precision_path.stat().st_mtime_ns < max(path.stat().st_mtime_ns for path in exports):
            return 'installed', version, 'Fusion precision evidence predates a C1 editable-source export.'
    except OSError:
        return 'installed', version, 'Fusion precision evidence or C1 source exports are unavailable.'
    proof_report = run_dir / 'fusion-source-proofs.json'
    try:
        command(engineering_python(), ROOT / 'cad' / 'fusion' / 'check_source_parts.py',
                '--json-out', proof_report, timeout=180)
        proofs = read_json(proof_report, {})
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return 'installed', version, 'C1 editable-source exports are not verified; review the local proof check.'
    verified, detail = fusion_c1_status(exe, precision, proofs, assembly)
    if not verified and isinstance(proofs, dict) and proofs.get('status') == 'PASS':
        detail = f"C1 editable-source proof checks passed for {proofs.get('exportCount')} exports, but {detail[0].lower() + detail[1:]}"
    return ('verified' if verified else 'installed'), version, detail


def verify_tool(tool, exe, run_dir):
    if tool == 'fusion':
        return verify_fusion_c1(exe, run_dir)

    if tool == 'openscad':
        version = version_from(command(exe, '--version'))
        codes = hand_part_codes()
        inventory = ROOT / 'cad' / 'hand' / 'parts'
        missing = []
        for name in codes:
            part = inventory / f'{name}.stl'
            try:
                if not part.is_file() or not all(value > 0 for value in stl_dimensions(part)):
                    missing.append(name)
            except (OSError, struct.error, ValueError):
                missing.append(name)
        source = ROOT / 'cad' / 'hand' / 'Rear.scad'
        if not source.is_file() or not codes:
            return 'installed', version, 'OpenSCAD production source or part inventory is unavailable.'
        output = run_dir / 'c1-production-part.stl'
        command(exe, '-D', 'part=1', '-o', output, source)
        dims = stl_dimensions(output)
        if len(dims) != 3 or not all(value > 0 for value in dims):
            raise RuntimeError('OpenSCAD produced an empty or degenerate C1 production part.')
        if missing:
            return 'installed', version, 'OpenSCAD rendered a C1 production part; the production STL inventory is incomplete.'
        return 'verified', version, 'Rendered a C1 OpenSCAD production part and found the complete current source-listed STL inventory.'

    if tool == 'blender':
        output = run_dir / 'coupon.blend'
        command(exe, '--background', '--factory-startup', '--python-exit-code', 1,
                '--python', SMOKE / 'blender_coupon.py', '--', output)
        if output.stat().st_size < 1024:
            raise RuntimeError('Blender did not save a usable scene.')
        version = version_from(command(exe, '--version'))
        if version != '5.3.1':
            return 'installed', version, 'Blender coupon smoke passed, but the C1 render target is Blender 5.3.1.'
        return 'verified', version, 'Blender 5.3.1 modeled the millimeter coupon and saved a scene.'

    if tool == 'prusa':
        source = run_dir / 'c1-production-part.stl'
        version = version_from(command(exe, '--help'))
        if not source.is_file():
            return 'installed', version, 'OpenSCAD C1 production geometry is required for the slicing check.'
        output = run_dir / 'c1-production-part.gcode'
        command(exe, '--export-gcode', '--bed-shape', '0x0,250x0,250x210,0x210',
                '--max-print-height', 210, '--nozzle-diameter', '0.4',
                '--gcode-flavor', 'marlin', '--output', output, source)
        if not re.search(r'^G1 .*\bE\d', output.read_text(encoding='utf-8'), re.MULTILINE):
            raise RuntimeError('Slicer produced no extrusion moves.')
        return 'verified', version, 'Sliced a C1 OpenSCAD production part in the MK3S+ build envelope.'

    version=version_from(command(exe, 'version'))
    verifier = ROOT / 'electronics' / 'c1-harness' / 'verify.py'
    schematic = ROOT / 'electronics' / 'c1-harness' / 'c1-harness.kicad_sch'
    if not verifier.is_file() or not schematic.is_file():
        return 'installed', version, 'KiCad responded. The current C1 plug-harness source was unavailable.'
    output = run_dir / 'c1-harness'
    output.mkdir(parents=True, exist_ok=True)
    summary = command(engineering_python(), verifier, '--cli', exe, '--output-dir', output, timeout=180)
    if 'C1 stock harness verification' not in summary or 'Exported schematic graph matches' not in summary:
        raise RuntimeError('KiCad C1 plug-harness verification did not report a verified graph.')
    return 'verified', version, 'C1 plug-harness ERC and exported connectivity graph passed; physical checks remain pending.'


def check_cad():
    BUILD.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix='cad-', dir=BUILD) as scratch:
        for tool in ('fusion', 'openscad', 'blender', 'prusa', 'kicad'):
            try:
                exe = installed_executable(tool)
                if exe:
                    state, version, detail = verify_tool(tool, exe, Path(scratch))
                else:
                    state, version, detail = 'missing', '', 'No executable was found.'
            except (OSError, RuntimeError, ValueError, struct.error, subprocess.TimeoutExpired) as error:
                state, version, detail = 'failed', '', 'Smoke check failed. See the terminal output.'
                print(f'{tool}: {error}', file=sys.stderr)
            rows.append(dict(id=tool, state=state, version=version, detail=detail))
    report = dict(checkedAt=timestamp(), rows=rows)
    write_json(CAD_REPORT, report)
    return report


def local_files():
    roots = ('cad', 'electronics', 'firmware', 'prints', 'fit', 'output', 'outputs', 'jarvis', 'costs', 'docs', 'tools')
    try:
        files = command('git', '-c', 'core.quotepath=false', 'ls-files', '-z', '--', *roots)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return []
    return sorted(path for path in set(files.strip('\n').split('\0'))
                  if path and not Path(path).name.startswith('.') and (ROOT / path).is_file()
                  and not (ROOT / path).is_symlink())


class WorkbenchHTTPServer(ThreadingHTTPServer):
    # A single uncached model load fetches the module tree, multiple large
    # meshes, a photograph and the thumbnail sheets. Windows can reject
    # new requests before the default queue of five is serviced.
    request_queue_size = 128


class WorkbenchHandler(WorkshopRoutes, SimpleHTTPRequestHandler):
    now = staticmethod(timestamp)
    save_data = staticmethod(write_json)
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".mjs": "text/javascript",
        ".js": "text/javascript",
        ".glb": "model/gltf-binary",
        ".stl": "model/stl",
        ".3mf": "model/3mf",
        ".md": "text/plain; charset=utf-8",
        ".woff2": "font/woff2",
    }

    def end_headers(self):
        if urlsplit(self.path).path.startswith("/project-file/") and Path(urlsplit(self.path).path).suffix.lower() in {
                ".3mf", ".stl", ".xlsx", ".zip", ".step", ".f3d", ".dxf", ".scad", ".kicad_sch", ".kicad_pcb"}:
            self.send_header("Content-Disposition", "attachment")
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)
        return None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DASHBOARD), **kwargs)

    def do_GET(self):
        if not self.loopback_host():
            self.send_error(403, 'Use a localhost address')
            return
        if self.handle_workshop():
            return
        if urlsplit(self.path).path == '/api/workbench':
            body = json.dumps({
                'cad': read_json(CAD_REPORT),
                'mcp': read_json(MCP_REPORT),
                'files': local_files(),
            }).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def do_HEAD(self):
        if not self.loopback_host():
            self.send_error(403, 'Use a localhost address')
            return
        if not self.handle_workshop():
            super().do_HEAD()

    def loopback_host(self):
        host = self.headers.get('Host', '').lower()
        return host in (f'localhost:{self.server.server_port}', f'127.0.0.1:{self.server.server_port}')

    def translate_path(self, path):
        decoded = unquote(urlsplit(path).path)
        if decoded.startswith('/project-file/'):
            relative = decoded.removeprefix('/project-file/')
            if relative in local_files():
                target = (ROOT / relative).resolve()
                if target.is_relative_to(ROOT / Path(relative).parts[0]):
                    return str(target)
        return super().translate_path(path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'serve'))
    parser.add_argument('--port', type=int, default=48046)
    args = parser.parse_args()
    if args.action == 'check':
        report = check_cad()
        print(json.dumps(report, indent=2))
        raise SystemExit(any(row['state'] in ('missing', 'failed') for row in report['rows']))
    with WorkbenchHTTPServer(('127.0.0.1', args.port), WorkbenchHandler) as server:
        print(f'Suit Workbench is running at http://127.0.0.1:{args.port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
