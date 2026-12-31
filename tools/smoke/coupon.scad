// Synthetic toolchain check. All dimensions are in millimeters.
difference() {
    cube([60, 26, 6], center = true);
    for (hole = [[-18, 8], [0, 10], [18, 12]])
        translate([hole[0], 0, 0]) cylinder(d = hole[1], h = 8, center = true, $fn = 64);
}
