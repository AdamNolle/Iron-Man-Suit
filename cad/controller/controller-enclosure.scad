// Belt-mount enclosure for electronics/lighting/lighting.kicad_pcb.
// Units: mm. PCB-centered X/Y; +Y points toward PCB top; +Z faces components/outward.
// Base outside face is Z=0. PCB lower face is Z=9.0.
$fn = 48;

part = "assembled"; // "base", "cover", "grill", or "assembled"
preview_colors = true;

// PCB and case envelope
pcb_x = 85;
pcb_y = 55;
pcb_t = 1.6;
pcb_hole_d = 3.4;
pcb_hole_edge = 4;
case_x = 101;
case_y = 71;
corner_r = 9;
wall_t = 3;
floor_t = 3;
base_top_z = 39.6;
board_bottom_z = 9;
board_top_z = board_bottom_z + pcb_t;
roof_inside_z = board_top_z + 32;
roof_t = 3;
case_top_z = roof_inside_z + roof_t;

// PCB fasteners: M3 insert pockets, 6 mm clearance below the PCB, 32 mm above it.
pcb_holes = [
    [-pcb_x/2 + pcb_hole_edge, -pcb_y/2 + pcb_hole_edge],
    [ pcb_x/2 - pcb_hole_edge, -pcb_y/2 + pcb_hole_edge],
    [-pcb_x/2 + pcb_hole_edge,  pcb_y/2 - pcb_hole_edge],
    [ pcb_x/2 - pcb_hole_edge,  pcb_y/2 - pcb_hole_edge]
];
pcb_standoff_d = 8.2;
pcb_insert_d = 4.2; // verify against selected M3 heat-set insert datasheet
pcb_insert_depth = 4.4;

// Main USB and harness exits. Coordinates converted from component-side, top-left KiCad anchors.
usb_center_y = pcb_y/2 - 34.6; // component-side top-left anchor y=34.6 converted to centered +Y-up
usb_open_y = 18;
usb_open_z = 13;
usb_center_z = 15.8;
top_harness_x = [-29.0, -11.0, 6.0, 23.0]; // J1, J2, J3, J4, respectively
top_harness_w = [10.5, 12.5, 12.5, 12.5];
top_harness_center_z = 34.0;
mode_center_y = 16.8; // J5 right edge, from top-left anchor y=10.7
mode_open_y = 14;

// Rear belt channels: two independent 25 mm webbing loops, each using two slots.
belt_loop_centers_x = [-25, 25];
belt_loop_slot_pair_gap_y = 31;
belt_slot_length_y = 28.5;
belt_slot_width_x = 4.5;

// Lid and grille hardware. Covers close using four external M3 screws.
lid_screw_xy = [[-45.4,-29.1],[-45.4,29.1],[45.4,-29.1],[45.4,29.1]];
lid_boss_d = 7.1;
lid_boss_top_z = 41.6;
lid_insert_d = 4.5; // verify chosen M3 insert OD
lid_insert_depth = 6.4;
lid_screw_clearance_d = 3.3;
lid_head_recess_d = 6.1;
lid_head_recess_h = 1.6;
grill_x = 73;
grill_y = 34;
grill_r = 5;
grill_t = 1.4;
grill_recess = 1.6;
grill_screw_xy = [[-32,-12],[-32,12],[32,-12],[32,12]];
grill_vent_y = [-12,-8,-4,0,4,8,12];

function centered_y_from_top(y) = pcb_y/2 - y;

module rr2d(w, d, r) {
    offset(r=r) square([w - 2*r, d - 2*r], center=true);
}

module rr_prism(w, d, h, r) {
    linear_extrude(height=h) rr2d(w, d, r);
}

module chamfer_rr_prism(w, d, h, r, bevel=0.7) {
    // Hull between the end profiles gives a small printable bevel on all exposed rim edges.
    hull() {
        translate([0,0,0]) linear_extrude(height=0.02) rr2d(w-2*bevel, d-2*bevel, max(1,r-bevel));
        translate([0,0,bevel]) linear_extrude(height=0.02) rr2d(w, d, r);
        translate([0,0,h-bevel]) linear_extrude(height=0.02) rr2d(w, d, r);
        translate([0,0,h]) linear_extrude(height=0.02) rr2d(w-2*bevel, d-2*bevel, max(1,r-bevel));
    }
}

module rounded_slot_2d(w, h, r=1.2) {
    offset(r=r) square([w-2*r, h-2*r], center=true);
}

module y_wall_slot(x, y, z, w, h, depth=7) {
    translate([x,y,z]) rotate([90,0,0])
        linear_extrude(height=depth, center=true) rounded_slot_2d(w,h,1.3);
}

module x_wall_slot(x, y, z, w, h, depth=7) {
    // Local 2D x maps to world Y, local 2D y to world Z, extrusion to world X.
    translate([x,y,z]) rotate([90,0,90])
        linear_extrude(height=depth, center=true) rounded_slot_2d(w,h,1.3);
}

module roof_slot(x, y, z, w, h, depth=5) {
    // A 1.0 mm corner radius stays valid on the narrow 2.4 mm decorative vent slots.
    translate([x,y,z]) linear_extrude(height=depth, center=true) rounded_slot_2d(w,h,1.0);
}

module harness_notches() {
    // Expose the tray from above. The cover roof closes the same relief at assembly.
    for (i=[0:3]) y_wall_slot(top_harness_x[i],case_y/2,top_harness_center_z+4.75,top_harness_w[i],20,16);
    x_wall_slot(case_x/2,mode_center_y,top_harness_center_z+4.75,mode_open_y,20,16);
}

module tray_shell() {
    difference() {
        chamfer_rr_prism(case_x,case_y,base_top_z,corner_r,0.7);
        translate([0,0,floor_t])
            rr_prism(case_x-2*wall_t,case_y-2*wall_t,base_top_z-floor_t+0.4,corner_r-wall_t);
    }
}

module base() {
    difference() {
        union() {
            tray_shell();
            for (p=pcb_holes) translate([p[0],p[1],floor_t-0.3])
                cylinder(d=pcb_standoff_d, h=board_bottom_z-floor_t+0.3);
            for (p=lid_screw_xy) translate([p[0],p[1],floor_t-0.3])
                cylinder(d=lid_boss_d, h=lid_boss_top_z-floor_t+0.3);
        }
        // PCB fastener pockets for M3 heat-set inserts, open from the board side.
        for (p=pcb_holes) translate([p[0],p[1],board_bottom_z-pcb_insert_depth])
            cylinder(d=pcb_insert_d,h=pcb_insert_depth+0.3);
        // Lid insert holes extend into bosses from their top surface.
        for (p=lid_screw_xy) translate([p[0],p[1],lid_boss_top_z-lid_insert_depth])
            cylinder(d=lid_insert_d,h=lid_insert_depth+0.3);
        // USB opening on left wall, aligned to Pico USB shell and cable.
        x_wall_slot(-case_x/2,usb_center_y,usb_center_z,usb_open_y,usb_open_z,8);
        harness_notches();
        // Two webbing loops. Each 25 mm strap uses a top/bottom pair of rounded rear slots.
        for (cx=belt_loop_centers_x, dy=[-belt_loop_slot_pair_gap_y/2,belt_loop_slot_pair_gap_y/2])
            translate([cx,dy,-0.1]) linear_extrude(height=floor_t+0.2)
                rounded_slot_2d(belt_slot_width_x,belt_slot_length_y,1.8);
    }
}

module cover() {
    // Removable roof cap; internal lip extends into the tray. Four M3 screws are accessible from outward side.
    difference() {
        union() {
            translate([0,0,roof_inside_z]) chamfer_rr_prism(case_x,case_y,roof_t,corner_r,0.65);
            // Recessed grill landing with four screw pilots underneath.
            for (p=grill_screw_xy) translate([p[0],p[1],roof_inside_z-4.8]) cylinder(d=6.8,h=4.8);
            // Inset perimeter lip enters the tray cavity with 0.5 mm clearance and relief notches at screw posts.
            translate([0,0,roof_inside_z-5.0]) difference() {
                rr_prism(case_x-7,case_y-7,5.0,corner_r-3.5);
                translate([0,0,-0.1]) rr_prism(case_x-9,case_y-9,5.2,corner_r-4.5);
            }
        }
        // Shallow top panel pocket; plate seats flush with the red cover.
        translate([0,0,case_top_z-grill_recess]) rr_prism(grill_x+3,grill_y+3,grill_recess+0.3,grill_r+1.5);
        // Seven vent windows pass through the red roof and line up under the separate grille.
        for (vy=grill_vent_y) roof_slot(0,vy,roof_inside_z+roof_t/2,26,3.2,roof_t+0.3);
        // Clear the four lifted base screw bosses from the thin perimeter lip below the roof.
        for (p=lid_screw_xy) translate([p[0],p[1],roof_inside_z-5.1])
            cylinder(d=lid_boss_d+0.8,h=lid_boss_top_z-roof_inside_z+5.4);
        // Leave the roof over the harnesses while removing the lip across all exits.
        intersection() {
            harness_notches();
            translate([-case_x/2-1,-case_y/2-1,26])
                cube([case_x+2,case_y+2,roof_inside_z-26]);
        }
        // Four M2 grille screws thread into printed pilot bosses below the panel pocket.
        for (p=grill_screw_xy) {
            translate([p[0],p[1],roof_inside_z-5.1])
                cylinder(d=1.7,h=roof_t-grill_recess+5.25);
            translate([p[0],p[1],case_top_z-grill_recess-0.1]) cylinder(d=2.2,h=grill_recess+0.3);
        }
        // M3 cover screws and shallow head recesses at the four case corners.
        for (p=lid_screw_xy) {
            translate([p[0],p[1],roof_inside_z-5.1]) cylinder(d=lid_screw_clearance_d,h=roof_t+5.3);
            translate([p[0],p[1],case_top_z-lid_head_recess_h]) cylinder(d=lid_head_recess_d,h=lid_head_recess_h+0.3);
        }
    }
}

module grill() {
    difference() {
        chamfer_rr_prism(grill_x,grill_y,grill_t,grill_r,0.35);
        for (vy=grill_vent_y) roof_slot(0,vy,grill_t/2,26,2.4,grill_t+0.4);
        for (p=grill_screw_xy) {
            translate([p[0],p[1],-0.1]) cylinder(d=2.3,h=grill_t+0.2);
            translate([p[0],p[1],grill_t-0.85]) cylinder(d1=2.3,d2=4.2,h=0.95);
        }
    }
}

module pcb_reference() {
    // Visualization only. PCB STL is not exported from this enclosure source.
    color([0.08,0.35,0.20,0.65]) translate([0,0,board_bottom_z+pcb_t/2]) cube([pcb_x,pcb_y,pcb_t],center=true);
    for (p=pcb_holes) color([0.05,0.05,0.05]) translate([p[0],p[1],board_bottom_z+pcb_t]) cylinder(d=pcb_hole_d,h=0.1);
}

if (part == "base") {
    base();
} else if (part == "cover") {
    cover();
} else if (part == "grill") {
    grill();
} else {
    if (preview_colors) {
        color([0.19,0.21,0.24]) base();
        color([0.72,0.06,0.08]) cover();
        color([0.77,0.79,0.81]) translate([0,0,case_top_z-grill_recess]) grill();
        pcb_reference();
    } else {
        base();
        cover();
        translate([0,0,case_top_z-grill_recess]) grill();
    }
}
