"""Renders of the case assembly for the READMEs (hero = front three-quarter).

    python case/tools/render_views.py [hero front back exploded]

Each printed part (and each display-only model: keycap, OLED, PCB, battery,
speaker, USB breakout) is CGAL-rendered in place to
case/build/inplace/<part>.stl, then studio.py shades the scene.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

import scad  # noqa: E402
import studio  # noqa: E402
from studio import Material  # noqa: E402

SRC = os.path.join(ROOT, "case", "src")
ASSEMBLY = os.path.join(SRC, "assembly.scad")
INPLACE = os.path.join(ROOT, "case", "build", "inplace")
RENDERS = os.path.join(ROOT, "case", "renders")
PARTS = ["front_shell", "nameplate", "bezel", "lens", "knob", "speaker_clamp", "back_cover"]
DISPLAY = ["keycap", "oled_glass", "oled_text", "oled_text_dim", "pcb", "pcb_front", "pcb_back",
           "battery", "usb_breakout", "speaker"]

BLACK = Material("#2a2b2e", spec=0.30, shine=30)       # satin black PLA under studio light
LOOK = {   # part: material, explode factor along Z (case frame: + = toward the back)
    "front_shell": (BLACK, 0),
    "nameplate": (Material("#b9bcc0", spec=0.20, shine=25), -1),
    "bezel": (Material("#c8cacc", spec=0.45, shine=60), -1),
    "lens": (Material("#5f6266", spec=0.6, shine=90), -1.5),
    "knob": (Material("#1f2023", spec=0.30, shine=30), -1.5),
    "speaker_clamp": (Material("#303134", spec=0.2, shine=20), 0.5),
    "back_cover": (BLACK, 2.5),
    "keycap": (Material("#3a3b3e", spec=0.25, shine=20), -1),
    "oled_glass": (Material("#06090b", spec=0.9, shine=120), 0),
    "oled_text": (Material("#e8eef0", emissive=True), 0),
    "oled_text_dim": (Material("#8a9094", emissive=True), 0),
    "pcb": (Material("#1f6f43", spec=0.35, shine=40), 1),
    "pcb_front": (Material("#33363b", spec=0.2, shine=20), 1),
    "pcb_back": (Material("#33363b", spec=0.2, shine=20), 1),
    "battery": (Material("#4a4f55", spec=0.3, shine=30), 1.5),
    "usb_breakout": (Material("#2a4a7a", spec=0.3, shine=30), 1.5),
    "speaker": (Material("#222326", spec=0.2, shine=20), 0.5),
}
# azimuth: 0 = from the front, + = from the right; elevation: + = from above
VIEWS = {
    "hero": {"az": -32, "el": 16, "explode": 0, "parts": PARTS + DISPLAY[:4]},
    "front": {"az": 0, "el": 0, "explode": 0, "parts": PARTS + DISPLAY[:4]},
    "back": {"az": 148, "el": -22, "explode": 0, "parts": PARTS + DISPLAY[:4]},
    "exploded": {"az": -125, "el": 24, "explode": 34, "parts": PARTS + DISPLAY},   # from behind
}


def inplace_stls(parts=PARTS + DISPLAY):
    os.makedirs(INPLACE, exist_ok=True)
    for part in parts:
        out = os.path.join(INPLACE, part + ".stl")
        scad.render(ASSEMBLY, out, {"PART": part})
        scad.write_stl(out, scad.read_triangles(out))   # canonical order: reproducible renders


def render_view(name, out_dir=RENDERS):
    view = VIEWS[name]
    meshes = []
    for part in view["parts"]:
        material, factor = LOOK[part]
        tris = scad.read_triangles(os.path.join(INPLACE, part + ".stl"))
        dz = factor * view["explode"]
        tris = [[(x, y, z + dz) for x, y, z in tri] for tri in tris]
        meshes.append((studio.case_to_scene(tris), material))
    os.makedirs(out_dir, exist_ok=True)
    return studio.render(meshes, os.path.join(out_dir, name + ".png"),
                         azimuth=view["az"], elevation=view["el"])


def main(views):
    inplace_stls()
    for name in views:
        print("wrote", os.path.relpath(render_view(name), ROOT))


if __name__ == "__main__":
    main(sys.argv[1:] or list(VIEWS))
