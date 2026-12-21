// Front shell (black): face, walls, left-edge ribs and every internal mount.
// Prints face-down (Z = 0 on the bed) without supports: the whole front is one
// flat plane, and the nameplate band is glued on top of it. Fasteners: M3 x 4 x 4.2 heat-set
// inserts in the PCB bosses (M3 x 6 screws) and in the back-cover bosses
// (M3 x 8 screws); M2 x 4 self-tappers for the OLED, mic and speaker clamp.
include <board.scad>        // params.scad + PCB geometry (PCB_HOLES)
include <shapes.scad>

POCKET_D = KNOB_D + 2 * KNOB_GAP;             // knob pocket
ENC_FLOOR_Z = KNOB_TOP_Z + KNOB_SKIN + ENC_SHAFT - ENC_FLOOR_T;   // front of the encoder floor
FUNNEL_H = ENC_FLOOR_Z - (KNOB_TOP_Z + KNOB_T + KNOB_GAP);  // 45-degree funnel down to the floor
NUT_AC = ENC_NUT_AF / cos(30);
MIC_TOP = FACE + MIC_GASKET + MIC_BOARD_T;    // back of the mic board
KEY_CHAMFER = 1.4;                            // 45-degree lead-in under the plate

assert(PCB_Z - PLATE_Z == 5, "MX plate top must sit 5 mm above the PCB");
assert(POCKET_D - 2 * FUNNEL_H >= NUT_AC + 1, "encoder nut does not fit the funnel");
assert(KNOB_HUB_Z < ENC_FLOOR_Z - KNOB_TOP_Z + ENC_FLOOR_T - ENC_BUSH_L - 0.5, "knob hub hits the bushing");
assert(KNOB_TOP_Z == -BAND_T, "knob top must be flush with the band");
assert(CLAMP_OD / 2 <= 20.75, "clamp ring reaches the tall connectors");

module face_and_walls() {
    linear_extrude(FACE) outline_2d();
    linear_extrude(SHELL_D) {
        difference() { outline_2d(); inner_2d(); }
        ribs_2d();
    }
}

module pcb_bosses() {
    for (h = PCB_HOLES) translate([h[0], h[1], FACE - 0.01])
        cylinder(d = BOSS_D, h = PCB_Z - FACE + 0.01, $fn = 40);
}

// Back-cover insert boss on the nearest wall, with a 45-degree gusset under
// it so it prints without support.
module cover_boss(c) {
    d = [c[0] - WALL, CASE_W - WALL - c[0], c[1] - WALL, CASE_H - WALL - c[1]];
    m = min(d);
    n = d[0] == m ? [-1, 0] : d[1] == m ? [1, 0] : d[2] == m ? [0, -1] : [0, 1];
    z0 = SHELL_D - COVER_BOSS_L;
    hull() {
        translate([c[0], c[1], z0]) cylinder(d = COVER_BOSS_D, h = COVER_BOSS_L, $fn = 40);
        translate([c[0] + n[0] * (m + WALL / 2), c[1] + n[1] * (m + WALL / 2), z0 - m - COVER_BOSS_D / 2])
            rotate(atan2(n[1], n[0])) cube([WALL, COVER_BOSS_D, 0.02], center = true);
    }
}

module encoder_mount() {
    intersection() {
        translate([KNOB_C[0], KNOB_C[1], 0])
            cylinder(d = POCKET_D + 4, h = ENC_FLOOR_Z + ENC_FLOOR_T, $fn = 96);
        linear_extrude(SHELL_D) outline_2d();
    }
}

module knob_pocket() {
    translate([KNOB_C[0], KNOB_C[1], KNOB_TOP_Z]) {
        translate([0, 0, -1]) cylinder(d = POCKET_D, h = 1 + KNOB_T + KNOB_GAP, $fn = 128);
        translate([0, 0, KNOB_T + KNOB_GAP - 0.01])
            cylinder(d1 = POCKET_D, d2 = POCKET_D - 2 * FUNNEL_H, h = FUNNEL_H + 0.01, $fn = 96);
        translate([0, 0, ENC_FLOOR_Z - KNOB_TOP_Z - 1]) cylinder(d = ENC_BUSHING + FIT, h = ENC_FLOOR_T + 2, $fn = 32);
    }
}

module oled_holes_at() {
    for (sx = [-1, 1], sy = [-1, 1])
        translate([OLED_C[0] + sx * OLED_HOLES[0] / 2, OLED_C[1] + sy * OLED_HOLES[1] / 2]) children();
}

module oled_bosses() {
    oled_holes_at() translate([0, 0, FACE - 0.01])
        cylinder(d = 3.6, h = OLED_GLASS_T + 0.01, $fn = 24);
}

module oled_cuts() {
    translate([OLED_C[0] + OLED_AA_OFF[0], OLED_C[1] + OLED_AA_OFF[1], -1])
        linear_extrude(FACE + 2) square(OLED_AA, center = true);
    oled_holes_at() translate([0, 0, 0.5]) cylinder(d = PILOT_D, h = 10, $fn = 12);
}

module mic_mount() {
    translate([MIC_C[0], MIC_C[1], FACE - 0.01]) {
        cylinder(d = MIC_MOD_D + 2 * FIT + 2.4, h = MIC_TOP - FACE + 0.01, $fn = 64);
        for (sx = [-1, 1]) translate([sx * MIC_SCREW_R, 0, 0])
            cylinder(d = 4.5, h = MIC_TOP - FACE + 0.01, $fn = 24);
    }
}

module mic_cuts() {
    translate([MIC_C[0], MIC_C[1], 0]) {
        translate([0, 0, -1]) cylinder(d = MIC_HOLE_D, h = 10, $fn = 16);
        translate([0, 0, FACE]) cylinder(d = MIC_MOD_D + 2 * FIT, h = 10, $fn = 64);
        for (sx = [-1, 1]) translate([sx * MIC_SCREW_R, 0, 0.5])
            cylinder(d = PILOT_D, h = 10, $fn = 12);
    }
}

module clamp_at() {
    for (a = CLAMP_ANGLES) translate([EYE_C[0] + CLAMP_R * cos(a), EYE_C[1] + CLAMP_R * sin(a)]) children();
}

module key_chimney() {
    s = KEYCAP_OPEN + 2 * KEY_WALL;
    translate([KEY_C[0] - s / 2, KEY_C[1] - s / 2, 0]) cube([s, s, PLATE_Z + PLATE_T]);
}

module key_cuts() {
    translate([KEY_C[0], KEY_C[1], 0]) {
        translate([0, 0, -1]) linear_extrude(1 + PLATE_Z - KEY_CHAMFER) rounded_square([KEYCAP_OPEN, KEYCAP_OPEN], 1.5);
        hull() {
            translate([0, 0, PLATE_Z - KEY_CHAMFER - 0.01]) linear_extrude(0.01)
                rounded_square([KEYCAP_OPEN, KEYCAP_OPEN], 1.5);
            translate([0, 0, PLATE_Z]) linear_extrude(0.01)
                rounded_square([KEYCAP_OPEN - 2 * KEY_CHAMFER, KEYCAP_OPEN - 2 * KEY_CHAMFER], 0.5);
        }
        translate([0, 0, PLATE_Z - 1]) linear_extrude(PLATE_T + 2) square(MX_CUT + 0.1, center = true);
    }
}

module grille_cuts() {
    translate([EYE_C[0], EYE_C[1], 0]) {
        // Rings over the speaker go through; a ring outside the speaker frame
        // is a blind groove, so the speaker's back wave cannot leak to the
        // front around it (an acoustic short circuit).
        for (i = [0 : len(GRILLE_RINGS) - 1]) let(r = GRILLE_RINGS[i],
                through = r + GRILLE_SLOT_W / 2 <= SPK_D / 2)
            translate([0, 0, -1]) linear_extrude(through ? FACE + 1.01 : 1 + FACE - 0.8)
                slot_ring(r, GRILLE_SLOT_W, round(2 * PI * r / (GRILLE_SLOT_L[i] + GRILLE_BRIDGE)), GRILLE_BRIDGE);
        translate([0, 0, -1]) cylinder(d = LENS_D + FIT, h = 1 + LENS_T, $fn = 64);
        translate([0, 0, -1]) linear_extrude(1 + BEZEL_RECESS) difference() {
            circle(d = BEZEL_D + FIT, $fn = 160); circle(d = GRILLE_D - FIT, $fn = 160);
        }
    }
}

// USB-C opening in the bottom wall: a snug hole for the receptacle (glued in;
// the back cover's backstop takes the plug-in force) and a counterbore from
// outside so plug overmoulds seat fully.
module usb_cuts() {
    translate([USB_X, CASE_H - WALL - 1, USB_Z]) rotate([-90, 0, 0])
        linear_extrude(WALL + 2) rounded_square(USB_HOLE, USB_HOLE[1] / 2 - 0.01);   // stadium
    translate([USB_X, CASE_H - USB_PLUG_POCKET[2], USB_Z]) rotate([-90, 0, 0])
        linear_extrude(USB_PLUG_POCKET[2] + 1) rounded_square([USB_PLUG_POCKET[0], USB_PLUG_POCKET[1]], 2.5);
}

// The solid the shell is trimmed to: a FRONT_CHAMFER x 45-degree bevel round
// the front edge (outline_2d is convex, so a hull makes it); the ribs whole.
module front_chamfer_body() {
    hull() {
        translate([0, 0, -0.01]) linear_extrude(0.01) offset(delta = -FRONT_CHAMFER) outline_2d();
        translate([0, 0, FRONT_CHAMFER]) linear_extrude(SHELL_D) outline_2d();
    }
    translate([0, 0, -1]) linear_extrude(SHELL_D + 2) ribs_2d();
}

module band_pin_holes() {
    for (p = BAND_PINS) translate([p[0], p[1], -1])
        cylinder(d = BAND_PIN_D + FIT, h = 1 + BAND_PIN_L + 0.3, $fn = 24);
}

module rib_grooves() {
    for (y = [RIB_Y[0] : RIB_PITCH : RIB_Y[1] - RIB_W]) translate([3, y, -1]) cube([5.5, RIB_W, 1.6]);
}

// detail = false leaves out the purely subtractive cosmetic/acoustic cuts in
// the face (grille slots, lens and bezel recesses, rib grooves) for fast
// clearance checks: removing material cannot hide a collision.
module front_shell(detail = true) {
    difference() {
        intersection() { union() {
            face_and_walls();
            pcb_bosses();
            for (c = COVER_BOSSES) cover_boss(c);
            encoder_mount();
            oled_bosses();
            mic_mount();
            clamp_at() translate([0, 0, FACE - 0.01]) cylinder(d = 5.5, h = SPK_FLANGE - 0.3 + 0.01, $fn = 32);
            key_chimney();
        } front_chamfer_body(); }
        band_pin_holes();
        knob_pocket();
        key_cuts();
        oled_cuts();
        mic_cuts();
        for (h = PCB_HOLES) translate([h[0], h[1], PCB_Z - INSERT_DEPTH])
            cylinder(d = INSERT_D, h = INSERT_DEPTH + 1, $fn = 24);
        for (c = COVER_BOSSES) translate([c[0], c[1], SHELL_D - INSERT_DEPTH])
            cylinder(d = INSERT_D, h = INSERT_DEPTH + 1, $fn = 24);
        clamp_at() translate([0, 0, 1.0]) cylinder(d = PILOT_D, h = 10, $fn = 12);
        usb_cuts();
        if (detail) { grille_cuts(); rib_grooves(); }
    }
}

front_shell();
