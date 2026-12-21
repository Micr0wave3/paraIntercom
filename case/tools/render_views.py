"""Colour renders of the case assembly.

    python case/tools/render_views.py [front back exploded]

Each printed part is CGAL-rendered in place to case/build/inplace/<part>.stl,
then assembly.scad imports those meshes (STL_DIR) and OpenSCAD previews the
scene with colours: previewing the CSG directly mis-draws cuts that reach
into a neighbouring part, and --render drops colours.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import scad  # noqa: E402

SRC = os.path.join(ROOT, "case", "src")
ASSEMBLY = os.path.join(SRC, "assembly.scad")
INPLACE = os.path.join(ROOT, "case", "build", "inplace")
RENDERS = os.path.join(ROOT, "case", "renders")
PARTS = ["front_shell", "nameplate", "bezel", "lens", "knob", "speaker_clamp", "back_cover"]
# OpenSCAD gimbal camera rotations (case frame: X right, Y down, Z into the case)
VIEWS = {
    "front": {"rot": "180,0,0", "explode": 0},          # seen from the front (-Z)
    "back": {"rot": "20,0,195", "explode": 0},          # from behind (+Z), tilted for shading
    "exploded": {"rot": "235,0,25", "explode": 30},     # front-left, parts pulled apart
}


def inplace_stls(parts=PARTS):
    os.makedirs(INPLACE, exist_ok=True)
    for part in parts:
        out = os.path.join(INPLACE, part + ".stl")
        scad.render(ASSEMBLY, out, {"PART": part})
        scad.write_stl(out, scad.read_triangles(out))   # canonical order: reproducible renders


def render_view(name, out_dir=RENDERS):
    view = VIEWS[name]
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, name + ".png")
    scad.render(ASSEMBLY, out, {"STL_DIR": INPLACE.replace("\\", "/"), "EXPLODE": view["explode"]},
                extra_args=["--imgsize=1200,1800", "--colorscheme=Tomorrow", "--projection=o",
                            "--camera=0,0,0,%s,500" % view["rot"], "--viewall", "--autocenter"])
    return out


def main(views):
    inplace_stls()
    for name in views:
        print("wrote", os.path.relpath(render_view(name), ROOT))


if __name__ == "__main__":
    main(sys.argv[1:] or ["front"])
