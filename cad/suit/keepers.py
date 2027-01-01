"""Fit the two stationary keeper straps from the actual drilled sling geometry."""
from dataclasses import dataclass

import numpy as np

from fitting import SIDES
from geometry import skin


@dataclass
class RibRun:
    pair62: int
    pair40: int
    stations: np.ndarray
    width: float = 25.
    thickness: float = 2.2

    @property
    def span(self):
        """Finished strap between tie returns. Braid leads have separate stock."""
        return float(np.linalg.norm(self.stations[2]-self.stations[1]))

    def shape(self):
        a, b = self.stations[1:3]
        length = self.span
        along = (b-a)/length
        width = np.cross(along,[1.,0.,0.])
        width /= np.linalg.norm(width)
        normal = np.cross(width,along)

        # A shallow mirrored roll keeps both tape edges off G40 and C04.
        theta = np.deg2rad(9.) * np.sign(a[0])
        c, s = np.cos(theta), np.sin(theta)
        width,normal=c*width+s*normal,c*normal-s*width

        def surface(u,v,t):
            return a+np.outer(v,along)+np.outer(u,width)+np.outer(t-self.thickness*.5,normal)

        w=self.width/2
        # Finished textile envelope. Real turned ends, braid and stitching
        # need a mock-up. Do not cut new holes into either shell.
        return skin(surface,[(-w,0),(w,0),(w,length),(-w,length)],
                    radius=2.0,area=16.,wall=self.thickness)


def rib_run(reg,sign,geometry):
    """Link the upper G62 rib to the forward G40 eyes. Leave K4 on its own pair."""
    letter = SIDES[sign][0].upper()

    def anchors(item,face):
        key=f"C-{item}-{letter}"
        table=reg.details[key]["ports"]
        rows=[]
        for i,site in enumerate(table,1):
            holes=geometry.eyes(key,site)
            point=np.mean([getattr(eye,face) for eye in holes],axis=0)
            rows.append((i,point))
        if not rows:
            raise ValueError(f"{key} needs verified lacing ports for K5")
        return rows

    rows=anchors("G40","outermost")
    upper=max(rows,key=lambda s:s[1][2])
    lower=[row for row in rows if row[0]!=upper[0] and row[1][1]<0.]
    if not lower:
        raise ValueError("K4 and K5 cannot share a port on G40-"+letter)
    pair40,b=max(lower,key=lambda s:s[1][2])
    pair62,a=max(anchors("G62","innermost"),key=lambda s:s[1][2])
    # Short 2 mm ties connect the soft finished loops to each plate.
    # Keep the fabric between the plates, forward of the door hardware.
    pts=np.array([a,a+[-8*sign,0,0],b+[11*sign,0,6],b])
    candidate=RibRun(pair62,pair40,pts)
    if not 50.<candidate.span<100.:
        raise ValueError("Recheck K5 loop spacing on side "+letter)
    return candidate


def build_keepers(reg):
    """Resolved on the drilled pass, after the mounting holes exist."""
    from stitches import Geometry
    g=Geometry(reg)
    for sign in SIDES:
        run=rib_run(reg,sign,g)
        mesh=run.shape()
        mesh.metadata.update(stockGroup="K5",pair40=run.pair40,pair62=run.pair62,
                             span=run.span,stations=run.stations.tolist())
        reg.group("Entry",sign=sign,matrix=np.eye(4),mount="rib-strap")
        reg.add("G65","K5 rib keeper","Garnet",mesh,printable=False)
    g.loops.cache_clear()
