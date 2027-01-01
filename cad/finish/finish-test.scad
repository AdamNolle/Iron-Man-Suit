// Mk 43 / 46 | finish coupons for the Original Prusa i3 MK3S+.
// Print face up from the supplied orientations. All dimensions in mm.
// 1, 2 and 3 have one, two and three ticks. 4 + 5 form a clearance gauge.
part = 1;
$fn = 48;
module rounded(x,y,r,h) {
    linear_extrude(height=h) offset(r=r) square([x-2*r,y-2*r],center=true);
}
module hole(x,y,d,z=-1,h=35){
    translate([x,y,z]) cylinder(d=d,h=h);
}
module tile(tag) {
    // Parallel specimen surfaces, a curved reflection, shoulder and narrow key line.
    // The long glancing light shows scratches and bridging after the clear coat.
    difference(){
        union(){
            intersection(){
                rotate([90,0,0]) translate([0,-84,0])
                    difference(){
                        cylinder(r=92,h=48,center=true,$fn=180);
                        cylinder(r=89.6,h=50,center=true,$fn=180);
                    }
                translate([0,0,-3]) rounded(66,48,4,15);
            }
            for(s=[-1,1])
                translate([s*36,0,0]) rounded(14,48,3,2.55);
            // Tapered raised blade replicates a separately painted trim line.
            hull(){
                translate([-14,-14,6.2]) cylinder(r=1.7,h=2.5);
                translate([13,-9,6.2]) cylinder(r=2.7,h=2.8);
                translate([16,7,5.7]) cylinder(r=1.7,h=2.45);
            }
        }
        // Stand the specimen on two flat feet. Only the inside takes support.
        translate([0,0,-5]) cube([140,120,10],center=true);
        for(s=[-1,1])hole(37.5*s,16,4.5);
        for(i=[0:tag-1])
            translate([-39,-14+i*5,2.55])cube([6,2,1.4],center=true);
        // Witness key lines of nominal widths 0.5, 0.8 and 1.2.
        for(i=[0:2])
            translate([0,6+5*i,8.25])cube([16,[0.5,0.8,1.2][i],2.15],center=true);
    }
}
module gauge(){
    difference(){
        rounded(92,42,4,3);
        for (i=[0:3]) {
            x=-31.5+21*i;
            translate([x,2,-1]) rounded(3+[0.2,0.35,0.5,0.75][i],19,0.45,5);
            for(k=[0:i]) translate([x-5+3*k,-13,2.9]) cube([1.3,5,1.4],center=true);
        }
        // Index top left by the only bevel.
        translate([-46,21,1.5]) rotate([0,0,45]) cube([12,12,5],center=true);
    }
}
module blade(){
    linear_extrude(height=3)
        offset(r=0.9) offset(delta=-0.9)
        polygon([[-8,-35],[8,-35],[8,0],[16,4],[16,21],[12,26],[-12,26],[-16,21],[-16,4],[-8,0]]);
}
if(part<=3) tile(part);
else if(part==4) gauge();
else if(part==5) difference(){blade();hole(0,16,5);}
else assert(false, "Choose a tile, the gauge, or the gauge blade.");
