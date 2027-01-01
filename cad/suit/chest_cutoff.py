"""Check the C1 chest's independent bib and print a connector fit record."""
from argparse import ArgumentParser
from itertools import product
from dataclasses import dataclass
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import trimesh

from assembly import assembly, movement
from banks import BANK_SIZE, FLOOR, support_frames
from check_assembly import overlaps, solid
from controls import cord_mesh
from entry import WORN
from escape import section
from fitting import OUT, ROOT, SIDES
from geometry import BOTH, MARKS
from paper import BOLD, BOOK, COOL, INK, MIST, RULE, SOFT, W, Book
from plug_lights import chest_links, power_link
from stitches import segment_probe

DISTANCE_CAP = 12.
COLLISION_VOLUME = .01
PEEL = tuple(range(0, 421, 5))


@dataclass(frozen=True)
class Gauge:
    name: str
    body: object
    bounds: np.ndarray

    @classmethod
    def from_solid(cls, name, body):
        return cls(name, body, np.asarray(body.bounding_box()).reshape(2, 3))


def move(gauge, offset):
    return Gauge(gauge.name, gauge.body.translate(offset), gauge.bounds+offset)


def sweep(movers, stationary, offset, stations):
    """Record the exact intersections and closest sampled pair for one motion."""
    nearest = dict(gapMm=DISTANCE_CAP, moving=None, fixed=None, stationMm=None)
    hits = {}
    for station in stations:
        for part in movers:
            advanced = move(part, station*offset)
            for stay in stationary:
                gap = np.maximum(advanced.bounds[0]-stay.bounds[1],
                                 stay.bounds[0]-advanced.bounds[1])
                if np.max(gap) > DISTANCE_CAP:
                    continue
                actual = float(advanced.body.min_gap(stay.body, DISTANCE_CAP))
                if actual < nearest['gapMm']:
                    nearest = dict(gapMm=actual, moving=part.name, fixed=stay.name,
                                   stationMm=int(station))
                if actual < .00001:
                    volume = float(overlaps(advanced.body, stay.body))
                    if volume > COLLISION_VOLUME:
                        hit = hits.setdefault((part.name, stay.name),
                                              dict(moving=part.name, fixed=stay.name,
                                                   firstMm=int(station), volumeMm3=0.))
                        hit['volumeMm3'] = round(max(volume, hit['volumeMm3']), 5)
    nearest['gapMm'] = round(nearest['gapMm'], 3)
    return dict(minimum=nearest, overlaps=list(hits.values()), stations=len(stations),
                passed=not hits and nearest['gapMm']>0.)


def plug_boxes(reg, plug, fingers, sign=0):
    placement, _ = support_frames(reg, sign)
    face = BANK_SIZE[1]/2
    height = FLOOR+BANK_SIZE[2]/2+2.
    result = []
    for name, measures in (('USB plug',plug),('Finger grip',fingers)):
        width, thickness, length = measures
        # Order here follows the bank's lateral, axial and normal axes.
        mesh = trimesh.creation.box((width,length,thickness))
        mesh.apply_translation((0.,face+length/2+.2,height))
        mesh.apply_transform(placement)
        result.append(Gauge.from_solid(name,solid(mesh)))
    return result, placement[:3,1]


def connector_access(reg, envelopes, *, withdrawal=20, approach=180):
    """Screen the current printed access for multiple USB and grip envelopes."""
    torso={"Chest","Entry","Abdomen","Back","Power","Reactor","Helmet"}
    arms={"Shoulders","Upper arms","Elbows","Forearms","Hands"}
    printed={p.id:p for p in reg.parts.values() if p.printable and p.region in (torso|arms)}
    fixed={key:Gauge.from_solid(key,solid(p.mesh)) for key,p in printed.items()}
    withdraw_stations=tuple(range(withdrawal+1))
    right_stations=tuple(range(0,approach,2))+(approach,)
    scenarios=[]
    for plug,fingers in envelopes:
        plug,fingers=valid_size(plug),valid_size(fingers)
        if len(plug)!=3 or len(fingers)!=3:
            raise ValueError("Each access envelope requires width, thickness and projecting length")
        marks={}
        for mark in MARKS:
            present={key:p for key,p in printed.items() if p.mark in (BOTH,mark)}
            closed=[fixed[key] for key in present]
            peeled=[fixed[key] for key,p in present.items() if p.region in torso and section(p)!="chest"]
            gauges,axis=plug_boxes(reg,plug,fingers)
            rows=dict(
                chestFromRight=sweep(gauges[-1:],closed,np.array([-1.,0.,0.]),right_stations),
                chestClosed=sweep(gauges,closed,axis,withdraw_stations),
                chestPeeled=sweep(gauges,peeled,axis,withdraw_stations))
            for sign,side in SIDES.items():
                sleeve=[fixed[key] for key,p in present.items()
                        if p.side==side and p.region in ("Forearms","Hands")]
                gauges,axis=plug_boxes(reg,plug,fingers,sign)
                rows[side+"Forearm"]=sweep(gauges,sleeve,axis,withdraw_stations)
            marks[mark]=rows
        scenarios.append(dict(plugMm=plug,gripMm=fingers,marks=marks))
    return dict(scenarios=scenarios,withdrawalMm=withdrawal,rightApproachMm=approach,
                clearanceCapMm=DISTANCE_CAP,physicalAcceptance="pending",
                limits="Straight provisional or measured envelope trials at neutral. Chest approach is a right-side "
                       "finger box and forearm trials begin seated at each plug. Whole-hand access, fabrics, "
                       "wearer motion, button travel and plug retention require a physical check.")


def bib_set(reg, cable_diameter):
    keys = dict.fromkeys((*WORN,'C-Q01','C-Q02','C-Q05','C-Q09'))
    fixed = [Gauge.from_solid(key,solid(reg.parts[key].mesh)) for key in keys]
    links = (power_link(reg,'C','',300), *chest_links(reg,150,23.8))
    for link in links:
        route = np.asarray(link.route[0])
        for index,(a,b) in enumerate(zip(route[:-1],route[1:]),1):
            probe = segment_probe(a,b,cable_diameter)
            fixed.append(Gauge.from_solid(f'{link.key} lead span {index}',probe))
    return fixed


def analyze(reg, plug=(18.,12.,29.), fingers=(24.,18.,22.), cable=4.2, withdrawal=20):
    withdraw_stations = tuple(range(withdrawal+1))
    retained = bib_set(reg,cable)
    plug_gauges, out = plug_boxes(reg,plug,fingers)
    backdrop = list(reg.parts.values())
    report = {}
    for mark in MARKS:
        variant = [p for p in backdrop if p.mark in (BOTH,mark)]
        front = [Gauge.from_solid(p.id,solid(p.mesh)) for p in variant
                 if section(p)=='chest']
        coat = retained+plug_gauges
        removal = sweep(front,coat,np.array([0.,-1.,0.]),PEEL)
        cases = {}
        ends = (0.,reg.fit.a['rear_open_degrees'])
        for left,right in product(ends,repeat=2):
            for abdominal_shift in (0.,4.):
                keep = []
                for p in variant:
                    if section(p)=='chest' or p.id in ('C-Q05',):continue
                    if not p.printable and p.mount not in ('cell','lighting','cord','web-end'):continue
                    mesh = p.mesh
                    wing = left if p.side=='left' else right
                    if p.movement=='cord':
                        mesh = cord_mesh(reg.fit,p,wing)
                    elif p.movement=='wing':
                        mesh = p.mesh.copy().apply_transform(movement(reg,p,wing))
                    gauge = Gauge.from_solid(p.id,solid(mesh))
                    if p.region=='Abdomen' and abdominal_shift:
                        mid = p.mesh.bounds.mean(axis=0)
                        radial = np.asarray([mid[0],mid[1],0.])
                        radius = np.linalg.norm(radial)
                        if radius>1.:
                            gauge = move(gauge,-abdominal_shift*radial/radius)
                    keep.append(gauge)
                keep.extend(move(p,np.array([0.,-420.,0.])) for p in front)
                name = f'Left {left:g}°, right {right:g}°, abdomen inset {abdominal_shift:g} mm'
                cases[name] = sweep(plug_gauges,keep,out,withdraw_stations)
        report[mark] = dict(frontRemoval=removal,plugWithdrawal=cases)
    return dict(revision='C1', clearanceCapMm=DISTANCE_CAP, plugWidthThicknessLengthMm=plug,
                fingerGripWidthThicknessLengthMm=fingers, cableGaugeDiameterMm=cable,
                plugWithdrawalMm=withdrawal, frontPeelMm=PEEL[-1], marks=report,
                physicalAcceptance='pending',
                passed=all(v['frontRemoval']['passed'] and all(q['passed'] for q in v['plugWithdrawal'].values())
                           for v in report.values()))


def field(book, y, label, end=W-13):
    book.txt(13,y,label,10,BOOK,INK)
    book.line(117,y+1,end,y+1,.22,RULE)


def pdf(report, path):
    book = Book(path,'Chest lighting cutoff and inspection','C1 chest lighting')
    book.start('01 / Manual cutoff', 'Reach the chest power plug',
               'Keep the bank, dock and both lamps together on the soft bib. '
               'Repeat on the Mark 43 and Mark 46 outer shells.')
    y = book.para(13,51,'1. With a helper and no live power, install the real parts. Keep the USB '
                  'head clear of fabric. Mark the pocket opening with a contrasting cloth tab. '
                  'Expose the molded plug body and the bank end face.',W-26,10.4,4.8)
    y = book.para(13,y+6,'2. With the shell closed, hold the bank by the pocket. Find the power '
                  'button, then withdraw the USB-A plug by its body straight along the port. Repeat '
                  'standing with gloves and the abdominal band. Test seated only with the hip belt removed.',W-26,10.4,4.8)
    y = book.para(13,y+6,'3. For backup access, have the helper support the front. Peel both lower '
                  'G54 grips, then both upper G53 grips, and take the front straight forward. '
                  'Withdraw the USB-A plug at the exposed bib. During an emergency, open the armor '
                  'first and isolate power once the wearer is clear.',W-26,10.4,4.8)
    book.note(y+4,'Hold if the installed cutoff is out of reach',
              'Keep the chest branch unplugged for closed-torso wear until the wearer can isolate it '
              'comfortably. Repeat the backup with a dead dummy bank and connected original cable. '
              'Reject any contact that lifts the bib, drags a lead or slows a release.',29)
    y+=43
    book.txt(13,y,'SAMPLED CAD CLEARANCE',10,BOLD,COOL)
    rows=[]
    for mark,data in report['marks'].items():
        front=data['frontRemoval']['minimum']['gapMm']
        plug=min(x['minimum']['gapMm'] for x in data['plugWithdrawal'].values())
        rows.append((mark, front, plug))
    for i,(mark,peel,plug) in enumerate(rows):
        at=y+12+i*10
        book.rect(13,at-5,W-26,8,MIST)
        book.txt(15,at,f'Mark {mark}',10,BOLD,INK)
        book.txt(55,at,f'Front away   ≥ {peel:g} mm',10,BOOK,INK)
        book.txt(128,at,f'Plug withdrawal   ≥ {plug:g} mm',10,BOOK,INK)
    book.para(13,y+38,
              f"The front moves in 5 mm steps through 420 mm. The plug and finger gauges withdraw "
              f"{report['plugWithdrawalMm']:g} mm in 1 mm steps. The checking radius is 12 mm. "
              "Verify the actual plug and repeat the physical release.",W-26,9.4,4.5,SOFT)
    book.rect(13,201,W-26,47,MIST)
    book.txt(19,209,'USB-A AT THE OPEN BIB',9,BOLD,COOL)
    book.rect(23,217,54,16,None,COOL,.36)
    book.rect(77,220,25,10,None,INK,.36)
    book.line(102,225,117,225,.32,SOFT)
    book.line(102,233,121,233,.28,COOL)
    book.poly([(118,230),(121,233),(118,236)],COOL,.29)
    book.txt(26,226.6,'Bank outlet',9,BOOK,INK)
    book.txt(78,216.2,'Plug body',9,BOOK,INK)
    book.txt(125,234.3,'Straight withdrawal',9,BOOK,INK)
    book.txt(19,244,'Hold the pocket steady. Keep slack on the cloth side of the opening.',8.8,BOOK,SOFT)
    book.start('02 / Fit record','Measure the parts in hand',
               'Use millimeters. Keep this sheet with the installed bank and its original Flux Belt.')
    labels=(
      'Actual overmold width across the USB head',
      'Actual overmold thickness',
      'Axial depth from outlet face to end of rigid overmold',
      'Additional length to end of strain relief',
      'Measured fully seated USB engagement depth',
      'Axial travel to release contacts completely',
      'Clear width and depth in front of the soft pocket',
      'Finger approach to ON/Standby and plug',
      'Takeoff test with dummy bank still connected',
      'Mark 43 standing + seated cutoff results',
      'Mark 46 standing + seated cutoff results',
      'Helper, date and notes')
    for i,label in enumerate(labels):
        field(book,55+i*12.7,label)
    book.note(213,'Do not count a flexible lead as a grip',
              'Record the exposed molded head dimensions. Include any extra sleeve or releasable '
              'fabric cover in the check. Use the plug body for withdrawal and leave a free cable '
              'loop on the bib. Repeat with both hand approaches when practical.',29)
    book.save()


def valid_size(raw):
    size = tuple(map(float,raw))
    if not all(np.isfinite(x) and x>0 for x in size):
        raise ValueError('Gauge dimensions must be positive and finite')
    return size


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=OUT)
    parser.add_argument('--plug-mm',nargs=3,type=float,metavar=('WIDTH','THICKNESS','LENGTH'),
                        default=(18.,12.,29.))
    parser.add_argument('--finger-mm',nargs=3,type=float,metavar=('WIDTH','THICKNESS','LENGTH'),
                        default=(24.,18.,22.))
    parser.add_argument('--lead-gauge-mm',type=float,default=4.2)
    parser.add_argument('--withdraw-mm',type=int,default=20,help='Checked unplug travel in whole mm')
    parser.add_argument('--base',action='store_true',help='Fast comparison on unengraved panels')
    args = parser.parse_args()
    dest = args.output_dir.resolve()
    if not any(dest.is_relative_to((ROOT/key).resolve()) for key in ('build','private')):
        parser.error('Use a local directory under build/ or private/.')
    if args.withdraw_mm<=0:
        parser.error('Use a positive unplug travel in mm.')
    result = analyze(assembly(detailed=not args.base),valid_size(args.plug_mm),
                     valid_size(args.finger_mm),valid_size((args.lead_gauge_mm,))[0],args.withdraw_mm)
    dest.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest,prefix='.cutoff-') as temp:
        stage = Path(temp)
        pdf(result,stage/'Chest-cutoff.pdf')
        (stage/'Chest-cutoff.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
        for name in ('Chest-cutoff.pdf','Chest-cutoff.json'):
            (stage/name).replace(dest/name)
    print('Chest cutoff mesh check', 'passed' if result['passed'] else 'hold')
    return int(not result['passed'])


if __name__=='__main__':
    raise SystemExit(main())
