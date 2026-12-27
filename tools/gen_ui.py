#!/usr/bin/env python3
"""Generates the hand-crafted dark-fantasy UI kit (pixel-art iron/gold frames,
buttons, crest, ornamental divider, screen frame, vignette fades and keycap).
Run: python3 tools/gen_ui.py
"""
import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sprites")


def save(img, name):
    img.save(os.path.join(OUT, name), compress_level=6)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def poly_chamfer(x0, y0, x1, y1, c):
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def diamond(d, cx, cy, r, fill, outline=None):
    pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    if outline is not None:
        d.polygon([(cx, cy - r - 1), (cx + r + 1, cy), (cx, cy + r + 1), (cx - r - 1, cy)], fill=outline)
    d.polygon(pts, fill=fill)


def fill_vgrad(img, poly, c_top, c_bot, alpha_top=250, alpha_bot=250, rng=None, dither=0.0):
    """Fill polygon with a vertical gradient (and optional sparse pixel dither)."""
    px = img.load()
    w, h = img.size
    ys = [p[1] for p in poly]
    y0, y1 = min(ys), max(ys)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    mp = mask.load()
    for y in range(max(0, y0), min(h, y1 + 1)):
        t = (y - y0) / max(1.0, float(y1 - y0))
        c = lerp(c_top, c_bot, t)
        a = int(alpha_top + (alpha_bot - alpha_top) * t)
        for x in range(w):
            if mp[x, y]:
                j = 0
                if rng is not None and dither > 0.0:
                    j = int(rng.uniform(-dither, dither))
                px[x, y] = (max(0, min(255, c[0] + j)), max(0, min(255, c[1] + j)), max(0, min(255, c[2] + j)), max(0, min(255, a)))


def make_panel():
    W = H = 96
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # drop shadow
    for off, a in ((4, 40), (3, 70), (2, 100)):
        d.polygon(poly_chamfer(7 - off + 2, 6 + off, 92, 92 + off, 10), fill=(0, 0, 0, a))
    body = poly_chamfer(7, 5, 89, 90, 10)
    fill_vgrad(img, body, (32, 25, 26), (18, 14, 18), 250, 248, random.Random(11), 3.0)
    d = ImageDraw.Draw(img)
    # dark leather inner panel with warm grain
    inner = poly_chamfer(15, 13, 81, 82, 6)
    fill_vgrad(img, inner, (27, 21, 23), (15, 12, 16), 250, 250, random.Random(4), 2.0)
    d = ImageDraw.Draw(img)
    # ink outline and bevel frame (bright ivory-gold so modulate_color tints it)
    d.line(poly_chamfer(7, 5, 89, 90, 10) + [poly_chamfer(7, 5, 89, 90, 10)[0]], fill=(8, 6, 8, 255), width=2)
    hi = (226, 202, 156, 255)
    mid = (160, 132, 92, 255)
    lo = (84, 66, 46, 255)
    outer = poly_chamfer(9, 7, 87, 88, 9)
    d.line(outer[:3], fill=hi, width=2)               # top + top-right chamfer
    d.line([outer[6], outer[7], outer[0]], fill=hi, width=2)
    d.line(outer[3:6] + [outer[6]], fill=lo, width=2)  # bottom/right dark
    d.line([outer[2], outer[3]], fill=lo, width=2)
    # inner hairline
    hair = poly_chamfer(13, 11, 83, 84, 6)
    d.line(hair + [hair[0]], fill=(196, 160, 106, 230), width=1)
    d.line(poly_chamfer(15, 13, 81, 82, 5) + [poly_chamfer(15, 13, 81, 82, 5)[0]], fill=(7, 5, 7, 220), width=1)
    # top inner shadow
    d.line([(17, 14), (79, 14)], fill=(45, 35, 30, 180), width=1)
    # corner filigree brackets (stay inside the 30px 9-slice corners)
    for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        def X(x): return x if sx == 0 else W - 1 - x
        def Y(y): return y if sy == 0 else H - 1 - y
        ex, ey = X(12), Y(12)
        pts = [(X(12), Y(26)), (X(12), Y(16)), (X(14), Y(12)), (X(18), Y(12)), (X(26), Y(12))]
        d.line(pts, fill=hi, width=2)
        # outward curl
        d.line([(X(10), Y(28)), (X(10), Y(21)), (X(13), Y(18)), (X(18), Y(18))], fill=mid, width=1)
        # facet gem in corner
        diamond(d, X(19), Y(19), 4, (250, 232, 186, 255), outline=(20, 14, 12, 255))
        diamond(d, X(19), Y(19), 2, (255, 170, 90, 255))
        # rivet on the frame edge
        d.rectangle([X(52) - 1, Y(8) - 1, X(52) + 1, Y(8) + 1], fill=hi)
        d.point((X(52), Y(8)), fill=lo)
    # tiny corner dark pins
    for cx, cy in ((9, 9), (W - 10, 9), (9, H - 10), (W - 10, H - 10)):
        d.point((cx, cy), fill=(10, 8, 10, 255))
    save(img, "ui_panel.png")


def make_row():
    W, H = 48, 40
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    body = poly_chamfer(1, 1, W - 2, H - 2, 4)
    fill_vgrad(img, body, (38, 30, 30), (24, 19, 22), 242, 238, random.Random(23), 2.0)
    d = ImageDraw.Draw(img)
    d.line(poly_chamfer(1, 1, W - 2, H - 2, 4) + [poly_chamfer(1, 1, W - 2, H - 2, 4)[0]], fill=(8, 6, 8, 220), width=1)
    hi = (210, 178, 122, 210)
    d.line([(5, 1), (W - 6, 1)], fill=hi, width=1)
    d.line([(1, 5), (1, H - 6)], fill=hi, width=1)
    d.line([(5, H - 2), (W - 6, H - 2)], fill=(80, 62, 44, 220), width=1)
    d.line([(W - 2, 5), (W - 2, H - 6)], fill=(80, 62, 44, 220), width=1)
    d.line([(4, 4), (W - 5, 4)], fill=(52, 40, 34, 160), width=1)
    for cx, cy in ((5, 5), (W - 6, 5), (5, H - 6), (W - 6, H - 6)):
        d.rectangle([cx - 1, cy - 1, cx + 1, cy + 1], fill=(196, 160, 106, 230))
        d.point((cx, cy), fill=(255, 222, 160, 255))
    save(img, "ui_panel_row.png")


def make_hud_panel():
    W = H = 48
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    body = poly_chamfer(2, 2, 45, 45, 5)
    fill_vgrad(img, body, (30, 24, 26), (14, 11, 15), 236, 226, random.Random(7), 2.0)
    d = ImageDraw.Draw(img)
    d.line(poly_chamfer(2, 2, 45, 45, 5) + [poly_chamfer(2, 2, 45, 45, 5)[0]], fill=(7, 5, 7, 240), width=2)
    inner = poly_chamfer(4, 4, 43, 43, 4)
    d.line(inner + [inner[0]], fill=(178, 146, 98, 190), width=1)
    d.line([(6, 5), (41, 5)], fill=(236, 208, 158, 220), width=1)
    d.line([(5, 6), (5, 40)], fill=(236, 208, 158, 170), width=1)
    # corner studs
    for cx, cy in ((5, 5), (42, 5), (5, 42), (42, 42)):
        diamond(d, cx, cy, 2, (255, 226, 164, 255), outline=(26, 18, 14, 255))
    save(img, "ui_hud_panel.png")


def make_button(name, variant):
    W, H = 96, 36
    pal = {
        "iron": dict(top=(58, 44, 44), bot=(28, 22, 25), hi=(192, 162, 112), lo=(92, 68, 48), trim=(200, 164, 106), rivet=(242, 216, 162), ink=(8, 6, 8)),
        "gilded": dict(top=(98, 62, 30), bot=(45, 27, 16), hi=(255, 222, 156), lo=(132, 86, 40), trim=(255, 208, 122), rivet=(255, 240, 190), ink=(10, 7, 6)),
        "crimson": dict(top=(82, 30, 30), bot=(36, 15, 16), hi=(232, 152, 128), lo=(118, 46, 38), trim=(224, 122, 98), rivet=(255, 196, 168), ink=(9, 5, 6)),
        "disabled": dict(top=(40, 36, 38), bot=(24, 22, 25), hi=(112, 104, 100), lo=(64, 58, 58), trim=(96, 88, 84), rivet=(126, 118, 112), ink=(8, 7, 9)),
    }[variant]
    for state in ("normal", "hover", "pressed", "disabled"):
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        top, bot, hi, lo, trim, rivet = pal["top"], pal["bot"], pal["hi"], pal["lo"], pal["trim"], pal["rivet"]
        if variant == "disabled" or state == "disabled":
            # force disabled palette
            top, bot, hi, lo, trim, rivet = pal["top"], pal["bot"], pal["hi"], pal["lo"], pal["trim"], pal["rivet"]
            if variant != "disabled":
                top, bot, hi, lo, trim, rivet = (40, 36, 38), (24, 22, 25), (112, 104, 100), (64, 58, 58), (96, 88, 84), (126, 118, 112)
        if variant == "disabled":
            pal = {"top": (40, 36, 38), "bot": (24, 22, 25), "hi": (112, 104, 100), "lo": (64, 58, 58), "trim": (96, 88, 84), "rivet": (126, 118, 112), "ink": (8, 7, 9)}
            top, bot, hi, lo, trim, rivet = pal["top"], pal["bot"], pal["hi"], pal["lo"], pal["trim"], pal["rivet"]
        if state == "hover":
            top = lerp(top, (255, 214, 150), 0.18)
            bot = lerp(bot, (110, 70, 40), 0.16)
            hi = (255, 240, 204)
            trim = (255, 226, 160)
        if state == "pressed":
            top = lerp(top, (0, 0, 0), 0.35)
            bot = lerp(bot, (0, 0, 0), 0.2)
            hi = lo
            lo = pal["hi"]
        # shadow
        if state != "pressed":
            d.rectangle([5, H - 4, W - 6, H - 1], fill=(0, 0, 0, 110))
            d.rectangle([8, H - 3, W - 9, H - 2], fill=(0, 0, 0, 150))
        # hover rim glow (stays within outer 2px, no clipping)
        if state == "hover":
            d.line(poly_chamfer(1, 1, W - 2, H - 2, 6) + [poly_chamfer(1, 1, W - 2, H - 2, 6)[0]], fill=(255, 196, 108, 92), width=1)
        oy = 2 if state == "pressed" else 0
        body = poly_chamfer(4, 2 + oy, W - 5, H - 4 + oy, 6)
        fill_vgrad(img, body, top, bot, 252, 252, random.Random(31 + len(variant)), 2.0)
        d = ImageDraw.Draw(img)
        d.line(poly_chamfer(4, 2 + oy, W - 5, H - 4 + oy, 6) + [poly_chamfer(4, 2 + oy, W - 5, H - 4 + oy, 6)[0]], fill=pal["ink"] + (250,), width=2)
        # bevel
        d.line([(10, 3 + oy), (W - 11, 3 + oy)], fill=hi + (240,), width=1)
        d.line([(5, 8 + oy), (5, H - 10 + oy)], fill=hi + (160,), width=1)
        d.line([(10, H - 5 + oy), (W - 11, H - 5 + oy)], fill=lo + (240,), width=1)
        d.line([(W - 6, 8 + oy), (W - 6, H - 10 + oy)], fill=lo + (180,), width=1)
        # inner trim line
        d.line([(12, 8 + oy), (W - 13, 8 + oy)], fill=trim + (70,), width=1)
        d.line([(12, H - 9 + oy), (W - 13, H - 9 + oy)], fill=trim + (46,), width=1)
        # rivets / ember studs
        if variant != "disabled" and state != "disabled":
            for cx in (11, W - 12):
                cy = H // 2 - 1 + oy
                diamond(d, cx, cy, 3, rivet + (255,), outline=pal["ink"] + (255,))
                if variant in ("gilded", "crimson") and state != "pressed":
                    diamond(d, cx, cy, 1, (255, 150, 70, 255))
                else:
                    diamond(d, cx, cy, 1, (255, 255, 255, 150))
        else:
            for cx in (11, W - 12):
                d.rectangle([cx - 1, H // 2 - 2 + oy, cx + 1, H // 2 + oy], fill=rivet + (170,))
        save(img, "ui_btn_%s_%s.png" % (variant, state))


def make_divider():
    W, H = 320, 18
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cy = H // 2
    gold = (232, 198, 132)
    dark = (18, 13, 11, 255)
    bronze = (156, 118, 68)
    # outer fading lines
    for x in range(8, W - 8):
        t = abs(x - W / 2) / (W / 2 - 8)
        across = t ** 1.6
        if across < 0.5:
            col = lerp(gold[:3], (60, 46, 34), across * 2.0)
            a = int(255 * (1.0 - across * 1.7))
        else:
            col = (60, 46, 34)
            a = max(0, int(255 * (1.0 - (across - 0.5) * 2.0) * 0.8))
        if a > 8:
            if (x + cy) % 3 != 0 or t < 0.75:
                d.point((x, cy), fill=col + (a,))
                if 40 < x < W - 40:
                    d.point((x, cy - 1), fill=col + (max(0, a - 90),))
    # central diamond cluster
    diamond(d, W // 2, cy, 7, (12, 9, 9, 255))
    diamond(d, W // 2, cy, 6, gold)
    diamond(d, W // 2, cy, 3, (255, 150, 66, 255))
    d.point((W // 2 - 1, cy - 1), fill=(255, 240, 190, 255))
    for sx in (-1, 1):
        diamond(d, W // 2 + sx * 16, cy, 3, dark)
        diamond(d, W // 2 + sx * 16, cy, 2, bronze)
        d.line([(W // 2 + sx * 22, cy), (W // 2 + sx * 44, cy)], fill=dark, width=3)
        d.line([(W // 2 + sx * 22, cy), (W // 2 + sx * 44, cy)], fill=gold[:3] + (230,), width=1)
        # small curl
        d.arc([W // 2 + sx * 46 - 5, cy - 5, W // 2 + sx * 46 + 5, cy + 5] if sx > 0 else [W // 2 + sx * 46 - 5, cy - 5, W // 2 + sx * 46 + 5, cy + 5], 0, 360, fill=bronze + (220,), width=1)
    save(img, "ui_divider.png")


def flame_poly(cx, cy, w, h, sway=0.0):
    pts = []
    n = 18
    for i in range(n + 1):
        t = i / n
        # right side from base to tip
        x = cx + math.sin(t * math.pi) * w * (0.55 + 0.25 * math.sin(t * 3.0)) + sway * t * t
        y = cy + h * 0.5 - h * t
        if t > 0.85:
            x = cx + sway * 0.9
        pts.append((x, y))
    for i in range(n, -1, -1):
        t = i / n
        x = cx - math.sin(t * math.pi) * w * (0.55 + 0.25 * math.sin(t * 3.0)) + sway * t * t
        y = cy + h * 0.5 - h * t
        if t > 0.85:
            x = cx + sway * 0.9
        pts.append((x, y))
    return pts


def make_crest():
    S = 256
    big = Image.new("RGBA", (S * 2, S * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    cx = cy = 128

    def P(pts):
        return [(x * 2, y * 2) for (x, y) in pts]

    gold = (198, 154, 88)
    gold_hi = (255, 224, 156)
    gold_lo = (112, 78, 40)
    ink = (10, 8, 10, 255)
    iron = (42, 36, 42, 255)
    iron_hi = (88, 78, 86, 255)
    ember = (255, 138, 58)
    spec = (126, 196, 245)
    spec_hi = (206, 238, 255)

    # radiance rays behind
    rng = random.Random(3)
    for i in range(28):
        a = i * math.tau / 28.0
        r0, r1 = 98, 118 if i % 2 == 0 else 108
        c = gold_hi if i % 4 == 0 else (gold if i % 2 == 0 else (98, 70, 42))
        d.line(P([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)]), fill=c + (210,), width=3)
    # outer ring with rune notches
    d.ellipse([(cx - 100) * 2, (cy - 100) * 2, (cx + 100) * 2, (cy + 100) * 2], outline=ink, width=8)
    d.ellipse([(cx - 98) * 2, (cy - 98) * 2, (cx + 98) * 2, (cy + 98) * 2], outline=gold, width=5)
    d.ellipse([(cx - 93) * 2, (cy - 93) * 2, (cx + 93) * 2, (cy + 93) * 2], outline=gold_lo, width=2)
    for i in range(32):
        a = i * math.tau / 32.0
        if i % 4 == 0:
            continue
        r0 = 88 if i % 2 == 0 else 91
        d.line(P([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * 96, cy + math.sin(a) * 96)]), fill=gold_hi + (230,), width=3)
    for i in range(4):
        a = i * math.tau / 4.0 + math.pi / 4.0
        p = (cx + math.cos(a) * 99, cy + math.sin(a) * 99)
        diamond(d, int(p[0] * 2), int(p[1] * 2), 14, gold_hi + (255,), outline=ink)
        diamond(d, int(p[0] * 2), int(p[1] * 2), 5, ember)

    # wings sweeping up behind shield
    for sx in (-1, 1):
        for k, (off, ln, col) in enumerate(((0, 72, gold), (10, 62, gold_hi), (20, 50, (148, 108, 58)))):
            base = (cx + sx * (50 + off), cy + 52 - off * 0.7)
            tip = (cx + sx * (106 + off * 0.6), cy - 6 - ln * 0.45 + off * 1.1)
            mid = (cx + sx * (86 + off), cy + 22 - off * 0.5 - k * 6)
            poly = P([base, mid, tip, (cx + sx * (78 + off), cy + 42 - off * 0.7), (cx + sx * (62 + off * 0.5), cy + 62 - off * 0.4)])
            d.polygon(poly, fill=ink)
            inner = P([base, mid, tip, (cx + sx * (78 + off), cy + 40 - off * 0.7), (cx + sx * (62 + off * 0.5), cy + 58 - off * 0.4)])
            d.polygon(inner, fill=col)
        # wing shoulder
        d.ellipse([(cx + sx * 58 - 13) * 2, (cy + 54 - 13) * 2, (cx + sx * 58 + 13) * 2, (cy + 54 + 13) * 2], fill=ink)
        d.ellipse([(cx + sx * 58 - 10) * 2, (cy + 54 - 10) * 2, (cx + sx * 58 + 10) * 2, (cy + 54 + 10) * 2], fill=gold)

    # greatsword point-down behind shield
    # grip + pommel
    d.rectangle([124 * 2, 26 * 2, 132 * 2, 56 * 2], fill=ink)
    d.rectangle([125.5 * 2, 27 * 2, 130.5 * 2, 55 * 2], fill=(62, 42, 34, 255))
    for y in range(30, 54, 6):
        d.line(P([(125, y), (131, y + 3)]), fill=(104, 74, 48, 255), width=3)
    diamond(d, 128 * 2, 20 * 2, 8 * 2, gold_hi + (255,), outline=ink)
    diamond(d, 128 * 2, 20 * 2, 4 * 2, ember)
    # crossguard with upswept tips
    guard = P([(96, 56), (104, 48), (120, 52), (136, 52), (152, 48), (160, 56), (148, 64), (136, 60), (120, 60), (108, 64)])
    d.polygon(guard, fill=ink)
    guard2 = P([(99, 55), (106, 51), (121, 55), (135, 55), (150, 51), (157, 55), (147, 60), (135, 57), (121, 57), (109, 60)])
    d.polygon(guard2, fill=gold)
    d.line(P([(106, 53), (122, 56)]), fill=gold_hi + (255,), width=3)
    diamond(d, 128 * 2, 56 * 2, 5 * 2, spec_hi + (255,), outline=ink)
    # blade
    blade = P([(121, 62), (135, 62), (135, 188), (128, 214), (121, 188)])
    d.polygon(blade, fill=ink)
    blade2 = P([(123, 64), (133, 64), (133, 187), (128, 207), (123, 187)])
    d.polygon(blade2, fill=(120, 148, 172, 255))
    d.polygon(P([(123, 64), (127, 64), (127, 200), (123, 187)]), fill=(176, 204, 224, 255))
    d.line(P([(128, 68), (128, 195)]), fill=(64, 84, 102, 255), width=3)
    d.line(P([(130, 68), (130, 185)]), fill=(214, 236, 250, 255), width=2)

    # heater shield over blade
    shield = P([(84, 94), (102, 86), (128, 96), (154, 86), (172, 94), (172, 144), (128, 202), (84, 144)])
    d.polygon([(x + 3, y + 4) for x, y in shield], fill=(0, 0, 0, 110))
    d.polygon(shield, fill=ink)
    s_in = P([(88, 97), (103, 91), (128, 100), (153, 91), (168, 97), (168, 141), (128, 194), (88, 141)])
    d.polygon(s_in, fill=gold_lo)
    s_in2 = P([(92, 100), (104, 95), (128, 103), (152, 95), (164, 100), (164, 138), (128, 187), (92, 138)])
    d.polygon(s_in2, fill=gold)
    field = P([(96, 103), (106, 99), (128, 107), (150, 99), (160, 103), (160, 135), (128, 179), (96, 135)])
    d.polygon(field, fill=ink)
    field2 = P([(99, 106), (108, 102), (128, 110), (148, 102), (157, 106), (157, 133), (128, 172), (99, 133)])
    d.polygon(field2, fill=(24, 22, 30, 255))
    # etched rays inside shield
    for ang in range(-60, 61, 20):
        a = math.radians(ang)
        d.line(P([(128 + math.sin(a) * 22, 140 + math.cos(a) * 24), (128 + math.sin(a) * 44, 140 + math.cos(a) * 48)]), fill=(72, 54, 38, 255), width=3)

    # ember flame inside shield
    d.polygon(P(flame_poly(128, 140, 26, 62, -3)), fill=ink)
    d.polygon(P(flame_poly(128, 141, 22, 56, -3)), fill=(40, 110, 170, 255))
    d.polygon(P(flame_poly(126, 143, 17, 46, -2)), fill=spec)
    d.polygon(P(flame_poly(124, 146, 11, 32, -1)), fill=spec_hi)
    d.polygon(P(flame_poly(128, 150, 8, 22, 0)), fill=ember)
    d.polygon(P(flame_poly(128, 153, 4.5, 12, 0)), fill=(255, 234, 170, 255))
    # inner flame sparks
    for sx, sy, r in ((106, 116, 2), (152, 112, 2.5), (146, 100, 1.5), (112, 100, 1.5)):
        diamond(d, sx * 2, sy * 2, int(r * 2), (255, 196, 110, 255))
    # shallow highlight on shield rim
    d.line(P([(96, 101), (106, 96), (127, 104)]), fill=gold_hi + (235,), width=3)
    d.line(P([(92, 103), (92, 136), (127, 183)]), fill=gold_hi + (150,), width=2)
    # bottom point gem
    diamond(d, 128 * 2, 170 * 2, 8, ink)
    diamond(d, 128 * 2, 170 * 2, 5, spec_hi + (255,))
    # banner at base
    ribbon = P([(82, 206), (116, 214), (128, 208), (140, 214), (174, 206), (168, 224), (140, 230), (128, 225), (116, 230), (88, 224)])
    d.polygon(ribbon, fill=ink)
    ribbon2 = P([(86, 209), (116, 216), (128, 211), (140, 216), (170, 209), (165, 221), (140, 226), (128, 222), (116, 226), (91, 221)])
    d.polygon(ribbon2, fill=(142, 42, 36, 255))
    d.line(P([(92, 211), (115, 217), (128, 213), (141, 217), (164, 211)]), fill=(212, 112, 82, 255), width=2)
    diamond(d, 128 * 2, 219 * 2, 7, gold_hi + (255,), outline=ink)

    small = big.resize((S, S), Image.NEAREST)
    save(small, "ui_crest.png")


def make_screenframe():
    W, H = 1280, 720
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    edge = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy))
    # soft dark vignette toward edges
    vig = np.clip(1.0 - edge / 110.0, 0.0, 1.0) ** 2.2
    arr[:, :, 3] = np.clip(vig * 150.0, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGBA")
    d = ImageDraw.Draw(img)
    gold = (206, 166, 104)
    gold_hi = (255, 226, 168)
    gold_lo = (104, 74, 42)
    ink = (8, 6, 8)
    # double border
    d.rectangle([9, 9, W - 10, H - 10], outline=ink, width=3)
    d.rectangle([11, 11, W - 12, H - 12], outline=gold_lo, width=1)
    d.rectangle([15, 15, W - 16, H - 16], outline=(180, 142, 88, 130), width=1)
    # corner filigree
    for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        ox = 10 if sx == 0 else W - 11
        oy = 10 if sy == 0 else H - 11
        dx = 1 if sx == 0 else -1
        dy = 1 if sy == 0 else -1
        def pt(x, y):
            return (ox + dx * x, oy + dy * y)
        d.line([pt(0, 46), pt(0, 18), pt(6, 8), pt(18, 2), pt(46, 0)], fill=ink, width=5)
        d.line([pt(0, 46), pt(0, 18), pt(6, 8), pt(18, 2), pt(46, 0)], fill=gold, width=2)
        d.line([pt(8, 40), pt(8, 21), pt(12, 13), pt(21, 8), pt(40, 8)], fill=(160, 122, 72, 200), width=1)
        diamond(d, ox + dx * 20, oy + dy * 20, 6, ink)
        diamond(d, ox + dx * 20, oy + dy * 20, 4, gold_hi)
        diamond(d, ox + dx * 20, oy + dy * 20, 2, (255, 138, 64, 255))
        d.ellipse([pt(34, 6)[0] - 3, pt(34, 6)[1] - 3, pt(34, 6)[0] + 3, pt(34, 6)[1] + 3], outline=gold, width=1)
        d.ellipse([pt(6, 34)[0] - 3, pt(6, 34)[1] - 3, pt(6, 34)[0] + 3, pt(6, 34)[1] + 3], outline=gold, width=1)
    # centre top & bottom diamond clasps
    for cx, cy in ((W // 2, 12), (W // 2, H - 13)):
        d.rectangle([cx - 46, cy - 3, cx + 46, cy + 3], fill=(10, 8, 9, 230))
        d.line([(cx - 46, cy), (cx - 12, cy)], fill=gold, width=1)
        d.line([(cx + 12, cy), (cx + 46, cy)], fill=gold, width=1)
        diamond(d, cx, cy, 8, ink)
        diamond(d, cx, cy, 6, gold)
        diamond(d, cx, cy, 3, gold_hi)
        d.point((cx, cy), fill=(255, 138, 64, 255))
    save(img, "ui_screenframe.png")


def make_fades():
    # left fade for the title screen
    W, H = 512, 64
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    rng = np.random.default_rng(5)
    noise = rng.normal(0.0, 0.018, size=(H, W)).astype(np.float32)
    x = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    curve = np.clip(1.0 - x, 0.0, 1.0) ** 1.55
    a = np.clip(curve * 0.94 + noise * (x < 0.98), 0.0, 0.96)
    arr[:, :, 0] = 8
    arr[:, :, 1] = 6
    arr[:, :, 2] = 10
    arr[:, :, 3] = (a * 255).astype(np.uint8)
    save(Image.fromarray(arr, "RGBA"), "ui_fade_left.png")

    # bottom fade for menus / title footer
    W2, H2 = 64, 256
    arr = np.zeros((H2, W2, 4), dtype=np.uint8)
    noise = rng.normal(0.0, 0.018, size=(H2, W2)).astype(np.float32)
    y = np.linspace(0.0, 1.0, H2, dtype=np.float32)[:, None]
    curve = np.clip((y - 0.35) / 0.65, 0.0, 1.0) ** 1.6
    a = np.clip(curve * 0.88 + noise * (y > 0.38), 0.0, 0.92)
    arr[:, :, 0] = 8
    arr[:, :, 1] = 6
    arr[:, :, 2] = 10
    arr[:, :, 3] = (a * 255).astype(np.uint8)
    save(Image.fromarray(arr, "RGBA"), "ui_fade_bottom.png")


def make_keycap():
    W = H = 36
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([4, 5, 34, 34], fill=(0, 0, 0, 110))
    d.rectangle([3, 3, 32, 31], fill=(8, 6, 8, 255))
    fill_vgrad(img, [(5, 5), (30, 5), (30, 29), (5, 29)], (76, 58, 42), (36, 26, 22), 255, 255, random.Random(2), 2.0)
    d = ImageDraw.Draw(img)
    d.rectangle([5, 5, 30, 29], outline=(198, 158, 96, 255), width=1)
    d.line([(7, 6), (28, 6)], fill=(255, 224, 160, 220), width=1)
    d.line([(7, 28), (28, 28)], fill=(74, 54, 34, 220), width=1)
    for cx, cy in ((7, 7), (28, 7), (7, 27), (28, 27)):
        d.point((cx, cy), fill=(255, 200, 110, 255))
    save(img, "ui_keycap.png")


def build():
    make_panel()
    make_row()
    make_hud_panel()
    for v in ("iron", "gilded", "crimson", "disabled"):
        make_button(v, v)
    make_divider()
    make_crest()
    make_screenframe()
    make_fades()
    make_keycap()
    print("ui kit generated")


if __name__ == "__main__":
    build()
