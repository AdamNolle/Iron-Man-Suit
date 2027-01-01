"""Recessed, print-safe service marks for the lower armor panels.

Coordinates are local UV millimeters from each first-pass panel chart. The
relief pen clips every command to the pierced outline and keeps all fastening,
vent and edge clearances. Mark 43 favors long swept panel breaks; Mark 46 uses
shorter stepped fields and compact cooling details.
"""


SKIP = {
    "T09", "T15", "T16", "T18",
    "K02", "K03", "K12",
    "L04", "L05", "L07", "L09", "L13", "L14",
    "O11", "O14",
}


def _frame(pen):
    x0, y0, x1, y1 = pen.shape.bounds
    return x0, y0, x1-x0, y1-y0


def _pt(box, u, v):
    x, y, w, h = box
    return x + u*w, y + v*h


def _path(pen, points, width=1.55, depth=.38, label="Panel break"):
    box = _frame(pen)
    pen.line([_pt(box, u, v) for u, v in points], width, depth, label)


def _cell(pen, points, depth=.34, label="Stepped inset"):
    box = _frame(pen)
    pen.cell([_pt(box, u, v) for u, v in points], depth, label)


def _slots(pen, u, v, length, count, pitch=4.4, angle=0, width=1.7):
    box = _frame(pen)
    x, y = _pt(box, u, v)
    pen.slots(x, y, length, count, pitch, angle, width)


def _bolts(pen, points, radius=3.7, angle=30):
    box = _frame(pen)
    for u, v in points:
        x, y = _pt(box, u, v)
        pen.bolt(x, y, radius, angle)


def _thigh(pen):
    c = pen.code
    classic = pen.mark != "46"
    if c=="T03":
        pen.line([(-141,96),(-112,122),(-103,168),(-100,201)],1.8,.38,"Medial return")
        pen.slots(-115,158,19,4,pitch=4.2,angle=129,width=1.6)
        pen.bolt(-116,103,4.3,30)
    if c=="T05":
        pen.line([(-5,-86),(27,-68),(49,-45),(78,-33),(101,-36),(117,-51),(113,-88)],1.82,.41,"Hip perimeter")
        pen.line([(6,-94),(49,-73),(71,-50),(97,-48)],1.4,.36)
        pen.slots(93,-56,18,4,pitch=4.4,angle=21,width=1.7)
        pen.bolt(103,-87,4.0,30)
    if c=="T06":
        pen.line([(9,-124),(33,-110),(65,-97),(91,-83)],1.52,.32,"Upper rim")
    if c=="T17":
        pen.line([(-62,-129),(-40,-105),(-26,-101)],1.56,.35)
        pen.slots(-41,-119,13,3,pitch=4.2,angle=38,width=1.7)
    if c=="T19":
        pen.line([(134,-98),(152,-67),(177,-69),(204,-110)],1.62,.4)
        pen.bolt(182,-84,3.6,30)
    if c.startswith("T10"):
        if classic:
            _path(pen, [(.21,.10),(.33,.22),(.42,.43),(.47,.69),(.61,.91)], 1.75,.41,"Quad sweep")
            _path(pen, [(.13,.20),(.24,.31),(.31,.50),(.36,.72)], 1.32,.32,"Inner quad return")
            _cell(pen, [(.57,.20),(.70,.16),(.79,.23),(.75,.30),(.63,.30)], .34,"Quad heel inset")
            _slots(pen,.70,.72,13,3,4.1,angle=68,width=1.55)
        else:
            _path(pen, [(.19,.12),(.34,.22),(.44,.40),(.49,.64),(.63,.88)], 1.9,.44,"Quad service spine")
            _path(pen, [(.28,.10),(.41,.25),(.52,.43),(.57,.61)], 1.42,.34,"Quad inner facet")
            _cell(pen, [(.60,.23),(.72,.19),(.81,.27),(.77,.34),(.66,.32)], .37,"Stepped quad pocket")
            _slots(pen,.70,.70,14,4,4.1,angle=72,width=1.7)
            _bolts(pen,[(.26,.16),(.73,.85)],3.6)
        return
    if c.startswith("T11"):
        _path(pen,[(.24,.07),(.40,.24),(.49,.49),(.59,.73),(.78,.93)],1.55,.35,"Channel edge")
        _path(pen,[(.35,.11),(.51,.33),(.61,.59),(.78,.78)],1.25,.31,"Channel return")
        _slots(pen,.68,.63,12,3,4.0,angle=58 if classic else 65,width=1.5)
        return
    if c.startswith("T01") or c in {"T07","T08"}:
        if classic:
            _path(pen,[(.14,.18),(.28,.25),(.47,.28),(.67,.42),(.78,.64)],1.65,.37,"Rear shell break")
            _path(pen,[(.20,.36),(.37,.42),(.54,.50),(.67,.67)],1.28,.31,"Rear lower return")
            _cell(pen,[(.35,.68),(.49,.62),(.62,.70),(.57,.78),(.42,.79)],.32,"Rear panel pocket")
        else:
            _path(pen,[(.16,.15),(.31,.24),(.50,.26),(.70,.41),(.82,.59)],1.72,.40,"Rear shell break")
            _path(pen,[(.23,.34),(.41,.39),(.58,.49),(.70,.66)],1.35,.32,"Rear lower return")
            _slots(pen,.62,.76,12,3,4.0,angle=-24,width=1.55)
            _bolts(pen,[(.31,.23)],3.6)
        return
    if c.startswith("T02"):
        _path(pen,[(.22,.08),(.38,.24),(.43,.48),(.58,.73),(.75,.94)],1.72,.40,"Lateral rail crease")
        _path(pen,[(.34,.12),(.50,.31),(.55,.48)],1.3,.31,"Rail inner return")
        _slots(pen,.64,.67,12,3,4.1,angle=58 if classic else 63,width=1.55)
        return
    if c == "T04":
        _path(pen,[(.23,.10),(.40,.26),(.54,.51),(.73,.78),(.79,.93)],1.65,.37,"Upper track seam")
        _cell(pen,[(.25,.62),(.39,.57),(.48,.64),(.42,.71),(.30,.71)],.33,"Track pocket")
    elif c == "T12":
        _path(pen,[(.18,.09),(.39,.26),(.53,.47),(.72,.72),(.82,.91)],1.4,.34,"Rib root seam")
        _slots(pen,.55,.47,10,3,3.8,angle=52,width=1.48)
    elif c == "T13":
        _path(pen,[(.14,.30),(.32,.19),(.58,.17),(.84,.32)],1.55,.36,"Knee return facet")
        _path(pen,[(.24,.66),(.46,.57),(.70,.60),(.84,.72)],1.3,.31,"Knee return edge")
    elif c == "T14":
        _path(pen,[(.20,.15),(.36,.29),(.53,.48),(.67,.72),(.78,.89)],1.5,.34,"Inner sweep seam")
        _cell(pen,[(.30,.58),(.40,.52),(.52,.59),(.47,.68),(.36,.67)],.31,"Inner sweep pocket")


def _knee(pen):
    c = pen.code
    classic = pen.mark != "46"
    if c == "K01":
        for s in (-1,1):
            pen.line([(s*39,51),(s*62,23),(s*68,7),(s*60,-15),
                      (s*30,-54),(s*22,-65)],1.8,.48,"Side carrier reveal")
            pen.line([(s*58,25),(s*61,7),(s*46,-22)],1.38,.32,"Knee return")
            pen.bolt(s*73,4,3.1)
    elif c == "K10":
        if classic:
            for z in (37,44):
                pen.line([(-41,z-12),(-30,z),(30,z),(41,z-12)],2.1,.46,"Top sill")
        for s in (-1,1):
            pen.line([(s*36,37),(s*49,12),(s*47,-9),(s*28,-38)],
                     1.8,.41,"Knee frame relief")
            pen.slots(s*48,9,9,3,pitch=4.1,angle=-s*29,width=1.9)
    elif c == "K11":
        levels=(-9.,-20.,-31.) if classic else (7.,-6.,-19.)
        for i,z in enumerate(levels):
            w=(30.-5.*i) if classic else (27.-3.*i)
            pen.raised([(-w+4,z+4.),(-.56*w,z),(.56*w,z),(w-4,z+4.)],7.4,1.79,2.06,"Integral knee louver")
            y=z-5.68
            pen.line([(-w+3,y+4.),(-.56*w,y),(.56*w,y),(w-3,y+4.)],1.7,.40,"Blade shadow")
        if classic:
            pen.line([(-33,13),(-26,23),(26,23),(33,13)],1.52,.4,"Knee upper return")
        else:
            pen.line([(0,45),(0,21)],2.12,.45,"Knee peak")
            for s in (-1,1):
                pen.line([(s*12,39),(s*21,31),(s*24,19)],1.65,.38,"Shoulder dart")
            pen.line([(-15,-33),(-10,-38),(10,-38),(15,-33)],2.1,.44,"Knee fluting")


def _shin(pen):
    c = pen.code
    classic = pen.mark != "46"
    if c.startswith("L10"):
        if classic:
            _path(pen,[(.18,.10),(.33,.20),(.44,.39),(.49,.62),(.60,.88)],1.75,.41,"Greave center sweep")
            _path(pen,[(.12,.35),(.26,.39),(.37,.52)],1.32,.31,"Medial guard return")
            _cell(pen,[(.57,.20),(.72,.15),(.82,.22),(.77,.31),(.63,.31)],.34,"Greave service pocket")
            _slots(pen,.70,.68,14,3,4.1,angle=70,width=1.55)
        else:
            _path(pen,[(.20,.12),(.35,.23),(.45,.41),(.49,.62),(.61,.88)],1.8,.43,"Greave keel seam")
            _path(pen,[(.31,.14),(.45,.29),(.56,.47),(.67,.55)],1.38,.33,"Outer guard facet")
            _cell(pen,[(.62,.23),(.76,.18),(.83,.25),(.78,.34),(.66,.33)],.36,"Shin service inset")
            _slots(pen,.73,.68,14,4,4.0,angle=68,width=1.7)
        return
    if c.startswith("L01") or c.startswith("L02"):
        if c.startswith("L01"):
            _path(pen,[(.18,.13),(.34,.20),(.48,.34),(.58,.59),(.75,.84)],1.62,.37,"Calf shell sweep")
            _path(pen,[(.21,.38),(.34,.44),(.49,.57),(.57,.70)],1.28,.31,"Calf return")
            _slots(pen,.69,.56,13,3,4.0,angle=60 if classic else 64,width=1.55)
        else:
            _path(pen,[(.26,.10),(.41,.28),(.51,.49),(.63,.71),(.73,.91)],1.6,.37,"Boot spine rail")
            _path(pen,[(.18,.67),(.35,.60),(.50,.62),(.68,.73)],1.24,.30,"Boot spine return")
        return
    if c == "L03":
        _path(pen,[(.18,.17),(.34,.25),(.52,.31),(.72,.46),(.81,.67)],1.52,.35,"Tendon edge")
        _slots(pen,.65,.71,11,3,3.9,angle=47 if classic else 54,width=1.5)
    elif c == "L06":
        _path(pen,[(.15,.55),(.31,.43),(.49,.40),(.68,.46),(.84,.59)],1.52,.35,"Calf bell step")
        _path(pen,[(.26,.67),(.44,.59),(.62,.61),(.75,.69)],1.2,.29,"Bell lower return")
    elif c == "L08":
        _path(pen,[(.14,.63),(.33,.73),(.54,.75),(.75,.67),(.86,.53)],1.45,.32,"Ankle cuff edge")
        _slots(pen,.52,.37,11,2,3.8,angle=0,width=1.4)
    elif c == "L11":
        if classic:
            _path(pen,[(.18,.10),(.30,.29),(.42,.48),(.50,.72),(.64,.91)],1.32,.31,"Tibial centerline")
            _path(pen,[(.36,.12),(.48,.32),(.59,.51),(.69,.72)],1.15,.28,"Tibial flank")
        else:
            _path(pen,[(.27,.12),(.39,.31),(.48,.51),(.57,.73),(.69,.88)],1.35,.32,"Tibial centerline")
            _path(pen,[(.18,.30),(.31,.42),(.40,.60)],1.15,.28,"Tibial flank")
    elif c == "L12":
        if classic:
            _path(pen,[(.20,.12),(.34,.26),(.51,.47),(.66,.69),(.79,.88)],1.42,.33,"Greave blade edge")
            _path(pen,[(.25,.76),(.43,.68),(.60,.69),(.77,.78)],1.2,.29,"Blade return")
            _bolts(pen,[(.31,.22),(.71,.83)],3.6)
        else:
            _path(pen,[(.18,.13),(.35,.28),(.53,.47),(.67,.67),(.82,.86)],1.48,.35,"Greave blade edge")
            _path(pen,[(.24,.75),(.43,.67),(.62,.70),(.78,.79)],1.22,.30,"Blade return")
            _slots(pen,.62,.43,10,3,3.8,angle=54,width=1.5)


def _boot(pen):
    c = pen.code
    classic = pen.mark != "46"
    if c == "O01":
        if classic:
            _path(pen,[(.19,.24),(.30,.35),(.44,.43),(.50,.56),(.56,.43),(.72,.34),(.82,.24)],1.7,.40,"Toe cap crown")
            _path(pen,[(.25,.15),(.39,.24),(.50,.30),(.61,.24),(.75,.15)],1.35,.32,"Toe cap return")
            _slots(pen,.50,.72,14,3,4.0,angle=0,width=1.55)
            _bolts(pen,[(.30,.29),(.70,.29)],3.6)
        else:
            _path(pen,[(.18,.26),(.32,.37),(.45,.42),(.50,.55),(.57,.42),(.73,.34),(.83,.24)],1.8,.42,"Toe armor crown")
            _path(pen,[(.24,.15),(.39,.25),(.50,.29),(.62,.23),(.77,.14)],1.4,.34,"Toe armor return")
            _cell(pen,[(.39,.58),(.48,.62),(.58,.57),(.62,.65),(.51,.72),(.41,.67)],.35,"Toe vent pocket")
            _slots(pen,.51,.80,13,3,4.0,angle=0,width=1.55)
        return
    if c == "O02":
        _path(pen,[(.20,.20),(.33,.32),(.50,.37),(.67,.31),(.80,.20)],1.45,.34,"Toe bezel inner line")
        _path(pen,[(.27,.14),(.41,.23),(.58,.24),(.72,.15)],1.15,.28,"Bezel return")
        return
    if c == "O13":
        for flip in (False,True):
            def trace(line):
                return [(1.-x if flip else x,y) for x,y in line]
            _path(pen,trace([(.04,.34),(.085,.49),(.22,.49),(.29,.68)]),1.64,.39,"Toe return shoulder")
            _path(pen,trace([(.13,.20),(.24,.28),(.30,.48)]),1.34,.35,"Toe corner rebate")
            _bolts(pen,trace([(.078,.29)]),3.3)
        return
    if c == "O03":
        if classic:
            _path(pen,[(.18,.20),(.34,.27),(.44,.43),(.50,.67),(.56,.43),(.68,.30),(.82,.22)],1.65,.38,"Lace shield keel")
            _path(pen,[(.28,.58),(.40,.64),(.50,.74),(.60,.64),(.72,.57)],1.25,.30,"Lace shield return")
            _slots(pen,.50,.35,12,3,4.0,angle=0,width=1.5)
        else:
            _path(pen,[(.16,.22),(.33,.30),(.43,.46),(.50,.65),(.58,.43),(.70,.31),(.84,.20)],1.72,.40,"Lace shield keel")
            _path(pen,[(.23,.59),(.39,.66),(.50,.75),(.63,.63),(.77,.56)],1.3,.32,"Lace shield return")
            _cell(pen,[(.38,.37),(.46,.42),(.54,.39),(.61,.46),(.53,.51),(.43,.49)],.32,"Tongue access pocket")
        return
    if c == "O04":
        _path(pen,[(.20,.24),(.36,.33),(.50,.36),(.64,.31),(.80,.22)],1.42,.33,"Instep step edge")
        _slots(pen,.50,.66,12,2,3.8,angle=0,width=1.45)
        return
    if c == "O05":
        _path(pen,[(.19,.55),(.35,.42),(.50,.37),(.65,.43),(.81,.55)],1.35,.31,"Lace band crown")
        return
    if c == "O06":
        if classic:
            _path(pen,[(.13,.38),(.28,.28),(.43,.25),(.50,.31),(.57,.25),(.74,.28),(.87,.39)],1.58,.36,"Heel counter seam")
            _path(pen,[(.22,.65),(.38,.72),(.50,.74),(.64,.71),(.79,.63)],1.28,.30,"Heel return")
            _slots(pen,.50,.49,13,3,4.0,angle=0,width=1.5)
        else:
            _path(pen,[(.12,.40),(.27,.29),(.43,.26),(.50,.32),(.58,.25),(.75,.29),(.88,.40)],1.65,.38,"Heel counter seam")
            _path(pen,[(.19,.63),(.36,.71),(.50,.74),(.65,.70),(.82,.61)],1.32,.31,"Heel return")
            _cell(pen,[(.37,.43),(.44,.39),(.56,.40),(.63,.47),(.55,.53),(.43,.52)],.34,"Heel service inset")


def layout(piece, pen):
    """Add only broad, visible lower-shell marks; keep joints and interfaces bare."""
    if piece.finish == "Ice" or piece.region not in {"Thighs", "Knees", "Shins", "Boots"}:
        return
    if pen.code in SKIP or pen.shape.area < 640:
        return
    if piece.region == "Thighs":
        _thigh(pen)
    elif piece.region == "Knees":
        _knee(pen)
    elif piece.region == "Shins":
        _shin(pen)
    elif piece.region == "Boots":
        _boot(pen)
