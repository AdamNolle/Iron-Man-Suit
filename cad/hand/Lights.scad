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
        for(q=[0:11])rotate([0,0,15+q*30])arc(37.2,39.1,-3,3,19.25,3);
        for(x=[-1,1])for(i=[-1,1])
            capsule([x*47,i*20],[x*51,i*10],2,3,2.65);
    }
}
module mask(trap){
    difference(){
        union(){
            cylinder(d=68,h=5.6);
            for(a=[90,210,330])rotate([0,0,a])arc(32,37.2,-6,6,0,2.4);
            if(!trap)translate([0,0,5.5])cylinder(d1=58,d2=55,h=1.35);
            else translate([0,0,5.5])linear_extrude(1.5)offset(r=3.0)polygon([
                    [-22,17],[-22,19],[22,19],[22,17],[13,-16],[7,-22],[-7,-22],[-13,-16]]);
        }
        if(!trap){
            hole(0,0,50,10);
            translate([0,0,6.1])cylinder(d1=49.9,d2=52,h=1.05);
        }else{
            translate([0,0,-1])linear_extrude(10)scale([.88,.88])offset(r=1.1)offset(delta=-1.1)
                polygon([[-23,20],[23,20],[24,16],[14,-15],[8,-21],[-8,-21],[-14,-15],[-24,16]]);
            for(s=[-1,1])for(j=[0:2])
                capsule([s*(20-j),-4-j*3.25],[s*(26-j),-2-j*3.25],1.4,2,4.7);
        }
        anti_turn();
        for(a=[0,120,240])rotate([0,0,a])
            for(v=[-9,0,9])arc(29.5,31.8,v-2,v+2,4.6,3);
        for(a=[30,150,270])rotate([0,0,a])
            translate([30.9,0,4.4])cylinder(d=4.1,h=4,$fn=6);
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
        for(a=[0:45:315])rotate([0,0,a])arc(12.7,14,-6,6,3.8,3);
    }
}
if(part==1)bridge();
if(part==2)mask(false);
if(part==3)mask(true);
if(part==4)cylinder(d=56.8,h=1.6);
if(part==5)bib();
if(part==6)bib_guard();
if(part==7)palm();
if(part==8)palm_guard();
if(part==9)cylinder(d=26,h=1.6);
