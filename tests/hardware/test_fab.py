"""Fabrication outputs (hardware/fab) and the board geometry export
(hardware/mech/board.json) that the case design consumes."""
import json
import os
import zipfile

import pytest

import sexpr
from pcbfile import footprints, fp_at, fp_side, layer_bbox

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
FAB = os.path.join(ROOT, "hardware", "fab")
PCB = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_pcb")
BOARD_JSON = os.path.join(ROOT, "hardware", "mech", "board.json")


def test_gerber_zip_contents():
    with zipfile.ZipFile(os.path.join(FAB, "paraIntercom-gerbers.zip")) as z:
        names = z.namelist()
        assert all(z.getinfo(n).file_size > 0 for n in names)
    for layer in ("F_Cu", "B_Cu", "F_Mask", "B_Mask", "F_Silkscreen", "B_Silkscreen",
                  "F_Paste", "B_Paste", "Edge_Cuts"):
        assert any(layer in n for n in names), layer + " missing"
    assert any(n.endswith(".drl") for n in names), "no drill file"


@pytest.fixture(scope="module")
def board_json():
    with open(BOARD_JSON, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def pcb():
    with open(PCB, encoding="utf-8") as f:
        return sexpr.parse(f.read())


def test_board_json_schema(board_json, pcb):
    assert board_json["pcb"] == {
        "w": 94, "h": 100, "t": 1.6, "case_offset": [3, 62], "z_top": 10.0,
        "chamfer": [[94, 86.5], [80.5, 100]], "cutout": {"x": 49, "y": 23, "d": 41}}
    assert set(board_json) == {"pcb", "holes", "parts", "keepouts"}

    fps = footprints(pcb)
    holes = sorted(fp_at(fp)[:2] for fp in fps.values() if str(fp[1]).startswith("MountingHole:"))
    exported = sorted((h[0], h[1]) for h in board_json["holes"])
    assert [v for h in exported for v in h] == pytest.approx([v for h in holes for v in h], abs=0.01)
    assert all(h[2] == pytest.approx(3.2) for h in board_json["holes"])

    parts = {p["ref"]: p for p in board_json["parts"]}
    expected = {ref for ref, fp in fps.items() if not str(fp[1]).startswith("MountingHole:")}
    assert set(parts) == expected
    for ref in expected:
        fp, part = fps[ref], parts[ref]
        assert set(part) == {"ref", "side", "x", "y", "rot", "bbox", "height"}
        x, y, rot = fp_at(fp)
        assert (part["x"], part["y"]) == pytest.approx((x, y), abs=0.01), ref
        assert part["rot"] % 360 == pytest.approx(rot % 360, abs=0.01), ref
        assert part["side"] == fp_side(fp), ref
        box = layer_bbox(fp, part["side"] + ".CrtYd")
        assert part["bbox"] == pytest.approx(list(box), abs=0.01), ref
        assert part["height"] > 0, ref

    for k in board_json["keepouts"]:
        assert k[0] in ("F", "B") and len(k) == 5 and k[1] < k[3] and k[2] < k[4]


def test_pdf_and_renders_exist():
    for name in ("paraIntercom-schematic.pdf", "render-top.png", "render-bottom.png",
                 "paraIntercom.step"):
        path = os.path.join(FAB, name)
        assert os.path.exists(path) and os.path.getsize(path) > 1000, name
