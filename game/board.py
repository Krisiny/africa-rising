"""The 3D board: isometric tile blocks on a wooden platform, pawns, a real
3D die and the scoreboard.

Tiles run around a grid like before (with 8 events: 1-3, then 4, then 5-7 back,
then 8), but the grid is drawn in isometric 3D: every tile is a little block.
"""

from __future__ import annotations

import math

import pygame

from config import TEXT
from game import ui

A, B, D = 54, 27, 9                       # half width, half height and depth of a tile block
PLATFORM_DEPTH = 12
BOARD_CENTER = (214, 170)
SCOREBOARD = pygame.Rect(432, 40, 200, 268)
HOP_HEIGHT = 22                           # how high a pawn jumps from tile to tile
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
        self.cells = cells                        # (row, col) of tile 1, 2, ...
        self.start_cell = (0, -1)

        self.ox = self.oy = 0.0                    # centre the whole platform on `center`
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
        self.tiles = [self._rect(p) for p in self.points]          # bounding boxes (for taps/tests)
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

    def slots(self, position: int, count: int) -> list[tuple[int, int]]:
        """Feet positions for `count` pawns on a tile (or on Start)."""
        x, y = self.point(position)
        offsets = _SLOTS.get(count) or [((i % 3 - 1) * 14, (i // 3) * 7 - 4) for i in range(count)]
        return [(round(x + dx), round(y + dy + 2)) for dx, dy in offsets[:count]]

    def hop_point(self, position: int) -> tuple[int, int]:
        return self.slots(position, 1)[0]

    def outline(self, m: float = 0.6) -> list[tuple[float, float]]:
        """Corners of the wooden platform: the tile grid plus a bump for the Start tile."""
        r0, r1 = -m, self.rows - 1 + m
        c0, c1 = -m, self.cols - 1 + m
        cs, rs = -1 - m, m
        return [self.iso(r0, cs), self.iso(r0, c1), self.iso(r1, c1), self.iso(r1, c0),
                self.iso(rs, c0), self.iso(rs, cs)]


# ----- Drawing the board ---------------------------------------------------------------

def _block(surface, x, y, top, left, right, a=A - 3, b=B - 2, d=D, outline=ui.INK) -> list:
    x, y = round(x), round(y)
    t = [(x, y - b), (x + a, y), (x, y + b), (x - a, y)]
    lft = [(x - a, y), (x, y + b), (x, y + b + d), (x - a, y + d)]
    rgt = [(x, y + b), (x + a, y), (x + a, y + d), (x, y + b + d)]
    pygame.draw.polygon(surface, left, lft)
    pygame.draw.polygon(surface, right, rgt)
    pygame.draw.polygon(surface, top, t)
    pygame.draw.line(surface, ui.shade(top, 1.4), (x - a + 2, y), (x, y - b + 1))
    pygame.draw.polygon(surface, outline, [(x, y - b), (x + a, y), (x + a, y + d), (x, y + b + d),
                                           (x - a, y + d), (x - a, y)], 1)
    pygame.draw.line(surface, outline, (x - a, y), (x, y + b))
    pygame.draw.line(surface, outline, (x, y + b), (x + a, y))
    pygame.draw.line(surface, outline, (x, y + b), (x, y + b + d))
    return t


def draw_platform(surface, layout: BoardLayout) -> None:
    """The wooden platform the tiles stand on (with kente-coloured edges)."""
    pts = layout.outline()
    d = PLATFORM_DEPTH
    down = lambda p: (p[0], p[1] + d)
    pygame.draw.polygon(surface, ui.shade((0x40, 0x30, 0x20), 0.8), [(x + 6, y + d + 6) for x, y in pts])
    # the sides you can see: right side (index 1-2), front (2-3) and the front of the Start bump (4-5)
    for i, j, color in ((1, 2, ui.shade(WOOD_SIDE, 0.8)), (2, 3, WOOD_SIDE), (4, 5, WOOD_SIDE)):
        a, b = pts[i], pts[j]
        pygame.draw.polygon(surface, color, [a, b, down(b), down(a)])
        for k, stripe in enumerate((ui.GOLD, ui.GAIN, ui.LOSS)):
            o = 3 + k * 3
            pygame.draw.line(surface, stripe if j != 2 else ui.shade(stripe, 0.8), (a[0], a[1] + o), (b[0], b[1] + o), 2)
        pygame.draw.polygon(surface, ui.INK, [a, b, down(b), down(a)], 1)
    pygame.draw.polygon(surface, WOOD_TOP, pts)
    for i in range(1, 10):                                        # wood grain
        f = i / 10
        r = -0.6 + (layout.rows - 1 + 1.2) * f
        c_from = -1.6 if r < 0.6 else -0.6
        a = layout.iso(r, c_from)
        b = layout.iso(r, layout.cols - 1 + 0.6)
        pygame.draw.line(surface, WOOD_LINE if i % 2 else ui.shade(WOOD_TOP, 0.9), a, b)
    pygame.draw.polygon(surface, ui.INK, pts, 1)


def draw_tiles(surface, layout: BoardLayout, content, highlight: int | None, landed: int | None,
               t: float, press: dict | None = None, landed_time: float = 0.0) -> None:
    """Every tile block with its number, icon and good/bad arrow. The tile that was
    just landed on rises and turns green; the current team's tile glows gold."""
    press = press or {}
    order = sorted(range(len(layout.cells) + 1), key=lambda i: _depth(layout, i))
    for i in order:
        if i == 0:                                     # the Start tile
            x, y = layout.start_point
            _block(surface, x, y, ui.GOLD_LIGHT, ui.GOLD, ui.GOLD_DARK)
            ui.text(surface, TEXT["start"], (x, y), 1, ui.INK, "center", True)
            continue
        number = i
        x, y = layout.points[number - 1]
        event = content.event_at_tile(number)
        y += press.get(number, 0)
        if number == landed:
            rise = 5 * ui.ease_back(min(1.0, landed_time / 0.35))
            y -= rise
            glow = 0.5 + 0.5 * math.sin(t * 6)
            top = ui.shade(ui.GAIN_LIGHT, 1.0 + 0.25 * glow)
            _block(surface, x, y, top, ui.GAIN, ui.GAIN_DARK)
        elif number == highlight:
            _block(surface, x, y, ui.GOLD_LIGHT, TILE_LEFT, TILE_RIGHT)
        else:
            _block(surface, x, y, TILE_TOP, TILE_LEFT, TILE_RIGHT)
        ui.draw_icon(surface, ui.event_icon(event), (x + 4, y - 1), 2 if ui.event_icon(event) not in ("up", "down") else 1)
        ui.text(surface, str(number), (x - 28, y), 1, ui.INK, "center", True)
        good = event.kind == "good"
        ui.draw_icon(surface, "up" if good else "down", (x + 30, y), 1)


def _depth(layout, i) -> float:
    return layout.start_point[1] if i == 0 else layout.points[i - 1][1]


def draw_tokens(surface, layout: BoardLayout, content, positions: dict, hidden: str | None,
                current: str | None, t: float) -> None:
    """All pawns except `hidden` (the one that is hopping), back to front."""
    colors = {c.code: c.color for c in content.countries}
    feet = []
    for position in range(0, content.n_tiles + 1):
        codes = [c for c in content.codes if positions.get(c) == position and c != hidden]
        for code, point in zip(codes, layout.slots(position, len(codes))):
            feet.append((point[1], point, code))
    for _y, point, code in sorted(feet):
        bob = 2 * abs(math.sin(t * 4)) if code == current else 0
        ui.pawn(surface, point, colors[code], 1, lift=bob)
        if code == current:                               # a bouncing marker over the current team
            top = point[1] - 22 - bob - 3 * abs(math.sin(t * 4))
            pygame.draw.polygon(surface, ui.INK, [(point[0] - 4, top - 5), (point[0] + 4, top - 5), (point[0], top)])
            pygame.draw.polygon(surface, ui.GOLD, [(point[0] - 2, top - 4), (point[0] + 2, top - 4), (point[0], top - 1)])


def draw_hopper(surface, layout: BoardLayout, mover: dict, color, time: float, hop: float) -> None:
    """The pawn hopping from tile to tile, with a shadow and a little squash on landing."""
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
        squash = 0.8 + f / 0.12 * 0.2
    elif f > 0.88:
        squash = 1.0 - (f - 0.88) / 0.12 * 0.18
    ui.pawn(surface, (x, y), color, 1, lift=lift, squash=squash)


def landing_press(layout, mover, time: float, hop: float) -> dict:
    """Tiles dip by a pixel or two just after a pawn lands on them."""
    press = {}
    done = int(time / hop)
    for i in range(min(done, len(mover["path"]))):
        since = time - (i + 1) * hop
        if 0 <= since < 0.18:
            press[mover["path"][i]] = 2 if since < 0.09 else 1
    return press


def draw_label(surface, layout, tile: int, event, t: float) -> None:
    """The event's title in a speech bubble above a tile."""
    x, y = layout.points[tile - 1]
    pop = ui.ease_back(min(1.0, t / 0.35))
    if pop <= 0.05:
        return
    label = event.title
    w = ui.width(label, 2, True) + 26
    rect = pygame.Rect(0, 0, w, 22)
    rect.midbottom = (round(x), round(y - 26 - 10 * pop))
    rect.clamp_ip(pygame.Rect(4, 34, ui.W - 8, ui.H))
    ui.panel(surface, rect, ui.CREAM, ui.INK, chamfer=3)
    tip = [(x - 5, rect.bottom - 1), (x + 5, rect.bottom - 1), (x, rect.bottom + 6)]
    pygame.draw.polygon(surface, ui.CREAM, tip)
    pygame.draw.lines(surface, ui.INK, False, [tip[0], tip[2], tip[1]])
    good = event.kind == "good"
    ui.draw_icon(surface, "up" if good else "down", (rect.x + 10, rect.centery), 1)
    ui.text(surface, label, (rect.x + 18, rect.centery), 2, ui.INK, "midleft", True)


# ----- The 3D die ------------------------------------------------------------------------

_FACES = {     # value: (normal, u axis, v axis)
    1: ((0, 0, 1), (1, 0, 0), (0, 1, 0)), 6: ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
    2: ((0, 1, 0), (1, 0, 0), (0, 0, -1)), 5: ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
    3: ((1, 0, 0), (0, 0, -1), (0, 1, 0)), 4: ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
}
_TO_FRONT = {1: (0, 0), 6: (0, math.pi), 2: (math.pi / 2, 0), 5: (-math.pi / 2, 0),
             3: (0, -math.pi / 2), 4: (0, math.pi / 2)}          # (rx, ry) that turn a face to the viewer
_PIPS = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)],
         4: [(-1, -1), (1, -1), (-1, 1), (1, 1)], 5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)],
         6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}
DIE_SHADES = [(0xC9, 0xB2, 0x92), (0xE6, 0xD6, 0xBA), (0xF6, 0xEC, 0xD8), (0xFF, 0xFA, 0xEE)]
LIGHT = (-0.45, 0.75, 0.5)


def _rot(v, rx, ry, rz):
    x, y, z = v
    c, s = math.cos(ry), math.sin(ry)                 # Ry
    x, z = x * c + z * s, -x * s + z * c
    c, s = math.cos(rx), math.sin(rx)                 # Rx
    y, z = y * c - z * s, y * s + z * c
    c, s = math.cos(rz), math.sin(rz)                 # Rz
    x, y = x * c - y * s, x * s + y * c
    c, s = math.cos(0.5), math.sin(0.5)               # tilt: seen a little from above
    y, z = y * c - z * s, y * s + z * c
    c, s = math.cos(0.55), math.sin(0.55)             # and a little from the side
    x, z = x * c + z * s, -x * s + z * c
    return x, y, z


def die_angles(value: int, spin: float = 0.0, seed: int = 0) -> tuple[float, float, float]:
    """Angles that show `value` to the viewer; `spin` (0..1) adds extra tumbling turns."""
    rx, ry = _TO_FRONT.get(int(value), (0, 0))
    turns = (2 + seed % 2, 1 + (seed // 2) % 2, 1 + (seed // 4) % 2)
    return (rx + spin * 2 * math.pi * turns[0], ry + spin * 2 * math.pi * turns[1],
            (seed % 4) * math.pi / 2 * 0 + spin * 2 * math.pi * turns[2])


def draw_die(surface, center, size: float, angles) -> None:
    """A 3D die (half edge `size`) turned by `angles`, with shaded faces and pips."""
    cx, cy = center
    rx, ry, rz = angles
    lx, ly, lz = LIGHT
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    faces = []
    for value, (n, u, v) in _FACES.items():
        nx, ny, nz = _rot(n, rx, ry, rz)
        if nz <= 0.02:
            continue
        corners = []
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = [n[i] + su * u[i] + sv * v[i] for i in range(3)]
            x, y, z = _rot(p, rx, ry, rz)
            corners.append((cx + x * size, cy - y * size))
        light = (nx * lx + ny * ly + nz * lz) / ln
        tone = DIE_SHADES[max(0, min(3, int((light + 0.3) * 3)))]
        faces.append((nz, value, n, u, v, corners, tone))
    faces.sort()
    for nz, value, n, u, v, corners, tone in faces:
        pygame.draw.polygon(surface, tone, corners)
        pygame.draw.polygon(surface, ui.INK, corners, 1)
        if nz < 0.25:
            continue
        r = max(1, round(size * 0.17 * min(1.0, nz + 0.3)))
        for pu, pv in _PIPS[value]:
            p = [n[i] + 0.55 * (pu * u[i] + pv * v[i]) for i in range(3)]
            x, y, _z = _rot(p, rx, ry, rz)
            pygame.draw.circle(surface, ui.LOSS if value == 1 else ui.INK, (round(cx + x * size), round(cy - y * size)), r)


# ----- Scoreboard ------------------------------------------------------------------------

def draw_scoreboard(surface, content, scores: dict, leaders: list[str], current: str | None,
                    t: float = 0.0, flash: str | None = None, flash_time: float = 0.0) -> None:
    """GDP growth per team: pawn, name, a little bar and the number. The leader
    gets a crown, the team whose turn it is a gold row."""
    box = SCOREBOARD
    n = len(content.countries)
    row_h = min(46, (box.h - 34) // max(1, n))
    box = pygame.Rect(box.x, box.y, box.w, 34 + row_h * n + 6)
    ui.panel(surface, box, ui.CREAM)
    ui.kente(surface, (box.x + 1, box.y + 1, box.w - 2, 7), t * 8)
    ui.text(surface, TEXT["scoreboard_title"], (box.centerx, box.y + 20), 2, ui.INK, "center", True)
    top = max(1, max(abs(v) for v in scores.values()) if scores else 1)
    for i, country in enumerate(content.countries):
        row = pygame.Rect(box.x + 5, box.y + 32 + i * row_h, box.w - 10, row_h - 3)
        code = country.code
        if code == current:
            ui.panel(surface, row, ui.GOLD_LIGHT, ui.GOLD_DARK, chamfer=2, shadow=False)
        if code == flash and flash_time < 0.6:
            surface.fill(ui.WHITE if int(flash_time * 10) % 2 == 0 else ui.GOLD_LIGHT, row.inflate(-4, -4))
        ui.pawn(surface, (row.x + 10, row.bottom - 4), country.color, 1, shadow=False,
                lift=2 * abs(math.sin(t * 4)) if code == current else 0)
        name = ui.text(surface, country.name, (row.x + 22, row.y + 3), 2, ui.INK, bold=True)
        if code in leaders:
            ui.draw_icon(surface, "crown", (name.right + 8, name.y + 7), 1)
        value = scores.get(code, 0)
        shown = round(value)
        num = ui.text(surface, ui.signed_pct(shown), (row.right - 4, row.bottom - 2), 2,
                      ui.value_color(shown), "bottomright", True)
        track = pygame.Rect(row.x + 22, row.bottom - 9, max(10, num.x - row.x - 28), 5)
        pygame.draw.rect(surface, ui.CREAM_DARK, track)
        if value:
            fill = max(1, round(track.w * min(1.0, abs(value) / max(6, top))))
            pygame.draw.rect(surface, ui.value_color(value), (track.x, track.y, fill, track.h))
            pygame.draw.line(surface, ui.shade(ui.value_color(value), 1.4), (track.x, track.y), (track.x + fill - 1, track.y))
        pygame.draw.rect(surface, ui.INK, track.inflate(2, 2), 1)
