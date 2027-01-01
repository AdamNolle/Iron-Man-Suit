"""Check the traveling ends of both manual pulls against the assembled armor.

The wing sweep in check_assembly tests the moving horn and fixed guides. Here
the real cable and grip are translated through the usable draw, with both
the other line following taut and the other grip parked in its own keeper.
This is a sampled fit test. Loose braid, hand force and knot size need a mock-up.
"""
import argparse
from pathlib import Path

import numpy as np

from assembly import assembly
from check_assembly import candidates, overlaps, solid
from controls import frame, route, tab_vectors, tube
from fitting import OUT, PRIVATE, SIDES, save_json


def box(shape):
    return np.asarray(shape.bounding_box()).reshape(2,3)


def material(path):
    sleeve=np.linalg.norm(np.diff(path.sleeve,axis=0),axis=1).sum()
    return float(path.length+sleeve+path.lead_to_tab+path.extra_stock)


def report(reg,step=1):
    fit=reg.fit
    maximum=int(fit.a["rear_open_degrees"])
    angles=sorted(set(range(0,maximum+1,step))|{maximum})
    # G71 is longest with the leaf shut. G72 is longest when it is open.
    totals={o:material(route(fit,o,0 if o else maximum)) for o in (True,False)}
    results={}
    errors=[]
    clearance={}
    ntest=0
    fail=0.
    for sign,side in SIDES.items():
        mirror=np.array([sign,1,1])
        def key(code):return "C-"+code+"-"+side[0].upper()
        ends={True:(key("G51"),key("G71")), False:(key("G52"),key("G72"))}
        omit={k for pair in ends.values() for k in pair}
        # All trunk parts, red peels, sleeves and neutral limbs remain in
        # the scene. Carried mass, actual fingers and glove flex are outside it.
        stationary=[p for p in reg.parts.values() if p.id not in omit
                    and p.movement!="wing" and (not p.side or p.side==side)]
        fixed_boxes=np.array([p.mesh.bounds for p in stationary])
        cache={k:solid(reg.parts[k].mesh) for k,_ in ends.values()}

        def test(k,a,name,b,angle,mode):
            nonlocal ntest
            ntest+=1
            gap=a.min_gap(b,5.)
            if gap<5.:
                pair=k+" / "+name
                if pair not in clearance or gap<clearance[pair]["gap"]:
                    clearance[pair]=dict(gap=round(gap,4),angle=angle,case=mode)
            if gap<.01:
                v=overlaps(a,b)
                if v>.001:
                    errors.append(dict(pair=[k,name],angle=angle,case=mode,volume=round(v,4)))

        def end(o,angle,draw):
            k,c=ends[o]
            grip=cache[k].translate(draw*tab_vectors(o)[1]*mirror)
            path=route(fit,o,angle,draw)
            wire=solid(tube(path,free_end=True).apply_transform(frame(fit,sign)))
            return [(k,grip),(c,wire)],path

        def neighbors(mobile,angle,mode):
            for k,a in mobile:
                q=box(a)
                for i in candidates(fixed_boxes,q+np.array([[-5.],[5.]])):
                    p=stationary[i]
                    if p.id not in cache:cache[p.id]=solid(p.mesh)
                    test(k,a,p.id,cache[p.id],angle,mode)
            test(*mobile[0],*mobile[1],angle,mode)

        def cross(a,b,angle,mode):
            for k,left in a:
                for name,right in b:
                    test(k,left,name,right,angle,mode)

        parked={}
        for o in ends:
            parked[o],_=end(o,0,0.)
        for angle in angles:
            active={}
            for o in ends:
                g,c=ends[o]
                bare=route(fit,o,angle)
                delta=totals[o]-material(bare)
                pull=bare.hand_draw(max(0.,delta),o)
                active[o],path=end(o,angle,pull)
                residual=abs(material(path)-totals[o])
                fail=max(fail,residual)
                results.setdefault(c,[]).append(dict(angle=angle,draw=round(pull,3),
                    stow=round(delta,3),error=round(residual,6)))
                neighbors(active[o],angle,"drawn")
                cross(active[o],parked[not o],angle,"other grip parked")
            cross(active[True],active[False],angle,"both taut")
        print(side,"stations",len(angles),"interferences",len(errors),flush=True)

    return dict(passed=not errors and fail<.005,checks=ntest,step=step,
                materialResidual=round(fail,8),clearance=clearance,contacts=errors,
                paths=results,scope="Unloaded digital pulls. Loose braid is reserved in separate soft keepers. "
                "Knots, tension, friction, line escape, stowing and a gloved two-hand grasp require bench checks.")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--quick",action="store_true")
    cli.add_argument("--out",type=Path,default=OUT)
    opt=cli.parse_args()
    if not opt.out.resolve().is_relative_to(PRIVATE.resolve()):
        cli.error("Use a private output directory")
    data=report(assembly(detailed=not opt.quick),4 if opt.quick else 1)
    save_json(opt.out/("pulls-preview.json" if opt.quick else "pulls.json"),data)
    print("checks",data["checks"],"residual",data["materialResidual"],data["contacts"][:5])
    raise SystemExit(int(not data["passed"]))
