"""The 3D board: isometric tile blocks on a wooden platform, pawns, a real
3D die that lands on the table, and the scoreboard.

Tiles run around a grid like before (with 8 events: 1-3, then 4, then 5-7 back,
then 8), drawn in isometric 3D: every tile is a little block.
"""

from __future__ import annotations

import math

import pygame

from config import TEXT
from game import gfx, ui

A, B, D = 54, 27, 9                       # half width, half height and depth of a tile block
PLATFORM_DEPTH = 12
BOARD_CENTER = (214, 170)
SCOREBOARD = pygame.Rect(432, 40, 200, 268)
HOP_HEIGHT = 22
LANDED_FILL = ui.GAIN_LIGHT

TILE_TOP = (0xF7, 0xEB, 0xD0)
TILE_LEFT = (0xDB, 0xBC, 0x86)
TILE_RIGHT = (0xB4, 0x8C, 0x58)
WOOD_TOP = (0x7A, 0x4A, 0x2A)
WOOD_SIDE = (0x4E, 0x2C, 0x1A)
WOOD_LINE = (0x8E, 0x5A, 0x34)

_SLOTS = {1: [(0, 0)], 2: [(-11, 0), (11, 0)], 3: [(-13, -2), (13, -2), (0, 7)],
          4: [(-15, 0), (0, -6), (15, 0), (0, 7)], 5: [(-16, 0), (0, -7), (16, 0), (0, 8), (0, 0)]}


class BoardLayout:
    """Where every tile, the Start tile and the middle of the board are on the screen."""

    def __init__(self, n_tiles: int, center=BOARD_CENTER):
        rows = 3 if n_tiles <= 10 else 4
        sides = rows - 2 if n_tiles >= 6 else 0
        top = math.ceil((n_tiles - 2 * sides) / 2)
        bottom = n_tiles - 2 * sides - top
        cols = max(3, top)
        cells = [(0, c) for c in range(top)]
        cells += [(r, cols - 1) for r in range(1, 1 + sides)]
        cells += [(rows - 1, cols - 1 - c) for c in range(bottom)]
        cells += [(rows - 1 - r, 0) for r in range(1, 1 + sides)]
        self.rows, self.cols = rows, cols
        self.cells = cells
        self.start_cell = (0, -1)

        self.ox = self.oy = 0.0
        pts = self.outline()
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.ox = center[0] - (min(xs) + max(xs)) / 2
        self.oy = center[1] - (min(ys) + max(ys) + PLATFORM_DEPTH) / 2

        self.points = [self.iso(r, c) for r, c in cells]
        self.start_point = self.iso(*self.start_cell)
        inner = [(r, c) for r in range(1, rows - 1) for c in range(1, cols - 1)]
        pts = [self.iso(r, c) for r, c in inner] or [self.iso((rows - 1) / 2, (cols - 1) / 2)]
        self.middle = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        self.tiles = [self._rect(p) for p in self.points]
        self.start = self._rect(self.start_point)
        self.center = self._rect(self.middle)

    def iso(self, r: float, c: float) -> tuple[float, float]:
        return (self.ox + (c - r) * A, self.oy + (c + r) * B)

    @staticmethod
    def _rect(p) -> pygame.Rect:
        return pygame.Rect(round(p[0] - A), round(p[1] - B), 2 * A, 2 * B + D)

    def tile_rect(self, tile: int) -> pygame.Rect:
        return self.tiles[tile - 1]

    def point(self, position: int) -> tuple[float, float]:
        return self.start_point if position == 0 else self.points[position - 1]

    def slots(self, position: int, count: int) -> list[tuple[float, float]]:
        x, y = self.point(position)
        offsets = _SLOTS.get(count) or [((i % 3 - 1) * 14, (i // 3) * 7 - 4) for i in range(count)]
        return [(x + dx, y + dy + 2) for dx, dy in offsets[:count]]

    def hop_point(self, position: int) -> tuple[float, float]:
        return self.slots(position, 1)[0]

    def outline(self, m: float = 0.6) -> list[tuple[float, float]]:
        """Corners of the wooden platform: the tile grid plus a bump for the Start tile."""
        r0, r1 = -m, self.rows - 1 + m
        c0, c1 = -m, self.cols - 1 + m
        cs, rs = -1 - m, m
        return [self.iso(r0, cs), self.iso(r0, c1), self.iso(r1, c1), self.iso(r1, c0),
                self.iso(rs, c0), self.iso(rs, cs)]


# ----- Drawing the board ---------------------------------------------------------------

def _block(surface, x, y, top, left, right, a=A - 3, b=B - 2, d=D, outline=ui.INK) -> None:
    t = [(x, y - b), (x + a, y), (x, y + b), (x - a, y)]
    lft = [(x - a, y), (x, y + b), (x, y + b + d), (x - a, y + d)]
    rgt = [(x, y + b), (x + a, y), (x + a, y + d), (x, y + b + d)]
    gfx.polygon(surface, outline, [(x, y - b - 0.8), (x + a + 1, y), (x + a + 1, y + d + 0.3), (x, y + b + d + 1),
                                   (x - a - 1, y + d + 0.3), (x - a - 1, y)])
    gfx.polygon(surface, left, lft)
    gfx.polygon(surface, right, rgt)
    gfx.polygon(surface, top, t)
    gfx.line(surface, ui.shade(top, 1.4), (x - a + 3, y - 0.5), (x, y - b + 1), 0.8)
    gfx.line(surface, outline, (x - a, y), (x, y + b), 0.7)
    gfx.line(surface, outline, (x, y + b), (x + a, y), 0.7)
    gfx.line(surface, outline, (x, y + b), (x, y + b + d), 0.7)


def draw_platform(surface, layout: BoardLayout) -> None:
    pts = layout.outline()
    d = PLATFORM_DEPTH

    def down(q):
        return (q[0], q[1] + d)

    gfx.polygon(surface, ui.shade((0x40, 0x30, 0x20), 0.8),
                [(x + 6, y + d + 6) for x, y in pts])
    for i, j, color in ((1, 2, ui.shade(WOOD_SIDE, 0.8)), (2, 3, WOOD_SIDE), (4, 5, WOOD_SIDE)):
        a, b = pts[i], pts[j]
        gfx.polygon(surface, ui.INK, [(a[0], a[1] - 0.5), (b[0], b[1] - 0.5), (b[0], b[1] + d + 1), (a[0], a[1] + d + 1)])
        gfx.polygon(surface, color, [a, b, (b[0], b[1] + d), (a[0], a[1] + d)])
        for k, stripe in enumerate((ui.GOLD, ui.GAIN, ui.LOSS)):
            o = 3 + k * 3
            gfx.line(surface, stripe if j != 2 else ui.shade(stripe, 0.8), (a[0], a[1] + o), (b[0], b[1] + o), 1.6)
    gfx.polygon(surface, ui.INK, [(x, y) for x, y in pts])
    inner = [(x + (layout.middle[0] - x) * 0.006, y + (layout.middle[1] - y) * 0.012) for x, y in pts]
    gfx.polygon(surface, WOOD_TOP, inner)
    for i in range(1, 10):
        f = i / 10
        r = -0.6 + (layout.rows - 1 + 1.2) * f
        c_from = -1.6 if r < 0.6 else -0.6
        a = layout.iso(r, c_from + 0.03)
        b = layout.iso(r, layout.cols - 1 + 0.57)
        gfx.line(surface, WOOD_LINE if i % 2 else ui.shade(WOOD_TOP, 0.9), a, b, 0.7)


FLIP_TIME = 0.5          # one tile turning over
FLIP_STAGGER = 0.07      # the next tile starts a little later


def draw_tiles(surface, layout: BoardLayout, content, highlight: int | None, landed: int | None,
               t: float, press: dict | None = None, landed_time: float = 0.0,
               events: list | None = None, flip=None, clock: float = 0.0) -> None:
    """`events` is the event on each tile (tile 1 first). `flip` = (old event ids,
    start time): every tile turns over like a card and shows its new event."""
    press = press or {}
    order = sorted(range(len(layout.cells) + 1), key=lambda i: _depth(layout, i))
    for i in order:
        if i == 0:
            x, y = layout.start_point
            _block(surface, x, y, ui.GOLD_LIGHT, ui.GOLD, ui.GOLD_DARK)
            ui.text(surface, TEXT["start"], (x, y), 1, ui.INK, "center", True)
            continue
        number = i
        x, y = layout.points[number - 1]
        event = events[number - 1] if events else content.event_at_tile(number)
        squeeze = 1.0
        if flip is not None:
            p = (clock - flip[1] - (number - 1) * FLIP_STAGGER) / FLIP_TIME
            if 0 < p < 1:
                y -= 7 * math.sin(math.pi * p)          # the tile jumps up while it turns
                squeeze = abs(math.cos(math.pi * p))
                if p < 0.5:
                    event = content.event_by_id(flip[0][number - 1])
            elif p <= 0:
                event = content.event_by_id(flip[0][number - 1])
        y += press.get(number, 0)
        if number == landed:
            rise = 5 * ui.ease_back(min(1.0, landed_time / 0.35))
            y -= rise
            glow = 0.5 + 0.5 * math.sin(t * 6)
            _block(surface, x, y, ui.shade(ui.GAIN_LIGHT, 1.0 + 0.25 * glow), ui.GAIN, ui.GAIN_DARK)
        elif number == highlight:
            _block(surface, x, y, ui.GOLD_LIGHT, TILE_LEFT, TILE_RIGHT)
        else:
            _block(surface, x, y, TILE_TOP, TILE_LEFT, TILE_RIGHT)
        name = ui.event_icon(event)
        ui.text(surface, str(number), (x - 28, y), 1, ui.INK, "center", True)
        if squeeze < 0.999:
            for icon_name, pos, sc in ((name, (x + 4, y - 1), 2 if name not in ("up", "down") else 1.5),
                                       ("up" if event.kind == "good" else "down", (x + 30, y), 1)):
                img = ui.icon(icon_name, sc)
                w = max(1, round(img.get_width() * squeeze))
                gfx.place(surface, pygame.transform.smoothscale(img, (w, img.get_height())), pos, "center")
            if squeeze < 0.35:                          # a sparkle as it turns
                gfx.circle(surface, ui.WHITE, (x + 4, y - 1), 3 * (1 - squeeze / 0.35))
            continue
        ui.draw_icon(surface, name, (x + 4, y - 1), 2 if name not in ("up", "down") else 1.5)
        ui.draw_icon(surface, "up" if event.kind == "good" else "down", (x + 30, y), 1)


def _depth(layout, i) -> float:
    return layout.start_point[1] if i == 0 else layout.points[i - 1][1]


def draw_tokens(surface, layout: BoardLayout, content, positions: dict, hidden: str | None,
                current: str | None, t: float) -> None:
    colors = {c.code: c.color for c in content.countries}
    feet = []
    for position in range(0, content.n_tiles + 1):
        codes = [c for c in content.codes if positions.get(c) == position and c != hidden]
        for code, point in zip(codes, layout.slots(position, len(codes))):
            feet.append((point[1], point, code))
    for _y, point, code in sorted(feet):
        bob = 2 * abs(math.sin(t * 4)) if code == current else 0
        ui.pawn(surface, point, colors[code], 1, lift=bob)
        if code == current:
            top = point[1] - 22 - bob - 3 * abs(math.sin(t * 4))
            gfx.polygon(surface, ui.INK, [(point[0] - 4.5, top - 5.5), (point[0] + 4.5, top - 5.5), (point[0], top + 0.5)])
            gfx.polygon(surface, ui.GOLD, [(point[0] - 3, top - 4.6), (point[0] + 3, top - 4.6), (point[0], top - 1)])


def draw_hopper(surface, layout: BoardLayout, mover: dict, color, time: float, hop: float) -> None:
    step = min(len(mover["path"]) - 1e-6, time / hop)
    index = int(step)
    f = step - index
    before = mover["start"] if index == 0 else mover["path"][index - 1]
    a = layout.hop_point(before)
    b = layout.hop_point(mover["path"][index])
    k = ui.ease_in_out(f)
    x = a[0] + (b[0] - a[0]) * k
    y = a[1] + (b[1] - a[1]) * k
    lift = HOP_HEIGHT * 4 * f * (1 - f)
    squash = 1.0
    if f < 0.12:
        squash = 0.85 + f / 0.12 * 0.15
    elif f > 0.88:
        squash = 1.0 - (f - 0.88) / 0.12 * 0.14
    ui.pawn(surface, (x, y), color, 1, lift=lift, squash=squash)


def landing_press(layout, mover, time: float, hop: float) -> dict:
    press = {}
    done = int(time / hop)
    for i in range(min(done, len(mover["path"]))):
        since = time - (i + 1) * hop
        if 0 <= since < 0.2:
            press[mover["path"][i]] = 2 * math.sin(since / 0.2 * math.pi)
    return press


def draw_label(surface, layout, tile: int, event, t: float) -> None:
    x, y = layout.points[tile - 1]
    pop = ui.ease_back(min(1.0, t / 0.35))
    if pop <= 0.05:
        return
    label = event.title
    w = ui.width(label, 2, True) + 30
    rect = pygame.Rect(0, 0, round(w), 22)
    rect.midbottom = (round(x), round(y - 26 - 10 * pop))
    rect.clamp_ip(pygame.Rect(4, 34, ui.W - 8, ui.H))
    tip = [(x - 5, rect.bottom - 1), (x + 5, rect.bottom - 1), (x, rect.bottom + 6)]
    gfx.polygon(surface, ui.INK, [(tip[0][0] - 1, tip[0][1]), (tip[1][0] + 1, tip[1][1]), (x, tip[2][1] + 1.4)])
    ui.panel(surface, rect, ui.CREAM, ui.INK, radius=11)
    gfx.polygon(surface, ui.CREAM, tip)
    ui.draw_icon(surface, "up" if event.kind == "good" else "down", (rect.x + 12, rect.centery), 1)
    ui.text(surface, label, (rect.x + 20, rect.centery), 2, ui.INK, "midleft", True)


# ----- The 3D die ------------------------------------------------------------------------
# The die lands flat on the table, with the rolled number on its top face.

_FACES = {     # value: (normal, u axis, v axis)
    1: ((0, 0, 1), (1, 0, 0), (0, 1, 0)), 6: ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
    2: ((0, 1, 0), (1, 0, 0), (0, 0, -1)), 5: ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
    3: ((1, 0, 0), (0, 0, -1), (0, 1, 0)), 4: ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
}
_TO_TOP = {2: (0, 0), 5: (math.pi, 0), 1: (-math.pi / 2, 0), 6: (math.pi / 2, 0),
           3: (0, math.pi / 2), 4: (0, -math.pi / 2)}           # (rx, rz) that turn a face to the top
_PIPS = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)],
         4: [(-1, -1), (1, -1), (-1, 1), (1, 1)], 5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)],
         6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}
DIE_SHADES = [(0xC4, 0xAC, 0x8E), (0xDE, 0xCC, 0xB0), (0xF2, 0xE6, 0xD2), (0xFF, 0xFA, 0xEE)]
LIGHT = (-0.35, 0.85, 0.4)
VIEW_TILT = math.radians(30)                    # the same angle as the board's tiles
VIEW_TURN = math.radians(45)


def _rot(v, rx, rz, yaw):
    x, y, z = v
    c, s = math.cos(rz), math.sin(rz)                 # Rz
    x, y = x * c - y * s, x * s + y * c
    c, s = math.cos(rx), math.sin(rx)                 # Rx
    y, z = y * c - z * s, y * s + z * c
    c, s = math.cos(yaw + VIEW_TURN), math.sin(yaw + VIEW_TURN)   # turn around the up axis
    x, z = x * c + z * s, -x * s + z * c
    c, s = math.cos(VIEW_TILT), math.sin(VIEW_TILT)   # seen from above, like the board
    y, z = y * c - z * s, y * s + z * c
    return x, y, z


def die_angles(value: int, spin: float = 0.0, seed: int = 0) -> tuple[float, float, float]:
    """Angles that put `value` on top; `spin` (0..1) adds extra tumbling turns."""
    rx, rz = _TO_TOP.get(int(value), (0, 0))
    turns = (2 + seed % 2, 1 + (seed // 2) % 2, 1 + (seed // 4) % 2)
    return (rx + spin * 2 * math.pi * turns[0], rz + spin * 2 * math.pi * turns[1],
            (seed % 4) * math.pi / 2 + spin * 2 * math.pi * turns[2])


DIE_LIGHT = (0xFF, 0xFB, 0xF2)
DIE_DARK = (0xCF, 0xBE, 0xA3)
DIE_EDGE = (0xB8, 0xA5, 0x88)
PIP = (0x2A, 0x1E, 0x2A)
PIP_ONE = (0xD2, 0x33, 0x33)


def _mix(a, b, k):
    k = min(1.0, max(0.0, k))
    return tuple(round(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _rounded_square(h: float, r: float, steps: int = 5):
    """Points (u, v) of a square with round corners, in face coordinates."""
    pts = []
    for cu, cv, a0 in ((h - r, h - r, 0), (-(h - r), h - r, 90), (-(h - r), -(h - r), 180), (h - r, -(h - r), 270)):
        for i in range(steps + 1):
            a = math.radians(a0 + 90 * i / steps)
            pts.append((cu + math.cos(a) * r, cv + math.sin(a) * r))
    return pts


_FACE_SHAPE = _rounded_square(0.84, 0.3)
_FACE_INNER = _rounded_square(0.66, 0.24)
_PIP_SHAPE = [(math.cos(2 * math.pi * i / 14) * 0.19, math.sin(2 * math.pi * i / 14) * 0.19) for i in range(14)]


def draw_die(surface, center, size: float, angles) -> None:
    """A 3D die with rounded edges (half edge `size`) whose centre is at `center`."""
    cx, cy = center
    rx, rz, yaw = angles
    lx, ly, lz = LIGHT
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)

    def proj(q):
        x, y, _z = _rot(q, rx, rz, yaw)
        return (cx + x * size, cy - y * size)

    # the body: the outline of a cube with rounded corners
    rb = 0.3
    corners = [proj((sx * (1 - rb), sy * (1 - rb), sz * (1 - rb)))
               for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    hull = _hull(corners)
    for color, extra in ((ui.INK, 0.9), (DIE_EDGE, 0.0)):
        gfx.polygon(surface, color, hull)
        gfx.lines(surface, color, True, hull, 2 * rb * size + extra)
        for q in hull:
            gfx.circle(surface, color, q, rb * size + extra / 2)

    faces = []
    for value, (n, u, v) in _FACES.items():
        nx, ny, nz = _rot(n, rx, rz, yaw)
        if nz <= 0.03:
            continue
        light = (nx * lx + ny * ly + nz * lz) / ln
        faces.append((nz, value, n, u, v, light))
    faces.sort()
    for nz, value, n, u, v, light in faces:
        def at(pu, pv, lift=1.0):
            return proj([n[i] * lift + pu * u[i] + pv * v[i] for i in range(3)])
        tone = _mix(DIE_DARK, DIE_LIGHT, (light + 0.25) / 1.15)
        edge = _mix(DIE_EDGE, tone, 0.45)
        gfx.polygon(surface, edge, [at(pu, pv) for pu, pv in _FACE_SHAPE])
        gfx.polygon(surface, tone, [at(pu * 0.94, pv * 0.94) for pu, pv in _FACE_SHAPE])
        gfx.polygon(surface, _mix(tone, (255, 255, 255), 0.25 * max(0.0, light)),
                    [at(pu - 0.05, pv + 0.05) for pu, pv in _FACE_INNER])
        if nz < 0.12:
            continue
        pip = PIP_ONE if value == 1 else PIP
        for pu, pv in _PIPS[value]:
            ou, ov = 0.5 * pu, 0.5 * pv
            gfx.polygon(surface, _mix(tone, PIP, 0.35), [at(ou + a * 1.25, ov + b * 1.25) for a, b in _PIP_SHAPE])
            gfx.polygon(surface, pip, [at(ou + a, ov + b) for a, b in _PIP_SHAPE])
            gfx.polygon(surface, _mix(pip, (255, 255, 255), 0.35),
                        [at(ou + a * 0.35 + 0.05, ov + b * 0.35 - 0.06) for a, b in _PIP_SHAPE])


def _hull(points):
    pts = sorted(set((round(x, 3), round(y, 3)) for x, y in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for q in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]


# ----- Scoreboard ------------------------------------------------------------------------

def draw_scoreboard(surface, content, scores: dict, leaders: list[str], current: str | None,
                    t: float = 0.0, flash: str | None = None, flash_time: float = 0.0) -> None:
    box = SCOREBOARD
    n = len(content.countries)
    row_h = min(46, (box.h - 34) // max(1, n))
    box = pygame.Rect(box.x, box.y, box.w, 34 + row_h * n + 6)
    ui.panel(surface, box, ui.CREAM, radius=10)
    ui.kente(surface, (box.x + 6, box.y + 4, box.w - 12, 7), t * 8)
    ui.text(surface, TEXT["scoreboard_title"], (box.centerx, box.y + 21), 2, ui.INK, "center", True)
    top = max(1, max(abs(v) for v in scores.values()) if scores else 1)
    for i, country in enumerate(content.countries):
        row = pygame.Rect(box.x + 5, box.y + 32 + i * row_h, box.w - 10, row_h - 3)
        code = country.code
        if code == current:
            ui.panel(surface, row, ui.GOLD_LIGHT, ui.GOLD_DARK, radius=7, shadow=False)
        if code == flash and flash_time < 0.6:
            k = 0.5 + 0.5 * math.cos(flash_time * 20)
            gfx.rect(surface, ui.shade(ui.GOLD_LIGHT, 1 + 0.6 * k), row.inflate(-4, -4), 0, 6)
        ui.pawn(surface, (row.x + 10, row.bottom - 4), country.color, 1, shadow=False,
                lift=2 * abs(math.sin(t * 4)) if code == current else 0)
        name = ui.text(surface, country.name, (row.x + 22, row.y + 5), 2, ui.INK, bold=True)
        if code in leaders:
            ui.draw_icon(surface, "crown", (name.right + 9, name.y + 6), 1.2)
        value = scores.get(code, 0)
        shown = round(value)
        num = ui.text(surface, ui.signed_pct(shown), (row.right - 4, row.bottom - 4), 2,
                      ui.value_color(shown), "bottomright", True)
        track = pygame.Rect(row.x + 22, row.bottom - 10, max(10, num.x - row.x - 28), 6)
        gfx.rect(surface, ui.INK, track.inflate(2, 2), 0, 4)
        gfx.rect(surface, ui.CREAM_DARK, track, 0, 3)
        if value:
            fill = max(3, round(track.w * min(1.0, abs(value) / max(6, top))))
            col = ui.value_color(value)
            gfx.rect(surface, col, (track.x, track.y, fill, track.h), 0, 3)
            gfx.rect(surface, ui.shade(col, 1.4), (track.x + 1, track.y + 1, max(1, fill - 2), 2), 0, 1)
