# paraIntercom Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a complete, hand-solderable Wi-Fi push-to-talk intercom: KiCad 10 schematic + 2-layer PCB + fab outputs, BOM, OpenSCAD case with STLs, and ESP-IDF firmware, pushed to https://github.com/Micr0wave3/paraIntercom.

**Architecture:** Everything is generated from source scripts so it can be re-run and tested: a Python circuit description generates the KiCad schematic; KiCad's own Python (`pcbnew`) builds the PCB from the schematic's netlist, Freerouting routes it, `kicad-cli` checks and exports it. The case is parametric OpenSCAD that imports the board geometry exported from the PCB. Firmware is ESP-IDF C with all decision logic (protocol, call flow, UI state machine, jitter buffer, battery, setup form) in a hardware-free component tested on the host with `zig cc`.

**Tech Stack:** KiCad 10.0.7 (`kicad-cli`, bundled Python 3.11 with `pcbnew`), Freerouting 2.6.0 (Java 25), Python 3.15 + pytest, OpenSCAD (nightly), ESP-IDF v5.5.x (via Espressif EIM), LVGL 9 via `espressif/esp_lvgl_port`, Zig 0.17 (`zig cc`) for host tests.

**Spec:** `docs/superpowers/specs/2026-12-20-paraintercom-design.md` (read it first; this plan argues from it). Approved mockup: `docs/superpowers/specs/case-mockup-hal-data-slate.svg`.

## Global Constraints

- PCB: 2 copper layers, 1.6 mm FR-4, ≤ 100 × 100 mm (this plan: 94 × 100 mm with a chamfered corner), standard JLCPCB/PCBWay capabilities; design rules: track ≥ 0.2 mm, clearance ≥ 0.2 mm, via 0.6/0.3 mm, copper-to-edge ≥ 0.5 mm; power net class (VBUS, VSYS, VBAT, BAT_N, GND, 3V3, SPK_P, SPK_N) 0.6 mm tracks.
- Hand-solder only: 0805 passives (`*_HandSolder` footprints), SOIC/SOP/SOT/TSSOP/SMA, THT; no QFN/DFN/BGA/LGA on the main board.
- KiCad 10 file formats (schematic `(version 20250610)` or whatever `kicad-cli sch upgrade` writes; PCB as saved by `pcbnew` 10.0.7). ERC and DRC (with schematic parity) must report 0 errors.
- 6 units; order 10 PCBs. Parts from LCSC (on-board) and AliExpress (modules); every BOM line names its supplier part.
- Neutral colours only (black, greys, brushed silver, white OLED); no LEDs on the front.
- Mic is powered (hardware P-MOSFET gate) only while talking.
- Firmware: ESP-IDF v5.5.x, C, target `esp32s3`; no internet/cloud/app dependency.
- Audio: 16 kHz, 16-bit mono PCM, 20 ms frames (320 samples), UDP port 47800.
- Every case part prints face-down without supports and fits a 180 × 180 × 180 mm bed.
- Repo layout as in spec §8. Licence MIT.
- Tool paths (overridable by env vars of the same name): `KICAD_BIN=C:\Program Files\KiCad\10.0\bin`, `FREEROUTING_JAR=%USERPROFILE%\tools\freerouting\freerouting-2.6.0.jar`, `OPENSCAD=openscad` (on PATH), `ZIG=zig`.

### Mechanical contract (shared by PCB and case; all mm)

Case frame: X right, Y down, origin = top-left corner of the front face seen from the front; Z = depth from the front surface into the case. KiCad PCB frame: origin = PCB top-left, X right, Y down, F side faces the front. Case(x, y) = PCB(x + 3, y + 62).

| Item | Value |
|---|---|
| Front outline | 100 W × 165 H, bottom-right chamfer 15 (line x + y = 250); depth 40; side wall 2.5; front face 2.0 |
| Nameplate band | y 0–39, full width, separate light-grey part |
| PCB | 94 × 100, top-left at case (3, 62), F.Cu surface at Z = 10.0, bottom-right corner chamfered along PCB x + y = 180.5 |
| Talk key (MX, 1u) | centre case (52, 138) = PCB (49, 76); SW1 footprint placed on the F side (not flipped) with its hot-swap pads on B.Cu, so the socket sits on the back and the switch on the front; MX plate = printed internal ledge 1.5 thick, top at Z = 5.0; keycap opening in face 20 × 20 |
| Eye | centre case (52, 85) = PCB (49, 23); bezel Ø58, grille Ø50, lens Ø9 |
| Speaker | Ø40 frame, ≤ 22 deep, clamped to the face behind the grille; PCB cutout Ø41 at PCB (49, 23) |
| Knob | Ø30 × 5 disc, centre case (88, 12), top flush at Z = 0, rim exposed 3 past top and right edges; EC11 encoder panel-mounted by its M7 bushing below it, cabled |
| OLED | 0.96" module centred at case (35, 19.5) behind a window sized to the active area (21.74 × 10.86), inside a black recessed surround 52 × 24; cabled |
| Mic | hole Ø1.5 at case (72.5, 31); breakout behind it with a foam/rubber gasket; cabled |
| USB-C | breakout behind the PCB (B side) in zone PCB x 35–63, y 86–100 (no B-side parts there); bottom-wall opening centred case x = 50, Z = 16 |
| ESP32-S3 module | on F side, rotated so the antenna end points to the right board edge, module within PCB x 68.5–94, y 45–64 |
| 18650 holder | on B side, vertical, PCB x 2–23, y 11–89 |
| Mounting holes | M3 (Ø3.2, plated, 3.5 keep-out radius) at PCB (4, 4), (90, 4), (4, 96), (78, 96) |
| Gap above PCB | F-side parts ≤ 7.0 tall (face inner surface at Z = 2.0) |
| B-side parts | ≤ 24 tall (back cover inner surface at Z = 37.5) |
| Cable connectors | JST-PH side-entry on F side within PCB y ≤ 20 for OLED / ENC / MIC, cable exiting upward (toward the band); SPK next to the cutout; USB JST-XH side-entry on B side in the USB zone |

## Review Focus

1. A unit picks a target whose unit has died (dead battery, unplugged): talking must end in a visible "No answer" within ~1 s, never a hang. → `test_callflow.c::test_no_answer_after_giveup`, `test_ui.c::test_target_offline_falls_back_to_everyone`.
2. Two people press talk to each other at the same moment (call glare): both must get "Busy", return to idle on key release, and be able to call again. → `test_callflow.c::test_glare_both_busy_then_idle`.
3. The receiving unit is asleep in Wi-Fi power-save when the call starts (100–300 ms wake): the first words must not be lost. → `test_callflow.c::test_backlog_delivered_after_late_ack`, `test_jitter.c::test_burst_of_backlog_frames_buffered`.
4. Long uptime: the millisecond counter wraps after ~49 days and audio sequence numbers wrap at 65 536: peers must not expire wrongly and audio must keep playing. → `test_peers.c::test_expiry_across_millis_wrap`, `test_jitter.c::test_seq_wraparound`.
5. Setup form input with characters a browser escapes (`&`, `=`, `+`, `%`, spaces, accented letters, emoji) in the Wi-Fi password or unit name: must be decoded exactly, and over-long names rejected with a message instead of truncated silently. → `test_setup_form.c::test_escaped_specials`, `test_setup_form.c::test_utf8_name`, `test_setup_form.c::test_name_too_long_rejected`.

---

## Phase 0 — Repository and tools

### Task 1: Repository bootstrap and toolchain

**Files:**
- Create: `.gitignore`, `LICENSE`, `README.md` (skeleton), `tools/check_env.py`, `tests/test_env.py`, `pytest.ini`
- Existing: `docs/superpowers/specs/*`, `docs/superpowers/plans/*`

**Interfaces:**
- Produces: `tools/check_env.py` exposing `find_tools() -> dict[str, str]` (keys `kicad_cli`, `kicad_python`, `java`, `freerouting_jar`, `openscad`, `zig`, `idf_activate`) used by every later script to locate tools; raises `ToolMissing(name, hint)`.

The owner has authorised installing OpenSCAD, ESP-IDF, Java and Freerouting.

- [ ] **Step 1:** `git init -b main` in `the project folder`; `git remote add origin https://github.com/Micr0wave3/paraIntercom.git`.
- [ ] **Step 2:** Write `.gitignore`: `.superpowers/`, `__pycache__/`, `.pytest_cache/`, `*-backups/`, `*.kicad_prl`, `fp-info-cache`, `*.lck`, `hardware/build/`, `case/build/`, `firmware/build/`, `firmware/managed_components/`, `firmware/sdkconfig`, `firmware/sdkconfig.old`, `firmware/test_host/build/`. Write `LICENSE` (MIT, copyright "2026 Micr0wave3"). Write `README.md` with a one-paragraph description and the repo layout from spec §8 (filled in by Task 19).
- [ ] **Step 3: Write the failing test** `tests/test_env.py::test_all_tools_found`: calls `find_tools()` and asserts every key is present and the path exists; `test_kicad_version` runs `kicad-cli version` and asserts it starts with `10.`; `test_java_version` runs `java -version` and asserts major ≥ 25; `test_pcbnew_importable` runs the KiCad Python with `-c "import pcbnew"` and asserts exit 0.
- [ ] **Step 4:** Run `python -m pip install pytest` then `python -m pytest tests/test_env.py -v`. Expected: FAIL (tools missing / `check_env` missing).
- [ ] **Step 5: Install tools** (each via winget, `--accept-package-agreements --accept-source-agreements`): `Microsoft.OpenJDK.25`, `OpenSCAD.OpenSCAD.Nightly`, `zig.zig`, `Espressif.EIM-CLI`. Download `freerouting-2.6.0.jar` (63.2 MB) from the official release `https://github.com/freerouting/freerouting/releases/tag/v2.6.0` to `%USERPROFILE%\tools\freerouting\` and verify SHA-256 `a2929fe37767a71d119f52ac99a1615a9aa2b0538742fa514ddafd72a7785729` before use. Install ESP-IDF v5.5 (latest v5.5.x patch) with EIM (check `eim install --help` for the version flag) and record the generated PowerShell activation script path.
- [ ] **Step 6:** Implement `tools/check_env.py` (`find_tools()`, `ToolMissing`, `run(cmd, **kw) -> CompletedProcess` helper that raises with stderr on non-zero). Look up each tool from its env var, then PATH, then the known install locations (winget/EIM defaults); `idf_activate` is the EIM activation script.
- [ ] **Step 7:** Run `python -m pytest tests/test_env.py -v`. Expected: 4 passed.
- [ ] **Step 8: Commit** `git add -A` (only these files plus docs) and `git commit -m "Bootstrap repo: spec, plan, toolchain check"`.

---

## Phase 1 — Electronics

### Circuit (decided; Task 3 encodes it, Task 3's tests pin it)

Net names are exact. "→" lists the pins on a net.

**Power**

| Ref | Part (MPN) | Footprint | Connections |
|---|---|---|---|
| J1 | JST S4B-XH-A (USB cable) | `Connector_JST:JST_XH_S4B-XH-A_1x04_P2.50mm_Horizontal` (B side) | 1 VBUS, 2 USB_DN, 3 USB_DP, 4 GND |
| U6 | USBLC6-2SC6 (ST) | `Package_TO_SOT_SMD:SOT-23-6_HandSoldering` | I/O1 (1,6) USB_DP; I/O2 (3,4) USB_DN; VBUS (5) VBUS; GND (2) GND |
| D1 | SS14 | `Diode_SMD:D_SMA_Handsoldering` | A VBUS, K VSYS |
| Q1 | AO3401A | `Package_TO_SOT_SMD:SOT-23_Handsoldering` | G VBUS, D VBAT, S VSYS (load sharing: on when USB absent) |
| R1 | 100 kΩ | 0805 | VBUS–GND |
| U2 | TP4056 (ESOP-8, project symbol) | `Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm_ThermalVias` (verify EP size vs datasheet) | TEMP GND, PROG PROG, GND GND, VCC VBUS, BAT VBAT, STDBY STDBY_N, CHRG CHG_N, CE VBUS, EP GND |
| R2 | 2.0 kΩ 1 % | 0805 | PROG–GND (≈ 600 mA charge) |
| R3, R4 | 100 kΩ | 0805 | CHG_N–3V3, STDBY_N–3V3 |
| C1, C2 | 10 µF 10 V | 0805 | VBUS–GND, VBAT–GND |
| BT1 | Keystone 1042P (or LCSC holder with identical pin spacing) | `Battery:BatteryHolder_Keystone_1042_1x18650` (B side) | + VBAT, − BAT_N |
| U3 | DW01A | `Package_TO_SOT_SMD:SOT-23-6_HandSoldering` | VCC DW_VCC, GND BAT_N, CS DW_CS, OD DW_OD, OC DW_OC, TD n/c |
| R5 | 100 Ω | 0805 | VBAT–DW_VCC |
| C3 | 100 nF | 0805 | DW_VCC–BAT_N |
| R6 | 1 kΩ | 0805 | DW_CS–GND |
| U4 | FS8205A (TSSOP-8, project symbol) | `Package_SO:TSSOP-8_4.4x3mm_P0.65mm` | S1 (2,3) BAT_N, G1 DW_OD, G2 DW_OC, S2 (6,7) GND, D (1,8) FET_D |
| U5 | XC6220B331MR-G (Torex) | `Package_TO_SOT_SMD:SOT-23-5_HandSoldering` | VIN VSYS, CE VSYS, VOUT 3V3, GND GND |
| C4, C5 | 22 µF 10 V, 100 nF | 0805 | VSYS–GND |
| C6 | 10 µF | 0805 | 3V3–GND at U5 |
| R7, R8 | 1 MΩ, 1 MΩ | 0805 | VBAT–VBAT_SENSE, VBAT_SENSE–GND |
| C10 | 100 nF | 0805 | VBAT_SENSE–GND |
| R9, R10 | 100 kΩ, 150 kΩ | 0805 | VBUS–VBUS_SENSE, VBUS_SENSE–GND |
| TP1–TP5 | test pads | `TestPoint:TestPoint_Pad_D1.5mm` | VBUS, VBAT, VSYS, 3V3, GND |
| #FLG | PWR_FLAG | — | on VBUS, VBAT, VSYS, GND, BAT_N |

No reverse-polarity circuit (decided: it would sit in the charge/protection path); polarity is marked on silkscreen and embossed in the case.

**MCU**

| Ref | Part | Footprint | Connections |
|---|---|---|---|
| U1 | ESP32-S3-WROOM-1-N8 | `RF_Module:ESP32-S3-WROOM-1` (F side, rotated, antenna to right edge) | 3V3 3V3, all GND GND, EN EN, IO0 BOOT, GPIO table below; all other IO no-connect |
| C8, C9 | 22 µF, 100 nF | 0805 | 3V3–GND at U1 |
| R11, C11 | 10 kΩ, 1 µF | 0805 | EN–3V3, EN–GND |
| R12 | 10 kΩ | 0805 | BOOT–3V3 |
| SW2 BOOT, SW3 RESET | 6 × 6 mm tact | `Button_Switch_THT:SW_PUSH_6mm` (B side) | BOOT–GND, EN–GND |
| J6 | debug header, DNP | `Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical` | 3V3, DBG_TX (TXD0), DBG_RX (RXD0), GND |

GPIO table (single source for schematic, `pins.h`, and the cross-check test):

| Net | GPIO | Net | GPIO |
|---|---|---|---|
| VBAT_SENSE | 1 (ADC1_CH0) | ENC_A | 11 |
| VBUS_SENSE | 2 | ENC_B | 12 |
| AMP_BCLK | 4 | ENC_SW | 13 |
| AMP_LRCLK | 5 | TALK_KEY | 14 |
| AMP_DIN | 6 | MIC_SCK | 15 |
| AMP_CTRL | 7 | MIC_WS | 16 |
| I2C_SDA | 8 | MIC_SD | 17 |
| I2C_SCL | 9 | MIC_PWR_N | 18 |
| OLED_PWR_N | 10 | USB_DN / USB_DP | 19 / 20 |
| CHG_N | 21 | STDBY_N | 47 |
| BOOT | 0 | DBG_TX / DBG_RX | TXD0 (43) / RXD0 (44) |

**Audio and UI**

| Ref | Part | Footprint | Connections |
|---|---|---|---|
| U7 | NS4168 (SOP-8, project symbol; pin numbers from the NS4168 datasheet) | `Package_SO:SOIC-8_3.9x4.9mm_P1.27mm` | VDD VSYS, GND GND, BCLK AMP_BCLK, LRCLK AMP_LRCLK, SDATA AMP_DIN, CTRL AMP_CTRL, VOP SPK_P, VON SPK_N |
| R13 | 100 kΩ | 0805 | AMP_CTRL–GND (amp off by default) |
| C12, C13 | 10 µF, 100 nF | 0805 | VSYS–GND at U7 |
| J5 | JST S2B-PH-K-S | `Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal` | 1 SPK_P, 2 SPK_N |
| Q2 | AO3401A | SOT-23 HandSoldering | S 3V3, D MIC_VDD, G MIC_PWR_N |
| R14 | 100 kΩ | 0805 | MIC_PWR_N–3V3 (mic off by default) |
| C14 | 1 µF | 0805 | MIC_VDD–GND |
| J4 | JST S6B-PH-K-S (mic) | `..._S6B-PH-K_1x06_P2.00mm_Horizontal` | 1 MIC_VDD, 2 GND, 3 MIC_SCK, 4 MIC_WS, 5 MIC_SD, 6 GND (L/R → left) |
| Q3 | AO3401A | SOT-23 HandSoldering | S 3V3, D OLED_VDD, G OLED_PWR_N |
| R15 | 100 kΩ | 0805 | OLED_PWR_N–3V3 (OLED off by default) |
| C15 | 1 µF | 0805 | OLED_VDD–GND |
| R16, R17 | 4.7 kΩ | 0805 | I2C_SCL–OLED_VDD, I2C_SDA–OLED_VDD (pull-ups to the gated rail so an unpowered OLED is not back-fed) |
| J2 | JST S4B-PH-K-S (OLED) | `..._S4B-PH-K_1x04_P2.00mm_Horizontal` | 1 GND, 2 OLED_VDD, 3 I2C_SCL, 4 I2C_SDA |
| J3 | JST S5B-PH-K-S (encoder) | `..._S5B-PH-K_1x05_P2.00mm_Horizontal` | 1 ENC_A, 2 GND (C), 3 ENC_B, 4 ENC_SW, 5 GND |
| R18–R20 | 10 kΩ | 0805 | ENC_A, ENC_B, ENC_SW –3V3 |
| C16–C18 | 10 nF | 0805 | ENC_A, ENC_B, ENC_SW –GND |
| SW1 | Kailh CPG151101S11 hot-swap socket + MX switch | `paraIntercom:SW_MX_Hotswap_Kailh_1.00u` (B side pads) | 1 TALK_KEY, 2 GND |
| R21, C19 | 10 kΩ, 10 nF | 0805 | TALK_KEY–3V3, TALK_KEY–GND |

Connector pin counts differ (PH-2, PH-4, PH-5, PH-6, XH-4) so cables cannot be swapped.

### Task 2: Project symbol and footprint library

**Files:**
- Create: `hardware/kicad/lib/paraIntercom.kicad_sym` (symbols `TP4056`, `FS8205A`, `NS4168`), `hardware/kicad/lib/paraIntercom.pretty/SW_MX_Hotswap_Kailh_1.00u.kicad_mod`, `hardware/kicad/sym-lib-table`, `hardware/kicad/fp-lib-table`, `hardware/tools/sexpr.py`, `tests/hardware/test_lib.py`

**Interfaces:**
- Produces: `hardware/tools/sexpr.py` with `parse(text: str) -> list` (nested lists; strings unquoted into `str`, numbers kept as `str`), `dumps(node, indent=0) -> str`, `find_all(node, head: str) -> list`, `find(node, head: str) -> list | None`. Library nicknames `paraIntercom` in both tables (`${KIPRJMOD}/lib/...`).

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_lib.py`: `test_sexpr_roundtrip` (parse → dumps → parse equal for a small sample with quoted strings and nested lists); `test_symbols_have_named_pins` asserts `TP4056` has pins named TEMP, PROG, GND, VCC, BAT, STDBY, CHRG, CE, EP; `FS8205A` has D, S1, G1, G2, S2 (pins 1–8, D on 1 and 8, S1 on 2 and 3, S2 on 6 and 7); `NS4168` has CTRL, LRCLK, BCLK, SDATA, VDD, GND, VOP, VON; `test_hotswap_footprint` asserts 2 SMD pads on `B.Cu` with size 2.55 × 2.5, an NPTH Ø4.0 at (0, 0), NPTH Ø3.0 at (−3.81, −2.54) and (2.54, −5.08), NPTH Ø1.75 at (±5.08, 0); `test_kicad_cli_reads_libs` runs `kicad-cli sym export svg` on the symbol lib and `kicad-cli fp export svg` on the footprint lib and asserts exit 0.
- [ ] **Step 2:** Run `python -m pytest tests/hardware/test_lib.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `sexpr.py`; write the three symbols (pin numbers from each part's datasheet: fetch the TP4056, FS8205A, NS4168 datasheets from their LCSC product pages) and the hot-swap footprint (pad centres at (−7.085, −2.54) and (5.842, −5.08) on B.Cu, checked against the Kailh CPG151101S11 drawing; courtyard 15.6 × 15.6; F.SilkS outline 14 × 14). Write both lib tables.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** `"hardware: project symbol and footprint library"`.

### Task 3: Circuit description and schematic generator

**Files:**
- Create: `hardware/tools/circuit.py`, `hardware/tools/kicad_libs.py`, `hardware/tools/gen_schematic.py`, `hardware/kicad/paraIntercom.kicad_pro`, generated `hardware/kicad/paraIntercom.kicad_sch`, `tests/hardware/test_schematic.py`, `tests/hardware/netlist.py`
- Create: `firmware/components/pi_board/include/pi_board/pins.h` (GPIO table as `#define PIN_<NET> GPIO_NUM_<n>`, e.g. `#define PIN_TALK_KEY GPIO_NUM_14`)

**Interfaces:**
- Consumes: `sexpr.py` (Task 2), project libs.
- Produces: `circuit.py` with `PARTS: list[Part]` and `NETS: dict[str, list[tuple[str, str]]]` (net → list of (ref, pin name or number)), `Part(ref, lib_id, value, footprint, side: "F"|"B", fields: dict)` where fields hold `Manufacturer`, `MPN`, `LCSC`, `Description`, optional `DNP`. `kicad_libs.load_symbol(lib_id) -> list` returns a flattened symbol (resolving `extends`). `tests/hardware/netlist.py` with `export_netlist(sch_path) -> dict[tuple[ref, pin_number], net]` and `pin_function(ref, pin_number) -> str`, via `kicad-cli sch export netlist --format kicadsexpr`.

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_schematic.py`:
  - `test_erc_clean`: `kicad-cli sch erc --format json --severity-error --exit-code-violations` → exit 0.
  - `test_required_connections`: a table of ≥ 40 (ref, pin name, net) rows taken from the Circuit tables above (e.g. `("U2","PROG","PROG")` and `("R2", *, "PROG")`; `("Q1","G","VBUS")`; `("Q1","D","VBAT")`; `("Q1","S","VSYS")`; `("U3","GND","BAT_N")`; `("U4","S2","GND")`; `("R16", *, "OLED_VDD")`; `("J4","1","MIC_VDD")`; `("U7","VDD","VSYS")`) all hold in the exported netlist.
  - `test_gpio_table_matches_pins_h`: parse `pins.h` and assert each `PIN_<NET>` GPIO equals the ESP32 pin on net `<NET>` in the netlist (U1 pin names `IO<n>`).
  - `test_every_part_has_fields`: every non-power, non-flag symbol has non-empty Footprint, MPN, Manufacturer, Description; LCSC non-empty unless the part is DNP.
  - `test_gates_default_off`: MIC_PWR_N and OLED_PWR_N each have a 100 kΩ to 3V3; AMP_CTRL has a 100 kΩ to GND.
- [ ] **Step 2:** Run `python -m pytest tests/hardware/test_schematic.py -v`. Expected: FAIL (no schematic).
- [ ] **Step 3:** Implement `kicad_libs.py` (reads `%KICAD_BIN%\..\share\kicad\symbols\<Lib>.kicad_sym` and the project lib; flattens `extends` by copying the parent's units and overriding properties).
- [ ] **Step 4:** Implement `circuit.py` exactly as the Circuit tables. Fill MPN and Manufacturer now; LCSC numbers are looked up in Task 6 and written back here.
- [ ] **Step 5:** Implement `gen_schematic.py`: A2 sheet with four titled regions (Power, MCU, Audio, UI). For each part, embed the flattened lib symbol in `lib_symbols` under its full `lib_id`, place the instance (with `instances` → project `paraIntercom`, root path), and for each connected pin draw a 2.54 mm wire stub outward from the pin end point (schematic Y is the negated symbol Y) ending in a local label named after the net; add `no_connect` on unused pins and PWR_FLAGs on VBUS, VBAT, VSYS, GND, BAT_N. Write `paraIntercom.kicad_pro` with the net classes from Global Constraints. Run `kicad-cli sch upgrade` on the output so the file is in canonical KiCad 10 form.
- [ ] **Step 6:** Write `pins.h` from the GPIO table.
- [ ] **Step 7:** Run the tests; fix generator/circuit until all pass. Open the schematic PDF export (`kicad-cli sch export pdf`) and check that labels don't overlap and every region is legible.
- [ ] **Step 8: Commit** `"hardware: circuit description and generated schematic"`.

### Task 4: PCB generation and routing

**Files:**
- Create: `hardware/tools/placement.py`, `hardware/tools/gen_pcb.py` (run with KiCad Python), `hardware/tools/route.py`, generated `hardware/kicad/paraIntercom.kicad_pcb`, `tests/hardware/test_pcb.py`

**Interfaces:**
- Consumes: netlist from Task 3 (`kicad-cli sch export netlist --format kicadsexpr`), symbol UUIDs from the schematic (for footprint paths), `circuit.py`.
- Produces: `placement.py` with `PLACEMENT: dict[ref, (x_mm, y_mm, rot_deg, side)]`, `HEIGHT: dict[ref, float]` (body height above the board, from datasheets), `KEEPOUTS: list[(side, x0, y0, x1, y1)]`; `route.py` CLI `python hardware/tools/route.py` that exports DSN, runs Freerouting, imports SES, fills zones and saves.

- [ ] **Step 1: Write the failing tests** in `tests/hardware/test_pcb.py` (they parse the `.kicad_pcb` with `sexpr.py` and run `kicad-cli`):
  - `test_drc_clean`: `kicad-cli pcb drc --schematic-parity --format json --severity-error --exit-code-violations` → exit 0, and the JSON has 0 `unconnected_items`.
  - `test_outline`: Edge.Cuts bounding box is 94.0 × 100.0 ± 0.05 with the chamfer from (94, 86.5) to (80.5, 100), and a Ø41 circle at (49, 23).
  - `test_two_layers`: only `F.Cu` and `B.Cu` copper layers.
  - `test_contract_positions`: SW1 at (49, 76), not flipped, its two SMD pads on B.Cu; mounting holes at the four contract positions; BT1 within x 2–23, y 11–89 on B; U1 within x 68.5–94, y 45–64 with its antenna end at the right edge; J1 inside the USB zone on B; no other B-side courtyard intersects the USB zone.
  - `test_heights`: every F-side part except SW1 (its body is handled by the plate ledge) has `HEIGHT ≤ 7.0`, every B-side part `≤ 24.0`; J2, J3, J4 lie within PCB y ≤ 20.
  - `test_antenna_keepout`: a rule area with no copper/vias/tracks covers U1's antenna region on both layers.
  - `test_ground_zones`: GND zones exist on both layers and are filled.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement `placement.py`: the contract positions are fixed; place the rest by function (power section F side above the battery, near TP4056 thermal pad; amp next to J5 and the cutout; decoupling within 3 mm of the pins they serve; J2/J3/J4 along the top edge left and right of the cutout, cables exiting upward; test pads reachable from the F side; BOOT/RESET on B side away from the battery).
- [ ] **Step 4:** Implement `gen_pcb.py`: new BOARD; design rules and net classes from Global Constraints; outline + chamfer + cutout on Edge.Cuts; load each footprint (`pcbnew.FootprintLoad`), set reference/value/fields, path (`/<symbol uuid>`), position/rotation/side; create nets and assign pads from the netlist; mounting holes; antenna rule area; GND zones on both layers; silkscreen: `paraIntercom v1.0`, connector function names (USB, OLED, ENC, MIC, SPK), battery `+`/`−` marks on both sides, a small HAL-eye circle motif on B.SilkS.
- [ ] **Step 5:** Implement `route.py`: `pcbnew.ExportSpecctraDSN`, then `java -jar %FREEROUTING_JAR% -de board.dsn -do board.ses --router.autorouter.max_passes=100 --gui.enabled=false`, `pcbnew.ImportSpecctraSES`, `ZONE_FILLER(...).Fill(...)`, save.
- [ ] **Step 6:** Run `gen_pcb.py` then `route.py`, then the tests. If DRC fails, adjust placement (not rules) and repeat until all pass. Render top and bottom (`kicad-cli pcb render --side top|bottom`) and look at them: no part sits in the speaker cutout, connectors face the right way.
- [ ] **Step 7: Commit** `"hardware: generated and routed PCB"`.

### Task 5: Fabrication outputs and board geometry export

**Files:**
- Create: `hardware/tools/export_fab.py`, outputs in `hardware/fab/` (`paraIntercom-gerbers.zip`, `paraIntercom-schematic.pdf`, `render-top.png`, `render-bottom.png`, `paraIntercom.step`), `hardware/mech/board.json`, `tests/hardware/test_fab.py`

**Interfaces:**
- Produces: `hardware/mech/board.json` = `{"pcb": {"w":94,"h":100,"t":1.6,"case_offset":[3,62],"z_top":10.0,"chamfer":[[94,86.5],[80.5,100]],"cutout":{"x":49,"y":23,"d":41}}, "holes":[[x,y,d],...], "parts":[{"ref","side","x","y","rot","bbox":[x0,y0,x1,y1],"height"}...], "keepouts":[...]}` (PCB frame, mm). Consumed by Task 7.

- [ ] **Step 1: Write the failing tests:** `test_gerber_zip_contents` (zip has F/B Cu, Mask, Silkscreen, Paste, Edge.Cuts and a drill file); `test_board_json_schema` (keys above; every footprint in the PCB appears in `parts`; values match the PCB file within 0.01); `test_pdf_and_renders_exist` (non-empty files).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement `export_fab.py` with `kicad-cli pcb export gerbers`, `pcb export drill --format excellon`, `sch export pdf`, `pcb render`, `pcb export step`, and the `board.json` writer (KiCad Python, reads courtyards for bboxes and `placement.HEIGHT`).
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `"hardware: fab outputs and board geometry"`.

### Task 6: BOM

**Files:**
- Create: `hardware/bom/offboard.csv`, `hardware/tools/make_bom.py`, outputs `hardware/bom/bom.csv`, `hardware/bom/bom.md`, `tests/hardware/test_bom.py`
- Modify: `hardware/tools/circuit.py` (LCSC numbers), regenerate schematic

**Interfaces:**
- Consumes: `kicad-cli sch export bom` output; `offboard.csv` columns `Item,Qty_per_unit,Description,Required_features,Supplier,Search_terms_or_URL,Notes`.
- Produces: `bom.csv` columns `Group,Refs,Qty_per_unit,Qty_6_units,Value,Description,Manufacturer,MPN,Supplier,Supplier_PN,Footprint,Notes` (`Group` is `PCB` or `Off-board`); `bom.md` the same as tables plus the PCB order line ("10 × PCB, 2 layers, 1.6 mm, HASL, any colour; black recommended").

- [ ] **Step 1: Write the failing tests:** `test_every_ref_once` (each schematic ref appears in exactly one `PCB` row; DNP parts marked "DNP" in Notes and excluded from quantities); `test_quantities` (`Qty_6_units == 6 * Qty_per_unit` for every row); `test_supplier_columns` (every row has Supplier and Supplier_PN; PCB rows' Supplier is `LCSC`); `test_offboard_items` (off-board rows include OLED, encoder, mic breakout, USB-C breakout, speaker, MX switch, keycap, 18650 cell, PH/XH cables, M3 heat-set inserts, M3 screws, gasket foam).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Look up each on-board MPN on LCSC (product page per part) and record the `C…` number in `circuit.py`; where a page can't be fetched, write `verify` in Notes and list it for the owner at the end. Regenerate the schematic (Task 3 tests must still pass).
- [ ] **Step 4:** Write `offboard.csv` with required features (e.g. USB-C breakout: "16-pin style, D+/D- broken out, 5.1 kΩ CC pull-downs on board"; mic: "INMP441 or ICS-43434 I2S module, pins VDD/GND/SCK/WS/SD/LR"; OLED: "0.96in 128×64 SSD1306 I2C, white, 4-pin"; encoder: "EC11, 20 detents, push switch, M7 bushing, 15 mm D-shaft"; speaker: "40 mm, 4 Ω, 2–3 W, ≤ 22 mm deep"; 18650: "flat-top, unprotected, genuine brand cell (e.g. Samsung 30Q, Molicel P28A) from a reputable seller"), AliExpress search terms, and the case fasteners decided in Task 8.
- [ ] **Step 5:** Implement `make_bom.py` and generate outputs. Run tests. Expected: PASS.
- [ ] **Step 6: Commit** `"hardware: BOM"`.

---

## Phase 2 — Case

### Task 7: Case parameters and board import

**Files:**
- Create: `case/src/params.scad`, `case/tools/board_to_scad.py`, generated `case/src/board.scad`, `case/tools/scad.py`, `tests/case/test_params.py`

**Interfaces:**
- Consumes: `hardware/mech/board.json`.
- Produces: `params.scad` with every number from the Mechanical contract as a named variable (`CASE_W=100; CASE_H=165; CASE_D=40; CHAMFER=15; WALL=2.5; FACE=2.0; BAND_H=39; PCB_OFF=[3,62]; PCB_Z=10; KEY_C=[52,138]; EYE_C=[52,85]; BEZEL_D=58; GRILLE_D=50; LENS_D=9; SPK_D=40; SPK_DEPTH=22; KNOB_C=[88,12]; KNOB_D=30; KNOB_T=5; MIC_C=[72.5,31]; OLED_C=[35,19.5]; USB_X=50; USB_Z=16; PLATE_Z=5;`) plus measured-module variables with defaults and a comment "measure your module" (`OLED_MOD=[27.3,27.8]`, `OLED_AA=[21.74,10.86]`, `OLED_AA_OFF=[...]`, `MIC_MOD_D=14`, `USB_MOD=[...]`, `ENC_BODY=12.4`, `ENC_SHAFT=15`, `SPK_FLANGE=2.5`), and tolerance `FIT=0.3`. `board.scad` defines modules `pcb_outline()`, `pcb_envelope_front()`, `pcb_envelope_back()` (part bboxes extruded to their heights), `pcb_holes()`, all in case coordinates. `scad.py` with `render(scad_file, out_path, defines: dict = {}) -> CompletedProcess` and `stl_bbox(path) -> (min_xyz, max_xyz)` and `stl_facets(path) -> int`.

- [ ] **Step 1: Write the failing tests:** `test_params_match_contract` (parse `params.scad` assignments; assert each contract value); `test_board_scad_matches_json` (holes and cutout in `board.scad` equal `board.json` + offset); `test_scad_helpers` (render a 10 mm cube, bbox 10 × 10 × 10, facets 12).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement the three files. Run. Expected: PASS.
- [ ] **Step 4: Commit** `"case: parameters and board import"`.

### Task 8: Front parts (shell, nameplate band, bezel, lens, knob)

**Files:**
- Create: `case/src/front_shell.scad`, `case/src/nameplate.scad`, `case/src/bezel.scad`, `case/src/lens.scad`, `case/src/knob.scad`, `case/src/speaker_clamp.scad`, `case/src/assembly.scad`, `tests/case/test_front.py`

**Interfaces:**
- Consumes: `params.scad`, `board.scad`, `scad.py`.
- Produces: one module per file named after the file (`front_shell()`, …) plus a top-level call; `assembly.scad` with `module assembly(explode=0)` and debug modules `interference(a, b)` used by tests via `-D` defines (`PART="..."`, `CHECK="pcb_vs_shell"` etc.).

Look (spec §7.1 and the mockup): black slab with the bottom-right chamfer, ribs on the left edge (2 mm ribs at 10 mm pitch from y 49 to y 155, 1 mm proud), recess for the grey nameplate band (band is a separate part with the OLED surround recess, mic hole, knob corner pocket and "paraIntercom" engraved 0.4 mm deep), eye grille as four concentric slotted rings (slots 2 mm wide, matching the mockup), separate grey bezel ring and centre lens, keycap opening 20 × 20 above an internal plate ledge (1.5 mm, top at Z = 5, 14.0 × 14.0 switch hole), PCB bosses for M3 heat-set inserts at the four hole positions reaching Z = 10, speaker clamp ring, OLED and mic pockets with gasket space, encoder mount (M7 hole in a 2 mm floor at the depth `ENC_SHAFT` requires so the knob top is flush), knob with knurled rim (48 ridges) and D-hole.

- [ ] **Step 1: Write the failing tests** in `tests/case/test_front.py`: `test_parts_render` (each part renders, exit 0, which also enforces `assert()`s in the SCAD); `test_front_shell_bbox` (100 × 165 × 32 ± 0.5, ribs adding ≤ 1 on −X); `test_parts_fit_bed` (every bbox ≤ 180 in all axes); interference tests that render `assembly.scad` with a `CHECK` define and assert 0 facets: `pcb_vs_shell`, `pcb_front_parts_vs_shell`, `speaker_vs_pcb`, `knob_vs_band`, `switch_vs_plate_ledge` (MX body 14 × 14 below the plate); `test_knob_flush` (knob top Z = 0 ± 0.1 in the assembly, rim exposed 3 ± 0.2 past both edges).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement the SCAD files. Decide fasteners (M3 heat-set inserts M3 × 4 × 4.2, M3 × 6 for the PCB, M3 × 8 for the back cover; M2 × 5 self-tappers for OLED/mic retainers) and add them to `hardware/bom/offboard.csv` (re-run Task 6 tests).
- [ ] **Step 4:** Run. Expected: PASS. Render `case/renders/front.png` (OpenSCAD `--render --imgsize=1200,1800 --colorscheme=Tomorrow`, part colours black/grey) and compare against the approved mockup.
- [ ] **Step 5: Commit** `"case: front shell, nameplate, bezel, lens, knob"`.

### Task 9: Back cover, STL export, renders

**Files:**
- Create: `case/src/back_cover.scad`, `case/build.py`, outputs `case/stl/*.stl`, `case/renders/{front,back,exploded}.png`, `case/README.md` (print settings and colour per part), `tests/case/test_back_and_export.py`

**Interfaces:**
- Consumes: everything in `case/src`.
- Produces: `python case/build.py` → one STL per part in `case/stl/` (`front_shell.stl`, `nameplate.stl`, `bezel.stl`, `lens.stl`, `knob.stl`, `speaker_clamp.stl`, `back_cover.stl`) and the three renders.

Back cover: closes Z 32–40, four M3 screws into side-wall inserts, two keyhole slots (head Ø8, slot 4 wide, 10 long, 90 apart, centred), embossed "+ ←" battery orientation mark, USB-C opening shared with the shell's bottom wall, vent slots under the charger area.

- [ ] **Step 1: Write the failing tests:** `test_back_cover_render_and_bbox`; `test_battery_vs_back_cover` (0 facets); `test_usb_opening_aligned` (opening centre at x = 50, Z = 16 ± 0.3); `test_build_outputs` (running `case/build.py` produces all 7 STLs, each non-empty and fitting the bed).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement. Run. Expected: PASS.
- [ ] **Step 4: Commit** `"case: back cover, STLs and renders"`.

---

## Phase 3 — Firmware

Layout: `firmware/` ESP-IDF project; `components/pi_core` (pure C99, no ESP headers, host-tested), `components/pi_board` (drivers), `components/pi_net` (Wi-Fi, link, provisioning), `main/` (wiring).

### Task 10: Firmware skeleton and host test harness

**Files:**
- Create: `firmware/CMakeLists.txt`, `firmware/sdkconfig.defaults`, `firmware/partitions.csv`, `firmware/main/CMakeLists.txt`, `firmware/main/idf_component.yml`, `firmware/main/app_main.c` (logs version and returns), `firmware/components/pi_core/CMakeLists.txt`, `firmware/test_host/minitest.h`, `firmware/test_host/run_tests.py`, `firmware/test_host/test_smoke.c`, `firmware/tools/idf.ps1`

**Interfaces:**
- Produces: `minitest.h` macros `TEST(name)`, `CHECK(cond)`, `CHECK_EQ_INT(a,b)`, `CHECK_EQ_STR(a,b)`, `CHECK_MEM(a,b,n)`, and `RUN(name)`; `run_tests.py` compiles every `test_*.c` with all `pi_core/src/*.c` using `zig cc -std=c99 -Wall -Wextra -Werror -I components/pi_core/include`, runs each binary, exits non-zero on any failure. `firmware/tools/idf.ps1 <args>` runs the EIM activation script then `idf.py <args>`.
- `sdkconfig.defaults`: `CONFIG_IDF_TARGET="esp32s3"`, `CONFIG_ESPTOOLPY_FLASHSIZE_8MB=y`, `CONFIG_PARTITION_TABLE_CUSTOM=y`, `CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="partitions.csv"`, `CONFIG_PM_ENABLE=y`, `CONFIG_FREERTOS_USE_TICKLESS_IDLE=y`, `CONFIG_PM_SLP_IRAM_OPT=y`, `CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ_160=y`, `CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y`, `CONFIG_LV_FONT_UNSCII_8=y`, `CONFIG_LV_FONT_UNSCII_16=y`, `CONFIG_LV_COLOR_DEPTH_1=y` (or the esp_lvgl_port monochrome setting).
- `partitions.csv`: nvs 0x6000, otadata 0x2000, phy_init 0x1000, ota_0 0x300000, ota_1 0x300000.
- `idf_component.yml`: `espressif/esp_lvgl_port: "^2"`, `lvgl/lvgl: "^9"`.

- [ ] **Step 1: Write the failing test** `test_smoke.c` with `TEST(test_harness_runs){ CHECK_EQ_INT(1+1, 2); }`.
- [ ] **Step 2:** Run `python firmware/test_host/run_tests.py`. Expected: FAIL (runner missing).
- [ ] **Step 3:** Implement the runner, harness and project skeleton.
- [ ] **Step 4:** Run the host tests (expected PASS) and `firmware/tools/idf.ps1 -C firmware set-target esp32s3` then `build`. Expected: build succeeds.
- [ ] **Step 5: Commit** `"firmware: skeleton and host test harness"`.

### Task 11: Protocol

**Files:** Create `firmware/components/pi_core/include/pi_core/protocol.h`, `src/protocol.c`, `firmware/test_host/test_protocol.c`

**Interfaces:**
- Produces:
```c
#define PI_PORT 47800
#define PI_VERSION 1
#define PI_ID_EVERYONE 0xFFFFFFFFu
#define PI_FRAME_SAMPLES 320
#define PI_NAME_MAX 15
#define PI_PKT_MAX 700
typedef enum { PI_HELLO=1, PI_CALL_START=2, PI_CALL_ACK=3, PI_AUDIO=4, PI_CALL_END=5, PI_BUSY=6 } pi_type_t;
typedef enum { PI_OK=0, PI_E_SHORT, PI_E_MAGIC, PI_E_VERSION, PI_E_TYPE, PI_E_LEN, PI_E_NAME } pi_err_t;
typedef struct {
  pi_type_t type; uint32_t sender; uint16_t seq;
  union {
    struct { char name[PI_NAME_MAX + 1]; uint8_t on_usb; } hello;
    struct { uint32_t target; uint16_t call_id; } call_start;
    struct { uint16_t call_id; } call;               /* ACK, END, BUSY */
    struct { uint16_t call_id; int16_t pcm[PI_FRAME_SAMPLES]; } audio;
  } u;
} pi_msg_t;
size_t   pi_encode(const pi_msg_t *m, uint8_t *buf, size_t cap); /* bytes written, 0 if invalid or too small */
pi_err_t pi_decode(const uint8_t *buf, size_t len, pi_msg_t *out);
```
- Wire format (little-endian): header 12 bytes = `'P' 'I'`, version u8, type u8, sender u32, seq u16, payload_len u16. Payloads: HELLO = name_len u8 (1–15), name bytes (UTF-8, not NUL-terminated), on_usb u8; CALL_START = target u32, call_id u16; ACK/END/BUSY = call_id u16; AUDIO = call_id u16 + 320 × int16. AUDIO `seq` = frame index within the call; other types send seq 0.

- [ ] **Step 1: Write the failing tests** (`test_protocol.c`): `test_hello_roundtrip` ("Kitchen", on_usb 1 → encode → decode equal; encoded length 12+1+7+1 = 21); `test_audio_roundtrip` (pcm ramp −32768…; length 12+2+640 = 654); `test_header_bytes` (first bytes `50 49 01 04`, sender 0x11223344 at offset 4 as `44 33 22 11`); `test_reject_bad_magic`, `test_reject_version_2`, `test_reject_unknown_type_7`, `test_reject_truncated` (each prefix length 0…653 of a valid AUDIO → `PI_E_SHORT` or `PI_E_LEN`, never OK), `test_reject_payload_len_mismatch`, `test_reject_name_len_0_and_16` (`PI_E_NAME`), `test_encode_cap_too_small_returns_0`.
- [ ] **Step 2:** Run host tests. Expected: FAIL.
- [ ] **Step 3:** Implement `protocol.c` with explicit byte packing (no struct casts).
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `"firmware: wire protocol"`.

### Task 12: Peers and jitter buffer

**Files:** Create `pi_core/include/pi_core/{peers.h,jitter.h}`, `src/{peers.c,jitter.c}`, `test_host/{test_peers.c,test_jitter.c}`

**Interfaces:**
```c
/* peers.h */
#define PEERS_MAX 16
#define PEER_TIMEOUT_MS 120000u
typedef struct { uint32_t id; char name[PI_NAME_MAX + 1]; uint32_t last_seen_ms; bool on_usb; } peer_t;
typedef struct { peer_t p[PEERS_MAX]; size_t n; } peers_t;
void          peers_init(peers_t *t);
bool          peers_seen(peers_t *t, uint32_t id, const char *name, bool on_usb, uint32_t now_ms); /* true if new or renamed */
size_t        peers_expire(peers_t *t, uint32_t now_ms);   /* removes entries with (now - last_seen) > timeout; wrap-safe */
size_t        peers_sorted(const peers_t *t, const peer_t **out, size_t cap); /* case-insensitive ASCII by name, ties by id */
const peer_t *peers_find(const peers_t *t, uint32_t id);
/* jitter.h */
#define JB_SLOTS 64
#define JB_START_FRAMES 3
typedef struct { /* implementer-defined fields */ } jb_t;
void jb_reset(jb_t *jb);
void jb_push(jb_t *jb, uint16_t seq, const int16_t pcm[PI_FRAME_SAMPLES]); /* drops duplicates, frames already played, and frames ≥ JB_SLOTS ahead */
bool jb_pop(jb_t *jb, int16_t out[PI_FRAME_SAMPLES]); /* false until JB_START_FRAMES buffered; then true every call, zeros for a missing frame */
```
When the table is full, `peers_seen` replaces the entry with the oldest `last_seen_ms`.

- [ ] **Step 1: Write the failing tests:** peers — `test_add_and_find`, `test_rename_returns_true`, `test_sorted_case_insensitive` ("attic","Kitchen","bath" → attic, bath, Kitchen), `test_expiry_after_timeout` (seen at 0; expire at 120000 keeps; at 120001 removes), `test_expiry_across_millis_wrap` (seen at 0xFFFFFF00, now = 0x00000100 → kept), `test_full_table_replaces_oldest`. Jitter — `test_priming` (2 pushes → pop false; 3rd → true and returns seq 0), `test_in_order`, `test_reorder` (push 0,2,1 → pops 0,1,2), `test_loss_gives_silence` (push 0,1,3 → pops 0,1,zeros,3), `test_duplicate_ignored`, `test_late_frame_dropped`, `test_seq_wraparound` (start at 65534 → pops 65534, 65535, 0, 1), `test_burst_of_backlog_frames_buffered` (push 15 frames at once → 15 pops return them in order).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement both.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `"firmware: peer table and jitter buffer"`.

### Task 13: Call flow

**Files:** Create `pi_core/include/pi_core/callflow.h`, `src/callflow.c`, `test_host/test_callflow.c`

**Interfaces:**
```c
#define CF_RETRY_MS 100u
#define CF_GIVEUP_MS 1000u
#define CF_BACKLOG_FRAMES 50
#define CF_RX_TIMEOUT_MS 1000u
#define CF_MAX_TARGETS PEERS_MAX
typedef enum { CFE_CONNECTED, CFE_NO_ANSWER, CFE_BUSY, CFE_CALL_IN, CFE_AUDIO, CFE_CALL_END } cf_event_t;
typedef void (*cf_send_fn)(void *ctx, uint32_t to, const pi_msg_t *m);
typedef void (*cf_event_fn)(void *ctx, cf_event_t ev, uint32_t peer, const pi_msg_t *m); /* m non-NULL only for CFE_AUDIO */
typedef struct { /* implementer-defined fields */ } cf_t;
void cf_init(cf_t *cf, uint32_t self_id, cf_send_fn send, cf_event_fn on_event, void *ctx);
void cf_talk_start(cf_t *cf, const uint32_t *targets, size_t n, uint32_t now_ms);
void cf_talk_audio(cf_t *cf, const int16_t pcm[PI_FRAME_SAMPLES], uint32_t now_ms);
void cf_talk_stop(cf_t *cf, uint32_t now_ms);
void cf_on_msg(cf_t *cf, uint32_t from, const pi_msg_t *m, uint32_t now_ms);
void cf_tick(cf_t *cf, uint32_t now_ms);
bool cf_busy(const cf_t *cf);
```
Rules: `cf_talk_start` picks a new call_id and sends CALL_START to each target at 0, 100, …, 900 ms until that target ACKs or BUSYs; at 1000 ms an unanswered target gets `CFE_NO_ANSWER`. Audio frames go into a ring of the last 50 frames; each ACKed target first receives every retained frame from the start of the call, then live frames. `cf_talk_stop` sends CALL_END to every target that ACKed or is still pending. As receiver: CALL_START while idle → ACK + `CFE_CALL_IN`; a repeated CALL_START with the same caller and call_id → ACK again, no second event; CALL_START while talking or receiving another call → BUSY. AUDIO from the current caller and call_id → `CFE_AUDIO`; CALL_END or 1000 ms without audio → `CFE_CALL_END`.

- [ ] **Step 1: Write the failing tests** (`test_callflow.c`, using recording send/event callbacks): `test_call_start_retries` (no ACK: exactly 10 CALL_STARTs, at 0, 100, …, 900 ms); `test_no_answer_after_giveup` (no ACK: `CFE_NO_ANSWER` for that target at 1000 ms, none before, and `cf_talk_stop` afterwards leaves `cf_busy()==false`); `test_ack_connects`; `test_backlog_delivered_after_late_ack` (5 frames before ACK at 250 ms → target receives frames seq 0–4 in order right after the ACK, then live frame 5); `test_everyone_with_one_dead_peer` (3 targets, 2 ACK → both get all frames, third gets `CFE_NO_ANSWER`, stop sends END to all three); `test_receive_flow` (CALL_START → ACK sent + `CFE_CALL_IN`; AUDIO → `CFE_AUDIO`; END → `CFE_CALL_END`); `test_duplicate_call_start_reacked_once`; `test_busy_when_receiving_other`; `test_rx_timeout_ends_call`; `test_glare_both_busy_then_idle` (two `cf_t` wired to each other both start at t = 0 → both see `CFE_BUSY`; after `cf_talk_stop` both `cf_busy()==false` and a new call from one succeeds).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `"firmware: call flow"`.

### Task 14: Battery, volume, setup form

**Files:** Create `pi_core/include/pi_core/{battery.h,volume.h,setup_form.h}`, `src/{battery.c,volume.c,setup_form.c}`, `test_host/{test_battery.c,test_volume.c,test_setup_form.c}`

**Interfaces:**
```c
/* battery.h */
#define BATTERY_CRITICAL_MV 3450
#define BATTERY_LOW_PCT 10
int battery_mv_from_adc(int adc_mv);  /* divider 1 MΩ / 1 MΩ: returns adc_mv * 2 */
int battery_percent(int mv);          /* piecewise-linear, integer floor, clamped 0..100 */
/* table: 3400→0, 3500→5, 3600→12, 3700→30, 3750→42, 3800→55, 3900→70, 4000→82, 4100→92, 4200→100 */
/* volume.h */
#define VOLUME_MAX 10
#define VOLUME_DEFAULT 6
void volume_apply(int16_t *pcm, size_t n, int level); /* Q8 gains {0,16,23,32,45,64,91,128,181,256,362}, saturating */
/* setup_form.h */
typedef struct { char ssid[33]; char pass[65]; char name[PI_NAME_MAX + 1]; } setup_form_t;
typedef enum { FORM_OK, FORM_E_SSID, FORM_E_PASS, FORM_E_NAME } form_err_t;
form_err_t setup_form_parse(const char *body, setup_form_t *out); /* x-www-form-urlencoded fields ssid, pass, name */
const char *setup_form_error_text(form_err_t e);                    /* user-facing message for the setup page */
```
Form rules: SSID 1–32 bytes after decoding; password empty or 8–63 bytes; name trimmed of spaces, 1–15 bytes, no control characters; unknown fields ignored; field order free.

- [ ] **Step 1: Write the failing tests:** battery — `test_endpoints` (3400→0, 4200→100), `test_clamps` (3000→0, 4350→100), `test_interpolates` (3850→62, 3725→36), `test_adc_divider` (2000→4000). Volume — `test_unity_at_8`, `test_mute_at_0`, `test_saturates_at_10` (30000→32767, −30000→−32768), `test_half_at_5` (1000→250). Setup form — `test_basic`, `test_escaped_specials` (`pass=a%26b%3Dc%2Bd+e%25` → `a&b=c+d e%`), `test_utf8_name` (`name=K%C3%BCche` → "Küche"; emoji `%F0%9F%8F%A0` accepted if total ≤ 15 bytes), `test_name_trimmed`, `test_name_too_long_rejected` (16 bytes → `FORM_E_NAME`, and the error text mentions 15), `test_short_password_rejected` (7 bytes → `FORM_E_PASS`), `test_open_network_allowed` (empty pass OK), `test_missing_ssid`, `test_bad_percent_escape_rejected` (`%G1` → error, not a crash).
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `"firmware: battery, volume and setup form logic"`.

### Task 15: UI state machine

**Files:** Create `pi_core/include/pi_core/ui.h`, `src/ui.c`, `test_host/test_ui.c`

**Interfaces:**
```c
#define UI_SCREEN_TIMEOUT_MS 10000u   /* battery: screen off */
#define UI_DIM_TIMEOUT_MS    30000u   /* USB: screen dims, stays on */
#define UI_VOLUME_TIMEOUT_MS  5000u
#define UI_REPLY_WINDOW_MS   30000u
#define UI_LONG_PRESS_MS     10000u
typedef enum { UI_DARK, UI_BROWSE, UI_VOLUME, UI_TALK, UI_RECEIVE, UI_REPLY, UI_SETUP, UI_CHARGE_ME } ui_state_t;
typedef enum { EV_TURN, EV_PRESS, EV_LONG_PRESS, EV_KEY_DOWN, EV_KEY_UP, EV_CALL_IN, EV_CALL_END,
               EV_NO_ANSWER, EV_BUSY, EV_TICK, EV_BATTERY_CRITICAL, EV_USB } ui_ev_type_t;
typedef struct { ui_ev_type_t type; int32_t steps; uint32_t peer; bool usb; uint32_t now_ms; } ui_event_t;
typedef struct { bool screen_on, screen_dim, start_talk, stop_talk, enter_setup, deep_sleep, save_volume, save_target;
                 uint32_t talk_target; } ui_actions_t;
typedef struct { ui_state_t state; int volume; uint32_t target, last_used, reply_to, last_input_ms, state_since_ms;
                 bool usb; char banner[24]; } ui_t;   /* banner: "No answer", "Busy", "" */
void     ui_init(ui_t *ui, int volume, uint32_t last_target, bool usb, uint32_t now_ms);
void     ui_step(ui_t *ui, const peers_t *peers, const ui_event_t *ev, ui_actions_t *out);
size_t   ui_targets(const ui_t *ui, const peers_t *peers, uint32_t *ids, size_t cap); /* sorted peers then PI_ID_EVERYONE */
```
Rules: target list = `peers_sorted` then Everyone. In DARK, the first EV_TURN only wakes (no move); in BROWSE, EV_TURN moves by `steps` with wrap. EV_PRESS toggles BROWSE/DARK ↔ VOLUME; EV_TURN in VOLUME changes volume (clamped 0–10) and sets `save_volume`; VOLUME returns to BROWSE after 5 s without input. BROWSE → DARK after 10 s idle on battery, and the target reverts to `last_used`; on USB the screen dims after 30 s instead. EV_KEY_DOWN starts talk to `reply_to` in REPLY, else to `target` (in DARK: `last_used`); sets `last_used` and `save_target`; EV_KEY_UP → `stop_talk`, BROWSE. EV_CALL_IN (not while talking) → RECEIVE with `reply_to = peer`; EV_CALL_END → REPLY for 30 s, then BROWSE. EV_NO_ANSWER/EV_BUSY set the banner for 3 s. EV_LONG_PRESS → SETUP + `enter_setup`. EV_BATTERY_CRITICAL on battery → CHARGE_ME + `deep_sleep`. If `target` is no longer in the peer table, it becomes Everyone.

- [ ] **Step 1: Write the failing tests:** `test_first_turn_only_wakes`, `test_turn_scrolls_and_wraps` (peers A, B → A, B, Everyone, A), `test_everyone_is_last`, `test_press_volume_mode_and_timeout`, `test_volume_clamped`, `test_dark_after_timeout_reverts_target`, `test_usb_dims_instead_of_dark`, `test_key_in_dark_talks_to_last_used`, `test_reply_window_targets_caller` (and expires after 30 s), `test_call_in_ignored_while_talking`, `test_no_answer_banner`, `test_long_press_enters_setup`, `test_battery_critical_deep_sleep_only_on_battery`, `test_target_offline_falls_back_to_everyone`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit** `"firmware: UI state machine"`.

### Task 16: Board drivers

**Files:** Create `firmware/components/pi_board/{CMakeLists.txt, include/pi_board/{power.h,input.h,audio.h,display.h}, src/{power.c,input.c,audio.c,display.c,chime.c}}` (`pins.h` exists from Task 3)

**Interfaces:**
```c
/* power.h */ void power_init(void); int power_battery_mv(void); bool power_usb_present(void);
              bool power_charging(void); bool power_charged(void);
              void power_oled(bool on); void power_mic(bool on); void power_amp(bool on);
              void power_set_mode_usb(bool usb);  /* usb: no light sleep, Wi-Fi PS off; battery: auto light sleep + PS on */
              void power_deep_sleep(void);        /* EXT1 wake on TALK_KEY low or VBUS_SENSE high */
/* input.h */ typedef void (*input_cb_t)(const ui_event_t *ev); void input_init(input_cb_t cb); /* EV_TURN, EV_PRESS, EV_LONG_PRESS, EV_KEY_DOWN/UP; debounce 20 ms; long press 10 s */
/* audio.h */ void audio_init(void); void audio_play_frame(const int16_t pcm[PI_FRAME_SAMPLES]); /* duplicated to L/R */
              bool audio_mic_frame(int16_t out[PI_FRAME_SAMPLES]); /* 32-bit I2S slots → int16 */
              void audio_chime(int volume);
/* display.h */ void display_init(void); void display_render(const ui_t *ui, const peers_t *peers, int battery_pct,
                bool charging, bool wifi_ok, const char *self_name); void display_setup_screen(const char *ap_ssid);
                void display_selftest(int enc, bool key, int mic_level);
```
Notes: encoder via PCNT with glitch filter, plus GPIO light-sleep wake (low level) on ENC_A, ENC_B, ENC_SW, TALK_KEY, re-armed after release; I2S0 TX 16 kHz stereo 16-bit to the amp with AMP_CTRL high only while playing; I2S1 RX 16 kHz 32-bit left slot from the mic; display through `esp_lcd` SSD1306 (128 × 64, I2C 400 kHz, new `i2c_master` driver) + `esp_lvgl_port`, UNSCII fonts, white-on-black only. Screens: top line own name + Wi-Fi + battery % (charging mark when `power_charging()`; "LOW" when below `BATTERY_LOW_PCT`); body shows the browsed target ("> Kitchen"), "VOL ███░░" in volume mode, "TALK > Kitchen", "From: Kitchen", the banner ("No answer" / "Busy"), and "Charge me" in UI_CHARGE_ME. `pi_board` REQUIRES `pi_core`. The chime is two 120 ms tones (880 Hz, 1320 Hz).

- [ ] **Step 1:** Implement the four drivers against the headers above.
- [ ] **Step 2:** Run `firmware/tools/idf.ps1 -C firmware build`. Expected: build succeeds, no warnings in `pi_board`.
- [ ] **Step 3:** Run the host tests (still PASS).
- [ ] **Step 4: Commit** `"firmware: board drivers"`.

### Task 17: Networking and provisioning

**Files:** Create `firmware/components/pi_net/{CMakeLists.txt, include/pi_net/{wifi.h,link.h,provision.h}, src/{wifi.c,link.c,provision.c,dns_server.c,setup_page.html}}`

**Interfaces:**
```c
/* wifi.h */      bool wifi_has_credentials(void); void wifi_start_sta(void); bool wifi_connected(void);
                  void wifi_power_save(bool on); uint32_t wifi_self_id(void); /* low 32 bits of STA MAC */
/* link.h */      typedef void (*link_rx_fn)(uint32_t from, const pi_msg_t *m);
                  void link_start(const char *self_name, link_rx_fn rx); void link_send(uint32_t to, const pi_msg_t *m);
                  void link_hello_now(void); /* broadcast HELLO; also every 30 s and as unicast reply to a new peer */
/* provision.h */ void provision_start(void); /* SoftAP "paraIntercom-XXXX" (last 2 MAC bytes, hex), open; DNS catch-all → 192.168.4.1; HTTP form; saves ssid/pass/name to NVS namespace "pi" keys "ssid","pass","name"; reboots */
                  const char *provision_ap_ssid(void);
```
`link_send(PI_ID_EVERYONE, …)` is not used (fan-out happens in call flow); unicast to a peer's last source IP:47800. The setup page is plain HTML, black background, white monospace text, shows `setup_form_error_text` on invalid input.

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Build. Expected: succeeds.
- [ ] **Step 3: Commit** `"firmware: Wi-Fi, link and provisioning"`.

### Task 18: Application wiring and self-test

**Files:** Modify `firmware/main/app_main.c`; create `firmware/main/app.c`, `firmware/main/app.h`

**Interfaces:**
- Consumes all of the above. Produces the running app: NVS init → `power_init` → if TALK_KEY held at boot → self-test screen (encoder count, key state, mic level bar with mic powered, beep on key) → else if no credentials → `provision_start` + `display_setup_screen` → else Wi-Fi STA + `link_start` + tasks: input → UI queue; UI task runs `ui_step` on events and a 100 ms `EV_TICK`, executes actions (talk start/stop via `cf_talk_*`, screen power, volume/target to NVS keys "vol","target"); mic task (while talking: `audio_mic_frame` → `cf_talk_audio`); speaker task (while receiving: on `CFE_CALL_IN` play chime, then every 20 ms `jb_pop` → `volume_apply` → `audio_play_frame`); link RX → `peers_seen` for HELLO else `cf_on_msg`; 1 s housekeeping: `peers_expire`, `cf_tick` (also driven every 20 ms while a call is active), battery check (EV_BATTERY_CRITICAL), USB check (EV_USB + `power_set_mode_usb`). Power-save is suspended (PM lock + `wifi_power_save(false)`) from `cf_busy()` true until 2 s after it turns false.

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Build. Expected: succeeds; record the app size (must fit in 3 MB OTA slot).
- [ ] **Step 3:** Run the host tests. Expected: all PASS.
- [ ] **Step 4: Commit** `"firmware: application wiring and self-test"`.

---

## Phase 4 — Documentation and publishing

### Task 19: Docs, full verification, push

**Files:** Create `docs/assembly.md`, `docs/setup.md`, `tools/verify_all.py`; modify `README.md`

**Interfaces:**
- Produces: `python tools/verify_all.py` runs `pytest` (all), the firmware host tests, `idf.py build`, ERC, DRC, and `case/build.py`, printing one PASS/FAIL line each and exiting non-zero on any failure.

- [ ] **Step 1:** Write `docs/assembly.md`: tools needed, soldering order (power section first: TP4056, DW01A, FS8205A, Q1, D1, LDO, passives → measure VSYS/3V3 at the test pads with a bench supply/USB before inserting a cell → ESP32 module (ground pad from the back) → USB ESD, buttons → flash a test build over USB → audio amp, gates, connectors → hot-swap socket), the bring-up checklist with expected readings (VBUS 5.0 V, VSYS ≈ 4.7 V on USB, 3V3 3.30 ± 0.1 V, standby current target ≤ 5 mA on battery), wiring each cable by module pin labels (table per connector), 18650 safety notes, and case assembly (heat-set inserts, speaker clamp, gaskets).
- [ ] **Step 2:** Write `docs/setup.md`: first-time setup from a phone, renaming a unit (long-press 10 s), router checklist (2.4 GHz on, units on the main network, client/AP isolation off), troubleshooting ("No answer", "Busy", battery).
- [ ] **Step 3:** Finish `README.md`: what it is, renders (case and PCB), repo layout, how to regenerate everything, how to build/flash firmware, BOM link, licence.
- [ ] **Step 4:** Implement and run `python tools/verify_all.py`. Expected: every line PASS.
- [ ] **Step 5: Commit** `"docs: assembly, setup, README; verify script"`.
- [ ] **Step 6:** `git push -u origin main` (Git Credential Manager may ask the owner to sign in to GitHub in a browser). Expected: push succeeds; report the commit hash and the list of BOM rows marked `verify`.
