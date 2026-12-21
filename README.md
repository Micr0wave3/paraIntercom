# paraIntercom

A hand-solderable Wi-Fi push-to-talk intercom. Each unit has an ESP32-S3, a
microphone, a speaker, a small OLED, a rotary knob and one talk key. Units
find each other on the home Wi-Fi and talk directly over UDP, with no cloud,
internet or phone app needed. Everything here is generated from source: the
KiCad 10 schematic and 2-layer PCB, the BOM, a parametric OpenSCAD case and
the ESP-IDF firmware.

<p align="center"><img src="case/renders/hero.png" alt="paraIntercom, front three-quarter view" width="440"></p>

| Front | Back | Exploded |
|-------|------|----------|
| ![Front of the case](case/renders/front.png) | ![Back of the case, keyhole slots and USB-C](case/renders/back.png) | ![Exploded case from behind](case/renders/exploded.png) |

| PCB top | PCB bottom |
|---------|------------|
| ![PCB top](hardware/fab/render-top.png) | ![PCB bottom](hardware/fab/render-bottom.png) |

> **Status:** the design, files and firmware are complete and every
> automated check passes, but no unit has been built yet. Build one, run
> the bring-up checklist in [docs/assembly.md](docs/assembly.md), then order
> parts for the rest.

## What it does

- Up to 16 units on one home Wi-Fi (designed for 6). Turn the knob to pick
  a unit by name or **Everyone**, hold the talk key and speak.
- Incoming calls chime and play at once; a 30-second reply window presets
  the knob to the caller. "No answer" and "Busy" are shown when they apply.
- Runs from an 18650 cell for weeks (the screen sleeps, the chip light-sleeps
  between Wi-Fi beacons) and charges from USB-C; it can live on USB.
- First-time setup from a phone: the unit opens its own Wi-Fi network with a
  setup page (see [docs/setup.md](docs/setup.md)).

## Documents

- [docs/assembly.md](docs/assembly.md): soldering order, bring-up
  checklist, module wiring tables, 18650 safety, case assembly.
- [docs/setup.md](docs/setup.md): setting up units, using them, router
  checklist, troubleshooting.
- [hardware/bom/bom.md](hardware/bom/bom.md): bill of materials (per unit
  and for 6 units, LCSC part numbers) and
  [offboard.csv](hardware/bom/offboard.csv) for the modules from AliExpress.
- [hardware/fab/](hardware/fab/): Gerbers and drill files
  (`paraIntercom-gerbers.zip`, upload as-is to JLCPCB or PCBWay: 2 layers,
  1.6 mm, 94 × 100 mm), schematic PDF, STEP model.
- [case/README.md](case/README.md): printing the case, fasteners, assembly.
- [docs/superpowers/specs/](docs/superpowers/specs/): the design spec.

## Repository layout

```
docs/                     assembly and setup guides; design spec and plan
hardware/
  kicad/                  KiCad 10 project (generated schematic and PCB)
  tools/                  generators: circuit.py is the circuit's source
  fab/                    Gerbers + drill (zip), schematic PDF, STEP, renders
  bom/                    BOM (CSV + Markdown), off-board modules
  mech/                   board geometry for the case (board.json)
case/
  src/                    parametric OpenSCAD source (params.scad: sizes)
  stl/                    printable parts, in print orientation
  renders/                hero, front, back and exploded views
firmware/                 ESP-IDF project
  components/pi_core/     protocol, call flow, UI logic (host-tested)
  components/pi_board/    drivers: power, knob/key, audio, display
  components/pi_net/      Wi-Fi, UDP link, setup portal
  test_host/              host tests for pi_core (zig cc)
tools/                    check_env.py (finds the tools), verify_all.py
tests/                    Python tests for the hardware and case outputs
```

## Regenerating everything

Tools: KiCad 10, Freerouting 2.6 (Java), OpenSCAD 2021.01, ESP-IDF 5.5,
Python 3 with pytest, and zig (host tests). `python tools/check_env.py`
reports what it finds and how to install what is missing.

```
python hardware/tools/gen_schematic.py      # schematic, project, firmware pins.h
"C:\Program Files\KiCad\10.0\bin\python.exe" hardware/tools/gen_pcb.py
python hardware/tools/route.py              # Freerouting, then zone fill
python hardware/tools/export_fab.py         # Gerbers, PDF, STEP, renders, board.json
python hardware/tools/make_bom.py           # bom.csv, bom.md
python case/build.py                        # case STLs and renders
python tools/verify_all.py                  # every check, one PASS/FAIL line each
```

`verify_all.py` runs the Python tests, the firmware host tests, the firmware
build, KiCad ERC and DRC, and the case build.

## Firmware

Build and flash over the unit's USB-C port (native USB, no adapter needed):

```
firmware\tools\idf.ps1 -C firmware build
firmware\tools\idf.ps1 -C firmware -p COM5 flash monitor
```

`idf.ps1` loads ESP-IDF and runs `idf.py`; elsewhere run `idf.py` directly
in an ESP-IDF shell. If the port does not appear, hold BOOT, tap RESET,
release BOOT and flash again. Host tests for the logic:
`python firmware/test_host/run_tests.py`.

Hold the talk key while powering on for the self-test screen (knob count,
key state, mic level, chime on each key press).

## Licence

MIT, see [LICENSE](LICENSE).
