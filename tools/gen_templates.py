#!/usr/bin/env python3
"""Builds the hand-designed room templates baked into scripts/world/level_templates.gd.
Tiles: # solid, = one-way platform, L ladder, b breakable platform, Q breakable wall,
^ spikes, ~ liquid hazard; markers live on empty cells and are parsed by LevelGen.
Run: python3 tools/gen_templates.py && validate templates.
"""
import random
W = 36

class Room:
    def __init__(self, w, h):
        self.w = w; self.h = h; self.Y = h - 4
        g = [['.'] * w for _ in range(h)]
        for y in range(h):
            for x in range(w):
                if y < 2 or y > self.Y or x == 0 or x == w - 1:
                    g[y][x] = '#'
        for x in range(w):
            for y in range(self.Y + 1, h):
                g[y][x] = '#'
        for x in (0, w - 1):
            g[self.Y][x] = '.'; g[self.Y - 1][x] = '.'
        self.g = g

    def put(self, x, y, ch):
        assert 0 <= x < self.w and 0 <= y < self.h, (x, y)
        self.g[y][x] = ch
        return self

    def marks(self, pts, ch, optional=False):
        snap = ch in 'xaCEOKSTN'
        for x, y in pts:
            if self.g[y][x] != '.':
                if optional: continue
                found = None
                if snap:
                    for dx, dy in ((0,-1),(0,1),(-1,0),(1,0),(0,-2),(-1,-1),(1,-1),(-2,0),(2,0),(0,2),(-2,-1),(2,-1)):
                        nx, ny = x+dx, y+dy
                        if 1 <= nx < self.w-1 and 3 <= ny < self.Y and self.g[ny][nx] == '.' and self.g[ny+1][nx] in '#=b':
                            found = (nx, ny); break
                if found is None:
                    raise AssertionError(f"marker {ch} at {x},{y} cell is {self.g[y][x]}")
                x, y = found
            self.g[y][x] = ch
        return self

    def plat(self, x0, x1, y, ch='='):
        for x in range(x0, x1 + 1):
            if self.g[y][x] == '.': self.g[y][x] = ch
        return self

    def block(self, x0, x1, y0, y1, ch='#'):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.g[y][x] = ch
        return self

    def ladder(self, x, y_top, y_bot=None):
        if y_bot is None: y_bot = self.Y
        for y in range(y_top, y_bot + 1):
            assert self.g[y][x] in ('.', 'L', '='), (x, y, self.g[y][x])
            self.g[y][x] = 'L'
        return self

    def pool(self, x0, x1):
        for x in range(x0, x1 + 1):
            assert self.g[self.Y][x] == '.'
            self.g[self.Y][x] = '~'
        return self

    def spikes(self, x0, x1):
        for x in range(x0, x1 + 1):
            assert self.g[self.Y][x] == '.'
            self.g[self.Y][x] = '^'
        return self

    def pit(self, x0, x1):
        for x in range(x0, x1 + 1):
            for y in range(self.Y + 1, self.h):
                self.g[y][x] = '.'
        return self

    def clear(self, x0, x1, y0, y1):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if x in (0, self.w - 1) or y < 2: continue
                self.g[y][x] = '.'
        return self

    def rows(self):
        return [''.join(r) for r in self.g]


def make_start():
    r = Room(W, 26); Y = r.Y
    r.plat(9, 12, Y - 1); r.plat(15, 19, Y - 3)
    r.plat(25, 29, Y - 1)
    r.ladder(7, Y - 5)
    r.plat(6, 8, Y - 4)
    r.marks([(3, Y), (23, Y - 1), (27, Y - 1), (17, Y)], 'T', True)
    r.marks([(2, Y)], 'P')
    r.marks([(20, Y), (31, Y)], 'x')
    r.marks([(8, Y - 5)], 'C')
    r.marks([(17, Y - 4)], 'O')
    return r


def make_ruins():
    r = Room(W, 28); Y = r.Y
    r.block(11, 12, Y - 1, Y)          # low broken pillar (step)
    r.block(25, 26, Y - 1, Y)
    r.plat(4, 8, Y - 5); r.ladder(6, Y - 6)
    r.plat(15, 18, Y - 3)
    r.plat(29, 33, Y - 4); r.ladder(31, Y - 5)
    r.pool(20, 21); r.spikes(14, 14)
    r.marks([(5, Y - 6), (30, Y - 5)], 'C')
    r.marks([(3, Y), (16, Y - 4), (30, Y - 5), (23, Y)], 'T', True)
    r.marks([(8, Y), (17, Y), (28, Y), (32, Y - 4)], 'x')
    r.marks([(32, Y - 4)], 'a')
    return r


def make_bridge():
    r = Room(W, 28); Y = r.Y
    r.pit(13, 19)
    r.plat(13, 14, Y - 1, 'b'); r.plat(15, 17, Y - 1, '='); r.plat(18, 19, Y - 1, 'b')
    r.marks([(12, Y - 4)], 'm'); r.marks([(20, Y - 4)], 'n')
    r.plat(4, 8, Y - 5); r.ladder(6, Y - 6)
    r.plat(29, 33, Y - 3); r.ladder(31, Y - 4)
    r.marks([(5, Y - 6)], 'C')
    r.marks([(3, Y), (9, Y), (22, Y), (30, Y - 4)], 'T', True)
    r.marks([(8, Y), (24, Y), (28, Y)], 'x')
    r.marks([(31, Y - 4)], 'a')
    r.marks([(25, Y)], 'N')
    return r


def make_vertical_up():
    r = Room(W, 36); Y = r.Y
    # left tall ladder & upper treasure gallery
    r.ladder(6, Y - 19)
    r.plat(4, 5, Y - 18); r.plat(7, 10, Y - 18)
    r.plat(12, 15, Y - 14)
    r.ladder(14, Y - 15, Y - 14)
    r.plat(3, 5, Y - 10); r.plat(8, 11, Y - 10)
    r.plat(14, 17, Y - 6)
    # right mid ladder
    r.ladder(24, Y - 9)
    r.plat(21, 23, Y - 8); r.plat(25, 27, Y - 8)
    r.pool(17, 18)
    r.marks([(4, Y - 19), (22, Y - 9)], 'C')
    r.marks([(9, Y - 19), (12, Y - 15)], 'O')
    r.marks([(3, Y), (11, Y - 1), (20, Y), (29, Y), (16, Y - 7)], 'T', True)
    r.marks([(10, Y), (22, Y), (28, Y), (30, Y)], 'x')
    r.marks([(26, Y - 9)], 'a')
    r.marks([(16, Y - 7)], 'x')
    return r


def make_vertical_down():
    r = Room(W, 34); Y = r.Y
    # tall ruined tower interior: three tiers connected by ladders
    r.plat(4, 8, Y - 8); r.ladder(6, Y - 9)
    r.plat(12, 16, Y - 14); r.ladder(14, Y - 15)
    r.plat(20, 25, Y - 6); r.ladder(23, Y - 7)
    r.plat(28, 33, Y - 12); r.ladder(30, Y - 13)
    r.plat(9, 11, Y - 16); r.plat(17, 19, Y - 16)
    r.spikes(10, 10); r.pool(26, 27)
    r.marks([(5, Y - 9), (29, Y - 13)], 'C')
    r.marks([(15, Y - 15), (21, Y - 7)], 'O')
    r.marks([(3, Y), (9, Y - 1), (19, Y), (32, Y), (18, Y - 17)], 'T', True)
    r.marks([(8, Y), (17, Y), (25, Y), (31, Y)], 'x')
    r.marks([(13, Y - 15), (30, Y - 13)], 'a')
    r.marks([(22, Y - 7)], 'x')
    return r


def make_checkpoint():
    r = Room(W, 26); Y = r.Y
    r.plat(5, 8, Y - 4); r.plat(12, 15, Y - 4); r.plat(24, 29, Y - 3)
    r.ladder(27, Y - 4)
    r.marks([(16, Y)], 'K')
    r.marks([(27, Y - 4)], 'C')
    r.marks([(19, Y)], 'O')
    r.marks([(7, Y), (14, Y), (25, Y)], 'T', True)
    r.marks([(7, Y - 5), (13, Y - 5), (26, Y - 4)], 'T', True)
    r.marks([(28, Y)], 'x')
    r.marks([(31, Y)], 'x')
    return r


def make_elite():
    r = Room(W, 30); Y = r.Y
    r.plat(4, 9, Y - 5); r.ladder(7, Y - 6)
    r.plat(14, 18, Y - 3)
    r.plat(24, 29, Y - 5); r.ladder(26, Y - 6)
    r.block(11, 12, Y - 1, Y)
    r.spikes(20, 21)
    r.pool(31, 32)
    r.marks([(6, Y - 6), (27, Y - 6)], 'C')
    r.marks([(5, Y)] + [(16, Y)], 'x')
    r.marks([(17, Y)], 'e')
    r.marks([(25, Y - 6)], 'a')
    r.marks([(3, Y), (10, Y), (15, Y - 4), (28, Y), (21, Y)], 'T', True)
    r.marks([(15, Y), (24, Y), (29, Y)], 'x')
    return r


def make_split():
    r = Room(W, 32); Y = r.Y
    # lower main path with a chasm hazard pool and a low bridge
    r.pool(15, 17)
    r.plat(15, 17, Y - 1)
    r.spikes(9, 10)
    # upper-left ladder route
    r.ladder(5, Y - 14)
    r.plat(3, 4, Y - 13); r.plat(6, 8, Y - 13)
    # secret vault upper middle: chamber with breakable left wall
    r.plat(8, 10, Y - 12)                     # bridge to the vault door (stand row Y-13)
    r.block(11, 16, Y - 18, Y - 18)           # ceiling
    r.block(11, 16, Y - 13, Y - 13)           # floor
    r.block(16, 16, Y - 17, Y - 14)           # right wall
    r.block(11, 11, Y - 17, Y - 14)           # left wall ...
    r.block(11, 11, Y - 14, Y - 14, 'Q')      # breakable door lower
    r.block(11, 11, Y - 15, Y - 15, 'Q')      # breakable door upper
    r.marks([(13, Y - 14), (15, Y - 14)], 'T', True)
    r.marks([(13, Y - 14 + 0)], 'C') if False else None
    # put chest & lore inside chamber on floor row Y-14 (standable row Y-15? floor top = (Y-13)*32 => stand row Y-14)
    r.put(13, Y - 14, '.'); r.put(14, Y - 14, '.')
    r.marks([(13, Y - 14)], 'C')
    r.marks([(14, Y - 14)], 'O')
    # upper right gallery
    r.plat(21, 25, Y - 8); r.ladder(23, Y - 9)
    r.plat(29, 33, Y - 5); r.ladder(31, Y - 6)
    r.marks([(4, Y - 14), (22, Y - 9), (30, Y - 6)], 'T', True)
    r.marks([(4, Y - 14)], 'C')
    r.marks([(24, Y - 9)], 'a')
    r.marks([(20, Y), (26, Y), (32, Y)], 'x')
    r.marks([(30, Y - 6)], 'a')
    r.marks([(7, Y - 14)], 'T', True)
    return r


def cave_roof(r, seed=1, min_clear=6, edge_clear=7, jag=2, stalactites=True):
    """Turn a room into a cavern by growing a jagged rock roof from the top down.
    The roof respects existing platforms, ladders, markers and solid structures, leaving
    enough headroom above every walkable line and vertical shaft for the player's jumps."""
    rnd = random.Random(seed)
    Y = r.Y
    xs = list(range(1, r.w - 1))
    tops = []
    for x in xs:
        top = None
        for y in range(2, Y):
            if r.g[y][x] != '.':
                top = y
                break
        tops.append(top)
    caps = []
    for i, x in enumerate(xs):
        top = tops[i]
        cap = Y - min_clear
        if top is not None:
            if r.g[top][x] == '#' and top <= Y - min_clear - 1:
                # high existing masonry/floors: merge the rock directly into them
                cap = min(cap, top)
            else:
                cap = min(cap, top - 4)
        if x <= 2 or x >= r.w - 3:
            cap = min(cap, Y - edge_clear)
        caps.append(cap)
    # The validator allows horizontal jumps of up to 5 tiles, so any high platform or
    # ladder raises the rock roof in a 5-tile band around it. This prevents hanging rock
    # columns from ever cutting across a valid jump route.
    smooth = caps[:]
    for i in range(len(xs)):
        lo = max(0, i - 5)
        hi = min(len(xs) - 1, i + 5)
        best = caps[i]
        for j in range(lo, hi + 1):
            if caps[j] >= 2 and caps[j] < best:
                best = caps[j]
        smooth[i] = best
    caps = smooth
    base = []
    for i, x in enumerate(xs):
        cap = caps[i]
        if cap < 2:
            base.append(cap)
            continue
        j = 0 if (x <= 2 or x >= r.w - 3) else rnd.randint(0, jag)
        # never let jagged variation dip below a neighbouring smoothed ceiling
        lo = max(0, i - 2)
        hi = min(len(xs) - 1, i + 2)
        capmin = cap
        for j2 in range(lo, hi + 1):
            if caps[j2] >= 2 and caps[j2] < capmin:
                capmin = caps[j2]
        base.append(max(2, max(capmin, cap - j)))
    for i, x in enumerate(xs):
        b = base[i]
        if b < 2:
            continue
        for y in range(2, b + 1):
            if r.g[y][x] == '.':
                r.g[y][x] = '#'
    if stalactites:
        for i, x in enumerate(xs):
            if x <= 3 or x >= r.w - 4:
                continue
            cap = caps[i]
            b = base[i]
            if b < 2 or cap < 2 or b != cap:
                continue
            if r.g[b][x] != '#' or r.g[b + 1][x] != '.':
                continue
            if rnd.random() >= 0.36:
                continue
            length = 1 if rnd.random() < 0.65 else 2
            for k in range(1, length + 1):
                yy = b + k
                if yy >= Y - 4:
                    break
                if r.g[yy][x] != '.':
                    break
                r.g[yy][x] = '#'
            # occasional thicker stalactite tooth
            if rnd.random() < 0.3 and x + 1 < r.w - 4:
                if r.g[b + 1][x + 1] == '.' and b + 2 < Y - 4:
                    r.g[b + 1][x + 1] = '#'
    return r


def make_cave_mouth():
    r = Room(W, 28); Y = r.Y
    r.pool(10, 13)
    r.block(20, 21, Y - 2, Y)
    r.spikes(23, 23)
    r.ladder(6, Y - 4); r.plat(4, 8, Y - 3)
    r.ladder(17, Y - 5); r.plat(15, 19, Y - 4)
    r.ladder(28, Y - 6); r.plat(26, 31, Y - 5)
    r.marks([(2, Y)], 'P')
    r.marks([(5, Y), (15, Y), (25, Y), (33, Y)], 'T', True)
    r.marks([(8, Y), (18, Y), (30, Y)], 'x')
    r.marks([(18, Y - 5)], 'a')
    r.marks([(30, Y - 6)], 'C')
    r.marks([(8, Y - 4)], 'O')
    r.marks([(32, Y)], 'N')
    return r


def make_root_hollow():
    r = Room(W, 32); Y = r.Y
    r.pool(12, 14)
    r.plat(12, 14, Y - 1, 'b')
    r.ladder(6, Y - 6); r.plat(4, 8, Y - 5)
    r.ladder(20, Y - 5); r.plat(18, 22, Y - 4)
    r.ladder(29, Y - 8); r.plat(26, 32, Y - 7)
    r.ladder(10, Y - 10); r.plat(7, 9, Y - 9); r.plat(11, 13, Y - 9)
    r.spikes(23, 23)
    r.marks([(2, Y)], 'P')
    r.marks([(5, Y), (16, Y), (25, Y), (33, Y)], 'T', True)
    r.marks([(7, Y), (18, Y), (28, Y)], 'x')
    r.marks([(8, Y - 6)], 'C')
    r.marks([(22, Y - 5)], 'a')
    r.marks([(12, Y - 10)], 'C')
    r.marks([(9, Y - 10)], 'O')
    r.marks([(30, Y - 8)], 'a')
    r.marks([(32, Y)], 'N')
    return r


def make_crystal_grotto():
    r = Room(W, 32); Y = r.Y
    r.pool(8, 10); r.pool(22, 24)
    r.ladder(5, Y - 6); r.plat(3, 4, Y - 5); r.plat(6, 7, Y - 5)
    r.ladder(15, Y - 4); r.plat(13, 14, Y - 3); r.plat(16, 18, Y - 3)
    r.ladder(29, Y - 7); r.plat(26, 28, Y - 6); r.plat(30, 32, Y - 6)
    r.ladder(21, Y - 10); r.plat(19, 20, Y - 9); r.plat(22, 24, Y - 9)
    r.spikes(12, 12)
    r.marks([(2, Y)], 'P')
    r.marks([(5, Y), (14, Y), (31, Y)], 'T', True)
    r.marks([(6, Y), (19, Y), (30, Y)], 'x')
    r.marks([(7, Y - 6)], 'C')
    r.marks([(14, Y - 4)], 'a')
    r.marks([(16, Y - 4)], 'S')
    r.marks([(31, Y - 7)], 'a')
    r.marks([(20, Y - 10)], 'O')
    r.marks([(23, Y - 10)], 'C')
    r.marks([(33, Y)], 'N')
    return r


def make_frozen_hollow():
    r = Room(W, 32); Y = r.Y
    r.pool(10, 11); r.pool(22, 23)
    r.ladder(4, Y - 5); r.plat(2, 3, Y - 4); r.plat(5, 7, Y - 4)
    r.ladder(15, Y - 8); r.plat(11, 14, Y - 7); r.plat(16, 19, Y - 7)
    r.ladder(26, Y - 6); r.plat(23, 25, Y - 5); r.plat(27, 30, Y - 5)
    r.spikes(31, 31)
    r.marks([(2, Y)], 'P')
    r.marks([(5, Y), (13, Y), (25, Y), (33, Y)], 'T', True)
    r.marks([(7, Y), (18, Y), (28, Y)], 'x')
    r.marks([(7, Y - 5)], 'C')
    r.marks([(13, Y - 8)], 'O')
    r.marks([(18, Y - 8)], 'a')
    r.marks([(24, Y - 6)], 'S')
    r.marks([(30, Y - 6)], 'C')
    r.marks([(32, Y)], 'N')
    return r


def make_antechamber():
    r = Room(W, 26); Y = r.Y
    r.plat(6, 10, Y - 4); r.plat(15, 21, Y - 5); r.ladder(18, Y - 6)
    r.plat(26, 31, Y - 4); r.ladder(28, Y - 5)
    r.marks([(10, Y)], 'K')
    r.marks([(16, Y)], 'S')
    r.marks([(19, Y - 6)], 'C')
    r.marks([(29, Y - 5)], 'C')
    r.marks([(22, Y)], 'O')
    r.marks([(4, Y), (13, Y), (24, Y)], 'T', True)
    r.marks([(7, Y - 5), (17, Y - 6), (26, Y - 5)], 'T', True)
    r.marks([(30, Y)], 'x')
    r.marks([(12, Y)], 'x')
    return r


def make_cavern():
    r = Room(W, 30); Y = r.Y
    r.pool(10, 12); r.pool(23, 25)
    r.plat(10, 12, Y - 1); r.plat(23, 25, Y - 1)
    r.plat(16, 20, Y - 5); r.ladder(18, Y - 6)
    r.plat(28, 33, Y - 7); r.ladder(31, Y - 8)
    r.plat(3, 6, Y - 6); r.ladder(5, Y - 7)
    r.marks([(17, Y - 6), (29, Y - 8)], 'C')
    r.marks([(18, Y - 6)], 'T', True); r.marks([(4, Y - 7), (8, Y)], 'T', True)
    r.marks([(7, Y), (15, Y), (21, Y), (29, Y)], 'x')
    r.marks([(32, Y - 8), (19, Y - 6)], 'a')
    r.marks([(15, Y)], 'e') if False else None
    r.marks([(33, Y)], 'N')
    return r


def make_gauntlet():
    r = Room(W, 28); Y = r.Y
    r.block(9, 10, Y - 1, Y); r.block(22, 23, Y - 2, Y)
    r.spikes(14, 15); r.pool(28, 29)
    r.plat(14, 15, Y - 1); r.plat(28, 29, Y - 1)
    r.plat(5, 8, Y - 4); r.plat(17, 20, Y - 6); r.plat(26, 30, Y - 4)
    r.ladder(7, Y - 5); r.ladder(27, Y - 5)
    r.ladder(18, Y - 7)
    r.marks([(7, Y - 5), (29, Y - 5)], 'T', True)
    r.marks([(6, Y), (13, Y), (19, Y), (26, Y), (32, Y)], 'x')
    r.marks([(19, Y - 7), (17, Y)], 'a')
    r.marks([(24, Y)], 'e')
    r.marks([(8, Y - 5)], 'C')
    return r


def make_boss_arena():
    r = Room(44, 28); Y = r.Y; r.w = 44; r.g = [row + ['#'] * 8 for row in r.g]
    # widen floor/borders properly by rebuilding
    r2 = Room(44, 28); Y = r2.Y; r = r2
    # arena side platforms high up (optional safety / mobility)
    r.plat(9, 12, Y - 5); r.plat(17, 22, Y - 8); r.plat(27, 32, Y - 5)
    r.plat(23, 25, Y - 4)
    r.marks([(8, Y), (14, Y), (37, Y)], 'T', True)
    r.marks([(12, Y - 6), (30, Y - 6)], 'T', True)
    r.marks([(6, Y)], 'E')          # boss trigger (arena spans x=4..40)
    r.marks([(39, Y)], 'B')         # boss spawn anchor
    r.ladder(20, Y - 9)
    r.marks([(18, Y - 9)], 'O')
    return r


def make_heart_chamber():
    r = Room(46, 30); Y = r.Y
    r.plat(7, 10, Y - 5); r.plat(15, 20, Y - 8)
    r.plat(25, 30, Y - 8); r.plat(35, 38, Y - 5)
    r.ladder(17, Y - 9); r.ladder(28, Y - 9)
    r.marks([(3, Y)], 'K')
    r.marks([(40, Y)], 'H')          # the Eternal Flame / ending altar
    r.marks([(37, Y)], 'V')          # mirror gate to the Shattered Soul
    r.marks([(6, Y), (42, Y)], 'T', True)
    r.marks([(16, Y - 9), (29, Y - 9)], 'T', True)
    r.marks([(39, Y)], 'E')          # arena trigger for the hidden boss (heart wing)
    r.marks([(44, Y)], 'B')          # hidden boss spawn
    r.marks([(42, Y - 20)], 'x') if False else None
    r.marks([(22, Y)], 'O')
    r.put(44, Y - 1, '.')
    return r


TEMPLATES = {}

ROOF_TEMPLATES = {
    'start': 11, 'ruins': 12, 'bridge': 13, 'vertical_up': 14, 'vertical_down': 15,
    'checkpoint': 16, 'elite': 17, 'split': 18, 'antechamber': 19, 'cavern': 20,
    'gauntlet': 21, 'boss_arena': 22, 'heart_chamber': 23, 'cinder_entry': 24,
    'cave_mouth': 25, 'root_hollow': 26, 'crystal_grotto': 27, 'frozen_hollow': 28,
}

def add(name, room, extra=None):
    if name in ROOF_TEMPLATES:
        min_clear = 7 if name in ('boss_arena', 'heart_chamber') else 6
        cave_roof(room, seed=ROOF_TEMPLATES[name], min_clear=min_clear)
    TEMPLATES[name] = {'rows': room.rows(), 'h': room.h, 'w': room.w}


def build():
    TEMPLATES.clear()
    add('start', make_start())
    add('ruins', make_ruins())
    add('bridge', make_bridge())
    add('vertical_up', make_vertical_up())
    add('vertical_down', make_vertical_down())
    add('checkpoint', make_checkpoint())
    add('elite', make_elite())
    add('split', make_split())
    add('antechamber', make_antechamber())
    add('cavern', make_cavern())
    add('gauntlet', make_gauntlet())
    add('cave_mouth', make_cave_mouth())
    add('root_hollow', make_root_hollow())
    add('crystal_grotto', make_crystal_grotto())
    add('frozen_hollow', make_frozen_hollow())
    add('boss_arena', make_boss_arena())
    add('heart_chamber', make_heart_chamber())
    # cinderheart entry corridor
    r = Room(W, 26); Y = r.Y
    r.plat(7, 10, Y - 4); r.plat(15, 19, Y - 3)
    r.marks([(4, Y)], 'K')
    r.marks([(9, Y), (15, Y), (25, Y)], 'T', True)
    r.marks([(12, Y)], 'O'); r.marks([(22, Y)], 'x')
    r.plat(24, 28, Y - 4); r.ladder(26, Y - 5); r.marks([(25, Y - 5)], 'C')
    add('cinder_entry', r)
    return TEMPLATES


if __name__ == '__main__':
    build()
    for k, v in TEMPLATES.items():
        print(k, v['w'], v['h'])


def validate(name, rows, break_walls=False):
    h = len(rows); w = len(rows[0]); Y = h - 4
    PASS = set('.L~^Pxa eCOKSTNEBHVmnQ'.replace(' ', ''))
    SUPPORT = set('#=b')
    def ch(x, y):
        if x < 0 or x >= w or y < 0 or y >= h: return '#'
        return rows[y][x]
    def passable(x, y):
        c = ch(x, y)
        if c == 'Q' and break_walls: return True
        return c in PASS
    def support(x, y):
        return ch(x, y) in SUPPORT
    def standable(x, y):
        if not (0 <= x < w and 0 <= y < h): return False
        if not passable(x, y): return False
        if support(x, y + 1): return True
        if ch(x, y) == 'L' and ch(x, y + 1) == 'L': return True
        return False
    start = (1, Y)
    from collections import deque
    seen = {start}; q = deque([start])
    while q:
        x, y = q.popleft()
        cands = []
        # walk / step up
        for d in (-1, 1):
            if standable(x + d, y) and passable(x + d, y):
                cands.append((x + d, y))
            if standable(x + d, y - 1) and passable(x + d, y - 1) and passable(x + d, y - 2) and passable(x, y - 1):
                cands.append((x + d, y - 1))
        # fall off ledges with drift
        if not standable(x, y + 1): pass
        for d in (-1, 1):
            for drift in range(0, 5):
                cx = x + d * (drift + 1)
                if not passable(cx, y) or not passable(cx, y - 1): break
                if standable(cx, y):
                    cands.append((cx, y)); break
                # fall in this column
                yy = y + 1
                while yy < h and passable(cx, yy):
                    if standable(cx, yy):
                        cands.append((cx, yy)); break
                    yy += 1
        # jump
        for dx in range(-5, 6):
            if dx == 0:
                up_max = 2
            else:
                up_max = 2
            for up in range(0, up_max + 1):
                ytop = y - up
                ok = True
                # clearance above source to jump height
                for k in range(1, up + 2):
                    if not passable(x, y - k): ok = False; break
                if not ok: continue
                # horizontal clearance at jump apex row (player occupies rows ytop-1 and ytop? use both)
                step = 1 if dx > 0 else -1
                for cx in range(x, x + dx + step, step):
                    if not passable(cx, ytop) or not passable(cx, ytop - 1):
                        ok = False; break
                if not ok: continue
                # landing below or at apex within reach
                for yy in range(ytop, ytop + 9):
                    if yy >= h: break
                    if standable(x + dx, yy):
                        cands.append((x + dx, yy))
                        break
                    if not passable(x + dx, yy):
                        break
        # ladders
        if ch(x, y) == 'L':
            if ch(x, y - 1) == 'L' and standable(x, y - 1): cands.append((x, y - 1))
            if ch(x, y + 1) == 'L' and standable(x, y + 1): cands.append((x, y + 1))
            for d in (-1, 1):
                if standable(x + d, y): cands.append((x + d, y))
        for c in cands:
            if c not in seen and standable(*c):
                seen.add(c); q.append(c)
    problems = []
    exit_cell = (w - 2, Y)
    if exit_cell not in seen: problems.append('exit unreachable')
    for y in range(h):
        for x in range(w):
            c = rows[y][x]
            if c in 'xaCEOKSN':
                if not standable(x, y):
                    problems.append(f"{c}@({x},{y}) not standable (tile below {ch(x,y+1)})")
                elif (x, y) not in seen:
                    problems.append(f"{c}@({x},{y}) unreachable")
    return problems, len(seen)


if __name__ == '__main__':
    build()
    for k, v in TEMPLATES.items():
        probs, n = validate(k, v['rows'])
        # heart chamber boss trigger E & B are not part of main path standing; report only
        print(f"{k:14s} reachable={n:4d} problems={probs}")


def write_gd(path='scripts/world/level_templates.gd'):
    build()
    lines = ["extends RefCounted", "class_name LevelTemplates", "## Hand-designed room sections baked by tools/gen_templates.py.", "## Every section has entry/exit seams on the right/left at row (height - 4).", "const T := {"]
    for name, v in TEMPLATES.items():
        lines.append(f'\t"{name}": [')
        for row in v['rows']:
            lines.append(f'\t\t"{row}",')
        lines.append("\t],")
    lines.append("}")
    lines.append("")
    lines.append("static func rows(template_name: String) -> Array:")
    lines.append("\treturn T.get(template_name, T[\"start\"])")
    open(path, 'w').write("\n".join(lines) + "\n")
    print("wrote", path)
