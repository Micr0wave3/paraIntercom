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
CASE_D = 40;           // overall depth (front face to back of the back cover)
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
KNOB_T = 5;            // disc thickness, top flush with the face at Z = 0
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
OLED_AA_OFF = [0, -2.5];       // active-area centre minus module centre, as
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

// ---- printing ----------------------------------------------------------------
FIT = 0.3;             // clearance added to every mating fit
$fn = 64;
