"""FDM printability check for the print-oriented STLs in case/stl.

    python case/tools/printability.py [part ...]

Prints each part as it lies in its STL (Z = 0 on the bed) and lists the
surfaces that face the bed without touching it: overhangs steeper than
OVERHANG_DEG from vertical. Each connected region is measured by its widest
unsupported span, the diameter of the largest circle that fits inside its
outline seen from above. A narrow region (a 1-2 mm ledge, the top of a small
horizontal hole) prints as a short overhang or bridge; a wide one needs
supports.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import scad  # noqa: E402

STL_DIR = os.path.normpath(os.path.join(HERE, "..", "stl"))
PARTS = ["front_shell", "nameplate", "bezel", "lens", "knob", "speaker_clamp", "back_cover"]
OVERHANG_DEG = 50          # steeper than this from vertical counts (a 45-degree chamfer passes)
BED_TOL = 0.05             # facets this close to Z = 0 rest on the bed
PX = 0.2                   # raster resolution, mm


def _regions(tris):
    """Connected groups (shared vertices) of the triangles' indices."""
    parent = list(range(len(tris)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner = {}
    for i, tri in enumerate(tris):
        for p in tri:
            key = tuple(round(v, 3) for v in p)
            j = owner.setdefault(key, i)
            if j != i:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(len(tris)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _span(tris):
    """Diameter (mm) of the largest circle inside the triangles' XY footprint."""
    pts = np.array([p for tri in tris for p in tri])[:, :2]
    lo = pts.min(axis=0) - 2 * PX
    w, h = (np.ceil((pts.max(axis=0) - lo) / PX) + 3).astype(int)
    img = Image.new("1", (int(w), int(h)), 0)
    draw = ImageDraw.Draw(img)
    for tri in tris:
        draw.polygon([((x - lo[0]) / PX, (y - lo[1]) / PX) for x, y, _ in tri], fill=1)
    mask = np.array(img, dtype=bool)
    steps = 0
    while mask.any():                         # erode one pixel (8-neighbour) per step
        m = mask.copy()
        m[1:, :] &= mask[:-1, :]
        m[:-1, :] &= mask[1:, :]
        m[:, 1:] &= mask[:, :-1]
        m[:, :-1] &= mask[:, 1:]
        m[1:, 1:] &= mask[:-1, :-1]
        m[:-1, :-1] &= mask[1:, 1:]
        m[1:, :-1] &= mask[:-1, 1:]
        m[:-1, 1:] &= mask[1:, :-1]
        mask = m
        steps += 1
    return (2 * steps - 1) * PX if steps else 0.0


def overhangs(path, overhang_deg=OVERHANG_DEG):
    """Unsupported regions of an STL in print orientation, widest first:
    dicts with span (mm), area (mm^2), z (lowest point) and bbox."""
    tris = np.array(scad.read_triangles(path), dtype=float)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area2 = np.linalg.norm(n, axis=1)
    ok = area2 > 1e-12
    nz = np.zeros(len(tris))
    nz[ok] = n[ok, 2] / area2[ok]
    limit = -np.sin(np.radians(overhang_deg))
    down = (nz < limit) & (tris[:, :, 2].max(axis=1) > BED_TOL)
    sel = tris[down]
    out = []
    for group in _regions([tuple(map(tuple, t)) for t in sel]):
        g = sel[group]
        pts = g.reshape(-1, 3)
        out.append({
            "span": round(_span(g), 1),
            "area": round(float(area2[down][group].sum() / 2), 1),
            "z": round(float(pts[:, 2].min()), 2),
            "bbox": [round(float(v), 1) for v in (*pts.min(axis=0)[:2], *pts.max(axis=0)[:2])],
        })
    return sorted(out, key=lambda r: -r["span"])


def main(parts):
    for part in parts:
        regions = overhangs(os.path.join(STL_DIR, part + ".stl"))
        print("%s: %d unsupported region(s)" % (part, len(regions)))
        for r in regions[:12]:
            print("  span %5.1f mm  area %7.1f mm2  z %5.2f  xy %s" % (r["span"], r["area"], r["z"], r["bbox"]))


if __name__ == "__main__":
    main(sys.argv[1:] or PARTS)
