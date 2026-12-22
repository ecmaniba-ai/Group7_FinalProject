

"""Deadyard v6 - survive 10 rounds, then beat the Warden (pygame).

Install:  pip install pygame-ce
Run:      python deadyard.py

WASD/arrows move, mouse aims, hold left click to shoot.
Q plants TNT, E throws a stun grenade at the mouse, F places a barricade.
Esc pauses, F3 toggles the FPS counter, F11 fullscreen.
Settings are saved next to this file in deadyard_settings.json.
Sounds are synthesised in code (no audio files); the first run builds them
and caches them in deadyard_sfx.cache.
"""
import json
import math
import os
import pickle
import random
import sys
from array import array

import pygame

W, H = 1100, 700
A = 900
PAD = 40
FPS = 60
BREAK_TIME = 4.0
GUN_SCALE = 0.9
FINAL_ROUND = 10
BOSS_HP = 1900
BOSS_SLAM = 125
DIFF = dict(zhp=1.0, zdmg=1.0, spd=1.0, count=1.0, boss=1.0, heal=.3, ptime=1.0, inv=(0, 1, 2))

BG = (12, 14, 16)
FLOOR_A = (50, 55, 51)
FLOOR_B = (45, 50, 46)
INK = (236, 232, 220)
DIM = (176, 174, 164)
BLOOD = (200, 52, 40)
SICK = (143, 191, 77)
WALL = (96, 86, 76)
SHADOW = (24, 27, 25)
SKIN = (226, 188, 146)
PURPLE = (190, 90, 220)

GUNS = {
    "pistol": dict(name="Pistol", dmg=14, delay=.28, pellets=1, spread=.03, speed=1150, life=.9,
                   pierce=0, knock=190, recoil=30, ammo=None, color=(205, 205, 205), blast=0,
                   length=22, grip=6, flash=9),
    "smg": dict(name="SMG", dmg=9, delay=.075, pellets=1, spread=.15, speed=1250, life=.8,
                pierce=0, knock=95, recoil=18, ammo=120, color=(240, 205, 80), blast=0,
                length=32, grip=9, flash=10),
    "shotgun": dict(name="Shotgun", dmg=11, delay=.72, pellets=7, spread=.55, speed=1100, life=.36,
                    pierce=0, knock=150, recoil=150, ammo=20, color=(232, 126, 60), blast=0,
                    length=44, grip=14, flash=16),
    "rifle": dict(name="Rifle", dmg=62, delay=.5, pellets=1, spread=.01, speed=1800, life=1.0,
                  pierce=2, knock=380, recoil=70, ammo=24, color=(110, 202, 232), blast=0,
                  length=48, grip=16, flash=13),
    "launcher": dict(name="Launcher", dmg=40, delay=1.0, pellets=1, spread=.02, speed=650, life=1.3,
                     pierce=0, knock=300, recoil=120, ammo=8, color=(226, 78, 78), blast=125,
                     length=46, grip=16, flash=18),
}
ITEMS = {  # name, colour, how many you get from a pickup, max you can carry, key
    "tnt": dict(name="TNT", color=(230, 70, 60), give=1, cap=4, key="Q"),
    "stun": dict(name="Stun grenade", color=(235, 235, 120), give=2, cap=6, key="E"),
    "barr": dict(name="Barricade", color=(180, 128, 74), give=2, cap=6, key="F"),
}
PICKUP_WEIGHTS = [("smg", 3), ("shotgun", 3), ("rifle", 2), ("launcher", 1), ("medkit", 2),
                  ("tnt", 2), ("stun", 3), ("barr", 3)]

TYPES = {
    "walker": dict(color=(98, 146, 76), s=1.0, hp=1.0, spd=1.0, dmg=10),
    "runner": dict(color=(184, 200, 70), s=0.8, hp=0.6, spd=1.9, dmg=8),
    "brute": dict(color=(128, 66, 66), s=1.5, hp=4.0, spd=0.7, dmg=22),
    "boss": dict(color=(112, 50, 128), s=2.2, hp=1.0, spd=1.0, dmg=30),
}


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def pick_color(kind):
    if kind == "medkit":
        return (120, 220, 120)
    return ITEMS[kind]["color"] if kind in ITEMS else GUNS[kind]["color"]


def pick_name(kind):
    if kind == "medkit":
        return "Medkit"
    return ITEMS[kind]["name"] if kind in ITEMS else GUNS[kind]["name"]


def wrap(font, text, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if font.size(t)[0] > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


# =====================================================================
# Sprites (drawn once, reused every frame)
# =====================================================================
def box_s(surf, sx, sy, w, d, h, color, z=0.0, edge=True):
    top_y = sy - d / 2 - z - h
    pygame.draw.rect(surf, shade(color, .55), (sx - w / 2, sy + d / 2 - z - h, w, h))
    pygame.draw.rect(surf, shade(color, .72), (sx - w / 2, sy - d / 2 - z - h, 3, h + d))
    pygame.draw.rect(surf, shade(color, 1.12), (sx - w / 2, top_y, w, d))
    if edge:
        pygame.draw.rect(surf, shade(color, 1.35), (sx - w / 2, top_y, w, d), 1)


def tint(surf, rgb):
    out = surf.copy()
    out.fill(rgb, special_flags=pygame.BLEND_RGB_ADD)
    return out


def build_gun(kind):
    K, oy = 4, 3
    L = GUNS[kind]["length"]
    s = pygame.Surface((L * K, 20 * K), pygame.SRCALPHA)
    DARK, MID, LIGHT = (32, 34, 38), (72, 76, 84), (140, 146, 158)
    WOOD, WOODD = (126, 82, 46), (86, 54, 30)
    acc = GUNS[kind]["color"]

    def R(x, y, w, h, c):
        pygame.draw.rect(s, c, (x * K, (y + oy) * K, w * K, h * K), border_radius=K)

    def P(pts, c):
        pygame.draw.polygon(s, c, [(x * K, (y + oy) * K) for x, y in pts])

    if kind == "pistol":
        P([(4, 9), (9, 9), (8, 16), (2, 16)], WOODD)
        R(3, 9, 12, 2, DARK); R(10, 10, 4, 3, DARK)
        R(3, 5, 17, 4, MID); R(3, 5, 17, 1, LIGHT)
        R(19, 6, 3, 2, DARK); R(3, 4, 2, 1, DARK); R(18, 4, 2, 1, DARK); R(8, 6, 4, 1, DARK)
    elif kind == "smg":
        R(0, 6, 6, 3, DARK); R(5, 5, 18, 5, MID); R(6, 4, 15, 1, LIGHT)
        R(23, 6, 8, 2.4, DARK); R(29, 5.4, 3, 3.6, MID)
        P([(6, 10), (10, 10), (9, 16), (5, 16)], DARK)
        R(11, 10, 4, 8, DARK); R(11, 12, 4, 1, acc); R(19, 10, 3, 4, DARK); R(14, 5, 4, 1, DARK)
    elif kind == "shotgun":
        P([(0, 6), (11, 5), (12, 10), (2, 13)], WOOD)
        P([(0, 6), (11, 5), (11, 6.5), (1, 7.5)], (160, 108, 62))
        R(11, 4, 9, 6, MID); R(11, 4, 9, 1, LIGHT)
        R(20, 5, 24, 2.2, DARK); R(20, 7.6, 18, 2, MID)
        R(24, 7, 10, 4, WOOD); R(24, 7, 10, 1, (160, 108, 62))
        R(41, 4.6, 3, 3.2, LIGHT); R(37, 7.4, 1.6, 2.4, acc); R(13, 10, 5, 3, DARK)
    elif kind == "rifle":
        P([(0, 5), (11, 4), (12, 10), (0, 12)], WOOD)
        R(11, 4, 14, 5, MID); R(11, 4, 14, 1, LIGHT); R(25, 5, 10, 4, WOODD)
        R(35, 6, 13, 2, DARK); R(46, 5.4, 2, 3.2, MID)
        R(14, 0.6, 12, 3, DARK); R(15, 3.4, 2, 1.6, MID); R(22, 3.4, 2, 1.6, MID)
        pygame.draw.circle(s, acc, (int(26 * K), int((2.1 + oy) * K)), int(1.6 * K))
        R(17, 9, 4, 6, DARK); R(15, 9, 3, 3, DARK)
    else:
        OLIVE = (84, 92, 62)
        P([(0, 1), (5, 3), (5, 11), (0, 13)], DARK)
        R(4, 3, 34, 8, OLIVE); R(5, 3.4, 32, 1.6, (126, 138, 96))
        R(10, 3, 2, 8, acc); R(30, 3, 2, 8, acc)
        P([(38, 2), (46, 0), (46, 14), (38, 12)], MID)
        R(44, 0.4, 2, 13, DARK); R(14, 11, 4, 6, DARK); R(26, 11, 3, 4, DARK); R(19, 1, 6, 2, DARK)
    return pygame.transform.smoothscale(s, (int(L * GUN_SCALE), int(20 * GUN_SCALE)))


def build_medkit():
    s = pygame.Surface((40, 34), pygame.SRCALPHA)
    pygame.draw.rect(s, (170, 170, 164), (2, 8, 36, 24), border_radius=4)
    pygame.draw.rect(s, (238, 238, 232), (2, 4, 36, 24), border_radius=4)
    pygame.draw.rect(s, (205, 48, 48), (16, 8, 8, 16))
    pygame.draw.rect(s, (205, 48, 48), (10, 12, 20, 8))
    return s


def build_item_icon(kind):
    s = pygame.Surface((40, 34), pygame.SRCALPHA)
    if kind == "tnt":
        for x, y, h in ((7, 10, 20), (16, 8, 22), (25, 10, 20)):
            pygame.draw.rect(s, (200, 50, 45), (x, y, 8, h), border_radius=2)
            pygame.draw.rect(s, (140, 30, 28), (x, y, 8, h), 1, border_radius=2)
            pygame.draw.rect(s, (235, 110, 100), (x + 1, y + 1, 2, h - 2))
        pygame.draw.rect(s, (214, 192, 140), (5, 18, 30, 5))
        pygame.draw.line(s, (50, 40, 30), (20, 8), (27, 2), 2)
        pygame.draw.circle(s, (255, 190, 60), (28, 2), 3)
    elif kind == "stun":
        pygame.draw.circle(s, (88, 98, 82), (20, 20), 12)
        pygame.draw.circle(s, (126, 138, 116), (16, 16), 4)
        pygame.draw.rect(s, (236, 210, 70), (8, 18, 24, 5))
        pygame.draw.rect(s, (150, 150, 150), (16, 4, 8, 7), border_radius=2)
        pygame.draw.circle(s, (200, 200, 200), (30, 7), 5, 2)
    else:
        for y in (7, 19):
            pygame.draw.rect(s, (170, 124, 70), (3, y, 34, 8), border_radius=2)
            pygame.draw.rect(s, (110, 78, 42), (3, y, 34, 8), 1, border_radius=2)
        for x in (7, 28):
            pygame.draw.rect(s, (120, 86, 48), (x, 4, 6, 26), border_radius=2)
            pygame.draw.circle(s, (200, 200, 200), (x + 3, 11), 1)
            pygame.draw.circle(s, (200, 200, 200), (x + 3, 23), 1)
    return s


def build_glow(col, r=58):
    s = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
    for i in range(r, 0, -3):
        pygame.draw.circle(s, (*col, int(120 * (1 - i / r) ** 1.6)), (r, r), i)
    return pygame.transform.smoothscale(s, (2 * r, int(r * 1.1)))


def build_player():
    frames = []
    for f in range(4):
        sw = math.sin(f / 4 * math.tau) * 5
        s = pygame.Surface((64, 96), pygame.SRCALPHA)
        gx, gy = 32, 72
        box_s(s, gx - 6, gy + sw * .3, 9, 9, 10, (36, 44, 66), edge=False)
        box_s(s, gx + 6, gy - sw * .3, 9, 9, 10, (36, 44, 66), edge=False)
        box_s(s, gx, gy, 24, 16, 22, (62, 114, 170), z=8)
        box_s(s, gx, gy, 17, 16, 15, SKIN, z=30)
        frames.append(s)
    return frames


def build_zombie(kind):
    T = TYPES[kind]
    s_, col = T["s"], T["color"]
    Wz, Hz = int(64 * s_), int(92 * s_)
    gx, gy = Wz / 2, Hz * .74
    frames = []
    for f in range(4):
        sw = math.sin(f / 4 * math.tau) * 5 * s_
        s = pygame.Surface((Wz, Hz), pygame.SRCALPHA)
        pants = shade(col, .55)
        box_s(s, gx - 6 * s_, gy + sw * .3, 9 * s_, 9 * s_, 10 * s_, pants, edge=False)
        box_s(s, gx + 6 * s_, gy - sw * .3, 9 * s_, 9 * s_, 10 * s_, pants, edge=False)
        box_s(s, gx, gy, 24 * s_, 16 * s_, 22 * s_, shade(col, .85), z=8 * s_)
        box_s(s, gx, gy, 17 * s_, 16 * s_, 15 * s_, col, z=30 * s_)
        if kind == "boss":
            for k in (-1, 1):  # horns and shoulder spikes
                box_s(s, gx + k * 7 * s_, gy, 3.5 * s_, 3.5 * s_, 10 * s_, (232, 222, 200), z=45 * s_)
                box_s(s, gx + k * 14 * s_, gy, 5 * s_, 5 * s_, 8 * s_, (232, 222, 200), z=26 * s_)
        frames.append(s)
    return frames, gx, gy


def build_crate(size):
    Wc, Hc = int(size * 1.3), int(size * 2.4)
    gx, gy = Wc / 2, Hc - size * .75
    s = pygame.Surface((Wc, Hc), pygame.SRCALPHA)
    pygame.draw.ellipse(s, SHADOW, (gx - size * .6, gy - size * .2, size * 1.2, size * .55))
    box_s(s, gx, gy, size, size, size * .9, (146, 110, 62))
    tx, ty = gx - size / 2, gy - size / 2 - size * .9
    pygame.draw.line(s, (96, 70, 38), (tx, ty), (tx + size, ty + size), 3)
    pygame.draw.line(s, (96, 70, 38), (tx + size, ty), (tx, ty + size), 3)
    return s, gx, gy


def make_vignette():
    v = pygame.Surface((W, H), pygame.SRCALPHA)
    v.fill((0, 0, 0, 210))
    steps = 30
    for i in range(steps):
        f = i / steps
        sc = 1.75 - 1.15 * f
        w, h = W * sc, H * sc
        pygame.draw.ellipse(v, (0, 0, 0, int(210 * (1 - f) ** 2.2)), ((W - w) / 2, (H - h) / 2, w, h))
    return v.convert_alpha()


class Art:
    def __init__(self):
        self.gun_base = {k: build_gun(k) for k in GUNS}
        self.gun_rot = {}
        self.icons = {k: build_item_icon(k).convert_alpha() for k in ITEMS}
        self.icons["medkit"] = pygame.transform.smoothscale(build_medkit(), (34, 29))
        self.icon_s = {k: pygame.transform.smoothscale(v, (30, 26)) for k, v in self.icons.items()}
        self.pick = {}
        for k in GUNS:
            if k != "pistol":
                g = self.gun_base[k]
                self.pick[k] = pygame.transform.rotozoom(g, 14, 1.5)
        for k in ITEMS:
            self.pick[k] = pygame.transform.rotozoom(self.icons[k], 0, 1.4)
        self.pick["medkit"] = build_medkit()
        self.glow = {k: build_glow(pick_color(k)) for k in self.pick}
        self.player = [f.convert_alpha() for f in build_player()]
        self.player_hit = [tint(f, (110, 10, 0)) for f in self.player]
        self.zombie, self.zombie_hit = {}, {}
        for k in TYPES:
            fr, gx, gy = build_zombie(k)
            fr = [f.convert_alpha() for f in fr]
            self.zombie[k] = (fr, gx, gy)
            self.zombie_hit[k] = [tint(f, (255, 255, 255)) for f in fr]

    def gun(self, kind, ang):
        idx = int(round(ang / math.tau * 72)) % 72
        key = (kind, idx)
        spr = self.gun_rot.get(key)
        if spr is None:
            a = idx * math.tau / 72
            base = self.gun_base[kind]
            if math.cos(a) < 0:
                base = pygame.transform.flip(base, False, True)
            spr = self.gun_rot[key] = pygame.transform.rotate(base, -math.degrees(a)).convert_alpha()
        return spr

    def menu_icon(self, kind):
        if kind in GUNS:
            g = self.gun_base[kind]
            w, h = g.get_size()
            sc = min(1.0, 44 / w)
            return pygame.transform.smoothscale(g, (int(w * sc), int(h * sc)))
        return self.icons[kind]


class Text:
    def __init__(self, fonts):
        self.fonts, self.cache = fonts, {}

    def get(self, fi, text, color):
        k = (fi, text, color)
        t = self.cache.get(k)
        if t is None:
            if len(self.cache) > 500:
                self.cache.clear()
            t = self.cache[k] = self.fonts[fi].render(text, True, color)
        return t

    def draw(self, surf, fi, text, color, x, y, center=False, shadow=True):
        t = self.get(fi, text, color)
        if center:
            x = x - t.get_width() / 2
        if shadow:
            surf.blit(self.get(fi, text, (0, 0, 0)), (x + 2, y + 2))
        surf.blit(t, (x, y))


# =====================================================================
# Entities
# =====================================================================
class Body:
    mass = 1.0

    def knock(self, dx, dy, force):
        d = math.hypot(dx, dy) or 1
        self.kx += dx / d * force / self.mass
        self.ky += dy / d * force / self.mass
        m = math.hypot(self.kx, self.ky)
        if m > 650:
            self.kx, self.ky = self.kx / m * 650, self.ky / m * 650

    def apply_knock(self, dt):
        self.x += self.kx * dt
        self.y += self.ky * dt
        f = math.exp(-dt * 8)
        self.kx *= f
        self.ky *= f

    def stun(self, scale):
        return max(0.0, 1 - math.hypot(self.kx, self.ky) / scale)


class Player(Body):
    def __init__(self):
        self.x = self.y = 0.0
        self.kx = self.ky = 0.0
        self.hp = self.max = 100
        self.ang = 0.0
        self.r = 14
        self.flash = 0.0
        self.walk = 0.0


class Zombie(Body):
    def __init__(self, kind, rnd, pos=None):
        T = TYPES[kind]
        if pos:
            self.x, self.y = pos
        else:
            side = random.randrange(4)
            p = random.uniform(-A + 40, A - 40)
            edge = A - 40
            if side < 2:
                self.x, self.y = p, (edge if side else -edge)
            else:
                self.y, self.x = p, (edge if side == 2 else -edge)
        self.kind = kind
        self.kx = self.ky = 0.0
        self.s = T["s"]
        self.mass = T["s"] ** 1.6
        self.r = 16 * T["s"]
        self.hp = self.max = (20 + rnd * 7) * T["hp"] * DIFF["zhp"]
        self.spd = min(56 + rnd * 4, 118) * T["spd"] * random.uniform(0.85, 1.15) * DIFF["spd"]
        self.dmg = (T["dmg"] + rnd) * DIFF["zdmg"]
        self.cd = 0.0
        self.flash = 0.0
        self.face = 0.0
        self.phase = random.random() * 6
        self.stun_t = 0.0
        self.ghost = False
        self.mode = "chase"
        self.ptimer = 0.0
        self.tp_cd = 3.0
        self.dest = (0.0, 0.0)
        if kind == "boss":
            self.hp = self.max = BOSS_HP * DIFF["boss"]
            self.mass, self.spd, self.dmg = 9.0, 86.0 * DIFF["spd"], 30 * DIFF["zdmg"]


# =====================================================================
# Settings, difficulty, effects helpers
# =====================================================================
SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deadyard_settings.json")
OPTIONS = [
    ("sound", "Sound volume", ["Off", "Low", "Medium", "High"]),
    ("shake", "Screen shake", ["Off", "Low", "Normal", "High"]),
    ("fx", "Effects quality", ["Low", "Medium", "High"]),
    ("vignette", "Vignette", ["Off", "On"]),
    ("flash", "Screen flashes", ["Off", "On"]),
    ("fps", "FPS counter", ["Off", "On"]),
    ("full", "Fullscreen", ["Off", "On"]),
]
SET = dict(sound=2, shake=2, fx=1, vignette=1, flash=1, fps=0, full=0)
SHAKE_MULT = (0.0, .5, 1.0, 1.6)
SOUND_MULT = (0.0, .35, .65, 1.0)

DIFFS = {
    "Easy": dict(zhp=.75, zdmg=.7, spd=.92, count=.8, boss=.7, heal=.45, ptime=.75, inv=(1, 2, 3),
                 color=(120, 210, 120), blurb="Weaker zombies, a softer boss and plenty of supplies."),
    "Normal": dict(zhp=1.0, zdmg=1.0, spd=1.0, count=1.0, boss=1.0, heal=.3, ptime=1.0, inv=(0, 1, 2),
                   color=(230, 230, 120), blurb="The intended experience."),
    "Hard": dict(zhp=1.3, zdmg=1.3, spd=1.08, count=1.25, boss=1.3, heal=.2, ptime=1.3, inv=(0, 1, 1),
                 color=(236, 150, 60), blurb="Tougher, faster zombies. Supplies are scarce."),
    "Nightmare": dict(zhp=1.7, zdmg=1.7, spd=1.18, count=1.5, boss=1.7, heal=.1, ptime=1.7, inv=(0, 0, 0),
                      color=(220, 60, 60), blurb="Brutal. Hits hurt, the boss is a wall, healing is rare."),
}
FOG = (16, 18, 22)


def load_settings():
    try:
        with open(SETTINGS_PATH) as f:
            data = json.load(f)
        for k, _, ch in OPTIONS:
            if k in data and isinstance(data[k], int) and 0 <= data[k] < len(ch):
                SET[k] = data[k]
    except (OSError, ValueError):
        pass


def save_settings():
    try:
        with open(SETTINGS_PATH, "w") as f:
            json.dump(SET, f)
    except OSError:
        pass


_glows, _puffs = {}, {}


def glow(color, radius, level=1.0):
    """Additive light sprite (blit with BLEND_ADD)."""
    r = max(16, int(radius // 16 * 16 + 16))
    lv = max(1, min(4, int(level * 4 + .5)))
    key = (color, r, lv)
    s = _glows.get(key)
    if s is None:
        if len(_glows) > 220:
            _glows.clear()
        s = pygame.Surface((2 * r, 2 * r))
        steps = max(8, r // 3)
        for i in range(steps):
            f = i / steps
            k = (f ** 1.7) * lv / 4
            pygame.draw.circle(s, (int(color[0] * k), int(color[1] * k), int(color[2] * k)),
                               (r, r), int(r * (1 - f)))
        s = _glows[key] = s.convert()
    return s


def puff(size, color):
    """Soft round smoke/dust sprite (set_alpha before blitting)."""
    r = max(4, int(size / 4 + .5) * 4)
    key = (r, color)
    s = _puffs.get(key)
    if s is None:
        if len(_puffs) > 160:
            _puffs.clear()
        s = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
        for i in range(r, 0, -2):
            pygame.draw.circle(s, (*color, int(200 * (1 - i / r) ** 1.2)), (r, r), i)
        s = _puffs[key] = s.convert_alpha()
    return s


def make_vig(color, peak):
    v = pygame.Surface((W, H), pygame.SRCALPHA)
    v.fill((*color, peak))
    steps = 30
    for i in range(steps):
        f = i / steps
        sc = 1.75 - 1.15 * f
        w, h = W * sc, H * sc
        pygame.draw.ellipse(v, (*color, int(peak * (1 - f) ** 2.2)), ((W - w) / 2, (H - h) / 2, w, h))
    return v.convert_alpha()


def build_title(txt):
    f = txt.fonts[3]
    word = "DEADYARD"
    base = f.render(word, True, SICK)
    tw, th = base.get_size()
    out = pygame.Surface((tw + 40, th + 40), pygame.SRCALPHA)
    for i in range(16, 0, -1):  # extruded look: stacked darker copies
        out.blit(f.render(word, True, shade(SICK, .16 + .025 * (16 - i))), (8 + i * .7, 8 + i * 1.0))
    out.blit(f.render(word, True, (20, 24, 18)), (6, 6))
    out.blit(base, (8, 8))
    hi = f.render(word, True, (214, 240, 160))
    hi.set_alpha(90)
    out.blit(hi, (8, 5))
    return out


# =====================================================================
# Real 3D (software) title scene: orbiting camera, lit boxes, fog
# =====================================================================
class Scene3D:
    def __init__(self):
        rnd = random.Random(11)
        self.crates = []
        while len(self.crates) < 9:
            x, z = rnd.uniform(-10, 10), rnd.uniform(-10, 10)
            if math.hypot(x - 1.2, z - 2) > 3 and math.hypot(x + 2.2, z + 4) > 4 and math.hypot(x, z) > 3:
                self.crates.append((x, z, rnd.uniform(.9, 1.5), rnd.uniform(0, 3)))
        self.zs = [dict(a=rnd.uniform(0, 6.28), r=rnd.uniform(6, 10), sp=rnd.choice((-1, 1)) * rnd.uniform(.05, .1),
                        ph=rnd.uniform(0, 6), kind=k)
                   for k in ("walker", "walker", "walker", "runner", "runner", "brute", "walker")]
        self.embers = [[rnd.uniform(-13, 13), rnd.uniform(0, 7), rnd.uniform(-13, 13), rnd.uniform(.25, .8)]
                       for _ in range(46)]
        bg = pygame.Surface((W, H))
        for y in range(H):
            k = y / H
            pygame.draw.line(bg, (int(30 - 16 * k), int(34 - 19 * k), int(42 - 24 * k)), (0, y), (W, y))
        self.bg = bg.convert()
        self.cx, self.cy, self.f = W * .62, H * .47, 980
        n = math.sqrt(.42 ** 2 + .8 ** 2 + .43 ** 2)
        self.L = (-.42 / n, .8 / n, .43 / n)

    def tf(self, x, y, z):
        x1 = x * self.ct + z * self.st
        z1 = -x * self.st + z * self.ct
        return x1, y * self.cp + z1 * self.sp, -y * self.sp + z1 * self.cp + self.dist

    def rot(self, x, y, z):
        x1 = x * self.ct + z * self.st
        z1 = -x * self.st + z * self.ct
        return x1, y * self.cp + z1 * self.sp, -y * self.sp + z1 * self.cp

    def box(self, faces, x, y, z, w, h, d, yaw, color, emis=False):
        cyw, syw = math.cos(yaw), math.sin(yaw)
        cx, cy, cz = self.tf(x, y, z)
        axes = []
        for ux, uy, uz, half in ((cyw, 0, -syw, w / 2), (0, 1, 0, h / 2), (syw, 0, cyw, d / 2)):
            axes.append((self.rot(ux * half, uy * half, uz * half), (ux, uy, uz)))
        L0, L1, L2 = self.L
        for i in range(3):
            a, un = axes[i]
            b, c = axes[(i + 1) % 3][0], axes[(i + 2) % 3][0]
            for s in (1, -1):
                fx, fy, fz = cx + s * a[0], cy + s * a[1], cz + s * a[2]
                if s * (a[0] * fx + a[1] * fy + a[2] * fz) >= 0:
                    continue
                pts = []
                for sb, sc in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
                    X, Y, Z = fx + sb * b[0] + sc * c[0], fy + sb * b[1] + sc * c[1], fz + sb * b[2] + sc * c[2]
                    if Z < 1:
                        break
                    pts.append((self.cx + self.f * X / Z, self.cy - self.f * Y / Z))
                else:
                    if emis:
                        col = color
                    else:
                        br = .4 + .6 * max(0.0, s * (un[0] * L0 + un[1] * L1 + un[2] * L2))
                        fog = min(1.0, max(0.0, (fz - 17) / 15)) * .85
                        col = tuple(int(color[j] * br * (1 - fog) + FOG[j] * fog) for j in range(3))
                    faces.append((cz, col, pts))

    def char(self, faces, x, z, yaw, s, col, t, ph, boss=False, player=False, flash=False):
        cy_, sy_ = math.cos(yaw), math.sin(yaw)
        sw = math.sin(t * 5 + ph) * .3 * (0.2 if player else 1)

        def P(lx, ly, lz, w, h, d, c, emis=False):
            self.box(faces, x + (lx * cy_ + lz * sy_) * s, ly * s, z + (-lx * sy_ + lz * cy_) * s,
                     w * s, h * s, d * s, yaw, c, emis)
        leg = (36, 44, 66) if player else shade(col, .5)
        P(sw, .3, .15, .22, .6, .22, leg)
        P(-sw, .3, -.15, .22, .6, .22, leg)
        P(0, .91, 0, .34, .62, .5, (62, 114, 170) if player else shade(col, .85))
        P(0, 1.4, 0, .34, .34, .34, SKIN if player else col)
        if player:
            P(.3, 1.0, .3, .4, .14, .14, SKIN)
            P(.45, 1.0, -.1, .5, .14, .14, SKIN)
            P(.6, 1.0, 0, .9, .14, .14, (74, 78, 88))
            P(1.12, 1.0, 0, .2, .1, .1, (35, 35, 40))
            if flash:
                P(1.4, 1.0, 0, .34, .34, .34, (255, 232, 150), True)
        else:
            P(.35, 1.05, .3, .6, .14, .14, shade(col, .7))
            P(.35, 1.05, -.3, .6, .14, .14, shade(col, .7))
            eye = (255, 200, 60) if boss else (235, 50, 40)
            P(.18, 1.42, .08, .04, .07, .07, eye, True)
            P(.18, 1.42, -.08, .04, .07, .07, eye, True)
            if boss:
                bone = (232, 222, 200)
                P(0, 1.78, .1, .08, .4, .08, bone)
                P(0, 1.78, -.1, .08, .4, .08, bone)
                P(0, 1.42, .34, .12, .3, .12, bone)
                P(0, 1.42, -.34, .12, .3, .12, bone)

    def draw(self, surf, t):
        th, pitch = t * .2, .5 + .03 * math.sin(t * .3)
        self.ct, self.st, self.cp, self.sp = math.cos(th), math.sin(th), math.cos(pitch), math.sin(pitch)
        self.dist = 22 + math.sin(t * .25)
        surf.blit(self.bg, (0, 0))
        for gx in range(-12, 12, 2):  # ground tiles
            for gz in range(-12, 12, 2):
                pts = []
                for dx, dz in ((0, 0), (2, 0), (2, 2), (0, 2)):
                    X, Y, Z = self.tf(gx + dx, 0, gz + dz)
                    if Z < 1:
                        break
                    pts.append((self.cx + self.f * X / Z, self.cy - self.f * Y / Z))
                else:
                    zc = self.tf(gx + 1, 0, gz + 1)[2]
                    fog = min(1.0, max(0.0, (zc - 17) / 15)) * .9
                    base = FLOOR_A if ((gx // 2 + gz // 2) & 1) else FLOOR_B
                    pygame.draw.polygon(surf, tuple(int(base[j] * (1 - fog) + FOG[j] * fog) for j in range(3)), pts)
        faces = []
        for x, z, w, h in ((0, -13, 26, .8), (0, 13, 26, .8)):
            self.box(faces, x, .6, z, w, 1.2, h, 0, WALL)
        for x, z, w, h in ((-13, 0, .8, 26), (13, 0, .8, 26)):
            self.box(faces, x, .6, z, w, 1.2, h, 0, WALL)
        for x, z, s, yaw in self.crates:
            self.box(faces, x, s / 2, z, s, s, s, yaw, (146, 110, 62))
        px, pz, bx, bz = 1.2, 2.0, -2.2, -4.0
        shooting = (t % 1.4) < .09
        self.char(faces, px, pz, math.atan2(-(bz - pz), bx - px), 1.0, None, t, 0, player=True, flash=shooting)
        self.char(faces, bx, bz, math.atan2(-(pz - bz), px - bx), 2.3, TYPES["boss"]["color"], t, 1, boss=True)
        for zb in self.zs:
            a = zb["a"] + t * zb["sp"]
            r = zb["r"] + math.sin(t * .4 + zb["ph"]) * 1.1
            x, z = r * math.cos(a), r * math.sin(a)
            T = TYPES[zb["kind"]]
            self.char(faces, x, z, math.atan2(z - pz, px - x) if False else math.atan2(-(pz - z), px - x),
                      T["s"] * .9, T["color"], t, zb["ph"])
        k = ((t % 1.4) - .05) / .3  # tracer from muzzle to boss
        if 0 <= k <= 1:
            tx, tz = px + (bx - px) * k, pz + (bz - pz) * k
            self.box(faces, tx, 1.0, tz, .5, .05, .05, math.atan2(-(bz - pz), bx - px), (255, 240, 170), True)
        faces.sort(key=lambda f: -f[0])
        for _, col, pts in faces:
            pygame.draw.polygon(surf, col, pts)
        for e in self.embers:
            y = (e[1] + t * e[3]) % 7
            X, Y, Z = self.tf(e[0] + math.sin(t * .7 + e[2]) * .5, y, e[2])
            if Z > 1:
                sx, sy = self.cx + self.f * X / Z, self.cy - self.f * Y / Z
                if int(t * 9 + e[0] * 3) % 5:
                    surf.fill((255, 170 + int(60 * e[3]), 70), (sx, sy, 2, 2))


# =====================================================================
# Sound effects: synthesised in code, so no audio files are needed.
# The first run builds them (a few seconds) and caches them next to this
# file in deadyard_sfx.cache; later runs load instantly. Delete the cache
# to rebuild (or bump SFX_VERSION after changing a recipe).
# =====================================================================
SFX_VERSION = 1
SFX_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deadyard_sfx.cache")
SR = 22050
TAU = math.tau


def _tone(f0, f1, dur, wave="sine", decay=8.0, attack=.003, vol=1.0, vib=0.0, vib_rate=8.0):
    """Oscillator with a pitch sweep f0 -> f1, a fast attack and an exponential decay."""
    n = max(1, int(dur * SR))
    out = [0.0] * n
    f, m = float(f0), (f1 / f0) ** (1.0 / n)
    k, env, an = math.exp(-decay / SR), 1.0, max(1, int(attack * SR))
    ph, sin = 0.0, math.sin
    for i in range(n):
        ff = f * (1 + vib * sin(TAU * vib_rate * i / SR)) if vib else f
        ph += ff / SR
        ph -= int(ph)
        if wave == "sine":
            x = sin(TAU * ph)
        elif wave == "square":
            x = 1.0 if ph < .5 else -1.0
        elif wave == "saw":
            x = 2.0 * ph - 1.0
        else:
            x = 4.0 * abs(ph - .5) - 1.0
        out[i] = x * env * vol * (i / an if i < an else 1.0)
        env *= k
        f *= m
    return out


def _noise(dur, decay=10.0, lp=1.0, lp_end=None, vol=1.0, attack=.001):
    """Low-passed white noise. lp is the filter amount (1 = bright, small = dark), optionally sweeping."""
    n = max(1, int(dur * SR))
    out = [0.0] * n
    a = lp
    da = 0.0 if lp_end is None else (lp_end - lp) / n
    comp = vol / math.sqrt(max(.03, (lp + (lp if lp_end is None else lp_end)) / 2))
    k, env, an, y, rnd = math.exp(-decay / SR), 1.0, max(1, int(attack * SR)), 0.0, random.random
    for i in range(n):
        y += a * (rnd() * 2 - 1 - y)
        a += da
        out[i] = y * env * comp * (i / an if i < an else 1.0)
        env *= k
    return out


def _mix(*parts):
    """Each part is a buffer, or (offset_seconds, buffer, gain)."""
    parts = [p if isinstance(p, tuple) else (0.0, p, 1.0) for p in parts]
    out = [0.0] * max(int(o * SR) + len(b) for o, b, g in parts)
    for o, b, g in parts:
        s = int(o * SR)
        for i, v in enumerate(b):
            out[s + i] += v * g
    return out


def _fin(buf, gain):
    peak = max(max(buf), -min(buf)) or 1.0
    sc = gain / peak * 32767
    data = array("h", [int(v * sc) for v in buf])
    n = len(data)
    for i in range(min(200, n)):  # tiny fade-out so nothing clicks at the end
        data[n - 1 - i] = int(data[n - 1 - i] * i / 200)
    return data


def _j():
    return random.uniform(.92, 1.08)


def _recipes():
    T, N, M = _tone, _noise, _mix
    R = {}
    R["shot_pistol"] = (lambda j=_j(): (M(N(.12, 38, .55, .25), T(1100 * j, 180, .1, "square", 30, .001, .5),
                                          T(170 * j, 55, .14, "sine", 22, .001, 1.0)), .8), 3)
    R["shot_smg"] = (lambda j=_j(): (M(N(.07, 60, .7, .3), T(1400 * j, 300, .06, "square", 50, .001, .4),
                                       T(200 * j, 70, .08, "sine", 35, .001, .9)), .55), 3)
    R["shot_shotgun"] = (lambda j=_j(): (M(N(.4, 13, .5, .08), T(130 * j, 35, .35, "sine", 9, .001, 1.0),
                                           N(.1, 40, .9, .6, .8), T(900, 120, .12, "saw", 25, .001, .35)), .95), 2)
    R["shot_rifle"] = (lambda j=_j(): (M(N(.28, 16, .85, .2), T(2200 * j, 130, .22, "saw", 18, .001, .5),
                                         T(150, 50, .2, "sine", 16, .001, .9), (.09, N(.3, 10, .25, .08, .35), .6)), .9), 2)
    R["shot_launcher"] = (lambda: (M(N(.6, 5, .1, .5, .9), T(90, 220, .5, "saw", 4, .05, .45),
                                     T(120, 45, .3, "sine", 12, .001, .8)), .85), 1)
    R["boom"] = (lambda j=_j(): (M(N(1.1, 4.2, .5, .04), T(95 * j, 24, .9, "sine", 4.2, .002, 1.0),
                                   N(.08, 40, 1.0, .8, .7), (.12, N(.8, 5, .3, .05, .5), .6),
                                   T(400, 50, .3, "saw", 12, .001, .3)), 1.0), 2)
    R["hit"] = (lambda j=_j(): (M(N(.09, 45, .3, .12), T(220 * j, 70, .1, "sine", 35, .001, 1.0)), .6), 3)
    R["hit_boss"] = (lambda: (M(N(.1, 40, .4, .2), T(140, 60, .12, "sine", 30, .001, 1.0),
                                T(600, 300, .08, "square", 50, .001, .25)), .65), 2)
    R["crate_hit"] = (lambda j=_j(): (M(N(.07, 55, .5, .2), T(260 * j, 120, .08, "sine", 45, .001, 1.0),
                                        T(2600, 1400, .03, "square", 90, .001, .2)), .5), 2)
    R["zdie"] = (lambda j=_j(): (M(T(200 * j, 50, .55, "saw", 5, .01, .5, vib=.08, vib_rate=14), N(.5, 7, .15, .06, .6),
                                   T(90, 35, .4, "sine", 8, .001, .7)), .75), 2)
    R["groan"] = (lambda j=_j(): (M(T(105 * j, 70, .95, "saw", 2.2, .15, .5, vib=.12, vib_rate=5),
                                    N(.9, 2.5, .1, .05, .3)), .45), 3)
    R["player_hurt"] = (lambda j=_j(): (M(T(320 * j, 110, .26, "saw", 11, .002, .6), N(.15, 25, .3, .15, .7),
                                          T(120, 60, .2, "sine", 20, .001, .8)), .75), 2)
    R["pickup_gun"] = (lambda: (M(T(900, 400, .05, "square", 50, .001, .4), (.07, T(1300, 650, .05, "square", 50, .001, .4), 1.0),
                                  N(.04, 60, .9, .6, .5)), .6), 1)
    R["pickup_item"] = (lambda: (M(T(784, 784, .4, "sine", 7, .002, .6), (.07, T(1175, 1175, .4, "sine", 7, .002, .6), 1.0),
                                   (.07, T(1568, 1568, .3, "sine", 9, .001, .2), 1.0)), .6), 1)
    R["medkit"] = (lambda: (M(T(523, 523, .4, "sine", 6, .002, .6), (.08, T(659, 659, .4, "sine", 6, .002, .6), 1.0),
                              (.16, T(784, 784, .5, "sine", 5, .002, .6), 1.0), (.16, T(1568, 1568, .4, "sine", 8, .002, .15), 1.0)), .6), 1)
    R["tnt_plant"] = (lambda: (M(T(160, 70, .12, "sine", 26, .001, 1.0), N(.06, 45, .2, .1, .8),
                                 (.14, T(1800, 1800, .05, "sine", 40, .001, .4), 1.0)), .6), 1)
    R["beep"] = (lambda: (T(1900, 1900, .07, "sine", 25, .002, 1.0), .5), 1)
    R["throw"] = (lambda: (M(N(.22, 12, .15, .6, .8), T(300, 700, .18, "sine", 10, .02, .3)), .5), 1)
    R["stun_bang"] = (lambda: (M(N(.45, 10, .9, .5), T(3200, 900, .35, "sine", 9, .001, .4), T(130, 45, .2, "sine", 18, .001, .9),
                                 (.05, N(.3, 14, 1.0, .7, .5), .6)), .85), 1)
    R["barr_place"] = (lambda: (M(T(190, 85, .1, "sine", 28, .001, 1.0), N(.05, 50, .25, .1, .8),
                                  (.06, T(160, 75, .1, "sine", 28, .001, .9), .9), (.06, N(.05, 50, .25, .1, .7), 1.0)), .65), 1)
    R["barr_break"] = (lambda: (M(N(.45, 8, .4, .12, .9), T(110, 45, .3, "sine", 10, .001, .7),
                                  *[(random.uniform(0, .3), N(.025, 90, .8, .6, .8), .7) for _ in range(5)]), .75), 1)
    R["creak"] = (lambda: (M(T(150, 110, .15, "saw", 14, .01, .4, vib=.2, vib_rate=30), N(.1, 25, .25, .15, .4)), .35), 2)
    R["boss_roar"] = (lambda: (M(T(72, 44, 1.4, "saw", 1.3, .08, .7, vib=.25, vib_rate=17),
                                 T(144, 88, 1.2, "saw", 1.8, .08, .35, vib=.2, vib_rate=23),
                                 N(1.2, 2.0, .12, .04, .45), T(55, 35, 1.0, "sine", 2, .02, .9)), .95), 1)
    R["tp_out"] = (lambda: (M(T(1500, 140, .5, "sine", 5, .002, .6), N(.5, 6, .7, .12, .5), T(700, 70, .4, "saw", 7, .002, .25)), .6), 1)
    R["tp_in"] = (lambda: (M(T(140, 1700, .45, "sine", 3, .25, .6), N(.45, 3, .12, .8, .5, .25),
                             (.38, T(110, 40, .3, "sine", 12, .001, .9), .9)), .7), 1)
    R["charge"] = (lambda: (M(T(60, 230, .7, "saw", 0.0, .6, .5, vib=.15, vib_rate=20), N(.7, 0.0, .1, .3, .35, .6)), .55), 1)
    R["slam"] = (lambda: (M(T(105, 26, .8, "sine", 6, .001, 1.0), N(.8, 6, .35, .05), N(.05, 60, 1.0, .9, .8),
                            T(300, 60, .25, "saw", 14, .001, .4)), 1.0), 1)
    R["boss_die"] = (lambda: (M(T(130, 28, 1.8, "saw", 1.6, .02, .6, vib=.2, vib_rate=12), N(1.7, 2.2, .3, .03, .8),
                                T(70, 22, 1.4, "sine", 2.5, .002, 1.0), (.5, N(.8, 5, .4, .05, .6), .7),
                                (.9, N(.6, 6, .4, .05, .5), .6)), 1.0), 1)
    R["round_start"] = (lambda: (M(T(115, 48, .4, "sine", 9, .001, 1.0), N(.25, 18, .3, .1, .6),
                                   (.18, T(95, 40, .35, "sine", 10, .001, 1.0), .9)), .85), 1)
    R["round_clear"] = (lambda: (M(*[(o, T(f, f, .5, "tri", 5, .004, .6), 1.0) for o, f in
                                     ((0, 392), (.11, 494), (.22, 587), (.33, 784))]), .6), 1)
    R["win"] = (lambda: (M(*[(o, T(f, f, .55, "tri", 3.5, .004, .6), 1.0) for o, f in
                             ((.7, 523), (.9, 659), (1.1, 784), (1.3, 1047))],
                           *[(1.5, T(f, f, .9, "tri", 2.5, .004, .5), 1.0) for f in (523, 659, 784, 1047)]), .65), 1)
    R["lose"] = (lambda: (M(T(330, 110, 1.0, "saw", 2.6, .01, .5, vib=.05, vib_rate=6), T(220, 55, 1.1, "sine", 2.2, .01, .9),
                            N(.6, 5, .2, .06, .3)), .7), 1)
    R["ui_move"] = (lambda: (T(1100, 1100, .035, "sine", 110, .001, 1.0), .3), 1)
    R["ui_click"] = (lambda: (M(T(650, 1000, .06, "square", 35, .001, .4), T(900, 1400, .05, "sine", 40, .001, .7)), .5), 1)
    R["ui_back"] = (lambda: (M(T(700, 400, .07, "square", 35, .001, .4), T(500, 300, .06, "sine", 40, .001, .6)), .5), 1)
    R["ui_start"] = (lambda: (M(T(220, 440, .2, "saw", 6, .005, .35), T(440, 880, .18, "sine", 8, .005, .6),
                                N(.12, 25, .3, .2, .5), T(90, 45, .25, "sine", 12, .001, .8)), .7), 1)
    R["ui_toggle"] = (lambda: (M(T(900, 1300, .05, "sine", 40, .001, .8), (.05, T(1300, 1700, .04, "sine", 50, .001, .6), .7)), .45), 1)
    R["heart"] = (lambda: (M(T(62, 38, .14, "sine", 28, .001, 1.0), (.2, T(56, 34, .16, "sine", 24, .001, .8), 1.0)), .9), 1)
    R["dry"] = (lambda: (M(T(1500, 900, .02, "square", 100, .0005, .5), N(.02, 100, .9, .8, .6)), .35), 1)
    R["tink"] = (lambda j=_j(): (T(3300 * j, 3000, .07, "sine", 70, .0005, 1.0), .22), 2)
    R["step"] = (lambda: (M(N(.05, 55, .15, .06), T(95, 60, .06, "sine", 45, .001, .7)), .3), 2)
    R["zap"] = (lambda: (M(N(.08, 35, 1.0, .5, .8), T(random.uniform(1800, 3000), 600, .07, "square", 35, .001, .3)), .4), 2)
    return R


class Sfx:
    """Loads (or builds) every sound and plays them with distance fall-off and throttling."""

    def __init__(self):
        global SR
        self.ok, self.sounds, self.last, self.master = False, {}, {}, 1.0
        self.lx = self.ly = 0.0  # listener position (the player)
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            info = pygame.mixer.get_init()
            if not info or info[1] != -16 or info[2] not in (1, 2):
                return
            SR, _, chans = info
            pygame.mixer.set_num_channels(32)
            data = self._load(SR, chans) or self._build(SR, chans)
            for name, blobs in data.items():
                self.sounds[name] = [pygame.mixer.Sound(buffer=b) for b in blobs]
            self.ok = True
        except (pygame.error, OSError, ValueError, TypeError):
            self.ok = False

    @staticmethod
    def _load(freq, chans):
        try:
            with open(SFX_CACHE, "rb") as f:
                d = pickle.load(f)
            if d.get("v") == SFX_VERSION and d.get("freq") == freq and d.get("ch") == chans:
                return d["sounds"]
        except (OSError, pickle.PickleError, EOFError, AttributeError, KeyError):
            pass
        return None

    @staticmethod
    def _build(freq, chans):
        out = {}
        for name, (_, n) in _recipes().items():
            blobs = []
            for _ in range(n):
                # Re-create the recipes for every variant: the pitch jitter (j=_j()) is a
                # default argument, so it is only re-rolled when the lambda is re-created.
                fn = _recipes()[name][0]
                buf, gain = fn()
                data = _fin(buf, gain)
                if chans == 2:
                    data = array("h", [x for v in data for x in (v, v)])
                blobs.append(data.tobytes())
            out[name] = blobs
        try:
            with open(SFX_CACHE, "wb") as f:
                pickle.dump({"v": SFX_VERSION, "freq": freq, "ch": chans, "sounds": out}, f)
        except OSError:
            pass
        return out

    def play(self, name, vol=1.0, x=None, y=None, gap=0.0):
        if not self.ok or self.master <= 0:
            return
        vs = self.sounds.get(name)
        if not vs:
            return
        now = pygame.time.get_ticks()
        if gap and now - self.last.get(name, -99999) < gap * 1000:
            return
        if x is not None:
            k = 1 - math.hypot(x - self.lx, y - self.ly) / 1100
            if k <= .04:
                return
            vol *= k ** 1.3
        self.last[name] = now
        ch = random.choice(vs).play()
        if ch:
            ch.set_volume(min(1.0, vol * self.master))

    def pause(self):
        if self.ok:
            pygame.mixer.pause()

    def resume(self):
        if self.ok:
            pygame.mixer.unpause()

    def stop(self):
        if self.ok:
            pygame.mixer.stop()
            pygame.mixer.unpause()


# =====================================================================
# Game
# =====================================================================
K_BLOOD, K_GIB, K_SPARK, K_SMOKE, K_FIRE, K_DUST, K_GLINT, K_CASING = range(8)
SMOKE, TAN = (74, 76, 80), (150, 140, 122)
DIFFC = {k: v["color"] for k, v in DIFFS.items()}


class Game:
    def __init__(self):
        self.sfx = Sfx()
        self.heart_t = 0.0
        self.art = Art()
        self.vig = make_vig((0, 0, 0), 210)
        self.red = make_vig((190, 15, 15), 200)
        self.scene = Scene3D()
        self.t_ui = 0.0
        self.title_surf = self.howto_layer = self.dim = None
        self.panels = {}
        self.buttons, self.sel = [], 0
        self.state, self.prev = "title", "title"
        self.diff_name = "Normal"
        self.t = 0.0
        self.cam = [0.0, 0.0]
        self.off = (0.0, 0.0)
        self.shake = self.flash_t = self.hit_t = self.grace = self.step_t = 0.0
        self.player = Player()
        self.zombies, self.bullets, self.crates = [], [], []
        self.fx, self.glows, self.rings = [], [], []
        self.pickups, self.props, self.barr = [], [], []
        self.inv = {"tnt": 0, "stun": 1, "barr": 2}
        self.grid = {}
        self.boss, self.boss_spawn_t, self.add_t = None, None, 6.0
        self.round, self.kills, self.to_spawn, self.spawn_t = 1, 0, 0, 0.0
        self.next_shot = 0.0
        self.weapon, self.ammo = "pistol", None
        self.pickup_t = 12.0
        self.break_t = None
        self.banner_t = 0.0
        self.notice, self.notice_t = "", 0.0
        self.muzzle = self.kick = 0.0
        self.apply_settings()
        self.build_floor([])

    # ---------------- settings / flow ----------------
    def apply_settings(self):
        self.fx_cap = (140, 300, 520)[SET["fx"]]
        self.fxm = (.4, .8, 1.2)[SET["fx"]]
        self.sfx.master = SOUND_MULT[SET["sound"]]

    def build_floor(self, deco):
        S = 2 * (A + PAD)
        f = pygame.Surface((S, S))
        f.fill(BG)
        o, T = A + PAD, 100
        for gx in range(-A, A, T):
            for gy in range(-A, A, T):
                pygame.draw.rect(f, FLOOR_A if ((gx // T + gy // T) & 1) else FLOOR_B, (gx + o, gy + o, T, T))
        for x, y, w, h in deco:
            pygame.draw.rect(f, (40, 44, 41), (x + o, y + o, w, h))
        pygame.draw.rect(f, WALL, (o - A - 18, o - A - 18, A * 2 + 36, A * 2 + 36), 18)
        pygame.draw.rect(f, shade(WALL, .6), (o - A - 18, o + A, A * 2 + 36, 10))
        self.floor = f.convert()

    def reset(self):
        DIFF.update(DIFFS[self.diff_name])
        self.player = Player()
        self.zombies, self.bullets, self.crates = [], [], []
        self.fx, self.glows, self.rings = [], [], []
        self.pickups, self.props, self.barr = [], [], []
        self.inv = dict(zip(("tnt", "stun", "barr"), DIFF["inv"]))
        self.boss, self.boss_spawn_t = None, None
        self.round, self.kills = 1, 0
        self.weapon, self.ammo = "pistol", None
        self.pickup_t = 12.0 * DIFF["ptime"]
        self.break_t = None
        self.hit_t = self.flash_t = 0.0
        for _ in range(16):
            x, y = random.uniform(-A * .85, A * .85), random.uniform(-A * .85, A * .85)
            if math.hypot(x, y) > 160:
                size = random.uniform(56, 92)
                spr, gx, gy = build_crate(size)
                self.crates.append((x, y, size, spr.convert_alpha(), gx, gy))
        deco = [(random.uniform(-A, A - 40), random.uniform(-A, A - 12), random.uniform(6, 40),
                 random.uniform(3, 12)) for _ in range(90)]
        self.build_floor(deco)
        self.cam = [0.0, 0.0]
        self.grace = .35
        self.start_round()

    def start_round(self):
        self.spawn_t = 0.0
        self.state = "play"
        self.sfx.play("round_start")
        self.banner_t = 2.0 if self.round == FINAL_ROUND else 1.4
        if self.round == FINAL_ROUND:
            self.to_spawn = 0
            self.boss_spawn_t = 2.0
            self.add_t = 7.0
            self.spawn_pickup("medkit", force=True, life=70)
            self.spawn_pickup(random.choice(["rifle", "shotgun", "smg", "launcher"]), force=True, life=70)
            self.spawn_pickup("tnt", force=True, life=70)
        else:
            self.to_spawn = max(3, int((6 + self.round * 4) * DIFF["count"]))

    def say(self, text):
        self.notice, self.notice_t = text, 2.4

    # ---------------- effects ----------------
    def cnt(self, n):
        return max(1, int(n * self.fxm + .5))

    def emit(self, kind, x, y, z, vx, vy, vz, life, color, size=3):
        if len(self.fx) < self.fx_cap:
            self.fx.append([x, y, z, vx, vy, vz, life, life, kind, color, size])

    def fx_blood(self, x, y, dx, dy, n, z=26, color=(150, 28, 22)):
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        for _ in range(self.cnt(n)):
            sp = random.uniform(60, 260)
            self.emit(K_BLOOD, x, y, z + random.uniform(-6, 10), ux * sp + random.uniform(-70, 70),
                      uy * sp + random.uniform(-70, 70), random.uniform(60, 260), random.uniform(.5, .9), color)

    def fx_gibs(self, x, y, color, n):
        for _ in range(self.cnt(n)):
            a, sp = random.uniform(0, math.tau), random.uniform(60, 220)
            self.emit(K_GIB, x, y, 20, math.cos(a) * sp, math.sin(a) * sp, random.uniform(150, 380),
                      random.uniform(1.2, 2.0), shade(color, random.uniform(.5, 1.0)), random.choice((4, 5, 6)))

    def fx_sparks(self, x, y, z, ang, n, color=(255, 220, 120), spread=1.2, speed=(120, 380)):
        for _ in range(self.cnt(n)):
            a, sp = ang + random.uniform(-spread, spread), random.uniform(*speed)
            self.emit(K_SPARK, x, y, z, math.cos(a) * sp, math.sin(a) * sp, random.uniform(20, 160),
                      random.uniform(.18, .4), color)

    def fx_smoke(self, x, y, z, n, size=14, spread=30, color=SMOKE):
        for _ in range(self.cnt(n)):
            self.emit(K_SMOKE, x + random.uniform(-spread, spread) * .3, y + random.uniform(-spread, spread) * .3, z,
                      random.uniform(-spread, spread), random.uniform(-spread, spread), random.uniform(25, 70),
                      random.uniform(.7, 1.2), color, size * random.uniform(.7, 1.2))

    def fx_fire(self, x, y, z, n, spread=40, size=22, color=(255, 150, 50), up=(40, 160)):
        for _ in range(self.cnt(n)):
            self.emit(K_FIRE, x + random.uniform(-spread, spread) * .4, y + random.uniform(-spread, spread) * .4, z,
                      random.uniform(-spread, spread), random.uniform(-spread, spread), random.uniform(*up),
                      random.uniform(.25, .5), color, size)

    def fx_dust(self, x, y, n, size=10):
        for _ in range(self.cnt(n)):
            self.emit(K_DUST, x + random.uniform(-8, 8), y + random.uniform(-4, 4), 2,
                      random.uniform(-40, 40), random.uniform(-40, 40), random.uniform(4, 22),
                      random.uniform(.4, .8), TAN, size)

    def fx_glints(self, x, y, n, color):
        for _ in range(self.cnt(n)):
            self.emit(K_GLINT, x + random.uniform(-16, 16), y + random.uniform(-8, 8), random.uniform(0, 14),
                      random.uniform(-14, 14), random.uniform(-6, 6), random.uniform(50, 130),
                      random.uniform(.6, 1.0), color)

    def vfx_boom(self, x, y, R):
        self.glows.append([x, y, R * 1.25, .5, .5, (255, 150, 50)])
        self.glows.append([x, y, R * .7, .28, .28, (255, 240, 200)])
        self.fx_fire(x, y, 14, 16, spread=R * .5, size=26)
        self.fx_smoke(x, y, 16, 10, size=22, spread=R * .7)
        self.fx_sparks(x, y, 14, 0, 22, spread=3.2, speed=(150, 520))
        self.fx_dust(x, y, 10, size=18)
        self.rings.append([x, y, 10, R, .35, (255, 160, 60)])
        o = A + PAD
        pygame.draw.circle(self.floor, (26, 28, 26), (x + o, y + o), int(R * .45))
        pygame.draw.circle(self.floor, (18, 20, 18), (x + o, y + o), int(R * .25))

    def crack(self, x, y, R):
        o = A + PAD
        for _ in range(9):
            a, l = random.uniform(0, math.tau), random.uniform(.5, 1.0) * R
            px, py = x + o, y + o
            pts = [(px, py)]
            for _ in range(4):
                a += random.uniform(-.4, .4)
                px, py = px + math.cos(a) * l / 4, py + math.sin(a) * l / 4
                pts.append((px, py))
            pygame.draw.lines(self.floor, (18, 18, 20), False, pts, 2)

    def update_fx(self, dt):
        P, o, i = self.fx, A + PAD, 0
        while i < len(P):
            q = P[i]
            q[6] -= dt
            if q[6] <= 0:
                P[i] = P[-1]
                P.pop()
                continue
            k = q[8]
            q[0] += q[3] * dt
            q[1] += q[4] * dt
            q[2] += q[5] * dt
            if k in (K_BLOOD, K_GIB, K_SPARK, K_CASING):
                q[5] -= (450 if k == K_SPARK else 720) * dt
                if q[2] <= 0:
                    if k == K_BLOOD:
                        pygame.draw.circle(self.floor, (96, 24, 20), (q[0] + o, q[1] + o), random.choice((1, 2, 2, 3)))
                    if k in (K_BLOOD, K_SPARK):
                        P[i] = P[-1]
                        P.pop()
                        continue
                    q[2] = 0
                    q[5] = -q[5] * .3 if q[5] < -90 else 0
                    q[3] *= .55
                    q[4] *= .55
            elif k == K_SMOKE:
                q[3] *= .97
                q[4] *= .97
            elif k in (K_FIRE, K_DUST):
                q[3] *= .93
                q[4] *= .93
                q[5] *= .95
            i += 1
        for g in self.glows[:]:
            g[3] -= dt
            if g[3] <= 0:
                self.glows.remove(g)

    def draw_fx(self, surf):
        add = pygame.BLEND_ADD
        for q in self.fx:
            sx, sy = self.scr(q[0], q[1])
            sy -= q[2]
            if not (-50 < sx < W + 50 and -70 < sy < H + 50):
                continue
            k, fr = q[8], q[6] / q[7]
            if k == K_BLOOD:
                surf.fill(q[9], (sx, sy, 3, 3))
            elif k == K_GIB:
                surf.fill(q[9], (sx, sy, q[10], q[10]))
            elif k == K_CASING:
                surf.fill(q[9], (sx, sy, 3, 2))
            elif k == K_SPARK:
                pygame.draw.line(surf, q[9], (sx, sy), (sx - q[3] * .035, sy - (q[4] - q[5]) * .035), 2)
            elif k in (K_SMOKE, K_DUST):
                spr = puff(q[10] * (1 + (1 - fr) * 1.5), q[9])
                spr.set_alpha(int((105 if k == K_SMOKE else 75) * fr))
                surf.blit(spr, (sx - spr.get_width() / 2, sy - spr.get_height() / 2))
            elif k == K_FIRE:
                g = glow(q[9], q[10] * (.5 + fr * .7), min(1.0, fr + .25))
                surf.blit(g, (sx - g.get_width() / 2, sy - g.get_height() / 2), special_flags=add)
            elif k == K_GLINT and int(q[6] * 14) % 2:
                surf.fill(q[9], (sx - 1, sy - 1, 3, 3))
                surf.fill(q[9], (sx - 3, sy, 7, 1))
        for x, y, R, life, ml, col in self.glows:
            sx, sy = self.scr(x, y)
            fr = life / ml
            g = glow(col, R * (.55 + .45 * (1 - fr)), fr)
            surf.blit(g, (sx - g.get_width() / 2, sy - g.get_height() / 2), special_flags=add)

    # ---------------- helpers ----------------
    def push_out(self, e, r):
        for cx, cy, size, *_ in self.crates:
            cr = size * .62
            dx, dy = e.x - cx, e.y - cy
            d = math.hypot(dx, dy)
            m = cr + r
            if 0 < d < m:
                e.x, e.y = cx + dx / d * m, cy + dy / d * m
        hit = None
        for b in self.barr:
            hw, hh = b["w"] / 2, b["h"] / 2
            nx, ny = max(b["x"] - hw, min(e.x, b["x"] + hw)), max(b["y"] - hh, min(e.y, b["y"] + hh))
            dx, dy = e.x - nx, e.y - ny
            d2 = dx * dx + dy * dy
            if d2 < r * r:
                if d2 > 1e-6:
                    d = math.sqrt(d2)
                    e.x, e.y = nx + dx / d * r, ny + dy / d * r
                else:
                    ox, oy = hw - abs(e.x - b["x"]), hh - abs(e.y - b["y"])
                    if ox < oy:
                        e.x += (ox + r) * (1 if e.x >= b["x"] else -1)
                    else:
                        e.y += (oy + r) * (1 if e.y >= b["y"] else -1)
                hit = b
            elif d2 < (r + 5) ** 2:
                hit = b
        L = A - 20 - r
        e.x, e.y = max(-L, min(L, e.x)), max(-L, min(L, e.y))
        return hit

    def splat(self, x, y, n, color):
        o = A + PAD
        for _ in range(n):
            pygame.draw.circle(self.floor, color, (x + random.uniform(-18, 18) + o, y + random.uniform(-12, 12) + o),
                               random.uniform(2, 7))

    def damage_player(self, d):
        p = self.player
        p.hp -= d
        p.flash = .15
        self.sfx.play("player_hurt", gap=.12)
        self.hit_t = .4
        self.shake = max(self.shake, 8)
        self.fx_blood(p.x, p.y, random.uniform(-1, 1), random.uniform(-1, 1), 6, color=BLOOD)

    def hurt(self, z, dmg, dx, dy, force):
        z.hp -= dmg
        z.flash = .09
        z.knock(dx, dy, force)
        boss = z.kind == "boss"
        self.sfx.play("hit_boss" if boss else "hit", .8, z.x, z.y, gap=.05)
        self.fx_blood(z.x, z.y, dx, dy, 4, z=26 * z.s * .7, color=(120, 50, 140) if boss else (150, 28, 22))
        self.fx_sparks(z.x, z.y, 28 * z.s, math.atan2(-dy, -dx), 2, color=(255, 240, 170), spread=1.6)
        if random.random() < .5:
            self.splat(z.x, z.y, 1, (92, 22, 18))

    def explode(self, x, y, R, dmg, force, pdmg=0, color=(255, 160, 60)):
        for z in self.zombies:
            if z.ghost:
                continue
            d = math.hypot(z.x - x, z.y - y)
            if d < R + z.r:
                f = 1 - d / (R + z.r) * .6
                self.hurt(z, dmg * f, z.x - x, z.y - y, force * f)
        p = self.player
        d = math.hypot(p.x - x, p.y - y)
        if d < R:
            p.knock(p.x - x, p.y - y, force * .8 * (1 - d / R))
            if pdmg:
                self.damage_player(pdmg * (1 - d / R))
        for b in self.barr:
            if math.hypot(b["x"] - x, b["y"] - y) < R:
                b["hp"] -= dmg * .6
        self.vfx_boom(x, y, R)
        self.shake = max(self.shake, 16 if pdmg else 14)
        self.sfx.play("boom", 1.0, x, y)
        if SET["flash"]:
            self.flash_t = max(self.flash_t, .1)

    def spawn_zombie(self):
        roll, r = random.random(), self.round
        if r >= 4 and roll < .10 + r * .012:
            kind = "brute"
        elif r >= 2 and roll < .38:
            kind = "runner"
        else:
            kind = "walker"
        z = Zombie(kind, r)
        self.zombies.append(z)
        self.fx_dust(z.x, z.y, 3, size=14)

    def spawn_pickup(self, kind=None, force=False, life=28.0):
        if len(self.pickups) >= 3 and not force:
            return
        if kind is None:
            kinds, weights = zip(*PICKUP_WEIGHTS)
            kind = random.choices(kinds, weights)[0]
        for _ in range(40):
            x, y = random.uniform(-A * .85, A * .85), random.uniform(-A * .85, A * .85)
            if all(math.hypot(x - cx, y - cy) > s * .62 + 40 for cx, cy, s, *_ in self.crates):
                self.pickups.append(dict(x=x, y=y, kind=kind, life=life))
                return

    def take(self, pk):
        p, k = self.player, pk["kind"]
        if k == "medkit":
            p.hp = min(p.max, p.hp + 40)
            self.say("Medkit: +40 health")
        elif k in ITEMS:
            it = ITEMS[k]
            self.inv[k] = min(it["cap"], self.inv[k] + it["give"])
            self.say(f"{it['name']} +{it['give']}  (press {it['key']})")
        else:
            g = GUNS[k]
            self.weapon, self.ammo = k, g["ammo"]
            self.say(f"{g['name']}: {g['ammo']} rounds")
        self.sfx.play("medkit" if k == "medkit" else "pickup_item" if k in ITEMS else "pickup_gun")
        col = pick_color(k)
        self.fx_glints(pk["x"], pk["y"], 14, col)
        self.rings.append([pk["x"], pk["y"], 6, 55, .35, col])
        self.glows.append([pk["x"], pk["y"], 60, .3, .3, col])

    def hand(self):
        p = self.player
        return p.x + math.cos(p.ang) * 5, p.y + math.sin(p.ang) * 5

    def shoot(self):
        p, g = self.player, GUNS[self.weapon]
        c, s = math.cos(p.ang), math.sin(p.ang)
        hx, hy = self.hand()
        reach = (g["length"] - g["grip"]) * GUN_SCALE
        for _ in range(g["pellets"]):
            a = p.ang + (random.random() - .5) * g["spread"]
            self.bullets.append(dict(
                x=hx + c * reach, y=hy + s * reach, vx=math.cos(a) * g["speed"], vy=math.sin(a) * g["speed"],
                life=g["life"], pierce=g["pierce"], hit=set(), dmg=g["dmg"], knock=g["knock"],
                blast=g["blast"], color=g["color"]))
        if not g["blast"]:
            self.emit(K_CASING, hx + c * 8, hy + s * 8, 22, -s * random.uniform(60, 140) + random.uniform(-30, 30),
                      c * random.uniform(60, 140) + random.uniform(-30, 30), random.uniform(90, 180), 1.2,
                      (226, 180, 72) if self.weapon != "shotgun" else (200, 60, 50))
        tx, ty = hx + c * (reach + 4), hy + s * (reach + 4)
        if self.weapon in ("shotgun", "launcher"):
            self.fx_smoke(tx, ty, 22, 3 if self.weapon == "shotgun" else 5, size=12, spread=40)
        self.fx_sparks(tx, ty, 22, p.ang, 2 + g["pellets"] // 3, spread=.5, speed=(160, 420))
        self.sfx.play("shot_" + self.weapon)
        p.knock(-c, -s, g["recoil"])
        self.muzzle = .06
        self.kick = 1.0
        self.shake = max(self.shake, 3 + g["recoil"] / 30)
        if self.ammo is not None:
            self.ammo -= 1
            if self.ammo <= 0:
                self.weapon, self.ammo = "pistol", None
                self.say("Out of ammo. Back to the pistol")
                self.sfx.play("dry")

    def use(self, kind, mouse_pos):
        if self.state != "play":
            return
        p = self.player
        if self.inv[kind] <= 0:
            self.say(f"No {ITEMS[kind]['name'].lower()} left")
            self.sfx.play("dry")
            return
        c, s = math.cos(p.ang), math.sin(p.ang)
        if kind == "tnt":
            self.props.append(dict(type="tnt", x=max(-A + 40, min(A - 40, p.x + c * 40)),
                                   y=max(-A + 40, min(A - 40, p.y + s * 40)), fuse=2.2))
            self.say("TNT planted. Run!")
            self.sfx.play("tnt_plant")
        elif kind == "stun":
            wx, wy = mouse_pos[0] - W / 2 + self.cam[0], mouse_pos[1] - H / 2 + self.cam[1]
            dist = min(math.hypot(wx - p.x, wy - p.y), 440)
            self.props.append(dict(type="stun", x=p.x, y=p.y, vx=c * dist, vy=s * dist, age=0.0, fuse=1.0))
            self.sfx.play("throw")
        else:
            horiz = abs(c) < abs(s)
            w, h = (88, 26) if horiz else (26, 88)
            x, y = max(-A + 60, min(A - 60, p.x + c * 62)), max(-A + 60, min(A - 60, p.y + s * 62))
            if len(self.barr) >= 6:
                self.barr.pop(0)
            self.barr.append(dict(x=x, y=y, w=w, h=h, hp=160.0, max=160.0))
            self.fx_dust(x, y, 6, size=14)
            self.sfx.play("barr_place")
        self.inv[kind] -= 1

    def near(self, x, y):
        cx, cy = int(x // 64), int(y // 64)
        grid = self.grid
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                lst = grid.get((i, j))
                if lst:
                    yield from lst

    # ---------------- boss ----------------
    def boss_vanish(self, z, p):
        for _ in range(30):
            ang, dist = random.uniform(0, math.tau), random.uniform(230, 310)
            x = max(-A + 90, min(A - 90, p.x + math.cos(ang) * dist))
            y = max(-A + 90, min(A - 90, p.y + math.sin(ang) * dist))
            if all(math.hypot(x - cx, y - cy) > s * .62 + z.r + 10 for cx, cy, s, *_ in self.crates):
                break
        z.dest = (x, y)
        z.mode, z.ghost, z.ptimer = "vanish", True, .6
        self.fx_fire(z.x, z.y, 20, 14, spread=60, size=34, color=(170, 80, 230), up=(120, 300))
        self.glows.append([z.x, z.y, 120, .5, .5, (170, 80, 230)])
        self.sfx.play("tp_out", 1.0, z.x, z.y)

    def boss_slam(self, z, p):
        self.rings.append([z.x, z.y, 10, BOSS_SLAM, .4, PURPLE])
        self.shake = max(self.shake, 18)
        self.crack(z.x, z.y, BOSS_SLAM * 1.2)
        self.sfx.play("slam", 1.0, z.x, z.y)
        self.glows.append([z.x, z.y, BOSS_SLAM * 1.1, .35, .35, (230, 200, 120)])
        for k in range(14):
            a = k / 14 * math.tau
            self.fx_dust(z.x + math.cos(a) * BOSS_SLAM * .85, z.y + math.sin(a) * BOSS_SLAM * .85, 2, size=18)
        self.fx_sparks(z.x, z.y, 8, 0, 16, color=(230, 200, 90), spread=3.2, speed=(120, 360))
        if math.hypot(p.x - z.x, p.y - z.y) < BOSS_SLAM + p.r:
            self.damage_player(28 * DIFF["zdmg"])
            p.knock(p.x - z.x, p.y - z.y, 560)
        for o in self.zombies:
            if o is not z and math.hypot(o.x - z.x, o.y - z.y) < BOSS_SLAM:
                o.knock(o.x - z.x, o.y - z.y, 320)
        if z.hp < z.max * .5:
            for k in range(3):
                a = k * 2.1 + random.random()
                self.zombies.append(Zombie("walker", 8, (max(-A + 40, min(A - 40, z.x + math.cos(a) * 90)),
                                                         max(-A + 40, min(A - 40, z.y + math.sin(a) * 90)))))

    def boss_step(self, z, dt, p):
        z.flash = max(0.0, z.flash - dt)
        if z.mode == "vanish":
            z.ptimer -= dt
            self.emit(K_FIRE, z.dest[0] + random.uniform(-14, 14), z.dest[1] + random.uniform(-8, 8), 0,
                      random.uniform(-10, 10), random.uniform(-10, 10), random.uniform(220, 360), .45,
                      (170, 80, 230), 28)
            if z.ptimer <= 0:
                z.x, z.y = z.dest
                z.ghost, z.mode, z.ptimer = False, "windup", .7
                self.sfx.play("tp_in", 1.0, z.x, z.y)
                self.sfx.play("charge", .9, z.x, z.y)
                self.fx_fire(z.x, z.y, 20, 16, spread=70, size=34, color=(170, 80, 230), up=(120, 300))
                self.glows.append([z.x, z.y, 130, .4, .4, (170, 80, 230)])
                self.shake = max(self.shake, 8)
            return True
        if z.mode == "windup":
            z.ptimer -= dt
            z.face = math.atan2(p.y - z.y, p.x - z.x)
            if z.ptimer <= 0:
                self.boss_slam(z, p)
                z.mode = "chase"
                z.tp_cd = 2.3 if z.hp < z.max * .5 else 4.0
            return True
        if z.stun_t > 0:
            z.stun_t -= dt
            z.apply_knock(dt)
            self.push_out(z, z.r)
            return True
        z.tp_cd -= dt
        if z.tp_cd <= 0:
            self.boss_vanish(z, p)
            return True
        return False

    # ---------------- update ----------------
    def update(self, dt, keys, mouse_pos, mouse_down):
        self.t_ui += dt
        if self.state != "play":
            return
        self.t += dt
        self.grace = max(0.0, self.grace - dt)
        for n in ("banner_t", "notice_t", "muzzle", "hit_t", "flash_t"):
            setattr(self, n, max(0.0, getattr(self, n) - dt))
        self.kick = max(0.0, self.kick - dt * 9)
        self.shake = max(0.0, self.shake - 45 * dt)
        p = self.player
        p.flash = max(0.0, p.flash - dt)

        grid = {}
        for z in self.zombies:
            grid.setdefault((int(z.x // 64), int(z.y // 64)), []).append(z)
        self.grid = grid

        mx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        my = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        ml = math.hypot(mx, my) or 1
        spd = 200 * (.35 + .65 * p.stun(300))
        p.x += mx / ml * spd * dt
        p.y += my / ml * spd * dt
        if mx or my:
            p.walk += dt * 11
            self.step_t -= dt
            if self.step_t <= 0:
                self.step_t = .17
                self.fx_dust(p.x, p.y + 4, 1, size=8)
                self.sfx.play("step", .5, gap=.1)
        p.apply_knock(dt)
        self.push_out(p, p.r)

        self.sfx.lx, self.sfx.ly = p.x, p.y
        if p.hp < 35:
            self.heart_t -= dt
            if self.heart_t <= 0:
                self.sfx.play("heart", .8)
                self.heart_t = .5 + .7 * max(0.0, p.hp) / 35
        if self.zombies and random.random() < dt * .7:
            gz = random.choice(self.zombies)
            if not gz.ghost and gz.kind != "boss":
                self.sfx.play("groan", .7, gz.x, gz.y, gap=.35)

        p.ang = math.atan2(mouse_pos[1] - H / 2 + self.cam[1] - p.y, mouse_pos[0] - W / 2 + self.cam[0] - p.x)
        if mouse_down and self.grace <= 0 and self.t >= self.next_shot:
            self.next_shot = self.t + GUNS[self.weapon]["delay"]
            self.shoot()

        if self.round < FINAL_ROUND:
            if self.to_spawn > 0:
                self.spawn_t -= dt
                if self.spawn_t <= 0:
                    self.spawn_zombie()
                    self.to_spawn -= 1
                    self.spawn_t = max(.25, 1.1 - self.round * .06)
        elif self.boss_spawn_t is not None:
            self.boss_spawn_t -= dt
            if self.boss_spawn_t <= 0:
                self.boss_spawn_t = None
                pos = (A - 170 if p.x < 0 else -A + 170, A - 170 if p.y < 0 else -A + 170)
                self.boss = Zombie("boss", FINAL_ROUND, pos)
                self.zombies.append(self.boss)
                self.fx_fire(pos[0], pos[1], 20, 24, spread=90, size=38, color=(170, 80, 230), up=(150, 340))
                self.glows.append([pos[0], pos[1], 180, .7, .7, (170, 80, 230)])
                self.rings.append([pos[0], pos[1], 10, 160, .5, PURPLE])
                self.shake = max(self.shake, 14)
                self.say("The Warden has arrived")
                self.sfx.play("boss_roar")
        elif self.boss and self.boss.hp > 0:
            self.add_t -= dt
            if self.add_t <= 0:
                self.add_t = 4.5 if self.boss.hp < self.boss.max * .5 else 7.0
                if len(self.zombies) < 14:
                    for _ in range(2):
                        self.zombies.append(Zombie("runner" if random.random() < .35 else "walker", 8))

        self.pickup_t -= dt
        if self.pickup_t <= 0:
            self.spawn_pickup()
            self.pickup_t = random.uniform(16, 30) * DIFF["ptime"]
        for pk in self.pickups[:]:
            pk["life"] -= dt
            if random.random() < dt * 1.5:
                self.fx_glints(pk["x"], pk["y"], 1, pick_color(pk["kind"]))
                self.sfx.play("tink", .6, pk["x"], pk["y"], gap=.15)
            if pk["life"] <= 0:
                self.pickups.remove(pk)
            elif math.hypot(pk["x"] - p.x, pk["y"] - p.y) < 34:
                self.take(pk)
                self.pickups.remove(pk)

        for pr in self.props[:]:
            if pr["type"] == "tnt":
                pr["fuse"] -= dt
                n = int(pr["fuse"] * (4 if pr["fuse"] > 1 else 10))  # same blink rate as draw_prop
                if n != pr.get("bn"):
                    pr["bn"] = n
                    if n % 2:
                        self.sfx.play("beep", .8, pr["x"], pr["y"])
                if random.random() < .7:
                    self.emit(K_SPARK, pr["x"] + 8, pr["y"], 28, random.uniform(-60, 60), random.uniform(-60, 60),
                              random.uniform(60, 160), .22, (255, 200, 90))
                if pr["fuse"] <= 0:
                    self.explode(pr["x"], pr["y"], 155, 115, 460, pdmg=35)
                    self.props.remove(pr)
            else:
                pr["age"] += dt
                pr["x"] += pr["vx"] * dt
                pr["y"] += pr["vy"] * dt
                if random.random() < .5:
                    self.emit(K_SMOKE, pr["x"], pr["y"], 20, 0, 0, 10, .4, SMOKE, 6)
                if pr["age"] >= pr["fuse"]:
                    for z in self.zombies:
                        if math.hypot(z.x - pr["x"], z.y - pr["y"]) < 215 + z.r:
                            z.stun_t = 1.2 if z.kind == "boss" else 3.6
                            z.flash = .12
                    self.sfx.play("stun_bang", 1.0, pr["x"], pr["y"])
                    self.rings.append([pr["x"], pr["y"], 10, 215, .4, (255, 255, 200)])
                    self.glows.append([pr["x"], pr["y"], 230, .35, .35, (255, 255, 230)])
                    self.fx_sparks(pr["x"], pr["y"], 20, 0, 34, color=(255, 255, 190), spread=3.2, speed=(160, 520))
                    self.fx_glints(pr["x"], pr["y"], 12, (255, 240, 140))
                    if SET["flash"]:
                        self.flash_t = .22
                    self.shake = max(self.shake, 8)
                    self.props.remove(pr)

        crates, hi_fx = self.crates, SET["fx"] >= 1
        for b in self.bullets[:]:
            steps = int(math.hypot(b["vx"], b["vy"]) * dt / 10) + 1
            sdt = dt / steps
            dead, cause = False, None
            for _ in range(steps):
                b["x"] += b["vx"] * sdt
                b["y"] += b["vy"] * sdt
                bx, by = b["x"], b["y"]
                if abs(bx) > A or abs(by) > A:
                    dead, cause = True, "wall"
                    break
                for cx, cy, s, *_ in crates:
                    if abs(bx - cx) < s and abs(by - cy) < s and math.hypot(bx - cx, by - cy) < s * .62:
                        dead, cause = True, "crate"
                        break
                if dead:
                    break
                for z in self.near(bx, by):
                    if z.hp <= 0 or z.ghost or id(z) in b["hit"]:
                        continue
                    if math.hypot(bx - z.x, by - z.y) < z.r + 4:
                        b["hit"].add(id(z))
                        self.hurt(z, b["dmg"], b["vx"], b["vy"], b["knock"])
                        if b["pierce"] <= 0:
                            dead = True
                            break
                        b["pierce"] -= 1
                if dead:
                    break
            b["life"] -= dt
            if b["blast"]:
                if random.random() < .6:
                    self.emit(K_FIRE, b["x"], b["y"], 24, 0, 0, 20, .25, (255, 160, 60), 16)
                if random.random() < .4:
                    self.emit(K_SMOKE, b["x"], b["y"], 24, random.uniform(-15, 15), random.uniform(-15, 15), 20, .6, SMOKE, 8)
            if b["life"] <= 0:
                dead = True
            if dead:
                if cause == "crate":
                    self.sfx.play("crate_hit", .8, b["x"], b["y"], gap=.05)
                    self.fx_sparks(b["x"], b["y"], 22, math.atan2(-b["vy"], -b["vx"]), 6, spread=1.3)
                elif cause == "wall":
                    self.fx_dust(b["x"], b["y"], 2, size=10)
                if b["blast"]:
                    self.explode(b["x"], b["y"], b["blast"], b["dmg"], b["knock"])
                self.bullets.remove(b)

        for z in self.zombies[:]:
            if z.hp <= 0:
                self.zombies.remove(z)
                self.kills += 1
                boss = z.kind == "boss"
                self.sfx.play("boss_die" if boss else "zdie", 1.0, z.x, z.y, gap=0.0 if boss else .04)
                col = TYPES[z.kind]["color"]
                self.fx_gibs(z.x, z.y, col, 40 if boss else 7)
                self.fx_blood(z.x, z.y, random.uniform(-1, 1), random.uniform(-1, 1), 30 if boss else 9,
                              color=(120, 50, 140) if boss else (150, 28, 22))
                self.splat(z.x, z.y, int(5 * z.s) + 2, (84, 20, 16))
                if boss:
                    self.state = "won"
                    self.sfx.play("win")
                    for k in range(6):
                        self.vfx_boom(z.x + random.uniform(-90, 90), z.y + random.uniform(-70, 70), random.uniform(80, 150))
                    self.rings.append([z.x, z.y, 10, 320, .8, (255, 220, 120)])
                    self.shake = 22
                    if SET["flash"]:
                        self.flash_t = .22
                continue
            if z.kind == "boss" and self.boss_step(z, dt, p):
                continue
            if z.kind != "boss" and z.stun_t > 0:
                z.stun_t -= dt
                z.flash = max(0.0, z.flash - dt)
                z.apply_knock(dt)
                self.push_out(z, z.r)
                if random.random() < dt * 8:
                    self.sfx.play("zap", .5, z.x, z.y, gap=.08)
                    self.fx_sparks(z.x, z.y, 40 * z.s, random.uniform(0, 6.28), 2, color=(255, 240, 120), spread=3)
                continue
            dx, dy = p.x - z.x, p.y - z.y
            d = math.hypot(dx, dy) or 1
            vx, vy = dx / d, dy / d
            for o in self.near(z.x, z.y):
                if o is z or o.ghost:
                    continue
                ox, oy = z.x - o.x, z.y - o.y
                od = math.hypot(ox, oy)
                if 0 < od < 30 * (1 if o.s < 2 else 2):
                    vx += ox / od * .6
                    vy += oy / od * .6
            vl = math.hypot(vx, vy) or 1
            c = z.stun(220)
            z.x += vx / vl * z.spd * c * dt
            z.y += vy / vl * z.spd * c * dt
            z.apply_knock(dt)
            wall = self.push_out(z, z.r)
            if wall:
                wall["hp"] -= 26 * z.s * dt
                if random.random() < dt * 6:
                    self.sfx.play("creak", .6, wall["x"], wall["y"], gap=.25)
                    self.fx_sparks(wall["x"], wall["y"], 14, random.uniform(0, 6.28), 1, color=(190, 140, 80), spread=3)
                if wall["hp"] <= 0:
                    self.sfx.play("barr_break", .9, wall["x"], wall["y"])
                    self.barr.remove(wall)
                    self.fx_dust(wall["x"], wall["y"], 8, size=16)
                    self.fx_gibs(wall["x"], wall["y"], (160, 118, 66), 8)
            z.face = math.atan2(dy, dx)
            z.flash = max(0.0, z.flash - dt)
            z.cd -= dt
            if d < z.r + p.r + 6 and z.cd <= 0:
                z.cd = 1.0 if z.kind == "boss" else .8
                self.damage_player(z.dmg)
                p.knock(dx, dy, 260 * min(z.s, 1.6))
                z.knock(-dx, -dy, 80)

        self.update_fx(dt)
        for r in self.rings[:]:
            r[4] -= dt
            if r[4] <= 0:
                self.rings.remove(r)

        if p.hp <= 0 and self.state == "play":
            p.hp = 0
            self.state, self.sel = "over", 0
            self.sfx.play("lose")
        elif (self.state == "play" and self.round < FINAL_ROUND and self.break_t is None
              and self.to_spawn == 0 and not self.zombies):
            self.break_t = BREAK_TIME
            self.sfx.play("round_clear")
            p.hp = min(p.max, p.hp + p.max * DIFF["heal"])
            if not self.pickups and random.random() < .6:
                self.spawn_pickup()
        if self.break_t is not None and self.state == "play":
            self.break_t -= dt
            if self.break_t <= 0:
                self.break_t = None
                self.round += 1
                self.start_round()
        if self.state == "won":
            self.sel = 0

        self.cam[0] += (p.x - self.cam[0]) * min(1, dt * 8)
        self.cam[1] += (p.y - self.cam[1]) * min(1, dt * 8)

    # ---------------- input / menus ----------------
    def cycle(self, key, step=1):
        self.sfx.play("ui_toggle")
        for k, _, ch in OPTIONS:
            if k == key:
                SET[k] = (SET[k] + step) % len(ch)
                if k == "full":
                    try:
                        pygame.display.toggle_fullscreen()
                    except pygame.error:
                        SET[k] = 0
                break
        self.apply_settings()
        save_settings()

    def go(self, state):
        self.state, self.sel = state, 0

    def act(self, a):
        """Run a menu action. Returns True to quit the program."""
        if a == "quit":
            return True
        if a == "menu":
            self.sfx.stop()
        elif a == "resume":
            self.sfx.resume()
        if a in ("back", "resume", "menu"):
            self.sfx.play("ui_back")
        elif a.startswith("diff:"):
            self.sfx.play("ui_start")
        elif not a.startswith("set:"):
            self.sfx.play("ui_click")
        if a == "play":
            self.go("difficulty")
            self.sel = 1
        elif a == "howto":
            self.go("howto")
        elif a == "settings":
            self.prev = self.state
            self.go("settings")
        elif a == "back":
            self.go(self.prev if self.state == "settings" else "title")
        elif a.startswith("diff:"):
            self.diff_name = a[5:]
            self.reset()
        elif a.startswith("set:"):
            self.cycle(a[4:])
        elif a == "resume":
            self.state = "play"
            self.grace = .2
        elif a == "menu":
            self.go("title")
        elif a == "retry":
            self.reset()
        elif a == "again":
            self.go("difficulty")
            self.sel = 1
        return False

    def handle(self, e):
        """Returns True when the program should quit."""
        st = self.state
        if e.type == pygame.KEYDOWN:
            k = e.key
            if k == pygame.K_F3:
                SET["fps"] ^= 1
                save_settings()
            elif k == pygame.K_F11:
                self.cycle("full")
            elif k == pygame.K_ESCAPE:
                if st == "play":
                    self.go("pause")
                    self.sfx.pause()
                elif st == "pause":
                    self.act("resume")
                elif st == "settings":
                    self.act("back")
                elif st in ("howto", "difficulty"):
                    self.go("title")
                elif st == "title":
                    return True
            elif st == "play" and k in (pygame.K_q, pygame.K_e, pygame.K_f):
                self.use({pygame.K_q: "tnt", pygame.K_e: "stun", pygame.K_f: "barr"}[k], pygame.mouse.get_pos())
            elif st != "play" and self.buttons:
                n = len(self.buttons)
                if k in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
                    self.sel = (self.sel + 1) % n
                    self.sfx.play("ui_move")
                elif k in (pygame.K_UP, pygame.K_w):
                    self.sel = (self.sel - 1) % n
                    self.sfx.play("ui_move")
                elif k in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                    a = self.buttons[min(self.sel, n - 1)][1]
                    if a.startswith("set:"):
                        self.cycle(a[4:], 1 if k in (pygame.K_RIGHT, pygame.K_d) else -1)
                    elif a.startswith("diff:") or st == "difficulty":
                        self.sel = (self.sel + (1 if k in (pygame.K_RIGHT, pygame.K_d) else -1)) % n
                        self.sfx.play("ui_move")
                elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    return self.act(self.buttons[min(self.sel, n - 1)][1])
        elif e.type == pygame.MOUSEMOTION and st != "play":
            for i, (r, _) in enumerate(self.buttons):
                if r.collidepoint(e.pos):
                    if self.sel != i:
                        self.sfx.play("ui_move")
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and st != "play":
            for r, a in self.buttons:
                if r.collidepoint(e.pos):
                    return self.act(a)
        return False

    # ---------------- drawing: world ----------------
    def scr(self, x, y):
        return x - self.cam[0] + W / 2 + self.off[0], y - self.cam[1] + H / 2 + self.off[1]

    def draw_world(self, surf, txt):
        s = self.shake * SHAKE_MULT[SET["shake"]]
        self.off = (random.uniform(-s, s), random.uniform(-s, s)) if s else (0, 0)
        surf.fill(BG)
        surf.blit(self.floor, self.scr(-A - PAD, -A - PAD))
        add, hi = pygame.BLEND_ADD, SET["fx"] >= 1

        for z in self.zombies:
            if z.kind != "boss":
                continue
            if z.mode == "windup":
                sx, sy = self.scr(z.x, z.y)
                k = 1 - z.ptimer / .7
                pygame.draw.circle(surf, (210, 50, 50), (sx, sy), BOSS_SLAM, 3)
                pygame.draw.circle(surf, (210, 50, 50), (sx, sy), int(BOSS_SLAM * k), 2)
            elif z.mode == "vanish":
                sx, sy = self.scr(*z.dest)
                pygame.draw.circle(surf, PURPLE, (sx, sy), int(40 + 12 * math.sin(self.t * 20)), 3)
                pygame.draw.circle(surf, PURPLE, (sx, sy), 14, 2)
            elif hi:
                sx, sy = self.scr(z.x, z.y)
                g = glow((150, 60, 210), 120 + 10 * math.sin(self.t * 3), .45)
                surf.blit(g, (sx - g.get_width() / 2, sy - g.get_height() / 2), special_flags=add)

        for pk in self.pickups:
            self.draw_pickup(surf, pk, txt)
        for pr in self.props:
            self.draw_prop(surf, pr)

        items = []
        for c in self.crates:
            sx, sy = self.scr(c[0], c[1])
            if -150 < sx < W + 150 and -150 < sy < H + 150:
                items.append((c[1], 0, c))
        for b in self.barr:
            items.append((b["y"], 3, b))
        items.append((self.player.y, 1, None))
        for z in self.zombies:
            if z.ghost:
                continue
            sx, sy = self.scr(z.x, z.y)
            if -160 < sx < W + 160 and -200 < sy < H + 160:
                items.append((z.y, 2, z))
        items.sort(key=lambda i: i[0])
        for _, kind, obj in items:
            if kind == 0:
                sx, sy = self.scr(obj[0], obj[1])
                surf.blit(obj[3], (sx - obj[4], sy - obj[5]))
            elif kind == 1:
                self.draw_player(surf)
            elif kind == 2:
                self.draw_zombie(surf, obj)
            else:
                self.draw_barricade(surf, obj)

        for b in self.bullets:
            sx, sy = self.scr(b["x"], b["y"])
            sy -= 24
            n = math.hypot(b["vx"], b["vy"])
            ux, uy = b["vx"] / n, b["vy"] / n
            if b["blast"]:
                pygame.draw.circle(surf, (255, 170, 60), (sx, sy), 7)
                pygame.draw.circle(surf, (255, 240, 200), (sx, sy), 3)
                if hi:
                    g = glow((255, 150, 50), 40, .8)
                    surf.blit(g, (sx - g.get_width() / 2, sy - g.get_height() / 2), special_flags=add)
            else:
                pygame.draw.line(surf, shade(b["color"], .6), (sx, sy), (sx - ux * 34, sy - uy * 34), 2)
                pygame.draw.line(surf, (255, 248, 210), (sx, sy), (sx - ux * 14, sy - uy * 14), 3)
                if hi:
                    g = glow(b["color"], 14, .6)
                    surf.blit(g, (sx - g.get_width() / 2, sy - g.get_height() / 2), special_flags=add)
        self.draw_fx(surf)
        for x, y, r, mr, life, col in self.rings:
            sx, sy = self.scr(x, y)
            k = max(0.0, min(1.0, 1 - life / (.35 if mr < 200 else .5)))
            pygame.draw.circle(surf, shade(col, 1 - .5 * k), (sx, sy), int(r + (mr - r) * k), max(1, int(8 * (1 - k))))

        if SET["vignette"]:
            surf.blit(self.vig, (0, 0))
        p = self.player
        a = 0
        if p.hp < 35 and self.state == "play":
            a = int((40 + 90 * (1 - p.hp / 35)) * (.6 + .4 * math.sin(self.t * 6)))
        if self.hit_t > 0:
            a = max(a, int(200 * self.hit_t / .4))
        if a > 0:
            self.red.set_alpha(min(255, a))
            surf.blit(self.red, (0, 0))
        if self.flash_t > 0 and SET["flash"]:
            v = int(170 * self.flash_t / .22)
            surf.fill((v, v, v), special_flags=add)
        self.draw_hud(surf, txt)

    def draw_barricade(self, surf, b):
        sx, sy = self.scr(b["x"], b["y"])
        if not (-120 < sx < W + 120 and -120 < sy < H + 160):
            return
        pygame.draw.ellipse(surf, SHADOW, (sx - b["w"] / 2 - 4, sy - b["h"] / 4, b["w"] + 8, b["h"] * .9))
        col = shade((170, 124, 70), .55 + .45 * b["hp"] / b["max"])
        box_s(surf, sx, sy, b["w"], b["h"], 20, col)
        top = sy - b["h"] / 2 - 20 + b["h"] / 2
        for k in (-1, 1):
            if b["w"] > b["h"]:
                pygame.draw.line(surf, shade(col, .7), (sx - b["w"] / 2 + 4, top + k * 5), (sx + b["w"] / 2 - 4, top + k * 5), 1)
            else:
                pygame.draw.line(surf, shade(col, .7), (sx + k * 5, sy - b["h"] / 2 - 16), (sx + k * 5, sy + b["h"] / 2 - 24), 1)

    def draw_prop(self, surf, pr):
        sx, sy = self.scr(pr["x"], pr["y"])
        if not (-60 < sx < W + 60 and -60 < sy < H + 60):
            return
        if pr["type"] == "tnt":
            pygame.draw.ellipse(surf, SHADOW, (sx - 16, sy - 5, 32, 13))
            surf.blit(self.art.icons["tnt"], (sx - 20, sy - 30))
            if int(pr["fuse"] * (4 if pr["fuse"] > 1 else 10)) % 2:
                pygame.draw.circle(surf, (255, 90, 60), (sx + 8, sy - 28), 5)
                pygame.draw.circle(surf, (255, 240, 200), (sx + 8, sy - 28), 2)
                if SET["fx"] >= 1:
                    g = glow((255, 90, 60), 40, .7)
                    surf.blit(g, (sx + 8 - g.get_width() / 2, sy - 28 - g.get_height() / 2), special_flags=pygame.BLEND_ADD)
            if pr["fuse"] < 1.2:
                pygame.draw.circle(surf, (255, 120, 60), (sx, sy), 155, 1)
        else:
            h = math.sin(math.pi * min(1.0, pr["age"] / pr["fuse"])) * 70
            pygame.draw.ellipse(surf, SHADOW, (sx - 9, sy - 3, 18, 8))
            surf.blit(self.art.icon_s["stun"], (sx - 15, sy - 26 - h))

    def draw_player(self, surf):
        p, art = self.player, self.art
        sx, sy = self.scr(p.x, p.y)
        pygame.draw.ellipse(surf, SHADOW, (sx - 17, sy - 6, 34, 15))
        surf.blit((art.player_hit if p.flash > 0 else art.player)[int(p.walk) % 4], (sx - 32, sy - 72))
        g = GUNS[self.weapon]
        c, s = math.cos(p.ang), math.sin(p.ang)
        hx, hy = sx + c * 5, sy - 22 + s * 5
        L, grip = g["length"] * GUN_SCALE, g["grip"] * GUN_SCALE
        kick = self.kick * 5
        mid = L / 2 - grip - kick
        spr = art.gun(self.weapon, p.ang)
        surf.blit(spr, spr.get_rect(center=(hx + c * mid, hy + s * mid)))
        pygame.draw.circle(surf, SKIN, (hx, hy), 4)
        if self.weapon != "pistol":
            fh = L * .5 - grip - kick
            pygame.draw.circle(surf, SKIN, (hx + c * fh, hy + s * fh), 4)
        if self.muzzle > 0:
            reach = L - grip - kick + 4
            fx, fy = hx + c * reach, hy + s * reach
            r = g["flash"]
            pygame.draw.circle(surf, (255, 190, 90), (fx, fy), r)
            pygame.draw.circle(surf, (255, 240, 190), (fx, fy), r * .6)
            pygame.draw.circle(surf, (255, 255, 245), (fx, fy), r * .3)
            if SET["fx"] >= 1:
                for rad, lv in ((r * 5, .9), (130, .3)):
                    gl = glow((255, 190, 90), rad, lv)
                    surf.blit(gl, (fx - gl.get_width() / 2, fy - gl.get_height() / 2), special_flags=pygame.BLEND_ADD)

    def draw_zombie(self, surf, z):
        art = self.art
        sx, sy = self.scr(z.x, z.y)
        s = z.s
        ph = self.t * 8 + z.phase
        bob = abs(math.sin(ph)) * 3 if z.stun_t <= 0 else 0
        frames, gx, gy = art.zombie[z.kind]
        if z.flash > 0:
            frames = art.zombie_hit[z.kind]
        pygame.draw.ellipse(surf, SHADOW, (sx - 16 * s, sy - 5 * s, 32 * s, 13 * s))
        surf.blit(frames[int(ph / 1.57) % 4], (sx - gx, sy - gy - bob))
        hy = sy - bob - 26 * s
        col = (255, 255, 255) if z.flash > 0 else TYPES[z.kind]["color"]
        c, sn = math.cos(z.face), math.sin(z.face)
        for k in (-1, 1):
            ax, ay = sx + k * 11 * s, hy + 6 * s
            pygame.draw.line(surf, shade(col, .7), (ax, ay), (ax + c * 15 * s, ay + sn * 15 * s), max(3, int(5 * s)))
        if z.flash <= 0:
            ex, ey = sx + c * 3 * s, sy - bob - 46 * s
            eye = (255, 200, 60) if z.kind == "boss" else (230, 40, 30)
            for k in (-1, 1):
                surf.fill(eye, (ex + k * 4 * s - 1.5, ey, 3 if s < 2 else 5, 3 if s < 2 else 5))
            if SET["fx"] >= 1 and z.kind != "boss":
                g = glow(eye, 14, .45)
                for k in (-1, 1):
                    surf.blit(g, (ex + k * 4 * s - g.get_width() / 2, ey - g.get_height() / 2), special_flags=pygame.BLEND_ADD)
        if z.stun_t > 0:
            for i in range(3):
                a = self.t * 7 + i * 2.1
                surf.fill((255, 230, 80), (sx + math.cos(a) * 14 * s, sy - 56 * s + math.sin(a) * 5, 5, 5))
        if z.hp < z.max and 1 < s < 2:
            bw = 34 * s
            surf.fill((0, 0, 0), (sx - bw / 2, hy - 30 * s, bw, 5))
            surf.fill(BLOOD, (sx - bw / 2 + 1, hy - 30 * s + 1, (bw - 2) * max(0, z.hp) / z.max, 3))

    def draw_pickup(self, surf, pk, txt):
        if pk["life"] < 6 and int(pk["life"] * 5) % 2:
            return
        sx, sy = self.scr(pk["x"], pk["y"])
        if not (-80 < sx < W + 80 and -100 < sy < H + 80):
            return
        art, kind = self.art, pk["kind"]
        gl = art.glow[kind]
        surf.blit(gl, (sx - gl.get_width() / 2, sy - gl.get_height() / 2))
        bob = math.sin(self.t_ui * 3 + pk["y"]) * 4
        spr = art.pick[kind]
        surf.blit(spr, (sx - spr.get_width() / 2, sy - spr.get_height() / 2 - 16 - bob))
        txt.draw(surf, 2, pick_name(kind), INK, sx, sy - 66 - bob, center=True)

    def draw_hud(self, surf, txt):
        p = self.player
        for pk in self.pickups:
            sx, sy = self.scr(pk["x"], pk["y"])
            if 30 < sx < W - 30 and 30 < sy < H - 30:
                continue
            dx, dy = sx - W / 2, sy - H / 2
            k = min((W / 2 - 46) / abs(dx) if dx else 1e9, (H / 2 - 46) / abs(dy) if dy else 1e9)
            ax, ay, a = W / 2 + dx * k, H / 2 + dy * k, math.atan2(dy, dx)
            pygame.draw.polygon(surf, pick_color(pk["kind"]),
                                [(ax + math.cos(a) * 14, ay + math.sin(a) * 14),
                                 (ax + math.cos(a + 2.5) * 11, ay + math.sin(a + 2.5) * 11),
                                 (ax + math.cos(a - 2.5) * 11, ay + math.sin(a - 2.5) * 11)])
        surf.fill((0, 0, 0), (16, 16, 244, 24))
        surf.fill((70, 20, 16), (19, 19, 238, 18))
        surf.fill(BLOOD, (19, 19, 238 * p.hp / p.max, 18))
        pygame.draw.rect(surf, INK, (16, 16, 244, 24), 2)
        txt.draw(surf, 1, f"Round {self.round}/{FINAL_ROUND}", INK, 276, 12)
        txt.draw(surf, 1, f"Kills {self.kills}", SICK, 450, 12)
        left = len(self.zombies) + self.to_spawn if self.round < FINAL_ROUND else len(self.zombies)
        txt.draw(surf, 1, f"Zombies {left}", INK, 580, 12)
        txt.draw(surf, 2, self.diff_name, DIFFC[self.diff_name], W - 110, 16)

        boss = self.boss
        if boss and boss.hp > 0 and self.state == "play":
            bw, x0 = 520, W / 2 - 260
            txt.draw(surf, 2, "THE WARDEN", PURPLE, W / 2, 46, center=True)
            surf.fill((0, 0, 0), (x0 - 3, 70, bw + 6, 22))
            surf.fill((50, 20, 60), (x0, 73, bw, 16))
            surf.fill(PURPLE, (x0, 73, bw * max(0, boss.hp) / boss.max, 16))
            pygame.draw.rect(surf, INK, (x0 - 3, 70, bw + 6, 22), 2)

        g = GUNS[self.weapon]
        surf.fill((0, 0, 0), (16, H - 78, 270, 62))
        pygame.draw.rect(surf, g["color"], (16, H - 78, 270, 62), 2)
        icon = self.art.gun_base[self.weapon]
        surf.blit(icon, (26, H - 47 - icon.get_height() / 2 + 8))
        txt.draw(surf, 1, g["name"], g["color"], 26, H - 74, shadow=False)
        am = "inf" if self.ammo is None else str(self.ammo)
        txt.draw(surf, 1, am, INK, 274 - 14 * len(am), H - 74, shadow=False)
        for i, k in enumerate(("tnt", "stun", "barr")):
            x = 304 + i * 104
            col = ITEMS[k]["color"] if self.inv[k] else (80, 80, 76)
            surf.fill((0, 0, 0), (x, H - 78, 96, 62))
            pygame.draw.rect(surf, col, (x, H - 78, 96, 62), 2)
            surf.blit(self.art.icon_s[k], (x + 6, H - 52))
            txt.draw(surf, 2, f"[{ITEMS[k]['key']}]", INK, x + 8, H - 74, shadow=False)
            txt.draw(surf, 1, f"x{self.inv[k]}", col, x + 50, H - 56, shadow=False)
        if SET["fps"]:
            txt.draw(surf, 2, f"{self.fps:.0f} fps", (255, 255, 120), W - 90, H - 28)

        if self.notice_t > 0:
            txt.draw(surf, 1, self.notice, INK, W / 2, 104, center=True)
        if self.state == "play" and self.banner_t > 0:
            if self.round == FINAL_ROUND:
                txt.draw(surf, 0, "ROUND 10", INK, W / 2, H * .2, center=True)
                txt.draw(surf, 0, "THE WARDEN", PURPLE, W / 2, H * .2 + 80, center=True)
            else:
                txt.draw(surf, 0, f"ROUND {self.round}", INK, W / 2, H * .22, center=True)
        if self.break_t is not None:
            txt.draw(surf, 0, "ROUND CLEAR", SICK, W / 2, H * .22, center=True)
            nxt = "Next: the Warden." if self.round == FINAL_ROUND - 1 else "Next wave"
            txt.draw(surf, 1, f"{nxt} in {int(self.break_t) + 1}. Health restored a bit.", INK, W / 2, H * .22 + 84, center=True)

    # ---------------- drawing: UI ----------------
    def dim_layer(self, surf, alpha=170):
        if self.dim is None:
            self.dim = pygame.Surface((W, H), pygame.SRCALPHA)
        self.dim.fill((0, 0, 0, alpha))
        surf.blit(self.dim, (0, 0))

    def button(self, surf, txt, label, action, x, y, w, h, mouse, value=None, color=INK):
        r = pygame.Rect(x, y, w, h)
        self.buttons.append((r, action))
        hot = len(self.buttons) - 1 == self.sel
        key = (w, h, hot)
        pan = self.panels.get(key)
        if pan is None:
            pan = pygame.Surface((w, h), pygame.SRCALPHA)
            pan.fill((22, 28, 24, 235) if hot else (12, 14, 16, 200))
            pygame.draw.rect(pan, SICK if hot else (84, 90, 86), (0, 0, w, h), 3 if hot else 2)
            if hot:
                pygame.draw.rect(pan, SICK, (0, 0, 8, h))
            self.panels[key] = pan
        surf.blit(pan, (x, y))
        ty = y + (h - 30) / 2
        if value is None:
            txt.draw(surf, 1, label, SICK if hot else color, x + w / 2, ty, center=True)
        else:
            txt.draw(surf, 1, label, INK, x + 26, ty)
            t = txt.get(1, value, SICK)
            txt.draw(surf, 1, value, SICK if hot else (200, 220, 160), x + w - 26 - t.get_width(), ty)

    def draw(self, surf, txt, fps=0.0):
        self.fps = fps
        self.buttons = []
        st, mouse = self.state, pygame.mouse.get_pos()
        if st in ("title", "howto", "settings", "difficulty") and not (st == "settings" and self.prev == "pause"):
            self.scene.draw(surf, self.t_ui)
            if st != "title":
                self.dim_layer(surf, 175)
            else:
                surf.blit(self.vig, (0, 0))
        else:
            self.draw_world(surf, txt)
            if st in ("pause", "over", "won", "settings"):
                self.dim_layer(surf, 175)
        {"title": self.ui_title, "howto": self.ui_howto, "settings": self.ui_settings,
         "difficulty": self.ui_difficulty, "pause": self.ui_pause, "over": self.ui_over,
         "won": self.ui_won}.get(st, lambda *a: None)(surf, txt, mouse)
        if self.buttons:
            self.sel = min(self.sel, len(self.buttons) - 1)

    def ui_title(self, surf, txt, mouse):
        if self.title_surf is None:
            self.title_surf = build_title(txt)
        bob = math.sin(self.t_ui * 1.6) * 5
        surf.blit(self.title_surf, (52, 40 + bob))
        txt.draw(surf, 1, "Survive 10 rounds. Beat the Warden.", INK, 76, 218)
        for i, (lab, act) in enumerate((("PLAY", "play"), ("HOW TO PLAY", "howto"),
                                        ("SETTINGS", "settings"), ("QUIT", "quit"))):
            self.button(surf, txt, lab, act, 76, 290 + i * 70, 320, 56, mouse)
        txt.draw(surf, 2, "Mouse or arrow keys + Enter", DIM, 76, H - 44, shadow=True)

    def ui_howto(self, surf, txt, mouse):
        if self.howto_layer is None:
            m = pygame.Surface((W, H), pygame.SRCALPHA)
            tt = Text(txt.fonts)
            tt.draw(m, 0, "HOW TO PLAY", SICK, W / 2, 22, center=True)
            goal = ("Zombies come in waves that get faster and tougher every round, with runners and heavy brutes "
                    "joining in. Round 10 is the Warden: a huge, tanky boss who teleports next to you, slams the "
                    "ground and calls in reinforcements. Scavenge guns and gear, build barricades, and don't get "
                    "surrounded.")
            y = 118
            for line in wrap(txt.fonts[2], goal, 880):
                tt.draw(m, 2, line, (206, 204, 194), W / 2, y, center=True)
                y += 24
            cy = 240
            tt.draw(m, 1, "Controls", SICK, 70, cy)
            for i, (a, b) in enumerate([("Move", "W A S D or arrows"), ("Aim and shoot", "Mouse, hold left click"),
                                        ("Plant TNT", "Q"), ("Throw stun grenade", "E (lands at your mouse)"),
                                        ("Place barricade", "F (in front of you)"), ("Pause", "Esc"),
                                        ("FPS counter", "F3")]):
                tt.draw(m, 2, a, INK, 70, cy + 46 + i * 34)
                tt.draw(m, 2, b, DIM, 270, cy + 46 + i * 34)
            tt.draw(m, 1, "Pickups appear around the yard", SICK, 520, cy)
            rows = [("smg", "SMG", "Fast and wild"), ("shotgun", "Shotgun", "Close-range blast"),
                    ("rifle", "Rifle", "Slow, pierces zombies"), ("launcher", "Launcher", "Rockets, big blast"),
                    ("medkit", "Medkit", "+40 health"), ("tnt", "TNT", "2 sec fuse, hurts you too"),
                    ("stun", "Stun grenade", "Freezes zombies a few secs"), ("barr", "Barricade", "Blocks them, but they chew")]
            for i, (k, name, desc) in enumerate(rows):
                yy = cy + 44 + i * 34
                ic = self.art.menu_icon(k)
                m.blit(ic, (522 + (46 - ic.get_width()) / 2, yy + 11 - ic.get_height() / 2))
                tt.draw(m, 2, name, pick_color(k), 582, yy)
                tt.draw(m, 2, desc, DIM, 722, yy)
            self.howto_layer = m
        surf.blit(self.howto_layer, (0, 0))
        self.button(surf, txt, "BACK", "back", W / 2 - 130, 626, 260, 52, mouse)

    def ui_settings(self, surf, txt, mouse):
        txt.draw(surf, 0, "SETTINGS", SICK, W / 2, 40, center=True)
        for i, (k, label, ch) in enumerate(OPTIONS):
            self.button(surf, txt, label, f"set:{k}", W / 2 - 290, 150 + i * 56, 580, 52, mouse, value=ch[SET[k]])
        self.button(surf, txt, "BACK", "back", W / 2 - 130, 150 + len(OPTIONS) * 56 + 14, 260, 52, mouse)
        txt.draw(surf, 2, "Left/Right or click to change. Lower effects quality if the game ever stutters.",
                 DIM, W / 2, H - 40, center=True)

    def ui_difficulty(self, surf, txt, mouse):
        txt.draw(surf, 0, "CHOOSE DIFFICULTY", SICK, W / 2, 36, center=True)
        for i, (name, d) in enumerate(DIFFS.items()):
            x, y, w, h = 60 + i * 252, 170, 236, 380
            r = pygame.Rect(x, y, w, h)
            self.buttons.append((r, f"diff:{name}"))
            hot = len(self.buttons) - 1 == self.sel
            key = ("card", hot, name)
            pan = self.panels.get(key)
            if pan is None:
                pan = pygame.Surface((w, h), pygame.SRCALPHA)
                pan.fill((22, 28, 24, 240) if hot else (12, 14, 16, 215))
                pygame.draw.rect(pan, d["color"] if hot else (84, 90, 86), (0, 0, w, h), 4 if hot else 2)
                pygame.draw.rect(pan, d["color"], (0, 0, w, 10))
                self.panels[key] = pan
            surf.blit(pan, (x, y - (8 if hot else 0)))
            yy = y + 28 - (8 if hot else 0)
            txt.draw(surf, 1, name.upper(), d["color"], x + w / 2, yy, center=True)
            yy += 48
            for line in wrap(txt.fonts[2], d["blurb"], w - 36):
                txt.draw(surf, 2, line, INK, x + 18, yy)
                yy += 24
            yy += 14
            for line in (f"Zombie health  x{d['zhp']}", f"Damage taken  x{d['zdmg']}", f"Zombie count  x{d['count']}",
                         f"Boss health  x{d['boss']}", f"Pickup rate  x{1 / d['ptime']:.1f}",
                         f"Round heal  {int(d['heal'] * 100)}%"):
                txt.draw(surf, 2, line, DIM, x + 18, yy, shadow=False)
                yy += 26
        self.button(surf, txt, "BACK", "back", W / 2 - 130, 600, 260, 52, mouse)

    def ui_pause(self, surf, txt, mouse):
        txt.draw(surf, 0, "PAUSED", INK, W / 2, 130, center=True)
        for i, (lab, act) in enumerate((("RESUME", "resume"), ("SETTINGS", "settings"), ("MAIN MENU", "menu"))):
            self.button(surf, txt, lab, act, W / 2 - 160, 280 + i * 70, 320, 56, mouse)

    def ui_over(self, surf, txt, mouse):
        txt.draw(surf, 0, "YOU DIED", BLOOD, W / 2, 120, center=True)
        txt.draw(surf, 1, f"Reached round {self.round} of {FINAL_ROUND} with {self.kills} kills  ({self.diff_name})",
                 INK, W / 2, 232, center=True)
        for i, (lab, act) in enumerate((("TRY AGAIN", "retry"), ("CHANGE DIFFICULTY", "again"), ("MAIN MENU", "menu"))):
            self.button(surf, txt, lab, act, W / 2 - 180, 320 + i * 70, 360, 56, mouse)

    def ui_won(self, surf, txt, mouse):
        txt.draw(surf, 0, "YOU ESCAPED", SICK, W / 2, 110, center=True)
        txt.draw(surf, 1, f"The Warden is down. {self.kills} kills on {self.diff_name}.", INK, W / 2, 222, center=True)
        for i, (lab, act) in enumerate((("PLAY AGAIN", "retry"), ("CHANGE DIFFICULTY", "again"), ("MAIN MENU", "menu"))):
            self.button(surf, txt, lab, act, W / 2 - 180, 320 + i * 70, 360, 56, mouse)


def main():
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    load_settings()
    try:
        screen = pygame.display.set_mode((W, H), pygame.SCALED, vsync=1)
    except pygame.error:
        screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Deadyard")
    clock = pygame.time.Clock()
    txt = Text((pygame.font.SysFont("impact,arialblack,arial", 72),
                pygame.font.SysFont("arial", 26, bold=True),
                pygame.font.SysFont("arial", 18, bold=True),
                pygame.font.SysFont("impact,arialblack,arial", 120)))
    screen.fill(BG)  # the first run synthesises the sounds, which takes a few seconds
    txt.draw(screen, 1, "Loading...", INK, W / 2, H / 2 - 15, center=True)
    pygame.display.flip()
    game = Game()
    if SET["full"]:
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error:
            SET["full"] = 0
    while True:
        dt = min(clock.tick(FPS) / 1000, .05)
        for e in pygame.event.get():
            if e.type == pygame.QUIT or game.handle(e):
                save_settings()
                pygame.quit()
                sys.exit()
        game.update(dt, pygame.key.get_pressed(), pygame.mouse.get_pos(), pygame.mouse.get_pressed()[0])
        game.draw(screen, txt, clock.get_fps())
        pygame.display.flip()


if __name__ == "__main__":
    main()