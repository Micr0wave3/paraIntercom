"""Back cover, USB-C opening and the case build (STLs + renders)."""
import os
import subprocess
import sys

import pytest

import scad
from test_front import interference_volume

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "case", "src")
STL_DIR = os.path.join(ROOT, "case", "stl")
RENDERS = os.path.join(ROOT, "case", "renders")
PARTS = ["front_shell", "nameplate", "bezel", "lens", "knob", "speaker_clamp", "back_cover"]
BED = 180


def test_back_cover_render_and_bbox(tmp_path):
    out = str(tmp_path / "back_cover.stl")
    scad.render(os.path.join(SRC, "back_cover.scad"), out)
    lo, hi = scad.stl_bbox(out)
    assert -1.0 - 0.01 <= lo[0] <= 0                       # ribs continue on -X
    assert (lo[1], hi[0], hi[1], hi[2]) == pytest.approx((0, 100, 165, 40), abs=0.5)
    # the cover closes Z 32-40; only the USB backstop reaches further forward
    assert lo[2] >= 12.5


@pytest.mark.parametrize("check", ["battery_vs_back_cover", "pcb_back_parts_vs_back_cover", "usb_vs_board",
                                   "back_cover_vs_shell", "usb_vs_case"])
def test_back_cover_clearances(check, tmp_path):
    assert interference_volume(check, tmp_path) < 0.01


def test_usb_opening_aligned(tmp_path):
    # Opening centred at USB_X = 45.5 (Task 4 ruling: the breakout sits at
    # PCB x 35-50), Z = 16: the receptacle passes the wall without touching
    # it, while a frame just 0.1 mm outside the hole's fit does touch it --
    # so the hole is centred on the receptacle within its 0.13 mm fit.
    assert interference_volume("usb_receptacle_vs_shell", tmp_path) < 0.01
    assert interference_volume("usb_frame_vs_shell", tmp_path) > 1


def test_build_outputs():
    result = subprocess.run([sys.executable, os.path.join(ROOT, "case", "build.py")],
                            capture_output=True, text=True, timeout=1800)
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-2000:]
    for part in PARTS:
        path = os.path.join(STL_DIR, part + ".stl")
        assert os.path.getsize(path) > 1000, part
        lo, hi = scad.stl_bbox(path)
        assert all(h - l <= BED for l, h in zip(lo, hi)), part
        assert lo[2] == pytest.approx(0, abs=0.01), part + " is not on the bed"
    for view in ("hero", "front", "back", "exploded"):
        assert os.path.getsize(os.path.join(RENDERS, view + ".png")) > 10000, view


def test_write_stl_is_canonical(tmp_path):
    # CGAL emits the same triangles in a different order on every run; the
    # committed STLs must not change unless the geometry does.
    tris = [[(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 0, 0), (0, 0, 1), (1, 0, 0)],
            [(0, 0, 0), (0, 1, 0), (0, 0, 1)], [(1, 0, 0), (0, 0, 1), (0, 1, 0)]]
    shuffled = [tris[2][1:] + tris[2][:1], tris[0], tris[3][2:] + tris[3][:2], tris[1]]
    a, b = str(tmp_path / "a.stl"), str(tmp_path / "b.stl")
    scad.write_stl(a, tris)
    scad.write_stl(b, shuffled)
    assert open(a, "rb").read() == open(b, "rb").read()
    assert scad.stl_volume(a) == pytest.approx(-1 / 6) or scad.stl_volume(a) == pytest.approx(1 / 6)
    # winding is kept: same signed volume as the input order
    c = str(tmp_path / "c.stl")
    scad.write_stl(c, [list(reversed(t)) for t in tris])
    assert scad.stl_volume(c) == pytest.approx(-scad.stl_volume(a))
