"""Printable foot registration, paper fit and tool-free assembly instructions."""
from paper import BOLD, COOL, INK, PINK, RED, RULE, SOFT, Book


def steps(b, items, y=54):
    for number,title,body in items:
        b.txt(14,y,number,13,BOLD,RED)
        b.txt(31,y,title,12,BOLD,INK)
        y=b.para(31,y+6,body,166,10.6,5.2,SOFT)+12
    return y


def tiles(b, side, shape, last, seam, bend, sites, instep=None):
    tile_height=199.
    step=tile_height-19.
    top=50.
    x0=107.
    for idx,lo in enumerate((0.,step),start=1):
        start=lo
        header=f'{side.capitalize()} foot · '+('heel tile' if idx==1 else 'toe tile')
        b.start(f'{side} / page {idx} of 2',header,'Print at Actual Size and match both crosses before tracing.',scale=True)
        hi=lo+tile_height
        def at(x,y): return x0+x,top+hi-y
        b.begin_clip(13.,top,190.,tile_height)
        b.poly([at(x,y) for x,y in shape.exterior.coords],color=INK,close=True,t=.35)
        b.poly([at(x,y) for x,y in last.exterior.coords],color=COOL,close=True,t=.35,dash=True)
        b.line(*at(0,start),*at(0,hi),.20,RULE,dash=True)
        stations=[(seam,'midfoot lap'),(bend,'trainer bend · mark your actual ball crease')]
        if instep is not None:
            stations.append((instep,'trainer instep station · check your actual crown'))
        for y,label in stations:
            if start < y < hi:
                b.line(*at(-72,y),*at(70,y),.30,RED,dash=True)
                b.txt(*at(-72,y+3),label,9,BOLD,RED)
        for key,anchors in sites.items():
            for x,y in anchors:
                if start < y < hi:
                    px,py=at(*[x,y]); b.circle(px,py,2.0,INK,fill=PINK)
        for x in (-75,75):
            b.cross(*at(x,step+9.5),color=RED,size=3,t=.30)
        if idx==1:
            b.cross(*at(0,3),color=COOL,size=3.3,t=.25)
            b.txt(*at(7,5),'Heel centre reference',9,BOLD,COOL)
        b.end_clip()
        b.txt(13,256,'Blue dashed line is the provisional inside footprint. Dots mark printed lugs.',9,BOLD,COOL)


def crown_page(b, books):
    b.start('03 / socked foot','Check the heel and crown','Record both feet in the intended socks while standing on a level surface.')
    b.para(14.,52.,'Ask a helper to record the actual floor-to-foot heights at the ends, instep and ball crease. Compare both feet with the true-size tiles. The trial estimate uses the outer dimensions of an existing trainer.',186.,10.6,5.2,SOFT)
    for side, color in [('left',COOL),('right',RED)]:
        profile=books[side]['crown']
        b.poly([(17+x*173,127-h) for x,h in profile],color,t=.6,dash=side=='right')
    b.line(17,127,190,127,.30,RULE)
    b.txt(17,134,'HEEL',10,BOLD,INK)
    b.txt(190,134,'TOE',10,BOLD,INK,'right')
    b.para(14.,147.,'Height is drawn at 1:1. Horizontal positions express percentage of the provisional foot length. Use the true-size tiles to locate your own measured heel, instep and ball crease.',187.,10.3,5.1,SOFT)
    for i,(name,j) in enumerate([('Heel',1),('Midfoot crown',3),('Ball height',5),('Toe envelope',6)]):
        y=178.+16.*i
        b.txt(14.,y,name,10,BOLD,INK)
        h=books['left']['crown'][j][1]
        b.txt(62.,y,f'Proxy {h:g} mm',9,color=SOFT)
        b.txt(111.,y,'L  ________ mm',9,color=COOL)
        b.txt(160.,y,'R  ________ mm',9,color=RED)
    b.txt(14.,248.,'Hold printing for wear until the actual trace and crown fit.',10,BOLD,RED)


def hardware_plan(b, data):
    dim,shape,seats,seam=[data[k] for k in ('dim','shape','seats','seam')]
    scale=.40
    def onto(x,y): return 51+x*scale,196-y*scale
    b.poly([onto(x,y) for x,y in shape.exterior.coords],color=INK,t=.4,close=True)
    for y in [seam,dim.bend]:
        b.line(*onto(-dim.width*.50,y),*onto(dim.width*.50,y),.40,RULE,dash=True)
    for name,eyes in seats.items():
        for x,y in eyes:
            r=1.6 if name.startswith('join') else 1.2
            b.circle(*onto(x,y),r,INK,fill=PINK)
    marker=[('Bands and toe roof','toeRear'),('Overlap slices, keep edge clear','joinToe'),
            ('Release from outside','instep'),('Heel cup','heel')]
    arrangement=sorted(marker,key=lambda pair:-float(seats[pair[1]][0][1]))
    for name,part in arrangement:
        x,y=onto(*seats[part][1]); b.line(x+1.5,y,106,y,.25,SOFT)
        b.txt(111,y+1.,name,9.5,BOLD,INK,maxw=89)


def packet(path,books,proof):
    b=Book(path,'Printed footwear bench trial','Both suits · optional enclosed footwear')
    b.start('01 / separate fit','Printed TPU footwear','Common optional kit for Mark 43 and Mark 46. Keep the existing trainer option available during fitting.')
    hardware_plan(b,books['left'])
    b.note(204,'Printable trial only','The foot envelope is provisional. The fixed sample sweep and toolpath checks support a bench trial. The fitted shoe needs a physical foot trace, tread, pressure and retention checks before it can support wear.',31.)
    b.start('02 / seat and dress','Hand assembly on the bench','Keep the moving armor and the shoe closures independent.')
    last=steps(b,[('01','Prove a lug with the coupon','Print the small coupon first using the selected spool and sheet. Slip its large opening over the cap, slide to the narrow seat, then reverse the move by hand. Repeat to check the corners and tapered lug.'),
                  ('02','Lap the two sole pieces','Insert C-WF02 beneath the C-WF01 heel ramp. Seat both C-WF15/C-WF16 links. Keep their tails above the sole. Flex off-body and hold if either link rises or the seam moves.'),
                  ('03','Form the upper and fit its hood','Seat the C-WF11 heel cup and the C-WF12/C-WF13 quarters. Keep the free edges overlapped and form the C-WF10 vamp over the C-WF17 rounded bumper. Use matching parts from one option. The bumper is the tightest forming check.'),
                  ('04','Use the outside release','Set C-WF14 to its longest comfortable position while seated. Release at the lateral end, pulling into the bulb and lifting clear of the cap. Lift the independent O covers before servicing the protected medial and toe lugs.')])
    if last>256:
        raise ValueError('Assembly instructions overflow')
    crown_page(b,books)
    b.start('04 / checks','Record the fit before wear','This paper packet is local. Retain original measurements separately and use the matching STL and material profile.')
    fields=['Both foot traces and crown heights align','One lug, band and cuff fit by hand','Lap and forefoot flex repeat without movement',
            'Outside gloved thumb can release each shoe','Armor clears all protected lugs and ground',
            'Off-body tread, tears and pressure process reviewed']
    for i,line in enumerate(fields):
        b.check(14,57+i*19,line)
    for i,side in enumerate(('left','right')):
        info=proof[side]['vampAndBand']
        xkey=f"{side.capitalize()} model, vamp {info['vented-toe-vamp']['minGapMm']:.2f} mm · instep {info['instep-band']['minGapMm']:.2f} mm"
        b.txt(14,183+i*9,xkey,10,BOLD,COOL)
    b.note(216,'Physical hold','Keep the footwear at the bench until the real socked foot fits. Check the split sole, fastener retention, tread and toe catch on a controlled dry level surface with a helper. Use proven shoes if a prototype contact, tear or shift persists.',31.)
    for side,data in books.items():
        d=data['dim']
        tiles(b,side,data['shape'],data['last'],data['seam'],d.bend,data['seats'],d.instep_at)
    b.save()
