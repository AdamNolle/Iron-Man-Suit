// C1 · matching hand-assembled chest and palm parts. Millimeters.
// Positive Z faces the viewer. The two emitters stay on a separate soft bib.
// The bridge, tray, guards and masks all print independently. No purchased fasteners.
part=1;
$fn=112;
eps=.06;
module capsule(a,b,d,h,z=-.1){
    hull()for(p=[a,b]) translate([p.x,p.y,z])cylinder(d=d,h=h,$fn=32);
}
module hole(x,y,d,h,z=-.1){translate([x,y,z])cylinder(d=d,h=h);}
module arc(r0,r1,a,b,z,h){
    points=concat([for(v=[a:(b-a)/24:b+.001])[r1*cos(v),r1*sin(v)]],
                  [for(v=[b:-(b-a)/24:a-.001])[r0*cos(v),r0*sin(v)]]);
    translate([0,0,z])linear_extrude(h)polygon(points);
}
module anti_turn(){
    for(x=[-3.5,3.5])hole(x,31.35,3.2,30,-1);
}
module bridge(){
    difference(){
        union(){
            linear_extrude(3.2)offset(r=3.7)offset(delta=-3.7)
                polygon([[-60,37],[-41,60],[41,60],[60,37],[57,-33],[37,-57],[-37,-57],[-57,-33]]);
            translate([0,0,3])cylinder(d=84,h=11.7);
            translate([0,0,14.6])cylinder(d1=84,d2=80,h=5.6);
        }
        // A 54 mm light pipe and a flat 57.8 mm recess for the 56.8 x 1.6 mm lens.
        hole(0,0,54,28);
        hole(0,0,57.8,13,13.2);
        hole(0,0,69,11,14.85);
        // Azimuth without the tool-path allowance is -32 to 0. Lift past the
        // entry window, seat, then turn counterclockwise viewed from outside.
        for(a=[90,210,330])rotate([0,0,a]){
            arc(33,37.8,-39,-25,14.84,9);
            arc(33,37.8,-39,7,14.84,3.12);
        }
        anti_turn();
        // Thin lacing ports. Keep their exits accessible in either outer shell.
        for(y=[-50,52],x=[-22,22],d=[-4,4])hole(x+d,y,3.6,6);
        // Four shared pairs for the interchangeable C20 ring. All tethers
    // stay outboard of the bayonet track and separate from the shirt leads.
    for(x=[-1,1],y=[-1,1],a=[33.75,41.25])
        translate([x*47.35*cos(a),y*47.35*sin(a),-.1]) cylinder(d=2.3,h=3.5,$fn=28);
    for(q=[0:11])rotate([0,0,15+q*30])arc(37.2,39.1,-3,3,19.25,3);
        for(x=[-1,1])for(i=[-1,1])
            capsule([x*47,i*20],[x*51,i*10],2,3,2.65);
    }
}
// Mark 46, round white aperture inside a clipped trapezoidal surround.
// Under the front land the register, rim, bayonet and keepers are shared.
module trap_face(){
    // The shoulders follow the inverted C20 plate. Remain inside the
    // circular bearing except above the 5.06 mm front seat.
    offset(r=1.35)offset(delta=-1.35)polygon([
        [-18.55,27.84],[18.55,27.84],[22.1,25.7],[29.7,16.25],
        [31.6,9.4],[28.45,-5.1],[19.2,-22.5],[15,-28.45],
        [-15,-28.45],[-19.2,-22.5],[-28.45,-5.1],
        [-31.6,9.4],[-29.7,16.25],[-22.1,25.7]]);
}
module trap_reveal(){
    // A second ring of milled seats continues the pattern on the diffuser.
    for(a=[14,34,146,166])
        panel_arc(26.90,28.18,a,6.55,6.37,1.10,7);
    for(s=[-1,1])scale([s,1,1]){
        translate([0,0,6.35])linear_extrude(1.1)
            polygon([[11.9,25.7],[18.3,25.7],[22.3,21.2],[21.45,20.35],
                     [17.63,24.32],[12.64,24.32]]);
        translate([0,0,6.35])linear_extrude(1.1)
            polygon([[9.35,-25.9],[13.65,-25.9],[17.05,-20.55],
                     [15.4,-21.1],[12.94,-24.65],[10.8,-24.65]]);
    }
}
module panel_arc(r0,r1,at,span,z,h,steps){
    a=at-span;
    b=at+span;
    points=concat([for(i=[0:steps])let(v=a+(b-a)*i/steps)[r1*cos(v),r1*sin(v)]],
                  [for(i=[steps:-1:0])let(v=a+(b-a)*i/steps)[r0*cos(v),r0*sin(v)]]);
    translate([0,0,z])linear_extrude(h)polygon(points);
}
module mask_keepers(){
    // Same pin coordinates, bore and stop as the bridge. Coarser circular
    // facets avoid a skinny triangle at the tangent from a retaining lug.
    for(x=[-3.5,3.5])translate([x,31.35,-1])rotate([0,0,5.625])cylinder(d=3.2,h=30,$fn=32);
}
module mask(trap){
    difference(){
        union(){
            if(!trap)
                // Continuous stepped section. All relief stays on the show face.
                rotate_extrude()polygon([[0,0],[34,0],[34,5.11],[33.57,5.6],
                    [29.15,5.6],[28.48,6.13],[28.10,6.13],[27.65,6.72],
                    [27.20,6.72],[26.87,7.05],[0,7.05]]);
            else{
                rotate_extrude()polygon([[0,0],[34,0],[34,5.06],[33.52,5.6],[0,5.6]]);
                translate([0,0,5.38])linear_extrude(1.62,scale=.975)trap_face();
            }
            // The mounting lugs, seated height and indexing holes are shared.
            for(a=[90,210,330])rotate([0,0,a])arc(32,37.2,-6,6,0,2.4);
        }
        if(!trap){
            // Keep the original bore and its axial lens stop in one section.
            rotate_extrude()polygon([[0,-.1],[25,-.1],[25,6.15],[26,7.15],[0,7.15]]);
            for(a=[0:60:300]){
                panel_arc(29.68,31.06,a,14,4.97,1.15,7);
                panel_arc(31.86,33.00,a,6,5.16,.92,4);
                for(offset=[-18,18])
                    panel_arc(30.17,31.28,a+offset,2.6,5.16,.75,3);
            }
        }else{
            // A stepped annulus captures the same disc. Only the outside
            // edge opens out. The rear aperture keeps a 3.6 mm bearing.
            rotate_extrude()polygon([[0,-.1],[24.8,-.1],[24.8,5.52],
                                    [25.14,5.94],[25.14,6.51],[25.95,7.21],[0,7.21]]);
            trap_reveal();
            for(a=[197,221,319,343])panel_arc(30.6,32.21,a,6.5,4.99,1.00,7);
        }
        mask_keepers();
    }
}
module bib_slots(){
    for(x=[-30,30],y=[-12,12])capsule([x,y-5.9],[x,y+5.9],3.5,22);
}
module bib_outline(z,h){
    hull()for(x=[-28,28],y=[-17,17])hole(x,y,14,h,z);
}
module bib(){
    difference(){
        union(){
            bib_outline(0,2.8);
            // Open-ended rails around two 23.8 x 8 x 6.4 mm ready-made emitters.
            // 8.9-wide channels. End gaps admit plugs and the interconnect.
            for(y=[-13.55,0,13.55])capsule([-13,y],[13,y],4.65,5.95,2.6);
            for(x=[-21,21],y=[-20,20])hole(x,y,7,8.5,1.5);
            for(x=[-1,1],y=[-1,1])translate([21*x,y*20,9.95])cylinder(d1=4.8,d2=4.3,h=1.65);
        }
        bib_slots();
        for(y=[-19,19])capsule([-12,y],[12,y],3.2,4);
    }
}
module bib_guard(){
    difference(){
        bib_outline(0,2.6);
        for(y=[-6.775,6.775])capsule([-8.7,y],[8.7,y],6.3,5);
        for(x=[-21,21],y=[-20,20])hole(x,y,5.4,4);
        for(y=[-19,19])capsule([-12,y],[12,y],3.2,4);
        bib_slots();
    }
}
module palm_slots(){
    for(s=[-1,1])capsule([s*21,-5.8],[s*21,5.8],3.6,22);
}
module palm_floor(h){
    hull(){
        cylinder(d=36,h=h);
        for(x=[-21,21],y=[-8,8])hole(x,y,9,h,0);
    }
}
module palm(){
    difference(){
        union(){
            palm_floor(2.8);
            for(x=[-6.4,6.4])capsule([x,-10.5],[x,11],3.8,6.1,2.6);
            capsule([-6,-14.9],[6,-14.9],3.6,6.2,2.6);
            // Four lands back the disc perimeter before it can load the emitter.
            for(x=[-11.1,11.1],y=[-5.5,5.5])hole(x,y,4.0,7.4,2.6);
            for(x=[-15.9,15.9]){
                capsule([x,-6],[x,6],4.6,8,2.2);
                for(y=[-6,6])hole(x,y,3.1,1.8,10.1);
            }
        }
        palm_slots();
    }
}
module palm_guard(){
    difference(){
        union(){
            palm_floor(2.5);
            translate([0,0,2.4])cylinder(d1=35,d2=30,h=2.2);
        }
        hole(0,0,22,8);
        hole(0,0,26.8,2.1);
        for(s=[-1,1],y=[-6,6])hole(s*15.9,y,3.8,3.1);
        palm_slots();
        // A continuous narrow inner race and four shallow machining channels
        // stay above the lens pocket, elastic slots and the anti-turn seats.
        difference(){
            hole(0,0,24.72,1.5,4.20);
            hole(0,0,23.44,1.6,4.15);
        }
        for(a=[0:45:315])rotate([0,0,a])arc(12.7,14,-6,6,3.8,3);
        for(a=[45:90:315])rotate([0,0,a])arc(14.23,15.15,-8.2,8.2,4.25,1.5);
    }
}
if(part==1)bridge();
if(part==2)mask(false);
if(part==3)mask(true);
module chest_diffuser(){
    difference(){
        cylinder(d=56.8,h=1.6);
        // The smooth side goes on the bed. These broad, rear-facing
        // facets modulate thickness behind the translucent face.
        for(a=[15:30:345]){
            panel_arc(18.40,20.10,a,10.6,-.06,.46,5);
            panel_arc(21.63,24.25,a,6.6,-.06,.46,4);
        }
        rotate_extrude($fn=80)
            polygon([[10.18,-.06],[11.98,-.06],[11.98,.20],
                     [11.55,.37],[10.57,.37],[10.18,.18]]);
        for(a=[45:90:315])rotate([0,0,a])
            translate([0,0,-.06])linear_extrude(.46)
                polygon([[15.57,-.53],[17.29,-.53],[18.06,0],
                         [17.29,.53],[15.57,.53]]);
    }
}
if(part==4)chest_diffuser();
if(part==5)bib();
if(part==6)bib_guard();
if(part==7)palm();
if(part==8)palm_guard();
if(part==9)cylinder(d=26,h=1.6);
