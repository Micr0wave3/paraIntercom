"""Read a .kicad_pcb with sexpr.py: footprints, positions, layer bounding
boxes and zones, in absolute board coordinates (mm, Y down)."""
import math

import sexpr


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
