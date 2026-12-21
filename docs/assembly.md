# Building a unit

One unit is one PCB, five bought modules on cables (OLED, encoder, I2S mic,
USB-C breakout, speaker), an 18650 cell and the printed case. Parts:
[`hardware/bom/bom.md`](../hardware/bom/bom.md) (PCB parts, with LCSC numbers)
and [`hardware/bom/offboard.csv`](../hardware/bom/offboard.csv) (modules).
Case printing and parts: [`case/README.md`](../case/README.md).

> The hardware has not yet been built and tested. Build one unit first,
> run the bring-up checklist below, and only then order parts for the rest.

## Tools

- Temperature-controlled soldering iron with a fine chisel tip (and a
  wider tip for the battery holder and ground pad), flux, 0.5 mm solder,
  solder wick, tweezers, magnifier.
- Hot-air station: optional, helps with the TSSOP-8 (U4) and the ESP32
  module's ground pad.
- Multimeter, and a current-limited bench supply or a USB power meter.
- Crimp tool for JST PH / XH (or buy pre-crimped cables).
- For the case: soldering iron tip for heat-set inserts, M2 and M3 drivers.

## Before you start

- **Check U4's pinout** against its datasheet: it must match the FS8205A
  (drain 1, 8; S1 2, 3; G1 4; G2 5; S2 6, 7). Several "8205A" parts differ.
- Check each module against the pin order printed on its board (tables
  below). Many OLEDs swap VCC and GND; many USB-C breakouts lack D+/D-.

## Soldering order

Solder low parts before tall ones and test the power section before the
expensive module goes on.

1. **Power section:** U2 TP4056, U3 DW01A, U4 8205A, Q1 (P-FET, power path),
   D1 SS14, U5 3.3 V LDO and the resistors and capacitors around them
   (R1-R10, C1-C7). Then J1 (USB, XH 4-pin).
2. **Test the power section** with no cell fitted. Wire the USB-C breakout
   to J1 and plug in a USB charger (a USB power meter helps). Measure at the
   test pads against **TP5 (GND)**:

   | Pad | Net | Expected on USB, no cell |
   |-----|-----|--------------------------|
   | TP1 | VBUS | 5.0 V (4.75-5.25) |
   | TP3 | VSYS | ≈ 4.7 V (VBUS minus the Schottky drop) |
   | TP4 | 3V3 | 3.30 V ± 0.1 V |
   | TP2 | VBAT | ≈ 4.2 V, may wander (charger output, no cell) |

   Current from USB with no load should be a few mA. If 3V3 is wrong, stop
   and look for bridges around U5 before going on.
3. **ESP32-S3 module (U1):** tack two opposite corner pads, check alignment,
   solder all castellated pads, then solder the ground pad from the back
   through the via cluster under the module (wide tip, plenty of flux,
   heat until solder wicks through). Then C8-C11, R11, R12, the BOOT (SW2)
   and RESET (SW3) buttons and U6 (USB ESD).
4. **Flash a first build** over USB (see "Firmware" in the
   [README](../README.md#firmware)). If the port does not appear: hold BOOT,
   tap RESET, release BOOT, and flash again. The display is not fitted yet,
   so check the serial log for `paraIntercom firmware`.
5. **The rest:** U7 NS4168 amp and its parts, Q2 and Q3 (mic and OLED power
   gates) and their pull-ups, the encoder and key pull-ups and RC filters,
   J2-J5 (PH headers), and the battery holder BT1.
6. **Hot-swap socket SW1** last (it is on the back). Push any MX-style
   switch in after the board is in the case.

J6 (debug UART) is not fitted; it is only needed if native USB fails.

## Bring-up checklist

| Check | How | Expected |
|-------|-----|----------|
| Power on USB | test pads, no cell | as in the table above |
| Cell fitted, no USB | TP2, TP3 | VBAT = cell voltage; VSYS ≈ VBAT |
| Charging | plug USB with a part-charged cell | VBAT rising toward 4.2 V; the battery % on the display has a `+` |
| Charged | leave on USB | VBAT 4.15-4.2 V, the `+` goes away |
| 3V3 under Wi-Fi load | TP4 while the unit connects | stays above 3.2 V |
| Self-test | hold the talk key while powering on (reset or plug in) | `SELF-TEST` screen: knob count changes both ways, key shows DN/UP, the mic bar moves when you speak, the speaker chimes on each key press |
| Standby on battery | meter in series with the cell, screen off, idle | ≤ 5 mA average (target from the design) |
| Two units | set both up (see [setup](setup.md)) | each lists the other; holding the key on one plays on the other |

If the knob runs backwards set `ENC_REVERSE` to 1 in
`firmware/components/pi_board/src/input.c`; if the screen is upside down set
`ROTATE_180` to 0 in `display.c`. Then rebuild and flash.

## Wiring the modules

Every cable is plug-to-module: crimp the PCB end into the JST housing and
solder the module end, following the module's own pin labels. Keep cables
about 80-100 mm long.

**J1 - USB-C breakout (JST XH 4)**

| J1 pin | Net | Breakout pin |
|--------|-----|--------------|
| 1 | VBUS | VBUS / 5V |
| 2 | USB_DN | D- |
| 3 | USB_DP | D+ |
| 4 | GND | GND |

**J2 - OLED (JST PH 4)**

| J2 pin | Net | OLED pin |
|--------|-----|----------|
| 1 | GND | GND |
| 2 | OLED_VDD (switched 3.3 V) | VCC |
| 3 | I2C_SCL | SCL |
| 4 | I2C_SDA | SDA |

**J3 - EC11 encoder (JST PH 5)**

| J3 pin | Net | Encoder pin |
|--------|-----|-------------|
| 1 | ENC_A | A |
| 2 | GND | C (middle of the three) |
| 3 | ENC_B | B |
| 4 | ENC_SW | switch, one leg |
| 5 | GND | switch, other leg |

**J4 - I2S microphone (JST PH 6)**

| J4 pin | Net | Mic pin |
|--------|-----|---------|
| 1 | MIC_VDD (switched 3.3 V) | VDD |
| 2 | GND | GND |
| 3 | MIC_SCK | SCK |
| 4 | MIC_WS | WS |
| 5 | MIC_SD | SD |
| 6 | GND | L/R (left channel) |

**J5 - speaker (JST PH 2)**: pin 1 SPK+, pin 2 SPK-. The amp output is
bridged: never connect either speaker wire to GND.

**J6 - debug UART (not fitted)**: 1 3V3, 2 TX, 3 RX, 4 GND (3.3 V levels).

## 18650 safety

- Use a name-brand cell from a trustworthy seller (protected or unprotected:
  the board has its own protection). Never a cell with a torn wrap or dents.
- Check polarity before inserting: + toward the top, as engraved on the
  back cover. The protection IC does not protect against a reversed cell.
- Do not solder to a cell. Do not leave a unit charging on a flammable
  surface while you are testing a new build.
- Charging stops at 4.2 V; the firmware puts the unit to sleep at about
  3.45 V ("Charge me") and the protection IC cuts off at about 2.4 V.

## Into the case

Follow [`case/README.md`](../case/README.md#assembly): heat-set inserts,
speaker and clamp ring, OLED, mic with its foam gasket, encoder and knob,
USB-C breakout, PCB with cables, front pieces, cell and back cover, then the
wall screws (90 mm apart, one above the other).
