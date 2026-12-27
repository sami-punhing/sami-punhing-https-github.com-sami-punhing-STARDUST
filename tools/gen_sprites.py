#!/usr/bin/env python3
"""ASHENBOUND - original pixel-art sprite generator (tiles, player, weapons, enemies, bosses).
All artwork is generated procedurally from code in this file. No external art is used.
Usage: python3 tools/gen_sprites.py [all|tiles|weapons|player|enemies|bosses]
"""
import os, sys, math, random
from PIL import Image, ImageDraw
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "sprites")
os.makedirs(OUT, exist_ok=True)
INK = (9, 8, 14, 255)


def C(h, a=255):
    if isinstance(h, tuple):
        return h if len(h) == 4 else (h[0], h[1], h[2], a)
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def mix(c1, c2, t):
    return tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)) + (255,)


def lighten(c, t):
    return mix(c, (255, 255, 255, 255), t)


def darken(c, t):
    return mix(c, (8, 7, 12, 255), t)


def outline(img, color=INK):
    arr = np.array(img).copy()
    a = arr[..., 3] > 30
    pad = np.pad(a, 1)
    dil = np.zeros_like(a)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            dil |= pad[dy:dy + a.shape[0], dx:dx + a.shape[1]]
    ring = dil & ~a
    arr[ring] = color
    return Image.fromarray(arr)


def glow(img, cx, cy, r, color, a1=55, a2=95):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(color[0], color[1], color[2], a1))
    r2 = max(1, int(r * 0.55))
    d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=(color[0], color[1], color[2], a2))
    return Image.alpha_composite(img, ov)


def poly(d, pts, fill):
    d.polygon([(int(x), int(y)) for x, y in pts], fill=fill)


def line(d, pts, fill, w=1):
    d.line([(int(x), int(y)) for x, y in pts], fill=fill, width=w)


def ell(d, x0, y0, x1, y1, fill):
    d.ellipse([int(x0), int(y0), int(x1), int(y1)], fill=fill)


def rect(d, x0, y0, x1, y1, fill):
    d.rectangle([int(x0), int(y0), int(x1), int(y1)], fill=fill)


def disc(d, cx, cy, r, fill):
    d.ellipse([int(cx - r), int(cy - r), int(cx + r), int(cy + r)], fill=fill)


def star_pts(cx, cy, r1, r2, n=5, rot=-math.pi / 2):
    return [(cx + (r1 if i % 2 == 0 else r2) * math.cos(rot + i * math.pi / n),
             cy + (r1 if i % 2 == 0 else r2) * math.sin(rot + i * math.pi / n)) for i in range(n * 2)]


def save(img, name):
    img.save(os.path.join(OUT, name))


# =====================================================================
#  TILES
# =====================================================================
REGION_PAL = {
    1: dict(base="#454a63", dark="#24273c", light="#5d6382", hi="#8b90b0", top="#787e9d", top_hi="#a4a8c6",
            crack="#1b1d2e", accent="#b8864b", spec="#6b7391"),
    2: dict(base="#2f3a48", dark="#17212c", light="#455466", hi="#718698", top="#607386", top_hi="#91a8b6",
            crack="#101820", accent="#4fd0c8", spec="#3a4c5e"),
    3: dict(base="#314234", dark="#17251c", light="#465e47", hi="#708c67", top="#5e7b53", top_hi="#8fb07a",
            crack="#111c14", accent="#8763b5", spec="#3d5240"),
    4: dict(base="#34445d", dark="#1b273b", light="#4d6481", hi="#7c96b5", top="#6a83a3", top_hi="#9cb6d0",
            crack="#101a2a", accent="#c9a45a", spec="#3f5370"),
    5: dict(base="#382c33", dark="#1d151a", light="#53414a", hi="#7d5e63", top="#6b4c4e", top_hi="#966c64",
            crack="#120c10", accent="#ff7a30", spec="#46343a"),
    6: dict(base="#294236", dark="#122119", light="#3c5f4a", hi="#739f7b", top="#547c5c", top_hi="#8ebc8c",
            crack="#0a140f", accent="#b9df5e", spec="#335446"),
    7: dict(base="#3d5773", dark="#1a2a3e", light="#587b9c", hi="#9bc3e3", top="#7da3c7", top_hi="#c6e8fb",
            crack="#0d1828", accent="#dcf6ff", spec="#4b6a8b"),
}


def make_tiles():
    """8x4 atlas of 32px tiles per region. Rows 0-1 are used by TileMap layers; rows 2-3 are spare/background variants."""
    for r, palh in REGION_PAL.items():
        pal = {k: C(v) for k, v in palh.items()}
        atlas = Image.new("RGBA", (8 * 32, 4 * 32), (0, 0, 0, 0))
        for row in range(4):
            for col in range(8):
                tile = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
                d = ImageDraw.Draw(tile)
                rng = random.Random(r * 1000 + row * 50 + col)
                if row in (0, 1) and not (row == 1 and col >= 4):
                    base = pal["base"] if row == 0 or col >= 3 else pal["base"]
                    rect(d, 0, 0, 31, 31, base)
                    # stone brick pattern with dithered texture
                    for _ in range(54):
                        x, y = rng.randrange(32), rng.randrange(32)
                        c = pal["light"] if rng.random() < 0.45 else (pal["dark"] if rng.random() < 0.7 else pal["spec"])
                        d.point((x, y), fill=c)
                    # mortar seams
                    seam = darken(pal["base"], 0.42)
                    for yy in (9, 20):
                        for xx in range(32):
                            if rng.random() < 0.82:
                                d.point((xx, yy + (1 if xx % 9 == 0 else 0)), fill=seam)
                    for row_i, yy in enumerate((0, 10, 21)):
                        off = 8 if row_i % 2 else 0
                        for xx in range(off, 32, 16):
                            line(d, [(xx, yy), (xx, min(31, yy + 9))], seam)
                    # a few cracks / bright flecks
                    if col in (2, 5, 6):
                        cx, cy = rng.randrange(6, 26), rng.randrange(6, 26)
                        line(d, [(cx, cy), (cx + 3, cy + 2), (cx + 2, cy + 6)], pal["crack"])
                        line(d, [(cx + 1, cy + 1), (cx + 4, cy + 1)], pal["hi"])
                    if rng.random() < 0.4:
                        ell(d, rng.randrange(4, 26), rng.randrange(6, 26), 0 + 2, 0 + 2, pal["spec"]) if False else None
                    # moss / accent in cracks
                    if rng.random() < 0.5:
                        ax, ay = rng.randrange(3, 28), rng.randrange(3, 28)
                        line(d, [(ax, ay), (ax + rng.randrange(2, 5), ay - 1)], pal["accent"] if rng.random() < 0.25 else pal["spec"])
                if row == 0:
                    # top surface crust for c0..c3
                    if col <= 3:
                        for x in range(32):
                            h = 5 + (1 if (x * 7 + col * 3) % 5 == 0 else 0) - (1 if (x * 3 + col) % 7 == 0 else 0)
                            for y in range(0, h):
                                c = pal["top_hi"] if y < 2 else pal["top"]
                                d.point((x, y), fill=c)
                            d.point((x, h), fill=pal["dark"] if (x + col) % 3 else pal["hi"])
                        # chipped corners
                        if col == 0:
                            line(d, [(0, 0), (0, 31)], pal["dark"], 2)
                            line(d, [(0, 0), (5, 0)], pal["top_hi"], 1)
                        if col == 3:
                            line(d, [(31, 0), (31, 31)], pal["dark"], 2)
                            line(d, [(27, 0), (31, 0)], pal["top_hi"], 1)
                    else:
                        # literal side tiles c4..c7
                        if col == 4:
                            line(d, [(0, 0), (0, 31)], pal["dark"], 2)
                            line(d, [(2, 0), (2, 31)], pal["light"], 1)
                        else:
                            line(d, [(31, 0), (31, 31)], pal["dark"], 2)
                            line(d, [(29, 0), (29, 31)], pal["light"], 1)
                        # little highlights
                        for _ in range(3):
                            x, y = rng.randrange(5, 26), rng.randrange(3, 12)
                            line(d, [(x, y), (x + 2, y)], pal["hi"], 1)
                elif row == 1 and col < 4:
                    # bottom tiles
                    if col in (0, 3):
                        line(d, [(0 if col == 0 else 31, 0), (0 if col == 0 else 31, 31)], pal["dark"], 2)
                    for x in range(32):
                        d.point((x, 31), fill=pal["dark"])
                        d.point((x, 30), fill=darken(pal["base"], 0.25))
                        if x % 5 == 0:
                            d.point((x, 29), fill=pal["hi"])
                    if col == 2:
                        line(d, [(31, 0), (31, 31)], pal["dark"], 2)
                elif row == 1 and col >= 4:
                    # one-way platform tiles: stone/wood slab at top, transparent below
                    slab = pal["top"] if r % 2 == 1 else mix(pal["base"], pal["accent"], 0.25)
                    slab_top = lighten(slab, 0.35)
                    slab_dark = darken(slab, 0.4)
                    x0 = 0 if col != 4 else 2
                    x1 = 31 if col != 6 else 29
                    if col == 7:
                        x0, x1 = 2, 29
                    rect(d, x0, 2, x1, 9 if col != 7 else 8, slab)
                    for x in range(x0, x1 + 1):
                        d.point((x, 2), fill=slab_top)
                        d.point((x, 3), fill=slab_top if (x + col) % 3 else slab)
                        d.point((x, 9 if col != 7 else 8), fill=slab_dark)
                    if col in (4, 7):
                        line(d, [(x0, 2), (x0, 9)], slab_dark, 2)
                    if col in (6, 7):
                        line(d, [(x1, 2), (x1, 9)], slab_dark, 2)
                    # support studs / trim
                    for xx in (8, 16, 24):
                        if x0 < xx < x1:
                            rect(d, xx, 5, xx + 1, 8, slab_dark)
                            d.point((xx, 5), fill=pal["accent"] if r in (1, 5) else slab_top)
                    if x0 != 2 or col in (5,):
                        d.point((3, 5), fill=slab_top)
                else:
                    # background fill tiles (rows 2-3), subtle wall patterns
                    rect(d, 0, 0, 31, 31, (0, 0, 0, 0))
                    if row == 2:
                        for yy in range(0, 32, 8):
                            line(d, [(0, yy), (31, yy)], (pal["dark"][0], pal["dark"][1], pal["dark"][2], 160), 1)
                        for xx in range(0, 32, 16):
                            line(d, [(xx, 0), (xx, 31)], (pal["dark"][0], pal["dark"][1], pal["dark"][2], 120), 1)
                    else:
                        for _ in range(16):
                            x, y = rng.randrange(1, 30), rng.randrange(1, 30)
                            d.point((x, y), fill=(pal["accent"][0], pal["accent"][1], pal["accent"][2], 130))
                atlas.paste(tile, (col * 32, row * 32))
        save(atlas, f"tiles_r{r}.png")
    print("tiles done")


# =====================================================================
#  WEAPON ICONS  (8x4 atlas, 64px cells, horizontal: handle left -> tip right)
# =====================================================================
STEEL = C("#c9d2e0"); STEEL_M = C("#8b97ad"); STEEL_D = C("#4e596f"); STEEL_H = C("#f2f7ff")
WOOD = C("#8a5f3e"); WOOD_D = C("#4e3324"); GOLD = C("#d9ae55"); GOLD_D = C("#7d5c28")
FIRE = C("#ff8b32"); ICE = C("#7fe6ff"); VOID = C("#a05bff"); BLOOD = C("#d63b4a"); GREEN = C("#7cff9c")


def _blade(d, x0, y0, x1, y1, w, col=STEEL, hi=STEEL_H, dark=STEEL_D, tip=True):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    pts = [(x0 + nx * w / 2, y0 + ny * w / 2), (x0 - nx * w / 2, y0 - ny * w / 2),
           (x1 - nx * w / 2, y1 - ny * w / 2), (x1 + nx * w / 2, y1 + ny * w / 2)]
    if tip:
        pts = [(x0 + nx * w / 2, y0 + ny * w / 2), (x0 - nx * w / 2, y0 - ny * w / 2),
               (x1 - nx * w * 0.35, y1 - ny * w * 0.35), (x1, y1), (x1 + nx * w * 0.35, y1 + ny * w * 0.35)]
    poly(d, pts, col)
    # shaded lower half
    poly(d, [(x0 - nx * w / 2, y0 - ny * w / 2), (x0, y0), (x1, y1), (x1 - nx * w * 0.35, y1 - ny * w * 0.35)], dark)
    line(d, [(x0 + nx * w * 0.25, y0 + ny * w * 0.25), (x1, y1)], hi, 1)


def _shaft(d, x0, y0, x1, y1, w=4, col=WOOD, dark=WOOD_D, hi=None):
    line(d, [(x0, y0), (x1, y1)], dark, w + 2)
    line(d, [(x0, y0), (x1, y1)], col, w)
    if hi:
        line(d, [(x0 + 1, y0 - 1), (x1, y1 - 1)], hi, 1)


def _handle(d, x, y, ang, length=12, col=GOLD, dark=GOLD_D):
    x1 = x + math.cos(ang) * length
    y1 = y + math.sin(ang) * length
    line(d, [(x, y), (x1, y1)], dark, 5)
    line(d, [(x, y), (x1, y1)], col, 3)


def make_weapons():
    atlas = Image.new("RGBA", (8 * 64, 4 * 64), (0, 0, 0, 0))

    def cell(i, fn):
        tile = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        fn(tile, d)
        tile = outline(tile)
        atlas.paste(tile, ((i % 8) * 64, (i // 8) * 64))

    def w_rustfang(t, d):
        _handle(d, 7, 55, -0.78, 13, WOOD, WOOD_D)
        line(d, [(16, 44), (24, 48)], GOLD_D, 5); line(d, [(16, 44), (24, 48)], GOLD, 3)
        _blade(d, 19, 43, 57, 11, 8, STEEL, STEEL_H, STEEL_M)
        for x, y in ((26, 37), (36, 28), (45, 20)):
            line(d, [(x, y), (x + 3, y - 3)], C("#8e5b3a"), 2)

    def w_gravebreaker(t, d):
        _shaft(d, 6, 56, 43, 23, 5, WOOD, WOOD_D, C("#b98a5f"))
        # massive hammer head
        ang = -math.pi / 4
        cx, cy = 46, 18
        for off in (-9, 0, 9):
            c = (cx + math.cos(ang + math.pi / 2) * off, cy + math.sin(ang + math.pi / 2) * off)
            x0, y0 = c[0] - 9, c[1] - 9
            poly(d, [(c[0] - 9, c[1] - 11), (c[0] + 3, c[1] - 15), (c[0] + 13, c[1] - 4), (c[0] + 9, c[1] + 12), (c[0] - 5, c[1] + 14), (c[0] - 13, c[1] + 2)], C("#6a7387"))
            poly(d, [(c[0] - 8, c[1] - 9), (c[0] + 2, c[1] - 12), (c[0] + 9, c[1] - 4), (c[0] + 2, c[1] - 1)], C("#a9b4c8"))
        poly(d, [(36, 22), (43, 10), (58, 10), (60, 24), (49, 32), (38, 30)], C("#5b6478"))
        line(d, [(39, 21), (55, 14)], GOLD, 2)
        line(d, [(42, 27), (57, 21)], GOLD_D, 2)
        ell(d, 46, 17, 56, 27, GOLD)
        ell(d, 49, 19, 53, 23, C("#fff2b0"))

    def w_blood_reaper(t, d):
        _shaft(d, 7, 57, 44, 17, 4, C("#4a2d2d"), C("#261416"), C("#7d4a40"))
        # crescent scythe blade
        pts = [(38, 12), (50, 3), (62, 8), (57, 22), (47, 30), (52, 20), (54, 11), (46, 9), (40, 17)]
        poly(d, pts, C("#b52336"))
        poly(d, [(40, 14), (50, 7), (58, 10), (55, 15), (48, 17)], C("#f2606a"))
        line(d, [(42, 13), (48, 8)], C("#ffd0c8"), 1)
        ell(d, 39, 13, 46, 20, C("#6d1a28"))
        ell(d, 41, 15, 44, 18, BLOOD)

    def w_twin_ashes(t, d):
        _blade(d, 12, 50, 36, 22, 6, STEEL, STEEL_H, STEEL_M)
        _handle(d, 8, 55, -0.9, 10, WOOD, WOOD_D)
        line(d, [(24, 36), (30, 40)], GOLD, 3)
        _blade(d, 28, 56, 55, 29, 6, C("#e3d9cf"), STEEL_H, STEEL_M)
        _handle(d, 24, 60, -0.9, 10, C("#7a3b2e"), C("#3f1d17"))
        line(d, [(42, 44), (48, 48)], FIRE, 3)
        d.point((50, 22), fill=FIRE); d.point((57, 32), fill=FIRE)

    def w_iron_verdict(t, d):
        _handle(d, 5, 59, -0.8, 16, C("#5c3d2b"), C("#2d1c13"))
        line(d, [(19, 46), (33, 52)], GOLD_D, 6); line(d, [(19, 46), (33, 52)], GOLD, 3)
        _blade(d, 21, 47, 57, 7, 13, STEEL, STEEL_H, STEEL_M)
        _blade(d, 25, 39, 57, 7, 5, STEEL_H, C("#ffffff"), STEEL, tip=False)
        line(d, [(30, 38), (42, 26)], C("#ffffff"), 1)
        poly(d, [(16, 43), (22, 40), (26, 46), (20, 50)], GOLD)

    def w_storm_pike(t, d):
        _shaft(d, 4, 58, 49, 13, 4, C("#58637c"), C("#2c3347"), C("#8a99b8"))
        _blade(d, 44, 18, 61, 3, 7, ICE, C("#e8fdff"), C("#3c9bc4"))
        line(d, [(8, 54), (26, 37)], GOLD, 2)
        # lightning crackles
        for pts in ([(28, 24), (34, 28), (31, 34), (39, 36)], [(14, 44), (20, 41), (18, 36)]):
            line(d, pts, C("#c9f6ff"), 2)
        poly(d, [(39, 20), (46, 14), (44, 25)], C("#fff4a8"))
        ell(d, 8, 50, 14, 56, ICE)

    def w_hollow_claws(t, d):
        # gauntlet at left-lower, three big curved claws extending up-right
        poly(d, [(10, 40), (26, 30), (38, 40), (34, 56), (16, 56)], C("#5b6275"))
        poly(d, [(13, 40), (26, 33), (22, 44), (15, 47)], C("#a7b1c6"))
        for i, (bx, by, tx, ty) in enumerate(((20, 36, 10, 10), (28, 34, 32, 4), (34, 40, 56, 16))):
            pts = [(bx - 3, by + 2), (bx + 3, by), (tx, ty), (bx - 1, by - 2)]
            poly(d, pts, C("#d9dde8"))
            line(d, [(bx + 1, by - 1), (tx, ty)], C("#ffffff"), 1)
            line(d, [(bx - 2, by + 1), (tx - 1, ty + 2)], C("#7f8aa0"), 2)
        line(d, [(16, 52), (32, 50)], GOLD, 2)

    def w_bonecrusher(t, d):
        _shaft(d, 7, 57, 48, 16, 5, C("#5a4232"), C("#2d2018"), C("#8a694d"))
        # big axe head
        poly(d, [(34, 30), (44, 10), (62, 14), (58, 32), (48, 40), (42, 24)], C("#aeb6c6"))
        poly(d, [(41, 27), (46, 14), (61, 17), (57, 30), (49, 35)], C("#e4e8ef"))
        poly(d, [(34, 30), (42, 24), (48, 40), (40, 42)], C("#667086"))
        line(d, [(43, 16), (58, 20)], C("#a5353c"), 2)
        line(d, [(8, 55), (30, 34)], GOLD, 2)
        ell(d, 39, 28, 45, 34, GOLD)

    def w_moonblade(t, d):
        _handle(d, 7, 57, -0.85, 13, C("#313b5e"), C("#171d34"))
        # large crescent blade, light so skin tints read
        pts = [(16, 46), (22, 30), (36, 16), (54, 8), (60, 10), (50, 21), (42, 33), (36, 44), (25, 52)]
        poly(d, pts, C("#d7e4fb"))
        pts2 = [(24, 44), (29, 31), (41, 20), (53, 13), (44, 24), (36, 36), (29, 46)]
        poly(d, pts2, C("#8e9ee0"))
        line(d, [(24, 42), (33, 24), (50, 11)], C("#ffffff"), 1)
        ell(d, 15, 44, 23, 52, GOLD)
        ell(d, 17, 46, 21, 50, C("#9fdcff"))
        d.point((57, 5), fill=C("#bfe9ff")); d.point((61, 14), fill=C("#bfe9ff"))

    def w_chainfang(t, d):
        # chain links
        for i in range(5):
            x = 8 + i * 9
            y = 56 - i * 8
            ell(d, x - 4, y - 4, x + 4, y + 4, C("#5b6378"))
            ell(d, x - 2, y - 2, x + 2, y + 2, (0, 0, 0, 0))
        _shaft(d, 49, 20, 56, 14, 3, STEEL_D, STEEL_D)
        # hooked blade
        pts = [(48, 22), (50, 8), (61, 4), (58, 16), (62, 24), (54, 20)]
        poly(d, pts, STEEL)
        poly(d, [(53, 18), (55, 9), (60, 7), (58, 14)], STEEL_H)
        line(d, [(50, 22), (56, 30)], BLOOD, 2)
        ell(d, 6, 53, 14, 61, GOLD)

    def w_ashen_bow(t, d):
        # recurve bow
        for w, col in ((5, WOOD_D), (3, C("#c68a52")), (5, WOOD_D), (3, C("#c68a52"))):
            pass
        d.arc([16, 6, 52, 58], -70, 70, fill=WOOD_D, width=6)
        d.arc([16, 6, 52, 58], -70, 70, fill=C("#c5874f"), width=3)
        line(d, [(33, 10), (33, 54)], C("#e8d7b4"), 1)
        # grip
        rect(d, 45, 28, 51, 37, GOLD)
        # arrow pointing right
        line(d, [(22, 32), (55, 32)], C("#d7dce7"), 2)
        poly(d, [(55, 27), (62, 32), (55, 37)], STEEL_H)
        poly(d, [(20, 28), (24, 32), (20, 36), (16, 32)], FIRE)
        glow(t, 20, 32, 8, FIRE, 35, 65)

    def w_repeater_crossbow(t, d):
        _shaft(d, 6, 52, 44, 26, 6, WOOD, WOOD_D, C("#b07b52"))
        poly(d, [(10, 46), (26, 44), (28, 54), (10, 58)], C("#5e4330"))
        # bow arms
        line(d, [(30, 8), (38, 30), (30, 52)], STEEL_D, 4)
        line(d, [(30, 8), (38, 30), (30, 52)], STEEL, 2)
        line(d, [(30, 10), (36, 30), (30, 50)], C("#e9dcc2"), 1)
        # bolt track and bolts
        line(d, [(26, 30), (58, 22)], C("#7b869c"), 3)
        poly(d, [(58, 17), (62, 22), (58, 27)], STEEL_H)
        rect(d, 26, 24, 32, 40, C("#a4794f"))
        for yy in (20, 26, 32):
            d.point((22, yy), fill=GOLD)
        rect(d, 38, 32, 46, 38, GOLD_D)

    def w_soul_cannon(t, d):
        # chunky arcane hand-cannon
        poly(d, [(8, 40), (28, 30), (44, 22), (54, 28), (48, 42), (26, 52), (10, 52)], C("#555f75"))
        poly(d, [(12, 40), (30, 33), (42, 27), (46, 32), (28, 43), (13, 46)], C("#98a5bb"))
        poly(d, [(42, 16), (58, 12), (62, 26), (48, 34)], C("#3a4358"))
        line(d, [(46, 17), (59, 14)], GOLD, 2)
        rect(d, 12, 46, 22, 56, WOOD_D); rect(d, 14, 48, 20, 54, WOOD)
        ell(d, 51, 18, 61, 28, C("#1a2233"))
        ell(d, 53, 20, 59, 26, C("#8ce8ff"))
        disc(d, 55, 22, 2, C("#ffffff"))
        for a in range(0, 360, 60):
            d.point((int(55 + 11 * math.cos(math.radians(a))), int(22 + 11 * math.sin(math.radians(a)))), fill=GOLD)
        glow(t, 55, 22, 13, ICE, 40, 70)

    def w_throwing_blades(t, d):
        for i, (ox, oy) in enumerate(((0, 0), (8, 8), (-6, 10))):
            x0, y0, x1, y1 = 12 + ox, 46 + oy, 44 + ox, 14 + oy
            _blade(d, x0, y0, x1, y1, 6, C("#d8e0ec"), STEEL_H, STEEL_M)
            _handle(d, x0 - 2, y0 + 2, math.atan2(y1 - y0, x1 - x0) + math.pi, 9, WOOD, WOOD_D)
            line(d, [(x0 + 7, y0 - 6), (x0 + 12, y0 - 2)], GOLD, 3)
        for x, y in ((24, 20), (36, 34), (48, 26), (18, 34)):
            line(d, [(x, y), (x + 3, y)], C("#bfe6ff"), 1)

    def w_flame_launcher(t, d):
        poly(d, [(6, 50), (16, 38), (34, 34), (46, 26), (58, 22), (60, 38), (48, 46), (30, 54), (10, 58)], C("#4a3b3d"))
        poly(d, [(10, 47), (18, 40), (34, 37), (45, 30), (54, 28), (54, 36), (42, 43), (28, 49), (12, 53)], C("#b7804f"))
        ell(d, 49, 24, 63, 38, C("#2a1f21"))
        ell(d, 51, 26, 61, 36, C("#5d2d1d"))
        for x, y in ((46, 16), (55, 12), (62, 18), (50, 22)):
            poly(d, [(x - 3, y + 3), (x, y - 4), (x + 3, y + 2), (x + 1, y + 4)], FIRE if (x + y) % 2 else C("#ffd061"))
        line(d, [(15, 52), (32, 50)], GOLD, 2)
        rect(d, 22, 48, 30, 58, WOOD_D)
        glow(t, 55, 19, 14, FIRE, 35, 65)

    def w_frost_needle(t, d):
        _shaft(d, 5, 58, 30, 35, 4, C("#454f6b"), C("#20263a"), C("#7f91b8"))
        _blade(d, 26, 38, 60, 5, 9, C("#aeefff"), C("#ffffff"), C("#4e9fc7"))
        _blade(d, 22, 34, 37, 23, 5, C("#d8fbff"), C("#ffffff"), C("#65b7d8"))
        _blade(d, 31, 44, 44, 41, 4, C("#d8fbff"), C("#ffffff"), C("#65b7d8"))
        ell(d, 3, 54, 11, 62, GOLD)
        for x, y in ((48, 12), (55, 20), (40, 20)):
            disc(d, x, y, 1, C("#ffffff"))
        glow(t, 48, 20, 14, ICE, 35, 60)

    def w_phantom_daggers(t, d):
        for i, off in enumerate((-8, 0, 8)):
            x0, y0 = 16 + off, 48 - off // 2
            x1, y1 = 46 + off, 14 - off // 2
            _blade(d, x0, y0, x1, y1, 5, C("#bca7e8"), C("#f1e9ff"), C("#6e54a8"))
            _handle(d, x0, y0, math.atan2(y1 - y0, x1 - x0) + math.pi, 8, C("#4a346e"), C("#2a1c43"))
            for k in range(3, 9, 2):
                d.point((x0 - k, y0 + k), fill=C("#b58cff", 150))
        glow(t, 34, 32, 24, VOID, 25, 45)

    def w_void_staff(t, d):
        _shaft(d, 7, 58, 44, 23, 4, C("#3a3152"), C("#1c172a"), C("#6e5d96"))
        # crescent ring head
        d.arc([34, 2, 62, 34], 40, 320, fill=C("#b8a2e8"), width=3)
        ell(d, 43, 10, 55, 22, C("#6b3fb5"))
        ell(d, 46, 12, 52, 18, C("#d4a8ff"))
        disc(d, 49, 15, 2, C("#ffffff"))
        for x, y in ((38, 8), (57, 26), (36, 28), (58, 7)):
            disc(d, x, y, 1, C("#bf99ff"))
        ell(d, 6, 54, 12, 60, C("#9c7ad6"))
        glow(t, 49, 16, 14, VOID, 40, 70)

    def w_ember_wand(t, d):
        _shaft(d, 8, 57, 43, 24, 3, C("#6f4a36"), C("#38241a"), C("#a87854"))
        d.arc([42, 10, 56, 24], 150, 400, fill=GOLD, width=3)
        # star-shaped ember crystal
        poly(d, [(54, 4), (58, 14), (62, 10), (59, 19), (62, 26), (54, 22), (50, 30), (49, 20), (42, 18), (50, 13)], FIRE)
        poly(d, [(54, 9), (57, 16), (54, 21), (51, 16)], C("#ffe08a"))
        for x, y in ((36, 16), (60, 34), (46, 6)):
            disc(d, x, y, 1, C("#ffd36b"))
        glow(t, 54, 16, 15, FIRE, 40, 70)

    def w_frost_orb(t, d):
        _shaft(d, 7, 58, 36, 28, 4, C("#466079"), C("#223446"), C("#7ea6c4"))
        # claw prongs around orb
        for ang in (-2.2, -0.9, 2.9):
            x1 = 48 + 14 * math.cos(ang); y1 = 18 + 14 * math.sin(ang)
            line(d, [(42, 24), (x1, y1)], C("#a3dcf5"), 3)
            line(d, [(42, 24), (x1, y1)], C("#e4fbff"), 1)
        ell(d, 42, 8, 62, 28, C("#4a9fc9"))
        ell(d, 45, 11, 59, 25, C("#9ee6ff"))
        ell(d, 48, 13, 54, 19, C("#ffffff"))
        for x, y in ((38, 6), (60, 30), (64, 14)):
            poly(d, [(x, y - 3), (x + 2, y), (x, y + 3), (x - 2, y)], C("#d5f7ff"))
        glow(t, 52, 18, 15, ICE, 40, 65)

    def w_storm_grimoire(t, d):
        # thick tome at lower-left, leaning, with lightning bolt
        poly(d, [(8, 42), (38, 30), (56, 44), (26, 58)], C("#26314d"))
        poly(d, [(8, 42), (38, 30), (38, 38), (8, 50)], C("#40527a"))
        poly(d, [(38, 30), (56, 44), (56, 50), (38, 38)], C("#d6cfb8"))
        line(d, [(10, 46), (36, 36)], GOLD, 2)
        # lightning emblem
        poly(d, [(26, 34), (33, 34), (29, 41), (36, 39), (27, 53), (31, 44), (24, 45)], C("#9de9ff"))
        poly(d, [(28, 37), (32, 37), (28, 44), (32, 44)], C("#ffffff"))
        # bolt above
        line(d, [(50, 6), (42, 18), (50, 18), (42, 30)], C("#c9f5ff"), 3)
        line(d, [(50, 6), (42, 18), (50, 18), (42, 30)], C("#ffffff"), 1)
        ell(d, 51, 39, 57, 45, GOLD)
        glow(t, 45, 20, 16, ICE, 30, 55)

    def w_blood_sigil(t, d):
        disc(d, 32, 32, 23, C("#3a1b26"))
        disc(d, 32, 32, 20, C("#8e2439"))
        disc(d, 32, 32, 15, C("#38131c"))
        # rune ring
        for a in range(0, 360, 30):
            x = 32 + 20 * math.cos(math.radians(a)); y = 32 + 20 * math.sin(math.radians(a))
            disc(d, x, y, 1.6, C("#ff9da5"))
        # blood drop
        poly(d, [(32, 13), (44, 32), (39, 44), (32, 47), (25, 44), (20, 32)], C("#e24a5c"))
        poly(d, [(32, 19), (39, 33), (35, 41), (32, 42)], C("#ff9a8e"))
        disc(d, 29, 29, 2.5, C("#ffd7cd"))
        # chain/strap
        line(d, [(10, 54), (24, 48)], GOLD_D, 3); line(d, [(40, 48), (54, 54)], GOLD_D, 3)
        glow(t, 32, 32, 26, BLOOD, 25, 40)

    def w_duskrend(t, d):
        _shaft(d, 5, 59, 45, 19, 4, C("#3e4e68"), C("#1c2638"), C("#7f98bd"))
        # sweeping glaive blade
        pts = [(34, 24), (46, 6), (62, 6), (57, 20), (47, 32), (48, 20), (43, 14), (37, 29)]
        poly(d, pts, C("#cdd9ef"))
        poly(d, [(39, 23), (47, 9), (58, 9), (54, 19), (47, 27)], C("#8fa9d4"))
        line(d, [(43, 12), (56, 8)], C("#ffffff"), 1)
        poly(d, [(36, 22), (43, 26), (38, 33)], GOLD)
        rect(d, 22, 38, 29, 44, GOLD)
        ell(d, 4, 55, 10, 61, C("#b08cff"))

    def w_cinder_javelin(t, d):
        _shaft(d, 5, 59, 46, 16, 4, C("#6b4a36"), C("#342117"), C("#a87b58"))
        _blade(d, 42, 20, 62, 2, 8, C("#ffb04a"), C("#fff0b0"), C("#b94d22"))
        # fire plume around the head
        for i, (x, y) in enumerate(((40, 12), (46, 28), (34, 18), (52, 12))):
            poly(d, [(x, y + 5), (x + 3, y - 2), (x + 6, y + 4), (x + 3, y + 8)], FIRE if i % 2 else C("#ffd36b"))
        rect(d, 30, 38, 37, 44, GOLD)
        ell(d, 4, 55, 10, 61, GOLD)
        glow(t, 50, 14, 14, FIRE, 35, 65)

    def w_wraith_bell(t, d):
        # bell body
        ell(d, 20, 22, 44, 46, C("#7b88a8"))
        poly(d, [(16, 42), (24, 22), (40, 22), (48, 42), (52, 50), (12, 50)], C("#9aa7c4"))
        poly(d, [(22, 44), (27, 26), (33, 26), (30, 44)], C("#d5dcf0"))
        rect(d, 13, 48, 51, 53, C("#4a5674"))
        line(d, [(16, 50), (48, 50)], GOLD, 2)
        ell(d, 27, 52, 37, 62, C("#2a3148"))
        disc(d, 32, 56, 2, C("#b6f0ff"))
        # handle
        d.arc([25, 8, 39, 24], 180, 360, fill=GOLD_D, width=4)
        d.arc([25, 8, 39, 24], 180, 360, fill=GOLD, width=2)
        # ghostly ring waves
        d.arc([8, 28, 56, 60], 10, 80, fill=C("#91f0ff", 190), width=2)
        d.arc([2, 24, 62, 64], 20, 70, fill=C("#91f0ff", 120), width=2)
        d.arc([24, 14, 58, 40], 40, 110, fill=C("#e0fcff", 150), width=2)
        glow(t, 32, 40, 26, ICE, 25, 45)

    fns = [w_rustfang, w_gravebreaker, w_blood_reaper, w_twin_ashes, w_iron_verdict, w_storm_pike, w_hollow_claws,
           w_bonecrusher, w_moonblade, w_chainfang, w_ashen_bow, w_repeater_crossbow, w_soul_cannon,
           w_throwing_blades, w_flame_launcher, w_frost_needle, w_phantom_daggers, w_void_staff, w_ember_wand,
           w_frost_orb, w_storm_grimoire, w_blood_sigil, w_duskrend, w_cinder_javelin, w_wraith_bell]
    for i, fn in enumerate(fns):
        cell(i, fn)
    # remaining cells: small projectiles/effects unused
    save(atlas, "weapons.png")
    print("weapons done")


# =====================================================================
#  PLAYER  (8 armor sets, 512x256 sheets, 64px frames, 8 cols x 4 rows)
# =====================================================================
ARMOR_SETS = [
    dict(id="fallen", hood=True, armor=C("#58617a"), armor_d=C("#2a3047"), armor_h=C("#929eb8"), trim=C("#a67c50"),
         cloth=C("#3d4f78"), cloth_d=C("#222e4c"), cape=C("#3b4a70"), cape_d=C("#1f2942"), glow=C("#7ad8ff"), crest="hood"),
    dict(id="royal", hood=False, armor=C("#b48f4a"), armor_d=C("#5c431f"), armor_h=C("#f0d080"), trim=C("#a12d3b"),
         cloth=C("#7c2d3c"), cloth_d=C("#43151f"), cape=C("#842436"), cape_d=C("#481320"), glow=C("#ffd98a"), crest="crown"),
    dict(id="shadow", hood=True, armor=C("#413a58"), armor_d=C("#1c182b"), armor_h=C("#7d70a2"), trim=C("#6a4e9e"),
         cloth=C("#2a243a"), cloth_d=C("#15111f"), cape=C("#2e2745"), cape_d=C("#161221"), glow=C("#d58bff"), crest="hood_spike"),
    dict(id="flame", hood=False, armor=C("#6b3a32"), armor_d=C("#2e1817"), armor_h=C("#c25e3d"), trim=C("#f08a36"),
         cloth=C("#2f1a1a"), cloth_d=C("#180c0d"), cape=C("#7a2c20"), cape_d=C("#3e1512"), glow=C("#8fe4ff"), crest="horns"),
    dict(id="bone", hood=False, armor=C("#bdb69f"), armor_d=C("#5b5340"), armor_h=C("#f1ebd8"), trim=C("#7d5e41"),
         cloth=C("#4c3d2e"), cloth_d=C("#271f17"), cape=C("#5c4c3c"), cape_d=C("#30271e"), glow=C("#8be8ff"), crest="antlers"),
    dict(id="crystal", hood=False, armor=C("#5b9dab"), armor_d=C("#244b5b"), armor_h=C("#afe6eb"), trim=C("#dbf4f5"),
         cloth=C("#214653"), cloth_d=C("#112733"), cape=C("#32707f"), cape_d=C("#173b49"), glow=C("#bdf7ff"), crest="crystal"),
    dict(id="void", hood=True, armor=C("#503474"), armor_d=C("#22143a"), armor_h=C("#9662d1"), trim=C("#c464ef"),
         cloth=C("#241536"), cloth_d=C("#11091d"), cape=C("#31194f"), cape_d=C("#160b26"), glow=C("#f08cff"), crest="void_horns"),
    dict(id="hollow", hood=False, armor=C("#9daabc"), armor_d=C("#465266"), armor_h=C("#e6eef7"), trim=C("#ceb478"),
         cloth=C("#5d6c83"), cloth_d=C("#333e50"), cape=C("#cbd2db"), cape_d=C("#7f8ca3"), glow=C("#96ecff"), crest="halo")]


def draw_player_frame(cfg, idx):
    """Draw one 64x64 player frame. idx 0..31 as specified in ARMOR_SETS comment."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    armor, armor_d, armor_h, trim = cfg["armor"], cfg["armor_d"], cfg["armor_h"], cfg["trim"]
    cloth, cloth_d, cape, cape_d, gc = cfg["cloth"], cfg["cloth_d"], cfg["cape"], cfg["cape_d"], cfg["glow"]

    state = "idle"; f = 0
    if idx < 4: state, f = "idle", idx
    elif idx < 12: state, f = "run", idx - 4
    elif idx == 12: state = "jump"
    elif idx == 13: state = "fall"
    elif idx == 14: state = "land"
    elif idx == 15: state = "crouch"
    elif idx == 16: state, f = "dash", 0
    elif idx == 17: state, f = "dash", 1
    elif idx == 18: state = "wall"
    elif idx == 19: state = "hurt"
    elif idx == 20: state, f = "dead", 0
    elif idx == 21: state, f = "dead", 1
    elif idx == 22: state, f = "climb", 0
    elif idx == 23: state, f = "climb", 1
    elif idx == 24: state = "atk0"
    elif idx == 25: state = "atk1"
    elif idx == 26: state = "atk2"
    elif idx == 27: state = "atk3"
    elif idx == 28: state = "parry"
    elif idx == 29: state = "roll"
    elif idx == 30: state = "spawn"
    else: state = "ledge"

    # default pose parameters
    bob = 0; xoff = 0; lean = 0
    cape_dx = -1; cape_len = 0; cape_wave = 0
    leg_f = (4, 0); leg_b = (-4, 0)
    arm_f = (8, 10); arm_b = (-7, 9)  # offsets from shoulder
    hide_legs = False; custom = None
    phase = 2 * math.pi * f / 4.0

    if state == "idle":
        bob = [0, -1, 0, 1][f]
        cape_wave = [0, 1, 2, 1][f]
        leg_f, leg_b = (4, 0), (-4, 0)
        arm_f, arm_b = (8, 10 + bob), (-7, 10)
    elif state == "run":
        ph = 2 * math.pi * f / 8.0
        leg_f = (int(round(6 * math.cos(ph))), max(0, int(round(5 * math.sin(ph)))))
        leg_b = (int(round(-6 * math.cos(ph))), max(0, int(round(-5 * math.sin(ph)))))
        bob = -1 if abs(math.sin(ph)) > 0.65 else 0
        lean = 2
        cape_dx = -3 - (1 if math.sin(ph) > 0 else 0); cape_len = 3; cape_wave = int(round(2 * math.sin(ph)))
        arm_f = (10 + int(round(3 * math.sin(ph))), 9 - int(round(2 * math.cos(ph))))
        arm_b = (-8 - int(round(3 * math.sin(ph))), 10 + int(round(2 * math.cos(ph))))
    elif state == "jump":
        bob = -1; leg_f = (5, 5); leg_b = (-6, 2); cape_dx = -5; cape_len = 4; arm_f = (7, 5); arm_b = (-8, 7)
    elif state == "fall":
        bob = 0; leg_f = (6, 1); leg_b = (-6, 4); cape_dx = -3; cape_len = 3; arm_f = (9, 3); arm_b = (-9, 4)
    elif state == "land":
        bob = 4; leg_f = (6, 0); leg_b = (-6, 0); cape_dx = -2; cape_len = 0; arm_f = (8, 8); arm_b = (-8, 8)
    elif state == "crouch":
        bob = 8; leg_f = (6, 0); leg_b = (-6, 0); cape_dx = -3; cape_len = 0; arm_f = (8, 6); arm_b = (-6, 7)
    elif state == "dash":
        bob = 3; lean = 6; xoff = 3 if f == 0 else 5; leg_f = (-4 if f else -2, 2); leg_b = (-9, 1)
        cape_dx = -8; cape_len = 3; cape_wave = 1; arm_f = (10, 5); arm_b = (-6, 4)
    elif state == "wall":
        bob = 0; xoff = 1; leg_f = (3, 4); leg_b = (-3, 1); cape_dx = -3; cape_len = 2
        arm_f = (9, -5); arm_b = (5, 8)
    elif state == "hurt":
        lean = -3; xoff = -2; leg_f = (4, 2); leg_b = (-5, 0); cape_dx = -6; cape_len = 3; arm_f = (6, 2); arm_b = (-9, 2)
    elif state == "climb":
        bob = -1 if f == 0 else 0
        arm_f = (5, -9 if f == 0 else -3); arm_b = (-2, -3 if f == 0 else -9)
        leg_f = (3, 4 if f == 0 else 0); leg_b = (-2, 0 if f == 0 else 4); cape_dx = -3; cape_len = 2
    elif state.startswith("atk"):
        bob = 1; lean = 2
        if state == "atk0": leg_f = (6, 0); leg_b = (-6, 0); arm_f = (13, 2); arm_b = (-6, 8)
        elif state == "atk1": leg_f = (3, 0); leg_b = (-7, 0); arm_f = (5, -6); arm_b = (4, -4); lean = -1
        elif state == "atk2": leg_f = (5, 0); leg_b = (-6, 0); arm_f = (12, -5); arm_b = (-3, 6)
        else: leg_f = (7, 0); leg_b = (-7, 1); arm_f = (11, 6); lean = 3
        cape_dx = -3; cape_len = 2
    elif state == "parry":
        bob = 1; leg_f = (5, 0); leg_b = (-6, 0); arm_f = (11, -4); arm_b = (7, -1); lean = 1; cape_dx = -2
    elif state == "victory":
        bob = -1; leg_f = (4, 0); leg_b = (-4, 0); arm_f = (7, -10); arm_b = (-7, 7); cape_wave = 1
    elif state == "spawn":
        bob = 9; leg_f = (6, 0); leg_b = (-6, 0); arm_f = (7, 7); arm_b = (-7, 7); cape_dx = -2
    elif state == "ledge":
        bob = 0; leg_f = (3, 6); leg_b = (-3, 8); arm_f = (5, -11); arm_b = (-2, -11); cape_dx = -2; cape_len = 4
    elif state == "dead":
        custom = f

    if state == "roll":
        # tucked rolling ball used for the ground roll (dash on the floor)
        ell(d, 18, 33, 46, 61, cape_d)
        ell(d, 20, 35, 44, 60, armor_d)
        # wrapped cape layer
        poly(d, [(20, 46), (25, 36), (33, 33), (30, 42), (24, 50)], cape)
        poly(d, [(22, 50), (30, 41), (33, 44), (25, 54)], armor_d)
        # armored shell and highlights
        ell(d, 21, 37, 43, 59, armor)
        ell(d, 23, 37, 37, 47, armor_h)
        # rolled hood/helmet over upper right
        ell(d, 32, 34, 46, 47, armor_d)
        ell(d, 35, 36, 44, 43, armor)
        line(d, [(36, 40), (43, 40)], (15, 14, 24, 255), 2)
        disc(d, 40, 40, 1.2, gc)
        # banding that makes the spin readable
        line(d, [(23, 55), (42, 42)], trim, 2)
        line(d, [(24, 51), (30, 57)], armor_d, 2)
        line(d, [(27, 38), (36, 34)], trim, 1)
        # boots tucked at the base
        ell(d, 21, 52, 29, 60, armor_d)
        ell(d, 37, 51, 45, 59, armor_d)
        line(d, [(23, 56), (28, 56)], trim, 1)
        line(d, [(39, 55), (44, 55)], trim, 1)
        # chest flame near the core
        disc(d, 32, 49, 2.6, gc)
        img = outline(img)
        img = glow(img, 32, 49, 10, gc, 35, 75)
        ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        disc(od, 32, 49, 1.4, (240, 253, 255, 255))
        img = Image.alpha_composite(img, ov)
        return img

    if custom is not None:
        # fallen body lying on the ground
        d.polygon([(8, 53), (20, 44), (42, 46), (52, 54), (48, 60), (12, 60)], fill=cape_d)
        d.polygon([(10, 52), (22, 46), (30, 50), (18, 58)], fill=cape)
        rect(d, 20, 50, 44, 58, armor_d)
        rect(d, 24, 48, 42, 55, armor)
        line(d, [(26, 56), (42, 56)], cloth, 3)
        # head resting
        if cfg["hood"]:
            poly(d, [(40, 46), (48, 42), (56, 48), (54, 57), (42, 57)], armor_d)
            poly(d, [(44, 48), (50, 46), (53, 51), (46, 55)], (16, 15, 24, 255))
        else:
            ell(d, 42, 44, 54, 56, armor)
            rect(d, 46, 47, 53, 51, (22, 20, 28, 255))
        poly(d, [(10 + f * 4, 50), (18, 46), (28, 53), (20 + f * 3, 59)], cape)
        # dropped chest glow
        disc(d, 33, 53, 2, gc)
        img = outline(img)
        img = glow(img, 33, 53, 7, gc, 35, 65)
        return img

    # ---------------- draw body layers ----------------
    hx = 32 + xoff + lean
    sh_y = 31 + bob
    hip_y = 45 + bob
    feet_y = 60

    # back arm (behind torso)
    bsx, bsy = hx - 5, sh_y + 2
    line(d, [(bsx, bsy), (bsx + arm_b[0] * 0.6, bsy + arm_b[1] * 0.55), (bsx + arm_b[0], bsy + arm_b[1])], armor_d, 5)
    disc(d, bsx + arm_b[0], bsy + arm_b[1], 2.4, armor_d)

    # cape behind body
    cl = cape_len
    p1 = (hx - 5, sh_y + 1); p2 = (hx + 3, sh_y + 1)
    p3 = (hx - 9 + cape_dx, hip_y + 7 + cl)
    p4 = (hx - 13 + cape_dx - cape_wave, 55 + cl)
    p5 = (hx - 6 + cape_dx, 52 + cl)
    p6 = (hx - 3 + cape_dx + cape_wave, 56 + cl)
    p7 = (hx + 1 + cape_dx // 2, hip_y + 5 + cl)
    poly(d, [p1, p2, p7, p6, p5, p4, p3], cape)
    poly(d, [p1, (hx - 1, sh_y + 4), (hx - 5 + cape_dx // 2, hip_y + 5 + cl), p5, p4, p3], cape_d)
    if cfg["crest"] in ("hood_spike", "void_horns"):
        poly(d, [(p4[0] - 2, p4[1] - 3), (p4[0] - 4, p4[1] + 4), (p4[0] + 1, p4[1] + 1)], cape_d)

    # legs: back then front
    for (dx, lift), col, col_hi in ((leg_b, armor_d, armor), (leg_f, armor, armor_h)):
        hipx = hx + (-2 if col is armor_d else 2)
        kneex = hipx + dx * 0.55
        kneey = (hip_y + 4 + feet_y - lift) / 2
        footx = hx + dx
        footy = feet_y - lift
        line(d, [(hipx, hip_y), (kneex, kneey), (footx, footy - 2)], col, 6)
        line(d, [(hipx, hip_y), (kneex, kneey)], col_hi if col is armor else col, 1)
        # boot
        poly(d, [(footx - 4, footy - 5), (footx + 3, footy - 5), (footx + 5, footy - 1), (footx + 5, footy + 1), (footx - 4, footy + 1)], armor_d)
        line(d, [(footx - 3, footy - 3), (footx + 3, footy - 3)], trim if col is armor else col_hi, 1)
        # knee cop
        disc(d, kneex, kneey, 2.2, trim if col is armor else armor_d)

    # tabard / cloth between legs
    poly(d, [(hx - 5, hip_y - 2), (hx + 4, hip_y - 2), (hx + 2, hip_y + 8), (hx - 4, hip_y + 9)], cloth)
    poly(d, [(hx - 1, hip_y - 2), (hx + 2, hip_y - 2), (hx + 1, hip_y + 7), (hx - 1, hip_y + 8)], cloth_d)
    line(d, [(hx - 5, hip_y - 1), (hx + 4, hip_y - 1)], trim, 2)
    disc(d, hx, hip_y, 2, trim)

    # torso
    tpts = [(hx - 6, sh_y + 1), (hx + 5, sh_y + 1), (hx + 7, sh_y + 8), (hx + 5, hip_y - 1), (hx - 5, hip_y - 1), (hx - 7, sh_y + 8)]
    poly(d, tpts, armor)
    poly(d, [(hx - 6, sh_y + 2), (hx - 1, sh_y + 2), (hx - 2, hip_y - 2), (hx - 5, hip_y - 2)], armor_d)
    poly(d, [(hx - 1, sh_y + 3), (hx + 5, sh_y + 3), (hx + 6, sh_y + 9), (hx - 1, sh_y + 10)], armor_h)
    line(d, [(hx + 1, sh_y + 3), (hx + 3, sh_y + 10)], trim, 1)
    # breastplate seams
    line(d, [(hx - 4, sh_y + 10), (hx + 5, sh_y + 10)], armor_d, 1)
    # chest flame alcove
    cy = sh_y + 7
    poly(d, [(hx - 3, cy - 3), (hx + 2, cy - 3), (hx + 4, cy), (hx + 2, cy + 4), (hx - 2, cy + 4), (hx - 4, cy)], (18, 16, 26, 255))
    poly(d, [(hx, cy - 4), (hx + 3, cy), (hx + 1, cy + 4), (hx - 2, cy + 2), (hx - 2, cy - 1)], gc)
    line(d, [(hx, cy - 2), (hx + 1, cy + 2)], (235, 252, 255, 255), 1)
    # belt
    line(d, [(hx - 5, hip_y - 2), (hx + 5, hip_y - 2)], armor_d, 2)
    disc(d, hx, hip_y - 1, 2.2, GOLD)

    # pauldrons
    crest = cfg["crest"]
    side = 1 if state not in ("climb", "ledge", "parry") else 0
    if state in ("climb", "ledge"):
        p_f = (hx - 5, sh_y - 1); p_b = (hx + 5, sh_y - 1)
    else:
        p_f = (hx + 5, sh_y + 1); p_b = (hx - 6, sh_y + 1)
    for px, py, front in ((p_b[0], p_b[1], False), (p_f[0], p_f[1], True)):
        col = armor if front else armor_d
        hi = armor_h if front else armor
        if cfg["id"] == "fallen":
            disc(d, px, py, 4, col); disc(d, px, py - 1, 2, hi)
        elif cfg["id"] == "royal":
            ell(d, px - 5, py - 4, px + 5, py + 4, col); ell(d, px - 4, py - 3, px + 2, py + 1, hi)
            poly(d, [(px - 5, py), (px - 7, py + 3), (px - 3, py + 3)], trim)
            d.point((px + 2, py), fill=GOLD)
        elif cfg["id"] == "shadow":
            poly(d, [(px - 5, py - 2), (px + 4, py - 3), (px + 4, py + 3), (px - 2, py + 4), (px - 6, py + 1)], col)
            poly(d, [(px - 5, py - 2), (px - 8, py - 6), (px - 2, py - 3)], trim)
        elif cfg["id"] == "flame":
            ell(d, px - 5, py - 4, px + 5, py + 4, col); poly(d, [(px - 4, py - 3), (px - 2, py + 1), (px + 3, py - 3)], trim)
            poly(d, [(px + 1, py - 3), (px + 4, py - 7), (px + 5, py - 2)], C("#e87434"))
        elif cfg["id"] == "bone":
            ell(d, px - 5, py - 4, px + 5, py + 4, col); ell(d, px - 3, py - 3, px + 2, py, hi)
            poly(d, [(px - 2, py - 3), (px, py - 7), (px + 3, py - 2)], col)
        elif cfg["id"] == "crystal":
            poly(d, [(px - 5, py + 2), (px - 3, py - 5), (px + 1, py - 2), (px + 5, py - 6), (px + 5, py + 2), (px, py + 4)], col)
            poly(d, [(px - 2, py - 3), (px + 1, py - 8), (px + 2, py - 2)], hi)
            d.point((px - 3, py), fill=trim)
        elif cfg["id"] == "void":
            poly(d, [(px - 5, py + 2), (px - 4, py - 4), (px - 8, py - 7), (px - 1, py - 4), (px + 4, py - 6), (px + 5, py + 2), (px, py + 4)], col)
            d.point((px - 1, py - 2), fill=trim)
        else:  # hollow
            ell(d, px - 5, py - 4, px + 5, py + 4, col); ell(d, px - 4, py - 3, px + 2, py, hi)
            line(d, [(px - 4, py + 1), (px + 4, py + 1)], trim, 1)
            d.point((px, py - 2), fill=trim)

    # head
    hy = 21 + bob
    if cfg["hood"]:
        hp = [(hx - 6, hy), (hx - 5, hy - 7), (hx - 1, hy - 10), (hx + 4, hy - 8), (hx + 7, hy - 2), (hx + 5, hy + 6), (hx - 2, hy + 8), (hx - 6, hy + 5)]
        poly(d, hp, armor)
        poly(d, [(hx + 1, hy - 7), (hx + 6, hy - 2), (hx + 5, hy + 4), (hx + 1, hy + 4)], (15, 14, 24, 255))
        line(d, [(hx - 5, hy - 3), (hx - 1, hy - 8), (hx + 3, hy - 7)], armor_h, 1)
        # eyes
        disc(d, hx + 2, hy, 1.2, gc); disc(d, hx + 5, hy, 1.0, gc)
        # hood drape
        poly(d, [(hx - 6, hy + 4), (hx - 2, hy + 8), (hx - 5, sh_y + 4), (hx - 8, sh_y + 1)], armor_d)
        if crest == "hood_spike":
            poly(d, [(hx - 2, hy - 9), (hx - 7, hy - 14), (hx + 1, hy - 8)], trim)
        if crest == "void_horns":
            poly(d, [(hx - 3, hy - 8), (hx - 8, hy - 15), (hx + 1, hy - 7)], trim)
            poly(d, [(hx + 2, hy - 8), (hx + 6, hy - 14), (hx + 5, hy - 5)], trim)
    else:
        # helmet
        ell(d, hx - 6, hy - 8, hx + 6, hy + 7, armor)
        ell(d, hx - 3, hy - 7, hx + 4, hy - 1, armor_h)
        rect(d, hx - 1, hy - 1, hx + 7, hy + 2, (16, 15, 24, 255))
        line(d, [(hx, hy + 1), (hx + 5, hy + 1)], gc, 1)
        disc(d, hx + 3, hy + 1, 1, gc)
        # jaw guard
        poly(d, [(hx - 5, hy + 2), (hx + 5, hy + 2), (hx + 4, hy + 7), (hx - 2, hy + 8)], armor_d)
        line(d, [(hx - 4, hy + 4), (hx + 3, hy + 4)], trim, 1)
        if crest == "crown":
            poly(d, [(hx - 6, hy - 6), (hx - 7, hy - 12), (hx - 3, hy - 8), (hx, hy - 13), (hx + 3, hy - 8), (hx + 7, hy - 12), (hx + 6, hy - 6)], GOLD)
            d.point((hx, hy - 10), fill=C("#ff6262")); d.point((hx - 4, hy - 8), fill=C("#8fe4ff")); d.point((hx + 4, hy - 8), fill=C("#8fe4ff"))
        elif crest == "horns":
            poly(d, [(hx - 5, hy - 5), (hx - 10, hy - 13), (hx - 2, hy - 7)], trim)
            poly(d, [(hx + 4, hy - 5), (hx + 9, hy - 13), (hx + 6, hy - 6)], trim)
            poly(d, [(hx - 2, hy - 7), (hx + 2, hy - 13), (hx + 4, hy - 6)], armor_h)
        elif crest == "antlers":
            for bx, s in ((hx - 3, -1), (hx + 3, 1)):
                line(d, [(bx, hy - 6), (bx + s * 3, hy - 13)], trim, 2)
                line(d, [(bx + s * 1, hy - 9), (bx + s * 6, hy - 11)], trim, 2)
                line(d, [(bx + s * 2, hy - 11), (bx + s * 1, hy - 15)], trim, 1)
        elif crest == "crystal":
            for bx, s, hh in ((hx - 4, -1, 12), (hx, 0, 17), (hx + 4, 1, 12)):
                poly(d, [(bx - 3, hy - 6), (bx + s * 2, hy - hh), (bx + 3, hy - 5)], C("#aee6ec"))
                line(d, [(bx, hy - 7), (bx + s * 2, hy - hh)], C("#ffffff"), 1)
        elif crest == "halo":
            d.arc([hx - 11, hy - 16, hx + 11, hy - 2], 190, 350, fill=C("#f1e2b0"), width=2)
            line(d, [(hx - 2, hy - 7), (hx, hy - 11), (hx + 2, hy - 7)], trim, 2)

    # front arm (after torso / head so it overlaps)
    fsx, fsy = hx + 4, sh_y + 3
    if state in ("climb", "ledge"):
        fsx, fsy = hx + 3, sh_y + 1
    elif state == "parry":
        fsx, fsy = hx + 4, sh_y + 4
    ex, ey = fsx + arm_f[0], fsy + arm_f[1]
    mx, my = fsx + arm_f[0] * 0.55, fsy + arm_f[1] * 0.55 + 1
    line(d, [(fsx, fsy), (mx, my), (ex, ey)], armor_d, 6)
    line(d, [(fsx, fsy), (mx, my), (ex, ey)], armor, 4)
    line(d, [(fsx + 1, fsy), (mx + 1, my - 1)], armor_h, 1)
    disc(d, ex, ey, 3.2, armor_d)
    disc(d, ex, ey, 2.0, trim if state.startswith("atk") or state == "parry" else armor)
    # elbow guard
    disc(d, mx, my, 1.8, trim if cfg["id"] in ("royal", "flame", "hollow") else armor_h)

    # extra class-specific traits
    if cfg["id"] == "bone":
        # rib details on tabard
        for yy in range(hip_y + 1, hip_y + 7, 2):
            line(d, [(hx - 3, yy), (hx + 2, yy)], armor_d, 1)
    if cfg["id"] == "crystal":
        for (dx, dy) in ((hx - 7, sh_y + 3), (hx + 7, sh_y + 8)):
            poly(d, [(dx, dy), (dx - 2, dy + 4), (dx + 1, dy + 3)], C("#c8f5f7"))
    if cfg["id"] == "hollow" and state not in ("dead",):
        # pale sash / ribbon
        line(d, [(hx - 6, sh_y + 5), (hx + 5, hip_y + 1)], C("#e8dfc2"), 1)

    img = outline(img)
    # chest glow on top of outline
    img = glow(img, hx, cy, 9, gc, 35, 62)
    # re-draw tiny bright core so it stays crisp
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    disc(od, hx, cy, 1.4, (240, 253, 255, 255))
    img = Image.alpha_composite(img, ov)
    return img


def make_player():
    for cfg in ARMOR_SETS:
        sheet = Image.new("RGBA", (512, 256), (0, 0, 0, 0))
        for i in range(32):
            fr = draw_player_frame(cfg, i)
            sheet.paste(fr, ((i % 8) * 64, (i // 8) * 64))
        save(sheet, f"player_{cfg['id']}.png")
    print("player done")


# =====================================================================
#  ENEMIES  (10 cols x 8 rows, 64px cells, 2 frames each, 39 types)
# =====================================================================
EC = {
    "ink": (9, 8, 14, 255), "steel": C("#8d99ad"), "steel_d": C("#4a5468"), "steel_h": C("#cdd6e4"),
    "gold": C("#c9a257"), "gold_d": C("#765a2c"), "red": C("#b53b46"), "red_d": C("#5c1d27"),
    "bone": C("#cfc7ae"), "bone_d": C("#746b55"), "green": C("#5f9b58"), "green_d": C("#2d4a31"),
    "violet": C("#8254b5"), "violet_d": C("#3d265b"), "cyan": C("#6fd6de"), "cyan_d": C("#2c6a7e"),
    "orange": C("#e8843c"), "orange_d": C("#7d3f22"), "purple": C("#5c3a7a"), "purple_d": C("#281a3d"),
    "blue": C("#476a96"), "blue_d": C("#213650"), "white": C("#e4e1d4"), "black": C("#211d2b"),
}


def H(**kw):
    """humanoid config helper"""
    base = dict(h=34, w=10, armor=C("#7a8499"), armor_d=C("#3b4355"), armor_h=C("#bcc7da"), cloth=C("#4a3a45"),
                cloth_d=C("#261c24"), accent=C("#c9a257"), glow=C("#ffd060"), head="helm", weapon="sword", shield=None,
                cape=None, cape_d=None, bulky=0, float=0, horns=False, wings=False, eye=True, staff_orb=None, skirt=False,
                extend=0, hand=None, bone=C("#cfc7ae"), bone_d=C("#746b55"), steel=C("#9aa6ba"), orb=None, core=False, spikes=False)
    base.update(kw)
    return base


def draw_humanoid(t, d, c, atk):
    bx, by = 32, 58                      # feet baseline center
    h = c["h"]; bw = c["w"]; bulky = c["bulky"]
    A, AD, AH = c["armor"], c["armor_d"], c["armor_h"]
    CL, CLD, AC, GL = c["cloth"], c["cloth_d"], c["accent"], c["glow"]
    float_y = c.get("float", 0)
    if float_y:
        by -= 3
    bob = (-2 if atk else 0) if c.get("float", 0) else (1 if atk else 0)
    # shadow ellipse for grounded units
    if not float_y:
        d.ellipse([bx - bw - 5, 57, bx + bw + 5, 61], fill=(7, 6, 12, 110))
    top = by - h + bob
    hip = by - int(h * 0.36)
    sh = top + int(h * 0.28)
    head_cy = top + int(h * 0.14)
    cx = bx + (2 if atk else 0)

    # cape behind
    if c["cape"] is not None:
        cd = c["cape"]; cdd = c["cape_d"] or darken(cd, 0.45)
        poly(d, [(cx - bw + 1, sh), (cx - bw * 0.2, sh + 2), (cx - bw - 3, by - 5), (cx - bw - 8, by - 2), (cx - bw - 4, hip), (cx - bw - 9, hip - 2)], cdd)
        poly(d, [(cx - bw + 2, sh + 1), (cx - bw * 0.3, sh + 4), (cx - bw - 2, by - 9), (cx - bw - 5, by - 6), (cx - bw - 2, hip + 2)], cd)
        if atk:
            poly(d, [(cx - bw - 3, by - 8), (cx - bw - 10, by - 12), (cx - bw - 6, by - 4)], cd)

    # back arm
    bax = cx - bw + 1; bay = sh + 3
    if c["weapon"] not in ("none", "staff", "orb") or c["shield"]:
        line(d, [(bax, bay), (bax - 4, bay + 8), (bax - 5, bay + 13)], AD, 4)
    # legs
    for sx, col, hi in ((-1, AD, A), (1, A, AH)):
        lx = cx + sx * (bw * 0.45 + bulky * 0.3)
        footx = lx + (sx * 2) + (4 if (atk and sx == 1) else 0)
        footy = by - (3 if (atk and sx == -1) else 0)
        line(d, [(lx, hip), (lx + (footx - lx) * 0.4, (hip + footy) / 2), (footx, footy - 3)], col, 5 + bulky)
        line(d, [(lx, hip), (lx + (footx - lx) * 0.4, (hip + footy) / 2)], hi if col is A else col, 1)
        poly(d, [(footx - 4, footy - 4), (footx + 3, footy - 4), (footx + 5, footy), (footx - 4, footy)], col)
        line(d, [(footx - 3, footy - 2), (footx + 3, footy - 2)], AC if col is A else hi, 1)
    # skirt / robe
    if c["skirt"]:
        pts = [(cx - bw - 2, hip - 2), (cx + bw + 2, hip - 2), (cx + bw + 4 + (2 if atk else 0), by - 4), (cx - bw - 4, by - 3)]
        poly(d, pts, CL)
        poly(d, [(cx - bw - 1, hip), (cx - 1, hip), (cx - 2 + (2 if atk else 0), by - 5), (cx - bw - 3, by - 5)], CLD)
        line(d, [(cx - bw - 2, by - 5), (cx + bw + 3 + (2 if atk else 0), by - 5)], AC, 1)
    # torso
    tw = bw + bulky
    tpts = [(cx - tw, sh), (cx + tw, sh), (cx + tw + 1 + bulky, hip - 3), (cx + tw - 1, hip + 1), (cx - tw + 1, hip + 1), (cx - tw - 1, hip - 3)]
    poly(d, tpts, A)
    poly(d, [(cx - tw, sh + 1), (cx - tw * 0.25, sh + 1), (cx - tw * 0.3, hip), (cx - tw + 1, hip)], AD)
    poly(d, [(cx - 1, sh + 2), (cx + tw - 1, sh + 2), (cx + tw, sh + 9), (cx - 1, sh + 10)], AH)
    rect(d, cx - 2, hip - 4, cx + tw, hip - 1, AC)
    disc(d, cx, hip - 2, 2, AC)
    line(d, [(cx - 2, sh + 4), (cx + 3, sh + 12)], AC, 1)
    # chest orb / core
    if c.get("core", False):
        disc(d, cx, sh + 7, 3.5 + bulky * 0.3, GL)
        disc(d, cx, sh + 7, 1.8, lighten(GL, 0.6))

    # shoulders
    for sx in (-1, 1):
        px = cx + sx * (tw + 1); py = sh + 2
        r = 4 + bulky
        ell(d, px - r, py - r + 1, px + r, py + r - 1, A if sx == 1 else AD)
        if sx == 1:
            ell(d, px - r + 2, py - r + 1, px + 2, py, AH)
        if bulky > 0 or c.get("spikes", False):
            poly(d, [(px - 2, py - r + 1), (px + sx * 2, py - r - 5), (px + 4, py - r + 2)], AC)
    # head
    hx = cx + 1; hy = head_cy
    hd = c["head"]
    if hd == "helm":
        ell(d, hx - 6, hy - 6, hx + 6, hy + 6, A); ell(d, hx - 4, hy - 5, hx + 2, hy - 1, AH)
        rect(d, hx - 1, hy - 1, hx + 7, hy + 2, C("#13121e")); d.point((hx + 3, hy + 1), fill=GL); d.point((hx + 5, hy + 1), fill=GL)
        poly(d, [(hx - 5, hy + 2), (hx + 5, hy + 2), (hx + 4, hy + 6), (hx - 3, hy + 6)], AD)
    elif hd == "hood":
        poly(d, [(hx - 7, hy + 4), (hx - 6, hy - 5), (hx, hy - 8), (hx + 6, hy - 4), (hx + 7, hy + 3), (hx + 4, hy + 6), (hx - 3, hy + 7)], A)
        poly(d, [(hx, hy - 4), (hx + 6, hy), (hx + 5, hy + 4), (hx + 1, hy + 4)], C("#12111b"))
        d.point((hx + 3, hy + 1), fill=GL); d.point((hx + 5, hy + 1), fill=GL)
        poly(d, [(hx - 6, hy + 3), (hx - 3, hy + 7), (hx - 6, sh + 2), (hx - 9, sh)], AD)
    elif hd == "skull":
        ell(d, hx - 6, hy - 6, hx + 6, hy + 4, c["bone"]); rect(d, hx - 4, hy + 2, hx + 4, hy + 6, c["bone_d"])
        disc(d, hx + 1, hy, 2, C("#14121b")); disc(d, hx + 4, hy, 1.5, C("#14121b")); d.point((hx + 2, hy - 1), fill=GL)
        for xx in (hx, hx + 2, hx + 4):
            line(d, [(xx, hy + 3), (xx, hy + 5)], C("#3a342a"), 1)
    elif hd == "horned":
        ell(d, hx - 6, hy - 6, hx + 6, hy + 6, A); rect(d, hx - 1, hy - 1, hx + 7, hy + 2, C("#13121e"))
        d.point((hx + 3, hy + 1), fill=GL); d.point((hx + 5, hy + 1), fill=GL)
        poly(d, [(hx - 5, hy - 4), (hx - 10, hy - 13), (hx - 2, hy - 6)], AC); poly(d, [(hx + 3, hy - 5), (hx + 8, hy - 13), (hx + 6, hy - 5)], AC)
        poly(d, [(hx - 1, hy - 6), (hx + 2, hy - 11), (hx + 4, hy - 6)], AD)
    elif hd == "crown":
        ell(d, hx - 6, hy - 5, hx + 6, hy + 6, A); rect(d, hx - 1, hy - 1, hx + 6, hy + 2, C("#13121e")); d.point((hx + 3, hy + 1), fill=GL)
        poly(d, [(hx - 6, hy - 4), (hx - 7, hy - 11), (hx - 3, hy - 7), (hx, hy - 12), (hx + 3, hy - 7), (hx + 7, hy - 11), (hx + 6, hy - 4)], AC)
    elif hd == "skull_hood":
        ell(d, hx - 5, hy - 5, hx + 6, hy + 5, c["bone"]); rect(d, hx - 3, hy + 3, hx + 4, hy + 6, c["bone_d"])
        disc(d, hx + 2, hy, 2, GL); rect(d, hx - 7, hy - 3, hx - 3, hy + 7, AD)
        poly(d, [(hx - 3, hy - 5), (hx - 7, hy - 12), (hx - 1, hy - 6)], A)
    else:
        ell(d, hx - 6, hy - 6, hx + 6, hy + 6, A); rect(d, hx - 1, hy - 1, hx + 7, hy + 2, C("#13121e")); d.point((hx + 3, hy + 1), fill=GL); d.point((hx + 5, hy + 1), fill=GL)

    # shield (held front, arm behind it)
    if c["shield"]:
        st = c["shield"]
        sx = cx + tw + 4 + (3 if atk else 0); sy = sh + 10
        if st == "tower":
            poly(d, [(sx - 4, sy - 14), (sx + 7, sy - 12), (sx + 8, sy + 8), (sx + 2, sy + 15), (sx - 5, sy + 8)], AD)
            poly(d, [(sx - 2, sy - 12), (sx + 5, sy - 10), (sx + 6, sy + 6), (sx + 2, sy + 11), (sx - 3, sy + 6)], A)
            line(d, [(sx + 2, sy - 10), (sx + 2, sy + 10)], AC, 2)
            line(d, [(sx - 3, sy - 2), (sx + 6, sy - 2)], AC, 2)
            disc(d, sx + 2, sy - 1, 2.2, GL)
        else:
            ell(d, sx - 7, sy - 11, sx + 8, sy + 9, AD); ell(d, sx - 5, sy - 9, sx + 6, sy + 6, A)
            ell(d, sx - 2, sy - 7, sx + 3, sy - 2, AH); disc(d, sx + 1, sy - 1, 2.5, AC)
            if atk:
                line(d, [(sx - 7, sy), (sx + 8, sy)], GL, 1)
    # weapon arm + weapon
    wp = c["weapon"]
    ax = cx + tw - 1; ay = sh + 4
    if wp == "none":
        pass
    elif wp in ("sword", "greatsword", "mace", "axe", "halberd", "spear", "anchor"):
        if atk:
            ex, ey = ax + 12 + c.get("extend", 0), ay - 10
            # arm
            line(d, [(ax, ay), (ex, ey)], AD, 5); line(d, [(ax, ay), (ex, ey)], A, 3); disc(d, ex, ey, 2.6, AC)
            wx, wy = ex, ey
            if wp == "sword":
                line(d, [(wx - 2, wy + 4), (wx + 2, wy - 2)], AC, 4)
                _blade(d, wx, wy, wx + 24, wy - 19, 6, c["steel"] if "steel" in c else EC["steel"], EC["steel_h"], EC["steel_d"])
            elif wp == "greatsword":
                line(d, [(wx - 3, wy + 5), (wx + 3, wy - 3)], AC, 5)
                _blade(d, wx, wy, wx + 31, wy - 26, 9, A if c.get("blade_armor") else EC["steel"], EC["steel_h"], EC["steel_d"])
                line(d, [(wx, wy), (wx + 26, wy - 20)], GL, 1)
            elif wp == "mace":
                line(d, [(wx, wy), (wx + 18, wy - 15)], C("#6b563d"), 5)
                disc(d, wx + 21, wy - 17, 7 + bulky, AD); disc(d, wx + 20, wy - 18, 4, A); disc(d, wx + 19, wy - 19, 1.6, AC)
            elif wp == "axe":
                line(d, [(wx, wy), (wx + 20, wy - 17)], C("#6b563d"), 4)
                poly(d, [(wx + 14, wy - 12), (wx + 20, wy - 26), (wx + 31, wy - 22), (wx + 27, wy - 9), (wx + 19, wy - 8)], EC["steel"])
                poly(d, [(wx + 19, wy - 15), (wx + 22, wy - 23), (wx + 29, wy - 20), (wx + 26, wy - 12)], EC["steel_h"])
            elif wp == "spear" or wp == "halberd":
                line(d, [(wx - 8, wy + 14), (wx + 28, wy - 20)], C("#6b563d"), 3)
                _blade(d, wx + 24, wy - 16, wx + 38, wy - 30, 6, EC["steel"], EC["steel_h"], EC["steel_d"])
                if wp == "halberd":
                    poly(d, [(wx + 22, wy - 14), (wx + 24, wy - 28), (wx + 33, wy - 26), (wx + 28, wy - 13)], AC)
            elif wp == "anchor":
                line(d, [(wx - 2, wy + 8), (wx + 16, wy - 12)], AD, 4)
                d.arc([wx + 2, wy - 22, wx + 32, wy + 2], 260, 480, fill=A, width=5)
                _blade(d, wx + 6, wy - 14, wx + 24, wy - 26, 6, A, AH, AD)
            elif wp == "spear":
                pass
        else:
            ex, ey = ax + 5, ay + 10
            line(d, [(ax, ay), (ex, ey)], AD, 5); line(d, [(ax, ay), (ex, ey)], A, 3); disc(d, ex, ey, 2.4, AC)
            if wp == "sword":
                _blade(d, ex + 1, ey, ex + 15, ey + 13, 5, EC["steel"], EC["steel_h"], EC["steel_d"])
                line(d, [(ex - 3, ey + 2), (ex + 3, ey - 2)], AC, 3)
            elif wp == "greatsword":
                _blade(d, ex + 2, ey, ex + 20, ey + 19, 8, EC["steel"], EC["steel_h"], EC["steel_d"])
                line(d, [(ex - 3, ey + 3), (ex + 3, ey - 2)], AC, 4)
            elif wp == "mace":
                line(d, [(ex, ey), (ex + 8, ey + 14)], C("#6b563d"), 5); disc(d, ex + 9, ey + 17, 6 + bulky, AD); disc(d, ex + 8, ey + 16, 3.5, A)
            elif wp == "axe":
                line(d, [(ex, ey), (ex + 8, ey + 16)], C("#6b563d"), 4)
                poly(d, [(ex + 5, ey + 9), (ex + 15, ey + 6), (ex + 17, ey + 19), (ex + 8, ey + 21)], EC["steel"])
            elif wp in ("spear", "halberd"):
                line(d, [(ex - 2, ey + 18), (ex + 11, ey - 19)], C("#6b563d"), 3)
                _blade(d, ex + 9, ey - 15, ex + 15, ey - 28, 5, EC["steel"], EC["steel_h"], EC["steel_d"])
                if wp == "halberd":
                    poly(d, [(ex + 7, ey - 14), (ex + 16, ey - 22), (ex + 14, ey - 8), (ex + 8, ey - 10)], AC)
            elif wp == "anchor":
                line(d, [(ex, ey - 2), (ex + 7, ey + 22)], AD, 4)
                d.arc([ex - 6, ey + 8, ex + 22, ey + 32], 270, 480, fill=A, width=4)
                line(d, [(ex - 3, ey + 10), (ex + 5, ey + 10)], AH, 2)
    elif wp in ("bow", "crossbow"):
        ex, ey = ax + 7 + (2 if atk else 0), ay + 1
        line(d, [(ax, ay), (ex, ey)], AD, 5); line(d, [(ax, ay), (ex, ey)], A, 3); disc(d, ex, ey, 2.4, AC)
        if wp == "bow":
            d.arc([ex - 4, ey - 18, ex + 18, ey + 18], -78, 78, fill=AC, width=3)
            line(d, [(ex + 2, ey - 16), (ex + 2 + (4 if atk else 0), ey), (ex + 2, ey + 16)], C("#e8e1cf"), 1)
            if atk:
                line(d, [(ex - 3, ey), (ex + 26, ey)], GL, 2)
                poly(d, [(ex + 26, ey - 4), (ex + 34, ey), (ex + 26, ey + 4)], EC["steel_h"])
        else:
            line(d, [(ex - 6, ey + 3), (ex + 17, ey - 4)], C("#6b563d"), 4)
            line(d, [(ex + 13, ey - 13), (ex + 5, ey - 2), (ex + 14, ey + 9)], EC["steel"], 3)
            line(d, [(ex + 3, ey - 2), (ex + 27, ey - 7)], GL if atk else EC["steel"], 2)
            poly(d, [(ex + 27, ey - 11), (ex + 33, ey - 7), (ex + 28, ey - 3)], EC["steel_h"])
            disc(d, ex + 10, ey - 3, 2, AC)
    elif wp in ("staff", "lantern"):
        ex, ey = ax + 7, ay + 2 if not atk else ay - 3
        line(d, [(ax, ay), (ex, ey)], AD, 4); line(d, [(ax, ay), (ex, ey)], A, 2); disc(d, ex, ey, 2.2, AC)
        if wp == "staff":
            topx, topy = ex + (7 if atk else 3), ey - 24
            line(d, [(ex - 2, ey + 16), (topx, topy)], C("#5d4c3d"), 3)
            disc(d, topx, topy, 6, c["orb"] if "orb" in c else c["glow"])
            disc(d, topx, topy, 3, lighten(c["glow"], 0.55)); disc(d, topx - 1, topy - 1, 1.3, (255, 255, 255, 255))
            d.arc([topx - 8, topy - 8, topx + 8, topy + 8], 20, 160, fill=AC, width=2)
            d.arc([topx - 8, topy - 8, topx + 8, topy + 8], 200, 340, fill=AC, width=2)
        else:
            line(d, [(ex, ey), (ex + 10, ey - 9)], C("#5d4c3d"), 2)
            rect(d, ex + 8, ey - 8, ex + 17, ey + 3, AD); rect(d, ex + 10, ey - 6, ex + 15, ey + 1, c["glow"])
            disc(d, ex + 12, ey - 2, 2, (255, 255, 255, 200))
    elif wp == "dual":
        for sign, colA in ((1, A), (-1, AD)):
            if atk:
                ex, ey = ax + 11 * sign + 4, ay - 7
                line(d, [(ax, ay), (ex, ey)], colA, 4)
                _blade(d, ex, ey, ex + 18, ey + 4, 5, EC["steel"], EC["steel_h"], EC["steel_d"])
            else:
                ex, ey = ax + 4 * sign + 3, ay + 9
                line(d, [(ax, ay), (ex, ey)], colA, 4)
                _blade(d, ex, ey, ex + 9, ey + 12, 4, EC["steel"], EC["steel_h"], EC["steel_d"])
    elif wp == "claws":
        ex, ey = ax + (15 if atk else 7), ay + (2 if atk else 8)
        line(d, [(ax, ay), (ex, ey)], AD, 5); line(d, [(ax, ay), (ex, ey)], A, 3); disc(d, ex, ey, 3.2, AC)
        for k in (-3, 0, 3):
            _blade(d, ex, ey + k, ex + 12, ey - 4 + k * 2, 3, EC["steel_h"], EC["steel_h"], A)
        if atk:
            line(d, [(ax, ay), (ex + 5, ey - 6)], GL, 1)
    elif wp == "scythe":
        ex, ey = ax + (10 if atk else 5), ay + (0 if atk else 8)
        line(d, [(ax, ay), (ex, ey), (ex + 5, ey + 10)], AD, 4); disc(d, ex, ey, 2.3, AC)
        line(d, [(ex + 5, ey + 10), (ex + 12, ey - 22)], C("#5d4c3d"), 3)
        d.arc([ex + 0, ey - 28, ex + 34, ey - 6], 250, 410, fill=AC, width=5)
        d.arc([ex + 5, ey - 25, ex + 30, ey - 9], 270, 390, fill=c["glow"], width=2)
    elif wp == "bomb":
        # small satchel held forward
        ex, ey = ax + 9, ay + 7
        line(d, [(ax, ay), (ex, ey)], AD, 5)
        disc(d, ex + 3, ey + 2, 6, C("#3b3440")); disc(d, ex + 1, ey, 2, C("#6d6474"))
        line(d, [(ex + 4, ey - 4), (ex + 7, ey - 9)], C("#c9b07d"), 2)
        disc(d, ex + 8, ey - 10, 2, GL)
        if atk:
            for a in range(0, 360, 60):
                disc(d, ex + 8 + 6 * math.cos(math.radians(a)), ey - 12 + 5 * math.sin(math.radians(a)), 1, GL)
    elif wp == "orb":
        ex, ey = ax + 8, ay + 2
        line(d, [(ax, ay), (ex, ey)], AD, 5); line(d, [(ax, ay), (ex, ey)], A, 3)
        ox, oy = ex + 8, ey - (5 if atk else 1)
        disc(d, ox, oy, 8, AD); disc(d, ox, oy, 6, c["glow"]); disc(d, ox - 1, oy - 1, 3, lighten(c["glow"], 0.55))
        if atk:
            d.arc([ox - 12, oy - 12, ox + 12, oy + 12], 0, 360, fill=AC, width=2)
    if c.get("wings"):
        # wings behind? draw on top as silhouette arcs (stylized)
        for s in (-1, 1):
            wx = cx + s * 6; wy = sh - 2
            pts = [(wx, wy), (wx + s * 16, wy - 20), (wx + s * 22, wy - 12), (wx + s * 16, wy - 8), (wx + s * 20, wy + 2), (wx + s * 10, wy + 4), (wx + s * 3, wy + 12)]
            poly(d, pts, c["wing_col"] if "wing_col" in c else c["cloth_d"])
            for k in range(3):
                line(d, [(wx + s * 3, wy), (wx + s * (19 - k * 2), wy - 14 + k * 7)], c["accent"], 1)
        # redraw torso front if wings covered
        ell(d, cx - 2, sh + 2, cx + 5, sh + 12, A)


def draw_beast(t, d, c, atk):
    """wolf/hound/leaper style quadruped facing right, feet at y=58."""
    A, AD, AH = c["armor"], c["armor_d"], c["armor_h"]
    GL, AC = c["glow"], c["accent"]
    body_c = c["body"] if "body" in c else A
    d.ellipse([10, 56, 56, 61], fill=(7, 6, 12, 110))
    bob = -2 if atk else 0
    # tail
    tx, ty = 18, 42 + bob
    line(d, [(tx, ty), (tx - 7, ty - 4 + (2 if atk else 0)), (tx - 12, ty - 12 + (6 if atk else 0))], AD, 4)
    line(d, [(tx - 1, ty - 2), (tx - 9, ty - 9 + (4 if atk else 0))], A, 1)
    # legs (4), attack lunging poses
    legs = [(20, 0), (26, 2), (44, -2), (51, 0)]
    if atk:
        legs = [(15, -3), (22, 3), (48, -6), (58, -2)]
    for i, (lx, lofs) in enumerate(legs):
        colr = AD if i in (0, 3) else A
        fy = 58 + (lofs if i == 2 else 0)
        fx = lx + (4 if atk and i >= 2 else 0)
        line(d, [(lx, 46 + bob), (lx + (fx - lx) * 0.4, 52), (fx, fy - 2)], colr, 4)
        if i in (1, 2):
            line(d, [(lx, 47 + bob), (lx + 1, 51)], AH, 1)
        poly(d, [(fx - 3, fy - 3), (fx + 3, fy - 3), (fx + 5, fy), (fx - 3, fy)], AD)
    # body
    pts = [(16, 44 + bob), (22, 34 + bob), (40, 32 + bob), (50, 36 + bob), (54, 46 + bob), (46, 52 + bob), (24, 52 + bob), (14, 49 + bob)]
    if atk:
        pts = [(12, 43 + bob), (20, 33 + bob), (40, 30 + bob), (52, 35 + bob), (59, 40 + bob), (50, 48 + bob), (28, 51 + bob), (12, 48 + bob)]
    poly(d, pts, body_c)
    poly(d, [(20, 45 + bob), (24, 38 + bob), (38, 36 + bob), (44, 42 + bob), (36, 46 + bob), (24, 50 + bob)], AD)
    line(d, [(26, 35 + bob), (42, 34 + bob)], AH, 2)
    # spikes / ribs
    for i in range(3):
        sx = 24 + i * 8
        poly(d, [(sx, 35 + bob), (sx + 3, 28 + bob - (3 if atk else 0)), (sx + 6, 35 + bob)], AD)
    # head
    hx = 50 if not atk else 58; hy = 36 + bob
    poly(d, [(hx - 6, hy - 4), (hx + 4, hy - 6), (hx + 12, hy - 1), (hx + 14, hy + 5), (hx + 6, hy + 7), (hx - 5, hy + 5)], body_c)
    poly(d, [(hx + 2, hy - 6), (hx + 5, hy - 13), (hx + 8, hy - 4)], AD)
    poly(d, [(hx - 2, hy - 5), (hx, hy - 12), (hx + 3, hy - 5)], body_c)
    # jaw
    jaw = 6 if atk else 1
    poly(d, [(hx + 3, hy + 5), (hx + 14, hy + 5), (hx + 12, hy + 8 + jaw), (hx + 4, hy + 7)], AD)
    line(d, [(hx + 5, hy + 5 + (jaw // 2)), (hx + 12, hy + 5 + (jaw // 2))], C("#e9e2d2"), 1)
    if atk:
        for xx in (hx + 5, hx + 8, hx + 11):
            poly(d, [(xx, hy + 5), (xx + 1, hy + 9), (xx + 2, hy + 5)], (240, 236, 224, 255))
            poly(d, [(xx, hy + 6 + jaw), (xx + 1, hy + 2 + jaw), (xx + 2, hy + 6 + jaw)], (240, 236, 224, 255))
    # eye
    ell(d, hx + 3, hy - 2, hx + 8, hy + 2, C("#13111a")); disc(d, hx + 6, hy, 1.6, GL)
    if not atk:
        line(d, [(hx + 3, hy - 3), (hx + 8, hy - 2)], AD, 2)
    else:
        line(d, [(hx + 2, hy - 3), (hx + 6, hy - 5)], AD, 2)
    # collar/armor accent
    line(d, [(hx - 7, hy - 2), (hx - 5, hy + 7)], AC, 3)
    disc(d, hx - 6, hy + 4, 1.8, GL)


def draw_spider(t, d, c, atk):
    A, AD, AH = c["armor"], c["armor_d"], c["armor_h"]
    GL, AC = c["glow"], c["accent"]
    d.ellipse([10, 56, 56, 61], fill=(7, 6, 12, 110))
    spread = 1 if atk else 0
    # 8 legs
    for i, (lx, ly) in enumerate(((22, 44), (18, 41), (42, 41), (48, 44))):
        for s in (-1, 1):
            base_x = lx; base_y = ly + (1 if atk else 0)
            knee_x = base_x + s * (9 + i * 2 + spread * 2); knee_y = base_y - 9 + i
            foot_x = knee_x + s * (7 + i * 2 + spread * 2); foot_y = 58
            line(d, [(base_x, base_y), (knee_x, knee_y), (foot_x, foot_y)], AD, 3)
            line(d, [(base_x, base_y), (knee_x, knee_y)], A, 1)
            disc(d, knee_x, knee_y, 1.8, AC if c.get("crystal") else A)
    # abdomen
    ab_c = A
    ell(d, 12, 30 + (1 if atk else 0), 34, 52, ab_c)
    ell(d, 15, 32 + (1 if atk else 0), 27, 42, AH)
    poly(d, [(16, 46), (27, 38), (31, 50), (22, 54)], AD)
    if c.get("crystal"):
        for bx, bh in ((14, 9), (20, 14), (27, 10)):
            poly(d, [(bx - 3, 38), (bx, 38 - bh), (bx + 3, 38)], c["glow"])
            line(d, [(bx, 38), (bx, 38 - bh)], (255, 255, 255, 210), 1)
    # head/thorax
    hx = 38 + (4 if atk else 0); hy = 42
    ell(d, hx - 8, hy - 8, hx + 8, hy + 8, AD); ell(d, hx - 5, hy - 6, hx + 4, hy + 1, A)
    # eyes
    for ex, ey, r in ((hx + 3, hy - 2, 2.2), (hx + 6, hy + 1, 1.6), (hx, hy - 4, 1.4)):
        disc(d, ex, ey, r, GL); disc(d, ex - 0.5, ey - 0.5, r * 0.4, (255, 255, 255, 255))
    # fangs
    jaw = 4 if atk else 1
    poly(d, [(hx + 5, hy + 4), (hx + 9, hy + 7 + jaw), (hx + 4, hy + 7)], c["bone"] if "bone" in c else AD)
    poly(d, [(hx + 1, hy + 5), (hx + 4, hy + 9 + jaw), (hx - 1, hy + 7)], AD)
    line(d, [(hx + 3, hy + 5), (hx + 7, hy + 7 + jaw)], GL, 1)
    if atk:
        for s in (-1, 1):
            line(d, [(hx + 6, hy + 8), (hx + 11, hy + 14)], GL, 1)


def draw_spitter(t, d, c, atk):
    # bloated lizard-like spitter with pulsing sac
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    d.ellipse([10, 56, 56, 61], fill=(7, 6, 12, 110))
    # tail
    line(d, [(16, 46), (6, 42), (4, 50)], AD, 4); line(d, [(16, 46), (7, 43)], A, 1)
    # legs
    for lx, off in ((20, 0), (40, 0)):
        line(d, [(lx, 46), (lx - 2, 52), (lx - 4, 58)], AD, 4)
        poly(d, [(lx - 8, 56), (lx - 1, 56), (lx, 60), (lx - 8, 60)], AD)
    bob = -2 if atk else 0
    # body + sac
    ell(d, 14, 30 + bob, 46, 54 + bob, A); ell(d, 18, 32 + bob, 38, 44 + bob, AH)
    sx, sy = 30, 32 + bob
    r = 13 + (2 if atk else 0)
    ell(d, sx - r + 4, sy - r + 2, sx + r + 2, sy + r + 2, AD)
    ell(d, sx - r + 6, sy - r + 4, sx + r - 1, sy + r - 1, AC)
    ell(d, sx - 3, sy - 4, sx + 5, sy + 4, GL)
    for dx, dy in ((-5, 3), (4, 6), (2, -4)):
        disc(d, sx + dx, sy + dy, 1.5, lighten(GL, 0.45))
    # head
    hx = 47 + (3 if atk else 0); hy = 40 + bob
    ell(d, hx - 8, hy - 7, hx + 8, hy + 7, A); ell(d, hx - 4, hy - 5, hx + 3, hy, AH)
    ell(d, hx + 2, hy - 2, hx + 7, hy + 1, C("#13111b")); disc(d, hx + 5, hy - 1, 1.5, GL)
    # mouth
    jaw = 6 if atk else 2
    poly(d, [(hx + 1, hy + 3), (hx + 9, hy + 3), (hx + 7, hy + 6 + jaw), (hx + 1, hy + 6)], AD)
    ell(d, hx + 4, hy + 4, hx + 7, hy + 5 + jaw, GL)
    if atk:
        for dx, dy in ((8, 2), (11, -2), (9, 7)):
            disc(d, hx + dx, hy + dy, 1.6, AC)
    # spines
    for bx in (22, 30, 38):
        poly(d, [(bx - 2, 40 + bob), (bx, 34 + bob), (bx + 2, 40 + bob)], AD)


def draw_bat(t, d, c, atk):
    A, AD, GL, AC = c["armor"], c["armor_d"], c["glow"], c["accent"]
    cx, cy = 32, 34
    flap = atk
    # wings
    for s in (-1, 1):
        if flap:
            pts = [(cx, cy), (cx + s * 10, cy - 16), (cx + s * 26, cy - 22), (cx + s * 20, cy - 8), (cx + s * 26, cy), (cx + s * 14, cy + 2), (cx + s * 16, cy + 10), (cx + s * 5, cy + 8)]
        else:
            pts = [(cx, cy - 2), (cx + s * 8, cy - 12), (cx + s * 14, cy - 14), (cx + s * 16, cy - 6), (cx + s * 24, cy - 2), (cx + s * 17, cy + 3), (cx + s * 23, cy + 9), (cx + s * 11, cy + 7), (cx + s * 4, cy + 9)]
        poly(d, pts, AD)
        poly(d, [(cx, cy - 1), (cx + s * 8, cy - 9), (cx + s * 12, cy - 10), (cx + s * 8, cy), (cx + s * 4, cy + 5)], A)
        for k in range(2):
            line(d, [(cx + s * 5, cy), (cx + s * (18 - k * 4), cy - 2 + k * 6)], AC, 1)
    # body
    ell(d, cx - 5, cy - 6, cx + 5, cy + 10, A); ell(d, cx - 3, cy - 4, cx + 1, cy + 3, lighten(A, 0.25))
    # ears
    poly(d, [(cx - 5, cy - 5), (cx - 7, cy - 14), (cx - 1, cy - 6)], AD)
    poly(d, [(cx + 1, cy - 6), (cx + 6, cy - 14), (cx + 5, cy - 5)], AD)
    # face
    disc(d, cx - 2, cy - 1, 1.7, GL); disc(d, cx + 3, cy - 1, 1.7, GL)
    if atk:
        ell(d, cx - 1, cy + 3, cx + 4, cy + 8, C("#1b1016")); poly(d, [(cx, cy + 4), (cx + 1, cy + 8), (cx + 2, cy + 4)], C("#fff2dd"))
    else:
        disc(d, cx + 1, cy + 2, 1, C("#fff2dd"))
    # feet
    line(d, [(cx - 2, cy + 9), (cx - 4, cy + 14)], AD, 2); line(d, [(cx + 2, cy + 9), (cx + 4, cy + 14)], AD, 2)


def draw_wraith(t, d, c, atk):
    A, AD, GL, AC = c["armor"], c["armor_d"], c["glow"], c["accent"]
    # floating tattered cloak body (no legs, wispy lower edge)
    bob = -3 if atk else 0
    cx = 32; top = 14 + bob
    pts = [(cx - 7, top + 8), (cx - 4, top), (cx + 4, top), (cx + 8, top + 8), (cx + 12, top + 28), (cx + 8 + (4 if atk else 0), top + 42),
           (cx + 2, top + 36), (cx - 2, top + 44), (cx - 8, top + 36), (cx - 12 - (3 if atk else 0), top + 26)]
    poly(d, pts, A)
    poly(d, [(cx - 6, top + 8), (cx - 1, top + 4), (cx - 2, top + 34), (cx - 8, top + 36), (cx - 11, top + 26)], AD)
    # hood
    poly(d, [(cx - 7, top + 10), (cx - 6, top + 1), (cx, top - 3), (cx + 7, top + 2), (cx + 8, top + 10), (cx + 4, top + 14), (cx - 3, top + 14)], AD)
    poly(d, [(cx, top + 3), (cx + 6, top + 6), (cx + 6, top + 12), (cx + 1, top + 12)], C("#0f0e18"))
    disc(d, cx + 2, top + 8, 1.6, GL); disc(d, cx + 5, top + 8, 1.4, GL)
    # arms / claws
    if atk:
        for s, yy in ((1, top + 12), (-1, top + 20)):
            ex = cx + (16 if s == 1 else -15); ey = yy - 2
            line(d, [(cx + s * 5, yy), (cx + s * 10, yy + 5), (ex, ey)], A, 4)
            for k in (-2, 1, 4):
                _blade(d, ex, ey, ex + s * 8, ey + k, 3, c["bone"] if "bone" in c else lighten(GL, 0.15), EC["steel_h"], AD)
    else:
        for s in (-1, 1):
            ex = cx + s * 11; ey = top + 24
            line(d, [(cx + s * 6, top + 16), (cx + s * 9, top + 20), (ex, ey)], A, 4)
            for k in (-1, 2):
                line(d, [(ex, ey), (ex + s * 4, ey + 4 + k)], A, 2)
    # chest glow
    disc(d, cx + 1, top + 21, 3, GL); disc(d, cx, top + 20, 1.4, (255, 255, 255, 220))
    # tatters
    for i in range(3):
        line(d, [(cx - 8 + i * 5, top + 34), (cx - 9 + i * 5, top + 41)], C("#d7d7ff") if i == 1 else GL, 1)


def draw_bell_wraith(t, d, c, atk):
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    bob = -3 if atk else 0
    cx, cy = 32, 30 + bob
    # spectral tail
    for k, w in ((0, 7), (1, 5)):
        line(d, [(cx - 3, cy + 16 + k * 5), (cx - 8, cy + 24 + k * 5), (cx - 2, cy + 28 + k * 5), (cx + 5, cy + 24 + k * 5)], (AD[0], AD[1], AD[2], 210 - k * 50), w)
    # bell body
    ell(d, cx - 14, cy - 14, cx + 14, cy + 14, A)
    poly(d, [(cx - 18, cy + 10), (cx - 12, cy - 14), (cx + 12, cy - 14), (cx + 18, cy + 10), (cx + 22, cy + 17), (cx - 22, cy + 17)], A)
    poly(d, [(cx - 11, cy - 12), (cx - 3, cy - 12), (cx - 6, cy + 14), (cx - 16, cy + 13)], AH)
    poly(d, [(cx + 5, cy - 12), (cx + 11, cy - 12), (cx + 16, cy + 13), (cx + 7, cy + 14)], AD)
    rect(d, cx - 21, cy + 15, cx + 21, cy + 19, AD); line(d, [(cx - 16, cy + 17), (cx + 16, cy + 17)], AC, 1)
    # face of ghost in bell: eyes
    ell(d, cx - 7, cy - 4, cx + 7, cy + 8, C("#101522"))
    disc(d, cx - 3, cy, 2, GL); disc(d, cx + 4, cy, 2, GL)
    if atk:
        ell(d, cx - 1, cy + 4, cx + 4, cy + 10, C("#8ff4ff")); disc(d, cx + 1, cy + 6, 1.2, (255, 255, 255, 230))
    # clapper and crown loop
    d.arc([cx - 6, cy - 24, cx + 6, cy - 10], 180, 360, fill=AC, width=3)
    disc(d, cx, cy + 22, 4, AD); disc(d, cx, cy + 22, 2.3, GL)
    if atk:
        for r, aa in ((22, 180), (28, 100)):
            d.arc([cx - r, cy - r + 4, cx + r, cy + r + 4], 0, 360, fill=(GL[0], GL[1], GL[2], aa), width=2)


def draw_golem(t, d, c, atk):
    """Big blocky golem/brute, feet baseline 58, large silhouette."""
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    body = c["body"] if "body" in c else A
    d.ellipse([6, 55, 58, 61], fill=(7, 6, 12, 120))
    bob = -2 if atk else 0
    # legs
    for lx, s in ((20, -1), (44, 1)):
        rect(d, lx - 7, 42, lx + 7, 57, AD)
        rect(d, lx - 6, 43, lx + 5, 50, body)
        rect(d, lx - 8 + (2 if atk and s == 1 else 0), 55, lx + 9 + (2 if atk and s == 1 else 0), 59, AD)
        line(d, [(lx - 5, 47), (lx + 4, 47)], AH, 1)
    # torso giant
    cx = 32; sh = 20 + bob; hip = 46 + bob
    pts = [(cx - 17, sh + 2), (cx + 17, sh + 2), (cx + 22, sh + 12), (cx + 17, hip), (cx - 17, hip), (cx - 22, sh + 12)]
    poly(d, pts, body)
    poly(d, [(cx - 17, sh + 3), (cx - 4, sh + 3), (cx - 7, hip - 1), (cx - 17, hip - 2), (cx - 21, sh + 12)], AD)
    poly(d, [(cx - 3, sh + 4), (cx + 15, sh + 4), (cx + 16, sh + 16), (cx - 3, sh + 15)], AH)
    # cracks / core
    if c.get("core"):
        disc(d, cx, sh + 16, 8, AD); disc(d, cx, sh + 16, 5.5, GL); disc(d, cx - 1, sh + 15, 2.5, (255, 250, 230, 255))
        for dx1, dy1, dx2, dy2 in ((-6, -4, -12, -1), (6, 2, 12, 7), (-3, 6, -9, 12), (2, -6, 8, -12)):
            line(d, [(cx + dx1, sh + 16 + dy1), (cx + dx2, sh + 16 + dy2)], GL, 2)
    else:
        line(d, [(cx - 8, sh + 8), (cx + 6, sh + 10), (cx + 11, sh + 18)], AD, 2)
    # head
    hy = sh - 7
    rect(d, cx - 9, hy - 6, cx + 9, hy + 9, body)
    poly(d, [(cx - 9, hy - 6), (cx - 5, hy - 12), (cx + 6, hy - 11), (cx + 9, hy - 6)], AH)
    rect(d, cx - 2, hy, cx + 11, hy + 4, C("#101019"))
    disc(d, cx + 3, hy + 2, 2, GL); disc(d, cx + 8, hy + 2, 1.7, GL)
    line(d, [(cx - 8, hy + 5), (cx + 8, hy + 5)], AD, 2)
    # shoulders / arms
    for s in (-1, 1):
        px = cx + s * 21; py = sh + 10
        ell(d, px - 10, py - 9, px + 10, py + 9, body if s == 1 else AD)
        ell(d, px - 7, py - 7, px + 2, py - 1, AH)
        # huge fist arm
        if atk and s == 1:
            fx, fy = cx + 39, sh + 20
            line(d, [(px, py + 4), (px + 10, py + 10), (fx, fy)], AD, 14)
            line(d, [(px, py + 4), (px + 10, py + 10), (fx, fy)], body, 10)
            disc(d, fx + 2, fy + 2, 10, AD); disc(d, fx, fy, 7, body); disc(d, fx - 3, fy - 3, 2.5, AH)
            line(d, [(fx - 4, fy + 6), (fx + 5, fy + 2)], GL, 2)
        else:
            fx, fy = px + s * 3, py + 26
            line(d, [(px, py + 4), (px + s * 2, py + 15), (fx, fy)], AD, 13)
            line(d, [(px, py + 4), (px + s * 2, py + 15), (fx, fy)], body, 9)
            disc(d, fx, fy + 2, 8.5, AD); disc(d, fx - s * 1, fy, 6, body); disc(d, fx - s * 2, fy - 2, 2, AH)
    # extra: moss, roots, flames, crystals
    if c.get("crystal"):
        for bx, bh, s in ((cx - 12, 15, -1), (cx + 10, 18, 1), (cx - 2, 13, 0)):
            bx2 = bx + 6
            poly(d, [(bx2 - 5, sh + 4), (bx2 + s * 3, sh + 4 - bh), (bx2 + 6, sh + 7)], GL)
            line(d, [(bx2, sh + 4), (bx2 + s * 3, sh + 4 - bh)], (255, 255, 255, 220), 1)
        for bx, bh, s in ((cx - 16, 12, -1), (cx + 14, 15, 1)):
            poly(d, [(bx - 5, 56), (bx + s * 4, 56 - bh), (bx + 6, 56)], GL)
    if c.get("moss"):
        for bx, by in ((cx - 20, sh + 3), (cx - 10, sh + 1), (cx + 15, sh + 4), (cx - 20, hip - 3)):
            line(d, [(bx, by), (bx + 6, by + 2), (bx + 9, by + 6)], c["moss"], 3)
    if c.get("roots"):
        for s in (-1, 1):
            line(d, [(cx + s * 15, sh + 2), (cx + s * 22, sh - 12), (cx + s * 26, sh - 5), (cx + s * 32, sh - 14)], AD, 4)
            line(d, [(cx + s * 22, sh - 12), (cx + s * 25, sh - 21)], AD, 3)
            line(d, [(cx + s * 15, sh + 2), (cx + s * 22, sh - 12)], c["moss"], 1)
    if c.get("flame"):
        for bx, by, s in ((cx + 21, sh + 1, 1), (cx - 21, sh + 2, -1), (cx + 9, hy - 6, 1), (cx - 9, hy - 5, -1)):
            for k in range(3):
                fx = bx + s * k * 4
                poly(d, [(fx - 4, by), (fx + s * 2, by - 12 - k * 2), (fx + 5, by)], C("#ff8b32") if k % 2 == 0 else C("#ffd05a"))
        line(d, [(cx - 16, hip - 2), (cx + 16, hip - 2)], GL, 2)
    if c.get("bone"):
        # ribs
        for yy in range(sh + 8, hip - 2, 5):
            line(d, [(cx - 10, yy), (cx + 8, yy + 1)], AD, 2)
        disc(d, cx + 2, sh + 15, 4, AD); disc(d, cx + 2, sh + 15, 2, GL)


def draw_miner(t, d, c, atk):
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    d.ellipse([16, 56, 50, 61], fill=(7, 6, 12, 110))
    bob = 1 if atk else 0
    # short legs
    for lx in (26, 38):
        rect(d, lx - 3, 48, lx + 3, 58, AD); rect(d, lx - 4, 56, lx + 5, 60, C("#2a2321"))
    # torso
    rect(d, 22, 34 + bob, 43, 52 + bob, C("#6b4a38")); rect(d, 24, 35 + bob, 32, 50 + bob, C("#92664b"))
    rect(d, 22, 44 + bob, 43, 48 + bob, AD)
    # head + big helmet
    ell(d, 25, 18 + bob, 45, 37 + bob, C("#d6a23f")); ell(d, 28, 20 + bob, 38, 28 + bob, C("#f2cf7d"))
    rect(d, 32, 27 + bob, 47, 34 + bob, C("#19151a"))
    disc(d, 38, 30 + bob, 2, GL); disc(d, 43, 30 + bob, 1.6, GL)
    poly(d, [(30, 20 + bob), (32, 10 + bob), (36, 20 + bob)], C("#f0cf85"))
    disc(d, 35, 20 + bob, 3.5, C("#fff4c0"))
    # arm + bomb
    ax, ay = 42, 38 + bob
    if atk:
        ex, ey = 52, 26
        line(d, [(ax, ay), (ex, ey)], A, 5); disc(d, ex, ey, 3, C("#5a4032"))
        disc(d, ex + 3, ey - 4, 9, C("#39323f")); disc(d, ex + 1, ey - 6, 3, C("#6d6379"))
        line(d, [(ex + 4, ey - 12), (ex + 8, ey - 18)], C("#d3b777"), 2)
        disc(d, ex + 9, ey - 20, 3, GL); disc(d, ex + 8, ey - 19, 1.5, C("#fff6d0"))
        for a in range(0, 360, 45):
            disc(d, ex + 9 + 8 * math.cos(math.radians(a)), ey - 20 + 8 * math.sin(math.radians(a)), 1.2, C("#ffbf5c"))
    else:
        ex, ey = 48, 47
        line(d, [(ax, ay), (ex, ey)], A, 5); disc(d, ex, ey, 3, C("#5a4032"))
        disc(d, ex + 3, ey + 1, 7, C("#39323f")); disc(d, ex + 1, ey - 1, 2.4, C("#6d6379"))
        line(d, [(ex + 4, ey - 6), (ex + 7, ey - 10)], C("#d3b777"), 2); disc(d, ex + 8, ey - 11, 1.8, GL)
    # belt with tools
    rect(d, 24, 48 + bob, 28, 54 + bob, C("#c9a257")); rect(d, 36, 48 + bob, 40, 54 + bob, C("#c9a257"))


def draw_worm(t, d, c, atk):
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    d.ellipse([8, 54, 58, 61], fill=(7, 6, 12, 110))
    # segmented body rising from bottom, arcs
    pts = [(20, 59), (14, 50), (18, 40), (28, 34), (38, 38)]
    if atk:
        pts = [(16, 59), (10, 46), (16, 34), (30, 28), (42, 24)]
    for i, (px, py) in enumerate(pts):
        r = 9 - i * 0.9
        disc(d, px, py, r, A if i % 2 else AD)
        disc(d, px - 2, py - 3, r * 0.45, AH)
        line(d, [(px + r * 0.4, py - r * 0.7), (px + r * 0.2, py + r * 0.6)], AD, 1)
    # armored plates
    for i in range(2, len(pts)):
        px, py = pts[i]; r = 9 - i * 0.9
        d.arc([px - r, py - r, px + r, py + r], 60, 140, fill=AC, width=2)
    # head at end, mouth open
    hx, hy = pts[-1]; hx += 6; hy -= 2
    ell(d, hx - 7, hy - 7, hx + 8, hy + 7, A)
    jaw = 7 if atk else 2
    poly(d, [(hx + 1, hy), (hx + 12, hy - 6), (hx + 12, hy - 1), (hx + 4, hy + 2)], AD)
    poly(d, [(hx + 1, hy + 2), (hx + 12, hy + 5 + jaw), (hx + 10, hy + 9 + jaw), (hx + 2, hy + 6)], AD)
    ell(d, hx + 4, hy + 1, hx + 10, hy + 4 + jaw // 2, C("#2a1118"))
    for txx in (hx + 5, hx + 8):
        poly(d, [(txx, hy + 1), (txx + 1, hy + 6), (txx + 2, hy + 1)], (240, 234, 220, 255))
        poly(d, [(txx, hy + 3 + jaw), (txx + 1, hy - 1 + jaw), (txx + 2, hy + 3 + jaw)], (240, 234, 220, 255))
    disc(d, hx + 2, hy - 3, 1.8, GL)
    if atk:
        line(d, [(hx + 12, hy - 5), (hx + 17, hy - 9)], GL, 1); line(d, [(hx + 12, hy + 7 + jaw), (hx + 17, hy + 10 + jaw)], GL, 1)


def draw_eye(t, d, c, atk):
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    bob = -3 if atk else 0
    cx, cy = 32, 30 + bob
    # tentacles
    for i, (ox, ln, ph) in enumerate(((-10, 20, 0), (-4, 25, 1), (4, 26, 0), (11, 21, 1))):
        pts = [(cx + ox, cy + 10)]
        for k in range(1, 5):
            pts.append((cx + ox + int(4 * math.sin(k * 1.4 + i + (1 if atk else 0))), cy + 10 + k * ln / 4))
        line(d, pts, AD, 4); line(d, pts, A, 2)
    # wings
    for s in (-1, 1):
        base = (cx + s * 14, cy - 6)
        pts = [base, (base[0] + s * 14, base[1] - 12), (base[0] + s * 20, base[1] - 4), (base[0] + s * 16, base[1] + 2), (base[0] + s * 18, base[1] + 10), (base[0] + s * 6, base[1] + 8)]
        poly(d, pts, AD); line(d, [(base[0] + s * 2, base[1]), (base[0] + s * 15, base[1] - 8)], AC, 1)
    # eyeball
    ell(d, cx - 17, cy - 15, cx + 17, cy + 15, c.get("bone", C("#d8d4c8")))
    ell(d, cx - 12, cy - 11, cx + 2, cy - 1, (255, 255, 255, 180))
    # veins
    for pts in (((cx - 15, cy + 2), (cx - 10, cy + 5), (cx - 12, cy + 9)), ((cx + 8, cy - 12), (cx + 5, cy - 7), (cx + 10, cy - 4))):
        line(d, pts, C("#b05656"), 1)
    # iris/pupil looking right
    ix, iy = cx + 5 + (2 if atk else 0), cy + (1 if atk else 0)
    disc(d, ix, iy, 8, GL); disc(d, ix, iy, 5.5, lighten(GL, 0.35)); disc(d, ix + 1, iy, 3, C("#120f18")); disc(d, ix - 2, iy - 2, 1.8, (255, 255, 255, 240))
    # eyelids / lashes
    d.arc([cx - 17, cy - 16, cx + 17, cy + 14], 200, 340, fill=AD, width=2)
    if atk:
        d.arc([ix - 12, iy - 12, ix + 12, iy + 12], 0, 360, fill=GL, width=2)


def draw_mimic(t, d, c, atk):
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    if not atk:
        # closed chest
        d.ellipse([8, 56, 56, 61], fill=(7, 6, 12, 110))
        rect(d, 12, 34, 52, 58, C("#6b4630")); rect(d, 14, 36, 50, 56, C("#8f6240"))
        poly(d, [(10, 36), (16, 20), (48, 20), (54, 36)], C("#7a5138"))
        poly(d, [(14, 34), (18, 23), (34, 23), (34, 34)], C("#a6774d"))
        line(d, [(10, 36), (54, 36)], C("#c9a257"), 3)
        for x in (20, 44):
            rect(d, x - 2, 30, x + 2, 54, C("#c9a257")); rect(d, x - 1, 39, x + 1, 45, C("#2b2220"))
        rect(d, 29, 38, 36, 45, C("#d5b15e")); rect(d, 31, 40, 34, 43, C("#2b2220"))
    else:
        # open mimic, huge maw, tongue and teeth, little feet
        d.ellipse([6, 56, 58, 61], fill=(7, 6, 12, 110))
        poly(d, [(12, 58), (16, 36), (26, 22), (46, 20), (56, 34), (54, 58)], C("#6b4630"))
        poly(d, [(16, 54), (19, 38), (28, 26), (36, 26), (36, 54)], C("#8f6240"))
        # lid raised behind
        poly(d, [(26, 24), (34, 10), (54, 8), (58, 24)], C("#7a5138"))
        poly(d, [(31, 21), (37, 13), (50, 12), (52, 21)], C("#a6774d"))
        # maw
        poly(d, [(22, 34), (34, 28), (48, 30), (56, 38), (52, 54), (42, 58), (24, 56), (18, 46)], C("#2a1118"))
        poly(d, [(28, 46), (36, 40), (46, 44), (40, 54), (30, 54)], C("#b53b52"))
        # teeth top & bottom
        for xx in (24, 30, 36, 42, 48):
            poly(d, [(xx, 33 + abs(xx - 36) // 4), (xx + 3, 33), (xx + 6, 34 + abs(xx - 36) // 4), (xx + 3, 40)], (240, 230, 210, 255))
        for xx in (26, 33, 40, 47):
            poly(d, [(xx, 57), (xx + 3, 57), (xx + 3, 50), (xx + 1, 48)], (240, 230, 210, 255))
        # tongue curling out
        line(d, [(36, 48), (46, 54), (56, 50), (58, 42)], C("#e2607f"), 4); line(d, [(36, 48), (46, 54), (55, 50)], C("#ff9aae"), 1)
        # eyes glowing in maw/dark
        disc(d, 34, 31, 2.2, GL); disc(d, 45, 32, 2.2, GL)
        # gold trim
        line(d, [(12, 56), (18, 38)], C("#c9a257"), 2); line(d, [(54, 56), (56, 36)], C("#c9a257"), 2)
        for s in (-1, 1):
            line(d, [(28 + s * 6, 56), (24 + s * 6, 60)], C("#8f6240"), 4)
            line(d, [(42 + s * 5, 58), (44 + s * 5, 61)], C("#8f6240"), 4)
        # drool/flesh
        for xx, yy in ((30, 42), (48, 40), (52, 47)):
            disc(d, xx, yy, 1.2, C("#ffd0d8"))


def draw_druid(t, d, c, atk):
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    d.ellipse([14, 56, 52, 61], fill=(7, 6, 12, 110))
    # long robe
    pts = [(24, 30), (40, 30), (46, 58), (36, 60), (30, 55), (22, 58), (16, 59)]
    poly(d, pts, A); poly(d, [(24, 32), (32, 32), (28, 57), (18, 58)], AD)
    # hem
    for i in range(4):
        line(d, [(20 + i * 7, 56 + (i % 2)), (17 + i * 7, 60)], AC if i % 2 else AD, 2)
    # antlered skull head
    hx, hy = 32, 22
    ell(d, hx - 7, hy - 6, hx + 7, hy + 7, c.get("bone", C("#cfc7ae")))
    rect(d, hx - 2, hy + 1, hx + 8, hy + 4, C("#11111a")); disc(d, hx + 3, hy + 2, 1.6, GL); disc(d, hx + 6, hy + 2, 1.3, GL)
    # antlers
    for bx, s in ((hx - 3, -1), (hx + 3, 1)):
        line(d, [(bx, hy - 5), (bx + s * 5, hy - 17)], C("#8a7454"), 3)
        line(d, [(bx + s * 2, hy - 9), (bx + s * 10, hy - 12)], C("#8a7454"), 2)
        line(d, [(bx + s * 4, hy - 13), (bx + s * 2, hy - 21)], C("#8a7454"), 2)
    # branch/root staff
    ex, ey = 46, 36
    line(d, [(ex, ey), (ex + 4, ey + 20)], C("#5d4a36"), 4)
    if atk:
        topx, topy = 54, 14
        line(d, [(ex, ey), (topx, topy)], C("#5d4a36"), 4)
        d.arc([topx - 10, topy - 10, topx + 10, topy + 10], 0, 360, fill=AC, width=3)
        for a in (0, 120, 240):
            xx = topx + 9 * math.cos(math.radians(a)); yy = topy + 9 * math.sin(math.radians(a))
            disc(d, xx, yy, 2.5, GL)
        disc(d, topx, topy, 4, GL); disc(d, topx - 1, topy - 1, 1.8, (255, 255, 255, 230))
    else:
        topx, topy = 52, 26
        line(d, [(ex, ey), (topx, topy)], C("#5d4a36"), 4)
        poly(d, [(topx - 5, topy), (topx + 2, topy - 10), (topx + 7, topy - 3), (topx + 2, topy + 2)], AC)
        disc(d, topx + 4, topy, 2.5, GL)
    # arms
    line(d, [(38, 34), (48, 36)], A, 5); line(d, [(24, 35), (18, 44), (20, 48)], AD, 4)
    disc(d, 20, 48, 2.4, c.get("bone", C("#cfc7ae")))
    # hanging charms
    for dx, dy in ((27, 39), (35, 41)):
        line(d, [(dx, 34), (dx, dy)], AC, 1); disc(d, dx, dy + 2, 1.8, GL)


def draw_treant(t, d, c, atk):
    """Forest root guardian - tall wooden treant."""
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    d.ellipse([6, 55, 58, 61], fill=(7, 6, 12, 120))
    bob = -2 if atk else 0
    # roots/feet
    for s in (-1, 1):
        line(d, [(32 + s * 7, 50), (32 + s * 16, 58), (32 + s * 20, 58)], AD, 6)
        line(d, [(32 + s * 10, 54), (32 + s * 9, 60)], AD, 4)
        line(d, [(32 + s * 7, 51), (32 + s * 16, 58)], A, 2)
    # trunk
    pts = [(22, 54), (24, 28 + bob), (20, 20 + bob), (28, 22 + bob), (32, 14 + bob), (37, 22 + bob), (45, 19 + bob), (42, 28 + bob), (43, 54)]
    poly(d, pts, A)
    poly(d, [(24, 53), (25, 29 + bob), (23, 22 + bob), (30, 24 + bob), (33, 22 + bob), (33, 54)], AD)
    poly(d, [(36, 24 + bob), (42, 22 + bob), (40, 30 + bob), (41, 52), (36, 52)], AH)
    # bark lines
    for yy in (34, 40, 46):
        line(d, [(27, yy), (39, yy - 1)], darken(A, 0.35), 1)
    # face in trunk
    ell(d, 27, 28 + bob, 35, 37 + bob, C("#16130f")); ell(d, 36, 29 + bob, 42, 36 + bob, C("#16130f"))
    disc(d, 31, 32 + bob, 2.2, GL); disc(d, 39, 32 + bob, 2, GL)
    if atk:
        poly(d, [(29, 38 + bob), (38, 38 + bob), (36, 45 + bob), (31, 45 + bob)], C("#2a1410"))
        line(d, [(31, 40 + bob), (36, 40 + bob)], GL, 1)
    else:
        line(d, [(30, 40 + bob), (37, 40 + bob)], darken(A, 0.5), 2)
    # hollow core glowing
    disc(d, 32, 46 + bob, 4, AD); ell(d, 30, 44 + bob, 34, 48 + bob, GL)
    # branch arms
    if atk:
        ex, ey = 60, 34 + bob
        line(d, [(42, 32 + bob), (50, 28 + bob), (ex, ey)], AD, 8); line(d, [(42, 32 + bob), (50, 28 + bob), (ex, ey)], A, 5)
        for k in (-1, 1, 3):
            line(d, [(ex, ey), (ex + 6, ey + k * 3)], AD, 3)
            disc(d, ex + 6, ey + k * 3, 1.8, AC)
        line(d, [(ex - 4, ey), (ex + 3, ey)], GL, 2)
    else:
        line(d, [(42, 32 + bob), (49, 38 + bob), (47, 47 + bob)], AD, 8); line(d, [(42, 32 + bob), (49, 38 + bob), (47, 47 + bob)], A, 5)
        for k in (-2, 1):
            line(d, [(47, 46 + bob), (44 + k, 52 + bob)], AD, 3)
    # branches/leaves on top
    for s, ln in ((-1, 10), (1, 13)):
        line(d, [(32 + s * 4, 20 + bob), (32 + s * 12, 10 + bob)], AD, 4)
        line(d, [(32 + s * 9, 13 + bob), (32 + s * 17, 14 + bob)], AD, 3)
        for k in range(3):
            disc(d, 32 + s * (10 + k * 3), 8 + bob - k * 2, 4, c.get("moss", AC) if k % 2 else darken(c.get("moss", AC), 0.3))
    # moss hanging
    for bx, by in ((24, 28 + bob), (40, 26 + bob), (28, 50)):
        line(d, [(bx, by), (bx - 1, by + 7), (bx + 2, by + 11)], c.get("moss", AC), 2)


def draw_brute(t, d, c, atk):
    """Horned flame brute / winged corrupted guardian - broad demonic humanoid."""
    A, AD, AH, GL, AC = c["armor"], c["armor_d"], c["armor_h"], c["glow"], c["accent"]
    d.ellipse([8, 55, 56, 61], fill=(7, 6, 12, 110))
    bob = -1 if atk else 0
    # legs
    for lx, s in ((23, -1), (42, 1)):
        line(d, [(lx, 42 + bob), (lx - 3 * s, 50), (lx - 1 * s, 57)], AD, 10)
        line(d, [(lx, 43 + bob), (lx - 3 * s, 50)], A, 6)
        ell(d, lx - 6 * s - 3, 55, lx - 6 * s + 8, 60, AD)
        line(d, [(lx - 5 * s - 2, 57), (lx - 5 * s + 6, 57)], AC, 1)
    # torso muscular
    cx = 32; sh = 20 + bob; hip = 43 + bob
    pts = [(cx - 15, sh + 1), (cx + 15, sh + 1), (cx + 20, sh + 10), (cx + 12, hip + 2), (cx - 12, hip + 2), (cx - 20, sh + 10)]
    poly(d, pts, A)
    poly(d, [(cx - 15, sh + 2), (cx - 3, sh + 2), (cx - 5, hip), (cx - 12, hip), (cx - 19, sh + 10)], AD)
    poly(d, [(cx, sh + 3), (cx + 13, sh + 3), (cx + 15, sh + 12), (cx, sh + 11)], AH)
    line(d, [(cx - 2, sh + 4), (cx + 1, sh + 11)], AC, 2)
    # chest core / cracks
    disc(d, cx + 2, sh + 8, 3.5, GL); disc(d, cx + 1, sh + 7, 1.6, (255, 255, 255, 220))
    # shoulders
    for s in (-1, 1):
        px = cx + s * 19; py = sh + 5
        ell(d, px - 8, py - 8, px + 8, py + 8, A if s == 1 else AD)
        poly(d, [(px - 5, py - 6), (px + s * 3, py - 17), (px + 7, py - 5)], AC)
        poly(d, [(px - 2, py - 6), (px + s * 3, py - 13), (px + 4, py - 5)], lighten(AC, 0.3))
    # head horned
    hx, hy = cx + 1, sh - 6
    ell(d, hx - 8, hy - 7, hx + 8, hy + 8, A)
    poly(d, [(hx - 2, hy - 10), (hx - 10, hy - 24), (hx + 1, hy - 15), (hx + 3, hy - 10)], AC)
    poly(d, [(hx + 3, hy - 10), (hx + 12, hy - 22), (hx + 8, hy - 8)], AC)
    rect(d, hx - 1, hy - 2, hx + 9, hy + 2, C("#16111a"))
    disc(d, hx + 4, hy, 2, GL); disc(d, hx + 8, hy, 1.7, GL)
    poly(d, [(hx - 6, hy + 2), (hx + 8, hy + 2), (hx + 5, hy + 8), (hx - 3, hy + 8)], AD)
    # jaw tusks
    if atk:
        poly(d, [(hx - 2, hy + 6), (hx, hy + 12), (hx + 2, hy + 6)], (240, 232, 214, 255))
        poly(d, [(hx + 4, hy + 6), (hx + 7, hy + 11), (hx + 7, hy + 6)], (240, 232, 214, 255))
    # arms/fists
    if atk:
        ex, ey = 58, 32 + bob
        line(d, [(cx + 20, sh + 8), (cx + 29, sh + 12), (ex, ey)], AD, 14)
        line(d, [(cx + 20, sh + 8), (cx + 29, sh + 12), (ex, ey)], A, 10)
        ell(d, ex - 3, ey - 9, ex + 12, ey + 8, AD); ell(d, ex - 1, ey - 7, ex + 9, ey + 5, A); ell(d, ex + 1, ey - 5, ex + 7, ey, AH)
        line(d, [(ex + 2, ey - 2), (ex + 8, ey - 7)], GL, 2)
        # other arm back
        line(d, [(cx - 20, sh + 9), (cx - 27, sh + 18), (cx - 22, sh + 26)], AD, 12)
        ell(d, cx - 28, sh + 24, cx - 16, sh + 34, AD)
    else:
        for s in (-1, 1):
            line(d, [(cx + s * 20, sh + 8), (cx + s * 27, sh + 18), (cx + s * 24, sh + 28)], AD, 13)
            line(d, [(cx + s * 20, sh + 8), (cx + s * 27, sh + 18), (cx + s * 24, sh + 28)], A, 9)
            ell(d, cx + s * 24 - 8, sh + 26, cx + s * 24 + 8, sh + 40, AD); ell(d, cx + s * 24 - 6, sh + 27, cx + s * 24 + 5, sh + 35, A)
            for k in (-4, 0, 4):
                disc(d, cx + s * 24 + k, sh + 37, 2.2, AC if s == 1 else AD)
    # flames from back/shoulders
    if c.get("flame"):
        for bx, by, s in ((cx - 14, sh - 2, -1), (cx + 6, sh - 14, 1)):
            for k in range(3):
                fx = bx + s * k * 5
                poly(d, [(fx - 5, by + 4), (fx + s * 2, by - 12 - k * 3), (fx + 6, by + 4)], C("#ff7f2e") if k % 2 == 0 else C("#ffd15c"))
    # chains / belt
    line(d, [(cx - 12, hip - 1), (cx + 12, hip - 1)], AC, 3)
    disc(d, cx, hip, 4, AC); disc(d, cx, hip, 2, GL)


def draw_wraith_guard(t, d, c, atk):
    draw_humanoid(t, d, c, atk)


def draw_enemy(img, cfg, atk):
    d = ImageDraw.Draw(img)
    arch = cfg["arch"]
    if arch == "humanoid":
        draw_humanoid(img, d, cfg, atk)
    elif arch == "beast":
        draw_beast(img, d, cfg, atk)
    elif arch == "spider":
        draw_spider(img, d, cfg, atk)
    elif arch == "spitter":
        draw_spitter(img, d, cfg, atk)
    elif arch == "bat":
        draw_bat(img, d, cfg, atk)
    elif arch == "wraith":
        draw_wraith(img, d, cfg, atk)
    elif arch == "bell":
        draw_bell_wraith(img, d, cfg, atk)
    elif arch == "golem":
        draw_golem(img, d, cfg, atk)
    elif arch == "miner":
        draw_miner(img, d, cfg, atk)
    elif arch == "worm":
        draw_worm(img, d, cfg, atk)
    elif arch == "eye":
        draw_eye(img, d, cfg, atk)
    elif arch == "mimic":
        draw_mimic(img, d, cfg, atk)
    elif arch == "druid":
        draw_druid(img, d, c, atk) if False else draw_druid(img, d, cfg, atk)
    elif arch == "treant":
        draw_treant(img, d, cfg, atk)
    elif arch == "brute":
        draw_brute(img, d, cfg, atk)


def build_enemy_configs():
    """Return list of enemy configs in atlas order (39 types)."""
    E = []
    # 0 Fallen Soldier
    E.append(H(arch="humanoid", h=34, w=10, armor=C("#687389"), armor_d=C("#333b50"), armor_h=C("#9fabbf"), cloth=C("#5a2f35"),
               cloth_d=C("#2c161b"), accent=C("#b98a4e"), glow=C("#ffcf6a"), head="helm", weapon="sword", shield="round",
               cape=C("#6b2e35"), cape_d=C("#37161c")))
    # 1 Rust Knight
    E.append(H(arch="humanoid", h=42, w=13, armor=C("#8a6248"), armor_d=C("#422c26"), armor_h=C("#c8976a"), cloth=C("#3d3b4a"),
               cloth_d=C("#1d1c26"), accent=C("#b2403c"), glow=C("#ff7b55"), head="helm", weapon="greatsword", shield=None,
               cape=C("#5d3a30"), cape_d=C("#2e1c18"), bulky=1, extend=2))
    # 2 Corrupted Hound
    cfg = dict(arch="beast", body=C("#4b3659"), armor=C("#4b3659"), armor_d=C("#251a30"), armor_h=C("#7d5f96"),
               glow=C("#ff4a5e"), accent=C("#b04b6e")); E.append(cfg)
    # 3 Crossbow Guard
    E.append(H(arch="humanoid", h=33, w=10, armor=C("#58657a"), armor_d=C("#2b3346"), armor_h=C("#8998b2"), cloth=C("#4c3d39"),
               cloth_d=C("#241b1a"), accent=C("#c19a55"), glow=C("#ffd06a"), head="hood", weapon="crossbow", cape=C("#5a403a"), cape_d=C("#2c1e1b")))
    # 4 Shielded Watchman
    E.append(H(arch="humanoid", h=38, w=13, armor=C("#6d788c"), armor_d=C("#323a4f"), armor_h=C("#a7b2c6"), cloth=C("#3d4c6c"),
               cloth_d=C("#1c2538"), accent=C("#d6ae5f"), glow=C("#ffe08a"), head="helm", weapon="mace", shield="tower",
               bulky=1, cape=C("#34425e"), cape_d=C("#1a2233")))
    # 5 Iron Juggernaut
    E.append(H(arch="humanoid", h=48, w=16, armor=C("#535c70"), armor_d=C("#252b3a"), armor_h=C("#8e9ab0"), cloth=C("#3b2429"),
               cloth_d=C("#1c1013"), accent=C("#c74a3e"), glow=C("#ff6a4a"), head="horned", weapon="mace", shield=None,
               bulky=3, cape=C("#3d262c"), cape_d=C("#1c1013"), extend=3, core=False))
    # 6 Cave Crawler
    cfg = dict(arch="spider", armor=C("#5c7554"), armor_d=C("#293a2a"), armor_h=C("#93ac82"), glow=C("#f2d568"), accent=C("#c9a257"), crystal=False); E.append(cfg)
    # 7 Crystal Spider
    cfg = dict(arch="spider", armor=C("#3a7c8f"), armor_d=C("#183847"), armor_h=C("#7ed3dd"), glow=C("#aef7ff"), accent=C("#e0fbff"), crystal=True); E.append(cfg)
    # 8 Shadow Bat
    cfg = dict(arch="bat", armor=C("#5a3f85"), armor_d=C("#261a3d"), glow=C("#ff5a6e"), accent=C("#b889f0")); E.append(cfg)
    # 9 Crystal Archer
    E.append(H(arch="humanoid", h=35, w=9, armor=C("#4f8fa3"), armor_d=C("#224657"), armor_h=C("#a3e0e8"), cloth=C("#2f3d5c"),
               cloth_d=C("#161f33"), accent=C("#e6c3ff"), glow=C("#b8f6ff"), head="crown", weapon="bow", cape=C("#2c5268"), cape_d=C("#142c3a")))
    # 10 Stone Brute
    cfg = dict(arch="golem", armor=C("#6f726d"), armor_d=C("#353735"), armor_h=C("#a2a69b"), glow=C("#ffcf6a"), accent=C("#8e9a76"), core=True, moss=C("#5f7d55")); E.append(cfg)
    # 11 Explosive Miner
    cfg = dict(arch="miner", armor=C("#7a5a44"), armor_d=C("#3c2b21"), armor_h=C("#ae8462"), glow=C("#ffb347"), accent=C("#e8b458")); E.append(cfg)
    # 12 Burrowing Worm
    cfg = dict(arch="worm", armor=C("#9a7e66"), armor_d=C("#4b392e"), armor_h=C("#d1b291"), glow=C("#ffd06a"), accent=C("#c9a257")); E.append(cfg)
    # 13 Poison Spitter
    cfg = dict(arch="spitter", armor=C("#5f8f50"), armor_d=C("#2a462c"), armor_h=C("#9ec77f"), glow=C("#d4ff6a"), accent=C("#8de04a")); E.append(cfg)
    # 14 Thorn Stalker
    E.append(H(arch="humanoid", h=35, w=8, armor=C("#4d6b45"), armor_d=C("#22311f"), armor_h=C("#8eb078"), cloth=C("#3d3226"),
               cloth_d=C("#1d1711"), accent=C("#a66ba8"), glow=C("#f0d36a"), head="hood", weapon="dual", spikes=True,
               cape=C("#2e4028"), cape_d=C("#162213")))
    # 15 Phantom Wolf
    cfg = dict(arch="beast", body=C("#4b8c98"), armor=C("#4b8c98"), armor_d=C("#1f4350"), armor_h=C("#a5e2e8"),
               glow=C("#c9fbff"), accent=C("#8fe9f2")); E.append(cfg)
    # 16 Corrupted Druid
    cfg = dict(arch="druid", armor=C("#4a6a48"), armor_d=C("#223323"), armor_h=C("#82a377"), glow=C("#d38cff"), accent=C("#9d6ac4"), bone=C("#cfc7ae")); E.append(cfg)
    # 17 Root Guardian
    cfg = dict(arch="treant", armor=C("#5d4a37"), armor_d=C("#2c2118"), armor_h=C("#8b6f52"), glow=C("#ffe07a"), accent=C("#7fae5c"), moss=C("#5f8a4e")); E.append(cfg)
    # 18 Forest Wraith
    cfg = dict(arch="wraith", armor=C("#314a3e"), armor_d=C("#16241e"), glow=C("#9dffb0"), accent=C("#6fae83")); E.append(cfg)
    # 19 Drowned Knight
    E.append(H(arch="humanoid", h=40, w=12, armor=C("#3e6b76"), armor_d=C("#1b3640"), armor_h=C("#7fb1b6"), cloth=C("#223b4b"),
               cloth_d=C("#0f2029"), accent=C("#d2a659"), glow=C("#8cf3ff"), head="helm", weapon="anchor", shield=None,
               cape=C("#1f4652"), cape_d=C("#0e252d"), bulky=1, extend=2))
    # 20 Bell Wraith
    cfg = dict(arch="bell", armor=C("#7d8aa8"), armor_d=C("#2c3752"), armor_h=C("#c4cfe6"), glow=C("#8deaff"), accent=C("#d9b25f")); E.append(cfg)
    # 21 Drowned Priest
    E.append(H(arch="humanoid", h=36, w=9, armor=C("#365b78"), armor_d=C("#182b3f"), armor_h=C("#74a0bf"), cloth=C("#223650"),
               cloth_d=C("#0f1a2a"), accent=C("#d2b06a"), glow=C("#8df0ff"), head="hood", weapon="staff", skirt=True,
               orb=C("#7fe8ff"), cape=C("#1f3c58"), cape_d=C("#0f2032")))
    # 22 Flying Eye
    cfg = dict(arch="eye", armor=C("#c86a7e"), armor_d=C("#5e2c3e"), armor_h=C("#f2a4b4"), glow=C("#ffe36e"), accent=C("#f28aa0"), bone=C("#dcd6c6")); E.append(cfg)
    # 23 Corrupted Paladin
    E.append(H(arch="humanoid", h=44, w=13, armor=C("#6c5d4d"), armor_d=C("#302922"), armor_h=C("#bba37c"), cloth=C("#4d2a3a"),
               cloth_d=C("#24121b"), accent=C("#e0b052"), glow=C("#ff8a5a"), head="crown", weapon="greatsword", shield="tower",
               cape=C("#472b3f"), cape_d=C("#20121d"), bulky=1, extend=3))
    # 24 Bone Crusher
    cfg = dict(arch="golem", armor=C("#c4bca4"), armor_d=C("#5f5847"), armor_h=C("#f0ead6"), glow=C("#9fe9ff"), accent=C("#a53e3e"), core=False, bone=True); E.append(cfg)
    # 25 Healing Cultist
    E.append(H(arch="humanoid", h=35, w=10, armor=C("#b7b5a0"), armor_d=C("#545645"), armor_h=C("#efeede"), cloth=C("#4e6a52"),
               cloth_d=C("#243329"), accent=C("#8ff2ad"), glow=C("#a4ffb8"), head="hood", weapon="lantern", skirt=True,
               cape=C("#445f49"), cape_d=C("#203024")))
    # 26 Mimic Chest
    cfg = dict(arch="mimic", armor=C("#8f6240"), armor_d=C("#4b2f1d"), armor_h=C("#c99a66"), glow=C("#ffd86a"), accent=C("#c9a257")); E.append(cfg)
    # 27 Elite Ash Guard
    E.append(H(arch="humanoid", h=42, w=13, armor=C("#4b3a3d"), armor_d=C("#211619"), armor_h=C("#8c6a63"), cloth=C("#6d1f25"),
               cloth_d=C("#300d11"), accent=C("#ff8238"), glow=C("#ffb04e"), head="horned", weapon="halberd", shield="tower",
               cape=C("#5a1d21"), cape_d=C("#2a0b0e"), bulky=1, extend=3))
    # 28 Flame Brute
    cfg = dict(arch="brute", armor=C("#8a3b2c"), armor_d=C("#3c1916"), armor_h=C("#d2673f"), glow=C("#ffd05a"), accent=C("#ffb347"), flame=True); E.append(cfg)
    # 29 Void Assassin
    E.append(H(arch="humanoid", h=36, w=9, armor=C("#3c2d59"), armor_d=C("#1a1229"), armor_h=C("#7e63b3"), cloth=C("#2a1f40"),
               cloth_d=C("#120d1f"), accent=C("#c267ff"), glow=C("#e08cff"), head="hood", weapon="dual", spikes=True,
               cape=C("#2b1c48"), cape_d=C("#130b24")))
    # 30 Corrupted Mage
    E.append(H(arch="humanoid", h=36, w=9, armor=C("#6a2f45"), armor_d=C("#2f1420"), armor_h=C("#b45c78"), cloth=C("#43233d"),
               cloth_d=C("#1f0f1c"), accent=C("#ff7a4e"), glow=C("#ffb45e"), head="hood", weapon="staff", skirt=True,
               orb=C("#ff6a4a"), cape=C("#4b1f35"), cape_d=C("#220d18"), float=1))
    # 31 Flame Golem
    cfg = dict(arch="golem", armor=C("#4b3838"), armor_d=C("#201717"), armor_h=C("#7e5e56"), glow=C("#ff8b32"), accent=C("#ffc05a"), core=True, flame=True); E.append(cfg)
    # 32 Void Runner
    E.append(H(arch="humanoid", h=37, w=8, armor=C("#3f3263"), armor_d=C("#1b1530"), armor_h=C("#8170c2"), cloth=C("#261d44"),
               cloth_d=C("#100c1f"), accent=C("#a45eff"), glow=C("#d78cff"), head="hood", weapon="claws", spikes=True,
               cape=C("#241a44"), cape_d=C("#110b23")))
    # 33 Blood Leaper
    cfg = dict(arch="beast", body=C("#9a3b50"), armor=C("#9a3b50"), armor_d=C("#481a28"), armor_h=C("#e37b8c"),
               glow=C("#ffd36b"), accent=C("#ff5f7c")); E.append(cfg)
    # 34 Necromancer
    E.append(H(arch="humanoid", h=37, w=10, armor=C("#3f3a4d"), armor_d=C("#1c1926"), armor_h=C("#77708f"), cloth=C("#2d3a36"),
               cloth_d=C("#131b18"), accent=C("#8fe57a"), glow=C("#a6ff8c"), head="skull_hood", weapon="staff", skirt=True,
               orb=C("#8fe57a"), cape=C("#272b3d"), cape_d=C("#11131e"), float=1))
    # 35 Shield Captain
    E.append(H(arch="humanoid", h=41, w=13, armor=C("#7b6b4e"), armor_d=C("#372f21"), armor_h=C("#c7b183"), cloth=C("#5b2632"),
               cloth_d=C("#2a1017"), accent=C("#f0c765"), glow=C("#ffe38c"), head="crown", weapon="spear", shield="tower",
               cape=C("#552535"), cape_d=C("#281018"), bulky=1, extend=2))
    # 36 Corrupted Guardian
    cfg = dict(arch="brute", armor=C("#7b6d8f"), armor_d=C("#342d47"), armor_h=C("#bfb2da"), glow=C("#ff6a5e"), accent=C("#e5bd68"),
               flame=False, wings=True, wing_col=C("#372f4d")); E.append(cfg)
    # 37 Flame Mage
    E.append(H(arch="humanoid", h=36, w=9, armor=C("#a2442a"), armor_d=C("#481b12"), armor_h=C("#e4814f"), cloth=C("#4a1b18"),
               cloth_d=C("#220b0a"), accent=C("#ffd05a"), glow=C("#ffb347"), head="crown", weapon="staff", skirt=True,
               orb=C("#ff9a3c"), cape=C("#63241a"), cape_d=C("#2e0f0a"), float=1))
    # 38 Void Caster
    E.append(H(arch="humanoid", h=37, w=9, armor=C("#343a78"), armor_d=C("#171a3c"), armor_h=C("#7d86d9"), cloth=C("#211f4a"),
               cloth_d=C("#0e0d24"), accent=C("#9a7bff"), glow=C("#b89aff"), head="hood", weapon="staff", skirt=True,
               orb=C("#8f7aff"), cape=C("#252360"), cape_d=C("#101033"), float=1))
    return E


ENEMY_CONFIGS = build_enemy_configs()


def make_enemies():
    atlas = Image.new("RGBA", (10 * 64, 8 * 64), (0, 0, 0, 0))
    assert len(ENEMY_CONFIGS) == 39, len(ENEMY_CONFIGS)
    for i, cfg in enumerate(ENEMY_CONFIGS):
        for atk in (0, 1):
            img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            draw_enemy(img, cfg, atk)
            img = outline(img)
            # glow overlay for eyes/cores
            gl = cfg.get("glow", (255, 200, 100, 255))
            # only add subtle wide glow for attack frames to keep file crisp
            if atk:
                img = glow(img, 32, 30, 26, gl, 18, 26)
            idx = i * 2 + atk
            atlas.paste(img, ((idx % 10) * 64, (idx // 10) * 64))
    save(atlas, "enemies.png")
    print("enemies done")


# =====================================================================
#  BOSSES  (8 bosses, 128px cells, 8 cols x 2 rows atlas = frame0/frame1 per boss)
# =====================================================================
def boss_canvas():
    return Image.new("RGBA", (128, 128), (0, 0, 0, 0))


def big_blade(d, x0, y0, x1, y1, w, col, hi, dark):
    dx, dy = x1 - x0, y1 - y0; L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L, dx / L
    poly(d, [(x0 + nx * w / 2, y0 + ny * w / 2), (x0 - nx * w / 2, y0 - ny * w / 2),
             (x1 - nx * w * 0.3, y1 - ny * w * 0.3), (x1, y1), (x1 + nx * w * 0.4, y1 + ny * w * 0.4)], col)
    poly(d, [(x0 - nx * w / 2, y0 - ny * w / 2), (x0, y0), (x1, y1), (x1 - nx * w * 0.3, y1 - ny * w * 0.3)], dark)
    line(d, [(x0 + nx * w * 0.25, y0 + ny * w * 0.25), (x1, y1)], hi, 2)


def draw_boss_regent(t, d, atk):
    """Iron Regent: giant crowned king in gold-trimmed gunmetal plate, greatsword + tower shield."""
    A, AD, AH, AC, AC2 = C("#5d6377"), C("#2a2e41"), C("#9aa3ba"), C("#c9a257"), C("#872f3a")
    d.ellipse([26, 112, 104, 124], fill=(6, 5, 10, 120))
    bob = -2 if atk else 0
    # crimson cape
    poly(d, [(40, 46), (58, 45), (50, 108), (36, 120), (26, 116), (34, 88), (18, 104), (30, 70)], AC2)
    poly(d, [(38, 49), (50, 49), (40, 100), (30, 110), (36, 88), (24, 98)], darken(AC2, 0.35))
    # legs
    for lx, s in ((50, -1), (72, 1)):
        line(d, [(lx, 88 + bob), (lx + s * 2, 104), (lx + (4 if atk and s == 1 else 0), 116)], AD, 14)
        line(d, [(lx, 89 + bob), (lx + s * 2, 104)], A, 9)
        poly(d, [(lx - 10, 110), (lx + 10, 110), (lx + 14 + (6 if atk and s == 1 else 0), 120), (lx - 10, 120)], AD)
        line(d, [(lx - 8, 114), (lx + 9, 114)], AC, 2)
        disc(d, lx + s, 100, 4, AC)
    # skirt plates
    poly(d, [(48, 82), (80, 82), (86, 102), (72, 98), (64, 104), (54, 98), (42, 102)], A)
    poly(d, [(52, 84), (62, 84), (58, 98), (46, 100)], AD)
    line(d, [(44, 101), (86, 101)], AC, 2)
    for bx in (52, 64, 76):
        disc(d, bx, 95, 2.5, AC)
    # torso
    pts = [(42, 48 + bob), (86, 48 + bob), (94, 62 + bob), (84, 86 + bob), (44, 86 + bob), (34, 62 + bob)]
    poly(d, pts, A)
    poly(d, [(42, 50 + bob), (58, 50 + bob), (54, 84 + bob), (44, 84 + bob), (36, 62 + bob)], AD)
    poly(d, [(58, 51 + bob), (84, 51 + bob), (88, 64 + bob), (60, 66 + bob)], AH)
    # royal tabard
    poly(d, [(58, 60 + bob), (72, 60 + bob), (70, 94 + bob), (64, 100 + bob), (58, 94 + bob)], AC2)
    line(d, [(65, 64 + bob), (65, 94 + bob)], AC, 3)
    poly(d, [(60, 66 + bob), (65, 62 + bob), (70, 66 + bob)], AC)
    # belt
    rect(d, 44, 82 + bob, 84, 88 + bob, C("#3a2c25")); disc(d, 64, 85 + bob, 5, AC); disc(d, 64, 85 + bob, 2.2, AC2)
    # pauldrons huge
    for s in (-1, 1):
        px = 64 + s * 30; py = 54 + bob
        ell(d, px - 15, py - 13, px + 15, py + 13, A if s == 1 else AD)
        ell(d, px - 11, py - 11, px + 3, py - 2, AH)
        for k in (-1, 0, 1):
            poly(d, [(px + k * 8 - 3, py - 10), (px + k * 8 + s * 2, py - 22), (px + k * 8 + 4, py - 8)], AC)
        line(d, [(px - 12, py + 5), (px + 12, py + 5)], AC, 2)
        disc(d, px, py + 5, 3, AC2)
    # head: crowned great helm
    hy = 32 + bob
    ell(d, 53, hy - 12, 77, hy + 14, A); ell(d, 56, hy - 11, 69, hy - 2, AH)
    poly(d, [(52, hy + 2), (78, hy + 2), (74, hy + 16), (57, hy + 16)], AD)
    rect(d, 60, hy, 80, hy + 5, C("#12111a"))
    disc(d, 68, hy + 2.5, 2.2, C("#ffd36b")); disc(d, 74, hy + 2.5, 2, C("#ffd36b"))
    line(d, [(62, hy + 9), (74, hy + 9)], C("#1a1822"), 2)
    # crown
    poly(d, [(52, hy - 9), (49, hy - 25), (58, hy - 16), (63, hy - 29), (69, hy - 17), (78, hy - 26), (76, hy - 8)], AC)
    poly(d, [(55, hy - 10), (53, hy - 19), (59, hy - 14), (64, hy - 21), (69, hy - 14), (74, hy - 19), (73, hy - 9)], C("#ffe19a"))
    disc(d, 64, hy - 13, 2.5, AC2); disc(d, 56, hy - 12, 2, C("#6fd6ff")); disc(d, 72, hy - 12, 2, C("#6fd6ff"))
    # shield arm (left/back, front-facing side)
    sx, sy = 30, 76 + bob
    poly(d, [(14, sy - 24), (38, sy - 30), (46, sy - 8), (38, sy + 20), (24, sy + 30), (10, sy + 16), (6, sy - 8)], AD)
    poly(d, [(16, sy - 20), (36, sy - 25), (41, sy - 8), (34, sy + 15), (24, sy + 23), (14, sy + 12), (11, sy - 7)], A)
    poly(d, [(32, sy - 22), (37, sy - 8), (31, sy + 14), (24, sy + 21), (28, sy - 2)], AD)
    line(d, [(24, sy - 24), (24, sy + 24)], AC, 5); line(d, [(13, sy - 4), (40, sy - 8)], AC, 4)
    disc(d, 24, sy - 1, 7, AC2); disc(d, 24, sy - 1, 4, AC); disc(d, 21, sy - 4, 1.8, C("#ffe6b0"))
    # sword arm + greatsword
    ax, ay = 88, 64 + bob
    if atk:
        ex, ey = 104, 36 + bob
        line(d, [(ax, ay), (ex, ey)], AD, 14); line(d, [(ax, ay), (ex, ey)], A, 9); disc(d, ex, ey, 7, AD); disc(d, ex, ey, 4.5, AC)
        big_blade(d, ex + 3, ey - 2, 118, ey - 46, 17, C("#c7d0e2"), C("#ffffff"), C("#7c88a2"))
        line(d, [(ex + 14, ey - 12), (ex + 23, ey - 34)], AC, 3)
        line(d, [(ex - 8, ey + 8), (ex + 12, ey - 8)], AC, 6)
        # motion arc
        d.arc([60, -40, 136, 86], 20, 100, fill=(255, 224, 150, 180), width=3)
    else:
        ex, ey = 98, 90 + bob
        line(d, [(ax, ay), (ex, ey)], AD, 14); line(d, [(ax, ay), (ex, ey)], A, 9); disc(d, ex, ey, 7, AD); disc(d, ex, ey, 4.5, AC)
        big_blade(d, ex + 2, ey + 2, 114, 124, 17, C("#c7d0e2"), C("#ffffff"), C("#7c88a2"))
        line(d, [(ex - 8, ey - 2), (ex + 10, ey + 4)], AC, 6)
        disc(d, ex - 2, ey + 2, 3, AC2)
        dot_glow(d, 114, 122, 6, C("#ffd88a"))


def dot_glow(d, x, y, r, col):
    disc(d, x, y, r, (col[0], col[1], col[2], 60)); disc(d, x, y, r * 0.6, (col[0], col[1], col[2], 140)); disc(d, x, y, max(1, r * 0.25), (255, 255, 255, 230))


def draw_boss_titan(t, d, atk):
    """Buried Titan: colossal stone giant with glowing crystal core and crystal growths."""
    A, AD, AH, CR, CRD, GL = C("#5d5f68"), C("#2a2b33"), C("#9296a2"), C("#3f8fa3"), C("#1d4554"), C("#93f4ff")
    d.ellipse([16, 112, 114, 124], fill=(6, 5, 10, 120))
    bob = -2 if atk else 0
    # legs
    for lx, s in ((46, -1), (82, 1)):
        poly(d, [(lx - 13, 82 + bob), (lx + 11, 82 + bob), (lx + 15 + (5 if atk and s == 1 else 0), 116), (lx - 17 + (5 if atk and s == 1 else 0), 116)], AD)
        poly(d, [(lx - 9, 84 + bob), (lx + 6, 84 + bob), (lx + 8, 108), (lx - 11, 108)], A)
        line(d, [(lx - 4, 92), (lx + 2, 100), (lx - 2, 107)], AH, 2)
        rect(d, lx - 18 + (5 if atk and s == 1 else 0), 112, lx + 17 + (5 if atk and s == 1 else 0), 120, AD)
        line(d, [(lx - 12, 115), (lx + 10, 115)], CR, 1)
    # torso massive
    pts = [(28, 46 + bob), (98, 46 + bob), (110, 66 + bob), (98, 92 + bob), (30, 92 + bob), (18, 66 + bob)]
    poly(d, pts, A)
    poly(d, [(28, 48 + bob), (54, 48 + bob), (48, 90 + bob), (30, 90 + bob), (20, 66 + bob)], AD)
    poly(d, [(56, 50 + bob), (96, 50 + bob), (102, 68 + bob), (58, 72 + bob)], AH)
    # cracks with glow
    for pts_c in ([(30, 60 + bob), (42, 66 + bob), (38, 78 + bob), (46, 86 + bob)], [(90, 56 + bob), (84, 68 + bob), (94, 78 + bob)]):
        line(d, pts_c, CRD, 4); line(d, pts_c, CR, 2)
    # crystal core in chest
    cx, cy = 64, 68 + bob
    disc(d, cx, cy, 17, AD); disc(d, cx, cy, 14, CRD)
    poly(d, [(cx, cy - 15), (cx + 11, cy - 2), (cx + 5, cy + 14), (cx - 6, cy + 14), (cx - 11, cy - 2)], CR)
    poly(d, [(cx, cy - 15), (cx + 2, cy - 2), (cx - 2, cy + 12), (cx - 6, cy + 14), (cx - 11, cy - 2)], CRD)
    poly(d, [(cx - 3, cy - 9), (cx + 3, cy - 9), (cx + 1, cy + 2), (cx - 2, cy + 3)], GL)
    dot_glow(d, cx - 1, cy - 3, 5, GL)
    for dx, dy, ln in ((0, -15, 8), (11, -2, 7), (-11, -2, 7)):
        line(d, [(cx + dx, cy + dy), (cx + dx * 1.5, cy + dy * 1.5)], GL, 2)
    # shoulders with crystal clusters
    for s in (-1, 1):
        px = 64 + s * 40; py = 52 + bob
        ell(d, px - 20, py - 17, px + 20, py + 17, A if s == 1 else AD)
        ell(d, px - 15, py - 15, px + 4, py - 3, AH)
        # crystals
        for k, (ox, hh) in enumerate(((-8, 20), (2, 28), (11, 18))):
            bx = px + ox + s * 4
            poly(d, [(bx - 5, py - 8), (bx + s * 3, py - 8 - hh), (bx + 7, py - 4), (bx + 3, py + 5)], CR if k != 1 else GL)
            poly(d, [(bx + 1, py - 8), (bx + s * 3, py - 8 - hh), (bx + 7, py - 4), (bx + 3, py + 2)], CRD)
            line(d, [(bx + 1, py - 10), (bx + s * 3, py - 6 - hh)], (230, 252, 255, 220), 1)
        line(d, [(px - 16, py + 8), (px + 16, py + 8)], CRD, 3)
    # head sunken between shoulders
    hy = 34 + bob
    poly(d, [(48, hy + 8), (50, hy - 8), (64, hy - 15), (78, hy - 8), (80, hy + 8), (74, hy + 16), (54, hy + 16)], A)
    poly(d, [(52, hy - 7), (64, hy - 12), (72, hy - 7), (66, hy - 3), (56, hy - 3)], AH)
    poly(d, [(52, hy - 6), (58, hy - 16), (62, hy - 8)], CR); poly(d, [(66, hy - 8), (72, hy - 17), (75, hy - 6)], CR)
    rect(d, 54, hy, 76, hy + 6, C("#11121a"))
    disc(d, 61, hy + 3, 2.6, GL); disc(d, 71, hy + 3, 2.4, GL)
    line(d, [(56, hy + 10), (74, hy + 11)], AD, 3)
    if atk:
        line(d, [(58, hy + 10), (72, hy + 10)], GL, 2)
    # arms / fists
    if atk:
        # right fist raised and crashing down left, huge
        line(d, [(100, 62 + bob), (116, 84 + bob), (100, 102 + bob)], AD, 26)
        line(d, [(100, 62 + bob), (116, 84 + bob), (100, 102 + bob)], A, 18)
        ell(d, 70, 92, 112, 126, AD); ell(d, 74, 95, 106, 120, A); ell(d, 78, 96, 96, 108, AH)
        line(d, [(76, 110), (100, 114)], CRD, 4); line(d, [(76, 110), (92, 112)], GL, 2)
        # other arm
        line(d, [(28, 62 + bob), (12, 84 + bob), (22, 104 + bob)], AD, 24); ell(d, 8, 98, 40, 126, AD); ell(d, 12, 100, 34, 122, A)
        for k in (-8, 0, 8):
            line(d, [(24 + k, 104), (22 + k, 122)], CR, 2)
        d.arc([4, 92, 70, 150], 250, 350, fill=(147, 244, 255, 150), width=3)
    else:
        for s in (-1, 1):
            ax = 64 + s * 42
            line(d, [(ax, 62 + bob), (ax + s * 8, 84 + bob), (ax + s * 2, 102 + bob)], AD, 25)
            line(d, [(ax, 62 + bob), (ax + s * 8, 84 + bob), (ax + s * 2, 102 + bob)], A, 17)
            ell(d, ax - 16, 98, ax + 20, 126, AD); ell(d, ax - 12, 100, ax + 14, 120, A); ell(d, ax - 8, 100, ax + 3, 110, AH)
            for k in (-8, 0, 8):
                line(d, [(ax + k, 106), (ax + k + 2, 122)], CRD, 3)
            disc(d, ax - 4, 108, 3, CR)
    # rubble / dust
    for bx, by in ((8, 120), (104, 122), (32, 116)):
        poly(d, [(bx, by), (bx + 6, by - 8), (bx + 13, by), (bx + 9, by + 3), (bx + 2, by + 3)], AD)
        poly(d, [(bx + 6, by - 8), (bx + 13, by), (bx + 8, by)], A)


def draw_boss_stag(t, d, atk):
    """Hollow Stag: towering spectral stag with enormous antlers, skull face, moss and violet glow."""
    A, AD, AH, GL, AC, MOSS = C("#42594a"), C("#1b2b24"), C("#7d9b82"), C("#e68cff"), C("#9b6bcf"), C("#6f9c5b")
    d.ellipse([14, 112, 116, 124], fill=(6, 5, 10, 120))
    bob = -3 if atk else 0
    # rear legs (far)
    for lx, colr in ((40, AD), (88, AD)):
        line(d, [(lx, 82 + bob), (lx - 4, 100), (lx - 6, 116)], colr, 8)
        line(d, [(lx - 6, 116), (lx - 5, 121)], colr, 9)
    # body
    cx, cy = 60, 76 + bob
    ell(d, 24, 58 + bob, 98, 98 + bob, A)
    ell(d, 34, 60 + bob, 86, 76 + bob, AH)
    # ribs / spectral fur
    for i in range(5):
        bx = 42 + i * 9
        line(d, [(bx, 62 + bob), (bx - 2, 84 + bob)], AD, 2)
        line(d, [(bx + 1, 64 + bob), (bx, 78 + bob)], AH, 1)
    # spectral wisp underbelly
    for i, (bx, ln) in enumerate(((34, 14), (48, 20), (62, 18), (76, 15), (88, 10))):
        poly(d, [(bx, 94 + bob), (bx + 5, 94 + bob), (bx + 2 + (i % 2) * 2, 94 + ln + bob)], (GL[0], GL[1], GL[2], 140)) if False else None
        line(d, [(bx + 2, 94 + bob), (bx + (i % 2) * 2, 94 + ln + bob)], GL, 2)
    # moss / plants on back
    for bx, by in ((38, 62 + bob), (52, 58 + bob), (72, 59 + bob), (86, 64 + bob)):
        line(d, [(bx, by), (bx - 3, by - 8), (bx - 7, by - 5)], MOSS, 3)
        disc(d, bx - 7, by - 6, 3, MOSS); disc(d, bx - 2, by - 4, 3, darken(MOSS, 0.2))
    # front legs
    for lx, s in ((48, -1), (80, 1)):
        kx = lx + (-8 if atk and s == 1 else 0); ky = 98
        fx = lx + (-16 if atk and s == 1 else (4 if atk else 0)); fy = 118
        line(d, [(lx, 88 + bob), (kx, ky), (fx, fy - 4)], A, 9)
        line(d, [(lx, 88 + bob), (kx, ky)], AH, 2)
        poly(d, [(fx - 6, fy - 5), (fx + 5, fy - 5), (fx + 8, fy), (fx - 6, fy)], AD)
        line(d, [(fx - 4, fy - 2), (fx + 5, fy - 2)], GL, 1)
    # neck & head
    hx, hy = 100 + (5 if atk else 0), 56 + bob
    poly(d, [(82, 64 + bob), (92, 44 + bob), (110, 42 + bob), (114, 62 + bob), (104, 76 + bob), (86, 82 + bob)], A)
    poly(d, [(88, 66 + bob), (94, 49 + bob), (104, 47 + bob), (100, 62 + bob)], AD)
    # skull-like head
    ell(d, hx - 14, hy - 11, hx + 14, hy + 10, C("#d4d1c0"))
    poly(d, [(hx + 5, hy - 4), (hx + 24, hy + 4), (hx + 22, hy + 12), (hx + 4, hy + 9)], C("#b8b4a2"))
    ell(d, hx + 3, hy + 2, hx + 25, hy + 12, AD)
    poly(d, [(hx + 8, hy - 6), (hx + 12, hy + 2), (hx + 8, hy + 2)], C("#17151d")); disc(d, hx + 9, hy - 1, 2, GL)
    if atk:
        poly(d, [(hx + 6, hy + 8), (hx + 10, hy + 20), (hx + 13, hy + 9)], C("#eee9da"))
        dot_glow(d, hx + 22, hy + 8, 8, GL)
    line(d, [(hx + 18, hy + 4), (hx + 21, hy + 8)], C("#5d5a4d"), 2)
    # ears
    poly(d, [(hx - 10, hy - 6), (hx - 20, hy - 16), (hx - 6, hy - 10)], A)
    # huge antlers
    for side, s in ((hx - 5, -1), (hx + 2, 1)):
        base = (side, hy - 8)
        line(d, [base, (side + s * 4, hy - 46), (side + s * 16, hy - 74)], C("#bdb7a0"), 5)
        line(d, [base, (side + s * 4, hy - 46), (side + s * 16, hy - 74)], C("#e6e1cd"), 2)
        for k, (bx, by, tx, ty) in enumerate(((side + s * 1, hy - 22, side + s * 22, hy - 34),
                                              (side + s * 3, hy - 40, side + s * 28, hy - 50),
                                              (side + s * 8, hy - 56, side + s * 34, hy - 64),
                                              (side + s * 12, hy - 66, side + s * 8, hy - 84))):
            line(d, [(bx, by), (tx, ty)], C("#c9c3ac"), 4)
            line(d, [(bx, by), (tx, ty)], C("#efead8"), 1)
            line(d, [(tx, ty), (tx + (4 if k % 2 else -2) * s, ty - 7)], C("#c9c3ac"), 3)
    # glowing eyes / vines
    dot_glow(d, hx + 9, hy - 1, 6, GL)
    line(d, [(hx + 4, hy + 9), (hx + 12, hy + 10), (hx + 20, hy + 9)], GL, 2)
    # spectral wisps around antlers
    for bx, by in ((hx - 18, hy - 40), (hx + 24, hy - 56), (hx + 12, hy - 80)):
        dot_glow(d, bx, by, 4, GL)
    if atk:
        d.arc([22, 14, 126, 112], 190, 300, fill=(230, 140, 255, 130), width=3)


def draw_boss_saint(t, d, atk):
    """Silent Saint: floating veiled saint in pale blue/gold vestments with halo, bell and censer."""
    A, AD, AH, GL, AC, GL2 = C("#6f87a6"), C("#2b3b56"), C("#b7cbe2"), C("#8df0ff"), C("#d9b25f"), C("#ffbf6a")
    bob = -4 if atk else 0
    cx = 64; top = 22 + bob
    # long flowing veil/robe with watery tatters
    pts = [(cx - 18, top + 22), (cx - 12, top + 12), (cx, top + 8), (cx + 12, top + 12), (cx + 18, top + 22),
           (cx + 26, top + 52), (cx + 20 + (6 if atk else 0), top + 80), (cx + 8, top + 74), (cx, top + 86), (cx - 8, top + 76), (cx - 20 - (6 if atk else 0), top + 82), (cx - 26, top + 52)]
    poly(d, pts, A)
    poly(d, [(cx - 18, top + 22), (cx - 8, top + 18), (cx - 12, top + 66), (cx - 20, top + 78), (cx - 25, top + 52)], AD)
    poly(d, [(cx + 4, top + 20), (cx + 16, top + 24), (cx + 22, top + 50), (cx + 14, top + 72), (cx + 8, top + 74)], AH)
    # inner dark vestment
    poly(d, [(cx - 10, top + 24), (cx + 10, top + 24), (cx + 14, top + 68), (cx, top + 82), (cx - 14, top + 68)], AD)
    poly(d, [(cx - 5, top + 26), (cx + 5, top + 26), (cx + 7, top + 62), (cx, top + 72), (cx - 7, top + 62)], AH)
    # gold trim and symbols
    line(d, [(cx - 15, top + 60), (cx, top + 68), (cx + 15, top + 60)], AC, 3)
    line(d, [(cx, top + 28), (cx, top + 64)], AC, 3); line(d, [(cx - 6, top + 38), (cx + 6, top + 38)], AC, 3)
    disc(d, cx, top + 38, 4, GL); disc(d, cx, top + 38, 2, (240, 255, 255, 230))
    # head: veiled, bowed, with serene mask
    hx, hy = cx, top + 8
    ell(d, hx - 12, hy - 13, hx + 12, hy + 15, AD)
    ell(d, hx - 8, hy - 10, hx + 9, hy + 11, C("#d7d9dc"))
    ell(d, hx - 5, hy - 8, hx + 3, hy + 2, C("#f2f3f1"))
    # closed eyes + tear glow
    line(d, [(hx - 2, hy + 1), (hx + 4, hy + 1)], AD, 2); line(d, [(hx + 8, hy + 1), (hx + 12, hy + 1)], AD, 2) if False else None
    line(d, [(hx + 1, hy + 1), (hx + 6, hy + 2)], AD, 2)
    line(d, [(hx + 3, hy + 3), (hx + 3, hy + 9)], GL, 2); dot_glow(d, hx + 3, hy + 9, 3, GL)
    line(d, [(hx, hy + 7), (hx + 5, hy + 7)], darken(AD, 0.1), 1)
    # veil over head
    poly(d, [(hx - 12, hy - 8), (hx - 4, hy - 16), (hx + 10, hy - 13), (hx + 14, hy - 2), (hx + 12, hy + 10), (hx + 9, hy - 4), (hx - 2, hy - 10), (hx - 9, hy + 2)], AH)
    # halo rings
    d.arc([hx - 26, hy - 34, hx + 26, hy - 2], 0, 360, fill=AC, width=4)
    d.arc([hx - 20, hy - 30, hx + 20, hy - 6], 0, 360, fill=(255, 240, 190, 220), width=2)
    for a in range(0, 360, 45):
        xx = hx + 26 * math.cos(math.radians(a)); yy = hy - 18 + 16 * math.sin(math.radians(a))
        disc(d, xx, yy, 2.2, GL)
    if atk:
        for r, aa in ((14, 190), (22, 130), (30, 80)):
            d.arc([hx - r, hy - 18 - r * 0.68, hx + r, hy - 18 + r * 0.68], 0, 360, fill=(141, 240, 255, aa), width=2)
    # arms: one raised holding bell-staff, one lowered with censer
    # back arm + censer
    bx, by = cx - 20, top + 34
    line(d, [(bx, by), (bx - 12, by + 14), (bx - 8, by + 30)], AD, 8); line(d, [(bx, by), (bx - 12, by + 14), (bx - 8, by + 30)], A, 5)
    line(d, [(bx - 8, by + 30), (bx - 8, by + 42)], AC, 2)
    ell(d, bx - 16, by + 40, bx - 1, by + 55, AD); ell(d, bx - 14, by + 42, bx - 3, by + 50, AC)
    disc(d, bx - 8, by + 58, 3, GL2); dot_glow(d, bx - 8, by + 58, 6, C("#ffb347"))
    # front arm + bell
    fx, fy = cx + 20, top + 32
    if atk:
        ex, ey = cx + 42, top + 12
        line(d, [(fx, fy), (ex - 4, ey + 14), (ex, ey)], AD, 9); line(d, [(fx, fy), (ex - 4, ey + 14), (ex, ey)], A, 6)
        line(d, [(ex, ey), (ex + 4, ey + 20)], AC, 4)
        # large bell
        bxx, byy = ex + 4, ey + 34
        poly(d, [(bxx - 16, byy), (bxx - 10, byy - 24), (bxx, byy - 30), (bxx + 10, byy - 24), (bxx + 16, byy), (bxx + 20, byy + 6), (bxx - 20, byy + 6)], AC)
        poly(d, [(bxx - 9, byy - 22), (bxx - 2, byy - 27), (bxx - 5, byy + 2), (bxx - 15, byy + 2)], C("#ffe5a6"))
        rect(d, bxx - 19, byy + 4, bxx + 19, byy + 9, C("#6f5329"))
        disc(d, bxx, byy + 12, 5, C("#4a3a2a")); disc(d, bxx, byy + 12, 2.5, GL)
        for r, aa in ((26, 150), (34, 95)):
            d.arc([bxx - r, byy - r + 10, bxx + r, byy + r + 10], 0, 360, fill=(141, 240, 255, aa), width=3)
        dot_glow(d, bxx, byy + 10, 7, GL)
    else:
        ex, ey = cx + 34, top + 46
        line(d, [(fx, fy), (ex - 4, ey - 8), (ex, ey)], AD, 9); line(d, [(fx, fy), (ex - 4, ey - 8), (ex, ey)], A, 6)
        line(d, [(ex, ey), (ex + 2, ey + 14)], AC, 3)
        ell(d, ex - 9, ey + 12, ex + 11, ey + 34, AC)
        ell(d, ex - 6, ey + 14, ex + 3, ey + 24, C("#ffe4a4"))
        rect(d, ex - 10, ey + 30, ex + 12, ey + 34, C("#6f5329"))
        disc(d, ex + 1, ey + 38, 4, C("#55432c")); dot_glow(d, ex + 1, ey + 38, 5, GL2)
    # water ripples at hem
    for i, (rx, ry) in enumerate(((cx - 26, top + 86), (cx + 18, top + 84), (cx, top + 92))):
        d.arc([cx + rx - cx - 14, ry - 4, cx + rx - cx + 14, ry + 6], 0, 180, fill=(141, 240, 255, 140), width=2)


def draw_boss_warden(t, d, atk):
    """Eternal Warden: towering black/red armored guardian with horned helm, flame greatsword, ember wings."""
    A, AD, AH, AC, AC2, GL, GL2 = C("#46373a"), C("#1d1518"), C("#84655e"), C("#d6a957"), C("#9c2f2f"), C("#ff8b32"), C("#ffd15a")
    d.ellipse([22, 112, 108, 124], fill=(6, 5, 10, 130))
    bob = -2 if atk else 0
    # flame cape/wings behind
    for s in (-1, 1):
        if atk or s == 1:
            pts = [(64 + s * 14, 48 + bob), (64 + s * 34, 22 + bob), (64 + s * 54, 28 + bob), (64 + s * 46, 46 + bob), (64 + s * 62, 58 + bob), (64 + s * 40, 62 + bob), (64 + s * 46, 82 + bob), (64 + s * 22, 70 + bob)]
            if s == -1:
                pts = [(64 - s * 14, 48 + bob), (64 - s * 34, 22 + bob), (64 - s * 54, 28 + bob), (64 - s * 46, 46 + bob), (64 - s * 62, 58 + bob), (64 - s * 40, 62 + bob), (64 - s * 46, 82 + bob), (64 - s * 22, 70 + bob)]
            poly(d, pts, C("#7a2a20"))
            poly(d, [(64 + s * 20, 48 + bob), (64 + s * 36, 30 + bob), (64 + s * 48, 32 + bob), (64 + s * 38, 46 + bob), (64 + s * 50, 54 + bob), (64 + s * 28, 58 + bob)], C("#d75c2e"))
            for k in range(3):
                fx = 64 + s * (28 + k * 7)
                poly(d, [(fx - 5, 42 + bob), (fx + s * 2, 28 + bob - k * 4), (fx + 6, 42 + bob)], GL if k % 2 == 0 else GL2)
    # legs
    for lx, s in ((50, -1), (78, 1)):
        line(d, [(lx, 86 + bob), (lx + s * 2, 102), (lx + (5 if atk and s == 1 else 0), 116)], AD, 15)
        line(d, [(lx, 87 + bob), (lx + s * 2, 102)], A, 10)
        poly(d, [(lx - 10, 110), (lx + 11, 110), (lx + 15 + (6 if atk and s == 1 else 0), 120), (lx - 10, 120)], AD)
        line(d, [(lx - 8, 114), (lx + 10, 114)], AC, 2)
        poly(d, [(lx - 4, 96), (lx + 4, 96), (lx + 1, 106), (lx - 2, 106)], AC)
        disc(d, lx, 98, 3.5, GL)
    # tassets
    poly(d, [(46, 82 + bob), (82, 82 + bob), (88, 102 + bob), (74, 96 + bob), (64, 104 + bob), (54, 96 + bob), (40, 102 + bob)], A)
    poly(d, [(50, 84 + bob), (62, 84 + bob), (58, 98 + bob), (44, 100 + bob)], AD)
    line(d, [(42, 101 + bob), (88, 101 + bob)], AC, 2)
    # torso
    pts = [(42, 46 + bob), (86, 46 + bob), (95, 62 + bob), (84, 86 + bob), (44, 86 + bob), (33, 62 + bob)]
    poly(d, pts, A)
    poly(d, [(42, 48 + bob), (58, 48 + bob), (54, 84 + bob), (44, 84 + bob), (35, 62 + bob)], AD)
    poly(d, [(58, 49 + bob), (84, 49 + bob), (89, 64 + bob), (60, 67 + bob)], AH)
    # molten cracks + core
    for pts_c in ([(44, 60 + bob), (52, 66 + bob), (48, 76 + bob), (56, 82 + bob)], [(86, 58 + bob), (80, 68 + bob), (88, 76 + bob)]):
        line(d, pts_c, C("#5c1f16"), 4); line(d, pts_c, GL, 2)
    cx, cy = 64, 66 + bob
    disc(d, cx, cy, 11, AD); disc(d, cx, cy, 8, C("#5c1f16"))
    poly(d, [(cx, cy - 9), (cx + 6, cy - 1), (cx + 3, cy + 9), (cx - 4, cy + 9), (cx - 6, cy - 1)], GL)
    poly(d, [(cx - 1, cy - 4), (cx + 3, cy + 1), (cx + 1, cy + 6), (cx - 2, cy + 3)], GL2)
    dot_glow(d, cx, cy, 7, GL)
    # belt
    rect(d, 44, 82 + bob, 84, 88 + bob, C("#3a2c25")); disc(d, 64, 85 + bob, 5, AC); disc(d, 64, 85 + bob, 2.2, GL)
    # pauldrons with flame plumes
    for s in (-1, 1):
        px = 64 + s * 31; py = 52 + bob
        ell(d, px - 16, py - 13, px + 16, py + 13, A if s == 1 else AD)
        ell(d, px - 11, py - 11, px + 3, py - 2, AH)
        for k in range(3):
            bx = px - 8 + k * 8
            poly(d, [(bx - 4, py - 8), (bx + s * 2, py - 20 - k * 3), (bx + 5, py - 7)], GL if k != 1 else GL2)
        line(d, [(px - 12, py + 6), (px + 12, py + 6)], AC, 2)
        # spikes
        poly(d, [(px + s * 9, py - 8), (px + s * 20, py - 18), (px + s * 12, py - 2)], AC)
    # head
    hy = 29 + bob
    ell(d, 54, hy - 12, 76, hy + 15, A); ell(d, 57, hy - 11, 69, hy - 2, AH)
    poly(d, [(52, hy + 2), (78, hy + 2), (75, hy + 16), (56, hy + 16)], AD)
    rect(d, 60, hy, 80, hy + 5, C("#100d13"))
    disc(d, 68, hy + 2.5, 2.4, GL); disc(d, 74, hy + 2.5, 2.2, GL2)
    # horns
    for s in (-1, 1):
        bx = 64 + s * 8
        poly(d, [(bx - 4, hy - 9), (bx + s * 12, hy - 32), (bx + s * 2, hy - 22), (bx + 4, hy - 8)], AC)
        poly(d, [(bx + 1, hy - 9), (bx + s * 11, hy - 28), (bx + s * 3, hy - 19)], GL2)
    # crown spike
    poly(d, [(60, hy - 12), (64, hy - 28), (68, hy - 12)], AC)
    disc(d, 64, hy - 13, 2.5, GL)
    # arms + huge flame greatsword
    ax, ay = 88, 62 + bob
    if atk:
        ex, ey = 100, 30 + bob
        line(d, [(ax, ay), (ex, ey)], AD, 15); line(d, [(ax, ay), (ex, ey)], A, 10); disc(d, ex, ey, 7, AD); disc(d, ex, ey, 4.5, AC)
        # sword blade burning
        big_blade(d, ex + 2, ey - 2, 122, ey - 48, 19, C("#e9a35a"), C("#fff0b0"), C("#93401f"))
        for k in range(5):
            t = k / 4.0
            fx = ex + 8 + t * 20; fy = ey - 8 - t * 36
            poly(d, [(fx - 6, fy), (fx + (4 if k % 2 else -4), fy - 11 - (k % 2) * 5), (fx + 7, fy)], GL if k % 2 else GL2)
        line(d, [(ex - 9, ey + 9), (ex + 13, ey - 9)], AC, 6)
        # crossguard fire
        for s in (-1, 1):
            poly(d, [(ex + 2 + s * 3, ey - 2), (ex + s * 16, ey - 12 - s * 2), (ex + s * 6, ey + 3)], GL)
        d.arc([48, -40, 138, 80], 18, 100, fill=(255, 160, 70, 190), width=4)
        d.arc([56, -32, 130, 72], 28, 90, fill=(255, 226, 150, 150), width=2)
    else:
        ex, ey = 100, 88 + bob
        line(d, [(ax, ay), (ex, ey)], AD, 15); line(d, [(ax, ay), (ex, ey)], A, 10); disc(d, ex, ey, 7, AD); disc(d, ex, ey, 4.5, AC)
        big_blade(d, ex + 2, ey + 2, 116, 124, 19, C("#e9a35a"), C("#fff0b0"), C("#93401f"))
        for k in range(3):
            fx = ex + 4 + k * 5; fy = ey + 8 + k * 10
            poly(d, [(fx - 5, fy), (fx + 4, fy - 4), (fx + 6, fy + 5)], GL if k % 2 else GL2)
        line(d, [(ex - 9, ey - 2), (ex + 11, ey + 5)], AC, 6)
        disc(d, ex + 4, ey + 4, 3, GL)
    # left arm gauntlet
    lx, ly = 38, 64 + bob
    line(d, [(lx, ly), (lx - 12, ly + 14), (lx - 6, ly + 30)], AD, 14); line(d, [(lx, ly), (lx - 12, ly + 14), (lx - 6, ly + 30)], A, 9)
    ell(d, lx - 18, ly + 26, lx + 4, ly + 44, AD); ell(d, lx - 15, ly + 28, lx, ly + 40, A)
    for k in (-5, 0, 5):
        line(d, [(lx - 12 + k, ly + 38), (lx - 10 + k, ly + 46)], GL, 2) if False else None
    # embers
    for ex, ey in ((20, 40), (108, 50), (14, 78), (112, 96), (36, 20), (94, 16)):
        dot_glow(d, ex, ey, 3, GL)
    d.ellipse([30, 114, 98, 122], fill=(255, 139, 50, 35)) if False else None


def draw_boss_devourer(t, d, atk):
    """Flame Devourer: great horned beast of living flame and charred scales."""
    A, AD, AH, GL, GL2, AC = C("#6b2a20"), C("#2c1210"), C("#b14a2c"), C("#ff8b32"), C("#ffd15a"), C("#ffe6a8")
    d.ellipse([14, 112, 116, 124], fill=(6, 5, 10, 120))
    bob = -2 if atk else 0
    # flame mane / tail
    for k in range(5):
        bx = 26 + k * 7
        poly(d, [(bx - 7, 64 + bob), (bx + k * 2, 24 + bob - k * 3), (bx + 12, 62 + bob)], GL if k % 2 == 0 else GL2)
    # hind legs (beast body)
    for lx, s in ((38, -1), (88, 1)):
        line(d, [(lx, 84 + bob), (lx - 8 * s, 102), (lx - 4 * s + (10 if atk and s == 1 else 0), 116)], AD, 16)
        line(d, [(lx, 85 + bob), (lx - 8 * s, 102)], A, 11)
        ell(d, lx - 4 * s - 11 + (10 if atk and s == 1 else 0), 112, lx - 4 * s + 13 + (10 if atk and s == 1 else 0), 122, AD)
        for k in (-7, 0, 7):
            poly(d, [(lx - 4 * s + k + (10 if atk and s == 1 else 0), 118), (lx - 4 * s + k + 3 + (10 if atk and s == 1 else 0), 126), (lx - 4 * s + k + 6 + (10 if atk and s == 1 else 0), 118)], AC)
    # body
    ell(d, 26, 54 + bob, 104, 102 + bob, A)
    ell(d, 34, 58 + bob, 92, 74 + bob, AH)
    poly(d, [(40, 86 + bob), (88, 86 + bob), (78, 100 + bob), (50, 100 + bob)], C("#6e2a1a"))
    # scales / ribs
    for i in range(5):
        bx = 42 + i * 10
        line(d, [(bx, 60 + bob), (bx - 3, 88 + bob)], AD, 3)
        line(d, [(bx + 2, 64 + bob), (bx, 82 + bob)], GL, 1)
    # glowing innards
    ell(d, 46, 82 + bob, 86, 96 + bob, C("#3a1510")); ell(d, 52, 84 + bob, 80, 92 + bob, GL2); ell(d, 58, 86 + bob, 72, 90 + bob, (255, 250, 220, 230))
    # flame tongues along back
    for bx, by, hh in ((36, 58 + bob, 22), (52, 53 + bob, 28), (70, 52 + bob, 24), (88, 56 + bob, 20)):
        poly(d, [(bx - 8, by + 4), (bx + 4, by - hh), (bx + 10, by + 3)], GL); poly(d, [(bx - 3, by + 2), (bx + 3, by - hh + 7), (bx + 6, by + 2)], GL2)
    # head raised, horned, huge maw
    hx, hy = 96 + (4 if atk else 0), 52 + bob
    ell(d, hx - 22, hy - 18, hx + 16, hy + 16, A)
    poly(d, [(hx - 14, hy - 12), (hx + 4, hy - 16), (hx + 8, hy - 6), (hx - 8, hy - 5)], AH)
    # horns sweeping back
    for s, off in ((-1, 0), (1, 4)):
        poly(d, [(hx - 8 + s * 3, hy - 11), (hx - 28, hy - 32 - s * 5), (hx - 18, hy - 18), (hx - 2, hy - 10)], AC)
        poly(d, [(hx - 14, hy - 17), (hx - 25, hy - 28 - s * 3), (hx - 16, hy - 18)], C("#fff5d0"))
    # jaw open
    jaw = 12 if atk else 4
    poly(d, [(hx - 2, hy + 4), (hx + 22, hy + 7), (hx + 18, hy + 14 + jaw), (hx + 2, hy + 13 + jaw // 2), (hx - 10, hy + 12)], AD)
    poly(d, [(hx + 0, hy + 6), (hx + 20, hy + 8), (hx + 16, hy + 11 + jaw // 2), (hx + 2, hy + 10)], C("#3a0e0c"))
    # upper teeth
    for k in range(4):
        tx = hx + 4 + k * 5
        poly(d, [(tx, hy + 8), (tx + 2, hy + 14), (tx + 4, hy + 8)], AC)
    # lower teeth
    for k in range(3):
        tx = hx + 5 + k * 5
        poly(d, [(tx, hy + 11 + jaw), (tx + 2, hy + 6 + jaw), (tx + 4, hy + 11 + jaw)], AC)
    # eye
    ell(d, hx + 2, hy - 6, hx + 12, hy + 2, C("#140b0a")); disc(d, hx + 8, hy - 2, 2.6, GL2); dot_glow(d, hx + 8, hy - 2, 5, GL2)
    # maw glow
    if atk:
        dot_glow(d, hx + 16, hy + 12 + jaw // 2, 12, GL)
        for k in range(3):
            poly(d, [(hx + 18, hy + 8 + k * 3), (hx + 38 + k * 3, hy + 4 + k * 6), (hx + 20, hy + 14 + k * 3)], GL if k % 2 == 0 else GL2)
        d.arc([66, 38, 124, 112], 200, 330, fill=(255, 180, 90, 150), width=3)
    # front flame claws
    if atk:
        for s, px in ((-1, 34), (1, 98)):
            line(d, [(px, 78 + bob), (px + s * 14, 92), (px + s * 22, 106)], AD, 13); line(d, [(px, 78 + bob), (px + s * 14, 92)], A, 8)
            for k in (-5, 1, 7):
                poly(d, [(px + s * 22 + k, 104), (px + s * 30 + k, 118), (px + s * 26 + k, 104)], AC)
                dot_glow(d, px + s * 28 + k, 116, 4, GL)
    # embers
    for ex, ey in ((16, 44), (112, 28), (108, 74), (22, 96), (72, 22)):
        dot_glow(d, ex, ey, 3, GL)


def draw_boss_fking(t, d, atk):
    """Forgotten King: gaunt spectral monarch in tattered royal vestments with crown and ghost greatsword."""
    A, AD, AH, CW, CWD, GL, AC = C("#6c6a86"), C("#2f2e44"), C("#aaa8c6"), C("#a58a54"), C("#514326"), C("#8df0ff"), C("#d9b25f")
    bob = -4 if atk else 0
    # ghostly lower body, no legs
    cx = 64; top = 22 + bob
    for k, (bx, ln) in enumerate(((42, 34), (54, 42), (66, 38), (78, 32))):
        pts = [(bx - 12, 92 + bob), (bx + 12, 92 + bob), (bx + 8 + (k - 1) * 3, 96 + ln), (bx + (k - 1) * 6, 90 + ln), (bx - 8 + (k - 1) * 3, 98 + ln)]
        poly(d, pts, (AD[0], AD[1], AD[2], 200)); line(d, [(bx - 6, 96 + bob), (bx - 4 + (k - 1) * 3, 98 + ln - 4)], GL, 2)
    # tattered royal robe
    pts = [(cx - 26, top + 34), (cx - 18, top + 16), (cx, top + 12), (cx + 18, top + 16), (cx + 26, top + 34), (cx + 34, top + 54), (cx + 28, top + 76), (cx + 16, top + 66), (cx + 6, top + 80), (cx - 8, top + 68), (cx - 20, top + 78), (cx - 32, top + 56)]
    poly(d, pts, AD)
    poly(d, [(cx - 18, top + 20), (cx - 4, top + 18), (cx - 8, top + 64), (cx - 18, top + 72), (cx - 28, top + 52)], C("#3e3a58"))
    poly(d, [(cx + 2, top + 18), (cx + 16, top + 20), (cx + 22, top + 40), (cx + 12, top + 58), (cx + 4, top + 62)], C("#5a5678"))
    # tattered gold hem
    for i in range(4):
        line(d, [(cx - 22 + i * 14, top + 74 - abs(i - 1) * 5), (cx - 24 + i * 14, top + 80)], AC, 2)
    # royal sash
    line(d, [(cx - 16, top + 20), (cx + 18, top + 56)], C("#8a2f3a"), 5); line(d, [(cx - 16, top + 20), (cx + 18, top + 56)], AC, 1)
    disc(d, cx + 16, top + 52, 5, AC); disc(d, cx + 16, top + 52, 2.5, C("#8a2f3a"))
    # skeletal shoulders/torso hints under robe
    poly(d, [(cx - 14, top + 24), (cx + 14, top + 24), (cx + 10, top + 46), (cx - 10, top + 46)], C("#3b3956"))
    for i in range(3):
        line(d, [(cx - 9, top + 30 + i * 6), (cx + 9, top + 31 + i * 6)], C("#7d7a9e"), 2)
    # gaunt head + crown
    hx, hy = cx, top + 6
    ell(d, hx - 10, hy - 12, hx + 10, hy + 11, C("#c7c4d4"))
    ell(d, hx - 6, hy - 10, hx + 4, hy - 2, C("#eeebf3"))
    rect(d, hx - 5, hy - 1, hx + 8, hy + 4, C("#12111c"))
    disc(d, hx + 1, hy + 1, 2.4, GL); disc(d, hx + 6, hy + 1, 2.2, GL); dot_glow(d, hx + 3, hy + 1, 5, GL)
    # skeletal jaw
    rect(d, hx - 2, hy + 5, hx + 7, hy + 9, C("#8f8ca3")); line(d, [(hx + 1, hy + 8), (hx + 7, hy + 8)], C("#1a1825"), 1)
    for tx in (hx + 1, hx + 4, hx + 7):
        line(d, [(tx, hy + 5), (tx, hy + 8)], C("#2a2838"), 1)
    # floating crown
    cy = hy - 14
    poly(d, [(hx - 13, cy + 2), (hx - 16, cy - 14), (hx - 7, cy - 6), (hx - 1, cy - 18), (hx + 5, cy - 6), (hx + 14, cy - 14), (hx + 12, cy + 2)], AC)
    poly(d, [(hx - 9, cy), (hx - 11, cy - 8), (hx - 6, cy - 3), (hx - 1, cy - 11), (hx + 4, cy - 3), (hx + 10, cy - 8), (hx + 9, cy)], C("#ffe7a8"))
    disc(d, hx - 1, cy - 3, 2.5, C("#9b3b52")); disc(d, hx - 7, cy - 2, 2, GL); disc(d, hx + 6, cy - 2, 2, GL)
    # high collar
    poly(d, [(cx - 18, top + 20), (cx - 30, top + 2), (cx - 12, top + 10)], C("#3e3a58"))
    poly(d, [(cx + 18, top + 20), (cx + 30, top + 2), (cx + 12, top + 10)], C("#3e3a58"))
    line(d, [(cx - 18, top + 19), (cx - 29, top + 4)], AC, 2); line(d, [(cx + 18, top + 19), (cx + 29, top + 4)], AC, 2)
    # arms + ghost greatsword
    if atk:
        # sword sweeps overhead
        ex, ey = 102, 34 + bob
        line(d, [(84, 60 + bob), (96, 50 + bob), (ex, ey)], AD, 13); line(d, [(84, 60 + bob), (96, 50 + bob), (ex, ey)], A, 8); disc(d, ex, ey, 6, AD); disc(d, ex, ey, 4, AC)
        # ghost blade diagonally down-left
        big_blade(d, ex - 2, ey - 2, 36, 16 + bob, 18, C("#bfe9ff"), C("#ffffff"), C("#5f9fd0"))
        # crossguard
        line(d, [(ex - 12, ey + 7), (ex + 9, ey - 14)], AC, 6)
        for k in range(4):
            t = k / 3.0
            gx = 92 - t * 40; gy = 28 + bob + t * 6
            dot_glow(d, gx, gy, 5, GL)
        d.arc([18, -8, 122, 96], 180, 320, fill=(141, 240, 255, 150), width=4)
        # off arm stretched
        line(d, [(42, 62 + bob), (24, 74 + bob), (30, 92 + bob)], AD, 12); line(d, [(42, 62 + bob), (24, 74 + bob), (30, 92 + bob)], A, 7)
        for k in (-4, 2, 8):
            line(d, [(30 + k, 92 + bob), (28 + k, 102 + bob)], C("#cfcbdc"), 3)
    else:
        ex, ey = 92, 86 + bob
        line(d, [(82, 62 + bob), (94, 74 + bob), (ex, ey)], AD, 13); line(d, [(82, 62 + bob), (94, 74 + bob), (ex, ey)], A, 8); disc(d, ex, ey, 6, AD); disc(d, ex, ey, 4, AC)
        big_blade(d, ex + 1, ey + 2, 104, 124, 18, C("#bfe9ff"), C("#ffffff"), C("#5f9fd0"))
        line(d, [(ex - 11, ey - 3), (ex + 12, ey + 8)], AC, 6)
        for k in range(3):
            dot_glow(d, ex - 4 - k * 2, ey + 16 + k * 10, 4, GL)
        # off arm holding ghost flame
        line(d, [(42, 62 + bob), (26, 72 + bob), (22, 86 + bob)], AD, 12); line(d, [(42, 62 + bob), (26, 72 + bob), (22, 86 + bob)], A, 7)
        for k in (-3, 1, 5):
            line(d, [(22 + k, 86 + bob), (20 + k, 97 + bob)], C("#cfcbdc"), 3)
        dot_glow(d, 22, 76 + bob, 8, GL)
    # spectral wisps
    for ex, ey in ((28, 34), (106, 58), (18, 62), (100, 104)):
        dot_glow(d, ex, ey, 4, GL)


def draw_boss_shattered(t, d, atk):
    """Shattered Soul: cracked crystalline mirror of the Ashenbound, blue/white/magenta, twin blades, floating shards."""
    A, AD, AH, GL, GL2, MA, CR = C("#9fb6d9"), C("#3d4d72"), C("#e8f4ff"), C("#7fe5ff"), C("#f08cff"), C("#b85cff"), C("#c9f4ff")
    bob = -3 if atk else 0
    # mirror shards hovering behind
    for bx, by, s, sz in ((22, 38, -1, 12), (98, 26, 1, 10), (108, 64, 1, 14), (16, 78, -1, 10), (36, 16, -1, 8), (84, 14, 1, 9)):
        bx += -s * (4 if atk else 0)
        poly(d, [(bx, by - sz), (bx + sz * 0.6, by - sz * 0.2), (bx + sz * 0.4, by + sz), (bx - sz * 0.5, by + sz * 0.6), (bx - sz * 0.7, by - sz * 0.2)], C("#5a7aa8"))
        poly(d, [(bx, by - sz), (bx + sz * 0.6, by - sz * 0.2), (bx + 1, by + 2), (bx - sz * 0.4, by - 1)], GL)
        line(d, [(bx, by - sz), (bx + 1, by + 2)], (255, 255, 255, 230), 1)
    # cracked mirrored cape
    poly(d, [(44, 48 + bob), (60, 46 + bob), (52, 108), (32, 120), (20, 112), (34, 86), (18, 92)], C("#4a3a78"))
    poly(d, [(44, 50 + bob), (52, 50 + bob), (42, 100), (28, 112), (36, 86), (24, 92)], C("#7a52c4"))
    poly(d, [(24, 92), (34, 86), (30, 104), (20, 112)], GL2)
    # legs
    for lx, s in ((52, -1), (74, 1)):
        line(d, [(lx, 88 + bob), (lx + s * 2, 104), (lx + (5 if atk and s == 1 else 0), 116)], AD, 13)
        line(d, [(lx, 89 + bob), (lx + s * 2, 104)], A, 8)
        poly(d, [(lx - 9, 110), (lx + 10, 110), (lx + 14 + (6 if atk and s == 1 else 0), 120), (lx - 9, 120)], AD)
        line(d, [(lx - 7, 114), (lx + 8, 114)], GL, 2)
        # crystal shin shard
        poly(d, [(lx - 3, 96), (lx + 2, 86), (lx + 5, 97)], CR)
    # torso
    pts = [(46, 48 + bob), (82, 48 + bob), (90, 62 + bob), (82, 86 + bob), (46, 86 + bob), (38, 62 + bob)]
    poly(d, pts, A)
    poly(d, [(46, 50 + bob), (60, 50 + bob), (56, 84 + bob), (47, 84 + bob), (40, 62 + bob)], AD)
    poly(d, [(60, 51 + bob), (80, 51 + bob), (85, 64 + bob), (61, 67 + bob)], AH)
    # chest crack with flame
    cx, cy = 64, 66 + bob
    poly(d, [(cx - 4, cy - 12), (cx + 5, cy - 8), (cx + 9, cy + 2), (cx + 2, cy + 12), (cx - 6, cy + 7), (cx - 9, cy - 2)], C("#2a3558"))
    poly(d, [(cx, cy - 10), (cx + 6, cy), (cx + 2, cy + 9), (cx - 4, cy + 4), (cx - 3, cy - 4)], GL)
    poly(d, [(cx, cy - 3), (cx + 2, cy + 2), (cx, cy + 6), (cx - 2, cy + 2)], (255, 255, 255, 235))
    dot_glow(d, cx, cy, 7, GL)
    # cracks radiating across armor
    for pts_c in ([(cx - 10, cy - 2), (cx - 20, cy - 8), (cx - 26, cy - 4)], [(cx + 10, cy + 2), (cx + 18, cy + 8), (cx + 26, cy + 4)],
                  [(cx - 2, cy + 11), (cx - 8, cy + 20), (cx - 2, cy + 26)], [(cx + 4, cy - 12), (cx + 10, cy - 22)]):
        line(d, pts_c, GL2, 2); line(d, pts_c, (255, 255, 255, 180), 1)
    # belt crystals
    line(d, [(cx - 13, 84 + bob), (cx + 13, 84 + bob)], GL, 2)
    for bx in (54, 64, 74):
        poly(d, [(bx - 3, 85 + bob), (bx, 79 + bob), (bx + 3, 85 + bob)], CR)
    # pauldrons jagged crystal
    for s in (-1, 1):
        px = cx + s * 28; py = 54 + bob
        poly(d, [(px - 13, py + 8), (px - 8, py - 8), (px - 2, py - 4), (px + s * 4, py - 18), (px + 9, py - 4), (px + 14, py - 7), (px + 13, py + 9), (px + 2, py + 13)], A if s == 1 else AD)
        poly(d, [(px - 4, py - 4), (px + s * 4, py - 18), (px + 7, py - 4), (px + 4, py + 2), (px - 1, py + 2)], CR)
        line(d, [(px + s * 4, py - 18), (px + 2, py + 1)], (255, 255, 255, 230), 1)
        disc(d, px + s * 2, py + 6, 2.5, GL2)
    # head: faceless cracked helm with broken halo and horn-like shards
    hx, hy = cx, 33 + bob
    poly(d, [(52, hy + 12), (54, hy - 8), (64, hy - 16), (74, hy - 8), (76, hy + 12), (70, hy + 15), (58, hy + 15)], A)
    poly(d, [(56, hy - 8), (64, hy - 13), (71, hy - 8), (66, hy - 2), (59, hy - 2)], AH)
    poly(d, [(56, hy + 1), (72, hy + 1), (70, hy + 9), (58, hy + 9)], C("#131a2c"))
    # eyes: one blue, one magenta
    disc(d, 61, hy + 5, 2.2, GL); disc(d, 68, hy + 5, 2.2, GL2); dot_glow(d, 61, hy + 5, 5, GL); dot_glow(d, 68, hy + 5, 5, GL2)
    # crack across face
    line(d, [(66, hy - 9), (64, hy - 2), (67, hy + 3), (65, hy + 10)], C("#1a233c"), 2); line(d, [(65, hy - 5), (69, hy - 1)], GL, 1)
    # shard horns
    for s in (-1, 1):
        bx = 64 + s * 8
        poly(d, [(bx - 4, hy - 8), (bx + s * 10, hy - 26), (bx + s * 2, hy - 16), (bx + 4, hy - 6)], CR)
        poly(d, [(bx + s * 10, hy - 26), (bx + s * 14, hy - 14), (bx + s * 2, hy - 16)], AD)
        line(d, [(bx, hy - 9), (bx + s * 9, hy - 23)], (255, 255, 255, 220), 1)
    # broken halo (two arcs)
    d.arc([hx - 24, hy - 36, hx + 24, hy - 8], 200, 320, fill=GL, width=3)
    d.arc([hx - 24, hy - 36, hx + 24, hy - 8], 20, 140, fill=GL2, width=3)
    for a in (200, 250, 20, 70):
        xx = hx + 24 * math.cos(math.radians(a)); yy = hy - 22 + 14 * math.sin(math.radians(a))
        dot_glow(d, xx, yy, 3, GL if a in (200, 250) else GL2)
    # arms + twin mirror blades
    if atk:
        # both blades extended, spinning lunge
        for s, colr, glowc in ((1, GL, CR), (-1, GL2, C("#ffd0ff"))):
            ex, ey = 64 + s * 46, 50 + bob
            line(d, [(64 + s * 22, 62 + bob), (64 + s * 34, 56 + bob), (ex, ey)], AD, 12); line(d, [(64 + s * 22, 62 + bob), (64 + s * 34, 56 + bob), (ex, ey)], A, 7)
            disc(d, ex, ey, 5.5, AD); disc(d, ex, ey, 3.5, colr)
            if s == 1:
                big_blade(d, ex + 2, ey - 1, 120, ey - 30, 12, CR, (255, 255, 255, 255), colr)
                big_blade(d, ex + 2, ey + 2, 118, ey + 34, 12, CR, (255, 255, 255, 255), colr)
            else:
                big_blade(d, ex - 2, ey - 1, 8, ey - 30, 12, CR, (255, 255, 255, 255), colr)
                big_blade(d, ex - 2, ey + 2, 10, ey + 34, 12, CR, (255, 255, 255, 255), colr)
        d.arc([10, 4, 118, 116], 0, 360, fill=(127, 229, 255, 80), width=4)
        d.arc([18, 12, 110, 108], 0, 360, fill=(240, 140, 255, 70), width=3)
    else:
        # one blade forward, one reversed
        ex, ey = 92, 62 + bob
        line(d, [(84, 62 + bob), (94, 60 + bob), (ex, ey)], AD, 12); line(d, [(84, 62 + bob), (94, 60 + bob), (ex, ey)], A, 7); disc(d, ex, ey, 5.5, AD); disc(d, ex, ey, 3.5, GL)
        big_blade(d, ex + 1, ey, 118, 28, 12, CR, (255, 255, 255, 255), GL)
        line(d, [(ex - 4, ey - 8), (ex + 5, ey + 8)], GL2, 4)
        ex2, ey2 = 36, 84 + bob
        line(d, [(44, 64 + bob), (36, 74 + bob), (ex2, ey2)], AD, 12); line(d, [(44, 64 + bob), (36, 74 + bob), (ex2, ey2)], A, 7); disc(d, ex2, ey2, 5.5, AD); disc(d, ex2, ey2, 3.5, GL2)
        big_blade(d, ex2 - 1, ey2, 8, 116, 12, CR, (255, 255, 255, 255), GL2)
        line(d, [(ex2 - 4, ey2 + 8), (ex2 + 5, ey2 - 8)], GL, 4)
    # floating dust / embers
    for ex, ey in ((30, 26), (112, 46), (14, 58), (116, 92), (74, 14)):
        dot_glow(d, ex, ey, 3, GL if ex < 64 else GL2)


BOSS_DRAWERS = [draw_boss_regent, draw_boss_titan, draw_boss_stag, draw_boss_saint, draw_boss_warden, draw_boss_devourer, draw_boss_fking, draw_boss_shattered]


def grade_image(im, stops, mix=0.18, gamma=1.0):
    """Palette-grade an RGBA sprite via luminance -> colour ramp, keeping alpha and some source colour."""
    import numpy as np
    arr = np.asarray(im.convert("RGBA"), dtype=np.float32)
    rgb = arr[:, :, :3] / 255.0
    a = arr[:, :, 3:4] / 255.0
    lum = np.clip(rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114, 0.0, 1.0) ** gamma
    pos = np.array([st[0] for st in stops], dtype=np.float32)
    cols = np.array([[int(st[1][j:j + 2], 16) / 255.0 for j in (1, 3, 5)] for st in stops], dtype=np.float32)
    grad = np.stack([np.interp(lum, pos, cols[:, i]) for i in range(3)], axis=2)
    out = np.clip((grad * (1.0 - mix) + rgb * mix) * 255.0, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(np.concatenate([out, (a * 255.0).astype(np.uint8)], axis=2), "RGBA")


GLOOM_STOPS = [(0.0, "#06110e"), (0.35, "#143a30"), (0.65, "#2c7256"), (0.86, "#8fe69a"), (1.0, "#f0ffe0")]
FROST_STOPS = [(0.0, "#07111f"), (0.35, "#1a3c5e"), (0.65, "#4d86b8"), (0.86, "#bfe8ff"), (1.0, "#ffffff")]


def make_bosses():
    # 10 boss columns: the original 8 plus two palette-forged guardians for the new regions
    atlas = Image.new("RGBA", (10 * 128, 2 * 128), (0, 0, 0, 0))
    for i, fn in enumerate(BOSS_DRAWERS):
        for atk in (0, 1):
            img = boss_canvas()
            d = ImageDraw.Draw(img)
            fn(img, d, atk)
            img = outline(img, (8, 7, 13, 255))
            if atk:
                # subtle glow only for attack frames, kept light
                img = glow(img, 64, 60, 46, (255, 160, 80), 10, 18)
            atlas.paste(img, (i * 128, atk * 128))
    # column 8: The Gloomroot Matriarch (emerald sister of the Hollow Stag)
    # column 9: The Rimewrought Colossus (frozen echo of the Buried Titan)
    for ei, (src_i, stops, gamma) in enumerate(((2, GLOOM_STOPS, 0.95), (1, FROST_STOPS, 1.0))):
        for atk in (0, 1):
            src = atlas.crop((src_i * 128, atk * 128, src_i * 128 + 128, atk * 128 + 128))
            graded = grade_image(src, stops, 0.15, gamma)
            atlas.paste(graded, ((8 + ei) * 128, atk * 128))
    save(atlas, "bosses.png")
    print("bosses done")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "tiles"): make_tiles()
    if which in ("all", "weapons"): make_weapons()
    if which in ("all", "player"): make_player()
    if which in ("all", "enemies"): make_enemies()
    if which in ("all", "bosses"): make_bosses()
    print("done")
