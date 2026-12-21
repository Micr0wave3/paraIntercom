"""OpenSCAD helpers: render a .scad file to STL/PNG and inspect STL files."""
import json
import os
import struct
import subprocess
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from check_env import find_tools  # noqa: E402


def _define(name, value):
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, str):
        text = json.dumps(value)
    else:
        text = json.dumps(value)                # numbers and (nested) lists
    return "-D%s=%s" % (name, text)


def render(scad_file, out_path, defines=None, extra_args=()):
    """Run OpenSCAD on `scad_file`, writing `out_path` (format from its
    extension); `defines` override top-level variables. Raises
    CalledProcessError on failure."""
    cmd = [find_tools()["openscad"], "-o", out_path]
    cmd += [_define(k, v) for k, v in (defines or {}).items()]
    cmd += list(extra_args) + [scad_file]
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def _triangles(path):
    with open(path, "rb") as f:
        data = f.read()
    ascii_stl = data[:5] == b"solid" and (b"facet" in data[:1000] or len(data) < 84
                                          or data.rstrip().endswith(b"endsolid")
                                          or b"endsolid" in data[-100:])
    if ascii_stl:
        verts = []
        for line in data.decode("ascii", "replace").splitlines():
            parts = line.split()
            if parts[:1] == ["vertex"]:
                verts.append(tuple(float(v) for v in parts[1:4]))
        return [verts[i:i + 3] for i in range(0, len(verts), 3)]
    count = struct.unpack_from("<I", data, 80)[0]
    tris = []
    for i in range(count):
        v = struct.unpack_from("<12f", data, 84 + 50 * i)
        tris.append([v[3:6], v[6:9], v[9:12]])
    return tris


def stl_bbox(path):
    """((xmin, ymin, zmin), (xmax, ymax, zmax)) of an ASCII or binary STL."""
    pts = [p for tri in _triangles(path) for p in tri]
    lo = tuple(min(p[i] for p in pts) for i in range(3))
    hi = tuple(max(p[i] for p in pts) for i in range(3))
    return lo, hi


def stl_facets(path):
    return len(_triangles(path))


def stl_volume(path):
    """Enclosed volume (mm^3, divergence theorem). A zero-volume result, such
    as the shared face of two parts that only touch, gives 0."""
    total = 0.0
    for a, b, c in _triangles(path):
        total += (a[0] * (b[1] * c[2] - b[2] * c[1])
                  - a[1] * (b[0] * c[2] - b[2] * c[0])
                  + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return total / 6.0


def read_triangles(path):
    """The triangles of an ASCII or binary STL as [[(x, y, z)] * 3]."""
    return [[tuple(p) for p in tri] for tri in _triangles(path)]


def canonical(triangles):
    """The same triangles in a fixed order: each starts at its smallest
    vertex (cyclic rotation, so the winding is kept), then sorted."""
    out = []
    for tri in triangles:
        tri = [tuple(float(v) for v in p) for p in tri]
        i = tri.index(min(tri))
        out.append(tri[i:] + tri[:i])
    return sorted(out)


def write_stl(path, triangles, name=b"paraIntercom"):
    """Write a binary STL (normals recomputed), triangles in canonical order
    so the same geometry always gives the same bytes."""
    triangles = canonical(triangles)
    with open(path, "wb") as f:
        f.write(name.ljust(80, b" ")[:80])
        f.write(struct.pack("<I", len(triangles)))
        for a, b, c in triangles:
            u = [b[i] - a[i] for i in range(3)]
            v = [c[i] - a[i] for i in range(3)]
            n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            length = sum(x * x for x in n) ** 0.5 or 1.0
            f.write(struct.pack("<12fH", *[x / length for x in n], *a, *b, *c, 0))
