# paraIntercom — design

Date: 2026-12-20
Status: approved by owner 2026-12-20
Repo: https://github.com/Micr0wave3/paraIntercom (exists, empty)

## 1. Intent

The owner lives in a house with many floors and can't hear people calling
from another floor. They want a set of wall-mounted push-to-talk intercom
units, one per floor or room, that let anyone call a specific floor (or the
whole house) and talk to them, walkie-talkie style.

Deliverables, all pushed to the GitHub repo:

1. Schematic (KiCad 10)
2. PCB layout (KiCad 10), plus fabrication outputs (Gerbers, drill files)
3. BOM
4. 3D-printable case in a cyberpunk "data slate" style, loosely inspired by
   HAL 9000, in neutral colours
5. Firmware (ESP-IDF), added by the owner during design: the board is useless
   without it

## 2. Decisions the owner made

| Topic | Decision |
|---|---|
| Unit count | 5–6 units (design and BOM for **6**) |
| Calling | Pick who to call: any single unit, or "Everyone" |
| Front panel | 0.96" OLED screen, rotary knob, mechanical talk key, speaker, mic |
| Target picker | Rotary knob: turn to scroll the list (exact push behaviour settled in 6.3/6.5) |
| Knob placement | In the top-right **corner** of the case, disc top **flush** with the front face, rim slightly exposed past the two case edges so it can be rolled with a thumb (see section 7) |
| Talk key | Mechanical keyboard switch (MX-style) |
| Network | Home Wi-Fi (reaches every floor): a single router with 2.4 GHz enabled; units join the main network (not a guest network) |
| Parts sourcing | LCSC + AliExpress. Owner has no parts yet |
| Power | One 18650 Li-ion cell + USB-C for a wall plug (any phone charger). Usage varies: some units mostly on battery, some mostly plugged in |
| Assembly | Owner hand-solders everything (no factory assembly) |
| Approach | B: proper custom board with hand-solderable chips (see section 4) |
| PCB | 2 layers, ≤ 100 × 100 mm |
| Case printing | Owner's FDM printer (single-colour assumed; colour via filament swap or separate parts) |
| Case style | "Data slate" direction, neutral colours (black, greys, brushed silver), styled to remotely evoke HAL 9000 (approved mockup, section 7) |
| Firmware | Included, in the same repo |

## 3. Goals, non-goals, anti-goals

**Goals**

- Press-and-hold to talk to a chosen floor or everyone; the receiving unit
  plays a short chime, then the voice, and shows who is calling.
- Replying is quick: for ~30 s after a call, holding talk replies to the
  caller without touching the knob.
- Weeks of standby on one 18650 for units that live on battery; instant
  response when plugged in.
- A non-expert can set up a new unit from a phone, without an app or
  internet access.
- Everything on the PCB can be hand-soldered with a fine-tip iron, flux and
  patience.

**Non-goals (v1)**

- Full-duplex conversation (both talking at once). This is push-to-talk,
  half-duplex.
- Access from outside the home, a phone app, cloud services, or doorbell
  integration.
- Over-the-air firmware updates (leave flash partitions so it can be added
  later; updates go over USB-C in v1).
- Audio encryption on the home LAN.

**Anti-goals (would make it a failure even if it "works")**

- A unit on battery that dies within a couple of days.
- Audio so delayed, choppy or quiet that shouting up the stairs is easier.
- A microphone that is live when the talk key isn't held. The mic must be
  **powered off in hardware** except while talking (privacy guarantee).
- Requiring internet, accounts or a dedicated phone app.
- Parts that can only be soldered with hot air or a reflow oven (except where
  a ready-made breakout board is used, see 5.6).

## 4. Approaches considered

**A. Carrier board of ready-made modules** (ESP32-S3 dev board, charger
board, amp board, mic board, OLED, all on pin headers). Easiest to solder,
cheapest, most likely to work first time. Rejected: dev boards' always-on
LEDs, USB-UART bridges and high-quiescent regulators cut battery life to
days; cheap TP4056 boards don't handle "run while charging" well, which
matters because some units stay plugged in; the stack makes the case
~10 mm deeper.

**B. Custom board with hand-solderable chips — CHOSEN.** ESP32-S3 module
soldered directly; charger, battery protection, power-path, regulator and
amplifier as leaded packages (SOIC/SOP/SOT/TSSOP) with 0805 passives; only
the I2S MEMS microphone and the USB-C connector on small breakout boards,
because those parts can't realistically be hand-soldered. Meets the battery
target, runs cleanly while charging, keeps the case thin, and looks like a
real custom PCB. Costs: the ESP32 module's 1.27 mm castellated pads and
TSSOP parts need a fine tip, flux and a steady hand.

**C. Socketed thumbnail-size ESP32-S3 board (XIAO-class) on a custom power
board.** Dropped: not enough GPIO for screen + knob + key + two I2S
directions + battery/charge sensing + power gating without adding an I/O
expander, for no real gain over B.

## 5. Electronics (approach B)

Values and part numbers below are proposals; the builder confirms
availability and datasheet details. Parts come from **LCSC** (chips,
passives, connectors) and **AliExpress** (breakout boards, OLED, encoder,
speaker, switches). The mic breakout, USB-C breakout, OLED module, encoder
and speaker are mounted in the case and connect to the PCB through short
keyed JST cables, wired by the pin labels printed on each module, so the PCB
does not depend on any one seller's pinout (pinouts vary: some OLED modules
swap VCC/GND, many USB-C breakouts have no data pins). The BOM states the
required features of each module (e.g. "USB-C breakout with D+/D- and 5.1 kΩ
CC resistors") and the case holds them in pockets sized from one parameter
file, to be checked against the modules actually bought. The 18650 holder
is PCB-mounted (cell length 65 mm unprotected vs ~70 mm protected).
*(Refinement made while planning: the mic hole sits in the nameplate band,
above where the PCB can go, so the mic must be cabled anyway.)* "Hand-solderable" means leaded packages
or packages with an exposed pad that can be soldered through a via/hole from
the back; 0805 or larger passives (KiCad `*_HandSolder` footprints).

### 5.1 Block diagram

```
USB-C breakout ──VBUS──┬─> Charger (TP4056, ~580 mA) ──> 18650 (via DW01A + FS8205A protection)
   │ D+/D-             │                                     │
   │                   └─> Schottky ─┐                       │
   │                                 ├── VSYS (3.0–5.0 V) <──P-MOSFET (on when no USB)
   │                                 │
   │                                 ├──> NS4168 I2S class-D amp ──> 40 mm 4 Ω speaker (JST)
   │                                 └──> 3.3 V low-Iq LDO ──> 3V3
   │                                                         │
   └── USB D+/D- ──────────────> ESP32-S3-WROOM-1 <──────────┤
                                   │  I2S0 TX ─> amp         │
                                   │  I2S1 RX <─ mic breakout (power-gated)
                                   │  I2C ─> OLED module (power-gated)
                                   │  GPIO <─ encoder A/B/SW, talk key
                                   │  ADC <─ battery divider, USB-present
                                   └  GPIO <─ charger CHRG/STDBY
```

### 5.2 MCU

- **ESP32-S3-WROOM-1** (PCB antenna), ≥ 4 MB flash, no PSRAM needed
  (e.g. `-N8`). Castellated module soldered directly. Its bottom ground pad
  is soldered from the back through a cluster of vias or a slot, so the
  module gets a solid ground and heat path.
- Programming and logs via the S3's **native USB (GPIO19/20)** through the
  USB-C breakout. No USB-UART bridge (saves standby current).
- **BOOT** (GPIO0) and **RESET** (EN) tactile buttons on the PCB for
  recovery; EN gets the usual RC (10 kΩ / 1 µF).
- Antenna keep-out per Espressif guidelines: antenna at a board edge, no
  copper on either layer under it, nothing metal (speaker, battery, screws)
  close to it.
- Avoid strapping pins (0, 3, 45, 46) and flash pins for signals.

### 5.3 Power

- **USB-C input** on a breakout board that provides 5.1 kΩ CC pull-downs and
  breaks out VBUS, GND, D+, D-; held in the case at the bottom-edge opening
  and cabled to the PCB. Works with any USB-C phone charger (5 V).
  Optional ESD protection on D+/D- (e.g. USBLC6-2SC6, SOT-23-6).
- **Charger**: TP4056 (ESOP-8), charge current ~580 mA (R_PROG ≈ 2 kΩ).
  Kept modest because it's a linear charger inside a closed plastic case;
  a 3000 mAh cell charges in ~6 h. Exposed pad soldered through a via from
  the back. CHRG and STDBY outputs go to GPIOs (with pull-ups to 3V3) so the
  screen can show charging / charged.
- **Power path (load sharing)**: classic P-MOSFET + Schottky arrangement.
  When USB is present, VSYS is fed from VBUS through the Schottky and the
  battery only charges; when USB is absent, the P-MOSFET connects the
  battery to VSYS. This avoids the "TP4056 never terminates because the load
  is on the battery" problem.
- **Battery protection**: DW01A + FS8205A on the cell's negative side
  (over-discharge, over-charge, over-current, short). Allows unprotected
  flat-top cells. The holder should also accept button-top cells if it
  physically can.
- **18650 holder**: PCB-mounted, on the **back** of the PCB, through-hole.
  Reverse-polarity: mark polarity clearly on silkscreen and in the holder
  orientation; add reverse-polarity protection if it's cheap in parts.
- **3.3 V regulator**: low-dropout, low-quiescent LDO, ≥ 600 mA, Iq ideally
  ≤ 10 µA, hand-solderable (SOT-23-5 / SOT-89). The firmware treats the
  battery as empty at ~3.4–3.5 V, so LDO dropout at peak Wi-Fi current must
  not cause brown-outs above that. Bulk capacitance near the module
  (≥ 22 µF + 100 nF) for Wi-Fi TX bursts.
- **Battery sensing**: high-value divider (e.g. 2 × 1 MΩ with a small cap,
  or a switched divider) to an ADC1 pin. USB-present: VBUS divider to a GPIO.
- **Power gating**: P-MOSFET high-side switches (controlled by GPIO,
  default off) for the **OLED module** and the **mic breakout**, so both
  draw zero when unused. The mic gate is the hardware privacy guarantee.
- The amplifier runs from **VSYS**, not 3V3, for more output power; its
  shutdown pin is held low (off) by default.

### 5.4 Audio

- **Amplifier**: NS4168 (SOP-8), I2S input, mono class-D, ~2.5 W at 5 V;
  ~1–1.5 W from a battery. Driven from I2S0 (TX). Shutdown/channel pin on a
  GPIO with a pull-down. Speaker connected by a 2-pin JST-PH (or similar)
  connector because the speaker is mounted to the case, not the PCB.
- **Speaker**: 40 mm, 4 Ω, 2–3 W, as thin as practical (see stack-up in 7.4),
  mounted behind the "eye" grille.
- **Microphone**: I2S MEMS mic on a breakout board (INMP441-type module or
  an ICS-43434 breakout) held in the case behind the mic hole and cabled to
  the PCB, driven from I2S1 (RX).
  Two separate I2S peripherals avoid sharing clocks between mic and amp.
  The acoustic path from the case mic hole to the mic port needs a short
  sealed channel or a foam/rubber gasket.

### 5.5 User interface hardware

- **OLED**: 0.96" 128×64 SSD1306 I2C module, **white** pixels (neutral
  colours), on a 4-pin connection, power-gated (5.3). I2C pull-ups on the
  main board if the module lacks them.
- **Rotary encoder**: EC11-type with push switch. Mounted so the 3D-printed
  disc knob sits flush with the front face in the top-right corner (7.2).
  A/B/SW with pull-ups and light RC debouncing. Shaft length chosen to suit
  the case stack-up.
- **Talk key**: MX-compatible switch in a **Kailh MX hot-swap socket**
  (hand-solderable SMD pads; owner can swap switches later). Standard 1u
  MX keycap (owner's choice of cap).

### 5.6 Board-level rules

- 2 layers, 1.6 mm FR-4, ≤ 100 × 100 mm, standard JLCPCB/PCBWay capabilities
  (no tiny vias or tight clearances that raise the price).
- Hand-solder footprints throughout; no QFN/DFN/BGA/LGA on the main board.
  The only non-hand-solderable silicon (mic, USB-C receptacle) lives on
  breakout boards.
- Ground pour on both layers, stitched.
- Test points: VBUS, VBAT, VSYS, 3V3, GND.
- Mounting holes matching the case's bosses.
- Clear silkscreen: part references, connector pin names, battery polarity,
  board name `paraIntercom` and version.
- ERC and DRC run clean with `kicad-cli` before export.

## 6. Firmware behaviour

### 6.1 Setup (once per unit)

1. On first boot (or after a long-press reset gesture on the knob), the unit
   starts a Wi-Fi hotspot named like `paraIntercom-XXXX` and shows
   "Setup: join Wi-Fi paraIntercom-XXXX" on the screen.
2. The owner joins it from a phone; a captive-portal web page asks for the
   home Wi-Fi name and password and the unit's name ("Kitchen", "Attic").
3. Settings are stored in flash (NVS); the unit joins the home Wi-Fi.

### 6.2 Discovery

Units find each other automatically on the LAN (e.g. mDNS service records
plus periodic presence announcements). The owner's network is a single
router with 2.4 GHz enabled and the units join the main network, so plain
mDNS/broadcast discovery is appropriate; `docs/setup.md` notes that the
2.4 GHz band must stay on and client (AP) isolation must be off. No IP addresses typed anywhere. The
target list shows units seen recently; units that have gone quiet (dead
battery, unplugged) are shown as offline or hidden.

### 6.3 Calling

1. Turn the knob: the screen wakes and scrolls the list: each unit's name,
   plus "Everyone". Whatever is shown is the target; there is no separate
   confirm step (my call: one less action before talking; it resolves the
   "push to confirm" wording in the original picker option, since push is
   used for volume in 6.5). The selection falls back to the last used target
   when the screen goes to sleep.
2. Hold the talk key: the mic is powered, audio streams to the selected
   unit(s); release to stop. Optionally a short confirmation that the target
   received the call start ("Kitchen ✓" / "No answer").
3. "Everyone" sends to all online units (unicast fan-out; multicast over
   Wi-Fi is unreliable and slow).

### 6.4 Receiving

1. A short chime, then the caller's voice; the screen shows "From: Kitchen".
2. For ~30 s after the caller releases, holding talk replies to the caller
   without using the knob.
3. Half-duplex: only one stream plays at a time. If a second caller starts
   while a stream is playing, they get a "busy" indication.

### 6.5 Other controls

- Short push of the knob toggles volume mode; turn to adjust; it returns to
  the target list after a few seconds or another push. Volume persists
  across reboots.
- Long press of the knob (~10 s) re-enters setup (6.1).
- Screen shows: own name, battery % and charging state, Wi-Fi status, the
  selected target, incoming caller.

### 6.6 Audio transport

- 16 kHz, 16-bit mono PCM over UDP in ~20 ms frames with sequence numbers;
  small jitter buffer (~60–100 ms). ~256 kbit/s per stream is trivial for
  Wi-Fi. (Compression such as IMA-ADPCM is the builder's call.)
- Target mouth-to-ear latency: under ~300 ms including wake-up from
  power-save.

### 6.7 Power behaviour

- **On battery**: screen off after a short idle timeout; Wi-Fi power-save
  (modem sleep) plus automatic light sleep between events; amp and mic
  powered off. Incoming packets wake the unit at the next Wi-Fi beacon
  (≈100–300 ms depending on the router), which the call-start handshake
  must tolerate. During a call, power-save is suspended.
- **Target**: ≤ ~5 mA average idle on battery → roughly 3 weeks on a
  3000 mAh cell (estimate; to be measured on real hardware). The design
  aim stated to the owner is 1–3 weeks.
- **On USB**: stays fully awake for instant response; screen may dim after
  idle.
- Low battery: warning on screen; below a critical voltage the unit shows
  "Charge me" and goes into deep sleep to protect the cell.

### 6.8 Tooling

- ESP-IDF (current stable v5.x), C. Chosen over Arduino for full control of
  Wi-Fi power-save and automatic light sleep, which battery life depends on.
- Partition table leaves room for OTA later (non-goal for v1).

## 7. Case

### 7.1 Look (approved mockup)

The approved mockup is saved next to this document:
[`case-mockup-hal-data-slate.svg`](case-mockup-hal-data-slate.svg)
(1.6 px per mm; also shows the flush-knob side section).

Upright "data slate" slab with a cut (chamfered) bottom-right corner, a
ribbed left edge, black body, and a brushed light-grey "nameplate" band across
the top. The round speaker grille is styled as HAL's eye: silver bezel,
concentric slotted rings, a small grey "lens" disc in the centre (neutral
grey, not red). White OLED text only; no coloured elements anywhere.
Nameplate engraved lightly with "paraIntercom"; the floor name is on the
OLED, so every case is identical.

### 7.2 Front layout (from the approved mockup; positions indicative, in mm,
origin top-left of the front face)

| Element | Position / size |
|---|---|
| Overall front | ~100 W × 165 H, bottom-right chamfer ~15 mm |
| Nameplate band | full width, top ~39 mm, light grey |
| OLED window | in the band, left side, sized to the OLED's active area |
| Knob | top-right corner, ~30 mm disc, top flush with the front face, rim exposed ~2–4 mm past the top and right edges; knurled rim; push to click |
| Mic hole | in the band, between OLED and knob |
| Eye (speaker grille) | centred ~x 52, y 85; bezel Ø ~58 mm, grille Ø ~50 mm, centre lens Ø ~9 mm |
| Talk key | 1u MX keycap, centred ~x 52, y 138 |
| Ribs | left edge, from below the band to the bottom |
| USB-C | bottom edge, roughly centred |

### 7.3 Construction (owner's FDM printer)

- Parts print front-face-down without supports and each fits a common
  ≥ 180 × 180 mm bed.
- Colour without a multi-colour printer: the nameplate band and eye bezel are
  separate light-grey parts (or a filament swap at a layer height); the body
  is black.
- Back cover screwed on so the 18650 can be swapped without opening the
  front; two keyhole slots for hanging on wall screws.
- Fasteners: builder's call (e.g. M3 heat-set inserts, which the owner can
  install with their soldering iron).
- Overall depth target ~40 mm.

### 7.4 Mechanical constraints the builder must resolve

- The PCB (≤ 100 × 100 mm) is smaller than the front (100 × 165 mm), so not
  every front-panel element can sit on the PCB. Decided while planning: the
  PCB occupies the **lower** part of the case, carrying the talk key
  (hot-swap socket), the ESP32, power and audio electronics; the speaker is
  clamped behind the eye with its magnet passing through a round cutout in
  the PCB; the OLED, encoder and mic (nameplate band) and the USB-C breakout
  (bottom edge) are held by the case and connected by short keyed cables.
  Exact numbers are in the plan's mechanical contract.
- MX geometry: the switch plate surface sits 5 mm above the PCB. If the
  speaker needs more depth than that, the plate is an internal printed ledge
  at PCB + 5 mm and the front face has a keycap opening above it.
- The ESP32 antenna must not sit behind or next to the speaker magnet or the
  battery.
- The 18650 holder on the back of the PCB must not collide with the hot-swap
  socket (which also mounts on the back).

## 8. Repository layout and outputs

```
README.md                 overview, photos/renders later, quick start
LICENSE                   MIT (builder's call; owner can change)
docs/
  superpowers/specs/      this document
  assembly.md             soldering order, bring-up checklist
  setup.md                first-time unit setup from a phone
hardware/
  kicad/                  KiCad 10 project (schematic, PCB, project libs)
  fab/                    Gerbers + drill (zip ready for JLCPCB/PCBWay), PDF schematic
  bom/                    BOM (CSV + Markdown): refdes, value, footprint,
                          manufacturer part number, LCSC number or the exact
                          AliExpress listing, qty per unit and for 6 units
case/
  src/                    parametric source (e.g. OpenSCAD)
  stl/                    exported printable parts
firmware/                 ESP-IDF project
```

PCB order quantity suggestion: 10 boards (minimum order is 5; 10 usually
costs about the same) to build 6 units with spares.

## 9. Verification

- Schematic: ERC clean (`kicad-cli sch erc`).
- PCB: DRC clean (`kicad-cli pcb drc`), board ≤ 100 × 100 mm, 2 layers.
- Firmware: builds cleanly with ESP-IDF.
- Case: parts fit the PCB, speaker, OLED, encoder, key, battery and USB-C
  (checked against component dimensions), and each part fits the print bed.
- Nothing can be tested on real hardware until the owner builds a unit, so
  `docs/assembly.md` includes a staged bring-up checklist (power section
  first, then MCU, then audio and UI) and the firmware has a simple
  self-test mode (beep, mic level meter, encoder/key test on the screen).

## 10. Left to the builder

- Exact part numbers, values and suppliers within the constraints above.
- Schematic organisation, PCB placement and routing.
- GPIO assignment.
- Case parametrisation, wall thickness, fasteners, internal mounts.
- Firmware structure, discovery and transport protocol details, compression.
- How KiCad files are produced and checked.
