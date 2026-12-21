"""Every printed part prints as it lies in case/stl, without supports."""
import os

import pytest

import printability
import scad

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
STL_DIR = os.path.join(ROOT, "case", "stl")
PARTS = ["front_shell", "nameplate", "bezel", "lens", "knob", "speaker_clamp", "back_cover"]
MAX_SPAN = 10.0      # widest unsupported span (mm) a part may have: a short bridge


def _render(tmp_path, name, code):
    src = tmp_path / (name + ".scad")
    src.write_text(code)
    out = str(tmp_path / (name + ".stl"))
    scad.render(str(src), out)
    return out


def test_checker_finds_a_floating_slab(tmp_path):
    # a 10 x 10 post under a 30 x 10 slab: two 10 x 10 wings in mid-air
    path = _render(tmp_path, "tee", "cube([10, 10, 10]); translate([-10, 0, 10]) cube([30, 10, 2]);")
    spans = [r["span"] for r in printability.overhangs(path)]
    assert len(spans) == 2 and all(s == pytest.approx(10, abs=0.5) for s in spans)


def test_checker_passes_45_degree_overhangs_and_the_bed(tmp_path):
    path = _render(tmp_path, "cone", "cylinder(d1 = 10, d2 = 30, h = 10, $fn = 64);")
    assert printability.overhangs(path) == []


@pytest.mark.parametrize("part", PARTS)
def test_part_prints_without_supports(part):
    regions = printability.overhangs(os.path.join(STL_DIR, part + ".stl"))
    wide = [r for r in regions if r["span"] > MAX_SPAN]
    assert not wide, "%s needs supports under %s" % (part, wide)
