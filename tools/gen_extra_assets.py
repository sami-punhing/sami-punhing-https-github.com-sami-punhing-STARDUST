#!/usr/bin/env python3
"""Generates the extra parallax backdrops and tilesets for the expanded campaign:
  bg_r7_*.png   — The Gloomroot Warrens (fungal cavern, graded from the Hollow Mines backdrop)
  bg_r8_*.png   — The Frostveil Depths (frozen cathedral, graded from the Sunken Cathedral backdrop)
  bg_r9_*.png   — The Sundered Heaven (golden host battlefield, graded from bg_r4)
  bg_r10_*.png  — The Devil's Maw (crimson pit, graded from bg_r5)
  bg_r11_*.png  — The Throne of Ruin (ashen heaven, graded from bg_r1)
  tiles_r8.png  — gold marble tileset for The Sundered Heaven
  tiles_r9.png  — crimson hellstone tileset for The Devil's Maw
  tiles_r10.png — pale ruin tileset for The Throne of Ruin
Run: python3 tools/gen_extra_assets.py
"""
import os
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sprites")

GLOOM_STOPS = [(0.0, "#07100d"), (0.35, "#12352b"), (0.65, "#2b6a4f"), (0.88, "#8fd06a"), (1.0, "#e6ffb0")]
FROST_STOPS = [(0.0, "#06101e"), (0.35, "#173a5a"), (0.65, "#3f7fae"), (0.88, "#a8dcff"), (1.0, "#f0fbff")]
HEAVEN_BG_STOPS = [(0.0, "#080a16"), (0.35, "#26365e"), (0.65, "#8a7d5a"), (0.88, "#e6cf8a"), (1.0, "#fff6d8")]
HELL_BG_STOPS = [(0.0, "#10040a"), (0.35, "#3a0d1c"), (0.65, "#7a1f2e"), (0.88, "#e0523a"), (1.0, "#ffd08a")]
RUIN_BG_STOPS = [(0.0, "#0c0a10"), (0.35, "#3a3440"), (0.65, "#8d816a"), (0.88, "#e2d3a6"), (1.0, "#fff3cf")]
HEAVEN_TILE_STOPS = [(0.0, "#1a1710"), (0.35, "#4a4030"), (0.65, "#93815a"), (0.88, "#e8d49a"), (1.0, "#fff6d8")]
HELL_TILE_STOPS = [(0.0, "#12070c"), (0.35, "#33101c"), (0.65, "#6a2430"), (0.88, "#c05245"), (1.0, "#ffb47a")]
RUIN_TILE_STOPS = [(0.0, "#111018"), (0.35, "#393644"), (0.65, "#817a70"), (0.88, "#d4c6a4"), (1.0, "#fff2cf")]


def grade(im, stops, mix=0.2, gamma=1.0):
    im = im.convert("RGBA")
    arr = np.asarray(im, dtype=np.float32)
    rgb = arr[:, :, :3] / 255.0
    a = arr[:, :, 3:4] / 255.0
    lum = np.clip(rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114, 0.0, 1.0) ** gamma
    pos = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([[int(s[1][i:i + 2], 16) / 255.0 for i in (1, 3, 5)] for s in stops], dtype=np.float32)
    grad = np.stack([np.interp(lum, pos, cols[:, i]) for i in range(3)], axis=2)
    out = np.clip((grad * (1.0 - mix) + rgb * mix) * 255.0, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(np.concatenate([out, (a * 255.0).astype(np.uint8)], axis=2), "RGBA")


def build():
    jobs = [
        ("bg_r2_far.png", "bg_r7_far.png", GLOOM_STOPS, 0.22, 1.0),
        ("bg_r2_near.png", "bg_r7_near.png", GLOOM_STOPS, 0.22, 1.0),
        ("bg_r4_far.png", "bg_r8_far.png", FROST_STOPS, 0.20, 1.0),
        ("bg_r4_near.png", "bg_r8_near.png", FROST_STOPS, 0.20, 1.0),
        ("bg_r4_far.png", "bg_r9_far.png", HEAVEN_BG_STOPS, 0.18, 1.0),
        ("bg_r4_near.png", "bg_r9_near.png", HEAVEN_BG_STOPS, 0.18, 1.0),
        ("bg_r5_far.png", "bg_r10_far.png", HELL_BG_STOPS, 0.16, 1.0),
        ("bg_r5_near.png", "bg_r10_near.png", HELL_BG_STOPS, 0.16, 1.0),
        ("bg_r1_far.png", "bg_r11_far.png", RUIN_BG_STOPS, 0.18, 1.0),
        ("bg_r1_near.png", "bg_r11_near.png", RUIN_BG_STOPS, 0.18, 1.0),
        ("tiles_r4.png", "tiles_r8.png", HEAVEN_TILE_STOPS, 0.15, 1.0),
        ("tiles_r5.png", "tiles_r9.png", HELL_TILE_STOPS, 0.15, 1.0),
        ("tiles_r1.png", "tiles_r10.png", RUIN_TILE_STOPS, 0.15, 1.0),
    ]
    for src, dst, stops, mix, gamma in jobs:
        im = Image.open(os.path.join(OUT, src))
        graded = grade(im, stops, mix, gamma)
        graded.save(os.path.join(OUT, dst), compress_level=6)
        print("wrote", dst, graded.size)


if __name__ == "__main__":
    build()
