"""Full-size assembly stations with the local body proxy and cord sleeve paths."""
import math
import json

import numpy as np
import trimesh

from assembly import assembly
from controls import route
from fitting import OUT,save_json
from geometry import BOTH
from paper import Book,W,INK,BOLD,COOL,GOLD,RED,RULE,SOFT,BOOK,MIST,WHITE

def clip_paths(b,lines,shift,scale=1.):
    for name,color,poly in lines:
        b.poly(shift+np.asarray(poly)*scale,color,.45 if name=="body" else .31)

def grid(b,origin,bounds,pitch):
    for ax in range(2):
        a=math.ceil(bounds[0,ax]/pitch)
        z=math.floor(bounds[1,ax]/pitch)
        for number in range(a,z+1):
            start,end=bounds.copy()
            start[ax]=end[ax]=number*pitch
            b.line(*(start+origin),*(end+origin),.09 if number else .19,RULE,not number)

def station(book,reg,body,name,height,regions):
    base=np.array([0.,0.,height])
    lines=[]
    def add(mesh,key,color):
        if not mesh.bounds[0,2]<height<mesh.bounds[1,2]:
            return
        sliced=mesh.section(plane_normal=[0,0,1],plane_origin=base)
        if sliced is None:return
        for poly in sliced.discrete:
            if len(poly)<2:continue
            flat=np.array(poly)[:,:2]*[1,-1]
            if key=='body' and (np.min(np.abs(flat[:,0]))>reg.fit.axis or np.min(np.abs(flat[:,0]))>222):
                continue
            lines.append((key,color,flat))
    add(body,"body",COOL)
    for p in reg.parts.values():
        if p.region in regions:
            add(p.mesh,p.id,INK if p.mark==BOTH else RED if p.mark=="46" else GOLD)
    if len(lines)<3:raise ValueError(name)
    v=np.vstack([p for _,_,p in lines])
    size=np.ptp(v,axis=0)
    low=v.min(axis=0)
    mid=low+size/2
    tile=np.array([158.,175.])
    count=np.maximum(1,np.ceil((size+3)/tile).astype(int))
    span=tile*count
    start=mid-span*.5
    n=book.page+1
    book.start("Section overview   /   Reference",name,
        f"Horizontal slice at {height:.1f} mm above the heel datum. Rear is up. Viewer right is wearer left. Separate the outlines for each mark when tracing. Print the next {int(np.prod(count))} pages for actual size.")
    paper_scale=min((W-34)/span[0],145/span[1])
    center=np.array([W*.5,123.])
    shift=center-mid*paper_scale
    for i in range(count[0]+1):
        x=center[0]+(i-count[0]/2)*tile[0]*paper_scale
        book.line(x,center[1]-span[1]*paper_scale/2,x,center[1]+span[1]*paper_scale/2,.2,RULE)
    for j in range(count[1]+1):
        y=center[1]+(j-count[1]/2)*tile[1]*paper_scale
        book.line(center[0]-span[0]*paper_scale/2,y,center[0]+span[0]*paper_scale/2,y,.2,RULE)
    for j in range(count[1]):
        for i in range(count[0]):
            pos=shift+paper_scale*(start+tile*[i,j])
            book.rect(pos[0]+.7,pos[1]+.6,12,6,WHITE)
            book.txt(pos[0]+1.5,pos[1]+4.8,f"{chr(65+j)}{i+1}",8.7,BOLD,SOFT)
    clip_paths(book,lines,shift,paper_scale)
    for i,(lab,c) in enumerate([("Body proxy",COOL),("Shared",INK),("Mark 43",GOLD),("Mark 46",RED)]):
        book.line(13+i*47,205,22+i*47,205,.88,c)
        book.txt(24+i*47,206,lab,9.2,BOLD,c)
    book.note(217,"Use an open cardboard gauge","Trace and test separate front, side and back arcs with the real underlayer and pads. Keep the escape path clear. Do not close a hard ring around a person. This chart shows the neutral tape-based pose without breathing, reach, wires or soft attachments.",33)
    included={}
    for row in range(count[1]):
        for col in range(count[0]):
            tag=chr(65+row)+str(col+1)
            book.start("Full size   /   1 : 1    /    "+tag,name+"   ·   "+tag,
                "Align all crosses and tile labels. The fine grid repeats every 25 mm. Blue follows the fitted body, black is common, amber is Mark 43 and red is Mark 46.",scale=True)
            p=start+[col,row]*tile
            pos=np.array([29.,62.])
            offset=pos-p
            book.begin_clip(18,51,180,197)
            grid(book,offset,np.array([start-15,start+span+15]),25)
            clip_paths(book,lines,offset)
            book.end_clip()
            for j in (0,1):
                for i in (0,1):
                    k=pos+[i,j]*tile
                    book.cross(*k,RED,4)
                    book.circle(*k,2.2,RED,None,.17)
                    book.txt(k[0]+(-4 if i else 4),k[1]+(-3 if j else 5),
                        f"{col+i}.{row+j}",7.8,BOLD,RED,"right" if i else "left")
            book.txt(13,253,f"{tag}     /     {int(count[0])} across × {int(count[1])} down     /     overview on p. {n}",8.6,BOLD,SOFT)
            for key,_,line in lines:
                if key=="body":continue
                if np.all(line.min(axis=0)<=p+tile+11) and np.all(line.max(axis=0)>=p-11):
                    included.setdefault(key,set()).update((n,book.page))
    return dict(first=n,last=book.page,cut=round(float(height),2),tiles=count.tolist()),included


def cord_map(b,reg,opening):
    route0=route(reg.fit,opening,0)
    route1=route(reg.fit,opening,reg.fit.a["rear_open_degrees"])
    sleeve=route0.sleeve[:,:2]*[1,-1]
    start=np.array([sleeve[:,0].mean(),sleeve[:,1].min()])
    span=np.ptp(sleeve,axis=0)
    if span[0]>177 or span[1]>349:raise ValueError("Sleeve path no longer fits two pages")
    path=route0.sleeve[:,0:2]*[1,-1]
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    width_center=(path[:,0].min()+path[:,0].max())*.5
    start[0]=width_center
    title="Ribbed pull" if opening else "Smooth pull"
    n=b.page+1
    for tile in (0,1):
        shift=np.array([W*.5,61.-tile*166])-start
        b.start("Guide sleeves   /   1 : 1    /    Wearer left",title+"  ·  "+("front" if tile else "rear"),
                "Unfolded horizontal route from the rear guide to the front tab. X increases outboard. Top is behind the wearer. Mirror the route for the opposite side. Distances follow the sleeve. The free end is extra.",scale=True)
        b.begin_clip(15,51,W-30,198)
        points=path+shift
        b.poly(points,MIST,6)
        b.poly(points,INK,.42)
        for j in range(0,math.floor(d[-1])+1,25):
            x,y=[np.interp(j,d,points[:,axis]) for axis in range(2)]
            b.cross(x,y,COOL,2)
            sign=1 if x<W*.55 else -1
            b.txt(x+sign*4,y+1.5,str(j),8.3,BOLD,COOL,"left" if sign==1 else "right")
        for sign in (-1,1):b.cross(W*.5+sign*65,61+174-166*tile,RED,3)
        b.end_clip()
        if tile==0:
            b.txt(15,65,"REAR THROAT",9,BOLD,RED)
            b.para(15,72,f"Run  {d[-1]:.1f} mm\nStroke  {abs(route0.length-route1.length):.2f} mm\nTo tab  {route0.lead_to_tab:.1f} mm\nSleeve OD 6 mm · cord 2 mm",74,9.1,5.3,SOFT)
        else:
            b.txt(116,187,"FRONT TAB",9,BOLD,RED)
            b.para(116,194,"Capture the sleeve on its own textile layer. Confirm free payout with both ends visible. Choose finished lengths after a weighted dummy test.",78,9.5,4.7,SOFT)
        b.txt(13,253,f"{title}   /   {tile+1} of 2   /   Match the two red crosses   /   Check with actual cord and guides",8.5,BOLD,SOFT)
    return [n,n+1]


def main():
    r=assembly()
    body=r.fit.body()
    b=Book(OUT/"Sections.pdf","Assembly station templates","Mark 43 / 46    •    Section templates")
    keys={}
    coverage={}
    for name,level,regions in [
        ("Chest and light cassette",r.fit.reactor,{"Chest","Reactor","Entry","Back"}),
        ("Waist and moving leaves",r.fit.waist+33,{"Chest","Abdomen","Entry","Back"}),
        ("Belt releases and waist",r.fit.waist-68,{"Abdomen","Entry","Pelvis","Power"}),
        ("Hip armor and front apron",r.fit.joint+72,{"Pelvis","Power","Thighs"}),
        ("Upper thigh and hip overlap",r.fit.joint-105,{"Pelvis","Thighs"}),
        ("Mid thigh and rail",r.fit.joint-220,{"Thighs"})
    ]:
        zone,visible=station(b,r,body,name,level,regions)
        keys[name]=zone
        for k,v in visible.items():coverage.setdefault(k,set()).update(v)
    for direction in (True,False):
        pages=cord_map(b,r,direction)
        for side in ("L","R"):
            k=("C-G71-" if direction else "C-G72-")+side
            coverage.setdefault(k,set()).update(pages)
    b.save()
    save_json(OUT/"Sections.json",dict(stations=keys,pdf_pages_by_id={k:sorted(s) for k,s in coverage.items()}))
    print(json.dumps(keys))


if __name__=="__main__":main()
