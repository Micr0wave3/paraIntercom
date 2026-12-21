"""A small software renderer for the case renders (numpy + PIL only).

Triangle meshes are rasterised with a z-buffer at SS x the output size and
shaded with a camera-relative three-light rig (key with soft shadow map,
fill, rim) plus sky/ground ambient darkened by screen-space ambient
occlusion, then box-filtered down for anti-aliasing and composited over a
light backdrop with a soft drop shadow.

Scene frame: the case frame (X right, Y down, Z into the case) turned 180
degrees about X, so Y is up and the front faces +Z.
"""
import numpy as np
from PIL import Image, ImageFilter

SS = 2                         # supersampling factor
BACKDROP = ("#f4f4f3", "#d9dadb")
SHADOW_MAP = 2048


def srgb_to_linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def hex_linear(h):
    return srgb_to_linear([int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)])


def _unit(v):
    v = np.asarray(v, dtype=float)
    length = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(length > 1e-12, length, 1.0)     # zero-area triangles: a zero normal


class Material:
    def __init__(self, color, spec=0.25, shine=40.0, emissive=False):
        self.color = hex_linear(color)
        self.spec, self.shine, self.emissive = spec, shine, emissive


def case_to_scene(tris):
    """Case frame -> scene frame (a rotation, not a mirror: winding is kept)."""
    t = np.array(tris, dtype=float)
    t[..., 1] *= -1
    t[..., 2] *= -1
    return t


def _raster(xy, near, width, height, keep=None):
    """Z-buffer: per pixel the largest `near` (linear in screen space) and the
    triangle it came from. xy: (n, 3, 2) pixel coords, near: (n, 3)."""
    zbuf = np.full((height, width), -np.inf, dtype=np.float64)
    ids = np.full((height, width), -1, dtype=np.int64)
    lo = np.floor(xy.min(axis=1)).astype(int)
    hi = np.ceil(xy.max(axis=1)).astype(int)
    x0, y0 = np.clip(lo[:, 0], 0, width), np.clip(lo[:, 1], 0, height)
    x1, y1 = np.clip(hi[:, 0] + 1, 0, width), np.clip(hi[:, 1] + 1, 0, height)
    a, b, c = xy[:, 0], xy[:, 1], xy[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    todo = (x1 > x0) & (y1 > y0) & (np.abs(area) > 1e-12)
    if keep is not None:
        todo &= keep
    for i in np.nonzero(todo)[0]:
        px, py = np.meshgrid(np.arange(x0[i], x1[i]) + 0.5, np.arange(y0[i], y1[i]) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = a[i], b[i], c[i]
        w0 = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area[i]
        w1 = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area[i]
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
        if not inside.any():
            continue
        z = w0 * near[i, 0] + w1 * near[i, 1] + w2 * near[i, 2]
        sub = zbuf[y0[i]:y1[i], x0[i]:x1[i]]
        win = inside & (z > sub)
        sub[win] = z[win]
        ids[y0[i]:y1[i], x0[i]:x1[i]][win] = i
    return zbuf, ids


class Camera:
    def __init__(self, target, azimuth, elevation, distance):
        az, el = np.radians(azimuth), np.radians(elevation)
        back = np.array([np.sin(az) * np.cos(el), np.sin(el), np.cos(az) * np.cos(el)])
        self.eye = np.asarray(target, dtype=float) + distance * back
        self.f = -back
        self.r = _unit(np.cross(self.f, [0.0, 1.0, 0.0]))
        self.u = np.cross(self.r, self.f)

    def to_camera(self, p):
        d = p - self.eye
        return d @ self.r, d @ self.u, d @ self.f

    def from_camera(self, v):
        """Camera-space direction (right, up, toward the viewer) -> scene."""
        return _unit(v[0] * self.r + v[1] * self.u - v[2] * self.f)


def render(meshes, out_path, size=(1200, 1500), azimuth=-30.0, elevation=18.0,
           margin=0.07, lens=6.0):
    """meshes: [(triangles in the scene frame (n, 3, 3), Material)]."""
    tris = np.concatenate([t for t, _ in meshes])
    mat_of = np.concatenate([np.full(len(t), k) for k, (t, _) in enumerate(meshes)])
    mats = [m for _, m in meshes]
    pts = tris.reshape(-1, 3)
    centre = (pts.min(axis=0) + pts.max(axis=0)) / 2
    radius = np.linalg.norm(pts.max(axis=0) - pts.min(axis=0)) / 2
    cam = Camera(centre, azimuth, elevation, lens * radius)

    # fit: perspective-divide every vertex, then scale and centre the extent
    cx_, cy_, cz_ = cam.to_camera(pts)
    nx, ny = cx_ / cz_, cy_ / cz_
    width, height = size[0] * SS, size[1] * SS
    span_x, span_y = nx.max() - nx.min(), ny.max() - ny.min()
    focal = min(width * (1 - 2 * margin) / span_x, height * (1 - 2 * margin) / span_y)
    ox = width / 2 - focal * (nx.max() + nx.min()) / 2
    oy = height / 2 + focal * (ny.max() + ny.min()) / 2
    xy = np.stack([ox + focal * nx, oy - focal * ny], axis=-1).reshape(-1, 3, 2)
    inv_z = (1.0 / cz_).reshape(-1, 3)
    zbuf, ids = _raster(xy, inv_z, width, height)
    hit = ids >= 0

    # per-pixel geometry
    normals = _unit(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]))
    tid = ids[hit]
    depth = 1.0 / zbuf[hit]
    py, px = np.nonzero(hit)
    rx = (px + 0.5 - ox) / focal
    ry = -(py + 0.5 - oy) / focal
    ray = cam.f[None, :] + rx[:, None] * cam.r[None, :] + ry[:, None] * cam.u[None, :]
    pos = cam.eye[None, :] + depth[:, None] * ray
    view = _unit(cam.eye[None, :] - pos)
    n = normals[tid]
    n = np.where((np.sum(n * view, axis=1) < 0)[:, None], -n, n)     # inside faces seen through holes

    # lights (camera-relative): key with shadows, fill, rim
    key = cam.from_camera([-0.55, 0.7, 0.55])
    fill = cam.from_camera([0.8, 0.05, 0.6])
    rim = cam.from_camera([0.45, 0.6, -0.75])
    lit = _shadow(tris, pos, n, key)
    ao = _ambient_occlusion(np.where(hit, 1.0 / np.where(hit, zbuf, 1.0), np.inf), focal, depth.mean())[hit]

    col = np.zeros((len(tid), 3))
    mat_px = mat_of[tid]
    for k, m in enumerate(mats):
        sel = mat_px == k
        if not sel.any():
            continue
        if m.emissive:
            col[sel] = m.color
            continue
        nn, vv = n[sel], view[sel]
        up = nn[:, 1:2]
        ambient = (0.30 * (0.5 + 0.5 * up) * np.array([0.95, 0.98, 1.05])
                   + 0.10 * (0.5 - 0.5 * up) * np.array([1.05, 1.0, 0.95]))
        c = m.color[None, :] * ambient * ao[sel][:, None]
        for light, power, shade in ((key, 1.8, lit[sel]), (fill, 0.35, 1.0), (rim, 1.1, 1.0)):
            ndl = np.clip(nn @ light, 0, None)
            half = _unit(light[None, :] + vv)
            fres = 0.04 + 0.96 * (1 - np.clip(np.sum(vv * nn, axis=1), 0, 1)) ** 5
            spec = m.spec * (m.shine + 8) / 25.0 * np.clip(np.sum(nn * half, axis=1), 0, None) ** m.shine
            c += power * (shade * ndl)[:, None] * (m.color[None, :] + (spec * (0.5 + fres))[:, None])
        col[sel] = c

    img = np.zeros((height, width, 3))
    img[hit] = _tonemap(col)
    alpha = hit.astype(float)
    img = img.reshape(size[1], SS, size[0], SS, 3).mean(axis=(1, 3))
    alpha = alpha.reshape(size[1], SS, size[0], SS).mean(axis=(1, 3))
    _composite(img, alpha, size).save(out_path, optimize=True)
    return out_path


def _tonemap(c):
    c = c * 0.95
    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14)   # ACES fit
    return linear_to_srgb(c)


def _shadow(tris, pos, n, light):
    """1 = lit, 0 = in shadow, soft (5 x 5 PCF) from an orthographic map."""
    f = -light
    r = _unit(np.cross(f, [0.0, 1.0, 0.0] if abs(f[1]) < 0.9 else [1.0, 0.0, 0.0]))
    u = np.cross(r, f)
    pts = tris.reshape(-1, 3)
    sx, sy = pts @ r, pts @ u
    lo = np.array([sx.min(), sy.min()]) - 2
    scale = (SHADOW_MAP - 1) / max(sx.max() - lo[0] + 2, sy.max() - lo[1] + 2)
    xy = np.stack([(sx - lo[0]) * scale, (sy - lo[1]) * scale], axis=-1).reshape(-1, 3, 2)
    near = (-(pts @ f)).reshape(-1, 3)
    zmap, _ = _raster(xy, near, SHADOW_MAP, SHADOW_MAP)
    p = pos + n * 0.35                                   # normal-offset bias, mm
    qx, qy, qn = (p @ r - lo[0]) * scale, (p @ u - lo[1]) * scale, -(p @ f)
    lit = np.zeros(len(p))
    taps = [(dx, dy) for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2)]
    for dx, dy in taps:
        ix = np.clip((qx + dx * 1.2).astype(int), 0, SHADOW_MAP - 1)
        iy = np.clip((qy + dy * 1.2).astype(int), 0, SHADOW_MAP - 1)
        lit += zmap[iy, ix] <= qn + 0.25
    return lit / len(taps)


def _ambient_occlusion(depth, focal, mean_depth, radius_mm=5.0, samples=16):
    """Crude screen-space AO from the depth buffer (mm along the view axis)."""
    h, w = depth.shape
    rad = max(2, int(focal * radius_mm / mean_depth))
    pad = np.pad(depth, rad, constant_values=np.inf)
    occ = np.zeros_like(depth)
    for k in range(samples):
        a = 2.399963 * k                                  # golden-angle spiral
        rr = rad * np.sqrt((k + 0.5) / samples)
        dx, dy = int(round(rr * np.cos(a))), int(round(rr * np.sin(a)))
        s = pad[rad + dy:rad + dy + h, rad + dx:rad + dx + w]
        with np.errstate(invalid="ignore"):              # inf - inf off the object
            dz = np.nan_to_num(depth - s, nan=0.0, posinf=0.0, neginf=0.0)
        occ += np.clip(dz / 1.5, 0, 1) * (dz < radius_mm * 2.5)
    ao = 1.0 - 0.75 * occ / samples
    img = Image.fromarray(np.nan_to_num(ao * 255, nan=255.0).clip(0, 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.BoxBlur(2)), dtype=float) / 255.0


def _composite(img, alpha, size):
    w, h = size
    top, bottom = hex_linear(BACKDROP[0]), hex_linear(BACKDROP[1])
    t = np.linspace(0, 1, h)[:, None, None]
    bg = top * (1 - t) + bottom * t
    bg = np.broadcast_to(bg, (h, w, 3)).copy()
    # soft drop shadow: the silhouette, nudged down and blurred
    sil = Image.fromarray((alpha * 255).astype(np.uint8))
    sil = sil.transform(sil.size, Image.AFFINE, (1, 0, -w * 0.015, 0, 1, -h * 0.025))
    sil = sil.filter(ImageFilter.GaussianBlur(w * 0.022))
    bg *= 1 - 0.38 * (np.asarray(sil, dtype=float) / 255.0)[..., None]
    out = img + linear_to_srgb(bg) * (1 - alpha[..., None])     # img is premultiplied (0 off the object)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))
