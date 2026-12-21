"""Where every part sits on the paraIntercom PCB (KiCad frame, mm, Y down).

PLACEMENT: ref -> (x, y, rotation in degrees, side). The side always equals
circuit.Part.side (single source of truth); gen_pcb.py checks that.
HEIGHT: ref -> body height above its board surface in mm (datasheet maxima,
rounded up); the case design relies on it (F side <= 7.0, B side <= 24.0).
KEEPOUTS: (side, x0, y0, x1, y1) rectangles where no part of that side may be.

Fixed by the mechanical contract (plan, Global Constraints): SW1, U1, BT1,
the mounting holes, the USB zone and the cable connectors J2/J3/J4 along the
top edge. Everything else is grouped by function:
  * power (charger, load sharing, LDO, protection, sense dividers, test pads)
    on the F side above the battery, x 2-24;
  * encoder and OLED support parts under their connectors (top left);
  * mic gate, amplifier, speaker connector and module support parts between
    the speaker cutout and the antenna (top right);
  * BOOT / RESET buttons and the debug header on the B side, bottom right,
    away from the battery; the USB connector J1 on the B side in the USB zone.
"""

BOARD_W, BOARD_H = 94.0, 100.0
CHAMFER = ((94.0, 86.5), (80.5, 100.0))          # bottom-right, along x + y = 180.5
SPEAKER_CUTOUT = (49.0, 23.0, 20.5)              # centre x, y, radius (diameter 41)
MOUNTING_HOLES = [(4.0, 4.0), (90.0, 4.0), (4.0, 96.0), (78.0, 96.0)]
USB_ZONE = (35.0, 86.0, 63.0, 100.0)             # B side: J1 + USB-C breakout only
# Copper-free area under and around the module antenna (both layers), matching
# the 15 mm clearance drawn in the ESP32-S3-WROOM-1 footprint courtyard.
ANTENNA_KEEPOUT = (87.75, 30.5, 95.0, 78.5)   # runs 1 mm past the edge

F, B = "F", "B"

PLACEMENT = {
    # ---------------------------------------------- contract positions
    "SW1": (49.0, 76.0, 0, F),         # MX switch on F, hot-swap socket pads on B.Cu
    "U1": (81.25, 54.5, -90, F),       # antenna end at x = 94, module x 68.5-94, y 45.5-63.5
    "BT1": (12.5, 50.0, 90, B),        # vertical, + terminal at the top (y 10.3)
    "J1": (53.1, 89.25, 90, B),        # USB XH-4 in the USB zone, opening toward +x
    "J3": (18.45, 5.25, 180, F),       # ENC  PH-5, opening up (cable to the knob)
    "J2": (30.45, 5.25, 180, F),       # OLED PH-4, opening up
    "J4": (82.45, 5.25, 180, F),       # MIC  PH-6, opening up
    # --------------------------------------------- encoder pull-ups / RC
    "R18": (5.5, 9.5, 0, F), "R19": (10.0, 9.5, 0, F), "R20": (14.5, 9.5, 0, F),
    "C16": (10.0, 12.5, 0, F), "C17": (14.5, 12.5, 0, F), "C18": (19.0, 12.5, 0, F),
    # ------------------------------------------------ OLED power gate, I2C
    "Q3": (26.5, 11.5, 0, F), "R15": (26.5, 15.5, 0, F), "C15": (21.0, 16.0, 0, F),
    "R16": (16.0, 16.0, 0, F), "R17": (11.0, 16.0, 0, F),
    # --------------------------------------------------------- charger
    "C1": (4.0, 21.5, 0, F), "R2": (4.0, 24.5, 0, F), "U2": (11.0, 23.0, 0, F),
    "C2": (16.5, 27.5, 0, F), "R3": (21.5, 27.5, 0, F), "R4": (21.5, 30.5, 0, F),
    # ------------------------------------------- load sharing, VBUS sense
    "Q1": (6.0, 31.0, 0, F), "R1": (6.0, 35.0, 0, F), "D1": (14.0, 33.5, 0, F),
    "R9": (21.5, 34.0, 0, F), "R10": (21.5, 37.0, 0, F),
    # ------------------------------------------------ LDO, battery sense
    "U5": (6.0, 40.5, 0, F), "C6": (12.5, 40.5, 0, F),
    "C4": (6.0, 45.0, 0, F), "C5": (11.0, 45.0, 0, F),
    "R7": (17.0, 41.0, 0, F), "R8": (17.0, 44.0, 0, F), "C10": (21.5, 44.0, 0, F),
    # ------------------------------------------------------- test pads
    "TP1": (5.0, 50.0, 0, F), "TP2": (9.5, 50.0, 0, F), "TP3": (14.0, 50.0, 0, F),
    "TP4": (18.5, 50.0, 0, F), "TP5": (23.0, 50.0, 0, F),
    # ----------------------------- protection, next to the - terminal
    "U3": (12.0, 75.5, 0, F), "R5": (19.0, 74.0, 0, F), "C3": (19.0, 77.0, 0, F),
    "R6": (19.0, 80.5, 0, F), "U4": (12.0, 82.0, 0, F),
    # ----------------------------------------------------- USB ESD
    "U6": (45.0, 91.0, 0, F),
    # ---------------------------------------------- talk key pull-up / RC
    "R21": (36.0, 70.0, 0, F), "C19": (36.0, 73.0, 0, F),
    # -------------------------------------------------------- mic gate
    "Q2": (74.0, 11.0, 0, F), "R14": (79.0, 10.0, 0, F), "C14": (84.0, 10.0, 0, F),
    # ------------------------------------------------- amplifier, speaker
    "R13": (76.0, 19.0, 0, F), "U7": (76.0, 25.0, 0, F),
    "C12": (83.5, 24.0, 0, F), "C13": (83.5, 27.0, 0, F),
    "J5": (75.0, 34.0, 270, F),        # opening toward the speaker cutout
    # --------------------------------------------- module support parts
    "C11": (80.5, 38.5, 0, F), "R11": (85.0, 38.5, 0, F),
    "C8": (80.5, 42.0, 0, F), "C9": (85.0, 42.0, 0, F),
    "R12": (65.5, 62.0, 0, F),
    # ------------------------------ B side, bottom right (from the back)
    "J6": (75.0, 67.5, 90, B),         # debug UART header (not fitted)
    "SW2": (70.0, 72.0, 0, B),         # BOOT
    "SW3": (81.5, 72.0, 0, B),         # RESET
}

_R, _C = 0.6, 1.45                      # 0805 resistor / MLCC (up to 22 uF) maxima
HEIGHT = {
    "U1": 3.15,                         # ESP32-S3-WROOM-1: 3.15 max
    "U2": 1.75, "U7": 1.75,             # ESOP-8
    "U3": 1.45, "U5": 1.45, "U6": 1.45,  # SOT-23-5/6
    "U4": 1.2,                          # TSSOP-8
    "Q1": 1.25, "Q2": 1.25, "Q3": 1.25,  # SOT-23
    "D1": 2.6,                          # SMA
    "J2": 4.8, "J3": 4.8, "J4": 4.8, "J5": 4.8,   # JST PH side entry
    "J1": 7.0,                          # JST XH side entry (B side)
    "J6": 8.5,                          # 2.54 mm header with pins (B side, not fitted)
    "SW1": 11.6,                        # MX switch above the PCB, without keycap
    "SW2": 9.5, "SW3": 9.5,             # 6 x 6 mm tact switch, tallest variant (B side)
    "BT1": 21.1,                        # Keystone 1042 with an 18650 cell (B side)
}
for _ref in PLACEMENT:
    if _ref.startswith("R"):
        HEIGHT.setdefault(_ref, _R)
    elif _ref.startswith("C"):
        HEIGHT.setdefault(_ref, _C)
    elif _ref.startswith("TP"):
        HEIGHT.setdefault(_ref, 0.1)

KEEPOUTS = [
    (B, *USB_ZONE),                     # USB-C breakout (and J1)
    (B, 63.0, 86.0, 74.5, 100.0),       # J1 plug and cable
    (F, *ANTENNA_KEEPOUT),
    (B, *ANTENNA_KEEPOUT),
]

# GND pads in crowded spots get a short locked stub to a via into the B-side
# ground plane: (ref, pad, via x, via y). The connector GND pins sit between
# the top edge, the mounting holes and the battery tab, where the pours alone
# leave them starved or isolated.
GND_VIAS = [
    ("J3", "2", 16.45, 2.4), ("J3", "5", 10.45, 2.4),
    ("J2", "1", 30.45, 2.4),
    ("J4", "2", 80.45, 2.4), ("J4", "6", 72.45, 2.4),
    ("U5", "2", 2.5, 40.5),
]
# Tracks and vias stay this far from the speaker cutout (copper-to-edge 0.5);
# the autorouter only honours the edge clearance on the outer outline.
CUTOUT_KEEPOUT_R = SPEAKER_CUTOUT[2] + 0.55
