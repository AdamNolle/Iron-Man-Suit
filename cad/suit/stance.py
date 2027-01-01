"""One static presentation stance shared by Cycles and the part inspector.

All printed pieces use rigid transforms in the same coordinate conventions as
the mobility study. A skinning field follows the soft garment. Mechanisms,
measurements, close inspection and all print exports use the neutral assembly.
"""
import numpy as np
import trimesh

from arms import digit_layout, elbow_fold, elbow_cap_fold
from fitting import SIDES, hand_frame, smoothstep, transform_matrix
from mobility import pitch, turn

# Forward arm elevation, abduction correction, elbow flex, finger flex,
# thumb and foot turn in degrees. The two sides rest at slightly different angles.
SETTINGS={1:(-2.2,2.4,22.,50.,20.,7.), -1:(-3.5,2.3,33.,59.,23.,10.)}
HEAD=(-13.,9.)
ARM={"Shoulders","Upper arms","Elbows","Forearms","Hands"}


def pose(f,sign,settings):
    forward,spread,elbow,fingers,thumb,foot=settings
    side=SIDES[sign]
    m=lambda k:f.mm[k+"_"+side]
    arm=f.arm[sign]
    shoulder=arm[:3,3]
    upper=f.arm_info[side]["upper_mockup"]
    wrist=upper+f.arm_info[side]["lower_mockup"]
    palm=min(m("palm_length"),m("hand_length")-m("middle_length"))
    width=m("palm_width")
    root=hand_frame(f,sign) @ transform_matrix((0,0,-wrist))
    joint=(arm@[0,0,-upper,1.])[:3]
    aim=turn(-sign*spread,[0,1,0],shoulder) @ pitch(-forward,shoulder)
    # The elbow flexion axis lies across the arm rather than world X.
    # Gentle toe-in under flexion brings the palms toward the thighs.
    curl=turn(-elbow,[1.,-sign*.41,.05*sign],joint)
    ankle=m("knee_height")-m("shin_length")
    axis=f.section(max(115.,ankle),"leg",sign)
    anchor=np.array([axis["cx"]*sign,axis["cy"],ankle])
    knee=m("knee_height")
    s=f.section(knee,"leg",sign)
    joint_k=[sign*s["cx"],s["cy"],knee]
    axis_h=[sign*getattr(f,"hip_center",s["cx"]),f.a["thigh_hip_backset"],f.joint]
    # Alternate lead and trailing leg. Keep both soles horizontal, and put
    # the recovery through the ankle gaiter instead of tipping the shoe.
    fore,away,bend=(-8.5,5.1,5.5) if sign==1 else (4.6,5.2,3.9)
    leg=turn(-sign*away,[0,1,0],axis_h)@pitch(fore,axis_h)
    shin=leg@pitch(bend,joint_k)
    foot_shift=(shin@np.r_[anchor,1])[:3]-anchor
    foot_shift[2]=0.
    step=transform_matrix(foot_shift)@turn(sign*foot,[0,0,1],anchor)
    matrices={"arm":aim,"elbow":aim@curl,"boot":step,"leg":leg,"shin":shin}
    bends=[]
    for i,(digit,x,tip,start,_) in enumerate(digit_layout(sign)):
        length=m(digit+"_length")
        caps=[]
        axis=sign*root[:3,0]
        loads=((0.,.87),(.43,1.),(.74,.5))
        # A resting hand closes in a cascade toward its little finger.
        # Each dorsal bend is across the digit's measured palm plane.
        amount=fingers*(1.,.69,.83,.94,1.)[i]
        if i==0:
            loads=((0.,.66),(.55,.82))
            amount=thumb
            axis=sign*(.9*root[:3,0]+.42*root[:3,1])
        else:
            axis=sign*(root[:3,0]+width*(tip-x)/length*root[:3,2])
        current=np.eye(4)
        for j,(frac,gain) in enumerate(loads,1):
            origin=root @ [width*(x+frac*(tip-x)),6.,-palm*start-frac*length,1.]
            current=current @ turn(-amount*gain,axis,origin[:3])
            matrices["D"+str(i+4)+str(j)]=aim@curl@current
            caps.append((palm*start+frac*length,current))
        bends.append((x*width,tip*width,length,caps))

    def suit(points):
        pos=points.copy()
        local=(points-arm[:3,3])@arm[:3,:3]
        down=-local[:,2]
        weight=smoothstep((points[:,0]*sign-f.arm_root+124)/87)
        weight*=smoothstep((down+123)/49)*smoothstep((175-np.abs(local[:,0]))/45.)
        select=weight>0
        if np.any(select):
            src=points[select]
            at=src.copy()
            local_hand=(src-root[:3,3])@root[:3,:3]
            sample=-local_hand[:,2]>palm*.43
            phal=local_hand[sample]
            if len(phal):
                cx,_,depth=phal.T
                dz=-depth
                dist=[]
                for first,last,length,caps in bends:
                    t=(dz-caps[0][0])/length
                    a=first+(last-first)*np.clip(t,0,1)
                    dist.append((cx-a)**2+np.maximum(0,-t*length)**2)
                index=np.argmin(dist,axis=0)
                place=at[sample]
                for digit,(_,_,_,caps) in enumerate(bends):
                    owns=index==digit
                    verts=place[owns]
                    xyz=verts.copy()
                    for base,mat in caps:
                        a=smoothstep((dz[owns]-base+6.)/12.)[:,None]
                        xyz+=a*(trimesh.transform_points(verts,mat)-xyz)
                    place[owns]=xyz
                at[sample]=place
            a=smoothstep((down[select]-upper+38.)/76.)[:,None]
            at+=a*(trimesh.transform_points(at,curl)-at)
            pos[select]+=weight[select,None]*(trimesh.transform_points(at,aim)-src)
        # Blend garment only. Never alter rigid shell geometry.
        zone=(points[:,2]<f.joint+38.)&(points[:,0]*sign>1.)&(points[:,0]*sign<246.)
        src=points[zone]
        x=src[:,0]*sign
        z=src[:,2]
        a=smoothstep((f.joint+38.-z)/121.)*smoothstep((x-1.)/37.)
        at=trimesh.transform_points(src,leg)
        calf=smoothstep((knee+27.-z)/62.)
        at+=calf[:,None]*(trimesh.transform_points(src,shin)-at)
        foot_mix=smoothstep((ankle+69.-z)/96.)
        at+=foot_mix[:,None]*(trimesh.transform_points(src,step)-at)
        pos[zone]+=a[:,None]*(at-src)
        return pos
    return matrices,suit


class Stance:
    def __init__(self,fit,parts,settings=SETTINGS,head=HEAD):
        self.f=fit
        self.settings=settings
        self.crown=turn(head[0],[0,0,1],[0,fit.head_y,fit.eye-40])@pitch(head[1],[0,fit.head_y,fit.eye-39])
        self.moves={"helmet":self.crown}
        self.links={}
        self.skins=[]
        for sign,side in SIDES.items():
            trans,bones=pose(fit,sign,settings[sign])
            self.moves.update({side+"-"+k:v for k,v in trans.items()})
            self.skins.append(bones)
        for p in parts.values():
            if p.region=="Helmet":
                self.links[p.id]="helmet"
            elif p.region in ("Thighs","Knees"):
                self.links[p.id]=p.side+"-leg"
            elif p.region=="Shins" or "gaiter" in p.mesh.metadata:
                self.links[p.id]=p.side+"-shin"
            elif p.region in ARM or p.region=="Boots":
                code=p.id.split("-")[1]
                if code in ("D91","D92","D93"):
                    code="D8"+code[2:]
                name=p.mesh.metadata.get("digitLink",code)
                target="boot" if p.region=="Boots" else "elbow" if p.region in ("Forearms","Hands") else "arm"
                if p.mount=="digit" or "digitLink" in p.mesh.metadata:
                    target=name
                self.links[p.id]=p.side+"-"+target

    def view(self,projection):
        inv=np.linalg.inv(projection)
        return dict(groups=self.links,matrices={k:(projection@m@inv).round(9).tolist() for k,m in self.moves.items()})

    @staticmethod
    def is_draped(p):
        return p.mesh.metadata.get("stockGroup") in {"stretch-elbow-sleeve-pair","compression-leggings","mock-neck-shirt"}

    def drape(self,p):
        if not self.is_draped(p):raise ValueError("Use the garment field only on textile.")
        if p.mesh.metadata["stockGroup"]=="mock-neck-shirt":
            draped=self.model(p.mesh)
            if not draped.is_volume:raise ValueError("Check folded collar: "+p.id)
            return draped
        if p.mesh.metadata["stockGroup"]=="compression-leggings":
            cloth=p.mesh.copy()
            cloth.vertices=self.skins[0 if p.side=="left" else 1](cloth.vertices)
            if not cloth.is_volume:raise ValueError("Check leggings in stance: "+p.id)
            return cloth
        mesh=p.mesh.copy()
        side=1 if p.side=="left" else -1
        verts=np.asarray(mesh.vertices).copy()
        angle=self.settings[side][2]
        # On the compression side, the pleat can flatten before the
        # continuous knit backing is carried around the elbow.
        u,v=mesh.metadata["uv"].T
        taper=np.interp(v,[-82.,-66.,-54.,-17.,5.,23.],[0.,.42,1.,1.,.33,0.])
        across=np.interp(abs(u+100.),[0.,28.,58.,75.,103.],[1.,1.,.95,.55,0.])
        compression=np.interp(angle,[0.,8.,15.,23.],[0.,.20,.69,1.])
        change=compression*taper*across*(elbow_fold(u,v)+.60)
        # The more pliable gusset recovers a little radial cloth allowance
        # as it compresses, while its thicker raised zones still flatten.
        recover=np.interp(angle,[0.,22.,32.,52.],[0.,0.,.42,.87])
        change-=recover*taper*across
        if "foldDimensions" in mesh.metadata:
            z,width=mesh.metadata["foldDimensions"]
            change+=compression*elbow_cap_fold(u,v,z,width)
        theta=np.pi/2+u/64.
        outward=np.column_stack((np.sin(theta),-np.cos(theta),0.*theta))
        radial=outward @ self.f.arm[side][:3,:3].T
        verts-=np.tile(radial*change[:,None],(2,1))
        mesh.vertices=self.skins[0 if side==1 else 1](verts)
        return mesh

    def model(self,body):
        mesh=body.copy()
        from collar import neck_field
        points=neck_field(self.f,mesh.vertices,self.crown)
        for skin in self.skins:
            points=skin(points)
        mesh.vertices=points
        return mesh
