// paraIntercom case parameters (all mm).
//
// Frame: X right, Y down, origin = top-left corner of the front face seen
// from the front; Z = depth from the front surface into the case. This frame
// is a rotation (not a mirror) of OpenSCAD's own, so parts are modelled in it
// directly; Z = 0 is the printer bed for the face-down front parts.
// PCB frame: case(x, y) = PCB(x + PCB_OFF[0], y + PCB_OFF[1]).

// ---- shell -----------------------------------------------------------------
CASE_W = 100;          // front outline width
CASE_H = 165;          // front outline height
CASE_D = 40;           // body depth (front face to back of the back cover); the
                       // nameplate band stands BAND_T proud of the face on top
CHAMFER = 15;          // bottom-right corner chamfer (line x + y = 250)
WALL = 2.5;            // side walls and back cover
FACE = 2.0;            // front face thickness
BAND_H = 39;           // nameplate band (separate light-grey part), y 0-39
BACK_Z = 37.5;         // inner surface of the back cover (CASE_D - WALL)
F_MAX_H = 7.0;         // tallest F-side part (gap PCB -> face inner surface)
B_MAX_H = 24;          // tallest allowed B-side part

// ---- PCB -------------------------------------------------------------------
PCB_OFF = [3, 62];     // PCB top-left in case coordinates
PCB_SIZE = [94, 100];
PCB_Z = 10;            // F.Cu surface depth
PCB_T = 1.6;
MH_D = 3.2;            // M3 mounting holes (positions in board.scad)

// ---- talk key (MX, 1u) -----------------------------------------------------
KEY_C = [52, 138];     // = PCB (49, 76)
KEYCAP_OPEN = 20;      // square keycap opening in the face
PLATE_Z = 5;           // top of the printed MX plate ledge (PCB_Z - 5)
PLATE_T = 1.5;
MX_CUT = 14;           // MX plate cut-out

// ---- eye (speaker grille) --------------------------------------------------
EYE_C = [52, 85];      // = PCB (49, 23), centre of the PCB speaker cut-out
BEZEL_D = 58;
GRILLE_D = 50;
LENS_D = 9;
SPK_D = 40;            // speaker frame
SPK_DEPTH = 22;        // speaker depth, maximum

// ---- knob (EC11 under a flush disc) ----------------------------------------
KNOB_C = [88, 12];
KNOB_D = 30;
KNOB_T = 5;            // disc thickness
KNOB_TOP_Z = -1.5;     // = -BAND_T: the knob top is flush with the band's front
KNOB_RIM = 3;          // rim exposed past the top and right edges

// ---- OLED, mic, USB ----------------------------------------------------------
OLED_C = [35, 19.5];   // module centre
OLED_SURROUND = [52, 24];  // black recessed surround around the window
MIC_C = [72.5, 31];
MIC_HOLE_D = 1.5;
USB_X = 45.5;          // bottom-wall opening centre (Task 4 ruling: breakout
                       // at PCB x 35-50, J1 fills PCB x 50-63)
USB_Z = 16;            // opening centre depth

// ---- bought modules: measure your module and adjust -------------------------
// The defaults are typical AliExpress parts; measure yours with calipers
// before printing and override these (or pass -D NAME=value to OpenSCAD).
OLED_MOD = [27.3, 27.8];       // 0.96" SSD1306 module board, W x H
OLED_AA = [21.74, 10.86];      // active area = window size
OLED_AA_OFF = [0, 2.5];        // active-area centre minus module centre, as
                               // mounted (pin header at the bottom, cable
                               // down to the PCB); measure your module
OLED_GLASS_T = 1.6;            // glass + panel thickness above the board
MIC_MOD_D = 14;                // round INMP441 board diameter
USB_MOD = [12.6, 16.0, 3.3];   // USB-C breakout: width across the opening,
                               // length inward, receptacle height
ENC_BODY = 12.4;               // EC11 body (square)
ENC_SHAFT = 15;                // shaft length above the bushing seat
ENC_BUSHING = 7;               // M7 x 0.75 bushing
SPK_FLANGE = 2.5;              // speaker frame flange thickness

// ---- construction (Task 8 design) ---------------------------------------------
SHELL_D = 32;          // front shell depth; the back cover closes Z 32-40
BAND_T = 1.5;          // nameplate band thickness: glued proud on the flat face
                       // (a recess would leave the shell's top floating when
                       // it prints face down)
BAND_PIN_D = 3;        // two locating pins on the band's back, into blind holes
BAND_PIN_L = 1;
BAND_PINS = [[5, 19.5], [66.5, 19.5]];
FRONT_CHAMFER = 0.6;   // 45-degree chamfer on the bed-side front edges (hides the
                       // first layer's squish)
RIB_W = 2;             // left-edge ribs: width, pitch, span, height proud
RIB_PITCH = 10;
RIB_Y = [49, 155];
RIB_H = 1;
GRILLE_RINGS = [8.75, 13.125, 17.5, 21.875];  // slot-ring radii (mockup)
GRILLE_SLOT_W = 2;
GRILLE_SLOT_L = [4.375, 5, 5.625, 6.25];       // slot arc length per ring
GRILLE_BRIDGE = 1.875;
BEZEL_T = 2;           // bezel ring: thickness, depth of its recess
BEZEL_RECESS = 1;
LENS_T = 1.2;          // lens disc, flush in a pocket in the grille hub
KNOB_GAP = 0.6;        // radial and axial clearance around the knob
KNOB_SKIN = 1.2;       // solid knob top in front of the shaft tip
KNOB_HUB_D = 11;       // hub behind the disc (more grip on the shaft)
KNOB_HUB_Z = 10;
NAME_C = [35, 35.3];   // "paraIntercom" engraving on the band
NAME_SIZE = 3.2;
NAME_DEPTH = 0.4;
KEY_WALL = 1.6;        // walls around the keycap opening down to the plate
BOSS_D = 7;            // PCB and back-cover boss diameters (M3 inserts)
COVER_BOSS_D = 7.5;
COVER_BOSS_L = 10;     // back-cover boss length from the rim (plus gusset)
INSERT_D = 4.0;        // hole for an M3 x 4 x 4.2 heat-set insert
INSERT_DEPTH = 6;
COVER_BOSSES = [[5.5, 45], [94.5, 45], [33, 159.5], [94.5, 140]];
PILOT_D = 1.6;         // M2 self-tapping screw pilot hole
M2_CLEAR_D = 2.4;
M2_HEAD_D = 4;
CLAMP_ID = 36;         // speaker clamp ring (overlaps the flange r 18-20)
CLAMP_OD = 41.5;       // stays inside r 20.75: J2/J4/J5 (4.8 tall) are near
CLAMP_T = 1.5;
CLAMP_R = 24;          // clamp screw radius around the eye centre
CLAMP_ANGLES = [90, 180, 270];   // away from J2 (225), J4 (323), J5 (24)
MIC_GASKET = 1.5;      // compressed gasket between face and mic board
MIC_BOARD_T = 1.0;
MIC_SCREW_R = 8.3;     // screw-head clamps either side of the mic board
OLED_HOLES = [23.3, 23.8];   // OLED module mounting-hole spacing
OLED_BOARD_T = 1.1;
ENC_SHAFT_D = 6;       // EC11 D shaft and its flat
ENC_FLAT = 4.5;
ENC_NUT_AF = 9.5;      // M7 nut across flats
ENC_BUSH_L = 5;        // threaded bushing length
ENC_FLOOR_T = 2;       // encoder mounting floor

// ---- back cover and USB (Task 9 design) ---------------------------------------
USB_RECEPT = [8.94, 7.35, 3.26];  // USB-C receptacle: width, length, height
USB_HOLE = [9.2, 3.5];            // snug hole for the receptacle (glue it in)
USB_PLUG_POCKET = [12.6, 7.0, 2.0];  // outside counterbore for plug overmoulds
KEYHOLES = [[50, 37.5], [50, 127.5]];  // screw rest points: 90 apart, centred
KEY_HEAD_D = 8;                   // keyhole: head hole, slot width and length
KEY_SLOT_W = 4;
KEY_SLOT_L = 10;
KEY_CAVITY = 3;                   // head room behind the slot
COVER_SCREW_D = 3.4;              // M3 clearance
COVER_CBORE_D = 6.5;              // counterbore for the M3 x 8 heads
COVER_UNDER_HEAD = 2;             // cover material under the screw head
VENTS = [8, 22, 80, 92];          // vent slots: x0, x1, y0, y1 (over the charger)
VENT_W = 1.6;
VENT_PITCH = 3;
BAT_MARK_C = [15.5, 125];         // arrow base; arrow and "+" point to the cell's + end (y 72)

// ---- printing ----------------------------------------------------------------
FIT = 0.3;             // clearance added to every mating fit
$fn = 64;
