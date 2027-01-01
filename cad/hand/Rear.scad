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
    p=opening?[42,42]:[-23,-47];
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
// Ease the exposed shoulder into the face without moving the rear datum,
// changing the two slot centers or reducing web capacity. All outlines convex.
module beveled_tab(points,h,r,lip=.64) {
    hull(){
        linear_extrude(height=h-lip)
        offset(r=r) offset(delta=-r) polygon(points);
        translate([0,0,h-.08]) linear_extrude(height=.08)
        offset(r=r-.24) offset(delta=-r-lip+.24) polygon(points);
    }
}
module return_tab(ribbed){
    h=ribbed?3.2:2.45;
    difference(){
        beveled_tab([[-6.5,-30],[6.5,-30],[10.5,-22],[10.5,11],
            [8.5,27],[6.3,30],[-6.3,30],[-8.5,27],[-10.5,11],[-10.5,-22]], h,1.35);
        for(y=[18,24])translate([0,y,-1])cylinder(d=3.8,h=7);
        // A pair of slanted recesses flanks the lead return. No raised
        // texture on the smooth close grip and no obstruction at its eyes.
        for(s=[-1,1]) scale([s,1,1])
            translate([0,0,h-.42])linear_extrude(height=.58)
            polygon([[4.4,24.9],[6.25,13.8],[6.25,6.6],[8.25,4.0],
                     [8.25,12.8],[6.25,22.1]]);
        // Matching inboard and outboard arrowheads on the polished land.
        translate([0,ribbed?7:-24.65,h-.39])
        scale([1,ribbed?1:-1,1])linear_extrude(height=.64)
            polygon([[-5,-2.6],[0,1.4],[5,-2.6],[5,-.6],[0,3.4],[-5,-.6]]);
    }
    if(ribbed){
        // Three full-width rakes mark the opening side under a glove.
        for(i=[0:2])hull()for(side=[-1,1]) {
            translate([side*7,-6-i*7+side*1.4,3.0])cylinder(d=3.8,h=1.09);
            translate([side*6.65,-6-i*7+side*1.4,4.05])cylinder(d=2.52,h=.75);
        }
    }else{
        // Smooth CLOSE pad follows the thumb in one continuous direction.
        hull()for(y=[-18,10]){
            translate([0,y,2.34])cylinder(d=(y<0?7.0:8.5),h=.35);
            translate([0,y,2.61])cylinder(d=(y<0?5.6:7.1),h=.59);
        }
    }
}

module pull_tab(width){
    half=width/2;
    difference(){
        beveled_tab([[-half+5,-16],[half-5,-16],[half-1,-12],[half,-6],
                [half,8],[half-4,16],[-half+4,16],[-half,8],[-half,-6],[-half+1,-12]],
                3.2,1.25);
        for(y=[1,9]) {
            // Leave the original 4.1 mm throat through the straight land.
            hull()for(x=[-half+6,half-6])
                translate([x,y,-1])cylinder(d=4.1,h=7);
            hull()for(x=[-half+6,half-6])
                translate([x,y,2.77])cylinder(d1=4.1,d2=5.25,h=.58);
        }
        // One chevron for the broad upper grip, two for its lower mate.
        // A contrasting rub of paint is confined to these recessed marks.
        if(width>30){
            for(i=[0:(width>40?0:1)])
            translate([width>40?0:9*i-4.5,13.46,2.75])
            linear_extrude(height=.65)
                polygon([[-3.6,1.25],[0,.05],[3.6,1.25],[3.6,-.03],
                         [0,-1.26],[-3.6,-.03]]);
            for(s=[-1,1])scale([s,1,1])
                translate([0,0,2.78])linear_extrude(height=.62)
                polygon([[half-3.15,-4.0],[half-1.55,-5.6],[half-1.55,7.9],
                         [half-3.15,10.7],[half-3.15,3.5],[half-2.6,2.2],
                         [half-2.6,-.4],[half-3.15,-1.35]]);
        }
        if(width>40)for(s=[-1,1])scale([s,1,1])
            translate([0,0,2.76])linear_extrude(height=.65)
            polygon([[5,12.8],[17.7,12.8],[20.4,14.3],[7.8,14.3]]);
    }
    // Broad rolled lip with a flat upper land. Its ridges are lower than
    // the main stop so the finger always meets the stop first on release.
    hull()for(side=[-1,1]){
        translate([side*(half-6),-8.8+side*.15,3.0])cylinder(d=6,h=.84);
        translate([side*(half-7),-8.8+side*.15,3.80])cylinder(d=4.42,h=.75);
    }
    for(x=[-1,1])hull(){
        translate([0,-4.0,3.0])cylinder(d=2.4,h=.75);
        translate([x*(half-7.75),-5.4,3.0])cylinder(d=2.4,h=.75);
    }
}
// Chest release trim. The rail is carried by the continuous web; it comes
// away with that one peel. There is no rigid catch in the chest shell.
module chest_rail(x0,y0,x1,y1,wide=4.8){
    hull(){
        for(p=[[x0,y0],[x1,y1]]){
            translate([p.x,p.y,3.04])cylinder(d=wide,h=.24);
            translate([.97*p.x,p.y+.28,3.71])cylinder(d=wide*.84,h=.14);
            translate([.95*p.x,p.y+.56,4.43])cylinder(d=wide*.50,h=.12);
        }
    }
}

module chest_peel(width,upper=false){
    half=width/2;
    // The wider land stays at the two web slots. Only the nose and
    // heel taper; the slots retain the same mirrored load lands.
    corners=[[-half+9,-16],[half-9,-16],[half-3.2,-12.35],[half-1.15,-8.2],
             [half,-3],[half,10.3],[half-1.1,12.25],[half-6.3,16],
             [-half+6.3,16],[-half+1.1,12.25],[-half,10.3],[-half,-3],
             [-half+1.15,-8.2],[-half+3.2,-12.35]];
    difference(){
        union(){
            beveled_tab(corners,3.2,1.32,.84);
            if(upper){
                for(s=[-1,1])chest_rail(0,-10.5,s*(half-8.4),-8.1,5.4);
            }else{
                for(s=[-1,1])chest_rail(s*2.9,-9.8,s*9.7,-7.8,4.7);
            }
        }
        for(y=[1,9]){
            hull()for(x=[-half+6,half-6])translate([x,y,-1])cylinder(d=4.1,h=7);
            hull()for(x=[-half+6,half-6])translate([x,y,2.77])cylinder(d1=4.1,d2=5.25,h=.58);
        }
        // One quiet cue on the broad upper release, a pair on the lower.
        // Leave the flat thickness around the slots and the rear face intact.
        for(x=upper?[0]:[-4.55,4.55])
            translate([x,13.54,2.75])linear_extrude(height=.56)
                polygon([[-3.45,1.19],[0,.12],[3.45,1.19],[3.45,.08],
                         [0,-1.14],[-3.45,.08]]);
        for(s=[-1,1])scale([s,1,1])translate([0,0,2.78])linear_extrude(height=.52)
            polygon([[half-6.3,-13.95],[half-4.8,-12.35],
                     [half-3.85,-9.4],[half-4.85,-10.2],[half-7.55,-14.05]]);
    }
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
if(part==15)chest_peel(34);
if(part==16)chest_peel(59,true);
