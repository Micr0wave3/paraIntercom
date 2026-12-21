// Flush corner knob (black): disc KNOB_D x KNOB_T with a 48-ridge knurled
// rim, top flush with the nameplate band (Z = KNOB_TOP_Z), a hub behind it and a blind D hole
// for the EC11 shaft; indicator groove on the front pointing up.
include <params.scad>
include <shapes.scad>

module knurl_2d() {
    n = 96;                                   // 48 ridges = 48 peaks + 48 valleys
    polygon([for (i = [0 : n - 1])
        let(a = i * 360 / n, r = (i % 2 == 0) ? KNOB_D / 2 : KNOB_D / 2 - 0.6)
            [r * cos(a), r * sin(a)]]);
}

module knob() {
    translate([KNOB_C[0], KNOB_C[1], KNOB_TOP_Z]) difference() {
        union() {
            linear_extrude(KNOB_T) knurl_2d();
            translate([0, 0, KNOB_T - 0.01]) cylinder(d = KNOB_HUB_D, h = KNOB_HUB_Z - KNOB_T + 0.01);
        }
        translate([0, 0, KNOB_SKIN]) linear_extrude(KNOB_HUB_Z)
            d_shape(ENC_SHAFT_D + FIT, ENC_FLAT + FIT);
        translate([-0.5, -(KNOB_D / 2 - 3), -1]) cube([1, KNOB_D / 2 - 3 - 4, 1.6]);
    }
}

knob();
