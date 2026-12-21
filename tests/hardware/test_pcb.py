"""Checks on the generated and routed PCB (hardware/kicad/paraIntercom.kicad_pcb).

The board file is parsed with sexpr.py; DRC runs through kicad-cli. Geometry
values come from the mechanical contract in the plan's Global Constraints.
"""
import json
import math
import os
import subprocess
import tempfile

import pytest

import sexpr
from check_env import find_tools

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
PCB = os.path.join(ROOT, "hardware", "kicad", "paraIntercom.kicad_pcb")

USB_ZONE = (35.0, 86.0, 63.0, 100.0)
HOLES = {(4.0, 4.0), (90.0, 4.0), (4.0, 96.0), (78.0, 96.0)}


@pytest.fixture(scope="module")
def board():
    if not os.path.exists(PCB):
        pytest.fail("no PCB at " + PCB)
    with open(PCB, encoding="utf-8") as f:
        return sexpr.parse(f.read())


# ------------------------------------------------------------- helpers
def footprints(board):
    out = {}
    for fp in sexpr.find_all(board, "footprint"):
        ref = None
        for prop in sexpr.find_all(fp, "property"):
            if str(prop[1]) == "Reference":
                ref = str(prop[2])
        out[ref] = fp
    return out


def fp_at(fp):
    at = sexpr.find(fp, "at")
    return float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0


def fp_side(fp):
    return "B" if str(sexpr.find(fp, "layer")[1]) == "B.Cu" else "F"


def to_abs(fp, lx, ly):
    x, y, rot = fp_at(fp)
    a = math.radians(rot)
    return (x + lx * math.cos(a) + ly * math.sin(a),
            y - lx * math.sin(a) + ly * math.cos(a))


def _shape_points(node):
    pts = []
    for key in ("start", "end", "mid"):
        p = sexpr.find(node, key)
        if p:
            pts.append((float(p[1]), float(p[2])))
    if node[0] in ("fp_circle", "gr_circle"):
        c, e = sexpr.find(node, "center"), sexpr.find(node, "end")
        cx, cy = float(c[1]), float(c[2])
        r = math.hypot(float(e[1]) - cx, float(e[2]) - cy)
        return [(cx - r, cy - r), (cx + r, cy + r), (cx - r, cy + r), (cx + r, cy - r)]
    poly = sexpr.find(node, "pts")
    if poly:
        pts += [(float(q[1]), float(q[2])) for q in sexpr.find_all(poly, "xy")]
    return pts


def layer_bbox(fp, layer):
    """Absolute bounding box of a footprint's graphics on `layer`, or None."""
    xs, ys = [], []
    for node in fp:
        if not isinstance(node, list) or node[0] not in (
                "fp_line", "fp_rect", "fp_circle", "fp_poly", "fp_arc"):
            continue
        if str(sexpr.find(node, "layer")[1]) != layer:
            continue
        for lx, ly in _shape_points(node):
            x, y = to_abs(fp, lx, ly)
            xs.append(x)
            ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def inside(a, b, tol=0.01):
    return (a[0] >= b[0] - tol and a[1] >= b[1] - tol and
            a[2] <= b[2] + tol and a[3] <= b[3] + tol)


def zone_net(zone):
    name = sexpr.find(zone, "net_name")
    if name:
        return str(name[1])
    net = sexpr.find(zone, "net")
    return str(net[1]) if net else ""


def zone_layers(zone):
    node = sexpr.find(zone, "layers") or sexpr.find(zone, "layer")
    names = {str(v) for v in node[1:]}
    if "F&B.Cu" in names or "*.Cu" in names:
        names |= {"F.Cu", "B.Cu"}
    return names


def zone_outline(zone):
    poly = sexpr.find(sexpr.find(zone, "polygon"), "pts")
    return [(float(q[1]), float(q[2])) for q in sexpr.find_all(poly, "xy")]


def point_in_polygon(x, y, poly):
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


# ------------------------------------------------------------------ tests
def test_drc_clean():
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "drc.json")
        result = subprocess.run(
            [find_tools()["kicad_cli"], "pcb", "drc", "--schematic-parity", "--format", "json",
             "--severity-error", "--exit-code-violations", "-o", report, PCB],
            capture_output=True, text=True)
        with open(report, encoding="utf-8") as f:
            data = json.load(f)
    problems = [v["type"] + ": " + v["description"]
                for key in ("violations", "schematic_parity")
                for v in data.get(key, [])]
    assert data.get("unconnected_items", []) == [], "%d unconnected items" % len(
        data["unconnected_items"])
    assert result.returncode == 0 and not problems, "\n".join(problems[:30])


def test_outline(board):
    xs, ys, lines, circles = [], [], [], []
    for node in board:
        if not isinstance(node, list) or not node[0].startswith("gr_"):
            continue
        if str(sexpr.find(node, "layer")[1]) != "Edge.Cuts":
            continue
        if node[0] == "gr_circle":
            c, e = sexpr.find(node, "center"), sexpr.find(node, "end")
            cx, cy = float(c[1]), float(c[2])
            circles.append((cx, cy, math.hypot(float(e[1]) - cx, float(e[2]) - cy)))
            continue
        pts = _shape_points(node)
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
        if node[0] == "gr_line":
            lines.append(frozenset(pts))
    assert min(xs) == pytest.approx(0, abs=0.05) and max(xs) == pytest.approx(94, abs=0.05)
    assert min(ys) == pytest.approx(0, abs=0.05) and max(ys) == pytest.approx(100, abs=0.05)
    assert frozenset({(94.0, 86.5), (80.5, 100.0)}) in lines
    assert any(abs(cx - 49) < 0.01 and abs(cy - 23) < 0.01 and abs(r - 20.5) < 0.01
               for cx, cy, r in circles)


def test_two_layers(board):
    copper = {str(entry[1]) for entry in sexpr.find(board, "layers")[1:]
              if isinstance(entry, list) and str(entry[1]).endswith(".Cu")}
    assert copper == {"F.Cu", "B.Cu"}


def test_contract_positions(board):
    fps = footprints(board)

    sw1 = fps["SW1"]
    x, y, _ = fp_at(sw1)
    assert (x, y) == pytest.approx((49.0, 76.0), abs=0.01)
    assert fp_side(sw1) == "F"
    smd = [p for p in sexpr.find_all(sw1, "pad") if str(p[2]) == "smd"]
    assert len(smd) == 2
    assert all("B.Cu" in [str(v) for v in sexpr.find(p, "layers")[1:]] for p in smd)

    holes = {(round(fp_at(fp)[0], 2), round(fp_at(fp)[1], 2)) for fp in fps.values()
             if str(fp[1]).startswith("MountingHole:")}
    assert holes == HOLES

    bt1 = fps["BT1"]
    assert fp_side(bt1) == "B"
    assert inside(layer_bbox(bt1, "B.Fab"), (2, 11, 23, 89))

    u1 = fps["U1"]
    assert fp_side(u1) == "F"
    assert inside(layer_bbox(u1, "F.Fab"), (68.5, 45, 94, 64))
    antenna_end = to_abs(u1, 0, -12.75)          # module end beyond the antenna
    assert antenna_end[0] == pytest.approx(94.0, abs=0.1)

    j1 = fps["J1"]
    assert fp_side(j1) == "B"
    assert inside(layer_bbox(j1, "B.CrtYd"), USB_ZONE)
    for ref, fp in fps.items():
        box = layer_bbox(fp, "B.CrtYd")
        if ref != "J1" and box:
            assert not overlaps(box, USB_ZONE), ref + " intrudes into the USB zone"


def test_heights(board):
    from placement import HEIGHT
    for ref, fp in footprints(board).items():
        if str(fp[1]).startswith("MountingHole:"):
            continue
        assert ref in HEIGHT, ref + " has no height"
        if fp_side(fp) == "F" and ref != "SW1":
            assert HEIGHT[ref] <= 7.0, ref
        if fp_side(fp) == "B":
            assert HEIGHT[ref] <= 24.0, ref
    fps = footprints(board)
    for ref in ("J2", "J3", "J4"):
        assert fp_side(fps[ref]) == "F"
        assert layer_bbox(fps[ref], "F.CrtYd")[3] <= 20.0, ref


def test_antenna_keepout(board):
    u1 = footprints(board)["U1"]
    corners = [to_abs(u1, lx, ly) for lx in (-9, 9) for ly in (-12.75, -6.75)]
    found = False
    for zone in sexpr.find_all(board, "zone"):
        keepout = sexpr.find(zone, "keepout")
        if not keepout:
            continue
        rules = {str(r[0]): str(r[1]) for r in keepout[1:] if isinstance(r, list)}
        if not all(rules.get(k) == "not_allowed" for k in ("tracks", "vias", "copperpour")):
            continue
        if not {"F.Cu", "B.Cu"} <= zone_layers(zone):
            continue
        poly = zone_outline(zone)
        if all(point_in_polygon(x, y, poly) for x, y in corners):
            found = True
    assert found


def test_ground_zones(board):
    filled = set()
    for zone in sexpr.find_all(board, "zone"):
        if zone_net(zone).lstrip("/") != "GND":
            continue
        for fill in sexpr.find_all(zone, "filled_polygon"):
            filled.add(str(sexpr.find(fill, "layer")[1]))
    assert filled >= {"F.Cu", "B.Cu"}
