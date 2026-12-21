// Shared 2D shapes (case frame: X right, Y down).

// Front outline: 100 x 165 with the bottom-right chamfer (x + y = 250)
module outline_2d() {
    polygon([[0, 0], [CASE_W, 0], [CASE_W, CASE_H - CHAMFER],
             [CASE_W - CHAMFER, CASE_H], [0, CASE_H]]);
}

// The outline's inner surface (walls removed)
module inner_2d() { offset(delta = -WALL) outline_2d(); }

module rounded_square(size, r) {
    offset(r = r) square([size[0] - 2 * r, size[1] - 2 * r], center = true);
}

// D-shaped shaft section: diameter d, flat at distance `flat` across
module d_shape(d, flat) {
    intersection() {
        circle(d = d, $fn = 48);
        translate([-d / 2, -d / 2]) square([d, flat]);
    }
}

// Ring of n slots of width w on radius r, separated by bridges of width b
module slot_ring(r, w, n, b) {
    difference() {
        difference() { circle(r = r + w / 2, $fn = 160); circle(r = r - w / 2, $fn = 160); }
        for (i = [0 : n - 1]) rotate(i * 360 / n + 90)
            translate([r - w, -b / 2]) square([2 * w, b]);
    }
}

// Left-edge ribs, RIB_H proud of the outline
module ribs_2d() {
    for (y = [RIB_Y[0] : RIB_PITCH : RIB_Y[1] - RIB_W])
        translate([-RIB_H, y]) square([RIB_H + 0.01, RIB_W]);
}
