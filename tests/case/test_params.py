"""Case parameters (Mechanical contract), the generated board import and the
OpenSCAD helper module."""
import json
import os

import pytest

from scadvars import scad_vars

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARAMS = os.path.join(ROOT, "case", "src", "params.scad")
BOARD_SCAD = os.path.join(ROOT, "case", "src", "board.scad")
BOARD_JSON = os.path.join(ROOT, "hardware", "mech", "board.json")

CONTRACT = {
    "CASE_W": 100, "CASE_H": 165, "CASE_D": 40, "CHAMFER": 15, "WALL": 2.5, "FACE": 2.0,
    "BAND_H": 39, "PCB_OFF": [3, 62], "PCB_Z": 10, "PCB_T": 1.6, "PCB_SIZE": [94, 100],
    "KEY_C": [52, 138], "KEYCAP_OPEN": 20, "PLATE_Z": 5, "PLATE_T": 1.5,
    "EYE_C": [52, 85], "BEZEL_D": 58, "GRILLE_D": 50, "LENS_D": 9,
    "SPK_D": 40, "SPK_DEPTH": 22,
    "KNOB_C": [88, 12], "KNOB_D": 30, "KNOB_T": 5, "KNOB_RIM": 3,
    "MIC_C": [72.5, 31], "MIC_HOLE_D": 1.5,
    "OLED_C": [35, 19.5], "OLED_SURROUND": [52, 24],
    # Task 4 ruling: the USB-C breakout sits at PCB x 35-50 (J1 fills x 50-63),
    # so the bottom-wall opening is centred at case x 45.5, not 50.
    "USB_X": 45.5, "USB_Z": 16,
    "F_MAX_H": 7.0, "B_MAX_H": 24, "BACK_Z": 37.5, "MH_D": 3.2,
    "FIT": 0.3,
}
MEASURED = {"OLED_MOD": [27.3, 27.8], "OLED_AA": [21.74, 10.86], "MIC_MOD_D": 14,
            "ENC_BODY": 12.4, "ENC_SHAFT": 15, "SPK_FLANGE": 2.5}


@pytest.fixture(scope="module")
def params():
    return scad_vars(PARAMS)


def test_params_match_contract(params):
    for name, value in {**CONTRACT, **MEASURED}.items():
        assert name in params, name + " missing"
        assert params[name] == pytest.approx(value), name
    for name in ("OLED_AA_OFF", "USB_MOD"):
        assert isinstance(params[name], list) and len(params[name]) >= 2, name
    with open(PARAMS, encoding="utf-8") as f:
        assert "measure your module" in f.read().lower()


def test_params_consistent(params):
    # the back cover's inner face leaves room for the tallest B-side part
    assert params["BACK_Z"] == pytest.approx(params["CASE_D"] - params["WALL"])
    assert params["BACK_Z"] - (params["PCB_Z"] + params["PCB_T"]) >= params["B_MAX_H"]
    # F-side parts fit between the PCB and the face
    assert params["PCB_Z"] - params["FACE"] >= params["F_MAX_H"]
    # the MX plate top sits 5 mm above the PCB (MX switch standard)
    assert params["PCB_Z"] - params["PLATE_Z"] == pytest.approx(5.0)


@pytest.fixture(scope="module")
def board():
    with open(BOARD_JSON, encoding="utf-8") as f:
        return json.load(f)


def test_board_scad_matches_json(board):
    v = scad_vars(BOARD_SCAD)
    ox, oy = board["pcb"]["case_offset"]
    want_holes = sorted([h[0] + ox, h[1] + oy, h[2]] for h in board["holes"])
    assert len(v["PCB_HOLES"]) == 4
    for got, want in zip(sorted(v["PCB_HOLES"]), want_holes):
        assert got == pytest.approx(want)
    cut = board["pcb"]["cutout"]
    assert v["PCB_CUTOUT"] == pytest.approx([cut["x"] + ox, cut["y"] + oy, cut["d"]])
    (cx0, cy0), (cx1, cy1) = board["pcb"]["chamfer"]
    w, h = board["pcb"]["w"], board["pcb"]["h"]
    want_outline = [[ox, oy], [ox + w, oy], [ox + cx0, oy + cy0], [ox + cx1, oy + cy1], [ox, oy + h]]
    assert [p for q in v["PCB_OUTLINE"] for p in q] == pytest.approx([p for q in want_outline for p in q])
    front = {p["ref"] for p in board["parts"] if p["side"] == "F" and p["ref"] != "SW1"}
    back = {p["ref"] for p in board["parts"] if p["side"] == "B"}
    assert {p[0] for p in v["PCB_PARTS_F"]} == front
    assert {p[0] for p in v["PCB_PARTS_B"]} == back
    # boxes stay within the board's width (U1's courtyard includes the antenna
    # keep-out beyond the edge); only the top-edge connectors overhang, by < 3
    for p in v["PCB_PARTS_F"] + v["PCB_PARTS_B"]:
        assert ox <= p[1] and p[3] <= ox + w, p[0]
        assert oy - 3 <= p[2] and p[4] <= oy + h, p[0]
    for name in ("pcb_outline", "pcb_envelope_front", "pcb_envelope_back", "pcb_holes", "pcb"):
        assert ("module %s(" % name) in open(BOARD_SCAD, encoding="utf-8").read(), name


def test_scad_helpers(tmp_path):
    import scad

    src = tmp_path / "cube.scad"
    src.write_text("cube(size);\n")
    out = tmp_path / "cube.stl"
    result = scad.render(str(src), str(out), {"size": 10})
    assert result.returncode == 0
    lo, hi = scad.stl_bbox(str(out))
    assert list(lo) == pytest.approx([0, 0, 0]) and list(hi) == pytest.approx([10, 10, 10])
    assert scad.stl_facets(str(out)) == 12
