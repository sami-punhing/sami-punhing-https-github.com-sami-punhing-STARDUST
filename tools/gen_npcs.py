#!/usr/bin/env python3
"""Generates high-detail painted pixel-art NPC sprites (6 Sanctuary characters)
plus the arched portrait alcove used in the NPC dialogue screen.
Run: python3 tools/gen_npcs.py
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "sprites")
S = 3
W, H = 112, 128


def C(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def new_canvas():
    return Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))


def _pts(pts):
    return [(x * S, y * S) for x, y in pts]


def poly(img, pts, col, a=255):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).polygon(_pts(pts), fill=col + (a,))
    img.alpha_composite(layer)


def grad(img, pts, c0, c1, a0=255, a1=255, vertical=True):
    xs = [p[0] * S for p in pts]
    ys = [p[1] * S for p in pts]
    x0 = max(0, int(math.floor(min(xs))))
    y0 = max(0, int(math.floor(min(ys))))
    x1 = min(img.size[0] - 1, int(math.ceil(max(xs))))
    y1 = min(img.size[1] - 1, int(math.ceil(max(ys))))
    if x1 < x0 or y1 < y0:
        return
    w = x1 - x0 + 1
    h = y1 - y0 + 1
    mask = Image.new("L", (w, h), 0)
    rel = [((x * S) - x0, (y * S) - y0) for x, y in pts]
    ImageDraw.Draw(mask).polygon(rel, fill=255)
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    if vertical:
        t = np.linspace(0.0, 1.0, h)[:, None]
        tv = np.repeat(t, w, axis=1)
    else:
        t = np.linspace(0.0, 1.0, w)[None, :]
        tv = np.repeat(t, h, axis=0)
    c0a = np.array(c0, dtype=np.float32)
    c1a = np.array(c1, dtype=np.float32)
    rgb = c0a[None, None, :] * (1.0 - tv[:, :, None]) + c1a[None, None, :] * tv[:, :, None]
    aa = a0 + (a1 - a0) * tv
    arr[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    arr[:, :, 3] = np.clip(aa, 0, 255).astype(np.uint8)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(Image.fromarray(arr, "RGBA"), (x0, y0), mask)
    img.alpha_composite(layer)


def ell(img, cx, cy, rx, ry, col, a=255):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=col + (a,))
    img.alpha_composite(layer)


def ell_grad(img, cx, cy, rx, ry, c0, c1, a0=255, a1=255, vertical=True):
    pts = []
    # approximate ellipse with polygon for gradient fill
    for i in range(28):
        th = i / 28.0 * math.tau
        pts.append((cx + math.cos(th) * rx, cy + math.sin(th) * ry))
    grad(img, pts, c0, c1, a0, a1, vertical)


def line(img, pts, col, width=1.0, a=255):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).line(_pts(pts), fill=col + (a,), width=max(1, int(round(width * S))), joint="curve")
    img.alpha_composite(layer)


def capsule(img, p1, p2, w1, w2, col, a=255, hi=None, dark=None, light_side=1.0):
    """Tapered limb capsule from p1 (width w1) to p2 (width w2)."""
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 0.001:
        return
    nx, ny = -dy / L, dx / L
    pts = [
        (x1 + nx * w1 * 0.5, y1 + ny * w1 * 0.5),
        (x2 + nx * w2 * 0.5, y2 + ny * w2 * 0.5),
        (x2 - nx * w2 * 0.5, y2 - ny * w2 * 0.5),
        (x1 - nx * w1 * 0.5, y1 - ny * w1 * 0.5),
    ]
    poly(img, pts, col, a)
    ell(img, x1, y1, w1 * 0.5, w1 * 0.5, col, a)
    ell(img, x2, y2, w2 * 0.5, w2 * 0.5, col, a)
    if dark is not None:
        s = light_side
        d_pts = [
            (x1 + nx * w1 * 0.5 * s, y1 + ny * w1 * 0.5 * s),
            (x2 + nx * w2 * 0.5 * s, y2 + ny * w2 * 0.5 * s),
            (x2 + nx * w2 * 0.14 * s, y2 + ny * w2 * 0.14 * s),
            (x1 + nx * w1 * 0.14 * s, y1 + ny * w1 * 0.14 * s),
        ]
        poly(img, d_pts, dark, int(a * 0.55))
    if hi is not None:
        s = -light_side
        h_pts = [
            (x1 + nx * w1 * 0.34 * s - dx / L * 1.5, y1 + ny * w1 * 0.34 * s - dy / L * 1.5),
            (x2 + nx * w2 * 0.34 * s - dx / L * 1.5, y2 + ny * w2 * 0.34 * s - dy / L * 1.5),
            (x2 + nx * w2 * 0.14 * s - dx / L * 1.5, y2 + ny * w2 * 0.14 * s - dy / L * 1.5),
            (x1 + nx * w1 * 0.14 * s - dx / L * 1.5, y1 + ny * w1 * 0.14 * s - dy / L * 1.5),
        ]
        poly(img, h_pts, hi, int(a * 0.5))


def rivet(img, x, y, col=C("#d8b06a"), dark=C("#3a2a1c")):
    ell(img, x, y, 1.35, 1.35, dark)
    ell(img, x - 0.2, y - 0.25, 0.85, 0.85, col)


def finish(img, name, outline_col=(18, 13, 18)):
    small = img.resize((W, H), Image.LANCZOS)
    arr = np.array(small)
    alpha = arr[:, :, 3]
    mask = Image.fromarray((alpha > 46).astype(np.uint8) * 255, "L")
    dil = mask.filter(ImageFilter.MaxFilter(3))
    darr = np.array(dil)
    out = np.zeros_like(arr)
    oc = np.array(outline_col, dtype=np.uint8)
    edge = (darr > 80) & (alpha <= 46)
    out[edge, :3] = oc
    out[edge, 3] = 255
    base = Image.fromarray(out, "RGBA")
    base.alpha_composite(Image.fromarray(arr, "RGBA"))
    path = os.path.join(OUT, name)
    base.save(path, compress_level=6)
    return base


# ===========================================================================
# ORLA — THE BLACKSMITH
# ===========================================================================
def draw_orla():
    img = new_canvas()
    iron = C("#6a727e")
    iron_h = C("#c7d0db")
    iron_d = C("#343943")
    leather = C("#5a3d2c")
    leather_d = C("#2b1d18")
    leather_h = C("#8a6042")
    crimson = C("#8d302c")
    crimson_d = C("#4c191b")
    crimson_h = C("#c14b3b")
    skin = C("#c88f63")
    skin_d = C("#8b583c")
    skin_h = C("#e7b688")
    hair = C("#7d3022")
    hair_d = C("#451712")
    hair_h = C("#c15a35")
    brass = C("#cf9843")
    warm = C("#ffb066")
    # back leg / boots (wide confident stance)
    capsule(img, (48, 82), (43, 104), 15, 12, C("#2f282d"), hi=C("#443940"), dark=C("#191418"))
    capsule(img, (43, 103), (40, 118), 12, 10, leather_d, hi=leather, dark=C("#1a100e"))
    grad(img, [(33, 115), (48, 115), (49, 122), (31, 122)], leather_d, C("#38251c"), vertical=True)
    poly(img, [(31, 120), (50, 120), (50, 123), (30, 123)], C("#1e1412"))
    capsule(img, (64, 82), (69, 103), 16, 13, C("#332b30"), hi=C("#473c44"), dark=C("#191418"))
    capsule(img, (69, 102), (74, 117), 13, 11, leather, hi=leather_h, dark=leather_d)
    grad(img, [(66, 114), (85, 114), (87, 122), (65, 122)], leather, leather_d)
    poly(img, [(65, 120), (88, 120), (88, 123), (65, 123)], C("#1e1412"))
    ell(img, 77, 121.5, 11, 1.6, C("#b7895c"), 120)
    # tunic torso (broad shoulders)
    grad(img, [(36, 46), (50, 41), (64, 41), (79, 46), (74, 84), (42, 84)], crimson, crimson_d)
    # tunic side shading and folds
    poly(img, [(68, 44), (78, 47), (74, 84), (66, 84)], crimson_d, 110)
    poly(img, [(40, 49), (47, 45), (48, 69), (41, 74)], crimson_h, 120)
    # apron
    grad(img, [(43, 53), (70, 53), (73, 102), (39, 102)], leather, leather_d)
    poly(img, [(43, 53), (48, 53), (46, 101), (39, 102)], leather_h, 90)
    poly(img, [(66, 54), (70, 54), (73, 102), (68, 101)], C("#2a1c17"), 120)
    # apron neck strap
    line(img, [(49, 44), (55, 54), (62, 54), (66, 44)], leather_d, 2.0)
    # apron chest pocket + tool loops
    poly(img, [(49, 64), (63, 64), (63, 73), (49, 73)], C("#3d2b23"), 180)
    line(img, [(50, 66), (62, 66)], leather_h, 1.0, 160)
    # tongs hanging from belt
    line(img, [(67, 82), (71, 95)], iron_d, 1.2)
    line(img, [(69, 82), (74, 94)], iron, 1.0)
    # waist belt and buckle
    poly(img, [(41, 80), (73, 80), (73, 86), (41, 86)], C("#241915"))
    line(img, [(42, 81), (72, 81)], leather_h, 1.0, 150)
    poly(img, [(52, 79), (60, 79), (61, 87), (51, 87)], brass)
    poly(img, [(54, 81), (58, 81), (58, 85), (54, 85)], C("#3c2a1a"))
    # neck and upper chest
    grad(img, [(50, 38), (62, 38), (64, 47), (48, 47)], skin, skin_d)
    # left arm (viewer left) hand on hip
    capsule(img, (38, 50), (29, 68), 12, 10, crimson, hi=crimson_h, dark=crimson_d)
    capsule(img, (29, 67), (34, 80), 10, 8.5, crimson, hi=crimson_h, dark=crimson_d)
    # rolled cuff
    poly(img, [(29, 69), (39, 71), (38, 76), (28, 74)], C("#a13b31"))
    # bare muscular forearm + leather bracer
    capsule(img, (34, 79), (44, 86), 8.5, 7.0, skin, hi=skin_h, dark=skin_d)
    capsule(img, (37, 81), (42, 84), 9.0, 8.2, leather_d, hi=leather_h, dark=C("#170f0d"))
    ell(img, 45, 86.5, 4.4, 3.6, skin)
    ell(img, 46.5, 87.5, 2.4, 1.6, skin_d, 150)
    # right arm (viewer right) holding hammer shaft
    capsule(img, (76, 50), (86, 66), 12, 10.5, crimson, hi=crimson_h, dark=crimson_d)
    capsule(img, (86, 66), (87, 76), 10, 9, crimson, hi=crimson_h, dark=crimson_d)
    poly(img, [(81, 69), (92, 68), (92, 73), (81, 75)], C("#a13b31"))
    capsule(img, (87, 77), (88, 79), 8.6, 8.0, skin, hi=skin_h, dark=skin_d)
    # heavy hammer leaning at her side
    hx, hy = 94.0, 36.0
    grad(img, [(hx - 7, hy), (hx + 7, hy), (hx + 10, 118), (hx - 4, 118)], C("#8a623c"), C("#3c281a"))
    grad(img, [(hx + 2, hy), (hx + 7, hy), (hx + 10, 118), (hx + 5, 118)], C("#4b3220"), C("#211510"))
    # shaft wrap
    for yy in range(70, 86, 5):
        line(img, [(hx - 5 + (yy - 70) * 0.05, yy), (hx + 8, yy)], C("#c9a86a"), 1.2, 160)
    # hammer head (big blocky iron forge hammer resting near ground)
    grad(img, [(82, 107), (108, 107), (110, 121), (80, 121)], iron, iron_d)
    poly(img, [(82, 107), (108, 107), (107, 111), (83, 111)], iron_h, 190)
    poly(img, [(81, 116), (109, 116), (110, 121), (80, 121)], C("#272c34"))
    line(img, [(83, 108.5), (107, 108.5)], C("#eef4ff"), 0.9, 180)
    rivet(img, 86, 114, iron_h, iron_d)
    rivet(img, 104, 114, iron_h, iron_d)
    # hand over shaft
    ell(img, 89, 79, 4.0, 4.2, skin)
    line(img, [(86.5, 80), (90.5, 79)], skin_d, 1.0, 150)
    line(img, [(86.5, 77.5), (90.5, 76.5)], skin_d, 0.8, 120)
    # shoulder guard on left shoulder + rivets
    grad(img, [(30, 46), (43, 42), (46, 53), (32, 57)], leather, leather_d)
    poly(img, [(31, 46), (42, 43), (43, 47), (32, 50)], leather_h, 160)
    rivet(img, 34, 50)
    rivet(img, 40, 48)
    # head
    ell(img, 57, 32, 9.2, 10.8, skin_d)
    ell_grad(img, 56.5, 31.0, 8.4, 9.8, skin_h, skin, vertical=False)
    # face shading
    ell(img, 62, 34, 4.0, 6.0, skin_d, 90)
    ell(img, 52, 34, 2.6, 4.2, skin_h, 90)
    # hair mass / swept back
    grad(img, [(46, 28), (50, 20), (61, 19), (68, 24), (69, 32), (65, 27), (57, 25), (50, 29)], hair, hair_d)
    poly(img, [(50, 23), (60, 20), (65, 24)], hair_h, 170)
    # hair bun
    ell(img, 68, 25, 5.4, 5.0, hair_d)
    ell(img, 67.5, 24.2, 4.2, 3.8, hair)
    ell(img, 66.5, 23.2, 2.2, 1.8, hair_h, 190)
    # thick braid over her left shoulder (viewer left)
    braid_pts = [(47, 37), (43, 44), (42, 52), (40, 60), (39, 68), (37, 75)]
    for i in range(len(braid_pts) - 1):
        capsule(img, braid_pts[i], braid_pts[i + 1], 5.6, 5.0, hair_d if i % 2 else hair)
        ell(img, braid_pts[i][0] - 0.6, braid_pts[i][1], 1.9, 2.1, hair_h, 140)
    ell(img, 37, 77, 2.4, 2.6, brass)
    # goggles pushed up onto forehead
    line(img, [(49, 25), (64, 24)], leather_d, 2.2)
    for gx in [51.0, 61.5]:
        ell(img, gx, 24.2, 4.4, 3.9, C("#2a211d"))
        ell(img, gx, 24.2, 3.5, 3.0, brass)
        ell(img, gx - 0.3, 24.0, 2.5, 2.1, C("#6a4b2c"))
        ell(img, gx - 1.0, 23.4, 1.1, 0.8, C("#f0c37a"), 190)
    # face features
    line(img, [(51.0, 30.0), (55.2, 29.0)], hair_d, 1.1)
    line(img, [(58.6, 29.0), (62.8, 30.0)], hair_d, 1.1)
    ell(img, 54.0, 32.6, 1.5, 1.35, C("#2a1812"))
    ell(img, 60.5, 32.6, 1.5, 1.35, C("#2a1812"))
    ell(img, 53.6, 32.2, 0.6, 0.55, C("#ffcf7c"))
    ell(img, 60.1, 32.2, 0.6, 0.55, C("#ffcf7c"))
    # nose and mouth (confident half-smile)
    line(img, [(56.8, 32.5), (57.4, 36.2), (55.6, 36.8)], skin_d, 1.0)
    line(img, [(52.2, 39.3), (56.0, 40.2), (60.0, 39.0)], C("#6e3128"), 1.1)
    ell(img, 56.0, 40.0, 2.0, 0.8, skin_h, 150)
    # soot smudge on cheek
    ell(img, 61.8, 36.2, 2.5, 1.5, C("#3c2a24"), 110)
    ell(img, 47.8, 35.4, 1.5, 1.1, C("#e4b28a"), 150)
    # warm forge rim light on right side
    poly(img, [(70, 46), (78, 48), (74, 84), (69, 84)], warm, 70)
    line(img, [(62, 20), (68, 25), (68, 35)], warm, 1.2, 110)
    line(img, [(82, 45), (87, 67), (89, 78)], warm, 1.2, 90)
    line(img, [(102, 106), (109, 108)], C("#ffe0a8"), 1.0, 170)
    return finish(img, "npc_orla.png")


# ===========================================================================
# THE ARCHIVIST
# ===========================================================================
def draw_archivist():
    img = new_canvas()
    indigo = C("#334174")
    indigo_d = C("#1a2142")
    indigo_h = C("#6d84c6")
    slate = C("#3f4860")
    gold = C("#c9a45a")
    gold_h = C("#f0d18a")
    skin = C("#d5b59a")
    skin_d = C("#9d7e69")
    skin_h = C("#eed2b8")
    beard = C("#c9c6bd")
    beard_d = C("#85847f")
    cyan = C("#9fe0ff")
    # robe hem / feet
    ell(img, 44, 121, 9, 3.6, C("#1c1b24"))
    ell(img, 68, 121, 9, 3.6, C("#1c1b24"))
    # long robe body flaring out
    grad(img, [(36, 44), (52, 40), (68, 42), (80, 50), (86, 122), (28, 122)], indigo, indigo_d)
    # robe folds
    poly(img, [(42, 53), (46, 53), (48, 121), (39, 122)], indigo_d, 130)
    poly(img, [(61, 50), (65, 50), (66, 121), (61, 122)], C("#161c38"), 130)
    poly(img, [(72, 51), (76, 53), (82, 121), (76, 121)], indigo_h, 70)
    poly(img, [(33, 116), (36, 108), (38, 122), (31, 122)], indigo_d, 210)
    poly(img, [(82, 111), (86, 121), (78, 122)], indigo_d, 190)
    # front slate stole panel with gold trim
    grad(img, [(49, 45), (63, 45), (65, 122), (46, 122)], C("#47526e"), C("#232a40"))
    line(img, [(49.5, 46), (47.2, 121)], gold, 1.1, 220)
    line(img, [(62.5, 46), (64.8, 121)], gold, 1.1, 220)
    # little golden rune marks on stole
    for ry in [58, 69, 81, 93, 105]:
        line(img, [(54.0, ry), (56.0, ry + 2.0), (58.0, ry)], gold_h, 0.9, 180)
        line(img, [(56.0, ry - 1.0), (56.0, ry + 3.2)], gold, 0.9, 170)
    # wide sleeves: left sleeve holding tome, right sleeve resting
    capsule(img, (39, 48), (31, 70), 16, 19, indigo, hi=indigo_h, dark=indigo_d)
    poly(img, [(24, 67), (35, 66), (39, 82), (27, 85)], slate)
    grad(img, [(25, 67), (35, 67), (38, 82), (27, 84)], slate, indigo_d)
    capsule(img, (75, 48), (84, 68), 15, 17, indigo, hi=indigo_h, dark=indigo_d)
    grad(img, [(78, 64), (90, 66), (88, 82), (76, 82)], slate, indigo_d)
    # shoulder mantle / cowl with layered collar
    grad(img, [(33, 43), (45, 35), (67, 35), (79, 43), (76, 55), (64, 51), (55, 54), (46, 51), (35, 55)], C("#3d4a80"), C("#1e2648"))
    poly(img, [(35, 43), (45, 37), (55, 40), (50, 47), (38, 50)], indigo_h, 100)
    line(img, [(35, 54), (45, 50), (55, 53), (65, 50), (77, 54)], gold, 1.3, 230)
    line(img, [(37, 56), (46, 53), (55, 56), (64, 53), (75, 56)], C("#151a30"), 0.9, 160)
    # gold clasp at throat
    ell(img, 55, 54, 3.2, 3.2, C("#3a2c1c"))
    ell(img, 55, 54, 2.4, 2.4, gold)
    ell(img, 54.4, 53.4, 1.0, 1.0, gold_h)
    # neck
    grad(img, [(50, 36), (60, 36), (61, 45), (49, 45)], skin, skin_d)
    # open tome held in left hand
    # cover
    grad(img, [(31, 68), (48, 66), (63, 73), (61, 86), (44, 80), (27, 82)], C("#6b3a2a"), C("#3c1e18"))
    # pages left/right with perspective
    grad(img, [(33, 67), (46, 68), (45, 80), (30, 79)], C("#f0e6cd"), C("#cfc2a3"))
    grad(img, [(46, 68), (60, 72), (58, 83), (45, 80)], C("#e8dcc0"), C("#b9aa8c"))
    line(img, [(46, 68), (45, 80)], C("#7b6549"), 0.9, 200)
    # page text lines
    for i in range(4):
        line(img, [(34, 70.5 + i * 2.1), (43, 71.0 + i * 2.1)], C("#6d5a44"), 0.7, 140)
        line(img, [(48, 72.0 + i * 2.1), (57, 74.0 + i * 2.1)], C("#6d5a44"), 0.7, 140)
    # hand on book
    ell(img, 31, 78, 4.0, 3.2, skin)
    line(img, [(28, 78), (32, 80)], skin_d, 0.8, 150)
    # right hand holding scroll
    grad(img, [(83, 73), (89, 74), (89, 96), (82, 95)], C("#e6d8ba"), C("#a89472"))
    line(img, [(85.5, 75), (85.5, 95)], C("#8a7558"), 0.8, 160)
    ell(img, 86, 74, 3.6, 3.0, skin)
    ell(img, 86, 94, 3.2, 2.6, skin_d)
    line(img, [(83, 78), (89, 79)], C("#8f3d33"), 1.4)
    # satchel on side + keys
    grad(img, [(72, 78), (82, 78), (84, 95), (71, 95)], C("#5c3c28"), C("#322017"))
    line(img, [(72, 83), (83, 83)], gold, 1.0, 170)
    ell(img, 77, 87, 2.0, 2.0, gold)
    # head and hood shadow
    ell(img, 55, 29, 13, 15, C("#18203c"))
    # hood outer rim
    grad(img, [(42, 31), (44, 20), (55, 15), (66, 20), (69, 32), (65, 27), (55, 21), (46, 27)], indigo, indigo_d)
    line(img, [(44, 23), (55, 16), (65, 21)], indigo_h, 1.2, 150)
    line(img, [(43, 32), (46, 26), (55, 22)], gold, 1.0, 190)
    line(img, [(67, 32), (64, 26), (55, 22)], gold, 1.0, 190)
    # face (older, gaunt)
    ell_grad(img, 55, 31.5, 7.4, 9.4, skin_h, skin, 255, 255, vertical=True)
    ell(img, 59.5, 33, 3.2, 5.5, skin_d, 90)
    ell(img, 50.8, 33.5, 2.2, 3.6, skin_h, 100)
    # temple hair
    ell(img, 48.0, 26.5, 3.2, 2.6, C("#d5d3cc"))
    ell(img, 62.0, 26.5, 3.2, 2.6, C("#b9b7b1"))
    # spectacles
    for gx in [51.5, 59.0]:
        ell(img, gx, 31.2, 3.4, 3.2, C("#2b2622"), 190)
        ell(img, gx, 31.2, 2.6, 2.5, C("#d9ecf5"), 120)
        ell(img, gx - 0.7, 30.4, 1.1, 0.9, C("#ffffff"), 175)
        line(img, [(gx - 2.4, 31.2), (gx + 2.4, 31.2)], gold, 0.8, 220)
        line(img, [(gx, 28.5), (gx, 34.0)], gold, 0.8, 200)
    line(img, [(54.4, 31.0), (56.2, 31.0)], gold, 0.8, 200)
    line(img, [(47.8, 31.0), (48.4, 30.0)], gold, 0.8, 190)
    # eyes behind lenses
    ell(img, 51.7, 31.2, 1.0, 0.9, C("#23324e"))
    ell(img, 58.8, 31.2, 1.0, 0.9, C("#23324e"))
    # brows
    line(img, [(48.7, 28.6), (54.0, 27.7)], beard_d, 1.1)
    line(img, [(56.6, 27.7), (61.8, 28.6)], beard_d, 1.1)
    # nose
    line(img, [(55.1, 31.5), (54.7, 35.4), (56.4, 36.2)], skin_d, 0.95)
    # long grey beard and moustache
    grad(img, [(48.5, 37), (55, 38), (62.0, 37), (63.5, 45), (60, 54), (56, 60), (52, 57), (47.5, 49)], beard, beard_d)
    poly(img, [(51, 39), (55, 41), (59, 39), (58, 46), (54.5, 50), (51.5, 45)], C("#a6a49d"), 150)
    line(img, [(49.3, 37.6), (55.0, 39.4), (60.8, 37.6)], C("#e3e1d9"), 1.3)
    for bx in [50.5, 53.8, 57.2, 60.0]:
        line(img, [(bx, 42), (bx - (bx - 55) * 0.12, 54)], beard_d, 0.7, 110)
    # floating quill (pale blue glowing) held near right hand
    line(img, [(88, 70), (94, 52)], C("#b9e7ff"), 1.2)
    for i in range(4):
        yy = 54 + i * 3.5
        xx = 93.4 - i * 1.0
        poly(img, [(xx, yy), (xx + 5.5, yy - 3.0 + i * 0.2), (xx + 2.2, yy + 2.8)], C("#9fdcff"), 190 - i * 32)
    ell(img, 94, 51, 1.5, 1.9, C("#e8f8ff"))
    # cool rim light from left
    line(img, [(34, 47), (29, 70), (28, 84)], cyan, 1.1, 100)
    line(img, [(44, 22), (54, 16), (61, 18)], cyan, 1.0, 120)
    line(img, [(37, 58), (33, 96), (31, 118)], C("#9fd8ff"), 1.1, 70)
    return finish(img, "npc_archivist.png")


# ===========================================================================
# VESPER — THE MERCHANT
# ===========================================================================
def draw_vesper():
    img = new_canvas()
    ochre = C("#b7802f")
    ochre_d = C("#6e481b")
    ochre_h = C("#e8ba5a")
    teal = C("#1f4d4d")
    teal_h = C("#3f8c83")
    teal_d = C("#102929")
    cream = C("#e8dabd")
    cream_d = C("#a99673")
    leather = C("#523725")
    leather_d = C("#291a13")
    leather_h = C("#835a38")
    skin = C("#c98f68")
    skin_d = C("#8b5b42")
    skin_h = C("#e9b68c")
    hair = C("#2f211e")
    hair_h = C("#5d4234")
    coin = C("#f0c65a")
    # legs: dark trousers + cuffed boots, relaxed stance
    capsule(img, (48, 88), (45, 106), 14, 11, C("#2c3038"), hi=C("#454a55"), dark=C("#16181d"))
    capsule(img, (45, 104), (42, 118), 11, 10, leather, hi=leather_h, dark=leather_d)
    grad(img, [(36, 114), (51, 114), (52, 122), (34, 122)], leather, C("#2e1d14"))
    poly(img, [(34, 120), (53, 120), (53, 123), (33, 123)], C("#18100d"))
    capsule(img, (62, 88), (66, 105), 14, 11.5, C("#30343d"), hi=C("#484e5a"), dark=C("#16181d"))
    capsule(img, (66, 103), (69, 117), 11.5, 10, leather, hi=leather_h, dark=leather_d)
    grad(img, [(62, 114), (79, 114), (81, 122), (61, 122)], leather, C("#2e1d14"))
    poly(img, [(61, 120), (82, 120), (82, 123), (61, 123)], C("#18100d"))
    ellipse_hint = ell(img, 73, 121.2, 10, 1.4, C("#b0825a"), 100)
    # big merchant backpack behind right side
    grad(img, [(68, 46), (92, 44), (96, 82), (72, 86)], leather, leather_d)
    poly(img, [(72, 48), (88, 45), (90, 54), (72, 58)], leather_h, 120)
    line(img, [(70, 57), (92, 54)], leather_d, 1.5, 170)
    # rolled blanket on top of pack
    capsule(img, (68, 43), (93, 40), 11, 11, teal, hi=teal_h, dark=teal_d)
    ell(img, 93.5, 40, 4.2, 5.6, C("#234f4e"))
    ell(img, 93.5, 40, 2.4, 3.6, C("#3d7b72"))
    # pack straps and trinkets
    line(img, [(76, 45), (74, 85)], C("#c9a45a"), 1.0, 170)
    line(img, [(87, 43), (90, 82)], C("#c9a45a"), 1.0, 150)
    # hanging vials and pouch
    ell(img, 82, 84, 3.0, 4.2, C("#7d2c2c"))
    ell(img, 81.5, 82.8, 1.4, 1.6, C("#e8a06a"), 170)
    line(img, [(82, 78), (82, 81)], C("#d8c8a4"), 1.0)
    ell(img, 88, 85, 2.8, 3.8, C("#2f7a4a"))
    ell(img, 87.5, 83.8, 1.2, 1.4, C("#9fe0a0"), 170)
    ell(img, 77, 90, 4.5, 4.0, leather_d)
    ell(img, 76.5, 89.2, 3.4, 3.0, leather)
    # long coat body, wide flaring hem
    grad(img, [(39, 46), (54, 43), (70, 46), (81, 68), (88, 114), (64, 116), (58, 86), (52, 115), (32, 113), (34, 70)], ochre, ochre_d)
    # coat inner shadow / opening
    grad(img, [(52, 48), (63, 48), (65, 86), (59, 112), (53, 110), (50, 86)], teal_d, C("#162322"))
    # vest and shirt front
    grad(img, [(51, 47), (61, 47), (62, 80), (51, 80)], teal, teal_d)
    grad(img, [(53, 46), (59, 46), (60, 64), (53, 64)], cream, cream_d)
    line(img, [(56, 47), (57, 79)], C("#26201d"), 1.1, 220)
    for by in [53, 60, 67, 74]:
        rivet(img, 56.2, by, C("#e2bf6a"), C("#3a2a18"))
    # coat lapels
    grad(img, [(42, 47), (52, 45), (51, 64), (42, 70)], ochre_h, ochre)
    grad(img, [(62, 45), (72, 48), (71, 68), (63, 63)], C("#d9a94b"), ochre)
    line(img, [(43, 48), (51, 66)], ochre_h, 1.0, 180)
    line(img, [(71, 50), (63, 65)], ochre_d, 1.0, 170)
    # coat folds and hem tatters
    poly(img, [(34, 70), (40, 73), (38, 112), (32, 112)], ochre_d, 110)
    poly(img, [(68, 68), (77, 68), (85, 113), (75, 114)], ochre_d, 110)
    poly(img, [(44, 80), (48, 82), (46, 114), (40, 113)], ochre_h, 70)
    poly(img, [(73, 78), (80, 82), (86, 110), (80, 112)], ochre_h, 80)
    poly(img, [(32, 108), (35, 114), (30, 116)], ochre_d, 200)
    poly(img, [(86, 103), (89, 110), (83, 113)], ochre_d, 190)
    # red sash tied at waist
    grad(img, [(41, 78), (70, 75), (74, 85), (43, 90)], C("#8f342d"), C("#491716"))
    poly(img, [(43, 80), (48, 79), (47, 88), (42, 88)], C("#b84e3c"), 150)
    # sash tail hanging at left hip
    grad(img, [(41, 88), (47, 88), (45, 105), (38, 103)], C("#8f342d"), C("#3f1414"))
    # belt and coin pouch
    poly(img, [(44, 84), (71, 81), (72, 86), (44, 90)], C("#2d1e17"))
    ell(img, 62, 85, 5.2, 4.6, leather_d)
    ell(img, 61.5, 84.2, 4.0, 3.6, leather)
    rivet(img, 61.5, 83.4, coin, C("#5a3a18"))
    # left arm holding out a brass lantern (viewer left)
    capsule(img, (41, 50), (31, 68), 12, 11, ochre, hi=ochre_h, dark=ochre_d)
    capsule(img, (31, 68), (35, 79), 11, 9.5, ochre, hi=ochre_h, dark=ochre_d)
    grad(img, [(27, 69), (35, 70), (37, 77), (29, 77)], ochre_h, ochre)
    # hand
    ell(img, 33.5, 82, 4.2, 3.8, skin)
    line(img, [(31, 82), (36, 83)], skin_d, 0.8, 150)
    # lantern hanging from left hand
    line(img, [(33.5, 85), (30, 93)], C("#8f723a"), 1.2)
    line(img, [(33.5, 85), (38, 93)], C("#8f723a"), 1.2)
    ell(img, 34, 98, 6.2, 7.2, C("#3a2a18"))
    grad(img, [(30, 93), (38, 93), (39, 104), (29, 104)], C("#ffcf6a"), C("#c96a2e"))
    ell(img, 34, 98.5, 3.6, 4.6, C("#ffe6a0"))
    ell(img, 33.5, 97.5, 2.0, 2.6, C("#fff7cf"))
    line(img, [(28, 91), (40, 91)], C("#b08540"), 1.7)
    line(img, [(29, 105), (39, 105)], C("#b08540"), 1.5)
    line(img, [(29, 94), (29, 104)], C("#8f6a34"), 1.0)
    line(img, [(39, 94), (39, 104)], C("#8f6a34"), 1.0)
    ell(img, 34, 90, 2.0, 2.2, C("#c9a45a"))
    # right arm: hand on hip / tossing a coin
    capsule(img, (71, 49), (81, 64), 12, 11, ochre, hi=ochre_h, dark=ochre_d)
    capsule(img, (81, 64), (76, 78), 11, 9.5, ochre, hi=ochre_h, dark=ochre_d)
    poly(img, [(74, 66), (84, 67), (83, 73), (73, 72)], C("#d9a94b"))
    # hand holding up a gold coin near chest/shoulder
    ell(img, 72, 61, 4.0, 3.8, skin)
    line(img, [(68, 59), (74, 58)], skin_d, 1.0, 150)
    ell(img, 64, 56, 3.4, 3.4, C("#6a4a1c"))
    ell(img, 64, 56, 2.7, 2.7, C("#e8bd5a"))
    ell(img, 63.2, 55.0, 1.1, 1.1, C("#fff1b8"))
    line(img, [(64, 54), (64, 58)], C("#9c742c"), 0.8, 200)
    # neck
    grad(img, [(50, 40), (61, 40), (62, 48), (49, 48)], skin, skin_d)
    # scarf collar / cravat
    poly(img, [(47, 45), (56, 48), (64, 44), (62, 52), (54, 54), (46, 51)], C("#e8dabd"))
    line(img, [(48, 47), (55, 50), (62, 47)], C("#b8a684"), 1.0, 170)
    # hair dark, curling at sides and long behind
    grad(img, [(44, 35), (47, 25), (57, 21), (67, 27), (69, 41), (66, 53), (62, 43), (59, 33), (50, 31), (46, 42)], hair, C("#1a1211"))
    poly(img, [(48, 28), (57, 23), (63, 27)], hair_h, 140)
    # face (roguish woman, sly grin)
    ell_grad(img, 56, 36.5, 7.6, 9.2, skin_h, skin, vertical=True)
    ell(img, 60.5, 38, 3.0, 5.2, skin_d, 90)
    ell(img, 51.5, 37.5, 2.0, 3.4, skin_h, 90)
    # hair fringe over forehead
    poly(img, [(47.5, 29), (55, 26), (63, 29), (60, 32), (54, 30), (49, 34)], hair, 235)
    # brows and eyes
    line(img, [(51.4, 34.2), (55.4, 33.2)], hair, 1.15)
    line(img, [(58.2, 33.3), (62.6, 34.4)], hair, 1.15)
    ell(img, 53.6, 36.3, 1.6, 1.25, C("#1f1918"))
    ell(img, 60.4, 36.3, 1.6, 1.25, C("#1f1918"))
    ell(img, 53.0, 35.9, 0.65, 0.55, C("#f2d08a"))
    ell(img, 59.8, 35.9, 0.65, 0.55, C("#f2d08a"))
    # nose & sly mouth
    line(img, [(56.9, 36.0), (57.5, 39.6), (55.7, 40.2)], skin_d, 0.95)
    line(img, [(52.4, 42.2), (56.6, 43.4), (61.0, 41.8)], C("#7b362e"), 1.15)
    ell(img, 56.4, 43.3, 2.0, 0.8, skin_h, 150)
    # cheek shadow and earring
    ell(img, 48.2, 39.2, 1.7, 1.3, C("#e3af88"), 160)
    ell(img, 47.4, 40.6, 1.5, 1.6, C("#e8bd5a"))
    ell(img, 47.3, 40.5, 0.7, 0.8, C("#fff0b0"))
    # hat: broad brim + curled crown with band, tilted
    grad(img, [(25, 29), (38, 24), (55, 22), (75, 24), (91, 30), (86, 36), (66, 36), (55, 34), (38, 36), (27, 34)], C("#4a3222"), C("#261812"))
    grad(img, [(43, 24), (47, 14), (57, 12), (67, 16), (67, 25), (55, 27)], C("#523824"), C("#2a1b14"))
    poly(img, [(47, 15), (56, 12.5), (64, 15.5), (55, 18)], C("#7a5536"), 130)
    # hat band in ochre and gold buckle
    grad(img, [(42, 22), (67, 20), (68, 25), (42, 26)], ochre, ochre_d)
    poly(img, [(52, 20.5), (59, 20.2), (59.5, 24.8), (52.5, 25.0)], C("#2a1b12"))
    ell(img, 55.8, 22.7, 2.1, 1.9, coin)
    # hat feather sweeping out to the right
    feather_pts = [(64, 21), (76, 14), (90, 8), (98, 4), (96, 10), (88, 16), (74, 21), (66, 24)]
    grad(img, feather_pts, C("#3f9c95"), C("#163f40"))
    line(img, [(65, 21.5), (78, 15), (94, 7)], C("#8fded0"), 1.1, 190)
    for i in range(4):
        bx = 70 + i * 5.5
        by = 19.0 - i * 2.6
        line(img, [(bx, by), (bx + 4.0, by - 3.4)], C("#67c5ba"), 0.8, 150)
    # warm lantern rim light on left side
    line(img, [(37, 50), (30, 68), (27, 79)], C("#ffd68a"), 1.3, 130)
    line(img, [(43, 46), (52, 43)], C("#ffe0a0"), 1.0, 100)
    line(img, [(29, 96), (28, 104)], C("#fff0c0"), 1.2, 150)
    return finish(img, "npc_vesper.png")


# ===========================================================================
# MORGRAVE — THE BONEKEEPER
# ===========================================================================
def draw_morgrave():
    img = new_canvas()
    moss = C("#44523f")
    moss_d = C("#1f2820")
    moss_h = C("#839672")
    bone = C("#ddd5bd")
    bone_d = C("#8a836d")
    bone_h = C("#f4efdd")
    green = C("#9cf5bd")
    green_d = C("#2c7c55")
    wood = C("#4a3929")
    wood_h = C("#7c6345")
    skin = C("#b9bfa8")
    skin_d = C("#767d6d")
    # ragged cloak / shroud body
    grad(img, [(38, 44), (52, 40), (68, 42), (79, 50), (88, 122), (24, 122)], moss, moss_d)
    # tattered hem points
    for tx, th, tw in [(27, 10, 8), (36, 6, 7), (47, 12, 8), (59, 8, 8), (70, 11, 8), (81, 8, 9)]:
        poly(img, [(tx - tw * 0.5, 111), (tx + tw * 0.5, 111), (tx + 1.5, 122 + th * 0.2), (tx - 2.0, 121)], moss_d if tx % 2 else C("#2b352b"), 235)
    # vertical ragged folds
    poly(img, [(41, 54), (45, 53), (43, 116), (35, 120)], moss_d, 130)
    poly(img, [(63, 50), (68, 51), (74, 114), (66, 121)], C("#1a221b"), 135)
    poly(img, [(48, 60), (53, 61), (55, 114), (48, 116)], moss_h, 50)
    poly(img, [(73, 58), (80, 64), (84, 112), (77, 116)], moss_h, 60)
    # inner robe / ribcage-like front sash
    grad(img, [(49, 50), (62, 50), (64, 114), (47, 114)], C("#343e34"), C("#171d18"))
    line(img, [(48.5, 54), (46.8, 112)], bone_d, 0.9, 150)
    line(img, [(62.5, 54), (64.2, 112)], bone_d, 0.9, 150)
    # feather mantle across shoulders (layered feathers, dark & pale tips)
    feather_specs = [
        (35, 48, 29, 58, moss_h, moss_d), (41, 45, 35, 60, C("#56664d"), moss_d),
        (48, 43, 44, 58, C("#6f8270"), moss_d), (55, 43, 53, 57, C("#56664d"), moss_d),
        (62, 43, 64, 58, C("#6f8270"), moss_d), (69, 45, 74, 60, C("#56664d"), moss_d),
        (76, 48, 83, 58, moss_h, moss_d),
    ]
    for (x1, y1, x2, y2, c, cd) in feather_specs:
        capsule(img, (x1, y1), (x2, y2), 7.0, 2.6, cd)
        capsule(img, (x1, y1 - 0.8), (x2, y2 - 0.8), 4.4, 1.6, c)
        line(img, [(x1, y1), (x2, y2)], bone, 0.7, 110)
    # bone beads / necklace with small skull
    line(img, [(45, 47), (50, 55), (56, 59), (62, 55), (67, 47)], bone_d, 1.2)
    for bx, by in [(47, 51), (51, 56), (61, 56), (65, 51)]:
        ell(img, bx, by, 1.7, 1.7, bone)
        ell(img, bx - 0.3, by - 0.3, 0.7, 0.7, bone_h)
    ell(img, 56, 59, 3.5, 3.9, bone_d)
    ell(img, 56, 58.6, 2.9, 3.3, bone)
    ell(img, 54.9, 58.4, 0.8, 0.9, C("#1a2019"))
    ell(img, 57.1, 58.4, 0.8, 0.9, C("#1a2019"))
    line(img, [(55.4, 60.6), (56.6, 60.6)], bone_d, 0.7, 180)
    # neck and gaunt face under deep hood
    grad(img, [(51, 35), (60, 35), (61, 44), (50, 44)], skin, skin_d)
    # deep hood shape
    grad(img, [(40, 34), (42, 22), (50, 15), (59, 14), (67, 19), (71, 32), (66, 40), (60, 32), (55, 28), (50, 31), (45, 41)], moss, moss_d)
    line(img, [(43, 25), (51, 18), (59, 17)], moss_h, 1.2, 160)
    line(img, [(42, 36), (46, 27), (54, 23)], bone_d, 0.9, 150)
    line(img, [(69, 34), (65, 26), (58, 22)], bone_d, 0.9, 150)
    # face: gaunt pale, hollow cheeks
    ell(img, 55, 33.0, 7.0, 9.2, C("#1e261f"))
    ell_grad(img, 55, 33.4, 5.9, 8.4, C("#c8ceb8"), skin, vertical=True)
    ell(img, 59.0, 35.5, 2.7, 5.0, skin_d, 110)
    ell(img, 51.3, 34.2, 1.4, 3.0, C("#d9dfca"), 120)
    # sunken eyes with spectral green glow
    ell(img, 52.2, 32.6, 2.4, 2.0, C("#1a201b"))
    ell(img, 58.4, 32.6, 2.4, 2.0, C("#1a201b"))
    ell(img, 52.3, 32.6, 1.25, 1.25, green)
    ell(img, 58.3, 32.6, 1.25, 1.25, green)
    ell(img, 52.0, 32.2, 0.55, 0.55, C("#f0fff4"))
    ell(img, 58.0, 32.2, 0.55, 0.55, C("#f0fff4"))
    # brows and wrinkles
    line(img, [(49.2, 29.8), (54.2, 30.2)], C("#3a4439"), 1.1)
    line(img, [(56.6, 30.2), (61.4, 29.6)], C("#3a4439"), 1.1)
    line(img, [(53.0, 26.4), (57.4, 26.2)], skin_d, 0.7, 140)
    # nose
    line(img, [(55.2, 33.0), (54.6, 37.2), (56.5, 38.0)], skin_d, 0.95)
    # thin mouth and chin
    line(img, [(52.6, 40.6), (55.4, 41.4), (58.0, 40.3)], C("#394238"), 1.0)
    # wisps of white hair escaping hood
    line(img, [(46.5, 27.0), (44.2, 34.0), (43.6, 40.0)], C("#d5d6ca"), 1.2, 180)
    line(img, [(63.0, 26.5), (66.0, 33.0), (66.6, 39.0)], C("#bfc2b6"), 1.1, 170)
    # antler / branch crown growing from hood
    def branch(pts, w0, w1, col, hi):
        for i in range(len(pts) - 1):
            t0 = i / max(1, len(pts) - 1)
            t1 = (i + 1) / max(1, len(pts) - 1)
            capsule(img, pts[i], pts[i + 1], w0 * (1 - t0 * 0.55) + w1 * t0 * 0.55, w0 * (1 - t1 * 0.55) + w1 * t1 * 0.55, col)
        line(img, pts, hi, 0.7, 170)
    branch([(46, 24), (40, 15), (34, 9), (28, 5)], 3.4, 1.0, C("#8d8671"), C("#ded7bf"))
    branch([(39, 15), (39, 8), (36, 3)], 2.4, 0.9, C("#8d8671"), C("#ded7bf"))
    branch([(47, 22), (42, 19), (37, 20)], 2.2, 0.8, C("#8d8671"), C("#ded7bf"))
    branch([(64, 24), (70, 15), (77, 8), (83, 3)], 3.4, 1.0, C("#8d8671"), C("#ded7bf"))
    branch([(71, 14), (72, 7), (75, 2)], 2.4, 0.9, C("#8d8671"), C("#ded7bf"))
    branch([(64, 22), (70, 19), (75, 20)], 2.2, 0.8, C("#8d8671"), C("#ded7bf"))
    # little green glow at antler tips
    for (gx, gy) in [(28, 5), (83, 3)]:
        ell(img, gx, gy, 2.0, 2.0, green, 110)
        ell(img, gx, gy, 0.9, 0.9, C("#f0fff4"), 200)
    # gnarled soul staff at viewer right
    staff_pts = [(86, 122), (87, 94), (85, 66), (88, 40), (86, 22), (80, 12)]
    for i in range(len(staff_pts) - 1):
        capsule(img, staff_pts[i], staff_pts[i + 1], 4.2 if i < 3 else 3.4, 3.6 if i < 3 else 2.2, wood)
    line(img, [(84, 120), (85, 96), (83.5, 68), (86, 42), (84, 24), (80, 14)], wood_h, 0.9, 180)
    # twisting branch at staff top
    capsule(img, (86, 24), (92, 16), 2.6, 1.6, wood)
    capsule(img, (86, 22), (78, 18), 2.2, 1.4, wood)
    # hanging bone charms and green soul lantern
    line(img, [(89, 28), (88, 42)], bone_d, 0.9)
    for j in range(3):
        line(img, [(91, 46 + j * 2.5), (95, 50 + j * 3.5)], bone_d, 0.8)
        ell(img, 95.5, 50.5 + j * 3.5, 1.0, 1.8, bone)
    # soul lantern (cage of bone/wood with glowing green orb)
    ell(img, 88, 48, 4.4, 5.0, C("#18201a"))
    ell(img, 88, 48, 3.3, 4.0, green_d)
    ell(img, 88, 48, 2.2, 2.9, green)
    ell(img, 87.6, 47.0, 1.0, 1.4, C("#f0fff5"))
    line(img, [(84, 43), (92, 43)], bone, 1.1)
    line(img, [(84, 53), (92, 53)], bone, 1.1)
    line(img, [(84, 43), (84, 53)], bone_d, 0.8)
    line(img, [(92, 43), (92, 53)], bone_d, 0.8)
    ell(img, 86, 44, 1.7, 1.5, bone)
    ell(img, 90, 44, 1.7, 1.5, bone)
    line(img, [(88, 40), (88, 43)], wood_h, 1.0)
    # bony hands: right gripping staff, left raised with green glow
    capsule(img, (75, 54), (83, 74), 9, 7, moss, hi=moss_h, dark=moss_d)
    ell(img, 85.5, 76, 4.2, 4.6, skin)
    for fy in [73.5, 76.0, 78.5]:
        line(img, [(82.5, fy), (89.0, fy + 0.4)], bone_d, 1.1)
        ell(img, 89.2, fy + 0.4, 1.0, 1.1, bone)
    capsule(img, (37, 54), (30, 72), 9, 7, moss, hi=moss_h, dark=moss_d)
    # left bony hand with green spell light
    ell(img, 29.5, 76, 3.8, 4.2, skin)
    for i in range(3):
        ang = -1.9 + i * 0.55
        x2 = 29.5 + math.cos(ang) * 7.2
        y2 = 76 + math.sin(ang) * 6.4
        capsule(img, (29.5, 76), (x2, y2), 2.2, 1.3, bone)
    ell(img, 28.6, 76.5, 6.2, 6.8, green, 45)
    ell(img, 28.8, 76.0, 3.0, 3.4, green, 120)
    ell(img, 28.4, 75.6, 1.2, 1.4, C("#f2fff5"))
    # spectral green rim / mist touches
    line(img, [(40, 44), (30, 80), (27, 112)], C("#9cf5bd"), 1.1, 80)
    line(img, [(43, 26), (50, 17)], C("#b8ffd2"), 1.0, 100)
    line(img, [(65, 22), (69, 32)], C("#9cf5bd"), 0.9, 80)
    return finish(img, "npc_morgrave.png")


# ===========================================================================
# SER CARROW — THE LOST KNIGHT
# ===========================================================================
def draw_carrow():
    img = new_canvas()
    steel = C("#6d7fa2")
    steel_d = C("#2d3851")
    steel_h = C("#c6d8f2")
    cloth = C("#2a3d69")
    cloth_d = C("#121c36")
    cloth_h = C("#4b67a1")
    gold = C("#b58d4d")
    gold_h = C("#ecd292")
    glow = C("#bfe9ff")
    leather = C("#3a2a24")
    # tattered cape billowing behind (viewer left) and a shorter tail right
    grad(img, [(35, 44), (23, 62), (17, 88), (21, 108), (30, 102), (27, 118), (38, 112), (42, 98), (47, 70)], cloth, cloth_d)
    poly(img, [(22, 102), (21, 112), (27, 108), (28, 118), (34, 112), (31, 102)], cloth_d, 230)
    poly(img, [(27, 64), (22, 88), (26, 92), (33, 70)], cloth_h, 80)
    grad(img, [(72, 45), (85, 58), (94, 86), (92, 104), (84, 100), (87, 114), (76, 106), (73, 78)], cloth, cloth_d)
    poly(img, [(85, 98), (88, 110), (92, 104), (92, 96)], cloth_d, 220)
    # legs / greaves
    capsule(img, (46, 88), (43, 107), 14, 12, steel_d, hi=steel, dark=C("#1a2235"))
    capsule(img, (43, 105), (41, 118), 12, 11, steel, hi=steel_h, dark=steel_d)
    grad(img, [(34, 115), (51, 115), (52, 122), (32, 122)], steel, steel_d)
    poly(img, [(32, 120), (52, 120), (52, 123), (32, 123)], C("#202838"))
    capsule(img, (64, 88), (68, 106), 14, 12, steel_d, hi=steel, dark=C("#1a2235"))
    capsule(img, (68, 104), (72, 117), 12, 11, steel, hi=steel_h, dark=steel_d)
    grad(img, [(64, 114), (82, 114), (83, 122), (63, 122)], steel, steel_d)
    poly(img, [(63, 120), (83, 120), (83, 123), (63, 123)], C("#202838"))
    # breastplate
    grad(img, [(35, 46), (51, 42), (62, 42), (78, 47), (74, 80), (57, 86), (39, 79)], steel, steel_d)
    # center ridge & chest plate highlight
    poly(img, [(53, 44), (58, 44), (60, 80), (54, 82)], steel_h, 120)
    poly(img, [(40, 49), (48, 45), (45, 65), (38, 63)], C("#a8bde0"), 80)
    poly(img, [(66, 48), (77, 50), (74, 79), (66, 79)], steel_d, 130)
    line(img, [(55.5, 44), (56.5, 82)], C("#d9e8ff"), 1.0, 150)
    # faded golden sun emblem on chest
    ell(img, 56, 60, 4.2, 4.2, gold, 190)
    ell(img, 56, 60, 2.4, 2.4, C("#5a4728"), 210)
    for i in range(8):
        th = i / 8.0 * math.tau
        line(img, [(56 + math.cos(th) * 4.0, 60 + math.sin(th) * 4.0), (56 + math.cos(th) * 6.4, 60 + math.sin(th) * 6.4)], gold_h, 0.9, 170)
    # fauld / waist armor
    grad(img, [(40, 78), (73, 78), (75, 90), (38, 90)], C("#4a5a7b"), C("#202a40"))
    line(img, [(39, 83), (74, 82)], steel_h, 0.9, 170)
    line(img, [(38, 88), (74, 87)], steel_d, 1.2, 200)
    # blue tabard hanging from waist with ragged hem and sun sigil
    grad(img, [(47, 84), (64, 84), (66, 108), (57, 114), (49, 108)], cloth, cloth_d)
    poly(img, [(49, 106), (50, 114), (53, 109), (55, 116), (57, 110), (60, 115), (61, 108)], cloth_d, 235)
    line(img, [(48.5, 85), (50.0, 108)], gold, 1.0, 200)
    line(img, [(63.5, 85), (62.5, 108)], gold, 1.0, 200)
    ell(img, 56, 96, 3.2, 3.2, gold, 200)
    ell(img, 56, 96, 1.7, 1.7, cloth_d, 220)
    # pauldrons (layered blue-steel plates with gold rim)
    # left (viewer left)
    grad(img, [(29, 46), (39, 42), (47, 47), (45, 58), (34, 61), (27, 55)], steel, steel_d)
    poly(img, [(30, 46), (39, 43), (45, 47), (42, 51), (33, 52)], steel_h, 130)
    line(img, [(28, 56), (35, 60), (44, 58)], gold, 1.3, 210)
    rivet(img, 34, 51, gold_h, C("#3a2c18"))
    rivet(img, 41, 50, gold_h, C("#3a2c18"))
    # right (viewer right)
    grad(img, [(65, 46), (75, 42), (85, 47), (86, 56), (77, 61), (66, 57)], steel, steel_d)
    poly(img, [(66, 46), (74, 43), (82, 46), (79, 50), (70, 51)], steel_h, 130)
    line(img, [(66, 57), (76, 60), (86, 55)], gold, 1.3, 210)
    rivet(img, 71, 50, gold_h, C("#3a2c18"))
    rivet(img, 79, 51, gold_h, C("#3a2c18"))
    # arms resting on sword pommel: left arm
    capsule(img, (36, 56), (37, 72), 12, 10, steel_d, hi=steel, dark=C("#1a2235"))
    capsule(img, (37, 71), (47, 79), 10, 9, steel, hi=steel_h, dark=steel_d)
    grad(img, [(39, 68), (47, 72), (44, 79), (36, 75)], steel_d, C("#1e273b"))
    line(img, [(37, 72), (44, 78)], gold, 1.0, 180)
    # right arm
    capsule(img, (77, 56), (74, 72), 12, 10, steel_d, hi=steel, dark=C("#1a2235"))
    capsule(img, (74, 71), (64, 80), 10, 9, steel, hi=steel_h, dark=steel_d)
    grad(img, [(68, 70), (79, 68), (81, 76), (72, 79)], steel_d, C("#1e273b"))
    line(img, [(69, 72), (76, 77)], gold, 1.0, 180)
    # sword planted point-down in front
    # blade
    grad(img, [(52, 88), (59, 88), (60, 116), (55.5, 123), (51, 116)], steel_h, steel)
    poly(img, [(55.5, 89), (57.0, 89), (57.4, 115), (55.5, 120)], C("#eaf4ff"), 170)
    line(img, [(55.5, 89), (55.5, 120)], steel_d, 1.0, 190)
    line(img, [(53.3, 90), (53.2, 115)], steel, 0.8, 180)
    # crossguard
    grad(img, [(42, 83), (69, 83), (70, 88), (41, 88)], gold, C("#6e5228"))
    poly(img, [(43, 83), (68, 83), (67, 85), (44, 85)], gold_h, 180)
    ell(img, 42, 85.5, 2.4, 2.6, gold)
    ell(img, 70, 85.5, 2.4, 2.6, gold)
    # grip and pommel
    grad(img, [(53, 74), (58, 74), (58, 84), (53, 84)], leather, C("#1e1411"))
    for gy in [76.5, 79.0, 81.5]:
        line(img, [(53, gy), (58, gy)], C("#8c6a46"), 1.0, 180)
    ell(img, 55.5, 72.5, 4.2, 4.0, C("#6e5228"))
    ell(img, 55.5, 72.2, 3.2, 3.0, gold)
    ell(img, 54.8, 71.5, 1.3, 1.1, glow, 210)
    # gauntlets stacked on pommel
    ell(img, 49.5, 77.5, 5.2, 4.4, steel_d)
    ell(img, 49.0, 76.8, 4.2, 3.5, steel)
    line(img, [(46, 77.5), (52, 78.5)], steel_d, 0.9, 180)
    ell(img, 61.5, 78.5, 5.2, 4.4, steel_d)
    ell(img, 62.0, 77.8, 4.2, 3.5, steel_h, 150)
    ell(img, 61.5, 78.5, 3.7, 3.0, steel)
    line(img, [(58.5, 79), (64.5, 78.0)], steel_d, 0.9, 180)
    # gorget / neck armor
    grad(img, [(46, 40), (56, 37), (66, 40), (68, 47), (55, 50), (43, 47)], steel_d, C("#1c2437"))
    line(img, [(45, 44), (55, 47), (67, 44)], steel_h, 0.9, 180)
    # greathelm
    grad(img, [(46, 30), (47, 19), (55, 15), (63, 18), (66, 29), (65, 40), (55, 44), (46, 40)], steel, steel_d)
    # helm brow highlight
    poly(img, [(49, 21), (55, 16.5), (61, 19.5), (58, 23), (51, 24)], steel_h, 160)
    # center ridge / crest ridge bronze
    poly(img, [(54, 15.5), (57, 15.5), (57.5, 43), (54.5, 43)], C("#4e5d7c"))
    line(img, [(55.6, 16), (55.8, 42)], gold, 1.2, 200)
    # visor slit and breathing vents
    grad(img, [(48, 27.5), (56, 28.5), (64, 27.0), (63, 31.5), (55.5, 33.0), (48.5, 31.5)], C("#0e1524"), C("#1c2a44"))
    line(img, [(48.5, 28.8), (55.5, 30.0), (63.5, 28.2)], C("#0a101c"), 1.2, 230)
    # glowing eyes inside visor
    ell(img, 51.8, 30.2, 1.6, 1.0, glow, 230)
    ell(img, 59.2, 29.8, 1.6, 1.0, glow, 230)
    ell(img, 51.4, 30.0, 0.7, 0.5, C("#ffffff"))
    ell(img, 58.8, 29.6, 0.7, 0.5, C("#ffffff"))
    # visor frame line gold/steel
    line(img, [(47.8, 27.2), (55.5, 28.6), (64.2, 26.8)], steel_h, 1.0, 210)
    line(img, [(48, 32.0), (55.5, 33.6), (63.6, 31.8)], steel_d, 1.1, 220)
    # breathing holes
    for hx in [50.5, 53.5, 56.5, 59.5, 62.0]:
        ell(img, hx, 36.2, 0.7, 0.9, C("#141d2e"))
    # cheek plate seam
    line(img, [(46.5, 24.0), (48.0, 38.0)], steel_d, 0.9, 180)
    line(img, [(64.5, 23.0), (63.5, 38.0)], steel_d, 0.9, 180)
    # helm crest / plume socket gold at top
    poly(img, [(52, 15), (58, 15), (57, 11), (53, 11)], gold)
    poly(img, [(53.5, 11.5), (56.5, 11.5), (56, 9), (54, 9)], gold_h, 190)
    # tattered blue horsehair plume sweeping back-left from crest
    grad(img, [(54, 11), (46, 6), (34, 5), (23, 12), (20, 22), (29, 18), (38, 17), (46, 15), (52, 14)], cloth, cloth_d)
    line(img, [(53, 11), (44, 7.5), (33, 7)], cloth_h, 1.1, 160)
    poly(img, [(23, 12), (18, 18), (21, 24), (26, 18)], cloth_d, 220)
    # tattered shoulder cape edge wrap near neck
    grad(img, [(37, 42), (46, 38), (55, 42), (46, 46)], cloth, cloth_d)
    # icy rim light
    line(img, [(63, 19), (66, 30), (65, 40)], glow, 1.2, 120)
    line(img, [(78, 44), (86, 54), (91, 82)], C("#bfe9ff"), 1.1, 100)
    line(img, [(59, 15), (64, 20)], C("#dff4ff"), 1.0, 120)
    return finish(img, "npc_carrow.png")


# ===========================================================================
# THE FLAME CHILD
# ===========================================================================
def draw_flame_child():
    img = new_canvas()
    cream = C("#dcc09b")
    cream_d = C("#8f7259")
    cream_h = C("#f5e0bd")
    ember = C("#a6372a")
    ember_d = C("#5a1a17")
    ember_h = C("#e0663c")
    skin = C("#e8c6a0")
    skin_d = C("#b08a6a")
    skin_h = C("#f8dfc0")
    hair = C("#ded4c3")
    hair_d = C("#9a9083")
    hair_h = C("#f6f0e2")
    flame = C("#ff9a35")
    flame_h = C("#ffe7a6")
    # bare feet
    ell(img, 45, 120.0, 4.8, 2.4, skin)
    ell(img, 63, 120.0, 4.8, 2.4, skin)
    ell(img, 45, 121.2, 4.2, 1.2, skin_d, 150)
    ell(img, 63, 121.2, 4.2, 1.2, skin_d, 150)
    # oversized cloak outer body (tattered)
    grad(img, [(41, 80), (54, 76), (68, 79), (80, 92), (88, 118), (72, 116), (64, 110), (55, 116), (43, 112), (27, 118), (30, 96)], cream, cream_d)
    # cloak ember-red inner lining/trim edges
    grad(img, [(35, 91), (41, 88), (42, 113), (31, 117)], ember, ember_d)
    poly(img, [(82, 94), (87, 116), (77, 113)], ember, 220)
    # ragged hem cuts
    poly(img, [(27, 116), (32, 109), (36, 118), (34, 122), (29, 121)], C("#7d624d"), 230)
    poly(img, [(48, 112), (54, 116), (58, 109), (61, 117), (55, 121)], C("#8a6c55"), 230)
    poly(img, [(73, 111), (81, 116), (86, 118), (80, 120)], cream_d, 230)
    # cloak folds and highlights
    poly(img, [(38, 84), (44, 82), (42, 108), (35, 114)], cream_h, 130)
    line(img, [(45, 84), (40, 112)], cream_d, 1.1, 160)
    line(img, [(68, 84), (75, 112)], cream_d, 1.1, 170)
    line(img, [(74, 88), (84, 114)], cream_h, 1.1, 130)
    # inner dark tunic / chest shadow
    grad(img, [(47, 82), (63, 82), (65, 112), (45, 112)], C("#33262a"), C("#1b1418"))
    # glowing chest core (Eternal Flame coal)
    ell(img, 55, 92, 10.5, 11.5, ember_h, 45)
    ell(img, 55, 92, 7.2, 8.2, flame, 95)
    ell(img, 55, 92.5, 4.6, 5.2, flame_h, 230)
    ell(img, 55, 92.0, 2.7, 3.2, C("#fffbe8"))
    # tiny ribs of light around core
    for i in range(4):
        th = -2.2 + i * 0.75
        x1 = 55 + math.cos(th) * 4.0
        y1 = 92 + math.sin(th) * 4.6
        x2 = 55 + math.cos(th) * 7.8
        y2 = 92 + math.sin(th) * 9.2
        line(img, [(x1, y1), (x2, y2)], ember_h, 1.0, 140)
    # small hands cupped around a held flame
    ell(img, 49.5, 96.5, 4.0, 3.2, skin)
    ell(img, 60.5, 96.5, 4.0, 3.2, skin)
    ell(img, 48.8, 96.0, 2.4, 1.8, skin_h, 170)
    ell(img, 61.2, 96.0, 2.4, 1.8, skin_h, 170)
    # held flame tuft between hands
    for i in range(3):
        sway = (-2.0 + i * 2.0)
        poly(img, [(52.5 + i * 1.5, 98.0), (55.5 + sway * 0.5, 84.5 - i * 1.2), (58.5, 98.0)], flame if i != 1 else flame_h, 230 if i == 1 else 180)
    ell(img, 55.5, 96.5, 2.0, 2.6, flame_h, 220)
    # shoulder cloak folds / cowl around neck
    grad(img, [(41, 79), (46, 73), (56, 77), (66, 72), (72, 79), (65, 85), (55, 81), (46, 85)], cream_h, cream_d)
    line(img, [(44, 80), (53, 84), (64, 81)], ember, 1.4, 200)
    # neck and head
    grad(img, [(51, 70), (61, 70), (61, 79), (51, 79)], skin, skin_d)
    ell_grad(img, 56, 68.5, 10.2, 10.8, skin_h, skin, vertical=True)
    # soft cheek shading
    ell(img, 64, 71, 3.4, 5.0, skin_d, 90)
    ell(img, 48.5, 70.2, 2.4, 3.2, skin_h, 130)
    ell(img, 49.5, 73.2, 2.6, 1.8, C("#e8a68c"), 90)
    ell(img, 62.5, 73.2, 2.6, 1.8, C("#e8a68c"), 90)
    # messy ash-white hair
    hair_pts = [(44, 67), (43, 59), (48, 56), (51, 58), (53, 53), (58, 56), (62, 52), (66, 57), (70, 59), (69, 66), (65, 63), (61, 65), (55, 62), (50, 65), (47, 63)]
    grad(img, hair_pts, hair_h, hair_d)
    line(img, [(46, 60), (50, 57)], hair_h, 1.0, 190)
    line(img, [(59, 55), (63, 54)], hair_h, 1.0, 180)
    # big expressive eyes (dark with amber ember catchlight)
    ell(img, 52.2, 69.2, 2.2, 2.5, C("#e9dcc5"))
    ell(img, 60.2, 69.2, 2.2, 2.5, C("#e9dcc5"))
    ell(img, 52.4, 69.4, 1.55, 1.9, C("#3a2822"))
    ell(img, 60.4, 69.4, 1.55, 1.9, C("#3a2822"))
    ell(img, 52.7, 69.8, 1.1, 1.35, C("#b5622c"))
    ell(img, 60.7, 69.8, 1.1, 1.35, C("#b5622c"))
    ell(img, 52.0, 68.6, 0.65, 0.65, C("#fff3d2"))
    ell(img, 60.0, 68.6, 0.65, 0.65, C("#fff3d2"))
    line(img, [(49.6, 66.0), (53.8, 65.4)], hair_d, 0.9)
    line(img, [(58.0, 65.4), (62.4, 66.0)], hair_d, 0.9)
    # tiny nose and mouth
    ell(img, 56.2, 72.3, 0.8, 0.7, skin_d, 170)
    line(img, [(53.8, 75.2), (56.0, 75.8), (58.4, 75.2)], C("#8a4c40"), 0.95)
    # small ember crown shards floating above head
    for (cx, cy, r) in [(48, 50, 1.8), (56, 46, 2.2), (64, 50, 1.8)]:
        poly(img, [(cx, cy - r * 1.8), (cx + r, cy), (cx, cy + r * 1.2), (cx - r, cy)], flame)
        ell(img, cx, cy, r * 0.55, r * 0.55, flame_h)
    # warm rim glow
    ellipse = ell(img, 56, 92, 20, 18, flame, 22)
    line(img, [(40, 82), (34, 104)], C("#ffd28a"), 1.2, 110)
    line(img, [(71, 80), (78, 104)], C("#ffd28a"), 1.2, 100)
    line(img, [(66, 62), (69, 66)], C("#fff0c8"), 1.0, 120)
    return finish(img, "npc_flame_child.png")


# ===========================================================================
# PORTRAIT ALCOVE (UI)
# ===========================================================================
def make_alcove():
    S2 = 2
    w, h = 128, 144
    img = Image.new("RGBA", (w * S2, h * S2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    def sc(pts):
        return [(x * S2, y * S2) for x, y in pts]

    # outer stone arch (rounded top, flat base)
    outer = [(8, 138), (8, 44), (12, 26), (24, 12), (44, 6), (84, 6), (104, 12), (116, 26), (120, 44), (120, 138)]
    # draw smooth arch using rounded rectangle + base
    d.rounded_rectangle([8 * S2, 8 * S2, 120 * S2, 138 * S2], radius=32 * S2, fill=(38, 31, 34, 255))
    # inner cavity
    d.rounded_rectangle([14 * S2, 15 * S2, 114 * S2, 132 * S2], radius=26 * S2, fill=(17, 13, 19, 255))
    # inner gradient panel
    inner = img.crop((14 * S2, 15 * S2, 114 * S2, 132 * S2))
    arr = np.array(inner).astype(np.float32)
    hh, ww = arr.shape[:2]
    yy = np.linspace(0, 1, hh)[:, None]
    xx = np.linspace(0, 1, ww)[None, :]
    core = 1.0 - np.minimum(1.0, np.abs(xx - 0.5) * 2.0) * 0.35
    base_top = np.array([26, 21, 29], dtype=np.float32)
    base_bot = np.array([8, 6, 10], dtype=np.float32)
    rgb = base_top[None, None, :] * (1 - yy[:, :, None]) + base_bot[None, None, :] * yy[:, :, None]
    rgb = rgb * core[:, :, None]
    arr[:, :, :3] = rgb
    arr[:, :, 3] = 255
    img.paste(Image.fromarray(arr.astype(np.uint8), "RGBA"), (14 * S2, 15 * S2))
    d = ImageDraw.Draw(img, "RGBA")
    # stone frame highlights and seams (outer arch ring)
    d.rounded_rectangle([8 * S2, 8 * S2, 120 * S2, 138 * S2], radius=32 * S2, outline=(88, 72, 60, 255), width=2 * S2)
    d.rounded_rectangle([10 * S2, 10 * S2, 118 * S2, 136 * S2], radius=30 * S2, outline=(26, 21, 24, 255), width=1 * S2)
    d.rounded_rectangle([14 * S2, 15 * S2, 114 * S2, 132 * S2], radius=26 * S2, outline=(166, 126, 70, 255), width=1 * S2)
    d.rounded_rectangle([16 * S2, 17 * S2, 112 * S2, 130 * S2], radius=24 * S2, outline=(42, 32, 28, 255), width=1 * S2)
    # stone blocks on frame: subtle seams
    for yy2 in [38, 64, 90, 116]:
        d.line(sc([(9, yy2), (14, yy2)]), fill=(24, 19, 22, 220), width=S2)
        d.line(sc([(114, yy2), (119, yy2)]), fill=(24, 19, 22, 220), width=S2)
        d.line(sc([(9, yy2 + 1), (14, yy2 + 1)]), fill=(104, 86, 70, 140), width=S2)
        d.line(sc([(114, yy2 + 1), (119, yy2 + 1)]), fill=(104, 86, 70, 140), width=S2)
    # arch top keystone gem
    gem = [(64, 4), (70, 11), (64, 19), (58, 11)]
    d.polygon(sc(gem), fill=(46, 32, 22, 255))
    d.polygon(sc([(64, 6.5), (67.8, 11.2), (64, 16.4), (60.2, 11.2)]), fill=(224, 154, 74, 255))
    d.polygon(sc([(64, 8.4), (65.8, 11.2), (64, 13.6), (62.2, 11.2)]), fill=(255, 224, 168, 255))
    # gold side filigree hooks
    for sx in [47, 81]:
        d.arc([(sx - 10) * S2, 12 * S2, (sx + 10) * S2, 32 * S2], 200, 340, fill=(182, 140, 82, 255), width=S2)
    # base plinth
    d.rectangle([4 * S2, 133 * S2, 124 * S2, 141 * S2], fill=(42, 34, 35, 255))
    d.rectangle([4 * S2, 133 * S2, 124 * S2, 134 * S2], fill=(146, 116, 76, 255))
    d.rectangle([4 * S2, 139 * S2, 124 * S2, 141 * S2], fill=(22, 18, 20, 255))
    d.rectangle([4 * S2, 133 * S2, 5 * S2, 141 * S2], fill=(24, 20, 22, 255))
    d.rectangle([123 * S2, 133 * S2, 124 * S2, 141 * S2], fill=(24, 20, 22, 255))
    # side rivets
    for ry in [46, 76, 106, 126]:
        for rx in [10.5, 117.5]:
            d.ellipse([(rx - 1.8) * S2, (ry - 1.8) * S2, (rx + 1.8) * S2, (ry + 1.8) * S2], fill=(24, 19, 20, 255))
            d.ellipse([(rx - 1.2) * S2, (ry - 1.4) * S2, (rx + 1.2) * S2, (ry + 0.8) * S2], fill=(222, 178, 104, 255))
    # subtle inner bottom shadow
    d.rectangle([16 * S2, 126 * S2, 112 * S2, 132 * S2], fill=(0, 0, 0, 120))
    small = img.resize((w, h), Image.LANCZOS)
    small.save(os.path.join(OUT, "ui_portrait_alcove.png"), compress_level=6)
    return small


def main():
    os.makedirs(OUT, exist_ok=True)
    made = [draw_orla(), draw_archivist(), draw_vesper(), draw_morgrave(), draw_carrow(), draw_flame_child()]
    alc = make_alcove()
    # preview sheet over dark sanctuary-like color
    names = ["orla", "archivist", "vesper", "morgrave", "carrow", "flame_child"]
    sheet = Image.new("RGBA", (112 * 6, 128 + 150), (22, 18, 28, 255))
    for i, im in enumerate(made):
        sheet.alpha_composite(im, (i * 112, 0))
    sheet.alpha_composite(alc, (112 * 2 + 8, 132))
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.LANCZOS).save("/tmp/npcs_preview.png")
    print("generated NPC sprites + alcove")


if __name__ == "__main__":
    main()
