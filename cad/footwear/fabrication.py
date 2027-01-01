"""Build and re-open native PrusaSlicer projects for the TPU footwear study."""
from __future__ import annotations

import argparse
from configparser import ConfigParser
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory



import plates
from slice_batch import discover_slicer, slicer_version


PROFILES = {'sole': {'fill-density':'22%','fill-pattern':'gyroid','perimeters':'4'},
            'straps': {'fill-density':'100%','fill-pattern':'rectilinear','perimeters':'4'},
            'last': {'fill-density':'10%','fill-pattern':'gyroid','perimeters':'3'}}
BASE = {'binary-gcode':'0','arc-fitting':'disabled','support-material':'0','brim-width':'0',
        'top-solid-layers':'5','bottom-solid-layers':'5'}


def new_profile(exe, group, hotend):
    path=plates.SCRATCH/(group+'.ini')
    base=(exe,'--printer-profile','Original Prusa i3 MK3S & MK3S+',
          '--print-profile','0.20mm QUALITY @MK3','--material-profile','Generic PETG')
    flags=[f'--{k}={v}' for k,v in (BASE|PROFILES[group]).items()]
    result=plates.process((*base,*flags,'--threads','1','--save',path))
    if result.returncode or not path.is_file():
        raise ValueError(result.stdout+result.stderr)
    rows=plates.ini_rows(path.read_text(encoding='utf-8-sig'))
    # The CLI can silently substitute its default material if the preset
    # is not enabled in the wizard. Resolve Prusa's installed vendor sheet
    # deterministically and verify the effective reopened project.
    vendor=ConfigParser(interpolation=None,strict=False,delimiters=('=',))
    config=Path(exe).parent/'resources'/'profiles'/'PrusaResearch.ini'
    if not vendor.read(config,encoding='utf-8-sig'):
        raise ValueError('Find the PrusaResearch vendor profile alongside PrusaSlicer')
    def inherited(name):
        preset=dict(vendor['filament:'+name]); parents=preset.pop('inherits','')
        resolved={}
        for parent in parents.split(';'):
            if parent.strip():
                resolved.update(inherited(parent.strip()))
        return resolved | preset
    flex={key:value for key,value in inherited('Generic FLEX').items()
          if not key.startswith('compatible_')}
    rows.update(flex | {'filament_settings_id':'Generic FLEX'})
    rows.update(temperature=str(hotend),first_layer_temperature=str(hotend),filament_retract_lift='0')
    path.write_text(''.join(f'{key} = {value}\n' for key,value in rows.items()),encoding='utf-8')
    assert_profile(path.read_text(encoding='utf-8'),group,hotend)
    return ''.join(f'; {key} = {value}\n' for key,value in rows.items()).encode('utf-8')


def assert_profile(text, group, hotend):
    config=plates.ini_rows(text)
    expected={(k.replace('-','_')): v for k,v in (BASE|PROFILES[group]).items()}
    expected.update(printer_settings_id='Original Prusa i3 MK3S & MK3S+',
                    filament_settings_id='Generic FLEX',filament_type='FLEX',
                    print_settings_id='0.20mm QUALITY @MK3',layer_height='0.2',
                    filament_density='1.22',filament_max_volumetric_speed='1.2',
                    filament_retract_length='0',filament_retract_lift='0',
                    temperature=str(hotend),first_layer_temperature=str(hotend),bed_temperature='50',
                    first_layer_bed_temperature='50',
                    bed_shape='0x0,250x0,250x210,0x210',nozzle_diameter='0.4')
    expected.update(first_layer_speed='20',external_perimeter_speed='25',perimeter_speed='45')
    diffs={key:(want,config.get(key)) for key,want in expected.items()
           if config.get(key,'').strip('"')!=want}
    if diffs:
        raise ValueError(f'Unexpected flexible profile settings {diffs}')
    keys=('printer_settings_id','filament_settings_id','layer_height','nozzle_diameter',
          'filament_type','filament_retract_length','filament_retract_lift','retract_speed',
          'temperature','first_layer_temperature','bed_temperature','first_layer_bed_temperature',
          'filament_max_volumetric_speed','external_perimeter_speed','perimeter_speed','first_layer_speed',
          'travel_speed','extrusion_width','first_layer_extrusion_width','support_material')
    return {k:config.get(k) for k in keys}


def category(name):
    if name.endswith('-sole'):
        return 'sole'
    if name.startswith('last-'):
        return 'last'
    return 'straps'


def queue(parsed, source_root):
    for side, info in parsed.items():
        groups={group:[] for group in PROFILES}
        for name, row in info['parts'].items():
            at=source_root/row['file']
            part=plates.read_part(name,'Common',category(row.get('kind',name)),at,expected=row['sha256'])
            groups[part.region].append(part)
        for group, parts in groups.items():
            for idx, plate in enumerate(plates.plan(parts),start=1):
                plate.id=f'{side}-{group}-{idx:02}'
                yield group, plate


def slice_projects(destination, parsed, hotend, *, only=None):
    """Export signed-by-hash 3MFs and re-slice each, retaining no G-code."""
    package=destination/'TPU-projects'
    package.mkdir(exist_ok=True)
    plates.SCRATCH=package
    exe=discover_slicer()
    plan=[(group,plate) for group,plate in queue(parsed,destination) if not only or plate.id in only]
    profiles={group:new_profile(exe,group,hotend) for group in sorted({group for group,_ in plan})}
    reports=[]
    for group,plate in plan:
        path=package/(plate.id+'.3mf')
        thumb=plates.make_project(path,plate,profiles[group])
        (package/(plate.id+'.png')).write_bytes(thumb)
        with TemporaryDirectory(dir=package,prefix='check-') as temp:
            out=Path(temp)/'estimate.gcode'
            ini=Path(temp)/'effective.ini'
            result=plates.process((exe,'--dont-arrange','--threads','1','--save',ini,'--export-gcode','--output',out,path))
            log=(result.stdout+'\n'+result.stderr).strip()
            if result.returncode or not out.is_file() or not ini.is_file():
                (package/(plate.id+'.log')).write_text(log,encoding='utf-8')
                raise ValueError('PrusaSlicer replay failed for '+plate.id)
            effective=assert_profile(ini.read_text(encoding='utf-8-sig'),group,hotend)
            score=plates.inspect_gcode(out,plate)
            warnings=[line.strip() for line in log.splitlines() if 'warning' in line.lower()]
            score.update(id=plate.id,profile=group,parts=[q.export() for q in plate.items],
                         project=path.relative_to(destination).as_posix(),
                         projectSha256=sha256(path.read_bytes()).hexdigest(),effectiveProfile=effective,
                         slicerWarnings=warnings)
            reports.append(score)
            print(plate.id,'verified',score['filamentGrams'],'g',warnings,flush=True)
    evidence=dict(slicerVersion=slicer_version(exe),hotendC=hotend,projects=reports)
    plates.write_json(package/'evidence.json',evidence)
    return evidence
