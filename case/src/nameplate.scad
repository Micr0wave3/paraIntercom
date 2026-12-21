// Nameplate band (light grey): glued onto the flat face across the top,
// y 0-39, standing BAND_T proud of it (Z -BAND_T-0), its front edges
// chamfered; two pins on the back locate it in blind holes in the face. The
// OLED surround opening shows the black face 1.5 mm below it; "paraIntercom"
// is engraved on the front (bed side).
include <params.scad>
include <shapes.scad>

module band_2d() {
    intersection() { outline_2d(); translate([-1, -1]) square([CASE_W + 2, BAND_H + 1]); }
}

module nameplate(detail = true) {
    translate([0, 0, -BAND_T]) difference() {
        union() {
            hull() {                           // the band is convex: hull = chamfered slab
                linear_extrude(0.01) offset(delta = -FRONT_CHAMFER) band_2d();
                translate([0, 0, FRONT_CHAMFER]) linear_extrude(BAND_T - FRONT_CHAMFER) band_2d();
            }
            for (p = BAND_PINS) translate([p[0], p[1], BAND_T - 0.01])
                cylinder(d = BAND_PIN_D, h = BAND_PIN_L + 0.01, $fn = 24);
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
