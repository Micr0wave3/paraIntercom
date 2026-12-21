# paraIntercom case

A wall-hung "data slate": black body, light-grey nameplate band and eye
bezel, HAL-style speaker grille, flush knurled knob in the top-right corner
and an MX key below the eye. 100 × 165 × 40 mm (41.5 mm at the band).

<p align="center"><img src="renders/hero.png" alt="front three-quarter view" width="420"></p>

| Front | Back | Exploded |
|---|---|---|
| ![front](renders/front.png) | ![back](renders/back.png) | ![exploded](renders/exploded.png) |

## Parts (per unit)

Every part prints **face down, without supports**, and fits a 180 × 180 mm
bed. The STLs in `stl/` are already in print orientation: open them and
slice, no rotating needed.

| STL | Colour | Notes |
|---|---|---|
| `front_shell.stl` | black | the big one: face, walls, all mounts. 4 walls / 4 top & bottom layers |
| `back_cover.stl` | black | outer face on the bed |
| `nameplate.stl` | light grey | engraved "paraIntercom" faces the bed; 2 locating pins on top |
| `bezel.stl` | light grey (or silver) | |
| `lens.stl` | mid grey | |
| `knob.stl` | black | knurled rim, D hole for the encoder shaft |
| `speaker_clamp.stl` | black | |

Suggested settings: PLA or PETG, 0.4 mm nozzle, 0.2 mm layers (0.12 mm for
the knob, lens and bezel looks better), 3 perimeters, 20 % infill, **no
supports**, no brim. Turn on elephant-foot compensation (about 0.2 mm) so
the bezel drops into its groove; the outer front edges already have a
0.6 mm chamfer that hides first-layer squish. A textured or satin bed sheet
gives the front a nice finish.

How it stays support-free: the whole front of the shell is one flat plane on
the bed (the nameplate band is a separate plate glued on top, not set into a
recess), every internal ledge is a 45° slope, and what is left are short
bridges: the keyhole hoods in the back cover (8.6 mm), the lens pocket floor
(9 mm round), the encoder floor and the bezel groove (3–5 mm). Slicers bridge
these without help. `python case/tools/printability.py` lists every
downward-facing surface of every STL with its widest unsupported span, and
the test suite fails if any part has one over 10 mm.

Without a multi-colour printer the colours come from separate parts: print
the band and bezel in light grey, the lens in mid grey, everything else in
black.

## Bought parts

See [`../hardware/bom/bom.md`](../hardware/bom/bom.md). Case fasteners:
8 × M3 × 4 × 4.2 mm heat-set inserts, 4 × M3 × 6 (PCB), 4 × M3 × 8 (back
cover), 9 × M2 × 4 self-tappers (OLED 4, mic 2, speaker clamp 3), a scrap of
1.5–2 mm adhesive foam for the mic gasket, CA glue or thin double-sided tape
for the band, bezel and lens.

## Assembly

1. **Inserts.** Press the 8 heat-set inserts in with a soldering iron:
   4 in the PCB bosses on the inside of the face, 4 in the bosses at the back
   rim of the walls.
2. **Speaker.** Lay the speaker face down behind the grille and screw the
   clamp ring over its flange (3 × M2 × 4). Solder its leads to the 2-pin PH
   cable.
3. **OLED.** Screw the module to the 4 bosses behind the window, pin header
   at the bottom (toward the PCB), with M2 × 4 screws.
4. **Mic.** Cut a foam ring (hole over the mic port), stick it round the mic
   hole, press the mic board onto it with its port over the hole, and clamp
   it with two M2 × 4 screws whose heads overlap the board's edge.
5. **Encoder and knob.** Push the EC11's bushing through the floor in the
   corner from behind, tighten its nut from the front through the knob
   pocket (a 10 mm nut driver fits), then press the knob onto the shaft with
   the groove pointing up.
6. **USB-C breakout.** Push the receptacle into its hole in the bottom wall
   from inside (the board below the receptacle, toward the back) and fix it
   with a drop of hot glue or epoxy. The back cover's backstop sits behind
   the board's inner edge and takes the plug-in force.
7. **PCB.** Plug in the cables (OLED, ENC, MIC on top, SPK beside the
   speaker, USB on the back), then screw the PCB to its bosses, components
   toward the face, with 4 × M3 × 6. The speaker passes through the round
   cut-out.
8. **Front pieces.** Glue the nameplate band onto the face across the top
   (its two pins drop into the holes in the face and line it up, its edges
   flush with the sides), the bezel into its ring groove and the lens into
   the grille centre.
9. **Battery and back.** Fit the 18650 (+ toward the top, as engraved on the
   cover) and screw the back cover on with 4 × M3 × 8.
10. **Wall.** Two screws one above the other, **90 mm apart** (use a level
    or plumb line), shank ≤ 3.5 mm, head Ø ≤ 7.5 mm, the head's underside
    2.7–3 mm off the wall (the cover is 2.5 mm thick, 3 mm of head room).
    Hang the unit over both heads and let it drop into the slots.

## Measure your modules

Bought modules vary. Before printing, measure yours with calipers and set
the values in [`src/params.scad`](src/params.scad) (section "bought modules"),
then run `python case/build.py` again:

- `OLED_MOD`, `OLED_AA`, `OLED_AA_OFF`, `OLED_HOLES`, `OLED_GLASS_T`: OLED
  board size, active area, its offset from the board centre (module mounted
  pins-down), mounting-hole spacing, glass thickness.
- `MIC_MOD_D`: round mic board diameter.
- `USB_MOD`, `USB_RECEPT`: breakout board size and receptacle size.
- `ENC_*`: encoder shaft length (from the bushing seat), shaft diameter
  and flat, nut size.
- `SPK_*`: speaker frame diameter, depth and flange thickness.

## Building the files

```
python case/build.py
```

regenerates `src/board.scad` from the PCB (`hardware/mech/board.json`),
`stl/*.stl` and `renders/*.png` (OpenSCAD 2021.01 for the meshes, then a
small numpy renderer in `tools/studio.py` for the shaded views; a couple of
minutes). The
clearance checks live in `src/assembly.scad` (`CHECK` modes) and run with
the test suite: `python -m pytest tests/case`.
