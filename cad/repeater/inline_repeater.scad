// Opaque two-piece inline repeater enclosure for upper-arm webbing.
// Units in mm. Print tray floor down and cover roof down as separate jobs.
part = "tray"; // tray, cover, or assembly (preview only)
$fn = 64;

outer_x = 28;
outer_y = 56;
outer_corner_r = 4;
tray_z = 14.8;
cover_z = 16.6;
base_t = 1.8;

clear_x = 17.6;       // clear electronics width across the arm
clear_y = 34.6;       // clear electronics length along the arm
clear_z = 10.8;       // requested minimum clear electronics height

screw_x = 11.25;
screw_y = 23.25;
boss_r = 2.25;
pilot_d = 1.65;       // M2 self-tapping pilot, blind into each tray boss
cover_clear_d = 2.25; // M2 through clearance
head_pocket_d = 4.25;

channel_x = 8.0;
channel_z = 4.4;
channel_center_z = 5.05;
channel_length = 13.6;
strain_y = 22.6;
strain_rib_w = 8.8;
strain_rib_l = 7.2;
strain_rib_bottom = 7.25;
foam_pocket_w = 8.0;
foam_pocket_l = 6.0;
foam_pocket_depth = 0.8;

assert(tray_z-base_t >= clear_z,
       "Tray/cover separation is below the minimum electronics clear height.");
assert(screw_x-boss_r > clear_x/2 && screw_y-boss_r > clear_y/2,
       "Corner screw bosses must remain outside the electronics chamber.");
assert(outer_x/2-(screw_x+boss_r) >= 0.45,
       "Corner bosses need a printable wall margin.");
assert(strain_y-strain_rib_l/2 > clear_y/2,
       "Cable compression ribs must remain outside the clear electronics chamber.");

module rounded_footprint(x, y, r) {
    offset(r=r) square([x-2*r, y-2*r], center=true);
}

module rounded_prism(x, y, z, r) {
    linear_extrude(height=z) rounded_footprint(x, y, r);
}

module rounded_channel(x, y_length, z, r=1.0) {
    rotate([90,0,0])
        linear_extrude(height=y_length, center=true)
            offset(r=r) square([x-2*r, z-2*r], center=true);
}

module screw_bosses() {
    for (sx=[-1,1], sy=[-1,1])
        translate([sx*screw_x, sy*screw_y, base_t])
            cylinder(r=boss_r, h=tray_z-base_t);
}

module tray() {
    difference() {
        union() {
            rounded_prism(outer_x, outer_y, tray_z, outer_corner_r);
            screw_bosses();
        }

        // Open cavity leaves a continuous smooth tray floor.
        translate([0,0,base_t])
            linear_extrude(height=tray_z-base_t+0.3)
                rounded_footprint(clear_x, clear_y, 2.0);

        // Two radiused end tunnels for a protected three-conductor 22 AWG harness.
        for (sy=[-1,1])
            translate([0, sy*strain_y, channel_center_z])
                rounded_channel(channel_x, channel_length, channel_z, 1.0);

        // Open the roof above each channel so the lid ribs can descend.
        // The previous sealed tunnel blocked both ribs before the lid seated.
        for(sy=[-1,1])
            translate([0,sy*strain_y,channel_center_z])
                translate([0,0,5.1]) cube([9.6,8.0,10.2],center=true);
        // The lid keys engage shallow slots with 0.35 per-side clearance.
        for(sx=[-1,1])
            translate([sx*11.9,0,tray_z-.8])
                cube([1.9,5.7,1.9],center=true);
        // Blind pilots leave the underside closed and smooth.
        for (sx=[-1,1], sy=[-1,1])
            translate([sx*screw_x, sy*screw_y, base_t+1.15])
                cylinder(d=pilot_d, h=tray_z-base_t-1.15+0.05);
    }
}

module strain_ribs() {
    for (sy=[-1,1])
        let(rib_h=tray_z-strain_rib_bottom)
        translate([0, sy*strain_y, (tray_z+strain_rib_bottom)/2])
            difference() {
                cube([strain_rib_w, strain_rib_l, rib_h], center=true);
                // A flat seat receives a small compliant foam pad above the cable bundle.
                translate([0,0,-rib_h/2+foam_pocket_depth/2])
                    cube([foam_pocket_w, foam_pocket_l, foam_pocket_depth], center=true);
            }
}

module cover() {
    difference() {
        union() {
            translate([0,0,tray_z])
                rounded_prism(outer_x, outer_y, cover_z-tray_z, outer_corner_r);

            // Short side keys locate the cover without entering the clear electronics cavity.
            for (sx=[-1,1])
                translate([sx*11.9,0,tray_z-0.7])
                    cube([1.2,5.0,1.4], center=true);

            strain_ribs();
        }

        for (sx=[-1,1], sy=[-1,1]) {
            translate([sx*screw_x, sy*screw_y, tray_z-0.02])
                cylinder(d=cover_clear_d, h=cover_z-tray_z+0.05);
            translate([sx*screw_x, sy*screw_y, cover_z-0.3])
                cylinder(d=head_pocket_d, h=0.35);
        }
    }
}

if (part == "tray") {
    tray();
} else if (part == "cover") {
    cover();
} else if (part == "assembly") {
    color("#39434c") tray();
    color("#20272e") cover();
} else {
    assert(false, "Set part to tray, cover, or assembly.");
}
