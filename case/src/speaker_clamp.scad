// Speaker clamp ring (black): presses the 40 mm speaker's flange against the
// inside of the face behind the grille; three M2 self-tappers into bosses on
// the face. Kept inside r 20.75 except at the screw lobes, clear of the
// 4.8 mm-tall connectors J2, J4 and J5 on the PCB below it.
include <params.scad>

module speaker_clamp() {
    translate([EYE_C[0], EYE_C[1], FACE + SPK_FLANGE]) linear_extrude(CLAMP_T) difference() {
        union() {
            circle(d = CLAMP_OD, $fn = 128);
            for (a = CLAMP_ANGLES) hull() {
                rotate(a) translate([CLAMP_R, 0]) circle(d = 5.5, $fn = 32);
                rotate(a) translate([CLAMP_OD / 2 - 2, 0]) circle(d = 7, $fn = 32);
            }
        }
        circle(d = CLAMP_ID, $fn = 128);
        for (a = CLAMP_ANGLES) rotate(a) translate([CLAMP_R, 0]) circle(d = M2_CLEAR_D, $fn = 16);
    }
}

// Conservative speaker model for the PCB clearance check: the full frame
// diameter for the full maximum depth (real baskets narrow behind the flange,
// which is where the clamp ring sits).
module speaker_model() {
    translate([EYE_C[0], EYE_C[1], FACE]) cylinder(d = SPK_D, h = SPK_DEPTH, $fn = 96);
}

speaker_clamp();
