"""Tape-defined thighs, independent of clothing in the reference scan.

Coordinates are local to each knee, in mm. Only the uncovered knee locates
the stance. The hip datum and the longitudinal stations are proportioning
assumptions, not measurements of the wearer. Keep those choices in allowances.
"""
import numpy as np

from fitting import SIDES, smoothstep


class Thigh:
    def __init__(self, fit, sign):
        side = SIDES[sign]
        def tape(key):
            return fit.mm[key + "_" + side]
        self.z0 = tape("knee_height")
        self.length = tape("thigh_length")
        self.lower = tape("lower_thigh")
        self.standing = tape("thigh_loop")
        self.flexed = max(self.standing, tape("seated_thigh"))
        a = fit.a
        self.station_low = a["thigh_lower_fraction"]
        self.station_high = a["thigh_upper_fraction"]
        self.ratio = a["thigh_width_depth"]
        # This slice is below the clothing correction. Do not read a second
        # scan station in the thigh or set a radius from the clothing hull.
        base = fit.section(self.z0, "leg", sign)
        self.start = base["cx"], base["cy"]
        self.end = getattr(fit,'hip_center',fit.mm["hip_width"] / 4), a["thigh_hip_backset"]
        self.ease = a["limb_gap"] + a["limb_growth"]

    def section(self, z, shell=False):
        z = np.asarray(z, dtype=float)
        f = np.clip(z / self.length, 0., 1.)
        up = smoothstep((f-self.station_low) / (self.station_high-self.station_low))
        reach = .42*f + .58*smoothstep(f)
        cx = self.start[0]*(1-reach) + self.end[0]*reach
        cy = self.start[1]*(1-reach) + self.end[1]*reach
        circumference = self.lower + up*((self.flexed if shell else self.standing) - self.lower)
        ratio = .97 + (self.ratio-.97)*up
        d = circumference / (
            np.pi * (3*(ratio+1)-np.sqrt((3*ratio+1)*(ratio+3))) / 2)
        ease = self.ease if shell else 0
        return z, d*ratio/2 + ease, d/2 + ease, cx, cy

    def rows(self, low, high, samples=21):
        return np.stack(self.section(np.linspace(low,high,samples),True), axis=1).tolist()


def reference_form(fit):
    """Remove clothing outside the standing tape envelope in a derived copy.

    Only points beyond the estimated thigh are drawn in. The uncovered leg,
    trouser inseam bridge and pelvis keep their topology. The radial transfer
    has positive slope so no rows collapse. The material over the hips is
    blended back over the last third, independently of the rigid shell.
    """
    pts = fit.raw.copy()
    x, y, z = fit.raw.T
    for sign in SIDES:
        trial = Thigh(fit, sign)
        q = (z-trial.z0)/trial.length
        band = (q>.16) & (q<1.) & (x*sign>0)
        _, rw, rd, cx, cy = trial.section(z[band]-trial.z0)
        f = q[band]
        dx, dy = sign*x[band]-cx, y[band]-cy
        radius = np.hypot(dx/rw, dy/rd)
        extra = np.maximum(0., radius-.945)
        shrink = (extra-extra/(1.+11.*extra))/np.maximum(radius,1.e-6)
        ends = smoothstep((f-.16)/.15) * (1-smoothstep((f-.655)/.345))
        across = smoothstep((abs(x[band])-4.)/42.)
        pts[band,0] -= sign*dx*shrink*ends*across
        pts[band,1] -= dy*shrink*ends*across
    return pts


def hip_fraction(fit):
    """Blend two nominal belt-to-joint rises and clamp outside that trial range.

    All co-moving contours use this same parameter. It changes the shaped
    relief only. It never changes a measured loop or the fit allowances.
    """
    return float(np.clip((fit.waist-fit.joint-200.)/10.,0.,1.))


def hip_surface(fit,sign,rear=False):
    """Share the seated sweep between the three overlapping top returns."""
    from geometry import Sweep
    trial = Thigh(fit,sign)
    rows = trial.rows(trial.length-207,trial.length)
    for row in rows:
        row[0] -= trial.length
        # Blend the back return into the hip guard, clear of the chair fold.
        mix = smoothstep((row[0]+182)/151)
        row[1] += 5*mix
        row[2] += 19*mix
    curve = Sweep(rows,102)
    if rear:
        return curve

    def surface(u, v):
        # The leading edge runs under P11. Keep space above the inseam and
        # let the outer end follow the high lateral contour into T19.
        x, y, z = curve(u,v,np.full_like(u,6.5,dtype=float)).T
        mix = smoothstep((v+182)/151)
        y += 19*mix*np.maximum(0,np.cos(u/102))
        reach = 21+12*smoothstep(hip_fraction(fit))
        medial = reach*(1.-smoothstep((x-41)/71))
        rise = 17*smoothstep((v+93)/63)
        y -= (medial+rise)*smoothstep((146-u)/80)
        return np.column_stack((x,y,z))

    def patch(u, v, t):
        # A simple radial wall becomes too thin on the diagonal rollover.
        # Offset on the normal of the final surface for the face and its trim.
        du = surface(u+.4,v)-surface(u-.4,v)
        dv = surface(u,v+.4)-surface(u,v-.4)
        n = np.cross(du,dv)
        n /= np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1.e-8)
        return surface(u,v) + n*np.asarray(t-6.5).reshape(-1,1)
    return patch
