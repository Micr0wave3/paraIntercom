# paraIntercom

A hand-solderable Wi-Fi push-to-talk intercom. Each unit has an ESP32-S3, a
microphone, a speaker, a small OLED, a rotary knob and one talk key. Units
find each other on the home Wi-Fi and talk directly over UDP, with no cloud,
internet or phone app needed. Everything here is generated from source: the
KiCad 10 schematic and 2-layer PCB, the BOM, a parametric OpenSCAD case and
the ESP-IDF firmware.

## Repository layout

```
README.md                 overview, photos/renders later, quick start
LICENSE                   MIT
docs/
  superpowers/specs/      design spec and approved case mockup
  superpowers/plans/      implementation plan
  assembly.md             soldering order, bring-up checklist
  setup.md                first-time unit setup from a phone
hardware/
  kicad/                  KiCad 10 project (schematic, PCB, project libs)
  fab/                    Gerbers + drill (zip for JLCPCB/PCBWay), PDF schematic
  bom/                    BOM (CSV + Markdown), qty per unit and for 6 units
case/
  src/                    parametric source (OpenSCAD)
  stl/                    exported printable parts
firmware/                 ESP-IDF project
tools/                    build and check scripts (check_env.py locates tools)
tests/                    Python tests for the tooling
```

Parts of this tree are filled in by later tasks.
