"""Animated landscapes behind the screens, drawn smooth.

"sunset": a purple and orange sky, a glowing sun with Africa in it,
Kilimanjaro, acacia trees, giraffes and elephants walking, birds and clouds.
"day": the same savanna under a blue midday sky (behind the board).

Everything that never moves is drawn once into layers; each frame only
blits those layers at a moving offset (parallax).
"""

from __future__ import annotations

import math
import random

import pygame

from game import gfx, ui

W, H = gfx.W, gfx.H
LOOP = 2 * W                       # moving layers repeat every 1280 layout units

PALETTES = {
    "sunset": {
        "sky": [(0x2B, 0x1B, 0x4E), (0x4D, 0x22, 0x63), (0x7E, 0x2C, 0x6E), (0xB6, 0x3A, 0x62),
                (0xE5, 0x5B, 0x4D), (0xF5, 0x8B, 0x45), (0xFB, 0xBD, 0x5A), (0xFF, 0xE0, 0x8A)],
        "far": (0x7A, 0x2E, 0x62), "snow": (0xD9, 0x8A, 0x9A),
        "mid": (0x4E, 0x1B, 0x4C), "tree": (0x33, 0x10, 0x36), "front": (0x22, 0x0B, 0x25),
        "cloud": (0xF7, 0x9A, 0x7A), "cloud_dark": (0xC4, 0x5A, 0x6E),
        "bird": (0x2B, 0x10, 0x30), "animal": (0x3A, 0x13, 0x3E),
    },
    "day": {
        "sky": [(0x3E, 0x9A, 0xDB), (0x52, 0xAD, 0xE4), (0x6C, 0xC0, 0xEB), (0x8C, 0xD2, 0xF0),
                (0xAD, 0xE2, 0xF2), (0xCF, 0xEE, 0xEE), (0xEA, 0xF4, 0xDC)],
        "far": (0x8E, 0xA8, 0xCC), "snow": (0xF2, 0xF6, 0xFF),
        "mid": (0xD6, 0xA8, 0x4E), "tree": (0x4E, 0x78, 0x2C), "front": (0xB0, 0x7A, 0x32),
        "cloud": (0xFF, 0xFF, 0xFF), "cloud_dark": (0xD4, 0xE6, 0xF2),
        "bird": (0x3A, 0x3A, 0x4A), "animal": (0x8A, 0x5A, 0x2A), "trunk": (0x6A, 0x42, 0x22),
        "shade": (0xC0, 0x90, 0x3E), "front_tree": (0x3A, 0x5E, 0x22),
    },
}

HORIZON = 262
FAR_TOP, MID_TOP, FRONT_TOP = 186, 222, 252          # where the layers start (they are cropped)
_layers: dict[str, dict] = {}


def _sky(colors) -> pygame.Surface:
    sky = gfx.surface((W, H), alpha=False)
    n = len(colors) - 1
    rows = sky.get_height()
    bottom = gfx.p(HORIZON + 10)
    for y in range(rows):
        f = min(n - 1e-6, max(0.0, y / bottom * n))
        i = int(f)
        k = f - i
        a, b = colors[i], colors[min(n, i + 1)]
        sky.fill((round(a[0] + (b[0] - a[0]) * k), round(a[1] + (b[1] - a[1]) * k),
                  round(a[2] + (b[2] - a[2]) * k)), (0, y, sky.get_width(), 1))
    return sky


def _ridge(rng, base, amps, period=LOOP) -> list[float]:
    phase = [rng.uniform(0, 6.28) for _ in amps]
    return [base + sum(a * math.sin(2 * math.pi * f * x / period + p)
                       for a, f, p in zip(amps, (1, 2, 5, 9), phase))
            for x in range(period + 1)]


def _hill(layer, ridge, top, color, step=2) -> None:
    pts = [(x, ridge[x] - top) for x in range(0, len(ridge), step)]
    pts += [(len(ridge) - 1, ridge[-1] - top)]
    gfx.polygon(layer, color, pts + [(len(ridge) - 1, H), (0, H)])


def _acacia(surf, x, ground, size, color, trunk=None) -> None:
    trunk = trunk or color
    h = 18 * size
    gfx.line(surf, trunk, (x, ground), (x + 1, ground - h), max(1, 1.6 * size))
    gfx.line(surf, trunk, (x + 1, ground - h * 0.6), (x - 6 * size, ground - h - 2), 0.8 * size)
    gfx.line(surf, trunk, (x + 1, ground - h * 0.6), (x + 7 * size, ground - h - 1), 0.8 * size)
    w = 30 * size
    top = ground - h - 6 * size
    for k in range(-2, 3):
        gfx.fellipse(surf, color, x + k * w / 6 + 2, top - abs(k) + 3.5 * size, w / 2 + 4, 7 * size)
    gfx.fellipse(surf, color, x, top + 2 + 2.5 * size, w, 5 * size)


def _cloud(color, dark, rng, w) -> pygame.Surface:
    h = w / 3
    s = gfx.surface((w, h + 1))
    blobs = [(rng.uniform(h / 3, w - h / 3), rng.uniform(h / 3, h / 2)) for _ in range(6)]
    for cx, r in blobs:
        gfx.circle(s, dark, (cx, h - r + 1), r)
    for cx, r in blobs:
        gfx.circle(s, color, (cx - 1, h - r - 1), r * 0.92)
    gfx.fill(s, (0, 0, 0, 0), (0, h - 1, w, 3))
    return ui.prep(s)


def _build(kind: str) -> dict:
    p = PALETTES[kind]
    rng = random.Random(7)
    L = {"sky": _sky(p["sky"])}
    try:
        L["sky"] = L["sky"].convert()
    except pygame.error:
        pass

    far = gfx.surface((W, H - FAR_TOP))
    ridge = _ridge(rng, HORIZON - 10, [8, 5, 2], W)
    kili = 470
    for x in range(len(ridge)):
        d = abs(x - kili)
        if d < 170:
            ridge[x] = min(ridge[x], HORIZON - 62 + max(0, d - 26) * 0.42)
    _hill(far, ridge, FAR_TOP, p["far"])
    snow = [(x, ridge[x] - FAR_TOP) for x in range(kili - 44, kili + 45, 2)]
    cap = snow + [(x, y + 5 + 3 * math.sin(x * 0.7)) for x, y in reversed(snow)]
    gfx.polygon(far, p["snow"], cap)
    L["far"] = ui.prep(far)

    mid = gfx.surface((LOOP, H - MID_TOP))
    ridge = _ridge(rng, HORIZON + 14, [6, 4, 2, 1])
    _hill(mid, ridge, MID_TOP, p["mid"])
    if kind == "day":
        for x in range(0, LOOP, 3):
            if rng.random() < 0.25:
                y = ridge[x] - MID_TOP + rng.randint(3, 30)
                gfx.fellipse(mid, p["shade"], x, y, rng.randint(3, 8), 1.2)
    for x in range(30, LOOP - 30):
        if rng.random() < 0.012:
            _acacia(mid, x, ridge[x] + 2 - MID_TOP, rng.uniform(0.7, 1.25), p["tree"], p.get("trunk"))
    L["mid"] = ui.prep(mid)
    L["mid_ridge"] = ridge

    front = gfx.surface((LOOP, H - FRONT_TOP))
    ridge = _ridge(rng, H - 34, [5, 3, 2])
    _hill(front, ridge, FRONT_TOP, p["front"])
    for x in range(50, LOOP - 50, 7):
        if rng.random() < 0.06:
            _acacia(front, x, ridge[x] + 3 - FRONT_TOP, rng.uniform(1.6, 2.2), p.get("front_tree", p["front"]),
                    p.get("trunk", p["front"]))
    for _ in range(140):                                  # grass tufts, drawn once
        x0 = rng.randrange(8, LOOP - 8)
        h = rng.randint(3, 7)
        y = ridge[x0] - FRONT_TOP + 1
        lean = rng.uniform(-1.2, 1.2)
        gfx.line(front, p["front"], (x0, y), (x0 + lean, y - h), 0.7)
        gfx.line(front, p["front"], (x0 + 2, y), (x0 + 2 + lean, y - h + 2), 0.7)
    L["front"] = ui.prep(front)
    L["front_ridge"] = ridge
    L["clouds"] = [(_cloud(p["cloud"], p["cloud_dark"], rng, rng.choice((48, 64, 88))),
                    rng.uniform(0, LOOP), rng.randint(18, 130), rng.uniform(3, 8)) for _ in range(6)]
    L["sun"] = _sun_sprite() if kind == "sunset" else _day_sun_sprite()
    return L


def _get(kind: str) -> dict:
    if kind not in _layers:
        _layers[kind] = _build(kind)
    return _layers[kind]


def _loop_blit(surface, layer, offset: float, top: float) -> None:
    x = -(offset % LOOP)
    gfx.blit(surface, layer, (x, top))
    if x + LOOP < W:
        gfx.blit(surface, layer, (x + LOOP, top))


def _base(kind: str, sun: bool, whole: bool = False) -> pygame.Surface:
    """Sky, sun and far mountains in one opaque picture: one fast blit per frame.
    `whole` also bakes in the hills (for busy screens where the landscape stands still)."""
    L = _get(kind)
    key = ("base", sun, whole)
    if key not in L:
        base = L["sky"].copy()
        if sun and kind == "sunset":
            glow = gfx.surface((200, 200))
            for i in range(14):                         # a soft halo
                gfx.circle(glow, (0xFF, 0xB0, 0x6A, 18), (100, 100), 96 - i * 2.4)
            gfx.place(base, glow, (420, 176), "center")
            gfx.place(base, L["sun"], (420, 176), "center")
        elif sun:
            gfx.place(base, _day_rays(), (560, 52), "center")
            gfx.place(base, L["sun"], (560, 52), "center")
        gfx.blit(base, L["far"], (0, FAR_TOP))
        if whole:
            _loop_blit(base, L["mid"], 0, MID_TOP)
            _loop_blit(base, L["front"], 0, FRONT_TOP)
        try:
            base = base.convert()
        except pygame.error:
            pass
        L[key] = base
    return L[key]


def _day_rays() -> pygame.Surface:
    L = _get("day")
    if "rays" not in L:
        L["rays"] = ui.supersample((110, 110), lambda s: ui.rays(s, (55, 55), 50, (0xF8, 0xF2, 0xC8, 255), 0, 10))
    return L["rays"]


def draw(surface, kind: str, t: float, sun: bool = True, parallax: bool = False) -> None:
    """Draw the landscape `kind` at time `t` (seconds). Without `parallax` the hills
    stand still (cheaper, for the busy board screen); clouds and animals still move."""
    p = PALETTES[kind]
    L = _get(kind)
    surface.blit(_base(kind, sun, not parallax), (0, 0))
    for sprite, x0, y, speed in L["clouds"]:
        w = sprite.get_width() / gfx.S
        x = (x0 + t * speed) % (W + w) - w
        gfx.blit(surface, sprite, (x, y))
    _birds(surface, t, p["bird"])
    if not parallax:
        _animals(surface, t, L["mid_ridge"], 0, p["animal"])
        return
    _loop_blit(surface, L["mid"], t * 6, MID_TOP)
    _animals(surface, t, L["mid_ridge"], t * 6, p["animal"])
    _loop_blit(surface, L["front"], t * 16, FRONT_TOP)


def _sun_sprite() -> pygame.Surface:
    """A glowing sun with a smooth gradient and Africa in it."""
    return ui.supersample((136, 136), _draw_sun)


def _draw_sun(s) -> None:
    r = 66
    c = (r + 2, r + 2)
    steps = 24
    top, bottom = (0xFF, 0xF2, 0xB0), (0xEE, 0x6A, 0x44)
    for i in range(steps):                       # a vertical gradient inside the circle
        k = i / (steps - 1)
        col = tuple(round(top[j] + (bottom[j] - top[j]) * k) for j in range(3))
        gfx.set_clip(s, (0, c[1] - r + i * 2 * r / steps, 2 * r + 4, 2 * r / steps + 1))
        gfx.circle(s, col, c, r)
    s.set_clip(None)
    land = (0xC8, 0x48, 0x4C)
    gfx.polygon(s, land, ui.africa_points(c[0] - 4, c[1] + 4, 1.05))
    gfx.polygon(s, land, [(c[0] - 4 + (lon - 17) * 1.05, c[1] + 4 - (lat - 2) * 1.05) for lon, lat in ui.MADAGASCAR])
    gfx.circle(s, (0xFF, 0xF6, 0xD0), (c[0] - 30, c[1] - 30), 9)


def _day_sun_sprite() -> pygame.Surface:
    def draw(s):
        gfx.circle(s, (0xFF, 0xF6, 0xC0), (22, 22), 20)
        gfx.circle(s, (0xFF, 0xE0, 0x70), (22, 22), 16)
        gfx.circle(s, (0xFF, 0xF0, 0xA8), (18, 18), 6)
    return ui.supersample((44, 44), draw)


def _birds(surface, t, color) -> None:
    for k in range(4):
        speed = 18 + k * 5
        x = (t * speed + k * 190) % (W + 200) - 100
        y = 60 + k * 17 + 4 * math.sin(t * 1.3 + k)
        flap = 2.2 * math.sin(t * 9 + k)
        gfx.lines(surface, color, False, [(x - 4, y + flap), (x - 1.5, y - 0.3), (x, y), (x + 1.5, y - 0.3),
                                          (x + 4, y + flap)], 0.8)


def _animals(surface, t, ridge, offset, color) -> None:
    herd = [("giraffe", 0, 1.0), ("giraffe", 26, 0.8), ("elephant", 300, 1.0), ("elephant", 334, 0.75),
            ("giraffe", 760, 1.0)]
    for kind, start, size in herd:
        world = (start + t * 10) % LOOP
        x = (world - offset) % LOOP
        if x > W + 30:
            continue
        y = ridge[int(world) % LOOP] + 3
        frame = int((t * 2 + start / 7) * 8) % 8               # 8 ready-made walking poses
        gfx.place(surface, _animal_sprite(kind, size, frame, color), (x, y + 1), "midbottom")


_animal_cache: dict = {}


def _animal_sprite(kind: str, size: float, frame: int, color):
    key = (kind, size, frame, color, gfx.S)
    if key not in _animal_cache:
        w, h = (40 * size, 46 * size) if kind == "giraffe" else (40 * size, 28 * size)
        walk = frame / 8 * 2 * math.pi
        draw = (lambda s: _giraffe(s, w / 2, h - 1, size, walk, color)) if kind == "giraffe" else \
            (lambda s: _elephant(s, w / 2, h - 1, size, walk, color))
        _animal_cache[key] = ui.supersample((w, h), draw)
    return _animal_cache[key]


def _giraffe(s, x, y, k, walk, c) -> None:
    bx, by, bw, bh = x, y - 13.5 * k, 14 * k, 7 * k
    gfx.fellipse(s, c, bx, by, bw, bh)
    for i, lx in enumerate((bx - 5 * k, bx - 3 * k, bx + 3 * k, bx + 5 * k)):
        swing = 1.2 * math.sin(walk + i * math.pi / 2) * k
        gfx.line(s, c, (lx, by + 2 * k), (lx + swing, y), 1.0 * k)
    neck_top = (bx + 11 * k, by - 17 * k)
    gfx.line(s, c, (bx + 4 * k, by - 1 * k), neck_top, 2 * k)
    gfx.fellipse(s, c, neck_top[0] + 2 * k, neck_top[1], 6 * k, 3 * k)
    gfx.line(s, c, (neck_top[0], neck_top[1] - 1), (neck_top[0], neck_top[1] - 3.5 * k), 0.8 * k)
    gfx.line(s, c, (bx - 7 * k, by - 1 * k), (bx - 9 * k, by + 4 * k), 0.7 * k)


def _elephant(s, x, y, k, walk, c) -> None:
    bx, by, bw, bh = x, y - 10.5 * k, 18 * k, 11 * k
    for i, lx in enumerate((bx - 6 * k, bx - 3 * k, bx + 2 * k, bx + 5 * k)):
        off = 0.8 * math.sin(walk + i * math.pi / 2) * k
        gfx.frect(s, c, lx - 1.2 * k + off, by, 2.8 * k, y - by)
    gfx.fellipse(s, c, bx, by, bw, bh)
    head = (bx + 9 * k, by - 1.5 * k)
    gfx.circle(s, c, head, 5 * k)
    gfx.lines(s, c, False, [(head[0] + 3 * k, head[1] + 1 * k), (head[0] + 5 * k, head[1] + 5 * k),
                            (head[0] + 5.5 * k, y - 2)], 1.8 * k)
    gfx.fellipse(s, c, head[0] - 3 * k, head[1], 6 * k, 8 * k)
