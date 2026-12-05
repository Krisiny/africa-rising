"""Animated pixel-art landscapes behind the screens.

"sunset": a purple and orange sky, a big striped sun with Africa in it,
Kilimanjaro, acacia trees, giraffes and elephants walking, birds and clouds.
"day": the same savanna under a blue midday sky (behind the board).

Everything that never moves is drawn once into layers; each frame only
blits those layers at a moving offset (parallax), so it is very cheap.
"""

from __future__ import annotations

import math
import random

import pygame

from game import ui

W, H = ui.W, ui.H
LOOP = 2 * W                       # moving layers repeat every 1280 pixels

BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

PALETTES = {
    "sunset": {
        "sky": [(0x2B, 0x1B, 0x4E), (0x4D, 0x22, 0x63), (0x7E, 0x2C, 0x6E), (0xB6, 0x3A, 0x62),
                (0xE5, 0x5B, 0x4D), (0xF5, 0x8B, 0x45), (0xFB, 0xBD, 0x5A), (0xFF, 0xE0, 0x8A)],
        "far": (0x7A, 0x2E, 0x62), "snow": (0xD9, 0x8A, 0x9A),
        "mid": (0x4E, 0x1B, 0x4C), "tree": (0x33, 0x10, 0x36), "front": (0x22, 0x0B, 0x25),
        "grass": (0x3A, 0x12, 0x3A), "cloud": (0xF7, 0x9A, 0x7A), "cloud_dark": (0xC4, 0x5A, 0x6E),
        "bird": (0x2B, 0x10, 0x30), "animal": (0x3A, 0x13, 0x3E),
    },
    "day": {
        "sky": [(0x3E, 0x9A, 0xDB), (0x52, 0xAD, 0xE4), (0x6C, 0xC0, 0xEB), (0x8C, 0xD2, 0xF0),
                (0xAD, 0xE2, 0xF2), (0xCF, 0xEE, 0xEE), (0xEA, 0xF4, 0xDC)],
        "far": (0x8E, 0xA8, 0xCC), "snow": (0xF2, 0xF6, 0xFF),
        "mid": (0xD6, 0xA8, 0x4E), "tree": (0x4E, 0x78, 0x2C), "front": (0xB0, 0x7A, 0x32),
        "grass": (0x8E, 0x5E, 0x22), "cloud": (0xFF, 0xFF, 0xFF), "cloud_dark": (0xD4, 0xE6, 0xF2),
        "bird": (0x3A, 0x3A, 0x4A), "animal": (0x8A, 0x5A, 0x2A), "trunk": (0x6A, 0x42, 0x22),
        "shade": (0xC0, 0x90, 0x3E), "front_tree": (0x3A, 0x5E, 0x22),
    },
}

HORIZON = 262                      # where the far mountains stand
_layers: dict[str, dict] = {}


def _band_sky(colors) -> pygame.Surface:
    """Sky in bands with an ordered dither between them (a smooth pixel-art gradient)."""
    sky = pygame.Surface((W, H))
    n = len(colors) - 1
    top, bottom = 0, HORIZON + 10
    for y in range(H):
        f = min(n - 1e-6, max(0.0, (y - top) / (bottom - top) * n))
        i = int(f)
        frac = f - i
        a, b = colors[i], colors[min(n, i + 1)]
        # dithered: each pixel takes a or b depending on the Bayer threshold
        row_a = pygame.Color(*a)
        row_b = pygame.Color(*b)
        sky.fill(row_a, (0, y, W, 1))
        level = int(frac * 16)
        if level:
            for x0 in range(4):
                if BAYER[y % 4][x0] < level:
                    for x in range(x0, W, 4):
                        sky.set_at((x, y), row_b)
    return sky


def _ridge(rng, base, amps, period=LOOP, phase=None) -> list[float]:
    phase = phase or [rng.uniform(0, 6.28) for _ in amps]
    return [base + sum(a * math.sin(2 * math.pi * (k + 1) * x / period * f + p)
                       for k, (a, f, p) in enumerate(zip(amps, (1, 2, 5, 9), phase)))
            for x in range(period)]


def _acacia(surf, x, ground, size, color, trunk=None) -> None:
    trunk = trunk or color
    h = int(18 * size)
    pygame.draw.line(surf, trunk, (x, ground), (x + 1, ground - h), max(1, int(2 * size)))
    pygame.draw.line(surf, trunk, (x + 1, ground - h * 0.6), (x - int(6 * size), ground - h - 2), 1)
    pygame.draw.line(surf, trunk, (x + 1, ground - h * 0.6), (x + int(7 * size), ground - h - 1), 1)
    w = int(30 * size)
    top = ground - h - int(6 * size)
    for k in range(-2, 3):
        pygame.draw.ellipse(surf, color, (x - w // 2 + k * w // 6, top - abs(k), w // 2 + 4, int(7 * size)))
    pygame.draw.ellipse(surf, color, (x - w // 2, top + 2, w, int(5 * size)))


def _cloud(color, dark, rng, w) -> pygame.Surface:
    h = w // 3
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for _ in range(6):
        r = rng.randint(h // 3, h // 2)
        cx = rng.randint(r, w - r)
        pygame.draw.circle(s, dark, (cx, h - r + 1), r)
    for _ in range(6):
        r = rng.randint(h // 3, h // 2)
        cx = rng.randint(r, w - r)
        pygame.draw.circle(s, color, (cx, h - r - 1), r)
    s.fill((0, 0, 0, 0), (0, h - 2, w, 2))
    return ui.prep(s)


def _build(kind: str) -> dict:
    p = PALETTES[kind]
    rng = random.Random(7)
    layers = {"sky": _band_sky(p["sky"])}

    # far mountains with Kilimanjaro's snowy top (static)
    far = pygame.Surface((W, H), pygame.SRCALPHA)
    ridge = _ridge(rng, HORIZON - 10, [8, 5, 2], W)
    pts = [(x, ridge[x]) for x in range(W)]
    kili_x = 470
    for i, (x, y) in enumerate(pts):
        d = abs(x - kili_x)
        if d < 170:
            pts[i] = (x, min(y, HORIZON - 62 + max(0, d - 26) * 0.42 + (2 if d < 26 and x % 9 < 3 else 0)))
    pygame.draw.polygon(far, p["far"], pts + [(W, H), (0, H)])
    snow = [(x, y) for x, y in pts if abs(x - kili_x) < 44]
    if snow:
        cap = snow + [(x, y + 5 + 4 * ((x // 5) % 2)) for x, y in reversed(snow)]
        pygame.draw.polygon(far, p["snow"], cap)
    layers["far"] = ui.prep(far)

    # middle hills with acacia trees (moves slowly)
    mid = pygame.Surface((LOOP, H), pygame.SRCALPHA)
    ridge = _ridge(rng, HORIZON + 14, [6, 4, 2, 1])
    pygame.draw.polygon(mid, p["mid"], [(x, ridge[x]) for x in range(LOOP)] + [(LOOP, H), (0, H)])
    if kind == "day":
        for x in range(0, LOOP, 3):          # darker grass streaks
            if rng.random() < 0.25:
                y = int(ridge[x]) + rng.randint(3, 30)
                mid.fill(p["shade"], (x, y, rng.randint(2, 6), 1))
    for x in range(30, LOOP - 30, 1):
        if rng.random() < 0.012:
            _acacia(mid, x, int(ridge[x]) + 2, rng.uniform(0.7, 1.25), p["tree"], p.get("trunk"))
    layers["mid"] = ui.prep(mid)
    layers["mid_ridge"] = ridge

    # front ground (moves faster)
    front = pygame.Surface((LOOP, H), pygame.SRCALPHA)
    ridge = _ridge(rng, H - 34, [5, 3, 2])
    pygame.draw.polygon(front, p["front"], [(x, ridge[x]) for x in range(LOOP)] + [(LOOP, H), (0, H)])
    for x in range(0, LOOP, 7):
        if rng.random() < 0.06:
            _acacia(front, x, int(ridge[x]) + 3, rng.uniform(1.6, 2.2), p.get("front_tree", p["front"]),
                    p.get("trunk", p["front"]))
    layers["front"] = ui.prep(front)
    layers["front_ridge"] = ridge
    layers["tufts"] = [(rng.randrange(LOOP), rng.uniform(0, 6.3), rng.randint(3, 7)) for _ in range(90)]

    layers["clouds"] = [(_cloud(p["cloud"], p["cloud_dark"], rng, rng.choice((48, 64, 88))),
                         rng.uniform(0, LOOP), rng.randint(18, 130), rng.uniform(3, 8)) for _ in range(6)]
    return layers


def _get(kind: str) -> dict:
    if kind not in _layers:
        _layers[kind] = _build(kind)
    return _layers[kind]


def _loop_blit(surface, layer, offset: float) -> None:
    x = -int(offset) % LOOP
    surface.blit(layer, (x - LOOP, 0))
    if x < W:
        surface.blit(layer, (x, 0))


def draw(surface, kind: str, t: float, sun: bool = True) -> None:
    """Draw the landscape `kind` at time `t` (seconds)."""
    p = PALETTES[kind]
    L = _get(kind)
    surface.blit(L["sky"], (0, 0))
    if sun:
        if kind == "sunset":
            _striped_sun(surface, (420, 176), 66, t)
        else:
            _day_sun(surface, (560, 52), t)
    for sprite, x0, y, speed in L["clouds"]:
        x = (x0 + t * speed) % (W + sprite.get_width()) - sprite.get_width()
        surface.blit(sprite, (round(x), y))
    _birds(surface, t, p["bird"])
    surface.blit(L["far"], (0, 0))
    _loop_blit(surface, L["mid"], t * 6)
    _animals(surface, t, L["mid_ridge"], t * 6, p["animal"])
    _loop_blit(surface, L["front"], t * 16)
    ridge = L["front_ridge"]
    off = int(t * 16)
    for x0, phase, h in L["tufts"]:            # grass swaying in the wind
        lx = (x0 - off) % LOOP
        if lx >= W:
            continue
        y = int(ridge[(lx + off) % LOOP]) + 1
        sway = round(1.5 * math.sin(t * 2.2 + phase))
        pygame.draw.line(surface, p["front"], (lx, y), (lx + sway, y - h))
        pygame.draw.line(surface, p["front"], (lx + 2, y), (lx + 2 + sway, y - h + 2))


def _striped_sun(surface, center, r, t) -> None:
    """A retro sun with Africa in it and see-through stripes across its lower half."""
    glow = r + 10 + round(2 * math.sin(t * 1.6))
    size = 2 * (r + 13)
    sun = pygame.Surface((size, size), pygame.SRCALPHA)
    c = (size // 2, size // 2)
    pygame.draw.circle(sun, (0xFF, 0xA0, 0x60), c, glow)
    bands = [(0xFF, 0xF0, 0xA8), (0xFF, 0xD8, 0x70), (0xFF, 0xB8, 0x50), (0xFA, 0x8E, 0x42), (0xEE, 0x6A, 0x44)]
    for i, col in enumerate(bands):
        top = c[1] - r + i * 2 * r // len(bands)
        sun.set_clip(pygame.Rect(0, top, size, 2 * r // len(bands) + 1))
        pygame.draw.circle(sun, col, c, r)
    sun.set_clip(None)
    land = (0xC8, 0x48, 0x4C)
    pygame.draw.polygon(sun, land, ui.africa_points(c[0] - 4, c[1] + 4, 1.05))
    pygame.draw.polygon(sun, land, [(c[0] - 4 + (lon - 17) * 1.05, c[1] + 4 - (lat - 2) * 1.05)
                                    for lon, lat in ui.MADAGASCAR])
    k = 0
    for y in range(c[1] + 4, size, 7):              # the stripes slide down slowly
        yy = y + int(t * 6) % 7
        sun.fill((0, 0, 0, 0), (0, yy, size, 1 + k // 2))
        k += 1
    surface.blit(sun, (center[0] - c[0], center[1] - c[1]))


def _sky_at(surface, x, y):
    return surface.get_at((max(0, x), y))[:3]


def _day_sun(surface, center, t) -> None:
    cx, cy = center
    ui.rays(surface, center, 44, (0xF8, 0xF2, 0xC8), t * 0.15, 10)
    pygame.draw.circle(surface, (0xFF, 0xF6, 0xC0), center, 20)
    pygame.draw.circle(surface, (0xFF, 0xE0, 0x70), center, 16)


def _birds(surface, t, color) -> None:
    for k in range(4):
        speed = 18 + k * 5
        x = (t * speed + k * 190) % (W + 200) - 100
        y = 60 + k * 17 + 4 * math.sin(t * 1.3 + k)
        flap = int(t * 6 + k) % 2
        dy = -2 if flap else 1
        pygame.draw.line(surface, color, (x - 4, y + dy), (x, y))
        pygame.draw.line(surface, color, (x, y), (x + 4, y + dy))


def _animals(surface, t, ridge, offset, color) -> None:
    """A giraffe family and two elephants walking along the hills."""
    herd = [("giraffe", 0, 1.0), ("giraffe", 26, 0.8), ("elephant", 300, 1.0), ("elephant", 334, 0.75),
            ("giraffe", 760, 1.0)]
    walk = t * 4
    for kind, start, size in herd:
        world = (start + t * 10) % LOOP               # they walk to the right, a bit faster than the hills
        x = (world - offset) % LOOP
        if x > W + 30:
            continue
        y = int(ridge[int(world) % LOOP]) + 3
        step = int(walk + start) % 2
        if kind == "giraffe":
            _giraffe(surface, round(x), y, size, step, color)
        else:
            _elephant(surface, round(x), y, size, step, color)


def _giraffe(s, x, y, k, step, c) -> None:
    body = pygame.Rect(0, 0, round(14 * k), round(7 * k))
    body.midbottom = (x, y - round(10 * k))
    pygame.draw.ellipse(s, c, body)
    for i, lx in enumerate((body.x + 2, body.x + 4, body.right - 4, body.right - 2)):
        swing = (1 if (i + step) % 2 else -1)
        pygame.draw.line(s, c, (lx, body.bottom - 2), (lx + swing, y))
    neck_top = (body.right + round(4 * k), body.y - round(14 * k))
    pygame.draw.line(s, c, (body.right - 3, body.y + 2), neck_top, max(1, round(2 * k)))
    pygame.draw.rect(s, c, (neck_top[0] - 1, neck_top[1] - 2, round(6 * k), max(2, round(3 * k))))
    pygame.draw.line(s, c, (neck_top[0], neck_top[1] - 2), (neck_top[0], neck_top[1] - 4))
    pygame.draw.line(s, c, (body.x, body.y + 2), (body.x - 2, body.y + 6))


def _elephant(s, x, y, k, step, c) -> None:
    body = pygame.Rect(0, 0, round(18 * k), round(11 * k))
    body.midbottom = (x, y - round(5 * k))
    pygame.draw.ellipse(s, c, body)
    for i, lx in enumerate((body.x + 3, body.x + 6, body.right - 7, body.right - 4)):
        off = 1 if (i + step) % 2 else 0
        pygame.draw.rect(s, c, (lx - 1 + off, body.bottom - 3, max(2, round(3 * k)), y - body.bottom + 3))
    head = (body.right, body.y + round(4 * k))
    pygame.draw.circle(s, c, head, max(2, round(5 * k)))
    pygame.draw.line(s, c, (head[0] + round(3 * k), head[1]), (head[0] + round(5 * k), y - 2), max(1, round(2 * k)))
    pygame.draw.ellipse(s, c, (head[0] - round(6 * k), head[1] - round(4 * k), round(6 * k), round(8 * k)))
