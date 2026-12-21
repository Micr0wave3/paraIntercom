// Back cover (black): closes Z 32-40. Four M3 x 8 screws (counterbored) into
// the shell's insert bosses; two keyhole slots for wall screws (90 apart,
// one above the other, centred); vent slots over the charger area; "+" and
// an arrow engraved toward the 18650's + end; a backstop behind the USB-C
// breakout. Prints outer face down (build.py turns it over).
include <board.scad>
include <shapes.scad>

USB_BOARD_Y0 = CASE_H - WALL - USB_MOD[1];        // inner edge of the breakout board
USB_BOARD_TOP = USB_Z - USB_RECEPT[2] / 2;       // board top = receptacle bottom

module keyhole_channel(k, d) {
    hull() { translate(k) circle(d = d, $fn = 40); translate([k[0], k[1] + KEY_SLOT_L]) circle(d = d, $fn = 40); }
}

module keyhole_hood(k) {
    translate([0, 0, BACK_Z - KEY_CAVITY - 1.6]) linear_extrude(KEY_CAVITY + 1.61)
        offset(r = 1.6) keyhole_channel(k, KEY_HEAD_D + 0.4);
}

module keyhole_cuts(k) {
    translate([0, 0, BACK_Z - KEY_CAVITY]) linear_extrude(KEY_CAVITY + 0.01) keyhole_channel(k, KEY_HEAD_D + 0.4);
    translate([0, 0, BACK_Z - 1]) linear_extrude(CASE_D - BACK_Z + 2) {
        keyhole_channel(k, KEY_SLOT_W);
        translate([k[0], k[1] + KEY_SLOT_L]) circle(d = KEY_HEAD_D, $fn = 40);
    }
}

// Backstop behind the breakout's inner edge (takes the plug-in force)
module usb_backstop() {
    translate([USB_X - 5, USB_BOARD_Y0 - FIT - 3, USB_BOARD_TOP - 1.4])
        cube([10, 3, BACK_Z - (USB_BOARD_TOP - 1.4) + 0.01]);
}

module battery_mark() {
    translate([BAT_MARK_C[0], BAT_MARK_C[1], CASE_D - 0.6]) linear_extrude(1) rotate(180) {
        // seen from behind (rotated 180: up on the wall = -Y): an arrow
        // pointing up at a "+", toward the cell's + end
        translate([0, 17]) text("+", size = 7, halign = "center", valign = "center",
                                font = "Liberation Sans:style=Bold");
        polygon([[-1, 0], [1, 0], [1, 8], [3.5, 8], [0, 12.5], [-3.5, 8], [-1, 8]]);
    }
}

module back_cover(detail = true) {
    difference() {
        union() {
            translate([0, 0, SHELL_D]) linear_extrude(CASE_D - SHELL_D) {
                difference() { outline_2d(); inner_2d(); }
                ribs_2d();
            }
            translate([0, 0, BACK_Z]) linear_extrude(CASE_D - BACK_Z) outline_2d();
            for (c = COVER_BOSSES) translate([c[0], c[1], SHELL_D])
                cylinder(d = COVER_BOSS_D, h = BACK_Z - SHELL_D + 0.01, $fn = 40);
            for (k = KEYHOLES) keyhole_hood(k);
            usb_backstop();
        }
        for (c = COVER_BOSSES) translate([c[0], c[1], 0]) {
            translate([0, 0, SHELL_D - 1]) cylinder(d = COVER_SCREW_D, h = CASE_D - SHELL_D + 2, $fn = 24);
            translate([0, 0, SHELL_D + COVER_UNDER_HEAD]) cylinder(d = COVER_CBORE_D, h = CASE_D, $fn = 32);
        }
        for (k = KEYHOLES) keyhole_cuts(k);
        for (y = [VENTS[2] : VENT_PITCH : VENTS[3]])
            translate([VENTS[0], y - VENT_W / 2, BACK_Z - 1]) cube([VENTS[1] - VENTS[0], VENT_W, CASE_D - BACK_Z + 2]);
        if (detail) battery_mark();
    }
}

back_cover();
