"""Run the local dashboard and verify the Mark 46 desktop toolchain."""

import argparse
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit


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
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        json.dump(value, handle, indent=2)
    try:
        temporary.replace(path)
    finally:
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
    return [round(max(axis) - min(axis), 3) for axis in zip(*vertices)]


def verify_tool(tool, exe, run_dir):
    if tool == 'fusion':
        evidence = read_json(BUILD / 'fusion.json', {})
        stl = BUILD / 'fusion-coupon.stl'
        if evidence.get('dimensions') == [60, 26, 6] and stl.is_file() and stl_dimensions(stl) == [60, 26, 6]:
            current = Path(evidence.get('executable') or '') == exe
            state = 'verified' if current else 'installed'
            return state, evidence.get('version', ''), (
                'In-app solid and STL export passed.' if state == 'verified' else 'Run the Fusion smoke script for this installed build.'
            )
        return 'installed', '', 'Run Mark46Smoke in Fusion to verify modeling and STL export.'

    if tool == 'openscad':
        output = run_dir / 'coupon.stl'
        command(exe, '-o', output, SMOKE / 'coupon.scad')
        if stl_dimensions(output) != [60, 26, 6]:
            raise RuntimeError('OpenSCAD STL dimensions did not match the 60 × 26 × 6 mm coupon.')
        return 'verified', version_from(command(exe, '--version')), 'Rendered the 60 mm coupon to STL.'

    if tool == 'blender':
        output = run_dir / 'coupon.blend'
        command(exe, '--background', '--factory-startup', '--python-exit-code', 1,
                '--python', SMOKE / 'blender_coupon.py', '--', output)
        if output.stat().st_size < 1024:
            raise RuntimeError('Blender did not save a usable scene.')
        return 'verified', version_from(command(exe, '--version')), 'Modeled the millimeter coupon and saved a Blender scene.'

    if tool == 'prusa':
        source = run_dir / 'coupon.stl'
        version = version_from(command(exe, '--help'))
        if not source.is_file():
            return 'installed', version, 'OpenSCAD STL export is required for the slicing check.'
        output = run_dir / 'coupon.gcode'
        command(exe, '--export-gcode', '--bed-shape', '0x0,250x0,250x210,0x210',
                '--max-print-height', 210, '--nozzle-diameter', '0.4',
                '--gcode-flavor', 'marlin', '--output', output, source)
        if not re.search(r'^G1 .*\bE\d', output.read_text(encoding='utf-8'), re.MULTILINE):
            raise RuntimeError('Slicer produced no extrusion moves.')
        return 'verified', version, 'Sliced the coupon in the MK3S+ build envelope.'

    return 'verified', version_from(command(exe, 'version')), 'KiCad CLI responded.'


def check_cad():
    BUILD.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix='cad-', dir=BUILD) as scratch:
        for tool in ('fusion', 'openscad', 'blender', 'prusa', 'kicad'):
            exe = installed_executable(tool)
            if not exe:
                state, version, detail = 'missing', '', 'No executable was found.'
            else:
                try:
                    state, version, detail = verify_tool(tool, exe, Path(scratch))
                except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                    state, version, detail = 'failed', '', 'Smoke check failed. See the terminal output.'
                    print(f'{tool}: {error}', file=sys.stderr)
            rows.append(dict(id=tool, state=state, version=version, detail=detail))
    report = dict(checkedAt=timestamp(), rows=rows)
    write_json(CAD_REPORT, report)
    return report


def local_files():
    roots = ('cad', 'electronics', 'firmware', 'prints', 'fit', 'output', 'outputs')
    try:
        files = command('git', '-c', 'core.quotepath=false', 'ls-files', '-z', '--', *roots)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return []
    return sorted(path for path in set(files.strip('\n').split('\0')) if path and (ROOT / path).is_file())


class WorkbenchHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DASHBOARD), **kwargs)

    def do_GET(self):
        if not self.loopback_host():
            self.send_error(403, 'Use a localhost address')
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
        super().do_HEAD()

    def loopback_host(self):
        return self.headers.get('Host', '').lower().partition(':')[0] in ('localhost', '127.0.0.1')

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
    with ThreadingHTTPServer(('127.0.0.1', args.port), WorkbenchHandler) as server:
        print(f'Mark 46 Workbench is running at http://127.0.0.1:{args.port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
