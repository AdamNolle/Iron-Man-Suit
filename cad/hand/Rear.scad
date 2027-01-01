// C1 dual-pull back. Coordinates in mm relative to the actual wearer-left hinge axis.
// The second side is mirrored. A removable D-pin drops through both knuckles.
// A short, soft keeper through the flag and the lower of its two tie ports
// keeps the pin seated. Never carry a person's weight on this mechanism.
$fn=56;
part=1;
pin=6;
clearance=0.35;                 // radial, validate on journal coupon
bore=pin+2*clearance;
barrel=13;
eps=0.04;
module journal(z0,h){
    difference(){
        union(){
            translate([0,0,z0]) cylinder(d=barrel,h=h);
            translate([0,-5.8,z0]) cube([11,4.6,h]);
        }
        translate([0,0,z0-eps]) cylinder(d=bore,h=h+2*eps);
    }
}
module port(x,z,d=4.2,span=13){
    hull()for(a=[-1,1])
        translate([x,-13,z+a*span/2])rotate([-90,0,0]) cylinder(d=d,h=25);
}
module stile(upper=false,moving=false) {
    start=upper ? 5 : -148;
    height=143;
    station=upper ? 86 : -86;
    // The two narrow straps through each printed stile go to the same fabric backing.
    difference(){
        hull()for(x=[10.5,20.2],z=[start+3,start+height-3])
            translate([x,-5.8,z])rotate([-90,0,0])cylinder(h=4.6,d=6);
        for(h=[17,43,127])if(upper || h!=127)port(15.5,upper ? h : -h);
        if(!moving){
            // Tie below the head. Keep the moving knuckle's axial gaps clear.
            port(15.5,station+15,3.4,0.2);
        }
    }
    translate([0,0,station]){
        if(moving)journal(-9,18);
        else for(z=[-22,9.6]) journal(z,12.4);
    }
}
module guide(opening){
    // A stationary smooth post replaces the pin, roller and screw. Test friction with
    // actual textile cord. Do not use a print with seams or support marks on the post.
    q=opening?[18,5]:[14,-16];
    p=opening?[42,42]:[-42,-48];
    low=opening ? -143 : -131;
    hull(){
        translate([11,-5.8,-144]) cube([11,4.6,32]);
        translate([q.x,q.y,-144])cylinder(d=11,h=32);
    }
    for(h=[low,low+14])hull(){
        translate([q.x,q.y,h])cylinder(d=11,h=4);
        translate([p.x,p.y,h])cylinder(d=18,h=4);
    }
    translate([p.x,p.y,low+2])cylinder(d=11,h=14);
}
module horn(){
    difference(){
        union(){
            hull()for(x=[-80,-19],z=[-135,-121])
                translate([x,-2.75,z])rotate([-90,0,0])cylinder(d=12,h=5);
            translate([-22,-5.8,-140])cube([11,8.05,24]);
        }
        for(z=[-134,-122])port(-80,z,4.1,0.1);
        hull()for(x=[-65,-37])translate([x,-4,-128])rotate([-90,0,0])cylinder(d=9,h=9);
    }
}
module pin_body(){
    // D flat and flag share a build plane. Print long axis horizontal, flag hole vertical.
    difference(){
        union(){
            translate([0,0,-22.75])cylinder(d=pin,h=46.05);
            hull() for(x=[-2.3,2.3],z=[24.7,31.1])
                translate([x,-2.15,z])rotate([-90,0,0])cylinder(d=4.8,h=4.3);
        }
        translate([-12,-13,-27])cube([24,10.85,64]);
        port(0,28.6,3.6,0.1);
    }
}
module return_tab(ribbed){
    difference(){
        hull()for(x=[-6.5,6.5],y=[-26,26])translate([x,y,0])cylinder(d=8,h=3.2);
        for(y=[18,24])translate([0,y,-1])cylinder(d=3.8,h=7);
    }
    if(ribbed)for(y=[-6,-13,-20])
        hull()for(x=[-6,6])translate([x,y,3])cylinder(d=3,h=1.8);
}
module pull_tab(width){
    difference(){
        hull()for(x=[-width/2+4,width/2-4],y=[-12,12])
            translate([x,y,0])cylinder(d=8,h=3.2);
        for(y=[1,9])hull()for(x=[-width/2+6,width/2-6])
            translate([x,y,-1])cylinder(d=4.1,h=7);
    }
    hull()for(x=[-width/2+6,width/2-6])translate([x,-9,3])cylinder(d=6,h=1.8);
}
if(part==1){stile(false,false);guide(true);guide(false);}
if(part==2){mirror([1,0,0])stile(false,true);horn();}
if(part==3)stile(true,false);
if(part==4)mirror([1,0,0])stile(true,true);
if(part==5)pin_body();
if(part==6)return_tab(true);
if(part==7)return_tab(false);
if(part==8)pull_tab(59);
if(part==9)pull_tab(34);
if(part==10)pull_tab(22);
if(part==11){
    // Three as-printed test bores. Flag end of the coupon is the smallest.
    difference(){
        hull()for(x=[-21,21],y=[-5,5])translate([x,y,0])cylinder(d=7,h=9);
        for(i=[0,1,2])translate([i*15-15,0,-1])cylinder(d=pin+0.5+0.2*i,h=11);
        translate([-26,4,-1])cube([9,8,12]);
    }
}

// Sleeve aligns each pair of 143 mm stiles without a separate fixture.
// Two flexible ties per sleeve pass through the lined-up slots. Internal
// side stops set a 10 mm gap between the two stiles without pinching them.
module sleeve(){
    difference(){
        hull()for(x=[6.8,23.9],y=[-6.5,-.5])
            translate([x,y,-29])cylinder(d=3.5,h=58);
        translate([7.1,-6.2,-31])cube([16.5,5.4,62]);
        for(z=[-17,17])port(15.5,z,5.0,13.4);
    }
    for(x=[7,22.35])translate([x,-6.6,-4.7])cube([1.4,6.1,9.4]);
}
if(part==12)sleeve();
if(part==13)mirror([1,0,0])sleeve();

// Short removable dress grip, retained on a continuous folded 25 mm web.
// Carry the textile cradle itself. No lifting load relies on this printed grip.
module carry_shoe(){
    difference(){
        hull()for(x=[-14,14],y=[-17,17])translate([x,y,0])cylinder(d=12,h=4.8);
        for(y=[-11,11])hull()for(x=[-11.5,11.5])
            translate([x,y,-1])cylinder(d=4.5,h=8);
        for(y=[-18,18],x=[-10,10])
            translate([x,y,3.5])cylinder(h=2,d1=3.2,d2=5.6,$fn=6);
    }
    for(y=[-5,0,5])hull()for(x=[-14,14])
        translate([x,y,4.6])cylinder(h=1.65,d1=3.6,d2=2.4);
}
if(part==14)carry_shoe();
