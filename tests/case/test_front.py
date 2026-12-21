"""Front case parts: each renders, fits the bed, and nothing collides in the
assembly (assembly.scad CHECK modes)."""
import os
import subprocess

import pytest

import scad

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "case", "src")
PARTS = ["front_shell", "nameplate", "bezel", "lens", "knob", "speaker_clamp"]
CHECKS = ["pcb_vs_shell", "pcb_front_parts_vs_shell", "pcb_back_parts_vs_shell",
          "speaker_vs_pcb", "knob_vs_band", "switch_vs_plate_ledge", "band_vs_shell"]
BED = 180


@pytest.fixture(scope="module")
def stls(tmp_path_factory):
    out = tmp_path_factory.mktemp("front")
    paths = {}
    for name in PARTS:
        path = str(out / (name + ".stl"))
        scad.render(os.path.join(SRC, name + ".scad"), path)
        paths[name] = path
    return paths


def test_parts_render(stls):
    for name, path in stls.items():
        assert scad.stl_facets(path) > 0, name
        assert scad.stl_volume(path) > 0.1, name


def test_front_shell_bbox(stls):
    lo, hi = scad.stl_bbox(stls["front_shell"])
    assert -1.0 - 0.01 <= lo[0] <= 0                       # ribs: at most 1 on -X
    assert lo[1:] == pytest.approx((0, 0), abs=0.5)
    assert hi == pytest.approx((100, 165, 32), abs=0.5)


def test_parts_fit_bed(stls):
    for name, path in stls.items():
        lo, hi = scad.stl_bbox(path)
        assert all(h - l <= BED for l, h in zip(lo, hi)), name


def interference_volume(check, tmp_path, **defines):
    out = str(tmp_path / (check + ".stl"))
    try:
        scad.render(os.path.join(SRC, "assembly.scad"), out,
                    {"CHECK": check, "DETAIL": False, **defines})
    except subprocess.CalledProcessError as e:      # an empty result is not exported
        log = (e.stdout or "") + (e.stderr or "")
        if "ERROR:" not in log and "top level object is empty" in log.lower():
            return 0.0
        raise
    if not os.path.exists(out) or os.path.getsize(out) == 0:
        return 0.0
    return abs(scad.stl_volume(out))


@pytest.mark.parametrize("check", CHECKS)
def test_no_interference(check, tmp_path):
    # Parts that only touch (the PCB on its bosses) leave a zero-volume sheet.
    assert interference_volume(check, tmp_path) < 0.01


def test_interference_check_detects_overlap(tmp_path):
    assert interference_volume("selftest_overlap", tmp_path) > 1
    # the real geometry: a PCB 0.5 mm too far forward sinks into its bosses
    assert interference_volume("pcb_vs_shell", tmp_path, PCB_SHIFT=-0.5) > 1


def test_unknown_check_is_an_error(tmp_path):
    # OpenSCAD also prints "top level object is empty" after an ERROR (a
    # failed assert); that must not read as "no interference".
    with pytest.raises(subprocess.CalledProcessError):
        interference_volume("no_such_check", tmp_path)


def test_knob_flush(stls):
    lo, hi = scad.stl_bbox(stls["knob"])
    band_lo, _ = scad.stl_bbox(stls["nameplate"])
    assert band_lo[2] == pytest.approx(-1.5, abs=0.01)     # the band stands 1.5 proud of the face
    assert lo[2] == pytest.approx(band_lo[2], abs=0.1)     # knob top flush with the band
    assert hi[0] - 100 == pytest.approx(3, abs=0.2)        # rim past the right edge
    assert 0 - lo[1] == pytest.approx(3, abs=0.2)          # rim past the top edge
