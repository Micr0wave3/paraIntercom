// paraIntercom case assembly and clearance checks.
//
//   openscad -o out.png assembly.scad                      whole assembly
//   openscad -D EXPLODE=30 -o out.png assembly.scad         exploded
//   openscad -D 'PART="knob"' -o knob.stl assembly.scad      one part, in place
//   openscad -D 'CHECK="pcb_vs_shell"' -o x.stl assembly.scad
// A CHECK renders the intersection of two parts: zero volume = no collision.
include <board.scad>
include <shapes.scad>
use <front_shell.scad>
use <nameplate.scad>
use <bezel.scad>
use <lens.scad>
use <knob.scad>
use <speaker_clamp.scad>
use <back_cover.scad>

PART = "";
CHECK = "";
DETAIL = true;
EXPLODE = 0;
PCB_SHIFT = 0;     // test hook: moves only the PCB (Z), to prove a check can fail
STL_DIR = "";      // renders: import CGAL-rendered parts (exact colours in previews)

BLACK = "#1a1a1a";
GREY = "#b9bcc0";
SILVER = "#c8cacc";

// MX switch housing below the plate top: 14 x 14 from the plate to the PCB
module mx_body() {
    translate([KEY_C[0] - 7, KEY_C[1] - 7, PLATE_Z]) cube([14, 14, PCB_Z - PLATE_Z]);
}

// Display-only models for renders (not printed, not used by the checks)
module keycap_model() {
    translate([KEY_C[0], KEY_C[1], 0]) hull() {
        translate([0, 0, -1.0]) linear_extrude(0.01) offset(r = 1) square(16, center = true);
        translate([0, 0, -8.5]) linear_extrude(0.01) offset(r = 1.5) square(10, center = true);
    }
}

OLED_AC = [OLED_C[0] + OLED_AA_OFF[0], OLED_C[1] + OLED_AA_OFF[1]];
OLED_ROWS = [[-3.2, 12, "#e6e6e6"], [0, 17, "#8c8c8c"], [2.8, 8, "#8c8c8c"]];

module oled_glass_model() {
    translate([OLED_AC[0], OLED_AC[1], FACE + OLED_GLASS_T / 2])
        cube([OLED_AA[0] + 5, OLED_AA[1] + 8, OLED_GLASS_T], center = true);
}

module oled_row_model(row) {     // a line of lit pixels, just in front of the glass
    translate([OLED_AC[0] - OLED_AA[0] / 2 + 1.5, OLED_AC[1] + row[0] - 0.9, FACE - 0.15])
        cube([row[1], 1.8, 0.1]);
}

module oled_model() {
    color("#05080a") oled_glass_model();
    for (row = OLED_ROWS) color(row[2]) oled_row_model(row);
}

// USB-C breakout, upright: board under the receptacle, receptacle mouth at
// the bottom wall's inner surface
module usb_receptacle() {      // stadium-shaped shell, reaching into the wall hole
    translate([USB_X, CASE_H - WALL - USB_RECEPT[1], USB_Z]) rotate([-90, 0, 0])
        linear_extrude(USB_RECEPT[1] + WALL - 0.3)
            rounded_square([USB_RECEPT[0], USB_RECEPT[2]], USB_RECEPT[2] / 2 - 0.01);
}

module usb_breakout_model() {
    usb_receptacle();
    translate([USB_X - USB_MOD[0] / 2, CASE_H - WALL - USB_MOD[1], USB_Z - USB_RECEPT[2] / 2 - 1.6])
        cube([USB_MOD[0], USB_MOD[1] - 0.05, 1.6]);
}

// A frame 0.1 mm outside the receptacle hole's fit: must touch the wall
module usb_frame() {
    translate([USB_X, CASE_H - WALL + 0.1, USB_Z]) rotate([-90, 0, 0]) linear_extrude(0.3)
        difference() {
            square([USB_HOLE[0] + 2.2, USB_HOLE[1] + 2.2], center = true);
            square([USB_HOLE[0] + 0.2, USB_HOLE[1] + 0.2], center = true);
        }
}

module battery_model() {
    for (p = PCB_PARTS_B) if (p[0] == "BT1")
        translate([p[1], p[2], PCB_Z + PCB_T]) cube([p[3] - p[1], p[4] - p[2], p[5]]);
}

module part(name) {
    if (name == "front_shell") front_shell(detail = DETAIL);
    else if (name == "nameplate") nameplate(detail = DETAIL);
    else if (name == "bezel") bezel();
    else if (name == "lens") lens();
    else if (name == "knob") knob();
    else if (name == "speaker_clamp") speaker_clamp();
    else if (name == "back_cover") back_cover(detail = DETAIL);
    else if (name == "battery") battery_model();
    else if (name == "usb_breakout") usb_breakout_model();
    else if (name == "usb_receptacle") usb_receptacle();
    else if (name == "board_back") { pcb(); pcb_envelope_back(); }
    else if (name == "usb_frame") usb_frame();
    else if (name == "case") { front_shell(detail = DETAIL); back_cover(detail = DETAIL); }
    else if (name == "speaker") speaker_model();
    else if (name == "pcb") translate([0, 0, PCB_SHIFT]) pcb();
    else if (name == "pcb_front") pcb_envelope_front();
    else if (name == "pcb_back") pcb_envelope_back();
    else if (name == "mx_body") mx_body();
    else if (name == "shell_and_clamp") { front_shell(detail = DETAIL); speaker_clamp(); }
    else if (name == "band_and_shell") { front_shell(detail = DETAIL); nameplate(detail = DETAIL); }
    else if (name == "keycap") keycap_model();
    else if (name == "oled_glass") oled_glass_model();
    else if (name == "oled_text") oled_row_model(OLED_ROWS[0]);
    else if (name == "oled_text_dim") for (row = [OLED_ROWS[1], OLED_ROWS[2]]) oled_row_model(row);
    else if (name == "selftest_a") translate([0, 0, 0]) cube(10);
    else if (name == "selftest_b") translate([9, 0, 0]) cube(10);
    else assert(false, str("unknown part ", name));
}

module interference(a, b) { intersection() { part(a); part(b); } }

module printed(name) {
    if (STL_DIR != "") import(str(STL_DIR, "/", name, ".stl"));
    else part(name);
}

module assembly(explode = 0) {
    color(BLACK) printed("front_shell");
    color(GREY) translate([0, 0, -explode]) printed("nameplate");
    color(SILVER) translate([0, 0, -explode]) printed("bezel");
    color("#5a5a5a") translate([0, 0, -1.5 * explode]) printed("lens");
    color("#0b0b0b") translate([0, 0, -1.5 * explode]) printed("knob");
    color("#2b2b2b") translate([0, 0, 0.5 * explode]) printed("speaker_clamp");
    color("#1f6f43") translate([0, 0, explode]) pcb();
    color(BLACK) translate([0, 0, 2.5 * explode]) printed("back_cover");
    color("#2a4a7a") translate([0, 0, 1.5 * explode]) usb_breakout_model();
    color("#4a4f55") translate([0, 0, 1.5 * explode]) battery_model();
    color("#222222") translate([0, 0, 0.5 * explode]) speaker_model();
    color("#3a3a3a") translate([0, 0, -explode]) keycap_model();
    oled_model();
}

if (CHECK == "pcb_vs_shell") interference("pcb", "front_shell");
else if (CHECK == "pcb_front_parts_vs_shell") interference("pcb_front", "shell_and_clamp");
else if (CHECK == "pcb_back_parts_vs_shell") interference("pcb_back", "front_shell");
else if (CHECK == "speaker_vs_pcb") interference("speaker", "pcb");
else if (CHECK == "knob_vs_band") interference("knob", "band_and_shell");
else if (CHECK == "switch_vs_plate_ledge") interference("mx_body", "front_shell");
else if (CHECK == "band_vs_shell") interference("nameplate", "front_shell");
else if (CHECK == "battery_vs_back_cover") interference("battery", "back_cover");
else if (CHECK == "pcb_back_parts_vs_back_cover") interference("pcb_back", "back_cover");
else if (CHECK == "back_cover_vs_shell") interference("back_cover", "front_shell");
else if (CHECK == "usb_vs_case") interference("usb_breakout", "case");
else if (CHECK == "usb_vs_board") interference("usb_breakout", "board_back");
else if (CHECK == "usb_receptacle_vs_shell") interference("usb_receptacle", "front_shell");
else if (CHECK == "usb_frame_vs_shell") interference("usb_frame", "front_shell");
else if (CHECK == "selftest_overlap") interference("selftest_a", "selftest_b");
else if (CHECK != "") assert(false, str("unknown check ", CHECK));
else if (PART != "") part(PART);
else assembly(EXPLODE);
