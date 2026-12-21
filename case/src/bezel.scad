// Eye bezel (light grey): ring OD 58 / ID 50, sits BEZEL_RECESS deep in the
// face and stands BEZEL_T - BEZEL_RECESS proud of it, chamfered front edges.
include <params.scad>

module bezel() {
    z0 = -(BEZEL_T - BEZEL_RECESS);
    translate([EYE_C[0], EYE_C[1], z0]) rotate_extrude($fn = 160)
        polygon([[GRILLE_D / 2, 0.5], [GRILLE_D / 2 + 0.5, 0], [BEZEL_D / 2 - 0.8, 0],
                 [BEZEL_D / 2, 0.8], [BEZEL_D / 2, BEZEL_T], [GRILLE_D / 2, BEZEL_T]]);
}

bezel();
