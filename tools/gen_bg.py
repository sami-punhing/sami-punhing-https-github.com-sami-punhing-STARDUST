#!/usr/bin/env python3
"""
ASHENBOUND - procedural background / prop / icon generator.

Deterministic (fixed seeds), pure PIL + numpy.  Writes:
  assets/sprites/bg_title.png, bg_sanctuary.png
  assets/sprites/bg_r{1..6}_{far,near}.png
  assets/sprites/props.png, ui_icons.png, vignette.png, fx_particle.png
  tools/bg_manifest.json

Run:  python3 tools/gen_bg.py
"""
import json
import math
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "sprites")
W, H = 1280, 720

# ----------------------------------------------------------------------------
#  Core helpers
# ----------------------------------------------------------------------------

def hexc(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    return tuple(c)


def C(c):
    """hex or tuple -> float32 np array (3,)"""
    return np.array(hexc(c), np.float32)


BAYER8 = np.array([
    [0, 32, 8, 40, 2, 34, 10, 42],
    [48, 16, 56, 24, 50, 18, 58, 26],
    [12, 44, 4, 36, 14, 46, 6, 38],
    [60, 28, 52, 20, 62, 30, 54, 22],
    [3, 35, 11, 43, 1, 33, 9, 41],
    [51, 19, 59, 27, 49, 17, 57, 25],
    [15, 47, 7, 39, 13, 45, 5, 37],
    [63, 31, 55, 23, 61, 29, 53, 21]], np.float32) / 64.0
_BAYER_CACHE = {}


def bayer(h, w, scale=1):
    key = (h, w, scale)
    if key not in _BAYER_CACHE:
        yy = (np.arange(h) // scale)[:, None] % 8
        xx = (np.arange(w) // scale)[None, :] % 8
        _BAYER_CACHE[key] = BAYER8[yy, xx] - 0.5
    return _BAYER_CACHE[key]


def dither_map(t, colors, strength=1.0, scale=1):
    """Ordered-dither a [0,1] field into a limited colour ramp."""
    cols = np.array([hexc(c) for c in colors], np.float32)
    n = len(cols) - 1
    h, w = t.shape
    v = t * n + bayer(h, w, scale) * strength
    idx = np.clip(np.rint(v), 0, n).astype(np.int32)
    return cols[idx]


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def value_noise(w, h, cell_x, cell_y, seed, octaves=4, persist=0.5,
                wrap_x=True, wrap_y=False):
    """Fractal value noise.  cell_x/cell_y = base lattice spacing in pixels."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp = 1.0
    total = 0.0
    xs_base = np.arange(w, dtype=np.float32)
    ys_base = np.arange(h, dtype=np.float32)
    for o in range(octaves):
        gx = max(2.0, cell_x / (2 ** o))
        gy = max(2.0, cell_y / (2 ** o))
        nx = max(2, int(round(w / gx)))
        ny = max(2, int(round(h / gy)))
        lat = rng.random((ny, nx), dtype=np.float32)
        xs = xs_base / (w / nx)
        ys = ys_base / (h / ny)
        x0 = np.floor(xs).astype(np.int32)
        y0 = np.floor(ys).astype(np.int32)
        fx = xs - x0
        fy = ys - y0
        fx = fx * fx * (3 - 2 * fx)
        fy = fy * fy * (3 - 2 * fy)
        if wrap_x:
            x1 = (x0 + 1) % nx
            x0 = x0 % nx
        else:
            x1 = np.minimum(x0 + 1, nx - 1)
            x0 = np.minimum(x0, nx - 1)
        if wrap_y:
            y1 = (y0 + 1) % ny
            y0 = y0 % ny
        else:
            y1 = np.minimum(y0 + 1, ny - 1)
            y0 = np.minimum(y0, ny - 1)
        a = lat[y0[:, None], x0[None, :]]
        b = lat[y0[:, None], x1[None, :]]
        c = lat[y1[:, None], x0[None, :]]
        d = lat[y1[:, None], x1[None, :]]
        top = a + (b - a) * fx[None, :]
        bot = c + (d - c) * fx[None, :]
        n = top + (bot - top) * fy[:, None]
        out += n * amp
        total += amp
        amp *= persist
    return out / total


def fbm1d(w, cell, seed, octaves=5, persist=0.5, ridged=False):
    """Periodic 1D fractal noise in [0,1]."""
    rng = np.random.default_rng(seed)
    x = np.arange(w, dtype=np.float32)
    out = np.zeros(w, np.float32)
    amp = 1.0
    total = 0.0
    for o in range(octaves):
        n = max(2, int(round(w / max(2.0, cell / (2 ** o)))))
        lat = rng.random(n, dtype=np.float32)
        u = x / (w / n)
        i0 = np.floor(u).astype(np.int32) % n
        i1 = (i0 + 1) % n
        f = u - np.floor(u)
        f = f * f * (3 - 2 * f)
        v = lat[i0] + (lat[i1] - lat[i0]) * f
        if ridged:
            v = 1.0 - np.abs(v * 2 - 1)
        out += v * amp
        total += amp
        amp *= persist
    return out / total


class Layer:
    """Float32 RGBA canvas (straight alpha)."""

    def __init__(self, w=W, h=H, opaque=False):
        self.w = w
        self.h = h
        self.rgb = np.zeros((h, w, 3), np.float32)
        self.a = np.ones((h, w), np.float32) if opaque else np.zeros((h, w), np.float32)

    def blend(self, color, mask, alpha=1.0, mode="normal"):
        """Blend a full-frame mask into the layer; work is restricted to the mask's bbox."""
        m = mask
        rows = np.flatnonzero(m.any(axis=1))
        if rows.size == 0:
            return
        cols = np.flatnonzero(m.any(axis=0))
        if cols.size == 0:
            return
        y0, y1 = int(rows[0]), int(rows[-1]) + 1
        x0, x1 = int(cols[0]), int(cols[-1]) + 1
        m = np.asarray(m[y0:y1, x0:x1], np.float32)
        a32 = np.float32(alpha)
        c = C(color) if isinstance(color, str) else np.asarray(color, np.float32)
        reg = self.rgb[y0:y1, x0:x1]
        areg = self.a[y0:y1, x0:x1]
        if mode == "add":
            t = m * a32
            reg += t[..., None] * c
            np.clip(reg, 0, 255, out=reg)
            areg += (1 - areg) * np.clip(t, 0, 1)
        elif mode == "mul":
            t = (m * a32)[..., None]
            reg *= (1 - t) + (c / 255.0) * t
        elif mode == "screen":
            t = (m * a32)[..., None]
            reg[:] = 255 - (255 - reg) * (1 - (c / 255.0) * t)
        else:
            t = (m * a32)[..., None]
            reg *= (1 - t)
            reg += c * t
            areg += (1 - areg) * (m * a32)

    def to_image(self):
        rgb = np.clip(self.rgb, 0, 255).astype(np.uint8)
        a = np.clip(self.a * 255, 0, 255).astype(np.uint8)
        if np.all(a == 255):
            return Image.fromarray(rgb, "RGB")
        return Image.fromarray(np.dstack([rgb, a]), "RGBA")


def _pmask(w, h, fn):
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    fn(d)
    return np.asarray(im, np.float32) / 255.0


def _bbox_pts(pts, w, h, pad=2):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = max(0, int(math.floor(min(xs))) - pad)
    x1 = min(w, int(math.ceil(max(xs))) + pad + 1)
    y0 = max(0, int(math.floor(min(ys))) - pad)
    y1 = min(h, int(math.ceil(max(ys))) + pad + 1)
    return x0, y0, x1, y1


def blend_region(dst, color, mask, x0, y0, alpha=1.0, mode="normal"):
    """Blend local mask placed at integer (x0,y0) into dst (clipped)."""
    mh, mw = mask.shape
    dx0 = max(0, -x0)
    dy0 = max(0, -y0)
    sx0 = max(0, x0)
    sy0 = max(0, y0)
    sx1 = min(dst.w, x0 + mw)
    sy1 = min(dst.h, y0 + mh)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    m = mask[dy0:dy0 + (sy1 - sy0), dx0:dx0 + (sx1 - sx0)]
    a32 = np.float32(alpha)
    mm = (m * a32).astype(np.float32, copy=False)
    c = C(color) if isinstance(color, str) else np.asarray(color, np.float32)
    reg = dst.rgb[sy0:sy1, sx0:sx1]
    if mode == "add":
        dst.rgb[sy0:sy1, sx0:sx1] = np.clip(reg + c * mm[..., None], 0, 255)
    elif mode == "screen":
        dst.rgb[sy0:sy1, sx0:sx1] = 255 - (255 - reg) * (1 - (c / 255.0) * mm[..., None])
    elif mode == "mul":
        dst.rgb[sy0:sy1, sx0:sx1] = reg * (1 - mm[..., None] + (c / 255.0) * mm[..., None])
    else:
        dst.rgb[sy0:sy1, sx0:sx1] = reg * (1 - mm[..., None]) + c * mm[..., None]
    ar = dst.a[sy0:sy1, sx0:sx1]
    dst.a[sy0:sy1, sx0:sx1] = ar + (1 - ar) * np.clip(mm, 0, 1)


def _offs(dst, pts, wrap_x):
    if not wrap_x:
        return [0]
    xs = [p[0] for p in pts]
    out = [0]
    if min(xs) < 0:
        out.append(dst.w)
    if max(xs) >= dst.w:
        out.append(-dst.w)
    return out


def fill_poly(dst, pts, color, alpha=1.0, wrap_x=True, mode="normal"):
    pts = [(float(x), float(y)) for x, y in pts]
    for off in _offs(dst, pts, wrap_x):
        sp = [(x + off, y) for x, y in pts]
        x0, y0, x1, y1 = _bbox_pts(sp, dst.w, dst.h)
        if x1 <= x0 or y1 <= y0:
            continue
        m = _pmask(x1 - x0, y1 - y0, lambda d: d.polygon([(x - x0, y - y0) for x, y in sp], fill=255))
        blend_region(dst, color, m, x0, y0, alpha, mode)


def fill_rect(dst, x0, y0, x1, y1, color, alpha=1.0, wrap_x=False, mode="normal"):
    """Inclusive-exclusive pixel rectangle (x1,y1 exclusive-ish)."""
    x0 = int(round(x0)); y0 = int(round(y0)); x1 = int(round(x1)); y1 = int(round(y1))
    if x1 <= x0 or y1 <= y0:
        return
    if wrap_x:
        for off in (0, -dst.w, dst.w):
            fill_rect(dst, x0 + off, y0, x1 + off, y1, color, alpha, False, mode)
        return
    cx0 = max(0, x0); cx1 = min(dst.w, x1)
    cy0 = max(0, y0); cy1 = min(dst.h, y1)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    hh, ww = cy1 - cy0, cx1 - cx0
    blend_region(dst, color, np.ones((hh, ww), np.float32), cx0, cy0, alpha, mode)


def fill_ellipse(dst, cx, cy, rx, ry, color, alpha=1.0, wrap_x=True, mode="normal"):
    for off in _offs(dst, [(cx - rx, cy - ry), (cx + rx, cy + ry)], wrap_x):
        x0 = max(0, int(math.floor(cx - rx + off)) - 1)
        x1 = min(dst.w, int(math.ceil(cx + rx + off)) + 2)
        y0 = max(0, int(math.floor(cy - ry)) - 1)
        y1 = min(dst.h, int(math.ceil(cy + ry)) + 2)
        if x1 <= x0 or y1 <= y0:
            continue
        m = _pmask(x1 - x0, y1 - y0, lambda d: d.ellipse(
            [cx - rx + off - x0, cy - ry - y0, cx + rx + off - x0, cy + ry - y0], fill=255))
        blend_region(dst, color, m, x0, y0, alpha, mode)


def draw_lines(dst, segs, color, width=2, alpha=1.0, wrap_x=True, mode="normal"):
    """segs: list of polylines [(x,y),...]"""
    flat = [p for s in segs for p in s]
    if not flat:
        return
    for off in _offs(dst, flat, wrap_x):
        sp = [[(x + off, y) for x, y in s] for s in segs]
        x0, y0, x1, y1 = _bbox_pts(flat, dst.w, dst.h, pad=width + 2)
        x0 = max(0, x0 - off if x0 + off < 0 else x0)
        # recompute bbox in shifted space
        xs = [p[0] for s in sp for p in s]
        ys = [p[1] for s in sp for p in s]
        x0 = max(0, int(math.floor(min(xs))) - width - 2)
        x1 = min(dst.w, int(math.ceil(max(xs))) + width + 3)
        y0 = max(0, int(math.floor(min(ys))) - width - 2)
        y1 = min(dst.h, int(math.ceil(max(ys))) + width + 3)
        if x1 <= x0 or y1 <= y0:
            continue

        def fn(d):
            for s in sp:
                d.line([(x - x0, y - y0) for x, y in s], fill=255, width=int(width), joint="curve")
                if width > 2:
                    r = width / 2.0 - 0.5
                    for x, y in (s[0], s[-1]):
                        d.ellipse([x - x0 - r, y - y0 - r, x - x0 + r, y - y0 + r], fill=255)
        m = _pmask(x1 - x0, y1 - y0, fn)
        blend_region(dst, color, m, x0, y0, alpha, mode)


def blit(dst, spr, x, y, wrap_x=True, alpha=1.0, additive=False):
    """Blit float RGBA sprite array (h,w,4) with rgb 0..255, a 0..1."""
    if spr.dtype != np.float32:
        spr = spr.astype(np.float32)
    sh, sw = spr.shape[:2]
    ys = np.arange(y, y + sh)
    xs = np.arange(x, x + sw)
    my = (ys >= 0) & (ys < dst.h)
    if wrap_x:
        mx = np.ones(sw, bool)
        xd = xs % dst.w
    else:
        mx = (xs >= 0) & (xs < dst.w)
        xd = xs[mx]
    if not my.any() or not mx.any():
        return
    s = spr[my][:, mx]
    m = s[..., 3:4] * alpha
    iy = ys[my]
    reg = dst.rgb[np.ix_(iy, xd)]
    if additive:
        dst.rgb[np.ix_(iy, xd)] = np.clip(reg + s[..., :3] * m, 0, 255)
    else:
        dst.rgb[np.ix_(iy, xd)] = reg * (1 - m) + s[..., :3] * m
    a_reg = dst.a[np.ix_(iy, xd)]
    dst.a[np.ix_(iy, xd)] = a_reg + (1 - a_reg) * m[..., 0]


def glow(dst, cx, cy, radius, color, strength=1.0, steps=7, power=2.2,
         wrap_x=True, additive=True, yscale=1.0, aspect=1.0):
    """Concentric-step glow halo (no blur)."""
    rx = radius * aspect
    ry = radius * yscale
    x0 = int(math.floor(cx - rx)) - 1
    x1 = int(math.ceil(cx + rx)) + 1
    y0 = max(0, int(math.floor(cy - ry)) - 1)
    y1 = min(dst.h, int(math.ceil(cy + ry)) + 2)
    if y1 <= y0 or x1 <= x0:
        return
    xs = np.arange(x0, x1)
    ys = np.arange(y0, y1)
    dx = (xs[None, :] - cx) / max(rx, 1e-3)
    dy = (ys[:, None] - cy) / max(ry, 1e-3)
    d = np.sqrt(dx * dx + dy * dy)
    band = np.minimum(np.floor(d * steps) / steps, 1.0)
    m = np.where(d < 1.0, np.clip(1.0 - band, 0.0, 1.0) ** power * strength, 0.0).astype(np.float32)
    if wrap_x:
        xi = xs % dst.w
    else:
        keep = (xs >= 0) & (xs < dst.w)
        m = m[:, keep]
        xi = xs[keep]
    if xi.size == 0:
        return
    c = C(color) if isinstance(color, str) else np.asarray(color, np.float32)
    if additive:
        reg = dst.rgb[np.ix_(ys, xi)]
        dst.rgb[np.ix_(ys, xi)] = np.clip(reg + c[None, None, :] * m[..., None], 0, 255)
    else:
        reg = dst.rgb[np.ix_(ys, xi)]
        dst.rgb[np.ix_(ys, xi)] = reg * (1 - m[..., None]) + c[None, None, :] * m[..., None]
    a_reg = dst.a[np.ix_(ys, xi)]
    dst.a[np.ix_(ys, xi)] = a_reg + (1 - a_reg) * np.clip(m, 0, 1)


def add_pixel(dst, x, y, color, alpha=1.0, wrap_x=True, mode="add"):
    x = int(round(x)) % dst.w if wrap_x else int(round(x))
    y = int(round(y))
    if not (0 <= x < dst.w and 0 <= y < dst.h):
        return
    c = C(color) if isinstance(color, str) else np.asarray(color, np.float32)
    if mode == "add":
        dst.rgb[y, x] = np.clip(dst.rgb[y, x] + c * alpha, 0, 255)
        dst.a[y, x] = dst.a[y, x] + (1 - dst.a[y, x]) * min(alpha, 1.0)
    else:
        dst.rgb[y, x] = dst.rgb[y, x] * (1 - alpha) + c * alpha
        dst.a[y, x] = dst.a[y, x] + (1 - dst.a[y, x]) * alpha



def sky_field(w, h, stops, power=1.0):
    """Vertical gradient field from list of (t, color) with t=0 bottom .. 1 top."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None] * np.ones((1, w), np.float32)
    t = np.clip(1.0 - y, 0, 1) ** power
    ts = np.array([s[0] for s in stops], np.float32)
    cs = np.array([hexc(s[1]) for s in stops], np.float32)
    out = np.zeros((h, w, 3), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(t, ts, cs[:, ch])
    return out


def dither_field(t, colors, strength=1.0, scale=1):
    return dither_map(np.clip(t, 0, 1), colors, strength, scale)


def quantize_field(t, colors, strength=1.0):
    return dither_map(np.clip(t, 0, 1), colors, strength)


def star_field(dst, n, seed, y0, y1, colors, size_bias=0.9, x0=0, x1=None, alpha=1.0):
    """Additive stars/dots."""
    rng = np.random.default_rng(seed)
    x1 = dst.w if x1 is None else x1
    cols = [C(c) for c in colors]
    for _ in range(n):
        x = rng.integers(x0, x1)
        y = rng.integers(y0, y1)
        b = rng.random() ** 2.2 * size_bias
        col = cols[rng.integers(0, len(cols))]
        if rng.random() < 0.10:
            for dx, dy, k in ((0, 0, 1.0), (1, 0, 0.45), (-1, 0, 0.45), (0, 1, 0.45), (0, -1, 0.45)):
                add_pixel(dst, (x + dx) % dst.w, y + dy, col, min(1.0, b * 1.5 * k * alpha), True, "add")
        else:
            add_pixel(dst, x % dst.w, y, col, min(1.0, (0.25 + 0.75 * b) * alpha), True, "add")



def ridge_mask(dst, heights):
    """Mask of everything at or below the per-column height array."""
    ys = np.arange(dst.h, dtype=np.float32)[:, None]
    return (ys >= heights[None, :]).astype(np.float32)


def rim_light(dst, heights, color, alpha=0.6, thickness=2, mode="normal"):
    """Thin highlight along a silhouette top edge (numpy field)."""
    ys = np.arange(dst.h, dtype=np.float32)[:, None]
    d = ys - heights[None, :]
    m = ((d >= 0) & (d < thickness)).astype(np.float32)
    dst.blend(color, m, alpha, mode)


def rim_light_fast(dst, heights, color, alpha=0.6, thickness=2, mode="normal"):
    """Bounding-box limited top-rim highlight for a full-width heightfield."""
    hs = np.clip(np.floor(heights).astype(np.int32) - 1, 0, dst.h - 1)
    cols = np.arange(dst.w)
    for k in range(thickness):
        yy = np.clip(hs + k, 0, dst.h - 1)
        c = C(color) if isinstance(color, str) else np.asarray(color, np.float32)
        reg = dst.rgb[yy, cols]
        a = np.float32(alpha)
        if mode == "add":
            dst.rgb[yy, cols] = np.clip(reg + c * a, 0, 255)
        else:
            dst.rgb[yy, cols] = reg * (1 - a) + c * a
        dst.a[yy, cols] = 1.0


def finish(dst, path, rgba=False):
    im = dst.to_image()
    if rgba and im.mode != "RGBA":
        im = im.convert("RGBA")  # opaque RGBA (alpha = 255), for layers specified as RGBA
    im.save(path, compress_level=6)
    return im


# ----------------------------------------------------------------------------
#  Silhouette helpers
# ----------------------------------------------------------------------------

def shift_mask(m, dx, dy, wrap_x=True):
    h, w = m.shape
    ys = np.clip(np.arange(h) - dy, 0, h - 1)
    if wrap_x:
        xs = (np.arange(w) - dx) % w
    else:
        xs = np.clip(np.arange(w) - dx, 0, w - 1)
    return m[np.ix_(ys, xs)]


def edge_rim(m, dx, dy, wrap_x=True):
    """Pixels of mask m whose neighbour at (dx,dy) is outside the mask
    (i.e. rim facing the light located in direction (dx,dy))."""
    return m * (1.0 - shift_mask(m, dx, dy, wrap_x))


def mask_poly(w, h, pts):
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
    return np.asarray(im, np.float32) / 255.0


def mask_polys(w, h, polys):
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for pts in polys:
        d.polygon([(float(x), float(y)) for x, y in pts], fill=255)
    return np.asarray(im, np.float32) / 255.0


def mask_ellipse(w, h, cx, cy, rx, ry):
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    return np.asarray(im, np.float32) / 255.0


def mask_rect(w, h, x0, y0, x1, y1):
    m = np.zeros((h, w), np.float32)
    x0 = int(max(0, round(x0)))
    y0 = int(max(0, round(y0)))
    x1 = int(min(w, round(x1)))
    y1 = int(min(h, round(y1)))
    if x1 > x0 and y1 > y0:
        m[y0:y1, x0:x1] = 1.0
    return m


def mask_line(w, h, pts, width=1):
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    d.line([(float(x), float(y)) for x, y in pts], fill=255, width=int(width), joint="curve")
    if width > 2:
        r = width / 2.0 - 0.5
        for x, y in pts:
            d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    return np.asarray(im, np.float32) / 255.0


def wrap_mask_x(m, x, w):
    """Return mask (h, w) of local mask m placed at x with horizontal wrap."""
    out = np.zeros((m.shape[0], w), np.float32)
    xs = (np.arange(m.shape[1]) + int(x)) % w
    out[:, xs] = np.maximum(out[:, xs], m)
    return out


def add_local(dst, local_mask, x, y, color, alpha=1.0, mode="normal"):
    """Composite a local (h,w) mask placed at (x,y) with horizontal wrap."""
    mh, mw = local_mask.shape
    ys = np.arange(y, y + mh)
    my = (ys >= 0) & (ys < dst.h)
    if not my.any():
        return
    xs = (np.arange(mw) + int(x)) % dst.w
    mm = local_mask[my]
    c = np.asarray(color, np.float32)
    iy = ys[my]
    reg = dst.rgb[np.ix_(iy, xs)]
    ma = (mm * alpha)[..., None]
    if mode == "add":
        dst.rgb[np.ix_(iy, xs)] = np.clip(reg + c * ma, 0, 255)
    elif mode == "screen":
        dst.rgb[np.ix_(iy, xs)] = 255 - (255 - reg) * (1 - (c / 255.0) * ma)
    else:
        dst.rgb[np.ix_(iy, xs)] = reg * (1 - ma) + c * ma
    a_reg = dst.a[np.ix_(iy, xs)]
    dst.a[np.ix_(iy, xs)] = a_reg + (1 - a_reg) * np.clip(mm * alpha, 0, 1)


def local_rim(local_mask, dx, dy):
    """Rim of a local mask (no wrap)."""
    return local_mask * (1.0 - shift_mask(local_mask, dx, dy, wrap_x=False))


def sky_by_y(w, h, stops, power=1.0):
    """stops: [(y_px, color), ...] sorted ascending or descending in y."""
    ys = np.arange(h, dtype=np.float32)
    stops = sorted(stops, key=lambda s: s[0])
    sy = np.array([s[0] for s in stops], np.float32)
    cs = np.array([hexc(s[1]) for s in stops], np.float32)
    yy = np.clip(ys, sy[0], sy[-1])
    if power != 1.0:
        u = (yy - sy[0]) / (sy[-1] - sy[0] + 1e-9)
        yy = sy[0] + (u ** power) * (sy[-1] - sy[0])
    out = np.zeros((h, w, 3), np.float32)
    for ch in range(3):
        out[:, :, ch] = np.interp(yy, sy, cs[:, ch])[:, None]
    return out


def sample_ramp(colors, n):
    """Resample a colour ramp list to n entries."""
    cs = np.array([hexc(c) for c in colors], np.float32)
    idx = np.linspace(0, len(cs) - 1, n)
    out = np.zeros((n, 3), np.float32)
    for ch in range(3):
        out[:, ch] = np.interp(idx, np.arange(len(cs)), cs[:, ch])
    return [tuple(int(round(v)) for v in row) for row in out]


def dither_sky(w, h, stops, ramp_colors, n=18, strength=0.9, power=1.0, noise_amp=0.0, seed=0):
    sky = sky_by_y(w, h, stops, power)
    ramp = sample_ramp(ramp_colors, n)
    cols = np.array([hexc(c) for c in ramp], np.float32)
    lum = cols.mean(axis=1)
    slum = sky.mean(axis=2)
    lo, hi = lum.min(), lum.max()
    t = (slum - lo) / (hi - lo + 1e-6)
    if noise_amp > 0:
        t = t + (value_noise(w, h, 160, 160, seed, 3) - 0.5) * noise_amp
    return dither_map(np.clip(t, 0, 1), ramp, strength)


def ash_specks(dst, n, seed, y0, y1, colors, x0=0, x1=None, glow_frac=0.35,
               big_frac=0.08, alpha=1.0, drift=0.0):
    rng = np.random.default_rng(seed)
    x1 = dst.w if x1 is None else x1
    cols = [C(c) for c in colors]
    for _ in range(n):
        x = rng.uniform(x0, x1) + drift * rng.random()
        y = rng.uniform(y0, y1)
        col = cols[rng.integers(0, len(cols))]
        r = rng.random()
        a = (0.35 + 0.65 * rng.random()) * alpha
        if r < big_frac:
            for dx, dy, k in ((0, 0, 1.0), (1, 0, 0.55), (-1, 0, 0.55), (0, 1, 0.55), (0, -1, 0.55)):
                add_pixel(dst, int(x) + dx, int(y) + dy, col, a * k, True, "add")
            glow(dst, int(x), int(y), 7, col, 0.22 * a, steps=4, power=2.0)
        elif r < glow_frac:
            add_pixel(dst, int(x), int(y), col, a, True, "add")
            add_pixel(dst, int(x) + 1, int(y), col, a * 0.4, True, "add")
            add_pixel(dst, int(x), int(y) + 1, col, a * 0.4, True, "add")
            glow(dst, int(x), int(y), 5, col, 0.18 * a, steps=4, power=2.0)
        else:
            add_pixel(dst, int(x), int(y), col, a, True, "add")


# ----------------------------------------------------------------------------
#  1. TITLE BACKGROUND
# ----------------------------------------------------------------------------

def cloud_band(dst, seed, y_center, thick, color, alpha, stretch=220, detail=46,
               edge_color=None, rim_alpha=0.4, threshold=0.48, wrap_x=False,
               y_wobble=28, half=True, lit_bottom=False):
    """One layer of horizontally-stretched stratus clouds (chunky noise)."""
    if half:
        w2, h2 = W // 2, H // 2
        n = value_noise(w2, h2, stretch / 2, detail / 2, seed, 3, 0.55, wrap_x=wrap_x)
        n2 = value_noise(w2, h2, stretch * 0.18, detail * 0.3, seed + 7, 1, wrap_x=wrap_x)
        n = np.repeat(np.repeat(n, 2, 0), 2, 1)
        n2 = np.repeat(np.repeat(n2, 2, 0), 2, 1)
    else:
        n = value_noise(W, H, stretch, detail, seed, 3, 0.55, wrap_x=wrap_x)
        n2 = value_noise(W, H, stretch * 0.35, detail * 0.6, seed + 7, 2, wrap_x=wrap_x)
    ys = np.arange(H, dtype=np.float32)[:, None]
    wob = (fbm1d(W, 520, seed + 3, 3) - 0.5) * y_wobble
    yc = y_center + wob[None, :]
    prof = np.exp(-((ys - yc) / thick) ** 2)
    dens = prof * 1.15 - threshold + (n - 0.5) * 2.6 + (n2 - 0.5) * 0.9
    m = smoothstep(-0.02, 0.14, dens)
    if edge_color is not None:
        if lit_bottom:
            e = np.clip(1.0 - np.abs(ys - (yc + thick * 0.42)) / (thick * 0.42), 0, 1)
        else:
            e = np.clip(1.0 - np.abs(ys - (yc - thick * 0.42)) / (thick * 0.42), 0, 1)
        dst.blend(edge_color, m * (0.25 + 0.75 * e), alpha * rim_alpha, "normal")
    dst.blend(color, m, alpha, "normal")
    # denser core
    core = smoothstep(0.28, 0.52, dens)
    dst.blend(color, core, alpha * 0.55, "normal")
    return m


def ring_arc(dst, cx, cy, rx, ry, thick, color, alpha=0.6, gaps=(), wrap_x=False,
             mode="add", aspect_y=1.0):
    """Broken elliptical halo ring (pixel-stepped). gaps = [(a0,a1),...] radians."""
    x0 = int(cx - rx - thick - 2); x1 = int(cx + rx + thick + 3)
    y0 = max(0, int(cy - (ry + thick) * aspect_y - 2)); y1 = min(dst.h, int(cy + (ry + thick) * aspect_y + 3))
    xs = np.arange(x0, x1)
    ys = np.arange(y0, y1)
    dx = xs[None, :] - cx
    dy = (ys[:, None] - cy) / aspect_y
    rr = np.sqrt(dx * dx + dy * dy)
    # elliptical radius approximation
    ang = np.arctan2(dy / max(ry, 1e-3), dx / max(rx, 1e-3))
    ell = np.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    dist_px = np.abs(ell - 1.0) * min(rx, ry)
    m = (dist_px < thick).astype(np.float32)
    for a0, a1 in gaps:
        m *= ~((ang > a0) & (ang < a1))
    # angular gradient fade near gaps: none, crisp is fine
    if wrap_x:
        xi = xs % dst.w
        keep = None
    else:
        keep = (xs >= 0) & (xs < dst.w)
        xi = xs[keep]
        m = m[:, keep] if keep is not None else m
    if xi.size == 0:
        return
    c = C(color) if isinstance(color, str) else np.asarray(color, np.float32)
    reg = dst.rgb[np.ix_(ys, xi)]
    mm = m * alpha
    if mode == "add":
        dst.rgb[np.ix_(ys, xi)] = np.clip(reg + c * mm[..., None], 0, 255)
    else:
        dst.rgb[np.ix_(ys, xi)] = reg * (1 - mm[..., None]) + c * mm[..., None]
    ar = dst.a[np.ix_(ys, xi)]
    dst.a[np.ix_(ys, xi)] = ar + (1 - ar) * np.clip(mm, 0, 1)


def gothic_tower_polys(x, base_y, w, h, spire=0.6, broken=0.0, seed=0, buttress=True, steps=True):
    """Polygon list for a gothic tower silhouette."""
    rng = np.random.default_rng(seed)
    polys = []
    top = base_y - h
    shaft_top_w = w * 0.86
    if broken > 0:
        k = 7
        pts = []
        for i in range(k + 1):
            u = i / k
            px = x + shaft_top_w / 2 - shaft_top_w * u
            py = top + 4 + (rng.random() ** 1.6) * broken * h
            pts.append((px, py))
        body = [(x - w / 2, base_y)] + pts + [(x + w / 2, base_y)]
    else:
        body = [(x - w / 2, base_y), (x - shaft_top_w / 2, top + 4),
                (x + shaft_top_w / 2, top + 4), (x + w / 2, base_y)]
    polys.append(body)
    if broken <= 0:
        sh = h * spire * 0.45
        polys.append([(x - shaft_top_w * 0.56, top + 8), (x, top + 4 - sh), (x + shaft_top_w * 0.56, top + 8)])
        for sx in (-1, 1):
            px = x + sx * shaft_top_w * 0.44
            polys.append([(px - 2.5, top + 6), (px, top - h * 0.09), (px + 2.5, top + 6)])
        polys.append([(x - 0.8, top + 4 - sh), (x, top - 4 - sh - h * 0.06), (x + 0.8, top + 4 - sh)])
    if buttress:
        for sx in (-1, 1):
            bw = w * 0.16
            bh = h * 0.55
            bx = x + sx * (w / 2 - 1)
            polys.append([(bx, base_y), (bx, base_y - bh),
                          (bx + sx * bw, base_y - bh * 0.82), (bx + sx * bw, base_y)])
    if steps:
        polys.append([(x - w * 0.62, base_y + 6), (x + w * 0.62, base_y + 6),
                      (x + w * 0.62, base_y), (x - w * 0.62, base_y)])
    return polys


def gothic_window_pts(cx, top, w, h, pointed=True):
    pts = [(cx - w / 2, top + h), (cx - w / 2, top + w * 0.55)]
    if pointed:
        pts += [(cx - w * 0.36, top + w * 0.2), (cx, top), (cx + w * 0.36, top + w * 0.2)]
    else:
        pts += [(cx - w * 0.35, top + w * 0.08), (cx, top), (cx + w * 0.35, top + w * 0.08)]
    pts += [(cx + w / 2, top + w * 0.55), (cx + w / 2, top + h)]
    return pts


def draw_banner(dst, x, y, length, w_top, color, color_dark, emblem=None, seed=0, wrap_x=False,
                flag=False, trim=None):
    """Tattered hanging banner (dark silhouette-friendly)."""
    rng = np.random.default_rng(seed)
    n = 6
    left = []
    right = []
    for i in range(n + 1):
        u = i / n
        y0 = y + length * u
        sway = (rng.random() - 0.5) * 3.0 * u
        ww = w_top * (1.0 - 0.18 * u)
        left.append((x - ww / 2 + sway, y0))
        right.append((x + ww / 2 + sway, y0))
    # tattered bottom: zig-zag teeth
    bot = []
    teeth = 3
    for k in range(teeth):
        u0 = k / teeth
        u1 = (k + 0.5) / teeth
        u2 = (k + 1) / teeth
        xl = left[-1][0] + (right[-1][0] - left[-1][0]) * u0
        xm = left[-1][0] + (right[-1][0] - left[-1][0]) * u1
        xr = left[-1][0] + (right[-1][0] - left[-1][0]) * u2
        yb = y + length
        bot.append((xl, yb - (k % 2) * 2))
        bot.append((xm, yb + rng.uniform(4, 12)))
        bot.append((xr, yb - ((k + 1) % 2) * 2 + 1))
    poly = left + bot[::-1] + right[::-1]
    fill_poly(dst, poly, color, 1.0, wrap_x)
    # fold shading
    fill_poly(dst, [left[1], (x - w_top * 0.12, y + length * 0.5), (x - w_top * 0.10, y + length * 0.82),
                    left[-1], (left[-1][0] + 2, y + length * 0.4)], color_dark, 0.55, wrap_x)
    fill_poly(dst, [(right[1][0] - 3, y + length * 0.25), (right[-1][0] - 3, right[-1][1]),
                    (right[-1][0], right[-1][1])], color_dark, 0.35, wrap_x)
    if trim:
        draw_lines(dst, [[(p[0], p[1]) for p in left[1:-1]]], trim, 2, 0.8, wrap_x)
    if emblem:
        cx = x
        cy = y + length * 0.42
        fill_poly(dst, [(cx, cy - 8), (cx + 5, cy), (cx, cy + 8), (cx - 5, cy)], emblem, 0.9, wrap_x)


def gen_title():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    rng = np.random.default_rng(101)

    # --- sky: bruised twilight ------------------------------------------------
    stops = [(0, "#05061a"), (70, "#0b0d2c"), (150, "#181645"), (230, "#2a1a56"),
             (300, "#401f64"), (350, "#5c276d"), (400, "#82336f"), (440, "#ad4767"),
             (474, "#d06858"), (496, "#c25f55"), (520, "#7a3d55"), (560, "#3a2440"), (600, "#1c1430")]
    ramp = ["#05061a", "#0b0d2c", "#181645", "#2a1a56", "#401f64", "#5c276d",
            "#82336f", "#ad4767", "#d06858", "#e89066"]
    sky = dither_sky(W, H, stops, ramp, n=22, strength=0.95, noise_amp=0.08, seed=11)
    dst.rgb[:] = sky

    # subtle cold streaks in upper sky
    w2, h2 = W // 2, H // 2
    st = value_noise(w2, h2, 70, 250, 19, 3, wrap_x=False)
    st = smoothstep(0.52, 0.82, st) * smoothstep(330, 40, np.arange(h2, dtype=np.float32)[:, None])
    st = np.repeat(np.repeat(st, 2, 0), 2, 1)
    dst.blend("#1c3c6c", st, 0.30, "screen")

    # --- stars ---------------------------------------------------------------
    star_field(dst, 440, 21, 0, 330, ["#c8d4ff", "#9fb2e8", "#e8e2ff", "#7a8fd0"], 0.95, alpha=0.85)
    star_field(dst, 70, 22, 0, 250, ["#ffffff", "#cfe6ff"], 1.0, alpha=0.95)

    # --- pale moon -----------------------------------------------------------
    mx, my, mr = 1050, 124, 36
    glow(dst, mx, my, 200, (54, 68, 126), 0.55, steps=9, power=2.0, additive=True)
    glow(dst, mx, my, 92, (112, 124, 188), 0.5, steps=7, power=2.0, additive=True)
    moon = mask_ellipse(W, H, mx, my, mr, mr)
    dst.blend("#c9c6e4", moon, 0.95)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = ((xx - (mx - 10)) ** 2 + (yy - (my - 10)) ** 2) ** 0.5
    shade = np.clip((d - mr * 0.35) / (mr * 1.15), 0, 1)
    dst.blend("#8e8cc0", moon * (shade > 0.45), 0.55)
    dst.blend("#6a6a9c", moon * (shade > 0.78), 0.6)
    mar = value_noise(W, H, 22, 22, 31, 2, wrap_x=False)
    dst.blend("#a7a4cf", moon * (mar > 0.58), 0.55)
    rim = moon * (1 - shift_mask(moon, 3, 3, False))
    dst.blend("#f3f0ff", rim, 0.9, "add")

    # --- clouds ---------------------------------------------------------------
    cloud_band(dst, 41, 396, 24, "#8a3c72", 0.72, stretch=300, detail=30, edge_color="#e08a78",
               rim_alpha=0.65, threshold=0.44, y_wobble=18, lit_bottom=True)
    cloud_band(dst, 42, 352, 24, "#5b2a6c", 0.80, stretch=260, detail=30, edge_color="#c8708c",
               rim_alpha=0.50, threshold=0.46, y_wobble=22, lit_bottom=True)
    cloud_band(dst, 46, 300, 26, "#3c215c", 0.84, stretch=300, detail=34, edge_color="#9a549a",
               rim_alpha=0.42, threshold=0.46, y_wobble=26, lit_bottom=True)
    cloud_band(dst, 43, 234, 30, "#261848", 0.88, stretch=340, detail=40, edge_color="#6a4696",
               rim_alpha=0.35, threshold=0.46, y_wobble=30, lit_bottom=False)
    cloud_band(dst, 44, 160, 38, "#171236", 0.90, stretch=380, detail=52, edge_color="#44387e",
               rim_alpha=0.30, threshold=0.44, y_wobble=26, lit_bottom=False)
    cloud_band(dst, 45, 72, 46, "#0c0b25", 0.92, stretch=440, detail=58, edge_color="#26265a",
               rim_alpha=0.25, threshold=0.44, y_wobble=20, lit_bottom=False)
    cloud_band(dst, 47, 18, 34, "#090820", 0.92, stretch=380, detail=52, edge_color="#1c1c4a",
               rim_alpha=0.25, threshold=0.44, y_wobble=14, lit_bottom=False)

    # --- jagged mountains -----------------------------------------------------
    def mountain_layer(seed, base, amp, color, rim, rim_a=0.5, cell=190, rough=0.62):
        r = fbm1d(W, cell, seed, 6, rough, ridged=True)
        r2 = fbm1d(W, cell * 0.22, seed + 5, 4, 0.55)
        hts = base - (r ** 1.7) * amp - (r2 - 0.5) * amp * 0.12
        m = ridge_mask(dst, hts)
        dst.blend(color, m, 1.0)
        rim_light_fast(dst, hts, rim, rim_a, 2, "normal")
        return hts

    r_a = fbm1d(W, 230, 51, 6, 0.60, ridged=True)
    hts_a = 476 - (r_a ** 1.7) * 205
    dst.blend("#3a2a63", ridge_mask(dst, hts_a), 1.0)
    rim_light_fast(dst, hts_a, "#7a5a94", 0.55, 2, "normal")
    facet = smoothstep(0.58, 0.78, value_noise(w2, h2, 16, 36, 52, 2, wrap_x=False))
    facet = np.repeat(np.repeat(facet, 2, 0), 2, 1)
    dst.blend("#6b5290", ridge_mask(dst, hts_a) * facet, 0.5)
    # shadow facets
    shad = smoothstep(0.56, 0.74, np.roll(value_noise(w2, h2, 14, 30, 56, 2, wrap_x=False), 6, axis=1))
    shad = np.repeat(np.repeat(shad, 2, 0), 2, 1)
    dst.blend("#2a1f55", ridge_mask(dst, hts_a) * shad, 0.5)
    hts_b = mountain_layer(53, 498, 140, "#251c49", "#5b4786", 0.5, cell=150, rough=0.66)

    # horizon fog
    fog_n = value_noise(w2, h2, 150, 12, 55, 3, wrap_x=False)
    fog_n = np.repeat(np.repeat(fog_n, 2, 0), 2, 1)
    ys = np.arange(H, dtype=np.float32)[:, None]
    fog = np.clip(np.exp(-((ys - 480) / 22.0) ** 2) * (0.55 + fog_n * 0.9), 0, 1)
    dst.blend("#8a4a72", fog, 0.62)
    fog2 = np.clip(np.exp(-((ys - 498) / 14.0) ** 2) * (0.5 + fog_n * 0.8), 0, 1)
    dst.blend("#b06a6e", fog2, 0.42, "screen")

    # ======================= THE ETERNAL FLAME CATHEDRAL =======================
    bx, by = 712, 506
    beacon = Layer(W, H)

    # hill the cathedral stands on
    fill_poly(beacon, [(560, 540), (592, 512), (640, 502), (700, 498), (760, 500), (820, 508), (866, 540)], "#1c173e", 1.0, False)

    # --- far surrounding city at its feet
    rngc = np.random.default_rng(77)
    for _ in range(56):
        cx = rngc.normal(bx, 180)
        if abs(cx - bx) < 118:
            continue
        bw = rngc.uniform(10, 26)
        bh = rngc.uniform(14, 54)
        top = 512 - bh
        fill_rect(beacon, cx - bw / 2, top, cx + bw / 2, 540, "#1a163c", 1.0, False)
        if rngc.random() < 0.6:
            fill_poly(beacon, [(cx - bw * 0.62, top), (cx, top - rngc.uniform(8, 28)), (cx + bw * 0.62, top)], "#1a163c", 1.0, False)

    # --- terraces, plinth
    fill_rect(beacon, bx - 136, 486, bx + 136, 506, "#231e4a", 1.0, False)
    fill_rect(beacon, bx - 118, 472, bx + 118, 488, "#282250", 1.0, False)
    fill_rect(beacon, bx - 100, 458, bx + 100, 474, "#2c2557", 1.0, False)
    for k in range(8):
        fill_rect(beacon, bx - 98 + k * 24, 458, bx - 86 + k * 24, 474, "#3a3270", 0.55, False)

    # --- nave (lower cathedral body) x 632..792, y 420..462
    nave = [(bx - 82, 462), (bx - 82, 436), (bx - 70, 420), (bx - 58, 436), (bx - 58, 462 - 0)]
    fill_poly(beacon, nave, "#2b2558", 1.0, False)
    fill_poly(beacon, [(bx + 58, 462), (bx + 58, 432), (bx + 70, 414), (bx + 82, 432), (bx + 82, 462)], "#2b2558", 1.0, False)
    fill_rect(beacon, bx - 58, 430, bx + 58, 462, "#2f2860", 1.0, False)
    # great gable over the nave
    fill_poly(beacon, [(bx - 60, 432), (bx, 394), (bx + 60, 432)], "#31296a", 1.0, False)
    fill_poly(beacon, [(bx - 42, 432), (bx, 404), (bx + 42, 432)], "#241e50", 1.0, False)

    # --- left tower (shorter, broken)
    lt_x0, lt_x1 = bx - 100, bx - 52
    fill_poly(beacon, [(lt_x0, 466), (lt_x0, 372), (lt_x0 + 7, 348), (lt_x0 + 13, 362), (lt_x0 + 20, 336),
                       (lt_x0 + 27, 356), (lt_x0 + 34, 344), (lt_x0 + 41, 366), (lt_x0 + 48, 360),
                       (lt_x1, 374), (lt_x1, 466)], "#2c2559", 1.0, False)
    # --- right tower (taller, broken spire)
    rt_x0, rt_x1 = bx + 52, bx + 100
    fill_poly(beacon, [(rt_x0, 466), (rt_x0, 346), (rt_x0 + 5, 330), (rt_x0 + 11, 350), (rt_x0 + 17, 306),
                       (rt_x0 + 23, 328), (rt_x0 + 30, 280), (rt_x0 + 37, 318), (rt_x0 + 43, 334),
                       (rt_x1, 350), (rt_x1, 466)], "#2c2559", 1.0, False)
    # --- central great tower / belfry
    fill_rect(beacon, bx - 30, 322, bx + 30, 402, "#332b67", 1.0, False)
    fill_poly(beacon, [(bx - 36, 326), (bx - 30, 326), (bx - 30, 316), (bx - 34, 308), (bx - 38, 316)], "#332b67", 1.0, False)
    fill_poly(beacon, [(bx + 36, 326), (bx + 30, 326), (bx + 30, 316), (bx + 34, 308), (bx + 38, 316)], "#332b67", 1.0, False)
    fill_rect(beacon, bx - 26, 262, bx + 26, 326, "#372e6e", 1.0, False)
    # broken crown of the spire (jagged, ring-like)
    crown = [(bx - 28, 266), (bx - 30, 232), (bx - 24, 244), (bx - 20, 208), (bx - 14, 230),
             (bx - 8, 196), (bx - 3, 222), (bx + 2, 190), (bx + 7, 224), (bx + 13, 204),
             (bx + 18, 234), (bx + 24, 214), (bx + 29, 246), (bx + 27, 268)]
    fill_poly(beacon, crown, "#3a3172", 1.0, False)
    # broken hollow inside the crown
    fill_poly(beacon, [(bx - 15, 264), (bx - 12, 236), (bx - 4, 246), (bx + 3, 228), (bx + 11, 250), (bx + 15, 264)], "#0d0c26", 1.0, False)

    # flying buttresses
    for (x0, y0, x1, y1, bulge) in ((bx - 52, 392, bx - 30, 360, -8), (bx - 100, 398, bx - 82, 438, -6),
                                    (bx + 52, 380, bx + 30, 352, 8), (bx + 100, 376, bx + 82, 436, 6)):
        pts = [(x0, y0), ((x0 + x1) / 2, (y0 + y1) / 2 - 18 + bulge), (x1, y1), (x1, y1 + 8),
               ((x0 + x1) / 2, (y0 + y1) / 2 - 8 + bulge), (x0, y0 + 9)]
        fill_poly(beacon, pts, "#2a2358", 1.0, False)
    # buttress piers at the outer edges
    fill_poly(beacon, [(bx - 116, 468), (bx - 116, 430), (bx - 111, 414), (bx - 106, 430), (bx - 106, 468)], "#241f4c", 1.0, False)
    fill_poly(beacon, [(bx + 106, 468), (bx + 106, 426), (bx + 111, 408), (bx + 116, 426), (bx + 116, 468)], "#241f4c", 1.0, False)

    # carved string courses
    for yy, hw in ((456, 84), (438, 60), (394, 32), (332, 28), (268, 28)):
        fill_rect(beacon, bx - hw, yy, bx + hw, yy + 3, "#463c82", 0.85, False)
        fill_rect(beacon, bx - hw, yy + 3, bx + hw, yy + 5, "#181436", 0.9, False)
    # vertical buttress strips on the central tower
    for sx in (-1, 1):
        fill_rect(beacon, bx + sx * 28 - 3, 268, bx + sx * 28 + 3, 392, "#3f3579", 0.9, False)
        fill_rect(beacon, bx + sx * 28 + 3 * sx, 268, bx + sx * 28 + 5 * sx, 392, "#1a1638", 0.9, False)

    bm = beacon.a.copy()
    # small arches/niches cut into the nave: darker recesses
    for dx in (-44, -22, 0, 22, 44):
        nm = mask_poly(W, H, gothic_window_pts(bx + dx, 438, 10, 18))
        beacon.rgb[:] = beacon.rgb * (1 - (nm * 0.85)[..., None]) + C("#14112e") * (nm * 0.85)[..., None]
    for dx in (-84, -70):
        nm = mask_poly(W, H, gothic_window_pts(bx + dx, 388, 7, 16))
        beacon.rgb[:] = beacon.rgb * (1 - (nm * 0.85)[..., None]) + C("#14112e") * (nm * 0.85)[..., None]
    for dx in (70, 84):
        nm = mask_poly(W, H, gothic_window_pts(bx + dx, 380, 7, 16))
        beacon.rgb[:] = beacon.rgb * (1 - (nm * 0.85)[..., None]) + C("#14112e") * (nm * 0.85)[..., None]

    # rim lighting: moon on the right, cool sky above, ember glow at top
    for (dx, dy, col, a) in ((2, 0, "#8f8ad2", 0.75), (0, 2, "#7c78c0", 0.60), (-2, 0, "#4a4490", 0.40)):
        e = edge_rim(bm, dx, dy, False)
        beacon.rgb[:] = beacon.rgb * (1 - (e * a)[..., None]) + C(col) * (e * a)[..., None]
    # blue wash on upper part of the tower, warm underlight low
    bluewash = np.clip((400 - ys) / 160.0, 0, 1) * bm
    beacon.rgb[:] = beacon.rgb * (1 - (bluewash * 0.35)[..., None]) + C("#3a5a9c") * (bluewash * 0.35)[..., None]
    warmwash = np.clip((ys - 440) / 40.0, 0, 1) * bm
    beacon.rgb[:] = beacon.rgb * (1 - (warmwash * 0.22)[..., None]) + C("#c9606a") * (warmwash * 0.22)[..., None]

    # windows: cold blue in the upper tower, warm amber lower down
    def paint_window(pts, color, alpha=1.0):
        # bbox-local version of mask_poly(...) * (beacon.a > 0.5)
        x0, y0, x1, y1 = _bbox_pts(pts, W, H)
        m = _pmask(x1 - x0, y1 - y0, lambda d: d.polygon([(x - x0, y - y0) for x, y in pts], fill=255))
        m = m * (beacon.a[y0:y1, x0:x1] > 0.5)
        mm = (m * alpha)[..., None]
        reg = beacon.rgb[y0:y1, x0:x1]
        beacon.rgb[y0:y1, x0:x1] = reg * (1 - mm) + C(color) * mm

    wmasks = []
    for wx, wy, ww, wh, wc in (
            (bx - 14, 274, 9, 26, "#8fd8ff"), (bx + 14, 274, 9, 26, "#8fd8ff"), (bx, 282, 8, 30, "#bfeaff"),
            (bx - 76, 392, 8, 22, "#7fc8f8"), (bx - 64, 392, 8, 22, "#7fc8f8"),
            (bx + 64, 386, 8, 22, "#7fc8f8"), (bx + 76, 386, 8, 22, "#7fc8f8"),
            (bx - 61, 356, 8, 18, "#ffb45a"), (bx + 61, 342, 8, 18, "#ffb45a"), (bx + 61, 368, 8, 16, "#7fc8f8"),
            (bx - 14, 352, 8, 22, "#ffb45a"), (bx + 14, 352, 8, 22, "#ffb45a"),
            (bx - 78, 448, 8, 14, "#ffb45a"), (bx - 66, 448, 8, 14, "#ffb45a"),
            (bx + 68, 444, 8, 14, "#ffb45a"), (bx + 80, 444, 8, 14, "#ffb45a")):
        m = paint_window(gothic_window_pts(wx, wy, ww, wh), wc, 0.95)
        wmasks.append((wx, wy + wh * 0.6, wc, ww))
    # transom lines in windows
    for wx, wy, wc, ww in wmasks:
        beacon.rgb[int(wy - 3):int(wy), wx - ww // 2:wx + ww // 2 + 1] *= 0.55

    # rose window (broken) on the great gable
    rcx, rcy, rr = bx, 414, 15
    rose = mask_ellipse(W, H, rcx, rcy, rr, rr)
    beacon.rgb[:] = beacon.rgb * (1 - (rose * 0.95)[..., None]) + C("#16264a") * (rose * 0.95)[..., None]
    rose_ring = edge_rim(rose, 0, 4, False) + edge_rim(rose, 0, -4, False)
    for ang, col in ((0.0, "#ffb45a"), (math.pi / 2, "#7fd8ff"), (math.pi, "#e06aa0"), (-math.pi / 2, "#7fd8ff")):
        px, py = rcx + math.cos(ang) * rr * 0.52, rcy + math.sin(ang) * rr * 0.52
        pm = mask_poly(W, H, [(rcx, rcy - 1), (rcx + 2, rcy), (rcx, rcy + 1), (rcx - 2, rcy)])
        qm = mask_ellipse(W, H, px, py, 3.6, 3.6) * rose * (1 - (rose * (1 - edge_rim(rose, 0, 4, False)) == 0) * 1.0)
        beacon.rgb[:] = beacon.rgb * (1 - (qm * 0.9)[..., None]) + C(col) * (qm * 0.9)[..., None]
    hub = mask_ellipse(W, H, rcx, rcy, 3, 3)
    beacon.rgb[:] = beacon.rgb * (1 - (hub * 0.9)[..., None]) + C("#ffe0a0") * (hub * 0.9)[..., None]

    dst.rgb[:] = dst.rgb * (1 - beacon.a[..., None]) + beacon.rgb * beacon.a[..., None]
    # glow from some windows / rose window
    glow(dst, rcx, rcy, 46, (255, 180, 120), 0.28, steps=6, power=2.0, wrap_x=False)
    glow(dst, bx, 292, 40, (90, 170, 250), 0.28, steps=6, power=2.0, wrap_x=False)

    # --- the dying ember in the broken crown ----------------------------------
    ex, ey = bx, 172
    # dark cage ribs arcing around the ember
    ribs = []
    for k in (-2, -1, 1, 2):
        pts = []
        for i in range(13):
            u = i / 12.0
            ang = math.pi * (1.0 - u)
            px = ex + math.cos(ang) * (20 + abs(k) * 7) * (0.65 + 0.35 * u)
            py = ey + 34 - u * 74 + abs(k) * 6 * math.sin(ang)
            pts.append((px + k * 3.0, py))
        ribs.append(pts)
    # top cap fragments
    draw_lines(dst, ribs, "#1b1a40", 3, 0.95, False)
    draw_lines(dst, [[(ex - 14, ey - 34), (ex - 8, ey - 44)], [(ex + 11, ey - 36), (ex + 16, ey - 42)]],
               "#1b1a40", 3, 0.95, False)

    # concentric cold-blue glow (stepped)
    glow(dst, ex, ey, 235, (22, 58, 132), 0.60, steps=12, power=2.1, additive=True)
    glow(dst, ex, ey, 128, (44, 112, 214), 0.62, steps=9, power=2.1, additive=True)
    glow(dst, ex, ey, 66, (104, 186, 250), 0.72, steps=7, power=2.0, additive=True)
    glow(dst, ex, ey, 32, (190, 236, 255), 0.85, steps=5, power=2.0, additive=True)
    # faint light shaft rising
    shaft = np.zeros((H, W), np.float32)
    for yy in range(0, ey + 16):
        k = yy / (ey + 16)
        halfw = 3 + 28 * (1 - k) ** 1.6 + 3 * math.sin(yy * 0.07)
        x0 = int(ex - halfw); x1 = int(ex + halfw)
        shaft[yy, max(0, x0):min(W, x1)] = (0.15 + 0.42 * k) * (1 - k) ** 0.35
    dst.blend("#4aa8ff", shaft, 0.5, "add")
    # downward light cone over the front of the cathedral
    cone = np.zeros((H, W), np.float32)
    xs_all = np.arange(W, dtype=np.float32)
    for yy in range(ey, 470):
        k = (yy - ey) / (470 - ey)
        halfw = 22 + 105 * k ** 1.15
        cone[yy] = np.exp(-((xs_all - ex) / halfw) ** 2) * (1 - k) ** 1.5
    dst.blend("#3d8fe8", cone, 0.40, "add")

    # halo rings (broken) around the ember
    ring_arc(dst, ex, ey, 58, 19, 2.0, "#b4e2ff", 0.80,
             gaps=[(0.10, 1.05), (1.35, 2.35), (2.75, 3.45), (3.9, 4.55), (5.05, 5.75)])
    ring_arc(dst, ex, ey, 94, 30, 1.6, "#74bcff", 0.52,
             gaps=[(0.55, 1.6), (1.95, 2.45), (2.9, 3.9), (4.2, 5.2), (5.55, 6.05)])
    ring_arc(dst, ex, ey, 142, 44, 1.3, "#4a90e8", 0.34,
             gaps=[(0.2, 1.1), (1.5, 2.25), (2.7, 3.3), (3.75, 4.5), (4.95, 5.65), (6.0, 6.22)])
    # loose ring fragments drifting around the crown
    for (fx, fy, rx, ry, a0, a1, col, al) in ((ex - 70, ey + 26, 14, 5, 0.2, 2.6, "#8fd0ff", 0.6),
                                               (ex + 64, ey - 30, 11, 4, 3.3, 5.8, "#8fd0ff", 0.55),
                                               (ex + 84, ey + 34, 9, 3, 0.5, 3.1, "#6fb0f8", 0.45)):
        pts = [(fx + math.cos(a) * rx, fy + math.sin(a) * ry) for a in np.linspace(a0, a1, 12)]
        draw_lines(dst, [pts], col, 2, al, False, "add")

    # ember core (flame-like crystal)
    core_outer = [(ex, ey - 26), (ex + 9, ey - 10), (ex + 12, ey + 2), (ex + 7, ey + 16), (ex, ey + 26),
                  (ex - 7, ey + 16), (ex - 12, ey + 2), (ex - 9, ey - 10)]
    fill_poly(dst, core_outer, "#8fd4ff", 0.95, False, "add")
    core_mid = [(ex, ey - 18), (ex + 6, ey - 6), (ex + 7, ey + 3), (ex + 4, ey + 12), (ex, ey + 18),
                (ex - 4, ey + 12), (ex - 7, ey + 3), (ex - 6, ey - 6)]
    fill_poly(dst, core_mid, "#d6f3ff", 0.95, False, "add")
    core_in = [(ex, ey - 9), (ex + 3, ey - 1), (ex + 3, ey + 5), (ex, ey + 11), (ex - 3, ey + 5), (ex - 3, ey - 1)]
    fill_poly(dst, core_in, "#ffffff", 1.0, False, "add")

    # rising sparks
    rngs = np.random.default_rng(88)
    for _ in range(170):
        k = rngs.random()
        yy = ey - rngs.random() ** 1.25 * 205
        spread = 8 + (ey - yy) * 0.30
        xx = ex + rngs.normal(0, spread * 0.65)
        col = C("#c8ecff") if rngs.random() < 0.6 else C("#6fc0ff")
        a = (1 - k) * (0.45 + 0.55 * rngs.random())
        add_pixel(dst, xx, yy, col, a, False, "add")
        if rngs.random() < 0.22:
            glow(dst, int(xx), int(yy), 6, col, 0.28 * a, steps=4, power=2.0, wrap_x=False)
    for _ in range(90):
        yy = ey - rngs.random() * 170
        xx = ex + rngs.normal(0, 64)
        add_pixel(dst, xx, yy, C("#7fc8ff"), 0.2 + 0.4 * rngs.random(), False, "add")

    # ======================= KINGDOM SILHOUETTES ==============================
    kingdom = Layer(W, H)

    def add_tower(x, base_y, w, h, spire=0.6, broken=0.0, seed=0, buttress=True, steps=True, col="#1a163a"):
        for p in gothic_tower_polys(x, base_y, w, h, spire, broken, seed, buttress, steps):
            fill_poly(kingdom, p, col, 1.0, False)

    # left hill + castle
    fill_poly(kingdom, [(0, 580), (0, 508), (24, 494), (64, 488), (110, 484), (150, 490), (196, 502),
                        (250, 512), (330, 522), (420, 530), (520, 534), (580, 540), (600, 580)], "#1c173e", 1.0, False)
    add_tower(64, 490, 28, 80, 0.7, 0, 1)
    add_tower(100, 486, 24, 56, 0.7, 0, 2)
    add_tower(136, 486, 34, 108, 0.8, 0, 3)
    add_tower(172, 494, 24, 50, 0.5, 0.35, 4)
    add_tower(208, 502, 28, 60, 0.6, 0.0, 5)
    fill_rect(kingdom, 46, 474, 226, 500, "#1a163a", 1.0, False)
    for k in range(52, 226, 9):
        fill_rect(kingdom, k, 467, k + 5, 475, "#1a163a", 1.0, False)
    draw_lines(kingdom, [[(136, 378), (136, 356)]], "#1a163a", 2, 1.0, False)

    # right hill + castle
    fill_poly(kingdom, [(846, 580), (900, 540), (960, 528), (1030, 512), (1090, 496), (1150, 488),
                        (1200, 492), (1250, 500), (1280, 497), (1280, 580)], "#1c173e", 1.0, False)
    add_tower(982, 524, 24, 56, 0.6, 0, 11)
    add_tower(1014, 516, 34, 112, 0.85, 0, 12)
    add_tower(1054, 506, 26, 66, 0.7, 0.25, 13)
    add_tower(1096, 496, 30, 92, 0.8, 0, 14)
    add_tower(1136, 492, 24, 54, 0.6, 0, 15)
    add_tower(1178, 496, 36, 126, 0.9, 0, 16)
    add_tower(1222, 502, 28, 74, 0.7, 0.3, 17)
    add_tower(1262, 500, 24, 46, 0.5, 0, 18)
    fill_rect(kingdom, 962, 502, 1276, 526, "#1a163a", 1.0, False)
    for k in range(962, 1276, 9):
        fill_rect(kingdom, k, 495, k + 5, 503, "#1a163a", 1.0, False)

    add_tower(16, 512, 20, 46, 0.6, 0.2, 21, col="#231d48")
    add_tower(332, 532, 16, 34, 0.6, 0, 22, col="#231d48")
    add_tower(920, 532, 18, 40, 0.6, 0.3, 23, col="#231d48")

    # aqueduct left of the cathedral
    aq_x0, aq_x1, aq_top, aq_bot = 268, 566, 452, 536
    fill_rect(kingdom, aq_x0, aq_top, aq_x1, aq_top + 12, "#1a163a", 1.0, False)
    pier, span = 22, 42
    break_a, break_b = 398, 432
    x = aq_x0
    while x < aq_x1:
        if not (break_a - pier < x < break_b):
            fill_rect(kingdom, x, aq_top + 17, x + pier, aq_bot, "#1a163a", 1.0, False)
        x += span
    x = aq_x0
    while x + span < aq_x1:
        if not (break_a - 10 < x < break_b):
            cx = x + span / 2 + pier / 2
            r = span / 2 - pier / 2 + 2
            cut = mask_ellipse(W, H, cx, aq_top + 16 + r * 0.5, r, r * 1.35)
            cut[:aq_top + 16] = 0
            kingdom.a = np.maximum(kingdom.a - cut, 0)
        x += span
    fill_poly(kingdom, [(break_a, aq_top), (break_b, aq_top), (break_b + 3, aq_top + 22), (break_b - 9, aq_top + 34),
                        (break_a + 13, aq_top + 30), (break_a + 4, aq_top + 45), (break_a - 8, aq_top + 60),
                        (break_a - 4, aq_top + 32), (break_a - 12, aq_top + 16)], "#1a163a", 1.0, False)

    # collapsed bridge right of the cathedral
    fill_poly(kingdom, [(866, 486), (946, 480), (948, 488), (868, 495)], "#1a163a", 1.0, False)
    fill_poly(kingdom, [(946, 480), (962, 482), (966, 494), (952, 500), (948, 488)], "#1a163a", 1.0, False)
    fill_poly(kingdom, [(1004, 478), (1020, 476), (1018, 488), (1006, 492), (1002, 486)], "#1a163a", 1.0, False)
    fill_poly(kingdom, [(1020, 476), (1112, 468), (1114, 476), (1022, 487)], "#1a163a", 1.0, False)
    for px in (886, 928, 1052, 1090):
        fill_rect(kingdom, px - 5, 488, px + 5, 560, "#1a163a", 1.0, False)
        fill_poly(kingdom, [(px - 9, 490), (px, 476), (px + 9, 490)], "#1a163a", 1.0, False)
    fill_poly(kingdom, [(968, 540), (992, 528), (1000, 536), (982, 550), (972, 558)], "#1a163a", 1.0, False)
    for px in range(872, 1110, 16):
        if 942 < px < 1024:
            continue
        fill_rect(kingdom, px, 466 - (px - 866) * 0.05, px + 3, 482 - (px - 866) * 0.05, "#1a163a", 1.0, False)

    # composite kingdom
    dst.rgb[:] = dst.rgb * (1 - kingdom.a[..., None]) + kingdom.rgb * kingdom.a[..., None]
    kr = edge_rim(kingdom.a, 0, 2, False)
    dst.blend("#5b4a86", kr, 0.5, "normal")
    kr2 = edge_rim(kingdom.a, 2, 0, False)
    dst.blend("#6a5a9c", kr2 * (np.arange(W)[None, :] > 880), 0.35, "normal")

    # lit windows in the kingdom
    for wx, wy in [(136, 398), (134, 416), (64, 426), (66, 446), (100, 436), (208, 462), (172, 470),
                   (1014, 408), (1016, 430), (1012, 452), (1096, 412), (1098, 436), (1178, 386), (1180, 410),
                   (1176, 436), (1178, 460), (1054, 440), (1222, 450), (1230, 472), (982, 472), (1136, 456),
                   (56, 456), (196, 478), (240, 484), (1030, 472), (1150, 466), (1204, 478)]:
        col = C("#ffb35a") if rng.random() < 0.7 else C("#ffd58a")
        fill_rect(dst, wx, wy, wx + 3, wy + 5, col, 0.95, False, "normal")
        glow(dst, wx + 1, wy + 2, 9, col, 0.32, steps=4, power=2.2, wrap_x=False)
    for wx, wy in ((bx - 62, 446), (bx + 28, 446), (bx - 30, 448), (bx + 62, 444), (bx - 84, 460), (bx + 74, 458)):
        fill_rect(dst, wx, wy, wx + 4, wy + 6, "#ffb35a", 0.95, False, "normal")
        glow(dst, wx + 2, wy + 3, 10, (255, 170, 90), 0.32, steps=4, power=2.2, wrap_x=False)

    # ---- mid-ground: ruined town roofs between the hills (fills the valley) ----
    town = Layer(W, H)
    rngt = np.random.default_rng(311)
    base_town = 596
    for _ in range(124):
        cx = rngt.uniform(0, W)
        if 640 < cx < 790 and rngt.random() < 0.7:
            continue
        bw = rngt.uniform(18, 44)
        bh = rngt.uniform(16, 46) * (0.7 + 0.5 * math.sin(math.pi * cx / W) ** 2)
        top = base_town - bh + 10
        col = "#141030" if rngt.random() < 0.72 else "#181338"
        if rngt.random() < 0.42:
            # gabled roof
            fill_poly(town, [(cx - bw / 2, top + 10), (cx, top - rngt.uniform(8, 16)), (cx + bw / 2, top + 10),
                             (cx + bw / 2, base_town + 20), (cx - bw / 2, base_town + 20)], col, 1.0, False)
        else:
            fill_rect(town, cx - bw / 2, top, cx + bw / 2, base_town + 20, col, 1.0, False)
            if rngt.random() < 0.5:
                fill_rect(town, cx + rngt.uniform(-bw / 2, bw / 2), top - rngt.uniform(8, 18), cx + 4, top + 2, col, 1.0, False)
        # occasional ruined broken wall tower
        if rngt.random() < 0.16:
            tw = rngt.uniform(10, 20)
            th = rngt.uniform(40, 78)
            fill_poly(town, [(cx - tw / 2, base_town + 20), (cx - tw / 2, base_town - th), (cx - tw * 0.2, base_town - th - 8),
                             (cx + tw * 0.05, base_town - th + 4), (cx + tw / 2, base_town - th - 2), (cx + tw / 2, base_town + 20)],
                      "#100d28", 1.0, False)
    dst.rgb[:] = dst.rgb * (1 - town.a[..., None]) + town.rgb * town.a[..., None]
    # rooftops rim lit by horizon
    tr = edge_rim(town.a, 0, 2, False)
    dst.blend("#4a3a72", tr, 0.45, "normal")
    # scattered town window embers
    for _ in range(34):
        wx = int(rngt.uniform(120, W - 120)); wy = int(rngt.uniform(566, 600))
        if 650 < wx < 790:
            continue
        if town.a[wy, wx] > 0:
            col = C("#ff9a4a") if rngt.random() < 0.7 else C("#ffc070")
            fill_rect(dst, wx, wy, wx + 2, wy + 3, col, 0.9, False, "normal")
            if rngt.random() < 0.4:
                glow(dst, wx + 1, wy + 1, 7, col, 0.3, steps=4, power=2.2, wrap_x=False)

    # valley mist over the town
    town_fog_n = value_noise(w2, h2, 130, 14, 67, 4, wrap_x=False)
    town_fog_n = np.repeat(np.repeat(town_fog_n, 2, 0), 2, 1)
    tfog = np.clip(np.exp(-((ys - 604) / 22.0) ** 2) * (0.40 + town_fog_n * 0.95), 0, 1)
    dst.blend("#2b2150", tfog, 0.62)

    # ======================= DARK FOREGROUND RUINS ============================
    fg = Layer(W, H)
    # rolling foreground ground
    gr = 668 + (fbm1d(W, 110, 111, 4) - 0.5) * 24
    fg.blend("#07060f", ridge_mask(dst, gr), 1.0)

    # ---- left: broken gothic arch (two piers + partial pointed arch) ----
    # outer pier (far left)
    fill_poly(fg, [(0, 720), (0, 454), (8, 446), (36, 446), (44, 458), (44, 720)], "#07060f", 1.0, False)
    fill_poly(fg, [(0, 454), (40, 454), (48, 438), (36, 430), (0, 436)], "#07060f", 1.0, False)  # capital
    fill_poly(fg, [(4, 430), (12, 420), (20, 430)], "#07060f", 1.0, False)
    # inner pier (right side of arch), broken top
    fill_poly(fg, [(124, 720), (124, 512), (130, 500), (144, 482), (150, 496), (160, 520), (160, 720)], "#07060f", 1.0, False)
    fill_poly(fg, [(118, 516), (166, 500), (162, 488), (122, 500)], "#07060f", 1.0, False)
    # partial pointed arch from outer pier curving up and breaking off
    arch_o = []
    arch_i = []
    cx_a, cy_a = 84, 448
    for i in range(17):
        a = math.pi * (1.0 - 0.60 * i / 16.0)
        arch_o.append((cx_a + math.cos(a) * 64, cy_a + math.sin(a) * 150))
    for i in range(16, -1, -1):
        a = math.pi * (1.0 - 0.60 * i / 16.0)
        arch_i.append((cx_a + math.cos(a) * 44, cy_a + math.sin(a) * 122))
    # jagged broken end
    broken_end = [arch_o[-1], (arch_o[-1][0] + 10, arch_o[-1][1] - 6), (arch_i[-1][0] + 6, arch_i[-1][1] + 4), arch_i[-1]]
    fill_poly(fg, arch_o + broken_end + arch_i[::-1], "#07060f", 1.0, False)

    # gravestones + leaning cross near the arch
    for (gx, gy, gw, gh, tilt) in ((214, 676, 26, 44, -0.08), (252, 684, 20, 34, 0.10), (300, 680, 24, 52, 0.02),
                                   (346, 688, 18, 30, -0.06)):
        fill_poly(fg, [(gx - gw / 2 + tilt * gh, gy - gh), (gx + gw / 2 + tilt * gh, gy - gh - 2),
                       (gx + gw / 2 + tilt * gh * 0.3, gy), (gx - gw / 2, gy)], "#07060f", 1.0, False)
        fill_ellipse(fg, gx + tilt * gh, gy - gh + 2, gw / 2, 6, "#07060f", 1.0, False)
    draw_lines(fg, [[(392, 690), (400, 618)], [(388, 648), (424, 640)]], "#07060f", 7, 1.0, False)

    # ---- right: crumbled wall, pillar, dead tree ----
    fill_poly(fg, [(1280, 720), (1280, 384), (1262, 372), (1240, 384), (1226, 420), (1210, 430), (1204, 470),
                   (1186, 484), (1178, 560), (1160, 580), (1146, 650), (1120, 672), (1104, 720)], "#07060f", 1.0, False)
    fill_poly(fg, [(1280, 372), (1256, 356), (1250, 330), (1270, 322), (1280, 330)], "#07060f", 1.0, False)
    # arched niche cut through the right wall (sky shows through)
    niche = mask_poly(W, H, gothic_window_pts(1216, 520, 24, 74, pointed=True))
    fg.a = np.maximum(fg.a - niche, 0)
    # rubble heap at the wall foot
    fill_poly(fg, [(1080, 700), (1104, 664), (1130, 650), (1150, 664), (1170, 648), (1196, 660), (1210, 700)], "#07060f", 1.0, False)

    # dead tree rising from the right foreground
    def branch(pts_list, width):
        draw_lines(fg, pts_list, "#07060f", width, 1.0, False)

    branch([[(1150, 668), (1168, 600), (1150, 540), (1172, 486), (1160, 430), (1180, 384)],
            [(1160, 540), (1196, 512), (1220, 470), (1214, 430)],
            [(1168, 490), (1140, 456), (1128, 418)],
            [(1172, 440), (1200, 410), (1204, 380)],
            [(1156, 600), (1124, 576), (1104, 548)]], 8)
    branch([[(1180, 384), (1174, 362)], [(1128, 418), (1112, 396), (1116, 378)], [(1214, 430), (1232, 410)],
            [(1220, 470), (1248, 454), (1258, 432)]], 4)

    # hanging vines from the left arch
    rngv = np.random.default_rng(515)
    for _ in range(9):
        vx = rngv.uniform(40, 112)
        vy0 = 360 + rngv.uniform(0, 50)
        ln = rngv.uniform(24, 80)
        pts = [(vx, vy0)]
        for k in range(1, 7):
            pts.append((vx + math.sin(k * 1.3 + rngv.uniform(0, 1)) * 4 + rngv.uniform(-2, 2), vy0 + ln * k / 6))
        draw_lines(fg, [pts], "#07060f", 2, 1.0, False)

    # top-right dead branch framing
    branch([[(1280, 74), (1236, 86), (1196, 70), (1160, 82), (1126, 64), (1100, 72)],
            [(1196, 70), (1178, 44), (1172, 20)],
            [(1160, 82), (1138, 102), (1118, 106)],
            [(1236, 86), (1216, 112), (1200, 122)],
            [(1126, 64), (1104, 44), (1096, 22)]], 5)
    # top-left dead branch framing
    branch([[(0, 56), (26, 66), (52, 52), (74, 62), (92, 48)],
            [(52, 52), (62, 30), (60, 10)],
            [(74, 62), (90, 78), (106, 82)],
            [(26, 66), (40, 88), (56, 96)]], 5)

    # grass / spikes along the bottom
    rngg = np.random.default_rng(131)
    for _ in range(320):
        gx = rngg.uniform(0, W)
        gy = rngg.uniform(668, 720)
        gh = rngg.uniform(8, 34)
        gw = rngg.uniform(1.5, 4.0)
        bend = rngg.uniform(-9, 9)
        fill_poly(fg, [(gx - gw, gy), (gx + bend, gy - gh), (gx + gw, gy)], "#07060f", 1.0, False)

    # composite fg + rim lights
    fga = fg.a
    frim_t = edge_rim(fga, 0, 2, False)
    frim_r = edge_rim(fga, 2, 0, False)
    frim_l = edge_rim(fga, -2, 0, False)
    dst.rgb[:] = dst.rgb * (1 - fga[..., None]) + fg.rgb * fga[..., None]
    xs_lin = np.arange(W, dtype=np.float32)[None, :]
    dst.blend("#3b3a7c", frim_t, 0.62, "normal")
    # right-hand ruins catch cold beacon light on their left-facing edges + warm horizon on top
    dst.blend("#3b6ab0", frim_l * (xs_lin > 1040), 0.55, "normal")
    dst.blend("#2a5a9c", frim_r * (xs_lin < 260), 0.40, "normal")
    # faint warm rim on top of ground grass
    gr_top = edge_rim(ridge_mask(dst, gr), 0, 1, False)
    dst.blend("#6a3a5a", gr_top, 0.25, "normal")

    # ---- drifting ash & embers ----------------------------------------------
    ash_specks(dst, 190, 141, 150, 660, ["#c8c0d8", "#9a90b8", "#e8d8c8", "#8a80a8"], glow_frac=0.3,
               big_frac=0.06, alpha=0.75)
    ash_specks(dst, 130, 142, 330, 706, ["#ffb060", "#ff8a4a", "#ffd080", "#ff6a3a"], glow_frac=0.65,
               big_frac=0.14, alpha=0.95)

    # gentle vignette
    vx = (np.arange(W)[None, :] - W * 0.5) / (W * 0.5)
    vy = (np.arange(H)[:, None] - H * 0.55) / (H * 0.6)
    vd = np.clip(np.sqrt(vx * vx + vy * vy), 0, 1.6)
    vig = smoothstep(0.74, 1.28, vd) * 0.5
    dst.rgb *= (1 - vig[..., None])

    path = os.path.join(OUT, "bg_title.png")
    im = finish(dst, path)
    print("  bg_title.png  %dx%d  %.1fs" % (im.size[0], im.size[1], time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  2. SANCTUARY INTERIOR
# ----------------------------------------------------------------------------

def point_in_poly_mask(w, h, pts):
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
    return np.asarray(im, np.float32) / 255.0


def light_shaft(dst, x_top, y_top, x_bot, y_bot, w_top, w_bot, color, strength, steps=9,
                power=1.6, wrap_x=False, mode="add", noise=None):
    """Angular light shaft (trapezoid) with stepped gradient along its length."""
    h = dst.h
    xs = np.arange(dst.w, dtype=np.float32)[None, :]
    y0 = max(0, int(y_top)); y1 = min(h, int(y_bot))
    if y1 <= y0:
        return
    ys = np.arange(y0, y1, dtype=np.float32)
    u = np.clip((ys - y_top) / max(1e-3, (y_bot - y_top)), 0, 1)
    cxs = x_top + (x_bot - x_top) * u
    hw = w_top + (w_bot - w_top) * u
    d = np.abs(xs - cxs[:, None]) / np.maximum(hw[:, None], 1.0)
    prof = np.clip(1.0 - d, 0, 1) ** power
    # fade along length + stepped bands
    fade = (1.0 - u) ** 1.15 * (0.55 + 0.45 * np.clip(u * 6, 0, 1))
    if steps > 0:
        fade = np.floor(fade * steps + 0.5) / steps
    m = prof * fade[:, None] * strength
    if noise is not None:
        m = m * noise[y0:y1]
    m = m.astype(np.float32)
    c = C(color) if isinstance(color, str) else np.asarray(color, np.float32)
    reg = dst.rgb[y0:y1]
    if mode == "add":
        dst.rgb[y0:y1] = np.clip(reg + c * m[..., None], 0, 255)
    else:
        dst.rgb[y0:y1] = reg * (1 - m[..., None]) + c * m[..., None]
    ar = dst.a[y0:y1]
    dst.a[y0:y1] = ar + (1 - ar) * np.clip(m, 0, 1)


def stained_glass(dst, cx, top, w, h, seed, palette, pointed=True, broken=0.0, lead="#0e0c20",
                  alpha=0.92, glow_strength=0.35, wrap_x=False, panes_x=2, panes_y=6):
    """Draw a leaded stained glass window; returns the full-window mask."""
    rng = np.random.default_rng(seed)
    outer = gothic_window_pts(cx, top, w, h, pointed)
    wm = mask_poly(dst.w, dst.h, outer)
    x0 = int(cx - w / 2 - 2); x1 = int(cx + w / 2 + 3)
    y0 = int(top - 2); y1 = int(top + h + 3)
    # break damage: erase random cells in the lower/upper area
    # build glass as a set of polygons per pane
    im = Image.new("RGB", (dst.w, dst.h), hexc(lead))
    d = ImageDraw.Draw(im)
    # base fill
    d.polygon([(float(x), float(y)) for x, y in outer], fill=hexc(lead))
    for py in range(panes_y):
        ya = top + (h) * py / panes_y
        yb = top + (h) * (py + 1) / panes_y
        for px in range(panes_x):
            xa = cx - w / 2 + w * px / panes_x
            xb = cx - w / 2 + w * (px + 1) / panes_x
            gap = 1.5
            cell = [(xa + gap, ya + gap), (xb - gap, ya + gap), (xb - gap, yb - gap), (xa + gap, yb - gap)]
            if broken > 0 and rng.random() < broken:
                continue
            col = palette[rng.integers(0, len(palette))]
            d.polygon(cell, fill=hexc(col))
            # small highlight facet
            if rng.random() < 0.35:
                hc = tuple(min(255, int(v * 1.18 + 12)) for v in hexc(col))
                d.polygon([(xa + gap + 1, ya + gap + 1), (xa + gap + 5, ya + gap + 1), (xa + gap + 1, ya + gap + 6)], fill=hc)
    # lead lines: horizontal & vertical
    for py in range(1, panes_y):
        yy = top + h * py / panes_y
        d.line([(cx - w / 2, yy), (cx + w / 2, yy)], fill=hexc(lead), width=1)
    for px in range(1, panes_x):
        xx = cx - w / 2 + w * px / panes_x
        d.line([(xx, top), (xx, top + h)], fill=hexc(lead), width=1)
    # roundel near top
    ry = top + h * 0.16
    rr = w * 0.28
    d.ellipse([cx - rr, ry - rr, cx + rr, ry + rr], fill=hexc(lead))
    d.ellipse([cx - rr + 1.5, ry - rr + 1.5, cx + rr - 1.5, ry + rr - 1.5], fill=hexc(palette[0]))
    d.ellipse([cx - rr * 0.45, ry - rr * 0.45, cx + rr * 0.45, ry + rr * 0.45], fill=hexc("#ffe6a8"))
    arr = np.asarray(im, np.float32)
    # mask to window shape
    m = wm[..., None]
    reg = dst.rgb
    dst.rgb[:] = reg * (1 - m * alpha) + arr * (m * alpha)
    dst.a = dst.a + (1 - dst.a) * (wm * alpha)
    # glow
    if glow_strength > 0:
        gy = top + h * 0.42
        glow(dst, cx, gy, max(w, h) * 0.62, palette[0], glow_strength * 0.55, steps=7, power=2.1, wrap_x=wrap_x)
        glow(dst, cx, gy, max(w, h) * 0.34, palette[min(1, len(palette) - 1)], glow_strength * 0.5, steps=6, power=2.0, wrap_x=wrap_x)
    # bright center wash on glass
    dst.blend("#ffffff", wm * 0.0, 0.0)
    return wm


def arch_recess(dst, cx, top, w, h, color, rim, rim_alpha=0.55, rim_side=1, floor_y=None, pointed=True):
    """Dark pointed-arch recess with inner rim."""
    outer = gothic_window_pts(cx, top, w, h, pointed)
    m = mask_poly(dst.w, dst.h, outer)
    dst.blend(color, m, 1.0)
    # rim: inner edge facing the light (rim_side=1 -> right inner edge)
    e = edge_rim(m, -rim_side * 2, 0, False)
    dst.blend(rim, e, rim_alpha, "normal")
    e2 = edge_rim(m, 0, 2, False)
    dst.blend(rim, e2, rim_alpha * 0.5, "normal")
    return m


def gen_sanctuary():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    rng = np.random.default_rng(202)
    ys = np.arange(H, dtype=np.float32)[:, None]
    xs = np.arange(W, dtype=np.float32)[None, :]
    w2, h2 = W // 2, H // 2

    # --- base: cool deep stone gradient ---------------------------------------
    stops = [(0, "#070814"), (60, "#0b0d22"), (140, "#121636"), (260, "#1a1f4a"),
             (380, "#232a5c"), (500, "#2c346a"), (600, "#343c74"), (640, "#3a3f78"),
             (660, "#2a2c5a"), (720, "#1c1c3c")]
    ramp = ["#070814", "#0b0d22", "#121636", "#1a1f4a", "#232a5c", "#2c346a", "#343c74", "#3d427e"]
    dst.rgb[:] = dither_sky(W, H, stops, ramp, n=18, strength=0.9, noise_amp=0.10, seed=7)

    # ---- back wall stonework (brick courses) ----------------------------------
    brick = np.zeros((H, W), np.float32)
    for row in range(0, H, 18):
        off = (row // 18 % 2) * 22
        brick[row:row + 1, :] = 0.5
        for k in range(-1, W // 44 + 2):
            bx = k * 44 + off
            brick[row:row + 18, max(0, bx):max(0, bx + 1)] = 0.5
    bn = value_noise(w2, h2, 60, 60, 33, 3, wrap_x=False)
    bn = np.repeat(np.repeat(bn, 2, 0), 2, 1)
    dst.blend("#0a0c1e", np.clip(brick + (bn - 0.5) * 0.5, 0, 1), 0.35, "normal")
    # blotchy darker stone patches
    dst.blend("#0d1026", smoothstep(0.55, 0.78, bn), 0.40, "normal")

    # ---- far back wall: 3 great pointed niches with dark recesses -------------
    niche_xs = [220, 640, 1060]
    for nx in niche_xs:
        arch_recess(dst, nx, 168, 330, 450, "#141838", "#3a4a8c", 0.55, rim_side=1)
        # inner secondary arch line
        arch_recess(dst, nx, 206, 250, 410, "#0d1028", "#2c3a72", 0.45, rim_side=1)
        # faint back wall glow at the bottom of the niche
        glow(dst, nx, 600, 120, (60, 76, 150), 0.22, steps=6, power=2.0, wrap_x=False, yscale=0.6)

    # ---- central rose window (broken) -----------------------------------------
    rx, ry, rr = 640, 236, 92
    # stone ring
    for (r, col) in ((rr + 16, "#2b3168"), (rr + 10, "#3c4488"), (rr + 4, "#22275a"), (rr, "#151a3a")):
        ring = mask_ellipse(W, H, rx, ry, r, r) - mask_ellipse(W, H, rx, ry, r - 4, r - 4)
        dst.blend(col, ring, 1.0)
    # tracery: spokes and inner ring
    rose_pal = ["#2f6fb8", "#3a8ec8", "#a83a7a", "#c85a8a", "#c08a2a", "#d8a84a", "#5a3a9a", "#2f4aa8"]
    rose = np.zeros((H, W), np.float32)
    d_im = Image.new("RGB", (W, H), hexc("#0e0c20"))
    dd = ImageDraw.Draw(d_im)
    dd.ellipse([rx - rr + 3, ry - rr + 3, rx + rr - 3, ry + rr - 3], fill=hexc("#0e0c20"))
    nseg = 12
    for k in range(nseg):
        a0 = 2 * math.pi * k / nseg + 0.05
        a1 = 2 * math.pi * (k + 1) / nseg - 0.05
        # broken panes: a few missing
        if k in (1, 2, 7, 8, 10):
            continue
        for ring_i, (r_in, r_out) in enumerate(((34, 60), (62, rr - 6))):
            col = rose_pal[(k * 2 + ring_i * 3 + (k // 3)) % len(rose_pal)]
            pts = []
            steps = 7
            for i in range(steps + 1):
                a = a0 + (a1 - a0) * i / steps
                pts.append((rx + math.cos(a) * r_out, ry + math.sin(a) * r_out))
            for i in range(steps, -1, -1):
                a = a0 + (a1 - a0) * i / steps
                pts.append((rx + math.cos(a) * r_in, ry + math.sin(a) * r_in))
            dd.polygon(pts, fill=hexc(col))
            # highlight facet
            hc = tuple(min(255, int(v * 1.22 + 16)) for v in hexc(col))
            hp = [(rx + math.cos(a0 + 0.06) * (r_in + 2), ry + math.sin(a0 + 0.06) * (r_in + 2)),
                  (rx + math.cos(a0 + 0.10) * (r_out - 3), ry + math.sin(a0 + 0.10) * (r_out - 3)),
                  (rx + math.cos(a0 + 0.24) * (r_out - 3), ry + math.sin(a0 + 0.24) * (r_out - 3))]
            dd.polygon(hp, fill=hc)
    # hub
    dd.ellipse([rx - 30, ry - 30, rx + 30, ry + 30], fill=hexc("#0e0c20"))
    dd.ellipse([rx - 26, ry - 26, rx + 26, ry + 26], fill=hexc("#b8862e"))
    dd.ellipse([rx - 16, ry - 16, rx + 16, ry + 16], fill=hexc("#e8b858"))
    dd.ellipse([rx - 7, ry - 7, rx + 7, ry + 7], fill=hexc("#fff0c0"))
    for k in range(nseg):
        a = 2 * math.pi * k / nseg
        dd.line([(rx + math.cos(a) * 28, ry + math.sin(a) * 28), (rx + math.cos(a) * (rr - 3), ry + math.sin(a) * (rr - 3))],
                fill=hexc("#0e0c20"), width=3)
    arr = np.asarray(d_im, np.float32)
    wm = mask_ellipse(W, H, rx, ry, rr, rr)
    dst.rgb[:] = dst.rgb * (1 - wm[..., None]) + arr * wm[..., None]
    # radial light rays from the rose window
    glow(dst, rx, ry, 300, (36, 80, 180), 0.55, steps=12, power=2.2, wrap_x=False)
    glow(dst, rx, ry, 150, (70, 130, 230), 0.45, steps=9, power=2.1, wrap_x=False)
    glow(dst, rx, ry, 70, (150, 200, 250), 0.4, steps=7, power=2.0, wrap_x=False)
    # broken shards (dark gaps) in the lower part of the rose
    for (sx, sy, sw, sh, ang) in ((rx - 52, ry - 44, 30, 20, 0.4), (rx - 20, ry + 62, 34, 18, -0.2),
                                   (rx + 56, ry + 30, 26, 22, 0.15), (rx + 20, ry - 66, 22, 14, -0.3),
                                   (rx + 66, ry - 34, 16, 24, 0.1)):
        pts = [(sx + math.cos(ang) * dx - math.sin(ang) * dy, sy + math.sin(ang) * dx + math.cos(ang) * dy)
               for dx, dy in ((-sw / 2, -sh / 2), (sw / 2, -sh / 2), (sw / 2, sh / 2), (-sw / 2, sh / 2))]
        fill_poly(dst, pts, "#0c0a1e", 0.95, False)

    # ---- side lancet stained-glass windows (tall, broken) ---------------------
    for (wx, top, ww, wh, seed, pal, brk) in (
            (220, 250, 66, 250, 11, ["#2a4a9c", "#2f6fb8", "#3a8ac0", "#7a3a9a", "#a83a7a", "#4a3a8a", "#2a5a8a"], 0.42),
            (1060, 250, 66, 250, 12, ["#8a5a1a", "#b06a22", "#c08a30", "#8a3a7a", "#2f5f9a", "#7a3450", "#5a3a80"], 0.44),
            (430, 300, 40, 170, 13, ["#2a4a9c", "#3a7ab0", "#5a3a9a", "#8a3a7a", "#1f3a78"], 0.42),
            (850, 300, 40, 170, 14, ["#8a3a7a", "#a8742a", "#5a3a9a", "#2f5f9a", "#7a2f4a"], 0.42)):
        stained_glass(dst, wx, top, ww, wh, seed, pal, pointed=True, broken=brk, glow_strength=0.22,
                      panes_x=2, panes_y=8)

    # ---- light shafts from the rose & windows (cool blue-violet) --------------
    nz = value_noise(w2, h2, 40, 80, 71, 2, wrap_x=False)
    nz = np.repeat(np.repeat(nz, 2, 0), 2, 1)
    nz = 0.65 + 0.7 * nz
    light_shaft(dst, rx, ry + 20, rx - 70, 660, 60, 260, (70, 120, 230), 0.20, steps=8, power=1.4, noise=nz)
    light_shaft(dst, rx - 20, ry + 20, rx + 40, 660, 40, 220, (90, 140, 240), 0.14, steps=8, power=1.6, noise=nz)
    light_shaft(dst, 220, 330, 330, 660, 24, 140, (90, 150, 240), 0.16, steps=8, power=1.6, noise=nz)
    light_shaft(dst, 1060, 330, 950, 660, 24, 140, (240, 150, 90), 0.14, steps=8, power=1.6, noise=nz)
    light_shaft(dst, 430, 360, 480, 660, 14, 90, (120, 130, 250), 0.12, steps=7, power=1.6, noise=nz)
    light_shaft(dst, 850, 360, 800, 660, 14, 90, (240, 130, 190), 0.12, steps=7, power=1.6, noise=nz)

    # ---- columns / piers between the arches -----------------------------------
    col_layer = Layer(W, H)
    col_xs = [60, 400, 880, 1220]
    for cx in col_xs:
        cw = 44 if cx in (60, 1220) else 34
        # shaft
        fill_rect(col_layer, cx - cw / 2, 150, cx + cw / 2, 640, "#1d2350", 1.0, False)
        # flutes: vertical bands
        for k in range(-2, 3):
            fx = cx + k * cw * 0.17
            fill_rect(col_layer, fx - 1.5, 160, fx + 1.5, 636, "#12163a", 0.8, False)
            fill_rect(col_layer, fx + 1.5, 160, fx + 4.0, 636, "#2f3874", 0.55, False)
        # capital
        fill_poly(col_layer, [(cx - cw / 2 - 10, 150), (cx - cw / 2 - 4, 132), (cx + cw / 2 + 4, 132),
                              (cx + cw / 2 + 10, 150), (cx + cw / 2 + 6, 160), (cx - cw / 2 - 6, 160)], "#262c62", 1.0, False)
        fill_rect(col_layer, cx - cw / 2 - 12, 124, cx + cw / 2 + 12, 134, "#303874", 1.0, False)
        # base
        fill_poly(col_layer, [(cx - cw / 2 - 4, 600), (cx - cw / 2 - 10, 618), (cx - cw / 2 - 10, 640),
                              (cx + cw / 2 + 10, 640), (cx + cw / 2 + 10, 618), (cx + cw / 2 + 4, 600)], "#262c62", 1.0, False)
    cm = col_layer.a
    # shading: darken left side, light right side (light comes from center-right)
    grad = np.clip((xs - 0) / W, 0, 1)
    for cx in col_xs:
        cw = 44 if cx in (60, 1220) else 34
        local = np.clip((xs - (cx - cw / 2)) / cw, 0, 1)
        # left dark, right lighter
        shade = 1.0 - 0.55 * (1 - local) + 0.20 * local
        col_layer.rgb *= shade[..., None]
    dst.rgb[:] = dst.rgb * (1 - cm[..., None]) + col_layer.rgb * cm[..., None]
    # rim highlights on column right edges + warm underlight
    cr = edge_rim(cm, -2, 0, False)
    dst.blend("#4a5aa8", cr, 0.55, "normal")
    ct = edge_rim(cm, 0, 2, False)
    dst.blend("#3a488c", ct, 0.45, "normal")
    # warm glow from the brazier on lower parts of columns
    for cx in col_xs:
        d_b = np.abs(xs - 640) / 640.0 + (ys - 620) / 260.0 * 0.4
        warm = np.clip(1 - d_b, 0, 1) ** 2 * cm * np.clip((ys - 470) / 150.0, 0, 1)
        dst.blend("#c86a3a", warm, 0.55, "normal")

    # ---- vaulted ceiling ribs --------------------------------------------------
    # transverse arch spanning the hall near the top
    for (cx_arch, half, ybase, thick) in ((640, 620, 126, 22), (640, 400, 118, 12)):
        pts_o = []
        pts_i = []
        for i in range(25):
            a = math.pi * (i / 24.0)
            pts_o.append((cx_arch - math.cos(a) * half, ybase - math.sin(a) * 150))
        for i in range(24, -1, -1):
            a = math.pi * (i / 24.0)
            pts_i.append((cx_arch - math.cos(a) * (half - thick), ybase - math.sin(a) * (150 - thick)))
        fill_poly(dst, pts_o + pts_i, "#12153a", 1.0, False)
        # rim on underside
        pts_e = [(p[0], p[1] + 3) for p in pts_i[::-1]]
        draw_lines(dst, [pts_e], "#3a4a8c", 2, 0.6, False, "normal")
    # ceiling fill above the arch (dark)
    fill_poly(dst, [(0, 0), (W, 0), (W, 100), (1040, 150), (240, 150), (0, 100)], "#070818", 0.9, False)

    # ---- hanging banners from the clerestory ----------------------------------
    banner_layer = Layer(W, H)
    for (bx_, by_, ln, bw_, col, col_d, emb, seed) in (
            (330, 196, 196, 56, "#5e1622", "#350b16", "#d09a44", 1),
            (960, 196, 196, 56, "#172e62", "#0c1a40", "#d0b04e", 2),
            (510, 214, 156, 42, "#52141f", "#2e0a13", "#c08a34", 3),
            (780, 214, 156, 42, "#1c2858", "#0e1738", "#c09a42", 4)):
        draw_banner(banner_layer, bx_, by_, ln, bw_, col, col_d, emb, seed, wrap_x=False, trim="#c8963e")
        # hanging rod
        fill_rect(banner_layer, bx_ - bw_ / 2 - 8, by_ - 4, bx_ + bw_ / 2 + 8, by_ + 2, "#3a2a20", 1.0, False)
        fill_rect(banner_layer, bx_ - bw_ / 2 - 10, by_ - 6, bx_ - bw_ / 2 - 4, by_ + 4, "#c8963e", 1.0, False)
        fill_rect(banner_layer, bx_ + bw_ / 2 + 4, by_ - 6, bx_ + bw_ / 2 + 10, by_ + 4, "#c8963e", 1.0, False)
    bm_ = banner_layer.a
    # light the banners: top-left cool, bottom warm
    dst.rgb[:] = dst.rgb * (1 - bm_[..., None]) + banner_layer.rgb * bm_[..., None]
    # warm underlight at bottom of banners
    warm_b = np.clip((ys - 300) / 100.0, 0, 1) * bm_
    dst.blend("#ff9a4a", warm_b, 0.16, "add")
    # fold shadows
    be = edge_rim(bm_, -2, 0, False)
    dst.blend("#8a9ae0", be, 0.22, "normal")

    # ---- broken pews / rubble in mid-ground ------------------------------------
    pew = Layer(W, H)
    for (px, pw, ph, lean, broken) in ((120, 150, 52, 0, 0), (300, 140, 46, 0, 1), (880, 150, 50, 0, 0),
                                       (1050, 130, 44, 0, 1), (20, 110, 40, 0, 0), (1170, 110, 40, 0, 0)):
        # pew back
        if broken:
            fill_poly(pew, [(px, 622), (px, 622 - ph), (px + pw * 0.4, 622 - ph), (px + pw * 0.52, 622 - ph * 0.62),
                            (px + pw * 0.68, 622 - ph * 0.8), (px + pw * 0.8, 622 - ph * 0.35), (px + pw, 622 - ph * 0.2),
                            (px + pw, 622)], "#171a3e", 1.0, False)
        else:
            fill_poly(pew, [(px, 622), (px, 622 - ph), (px + pw, 622 - ph + 4), (px + pw, 622)], "#171a3e", 1.0, False)
            # gothic finials
            fill_poly(pew, [(px - 2, 622 - ph), (px + 6, 622 - ph - 10), (px + 14, 622 - ph)], "#171a3e", 1.0, False)
            fill_poly(pew, [(px + pw - 14, 622 - ph + 4), (px + pw - 6, 622 - ph - 6), (px + pw + 2, 622 - ph + 4)], "#171a3e", 1.0, False)
        # bench seat
        fill_poly(pew, [(px - 8, 606), (px + pw + 8, 602), (px + pw + 14, 612), (px - 2, 616)], "#1d2048", 1.0, False)
        # legs
        fill_rect(pew, px + 2, 614, px + 12, 632, "#13163a", 1.0, False)
        fill_rect(pew, px + pw - 12, 610, px + pw - 2, 630, "#13163a", 1.0, False)
    pm_ = pew.a
    dst.rgb[:] = dst.rgb * (1 - pm_[..., None]) + pew.rgb * pm_[..., None]
    dst.blend("#ff9a5a", edge_rim(pm_, 0, 2, False), 0.45, "add")

    # ---- extra ruin: fallen blocks, cracks, rubble at column feet ---------------
    rub = Layer(W, H)
    for (rx_, ry_, rw, rh, col) in ((92, 636, 54, 20, "#17193f"), (120, 626, 30, 16, "#1e2150"),
                                    (150, 640, 22, 12, "#14163a"), (1156, 638, 58, 20, "#17193f"),
                                    (1120, 628, 28, 16, "#1e2150"), (1010, 640, 24, 12, "#14163a"),
                                    (424, 642, 36, 14, "#181a42"), (892, 640, 40, 14, "#181a42")):
        fill_poly(rub, [(rx_ - rw / 2, ry_ + rh / 2), (rx_ - rw / 2 + 5, ry_ - rh / 2), (rx_ + rw / 2 - 6, ry_ - rh / 2 - 2),
                        (rx_ + rw / 2, ry_ + rh / 2)], col, 1.0, False)
        fill_poly(rub, [(rx_ - rw / 2 + 5, ry_ - rh / 2), (rx_ + rw / 2 - 6, ry_ - rh / 2 - 2),
                        (rx_ + rw / 2 - 10, ry_ - rh / 2 + 4), (rx_ - rw / 2 + 9, ry_ - rh / 2 + 5)], "#3c4484", 0.5, False)
    rm_ = rub.a
    dst.rgb[:] = dst.rgb * (1 - rm_[..., None]) + rub.rgb * rm_[..., None]
    dst.blend("#ff9a4a", edge_rim(rm_, 0, 2, False) * (np.abs(xs - 640) < 420), 0.25, "add")
    # cracks running down the piers / wall
    crack_rng = np.random.default_rng(606)
    cracks = []
    for cx0 in (60, 400, 880, 1220):
        for _ in range(3):
            x = cx0 + crack_rng.uniform(-16, 16); y = crack_rng.uniform(200, 420)
            pts = [(x, y)]
            for k in range(7):
                pts.append((pts[-1][0] + crack_rng.uniform(-5, 5), pts[-1][1] + crack_rng.uniform(14, 30)))
            cracks.append(pts)
    draw_lines(dst, cracks, "#090a1e", 2, 0.65, False, "normal")
    # broken chunks missing from the top of two wall niches (jagged dark)
    fill_poly(dst, [(160, 190), (196, 150), (232, 176), (262, 132), (292, 176), (312, 210), (286, 236), (250, 206), (220, 228)], "#080a1c", 0.9, False)
    fill_poly(dst, [(1004, 196), (1030, 160), (1062, 180), (1090, 140), (1124, 184), (1140, 220), (1108, 238), (1074, 208), (1040, 230)], "#080a1c", 0.9, False)

    # ======================= FLOOR (bottom ~90px: y 630..720) =================
    floor_top = 630
    # floor base gradient: darker at sides, warm pool in center, cool toward edges
    fy = np.clip((ys - floor_top) / (H - floor_top), 0, 1)
    fx = (xs - 640) / 640.0
    fl = np.zeros((H, W, 3), np.float32)
    base_c = np.array([hexc("#23234a"), hexc("#2b2a54"), hexc("#34305c")], np.float32)
    # base colour via row gradient
    for ch in range(3):
        fl[..., ch] = np.interp(fy[:, 0], [0, 0.35, 1], [base_c[0, ch], base_c[1, ch], base_c[2, ch]])[:, None]
    # perspective slab grid
    slab = np.zeros((H, W), np.float32)
    # horizontal joints at perspective rows
    rows = [0.0, 0.16, 0.36, 0.62, 1.0]
    for r in rows:
        yy = int(floor_top + r * (H - floor_top))
        slab[max(0, yy - 1):yy + 1, :] = 0.8
    # converging vertical joints toward a vanishing point at (640, 380)
    vp_y = 380
    for k in range(-14, 15):
        xb = 640 + k * 78
        x0 = 640 + (xb - 640) * (floor_top - vp_y) / (H - vp_y)
        x1 = 640 + (xb - 640) * (H - vp_y) / (H - vp_y)
        pts = [(x0, floor_top), (x1, H)]
        lm = mask_line(W, H, pts, 2)
        slab = np.maximum(slab, lm * 0.75)
    # jitter joints by row: skip via noise
    sn = value_noise(w2, h2, 30, 30, 91, 3, wrap_x=False)
    sn = np.repeat(np.repeat(sn, 2, 0), 2, 1)
    slab = slab * smoothstep(0.28, 0.42, sn)
    # composite floor
    floor_m = (ys >= floor_top).astype(np.float32) * np.ones((1, W), np.float32)
    dst.rgb[:] = dst.rgb * (1 - floor_m[..., None]) + fl * floor_m[..., None]
    dst.blend("#0e0e26", slab * floor_m, 0.72, "normal")
    # slab highlights just below joints
    hi = np.zeros((H, W), np.float32)
    hi[1:, :] = np.clip(slab[:-1] - slab[1:], 0, 1)
    dst.blend("#55588e", hi * floor_m, 0.5, "normal")

    # warm brazier pool on floor
    pool = np.exp(-((xs - 640) / 300.0) ** 2 - ((ys - 676) / 46.0) ** 2)
    pool_q = np.floor(pool * 9 + 0.5) / 9.0
    dst.blend("#c8602a", pool_q * floor_m, 0.60, "add")
    pool2 = np.exp(-((xs - 640) / 150.0) ** 2 - ((ys - 668) / 26.0) ** 2)
    pool2_q = np.floor(pool2 * 7 + 0.5) / 7.0
    dst.blend("#ffb050", pool2_q * floor_m, 0.55, "add")
    # cool window reflections on floor (left blue, right magenta)
    refl_b = np.exp(-((xs - 300) / 150.0) ** 2 - ((ys - 660) / 30.0) ** 2) * (1 - smoothstep(0.3, 0.9, sn))
    dst.blend("#3a6ad0", refl_b * floor_m, 0.30, "add")
    refl_m = np.exp(-((xs - 980) / 140.0) ** 2 - ((ys - 660) / 30.0) ** 2) * smoothstep(0.3, 0.9, sn)
    dst.blend("#b04a9a", refl_m * floor_m, 0.28, "add")
    # horizontal baseboard shadow where the wall meets the floor
    base_sh = np.exp(-((ys - floor_top) / 9.0) ** 2) * 0.8
    dst.blend("#07081a", base_sh * np.ones((1, W), np.float32), 0.85, "normal")
    # floor front edge darker (vignette)
    dst.blend("#08081a", smoothstep(0.75, 1.0, fy) * np.ones((1, W), np.float32), 0.35, "normal")

    # ---- the central brazier (warm orange/gold glow near lower center) --------
    bxc, byc = 640, 624
    # stone pedestal
    fill_poly(dst, [(bxc - 44, 640), (bxc - 34, 600), (bxc - 26, 596), (bxc + 26, 596), (bxc + 34, 600), (bxc + 44, 640)], "#2a2a58", 1.0, False)
    fill_rect(dst, bxc - 54, 636, bxc + 54, 646, "#33346a", 1.0, False)
    fill_rect(dst, bxc - 46, 644, bxc + 46, 648, "#15153a", 1.0, False)
    # pedestal rim light (warm on top, cool on left)
    fill_poly(dst, [(bxc - 34, 600), (bxc - 26, 596), (bxc + 26, 596), (bxc + 34, 600), (bxc + 28, 606), (bxc - 28, 606)], "#ff9a4a", 0.55, False, "add")
    # bowl
    bowl = [(bxc - 64, 592), (bxc - 50, 610), (bxc - 28, 620), (bxc, 623), (bxc + 28, 620), (bxc + 50, 610), (bxc + 64, 592)]
    fill_poly(dst, bowl, "#3a2e48", 1.0, False)
    fill_poly(dst, [(bxc - 64, 592), (bxc - 52, 596), (bxc - 28, 604), (bxc, 607), (bxc + 28, 604), (bxc + 52, 596), (bxc + 64, 592),
                    (bxc + 56, 588), (bxc - 56, 588)], "#ff9a4a", 0.7, False, "add")
    fill_ellipse(dst, bxc, 590, 64, 10, "#2a2038", 1.0, False)
    # coals
    for k in range(14):
        cx_ = bxc + rng.uniform(-48, 48)
        cy_ = 590 + rng.uniform(-5, 4)
        fill_ellipse(dst, cx_, cy_, rng.uniform(3, 7), rng.uniform(2, 4), "#ff7a2a" if rng.random() < 0.6 else "#ffc050", 0.9, False, "add")

    # big warm halo (concentric steps)
    glow(dst, bxc, 560, 420, (150, 56, 20), 0.42, steps=13, power=2.2, wrap_x=False, yscale=0.78)
    glow(dst, bxc, 560, 260, (230, 100, 30), 0.45, steps=11, power=2.2, wrap_x=False, yscale=0.82)
    glow(dst, bxc, 570, 150, (255, 160, 60), 0.50, steps=9, power=2.0, wrap_x=False, yscale=0.9)
    glow(dst, bxc, 566, 78, (255, 220, 130), 0.55, steps=7, power=2.0, wrap_x=False, yscale=1.0)

    # flame: layered tongues (pixel art)
    def flame(dst, fx, fy, w, h, cols, seed=0, wrap=False):
        r = np.random.default_rng(seed)
        layers = [(1.0, cols[0]), (0.74, cols[1]), (0.48, cols[2]), (0.24, cols[3])]
        for (k, col) in layers:
            pts = []
            n = 9
            # build a teardrop with wavy left/right
            left = []
            right = []
            for i in range(n + 1):
                u = i / n
                half = (w * k * 0.5) * (math.sin(math.pi * (0.12 + 0.88 * u)) ** 0.85) * (1 - 0.35 * u)
                wob = math.sin(u * 7 + seed) * w * 0.07 * u
                yy = fy - u * h * (0.55 + 0.45 * k)
                left.append((fx + wob - half, yy))
                right.append((fx + wob * 1.4 + half, yy))
            # tip
            tip = (fx + math.sin(7 + seed) * w * 0.12, fy - h * (0.55 + 0.45 * k) - h * 0.06)
            poly = left + [tip] + right[::-1]
            fill_poly(dst, poly, col, 0.95, wrap, "add" if k < 1.0 else "normal")
    flame(dst, bxc, 592, 84, 118, ["#ff6a1a", "#ff9a2a", "#ffd25a", "#fff2b0"], seed=3)
    flame(dst, bxc - 22, 590, 44, 76, ["#ff7a1a", "#ffb03a", "#ffe27a", "#fff6c8"], seed=5)
    flame(dst, bxc + 26, 590, 40, 68, ["#ff7a1a", "#ffb03a", "#ffe27a", "#fff6c8"], seed=8)
    flame(dst, bxc + 2, 590, 36, 140, ["#ff5a1a", "#ff8a2a", "#ffc84a", "#ffec9a"], seed=11)
    # sparks from the brazier
    for _ in range(90):
        k = rng.random()
        yy = 560 - rng.random() ** 1.2 * 220
        xx = bxc + rng.normal(0, 26 + (590 - yy) * 0.18)
        col = C("#ffd27a") if rng.random() < 0.6 else C("#ff9a3a")
        a = (1 - k * 0.85) * (0.5 + 0.5 * rng.random())
        add_pixel(dst, xx, yy, col, a, False, "add")
        if rng.random() < 0.25:
            glow(dst, int(xx), int(yy), 6, col, 0.3 * a, steps=4, power=2.0, wrap_x=False)

    # ---- foreground framing: dark side pillars + top beam ---------------------
    fg = Layer(W, H)
    # left foreground pillar with broken capital
    fill_poly(fg, [(0, 720), (0, 60), (30, 46), (64, 54), (76, 80), (76, 210), (62, 226), (62, 600),
                   (86, 618), (94, 660), (120, 680), (130, 720)], "#06060e", 1.0, False)
    # right foreground pillar
    fill_poly(fg, [(1280, 720), (1280, 40), (1244, 30), (1212, 42), (1204, 76), (1204, 250), (1218, 268),
                   (1218, 580), (1190, 604), (1182, 652), (1150, 676), (1140, 720)], "#06060e", 1.0, False)
    # top-left hanging broken beam / arch fragment
    fill_poly(fg, [(0, 0), (420, 0), (392, 26), (330, 34), (300, 52), (236, 46), (200, 64), (150, 56), (120, 80),
                   (70, 76), (40, 96), (0, 104)], "#06060e", 1.0, False)
    # top-right arch fragment
    fill_poly(fg, [(1280, 0), (900, 0), (930, 22), (996, 30), (1030, 50), (1090, 44), (1124, 66), (1170, 58),
                   (1206, 84), (1240, 80), (1260, 98), (1280, 96)], "#06060e", 1.0, False)
    # hanging chains + broken lamp from the ceiling
    for (cxp, cy0, ln) in ((330, 34, 150), (980, 28, 120), (470, 0, 90), (840, 0, 70)):
        pts = []
        for k in range(int(ln // 8) + 1):
            pts.append((cxp + (2 if k % 2 else -2) * 0.6, cy0 + k * 8))
        draw_lines(fg, [pts], "#06060e", 3, 1.0, False)
        fill_ellipse(fg, cxp, cy0 + ln + 6, 7, 10, "#06060e", 1.0, False)
    # foreground floor rubble silhouettes at corners
    fill_poly(fg, [(0, 720), (0, 676), (40, 660), (86, 672), (140, 700), (170, 720)], "#06060e", 1.0, False)
    fill_poly(fg, [(1280, 720), (1280, 668), (1240, 654), (1190, 670), (1140, 696), (1110, 720)], "#06060e", 1.0, False)

    fga = fg.a
    dst.rgb[:] = dst.rgb * (1 - fga[..., None]) + fg.rgb * fga[..., None]
    # warm rim on fg edges facing the brazier
    fr = edge_rim(fga, 2, 0, False) * (xs < 640) + edge_rim(fga, -2, 0, False) * (xs >= 640)
    dst.blend("#ff8a3a", fr, 0.55, "normal")
    ft = edge_rim(fga, 0, 2, False)
    dst.blend("#3a4a8c", ft, 0.40, "normal")

    # ---- dust motes + warm embers drifting ------------------------------------
    ash_specks(dst, 130, 221, 120, 640, ["#c8d4ff", "#9aa8e8", "#ffe0b0", "#8a98d0"], glow_frac=0.35,
               big_frac=0.05, alpha=0.55)
    ash_specks(dst, 80, 222, 250, 690, ["#ffb060", "#ff8a4a", "#ffd080"], glow_frac=0.7, big_frac=0.12, alpha=0.85)

    # gentle edge vignette
    vx = (np.arange(W)[None, :] - W * 0.5) / (W * 0.5)
    vy = (np.arange(H)[:, None] - H * 0.52) / (H * 0.62)
    vd = np.clip(np.sqrt(vx * vx + vy * vy), 0, 1.6)
    vig = smoothstep(0.78, 1.3, vd) * 0.55
    dst.rgb *= (1 - vig[..., None])

    path = os.path.join(OUT, "bg_sanctuary.png")
    im = finish(dst, path)
    print("  bg_sanctuary.png  %dx%d  %.1fs" % (im.size[0], im.size[1], time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  Region layer helpers
# ----------------------------------------------------------------------------

def copies(x, margin=160):
    """x offsets that need to be drawn to cover the wrap for an object at x."""
    out = [0]
    if x - margin < 0:
        out.append(W)
    if x + margin >= W:
        out.append(-W)
    return out


def draw_rooftops(layer, seed, base_y, count, hmin, hmax, wmin, wmax, color, x_min=0, x_max=W,
                  chimneys=True, rim=None, wrap=True, gable_prob=0.5, roof_col=None):
    rng = np.random.default_rng(seed)
    rc = roof_col or color
    for _ in range(count):
        cx = rng.uniform(x_min, x_max)
        bw = rng.uniform(wmin, wmax)
        bh = rng.uniform(hmin, hmax)
        top = base_y - bh
        is_gable = rng.random() < gable_prob
        gable_h = rng.uniform(10, 26)
        has_chim = chimneys and rng.random() < 0.6
        chdx = rng.uniform(-bw / 2, bw / 2 - 6)
        chtop = top - rng.uniform(14, 28)
        wins = [(rng.uniform(-bw / 2 + 4, bw / 2 - 7), top + rng.uniform(10, max(12, bh - 10)))
                for _ in range(int(rng.integers(1, 4)))]
        # every random decision is made ONCE; copies below are pure translations
        for dx in (copies(cx, bw + 56) if wrap else [0]):
            x = cx + dx
            fill_rect(layer, x - bw / 2, top, x + bw / 2, base_y + 30, color, 1.0, False)
            if is_gable:
                fill_poly(layer, [(x - bw / 2 - 4, top), (x, top - gable_h), (x + bw / 2 + 4, top)], rc, 1.0, False)
            else:
                fill_poly(layer, [(x - bw / 2 - 3, top), (x - bw / 2 + bw * 0.25, top - 12), (x + bw / 2 + 3, top - 2),
                                  (x + bw / 2 + 3, top + 4), (x - bw / 2 - 3, top + 4)], rc, 1.0, False)
            if has_chim:
                fill_rect(layer, x + chdx, chtop, x + chdx + 5, top + 2, color, 1.0, False)
            for wx, wy in wins:
                fill_rect(layer, x + wx, wy, x + wx + 3, wy + 4, "#0a0818", 0.9, False)


def draw_bare_tree(layer, x, base_y, height, color, seed, wrap=True, lean=0.0, branches=5):
    rng = np.random.default_rng(seed)
    segs = []
    tw = max(4, int(height * 0.065))
    top_y = base_y - height * 0.42
    tx = lean * height * 0.4

    def grow(px, py, ang, length, width, depth):
        pts = [(px, py)]
        a = ang
        for i in range(3):
            a += rng.uniform(-0.28, 0.28)
            px += math.cos(a) * length / 3
            py += math.sin(a) * length / 3
            pts.append((px, py))
        segs.append((pts, width))
        if depth > 0:
            n = 2 if depth > 1 else int(rng.integers(1, 3))
            for _ in range(n):
                da = rng.uniform(-0.75, 0.75) + (-0.25 if depth % 2 else 0.2)
                grow(px, py, a + da, length * rng.uniform(0.58, 0.76), max(1.5, width * 0.62), depth - 1)

    # build the tree once in local coordinates (px relative to the trunk base)
    segs.append(([(0.0, base_y + 8), (lean * height * 0.12, base_y - height * 0.2), (tx, top_y)], tw))
    for k in range(branches):
        a = -math.pi / 2 + (k - (branches - 1) / 2) * 0.42 + rng.uniform(-0.15, 0.15)
        grow(tx, top_y + rng.uniform(-4, 6), a, height * rng.uniform(0.30, 0.44), max(2.0, tw * 0.62), 2)
    segs.append(([(-tw * 1.2, base_y + 6), (0.0, base_y - tw * 1.2), (tw * 1.2, base_y + 6)], max(2, tw * 0.7)))
    for dx in (copies(x, height * 0.95 + abs(tx) + 12) if wrap else [0]):
        for pts, wd in segs:
            draw_lines(layer, [[(x + dx + px, py) for px, py in pts]], color, max(1, int(round(wd))), 1.0, False)


def draw_banner_pole(layer, x, base_y, pole_h, bw, bh, color, color2, seed, wrap=True, dx_extra=0):
    # banner shape is deterministic; the only randomness is in the seed-less geometry
    rng = np.random.default_rng(seed)
    teeth = [rng.uniform(0, 1) for _ in range(4)]
    for dx in (copies(x, 80) if wrap else [0]):
        dx += dx_extra
        draw_lines(layer, [[(x + dx, base_y), (x + dx, base_y - pole_h)]], color, 3, 1.0, False)
        fill_poly(layer, [(x + dx - 2, base_y - pole_h), (x + dx + 2, base_y - pole_h),
                          (x + dx + 5, base_y - pole_h - 10)], "#3a3050", 1.0, False)
        y0 = base_y - pole_h + 8
        left = [(x + dx - bw / 2, y0), (x + dx - bw / 2 + 3, y0 + bh * 0.5), (x + dx - bw / 2, y0 + bh)]
        right = [(x + dx + bw / 2, y0), (x + dx + bw / 2 - 2, y0 + bh * 0.55), (x + dx + bw / 2, y0 + bh * 0.9)]
        bot = [(x + dx + bw * 0.3, y0 + bh + 10), (x + dx + bw * 0.1, y0 + bh - 2), (x + dx - bw * 0.12, y0 + bh + 14),
               (x + dx - bw * 0.32, y0 + bh + 2)]
        fill_poly(layer, left + bot + right[::-1], color, 1.0, False)
        fill_poly(layer, [(x + dx - 2, y0), (x + dx + 1, y0 + bh * 0.46), (x + dx - 1, y0 + bh * 0.9),
                          (x + dx - bw * 0.2, y0 + bh * 0.8), (x + dx - bw * 0.1, y0)], color2, 0.7, False)
        draw_lines(layer, [[(x + dx - bw / 2, y0 + 3), (x + dx + bw / 2, y0 + 3)]], color2, 2, 0.8, False)


def draw_crenel_wall(layer, x0, x1, top_base, base_y, color, seed, wrap=True, broken=True, crenel=True, rim=None):
    """Ruined wall segment with crenellations & jagged broken top (wrap-safe copies)."""
    rng = np.random.default_rng(seed)
    n = max(3, int((x1 - x0) / 26))
    tops = []
    for i in range(n + 1):
        px = x0 + (x1 - x0) * i / n
        base_top = top_base + (rng.uniform(-14, 14) if broken else 0)
        tops.append((px, base_top))
    cren = []
    for i in range(n):
        if rng.random() < (0.25 if broken else 0.05):
            continue
        px = x0 + (x1 - x0) * (i + 0.5) / n
        py = top_base + (rng.uniform(-14, 14) if broken else 0)
        cren.append((px, py))
    offs = copies((x0 + x1) / 2, abs(x1 - x0) / 2 + 30) if wrap else [0]
    for dx in offs:
        a, b = x0 + dx, x1 + dx
        pts = [(a, base_y + 20)] + [(px + dx, py) for px, py in tops] + [(b, base_y + 20)]
        fill_poly(layer, pts, color, 1.0, False)
        if crenel:
            for px, py in cren:
                fill_rect(layer, px + dx - 7, py - 14, px + dx + 7, py + 2, color, 1.0, False)
        if rim:
            rpts = [[(px + dx, py - 12), (px + dx, py)] for px, py in tops]
            draw_lines(layer, rpts, rim, 2, 0.35, False)


def soft_edge_ground(dst, heights, color, rim=None, rim_alpha=0.5, alpha=1.0):
    m = ridge_mask(dst, heights)
    dst.blend(color, m, alpha, "normal")
    if rim is not None:
        rim_light_fast(dst, heights, rim, rim_alpha, 2, "normal")


def add_fireflies(dst, n, seed, y0, y1, colors, radius=10, alpha=0.9, wrap_x=True):
    rng = np.random.default_rng(seed)
    cols = [C(c) for c in colors]
    for _ in range(n):
        x = rng.uniform(0, dst.w)
        y = rng.uniform(y0, y1)
        col = cols[rng.integers(0, len(cols))]
        a = alpha * (0.45 + 0.55 * rng.random())
        add_pixel(dst, x, y, col, a, wrap_x, "add")
        add_pixel(dst, x + 1, y, col, a * 0.5, wrap_x, "add")
        add_pixel(dst, x, y + 1, col, a * 0.5, wrap_x, "add")
        glow(dst, int(x) % dst.w, int(y), radius, col, 0.30 * a, steps=4, power=2.2, wrap_x=wrap_x)


def crystal_shard(layer, x, y, w, h, ang, col_body, col_light, col_dark, wrap=False, glow_col=None, glow_r=30):
    """Faceted crystal shard rising from (x,y)."""
    ca, sa = math.cos(ang), math.sin(ang)
    def T(px, py):
        return (x + px * ca - py * sa, y + px * sa + py * ca)
    base_l = T(-w / 2, 0); base_r = T(w / 2, 0)
    tip = T(w * 0.08, -h)
    mid_l = T(-w * 0.62, -h * 0.55)
    mid_r = T(w * 0.50, -h * 0.62)
    fill_poly(layer, [base_l, mid_l, tip, mid_r, base_r], col_body, 1.0, wrap)
    fill_poly(layer, [base_l, mid_l, tip, T(0, -h * 0.4)], col_dark, 0.85, wrap)
    fill_poly(layer, [T(0, -h * 0.4), tip, mid_r, T(w * 0.12, -h * 0.42)], col_light, 0.9, wrap)
    if glow_col is not None:
        glow(layer, x, y - h * 0.5, glow_r, glow_col, 0.35, steps=5, power=2.2, wrap_x=wrap, additive=True)


# ----------------------------------------------------------------------------
#  R1 - FALLEN KINGDOM
# ----------------------------------------------------------------------------

def r1_far():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    w2, h2 = W // 2, H // 2
    stops = [(0, "#05061a"), (60, "#090b28"), (130, "#15143e"), (200, "#221a52"), (265, "#342364"),
             (320, "#4c2b6e"), (370, "#6f3872"), (410, "#95476d"), (442, "#bc6164"), (466, "#d48062"),
             (480, "#c47662"), (500, "#8c525e"), (540, "#3e2a4c"), (600, "#1a1432"), (720, "#0c0a1e")]
    ramp = ["#05061a", "#090b28", "#15143e", "#221a52", "#342364", "#4c2b6e", "#6f3872",
            "#95476d", "#bc6164", "#d48062", "#e8a070"]
    dst.rgb[:] = dither_sky(W, H, stops, ramp, n=22, strength=0.95, noise_amp=0.08, seed=301)
    ys = np.arange(H, dtype=np.float32)[:, None]

    # stars + pale moon
    star_field(dst, 520, 302, 0, 320, ["#c8d4ff", "#9fb2e8", "#e8e2ff", "#8a8fd0"], 0.95, alpha=0.85)
    star_field(dst, 60, 303, 0, 240, ["#ffffff", "#cfe6ff"], 1.0, alpha=0.95)
    mx, my, mr = 310, 116, 40
    glow(dst, mx, my, 200, (52, 66, 124), 0.55, steps=10, power=2.0, additive=True)
    glow(dst, mx, my, 96, (110, 120, 186), 0.5, steps=7, power=2.0, additive=True)
    moon = mask_ellipse(W, H, mx, my, mr, mr)
    dst.blend("#d6d2ec", moon, 0.96)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - (mx - 11)) ** 2 + (yy - (my - 10)) ** 2)
    shade = np.clip((d - mr * 0.35) / (mr * 1.15), 0, 1)
    dst.blend("#9a98cc", moon * (shade > 0.45), 0.55)
    dst.blend("#7372a8", moon * (shade > 0.78), 0.6)
    mar = value_noise(W, H, 24, 24, 304, 2, wrap_x=True)
    dst.blend("#b2afd8", moon * (mar > 0.56), 0.55)
    dst.blend("#f5f2ff", moon * (1 - shift_mask(moon, 3, 3, False)), 0.9, "add")
    # broken bite of the moon (crescent-ish eclipse shadow)
    bite = mask_ellipse(W, H, mx + 34, my - 14, mr * 0.86, mr * 0.86)
    dst.blend("#181642", moon * bite, 0.50) if False else None

    # clouds (wrapped)
    cloud_band(dst, 311, 420, 20, "#8a4474", 0.70, stretch=300, detail=28, edge_color="#e89478",
               rim_alpha=0.6, threshold=0.44, y_wobble=14, wrap_x=True, lit_bottom=True)
    cloud_band(dst, 312, 366, 24, "#5e2d6c", 0.78, stretch=280, detail=30, edge_color="#c8708c",
               rim_alpha=0.5, threshold=0.46, y_wobble=18, wrap_x=True, lit_bottom=True)
    cloud_band(dst, 313, 292, 28, "#3c2060", 0.84, stretch=320, detail=36, edge_color="#8a4f9a",
               rim_alpha=0.40, threshold=0.45, y_wobble=24, wrap_x=True)
    cloud_band(dst, 314, 208, 34, "#241846", 0.88, stretch=360, detail=44, edge_color="#5a3e8a",
               rim_alpha=0.32, threshold=0.45, y_wobble=28, wrap_x=True)
    cloud_band(dst, 315, 116, 38, "#141234", 0.90, stretch=400, detail=52, edge_color="#33306a",
               rim_alpha=0.28, threshold=0.45, y_wobble=26, wrap_x=True)

    # jagged far mountains
    r1 = fbm1d(W, 260, 321, 6, 0.60, ridged=True)
    hts1 = 462 - (r1 ** 1.6) * 150
    dst.blend("#3d2e6c", ridge_mask(dst, hts1), 1.0)
    rim_light_fast(dst, hts1, "#8068a8", 0.55, 2, "normal")
    fac = smoothstep(0.56, 0.76, value_noise(w2, h2, 14, 30, 322, 2, wrap_x=True))
    fac = np.repeat(np.repeat(fac, 2, 0), 2, 1)
    dst.blend("#5c4890", ridge_mask(dst, hts1) * fac, 0.45)
    r2 = fbm1d(W, 170, 323, 6, 0.62, ridged=True)
    hts2 = 488 - (r2 ** 1.7) * 100
    dst.blend("#261d50", ridge_mask(dst, hts2), 1.0)
    rim_light_fast(dst, hts2, "#5e4a8a", 0.5, 2, "normal")

    # horizon haze
    fog_n = value_noise(w2, h2, 150, 12, 324, 3, wrap_x=True)
    fog_n = np.repeat(np.repeat(fog_n, 2, 0), 2, 1)
    fog = np.clip(np.exp(-((ys - 470) / 20.0) ** 2) * (0.55 + fog_n * 0.9), 0, 1)
    dst.blend("#9a567a", fog, 0.55)
    fog2 = np.clip(np.exp(-((ys - 486) / 12.0) ** 2) * (0.5 + fog_n * 0.8), 0, 1)
    dst.blend("#c07a70", fog2, 0.38, "screen")

    # ---- distant broken castle cities (wrapped) -------------------------------
    city = Layer(W, H)
    spec = [(60, 490, 34, 92, 0.8, 0.0), (98, 486, 24, 56, 0.7, 0.0), (132, 486, 32, 118, 0.85, 0.0),
            (170, 494, 22, 50, 0.5, 0.4), (206, 500, 30, 74, 0.7, 0.0), (246, 504, 20, 40, 0.6, 0.25),
            (330, 498, 16, 30, 0.6, 0.0),
            (760, 500, 22, 44, 0.6, 0.0), (792, 494, 34, 96, 0.85, 0.0), (836, 490, 24, 60, 0.7, 0.3),
            (876, 496, 30, 80, 0.8, 0.0), (918, 502, 22, 44, 0.6, 0.0),
            (1110, 496, 26, 64, 0.7, 0.0), (1146, 488, 36, 112, 0.9, 0.0), (1190, 492, 24, 56, 0.6, 0.3),
            (1230, 494, 30, 86, 0.8, 0.0), (1266, 498, 22, 46, 0.6, 0.0)]
    for i_, (cx, by, w_, h_, sp, br) in enumerate(spec):
        sd = i_
        for dx in copies(cx, 70):
            for p in gothic_tower_polys(cx + dx, by, w_, h_, sp, br, sd + 10):
                fill_poly(city, p, "#1e1946", 1.0, False)
    # connecting battlements / walls
    for (x0, x1, yt) in ((40, 260, 474), (736, 940, 478), (1090, 1280, 476)):
        for dx in copies((x0 + x1) / 2, (x1 - x0) / 2 + 10):
            fill_rect(city, x0 + dx, yt, x1 + dx, 520, "#1e1946", 1.0, False)
            for k in range(x0, x1, 10):
                fill_rect(city, k + dx, yt - 7, k + 5 + dx, yt + 2, "#1e1946", 1.0, False)
    dst.rgb[:] = dst.rgb * (1 - city.a[..., None]) + city.rgb * city.a[..., None]
    dst.blend("#6a58a0", edge_rim(city.a, 2, 0, False), 0.45, "normal")
    dst.blend("#7a68b0", edge_rim(city.a, 0, 2, False), 0.35, "normal")

    # ember windows on the distant city
    rngw = np.random.default_rng(331)
    for _ in range(90):
        tx = rngw.uniform(0, W)
        ty = rngw.uniform(410, 500)
        if city.a[int(ty), int(tx) % W] > 0.5:
            col = C("#ffb45a") if rngw.random() < 0.7 else C("#ffe09a")
            fill_rect(dst, tx, ty, tx + 2, ty + 3, col, 0.9, False, "normal")
            if rngw.random() < 0.5:
                glow(dst, int(tx), int(ty), 8, col, 0.3, steps=4, power=2.2, wrap_x=True)

    # ---- ruined aqueduct (wrapped) --------------------------------------------
    horiz_col = sky_by_y(W, H, [(410, "#6f3872"), (440, "#95476d"), (466, "#c46862"), (486, "#a85c5e"), (520, "#6a4058")])

    def aqueduct(cx0, cx1, top, pier=14, span=28, gap=None, col="#1b1642"):
        for dx in copies((cx0 + cx1) / 2, (cx1 - cx0) / 2 + 10):
            a, b = cx0 + dx, cx1 + dx
            fill_rect(dst, a, top, b, top + 8, col, 1.0, False)
            x = a
            while x < b - pier:
                skip = gap is not None and (gap[0] + dx < x + pier / 2 < gap[1] + dx)
                if not skip:
                    fill_rect(dst, x, top + 10, x + pier, top + 56, col, 1.0, False)
                x += span + pier
            x = a
            while x + span + pier <= b:
                if gap is None or not (gap[0] + dx - 8 < x < gap[1] + dx):
                    cx = x + span / 2 + pier / 2
                    # arch cut revealing the horizon behind
                    arch = [(cx - span / 2 + 1, top + 44)]
                    for i in range(1, 12):
                        an = math.pi * (1 - i / 12.0)
                        arch.append((cx + math.cos(an) * (span / 2 - 1), top + 44 - math.sin(an) * 22))
                    arch.append((cx + span / 2 - 1, top + 44))
                    # hole: paint with the horizon colour band (approximate see-through)
                    hm = mask_poly(W, H, arch + [(cx + span / 2 - 1, top + 18), (cx - span / 2 + 1, top + 18)])
                    hm[:int(top) + 11] = 0
                    dst.rgb[:] = dst.rgb * (1 - (hm * 0.88)[..., None]) + horiz_col * (hm * 0.88)[..., None]
                x += span + pier

    aqueduct(486, 700, 442, gap=(596, 628))
    # broken stub end
    for dx in copies(628, 30):
        fill_poly(dst, [(596 + dx, 442), (628 + dx, 442), (632 + dx, 460), (620 + dx, 474), (606 + dx, 462),
                        (598 + dx, 480), (590 + dx, 460)], "#1b1642", 1.0, False)

    # ---- collapsed bridge (wrapped) -------------------------------------------
    for dx in copies(1180, 130):
        fill_poly(dst, [(1050 + dx, 456), (1140 + dx, 450), (1142 + dx, 458), (1052 + dx, 465)], "#1b1642", 1.0, False)
        fill_poly(dst, [(1140 + dx, 450), (1156 + dx, 452), (1158 + dx, 464), (1144 + dx, 470), (1142 + dx, 458)], "#1b1642", 1.0, False)
        fill_poly(dst, [(1196 + dx, 446), (1210 + dx, 444), (1209 + dx, 456), (1198 + dx, 460)], "#1b1642", 1.0, False)
        fill_poly(dst, [(1210 + dx, 444), (1284 + dx, 440), (1286 + dx, 448), (1212 + dx, 456)], "#1b1642", 1.0, False)
        for px_ in (1076, 1118, 1236, 1264):
            fill_rect(dst, px_ + dx - 4, 456, px_ + dx + 4, 502, "#1b1642", 1.0, False)
        fill_poly(dst, [(1162 + dx, 498), (1184 + dx, 488), (1190 + dx, 496), (1174 + dx, 508), (1166 + dx, 514)], "#1b1642", 1.0, False)

    # lower ground mass, hazy far city floor
    g = 560 + (fbm1d(W, 180, 341, 4) - 0.5) * 30
    dst.blend("#14112e", ridge_mask(dst, g), 1.0)
    rim_light_fast(dst, g, "#5a3f6a", 0.4, 2, "normal")
    g2 = 620 + (fbm1d(W, 240, 342, 4) - 0.5) * 30
    dst.blend("#0d0b22", ridge_mask(dst, g2), 1.0)
    # dark distant roof hints y 560..700 are covered by the near layer
    town = Layer(W, H)
    draw_rooftops(town, 351, 668, 40, 26, 62, 34, 80, "#100d28", gable_prob=0.6, roof_col="#0d0b22")
    fill_rect(town, 0, 660, W, H, "#100d28", 1.0, True)
    dst.rgb[:] = dst.rgb * (1 - town.a[..., None]) + town.rgb * town.a[..., None]
    dst.blend("#3e2e64", edge_rim(town.a, 0, 2, False), 0.30, "normal")
    mist = np.clip(np.exp(-((ys - 600) / 34.0) ** 2) * (0.5 + fog_n * 0.8), 0, 1)
    dst.blend("#2a1f4a", mist, 0.5)
    mist2 = np.clip(np.exp(-((ys - 655) / 22.0) ** 2) * (0.4 + fog_n * 0.7), 0, 1)
    dst.blend("#3a2a58", mist2, 0.42)
    # scattered ember pinpricks in the lower town (wrapped)
    for _ in range(46):
        tx = int(rngw.uniform(0, W)); ty = int(rngw.uniform(612, 690))
        if town.a[ty, tx] > 0.5:
            col = C("#ff9a4a") if rngw.random() < 0.7 else C("#ffc878")
            fill_rect(dst, tx, ty, tx + 2, ty + 2, col, 0.75, False, "normal")
            if rngw.random() < 0.3:
                glow(dst, tx, ty, 7, col, 0.25, steps=4, power=2.2, wrap_x=True)

    _t = time.time()
    im = finish(dst, os.path.join(OUT, "bg_r1_far.png"), rgba=True)
    print("  bg_r1_far.png  %.1fs" % (time.time() - t0))
    return im


def r1_near():
    t0 = time.time()
    dst = Layer(W, H)
    ys = np.arange(H, dtype=np.float32)[:, None]

    # ---- back row: distant darkened rooftops --------------------------------
    back = Layer(W, H)
    draw_rooftops(back, 411, 640, 26, 26, 74, 40, 96, "#18133c", gable_prob=0.55, roof_col="#141036")
    fill_rect(back, 0, 618, W, H, "#18133c", 1.0, True)
    dst.rgb[:] = back.rgb
    dst.a[:] = back.a

    # ---- mid row: ruined walls, broken towers -------------------------------
    mid = Layer(W, H)
    draw_crenel_wall(mid, 34, 232, 396, 660, "#0e0b20", 412, broken=True)
    draw_crenel_wall(mid, 548, 790, 462, 660, "#0e0b20", 413, broken=True)
    draw_crenel_wall(mid, 962, 1218, 372, 660, "#0e0b20", 414, broken=True)
    # a broken watch tower
    for p in gothic_tower_polys(150, 640, 56, 150, 0.6, 0.42, 415, buttress=True, steps=False):
        fill_poly(mid, p, "#0e0b20", 1.0, False)
    for p in gothic_tower_polys(1090, 640, 64, 190, 0.7, 0.36, 416, buttress=True, steps=False):
        fill_poly(mid, p, "#0e0b20", 1.0, False)
    for p in gothic_tower_polys(690, 640, 40, 130, 0.6, 0.45, 417, buttress=True, steps=False):
        fill_poly(mid, p, "#0e0b20", 1.0, False)
    # crenel rows on top of walls (chunky)
    rng = np.random.default_rng(418)
    for (x0, x1, yt) in ((40, 228, 396), (552, 786, 462), (966, 1214, 372)):
        for k in range(x0, x1 - 12, 26):
            if rng.random() < 0.72:
                dy = rng.uniform(-10, 10)
                for dx in copies(k, 30):
                    fill_rect(mid, k + dx, yt - 15 + dy, k + 13 + dx, yt + 4 + dy, "#0e0b20", 1.0, False)
    # gaps / holes in walls showing the far sky
    hole = mask_ellipse(W, H, 610, 560, 12, 18) + mask_poly(W, H, gothic_window_pts(180, 490, 18, 46))
    hole += mask_poly(W, H, gothic_window_pts(1040, 470, 20, 52)) + mask_ellipse(W, H, 1010, 440, 9, 12)
    hole += mask_poly(W, H, gothic_window_pts(1140, 500, 16, 40))
    mid.a = np.maximum(mid.a - np.clip(hole, 0, 1), 0)
    dst.rgb = dst.rgb * (1 - mid.a[..., None]) + mid.rgb * mid.a[..., None]
    dst.a = dst.a + (1 - dst.a) * mid.a

    # rim light on mid layer (moonlight violet)
    mr_ = edge_rim(mid.a, 0, 2, False)
    dst.blend("#6b5aa8", mr_ * (mid.a > 0.5), 0.45, "normal")
    mr2 = edge_rim(mid.a, -2, 0, False)
    dst.blend("#4f4a92", mr2 * (mid.a > 0.5), 0.35, "normal")

    # ---- foreground silhouette layer -----------------------------------------
    fg = Layer(W, H)
    draw_rooftops(fg, 421, 676, 20, 42, 92, 54, 118, "#0a0817", gable_prob=0.62, roof_col="#090714")
    # solid foreground ground
    gr = 660 + (fbm1d(W, 130, 422, 4) - 0.5) * 22
    fg.blend("#090715", ridge_mask(dst, gr), 1.0)
    # bare trees, banner poles
    draw_bare_tree(fg, 318, 660, 236, "#090715", 423, lean=0.05, branches=5)
    draw_bare_tree(fg, 872, 660, 200, "#090715", 424, lean=-0.08, branches=4)
    draw_bare_tree(fg, 1222, 660, 220, "#090715", 425, lean=0.02, branches=5)
    draw_bare_tree(fg, 42, 662, 150, "#090715", 426, lean=-0.05, branches=4)
    draw_banner_pole(fg, 468, 660, 196, 34, 86, "#5a1626", "#310b16", 427)
    draw_banner_pole(fg, 1012, 660, 168, 30, 70, "#5a1626", "#310b16", 428)
    # a leaning fallen cross / grave markers
    draw_lines(fg, [[(760, 662), (772, 606)], [(748, 624), (782, 616)]], "#090715", 6, 1.0, False)
    draw_lines(fg, [[(226, 664), (230, 624)], [(216, 640), (240, 636)]], "#090715", 4, 1.0, False)
    # grass / rubble fringe
    for _ in range(160):
        gx = rng.uniform(0, W); gy = rng.uniform(660, 700)
        gh = rng.uniform(6, 24); gw = rng.uniform(1.5, 3.5)
        fill_poly(fg, [(gx - gw, gy), (gx + rng.uniform(-6, 6), gy - gh), (gx + gw, gy)], "#090715", 1.0, False)
    # composite
    dst.rgb = dst.rgb * (1 - fg.a[..., None]) + fg.rgb * fg.a[..., None]
    dst.a = dst.a + (1 - dst.a) * fg.a
    # faint rim lights on foreground
    dst.blend("#5b4f98", edge_rim(fg.a, 0, 2, False), 0.40, "normal")
    dst.blend("#4a4a90", edge_rim(fg.a, -2, 0, False), 0.30, "normal")
    dst.blend("#3a3a7c", edge_rim(fg.a, 2, 0, False), 0.22, "normal")

    # ---- ember windows & banners accents -------------------------------------
    # lit windows placed on silhouettes (must land on opaque pixels)
    spots = [(150, 470), (152, 494), (146, 520), (676, 540), (686, 562), (1090, 432), (1096, 458), (1088, 500),
             (600, 548), (1020, 590), (700, 596), (86, 552), (1150, 580), (420, 604), (500, 620), (930, 610),
             (250, 600), (330, 622), (1210, 560), (800, 630), (560, 610), (640, 620)]
    for wx, wy in spots:
        if dst.a[wy, wx] > 0.6:
            col = C("#ffb050") if rng.random() < 0.7 else C("#ffd88a")
            fill_rect(dst, wx, wy, wx + 4, wy + 6, col, 0.95, False, "normal")
            fill_rect(dst, wx + 1, wy, wx + 3, wy + 2, "#0a0818", 0.8, False, "normal")
            glow(dst, wx + 2, wy + 3, 12, col, 0.35, steps=5, power=2.2, wrap_x=True)
    # emblem glints on banners
    for bx_, by_ in ((468, 524), (1012, 552)):
        if dst.a[by_, bx_] > 0.5:
            fill_poly(dst, [(bx_, by_ - 6), (bx_ + 4, by_), (bx_, by_ + 6), (bx_ - 4, by_)], "#c08038", 0.85, False)
    # drifting warm embers in front
    ash_specks(dst, 70, 431, 330, 700, ["#ffb060", "#ff8a4a", "#ffd080"], glow_frac=0.65, big_frac=0.12, alpha=0.85)

    # bottom vignette (keeps near layer grounded)
    dst.rgb *= (1 - smoothstep(0.86, 1.0, ys / H) * 0.35)[..., None]

    path = os.path.join(OUT, "bg_r1_near.png")
    im = finish(dst, path)
    print("  bg_r1_near.png  %.1fs" % (time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  R2 - HOLLOW MINES
# ----------------------------------------------------------------------------

def r2_far():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    w2, h2 = W // 2, H // 2
    stops = [(0, "#01050a"), (60, "#03101a"), (140, "#061b26"), (220, "#0a2a34"), (300, "#0f3a42"),
             (380, "#154a4c"), (440, "#1b5852"), (500, "#123c40"), (580, "#081c24"), (720, "#030a10")]
    ramp = ["#01050a", "#03101a", "#061b26", "#0a2a34", "#0f3a42", "#154a4c", "#1b5852", "#2a6e62"]
    dst.rgb[:] = dither_sky(W, H, stops, ramp, n=20, strength=0.95, noise_amp=0.10, seed=501)
    ys = np.arange(H, dtype=np.float32)[:, None]

    # rock wall texture blotches
    bn = value_noise(w2, h2, 80, 50, 502, 4, wrap_x=True)
    bn = np.repeat(np.repeat(bn, 2, 0), 2, 1)
    dst.blend("#041018", smoothstep(0.5, 0.75, bn), 0.42, "normal")
    dst.blend("#124650", smoothstep(0.5, 0.2, bn) * smoothstep(120, 330, ys) * (1 - smoothstep(420, 520, ys)), 0.30, "normal")
    # distant cave glow pools
    glow(dst, 640, 420, 330, (20, 86, 90), 0.50, steps=11, power=2.0, wrap_x=True, yscale=0.62)
    glow(dst, 180, 440, 220, (110, 66, 20), 0.40, steps=9, power=2.0, wrap_x=True, yscale=0.6)
    glow(dst, 980, 460, 240, (20, 96, 110), 0.36, steps=9, power=2.0, wrap_x=True, yscale=0.6)
    # faint distant tunnel mouth
    glow(dst, 640, 470, 120, (40, 130, 130), 0.42, steps=8, power=2.0, wrap_x=True, yscale=0.8)

    # ---- huge stalactites hanging from the ceiling (wrapped) ------------------
    stal = Layer(W, H)

    def stalactite(cx, length, width, seed, col="#030c12", rim="#1d4a52"):
        rng = np.random.default_rng(seed)
        n = 6
        left = [(-width / 2, -10)]
        right = []
        for i in range(1, n):
            u = i / n
            yy = length * u
            ww = width * (1 - u) ** 0.85 * (0.82 + 0.3 * rng.random())
            left.append((-ww / 2 + rng.uniform(-5, 5), yy))
            right.append((ww / 2 + rng.uniform(-5, 5), yy))
        tip = (rng.uniform(-6, 6), length)
        poly = left + [tip] + right[::-1] + [(width / 2, -10)]
        # secondary spike (offset width*0.45 from the main axis)
        sec = [(width * 0.23, 0), (width * 0.5, length * 0.62), (width * 0.75, 0)]
        for dx in copies(cx, width * 1.2 + 20):
            fill_poly(stal, [(cx + dx + px, py) for px, py in poly], col, 1.0, False)
            fill_poly(stal, [(cx + dx + px, py) for px, py in sec], col, 1.0, False)

    specs = [(60, 240, 86, 1), (188, 150, 58, 2), (318, 290, 98, 3), (462, 175, 64, 4), (596, 230, 78, 5),
             (742, 130, 52, 6), (866, 265, 92, 7), (1006, 168, 62, 8), (1132, 248, 82, 9), (1242, 140, 56, 10)]
    for cx, ln, wd, sd in specs:
        stalactite(cx, ln, wd, 510 + sd, col="#040e15" if sd % 2 else "#051119")
    # rim light on stalactites
    sm = stal.a
    dst.rgb[:] = dst.rgb * (1 - sm[..., None]) + stal.rgb * sm[..., None]
    dst.a = np.maximum(dst.a, sm)
    dst.blend("#2a6068", edge_rim(sm, -3, 0, True), 0.55, "normal")
    dst.blend("#184048", edge_rim(sm, -1, 2, True), 0.45, "normal")
    # interior contour stripes on some stalactites
    for cx, ln, wd, sd in specs[:6]:
        for dx in copies(cx, wd):
            draw_lines(dst, [[(cx + dx - wd * 0.12, 20), (cx + dx - wd * 0.06, ln * 0.5), (cx + dx + 2, ln * 0.86)]],
                       "#0e3038", 2, 0.5, False, "normal")

    # ---- stalagmites rising from the floor (wrapped) --------------------------
    sm2 = Layer(W, H)

    def stalagmite(cx, top_y, width, seed, col="#040d13"):
        rng = np.random.default_rng(seed)
        n = 7
        pts = [(-width * 0.62, H + 10)]
        hh = H + 10 - top_y
        for i in range(n + 1):
            u = i / n
            ww = width * (1 - u) ** 0.9 * (0.85 + 0.3 * rng.random())
            pts.append((-ww / 2 + rng.uniform(-6, 6), H + 10 - hh * u))
        pts.append((rng.uniform(-8, 8), top_y - 4))
        for i in range(n, -1, -1):
            u = i / n
            ww = width * (1 - u) ** 0.9 * (0.85 + 0.3 * rng.random())
            pts.append((ww / 2 + rng.uniform(-6, 6), H + 10 - hh * u))
        pts.append((width * 0.62, H + 10))
        comps = []
        for k in (-1, 1):
            sh = hh * rng.uniform(0.3, 0.5)
            comps.append((k * width * 0.55, sh, rng.uniform(-6, 6)))
        for dx in copies(cx, width * 1.3 + 24):
            fill_poly(sm2, [(cx + dx + px, py) for px, py in pts], col, 1.0, False)
            for (ox, sh, jx) in comps:
                sx = cx + dx + ox
                fill_poly(sm2, [(sx - width * 0.22, H + 10), (sx + jx, H + 10 - sh), (sx + width * 0.24, H + 10)], col, 1.0, False)

    sm_specs = [(110, 512, 92, 21), (250, 574, 66, 22), (392, 488, 100, 23), (540, 566, 70, 24), (680, 520, 86, 25),
                (818, 582, 60, 26), (950, 500, 96, 27), (1090, 560, 72, 28), (1210, 528, 84, 29)]
    for cx, ty, wd, sd in sm_specs:
        stalagmite(cx, ty, wd, 530 + sd, col="#050f16" if sd % 2 else "#06121a")
    sm2m = sm2.a
    dst.rgb[:] = dst.rgb * (1 - sm2m[..., None]) + sm2.rgb * sm2m[..., None]
    dst.a = np.maximum(dst.a, sm2m)
    dst.blend("#2a6068", edge_rim(sm2m, -3, 0, True), 0.50, "normal")
    dst.blend("#1a444c", edge_rim(sm2m, 0, 2, True), 0.45, "normal")
    # interior facet highlight on stalagmites
    facet = edge_rim(sm2m, -8, 0, True) * smoothstep(430, 560, ys)
    dst.blend("#0f323a", facet, 0.55, "normal")

    # bottom floor dark mass with slight rise
    fl = 664 + (fbm1d(W, 200, 541, 4) - 0.5) * 36
    dst.blend("#02090e", ridge_mask(dst, fl), 1.0)
    rim_light_fast(dst, fl, "#1b4a52", 0.45, 2, "normal")

    # ---- faint glowing crystal veins (cyan / amber) ---------------------------
    rngv = np.random.default_rng(551)
    veins_c = [[(40, 300), (90, 330), (140, 300), (190, 350), (240, 322), (300, 372)],
               [(600, 250), (650, 296), (700, 270), (760, 330), (820, 310)],
               [(1040, 330), (1090, 300), (1150, 350), (1210, 322), (1260, 360)],
               [(420, 430), (460, 450), (500, 420), (540, 462), (580, 440)]]
    veins_a = [[(330, 420), (380, 450), (430, 428), (490, 470), (540, 450)],
               [(900, 390), (950, 430), (1000, 400), (1050, 446), (1110, 420)],
               [(150, 480), (200, 450), (250, 490), (300, 462)]]
    for pts in veins_c:
        for dx in copies(pts[0][0], 40):
            seg = [(x + dx, y) for x, y in pts]
            draw_lines(dst, [seg], (24, 110, 122), 4, 0.55, False, "add")
            draw_lines(dst, [seg], "#3fd0dc", 2, 0.85, False, "add")
            for i in range(0, len(seg), 2):
                glow(dst, int(seg[i][0]), int(seg[i][1]), 26, (40, 170, 190), 0.22, steps=5, power=2.2, wrap_x=True)
                add_pixel(dst, seg[i][0], seg[i][1], (200, 255, 255), 0.7, True, "add")
    for pts in veins_a:
        for dx in copies(pts[0][0], 40):
            seg = [(x + dx, y) for x, y in pts]
            draw_lines(dst, [seg], (110, 60, 20), 4, 0.5, False, "add")
            draw_lines(dst, [seg], "#ffb24a", 2, 0.85, False, "add")
            for i in range(1, len(seg), 2):
                glow(dst, int(seg[i][0]), int(seg[i][1]), 22, (220, 130, 50), 0.22, steps=5, power=2.2, wrap_x=True)
                add_pixel(dst, seg[i][0], seg[i][1], (255, 240, 200), 0.6, True, "add")

    # distant dust motes / droplets
    add_fireflies(dst, 70, 561, 180, 560, ["#6fe0e0", "#ffc070", "#9ad8d8"], radius=8, alpha=0.55, wrap_x=True)

    # floor mist
    fn = value_noise(w2, h2, 160, 14, 562, 3, wrap_x=True)
    fn = np.repeat(np.repeat(fn, 2, 0), 2, 1)
    mist = np.clip(np.exp(-((ys - 660) / 30.0) ** 2) * (0.45 + fn * 0.85), 0, 1)
    dst.blend("#0f3540", mist, 0.62)

    im = finish(dst, os.path.join(OUT, "bg_r2_far.png"), rgba=True)
    print("  bg_r2_far.png  %.1fs" % (time.time() - t0))
    return im


def r2_near():
    t0 = time.time()
    dst = Layer(W, H)
    ys = np.arange(H, dtype=np.float32)[:, None]
    rng = np.random.default_rng(601)

    # ---- natural rock arches ---------------------------------------------------
    arch = Layer(W, H)

    def rock_arch(cx, half_outer, half_inner, top_y, base_y, thick_var, seed, col="#040c11"):
        rr = np.random.default_rng(seed)
        n = 28
        # build the whole arch ONCE in local coordinates, then translate for wrapped copies
        pts_o, pts_i = [], []
        for i in range(n + 1):
            u = i / n
            a = math.pi * (1 - u)
            lump = 1 + 0.06 * math.sin(u * 9 + seed) + rr.uniform(-0.02, 0.02)
            pts_o.append((math.cos(a) * half_outer * lump,
                          top_y + math.sin(a) * (base_y - top_y) * (half_outer / (half_outer - half_inner) * 0.78)))
        for i in range(n, -1, -1):
            u = i / n
            a = math.pi * (1 - u)
            lump = 1 + 0.07 * math.sin(u * 7 + seed + 2) + rr.uniform(-0.03, 0.03)
            iy = top_y + math.sin(a) * (base_y - top_y) * 0.72 * (half_outer - half_inner) / half_outer * 1.9 + (base_y - top_y) * 0.14
            pts_i.append((math.cos(a) * half_inner * lump, min(iy, base_y + 20)))
        teeth = []
        for k in range(5):
            u = 0.2 + 0.15 * k + rr.uniform(-0.03, 0.03)
            a = math.pi * (1 - u)
            tx = math.cos(a) * half_inner
            ty = top_y + math.sin(a) * (base_y - top_y) * 0.72 * (half_outer - half_inner) / half_outer * 1.9 + (base_y - top_y) * 0.14
            ln = rr.uniform(14, 46)
            teeth.append([(tx - rr.uniform(6, 12), ty + 4), (tx + rr.uniform(-4, 4), ty + ln), (tx + rr.uniform(6, 12), ty + 4)])
        for dx in copies(cx, half_outer + 30):
            x = cx + dx
            poly = [(x + px, py) for px, py in pts_o] + [(x + half_outer * 0.86, base_y + 30), (x + half_inner * 0.9, base_y + 30)] + \
                   [(x + px, py) for px, py in pts_i] + [(x - half_inner * 0.9, base_y + 30), (x - half_outer * 0.86, base_y + 30)]
            fill_poly(arch, poly, col, 1.0, False)
            for tp in teeth:
                fill_poly(arch, [(x + px, py) for px, py in tp], col, 1.0, False)

    rock_arch(160, 176, 112, 300, 720, 0.5, 602)
    rock_arch(700, 196, 126, 330, 720, 0.5, 603)
    rock_arch(1122, 146, 90, 372, 720, 0.5, 604)
    am = arch.a
    dst.rgb[:] = arch.rgb
    dst.a[:] = am
    # rim lights (teal reflective + faint amber)
    dst.blend("#2a6068", edge_rim(am, -3, 0, True), 0.55, "normal")
    dst.blend("#1c4a52", edge_rim(am, 0, 2, True), 0.55, "normal")
    dst.blend("#122f38", edge_rim(am, 4, 0, True), 0.4, "normal")

    # ---- ground floor band -----------------------------------------------------
    fg = Layer(W, H)
    gr = 668 + (fbm1d(W, 100, 611, 4) - 0.5) * 26
    fg.blend("#040b10", ridge_mask(dst, gr), 1.0)
    # scattered boulders
    for _ in range(16):
        bx_ = rng.uniform(0, W); bw = rng.uniform(18, 50); bh = rng.uniform(10, 26)
        by_ = 668 + rng.uniform(-8, 12)
        for dx in copies(bx_, bw):
            fill_poly(fg, [(bx_ - bw / 2 + dx, by_ + 10), (bx_ - bw * 0.32 + dx, by_ - bh), (bx_ + bw * 0.18 + dx, by_ - bh * 0.9),
                           (bx_ + bw / 2 + dx, by_ + 10)], "#040b10", 1.0, False)

    # ---- mine support timbers --------------------------------------------------
    def mine_frame(cx, w, top_y, post_w, col="#1e1510", hi="#4a3322", hi2="#2e2018"):
        offs = copies(cx, w)
        for dx in offs:
            for sx in (-1, 1):
                px = cx + dx + sx * w / 2
                fill_poly(fg, [(px - post_w / 2, 700), (px - post_w / 2 + sx * 2, top_y), (px + post_w / 2 + sx * 2, top_y),
                               (px + post_w / 2, 700)], col, 1.0, False)
                fill_rect(fg, px - post_w / 2 + (2 if sx < 0 else post_w / 2 - 5), top_y + 6, px - post_w / 2 + (7 if sx < 0 else post_w / 2 - 0), 700, hi2, 0.8, False)
            # lintel
            fill_rect(fg, cx + dx - w / 2 - 14, top_y - 18, cx + dx + w / 2 + 14, top_y + 2, col, 1.0, False)
            fill_rect(fg, cx + dx - w / 2 - 12, top_y - 16, cx + dx + w / 2 + 12, top_y - 12, hi2, 0.9, False)
            # diagonal braces
            fill_poly(fg, [(cx + dx - w / 2 + 2, top_y + 46), (cx + dx - w / 2 + 12, top_y + 40), (cx + dx - w / 2 + 44, top_y + 2),
                           (cx + dx - w / 2 + 34, top_y + 2)], col, 1.0, False)
            fill_poly(fg, [(cx + dx + w / 2 - 2, top_y + 46), (cx + dx + w / 2 - 12, top_y + 40), (cx + dx + w / 2 - 44, top_y + 2),
                           (cx + dx + w / 2 - 34, top_y + 2)], col, 1.0, False)
            # nail glints
            for nx_ in (cx - w / 2 - 8, cx, cx + w / 2 + 8):
                fill_rect(fg, nx_ + dx - 2, top_y - 10, nx_ + dx + 2, top_y - 6, "#8a6a44", 0.8, False)

    mine_frame(470, 150, 470, 20)
    mine_frame(1040, 130, 500, 18)
    mine_frame(840, 90, 436, 14) if False else None
    mine_frame(820, 110, 530, 16)

    # chains hanging from the rock arches / timbers
    def chain(x, y0, length, col="#0a1014", hi="#2f4a50"):
        pts = []
        n = max(4, int(length // 9))
        for k in range(n + 1):
            pts.append((x + (4 if k % 2 else -4), y0 + k * length / n))
        draw_lines(fg, [pts], col, 3, 1.0, False)
        draw_lines(fg, [pts], hi, 1, 0.5, False, "normal")
        # hook
        draw_lines(fg, [[(pts[-1][0], pts[-1][1]), (pts[-1][0] - 6, pts[-1][1] + 10), (pts[-1][0] - 2, pts[-1][1] + 20),
                         (pts[-1][0] + 8, pts[-1][1] + 16)]], col, 3, 1.0, False)

    chain(300, 404, 96)
    chain(610, 392, 110)
    chain(890, 444, 74)
    chain(1224, 418, 92)
    chain(790, 512, 62)

    # ---- crystals: cyan and amber clusters ------------------------------------
    def cluster(cx, base_y, col_body, col_light, col_dark, glow_col, seed, n=5, hmax=86, wrap=True):
        rr = np.random.default_rng(seed)
        shards = []
        for k in range(n):
            ang = rr.uniform(-0.55, 0.55)
            h = rr.uniform(hmax * 0.4, hmax)
            w = rr.uniform(10, 18)
            x0 = (k - (n - 1) / 2) * rr.uniform(7, 13)
            y0 = rr.uniform(-4, 6)
            ca, sa = math.cos(ang), math.sin(ang)
            def T(px, py, x0=x0, y0=y0, ca=ca, sa=sa):
                return (x0 + px * ca - py * sa, y0 + px * sa + py * ca)
            base_l = T(-w / 2, 0); base_r = T(w / 2, 0); tip = T(w * 0.08, -h)
            shards.append(([base_l, T(-w * 0.62, -h * 0.55), tip, T(w * 0.5, -h * 0.62), base_r],
                           [base_l, T(-w * 0.62, -h * 0.55), tip, T(0, -h * 0.4)],
                           [T(0, -h * 0.4), tip, T(w * 0.5, -h * 0.62), T(w * 0.12, -h * 0.42)]))
        for dx in (copies(cx, 112) if wrap else [0]):
            for (body, dark, light) in shards:
                base_pt = (cx + dx, base_y)
                fill_poly(fg, [(base_pt[0] + px, base_pt[1] + py) for px, py in body], col_body, 1.0, False)
                fill_poly(fg, [(base_pt[0] + px, base_pt[1] + py) for px, py in dark], col_dark, 0.85, False)
                fill_poly(fg, [(base_pt[0] + px, base_pt[1] + py) for px, py in light], col_light, 0.85, False)
        glow(dst, cx, base_y - hmax * 0.45, hmax * 1.15, glow_col, 0.42, steps=7, power=2.2, wrap_x=True)

    cluster(292, 668, "#1a6e84", "#6fe6ee", "#0d3a4c", (40, 170, 200), 621, n=5, hmax=92)
    cluster(652, 672, "#1a6e84", "#6fe6ee", "#0d3a4c", (40, 170, 200), 622, n=4, hmax=64)
    cluster(934, 676, "#8a4a1c", "#ffd27a", "#5a2c10", (240, 140, 50), 623, n=5, hmax=78)
    cluster(72, 680, "#8a4a1c", "#ffd27a", "#5a2c10", (240, 140, 50), 624, n=4, hmax=58)
    cluster(1206, 678, "#1a6e84", "#6fe6ee", "#0d3a4c", (40, 170, 200), 625, n=5, hmax=74)
    cluster(400, 676, "#8a4a1c", "#ffd27a", "#5a2c10", (240, 140, 50), 626, n=3, hmax=44)

    # composite fg over arch layer
    fa = fg.a
    dst.rgb = dst.rgb * (1 - fa[..., None]) + fg.rgb * fa[..., None]
    dst.a = dst.a + (1 - dst.a) * fa
    # rim highlights on fg (rock floor rim, timber highlights)
    dst.blend("#2a5c64", edge_rim(fg.a, 0, 2, False), 0.30, "normal")

    # amber & teal glow pools on the ground near clusters
    glow(dst, 292, 662, 96, (40, 180, 200), 0.30, steps=6, power=2.2, wrap_x=True, yscale=0.45)
    glow(dst, 934, 668, 86, (240, 140, 50), 0.32, steps=6, power=2.2, wrap_x=True, yscale=0.45)
    glow(dst, 1206, 670, 80, (40, 180, 200), 0.28, steps=6, power=2.2, wrap_x=True, yscale=0.45)
    glow(dst, 72, 672, 70, (240, 140, 50), 0.28, steps=6, power=2.2, wrap_x=True, yscale=0.45)

    # floating dust / droplets in front
    add_fireflies(dst, 46, 631, 300, 680, ["#6fe0e0", "#ffc070", "#8ad8d8"], radius=9, alpha=0.7, wrap_x=True)
    # darken bottom
    dst.rgb *= (1 - smoothstep(0.9, 1.0, ys / H) * 0.3)[..., None]

    im = finish(dst, os.path.join(OUT, "bg_r2_near.png"))
    print("  bg_r2_near.png  %.1fs" % (time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  R3 - CURSED FOREST
# ----------------------------------------------------------------------------

def tree_silhouette(layer, x, base_y, height, color, seed, wrap=True, canopy_r=46, trunk_w=14,
                    canopy_base=None, rim=None):
    rng = np.random.default_rng(seed)
    cy = base_y - height * (canopy_base if canopy_base is not None else 0.62)
    # geometry is generated ONCE in coordinates relative to the trunk base x
    midx = rng.uniform(-6, 6)
    polys = []
    # trunk: slightly crooked
    polys.append([(-trunk_w * 0.62, base_y + 10), (-trunk_w * 0.3, (base_y + cy) / 2), (midx - trunk_w * 0.22, cy),
                  (midx + trunk_w * 0.22, cy), (trunk_w * 0.3, (base_y + cy) / 2), (trunk_w * 0.62, base_y + 10)])
    # branches into canopy
    for k in range(3):
        ang = -math.pi / 2 + (k - 1) * 0.6 + rng.uniform(-0.2, 0.2)
        polys.append([(midx - 3, cy + 16), (midx + math.cos(ang) * height * 0.22, cy + math.sin(ang) * height * 0.2), (midx + 3, cy + 14)])
    # canopy blobs
    blobs = []
    for k in range(7):
        ang = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.15, 1.0) * canopy_r
        blobs.append((midx + math.cos(ang) * rr, cy + math.sin(ang) * rr * 0.62 - rng.uniform(0, canopy_r * 0.3),
                      rng.uniform(0.38, 0.62) * canopy_r, rng.uniform(0.24, 0.38) * canopy_r))
    # drooping willow-like strands
    for k in range(5):
        sx = midx + rng.uniform(-canopy_r * 0.85, canopy_r * 0.85)
        sy = cy + rng.uniform(-canopy_r * 0.1, canopy_r * 0.4)
        ln = rng.uniform(canopy_r * 0.5, canopy_r * 1.2)
        p1 = (sx + rng.uniform(-6, 6), sy + ln * 0.4)
        p2 = (sx + rng.uniform(-10, 10), sy + ln)
        polys.append([(sx - 3, sy), (p1[0] - 2.5, p1[1]), (p2[0], p2[1]), (p1[0] + 2.5, p1[1]), (sx + 3, sy)])
    for dx in (copies(x, canopy_r * 2.4 + 44) if wrap else [0]):
        xx = x + dx
        for poly in polys:
            fill_poly(layer, [(xx + px, py) for px, py in poly], color, 1.0, False)
        for (bx_, by_, rx_, ry_) in blobs:
            fill_ellipse(layer, xx + bx_, by_, rx_, ry_, color, 1.0, False)


def r3_far():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    w2, h2 = W // 2, H // 2
    stops = [(0, "#03060e"), (80, "#07101a"), (160, "#0c1c20"), (240, "#12281f"), (310, "#1c3224"),
             (370, "#2c3c2c"), (420, "#4a3a4a"), (460, "#6e4276"), (492, "#9a58a0"), (520, "#6a3c78"),
             (560, "#3a2648"), (620, "#1a1628"), (720, "#080912")]
    ramp = ["#03060e", "#07101a", "#0c1c20", "#12281f", "#1c3224", "#2c3c2c", "#4a3a4a",
            "#6e4276", "#9a58a0", "#c07ac0"]
    dst.rgb[:] = dither_sky(W, H, stops, ramp, n=22, strength=0.95, noise_amp=0.10, seed=701)
    ys = np.arange(H, dtype=np.float32)[:, None]

    # pale violet glow (blighted moon) + cold green haze
    gx, gy = 640, 348
    glow(dst, gx, gy, 300, (70, 34, 96), 0.55, steps=11, power=2.1, wrap_x=True)
    glow(dst, gx, gy, 170, (130, 70, 160), 0.48, steps=9, power=2.0, wrap_x=True)
    glow(dst, gx, gy, 86, (196, 130, 210), 0.45, steps=7, power=2.0, wrap_x=True)
    disc = mask_ellipse(W, H, gx, gy, 52, 52)
    dst.blend("#d2a6dc", disc, 0.85)
    dst.blend("#f2d8f8", mask_ellipse(W, H, gx - 8, gy - 8, 30, 30) * disc, 0.35, "add")
    # veil of cloud across the glow
    cloud_band(dst, 702, 336, 14, "#2a2238", 0.75, stretch=240, detail=22, threshold=0.44, y_wobble=12, wrap_x=True)
    cloud_band(dst, 703, 250, 26, "#151a28", 0.85, stretch=300, detail=34, threshold=0.45, y_wobble=22, wrap_x=True)
    cloud_band(dst, 704, 380, 16, "#3e2c56", 0.60, stretch=260, detail=22, edge_color="#c07ac0",
               rim_alpha=0.45, threshold=0.46, y_wobble=14, wrap_x=True, lit_bottom=True)
    cloud_band(dst, 705, 140, 30, "#0c1420", 0.90, stretch=340, detail=44, threshold=0.45, y_wobble=24, wrap_x=True)

    # ---- far tree layer (hazy teal-violet) ------------------------------------
    far = Layer(W, H)
    rngT = np.random.default_rng(711)
    for i in range(18):
        x = i * 74 + rngT.uniform(-18, 18)
        hgt = rngT.uniform(180, 290)
        tree_silhouette(far, x, 610, hgt, "#263840", 712 + i, wrap=True, canopy_r=rngT.uniform(40, 58),
                        trunk_w=rngT.uniform(12, 18), canopy_base=rngT.uniform(0.56, 0.70))
    fm = far.a
    dst.rgb[:] = dst.rgb * (1 - fm[..., None]) + far.rgb * fm[..., None]
    dst.blend("#8a7ab0", edge_rim(fm, -2, 0, True), 0.25, "normal")
    # mist over far trees
    fn = value_noise(w2, h2, 170, 18, 721, 3, wrap_x=True)
    fn = np.repeat(np.repeat(fn, 2, 0), 2, 1)
    mist1 = np.clip(np.exp(-((ys - 430) / 30.0) ** 2) * (0.45 + fn * 0.9), 0, 1)
    dst.blend("#5a6a74", mist1, 0.50)
    # ---- mid tree layer --------------------------------------------------------
    mid = Layer(W, H)
    for i in range(15):
        x = i * 88 + rngT.uniform(-22, 22) + 24
        hgt = rngT.uniform(210, 320)
        tree_silhouette(mid, x, 620, hgt, "#152a2c", 731 + i, wrap=True, canopy_r=rngT.uniform(46, 64),
                        trunk_w=rngT.uniform(14, 20), canopy_base=rngT.uniform(0.56, 0.68))
    mm = mid.a
    dst.rgb[:] = dst.rgb * (1 - mm[..., None]) + mid.rgb * mm[..., None]
    dst.blend("#5a8a80", edge_rim(mm, -2, 0, True), 0.30, "normal")
    dst.blend("#3a4a7a", edge_rim(mm, 2, 0, True), 0.22, "normal")
    mist2 = np.clip(np.exp(-((ys - 486) / 26.0) ** 2) * (0.4 + fn * 0.9), 0, 1)
    dst.blend("#6a5a8c", mist2, 0.46)
    # ---- near-far tree layer (dark teal) --------------------------------------
    nf = Layer(W, H)
    for i in range(12):
        x = i * 110 + rngT.uniform(-26, 26) + 50
        hgt = rngT.uniform(240, 350)
        tree_silhouette(nf, x, 650, hgt, "#0a1a1c", 751 + i, wrap=True, canopy_r=rngT.uniform(50, 72),
                        trunk_w=rngT.uniform(16, 24), canopy_base=rngT.uniform(0.55, 0.66))
    nm = nf.a
    dst.rgb[:] = dst.rgb * (1 - nm[..., None]) + nf.rgb * nm[..., None]
    dst.blend("#3f7a6a", edge_rim(nm, -2, 0, True), 0.38, "normal")
    dst.blend("#6a4a9a", edge_rim(nm, 2, 0, True), 0.30, "normal")
    dst.blend("#2a6a5e", edge_rim(nm, 0, 2, True), 0.25, "normal")

    # ground mass + fog
    g = 590 + (fbm1d(W, 190, 761, 4) - 0.5) * 40
    dst.blend("#061212", ridge_mask(dst, g), 1.0)
    rim_light_fast(dst, g, "#1e4a3a", 0.45, 2, "normal")
    g2 = 660 + (fbm1d(W, 230, 762, 4) - 0.5) * 30
    dst.blend("#040c0e", ridge_mask(dst, g2), 1.0)
    mist3 = np.clip(np.exp(-((ys - 610) / 30.0) ** 2) * (0.4 + fn * 0.8), 0, 1)
    dst.blend("#1c3a3c", mist3, 0.5)

    # fireflies in the far scene
    add_fireflies(dst, 80, 771, 290, 600, ["#d8e86a", "#a8e07a", "#f0f090", "#7ad8b0"], radius=9, alpha=0.75, wrap_x=True)

    im = finish(dst, os.path.join(OUT, "bg_r3_far.png"), rgba=True)
    print("  bg_r3_far.png  %.1fs" % (time.time() - t0))
    return im


def r3_near():
    t0 = time.time()
    dst = Layer(W, H)
    ys = np.arange(H, dtype=np.float32)[:, None]
    rng = np.random.default_rng(801)
    fg = Layer(W, H)

    # ---- huge gnarled trunks ---------------------------------------------------
    def gnarled_trunk(cx, top_y, base_w, seed, col="#050d0d", wrap=True):
        rr = np.random.default_rng(seed)
        n = 14
        left, right = [], []
        for i in range(n + 1):
            u = i / n
            yy = 700 - (700 - top_y) * u
            ww = base_w * (1 - 0.45 * u) * (1 + 0.16 * math.sin(u * 9 + seed) + 0.08 * math.sin(u * 21 + seed * 2))
            cxu = math.sin(u * 5.5 + seed) * base_w * 0.28
            left.append((cxu - ww / 2, yy)); right.append((cxu + ww / 2, yy))
        polys = [left + right[::-1]]
        # flaring roots
        for k in range(5):
            u = k / 4.0
            rx_ = (u - 0.5) * base_w * 2.6
            rw = rr.uniform(12, 22); ry_ = 690 + rr.uniform(-6, 8)
            polys.append([((u - 0.5) * base_w * 0.8 - rw * 0.35, 660), (rx_ - rw, ry_ + 16), (rx_ + rw, ry_ + 16),
                          ((u - 0.5) * base_w * 0.8 + rw * 0.35, 652)])
        # big boughs at the top
        top_x = math.sin(5.5 + seed) * base_w * 0.28
        boughs = [
            [(top_x - base_w * 0.3, top_y + 24), (top_x - base_w * 1.1, top_y - 30), (top_x - base_w * 1.9, top_y - 4), (top_x - base_w * 2.4, top_y - 38)],
            [(top_x + base_w * 0.3, top_y + 24), (top_x + base_w * 1.05, top_y - 34), (top_x + base_w * 1.7, top_y - 12), (top_x + base_w * 2.2, top_y - 44)],
            [(top_x, top_y + 10), (top_x + base_w * 0.1, top_y - 54), (top_x - base_w * 0.4, top_y - 86), (top_x - base_w * 0.2, top_y - 104)],
            [(top_x + base_w * 0.2, top_y - 16), (top_x + base_w * 0.8, top_y - 76), (top_x + base_w * 0.6, top_y - 106)],
        ]
        for pts in boughs:
            for i in range(len(pts) - 1):
                w0 = base_w * 0.34 * (1 - i / len(pts))
                w1 = base_w * 0.34 * (1 - (i + 1) / len(pts))
                (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                nx_, ny_ = (y1 - y0), -(x1 - x0)
                ln = math.hypot(nx_, ny_) + 1e-6
                nx_, ny_ = nx_ / ln, ny_ / ln
                polys.append([(x0 + nx_ * w0, y0 + ny_ * w0), (x1 + nx_ * w1, y1 + ny_ * w1),
                              (x1 - nx_ * w1, y1 - ny_ * w1), (x0 - nx_ * w0, y0 - ny_ * w0)])
        # hanging roots / vines from the boughs
        segs = []
        for k in range(13):
            vx = top_x + rr.uniform(-base_w * 1.9, base_w * 1.9)
            vy0 = top_y + rr.uniform(-30, 40)
            ln = rr.uniform(50, 150)
            pts = [(vx, vy0)]
            for j in range(1, 7):
                pts.append((vx + math.sin(j * 1.1 + k) * 7 + rr.uniform(-3, 3), vy0 + ln * j / 6))
            segs.append((pts, int(rr.choice([2, 2, 3]))))
            if rr.random() < 0.7:
                lp = pts[int(rr.integers(2, 5))]
                lx = rr.uniform(6, 12); ly = rr.uniform(4, 10)
                polys.append([(lp[0], lp[1]), (lp[0] + lx, lp[1] + ly), (lp[0] + 2, lp[1] + 8)])
        for dx in (copies(cx, base_w * 2.7 + 24) if wrap else [0]):
            x = cx + dx
            for poly in polys:
                fill_poly(fg, [(x + px, py) for px, py in poly], col, 1.0, False)
            for pts, wd in segs:
                draw_lines(fg, [[(x + px, py) for px, py in pts]], col, wd, 1.0, False)

    gnarled_trunk(128, 286, 96, 11)
    gnarled_trunk(520, 300, 84, 12)
    gnarled_trunk(884, 268, 104, 13)
    gnarled_trunk(1190, 306, 80, 14)

    # ---- ground / roots band ---------------------------------------------------
    gr = 664 + (fbm1d(W, 90, 811, 4) - 0.5) * 30
    fg.blend("#040b0c", ridge_mask(dst, gr), 1.0)
    # bramble / thorns along the ground (shape computed once, then wrapped copies)
    for _ in range(22):
        bx_ = rng.uniform(0, W); by_ = rng.uniform(644, 676); bw_ = rng.uniform(36, 78); bh_ = rng.uniform(22, 46)
        b_ys = [by_ - math.sin((k / 6) * math.pi) * bh_ + rng.uniform(-4, 4) for k in range(1, 7)]
        thorns = []
        for k in range(4):
            u = (k + 0.5) / 4.0
            thorns.append(((u - 0.5) * bw_, -math.sin(u * math.pi) * bh_ * 0.82, rng.uniform(-3, 3), rng.uniform(10, 18)))
        for dx in copies(bx_, bw_ + 16):
            x = bx_ + dx
            pts = [(x - bw_ / 2, by_ + 6)]
            for k in range(1, 7):
                pts.append((x - bw_ / 2 + bw_ * k / 6, b_ys[k - 1]))
            pts.append((x + bw_ / 2, by_ + 6))
            fill_poly(fg, pts + [(x + bw_ / 2, by_ + 14), (x - bw_ / 2, by_ + 14)], "#050c0d", 1.0, False)
            for (tx, ty, jx, jy) in thorns:
                fill_poly(fg, [(x + tx - 5, by_ + ty + 4), (x + tx + jx, by_ + ty - jy), (x + tx + 5, by_ + ty + 4)], "#050c0d", 1.0, False)

    # ---- luminous mushrooms ----------------------------------------------------
    def mushroom(cx, base_y, h, cap_w, col_cap, col_hi, col_stem, glow_col, seed):
        rr = np.random.default_rng(seed)
        stem_w = max(4, cap_w * 0.22)
        fill_poly(fg, [(cx - stem_w / 2, base_y), (cx - stem_w * 0.34, base_y - h), (cx + stem_w * 0.34, base_y - h),
                       (cx + stem_w / 2, base_y)], col_stem, 1.0, False)
        cy_ = base_y - h
        pts = []
        for i in range(13):
            a = math.pi * (1 - i / 12.0)
            pts.append((cx + math.cos(a) * cap_w / 2, cy_ + math.sin(a) * cap_w * 0.38 - 2))
        pts += [(cx + cap_w * 0.34, cy_ + 3), (cx, cy_ + 5), (cx - cap_w * 0.34, cy_ + 3)]
        fill_poly(fg, pts, col_cap, 1.0, False)
        # cap highlight
        hi_pts = [(cx - cap_w * 0.28, cy_ - cap_w * 0.12), (cx - cap_w * 0.05, cy_ - cap_w * 0.34),
                  (cx + cap_w * 0.16, cy_ - cap_w * 0.26), (cx - cap_w * 0.02, cy_ - cap_w * 0.06)]
        fill_poly(fg, hi_pts, col_hi, 0.85, False)
        # spots
        for k in range(3):
            sx = cx + rr.uniform(-cap_w * 0.3, cap_w * 0.3)
            sy = cy_ - rr.uniform(0, cap_w * 0.2)
            fill_ellipse(fg, sx, sy, rr.uniform(1.5, 3.5), rr.uniform(1.0, 2.2), "#e8fff4", 0.8, False)
        # gills dark line
        fill_rect(fg, cx - cap_w * 0.3, cy_ + 2, cx + cap_w * 0.3, cy_ + 4, "#0a2422", 0.7, False)
        return (cx, cy_, cap_w)

    caps = []
    for (cx, by, h_, cw, seed) in ((250, 668, 54, 56, 1), (296, 672, 34, 36, 2), (214, 674, 26, 30, 3),
                                   (618, 672, 46, 48, 4), (656, 676, 28, 30, 5),
                                   (1000, 670, 58, 60, 6), (1048, 674, 34, 36, 7), (962, 676, 24, 28, 8),
                                   (70, 680, 36, 38, 9), (1168, 682, 40, 42, 10),
                                   (430, 652, 20, 24, 11), (500, 648, 16, 20, 12)):
        caps.append(mushroom(cx, by, h_, cw, "#1f8a7a", "#6fe6c8", "#a8c8b8", (60, 200, 170), 820 + seed))
    # mushrooms growing on trunks
    for (cx, cy_, cw, seed) in ((104, 470, 34, 21), (148, 520, 24, 22), (512, 430, 30, 23), (894, 452, 36, 24)):
        caps.append(mushroom(cx, cy_ + 2, 14, cw, "#2a7a9a", "#7ad8ee", "#9ab8c8", (70, 180, 230), 840 + seed))

    # composite fg
    fa = fg.a
    dst.rgb = fg.rgb.copy()
    dst.a = fa.copy()
    # composite onto sky? near layer only, so fg is the base
    # rim lights: sickly green top-left, violet right
    dst.blend("#4a8a5c", edge_rim(fa, -2, 0, True), 0.50, "normal")
    dst.blend("#3a7a62", edge_rim(fa, 0, 2, True), 0.55, "normal")
    dst.blend("#7a4aa0", edge_rim(fa, 2, 0, True), 0.40, "normal")
    # inner bark / mushy highlights (subtle stripes on trunks)
    stripes = value_noise(W, H, 10, 30, 851, 2, wrap_x=True)
    bark = (fa > 0.5) & (stripes > 0.66) & (ys > 330)
    dst.blend("#163c34", bark.astype(np.float32), 0.35, "normal")

    # glowing mushroom halos (stepped) + ground pools
    for (cx, cy_, cw) in caps:
        rad = max(34, cw * 1.5)
        glow(dst, cx, cy_ - 8, rad, (40, 170, 160), 0.42, steps=6, power=2.2, wrap_x=True)
        glow(dst, cx, cy_ - 8, rad * 0.5, (110, 230, 200), 0.38, steps=5, power=2.0, wrap_x=True)
    for (cx, by) in ((250, 670), (618, 674), (1000, 672), (70, 682), (1168, 684)):
        glow(dst, cx, by, 92, (40, 170, 160), 0.28, steps=6, power=2.2, wrap_x=True, yscale=0.42)

    # fireflies / wisps in front
    add_fireflies(dst, 60, 861, 300, 690, ["#d8e86a", "#a8e07a", "#8af0c8", "#f0f090"], radius=11, alpha=0.85, wrap_x=True)
    # darken bottom
    dst.rgb *= (1 - smoothstep(0.9, 1.0, ys / H) * 0.3)[..., None]

    im = finish(dst, os.path.join(OUT, "bg_r3_near.png"))
    print("  bg_r3_near.png  %.1fs" % (time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  R4 - SUNKEN CATHEDRAL
# ----------------------------------------------------------------------------

def r4_far():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    w2, h2 = W // 2, H // 2
    stops = [(0, "#02051a"), (70, "#06102e"), (150, "#0b1c48"), (230, "#11285e"), (310, "#183874"),
             (390, "#204a84"), (450, "#2b5e94"), (496, "#3a74a2"), (510, "#1c406e"), (560, "#0e2850"),
             (620, "#081a3a"), (720, "#040c20")]
    ramp = ["#02051a", "#06102e", "#0b1c48", "#11285e", "#183874", "#204a84", "#2b5e94",
            "#3f7eaa", "#62a4c2", "#9ad4dc"]
    dst.rgb[:] = dither_sky(W, H, stops, ramp, n=22, strength=0.95, noise_amp=0.10, seed=901)
    ys = np.arange(H, dtype=np.float32)[:, None]
    xs = np.arange(W, dtype=np.float32)[None, :]
    rng = np.random.default_rng(902)

    # light filtering from above: big soft pool near top-centre
    glow(dst, 640, 40, 560, (40, 100, 180), 0.45, steps=11, power=2.0, wrap_x=True, yscale=0.62)
    glow(dst, 640, 200, 360, (50, 130, 210), 0.32, steps=9, power=2.0, wrap_x=True, yscale=0.8)

    # drifting dust in the water-light
    add_fireflies(dst, 70, 903, 40, 470, ["#9fd8f0", "#6fb0e0", "#cfeeff"], radius=8, alpha=0.5, wrap_x=True)

    # ---- distant nave arcade, receding into the flood -------------------------
    arc = Layer(W, H)
    water = 504
    bay = 128
    for k in range(-1, 11):
        px = k * bay + 64
        # pillars
        for dx in copies(px, 40):
            fill_rect(arc, px + dx - 16, 300, px + dx + 16, water + 20, "#0e2252", 1.0, False)
            fill_rect(arc, px + dx - 22, 296, px + dx + 22, 310, "#16306a", 1.0, False)
            fill_rect(arc, px + dx - 22, 480, px + dx + 22, 500, "#0a1a44", 1.0, False)
        # pointed arch between this pillar and the next
        nx_ = px + bay
        cx = px + bay / 2
        apex = 260
        base_a = 312
        for dx in copies(cx, bay):
            pts_o, pts_i = [], []
            for i in range(13):
                u = i / 12.0
                ang = math.pi * u
                pts_o.append((cx + dx + math.cos(ang) * bay / 2, base_a - math.sin(ang) * 52 + abs(math.cos(ang)) * -14))
                pts_i.append((cx + dx + math.cos(ang) * (bay / 2 - 20), base_a - math.sin(ang) * 44 + abs(math.cos(ang)) * -12 + 10))
            fill_poly(arc, pts_o + pts_i[::-1], "#10265a", 1.0, False)
            # spandrel wall above the arch, broken with gaps
            if k % 3 != 1:
                fill_poly(arc, [(px + dx + 16, base_a - 24), (cx + dx, apex - 16), (nx_ + dx - 16, base_a - 24),
                                (nx_ + dx - 16, apex - 90), (cx + dx, apex - 110), (px + dx + 16, apex - 90)], "#0c1c48", 1.0, False)
        # a broken stub where the arcade has collapsed
        for dx in copies(px, 60):
            if k % 3 == 1:
                fill_poly(arc, [(px + dx - 16, 330), (px + dx - 6, 322), (px + dx + 2, 344), (px + dx + 14, 328),
                                (px + dx + 20, 360), (px + dx + 16, water)], "#0e2252", 1.0, False)
                # hanging broken arch fragment
                fill_poly(arc, [(px + dx + 18, 330), (px + dx + 40, 352), (px + dx + 52, 396), (px + dx + 38, 380), (px + dx + 16, 352)], "#0e2252", 1.0, False)
    am = arc.a
    dst.rgb[:] = dst.rgb * (1 - am[..., None]) + arc.rgb * am[..., None]
    dst.blend("#3a6cae", edge_rim(am, 2, 0, True), 0.50, "normal")
    dst.blend("#4a84c0", edge_rim(am, 0, 2, True), 0.40, "normal")
    dst.blend("#1f4a8a", edge_rim(am, -2, 0, True), 0.35, "normal")

    # ---- the great gothic wall & broken rose window ---------------------------
    wall = Layer(W, H)
    # central cathedral wall (tiled copies at +-W not needed: x range 440..840)
    fill_poly(wall, [(470, water + 30), (470, 150), (640, 40), (810, 150), (810, water + 30)], "#0d1e4a", 1.0, False)
    fill_poly(wall, [(500, water + 30), (500, 178), (640, 82), (780, 178), (780, water + 30)], "#12285c", 1.0, False)
    # side gables
    for (gx, sgn) in ((360, -1), (920, 1)):
        fill_poly(wall, [(gx - 70, water + 30), (gx - 70, 300), (gx, 226), (gx + 70, 300), (gx + 70, water + 30)], "#0c1c48", 1.0, False)
        fill_poly(wall, [(gx - 46, water + 30), (gx - 46, 318), (gx, 262), (gx + 46, 318), (gx + 46, water + 30)], "#10245a", 1.0, False)
    # buttress pinnacles
    for (bx_, top_) in ((470, 150), (810, 150), (360, 262), (920, 262), (290, 300), (990, 300)):
        fill_poly(wall, [(bx_ - 12, water + 30), (bx_ - 12, top_ + 40), (bx_, top_), (bx_ + 12, top_ + 40), (bx_ + 12, water + 30)], "#10245a", 1.0, False)
        fill_poly(wall, [(bx_ - 9, top_ + 36), (bx_, top_ + 2), (bx_ - 2, top_ + 16), (bx_ - 12, top_ + 40)], "#2d5694", 0.6, False)
    wm = wall.a
    dst.rgb[:] = dst.rgb * (1 - wm[..., None]) + wall.rgb * wm[..., None]
    dst.blend("#4a7cb8", edge_rim(wm, 2, 0, False), 0.55, "normal")
    dst.blend("#5c92c8", edge_rim(wm, 0, 2, False), 0.45, "normal")
    dst.blend("#1e4480", edge_rim(wm, -2, 0, False), 0.35, "normal")

    # ---- side lancet windows (stained glass, broken) --------------------------
    for (wx, top, ww, wh, seed, pal) in (
            (360, 336, 48, 150, 911, ["#2a5ab0", "#3fa8d0", "#7a3a9a", "#c04a8a", "#c89a3a"]),
            (920, 336, 48, 150, 912, ["#2a5ab0", "#7a3a9a", "#c04a8a", "#c89a3a", "#3fa8d0"]),
            (566, 250, 34, 150, 913, ["#2a5ab0", "#3fa8d0", "#7a3a9a", "#c89a3a"]),
            (714, 250, 34, 150, 914, ["#2a5ab0", "#3fa8d0", "#c04a8a", "#c89a3a"])):
        stained_glass(dst, wx, top, ww, wh, seed, pal, pointed=True, broken=0.36, glow_strength=0.28,
                      wrap_x=True, panes_x=2, panes_y=6)

    # ---- the huge broken rose window ------------------------------------------
    rx, ry, rr = 640, 242, 116
    for (r, col) in ((rr + 22, "#1c3a78"), (rr + 15, "#31589a"), (rr + 7, "#183266"), (rr, "#0b193c")):
        ring = mask_ellipse(W, H, rx, ry, r, r) - mask_ellipse(W, H, rx, ry, r - 6, r - 6)
        dst.blend(col, ring, 1.0)
    # outer ring stones highlighted
    ring_hi = mask_ellipse(W, H, rx, ry, rr + 22, rr + 22) - mask_ellipse(W, H, rx, ry, rr + 15, rr + 15)
    dst.blend("#5a8ec8", ring_hi * (xs > rx - 20) * (ys < ry + 60), 0.50, "normal")
    rose_pal = ["#2a6ac0", "#3fb4d8", "#63d6e8", "#b83a90", "#e05aa8", "#f08ac0", "#c8942a", "#ffc04a", "#ffd87a", "#4a4ac0"]
    d_im = Image.new("RGB", (W, H), hexc("#0b1226"))
    dd = ImageDraw.Draw(d_im)
    dd.ellipse([rx - rr + 4, ry - rr + 4, rx + rr - 4, ry + rr - 4], fill=hexc("#0b1226"))
    nseg = 16
    missing = {1, 2, 6, 11, 12}
    for k in range(nseg):
        a0 = 2 * math.pi * k / nseg + 0.045
        a1 = 2 * math.pi * (k + 1) / nseg - 0.045
        for ring_i, (r_in, r_out) in enumerate(((40, 72), (76, rr - 10))):
            if k in missing and ring_i == 1:
                continue
            if (k in missing) and ring_i == 0 and k not in (2, 6):
                continue
            col = rose_pal[(k * 3 + ring_i * 5 + (k // 4) * 2) % len(rose_pal)]
            steps = 6
            pts = []
            for i in range(steps + 1):
                a = a0 + (a1 - a0) * i / steps
                pts.append((rx + math.cos(a) * r_out, ry + math.sin(a) * r_out))
            for i in range(steps, -1, -1):
                a = a0 + (a1 - a0) * i / steps
                pts.append((rx + math.cos(a) * r_in, ry + math.sin(a) * r_in))
            dd.polygon(pts, fill=hexc(col))
            # bright facet
            hc = tuple(min(255, int(v * 1.22 + 14)) for v in hexc(col))
            hp = [(rx + math.cos(a0 + 0.05) * (r_in + 3), ry + math.sin(a0 + 0.05) * (r_in + 3)),
                  (rx + math.cos(a0 + 0.09) * (r_out - 4), ry + math.sin(a0 + 0.09) * (r_out - 4)),
                  (rx + math.cos(a0 + 0.22) * (r_out - 4), ry + math.sin(a0 + 0.22) * (r_out - 4))]
            dd.polygon(hp, fill=hc)
            # dark facet for depth
            dc = tuple(max(0, int(v * 0.6)) for v in hexc(col))
            dp = [(rx + math.cos(a1 - 0.05) * (r_out - 4), ry + math.sin(a1 - 0.05) * (r_out - 4)),
                  (rx + math.cos(a1 - 0.06) * (r_in + 4), ry + math.sin(a1 - 0.06) * (r_in + 4)),
                  (rx + math.cos(a1 - 0.28) * (r_in + 4), ry + math.sin(a1 - 0.28) * (r_in + 4))]
            dd.polygon(dp, fill=dc)
    # hub
    dd.ellipse([rx - 36, ry - 36, rx + 36, ry + 36], fill=hexc("#0b1226"))
    dd.ellipse([rx - 31, ry - 31, rx + 31, ry + 31], fill=hexc("#b8862e"))
    dd.ellipse([rx - 23, ry - 23, rx + 23, ry + 23], fill=hexc("#ffd05a"))
    dd.ellipse([rx - 12, ry - 12, rx + 12, ry + 12], fill=hexc("#fff2c0"))
    dd.ellipse([rx - 5, ry - 5, rx + 5, ry + 5], fill=hexc("#ffffff"))
    for k in range(nseg):
        a = 2 * math.pi * (k + 0.5) / nseg + math.pi / nseg
        dd.line([(rx + math.cos(a) * 34, ry + math.sin(a) * 34), (rx + math.cos(a) * (rr - 6), ry + math.sin(a) * (rr - 6))],
                fill=hexc("#0b1226"), width=4)
    arr = np.asarray(d_im, np.float32)
    wm = mask_ellipse(W, H, rx, ry, rr, rr)
    dst.rgb[:] = dst.rgb * (1 - wm[..., None]) + arr * wm[..., None]
    # dark broken chunks over the rose
    for (sx, sy, sw, sh, ang) in ((rx + 52, ry - 62, 56, 34, 0.5), (rx - 70, ry + 40, 44, 30, -0.5),
                                   (rx - 78, ry - 22, 24, 44, 0.2), (rx + 34, ry + 76, 40, 22, 0.1),
                                   (rx + 84, ry + 22, 22, 30, 0.3)):
        pts = [(sx + math.cos(ang) * dx - math.sin(ang) * dy, sy + math.sin(ang) * dx + math.cos(ang) * dy)
               for dx, dy in ((-sw / 2, -sh / 2), (sw / 2, -sh / 2), (sw / 2 + 8, 0), (sw / 2, sh / 2), (-sw / 2, sh / 2), (-sw / 2 - 6, 0))]
        fill_poly(dst, pts, "#0a1534", 0.95, False)
    ring_hi2 = edge_rim(wm, 0, 2, False)
    dst.blend("#7ab4e0", ring_hi2, 0.35, "add")

    # glow from the rose (cyan/magenta/gold wash) - concentric steps
    glow(dst, rx, ry, 330, (24, 76, 170), 0.50, steps=13, power=2.2, wrap_x=True)
    glow(dst, rx, ry, 190, (44, 130, 220), 0.45, steps=10, power=2.1, wrap_x=True)
    glow(dst, rx, ry, 118, (110, 190, 250), 0.35, steps=8, power=2.0, wrap_x=True)
    # optional magenta/gold side accents
    glow(dst, rx - 46, ry + 14, 70, (220, 70, 150), 0.22, steps=6, power=2.2, wrap_x=True)
    glow(dst, rx + 44, ry - 22, 70, (250, 170, 60), 0.22, steps=6, power=2.2, wrap_x=True)

    # ---- light shafts from above ----------------------------------------------
    nz = value_noise(w2, h2, 36, 70, 921, 2, wrap_x=True)
    nz = np.repeat(np.repeat(nz, 2, 0), 2, 1)
    nz = 0.7 + 0.6 * nz
    light_shaft(dst, 590, 0, 520, 640, 70, 240, (70, 140, 230), 0.18, steps=9, power=1.5, noise=nz)
    light_shaft(dst, 700, 0, 800, 640, 80, 280, (90, 150, 235), 0.16, steps=9, power=1.5, noise=nz)
    light_shaft(dst, 360, 0, 300, 600, 50, 180, (70, 120, 210), 0.11, steps=8, power=1.6, noise=nz)
    light_shaft(dst, 950, 0, 1000, 600, 46, 170, (70, 120, 210), 0.11, steps=8, power=1.6, noise=nz)

    # ---- water surface ---------------------------------------------------------
    # water base gradient
    wbase = sky_by_y(W, H, [(504, "#1c4070"), (530, "#12305c"), (600, "#0b2048"), (720, "#050f28")])
    wm_ = (ys >= water).astype(np.float32) * np.ones((1, W), np.float32)
    dst.rgb[:] = dst.rgb * (1 - wm_[..., None]) + wbase * wm_[..., None]
    # horizontal ripple highlights (wrapped)
    rngw = np.random.default_rng(931)
    for _ in range(190):
        yy = rngw.uniform(water + 2, H - 4)
        dpt = (yy - water) / (H - water)
        ln = rngw.uniform(14, 70) * (0.5 + dpt)
        xx = rngw.uniform(0, W)
        col = rngw.choice(["#3f86c0", "#2b6aa8", "#5aa8d4", "#1a4a88", "#e07ab0", "#f0b850"], p=[0.28, 0.26, 0.16, 0.16, 0.07, 0.07])
        a = rngw.uniform(0.25, 0.7) * (1 - 0.45 * dpt)
        draw_lines(dst, [[(xx, yy), (xx + ln, yy)]], col, 2 if dpt < 0.4 else 3, a, True, "normal")
    # bright rose reflection under the window (broken vertical streaks)
    for k in range(80):
        yy = water + 6 + (rngw.random() ** 1.3) * (H - water - 10)
        dpt = (yy - water) / (H - water)
        half = rr * (0.75 - 0.35 * dpt)
        xx = rx + rngw.normal(0, half * 0.55)
        ln = rngw.uniform(8, 34)
        col = rngw.choice(["#63d6e8", "#e05aa8", "#ffc04a", "#3fb4d8", "#f08ac0", "#ffd87a"], p=[0.24, 0.2, 0.16, 0.2, 0.1, 0.1])
        draw_lines(dst, [[(xx, yy), (xx + ln, yy)]], col, 2 if rngw.random() < 0.6 else 3, 0.55 * (1 - 0.4 * dpt), True, "add")
    # water line shimmer
    draw_lines(dst, [[(0, water), (W, water)]], "#7ab8e0", 2, 0.35, False, "add")
    # water darkening toward bottom
    dst.blend("#040c22", smoothstep(0.35, 1.0, (ys - water) / (H - water)) * np.ones((1, W), np.float32), 0.55, "normal")

    im = finish(dst, os.path.join(OUT, "bg_r4_far.png"), rgba=True)
    print("  bg_r4_far.png  %.1fs" % (time.time() - t0))
    return im


def r4_near():
    t0 = time.time()
    dst = Layer(W, H)
    ys = np.arange(H, dtype=np.float32)[:, None]
    rng = np.random.default_rng(941)
    water = 644
    fg = Layer(W, H)

    # ---- giant pillars & pointed arches ---------------------------------------
    def pillar(cx, w, top_y, seed, broken_top=False, col="#08122e"):
        rr = np.random.default_rng(seed)
        for dx in copies(cx, w + 60):
            x = cx + dx
            # shaft
            fill_rect(fg, x - w / 2, top_y + 18, x + w / 2, water + 30, col, 1.0, False)
            if broken_top:
                fill_poly(fg, [(x - w / 2, top_y + 20), (x - w * 0.34, top_y - 10), (x - w * 0.12, top_y + 6),
                               (x + w * 0.08, top_y - 22), (x + w * 0.3, top_y + 2), (x + w / 2, top_y + 16),
                               (x + w / 2, top_y + 24), (x - w / 2, top_y + 24)], col, 1.0, False)
            else:
                # capital
                fill_poly(fg, [(x - w / 2 - 12, top_y + 26), (x - w / 2 - 4, top_y + 2), (x + w / 2 + 4, top_y + 2),
                               (x + w / 2 + 12, top_y + 26), (x + w / 2 + 6, top_y + 34), (x - w / 2 - 6, top_y + 34)], col, 1.0, False)
                fill_rect(fg, x - w / 2 - 14, top_y - 8, x + w / 2 + 14, top_y + 4, col, 1.0, False)
            # flutes
            for k in range(-2, 3):
                fx = x + k * w * 0.16
                fill_rect(fg, fx - 2, top_y + 40, fx + 2, water + 10, "#12244e", 0.55, False)
                fill_rect(fg, fx + 2, top_y + 40, fx + 4, water + 10, "#050c20", 0.5, False)
            # stone bands
            for yy_ in (top_y + 110, top_y + 240, top_y + 360):
                if yy_ < water:
                    fill_rect(fg, x - w / 2, yy_, x + w / 2, yy_ + 7, "#12244e", 0.7, False)

    def arch_between(x0, x1, top_y, apex_y, thick=34, col="#08122e", broken=False, seed=0):
        """Pointed gothic arch between two piers."""
        cx = (x0 + x1) / 2
        span = x1 - x0
        h = top_y - apex_y
        R = (h * h + (span / 2) ** 2) / (2 * h)
        for dx in copies(cx, span / 2 + 24):
            n = 16
            pts_o, pts_i = [], []
            # left arc from springing x0 up to apex
            for i in range(n + 1):
                u = i / n
                x = x0 + dx + (cx - x0) * u
                y = top_y - math.sqrt(max(0.0, R * R - (x - dx - (x0 + R)) ** 2))
                pts_o.append((x, y))
                pts_i.append((x, y + thick * (0.55 + 0.45 * (1 - u))))
            # right arc from apex down to springing x1
            for i in range(1, n + 1):
                u = i / n
                x = cx + dx + (x1 - cx) * u
                y = top_y - math.sqrt(max(0.0, R * R - (x - dx - (x1 - R)) ** 2))
                pts_o.append((x, y))
                pts_i.append((x, y + thick * (0.55 + 0.45 * u)))
            fill_poly(fg, pts_o + pts_i[::-1], col, 1.0, False)
            # voussoir joints
            for i in range(2, 2 * n - 1, 2):
                p0, p1 = pts_o[i], pts_i[i]
                draw_lines(fg, [[p0, p1]], "#132a58", 2, 0.75, False)
            # inner rim of the arch (colored by light)
            draw_lines(fg, [pts_i], "#2c5a9a", 1, 0.55, False)

    pillar(86, 64, 330, 1)
    pillar(470, 56, 396, 2, broken_top=True)
    arch_between(150, 414, 356, 200, 36, seed=1)
    pillar(710, 60, 372, 3)
    pillar(1110, 66, 314, 4)
    arch_between(770, 1044, 398, 240, 34, seed=2)
    pillar(1236, 46, 440, 5, broken_top=True)

    # ---- hanging bells ---------------------------------------------------------
    def bell(cx, top_y, size, col="#2a2018", hi="#8a6a3c", mid="#4a3826"):
        # chain
        chain_pts = [(cx + (3 if k % 2 else -3), top_y + k * 9) for k in range(int(size * 1.4 // 9) + 1)]
        draw_lines(fg, [chain_pts], "#0a1226", 3, 1.0, False)
        y0 = top_y + size * 1.4
        # crown loop
        fill_ellipse(fg, cx, y0 + 4, size * 0.16, size * 0.16, col, 1.0, False)
        # bell body
        pts = [(cx - size * 0.3, y0 + 10), (cx - size * 0.42, y0 + size * 0.5), (cx - size * 0.62, y0 + size * 0.92),
               (cx - size * 0.72, y0 + size * 1.0), (cx + size * 0.72, y0 + size * 1.0), (cx + size * 0.62, y0 + size * 0.92),
               (cx + size * 0.42, y0 + size * 0.5), (cx + size * 0.3, y0 + 10)]
        fill_poly(fg, pts, col, 1.0, False)
        # highlights
        fill_poly(fg, [(cx + size * 0.1, y0 + 14), (cx + size * 0.26, y0 + size * 0.5), (cx + size * 0.42, y0 + size * 0.9),
                       (cx + size * 0.16, y0 + size * 0.9), (cx + size * 0.12, y0 + 14)], mid, 0.8, False)
        draw_lines(fg, [[(cx + size * 0.24, y0 + 16), (cx + size * 0.44, y0 + size * 0.52), (cx + size * 0.66, y0 + size * 0.94)]], hi, 2, 0.55, False, "normal")
        # lip band
        fill_rect(fg, cx - size * 0.74, y0 + size * 0.9, cx + size * 0.74, y0 + size * 0.97, mid, 0.8, False)
        # clapper
        fill_ellipse(fg, cx, y0 + size * 1.08, size * 0.12, size * 0.14, col, 1.0, False)

    bell(282, 214, 46)
    bell(900, 256, 52)
    bell(566, 312, 28)
    bell(1190, 372, 34)

    # ---- broken pews in the flood -------------------------------------------------
    def pew(cx, by, w, h, tilt, seed, col="#081430"):
        rr = np.random.default_rng(seed)
        skew = rr.uniform(-4, 8)
        c, s = math.cos(tilt), math.sin(tilt)
        def T(px, py):
            return (px * c - py * s, px * s + py * c)
        parts = []
        parts.append(([T(-w / 2, 0), T(-w / 2, -h), T(w / 2, -h - skew), T(w / 2, 0)], col, 1.0))
        parts.append(([T(-w / 2, -h), T(-w / 2, -h - 7), T(-w * 0.34, -h - 5), T(w / 2, -h - 4)], "#0c1a3a", 0.8))
        parts.append(([T(-w / 2 - 6, -h * 0.42), T(w / 2 + 8, -h * 0.42 - 3), T(w / 2 + 8, -h * 0.28), T(-w / 2 - 6, -h * 0.28)], "#0a1632", 1.0))
        for lx in (-w * 0.38, w * 0.38):
            parts.append(([T(lx - 5, 0), T(lx - 4, 38), T(lx + 4, 38), T(lx + 5, 0)], col, 1.0))
        for dx in copies(cx, w + 90):
            for pts, cc, aa in parts:
                fill_poly(fg, [(cx + dx + px, by + py) for px, py in pts], cc, aa, False)

    pew(260, 664, 150, 66, 0.10, 1)
    pew(560, 678, 120, 54, -0.16, 2)
    pew(900, 668, 160, 70, 0.06, 3)
    pew(1170, 680, 100, 50, 0.22, 4)
    pew(80, 676, 110, 56, -0.08, 5)

    # ---- composite fg (above water first) --------------------------------------
    fa = fg.a
    dst.rgb = fg.rgb.copy()
    dst.a = fa.copy()

    # rim lights: cyan from above, magenta/gold from rose
    dst.blend("#4a8cd0", edge_rim(fa, 0, 2, True), 0.60, "normal")
    dst.blend("#3a74c0", edge_rim(fa, 2, 0, True), 0.50, "normal")
    dst.blend("#2a56a0", edge_rim(fa, -2, 0, True), 0.35, "normal")
    # warm/magenta rim on the inner faces (towards the rose at x=640)
    inner_r = edge_rim(fa, 2, 0, True) * (np.arange(W)[None, :] < 640) + edge_rim(fa, -2, 0, True) * (np.arange(W)[None, :] >= 640)
    dst.blend("#c05a9a", inner_r, 0.30, "normal")

    # ---- foreground water band with reflections (alpha only where not fg) ------
    # water base, slightly translating the lower parts of pillars into ripples
    depth = np.clip((ys - water) / (H - water), 0, 1)
    water_rgb = sky_by_y(W, H, [(water, "#0a1c42"), (water + 30, "#071634"), (H, "#030a1c")])
    wa = (depth > 0).astype(np.float32) * np.ones((1, W), np.float32) * 0.82
    dst.rgb = dst.rgb * (1 - wa[..., None] * (dst.a[..., None] < 0.5)) + water_rgb * (wa[..., None] * (dst.a[..., None] < 0.5))
    dst.a = np.maximum(dst.a, wa * (depth > 0))
    # ripples + reflections (cyan, magenta, gold) as additive strokes
    rngw = np.random.default_rng(951)
    for _ in range(170):
        yy = rngw.uniform(water + 2, H - 4)
        dpt = (yy - water) / (H - water)
        ln = rngw.uniform(14, 70) * (0.5 + dpt)
        xx = rngw.uniform(0, W)
        col = rngw.choice(["#3f86c0", "#2b6aa8", "#63b4dc", "#e07ab0", "#f0b850", "#7a4ac0"], p=[0.28, 0.24, 0.18, 0.10, 0.10, 0.10])
        a = rngw.uniform(0.3, 0.8) * (1 - 0.45 * dpt)
        draw_lines(dst, [[(xx, yy), (xx + ln, yy)]], col, 2 if dpt < 0.45 else 3, a, True, "add")
    # waterline shimmer across the whole width
    draw_lines(dst, [[(0, water), (W, water)]], "#6fa8d8", 2, 0.4, True, "add")
    draw_lines(dst, [[(0, water + 3), (W, water + 3)]], "#204a8a", 2, 0.5, True, "normal")

    # faint reflected pillar shadows (dark vertical streaks) under pillars
    for (cx, w) in ((86, 64), (470, 56), (710, 60), (1110, 66), (1236, 46)):
        for dx in copies(cx, w):
            for k in range(8):
                yy = water + 8 + k * 9 + rng.uniform(-2, 2)
                fill_rect(dst, cx + dx - w * 0.34 + rng.uniform(-6, 6), yy, cx + dx + w * 0.34 + rng.uniform(-6, 6), yy + 4,
                          "#030a1e", 0.35, False, "normal")

    # hanging light shaft / glow accents
    glow(dst, 640, 500, 200, (40, 110, 200), 0.22, steps=8, power=2.2, wrap_x=True, yscale=1.2)
    add_fireflies(dst, 36, 961, 380, 660, ["#9fe0ff", "#e0a8e8", "#ffe0a0"], radius=9, alpha=0.7, wrap_x=True)

    im = finish(dst, os.path.join(OUT, "bg_r4_near.png"))
    print("  bg_r4_near.png  %.1fs" % (time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  R5 - ASHEN CITADEL
# ----------------------------------------------------------------------------

def draw_flame(dst, fx, fy, w, h, cols, seed=0, wrap=False, alpha=1.0):
    """Layered pixel-art flame tongue. cols = [outer, mid, inner, core]."""
    layers = [(1.0, cols[0]), (0.72, cols[1]), (0.46, cols[2]), (0.22, cols[3])]
    for (k, col) in layers:
        n = 9
        left, right = [], []
        for i in range(n + 1):
            u = i / n
            half = (w * k * 0.5) * (math.sin(math.pi * (0.12 + 0.88 * u)) ** 0.85) * (1 - 0.35 * u)
            wob = math.sin(u * 7 + seed) * w * 0.08 * u
            yy = fy - u * h * (0.55 + 0.45 * k)
            left.append((fx + wob - half, yy))
            right.append((fx + wob * 1.4 + half, yy))
        tip = (fx + math.sin(7 + seed) * w * 0.14, fy - h * (0.55 + 0.45 * k) - h * 0.07)
        poly = left + [tip] + right[::-1]
        fill_poly(dst, poly, col, alpha * 0.95, wrap, "add" if k > 0.5 else "normal")


def smoke_plume(dst, x, y0, height, col, seed, wrap=True, drift=26.0, width0=8, width1=40, alpha=0.55):
    rr = np.random.default_rng(seed)
    n = max(5, int(height // 14))
    for i in range(n):
        u = i / (n - 1)
        cx = x + drift * (u ** 1.4) + math.sin(u * 5 + seed) * 6
        cy = y0 - height * u
        rx_ = width0 + (width1 - width0) * u
        ry_ = rx_ * rr.uniform(0.5, 0.72)
        a = alpha * (1 - 0.80 * u) * rr.uniform(0.55, 1.0)
        colr = C(col) * (1 - 0.30 * u)
        for dx in (copies(cx, rx_ + 4) if wrap else [0]):
            fill_ellipse(dst, cx + dx, cy, rx_, ry_, colr, a, False)
            fill_ellipse(dst, cx + dx - rx_ * 0.5, cy + ry_ * 0.3, rx_ * 0.6, ry_ * 0.6, colr, a * 0.7, False)
            fill_ellipse(dst, cx + dx + rx_ * 0.55, cy - ry_ * 0.15, rx_ * 0.55, ry_ * 0.65, colr, a * 0.7, False)


def r5_far():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    w2, h2 = W // 2, H // 2
    stops = [(0, "#050204"), (60, "#100407"), (140, "#26070b"), (220, "#4a0c10"), (300, "#781414"),
             (360, "#a82613"), (415, "#d24018"), (455, "#ee6a22"), (484, "#ff9636"), (506, "#e25c22"),
             (535, "#7a1c12"), (590, "#330b0a"), (660, "#160507"), (720, "#080203")]
    ramp = ["#050204", "#100407", "#26070b", "#4a0c10", "#781414", "#a82613", "#d24018",
            "#ee6a22", "#ff9636", "#ffc45a"]
    dst.rgb[:] = dither_sky(W, H, stops, ramp, n=22, strength=0.95, noise_amp=0.10, seed=1101)
    ys = np.arange(H, dtype=np.float32)[:, None]
    xs = np.arange(W, dtype=np.float32)[None, :]

    # horizon furnace glow (stepped)
    glow(dst, 640, 480, 620, (130, 26, 10), 0.62, steps=14, power=2.0, wrap_x=True, yscale=0.62)
    glow(dst, 640, 482, 380, (220, 80, 24), 0.58, steps=12, power=2.1, wrap_x=True, yscale=0.62)
    glow(dst, 420, 486, 260, (255, 150, 50), 0.45, steps=10, power=2.0, wrap_x=True, yscale=0.55)
    glow(dst, 900, 482, 260, (255, 130, 44), 0.40, steps=10, power=2.0, wrap_x=True, yscale=0.55)
    # secondary glow sources
    glow(dst, 240, 468, 220, (200, 70, 24), 0.40, steps=9, power=2.1, wrap_x=True, yscale=0.6)
    glow(dst, 1040, 462, 200, (200, 70, 24), 0.36, steps=9, power=2.1, wrap_x=True, yscale=0.6)

    # ash cloud bands, red underlit
    cloud_band(dst, 1102, 420, 20, "#5a1512", 0.72, stretch=300, detail=28, edge_color="#ff8a3a",
               rim_alpha=0.6, threshold=0.44, y_wobble=14, wrap_x=True, lit_bottom=True)
    cloud_band(dst, 1103, 352, 26, "#3a0d10", 0.80, stretch=300, detail=32, edge_color="#d8481e",
               rim_alpha=0.5, threshold=0.45, y_wobble=20, wrap_x=True, lit_bottom=True)
    cloud_band(dst, 1104, 268, 32, "#22080c", 0.86, stretch=340, detail=40, edge_color="#8a2216",
               rim_alpha=0.42, threshold=0.44, y_wobble=26, wrap_x=True, lit_bottom=True)
    cloud_band(dst, 1105, 170, 38, "#130508", 0.90, stretch=380, detail=50, edge_color="#4e1414",
               rim_alpha=0.35, threshold=0.45, y_wobble=28, wrap_x=True, lit_bottom=True)
    cloud_band(dst, 1106, 72, 42, "#0a0305", 0.92, stretch=420, detail=56, edge_color="#2e0c10",
               rim_alpha=0.30, threshold=0.45, y_wobble=24, wrap_x=True, lit_bottom=True)

    # ---- jagged black mountains + volcano --------------------------------------
    r1 = fbm1d(W, 260, 1111, 6, 0.62, ridged=True)
    hts1 = 470 - (r1 ** 1.6) * 120
    dst.blend("#2a0c10", ridge_mask(dst, hts1), 1.0)
    rim_light_fast(dst, hts1, "#c03a1e", 0.55, 2, "normal")
    # great volcano at x=336, rising behind the citadel
    vx, vy, vw, vh = 336, 500, 280, 250
    volc = [(vx - vw / 2, vy), (vx - vw * 0.36, vy - vh * 0.28), (vx - vw * 0.22, vy - vh * 0.52), (vx - vw * 0.12, vy - vh * 0.86),
            (vx - vw * 0.08, vy - vh), (vx - vw * 0.02, vy - vh * 0.96), (vx + vw * 0.03, vy - vh), (vx + vw * 0.08, vy - vh * 0.94),
            (vx + vw * 0.12, vy - vh * 0.84), (vx + vw * 0.24, vy - vh * 0.5), (vx + vw * 0.38, vy - vh * 0.26), (vx + vw / 2, vy)]
    for dx in copies(vx, vw):
        fill_poly(dst, [(x + dx, y) for x, y in volc], "#1a0709", 1.0, False)
        # lit facets
        fill_poly(dst, [(vx + 4 + dx, vy - vh * 0.9), (vx + vw * 0.2 + dx, vy - vh * 0.5), (vx + vw * 0.3 + dx, vy - vh * 0.34),
                        (vx + vw * 0.1 + dx, vy - vh * 0.42), (vx + vw * 0.05 + dx, vy - vh * 0.7)], "#3a1010", 0.8, False)
    # crater glow + lava streams
    glow(dst, vx - 6, vy - vh, 110, (255, 100, 30), 0.62, steps=9, power=2.0, wrap_x=True)
    glow(dst, vx - 6, vy - vh, 46, (255, 190, 80), 0.55, steps=6, power=2.0, wrap_x=True)
    for dx in copies(vx, vw):
        fill_poly(dst, [(vx - 18 + dx, vy - vh + 4), (vx + 8 + dx, vy - vh + 4), (vx + 16 + dx, vy - vh + 13), (vx - 2 + dx, vy - vh + 11)], "#ffa034", 0.95, False, "add")
        draw_lines(dst, [[(vx - 2 + dx, vy - vh + 10), (vx + 20 + dx, vy - vh * 0.78), (vx + 4 + dx, vy - vh * 0.56), (vx + 30 + dx, vy - vh * 0.34), (vx + 22 + dx, vy - 4)]],
                   "#ff7a22", 4, 0.9, False, "add")
        draw_lines(dst, [[(vx - 18 + dx, vy - vh + 12), (vx - 34 + dx, vy - vh * 0.72), (vx - 58 + dx, vy - vh * 0.46), (vx - 50 + dx, vy - vh * 0.22), (vx - 70 + dx, vy - 8)]],
                   "#e8561c", 3, 0.8, False, "add")
        draw_lines(dst, [[(vx + 8 + dx, vy - vh * 0.5), (vx + 24 + dx, vy - vh * 0.42), (vx + 14 + dx, vy - vh * 0.22), (vx + 34 + dx, vy - vh * 0.1)]],
                   "#ff6a1e", 2, 0.75, False, "add")
        glow(dst, vx + 14, vy - vh * 0.55, 62, (240, 90, 30), 0.38, steps=7, power=2.2, wrap_x=True)
        glow(dst, vx - 52, vy - vh * 0.3, 50, (230, 80, 26), 0.32, steps=6, power=2.2, wrap_x=True)
    # thin secondary volcano at x=1010, in the gap before the right cluster
    vx2, vw2, vh2 = 1016, 190, 132
    volc2 = [(vx2 - vw2 / 2, 492), (vx2 - vw2 * 0.3, 492 - vh2 * 0.32), (vx2 - vw2 * 0.16, 492 - vh2 * 0.78), (vx2 - vw2 * 0.06, 492 - vh2),
             (vx2 + vw2 * 0.03, 492 - vh2 * 0.95), (vx2 + vw2 * 0.07, 492 - vh2), (vx2 + vw2 * 0.18, 492 - vh2 * 0.72),
             (vx2 + vw2 * 0.32, 492 - vh2 * 0.3), (vx2 + vw2 / 2, 492)]
    for dx in copies(vx2, vw2):
        fill_poly(dst, [(x + dx, y) for x, y in volc2], "#1c0809", 1.0, False)
    glow(dst, vx2, 492 - vh2, 72, (255, 100, 30), 0.58, steps=8, power=2.0, wrap_x=True)
    for dx in copies(vx2, vw2):
        fill_poly(dst, [(vx2 - 10 + dx, 492 - vh2 + 5), (vx2 + 8 + dx, 492 - vh2 + 5), (vx2 + 12 + dx, 492 - vh2 + 11)], "#ffa034", 0.9, False, "add")
        draw_lines(dst, [[(vx2 + 4 + dx, 492 - vh2 + 8), (vx2 + 20 + dx, 492 - vh2 * 0.68), (vx2 + 8 + dx, 492 - vh2 * 0.42), (vx2 + 26 + dx, 492 - vh2 * 0.2), (vx2 + 18 + dx, 490)]],
                   "#ff8a2a", 3, 0.85, False, "add")
        draw_lines(dst, [[(vx2 - 8 + dx, 492 - vh2 + 9), (vx2 - 22 + dx, 492 - vh2 * 0.56), (vx2 - 34 + dx, 492 - vh2 * 0.28), (vx2 - 30 + dx, 486)]],
                   "#e8561c", 2, 0.75, False, "add")

    # second jagged ridge
    r2 = fbm1d(W, 160, 1112, 6, 0.64, ridged=True)
    hts2 = 496 - (r2 ** 1.7) * 80
    dst.blend("#160708", ridge_mask(dst, hts2), 1.0)
    rim_light_fast(dst, hts2, "#8a2a18", 0.55, 2, "normal")

    # ---- smoke plumes behind the fortress (wrapped) ---------------------------
    smoke = Layer(W, H)
    for (sx, sy, sh, seed, dr_) in ((344, 236, 176, 7, 42), (1016, 348, 132, 4, -32), (520, 438, 168, 2, 30),
                                   (862, 422, 182, 3, -28), (170, 450, 130, 1, 20)):
        smoke_plume(smoke, sx, sy, sh, "#341418", 1120 + seed, wrap=True, drift=dr_,
                    width0=11, width1=52, alpha=0.50)
    dst.rgb[:] = dst.rgb * (1 - smoke.a[..., None] * 0.9) + smoke.rgb * smoke.a[..., None] * 0.9

    # ---- the citadel: spiky black towers, walls, furnaces ---------------------
    fort = Layer(W, H)

    def spike_tower(cx, by, w, h, seed, spire=2.2, col="#0d0507", broken=0.0):
        rr = np.random.default_rng(seed)
        for dx in copies(cx, w * 3):
            x = cx + dx
            top = by - h
            fill_poly(fort, [(x - w / 2, by + 6), (x - w * 0.42, top + h * 0.18), (x - w * 0.34, top + h * 0.16),
                             (x - w * 0.34, top), (x - w * 0.16, top), (x - w * 0.16, top + h * 0.12),
                             (x + w * 0.34, top + h * 0.12), (x + w * 0.34, top), (x + w * 0.34, top + h * 0.16),
                             (x + w * 0.42, top + h * 0.18), (x + w / 2, by + 6)], col, 1.0, False)
            if broken <= 0:
                # needle spire
                fill_poly(fort, [(x - w * 0.3, top + 4), (x, top - h * 0.34 * spire), (x + w * 0.3, top + 4)], col, 1.0, False)
                # side spikes
                for k in (-1, 1):
                    fill_poly(fort, [(x + k * w * 0.34, top + h * 0.2), (x + k * w * 0.72, top + h * 0.02), (x + k * w * 0.42, top + h * 0.34)], col, 1.0, False)
            else:
                k = 6
                pts = [(x - w * 0.3, top + 6)]
                for i in range(k + 1):
                    pts.append((x - w * 0.3 + w * 0.6 * i / k, top + 6 - (rr.random() ** 1.5) * h * broken))
                pts.append((x + w * 0.3, top + 6))
                fill_poly(fort, pts, col, 1.0, False)

    # rear towers (left cluster)
    spike_tower(90, 500, 42, 150, 1)
    spike_tower(140, 500, 34, 110, 2, broken=0.5)
    spike_tower(196, 500, 46, 190, 3)
    spike_tower(244, 500, 30, 96, 4)
    # central citadel mass behind beacon x 430..640
    spike_tower(430, 500, 36, 120, 5)
    spike_tower(478, 500, 44, 170, 6)
    spike_tower(530, 500, 34, 104, 7, broken=0.45)
    # right cluster
    spike_tower(760, 500, 40, 150, 8)
    spike_tower(808, 500, 32, 96, 9)
    spike_tower(858, 500, 48, 205, 10)
    spike_tower(910, 500, 34, 126, 11)
    spike_tower(952, 500, 28, 84, 12, broken=0.5)
    # the huge dark keep centered at x=640
    keep = [(596, 506), (604, 420), (588, 400), (600, 372), (590, 340), (606, 332), (616, 250), (630, 292),
            (634, 196), (640, 120), (646, 196), (650, 292), (664, 250), (674, 332), (690, 340), (680, 372),
            (692, 400), (676, 420), (684, 506)]
    for dx in copies(640, 110):
        fill_poly(fort, [(x + dx, y) for x, y in keep], "#090305", 1.0, False)
        # flanking towers of keep
        for (fx_, fw_, fh_) in ((574, 30, 150), (706, 30, 150), (556, 22, 96), (724, 22, 100)):
            fill_poly(fort, [(fx_ - fw_ / 2 + dx, 506), (fx_ - fw_ / 2 + dx, 506 - fh_), (fx_ - fw_ * 0.32 + dx, 506 - fh_),
                             (fx_ - fw_ * 0.32 + dx, 506 - fh_ - 16), (fx_ + fw_ * 0.32 + dx, 506 - fh_ - 16),
                             (fx_ + fw_ * 0.32 + dx, 506 - fh_), (fx_ + fw_ / 2 + dx, 506 - fh_), (fx_ + fw_ / 2 + dx, 506)], "#0b0406", 1.0, False)
    # curtain walls with battlements
    for (x0, x1, yt) in ((30, 270, 456), (410, 560, 470), (740, 980, 462), (1080, 1270, 450)):
        for dx in copies((x0 + x1) / 2, (x1 - x0) / 2 + 8):
            fill_rect(fort, x0 + dx, yt, x1 + dx, 512, "#0c0406", 1.0, False)
            for k in range(x0, x1, 14):
                fill_rect(fort, k + dx, yt - 10, k + 8 + dx, yt + 2, "#0c0406", 1.0, False)
    # outer buttress spikes at the base
    for (sx_, sy_, sw_, sh_) in ((58, 506, 18, 72), (282, 506, 16, 62), (388, 506, 14, 54), (690, 506, 16, 70),
                                  (1004, 506, 18, 74), (1060, 506, 14, 56), (1244, 506, 18, 66)):
        for dx in copies(sx_, sw_ * 2):
            fill_poly(fort, [(sx_ - sw_ / 2 + dx, 508), (sx_ + dx, 508 - sh_), (sx_ + sw_ / 2 + dx, 508)], "#0c0406", 1.0, False)

    fm = fort.a
    dst.rgb[:] = dst.rgb * (1 - fm[..., None]) + fort.rgb * fm[..., None]
    # red-orange rim lights: right side (towards central furnace glow) and peaks
    dst.blend("#d84a20", edge_rim(fm, 2, 0, True), 0.68, "normal")
    dst.blend("#ff8a3a", edge_rim(fm, 0, 2, True), 0.55, "normal")
    dst.blend("#7a2416", edge_rim(fm, -2, 0, True), 0.45, "normal")
    # inner glow wash on the lower parts of the citadel
    wash = fm * np.clip((ys - 360) / 150.0, 0, 1)[..., :] * np.exp(-((xs - 640) / 420.0) ** 2)
    dst.blend("#c03c18", wash, 0.35, "add")

    # furnace openings + windows (orange-yellow)
    rngw = np.random.default_rng(1131)
    furnace_spots = [(640, 470), (648, 452), (632, 444), (596, 480), (684, 480), (140, 478), (196, 474),
                     (478, 470), (858, 468), (808, 480), (910, 482), (1150, 474), (1200, 470), (244, 486),
                     (430, 486), (760, 484), (530, 486), (90, 486)]
    for fx_, fy_ in furnace_spots:
        w_, h_ = (12, 18) if (fx_, fy_) in ((640, 470),) else (6, 9)
        col = "#ff9a3a" if rngw.random() < 0.6 else "#ffc45a"
        fill_rect(dst, fx_ - w_ / 2, fy_ - h_ / 2, fx_ + w_ / 2, fy_ + h_ / 2, col, 0.95, False, "normal")
        fill_rect(dst, fx_ - w_ / 4, fy_ - h_ / 4, fx_ + w_ / 4, fy_ + h_ / 4, "#fff0b0", 0.9, False, "normal")
        glow(dst, fx_, fy_, 10 + w_ * 1.8, (255, 130, 40), 0.45, steps=6, power=2.2, wrap_x=True)
    # more small windows
    for _ in range(40):
        tx = int(rngw.uniform(0, W)); ty = int(rngw.uniform(360, 490))
        if fm[ty, tx] > 0.5:
            col = C("#ff9a3a") if rngw.random() < 0.6 else C("#ffd070")
            fill_rect(dst, tx, ty, tx + 3, ty + 4, col, 0.9, False, "normal")
            if rngw.random() < 0.4:
                glow(dst, tx, ty, 8, col, 0.35, steps=4, power=2.2, wrap_x=True)

    # ---- lava plain at the base / lava falls down the keep ---------------------
    lava_y = 510 + (fbm1d(W, 170, 1141, 4) - 0.5) * 18
    lv = ridge_mask(dst, lava_y)
    lava_grad = np.clip((ys - 506) / 46.0, 0, 1) * lv
    dst.rgb[:] = dst.rgb * (1 - (lv * 0.75)[..., None]) + np.array([hexc("#f07a28")], np.float32) * (lv * 0.75)[..., None]
    dst.blend("#2a0a0a", lava_grad, 0.72, "normal")
    # bright molten band just under the fortress
    bandm = lv * np.exp(-((ys - 516) / 5.0) ** 2)
    dst.blend("#ffc050", bandm, 0.55, "add")
    glow(dst, 640, 514, 300, (255, 120, 36), 0.45, steps=10, power=2.2, wrap_x=True, yscale=0.3)
    glow(dst, 336, 514, 190, (255, 130, 40), 0.38, steps=9, power=2.2, wrap_x=True, yscale=0.3)
    # glowing lava cracks across the plain (lower part covered by near layer)
    for _ in range(30):
        yy = rngw.uniform(516, 700); xx = rngw.uniform(0, W); ln = rngw.uniform(20, 80)
        pts = [(xx, yy), (xx + ln * 0.5, yy + rngw.uniform(-5, 5)), (xx + ln, yy + rngw.uniform(-3, 3))]
        draw_lines(dst, [pts], "#ff6a1e", 3, 0.8, True, "add")
        draw_lines(dst, [pts], "#ffd070", 1, 0.7, True, "add")
    # bottom floor mass
    g = 560 + (fbm1d(W, 150, 1142, 4) - 0.5) * 34
    dst.blend("#0c0406", ridge_mask(dst, g), 1.0)
    rim_light_fast(dst, g, "#b0361c", 0.55, 2, "normal")
    g2 = 630 + (fbm1d(W, 200, 1143, 4) - 0.5) * 30
    dst.blend("#070203", ridge_mask(dst, g2), 1.0)
    rim_light_fast(dst, g2, "#7a2416", 0.5, 2, "normal")
    # glowing cracks on the dark ground (wrapped)
    for _ in range(26):
        xx = rngw.uniform(0, W); yy = rngw.uniform(600, 704); ln = rngw.uniform(24, 90)
        pts = [(xx, yy)]
        for k in range(4):
            pts.append((pts[-1][0] + ln / 4, yy + rngw.uniform(-7, 7)))
        for dx in copies(xx, ln + 10):
            seg = [(x + dx, y) for x, y in pts]
            draw_lines(dst, [seg], "#c83c16", 3, 0.8, False, "add")
            draw_lines(dst, [seg], "#ffb040", 1, 0.8, False, "add")
            glow(dst, seg[2][0], seg[2][1], 34, (230, 90, 26), 0.32, steps=6, power=2.2, wrap_x=True)

    # drifting embers and ash
    ash_specks(dst, 130, 1151, 200, 600, ["#c0a8a0", "#8a7a78", "#e0c0a8"], glow_frac=0.2, big_frac=0.04, alpha=0.55)
    ash_specks(dst, 170, 1152, 260, 700, ["#ffb050", "#ff7a2a", "#ffd888", "#ff5a1e"], glow_frac=0.7, big_frac=0.16, alpha=0.95)

    # subtle red vignette at top corners
    vx = (np.arange(W)[None, :] - W * 0.5) / (W * 0.5)
    vy = (np.arange(H)[:, None] - H * 0.55) / (H * 0.6)
    vd = np.clip(np.sqrt(vx * vx + vy * vy), 0, 1.6)
    dst.rgb *= (1 - smoothstep(0.76, 1.3, vd) * 0.5)[..., None]

    im = finish(dst, os.path.join(OUT, "bg_r5_far.png"), rgba=True)
    print("  bg_r5_far.png  %.1fs" % (time.time() - t0))
    return im


def r5_near():
    t0 = time.time()
    dst = Layer(W, H)
    ys = np.arange(H, dtype=np.float32)[:, None]
    rng = np.random.default_rng(1201)
    fg = Layer(W, H)

    # ---- jagged battlements -----------------------------------------------------
    def battlement(x0, x1, top_y, seed, base_y=720, col="#080305", merlon=18, gapw=16, jag=14, spike=False):
        rr = np.random.default_rng(seed)
        span = x1 - x0
        # all randomness resolved ONCE; copies below reuse identical geometry
        slits = [(span * (0.25 + 0.5 * rr.random()), top_y + 46 + rr.uniform(0, 40)) for _ in range(2)]
        merlons = []
        x = 0.0
        while x < span - gapw:
            merlons.append((x, merlon + rr.uniform(-jag * 0.4, jag * 0.5)))
            x += merlon + gapw
        bite = None
        if rr.random() < 0.8:
            bite = (rr.uniform(40, max(50, span - 60)), rr.uniform(0, 14), rr.uniform(0, 12))
        for dx in copies((x0 + x1) / 2, span / 2 + 40):
            a, b = x0 + dx, x1 + dx
            fill_rect(fg, a, top_y, b + 1, base_y + 30, col, 1.0, False)
            # stone courses and vertical joints
            for yy_ in range(int(top_y) + 30, int(base_y) + 20, 28):
                fill_rect(fg, a, yy_, b + 1, yy_ + 2, "#160808", 0.65, False)
            for row_i, yy_ in enumerate(range(int(top_y) + 30, int(base_y) + 20, 28)):
                kx = int(a) + (row_i % 2) * 24
                while kx < int(b) - 10:
                    fill_rect(fg, kx, yy_ + 2, kx + 2, yy_ + 28, "#160808", 0.55, False)
                    kx += 48
            # arrow slits / embrasures cut through (transparent)
            for (ox, oy) in slits:
                cut = mask_rect(W, H, a + ox - 3, oy, a + ox + 3, oy + 26)
                fg.a = np.maximum(fg.a - cut, 0)
                fg.rgb[cut > 0.5] = 0
            for (ox, hh) in merlons:
                mx = a + ox
                fill_poly(fg, [(mx, top_y + 2), (mx, top_y - hh), (mx + merlon * 0.32, top_y - hh - (jag if spike else 3)),
                               (mx + merlon * 0.62, top_y - hh), (mx + merlon, top_y - hh), (mx + merlon, top_y + 2)], col, 1.0, False)
            # broken bite out of the wall: cut an actual transparent notch in the alpha
            if bite is not None:
                bx_ = a + bite[0]
                cut = mask_poly(W, H, [(bx_ - 16, top_y - 2), (bx_ - 4, top_y + 22 + bite[1]), (bx_ + 10, top_y + 10),
                                       (bx_ + 22, top_y + 30 + bite[2]), (bx_ + 34, top_y - 2)])
                fg.a = np.maximum(fg.a - cut, 0)
                fg.rgb[cut > 0.5] = 0

    battlement(24, 250, 420, 1211, jag=16)
    battlement(370, 590, 472, 1212, jag=12, spike=True)
    battlement(700, 980, 400, 1213, jag=18)
    battlement(1070, 1280, 448, 1214, jag=14)
    # tall spiked towers / chimneys on the walls
    for (tx, tw, th_, ty_) in ((160, 40, 118, 470), (250, 28, 70, 440), (760, 34, 86, 440), (900, 44, 110, 420),
                               (1160, 34, 76, 460), (520, 30, 60, 486)):
        for dx in copies(tx, tw * 2):
            fill_poly(fg, [(tx - tw / 2 + dx, 660), (tx - tw / 2 + dx, ty_ - th_ + 10), (tx - tw * 0.34 + dx, ty_ - th_),
                           (tx - tw * 0.34 + dx, ty_ - th_ - 18), (tx - tw * 0.1 + dx, ty_ - th_ - 46), (tx + tw * 0.1 + dx, ty_ - th_ - 18),
                           (tx + tw * 0.2 + dx, ty_ - th_), (tx + tw * 0.34 + dx, ty_ - th_), (tx + tw * 0.34 + dx, ty_ - th_ + 10),
                           (tx + tw / 2 + dx, ty_ - th_ + 12), (tx + tw / 2 + dx, 660)], "#080305", 1.0, False)
            # arrow slits
            fill_rect(fg, tx + dx - 2, ty_ - 40, tx + dx + 2, ty_ - 24, "#0a0305", 1.0, False)

    # ---- heavy chains with hooks -------------------------------------------------
    def heavy_chain(x, y0, length, col="#0a0507", hi="#5a2a1c"):
        n = max(5, int(length // 10))
        pts = []
        for k in range(n + 1):
            pts.append((x + (5 if k % 2 else -5), y0 + k * length / n))
        draw_lines(fg, [pts], col, 5, 1.0, False)
        draw_lines(fg, [pts], hi, 1, 0.6, False, "normal")
        ex, ey = pts[-1]
        draw_lines(fg, [[(ex, ey), (ex - 8, ey + 12), (ex - 2, ey + 26), (ex + 12, ey + 20)]], col, 5, 1.0, False)

    heavy_chain(322, 432, 110)
    heavy_chain(636, 400, 128)
    heavy_chain(1010, 418, 100)
    heavy_chain(84, 450, 80)

    # ---- braziers on posts --------------------------------------------------------
    def brazier_post(cx, top_y, size, seed):
        col = "#0a0406"
        for dx in copies(cx, size + 30):
            x = cx + dx
            # tripod legs
            draw_lines(fg, [[(x - size * 0.6, 700), (x, top_y + size * 1.1)], [(x + size * 0.6, 700), (x, top_y + size * 1.1)],
                            [(x, 700), (x, top_y + size * 1.1)]], col, max(4, int(size * 0.16)), 1.0, False)
            # bowl
            fill_poly(fg, [(x - size * 0.92, top_y), (x - size * 0.7, top_y + size * 0.44), (x - size * 0.34, top_y + size * 0.66),
                           (x + size * 0.34, top_y + size * 0.66), (x + size * 0.7, top_y + size * 0.44), (x + size * 0.92, top_y)], col, 1.0, False)
            fill_ellipse(fg, x, top_y, size * 0.9, size * 0.2, col, 1.0, False)
            # spikes on rim
            for k in (-0.8, -0.4, 0.4, 0.8):
                fill_poly(fg, [(x + k * size - 3, top_y + 2), (x + k * size, top_y - size * 0.3), (x + k * size + 3, top_y + 2)], col, 1.0, False)

    brazier_post(196, 360, 38, 1)
    brazier_post(548, 424, 34, 2)
    brazier_post(850, 380, 38, 3)
    brazier_post(1232, 408, 32, 4)

    # ---- flame, glow, embers at braziers (before fg composite? draw flames on top after) ----
    # ---- ground: jagged basalt crags ---------------------------------------------
    gr = 654 + (fbm1d(W, 72, 1221, 4) - 0.5) * 30
    fg.blend("#070204", ridge_mask(dst, gr), 1.0)
    for _ in range(22):
        bx_ = rng.uniform(0, W); bw = rng.uniform(18, 56); bh = rng.uniform(16, 52)
        by_ = 664 + rng.uniform(-10, 16)
        for dx in copies(bx_, bw):
            fill_poly(fg, [(bx_ - bw / 2 + dx, by_ + 12), (bx_ - bw * 0.22 + dx, by_ - bh * 0.55), (bx_ - bw * 0.05 + dx, by_ - bh),
                           (bx_ + bw * 0.16 + dx, by_ - bh * 0.6), (bx_ + bw * 0.34 + dx, by_ - bh * 0.86), (bx_ + bw / 2 + dx, by_ + 12)], "#070204", 1.0, False)

    # composite fg
    fa = fg.a
    dst.rgb = fg.rgb.copy()
    dst.a = fa.copy()
    # rim lights: hot orange on top edges, red on right-facing, dim red on left
    dst.blend("#ff8a3a", edge_rim(fa, 0, 2, True), 0.70, "normal")
    dst.blend("#e8541e", edge_rim(fa, 2, 0, True), 0.60, "normal")
    dst.blend("#7a2416", edge_rim(fa, -2, 0, True), 0.45, "normal")
    # rubble detail: inner texture strokes on walls
    tex = (fa > 0.5) & (value_noise(W, H, 16, 16, 1231, 2, wrap_x=True) > 0.66)
    dst.blend("#2a1210", tex.astype(np.float32), 0.30, "normal")

    # ---- brazier fires (on top of fg) ---------------------------------------------
    for (cx, ty, size, seed) in ((196, 360, 38, 1), (548, 424, 34, 2), (850, 380, 38, 3), (1232, 408, 32, 4)):
        glow(dst, cx, ty - 20, size * 5.2, (150, 48, 18), 0.50, steps=10, power=2.2, wrap_x=True)
        glow(dst, cx, ty - 20, size * 3.0, (250, 110, 36), 0.55, steps=8, power=2.1, wrap_x=True)
        glow(dst, cx, ty - 26, size * 1.5, (255, 190, 80), 0.55, steps=6, power=2.0, wrap_x=True)
        draw_flame(dst, cx, ty - 4, size * 1.5, size * 2.5, ["#ff5a1a", "#ff9a2a", "#ffd25a", "#fff2b0"], seed=seed)
        draw_flame(dst, cx - size * 0.4, ty - 2, size * 0.8, size * 1.6, ["#ff6a1a", "#ffb03a", "#ffe27a", "#fff6c8"], seed=seed + 3)
        draw_flame(dst, cx + size * 0.42, ty - 2, size * 0.8, size * 1.5, ["#ff6a1a", "#ffb03a", "#ffe27a", "#fff6c8"], seed=seed + 5)
        # sparks
        for _ in range(16):
            yy = ty - 20 - rng.random() ** 1.2 * size * 4.5
            xx = cx + rng.normal(0, size * 0.7)
            add_pixel(dst, xx, yy, C("#ffd27a") if rng.random() < 0.6 else C("#ff9a3a"), 0.4 + 0.5 * rng.random(), True, "add")

    # ---- lava-lit cracks on the ground (wrapped, additive) ------------------------
    for _ in range(9):
        xx = rng.uniform(0, W); yy = rng.uniform(668, 706); ln = rng.uniform(50, 130)
        pts = [(xx, yy)]
        for k in range(5):
            pts.append((pts[-1][0] + ln / 5, yy + rng.uniform(-9, 9)))
        for dx in copies(xx, ln + 20):
            seg = [(x + dx, y) for x, y in pts]
            draw_lines(dst, [seg], "#8a2a12", 5, 0.75, False, "add")
            draw_lines(dst, [seg], "#ff7a22", 3, 0.9, False, "add")
            draw_lines(dst, [seg], "#ffd070", 1, 0.85, False, "add")
            glow(dst, seg[2][0], seg[2][1], 38, (230, 90, 26), 0.36, steps=6, power=2.2, wrap_x=True)

    # ---- floating embers / fireflies ----------------------------------------------
    ash_specks(dst, 90, 1241, 300, 700, ["#ffb050", "#ff7a2a", "#ffd888", "#ff4a1e"], glow_frac=0.8, big_frac=0.2, alpha=0.95)
    ash_specks(dst, 40, 1242, 300, 680, ["#c0a8a0", "#8a7a78"], glow_frac=0.1, big_frac=0.02, alpha=0.5)
    add_fireflies(dst, 20, 1243, 330, 660, ["#ffb050", "#ff7a2a"], radius=10, alpha=0.8, wrap_x=True)
    dst.rgb *= (1 - smoothstep(0.92, 1.0, ys / H) * 0.25)[..., None]

    im = finish(dst, os.path.join(OUT, "bg_r5_near.png"))
    print("  bg_r5_near.png  %.1fs" % (time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  R6 - HEART OF CINDERS
# ----------------------------------------------------------------------------

def r6_far():
    t0 = time.time()
    dst = Layer(W, H, opaque=True)
    w2, h2 = W // 2, H // 2
    ys = np.arange(H, dtype=np.float32)[:, None]
    xs = np.arange(W, dtype=np.float32)[None, :]
    cx, cy = 640.0, 360.0
    dx = ((xs - cx + W / 2) % W) - W / 2
    dy = ys - cy
    r = np.sqrt((dx / 1.28) ** 2 + dy ** 2)
    theta = np.arctan2(dy, dx / 1.28)
    # swirling ember void (periodic in x: integer angular harmonics)
    sw1 = np.sin(3 * theta + r / 62.0) * 0.5 + 0.5
    sw2 = np.sin(6 * theta - r / 37.0 + 1.2) * 0.5 + 0.5
    sw3 = np.sin(2 * theta - r / 110.0 + 0.5) * 0.5 + 0.5
    n = value_noise(w2, h2, 60, 60, 1301, 3, wrap_x=True)
    n = np.repeat(np.repeat(n, 2, 0), 2, 1)
    t = 0.06 + 0.50 * np.exp(-(r / 400.0) ** 2) + 0.20 * sw1 * np.exp(-(r / 560.0) ** 2) \
        + 0.12 * sw2 * np.exp(-(r / 500.0) ** 2) + 0.10 * sw3 * np.exp(-(r / 640.0) ** 2) + 0.14 * (n - 0.5)
    void_ramp = ["#0a0414", "#18061c", "#32092a", "#520e3a", "#7c1646", "#a42448", "#c83c30",
                 "#e85c22", "#f88424", "#ffa838", "#ffd060", "#fff0b0"]
    dst.rgb[:] = dither_map(np.clip(t, 0, 1), void_ramp, 1.05)

    # tendrils of darker smoke curling through the swirl
    tend = smoothstep(0.55, 0.85, np.sin(3 * theta - r / 96.0 + 2.0) * 0.5 + 0.5 + (n - 0.5) * 0.5) * smoothstep(80, 420, r)
    dst.blend("#1a0716", tend, 0.45, "normal")
    # central hot glow
    glow(dst, cx, cy, 380, (120, 34, 22), 0.34, steps=12, power=2.0, wrap_x=True)
    glow(dst, cx, cy, 190, (240, 90, 30), 0.28, steps=10, power=2.0, wrap_x=True)

    # ---- broken ring structures (wrapped) --------------------------------------
    def broken_ring(cx_, cy_, rx_, ry_, thick, col, rim, seed, gaps=((0.3, 1.0), (2.0, 2.6), (4.2, 5.0)), a=0.9,
                    tilt=0.0, gap_fill=True):
        rr = np.random.default_rng(seed)
        # ring band
        ct, st_ = math.cos(tilt), math.sin(tilt)
        ang_range = np.linspace(0, 2 * math.pi, 720)
        segs = []
        cur = []
        for an in ang_range:
            gap = any(g0 <= an <= g1 for g0, g1 in gaps)
            px = cx_ + math.cos(an) * rx_
            py = cy_ + math.sin(an) * ry_
            qx = cx_ + (px - cx_) * ct - (py - cy_) * st_
            qy = cy_ + (px - cx_) * st_ + (py - cy_) * ct
            if gap:
                if cur:
                    segs.append(cur); cur = []
            else:
                cur.append((qx, qy))
        if cur:
            segs.append(cur)
        for seg in segs:
            for dxo in copies(cx_, rx_ + 16):
                pts = [(x + dxo, y) for x, y in seg]
                draw_lines(dst, [pts], col, int(thick), a, False, "normal")
                # highlight arc on upper-left part
                hi = [p for p in pts if p[1] < cy_ - 2][: max(2, len(pts) // 5)]
                if len(hi) >= 2:
                    draw_lines(dst, [hi], rim, max(2, int(thick) // 2), 0.8, False, "add")
        return segs

    # rings around the central cage
    broken_ring(cx, 520, 168, 46, 16, "#1a0a14", "#ff8a3a", 1311, gaps=((0.6, 1.3), (2.7, 3.3), (4.4, 5.1)))
    broken_ring(cx, 400, 142, 38, 13, "#1c0b16", "#ffa040", 1312, gaps=((0.2, 0.9), (1.8, 2.4), (3.6, 4.4), (5.2, 5.8)))
    broken_ring(cx, 272, 112, 30, 11, "#20101a", "#ffb450", 1313, gaps=((0.9, 1.6), (2.8, 3.5), (4.7, 5.4)))
    broken_ring(cx, 160, 82, 22, 9, "#24141e", "#ffc060", 1314, gaps=((0.3, 1.4), (2.2, 3.2), (4.0, 5.0)))
    # drifting broken rings away from the centre
    broken_ring(300, 250, 86, 24, 12, "#1e0d18", "#ff7a32", 1315, gaps=((0.2, 1.1), (2.0, 2.9), (4.0, 4.9)), tilt=-0.35)
    broken_ring(990, 330, 96, 26, 12, "#1e0d18", "#ff7a32", 1316, gaps=((0.6, 1.5), (2.4, 3.1), (4.4, 5.3)), tilt=0.30)
    broken_ring(430, 574, 64, 16, 10, "#1a0a14", "#ff8a3a", 1317, gaps=((0.0, 0.9), (2.2, 3.0), (4.2, 5.2)), tilt=0.22)
    broken_ring(900, 130, 56, 14, 9, "#220f18", "#ff9a44", 1318, gaps=((0.5, 1.3), (2.6, 3.4)), tilt=-0.2)
    # tiny ring debris
    for (fx_, fy_, rx_, ry_, seed) in ((180, 420, 22, 7, 1), (760, 210, 18, 6, 2), (1180, 480, 26, 8, 3), (520, 120, 16, 5, 4),
                                        (1120, 110, 20, 6, 5), (80, 220, 18, 6, 6)):
        broken_ring(fx_, fy_, rx_, ry_, 7, "#1e0d18", "#ff8a3a", 1330 + seed, gaps=((0.4, 1.6), (3.0, 3.8)) if seed % 2 else ((1.0, 2.2), (3.6, 4.6)), tilt=0.0)

    # ---- floating rock islands (wrapped) ----------------------------------------
    def island(cx_, cy_, w_, h_, seed, col="#1a0a12"):
        rr = np.random.default_rng(seed)
        for dxo in copies(cx_, w_):
            x = cx_ + dxo
            top = [(x - w_ * 0.5, cy_ + 2)]
            for i in range(1, 8):
                u = i / 8.0
                top.append((x - w_ * 0.5 + w_ * u, cy_ - rr.uniform(2, 8)))
            top.append((x + w_ * 0.5, cy_ + 2))
            bot = [(x + w_ * 0.34, cy_ + h_ * 0.62), (x + w_ * 0.16, cy_ + h_ * 0.5), (x + w_ * 0.04, cy_ + h_ * 0.86),
                   (x - w_ * 0.1, cy_ + h_ * 0.56), (x - w_ * 0.28, cy_ + h_ * 0.72), (x - w_ * 0.44, cy_ + h_ * 0.48)]
            fill_poly(dst, top + bot, col, 0.96, False)
            # glowing rim on top
            draw_lines(dst, [[(x - w_ * 0.46, cy_ + 2), (x - w_ * 0.2, cy_ - 3), (x + w_ * 0.14, cy_ - 2), (x + w_ * 0.44, cy_ + 2)]],
                       "#ff8a3a", 3, 0.7, False, "add")
            # fissure glow
            draw_lines(dst, [[(x - w_ * 0.16, cy_ + 6), (x - w_ * 0.04, cy_ + h_ * 0.4), (x + w_ * 0.04, cy_ + h_ * 0.56)]],
                       "#ff6a22", 2, 0.75, False, "add")

    for (ix_, iy_, iw_, ih_, sd) in ((150, 330, 150, 96, 1), (330, 150, 100, 64, 2), (500, 560, 120, 76, 3),
                                      (880, 580, 130, 80, 4), (1080, 260, 160, 100, 5), (1210, 540, 90, 54, 6)):
        island(ix_, iy_, iw_, ih_, 1340 + sd)

    # ---- the colossal dying flame column in its broken cage --------------------
    col_x = 640
    # cage ribs (dark, broken) - drawn behind the flame
    ribs = []
    for k, (rxb, rxt, bend) in enumerate(((118, 64, 30), (84, 44, 22), (132, 78, 40))):
        for sx in (-1, 1):
            pts = []
            for i in range(17):
                u = i / 16.0
                y = 524 - u * 420
                w_ = rxb + (rxt - rxb) * (u ** 0.85)
                bow = math.sin(u * math.pi) * bend
                pts.append((col_x + sx * (w_ + bow * 0.4) + math.sin(u * 9 + k) * 3, y))
            ribs.append(pts)
    # top broken arches / ring fragments of the cage
    for pts in ribs:
        # broken upper ends (only lower 78%)
        cut = int(len(pts) * 0.80)
        draw_lines(dst, [pts[:cut]], "#170a12", 11, 0.95, False, "normal")
        draw_lines(dst, [pts[:cut]], "#3a1620", 5, 0.7, False, "normal")
        draw_lines(dst, [[(x - 2, y) for x, y in pts[:cut]]], "#ff7a32", 2, 0.55, False, "add")
        # hanging remnant of upper part
        draw_lines(dst, [pts[cut + 2:cut + 6]], "#170a12", 9, 0.9, False, "normal")
    # cage ring ribs (half-ellipses in perspective) at heights
    for (yy_, rx_, thick) in ((490, 128, 10), (404, 122, 9), (318, 112, 9), (236, 98, 8), (166, 84, 8)):
        pts = [(col_x + math.cos(a) * rx_, yy_ + math.sin(a) * 17) for a in np.linspace(0, 2 * math.pi, 48)]
        draw_lines(dst, [pts], "#1c0c16", thick, 0.95, False, "normal")
        draw_lines(dst, [[(p[0], p[1] - 2) for p in pts[:24]]], "#ff8a3a", 2, 0.55, False, "add")
    # spikes crowning the cage
    for (sx_, topy) in ((-70, 118), (-36, 96), (0, 76), (36, 96), (70, 118)):
        fill_poly(dst, [(col_x + sx_ - 6, topy + 40), (col_x + sx_, topy), (col_x + sx_ + 6, topy + 40)], "#1c0c16", 0.95, False)
        draw_lines(dst, [[(col_x + sx_ - 4, topy + 34), (col_x + sx_, topy + 2)]], "#ff8a3a", 2, 0.6, False, "add")

    # flame column: layered tongues rising from the base
    base_y = 528
    # outer magenta-pink aura column
    def column(tiers, seed):
        rr = np.random.default_rng(seed)
        for (scale, col, mode, alpha) in tiers:
            n = 26
            left, right = [], []
            for i in range(n + 1):
                u = i / n
                y = base_y - u * 450
                half = (66 * (1 - u * 0.86) + 8) * scale * (1 + 0.16 * math.sin(u * 13 + seed) + 0.10 * math.sin(u * 29 + seed * 2))
                cxu = col_x + math.sin(u * 5 + seed) * 12 * u
                left.append((cxu - half, y))
                right.append((cxu + half, y))
            # broken top
            tipx = col_x + math.sin(5 + seed) * 12 + rr.uniform(-6, 6)
            tipy = base_y - 450 - (30 if scale < 0.9 else 0) - rr.uniform(0, 20)
            poly = left + [(tipx, tipy)] + right[::-1]
            fill_poly(dst, poly, col, alpha, False, mode)

    column([(1.10, "#8a1a56", "add", 0.42), (1.0, "#d8342e", "add", 0.60), (0.8, "#ff5a1e", "normal", 0.92),
            (0.62, "#ff8a26", "add", 0.92), (0.45, "#ffb83e", "add", 0.92), (0.28, "#ffe27a", "add", 0.95),
            (0.13, "#fff8d8", "add", 0.95)], 1351)
    # separate flame tongues around the base
    for k in range(7):
        ang = k * 0.9
        draw_flame(dst, col_x + math.sin(ang) * 48, base_y - 4, 34, 84 + 24 * math.sin(k * 1.7), ["#b82450", "#ff5a1e", "#ffa030", "#ffe890"], seed=k)
    draw_flame(dst, col_x, base_y + 2, 120, 260, ["#d8342e", "#ff7a22", "#ffc04a", "#fff2b0"], seed=3)

    # column glow halos (stepped)
    glow(dst, col_x, 360, 340, (110, 24, 36), 0.34, steps=12, power=2.1, wrap_x=True)
    glow(dst, col_x, 330, 200, (230, 70, 36), 0.26, steps=10, power=2.0, wrap_x=True)
    glow(dst, col_x, 200, 130, (255, 130, 56), 0.26, steps=8, power=2.0, wrap_x=True)
    glow(dst, col_x, 96, 72, (255, 200, 100), 0.42, steps=7, power=2.0, wrap_x=True)

    # floating embers & sparks spiralling around the column
    rngs = np.random.default_rng(1361)
    for _ in range(420):
        ang = rngs.uniform(0, 2 * math.pi)
        rr = rngs.uniform(40, 560)
        xx = col_x + math.cos(ang) * rr * 1.25
        yy = 360 + math.sin(ang) * rr * 0.62
        if not (0 <= yy < H):
            continue
        col = rngs.choice(["#ffd27a", "#ff9a3a", "#ff6a2a", "#ffe8a8", "#e04a8a"], p=[0.3, 0.28, 0.22, 0.12, 0.08])
        a = rngs.uniform(0.35, 0.95) * (1 - 0.4 * rr / 560)
        add_pixel(dst, xx, yy, col, a, True, "add")
        if rngs.random() < 0.10:
            glow(dst, int(xx) % W, int(yy), rngs.uniform(8, 16), col, 0.35 * a, steps=4, power=2.2, wrap_x=True)
    # tiny stars / motes in the void
    star_field(dst, 150, 1362, 0, 700, ["#ffd27a", "#ff9a3a", "#ffe8c8"], 0.8, alpha=0.6)

    # subtle dark edges to frame
    vx = dx / 640.0
    vy = dy / 360.0
    vd = np.clip(np.sqrt(vx * vx + vy * vy), 0, 1.6)
    dst.rgb *= (1 - smoothstep(0.82, 1.35, vd) * 0.42)[..., None]

    im = finish(dst, os.path.join(OUT, "bg_r6_far.png"), rgba=True)
    print("  bg_r6_far.png  %.1fs" % (time.time() - t0))
    return im


def r6_near():
    t0 = time.time()
    dst = Layer(W, H)
    ys = np.arange(H, dtype=np.float32)[:, None]
    rng = np.random.default_rng(1401)
    fg = Layer(W, H)

    # ---- charred arch ribs -------------------------------------------------------
    def rib_arch(x0, x1, spring_y, apex_y, thick, seed, col="#08030a"):
        rr = np.random.default_rng(seed)
        cx = (x0 + x1) / 2
        span = x1 - x0
        h = spring_y - apex_y
        R = (h * h + (span / 2) ** 2) / (2 * h)
        n = 18
        pts_o, pts_i = [], []
        for i in range(n + 1):
            u = i / n
            x = x0 + (cx - x0) * u
            y = spring_y - math.sqrt(max(0.0, R * R - (x - (x0 + R)) ** 2))
            pts_o.append((x, y)); pts_i.append((x, y + thick * (0.6 + 0.4 * (1 - u))))
        for i in range(1, n + 1):
            u = i / n
            x = cx + (x1 - cx) * u
            y = spring_y - math.sqrt(max(0.0, R * R - (x - (x1 - R)) ** 2))
            pts_o.append((x, y)); pts_i.append((x, y + thick * (0.6 + 0.4 * u)))
        chips = []
        for k in range(2):
            u = rr.uniform(0.25, 0.75)
            px = x0 + span * u
            py = spring_y - math.sqrt(max(0.0, R * R - (px - (x0 + R)) ** 2))
            chips.append((px, py + thick * 0.4, rr.uniform(5, 10), rr.uniform(4, 8)))
        for dx in copies(cx, span / 2 + thick + 40):
            body = [(px + dx, py) for px, py in pts_o] + [(x1 + dx + 22, spring_y + 70), (x1 + dx + 34, 740)] + \
                   [(px + dx, py) for px, py in pts_i[::-1]] + [(x0 + dx - 22, spring_y + 70), (x0 + dx - 34, 740)]
            fill_poly(fg, body, col, 1.0, False)
            # horn / spur at the apex
            fill_poly(fg, [(cx + dx - 14, apex_y + 14), (cx + dx, apex_y - 34), (cx + dx + 14, apex_y + 14)], col, 1.0, False)
            # notches / broken chips
            for (px, py, rx_, ry_) in chips:
                fill_ellipse(fg, px + dx, py, rx_, ry_, col, 1.0, False)

    rib_arch(60, 360, 470, 170, 30, 1)
    rib_arch(430, 610, 520, 330, 20, 2)
    rib_arch(770, 1090, 478, 190, 32, 3)
    rib_arch(1160, 1300, 500, 300, 22, 4)
    # spine spikes along the ribs
    for (cx_, topy, count) in ((210, 170, 9), (930, 190, 9)):
        for k in range(count):
            ang = math.pi * (1 - (k + 0.5) / count)
            for dx in copies(cx_, 170):
                bx_ = cx_ + dx + math.cos(ang) * 138
                by_ = 470 - abs(math.sin(ang)) * 278 if cx_ == 210 else 478 - abs(math.sin(ang)) * 266
                fill_poly(fg, [(bx_ - 6, by_ + 6), (bx_ + math.cos(ang) * 18, by_ - 18), (bx_ + 6, by_ + 6)], "#08030a", 1.0, False)

    # ---- crystalline ash spires ----------------------------------------------------
    def ash_spire(cx, base_y, h, w, tilt, seed, wrap=True):
        rr = np.random.default_rng(seed)
        comps = [(k * w * 0.72, h * rr.uniform(0.25, 0.48), w * rr.uniform(0.3, 0.46), k * rr.uniform(0.18, 0.4)) for k in (-1, 1)]
        ca, sa = math.cos(tilt), math.sin(tilt)
        for dx in copies(cx, w * 1.7 + 26):
            x = cx + dx
            def T(px, py):
                return (x + px * ca - py * sa, base_y + px * sa + py * ca)
            body_l, body_r = T(-w / 2, 0), T(w / 2, 0)
            tip = T(w * 0.06, -h)
            mid_l, mid_r = T(-w * 0.62, -h * 0.52), T(w * 0.5, -h * 0.6)
            fill_poly(fg, [body_l, mid_l, tip, mid_r, body_r], "#241826", 1.0, False)
            fill_poly(fg, [body_l, mid_l, tip, T(0, -h * 0.42)], "#120b16", 0.92, False)
            fill_poly(fg, [T(0, -h * 0.42), tip, mid_r, T(w * 0.14, -h * 0.44)], "#6a4a6e", 0.9, False)
            # glowing ember fissure on the lit side
            draw_lines(fg, [[T(w * 0.16, -h * 0.1), T(w * 0.24, -h * 0.34), T(w * 0.14, -h * 0.56), T(w * 0.2, -h * 0.8)]],
                       "#ff8a3a", 2, 1.0, False)
            # small companion shards
            for (ox, sh, sw, st_) in comps:
                sx = x + ox
                ca2, sa2 = math.cos(st_), math.sin(st_)
                def T2(px, py):
                    return (sx + px * ca2 - py * sa2, base_y + px * sa2 + py * ca2)
                fill_poly(fg, [T2(-sw / 2, 0), T2(-sw * 0.3, -sh * 0.5), T2(sw * 0.05, -sh), T2(sw * 0.4, -sh * 0.45), T2(sw / 2, 0)], "#1c1220", 1.0, False)
                fill_poly(fg, [T2(sw * 0.05, -sh), T2(sw * 0.4, -sh * 0.45), T2(sw * 0.12, -sh * 0.3)], "#6a4a6e", 0.85, False)

    ash_spire(36, 690, 168, 40, -0.10, 1)
    ash_spire(512, 700, 136, 34, 0.06, 2)
    ash_spire(690, 704, 100, 28, -0.14, 3)
    ash_spire(1196, 694, 178, 42, 0.10, 4)
    ash_spire(664, 706, 66, 20, 0.18, 5)
    # floating shards
    for (fx_, fy_, fh_, fw_, tilt, sd) in ((450, 320, 34, 12, 0.4, 11), (250, 250, 24, 9, -0.3, 12), (1090, 300, 30, 11, 0.5, 13),
                                            (760, 380, 28, 10, -0.5, 14), (120, 420, 22, 8, 0.2, 15), (580, 240, 20, 8, -0.2, 16)):
        for dx in copies(fx_, 20):
            fill_poly(fg, [(fx_ + dx - fw_ / 2, fy_), (fx_ + dx + math.sin(tilt) * fh_ * 0.5, fy_ - fh_),
                           (fx_ + dx + fw_ / 2, fy_ - fh_ * 0.2), (fx_ + dx + fw_ * 0.1, fy_ + fh_ * 0.4)], "#1c1220", 1.0, False)
            draw_lines(fg, [[(fx_ + dx, fy_ - fh_ * 0.1), (fx_ + dx + math.sin(tilt) * fh_ * 0.45, fy_ - fh_ * 0.9)]], "#ff8a3a", 2, 0.8, False)

    # ---- charred ground crags --------------------------------------------------------
    gr = 652 + (fbm1d(W, 76, 1411, 4) - 0.5) * 34
    fg.blend("#07030a", ridge_mask(dst, gr), 1.0)
    for _ in range(26):
        bx_ = rng.uniform(0, W); bw = rng.uniform(16, 52); bh = rng.uniform(18, 64)
        by_ = 668 + rng.uniform(-10, 18)
        for dx in copies(bx_, bw):
            fill_poly(fg, [(bx_ - bw / 2 + dx, by_ + 12), (bx_ - bw * 0.16 + dx, by_ - bh * 0.62), (bx_ - bw * 0.02 + dx, by_ - bh),
                           (bx_ + bw * 0.14 + dx, by_ - bh * 0.5), (bx_ + bw * 0.3 + dx, by_ - bh * 0.8), (bx_ + bw / 2 + dx, by_ + 12)], "#07030a", 1.0, False)
    # jagged broken pillars/stumps
    for (sx_, sy_, sw_, sh_, sd) in ((300, 678, 30, 70, 1), (372, 684, 22, 44, 2), (840, 680, 28, 62, 3), (1110, 686, 24, 48, 4)):
        for dx in copies(sx_, sw_ * 2):
            fill_poly(fg, [(sx_ - sw_ / 2 + dx, sy_ + 12), (sx_ - sw_ * 0.34 + dx, sy_ - sh_ + 10), (sx_ - sw_ * 0.14 + dx, sy_ - sh_ - 6),
                           (sx_ + sw_ * 0.06 + dx, sy_ - sh_ + 8), (sx_ + sw_ * 0.3 + dx, sy_ - sh_ - 2), (sx_ + sw_ / 2 + dx, sy_ + 12)], "#07030a", 1.0, False)

    # composite fg as base
    fa = fg.a
    dst.rgb = fg.rgb.copy()
    dst.a = fa.copy()
    # rim lights: incandescent orange on top/inner edges, magenta on the other
    dst.blend("#ff943a", edge_rim(fa, 0, 2, True), 0.72, "normal")
    dst.blend("#ff5a22", edge_rim(fa, 2, 0, True), 0.60, "normal")
    dst.blend("#d8346a", edge_rim(fa, -2, 0, True), 0.55, "normal")
    # glowing fissures / inner ember light on crystal facets
    dst.blend("#ffc050", edge_rim(fa, 0, 4, True) * (edge_rim(fa, 0, 2, True) > 0.5), 0.25, "add")
    # inner heat texture on the ribs lower parts
    heat = fa * np.clip((ys - 430) / 200.0, 0, 1) * smoothstep(0.45, 0.8, value_noise(W, H, 22, 22, 1421, 2, wrap_x=True))
    dst.blend("#c83a18", heat, 0.40, "add")

    # ---- glowing ash spires + ground embers ---------------------------------------
    glow(dst, 36, 610, 130, (255, 110, 40), 0.34, steps=8, power=2.2, wrap_x=True)
    glow(dst, 512, 630, 110, (255, 110, 40), 0.30, steps=8, power=2.2, wrap_x=True)
    glow(dst, 1196, 600, 140, (230, 70, 90), 0.32, steps=8, power=2.2, wrap_x=True)
    glow(dst, 690, 650, 90, (255, 140, 50), 0.28, steps=7, power=2.2, wrap_x=True)

    # ---- floating embers / cinders in front ----------------------------------------
    rngs = np.random.default_rng(1431)
    for _ in range(180):
        xx = rngs.uniform(0, W); yy = rngs.uniform(250, 706)
        col = C(rngs.choice(["#ffd27a", "#ff9a3a", "#ff6a2a", "#ffe8a8", "#ff7ab0"]))
        a = rngs.uniform(0.4, 0.95)
        sz = rngs.random()
        add_pixel(dst, xx, yy, col, a, True, "add")
        if sz < 0.45:
            add_pixel(dst, xx + 1, yy, col, a * 0.5, True, "add")
            add_pixel(dst, xx, yy + 1, col, a * 0.5, True, "add")
        if sz < 0.3:
            glow(dst, int(xx) % W, int(yy), rngs.uniform(10, 22), col, 0.42 * a, steps=5, power=2.2, wrap_x=True)
    # ground lava-ember cracks
    for _ in range(7):
        xx = rng.uniform(0, W); yy = rng.uniform(670, 706); ln = rng.uniform(50, 120)
        pts = [(xx + ln * k / 5, yy + rng.uniform(-8, 8)) for k in range(6)]
        for dx in copies(xx, ln + 20):
            seg = [(x + dx, y) for x, y in pts]
            draw_lines(dst, [seg], "#a82a18", 5, 0.7, False, "add")
            draw_lines(dst, [seg], "#ff7a22", 3, 0.9, False, "add")
            draw_lines(dst, [seg], "#ffe080", 1, 0.85, False, "add")
            glow(dst, seg[2][0], seg[2][1], 40, (240, 100, 36), 0.36, steps=6, power=2.2, wrap_x=True)

    dst.rgb *= (1 - smoothstep(0.93, 1.0, ys / H) * 0.25)[..., None]

    im = finish(dst, os.path.join(OUT, "bg_r6_near.png"))
    print("  bg_r6_near.png  %.1fs" % (time.time() - t0))
    return im


# ----------------------------------------------------------------------------
#  Sprite atlas toolkit (tiny pixel canvas)
# ----------------------------------------------------------------------------

def pc(c, a=255):
    if isinstance(c, str):
        c = c.lstrip("#")
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)
    if len(c) == 4:
        return c
    return (c[0], c[1], c[2], a)


class Pix:
    """Small RGBA pixel canvas with hard-edged primitives (no antialiasing)."""

    def __init__(self, w=32, h=32):
        self.w, self.h = w, h
        self.a = np.zeros((h, w, 4), np.uint8)

    def px(self, x, y, c, al=255):
        x = int(round(x)); y = int(round(y))
        if 0 <= x < self.w and 0 <= y < self.h:
            if al >= 255:
                self.a[y, x] = pc(c)
            else:
                r = pc(c, al)
                src = np.array(r, np.float32); dstc = self.a[y, x].astype(np.float32)
                sa = src[3] / 255.0; da = dstc[3] / 255.0
                oa = sa + da * (1 - sa)
                if oa > 0:
                    rgb = (src[:3] * sa + dstc[:3] * da * (1 - sa)) / oa
                    self.a[y, x] = np.array([*np.clip(rgb, 0, 255), oa * 255], np.uint8)

    def rect(self, x0, y0, x1, y1, c, al=255):
        x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            for x in range(max(0, x0), min(self.w, x1 + 1)):
                if al >= 255:
                    self.a[y, x] = pc(c)
                else:
                    self.px(x, y, c, al)

    def hline(self, x0, x1, y, c, al=255):
        self.rect(x0, y, x1, y, c, al)

    def vline(self, x, y0, y1, c, al=255):
        self.rect(x, y0, x, y1, c, al)

    def line(self, x0, y0, x1, y1, c, w=1):
        x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        dx = abs(x1 - x0); dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1; sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            if w <= 1:
                self.px(x0, y0, c)
            else:
                r = w // 2
                self.rect(x0 - r, y0 - r, x0 - r + w - 1, y0 - r + w - 1, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x0 += sx
            if e2 <= dx:
                err += dx; y0 += sy

    def poly(self, pts, c, al=255):
        im = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(im).polygon([(float(x), float(y)) for x, y in pts], fill=255)
        m = np.asarray(im, np.float32) / 255.0
        cc = pc(c)
        for y in range(self.h):
            for x in range(self.w):
                if m[y, x] > 0.5:
                    if al >= 255:
                        self.a[y, x] = cc
                    else:
                        self.px(x, y, c, al)

    def ellipse(self, cx, cy, rx, ry, c, al=255, erase=False):
        for y in range(self.h):
            for x in range(self.w):
                if ((x - cx) / max(rx, 0.5)) ** 2 + ((y - cy) / max(ry, 0.5)) ** 2 <= 1.0:
                    if erase:
                        self.a[y, x] = (0, 0, 0, 0)
                    elif al >= 255:
                        self.a[y, x] = pc(c)
                    else:
                        self.px(x, y, c, al)

    def ring(self, cx, cy, rx, ry, c, al=255):
        for y in range(self.h):
            for x in range(self.w):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if 0.55 <= d <= 1.0:
                    self.px(x, y, c, al)

    def outline(self, c="#0c0a14"):
        """Add a 1px dark outline around opaque artwork."""
        alpha = self.a[..., 3] > 0
        pad = np.pad(alpha, 1, constant_values=False)
        nb = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
        edge = (~alpha) & nb
        self.a[edge] = pc(c)

    def rimlight(self, c, alpha=140, top=True, left=True):
        alpha_m = self.a[..., 3] > 0
        pad = np.pad(alpha_m, 1, constant_values=False)
        edge = np.zeros_like(alpha_m)
        if top:
            edge |= alpha_m & (~pad[:-2, 1:-1])
        if left:
            edge |= alpha_m & (~pad[1:-1, :-2])
        cc = pc(c)
        ys, xs = np.where(edge)
        for y, x in zip(ys, xs):
            self.px(x, y, cc, alpha)

    def darken_edge(self, c="#0c0a14", alpha=110, bottom=True, right=True):
        alpha_m = self.a[..., 3] > 0
        pad = np.pad(alpha_m, 1, constant_values=False)
        edge = np.zeros_like(alpha_m)
        if bottom:
            edge |= alpha_m & (~pad[2:, 1:-1])
        if right:
            edge |= alpha_m & (~pad[1:-1, 2:])
        ys, xs = np.where(edge)
        for y, x in zip(ys, xs):
            self.px(x, y, c, alpha)

    def arr(self):
        return self.a.astype(np.float32) / 255.0


# ---- shared material palettes -------------------------------------------------
OUTL = "#0c0a14"
ST_D, ST_M, ST_L, ST_H = "#262a3c", "#3e4560", "#667090", "#98a2bc"
WD_D, WD_M, WD_L, WD_H = "#33211a", "#563826", "#7e5734", "#ae7e4e"
IR_D, IR_M, IR_L, IR_H = "#1a1c28", "#323850", "#566080", "#8a96b6"
GD_D, GD_M, GD_L, GD_H = "#7a4c18", "#b67c28", "#edb84c", "#ffe488"
EM_D, EM_M, EM_L, EM_H = "#b43416", "#f06a1c", "#ffa436", "#ffe890"
BL_D, BL_M, BL_L, BL_H = "#1a347c", "#3462c4", "#7cb4ff", "#d6ecff"
CY_D, CY_M, CY_L, CY_H = "#125a68", "#229eb4", "#58dce8", "#c2fbfa"
VI_D, VI_M, VI_L, VI_H = "#36205e", "#6636a6", "#9e70dc", "#dbc0ff"
CR_D, CR_M, CR_L, CR_H = "#561420", "#8a2230", "#c03a44", "#e8746c"
BN_D, BN_M, BN_L, BN_H = "#665e4e", "#9a9078", "#c8bc9c", "#efe5c8"
MO_D, MO_M, MO_L = "#203a28", "#3c6040", "#689258"
TL_D, TL_M, TL_L, TL_H = "#12665a", "#229e86", "#50d4b2", "#b4ffe0"
BZ_D, BZ_M, BZ_L, BZ_H = "#583818", "#8c5c26", "#c08a38", "#ecc468"
GL_D, GL_M, GL_L = "#162a40", "#2a4e6a", "#4a7890"


# ---- 32 props ------------------------------------------------------------------

def prop_chest_closed(p):
    p.rect(5, 15, 26, 27, WD_D)
    p.rect(6, 16, 25, 26, WD_M)
    for yy in (19, 23):
        p.hline(6, 25, yy, WD_D)
        p.hline(6, 25, yy + 1, "#6a462c")
    p.poly([(4, 15), (6, 9), (10, 7), (21, 7), (25, 9), (27, 15)], WD_D)
    p.poly([(6, 14), (8, 10), (11, 8), (20, 8), (23, 10), (25, 14)], WD_M)
    p.hline(11, 15, 9, WD_L); p.hline(11, 14, 10, WD_H)
    p.rect(8, 8, 10, 27, IR_M); p.vline(8, 9, 26, IR_L)
    p.rect(21, 8, 23, 27, IR_M); p.vline(21, 9, 26, IR_L)
    p.rect(5, 25, 26, 27, IR_D); p.hline(5, 26, 25, IR_M)
    p.rect(8, 8, 10, 9, IR_H); p.rect(21, 8, 23, 9, IR_H)
    p.rect(14, 13, 17, 19, GD_M); p.rect(15, 14, 16, 16, GD_H); p.px(15, 17, OUTL); p.px(16, 18, OUTL)
    p.rect(13, 13, 18, 13, GD_L)
    p.px(24, 10, GD_H); p.px(25, 9, GD_H); p.px(25, 11, GD_L); p.px(23, 9, GD_L)
    p.outline(); p.rimlight("#d8c0a0", 120)

def prop_chest_open(p):
    # open lid tilted back
    p.poly([(6, 17), (8, 5), (13, 3), (23, 3), (26, 6), (26, 17)], WD_D)
    p.poly([(8, 15), (10, 6), (14, 5), (22, 5), (24, 7), (24, 15)], "#3a2418")
    p.rect(10, 7, 12, 16, IR_M); p.rect(21, 7, 23, 16, IR_M)
    p.poly([(8, 5), (13, 3), (23, 3), (26, 6), (24, 7), (13, 5)], WD_M)
    p.hline(11, 20, 4, WD_L)
    # body
    p.rect(5, 17, 26, 27, WD_D)
    p.rect(6, 18, 25, 26, WD_M)
    p.rect(8, 17, 10, 27, IR_M); p.rect(21, 17, 23, 27, IR_M)
    p.rect(5, 25, 26, 27, IR_D); p.hline(5, 26, 25, IR_M)
    # glowing interior
    p.rect(11, 16, 20, 18, GD_M); p.rect(12, 16, 19, 17, GD_H)
    p.rect(13, 15, 18, 16, GD_L)
    p.rect(9, 16, 10, 18, GD_D); p.rect(21, 16, 22, 18, GD_D)
    # glow rays + coins
    p.px(15, 14, GD_H); p.px(16, 13, GD_H); p.px(13, 13, GD_L); p.px(18, 12, GD_L); p.px(15, 11, GD_L)
    p.rect(14, 18, 17, 19, GD_M); p.px(15, 18, GD_H)
    p.rect(14, 20, 17, 23, GD_M); p.rect(15, 21, 16, 22, OUTL)
    p.px(24, 6, GD_H); p.px(25, 5, GD_H); p.px(23, 5, GD_L)
    p.outline(); p.rimlight("#d8c0a0", 120)

def prop_checkpoint_unlit(p):
    p.rect(4, 27, 27, 29, ST_D); p.hline(4, 27, 27, ST_M)
    p.rect(7, 24, 24, 26, ST_D); p.hline(7, 24, 24, ST_L)
    p.rect(11, 13, 20, 24, ST_M); p.vline(11, 14, 23, ST_L); p.vline(20, 14, 23, ST_D)
    p.rect(9, 20, 22, 23, ST_D); p.hline(9, 22, 20, ST_L)
    # pedestal runes (dim)
    p.px(14, 16, "#3a5a7a"); p.px(15, 17, "#3a5a7a"); p.px(17, 17, "#3a5a7a"); p.px(16, 19, "#3a5a7a")
    p.px(15, 22, "#3a5a7a"); p.px(17, 22, "#3a5a7a")
    # bowl
    p.poly([(6, 8), (25, 8), (22, 13), (16, 15), (10, 13)], ST_M)
    p.poly([(9, 9), (22, 9), (20, 12), (16, 13), (12, 12)], ST_D)
    p.rect(5, 7, 26, 8, ST_L); p.hline(5, 26, 7, ST_H)
    p.px(8, 9, ST_L); p.px(11, 11, ST_L)
    p.outline()

def prop_checkpoint_lit(p):
    prop_checkpoint_unlit(p)
    # overwrite bowl top with blue-white flame
    p.rect(9, 7, 22, 8, BL_D)
    p.poly([(16, 1), (19, 5), (22, 8), (18, 10), (14, 10), (10, 8), (12, 5)], BL_M)
    p.poly([(16, 2), (18, 5), (19, 8), (16, 10), (13, 8), (14, 5)], BL_L)
    p.poly([(16, 4), (17, 6), (17, 9), (16, 10), (15, 8), (15, 6)], BL_H)
    p.px(16, 0, BL_L); p.px(12, 4, BL_L); p.px(21, 4, BL_M)
    p.px(8, 5, BL_L); p.px(24, 6, BL_M); p.px(23, 3, BL_L); p.px(10, 2, BL_M)
    p.outline(); p.rimlight("#e0f4ff", 160)

def prop_waystone(p):
    p.poly([(10, 28), (9, 12), (11, 5), (15, 2), (20, 4), (22, 11), (22, 28)], ST_D)
    p.poly([(11, 27), (11, 12), (12, 6), (15, 4), (18, 5), (19, 11), (19, 27)], ST_M)
    p.poly([(12, 22), (12, 11), (13, 7), (14, 6), (14, 20)], ST_L)
    p.poly([(15, 4), (18, 5), (19, 11), (19, 14), (17, 10), (15, 7)], "#4c5674")
    # glowing runes
    runes = [(15, 8, 17, 8), (16, 8, 16, 13), (14, 11, 18, 11), (15, 14, 15, 19), (17, 14, 15, 17), (17, 17, 15, 20),
             (13, 21, 17, 21), (15, 22, 15, 25)]
    for (x0, y0, x1, y1) in runes:
        p.line(x0, y0, x1, y1, CY_L)
        if (x0 + y0) % 2 == 0:
            p.px(x0, y0, CY_H)
    p.px(16, 11, CY_H); p.px(15, 16, CY_H); p.px(15, 22, CY_H)
    # moss at the base
    p.poly([(9, 28), (10, 24), (13, 24), (14, 27), (17, 28)], MO_M)
    p.px(11, 25, MO_L); p.px(12, 26, MO_L); p.px(15, 26, MO_D)
    p.px(20, 25, MO_M); p.px(19, 27, MO_M)
    p.outline(); p.rimlight("#b0bce0", 130)

def prop_portal(p):
    # base steps
    p.rect(3, 27, 28, 29, ST_D); p.hline(3, 28, 27, ST_L)
    p.rect(6, 24, 25, 26, ST_D); p.hline(6, 25, 24, ST_M)
    # ornate arch pillars
    p.rect(6, 8, 10, 26, ST_M); p.vline(6, 9, 25, ST_L); p.vline(10, 10, 25, ST_D)
    p.rect(21, 8, 25, 26, ST_M); p.vline(21, 9, 25, ST_D); p.vline(25, 9, 25, ST_L)
    p.rect(4, 22, 12, 24, ST_D); p.hline(4, 12, 22, ST_L)
    p.rect(19, 22, 27, 24, ST_D); p.hline(19, 27, 22, ST_L)
    p.poly([(6, 8), (4, 4), (8, 6), (9, 1), (11, 6), (16, 2), (21, 6), (23, 1), (24, 6), (28, 4), (25, 8)], ST_M)
    p.poly([(9, 7), (12, 4), (16, 3), (20, 4), (22, 7)], ST_L)
    # rift (glowing)
    p.ellipse(16, 16, 5.5, 9, VI_D)
    p.ellipse(16, 16, 4.5, 8, VI_M)
    p.ellipse(16, 16, 3.2, 6.5, BL_M)
    p.ellipse(16, 15, 2.0, 4.5, BL_L)
    p.ellipse(16, 14, 1.0, 2.5, BL_H)
    p.px(13, 10, VI_H); p.px(19, 12, VI_L); p.px(14, 21, VI_L); p.px(18, 20, BL_H)
    p.px(12, 6, GD_L); p.px(20, 6, GD_L); p.px(16, 0, GD_H)
    # gem on capital
    p.rect(15, 5, 17, 7, GD_M); p.px(16, 5, GD_H)
    p.outline(); p.rimlight("#c8c0ec", 140)

def prop_altar(p):
    p.rect(4, 28, 27, 29, ST_D); p.hline(4, 27, 28, ST_M)
    p.rect(7, 20, 24, 27, ST_M); p.vline(7, 21, 26, ST_L); p.vline(24, 21, 26, ST_D)
    p.rect(5, 17, 26, 20, ST_L); p.hline(5, 26, 17, ST_H); p.hline(5, 26, 20, ST_D)
    # carved front panels
    p.rect(10, 22, 15, 25, ST_D); p.rect(16, 22, 21, 25, ST_D)
    p.px(12, 23, GD_M); p.px(13, 24, GD_M); p.px(18, 23, GD_M); p.px(19, 24, GD_M)
    # cloth runner
    p.rect(13, 18, 18, 25, CR_M); p.vline(13, 18, 25, CR_L); p.hline(13, 18, 24, GD_M)
    p.px(15, 20, GD_H); p.px(16, 21, GD_H); p.px(15, 22, GD_L)
    # candles
    for (cx, ch) in ((8, 9), (23, 8)):
        p.rect(cx, 17 - ch, cx + 1, 16, "#d8ccb0"); p.px(cx, 17 - ch, "#f4ecd0")
        p.px(cx, 16 - ch, GD_M); p.px(cx, 15 - ch, EM_L); p.px(cx, 14 - ch, EM_H)
        p.px(cx - 1, 16 - ch, EM_M); p.px(cx + 1, 16 - ch, EM_M)
    # chalice
    p.rect(15, 13, 17, 15, GD_M); p.px(16, 14, GD_L); p.rect(15, 12, 17, 12, GD_H); p.vline(16, 15, 16, GD_D)
    p.outline(); p.rimlight("#c8d0f0", 140)

def prop_sign(p):
    p.rect(15, 10, 17, 29, WD_D); p.vline(15, 11, 28, WD_M); p.vline(17, 12, 28, "#2a1a14")
    p.rect(14, 28, 18, 29, WD_D)
    p.poly([(4, 5), (26, 5), (29, 9), (26, 13), (4, 13)], WD_D)
    p.poly([(5, 6), (25, 6), (27, 9), (25, 12), (5, 12)], WD_M)
    p.hline(6, 25, 6, WD_L); p.hline(6, 24, 7, WD_H)
    p.hline(6, 25, 12, "#3a2418"); p.hline(7, 22, 9, WD_D)
    # painted arrow / rune marks
    p.line(9, 9, 16, 9, WD_H); p.px(16, 8, WD_L); p.px(16, 10, WD_L); p.px(17, 9, WD_H)
    p.px(21, 9, WD_L); p.px(23, 9, WD_L)
    # nails
    p.px(6, 7, IR_H); p.px(24, 7, IR_H); p.px(25, 10, IR_M)
    p.outline(); p.rimlight("#c8a078", 120)

def prop_torch(p):
    # wall bracket
    p.rect(13, 27, 18, 29, IR_D); p.hline(13, 18, 27, IR_M)
    p.line(15, 27, 15, 22, IR_M, 2); p.line(15, 23, 12, 19, IR_L); p.px(17, 26, IR_L)
    # handle
    p.rect(13, 15, 17, 22, WD_D); p.vline(13, 16, 21, WD_M); p.vline(17, 16, 21, "#2a1a12")
    p.rect(12, 15, 18, 16, IR_M); p.hline(12, 18, 15, IR_L)
    # bowl
    p.poly([(10, 10), (21, 10), (19, 15), (12, 15)], IR_M); p.hline(10, 21, 10, IR_L); p.px(11, 11, IR_H)
    # flame
    p.poly([(15, 1), (18, 5), (20, 9), (17, 12), (14, 12), (11, 9), (13, 5)], EM_M)
    p.poly([(15, 3), (17, 6), (18, 9), (16, 11), (14, 11), (13, 9), (14, 6)], EM_L)
    p.poly([(15, 6), (16, 8), (16, 10), (15, 11), (14, 10), (14, 8)], EM_H)
    p.px(11, 7, EM_L); p.px(19, 6, EM_M); p.px(16, 0, EM_L); p.px(10, 3, EM_D); p.px(21, 4, EM_D)
    p.px(8, 5, EM_M); p.px(22, 8, EM_M)
    p.outline(); p.rimlight("#ffd0a0", 120)

def prop_banner_red(p):
    p.rect(3, 3, 28, 5, WD_D); p.hline(3, 28, 3, WD_L)
    p.rect(2, 2, 4, 6, GD_M); p.rect(27, 2, 29, 6, GD_M); p.px(3, 3, GD_H); p.px(28, 3, GD_H)
    # cloth
    p.poly([(8, 5), (23, 5), (23, 22), (21, 26), (19, 22), (17, 27), (15, 22), (13, 27), (11, 22), (9, 26), (8, 22)], CR_D)
    p.poly([(9, 6), (17, 6), (17, 23), (15, 21), (13, 26), (11, 21), (9, 25)], CR_M)
    p.poly([(18, 6), (22, 6), (22, 21), (20, 25), (18, 21)], CR_D)
    p.vline(13, 8, 22, "#6a1a26"); p.vline(14, 8, 21, CR_L)
    p.hline(9, 22, 6, CR_L)
    # gold trim & emblem
    p.hline(9, 22, 7, GD_M); p.px(9, 8, GD_L); p.px(22, 8, GD_L)
    p.poly([(15, 10), (18, 14), (15, 19), (12, 14)], GD_M)
    p.poly([(15, 12), (16, 14), (15, 17), (14, 14)], GD_H)
    p.px(15, 20, GD_L); p.px(15, 21, GD_M)
    p.outline(); p.rimlight("#f0a090", 110)

def prop_statue_knight(p):
    # plinth
    p.rect(4, 27, 27, 29, ST_D); p.hline(4, 27, 27, ST_L)
    p.rect(7, 24, 24, 26, ST_M); p.hline(7, 24, 24, ST_L)
    # legs / body
    p.rect(11, 18, 14, 24, ST_D); p.rect(17, 18, 20, 24, ST_D)
    p.vline(12, 19, 23, ST_M); p.vline(18, 19, 23, ST_M)
    p.poly([(9, 10), (13, 8), (18, 8), (22, 10), (22, 18), (19, 19), (16, 18), (12, 19), (9, 18)], ST_M)
    p.poly([(11, 11), (14, 9), (18, 9), (20, 11), (19, 16), (16, 17), (12, 16)], ST_L)
    p.poly([(13, 12), (16, 11), (18, 13), (17, 16), (14, 16)], ST_M)
    # pauldrons
    p.ellipse(9, 11, 3, 2.5, ST_L); p.ellipse(22, 11, 3, 2.5, ST_M)
    p.px(8, 10, ST_H); p.px(10, 11, ST_H)
    # helmet
    p.rect(13, 4, 18, 8, ST_L); p.rect(14, 5, 17, 8, ST_M)
    p.hline(14, 17, 7, ST_D); p.vline(15, 5, 6, ST_H); p.px(13, 4, ST_H)
    p.poly([(14, 3), (16, 1), (18, 3), (18, 4), (14, 4)], ST_M); p.px(16, 2, ST_H)
    # plumed crest
    p.px(16, 0, "#6a7694"); p.px(17, 1, "#6a7694")
    # shield (left) and sword (right)
    p.poly([(4, 12), (9, 12), (9, 18), (6, 22), (4, 18)], ST_D)
    p.poly([(5, 13), (8, 13), (8, 17), (6, 20), (5, 17)], GD_D)
    p.line(6, 14, 6, 19, GD_M); p.line(5, 15, 7, 15, GD_L)
    p.line(21, 10, 25, 20, ST_L); p.px(22, 10, ST_H); p.line(24, 21, 27, 22, ST_M); p.line(20, 14, 25, 13, ST_M)
    # weathering: cracks & moss
    p.px(15, 13, ST_D); p.px(15, 14, ST_D); p.px(16, 15, ST_D); p.px(12, 20, ST_D); p.px(19, 21, ST_D)
    p.px(8, 25, MO_M); p.px(9, 25, MO_L); p.px(23, 25, MO_M); p.px(11, 19, MO_M); p.px(21, 16, MO_M)
    p.outline(); p.rimlight("#d4dcf4", 120)

def prop_tombstone(p):
    p.poly([(7, 28), (7, 11), (9, 7), (12, 5), (17, 5), (21, 7), (24, 11), (24, 28)], ST_D)
    p.poly([(9, 27), (9, 11), (11, 8), (13, 7), (17, 7), (20, 8), (22, 11), (22, 27)], ST_M)
    p.poly([(10, 26), (10, 11), (12, 8), (13, 8), (13, 26)], ST_L)
    p.poly([(18, 7), (20, 8), (22, 11), (22, 26), (19, 26), (19, 10)], "#4c5674")
    # carved cross
    p.rect(15, 11, 16, 21, ST_D); p.rect(12, 14, 19, 15, ST_D)
    p.vline(17, 11, 20, ST_L); p.vline(15, 12, 13, ST_L); p.hline(13, 14, 14, ST_L)
    p.px(15, 11, ST_H)
    # cracks + moss
    p.px(11, 16, ST_D); p.px(11, 17, ST_D); p.px(12, 18, ST_D); p.px(20, 22, ST_D); p.px(19, 23, ST_D)
    p.poly([(7, 28), (8, 25), (11, 25), (13, 27), (18, 28)], MO_M); p.px(9, 26, MO_L); p.px(10, 25, MO_L)
    p.px(21, 26, MO_M); p.px(22, 27, MO_L)
    p.outline(); p.rimlight("#c8d0ec", 130)

def prop_crystal_cluster(p):
    COLS = [(CY_D, CY_M, CY_L, CY_H, 1.0)]
    # back shards
    for (bx, by, bw, bh, tilt, cd, cm, cl) in ((11, 28, 6, 17, -0.35, CY_D, CY_M, CY_L),
                                                (21, 28, 6, 15, 0.35, CY_D, CY_M, CY_L),
                                                (16, 28, 7, 20, 0.05, CY_D, CY_M, CY_L)):
        p.poly([(bx - bw / 2, by), (bx + math.sin(tilt) * bh * 0.4 - bw * 0.3, by - bh * 0.55),
                (bx + math.sin(tilt) * bh, by - bh), (bx + math.sin(tilt) * bh * 0.4 + bw * 0.3, by - bh * 0.55), (bx + bw / 2, by)], cd)
        p.poly([(bx + math.sin(tilt) * bh, by - bh), (bx + math.sin(tilt) * bh * 0.4 + bw * 0.3, by - bh * 0.55),
                (bx + bw / 2, by), (bx + 1, by)], cm)
        p.line(bx + math.sin(tilt) * bh, by - bh, bx + 1, by, cl)
    # front crystals
    for (bx, by, bw, bh, tilt, cd, cm, cl) in ((8, 29, 6, 11, -0.5, CY_M, CY_L, CY_H),
                                                (24, 29, 6, 10, 0.5, CY_M, CY_L, CY_H),
                                                (13, 29, 5, 9, -0.2, CY_D, CY_M, CY_L),
                                                (19, 29, 5, 8, 0.2, CY_D, CY_M, CY_L)):
        p.poly([(bx - bw / 2, by), (bx + math.sin(tilt) * bh * 0.4 - bw * 0.3, by - bh * 0.55),
                (bx + math.sin(tilt) * bh, by - bh), (bx + math.sin(tilt) * bh * 0.4 + bw * 0.3, by - bh * 0.55), (bx + bw / 2, by)], cm if "L" in cl else cd)
        p.poly([(bx + math.sin(tilt) * bh, by - bh), (bx + math.sin(tilt) * bh * 0.4 + bw * 0.3, by - bh * 0.55),
                (bx + bw / 2, by), (bx + 1, by)], cl)
    # base rocks
    p.poly([(5, 29), (8, 26), (12, 27), (16, 25), (21, 27), (25, 26), (27, 29)], "#243a48")
    p.hline(7, 13, 27, "#3a5a68"); p.hline(18, 24, 26, "#3a5a68")
    # sparkles
    p.px(10, 6, CY_H); p.px(22, 9, CY_H); p.px(16, 3, "#ffffff"); p.px(25, 17, CY_L); p.px(6, 17, CY_L)
    p.outline(); p.rimlight("#e0ffff", 150)

def prop_mushroom_glow(p):
    # big mushroom
    p.rect(14, 17, 17, 28, "#c8d8c8"); p.vline(14, 18, 27, "#e8f4e0"); p.vline(17, 18, 27, "#8aa898")
    p.poly([(6, 15), (8, 10), (12, 9), (16, 8), (21, 9), (25, 11), (26, 15), (21, 17), (11, 17)], TL_D)
    p.poly([(8, 14), (9, 10), (13, 9), (16, 9), (15, 12), (12, 15)], TL_M)
    p.poly([(10, 12), (12, 10), (15, 10), (13, 12)], TL_L)
    p.poly([(7, 15), (25, 15), (23, 17), (9, 17)], "#0f4a44")
    p.px(11, 12, TL_H); p.px(14, 11, TL_H); p.px(19, 12, TL_L); p.px(22, 13, TL_H); p.px(17, 14, TL_L)
    # underside gills
    p.px(12, 17, "#1a6a60"); p.px(15, 18, "#1a6a60"); p.px(19, 17, "#1a6a60")
    # small mushrooms
    for (sx, sy, sw) in ((6, 22, 5), (24, 21, 6)):
        p.rect(sx, sy, sx + 1, 28, "#b8c8b8")
        p.poly([(sx - sw, sy), (sx - 1, sy - 4), (sx + 2, sy - 4), (sx + sw, sy), (sx + 1, sy + 2)], TL_M)
        p.poly([(sx - sw + 2, sy - 1), (sx - 1, sy - 4), (sx, sy - 2)], TL_L)
        p.px(sx - 1, sy - 1, TL_H); p.px(sx + 2, sy, TL_L)
    # grass / moss base
    p.px(8, 29, MO_M); p.px(10, 28, MO_L); p.px(22, 28, MO_M); p.px(25, 29, MO_M); p.px(13, 29, MO_D); p.px(20, 29, MO_D)
    p.px(10, 22, TL_L); p.px(27, 19, TL_L); p.px(4, 19, TL_L); p.px(18, 4, TL_H); p.px(8, 6, TL_L)
    p.outline(); p.rimlight("#e4fff4", 150)

def prop_hanging_roots(p):
    # top anchor root mass
    p.rect(4, 0, 27, 3, "#2c1e16"); p.hline(5, 26, 0, "#4a3222"); p.hline(6, 22, 1, "#3c2a1e")
    # thick main roots hanging down, curling
    roots = [
        ([(7, 3), (6, 9), (9, 15), (7, 21), (9, 27), (7, 30)], 3, WD_M, WD_L),
        ([(12, 3), (13, 8), (11, 14), (13, 19), (12, 25)], 3, "#4a3a24", "#7a6238"),
        ([(17, 3), (16, 9), (19, 14), (17, 20), (19, 26), (18, 30)], 3, "#2e3820", "#5a6a36"),
        ([(22, 3), (23, 8), (21, 13), (23, 18), (22, 23)], 2, WD_M, WD_L),
        ([(25, 3), (26, 7), (24, 11), (26, 15)], 2, "#3a4a26", "#6e8a44"),
        ([(4, 3), (3, 7), (5, 11), (4, 15)], 2, "#2e3820", "#5a6a36"),
    ]
    for pts, w, c, hi in roots:
        for i in range(len(pts) - 1):
            p.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], c, w)
        for (x, y) in pts:
            p.px(x, y, hi)
    # small leaves & tendrils
    for (lx, ly) in ((9, 15), (16, 9), (21, 13), (11, 14), (19, 20), (3, 7), (24, 11)):
        p.px(lx + 2, ly, "#6e8a44"); p.px(lx + 3, ly + 1, "#8aa64e"); p.px(lx - 1, ly + 2, "#4a5e30")
    p.px(12, 28, "#6e8a44"); p.px(23, 25, "#8aa64e"); p.px(6, 17, "#4a5e30")
    p.outline(); p.rimlight("#b8a078", 100)

def prop_chain_hanging(p):
    p.rect(12, 0, 19, 2, IR_M); p.hline(12, 19, 0, IR_L); p.hline(13, 18, 2, IR_D)
    # links alternate vertical oval / side-on bar
    links = [(15, 6, "v"), (15, 11, "h"), (15, 16, "v"), (15, 21, "h"), (15, 25, "v")]
    for (cx, cy, kind) in links:
        if kind == "v":
            p.ring(cx, cy, 2.6, 3.6, IR_M)
            p.px(cx - 2, cy - 2, IR_H); p.px(cx - 1, cy - 1, IR_L); p.px(cx + 2, cy + 2, IR_L)
        else:
            p.rect(cx - 3, cy - 1, cx + 3, cy + 1, IR_M); p.hline(cx - 3, cx + 3, cy - 1, IR_L); p.px(cx + 3, cy + 1, IR_H)
    # hook at the bottom
    p.line(15, 28, 15, 30, IR_M, 2)
    p.line(15, 30, 18, 28, IR_L, 2); p.px(18, 27, IR_H); p.px(14, 29, IR_L)
    p.outline(); p.rimlight("#c8d4f0", 130)

def prop_stained_glass_window(p):
    # stone frame (pointed arch)
    p.poly([(6, 30), (6, 12), (8, 7), (16, 1), (24, 7), (26, 12), (26, 30)], ST_D)
    p.poly([(8, 29), (8, 12), (10, 8), (16, 3), (22, 8), (24, 12), (24, 29)], OUTL)
    p.hline(8, 24, 29, ST_M); p.hline(7, 25, 28, ST_L)
    # glass panes
    cols = ["#e05aa8", "#3fa8e8", "#ffc04a", "#8a5ae0", "#3fa8e8", "#e05aa8"]
    idx = 0
    for row in range(6):
        y0 = 5 + row * 4
        for col_i in range(2):
            if row == 0:
                xa, xb = 13 + col_i * 3, 16 + col_i * 3
            else:
                wdt = 5 if row < 2 else 7
                xa = 10 - (0 if row < 2 else 0) + col_i * (9 if row < 2 else 7)
                xb = xa + (7 if row < 2 else 6)
            xa = max(9, xa); xb = min(23, xb)
            if row == 0:
                xa = 13 + col_i * 4; xb = xa + 3
            c = cols[idx % len(cols)]; idx += 1
            p.rect(xa, y0, xb, y0 + 3, c)
            p.hline(xa, min(xb, xa + 2), y0, "#fff0c0" if (row + col_i) % 2 == 0 else c)
            p.px(xb, y0 + 3, "#1a1428")
    # lead lines
    p.vline(15, 5, 28, OUTL); p.vline(16, 5, 28, OUTL)
    for yy in (9, 13, 17, 21, 25):
        p.hline(9, 23, yy, OUTL)
    # roundel at top
    p.poly([(12, 7), (16, 4), (20, 7), (16, 10)], "#ffe488"); p.px(16, 7, "#ffffff")
    # broken/missing pane (dark) and glow specks
    p.rect(10, 21, 14, 24, OUTL); p.px(11, 22, "#2a2050")
    p.px(5, 16, "#e0f0ff"); p.px(27, 20, "#ffe8a0"); p.px(28, 15, "#e0f0ff"); p.px(4, 10, "#ffd0e8"); p.px(26, 8, "#ffe8a0")
    p.outline(); p.rimlight("#d0d8f4", 120)

def prop_bell(p):
    # crown loop
    p.rect(14, 2, 17, 5, BZ_M); p.rect(15, 1, 16, 5, BZ_L); p.px(15, 2, BZ_H)
    p.rect(12, 5, 19, 6, BZ_M); p.hline(12, 19, 5, BZ_L)
    # bell body
    p.poly([(11, 7), (9, 12), (7, 19), (5, 24), (26, 24), (24, 19), (22, 12), (20, 7)], BZ_D)
    p.poly([(12, 8), (11, 12), (10, 18), (9, 23), (16, 23), (16, 8)], BZ_M)
    p.poly([(13, 9), (12, 13), (12, 17), (14, 17), (14, 9)], BZ_L)
    p.line(19, 8, 22, 18, BZ_L, 1); p.px(20, 9, BZ_H); p.px(21, 11, BZ_H); p.px(22, 13, BZ_L)
    # decorative bands
    p.hline(8, 23, 12, BZ_D); p.hline(9, 22, 13, BZ_L)
    p.hline(6, 25, 20, BZ_D); p.hline(6, 25, 21, BZ_L); p.px(7, 21, BZ_H); p.px(8, 21, BZ_H)
    p.rect(4, 23, 27, 25, BZ_M); p.hline(4, 27, 24, BZ_L); p.hline(5, 26, 25, BZ_D)
    # clapper
    p.rect(15, 26, 16, 28, BZ_D); p.ellipse(15.5, 29, 2.2, 1.8, BZ_M); p.px(15, 29, BZ_L)
    # cracks
    p.px(12, 16, BZ_D); p.px(13, 17, BZ_D); p.px(13, 18, OUTL)
    p.outline(); p.rimlight("#ffe8b0", 140)

def prop_dead_tree(p):
    # trunk
    p.poly([(14, 30), (13, 22), (15, 14), (19, 10), (21, 14), (18, 16), (17, 23), (19, 30)], "#221a1c")
    p.poly([(15, 30), (14, 22), (16, 15), (18, 12), (18, 16), (16, 22), (17, 30)], "#3a2a26")
    p.line(16, 28, 16, 18, "#54403a"); p.line(17, 14, 19, 11, "#54403a")
    # main canopy mass
    p.poly([(4, 12), (6, 7), (11, 6), (14, 3), (20, 2), (25, 5), (28, 9), (26, 13), (22, 12), (18, 10), (13, 12), (9, 11), (6, 14)], "#172822")
    p.poly([(6, 8), (11, 7), (14, 4), (20, 3), (24, 5), (20, 6), (15, 6), (11, 9), (7, 10)], "#24403a")
    p.px(16, 4, "#345a4a"); p.px(20, 4, "#2e5044"); p.px(11, 7, "#2e5044")
    # hanging willow strands
    for (sx, sy, ln) in ((5, 12, 13), (7, 13, 17), (9, 11, 12), (11, 12, 18), (13, 12, 11), (20, 11, 12), (22, 12, 16),
                         (24, 13, 12), (26, 12, 8), (17, 10, 9)):
        pts = [(sx, sy), (sx - 1, sy + ln * 0.4), (sx + 1, sy + ln * 0.75), (sx - 1, min(29, sy + ln))]
        for i in range(len(pts) - 1):
            p.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], "#16261f" if ln > 11 else "#2e5044")
        p.px(pts[-1][0], min(29, pts[-1][1]), "#3e6a54")
    # roots
    p.line(13, 28, 9, 30, "#221a1c", 2); p.line(18, 28, 23, 30, "#221a1c", 2)
    p.px(10, 30, "#3a2a26"); p.px(22, 30, "#3a2a26")
    p.outline("#0a1414"); p.rimlight("#4a7a64", 100)

def prop_broken_pillar(p):
    # base plinth
    p.rect(4, 27, 27, 29, ST_D); p.hline(4, 27, 27, ST_L); p.hline(6, 25, 29, ST_D)
    p.rect(6, 24, 25, 26, ST_M); p.hline(6, 25, 24, ST_L)
    # shaft with jagged broken top
    p.poly([(9, 24), (9, 12), (11, 8), (13, 5), (15, 10), (17, 4), (19, 9), (21, 6), (23, 12), (23, 24)], ST_M)
    p.poly([(10, 23), (10, 12), (12, 8), (13, 7), (13, 23)], ST_L)
    p.poly([(14, 11), (15, 9), (17, 5), (17, 10), (16, 23), (14, 23)], ST_D)
    p.poly([(19, 10), (21, 7), (22, 12), (22, 23), (19, 23)], "#4c5674")
    # flutes
    p.vline(12, 10, 23, ST_D); p.vline(16, 11, 23, ST_D); p.vline(18, 11, 23, ST_L); p.vline(21, 11, 23, ST_D)
    p.vline(14, 10, 23, ST_H)
    # crack + fallen chips
    p.px(11, 17, ST_D); p.px(12, 18, ST_D); p.px(12, 19, ST_D); p.px(17, 20, ST_D); p.px(18, 21, ST_L)
    p.poly([(24, 26), (26, 24), (28, 27), (28, 29), (24, 29)], ST_D); p.hline(25, 27, 25, ST_L)
    p.poly([(1, 27), (3, 25), (5, 28), (4, 29), (1, 29)], ST_M); p.px(3, 26, ST_H)
    # moss
    p.px(9, 22, MO_M); p.px(8, 24, MO_M); p.px(10, 25, MO_L); p.px(23, 22, MO_M); p.px(22, 25, MO_M)
    p.outline(); p.rimlight("#ccd6f4", 130)

def prop_urn(p):
    # foot
    p.rect(12, 28, 20, 29, ST_D); p.hline(12, 20, 28, ST_L)
    p.rect(14, 26, 18, 27, ST_D)
    # body
    p.ellipse(16, 18, 8, 9, "#5a3a2a")
    p.ellipse(15, 17, 5.5, 7, "#7e5236")
    p.ellipse(13, 15, 2.2, 3.5, "#a8744a")
    p.poly([(9, 19), (23, 19), (21, 25), (11, 25)], "#3e281e")
    p.ellipse(16, 24, 5.5, 3, "#6a4630")
    # neck & rim
    p.rect(12, 8, 20, 11, "#5a3a2a"); p.vline(12, 8, 11, "#7e5236"); p.vline(19, 9, 11, "#3e281e")
    p.rect(10, 6, 22, 8, "#8a5a38"); p.hline(10, 22, 6, "#c08a58"); p.hline(11, 21, 8, "#3e281e")
    p.hline(13, 19, 7, "#3a241a")
    # handles
    p.ring(9, 13, 3.5, 4, "#6a4630"); p.ring(23, 13, 3.5, 4, "#6a4630")
    p.px(6, 11, "#a8744a"); p.px(25, 12, "#8a5a38"); p.px(9, 16, "#3e281e"); p.px(23, 16, "#3e281e")
    # decorative band
    p.hline(9, 23, 16, GD_D); p.px(11, 15, GD_M); p.px(14, 16, GD_M); p.px(17, 15, GD_M); p.px(20, 16, GD_L); p.px(13, 17, GD_M); p.px(19, 17, GD_M)
    p.px(18, 11, "#c08a58"); p.px(14, 23, "#5a3a2a"); p.px(16, 25, "#4a3024")
    p.outline(); p.rimlight("#e8b888", 130)

def prop_skull_pile(p):
    # back skulls
    for (sx, sy, sc) in ((10, 15, 0.85), (21, 14, 0.9), (16, 7, 0.8)):
        p.ellipse(sx, sy, 5.5 * sc, 5 * sc, BN_M)
        p.ellipse(sx - 1.2, sy - 1.2, 3 * sc, 2.8 * sc, BN_L)
        p.rect(sx - 2.5 * sc, sy + 3 * sc, sx + 2.5 * sc, sy + 6.5 * sc, BN_M)
        p.px(sx - 2.2 * sc, sy - 0.4 * sc, OUTL); p.px(sx - 1.2 * sc, sy - 0.4 * sc, OUTL)
        p.px(sx + 1.2 * sc, sy - 0.4 * sc, OUTL); p.px(sx + 2.2 * sc, sy - 0.4 * sc, OUTL)
        p.px(sx - 2, sy + 4, OUTL); p.px(sx + 1, sy + 4, OUTL); p.px(sx - 1, sy + 5, OUTL)
    # front skull
    p.ellipse(15, 21, 6.5, 5.5, BN_M)
    p.ellipse(13.8, 19.6, 3.8, 3.2, BN_L)
    p.rect(11, 24, 19, 27, BN_M); p.hline(12, 18, 28, BN_D)
    p.rect(11, 25, 11, 27, BN_L); p.px(19, 26, BN_D)
    # eye sockets, nose, teeth
    p.rect(11, 20, 13, 22, OUTL); p.rect(17, 20, 19, 22, OUTL)
    p.px(12, 21, "#3a4a6a"); p.px(17, 21, "#3a4a6a")
    p.px(15, 23, OUTL); p.px(15, 24, OUTL); p.px(14, 24, BN_D)
    for tx in (12, 14, 16, 18):
        p.vline(tx, 25, 27, BN_D)
    p.px(16, 19, BN_H); p.px(14, 18, BN_H)
    # loose bones
    p.line(3, 27, 8, 24, BN_L, 2); p.px(3, 26, BN_H); p.ellipse(3, 28, 1.8, 1.5, BN_M); p.ellipse(8, 23, 1.8, 1.5, BN_M)
    p.line(23, 27, 28, 25, BN_L, 2); p.ellipse(28, 25, 1.6, 1.4, BN_M); p.ellipse(22, 28, 1.6, 1.4, BN_D)
    p.px(6, 29, BN_D); p.px(25, 29, BN_M)
    p.outline(); p.rimlight("#fff6d8", 150)

def prop_crystal_shard_tall(p):
    # main violet crystal
    p.poly([(12, 29), (10, 18), (12, 8), (15, 2), (18, 9), (20, 20), (19, 29)], VI_D)
    p.poly([(12, 28), (11, 18), (13, 9), (15, 4), (15, 16), (14, 28)], VI_M)
    p.poly([(15, 4), (17, 10), (18, 19), (16, 28), (15, 16)], VI_D)
    p.poly([(15, 5), (16, 11), (15, 26), (14, 16)], VI_L)
    p.line(15, 5, 15, 14, VI_H)
    p.px(14, 12, VI_H); p.px(16, 16, VI_L)
    # light facet band
    p.line(12, 18, 15, 13, VI_L); p.line(15, 13, 18, 20, VI_M)
    # small side crystals
    p.poly([(6, 29), (5, 22), (7, 17), (9, 22), (9, 29)], VI_D); p.poly([(7, 18), (8, 22), (7, 28), (6, 23)], VI_M); p.px(7, 19, VI_H)
    p.poly([(23, 29), (22, 23), (24, 19), (26, 24), (26, 29)], VI_D); p.poly([(24, 20), (25, 24), (24, 28), (23, 24)], VI_M); p.px(24, 21, VI_H)
    p.poly([(3, 29), (3, 25), (5, 23), (5, 29)], "#2a1a4a")
    p.poly([(27, 29), (27, 25), (29, 24), (29, 29)], "#2a1a4a")
    # base rubble
    p.poly([(2, 29), (5, 27), (10, 28), (16, 26), (22, 28), (27, 27), (30, 29)], "#241c3a")
    p.hline(4, 9, 28, "#3e345e"); p.hline(20, 26, 27, "#3e345e")
    # sparkles
    p.px(11, 5, VI_H); p.px(21, 11, VI_L); p.px(8, 8, VI_H); p.px(23, 5, VI_L); p.px(25, 15, VI_L)
    p.outline(); p.rimlight("#f0e0ff", 160)

def prop_old_gear(p):
    # outer iron rim with teeth (fits inside 32x32 with 1px margin)
    p.ellipse(16, 16, 11.2, 11.2, IR_M)
    for k in range(8):
        ang = k * math.pi / 4 + 0.2
        tx = 16 + math.cos(ang) * 12.2; ty = 16 + math.sin(ang) * 12.2
        dx, dy = math.cos(ang), math.sin(ang)
        px_, py_ = -dy, dx
        p.poly([(tx - px_ * 2.4, ty - py_ * 2.4), (tx + dx * 2.6 - px_ * 1.7, ty + dy * 2.6 - py_ * 1.7),
                (tx + dx * 2.6 + px_ * 1.7, ty + dy * 2.6 + py_ * 1.7), (tx + px_ * 2.4, ty + py_ * 2.4)], IR_M)
    # rim highlight & shade
    p.ellipse(15.2, 15.2, 10.4, 10.4, IR_L)
    p.ellipse(16, 16, 9.4, 9.4, IR_M)
    p.ellipse(16.5, 16.5, 8.2, 8.2, IR_D)
    # spokes: cut out the inner disc and redraw spokes
    p.ellipse(16, 16, 8.3, 8.3, OUTL, erase=True)
    for k in range(4):
        ang = k * math.pi / 4
        dx, dy = math.cos(ang), math.sin(ang)
        p.line(16 - dx * 8.4, 16 - dy * 8.4, 16 + dx * 8.4, 16 + dy * 8.4, IR_M, 3)
        p.line(16 - dx * 8.4 - 1, 16 - dy * 8.4 - 1, 16 + dx * 7.4 - 1, 16 + dy * 7.4 - 1, IR_L, 1)
    # hub
    p.ellipse(16, 16, 4.0, 4.0, IR_M); p.ellipse(15.2, 15.2, 2.5, 2.5, IR_L)
    p.ellipse(16, 16, 1.4, 1.4, OUTL)
    # rust & rivets
    p.px(10, 10, "#8a4a2a"); p.px(11, 9, "#8a4a2a"); p.px(22, 22, "#6a3a22"); p.px(21, 23, "#8a4a2a"); p.px(23, 13, "#8a4a2a")
    p.px(9, 15, IR_H); p.px(15, 8, IR_H); p.px(19, 23, IR_D)
    p.px(25, 24, IR_H); p.px(26, 25, IR_H)
    p.outline(); p.rimlight("#d0dcf4", 140)

def prop_lore_tablet(p):
    # stone slab
    p.poly([(6, 29), (6, 8), (8, 5), (12, 4), (20, 4), (24, 5), (26, 8), (26, 29)], ST_D)
    p.poly([(8, 28), (8, 8), (9, 6), (12, 5), (20, 5), (23, 6), (24, 8), (24, 28)], ST_M)
    p.poly([(9, 27), (9, 8), (10, 7), (12, 6), (12, 27)], ST_L)
    p.poly([(21, 6), (23, 7), (24, 9), (24, 27), (21, 27)], "#4a5678")
    # top border engraving
    p.hline(10, 22, 8, ST_D); p.hline(10, 22, 28, ST_D)
    # glowing cyan rune lines (rows)
    rows = [(10, 15, 14), (13, 21, 16), (10, 19, 18), (11, 22, 20), (10, 16, 22), (14, 21, 24)]
    for (x0, x1, yy) in rows:
        p.hline(x0, x1, yy, CY_M, 255)
        p.hline(x0, x1, yy + 1, CY_D, 255)
        for k in range(x0, x1 + 1, 3):
            if (k + yy) % 2 == 0:
                p.px(k, yy, CY_H)
                p.px(k, yy - 1, CY_M)
        p.px(x1, yy, CY_L)
    # central big sigil
    p.line(16, 10, 13, 13, CY_L); p.line(16, 10, 19, 13, CY_L); p.px(16, 11, CY_H); p.px(16, 12, CY_L)
    # cracks
    p.px(20, 12, ST_D); p.px(20, 13, ST_D); p.px(21, 14, ST_D); p.px(21, 15, ST_D)
    p.px(9, 23, ST_D); p.px(10, 24, ST_D); p.px(10, 25, ST_D)
    # moss & chipped corner
    p.px(6, 29, MO_M); p.px(7, 28, MO_M); p.px(7, 29, MO_L); p.px(26, 28, MO_M); p.px(25, 29, MO_L); p.px(8, 5, MO_M)
    p.px(5, 16, CY_L); p.px(27, 19, CY_M); p.px(27, 12, CY_L); p.px(4, 10, CY_M); p.px(16, 2, CY_L)
    p.outline(); p.rimlight("#d0e8ff", 140)

def prop_shrine(p):
    # stepped base
    p.rect(4, 27, 27, 29, ST_D); p.hline(4, 27, 27, ST_L)
    p.rect(7, 24, 24, 26, ST_M); p.hline(7, 24, 24, ST_L)
    # niche pillars
    p.rect(8, 11, 11, 24, ST_M); p.vline(8, 12, 23, ST_L); p.vline(11, 12, 23, ST_D)
    p.rect(20, 11, 23, 24, ST_M); p.vline(20, 12, 23, ST_D); p.vline(23, 12, 23, ST_L)
    # dark niche interior
    p.rect(12, 12, 19, 23, "#160c18"); p.rect(13, 13, 18, 22, "#241018")
    # peaked roof
    p.poly([(5, 12), (8, 8), (13, 4), (16, 1), (19, 4), (24, 8), (27, 12)], ST_D)
    p.poly([(7, 11), (10, 8), (14, 5), (16, 3), (18, 5), (22, 8), (25, 11)], ST_M)
    p.poly([(8, 10), (10, 8), (14, 5), (16, 4), (14, 7), (10, 10)], ST_L)
    p.line(16, 1, 16, 5, GD_M); p.px(16, 0, GD_H); p.px(15, 2, GD_L)
    p.hline(6, 26, 12, ST_L); p.hline(7, 25, 13, ST_D)
    # little flame inside
    p.rect(15, 20, 17, 22, GD_D); p.rect(15, 20, 16, 21, GD_M)
    p.poly([(16, 13), (18, 16), (18, 19), (16, 20), (14, 19), (14, 16)], EM_M)
    p.poly([(16, 15), (17, 17), (17, 19), (16, 20), (15, 19), (15, 17)], EM_L)
    p.px(16, 17, EM_H); p.px(16, 18, EM_H)
    # candles at the base
    for (cx, ch) in ((5, 6), (26, 7)):
        p.rect(cx, 27 - ch, cx + 1, 26, "#d8ccb0"); p.px(cx, 26 - ch, EM_L); p.px(cx, 25 - ch, EM_H)
        p.px(cx, 27, GD_M)
    p.px(16, 10, EM_L); p.px(12, 8, EM_M); p.px(20, 7, EM_M); p.px(16, 6, EM_D)
    p.outline(); p.rimlight("#e0d8f4", 140)

def prop_merchant_pack(p):
    # cart / crate body
    p.rect(3, 16, 21, 27, WD_D)
    p.rect(4, 17, 20, 26, WD_M)
    for xx in (4, 9, 14, 19):
        p.vline(xx, 17, 26, WD_D)
    p.hline(4, 20, 17, WD_L); p.hline(4, 20, 22, WD_D)
    p.rect(3, 15, 21, 16, "#2a3a52"); p.hline(3, 21, 15, "#4a6a8a")
    p.rect(11, 15, 13, 27, GD_M); p.vline(11, 16, 26, GD_L); p.px(12, 20, OUTL)
    # wheel
    p.ellipse(8, 27, 4.2, 4.2, IR_D); p.ring(8, 27, 4.2, 4.2, IR_M); p.px(8, 27, IR_L); p.px(8, 24, IR_L); p.px(5, 27, IR_M)
    p.px(8, 27, OUTL)
    p.poly([(22, 27), (25, 25), (27, 27), (27, 29), (22, 29)], IR_D)
    # sacks / goods on top
    p.ellipse(11, 12, 5, 4, "#6a5a3a"); p.ellipse(10, 11, 3, 2.2, "#8e7a4e"); p.px(9, 10, "#b09a68")
    p.rect(4, 10, 8, 14, "#4a3a2a"); p.hline(4, 8, 10, "#6a563a"); p.px(5, 12, "#8a744e")
    p.ellipse(16, 12, 3.5, 3.2, GD_D); p.ellipse(15.4, 11.4, 2, 1.8, GD_M); p.px(15, 11, GD_H)
    # lantern pole and hanging lantern
    p.line(24, 22, 24, 4, WD_D, 2); p.line(24, 4, 29, 4, WD_D, 2); p.px(29, 5, WD_D)
    p.line(29, 6, 29, 8, IR_M, 1)
    p.rect(27, 9, 31, 14, IR_D); p.rect(28, 10, 30, 13, GD_M)
    p.rect(28, 11, 30, 12, GD_H); p.px(29, 11, "#fffbe0"); p.rect(27, 14, 31, 14, IR_M); p.rect(28, 8, 30, 8, IR_M)
    p.px(26, 10, GD_L); p.px(32, 11, GD_L); p.px(29, 16, GD_M); p.px(29, 17, GD_D); p.px(26, 7, GD_L); p.px(31, 8, GD_M)
    p.outline(); p.rimlight("#f0d4a8", 130)

def prop_training_dummy(p):
    # post
    p.rect(15, 12, 17, 30, WD_D); p.vline(15, 13, 29, WD_M); p.vline(17, 14, 29, "#2a1a12")
    p.rect(12, 28, 21, 29, WD_D); p.hline(12, 21, 28, WD_M)
    # crossbar arms
    p.rect(3, 13, 29, 15, WD_D); p.hline(3, 29, 13, WD_M); p.hline(3, 29, 14, "#3a2418")
    p.rect(2, 12, 4, 16, WD_L); p.rect(28, 12, 30, 16, WD_L)
    # straw torso
    p.poly([(9, 12), (23, 12), (25, 19), (22, 24), (10, 24), (7, 19)], "#8a7236")
    p.poly([(10, 13), (17, 13), (17, 23), (11, 23), (8, 19)], "#b09048")
    p.poly([(18, 13), (22, 13), (24, 19), (21, 23), (18, 23)], "#6a5a2c")
    # straw texture & rope bands
    for yy in (16, 19, 22):
        p.hline(8, 24, yy, "#4a3a22")
        p.px(9, yy, "#d0b060"); p.px(15, yy, "#d0b060"); p.px(21, yy, "#c0a050")
    for (sx, sy) in ((10, 15), (13, 18), (20, 16), (22, 21), (12, 21), (19, 20)):
        p.px(sx, sy, "#d8bc6c"); p.px(sx + 1, sy + 1, "#6a5a2c")
    # burlap head
    p.ellipse(16, 7, 4.5, 4.5, "#9a8a62"); p.ellipse(15, 6, 3, 2.8, "#c0b080")
    p.hline(12, 20, 11, "#4a3a22")
    # face marks (stitched X eyes / mouth)
    p.px(14, 6, "#3a2e1c"); p.px(15, 7, "#3a2e1c"); p.px(15, 6, "#3a2e1c"); p.px(14, 7, "#3a2e1c")
    p.px(18, 6, "#3a2e1c"); p.px(19, 7, "#3a2e1c"); p.px(18, 7, "#3a2e1c"); p.px(19, 6, "#3a2e1c")
    p.hline(15, 17, 9, "#3a2e1c")
    # straw tufts poking out
    for (sx, sy, tx, ty) in ((4, 12, 2, 9), (29, 12, 31, 9), (9, 23, 7, 26), (22, 23, 25, 26), (11, 12, 9, 9), (21, 12, 23, 9)):
        p.line(sx, sy, tx, ty, "#c8a850"); p.px(tx, ty, "#e8cc70")
    # patched spot
    p.rect(19, 17, 21, 19, CR_M); p.px(20, 17, CR_L); p.px(19, 19, CR_D)
    p.outline(); p.rimlight("#ffe4a8", 120)

def prop_boss_gate(p):
    # stone frame
    p.rect(2, 3, 7, 29, ST_D); p.rect(24, 3, 29, 29, ST_D)
    p.vline(2, 4, 28, ST_L); p.vline(24, 4, 28, ST_L); p.vline(7, 4, 28, ST_D); p.vline(29, 4, 28, ST_D)
    p.rect(1, 1, 30, 4, ST_M); p.hline(1, 30, 1, ST_L)
    p.rect(1, 27, 30, 29, ST_M); p.hline(1, 30, 27, ST_L)
    # dark red portal void behind bars
    p.rect(8, 5, 23, 27, "#1a0a10")
    p.rect(10, 7, 21, 26, "#2c0c14")
    p.rect(12, 9, 19, 26, "#3e1018"); p.rect(14, 12, 17, 26, "#56141c")
    # portcullis bars
    for xx in (9, 12, 15, 18, 21, 23):
        p.vline(xx, 4, 27, IR_M)
        p.vline(xx, 4, 27, IR_M)
        p.px(xx, 4, IR_H); p.px(xx, 10, IR_L); p.px(xx, 18, IR_L); p.px(xx, 25, IR_L)
        # spike tip
        p.px(xx, 28, IR_L); p.px(xx, 29, IR_M); p.px(xx, 30, IR_D)
    for yy in (8, 15, 22):
        p.hline(8, 24, yy, IR_M); p.hline(8, 24, yy + 1, IR_D); p.px(9, yy, IR_H); p.px(15, yy, IR_H); p.px(21, yy, IR_H)
    # rivets and rust
    for yy in (8, 15, 22):
        for xx in (9, 12, 15, 18, 21, 23):
            p.px(xx, yy, IR_H if (xx + yy) % 2 == 0 else IR_L)
    p.px(12, 19, "#8a4a2a"); p.px(18, 12, "#8a4a2a"); p.px(21, 24, "#8a4a2a")
    # ember eyes behind the bars
    p.px(13, 17, "#ff6a3a"); p.px(19, 17, "#ff6a3a"); p.px(13, 16, "#ffb060"); p.px(19, 16, "#ffb060")
    p.px(16, 20, "#ff8a3a"); p.px(15, 21, "#c83a2a"); p.px(17, 21, "#c83a2a")
    p.outline(); p.rimlight("#d4d8f0", 130)

def prop_angel_statue(p):
    # plinth
    p.rect(8, 27, 23, 29, ST_D); p.hline(8, 23, 27, ST_L); p.rect(10, 24, 21, 26, ST_M); p.hline(10, 21, 24, ST_L)
    # robe body
    p.poly([(12, 10), (19, 10), (21, 19), (23, 24), (8, 24), (10, 19)], ST_M)
    p.poly([(12, 11), (15, 11), (15, 23), (9, 23), (11, 18)], ST_L)
    p.poly([(16, 11), (19, 11), (20, 19), (22, 23), (16, 23)], "#4c5674")
    # robe folds
    p.line(12, 13, 11, 23, ST_D); p.line(16, 13, 16, 23, ST_D); p.line(18, 14, 20, 23, ST_D); p.line(14, 14, 13, 22, ST_H)
    # head + halo
    p.ellipse(15.5, 7, 2.6, 2.8, ST_L); p.px(14, 6, ST_H); p.px(15, 5, ST_H); p.px(16, 8, ST_D)
    p.ring(15.5, 5.5, 5.2, 5.2, GD_M); p.px(11, 3, GD_H); p.px(20, 3, GD_L); p.px(15, 0, GD_H); p.px(21, 8, GD_M)
    # wings (left & right, spread)
    p.poly([(11, 10), (6, 4), (2, 4), (4, 8), (1, 10), (6, 12), (9, 16)], ST_M)
    p.poly([(11, 11), (6, 6), (3, 5), (6, 9), (4, 11), (8, 13), (10, 15)], ST_L)
    p.poly([(20, 10), (25, 4), (29, 4), (27, 8), (30, 10), (25, 12), (22, 16)], ST_M)
    p.poly([(20, 11), (25, 6), (28, 5), (25, 9), (27, 11), (23, 13), (21, 15)], "#4c5878")
    p.line(5, 5, 8, 10, ST_D); p.line(4, 9, 7, 12, ST_D); p.line(26, 5, 23, 10, ST_D); p.line(27, 9, 24, 12, ST_D)
    # hands together holding a sword point-down
    p.line(15, 12, 15, 23, ST_L, 2); p.line(16, 13, 16, 22, ST_D); p.hline(13, 18, 14, GD_M); p.px(15, 14, GD_H)
    p.px(15, 23, ST_H); p.px(15, 24, ST_L); p.px(14, 25, ST_M); p.px(16, 25, ST_M)
    # weathering moss
    p.px(9, 26, MO_M); p.px(22, 26, MO_M); p.px(10, 26, MO_L); p.px(8, 5, ST_D)
    p.outline(); p.rimlight("#f0ecff", 150)

def prop_brazier_bowl(p):
    # tripod legs
    p.line(16, 20, 8, 29, IR_D, 2); p.line(16, 20, 24, 29, IR_D, 2); p.line(16, 20, 16, 29, IR_M, 2)
    p.px(8, 29, IR_L); p.px(24, 29, IR_L); p.px(16, 29, IR_L); p.px(10, 25, IR_M); p.px(22, 25, IR_M)
    # bowl
    p.poly([(4, 13), (28, 13), (25, 19), (20, 22), (12, 22), (7, 19)], IR_D)
    p.poly([(5, 14), (16, 14), (16, 21), (12, 21), (8, 18)], IR_M)
    p.poly([(17, 14), (27, 14), (24, 19), (20, 21), (17, 21)], "#262c40")
    p.rect(3, 12, 29, 13, IR_M); p.hline(3, 29, 12, IR_L); p.hline(4, 28, 13, IR_H)
    # rim studs
    for xx in (6, 11, 16, 21, 26):
        p.px(xx, 13, IR_H)
    # coals glowing at the top
    p.rect(8, 11, 24, 12, EM_M); p.hline(10, 22, 11, EM_L)
    # flames
    p.poly([(16, 1), (20, 6), (22, 10), (18, 12), (14, 12), (10, 9), (12, 5)], EM_M)
    p.poly([(16, 3), (18, 6), (19, 9), (17, 11), (15, 11), (13, 9), (14, 6)], EM_L)
    p.poly([(16, 6), (17, 8), (17, 10), (16, 11), (15, 10), (15, 8)], EM_H)
    p.poly([(9, 8), (11, 5), (12, 8), (11, 11), (9, 11)], EM_M); p.poly([(21, 8), (23, 5), (24, 8), (24, 11), (22, 11)], EM_M)
    p.px(11, 7, EM_L); p.px(23, 7, EM_L); p.px(16, 0, EM_L); p.px(8, 4, EM_D); p.px(25, 4, EM_D); p.px(6, 7, EM_M); p.px(27, 6, EM_M)
    p.outline(); p.rimlight("#ffe0a8", 150)

def prop_roots_arch(p):
    # arch formed of twisted roots with transparent opening
    # outer mass: left pillar, arch top, right pillar
    p.poly([(2, 30), (2, 15), (5, 8), (11, 3), (16, 1), (22, 3), (27, 8), (30, 15), (30, 30), (24, 30), (24, 17),
            (21, 11), (16, 8), (11, 11), (8, 17), (8, 30)], "#2c1e16")
    # lighter root strands along the arch
    p.line(5, 12, 8, 6, "#5a3e28", 2); p.line(8, 6, 14, 2, "#5a3e28", 2); p.line(14, 2, 21, 3, "#6a4a2c", 2)
    p.line(21, 3, 27, 8, "#4a3424", 2); p.line(27, 8, 29, 15, "#4a3424", 2)
    p.line(4, 18, 4, 28, "#4a3424", 2); p.line(27, 18, 27, 28, "#3e2c20", 2)
    # knots & twists
    for (kx, ky) in ((8, 9), (15, 4), (23, 6), (6, 22), (27, 24), (11, 5), (20, 4)):
        p.px(kx, ky, "#8a6238"); p.px(kx + 1, ky + 1, "#3a281c"); p.px(kx - 1, ky + 1, "#3a281c")
    # inner rim highlights (arching)
    p.line(9, 17, 11, 11, "#6a4a2c", 1); p.line(11, 11, 16, 8, "#8a6a3c", 1); p.line(16, 8, 21, 11, "#5a3e28", 1); p.line(21, 11, 23, 17, "#3e2c20", 1)
    # leaves & moss
    for (lx, ly, ln) in ((6, 10, "l"), (12, 2, "u"), (18, 2, "r"), (25, 6, "r"), (3, 20, "l"), (28, 20, "r"), (10, 14, "l"), (22, 14, "r"), (13, 6, "u"), (19, 7, "u")):
        if ln == "l":
            p.line(lx, ly, lx - 2, ly + 2, "#3c6040"); p.px(lx - 3, ly + 2, "#689258"); p.px(lx - 1, ly + 1, "#68a058")
        elif ln == "r":
            p.line(lx, ly, lx + 2, ly + 2, "#3c6040"); p.px(lx + 3, ly + 2, "#689258"); p.px(lx + 1, ly + 1, "#68a058")
        else:
            p.px(lx, ly - 1, "#3c6040"); p.px(lx + 1, ly - 2, "#689258"); p.px(lx - 1, ly - 1, "#4c7a4c")
    # hanging tendrils in the opening
    p.line(13, 9, 12, 15, "#3a4a26"); p.px(12, 16, "#689258")
    p.line(19, 9, 20, 14, "#3a4a26"); p.px(20, 15, "#689258")
    p.px(16, 10, "#3a4a26"); p.px(16, 12, "#689258")
    # base roots & small stones
    p.line(2, 30, 6, 29, "#3e2c20", 2); p.line(30, 30, 26, 29, "#3e2c20", 2)
    p.px(9, 29, MO_M); p.px(22, 29, MO_M); p.px(10, 28, MO_L)
    p.outline(); p.rimlight("#c0a878", 110)

PROP_FUNCS = [
    prop_chest_closed, prop_chest_open, prop_checkpoint_unlit, prop_checkpoint_lit,
    prop_waystone, prop_portal, prop_altar, prop_sign,
    prop_torch, prop_banner_red, prop_statue_knight, prop_tombstone,
    prop_crystal_cluster, prop_mushroom_glow, prop_hanging_roots, prop_chain_hanging,
    prop_stained_glass_window, prop_bell, prop_dead_tree, prop_broken_pillar,
    prop_urn, prop_skull_pile, prop_crystal_shard_tall, prop_old_gear,
    prop_lore_tablet, prop_shrine, prop_merchant_pack, prop_training_dummy,
    prop_boss_gate, prop_angel_statue, prop_brazier_bowl, prop_roots_arch,
]
PROP_NAMES = [
    "chest_closed", "chest_open", "checkpoint_unlit", "checkpoint_lit", "waystone", "portal", "altar", "sign",
    "torch", "banner_red", "statue_knight", "tombstone", "crystal_cluster", "mushroom_glow", "hanging_roots", "chain_hanging",
    "stained_glass_window", "bell", "dead_tree", "broken_pillar", "urn", "skull_pile", "crystal_shard_tall", "old_gear",
    "lore_tablet", "shrine", "merchant_pack", "training_dummy", "boss_gate", "angel_statue", "brazier_bowl", "roots_arch",
]


def gen_props():
    t0 = time.time()
    cols, rows, cell = 8, 4, 32
    atlas = Image.new("RGBA", (cols * cell, rows * cell), (0, 0, 0, 0))
    for i, fn in enumerate(PROP_FUNCS):
        p = Pix(cell, cell)
        fn(p)
        im = Image.fromarray(p.a, "RGBA")
        atlas.paste(im, ((i % cols) * cell, (i // cols) * cell), im)
    path = os.path.join(OUT, "props.png")
    atlas.save(path, compress_level=6)
    print("  props.png  %dx%d  %.1fs" % (atlas.size[0], atlas.size[1], time.time() - t0))
    return atlas


# ----------------------------------------------------------------------------
#  UI ICON ATLAS (24x24 cells, 8 cols x 4 rows)
# ----------------------------------------------------------------------------

IC_OUT = "#100c18"
CR = "#fff3d4"
CR_D = "#e4c890"
AU = "#f4c45c"
AU_D = "#b8863a"
IC_RED, IC_PINK = "#f05a5e", "#ff9aa8"
IC_BLUE, IC_BLUE_L = "#4a8ae8", "#9fd0ff"
IC_CYAN, IC_CYAN_L = "#45d8e8", "#c0fbff"
IC_VIO, IC_VIO_L = "#a878f0", "#dcc4ff"
IC_GRN, IC_GRN_L = "#68dc8a", "#c4ffd2"
IC_ORG, IC_YEL = "#ff8a34", "#ffd45a"
IC_IRON = "#3a3e58"


def arc(p, cx, cy, rx, ry, a0, a1, c, w=2, n=14):
    pts = [(cx + math.cos(a0 + (a1 - a0) * i / n) * rx, cy + math.sin(a0 + (a1 - a0) * i / n) * ry) for i in range(n + 1)]
    for i in range(len(pts) - 1):
        p.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], c, w)


def star5_pts(cx, cy, R, r, rot=-math.pi / 2):
    pts = []
    for k in range(10):
        ang = rot + k * math.pi / 5
        rr = R if k % 2 == 0 else r
        pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
    return pts


def star4(p, cx, cy, R, c, r=None, c2=None):
    r = R * 0.3 if r is None else r
    c2 = c if c2 is None else c2
    p.poly([(cx, cy - R), (cx + r, cy - r), (cx + R, cy), (cx + r, cy + r), (cx, cy + R), (cx - r, cy + r), (cx - R, cy), (cx - r, cy - r)], c)
    p.poly([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], c2)


def ic_sword(p):
    p.line(5.5, 19.5, 8.5, 16.5, AU_D, 3)
    p.poly([(8, 16), (16, 6), (20, 3), (21, 4), (18, 8), (10, 18)], CR)
    p.poly([(10, 18), (18, 8), (21, 4), (20, 3), (17, 8), (9, 17)], AU)
    p.line(11, 15, 18, 7, CR_D)
    p.line(5, 14, 11, 20, AU, 3); p.px(5, 14, CR); p.px(11, 20, AU_D)
    p.ellipse(4, 20, 2.2, 2.2, AU); p.px(3, 19, CR); p.px(4, 19, CR)
    p.px(18, 3, CR)

def ic_bow(p):
    for (pts, w, c) in (([(7, 2), (12, 4), (17, 7), (19, 12)], 3, AU), ([(19, 12), (17, 17), (12, 20), (7, 22)], 3, AU),):
        for i in range(len(pts) - 1):
            p.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], c, w)
    p.line(7, 2, 7, 22, CR_D, 1)
    p.line(4, 12, 19, 12, CR, 2)
    p.poly([(22, 12), (17, 8), (18, 12), (17, 16)], IC_CYAN)
    p.poly([(4, 12), (7, 9), (6, 12), (7, 15)], IC_RED)
    p.px(7, 3, CR); p.px(7, 21, CR); p.px(18, 8, AU_D); p.px(18, 16, AU_D)

def ic_staff(p):
    p.line(4, 21, 14, 9, AU_D, 3); p.line(5, 21, 15, 9, AU, 1)
    p.line(8, 20, 12, 15, IC_VIO, 1) if False else None
    p.ellipse(17, 6, 4.2, 4.2, IC_VIO)
    p.ellipse(16.2, 5.2, 2.6, 2.6, IC_VIO_L)
    p.ellipse(15.8, 4.8, 1.1, 1.1, CR)
    p.ring(17, 6, 5.4, 5.4, AU)
    p.px(17, 0, CR); p.px(23, 6, CR); p.px(20, 2, IC_CYAN_L); p.px(13, 2, IC_VIO_L); p.px(22, 10, AU)
    p.px(15, 9, IC_CYAN); p.px(14, 12, AU)

def ic_heart(p):
    p.poly([(12, 21), (4, 13), (3, 8), (6, 4), (10, 4), (12, 7), (14, 4), (18, 4), (21, 8), (20, 13)], IC_RED)
    p.poly([(12, 19), (6, 13), (5, 9), (7, 6), (10, 6), (11, 8), (12, 10)], IC_PINK)
    p.ellipse(7.5, 7.5, 1.6, 1.3, CR); p.ellipse(6.2, 9.8, 1.0, 1.6, CR)
    p.line(12, 19, 18, 13, "#a82a3a", 1)

def ic_flask(p):
    p.rect(9, 3, 14, 4, AU); p.hline(9, 14, 3, CR)
    p.rect(10, 1, 13, 2, AU_D)
    p.rect(10, 5, 13, 8, CR_D)
    p.ellipse(12, 14, 7, 6.8, "#b8d8e8")
    p.ellipse(11.4, 13.6, 5.8, 5.6, "#d8f0f8")
    p.ellipse(12, 16, 5.2, 4.2, IC_CYAN)
    p.ellipse(11, 15.2, 3.4, 2.6, IC_CYAN_L)
    p.px(9, 11, CR); p.px(10, 10, CR); p.px(10, 19, IC_CYAN_L); p.px(15, 15, CR)
    p.line(8, 8, 10, 7, CR_D, 1); p.px(14, 7, AU)

def ic_soul(p):
    p.poly([(12, 1), (16, 6), (18, 11), (17, 16), (14, 20), (11, 22), (8, 19), (9, 16), (6, 14), (8, 9), (10, 11), (10, 6)], IC_CYAN)
    p.poly([(12, 4), (15, 8), (16, 12), (15, 16), (13, 19), (11, 20), (10, 18), (11, 15), (9, 13), (10, 10), (11, 8)], IC_CYAN_L)
    p.poly([(12, 8), (14, 11), (14, 15), (12, 18), (11, 15), (11, 11)], CR)
    p.px(12, 13, IC_BLUE); p.px(13, 16, IC_CYAN)
    p.px(6, 6, IC_CYAN_L); p.px(19, 8, IC_CYAN); p.px(4, 11, IC_CYAN); p.px(18, 20, IC_CYAN_L); p.px(6, 19, IC_CYAN)

def ic_dash(p):
    for (off, c) in ((0, AU_D), (4, AU), (8, CR)):
        p.line(2 + off, 5, 9 + off, 12, c, 3); p.line(9 + off, 12, 2 + off, 19, c, 3)
    p.line(2, 9, 8, 9, IC_CYAN, 1); p.line(2, 15, 8, 15, IC_CYAN, 1)
    p.px(21, 12, CR); p.px(22, 10, IC_CYAN); p.px(22, 14, IC_CYAN); p.px(20, 8, IC_CYAN_L); p.px(20, 16, IC_CYAN_L)

def ic_crit(p):
    p.ring(12, 12, 8.5, 8.5, CR)
    p.ring(12, 12, 7.6, 7.6, AU)
    p.rect(11, 1, 12, 6, CR); p.rect(11, 18, 12, 22, CR); p.rect(1, 11, 6, 12, CR); p.rect(18, 11, 22, 12, CR)
    star4(p, 12, 12, 7, IC_RED, r=2.2, c2=IC_YEL)
    star4(p, 12, 12, 3.4, IC_YEL, r=1.0, c2=CR)
    p.px(4, 4, AU); p.px(19, 4, AU); p.px(4, 19, AU); p.px(19, 19, AU)
    p.px(12, 12, CR)

def ic_shield(p):
    p.poly([(12, 1), (21, 4), (21, 11), (18, 17), (12, 22), (6, 17), (3, 11), (3, 4)], AU)
    p.poly([(12, 4), (18, 6), (18, 11), (16, 15), (12, 19), (8, 15), (6, 11), (6, 6)], IC_BLUE)
    p.poly([(12, 4), (12, 19), (8, 15), (6, 11), (6, 6)], "#6aa4f0")
    p.line(12, 5, 12, 18, CR, 2)
    p.line(8, 9, 16, 9, CR, 2); p.ellipse(12, 11, 1.6, 1.6, IC_YEL)
    p.line(8, 5, 5, 6, CR); p.line(5, 7, 5, 11, CR); p.px(4, 13, IC_CYAN_L)

def ic_boot(p):
    # wings
    p.line(3, 4, 8, 6, IC_CYAN, 2); p.line(2, 8, 7, 9, IC_CYAN_L, 2); p.line(4, 12, 8, 11, IC_CYAN, 2)
    p.poly([(9, 2), (14, 3), (15, 13), (19, 15), (22, 17), (22, 20), (8, 20), (7, 16), (8, 13)], AU)
    p.poly([(9, 3), (11, 3), (12, 13), (15, 16), (14, 19), (9, 19), (8, 16), (9, 13)], CR)
    p.rect(8, 20, 22, 22, AU_D); p.hline(8, 22, 20, IC_OUT)
    p.hline(10, 14, 8, AU_D); p.hline(10, 14, 11, AU_D); p.px(14, 6, AU); p.px(13, 16, AU_D); p.px(18, 17, AU_D)

def ic_lock(p):
    arc(p, 12, 9, 5.5, 6, math.pi, 2 * math.pi, CR, 3, 10)
    p.line(6.5, 9, 6.5, 11, CR, 3); p.line(17.5, 9, 17.5, 11, CR, 3)
    p.rect(4, 11, 19, 21, AU)
    p.rect(5, 12, 18, 20, AU)
    p.hline(5, 18, 12, CR); p.vline(5, 12, 19, CR)
    p.vline(18, 13, 20, AU_D); p.hline(6, 18, 20, AU_D)
    p.ellipse(12, 15.5, 2.2, 2.2, IC_OUT); p.rect(11, 16, 12, 19, IC_OUT)
    p.px(4, 14, AU_D); p.px(19, 14, AU_D)

def ic_key(p):
    p.ring(6, 10, 4.6, 4.6, CR); p.ring(6, 10, 3.2, 3.2, AU)
    p.ellipse(6, 10, 1.6, 1.6, IC_OUT)
    p.line(9, 11, 21, 19, AU, 3); p.line(9, 10, 21, 18, CR, 1)
    p.line(15, 16, 14, 21, CR, 3); p.line(19, 19, 18, 22, AU, 2)
    p.px(21, 20, CR); p.px(4, 5, CR)

def ic_boon(p):
    p.poly([(5, 22), (8, 18), (16, 18), (19, 22)], IC_IRON)
    p.hline(8, 16, 18, IC_CYAN)
    p.poly([(12, 1), (16, 5), (17, 10), (15, 15), (12, 17), (9, 15), (7, 10), (8, 6), (10, 8)], IC_BLUE)
    p.poly([(12, 4), (14, 7), (15, 11), (14, 14), (12, 16), (10, 14), (9, 11), (10, 8)], IC_BLUE_L)
    p.poly([(12, 8), (13, 11), (13, 13), (12, 15), (11, 13), (11, 11)], CR)
    p.px(5, 7, IC_CYAN_L); p.px(19, 9, IC_CYAN); p.px(17, 2, IC_BLUE_L); p.px(6, 13, IC_BLUE_L); p.px(18, 15, IC_CYAN)

def ic_armor(p):
    p.poly([(12, 2), (17, 3), (21, 5), (21, 10), (18, 10), (18, 17), (12, 22), (6, 17), (6, 10), (3, 10), (3, 5), (7, 3)], AU)
    p.poly([(12, 5), (16, 6), (18, 8), (17, 15), (12, 19), (7, 15), (6, 8), (8, 6)], IC_BLUE)
    p.poly([(12, 5), (12, 19), (7, 15), (6, 8), (8, 6)], "#74a8f2")
    p.line(12, 5, 12, 19, CR, 2)
    p.line(7, 10, 17, 10, CR, 2); p.px(12, 12, CR); p.px(12, 14, CR)
    p.poly([(5, 4), (8, 4), (8, 7), (5, 6)], CR); p.poly([(19, 4), (16, 4), (16, 7), (19, 6)], CR_D)
    p.px(4, 8, CR); p.px(20, 8, AU_D)

def ic_map(p):
    p.poly([(3, 5), (8, 3), (13, 5), (19, 3), (21, 19), (15, 21), (10, 19), (4, 21)], CR)
    p.poly([(3, 5), (8, 3), (8, 19), (4, 21)], CR_D)
    p.line(8, 3, 8, 19, AU, 2); p.line(13, 5, 13, 20, AU, 2)
    p.line(13, 5, 19, 3, CR); p.line(13, 5, 10, 19, AU_D)
    for (x, y) in ((6, 9), (10, 11), (11, 15), (15, 13), (16, 9), (17, 15)):
        p.px(x, y, IC_RED)
    p.line(16, 6, 18, 8, IC_RED, 2); p.line(18, 6, 16, 8, IC_RED, 2)
    p.px(6, 16, IC_BLUE); p.px(18, 19, IC_BLUE)

def ic_skull(p):
    p.ellipse(12, 10, 8, 7, CR)
    p.rect(8, 15, 16, 20, CR)
    p.ellipse(9, 8, 3.4, 2.6, "#e8dcc0")
    p.ellipse(9, 10.5, 2.4, 2.8, IC_OUT); p.ellipse(15, 10.5, 2.4, 2.8, IC_OUT)
    p.px(9, 11, IC_VIO_L); p.px(15, 11, IC_VIO_L)
    p.poly([(12, 12), (13.5, 15), (10.5, 15)], IC_OUT)
    for xx in (9, 11, 13, 15):
        p.vline(xx, 17, 20, AU_D)
    p.line(8, 17, 16, 17, CR_D)
    p.px(7, 4, "#ffffff"); p.px(10, 3, "#ffffff"); p.px(17, 14, CR_D); p.px(15, 19, AU)

def ic_star(p):
    p.poly(star5_pts(12, 12.6, 10.4, 4.4), AU)
    p.poly(star5_pts(12, 12.6, 8.0, 3.2), IC_YEL)
    p.poly(star5_pts(11.4, 11.6, 4.6, 1.8), CR)
    p.px(12, 12, "#ffffff"); p.px(7, 9, CR); p.px(17, 9, CR_D)

def ic_crown(p):
    p.poly([(3, 20), (3, 13), (7, 16), (9, 6), (12, 12), (15, 5), (17, 16), (21, 12), (21, 20)], AU)
    p.poly([(4, 14), (7, 16), (8, 11), (5, 11)], CR) if False else None
    p.line(5, 14, 8, 16, CR, 1); p.line(10, 8, 11, 11, CR, 1); p.line(15, 7, 16, 10, CR, 1)
    p.rect(4, 18, 20, 21, AU_D); p.hline(4, 20, 18, CR_D)
    p.rect(6, 19, 7, 20, IC_RED); p.rect(11, 19, 12, 20, IC_CYAN); p.rect(17, 19, 18, 20, IC_VIO)
    p.px(3, 12, CR); p.px(9, 5, CR); p.px(15, 4, CR); p.px(21, 11, CR)
    p.px(20, 20, AU_D); p.px(5, 20, AU_D)

def ic_ember(p):
    p.poly([(12, 1), (16, 6), (18, 11), (17, 16), (14, 20), (12, 22), (9, 20), (6, 16), (6, 11), (8, 8), (9, 12), (10, 6)], IC_ORG)
    p.poly([(12, 5), (15, 9), (16, 13), (15, 17), (13, 20), (12, 20), (10, 18), (9, 14), (10, 10), (11, 12)], IC_YEL)
    p.poly([(12, 10), (13.5, 13), (13.5, 16), (12, 19), (10.5, 16), (10.5, 13)], CR)
    p.poly([(5, 12), (7, 8), (8, 11), (7, 15), (5, 15)], IC_RED)
    p.poly([(19, 10), (21, 7), (22, 11), (21, 15), (19, 14)], IC_ORG)
    p.px(12, 0, IC_YEL); p.px(16, 3, IC_YEL); p.px(4, 6, IC_RED); p.px(22, 5, IC_RED); p.px(18, 19, IC_ORG); p.px(7, 20, IC_ORG)

def ic_clock(p):
    p.ellipse(12, 12, 9, 9, IC_IRON)
    p.ellipse(12, 12, 8, 8, "#1c2034")
    p.ring(12, 12, 10.4, 10.4, CR)
    p.ring(12, 12, 9.3, 9.3, AU)
    arc(p, 12, 12, 8.0, 8.0, -math.pi / 2, 0.0, IC_CYAN_L, 2, 10)
    for (x, y) in ((12, 3), (21, 12), (12, 21), (3, 12)):
        p.px(x, y, IC_YEL)
    p.px(17, 5, IC_YEL); p.px(7, 5, IC_YEL); p.px(17, 19, IC_YEL); p.px(7, 19, IC_YEL)
    p.line(12, 12, 12, 6, CR, 2); p.line(12, 12, 16, 14, AU, 2)
    p.rect(11, 11, 13, 13, IC_RED); p.px(12, 12, CR)

def ic_check(p):
    p.poly([(3, 12), (6, 8), (10, 12), (17, 4), (21, 7), (11, 20)], IC_GRN)
    p.poly([(3, 12), (6, 8), (10, 12), (11, 11), (6, 6), (2, 11)], IC_GRN_L)
    p.line(17, 4, 21, 7, IC_GRN_L, 1)
    p.px(19, 3, CR); p.px(20, 3, CR)

def ic_cross(p):
    p.line(5, 5, 19, 19, IC_RED, 4); p.line(19, 5, 5, 19, IC_RED, 4)
    p.line(5, 5, 19, 19, IC_PINK, 1); p.line(19, 5, 5, 19, IC_PINK, 1)
    p.px(4, 4, IC_RED); p.px(20, 4, IC_RED); p.px(4, 20, IC_RED); p.px(20, 20, IC_RED)
    p.px(12, 12, IC_PINK)

def ic_arrow_right(p):
    p.rect(2, 9, 13, 14, AU)
    p.hline(2, 13, 9, CR); p.hline(2, 13, 14, AU_D)
    p.poly([(12, 3), (22, 11.5), (22, 12.5), (12, 21)], CR)
    p.poly([(12, 18), (20.5, 12), (12, 12)], AU)
    p.line(13, 7, 19, 12, CR, 1)
    p.px(22, 12, CR); p.px(2, 9, CR); p.px(2, 14, AU_D)

def ic_arrow_left(p):
    p.rect(9, 9, 20, 14, AU)
    p.hline(9, 20, 9, CR); p.hline(9, 20, 14, AU_D)
    p.poly([(11, 3), (1, 11.5), (1, 12.5), (11, 21)], CR)
    p.poly([(11, 18), (2.5, 12), (11, 12)], AU)
    p.line(10, 7, 4, 12, CR, 1)
    p.px(1, 12, CR); p.px(20, 9, CR); p.px(20, 14, AU_D)

def ic_book(p):
    p.poly([(2, 5), (8, 6), (11, 8), (11, 20), (8, 18), (3, 17)], CR)
    p.poly([(22, 5), (16, 6), (13, 8), (13, 20), (16, 18), (21, 17)], CR_D)
    p.poly([(12, 8), (14, 7), (14, 20), (12, 21)], AU_D)
    p.line(12, 8, 12, 20, AU, 2)
    p.line(4, 8, 9, 9, AU_D, 1); p.line(4, 11, 9, 12, AU_D, 1); p.line(4, 14, 8, 15, AU_D, 1)
    p.line(15, 9, 20, 8, AU_D, 1); p.line(15, 12, 20, 11, AU_D, 1); p.line(15, 15, 19, 14, AU_D, 1)
    p.poly([(17, 6), (19, 6), (19, 13), (18, 15), (17, 13)], IC_RED)
    p.px(3, 5, CR); p.px(21, 5, AU); p.px(13, 5, IC_CYAN_L); p.px(11, 3, IC_CYAN_L)

def ic_chest(p):
    p.rect(4, 11, 19, 20, AU_D)
    p.rect(5, 12, 18, 19, AU)
    p.poly([(3, 11), (5, 6), (9, 4), (15, 4), (19, 6), (21, 11)], AU)
    p.poly([(5, 10), (7, 7), (10, 5), (14, 5), (17, 7), (19, 10)], IC_YEL)
    p.hline(6, 10, 6, CR); p.hline(13, 16, 6, CR)
    for xx in (7, 16):
        p.rect(xx, 5, xx + 1, 20, AU_D); p.vline(xx, 6, 19, CR_D)
    p.rect(4, 19, 19, 21, AU_D); p.hline(4, 19, 19, CR_D)
    p.rect(10, 11, 13, 15, CR); p.px(11, 13, IC_OUT); p.px(12, 14, IC_OUT); p.px(11, 14, IC_OUT)
    p.px(18, 5, CR); p.px(19, 4, CR); p.px(3, 13, IC_CYAN_L)

def ic_boss(p):
    # horns
    p.poly([(6, 8), (3, 6), (1, 1), (5, 3), (8, 5)], CR)
    p.poly([(18, 8), (21, 6), (23, 1), (19, 3), (16, 5)], CR)
    p.line(4, 5, 2, 2, CR_D, 1); p.line(20, 5, 22, 2, CR_D, 1)
    # helm
    p.ellipse(12, 11, 6.5, 6.8, IC_VIO)
    p.ellipse(11.2, 10, 4.6, 5.0, "#5a4090")
    p.rect(7, 14, 17, 21, IC_VIO)
    p.poly([(12, 16), (15, 21), (9, 21)], "#2a1c4e")
    p.line(12, 5, 12, 16, AU_D, 2); p.line(12, 5, 12, 10, CR, 1)
    p.poly([(6, 9), (7, 7), (9, 6), (10, 8), (9, 10)], AU) if False else None
    # glowing eyes
    p.poly([(6, 10), (10, 11), (10, 13), (7, 13)], IC_OUT); p.poly([(18, 10), (14, 11), (14, 13), (17, 13)], IC_OUT)
    p.rect(7, 11, 9, 12, IC_ORG); p.rect(14, 11, 16, 12, IC_ORG)
    p.px(8, 11, IC_YEL); p.px(15, 11, IC_YEL)
    p.line(7, 15, 8, 20, AU, 2); p.line(17, 15, 16, 20, AU, 2); p.line(8, 20, 16, 20, AU_D, 1)
    p.px(12, 2, IC_RED); p.px(12, 3, IC_PINK)

def ic_coin(p):
    p.ellipse(12, 12, 9.5, 9.5, AU_D)
    p.ellipse(12, 12, 8.8, 8.8, AU)
    p.ring(12, 12, 8.8, 8.8, CR_D)
    p.ring(12, 12, 6.6, 6.6, AU_D)
    p.poly([(12, 6), (16, 12), (12, 18), (8, 12)], CR)
    p.poly([(12, 8), (14, 12), (12, 16), (10, 12)], IC_YEL)
    p.px(12, 12, AU_D); p.px(7, 7, CR); p.px(8, 6, CR); p.px(17, 17, AU_D); p.px(16, 18, AU_D)
    p.poly([(15, 3), (18, 3), (19, 5), (16, 5)], IC_CYAN_L) if False else None
    p.px(19, 6, IC_CYAN_L); p.px(20, 8, IC_CYAN)

def ic_scroll(p):
    p.rect(5, 5, 18, 19, CR)
    p.poly([(14, 5), (18, 5), (18, 19), (14, 19)], CR_D)
    p.rect(4, 3, 19, 6, AU); p.hline(4, 19, 3, IC_YEL); p.ellipse(4, 4.5, 1.5, 1.8, AU_D); p.ellipse(19, 4.5, 1.5, 1.8, AU)
    p.rect(4, 18, 19, 21, AU); p.hline(4, 19, 21, AU_D); p.ellipse(4, 19.5, 1.5, 1.8, AU_D); p.ellipse(19, 19.5, 1.5, 1.8, AU_D)
    p.line(7, 9, 11, 9, AU_D, 1); p.line(7, 12, 11, 12, AU_D, 1); p.line(7, 15, 10, 15, AU_D, 1)
    p.rect(14, 8, 16, 13, IC_RED); p.rect(14, 15, 16, 16, IC_RED); p.px(14, 8, IC_PINK)
    p.poly([(10, 22), (12, 20), (14, 22), (12, 23)], IC_RED)
    p.px(6, 6, CR); p.px(17, 6, CR_D)

def ic_eye(p):
    p.poly([(1, 12), (6, 6), (12, 4), (18, 6), (23, 12), (18, 18), (12, 20), (6, 18)], CR)
    p.line(2, 12, 6, 7, CR); p.line(18, 7, 22, 12, CR_D); p.line(2, 12, 6, 17, CR_D)
    p.ellipse(12, 12, 5.2, 5.2, IC_VIO)
    p.ellipse(12, 12, 4.0, 4.0, IC_CYAN)
    p.ellipse(12, 12, 2.2, 2.2, IC_OUT)
    p.px(10, 10, CR); p.px(11, 9, CR); p.px(14, 14, IC_CYAN_L)
    p.px(12, 3, IC_CYAN_L); p.px(20, 8, IC_CYAN); p.px(20, 16, IC_VIO_L); p.px(3, 9, IC_CYAN_L)

def ic_sound(p):
    p.poly([(2, 9), (6, 9), (11, 4), (11, 20), (6, 15), (2, 15)], CR)
    p.poly([(3, 10), (6, 10), (9, 7), (9, 17), (6, 14), (3, 14)], AU)
    p.line(10, 5, 10, 19, AU_D, 1)
    arc(p, 10, 12, 5.5, 6.0, -0.75, 0.75, IC_CYAN, 2, 10)
    arc(p, 10, 12, 9.5, 10.0, -0.72, 0.72, IC_CYAN_L, 2, 12)
    p.px(20, 5, IC_CYAN_L); p.px(22, 12, IC_CYAN); p.px(20, 19, IC_CYAN_L)

def ic_gear(p):
    p.ellipse(12, 12, 8.6, 8.6, AU)
    for k in range(8):
        ang = k * math.pi / 4 + math.pi / 8
        dx, dy = math.cos(ang), math.sin(ang)
        px_, py_ = -dy, dx
        tx, ty = 12 + dx * 9.4, 12 + dy * 9.4
        p.poly([(tx - px_ * 2.4, ty - py_ * 2.4), (tx + dx * 2.6 - px_ * 1.8, ty + dy * 2.6 - py_ * 1.8),
                (tx + dx * 2.6 + px_ * 1.8, ty + dy * 2.6 + py_ * 1.8), (tx + px_ * 2.4, ty + py_ * 2.4)], AU)
    p.ellipse(12, 12, 7.2, 7.2, AU)
    p.ring(12, 12, 7.2, 7.2, CR_D)
    p.ellipse(12, 12, 6.0, 6.0, AU_D)
    p.ellipse(12, 12, 3.4, 3.4, IC_OUT)
    p.ring(12, 12, 3.6, 3.6, CR)
    p.ellipse(13, 13, 2.2, 2.2, "#261c2c") if False else None
    p.px(8, 6, CR); p.px(9, 5, CR); p.px(6, 9, CR); p.px(16, 18, AU_D)

ICON_FUNCS = [
    ic_sword, ic_bow, ic_staff, ic_heart, ic_flask, ic_soul, ic_dash, ic_crit,
    ic_shield, ic_boot, ic_lock, ic_key, ic_boon, ic_armor, ic_map, ic_skull,
    ic_star, ic_crown, ic_ember, ic_clock, ic_check, ic_cross, ic_arrow_right, ic_arrow_left,
    ic_book, ic_chest, ic_boss, ic_coin, ic_scroll, ic_eye, ic_sound, ic_gear,
]
ICON_NAMES = [
    "sword", "bow", "staff", "heart", "flask", "soul", "dash", "crit", "shield", "boot", "lock", "key",
    "boon", "armor", "map", "skull", "star", "crown", "ember", "clock", "check", "cross", "arrow_right", "arrow_left",
    "book", "chest", "boss", "merchant_coin", "quest_scroll", "eye", "sound", "gear",
]


def gen_icons():
    t0 = time.time()
    cols, rows, cell = 8, 4, 24
    atlas = Image.new("RGBA", (cols * cell, rows * cell), (0, 0, 0, 0))
    cell_imgs = []
    for i, fn in enumerate(ICON_FUNCS):
        p = Pix(cell, cell)
        fn(p)
        p.outline(IC_OUT)
        p.rimlight("#ffffff", 70, top=True, left=False)
        im = Image.fromarray(p.a, "RGBA")
        cell_imgs.append(im)
        atlas.paste(im, ((i % cols) * cell, (i // cols) * cell), im)
    path = os.path.join(OUT, "ui_icons.png")
    atlas.save(path, compress_level=6)
    print("  ui_icons.png  %dx%d  %.1fs" % (atlas.size[0], atlas.size[1], time.time() - t0))
    return atlas


# ----------------------------------------------------------------------------
#  VIGNETTE + PARTICLE
# ----------------------------------------------------------------------------

def gen_vignette():
    w, h = 640, 360
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - (w - 1) / 2.0) / ((w - 1) / 2.0)
    ny = (yy - (h - 1) / 2.0) / ((h - 1) / 2.0)
    # superellipse radius: 1.0 at edge midpoints, ~1.26 at corners
    r = (np.abs(nx) ** 3.0 + np.abs(ny) ** 3.0) ** (1.0 / 3.0)
    # smooth elliptical falloff from transparent center to dark corners
    t = np.clip((r - 0.34) / (1.27 - 0.34), 0.0, 1.0)
    s = t * t * (3 - 2 * t)
    alpha = 0.64 * s
    # tiny ordered dither on the alpha ramp to kill banding
    alpha = alpha + (bayer(h, w) * (1.0 / 255.0)) * 1.2
    alpha = np.clip(alpha, 0.0, 0.66)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA")
    path = os.path.join(OUT, "vignette.png")
    im.save(path, compress_level=6)
    # measured stats
    print("  vignette.png  640x360  centre alpha=%.2f edge=%.2f corner=%.2f" % (
        alpha[h // 2, w // 2], alpha[h // 2, 0], alpha[0, 0]))
    return im


def gen_particle():
    n = 8
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    c = (n - 1) / 2.0
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / 4.0
    a = np.clip(1.0 - d, 0, 1) ** 1.6
    # quantize to a few soft steps, keep centre solid
    a = np.floor(a * 6.0 + 0.5) / 6.0
    rgba = np.zeros((n, n, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA")
    path = os.path.join(OUT, "fx_particle.png")
    im.save(path, compress_level=6)
    print("  fx_particle.png  8x8")
    return im


def build_manifest():
    """Write tools/bg_manifest.json describing every generated output."""
    entries = []

    def add(name, kind, desc, opaque, tileable_x=False, **extra):
        path = os.path.join(OUT, name)
        if not os.path.exists(path):
            return
        with Image.open(path) as im:
            w, h = im.size
            mode = im.mode
        e = {"file": "assets/sprites/" + name, "kind": kind, "width": w, "height": h, "mode": mode,
             "opaque": opaque, "tileable_x": tileable_x, "description": desc,
             "bytes": os.path.getsize(path)}
        e.update(extra)
        entries.append(e)

    add("bg_title.png", "background", "Title screen: ruined kingdom under a bruised twilight sky with the broken Eternal Flame beacon cathedral, pale moon, ash and framing ruins. No baked text.", True)
    add("bg_sanctuary.png", "background", "Sanctuary interior: ruined chapel / forge-hall with arches, broken stained glass, banners, a central warm brazier glow and a readable stone floor band in the bottom 90 px.", True)
    regions = [
        ("r1", "Fallen Kingdom", "Twilight indigo sky, pale moon, ruined castle towers, rooftops, broken aqueduct and collapsed bridge, ember windows.",
         "Darker rooftops, shattered walls, bare banners and leafless trees."),
        ("r2", "Hollow Mines", "Deep teal cavern with huge stalactites and stalagmites, faint cyan/amber crystal veins.",
         "Dark rock arches, mine support beams, hanging chains, cyan and amber crystal clusters."),
        ("r3", "Cursed Forest", "Sickly green and violet misty forest with layered tree silhouettes, pale violet glow and fireflies.",
         "Huge gnarled trunks, hanging roots and vines, luminous mushrooms and thorns."),
        ("r4", "Sunken Cathedral", "Drowned blue/indigo cathedral with flooded vault arches, a huge broken stained-glass rose window and light shafts.",
         "Giant stone pillars and arches, hanging bells, broken pews and water reflections."),
        ("r5", "Ashen Citadel", "Black and crimson citadel under a volcanic sky glow, fortress towers, furnaces, lava and smoke plumes.",
         "Jagged spiked battlements, chains, braziers and lava-lit cracks."),
        ("r6", "Heart of Cinders", "Surreal swirling ember void with a colossal dying flame column inside a broken cage, broken rings and floating rock islands.",
         "Charred arch ribs, floating embers and crystalline ash spires."),
    ]
    for rid, rname, fdesc, ndesc in regions:
        add("bg_%s_far.png" % rid, "parallax_far", "%s - far layer (opaque sky + distant scenery, tiles horizontally). %s" % (rname, fdesc),
            True, True, region=rid, region_name=rname, layer="far")
        add("bg_%s_near.png" % rid, "parallax_near", "%s - near layer (transparent upper area, silhouette scenery in the lower ~65%%, tiles horizontally). %s" % (rname, ndesc),
            False, True, region=rid, region_name=rname, layer="near")
    add("props.png", "atlas", "World prop atlas, 8 columns x 4 rows of 32x32 cells, row-major order 0..31, transparent background.",
        False, False, columns=8, rows=4, cell_width=32, cell_height=32, item_count=32,
        items=[{"index": i, "name": n} for i, n in enumerate(PROP_NAMES)],
        draw_scale="1x-3x")
    add("ui_icons.png", "atlas", "UI icon atlas, 8 columns x 4 rows of 24x24 cells, row-major order 0..31, transparent background, light/white-gold linework with region accents.",
        False, False, columns=8, rows=4, cell_width=24, cell_height=24, item_count=32,
        items=[{"index": i, "name": n} for i, n in enumerate(ICON_NAMES)])
    add("vignette.png", "overlay", "640x360 RGBA black vignette, transparent center, up to ~64%% black at corners and edges, smooth elliptical falloff; stretch over the 1280x720 viewport.", False)
    add("fx_particle.png", "particle", "8x8 RGBA white / alpha-falloff ember dot for particles.", False)
    manifest = {
        "game": "ASHENBOUND",
        "generator": "tools/gen_bg.py",
        "deterministic": True,
        "libraries": ["Pillow", "numpy"],
        "view_resolution": [1280, 720],
        "art_direction": "dark-fantasy pixel art; limited dithered palettes; concentric-step glow halos; no Gaussian blur; no baked text; no downloaded or third-party assets",
        "tile_size": [32, 32],
        "total_bytes": sum(e["bytes"] for e in entries),
        "outputs": entries,
    }
    path = os.path.join(ROOT, "tools", "bg_manifest.json")
    with open(path, "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print("  tools/bg_manifest.json  (%d outputs, %.1f KB total)" % (len(entries), manifest["total_bytes"] / 1024.0))
    return manifest


if __name__ == "__main__":
    t_all = time.time()
    os.makedirs(OUT, exist_ok=True)
    prev = os.path.isdir("/tmp/prev")
    which = sys.argv[1:] if len(sys.argv) > 1 else ["all"]

    def sel(name):
        return name in which or "all" in which

    if sel("title"):
        im = gen_title()
        if prev:
            im.resize((640, 360), Image.LANCZOS).save("/tmp/prev/title_small.png")
    if sel("sanctuary"):
        im = gen_sanctuary()
        if prev:
            im.resize((640, 360), Image.LANCZOS).save("/tmp/prev/sanct_small.png")
    for rid, fn_far, fn_near in (("r1", r1_far, r1_near), ("r2", r2_far, r2_near), ("r3", r3_far, r3_near),
                                 ("r4", r4_far, r4_near), ("r5", r5_far, r5_near), ("r6", r6_far, r6_near)):
        if sel(rid):
            fim = fn_far()
            nim = fn_near()
            if prev:
                comp = Image.alpha_composite(fim.convert("RGBA"), nim.convert("RGBA")).resize((640, 360), Image.LANCZOS)
                comp.save("/tmp/prev/%s_comp.png" % rid)
    if sel("props"):
        im = gen_props()
        if prev:
            bgp = Image.new("RGBA", im.size, (24, 22, 34, 255))
            bgp.alpha_composite(im)
            bgp.resize((768, 384), Image.NEAREST).save("/tmp/prev/props_dark.png")
    if sel("icons") or sel("misc"):
        im = gen_icons()
        if prev:
            bgp = Image.new("RGBA", im.size, (20, 17, 30, 255))
            bgp.alpha_composite(im)
            bgp.resize((576, 288), Image.NEAREST).save("/tmp/prev/icons_dark.png")
    if sel("misc"):
        gen_vignette()
        gen_particle()
    if sel("manifest") or "all" in which:
        build_manifest()
    print("Total: %.1fs" % (time.time() - t_all))
