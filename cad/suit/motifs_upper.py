"""Recessed service seams and small mechanical details on the upper limb skins."""


def shoulder(pen):
    code = pen.code
    classic = pen.mark == "43"
    if code == "S10A1":
        if classic:
            pen.line([(-37,-12),(-12,1),(9,5),(31,22),(57,29)], 2.2, .46, "Pauldron leading seam")
            pen.line([(-10,-14),(11,-10),(29,4),(49,11)], 1.45, .34, "Pauldron return")
            pen.cell([(26,-30),(40,-25),(61,-30),(65,-39),(56,-43),(36,-36)], .38, "Shoulder inset")
        else:
            pen.line([(-37,-8),(-13,1),(4,18),(27,30),(48,26),(61,36)], 2.25, .47, "Pauldron leading seam")
            pen.line([(0,-14),(19,2),(41,10),(50,8)], 1.5, .37, "Pauldron return")
            pen.cell([(24,-31),(41,-23),(61,-28),(66,-36),(58,-46),(40,-37)], .39, "Shoulder inset")
            pen.slots(52,-14,10,2,pitch=4,angle=149,width=1.5)
    elif code == "S10B1":
        if classic:
            pen.line([(88,61),(100,45),(127,39),(148,26),(164,7),(166,-8)], 2.3, .46, "Outer shoulder seam")
            pen.line([(88,-34),(109,-51),(136,-52),(158,-41),(169,-26)], 1.8, .40, "Lower shoulder return")
            pen.slots(106,21,15,3,pitch=4.5,angle=147,width=1.65)
            pen.bolt(137,-20,radius=4.1,angle=30)
        else:
            pen.line([(90,61),(109,49),(137,49),(164,35),(178,18),(179,0)], 2.5, .49, "Outer shoulder seam")
            pen.line([(91,-39),(112,-57),(138,-56),(160,-43),(168,-21),(167,-10)], 2.2, .46, "Lower shoulder return")
            pen.line([(115,-47),(137,-47),(151,-38)], 1.43, .35, "Lower shoulder inner edge")
            pen.slots(106,21,15,3,pitch=4.7,angle=141,width=1.7)
            pen.bolt(141,-19,radius=4.5,angle=15)
    elif code == "S01":
        pen.line([(-48,-41),(-26,-47),(-8,-46),(18,-37),(43,-45),(76,-73)],1.65,.38,"Skirt sweep")
        pen.slots(-7,-38,12,3,pitch=4,angle=157,width=1.65)
        pen.bolt(-35,-48,3.85,30)
        pen.line([(27,-77),(57,-92),(94,-96),(142,-97),(194,-100)], 1.75, .38, "Pauldron skirt hem")
        pen.slots(179,-87,14,2,pitch=4.2,angle=14,width=1.6)
    elif code == "S02":
        pen.line([(200,-58),(227,-47),(255,-50),(270,-33),(289,-24),(300,-4),(307,27)], 2.35, .46, "Rear pauldron seam")
        pen.line([(214,38),(235,46),(248,59),(264,62),(285,50)], 1.55, .37, "Rear cap return")
        pen.cell([(243,-72),(262,-80),(279,-76),(283,-65),(268,-60),(252,-63)], .36, "Rear cap inset")
        pen.slots(269,19,25,3,pitch=5,angle=55,width=1.75)
        pen.bolt(232,-13,radius=4.2,angle=30)
    elif code == "S03":
        pen.line([(-34,51),(9,74),(73,88),(137,87),(193,78),(225,76)],1.75,.41,"Cap perimeter")
        pen.slots(126,79,14,5,pitch=5,angle=89,width=1.8)
    elif code == "S04":
        pen.line([(-25,-66),(3,-69),(30,-79)],1.3,.31,"Lower lip")
    elif code == "S05":
        pen.slots(254,-69,14,4,pitch=4,angle=151,width=1.46)
    elif code == "S40":
        pen.line([(136,99),(170,104),(188,73),(191,44),(186,16)],1.81,.4,"Shoulder return seam")
        pen.line([(136,68),(158,52),(181,12)],1.59,.36)
        pen.bolt(138,98,4.1,30)
        pen.bolt(187,12,4.1,30)
    elif code == "S41":
        pen.line([(145,84),(171,73),(185,32)],1.45,.35)
        pen.slots(165,81,8,4,pitch=3.6,angle=66,width=1.5)
    elif code == "S44":
        pen.line([(202,358),(211,316),(230,282),(241,301),(249,356)],1.73,.42,"Rear socket parting")
        pen.bolt(244,367,4.5,30)
        pen.slots(231,398,17,5,pitch=5.0,angle=8,width=1.83)
        pen.line([(225,421),(234,428),(249,385)],1.45,.38)
    elif code == "S45":
        pen.line([(216,338),(208,371),(214,395)],1.43,.34)
    elif code == "S11" and classic:
        pen.line([(-34,26),(-13,47),(15,60),(38,64)], 1.5, .36, "Crown key seam")


def biceps(pen):
    code = pen.code
    classic = pen.mark == "43"
    _, low, _, high = pen.shape.bounds
    if code == "U10A2":
        if classic:
            pen.line([(-59,-105),(-47,-114),(-39,-134),(-40,-151),(-32,-179),
                      (-16,-199),(6,-208)],2.1,.46,"Gold biceps outer return")
            pen.line([(-47,-176),(-42,-191),(-20,-211)],1.42,.33,"Gold biceps shoulder of fold")
            pen.line([(55,-107),(70,-122),(75,-150),(82,-167),(93,-175)],1.55,.37,"Gold biceps tendon seam")
            pen.cell([(-26,-103),(-13,-96),(13,-98),(26,-107),(14,-115),(-8,-119)],.36,"Gold biceps proximal inset")
            pen.slots(40,-184,15,3,pitch=5.0,angle=69,width=1.65)
        else:
            pen.line([(-59,-108),(-48,-121),(-43,-146),(-35,-169),
                      (-18,-190),(3,-201),(28,-203)],2.2,.47,"Biceps lower rake")
            pen.line([(-47,-162),(-38,-185),(-14,-202),(8,-212)],1.53,.35,"Biceps outer fold")
            pen.line([(46,-99),(57,-118),(54,-148),(62,-166),(76,-177)],1.64,.38,"Biceps tendon line")
            pen.cell([(-30,-103),(-11,-95),(7,-98),(18,-108),(13,-119),(-12,-125),(-27,-118)],.37,"Biceps proximal inset")
            pen.slots(30,-174,16,3,pitch=4.7,angle=62,width=1.66)
        pen.bolt(43,-127,radius=4.25,angle=30)
    elif code == "U10A1":
        span = high - low
        highland, mid = high-.16*span, high-.46*span
        if classic:
            pen.line([(-34,highland),(-29,mid+4),(-42,mid-13),(-51,low+38)],1.85,.40,"Biceps lower cheek")
            pen.line([(25,highland-3),(41,mid+9),(61,mid-4),(93,low+29)],1.58,.36,"Gold cuff bevel")
            pen.slots(-15,mid+4,14,3,pitch=4.3,angle=75,width=1.62)
        else:
            pen.line([(-41,highland),(-26,highland-11),(2,mid+7),(32,mid+11),
                      (54,highland-15)],1.85,.41,"Biceps gold collar saddle")
            pen.line([(96,mid+2),(103,mid-16),(114,low+20)],1.52,.36,"Biceps outboard return")
            pen.slots(-54,mid-5,12,2,pitch=4.3,angle=65,width=1.64)
    elif code == "U01A2":
        pen.line([(139,-101),(152,-120),(161,-142),(159,-164),(169,-187),
                  (193,-214),(211,-227)],2.2,.46,"Triceps long head bevel")
        pen.line([(203,-101),(219,-117),(220,-135),(211,-161),
                  (212,-180),(228,-204)],1.74,.40,"Triceps lateral head seam")
        pen.line([(146,-167),(149,-186),(167,-215),(180,-226)],1.54,.35,"Triceps lower return")
        pen.cell([(194,-103),(209,-95),(226,-99),(234,-108),(229,-119),
                  (213,-122),(201,-116)],.36,"Triceps shoulder of cover")
        pen.slots(221,-155,20,3,pitch=5.,angle=66,width=1.7)
        pen.bolt(203,-183,radius=4.1,angle=30)
    elif code == "U01A1":
        span = high - low
        top,mid=high-.14*span,high-.49*span
        pen.line([(148,top),(156,mid),(174,mid-18),(201,low+15)],2.0,.40,"Triceps long-head return")
        pen.line([(212,top-5),(219,mid+4),(207,mid-12)],1.54,.36,"Triceps distal edge")
        pen.slots(176,top-12,15,3,pitch=4.3,angle=73,width=1.62)
    elif code == "U11":
        if classic:
            pen.line([(90,-104),(95,-128),(94,-145),(101,-171),(100,-188)],1.46,.35,"Biceps keel ridge")
        else:
            pen.line([(-42,low+10),(-17,low+32),(14,high-12),
                      (38,high-20),(75,low+17)],1.58,.39,"Lower biceps collar break")
            pen.line([(66,high-16),(83,high-15),(96,high-31),(97,high-51)],2.0,.43,"Collar shoulder")
            pen.bolt(82,high-26,3.8)
    elif code == "U12" and not classic:
        pen.line([(39,-103),(56,-98),(73,-101),(93,-110)],1.75,.39,"Arm shoulder line")
        pen.line([(79,-152),(73,-167),(54,low+32),(42,low+38)],2.15,.46,"Arm outer tendon")
        pen.line([(88,-157),(81,-175),(67,low+18),(66,low+9)],1.47,.34,"Tendon offset")
        pen.slots(83,-178,14,3,pitch=4.3,angle=-43,width=1.8)
        pen.bolt(55,-129,3.65)
    elif code == "U13" and not classic:
        pen.slots(72,-131,19.5,4,pitch=4.8,angle=63,width=2.72)


def elbow(pen):
    if pen.code == "E01":
        pen.line([(-14,26),(0,31),(24,30),(42,21),(48,6)], 1.9, .40, "Elbow cup rim")
        pen.line([(25,-29),(40,-20),(46,-12)], 1.5, .34, "Elbow cup return")
        pen.slots(39,-6,11,2,pitch=4,angle=118,width=1.5)
    elif pen.code == "E03":
        pen.cell([(-5,-2),(-2,5),(5,8),(12,5),(13,-2),(8,-7),(0,-7)], .32, "Elbow cap inset")
    elif pen.code in {"E04", "E05", "E06", "E07"}:
        _, low, _, high = pen.shape.bounds
        center = (low + high) * .5
        pen.line([(-122,center),(-109,center+1.2),(-91,center+1.2),(-77,center)], 1.45, .31, "Elbow scale break")


def vambrace_crest(pen, path, width, rise, bevel, label, finish):
    """A molded chamfer also defines the edge of the common two-tone finish."""
    start = len(pen.commands)
    pen.raised(path, width, rise, bevel, label)
    for command in pen.commands[start:]:
        command["trimFinish"] = finish
        command["trimMark"] = "Common"


def forearm(pen):
    code = pen.code
    classic = pen.mark == "43"
    _, low, _, high = pen.shape.bounds
    if code == "F10A2":
        if classic:
            pen.line([(-65,-77),(-54,-85),(-49,-96)], 2.2, .46, "Gauntlet leading edge")
            pen.line([(-40,-120),(-41,-142),(-23,-169),(-19,-180)], 2.2, .48, "Gauntlet leading seam")
            pen.line([(-53,-123),(-53,-150),(-43,-174)], 1.55, .35, "Gauntlet leading return")
            pen.line([(58,-159),(55,-179)], 1.7, .37, "Gauntlet side seam")
            pen.slots(29,-177,16,3,pitch=4.5,angle=112,width=1.6)
        else:
            pen.line([(-65,-79),(-53,-83),(-40,-86),(-25,-85),(-9,-90)], 1.65, .42, "Vent header seam")
            pen.line([(-62,-106),(-61,-129)], 2.0, .42, "Gauntlet leading edge")
            pen.line([(-46,-150),(-40,-163),(-44,-180)], 2.15, .47, "Gauntlet leading seam")
            pen.line([(-56,-146),(-53,-161),(-58,-176)], 1.45, .35, "Gauntlet leading return")
            pen.line([(4,-100),(15,-113),(35,-120),(56,-121)], 1.7, .38, "Gauntlet service cover edge")
            pen.bolt(18,-120,radius=3.9,angle=30)
    elif code == "F10A1":
        span = high - low
        top, mid = high - .13 * span, high - .53 * span
        if classic:
            pen.line([(-35,top),(-22,top-20),(-17,mid),(-25,low+27)], 2.15, .45, "Wrist panel seam")
            pen.line([(39,top-4),(44,mid),(53,low+22)], 1.6, .36, "Wrist outer return")
            pen.slots(19,mid-6,14,3,pitch=4.25,angle=72,width=1.55)
        else:
            pen.line([(-48,top),(-42,top-23),(-49,mid-15),(-48,low+26)], 2.1, .43, "Wrist panel seam")
            pen.line([(43,top),(51,mid),(62,mid-14),(62,low+22)], 1.65, .36, "Wrist outer return")
            pen.slots(17,mid+15,14,3,pitch=4.5,angle=76,width=1.6)
    elif code == "F01A2":
        vambrace_crest(pen, [(165,-61),(177,-77),(181,-100),(177,-124),(188,-148),(210,low+13)],
                       15.8, .82, 1.65, "Rear vambrace crest", "Crimson")
        pen.line([(155,-73),(164,-91),(165,-123),(178,-151),(194,low+12)], 1.65, .40, "Rear vambrace reveal")
        pen.line([(220,-67),(238,-79),(245,-108),(239,-139),(225,-163)], 1.8, .42, "Nested rear panel seam")
        pen.slots(214,-111,22,3,pitch=4.8,angle=79,width=1.65)
        pen.cell([(207,-149),(217,-145),(220,-154),(213,-163),(205,-157)], .35, "Rear heel pocket")
    elif code == "F01A1":
        span = high - low
        top, mid, heel = (high - f * span for f in (.14, .46, .73))
        vambrace_crest(pen, [(207,top),(218,mid),(218,heel),(207,low+14)],
                       11.5, .69, 1.25, "Nested rear wrist crest", "Crimson")
        pen.line([(179,top),(185,mid),(198,heel),(200,low+13)], 1.65, .39, "Rear wrist leading seam")
        pen.line([(232,top),(241,mid),(232,heel)], 1.55, .34, "Rear wrist folded edge")
    elif code in {"F02A1", "F02A2"}:
        span = high - low
        top, mid, end = (high - f * span for f in (.14, .49, .80))
        vambrace_crest(pen, [(99,top),(103,top-.14*span),(102,mid),(92,end)],
                       8, .66, 1.2, "Vambrace edge rail", "Crimson")
        pen.line([(112,top-.12*span),(112,mid),(106,end)], 1.5, .34, "Rail fold reveal")
    elif code == "F05":
        vambrace_crest(pen, [(1,-24),(3,-18),(1,8),(-2,20),(-1,39)],
                       10.6, .72, 1.35, "Bank cowling spine", "Crimson")
        pen.line([(-13,-17),(-11,-7),(-11,18),(-14,25),(-11,35),(-5,43)],
                 1.65, .37, "Bank cowling left reveal")
        pen.line([(13,-16),(11,-7),(11,18),(14,25),(11,35),(5,43)],
                 1.65, .37, "Bank cowling right reveal")
        pen.line([(-9,-28),(-5,-31),(6,-31),(10,-28)], 1.5, .32, "USB access rim")
        pen.line([(-28,-10),(-29,7),(-25,22)], 1.55, .32, "Left rolled shoulder")
        pen.line([(27,-14),(28,3),(26,17)], 1.55, .32, "Right rolled shoulder")
    elif code == "F06":
        vambrace_crest(pen, [(0,10),(-1,16),(1,22)], 6.25, .56, 1.1, "Dock keel", "Garnet")
        pen.line([(-17,8),(-12,6),(-7,10),(-3,15),(3,16),(8,10),(14,7),(18,8)],
                 1.45, .32, "Dock grip rim")
    elif code == "F11":
        if classic:
            pen.line([(-55,-107),(-40,-103),(-26,-117),(-16,-135),(7,-150),(35,-150),(50,-142)], 1.75, .39, "Gold gauntlet seam")
        else:
            pen.line([(-49,-146),(-41,-141),(-28,-150),(-9,-170),(14,-179),(37,-184),(51,-182)], 1.75, .39, "Gold gauntlet seam")
            pen.line([(10,-194),(31,-188),(49,-189)], 1.45, .32, "Gold gauntlet return")
    elif code == "F12" and classic:
        pen.bolt(55,-115,radius=3.8,angle=30)
        pen.line([(35,-124),(50,-133),(61,-125)],1.45,.35,"Service plate return")
        pen.slots(46,-119,9,2,pitch=4.1,angle=31,width=1.61)
    elif code == "F14" and not classic:
        pen.line([(-23,low+17),(-13,high-11),(4,high-9),(27,low+14)], 1.45, .35, "Wrist key seam")


def hand(pen):
    code=pen.code
    lo_x,low,hi_x,high=pen.shape.bounds
    if code=="D01":
        pen.line([(-35,-34),(-30,-26),(-21,-20),(-12,-17)],1.6,.37,"Wrist saddle rim")
        pen.line([(-34,-42),(-30,-54),(-25,low+23),(-20,low+18)],1.65,.38,"Metacarpal return")
        pen.line([(4,low+13),(11,low+11),(19,low+16),(25,low+19)],1.5,.33,"Knuckle setback")
        pen.slots(-26,-47,8,2,pitch=4.3,angle=70,width=1.48)
        pen.line([(23,-17),(18,-20),(12,-23)],1.44,.32,"Wrist return")
        pen.line([(-31,low+27),(-24,low+22),(-17,low+18)],1.55,.34,"Knuckle web return")
    elif code=="D02":
        if pen.mark=="43":
            pen.line([(-13,-29),(-11,-40),(-6,-49),(14,-58),(22,low+12)],1.9,.40,"Dorsal tendon return")
            pen.cell([(-4,-30),(8,-29),(19,-37),(22,-45),(14,-46),(6,-41),(-1,-41)],.32,"Wrist side inset")
            pen.line([(27,-43),(31,-51),(33,-59),(30,low+10)],1.47,.35,"Dorsal outer lip")
            pen.slots(23,-58,9,3,pitch=4.45,angle=124,width=1.53)
            pen.line([(1,-45),(9,-48),(14,-51)],1.43,.35,"Tendon fork")
        else:
            pen.line([(-11,-31),(-8,-45),(5,-53),(13,-60),(16,low+9)],1.84,.40,"Shield center seam")
            pen.line([(11,-33),(19,-38),(27,-49),(31,-59),(29,low+7)],1.55,.35,"Shield diagonal lip")
            pen.cell([(-10,-46),(-3,-46),(4,-49),(6,-55),(0,-57),(-7,-53)],.32,"Metacarpal inset")
            pen.slots(22,-58,8,2,pitch=4.6,angle=130,width=1.54)
            pen.line([(1,-31),(0,-36),(3,-41),(10,-44)],1.49,.35,"Upper knuckle feed seam")
            pen.line([(4,low+7),(12,low+5),(20,low+7)],1.55,.31,"Shield heel")
    elif code in {"D31","D32","D33","D34"}:
        x,y=(lo_x+hi_x)*.5,(low+high)*.5
        pen.line([(x-2.5,y+.6),(x-1.3,y-.9),(x+.9,y-1.0),(x+2.7,y+.4)],1.35,.29,"Knuckle shoulder")
    elif code in {"D21","D23"}:
        pen.line([(26,high-10),(33,high-12),(38,high-21),(42,high-24)],1.47,.35,"Palm return")
        pen.line([(44,high-19),(49,high-25),(47,high-33)],1.37,.33,"Palm return corner")
        pen.line([(35,high-15),(39,high-16),(44,high-22)],1.34,.30,"Palm wing step")
    elif code in {"D22","D24"}:
        pen.line([(43,high-8),(48,high-11),(49,high-19),(46,low+5)],1.36,.31,"Palm flank inset")
    elif code=="D25":
        y=(low+high)*.5
        pen.line([(-13,y),(-7,y-1.4),(5,y-1.1),(14,y+.6)],1.39,.29,"Heel saddle rim")
    elif code in {"D41","D51","D61","D71","D81"}:
        y=high-(high-low)*.37
        pen.line([(-4.05,y),(-2.3,y-2.15),(1.85,y-2.32),(4.05,y-.15)],1.48,.32,"Proximal pocket")
        y=low+(high-low)*.19
        pen.line([(-2.55,y),(-.7,y-.7),(1.95,y-.45)],1.33,.27,"Knuckle-facing chamfer")
    elif code in {"D52","D62","D72","D82"}:
        y=high-(high-low)*.43
        pen.line([(-3.1,y+.7),(-1.65,y-1.1),(1.7,y-1.1),(3.15,y+.85)],1.32,.28,"Intermediate facet")
    elif code in {"D42","D53","D63","D73","D83"}:
        y=high-(high-low)*.62
        pen.line([(-3.05,y+.9),(-1.55,y-1.0),(1.55,y-1.0),(3.1,y+.9)],1.35,.29,"Tip saddle edge")


def layout(piece, pen):
    """Apply only to the visible plate charts, away from strap and lamp hardware."""
    if piece.region == "Shoulders":
        shoulder(pen)
    elif piece.region == "Upper arms":
        biceps(pen)
    elif piece.region == "Elbows":
        elbow(pen)
    elif piece.region == "Forearms":
        forearm(pen)
    elif piece.region == "Hands":
        hand(pen)
