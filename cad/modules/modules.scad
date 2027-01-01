// Shared removable lighting cassettes and paired rear controls. Dimensions in mm.
// CLI codes 1–4 are the light housings, 5–7 the left control parts, 8–9 gauges.
// The control pair on the other side is mirrored in the fitted exporter.
part = 1;
$fn = 96;
eps = 0.05;
hole3 = 3.55;
ring_board = 44.5;
jewel_board = 23;
fit_slack = 0.55;
rail_row = 17.4625;
cord_diameter = 2;
module bore(x,y,d,top,base=0) {
    translate([x,y,base-eps]) cylinder(d=d,h=top-base+2*eps);
}
module slot(p,q,d,z0,h) {
    hull() for(a=[p,q]) translate([a.x,a.y,z0-eps]) cylinder(d=d,h=h+2*eps,$fn=36);
}
module bolt_circle(r,count,turn=0){
    for(a=[0:count-1]) rotate([0,0,a*360/count+turn]) translate([r,0,0]) children();
}
module reactor(){
    // Base at flange z=0. The back cup clears the 66 mm bridge aperture.
    // The B4 electronics stay on the wearer. The rigid shell carries optics only.
    difference(){
        union(){
            translate([0,0,-4]) cylinder(h=4.2,d=58);
            cylinder(h=3.2,d1=86.5,d2=85);
            translate([0,0,3.1]) cylinder(h=8.9,d=61);
            bolt_circle(33,3,30) cylinder(h=12,d=11);
        }
        bore(0,0,51.2,12,-4);
        bore(0,0,55.6,12,11.8);
        for(x=[-28,28],y=[-28,28]) bore(x,y,3.65,4);
        bolt_circle(33,3,30) bore(0,0,hole3,13);
        bolt_circle(33,3,30) translate([0,0,-eps]) cylinder(d=6.65,h=2.7+eps,$fn=6);
        bolt_circle(12+26,12,0) hull(){
            for(y=[-2,2]) translate([0,y,1.2]) cylinder(h=3,d=3.2);
        }
    }
}
// C-R05. Sew two separate webbing tabs through the rounded side slots.
// Cable and resistor stay on the shirt side. The amber/black pulls are unrelated.
module shirt_light(){
    difference(){
        union(){
            cylinder(d=64,h=12.2);
            for(s=[-1,1]) hull(){
                for(y=[-13,13]) for(x=[23,35.5])
                    translate([s*x,y,0]) cylinder(d=11.6,h=4);
            }
        }
        for(s=[-1,1]) slot([s*35.5,-12.5],[s*35.5,12.5],3.8,0,4);
        bore(0,0,ring_board+2*fit_slack,12.2,5);
        // Recess under board for bottom-side solder. Keep four local lands
        // inside the board footprint, and a wide exit sector at six o'clock.
        difference(){
            bore(0,0,45.6,5,2.3);
            for(deg=[0,65,115,180,223,317])
                rotate([0,0,deg]) translate([19.1,0,2]) cylinder(d=4.2,h=4);
        }
        translate([-5.5,-33,2.3]) cube([11,19,10.5]);
        // M2 x 10 forming screws. Prove pilot size on the matching coupon.
        bolt_circle(27.8,3,90) bore(0,0,1.65,12.2,4.6);
    }
}
// C-R06. Clear 49 x 1 mm guard window trapped by this ring.
module shirt_guard(){
    difference(){
        cylinder(d=64,h=3.6);
        bore(0,0,45.2,3.6);
        bore(0,0,49.6,1.2);
        bolt_circle(27.8,3,90) bore(0,0,2.5,3.6);
    }
}
module retainer(){
    // 55 mm diameter x 2 mm opal disc. Three positions line up with the base.
    difference(){
        union(){
            cylinder(h=3.7,d1=77,d2=74);
            translate([0,0,3.65]) cylinder(h=2.55,d1=62,d2=58);
        }
        bore(0,0,50,7);
        bore(0,0,55.6,2.05);
        bolt_circle(33,3,30) bore(0,0,hole3,6);
        bolt_circle(33,3,30) bore(0,0,7.6,7,2.5);
        for(a=[0:30:359])
            if(a!=30 && a!=150 && a!=270)
                rotate([0,0,a]) slot([32,-2],[32,2],2.4,2.6,2);
    }
}
module palm(){
    // Elastic through the two rounded slots. The rear feed stays in an external pad channel.
    difference(){
        union(){
            cylinder(h=10,d=33);
            for(s=[-1,1]) hull(){
                translate([s*11,0,0]) cylinder(h=3.2,d=15,$fn=32);
                for(y=[-7.5,7.5])translate([s*21,y,0]) cylinder(h=3.2,d=8,$fn=32);
            }
        }
        bore(0,0,jewel_board+2*fit_slack,11,2.6);
        slot([-3,7],[3,7],5,0,3);
        for(s=[-1,1])slot([s*20,-5.4],[s*20,5.4],3.5,0,4);
    }
}
module palm_bezel(){
    difference(){
        cylinder(h=4.6,d1=33,d2=29);
        bore(0,0,22,6);
        bore(0,0,26.6,2.15);
    }
}
// Control parts use hinge-local coordinates (X outboard, Y back, Z up).
// Local z=0 is 6 mm above the lower rail end. Two through holes are 20 mm apart.
module mount_holes(s) {
    for(z=[6,26])translate([s*rail_row,-14,z])rotate([-90,0,0]) cylinder(d=4.5,h=23);
}
module tab(s,y){
    hull()for(x=[9,26],z=[3,29]){
        translate([s*x,y,z])rotate([-90,0,0]) cylinder(d=6,h=5,$fn=32);
    }
}
module horn(){
    difference(){
        union(){
            tab(-1,-2.75);
            hull()for(x=[-80,-27],z=[9,23])
                translate([x,-2.75,z])rotate([-90,0,0]) cylinder(d=12,h=5);
        }
        mount_holes(-1);
        for(z=[10,22]) translate([-80,-4,z])rotate([-90,0,0])
            cylinder(d=cord_diameter+2,h=9);
        hull()for(x=[-66,-34]) translate([x,-4,16])rotate([-90,0,0]) cylinder(d=9,h=9);
    }
}
module guide(open=true){
    // A separate 4 mm pin in the eye carries a free-turning smooth sleeve.
    // Two layers trap the cord. The aluminum strip separates both brackets.
    y0=open ? -2.75 : -10.75;
    P=open ? [42,42] : [-42,-48];
    Q=open ? [21,6] : [17,-18];
    A=open ? [15,4] : [13,-15];
    difference(){
        union(){
            tab(1,y0);
            hull(){
                translate([13,y0,0]) cube([12,5,32]);
                translate([A.x,A.y,0]) cylinder(d=9,h=31,$fn=28);
                translate([Q.x,Q.y,0]) cylinder(d=11,h=30,$fn=28);
            }
            for(z=open ? [1,15] : [13,27])
                hull(){
                    translate([Q.x,Q.y,z]) cylinder(d=12,h=4);
                    translate([P.x,P.y,z]) cylinder(d=18,h=4);
                }
        }
        mount_holes(1);
        bore(P.x,P.y,4.45,33);
        // Allow screwdriver and nut driver access at both mounting holes.
        for(z=[6,26]) translate([rail_row,open ? 2.25 : -34,z])
                      rotate([-90,0,0]) cylinder(d=10.8,h=open ? 28 : 23.25);
    }
}
module hole_card() {
    // Notch at top left, through holes increasing left to right.
    // Lower row tests C-R05, C-X01, C-Q03 cover pilot and the two
    // heat-set insert pockets in C-Q01. Verify on this scrap first.
    samples=[
        [-28, 7.0, 10.0, 1.65, 7.60],
        [-14, 4.5, 14.8, 1.65,11.85],
        [  0, 6.0,  8.0, 1.70, 5.50],
        [ 14, 8.0,  9.0, 4.20, 4.40],
        [ 28, 9.0, 10.0, 4.50, 6.40]
    ];
    difference(){
        union(){
            hull() for(x=[-41,41],y=[-10,10]) translate([x,y,0]) cylinder(d=7,h=3);
            for(s=samples)translate([s[0],-7.4,2.9])cylinder(d=s[1],h=s[2]-2.9);
        }
        for(i=[0:5]) bore(i*14-35,0,[3.2,3.4,3.6,4.2,4.4,4.6][i],4);
        for(s=samples)bore(s[0],-7.4,s[3],s[2],s[2]-s[4]+eps);
        translate([-46,8,-eps]) cube([9,8,4]);
    }
}
module hinge_jig() {
    // Scribe through the pilots, never drive a drill against the polymer edge.
    difference(){
        translate([0,0,0])cube([29,100,3]);
        for(i=[0,1]) bore(2+rail_row-5,50+(i-.5)*34.925,2,4);
    }
    for(x=[0,27]) translate([x,0,2.9]) cube([2,100,4.1]);
}
if (part==1) reactor();
else if (part==2) retainer();
else if (part==3) palm();
else if (part==4) palm_bezel();
else if (part==5) horn();
else if (part==6) guide(true);
else if (part==7) guide(false);
else if (part==8) hole_card();
else if (part==9) hinge_jig();
// 10 and 11 use the independent inline repeater source.
else if (part==12) shirt_light();
else if (part==13) shirt_guard();
