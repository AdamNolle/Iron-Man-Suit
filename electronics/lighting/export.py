"""Validate the A0 KiCad files and export manufacturing and assembly copies."""

import argparse
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


PROJECT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = PROJECT.parents[1] / 'build' / 'electronics' / 'export'
FAB_LAYERS = 'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts'
GERBER_EXTENSIONS = {'.gtl', '.gbl', '.gts', '.gbs', '.gto', '.gbo', '.gm1', '.gko', '.gbr'}


def command(cli, *arguments):
    result = subprocess.run([str(cli), *map(str, arguments)], check=False,
                            text=True, encoding='utf-8', errors='replace',
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout, end='')
    result.check_returncode()
    return result.stdout.strip()


def validate_fab_files(directory):
    files = sorted(directory.iterdir())
    gerbers = [file for file in files if file.suffix.lower() in GERBER_EXTENSIONS]
    drills = [file for file in files if file.suffix.lower() == '.drl']
    jobs = [file for file in files if file.suffix.lower() == '.gbrjob']
    separate_drills = any(file.stem.endswith('-NPTH') for file in drills) and any(file.stem.endswith('-PTH') for file in drills)
    if len(gerbers) != 7 or len(drills) != 2 or len(jobs) != 1 or not separate_drills:
        raise RuntimeError('Expected seven Gerbers, a Gerber job and separate plated and nonplated drill files')
    if any(not file.is_file() or file.stat().st_size == 0 for file in files):
        raise RuntimeError('Empty or unexpected fabrication output')
    return files


def export(cli, output):
    if output == PROJECT:
        raise ValueError('Choose a directory for generated copies')
    output.mkdir(parents=True, exist_ok=True)
    sch = PROJECT / 'lighting.kicad_sch'
    pcb = PROJECT / 'lighting.kicad_pcb'
    kicad_version = command(cli, 'version')

    with tempfile.TemporaryDirectory(prefix='lighting-kicad-') as temp:
        staging = Path(temp)
        erc = staging / 'erc.txt'
        drc = staging / 'drc.txt'
        fab = staging / 'fab'
        fab.mkdir()

        command(cli, 'sch', 'erc', '--severity-all', '--exit-code-violations', '--output', erc, sch)
        command(cli, 'pcb', 'drc', '--severity-all', '--exit-code-violations', '--schematic-parity',
                '--output', drc, pcb)
        command(cli, 'sch', 'export', 'pdf', '--output', staging / 'shared-lighting-schematic.pdf', sch)
        command(cli, 'pcb', 'export', 'pdf', '--mode-single', '--black-and-white', '--scale', '2',
                '--layers', 'F.Fab,F.Silkscreen,Edge.Cuts', '--output', staging / 'shared-lighting-assembly.pdf', pcb)
        command(cli, 'pcb', 'export', 'gerbers', '--layers', FAB_LAYERS, '--output', fab, pcb)
        command(cli, 'pcb', 'export', 'drill', '--excellon-units', 'mm', '--excellon-separate-th',
                '--output', fab, pcb)
        command(cli, 'pcb', 'export', 'ipcd356', '--output', staging / 'shared-lighting-netlist.d356', pcb)
        command(cli, 'pcb', 'export', 'dxf', '--mode-single', '--output-units', 'mm', '--drill-shape-opt', '0',
                '--layers', 'Edge.Cuts', '--output', staging / 'shared-lighting-outline.dxf', pcb)
        files = validate_fab_files(fab)

        with zipfile.ZipFile(staging / 'shared-lighting-fabrication-A0.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
            for file in files:
                archive.write(file, arcname=file.name)

        check_report = ['Shared chest and palm lighting A0', f'KiCad CLI {kicad_version}',
                        'Electrical, PCB and schematic parity checks. Physical bring-up is pending.', '',
                        erc.read_text(encoding='utf-8-sig'), drc.read_text(encoding='utf-8-sig')]
        (staging / 'shared-lighting-verification.txt').write_text('\n'.join(check_report), encoding='utf-8')

        for file in staging.glob('shared-lighting-*'):
            shutil.copy2(file, output / file.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', type=Path, default=Path('kicad-cli'), help='KiCad CLI executable')
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT, help='Generated file directory')
    options = parser.parse_args()
    export(options.cli, options.output.resolve())


if __name__ == '__main__':
    main()
