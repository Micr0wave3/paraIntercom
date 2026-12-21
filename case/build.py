"""Build the case outputs.

    python case/build.py

1. case/src/board.scad from hardware/mech/board.json
2. every printed part rendered in place (case/build/inplace/<part>.stl)
3. print-ready copies in case/stl/<part>.stl: face down, resting on Z = 0
   (the back cover is turned over so its outer face is on the bed)
4. renders case/renders/front.png, back.png, exploded.png
OpenSCAD 2021.01 renders with CGAL: allow a couple of minutes.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "tools"))

import board_to_scad  # noqa: E402
import render_views  # noqa: E402
import scad  # noqa: E402

STL_DIR = os.path.join(HERE, "stl")
CASE_H, CASE_D = 165, 40          # params.scad: the back cover flips about the case's middle


def print_orientation(part, tris):
    if part == "back_cover":      # turn over about X: outer face (Z = 40) onto the bed
        tris = [[(x, CASE_H - y, CASE_D - z) for x, y, z in tri] for tri in tris]
    zmin = min(p[2] for tri in tris for p in tri)
    return [[(x, y, z - zmin) for x, y, z in tri] for tri in tris]


def main():
    board_to_scad.main()
    render_views.inplace_stls()
    os.makedirs(STL_DIR, exist_ok=True)
    for part in render_views.PARTS:
        tris = scad.read_triangles(os.path.join(render_views.INPLACE, part + ".stl"))
        out = os.path.join(STL_DIR, part + ".stl")
        scad.write_stl(out, print_orientation(part, tris))
        print("wrote", os.path.relpath(out, ROOT))
    for view in render_views.VIEWS:
        print("wrote", os.path.relpath(render_views.render_view(view), ROOT))


if __name__ == "__main__":
    main()
