#!/usr/bin/env python3
"""Generates the two extra parallax backdrops for the expanded campaign:
  bg_r7_*.png — The Gloomroot Warrens (fungal cavern, graded from the Hollow Mines backdrop)
  bg_r8_*.png — The Frostveil Depths (frozen cathedral, graded from the Sunken Cathedral backdrop)
Run: python3 tools/gen_extra_assets.py
"""
import os
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sprites")

GLOOM_STOPS = [(0.0, "#07100d"), (0.35, "#12352b"), (0.65, "#2b6a4f"), (0.88, "#8fd06a"), (1.0, "#e6ffb0")]
FROST_STOPS = [(0.0, "#06101e"), (0.35, "#173a5a"), (0.65, "#3f7fae"), (0.88, "#a8dcff"), (1.0, "#f0fbff")]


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
    ]
    for src, dst, stops, mix, gamma in jobs:
        im = Image.open(os.path.join(OUT, src))
        graded = grade(im, stops, mix, gamma)
        graded.save(os.path.join(OUT, dst), compress_level=6)
        print("wrote", dst, graded.size)


if __name__ == "__main__":
    build()
