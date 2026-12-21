// Eye lens (mid grey): disc flush in the grille hub, with a small highlight
// dimple up and left of centre (as in the mockup).
include <params.scad>

module lens() {
    translate([EYE_C[0], EYE_C[1], 0]) difference() {
        cylinder(d = LENS_D, h = LENS_T, $fn = 64);
        translate([-1.25, -1.25, -1]) cylinder(d = 2.5, h = 1.3, $fn = 32);
    }
}

lens();
