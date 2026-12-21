// Nameplate band (light grey): fills the shell's recess across the top,
// y 0-39, Z 0-BAND_T. The OLED surround opening shows the black shell face
// 1.5 mm below it; "paraIntercom" is engraved on the front (bed side).
include <params.scad>
include <shapes.scad>

module nameplate(detail = true) {
    difference() {
        linear_extrude(BAND_T) intersection() {
            outline_2d();
            translate([-1, -1]) square([CASE_W + 2, BAND_H - FIT / 2 + 1]);
        }
        translate([OLED_C[0], OLED_C[1], -1]) linear_extrude(BAND_T + 2)
            rounded_square(OLED_SURROUND, 1.25);
        translate([MIC_C[0], MIC_C[1], -1]) cylinder(d = MIC_HOLE_D, h = BAND_T + 2, $fn = 24);
        translate([KNOB_C[0], KNOB_C[1], -1])
            cylinder(d = KNOB_D + 2 * KNOB_GAP, h = BAND_T + 2, $fn = 128);
        if (detail)
            translate([NAME_C[0], NAME_C[1], -1]) linear_extrude(1 + NAME_DEPTH)
                mirror([0, 1, 0])      // reads correctly seen from the front
                    text("paraIntercom", size = NAME_SIZE, halign = "center", valign = "center",
                         font = "Liberation Sans:style=Bold", spacing = 1.1);
    }
}

nameplate();
