// C1 dead-fitting parts in millimeters. Keep these away from energized connectors.
// Print the bank coupon and plug coupon as separate parts. The square rail
// deliberately exceeds ordinary USB plug height and fits only this dummy slot.
part=1;
width=22;
thickness=14;
projection=42;
$fn=36;
module flat_round(w,l,h,r){
    hull()for(x=[r-w/2,w/2-r],y=[r-l/2,l/2-r])
        translate([x,y])cylinder(r=r,h=h);
}
module bank(){
    difference(){
        flat_round(23,103,23,4);
        translate([-4.4,39.5,8.90])cube([8.8,14.5,14.25]);
        for(y=[-38,-30,-22])translate([-6,y,22.8])cube([12,2.8,.3]);
    }
}
// Model coordinates match the outlet face of the inert bank at y=51.5.
module head_in_use(){
    union(){
        translate([-width/2,51.7,13.5-thickness/2])cube([width,projection,thickness]);
        translate([-3.9,41.3,9.4])cube([7.8,10.6,8.2]);
    }
}
module print_head(){
    // The broad outside end is printed face down; the dummy rail grows up.
    translate([0,0,51.7+projection])rotate([-90,0,0])head_in_use();
}
module grip(){
    difference(){
        translate([-13,-13,0])cube([26,26,20]);
        translate([-1,-11,19.8])cube([2,22,.3]);
        translate([-11,-1,19.8])cube([22,2,.3]);
    }
}
module lamp_cube(){
    flat_round(23.8,8,6.4,.35);
}
module dock_cube(){
    flat_round(32,8,6.4,.8);
}
module bend_card(){
    // Visual references for untensioned mock-ups, not bend specifications.
    difference(){
        cube([90,38,2.4]);
        for(i=[0:3])
            translate([12+i*22,2.5,-.1])cube([.7,7,2.6]);
        for(i=[0:3]){
            r=[4,6,8,10][i];
            translate([10+i*22,36,-.1])cylinder(r=r,h=2.6);
        }
    }
}
if(part==1)bank();
if(part==2)print_head();
if(part==3)grip();
if(part==4)lamp_cube();
if(part==5)dock_cube();
if(part==6)bend_card();
if(part==7)head_in_use();
