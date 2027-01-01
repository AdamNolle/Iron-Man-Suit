"""Make the seven anonymous, tool-free C1 gauges in their actual print poses.

These gauges use no wearer geometry. The twist receiver and lug are literal
sections of the same OpenSCAD parts, so changes propagate to the first article.
"""
from pathlib import Path
import math
import sys
import numpy as np
from shapely.geometry import Polygon, Point, box
import trimesh

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"suit"))
from hardware import hand,rotate
from brow import printed_pin,printed_retainer,BORE

def put(name,m):
    m.apply_translation(-np.r_[m.bounds.mean(axis=0)[:2],m.bounds[0,2]])
    if not m.is_volume or m.body_count!=1:
        raise ValueError(f"Non-solid gauge {name}")
    m.export(HERE/"gauges"/(name+".stl"))
    print(name,np.round(m.extents,3))

def extrude(p,depth):
    return trimesh.creation.extrude_polygon(p,depth,engine="earcut")

def sector(deg,span):
    pts=[[0,0]]+[[60*math.cos(t),60*math.sin(t)] for t in np.radians(
                        np.linspace(deg,deg+span,12))]
    return extrude(Polygon(pts),40).apply_translation([0,0,-5])

def yoke():
    # The 14.6 mm gap between the two exterior yoke faces includes 0.6 free.
    blank=box(-7,-10,42,10).buffer(-3).buffer(3)
    slot=box(33,-6.5,33.05,6.5).buffer(2.1)
    ports=Point(13,0).buffer(1.8).union(Point(21.2,0).buffer(1.8))
    m=trimesh.boolean.union([extrude(blank.difference(ports.union(slot)),2.0),
                             extrude(Point(0,0).buffer(6.0),14.6)],engine="manifold")
    return trimesh.boolean.difference([m,extrude(Point(0,0).buffer(BORE/2),16)
                                            .apply_translation((0,0,-.5))],engine="manifold")

if __name__=="__main__":
    (HERE/"gauges").mkdir(exist_ok=True)
    put("gate-pin",hand("pin").apply_transform(rotate(90,[1,0,0])))
    put("three-bores",hand("pin-gauge"))
    put("brow-pin",printed_pin().apply_transform(rotate(90,[0,1,0])))
    put("keeper",printed_retainer().apply_transform(rotate(90,[0,1,0])))
    put("yoke-and-ties",yoke())
    put("socket-sector",trimesh.boolean.intersection([hand("bridge"),sector(43,63)],engine="manifold"))
    put("lug-sector",trimesh.boolean.intersection([hand("round"),sector(78,24)],engine="manifold"))
