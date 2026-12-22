"""FLASHBACK ARCADE - made by SM.

Run:  py main.py          (needs:  pip install pygame-ce)

A retro game launcher in the style of the old Y8 browser-game sites. It imports
each member's game file and calls its main function, so every game file only
needs its code inside functions (and no top-level game loop).

HOW TO ADD OR RENAME GAMES
    Edit the GAMES list below. "entry" can stay None (main.py finds the main
    function by itself: main, run, play, start, ...) or you can name it exactly,
    e.g. entry="play_game".

SETTINGS
    Saved to flashback_settings.json next to this file. Every game has its own
    settings page (press O on a game, or click its * icon): pixel filter, CRT lines, FPS limit,
    mute and fullscreen. They are applied from the outside, so the game files
    do not need to change at all.

BACKGROUND
    The attract-mode background switches demo every 15 seconds. The demos are
    original pixel-art loops inspired by classic Y8-style games. To add your own
    screenshots, drop PNG/JPG files into a folder called "backgrounds" next to
    this file and they join the rotation.
"""
import importlib.util
import inspect
import json
import math
import os
import random
import runpy
import sys
import traceback
from array import array

import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(HERE, "flashback_settings.json")
BG_DIR = os.path.join(HERE, "backgrounds")
CW, CH, SC = 320, 180, 4          # pixel canvas size and fallback window scale
SCENE_TIME = 15.0                 # seconds per background demo

# ---------------------------------------------------------------------
# YOUR GAMES: edit titles, blurbs and entry names here
# ---------------------------------------------------------------------
GAMES = [
    dict(id="deadyard", file="deadyard.py", title="Deadyard",
         blurb="Survive zombie waves and beat the boss", entry=None),
    dict(id="game", file="game.py", title="Space Shooting Game",
         blurb="Shoot and survive aliens in your spaceship.", entry=None),
    dict(id="iron_boxing", file="iron_boxing.py", title="Iron Boxing",
         blurb="Step into the ring and fight", entry=None),
    dict(id="stealballrun", file="stealballrun.py", title="Steal Ball Run",
         blurb="The Classic Flappy Bird", entry=None),
]
ENTRY_NAMES = ("main", "run", "play", "start", "start_game", "run_game", "game", "game_loop",
               "play_game", "launch", "main_menu", "menu", "start_menu")

BLACK, WHITE = (14, 12, 30), (255, 255, 255)
YEL, PINK, CYAN, GRN = (255, 214, 10), (255, 70, 170), (40, 222, 255), (90, 232, 90)
ORG, RED, BLU, PUR, GREY = (255, 146, 24), (238, 54, 54), (66, 120, 255), (160, 90, 235), (150, 150, 175)
RAINBOW = (RED, ORG, YEL, GRN, CYAN, BLU, PINK)

# ---------------------------------------------------------------------
# Pixel font (5x7), so the whole menu looks like an old browser game
# ---------------------------------------------------------------------
_G = """A 0E 11 11 1F 11 11 11|B 1E 11 11 1E 11 11 1E|C 0E 11 10 10 10 11 0E|D 1E 11 11 11 11 11 1E|E 1F 10 10 1E 10 10 1F
F 1F 10 10 1E 10 10 10|G 0E 11 10 17 11 11 0F|H 11 11 11 1F 11 11 11|I 0E 04 04 04 04 04 0E|J 07 02 02 02 02 12 0C
K 11 12 14 18 14 12 11|L 10 10 10 10 10 10 1F|M 11 1B 15 15 11 11 11|N 11 11 19 15 13 11 11|O 0E 11 11 11 11 11 0E
P 1E 11 11 1E 10 10 10|Q 0E 11 11 11 15 12 0D|R 1E 11 11 1E 14 12 11|S 0F 10 10 0E 01 01 1E|T 1F 04 04 04 04 04 04
U 11 11 11 11 11 11 0E|V 11 11 11 11 11 0A 04|W 11 11 11 15 15 15 0A|X 11 11 0A 04 0A 11 11|Y 11 11 0A 04 04 04 04
Z 1F 01 02 04 08 10 1F|0 0E 11 13 15 19 11 0E|1 04 0C 04 04 04 04 0E|2 0E 11 01 02 04 08 1F|3 1F 02 04 02 01 11 0E
4 02 06 0A 12 1F 02 02|5 1F 10 1E 01 01 11 0E|6 06 08 10 1E 11 11 0E|7 1F 01 02 04 08 08 08|8 0E 11 11 0E 11 11 0E
9 0E 11 11 0F 01 02 0C|. 00 00 00 00 00 0C 0C|, 00 00 00 00 0C 04 08|: 00 0C 0C 00 0C 0C 00|! 04 04 04 04 04 00 04
? 0E 11 01 02 04 00 04|- 00 00 00 1F 00 00 00|+ 00 04 04 1F 04 04 00|/ 01 01 02 04 08 10 10|( 02 04 08 08 08 04 02
) 08 04 02 02 02 04 08|% 18 19 02 04 08 13 03|& 0C 12 14 08 15 12 0D|' 04 04 08 00 00 00 00|> 08 04 02 01 02 04 08
< 02 04 08 10 08 04 02|= 00 00 1F 00 1F 00 00|_ 00 00 00 00 00 00 1F|* 00 15 0E 1F 0E 15 00|[ 0E 08 08 08 08 08 0E
] 0E 02 02 02 02 02 0E|# 0A 1F 0A 0A 1F 0A 00"""
GLYPHS = {}
for _chunk in _G.replace("\n", "|").split("|"):
    _p = _chunk.split()
    GLYPHS[_p[0]] = tuple(int(v, 16) for v in _p[1:])
_gcache = {}


def glyph(ch, color, s):
    key = (ch, color, s)
    g = _gcache.get(key)
    if g is None:
        rows = GLYPHS.get(ch) or GLYPHS["?"]
        g = pygame.Surface((5 * s, 7 * s), pygame.SRCALPHA)
        for y, row in enumerate(rows):
            for x in range(5):
                if row >> (4 - x) & 1:
                    g.fill(color, (x * s, y * s, s, s))
        _gcache[key] = g
    return g


def twidth(t, s=1):
    return len(t) * 6 * s - s


def text(surf, t, x, y, color=WHITE, s=1, shadow=None, center=False, right=False):
    t = str(t).upper()
    if center:
        x -= twidth(t, s) // 2
    elif right:
        x -= twidth(t, s)
    for i, ch in enumerate(t):
        if ch != " ":
            if shadow:
                surf.blit(glyph(ch, shadow, s), (x + i * 6 * s + s, y + s))
            surf.blit(glyph(ch, color, s), (x + i * 6 * s, y))


def wrap_chars(t, n):
    lines, cur = [], ""
    for w in str(t).split():
        if len((cur + " " + w).strip()) > n:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + [cur] if cur else lines


# ---------------------------------------------------------------------
# Tiny drawing helpers
# ---------------------------------------------------------------------
def rect(s, c, x, y, w, h):
    s.fill(c, (int(x), int(y), int(w), int(h)))


def circ(s, c, x, y, r, w=0):
    pygame.draw.circle(s, c, (int(x), int(y)), max(1, int(r)), w)


def line(s, c, a, b, w=1):
    pygame.draw.line(s, c, a, b, w)


def poly(s, c, pts):
    pygame.draw.polygon(s, c, [(int(x), int(y)) for x, y in pts])


def tri(t):
    t %= 1.0
    return 1 - abs(2 * t - 1)


def sky(s, top, bot, h=CH):
    for i in range(0, h, 6):
        k = i / h
        rect(s, tuple(int(top[j] + (bot[j] - top[j]) * k) for j in range(3)), 0, i, CW, 6)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


_cache = {}


def cached(key, fn):
    if key not in _cache:
        _cache[key] = fn()
    return _cache[key]


# =====================================================================
# Background demos: original pixel-art loops inspired by classic Y8 games
# =====================================================================
def _bricks():
    b = pygame.Surface((CW, CH))
    b.fill((44, 34, 30))
    for y in range(0, CH, 8):
        for x in range(-(8 if (y // 8) % 2 else 0), CW, 16):
            pygame.draw.rect(b, (30, 23, 21), (x, y, 16, 8), 1)
            b.fill((58, 46, 40), (x + 1, y + 1, 14, 1))
    return b


def _pool(s, t, x0, x1, y, col, hi):
    rect(s, col, x0, y, x1 - x0, 12)
    for x in range(x0, x1, 6):
        rect(s, hi, x, y + 1 + int(math.sin(t * 4 + x)), 3, 1)


def _hero(s, x, y, body, t, water):
    st = int(t * 8) % 2
    rect(s, body, x - 4, y - 9, 8, 7)
    rect(s, body, x - 4 + st, y - 2, 3, 2)
    rect(s, body, x + 1 - st, y - 2, 3, 2)
    circ(s, (255, 214, 176), x, y - 12, 4)
    rect(s, (20, 20, 40), x + 1, y - 13, 1, 2)
    if water:
        poly(s, (90, 170, 255), [(x - 3, y - 14), (x + 3, y - 14), (x, y - 23)])
    else:
        poly(s, (255, 150, 30), [(x - 4, y - 14), (x + 4, y - 14), (x + int(math.sin(t * 20) * 2), y - 24)])
        poly(s, (255, 230, 90), [(x - 2, y - 14), (x + 2, y - 14), (x, y - 20)])


def scene_fbwg(s, t):
    s.blit(cached("bricks", _bricks), (0, 0))
    for x, y, w in ((30, 122, 76), (188, 94, 104), (18, 66, 84)):
        rect(s, (120, 106, 88), x, y, w, 8)
        rect(s, (166, 150, 122), x, y, w, 2)
        rect(s, (84, 72, 60), x, y + 6, w, 2)
    rect(s, (112, 98, 80), 0, 156, CW, 24)
    rect(s, (166, 150, 122), 0, 156, CW, 2)
    _pool(s, t, 108, 152, 156, (240, 70, 20), (255, 190, 50))
    _pool(s, t, 208, 252, 156, (40, 110, 250), (160, 205, 255))
    _pool(s, t, 160, 192, 156, (70, 200, 70), (190, 255, 150))
    for dx, c in ((54, (226, 70, 44)), (76, (54, 114, 232))):
        rect(s, (60, 50, 44), dx - 2, 40, 16, 26)
        rect(s, c, dx, 43, 12, 23)
    for gx, gy, c in ((60, 108, (255, 90, 80)), (230, 80, (90, 170, 255)), (120, 140, (255, 90, 80)),
                      (276, 140, (90, 170, 255)), (150, 52, (255, 90, 80))):
        yy = gy + math.sin(t * 3 + gx) * 2
        poly(s, c, [(gx, yy - 4), (gx + 4, yy), (gx, yy + 4), (gx - 4, yy)])
        rect(s, WHITE, gx - 1, yy - 2, 1, 1)
    fx = 14 + tri(t / 9) * 292
    wx = 14 + tri(t / 11 + .3) * 292
    _hero(s, fx, 156 - (math.sin(math.pi * (fx - 200) / 60) * 22 if 200 < fx < 260 else 0), (226, 80, 34), t, False)
    _hero(s, wx, 156 - (math.sin(math.pi * (wx - 100) / 60) * 22 if 100 < wx < 160 else 0), (56, 120, 236), t, True)


def scene_pizza(s, t):
    s.fill((124, 78, 46))
    for x in range(0, CW, 24):
        rect(s, (104, 62, 36), x, 0, 2, CH)
    ph = t % 15
    rect(s, (250, 246, 232), 8, 6, 76, 44)
    text(s, "ORDER 12", 12, 10, (60, 40, 30))
    text(s, "PEPPERONI", 12, 21, (200, 50, 30))
    text(s, "+ SHROOMS", 12, 31, (90, 70, 40))
    rect(s, (60, 40, 30), 12, 42, 66, 4)
    rect(s, GRN if ph < 10 else ORG, 13, 43, int(64 * (1 - ph / 15)), 2)
    cx, cy = 168 + (max(0, ph - 14) ** 2) * 160, 96
    circ(s, (70, 70, 82), cx, cy, 52)
    circ(s, (160, 160, 176), cx, cy, 50)
    circ(s, (244, 216, 152), cx, cy, min(42, ph * 36))
    if ph > 2:
        r = min(36, (ph - 2) * 30)
        circ(s, (206, 52, 36), cx, cy, r)
        for k in range(14):
            a = t * 2 + k * .5
            circ(s, (170, 36, 26), cx + math.cos(a) * k * 2.2, cy + math.sin(a) * k * 2.2, 1)
    if ph > 4:
        circ(s, (252, 226, 122), cx, cy, min(34, (ph - 4) * 30))
        rnd = random.Random(3)
        for _ in range(26):
            a, d = rnd.uniform(0, 6.28), rnd.uniform(0, 30)
            rect(s, (255, 244, 180), cx + math.cos(a) * d, cy + math.sin(a) * d, 2, 1)
    if ph > 6:
        for i, (a, d) in enumerate(((0, 0), (.8, 18), (2.1, 20), (3.4, 18), (4.6, 20), (5.6, 19), (1.4, 28), (3.0, 29), (4.2, 28))):
            if ph > 6 + i * .5:
                pop = 1 + .4 * max(0, 1 - (ph - 6 - i * .5) * 6)
                circ(s, (170, 40, 30), cx + math.cos(a) * d, cy + math.sin(a) * d, 5 * pop)
                circ(s, (210, 70, 50), cx + math.cos(a) * d - 1, cy + math.sin(a) * d - 1, 2 * pop)
    if ph > 11:
        for i in range(5):
            if ph > 11 + i * .4:
                a = i * 1.3
                circ(s, (222, 200, 170), cx + math.cos(a) * 24, cy + math.sin(a) * 24, 3)
                rect(s, (190, 160, 130), cx + math.cos(a) * 24 - 1, cy + math.sin(a) * 24, 2, 3)
    if ph > 12.4:
        for k in range(8):
            if ph > 12.4 + k * .15:
                a = k * math.pi / 4
                line(s, (110, 76, 44), (cx, cy), (cx + math.cos(a) * 40, cy + math.sin(a) * 40), 1)
    for bx, c in ((150, (170, 40, 30)), (196, (222, 200, 170)), (242, (80, 170, 60)), (290, (240, 200, 60))):
        circ(s, (60, 50, 50), bx, 166, 14)
        circ(s, c, bx, 164, 11)
    tgt = 150 + 46 * (int(ph / 2) % 3)
    k = tri(ph / 1.2)
    hx, hy = tgt + (cx - tgt) * k, 164 + (cy - 164) * k
    poly(s, WHITE, [(hx, hy), (hx + 8, hy + 5), (hx + 4, hy + 6), (hx + 6, hy + 11), (hx + 3, hy + 12), (hx + 1, hy + 7), (hx - 2, hy + 9)])


def scene_pants(s, t):
    sky(s, (140, 205, 250), (225, 245, 255))
    for k in range(4):
        x = (k * 110 - t * 8) % 440 - 60
        for dx, dy, r in ((0, 0, 9), (10, -3, 11), (22, 0, 8)):
            circ(s, WHITE, x + dx, 28 + k * 9 + dy, r)
    sc = t * 70

    def gy(x):
        return 124 + 16 * math.sin((x + sc) * .025) + 7 * math.sin((x + sc) * .07)
    pts = [(x, gy(x)) for x in range(-8, CW + 16, 8)]
    poly(s, (92, 176, 66), pts + [(CW + 16, CH), (-8, CH)])
    poly(s, (60, 130, 50), [(x, y + 16) for x, y in pts] + [(CW + 16, CH), (-8, CH)])
    pygame.draw.lines(s, (20, 20, 24), False, [(int(x), int(y)) for x, y in pts], 3)
    for k in range(5):
        x = (k * 96 - sc) % 480 - 40
        circ(s, (255, 150, 30), x, gy(x) - 24, 5, 2)
        circ(s, (255, 150, 30), x, gy(x) - 24, 2, 1)
    ex = (250 - sc * .5) % 400 - 40
    ey = gy(ex)
    circ(s, (30, 30, 34), ex, ey - 4, 4)
    for k in (-1, 1):
        line(s, (30, 30, 34), (ex, ey - 4), (ex + k * 6, ey), 1)
    px = 90
    jt = t % 3.2
    jump = math.sin(jt / .9 * math.pi) * 34 if jt < .9 else 0
    y = gy(px) - jump
    ph = t * 14
    for sgn in (-1, 1):
        a = math.sin(ph + (0 if sgn > 0 else math.pi)) * 6
        line(s, (255, 140, 20), (px, y - 9), (px + a, y - 1), 3)
        line(s, (20, 20, 24), (px + a, y - 1), (px + a + 2, y), 2)
        line(s, (20, 20, 24), (px, y - 18), (px - a * .7, y - 11), 1)
    line(s, (20, 20, 24), (px, y - 19), (px, y - 9), 2)
    circ(s, WHITE, px, y - 24, 5)
    circ(s, (20, 20, 24), px, y - 24, 5, 1)
    for k in range(5):
        a = -1.9 + k * .45
        line(s, (20, 20, 24), (px + math.cos(a) * 4, y - 24 + math.sin(a) * 4), (px + math.cos(a) * 9, y - 24 + math.sin(a) * 9), 1)


def scene_raft(s, t):
    sky(s, (110, 190, 255), (205, 236, 255), 112)
    circ(s, (255, 240, 170), 262, 30, 12)
    for k in range(3):
        x = (k * 130 - t * 6) % 400 - 40
        for dx, r in ((0, 8), (9, 10), (20, 7)):
            circ(s, WHITE, x + dx, 24 + k * 14, r)
    rect(s, (36, 108, 190), 0, 110, CW, 70)
    for r in range(7):
        for x in range(-16, CW, 24):
            rect(s, (90, 160, 230), x + (r % 2) * 12 + (t * 18 % 24), 116 + r * 9 + math.sin(t * 2 + x) * 1, 10, 1)

    def raft(x, y, c, body, hat):
        for dx in (-20, -6, 8, 22):
            circ(s, (160, 64, 28), x + dx, y + 3, 5)
        rect(s, c, x - 28, y - 3, 58, 5)
        rect(s, shade(c, .7), x - 28, y + 1, 58, 2)
        rect(s, body, x - 4, y - 15, 8, 12)
        circ(s, (255, 214, 176), x, y - 19, 4)
        rect(s, hat, x - 5, y - 24, 10, 3)
    ph = (t % 3) / 3
    bob = math.sin(t * 2) * 1.5
    raft(58, 110 + bob, (200, 150, 80), (60, 110, 255), (30, 40, 120))
    shake = math.sin(t * 40) * 2 if .55 <= ph < .7 else 0
    raft(252 + shake, 110 - bob, (190, 130, 70), (220, 60, 50), (140, 20, 20))
    ang = -.8 + .2 * math.sin(t)
    line(s, (50, 50, 60), (64, 96 + bob), (64 + math.cos(ang) * 16, 96 + bob + math.sin(ang) * 16), 4)
    if ph < .55:
        u = ph / .55
        bx, by = 78 + u * 160, 94 - 70 * 4 * u * (1 - u)
        circ(s, (30, 30, 36), bx, by, 3)
    elif ph < .72:
        k = (ph - .55) / .17
        circ(s, (255, 200, 60), 246, 98, 6 + k * 14)
        circ(s, (255, 90, 30), 246, 98, (6 + k * 14) * .6)
        circ(s, WHITE, 246, 98, (1 - k) * 6)
    for k in range(3):
        gx = (k * 120 - t * 20) % 360 - 20
        gy = 40 + k * 10 + math.sin(t * 3 + k) * 3
        line(s, (255, 255, 255), (gx - 5, gy - 2), (gx, gy), 1)
        line(s, (255, 255, 255), (gx, gy), (gx + 5, gy - 2), 1)


def scene_electric(s, t):
    sky(s, (8, 8, 36), (50, 26, 90))
    for i in range(34):
        if (int(t * 2) + i) % 3:
            s.set_at(((i * 37) % CW, (i * 53) % 90), WHITE)
    circ(s, (240, 232, 186), 262, 26, 11)
    for layer, (sp, col, hmin) in enumerate(((10, (26, 22, 62), 40), (26, (40, 30, 84), 56))):
        for i in range(14):
            bx = (i * 34 - t * sp) % (14 * 34) - 34
            h = hmin + ((i * 47 + layer * 13) % 46)
            rect(s, col, bx, 150 - h, 30, h)
            for wy in range(150 - h + 6, 146, 10):
                for wx in (bx + 5, bx + 17):
                    if (i + wy // 10 + int(t)) % 3 == 0:
                        rect(s, YEL, wx, wy, 4, 5)
    rect(s, (52, 52, 76), 0, 150, CW, 30)
    for x in range(-24, CW, 24):
        rect(s, (80, 80, 110), x + (-t * 90) % 24, 164, 12, 2)
    hx, hy = 70, 150
    st = int(t * 10) % 2
    rect(s, (50, 90, 220), hx - 5, hy - 22, 10, 12)
    rect(s, YEL, hx - 5, hy - 16, 10, 2)
    rect(s, (50, 90, 220), hx - 4 + st * 2, hy - 10, 4, 10)
    rect(s, (50, 90, 220), hx + 1 - st * 2, hy - 10, 4, 10)
    circ(s, (255, 214, 176), hx, hy - 27, 5)
    poly(s, YEL, [(hx - 5, hy - 30), (hx + 5, hy - 30), (hx, hy - 40)])
    rnd = random.Random(int(t * 18))
    for _ in range(5):
        a = rnd.uniform(0, 6.28)
        x0, y0 = hx + math.cos(a) * 9, hy - 16 + math.sin(a) * 14
        line(s, (170, 240, 255), (x0, y0), (x0 + rnd.uniform(-7, 7), y0 + rnd.uniform(-7, 7)), 1)
    tt = t % 3.0
    ex = 300 - tt * 80
    if tt < 1.4:
        rect(s, (150, 150, 170), ex - 6, 128, 12, 16)
        rect(s, RED, ex - 4, 132, 3, 3)
        rect(s, (110, 110, 130), ex - 5, 144, 4, 6)
        rect(s, (110, 110, 130), ex + 1, 144, 4, 6)
    if 1.1 <= tt < 1.45:
        pts = [(hx + 10, hy - 18)]
        for i in range(1, 9):
            pts.append((hx + 10 + (ex - hx - 10) * i / 8, hy - 18 + (rnd.uniform(-6, 6) if i < 8 else 8)))
        pygame.draw.lines(s, (255, 250, 150), False, [(int(x), int(y)) for x, y in pts], 2)
        pygame.draw.lines(s, WHITE, False, [(int(x), int(y)) for x, y in pts], 1)
    if 1.4 <= tt < 1.8:
        k = (tt - 1.4) / .4
        circ(s, (255, 240, 150), ex, 136, 6 + k * 16)
        circ(s, WHITE, ex, 136, (1 - k) * 8)


def scene_glorton(s, t):
    sky(s, (110, 196, 255), (255, 226, 170))
    for x in range(0, CW, 8):
        rect(s, (96, 190, 120), x, 128 - int(10 * math.sin(x * .03) + 6), 8, 60)
    for x, y, w, c in ((50, 132, 220, (150, 100, 60)), (22, 96, 66, (180, 120, 70)), (232, 96, 66, (180, 120, 70))):
        rect(s, c, x, y, w, 8)
        rect(s, (110, 220, 110), x, y, w, 3)

    def fighter(x, y, c, facing, punch, leaf):
        circ(s, shade(c, .7), x, y + 1, 10)
        circ(s, c, x, y, 9)
        circ(s, WHITE, x + facing * 3, y - 2, 3)
        circ(s, WHITE, x + facing * 7, y - 2, 3)
        rect(s, (20, 20, 40), x + facing * 4, y - 2, 2, 2)
        rect(s, (20, 20, 40), x + facing * 8, y - 2, 2, 2)
        circ(s, shade(c, 1.3), x + facing * (10 + punch * 9), y + 3, 4)
        if leaf:
            poly(s, (60, 180, 70), [(x, y - 9), (x + 6, y - 14), (x + 3, y - 8)])
        rect(s, shade(c, .6), x - 6, y + 9, 5, 3)
        rect(s, shade(c, .6), x + 2, y + 9, 5, 3)
    p = (t % 1.6) / 1.6
    punch = max(0, math.sin(p * math.pi * 2)) if p < .5 else 0
    ax, bx = 140 + 34 * math.sin(t * 1.4), 200 - 34 * math.sin(t * 1.4 + .5)
    jump = abs(math.sin(t * 2.2)) * 14
    fighter(ax, 122 - jump, (232, 56, 52), 1, punch, True)
    fighter(bx, 122 - jump * .6, (70, 90, 220), -1, punch * .8, False)
    if .15 < p < .35:
        mx = (ax + bx) / 2
        for k in range(6):
            a = k * 1.05 + t * 8
            line(s, YEL, (mx, 112), (mx + math.cos(a) * 12, 112 + math.sin(a) * 12), 2)
    text(s, f"{int(20 + (t * 5) % 70)}%", 40, 150, WHITE, 2, shadow=BLACK)
    text(s, f"{int(10 + (t * 4) % 60)}%", 220, 150, WHITE, 2, shadow=BLACK)


def _ice_layout():
    rnd = random.Random(8)
    blocks = {(c, r) for c in range(20) for r in range(11) if c in (0, 19) or r in (0, 10)}
    for _ in range(26):
        blocks.add((rnd.randint(2, 17), rnd.randint(2, 8)))
    for c in range(3, 17):
        blocks.discard((c, 2))
        blocks.discard((c, 8))
    for c in (2, 17):
        for r in range(2, 9):
            blocks.discard((c, r))
    return blocks


def scene_icecream(s, t):
    s.fill((206, 232, 250))
    for x in range(0, CW, 16):
        rect(s, (190, 220, 242), x, 0, 1, CH)
    for y in range(0, CH, 16):
        rect(s, (190, 220, 242), 0, y, CW, 1)
    for c, r in cached("ice", _ice_layout):
        rect(s, (126, 186, 236), c * 16, r * 16, 16, 16)
        rect(s, (206, 238, 255), c * 16 + 1, r * 16 + 1, 14, 3)
        rect(s, (88, 148, 206), c * 16 + 1, r * 16 + 12, 14, 3)
    path = [(40, 40), (280, 40), (280, 136), (40, 136)]
    per = 2 * (240 + 96)
    d = (t * 44) % per
    segs = [(path[i], path[(i + 1) % 4], math.dist(path[i], path[(i + 1) % 4])) for i in range(4)]
    px, py, acc = path[0][0], path[0][1], 0
    for a, b, L in segs:
        if d <= acc + L:
            k = (d - acc) / L
            px, py = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
            break
        acc += L
    for i, (fx, fy, kind) in enumerate(((100, 40, 0), (200, 40, 1), (280, 90, 0), (200, 136, 1), (96, 136, 0))):
        fd = [0, 160, 288, 340, 420][i]
        if fd > d or d > per - 20 and False:
            if kind == 0:
                circ(s, (220, 40, 50), fx, fy, 5)
                rect(s, (60, 160, 60), fx, fy - 8, 2, 4)
            else:
                circ(s, (255, 220, 50), fx, fy, 5)
                circ(s, (255, 244, 130), fx - 1, fy - 1, 2)
    for k, (c0, sp) in enumerate(((80, 5.0), (200, 4.0))):
        ex = c0 + tri(t / sp + k * .3) * 90
        ey = 88 + k * 8
        circ(s, (90, 200, 90) if k == 0 else (250, 150, 50), ex, ey, 7)
        rect(s, WHITE, ex - 4, ey - 3, 3, 3)
        rect(s, WHITE, ex + 1, ey - 3, 3, 3)
        rect(s, BLACK, ex - 3, ey - 2, 1, 2)
        rect(s, BLACK, ex + 2, ey - 2, 1, 2)
    poly(s, (226, 176, 96), [(px - 5, py), (px + 5, py), (px, py + 11)])
    circ(s, (255, 176, 200), px, py - 2, 7)
    rect(s, BLACK, px - 3, py - 4, 2, 2)
    rect(s, BLACK, px + 2, py - 4, 2, 2)
    rect(s, (200, 60, 90), px - 2, py, 4, 1)


_PATH = [(-10, 40), (250, 40), (250, 100), (70, 100), (70, 150), (330, 150)]


def _path_pos(d):
    for a, b in zip(_PATH, _PATH[1:]):
        L = math.dist(a, b)
        if d <= L:
            k = d / L
            return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        d -= L
    return _PATH[-1]


def scene_bloons(s, t):
    s.fill((100, 194, 72))
    rnd = random.Random(2)
    for _ in range(70):
        rect(s, (88, 178, 62), rnd.randrange(CW), rnd.randrange(CH), 3, 2)
    pygame.draw.lines(s, (196, 152, 90), False, _PATH, 16)
    pygame.draw.lines(s, (214, 172, 108), False, _PATH, 12)
    towers = ((150, 72), (160, 126), (30, 126), (292, 72))
    for tx, ty in towers:
        circ(s, (86, 170, 64), tx, ty, 46, 1)
    cols = (RED, BLU, GRN, YEL, PINK)
    r2 = random.Random(5)
    for i in range(30):
        spawn, pop, c = i * .5, r2.uniform(110, 560), cols[i % 5]
        d = (t - spawn) * 50
        if d <= 0:
            continue
        x, y = _path_pos(min(d, pop))
        near = min(towers, key=lambda q: math.dist(q, (x, y)))
        if d < pop:
            circ(s, c, x, y - 4, 6)
            rect(s, shade(c, 1.4), x - 2, y - 7, 2, 2)
            rect(s, shade(c, .6), x - 1, y + 2, 2, 2)
            if pop - 14 < d:
                k = (d - (pop - 14)) / 14
                line(s, (60, 40, 20), (near[0] + (x - near[0]) * k, near[1] + (y - near[1]) * k),
                     (near[0] + (x - near[0]) * (k + .1), near[1] + (y - near[1]) * (k + .1)), 2)
        elif d < pop + 12:
            k = (d - pop) / 12
            for a in range(8):
                line(s, WHITE, (x + math.cos(a) * 3, y + math.sin(a) * 3), (x + math.cos(a) * (4 + k * 8), y + math.sin(a) * (4 + k * 8)), 1)
    for tx, ty in towers:
        circ(s, (110, 70, 30), tx, ty, 8)
        circ(s, (214, 168, 110), tx, ty + 2, 5)
        rect(s, BLACK, tx - 3, ty - 3, 2, 2)
        rect(s, BLACK, tx + 2, ty - 3, 2, 2)


SCENES = [("Fireboy & Watergirl", scene_fbwg), ("Papa's Pizzeria", scene_pizza),
          ("The Fancy Pants Adventure", scene_pants), ("Raft Wars", scene_raft),
          ("Electric Man", scene_electric), ("The Fight for Glorton", scene_glorton),
          ("Bad Ice-Cream", scene_icecream), ("Bloons Tower Defense", scene_bloons)]


class Backdrop:
    """Cycles through the demo scenes (and any images in ./backgrounds) every 15 seconds."""

    def __init__(self):
        self.imgs = []
        try:
            for f in sorted(os.listdir(BG_DIR)):
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp")):
                    self.imgs.append((os.path.splitext(f)[0], pygame.image.load(os.path.join(BG_DIR, f))))
        except (OSError, pygame.error):
            pass
        self.n = len(SCENES) + len(self.imgs)
        self.offset = random.randrange(self.n) * SCENE_TIME

    def draw(self, s, T):
        T += self.offset
        idx, t = int(T // SCENE_TIME) % self.n, T % SCENE_TIME
        if idx < len(SCENES):
            name, fn = SCENES[idx]
            fn(s, t)
        else:
            name, img = self.imgs[idx - len(SCENES)]
            z = 1 + .12 * t / SCENE_TIME
            w, h = int(CW * z), int(CH * z)
            big = pygame.transform.scale(img, (w, h))
            s.blit(big, (-(w - CW) // 2, -(h - CH) // 2))
        if t < .5:  # channel-change static
            rnd = random.Random(int(t * 60))
            for _ in range(16):
                g = rnd.randint(40, 230)
                rect(s, (g, g, g), 0, rnd.randrange(CH), CW, rnd.randint(1, 7))
        return name


# =====================================================================
# Settings (saved to flashback_settings.json)
# =====================================================================
DEFAULT_GLOBAL = dict(background=1, menu_sound=1, scanlines=1, fullscreen=0)
DEFAULT_GAME = dict(pixel=1, scanlines=0, fps=0, mute=0, fullscreen=0)
OPT_GLOBAL = [("background", "Background demos", ["Off", "On"]), ("menu_sound", "Menu sounds", ["Off", "On"]),
              ("scanlines", "Menu CRT lines", ["Off", "On"]), ("fullscreen", "Fullscreen", ["Off", "On"])]
OPT_GAME = [("pixel", "Pixel filter", ["Off", "Light", "Medium", "Chunky"]), ("scanlines", "CRT scanlines", ["Off", "On"]),
            ("fps", "FPS limit", ["Default", "30", "60"]), ("mute", "Mute game audio", ["Off", "On"]),
            ("fullscreen", "Fullscreen", ["Off", "On"])]
PIXEL_K = (1, 2, 3, 4)


class Settings:
    def __init__(self):
        self.data = {"global": dict(DEFAULT_GLOBAL), "games": {}}
        try:
            with open(SETTINGS_FILE) as f:
                d = json.load(f)
            self.data["global"].update({k: v for k, v in d.get("global", {}).items() if k in DEFAULT_GLOBAL})
            for gid, vals in d.get("games", {}).items():
                self.data["games"][gid] = {**DEFAULT_GAME, **{k: v for k, v in vals.items() if k in DEFAULT_GAME}}
        except (OSError, ValueError, AttributeError):
            pass

    def g(self):
        return self.data["global"]

    def game(self, gid):
        return self.data["games"].setdefault(gid, dict(DEFAULT_GAME))

    def save(self):
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump(self.data, f, indent=2)
        except OSError:
            pass


# =====================================================================
# Runs a game from the outside: pixel filter, CRT lines, FPS cap, fullscreen
# =====================================================================
class Shim:
    def __init__(self, st):
        self.st, self.k = st, PIXEL_K[st["pixel"]]
        self.real = self.virt = self.scan = None
        self.used = False
        self.o = {}

    def install(self):
        d = pygame.display
        self.o = dict(set_mode=d.set_mode, flip=d.flip, update=d.update, get_surface=d.get_surface,
                      clock=pygame.time.Clock)
        d.set_mode, d.flip, d.update, d.get_surface = self.set_mode, self.flip, self.update, self.get_surface
        cap = (0, 30, 60)[self.st["fps"]]
        if cap:
            real_clock = self.o["clock"]

            class CappedClock:
                def __init__(self):
                    self._c = real_clock()

                def tick(self, fps=0):
                    return self._c.tick(min(fps, cap) if fps else cap)

                def tick_busy_loop(self, fps=0):
                    return self._c.tick_busy_loop(min(fps, cap) if fps else cap)

                def __getattr__(self, n):
                    return getattr(self._c, n)
            pygame.time.Clock = CappedClock

    def remove(self):
        d = pygame.display
        d.set_mode, d.flip, d.update, d.get_surface = (self.o[k] for k in ("set_mode", "flip", "update", "get_surface"))
        pygame.time.Clock = self.o["clock"]

    def set_mode(self, size=(0, 0), flags=0, *a, **kw):
        if self.st["fullscreen"]:
            flags = (flags & ~pygame.FULLSCREEN) | pygame.SCALED | pygame.FULLSCREEN
        real = self.o["set_mode"](size, flags, *a, **kw)
        if flags & pygame.OPENGL:
            self.real = self.virt = None
            return real
        self.real, self.scan = real, None
        self.virt = pygame.Surface(real.get_size()).convert(real)
        return self.virt

    def flip(self):
        self.used = True
        v, r = self.virt, self.real
        if v is None or r is None:
            return self.o["flip"]()
        w, h = r.get_size()
        if self.k > 1:
            small = pygame.transform.smoothscale(v, (max(1, w // self.k), max(1, h // self.k)))
            pygame.transform.scale(small, (w, h), r)
        else:
            r.blit(v, (0, 0))
        if self.st["scanlines"]:
            if self.scan is None:
                self.scan = pygame.Surface((w, h), pygame.SRCALPHA)
                for y in range(0, h, 3):
                    self.scan.fill((0, 0, 0, 55), (0, y, w, 1))
            r.blit(self.scan, (0, 0))
        self.o["flip"]()

    def update(self, *a, **k):
        self.flip()

    def get_surface(self):
        return self.virt if self.virt is not None else self.o["get_surface"]()


def find_entry(mod, wanted):
    def callable_ok(f):
        if not inspect.isfunction(f) or f.__module__ != mod.__name__:
            return False
        return all(p.default is not p.empty or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
                   for p in inspect.signature(f).parameters.values())
    if wanted:
        return getattr(mod, wanted, None)
    for n in ENTRY_NAMES:
        f = getattr(mod, n, None)
        if callable_ok(f):
            return f
    funcs = [f for _, f in inspect.getmembers(mod, inspect.isfunction) if callable_ok(f)]
    return funcs[0] if len(funcs) == 1 else None


# =====================================================================
# The app
# =====================================================================
def make_beep(f0, f1, dur, vol=.22):
    n = int(22050 * dur)
    data = array("h", [int(vol * 32767 * (1 if (i * (f0 + (f1 - f0) * i / (2 * n)) / 22050) % 1 < .5 else -1) * (1 - i / n))
                       for i in range(n)])
    return pygame.mixer.Sound(buffer=data.tobytes())


class App:
    def __init__(self):
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        self.cfg = Settings()
        self.clock = pygame.time.Clock()
        self.t = self.t_state = 0.0
        self.state, self.sel, self.gsel, self.page = "title", 0, 0, None
        self.hits, self.snds = [], {}
        self.err_title, self.err_lines = "", []
        self.stars = [[random.uniform(0, CW), random.uniform(0, CH), random.choice((.4, .8, 1.4))] for _ in range(46)]
        self.confetti = [[random.uniform(0, CW), random.uniform(0, CH), random.choice(RAINBOW), random.uniform(8, 22)] for _ in range(18)]
        self.setup_display()
        self.back = Backdrop()
        self.dims = {}

    # ---------- display / audio ----------
    def setup_display(self):
        full = self.cfg.g()["fullscreen"]
        flags = pygame.SCALED | (pygame.FULLSCREEN if full else 0)
        try:
            self.screen = pygame.display.set_mode((CW, CH), flags)
            self.scaled = True
        except pygame.error:
            self.screen = pygame.display.set_mode((CW * SC, CH * SC))
            self.scaled = False
        pygame.display.set_caption("Flashback Arcade - by SM")
        self.canvas = self.screen if self.scaled else pygame.Surface((CW, CH))
        self.scan = pygame.Surface((CW, CH), pygame.SRCALPHA)
        for y in range(0, CH, 2):
            self.scan.fill((0, 0, 0, 38), (0, y, CW, 1))
        self.snds = {}
        try:
            if pygame.mixer.get_init() and pygame.mixer.get_init()[1:] == (-16, 1) and pygame.mixer.get_init()[0] == 22050:
                self.snds = dict(move=make_beep(880, 880, .04), ok=make_beep(520, 1040, .1), back=make_beep(520, 300, .08),
                                 start=make_beep(300, 1200, .3, .26), err=make_beep(200, 90, .3))
        except pygame.error:
            self.snds = {}

    def beep(self, name):
        if self.cfg.g()["menu_sound"] and name in self.snds:
            self.snds[name].play()

    def go(self, state, page=None):
        self.state, self.page, self.sel, self.t_state = state, page, 0, 0.0

    # ---------- running games ----------
    def run_game(self, g):
        path = os.path.join(HERE, g["file"])
        st = self.cfg.game(g["id"])
        err, shim, old_cwd = None, Shim(st), os.getcwd()
        old_audio = os.environ.get("SDL_AUDIODRIVER")
        self.beep("start")
        pygame.mixer.quit()
        if st["mute"]:
            os.environ["SDL_AUDIODRIVER"] = "dummy"
        pygame.display.quit()
        modname = "fb_" + g["id"]
        shim.install()
        try:
            if not os.path.exists(path):
                raise FileNotFoundError(f"{g['file']} was not found next to main.py")
            os.chdir(HERE)
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            spec = importlib.util.spec_from_file_location(modname, path)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[modname] = mod
            spec.loader.exec_module(mod)
            if not shim.used:  # the file didn't run itself on import, so call its main function
                fn = find_entry(mod, g.get("entry"))
                if fn:
                    fn()
                else:
                    runpy.run_path(path, run_name="__main__")
                    if not shim.used:
                        names = [n for n, f in inspect.getmembers(mod, inspect.isfunction) if f.__module__ == modname]
                        raise RuntimeError("Could not find the main function in " + g["file"] + ". Functions found: "
                                           + (", ".join(names) or "none") + ". Set entry=\"name\" for this game in GAMES.")
        except SystemExit:
            pass
        except BaseException as e:  # a crashing game must not take the launcher down
            if isinstance(e, KeyboardInterrupt):
                raise
            err = traceback.format_exc()
            print(err, file=sys.stderr)
        finally:
            shim.remove()
            os.chdir(old_cwd)
            sys.modules.pop(modname, None)
            if old_audio is None:
                os.environ.pop("SDL_AUDIODRIVER", None)
            else:
                os.environ["SDL_AUDIODRIVER"] = old_audio
            try:
                pygame.quit()
            except pygame.error:
                pass
            pygame.mixer.pre_init(22050, -16, 1, 512)
            pygame.init()
            self.setup_display()
            self.clock = pygame.time.Clock()
            pygame.event.clear()
        if err:
            lines = [ln for ln in err.strip().splitlines() if ln.strip()]
            self.err_title = g["title"]
            self.err_lines = [x for ln in lines[-7:] for x in wrap_chars(ln.strip(), 50)][-10:]
            self.beep("err")
            self.go("error")
        else:
            self.go("select")

    # ---------- input ----------
    def pt(self, pos):
        return pos if self.scaled else (pos[0] // SC, pos[1] // SC)

    def on_event(self, e):
        if e.type == pygame.QUIT:
            raise SystemExit
        if e.type == pygame.KEYDOWN:
            self.on_key(e.key)
        elif e.type == pygame.MOUSEMOTION:
            p = self.pt(e.pos)
            for i, (r, a) in enumerate(self.hits):
                if r.collidepoint(p):
                    if self.state == "select" and a.startswith("game:"):
                        self.gsel = int(a[5:])
                    elif self.state != "select" and self.sel != i:
                        self.sel = i
                        self.beep("move")
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            p = self.pt(e.pos)
            for r, a in reversed(self.hits):
                if r.collidepoint(p):
                    self.act(a)
                    break

    def on_key(self, k):
        st, n = self.state, len(self.hits)
        up, dn = k in (pygame.K_UP, pygame.K_w), k in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB)
        lf, rt = k in (pygame.K_LEFT, pygame.K_a), k in (pygame.K_RIGHT, pygame.K_d)
        go = k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER)
        if st == "select":
            if lf or rt or up or dn:
                d = -1 if lf else 1 if rt else -2 if up else 2
                self.gsel = max(0, min(len(GAMES) - 1, self.gsel + d))
                self.beep("move")
            elif go:
                self.act("launch")
            elif k == pygame.K_o:
                self.act(f"gear:{self.gsel}")
            elif k == pygame.K_ESCAPE:
                self.act("back")
        elif st == "error":
            self.act("back")
        elif k == pygame.K_ESCAPE:
            self.act("back")
        elif n:
            if up:
                self.sel = (self.sel - 1) % n
                self.beep("move")
            elif dn:
                self.sel = (self.sel + 1) % n
                self.beep("move")
            elif (lf or rt) and st == "settings":
                a = self.hits[min(self.sel, n - 1)][1]
                if a.startswith("opt:"):
                    self.cycle(a[4:], 1 if rt else -1)
            elif go:
                self.act(self.hits[min(self.sel, n - 1)][1])

    def opts(self):
        return OPT_GLOBAL if self.page == "global" else OPT_GAME

    def values(self):
        return self.cfg.g() if self.page == "global" else self.cfg.game(GAMES[self.page]["id"])

    def cycle(self, key, step=1):
        for k, _, ch in self.opts():
            if k == key:
                vals = self.values()
                vals[k] = (vals[k] + step) % len(ch)
                if self.page == "global" and k == "fullscreen":
                    self.setup_display()
                self.beep("ok")
                self.cfg.save()

    def act(self, a):
        if a == "quit":
            raise SystemExit
        if a == "play":
            self.beep("ok")
            self.go("select")
        elif a == "settings":
            self.beep("ok")
            self.go("settings", "global")
        elif a == "back":
            self.beep("back")
            if self.state == "settings" and self.page != "global":
                self.go("select")
            else:
                self.go("title")
        elif a == "launch":
            self.run_game(GAMES[self.gsel])
        elif a.startswith("game:"):
            self.gsel = int(a[5:])
            self.run_game(GAMES[self.gsel])
        elif a.startswith("gear:"):
            self.gsel = int(a[5:])
            self.beep("ok")
            self.go("settings", self.gsel)
        elif a.startswith("opt:"):
            self.cycle(a[4:])
        elif a == "reset":
            if self.page == "global":
                self.cfg.data["global"] = dict(DEFAULT_GLOBAL)
                self.setup_display()
            else:
                self.cfg.data["games"][GAMES[self.page]["id"]] = dict(DEFAULT_GAME)
            self.cfg.save()
            self.beep("back")

    # ---------- drawing ----------
    def dim(self, s, alpha):
        d = self.dims.get(alpha)
        if d is None:
            d = self.dims[alpha] = pygame.Surface((CW, CH), pygame.SRCALPHA)
            d.fill((8, 6, 24, alpha))
        s.blit(d, (0, 0))

    def draw_bg(self, s, alpha):
        if self.cfg.g()["background"]:
            name = self.back.draw(s, self.t)
            self.dim(s, alpha)
            rect(s, (8, 6, 24), 0, CH - 11, twidth("DEMO LOOP: " + name) + 8, 11)
            text(s, "DEMO LOOP: " + name, 4, CH - 9, (190, 190, 220))
        else:
            s.fill(BLACK)
        for st in self.stars:
            st[1] = (st[1] + st[2] * .3) % CH
            s.set_at((int(st[0]), int(st[1])), WHITE if st[2] > .8 else GREY)

    def button(self, s, label, action, y, i, w=110):
        r = pygame.Rect(CW // 2 - w // 2, y, w, 15)
        self.hits.append((r, action))
        hot = i == self.sel
        rect(s, (30, 26, 70) if hot else (16, 14, 40), r.x, r.y, r.w, r.h)
        pygame.draw.rect(s, YEL if hot else (70, 70, 130), r, 1)
        text(s, label, CW // 2, y + 4, YEL if hot else WHITE, 1, center=True)
        if hot and int(self.t * 4) % 2:
            text(s, ">", r.x + 6, y + 4, YEL)
            text(s, "<", r.right - 11, y + 4, YEL)

    def draw_title(self, s):
        self.draw_bg(s, 70)
        for c in self.confetti:
            c[1] = (c[1] + c[3] * .016) % CH
            rect(s, c[2], c[0], c[1], 2, 2)
        t = self.t_state
        for li, (word, y0, off) in enumerate((("FLASHBACK", 18, 0), ("ARCADE", 56, 3))):
            x0 = CW // 2 - twidth(word, 4) // 2
            for i, ch in enumerate(word):
                k = min(1.0, max(0.0, (t - i * .07 - li * .3) / .45))
                y = y0 - (1 - k * k) * 90 + math.sin(self.t * 3 + i * .7) * 3 * k
                col = RAINBOW[(i + off + int(self.t * 5)) % len(RAINBOW)]
                text(s, ch, x0 + i * 24, y, col, 4, shadow=BLACK)
        pulse = YEL if int(self.t * 3) % 2 else PINK
        text(s, "MADE BY SM", CW // 2, 95, pulse, 1, shadow=BLACK, center=True)
        for i, (lab, act) in enumerate((("PLAY GAMES", "play"), ("SETTINGS", "settings"), ("QUIT", "quit"))):
            self.button(s, lab, act, 108 + i * 19, i)
        text(s, "ARROWS + ENTER OR MOUSE", CW // 2, CH - 9, (150, 150, 190), 1, center=True)

    def icon(self, s, gid, x, y):
        t = self.t
        rect(s, (24, 22, 56), x, y, 40, 40)
        if gid == "deadyard":
            rect(s, (110, 172, 80), x + 8, y + 8, 24, 24)
            rect(s, (90, 140, 66), x + 8, y + 26, 24, 6)
            for ex in (x + 12, x + 24):
                rect(s, RED if int(t * 3) % 4 else (255, 160, 60), ex, y + 14, 5, 5)
            rect(s, (40, 30, 30), x + 14, y + 25, 12, 2)
        elif gid == "iron_boxing":
            b = int(math.sin(t * 6) * 3)
            circ(s, RED, x + 22 + b, y + 22, 11)
            circ(s, (255, 120, 110), x + 19 + b, y + 18, 4)
            rect(s, WHITE, x + 6 + b, y + 17, 8, 12)
            rect(s, (120, 20, 20), x + 6 + b, y + 26, 8, 3)
        elif gid == "stealballrun":
            circ(s, ORG, x + 26, y + 18 - abs(int(math.sin(t * 5) * 6)), 8)
            line(s, WHITE, (x + 20, y + 18), (x + 32, y + 18), 1)
            for k, sg in enumerate((-1, 1)):
                a = math.sin(t * 10 + k * 3.14) * 5
                line(s, GRN, (x + 14, y + 28), (x + 14 + a, y + 36), 3)
            rect(s, GRN, x + 11, y + 18, 7, 11)
        else:
            rect(s, (110, 110, 140), x + 5, y + 12, 30, 16)
            rect(s, WHITE, x + 10, y + 19, 8, 2)
            rect(s, WHITE, x + 13, y + 16, 2, 8)
            circ(s, RED, x + 26, y + 22, 2)
            circ(s, GRN, x + 30, y + 18, 2)

    def draw_select(self, s):
        self.draw_bg(s, 120)
        text(s, "SELECT GAME", CW // 2, 8, YEL, 2, shadow=BLACK, center=True)
        cols, cw, chh = 2, 150, 60
        rows = (len(GAMES) + cols - 1) // cols
        top = min(max(0, self.gsel // cols - 1), max(0, rows - 2))
        for i, g in enumerate(GAMES):
            r, c = i // cols - top, i % cols
            if not 0 <= r < 2:
                continue
            x, y = 7 + c * 156, 30 + r * 66
            hot = i == self.gsel
            rect(s, (26, 22, 62) if hot else (14, 12, 36), x, y, cw, chh)
            pygame.draw.rect(s, (YEL if int(self.t * 4) % 2 else ORG) if hot else (66, 66, 120), (x, y, cw, chh), 2)
            self.icon(s, g["id"], x + 6, y + 10)
            text(s, g["title"], x + 52, y + 8, YEL if hot else WHITE, 1)
            for j, ln in enumerate(wrap_chars(g["blurb"], 16)[:3]):
                text(s, ln, x + 52, y + 21 + j * 9, (170, 170, 210))
            if not os.path.exists(os.path.join(HERE, g["file"])):
                text(s, "FILE MISSING", x + 52, y + 48, RED)
            elif hot:
                text(s, "ENTER: PLAY", x + 52, y + 48, GRN)
            self.hits.append((pygame.Rect(x, y, cw, chh), f"game:{i}"))
            gr = pygame.Rect(x + cw - 14, y + 3, 11, 11)
            rect(s, (50, 50, 100), gr.x, gr.y, 11, 11)
            text(s, "*", gr.x + 3, gr.y + 2, WHITE)
            self.hits.append((gr, f"gear:{i}"))
        text(s, "ENTER PLAY   O OR * SETTINGS   ESC BACK", CW // 2, CH - 21, (190, 190, 230), 1, center=True)

    def draw_settings(self, s):
        self.draw_bg(s, 150)
        gl = self.page == "global"
        title = "SETTINGS" if gl else GAMES[self.page]["title"] + " SETTINGS"
        text(s, title, CW // 2, 10, YEL, 2 if len(title) < 18 else 1, shadow=BLACK, center=True)
        if not gl:
            text(s, "APPLIED FROM OUTSIDE THE GAME", CW // 2, 30, (150, 150, 200), 1, center=True)
        vals = self.values()
        rows = [(lab, ch[vals[k]], f"opt:{k}") for k, lab, ch in self.opts()]
        rows += [("Reset to defaults", "", "reset"), ("Back", "", "back")]
        for i, (lab, val, act) in enumerate(rows):
            y = 42 + i * 17
            r = pygame.Rect(36, y, 248, 15)
            self.hits.append((r, act))
            hot = i == self.sel
            rect(s, (30, 26, 70) if hot else (16, 14, 40), r.x, r.y, r.w, r.h)
            pygame.draw.rect(s, YEL if hot else (70, 70, 130), r, 1)
            text(s, lab, r.x + 8, y + 4, YEL if hot else WHITE)
            if val:
                text(s, "< " + val + " >" if hot else val, r.right - 8, y + 4, GRN, right=True)
        text(s, "LEFT/RIGHT OR CLICK TO CHANGE", CW // 2, CH - 10, (150, 150, 190), 1, center=True)

    def draw_error(self, s):
        s.fill((30, 8, 12))
        text(s, "OH NO!", CW // 2, 14, RED, 3, shadow=BLACK, center=True)
        text(s, self.err_title + " CRASHED", CW // 2, 44, WHITE, 1, center=True)
        for i, ln in enumerate(self.err_lines):
            text(s, ln, 12, 60 + i * 9, (255, 190, 190))
        text(s, "PRESS ANY KEY TO GO BACK", CW // 2, CH - 12, YEL, 1, center=True)

    def draw(self):
        s = self.canvas
        self.hits = []
        {"title": self.draw_title, "select": self.draw_select, "settings": self.draw_settings,
         "error": self.draw_error}[self.state](s)
        if self.cfg.g()["scanlines"] and self.state != "error":
            s.blit(self.scan, (0, 0))
        if not self.scaled:
            pygame.transform.scale(self.canvas, (CW * SC, CH * SC), self.screen)
        pygame.display.flip()

    def run(self):
        try:
            while True:
                dt = min(self.clock.tick(60) / 1000, .05)
                self.t += dt
                self.t_state += dt
                for e in pygame.event.get():
                    self.on_event(e)
                self.draw()
        except SystemExit:
            pass
        finally:
            self.cfg.save()
            pygame.quit()


def main():
    App().run()


if __name__ == "__main__":
    main()