"""Drawing helpers for Africa Rising: palette, pixel text, panels, 3D buttons,
pixel icons, pawns, coins and particles.

The whole game is drawn on a small 640 x 360 canvas that is scaled up to the
screen without smoothing (3x on a 1920 x 1080 projector), so every edge stays
sharp and pixelated, and even a slow laptop draws it easily.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

import config
from game import font

# ---------------------------------------------------------------------------
# Canvas and palette
# ---------------------------------------------------------------------------

W, H = 640, 360

INK = (0x24, 0x16, 0x22)          # outlines and text
CREAM = (0xF7, 0xEB, 0xD0)        # panels
CREAM_DARK = (0xE2, 0xCB, 0x9E)
CREAM_LIGHT = (0xFF, 0xF8, 0xE8)
PAPER = CREAM
WHITE = (0xFF, 0xFF, 0xFF)
GOLD = (0xF6, 0xB8, 0x3C)
GOLD_LIGHT = (0xFF, 0xE2, 0x8A)
GOLD_DARK = (0xB8, 0x6A, 0x1E)
ORANGE = (0xEE, 0x7A, 0x2E)
GAIN = (0x2E, 0xA0, 0x4A)
GAIN_LIGHT = (0x8C, 0xE0, 0x62)
GAIN_DARK = (0x17, 0x66, 0x33)
LOSS = (0xD8, 0x3A, 0x34)
LOSS_LIGHT = (0xFF, 0x86, 0x6A)
LOSS_DARK = (0x8A, 0x1C, 0x26)
GREY = (0x8C, 0x82, 0x8E)
GREY_DARK = (0x55, 0x4C, 0x5A)
PLUM = (0x3B, 0x1F, 0x45)
BLUE = (0x3C, 0x9C, 0xD6)
LINE = CREAM_DARK
LANDED = GAIN_LIGHT

MINUS = "-"

_assets = Path("assets")
_image_cache: dict = {}
_icon_cache: dict = {}
_pawn_cache: dict = {}


def init(assets_dir: Path) -> None:
    global _assets
    _assets = Path(assets_dir)
    _image_cache.clear()
    _icon_cache.clear()
    _pawn_cache.clear()


def prep(surface: pygame.Surface) -> pygame.Surface:
    """convert_alpha() for faster blits, but only when a display exists."""
    try:
        if pygame.display.get_init() and pygame.display.get_surface() is not None:
            return surface.convert_alpha()
    except pygame.error:
        pass
    return surface


def rgb(color) -> tuple[int, int, int]:
    c = pygame.Color(color)
    return (c.r, c.g, c.b)


def shade(color, f: float) -> tuple[int, int, int]:
    """f < 1 darkens (towards a plum shadow), f > 1 lightens (towards cream)."""
    r, g, b = rgb(color)
    if f <= 1:
        return (round(r * f + PLUM[0] * (1 - f) * 0.35), round(g * f + PLUM[1] * (1 - f) * 0.35),
                round(b * f + PLUM[2] * (1 - f) * 0.35))
    k = min(1.0, f - 1)
    return (round(r + (255 - r) * k), round(g + (248 - g) * k), round(b + (232 - b) * k))


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

def line_h(size: int) -> int:
    return 10 * size + (1 if size == 1 else 0)


def width(s, size: int = 2, bold: bool = False) -> int:
    return font.width(str(s), size, bold)


def wrap(s, size: int, max_width: int, bold: bool = False) -> list[str]:
    return font.wrap(str(s), size, max_width, bold)


def render(s, size: int = 2, color=INK, bold: bool = False, outline=None, shadow=None,
           depth: int = 0, depth_color=None, gradient=None) -> pygame.Surface:
    if outline is None and shadow is None and not depth and not gradient:
        return font.colored(str(s), size, color, bold)
    return font.styled(str(s), size, color, bold, outline, shadow, depth, depth_color, gradient)


def text(surface, s, pos, size: int = 2, color=INK, anchor: str = "topleft", bold: bool = False,
         outline=None, shadow=None, depth: int = 0, depth_color=None, gradient=None,
         alpha: int = 255) -> pygame.Rect:
    """Draw one line of pixel text; `pos` is where the rect's `anchor` point goes."""
    surf = render(s, size, color, bold, outline, shadow, depth, depth_color, gradient)
    rect = surf.get_rect()
    setattr(rect, anchor, (round(pos[0]), round(pos[1])))
    if anchor in ("center", "midleft", "midright"):
        rect.y += size                     # centre the capitals, not the descenders
    if alpha < 255:
        if alpha <= 0:
            return rect
        surf = surf.copy()
        surf.set_alpha(int(alpha))
    surface.blit(surf, rect)
    return rect


def paragraph(surface, s, pos, size: int, color, max_width: int, bold: bool = False,
              align: str = "left", gap: int | None = None, max_lines: int = 0, **style) -> pygame.Rect:
    """Wrapped text. Returns the rect the lines cover."""
    x, y = round(pos[0]), round(pos[1])
    step = gap or line_h(size)
    lines = wrap(s, size, max_width, bold)
    if max_lines:
        lines = lines[:max_lines]
    covered = pygame.Rect(x, y, 0, 0)
    for i, line in enumerate(lines):
        anchor = {"left": "topleft", "center": "midtop", "right": "topright"}[align]
        r = text(surface, line, (x, y + i * step), size, color, anchor, bold, **style)
        covered = r if i == 0 else covered.union(r)
    return covered


def signed_pct(value) -> str:
    value = int(round(value))
    if value > 0:
        return f"+{value}%"
    if value == 0:
        return "0%"
    return f"-{abs(value)}%"


def value_color(value):
    if value > 0:
        return GAIN
    if value < 0:
        return LOSS
    return INK


def value_dark(value):
    if value > 0:
        return GAIN_DARK
    if value < 0:
        return LOSS_DARK
    return GREY_DARK


# ---------------------------------------------------------------------------
# Panels and buttons
# ---------------------------------------------------------------------------

def _octagon(rect: pygame.Rect, c: int) -> list[tuple[int, int]]:
    x, y, w, h = rect.x, rect.y, rect.w - 1, rect.h - 1
    return [(x + c, y), (x + w - c, y), (x + w, y + c), (x + w, y + h - c),
            (x + w - c, y + h), (x + c, y + h), (x, y + h - c), (x, y + c)]


def darken(surface, rect, amount: int = 110) -> None:
    """Make an area darker (fast, no see-through surfaces needed)."""
    k = max(0, 255 - amount)
    surface.fill((k, k, min(255, k + 18)), pygame.Rect(rect), special_flags=pygame.BLEND_RGB_MULT)


def panel(surface, rect, fill=CREAM, border=INK, depth: int = 0, side=None, chamfer: int = 3,
          shadow: bool = True, light=None, dark=None) -> pygame.Rect:
    """A sharp pixel panel: cut corners, 1-pixel outline, a light top edge and a
    darker bottom edge. `depth` makes it a 3D block (its side drawn below)."""
    rect = pygame.Rect(rect)
    if shadow:
        darken(surface, rect.move(3, 3 + depth).clip(surface.get_rect()), 70)
    if depth:
        body = rect.move(0, depth)
        pygame.draw.polygon(surface, side or shade(fill, 0.6), _octagon(body, chamfer))
        pygame.draw.polygon(surface, border, _octagon(body, chamfer), 1)
        pygame.draw.rect(surface, side or shade(fill, 0.6), (rect.x + 1, rect.centery, rect.w - 2, depth))
        pygame.draw.line(surface, border, (rect.x, rect.y + chamfer), (rect.x, rect.bottom - 1 + depth - chamfer))
        pygame.draw.line(surface, border, (rect.right - 1, rect.y + chamfer),
                         (rect.right - 1, rect.bottom - 1 + depth - chamfer))
    pts = _octagon(rect, chamfer)
    pygame.draw.polygon(surface, fill, pts)
    lt = light or shade(fill, 1.35)
    dk = dark or shade(fill, 0.82)
    pygame.draw.line(surface, lt, (rect.x + chamfer, rect.y + 1), (rect.right - 1 - chamfer, rect.y + 1))
    pygame.draw.line(surface, lt, (rect.x + 1, rect.y + chamfer), (rect.x + 1, rect.bottom - 1 - chamfer))
    pygame.draw.line(surface, dk, (rect.x + chamfer, rect.bottom - 2), (rect.right - 1 - chamfer, rect.bottom - 2))
    pygame.draw.line(surface, dk, (rect.right - 2, rect.y + chamfer), (rect.right - 2, rect.bottom - 1 - chamfer))
    if border is not None:
        pygame.draw.polygon(surface, border, pts, 1)
    return rect


def card(surface, rect, fill=CREAM, border=INK, *_args, **_kw) -> None:
    """Old name for a flat panel without a shadow."""
    if fill is not None and len(fill) == 4:
        layer = pygame.Surface(pygame.Rect(rect).size, pygame.SRCALPHA)
        layer.fill(fill)
        surface.blit(layer, pygame.Rect(rect))
        return
    panel(surface, rect, fill or CREAM, border, shadow=False)


def kente(surface, rect, offset: float = 0) -> None:
    """A strip in the style of kente cloth: gold, green, red and black blocks."""
    rect = pygame.Rect(rect)
    clip = surface.get_clip()
    surface.set_clip(rect.clip(clip) if clip else rect)
    surface.fill(GOLD, rect)
    unit = 24
    start = rect.x - unit + int(offset) % unit
    h = rect.h
    for x in range(start, rect.right + unit, unit):
        surface.fill(INK, (x, rect.y, 3, h))
        surface.fill(GAIN, (x + 3, rect.y, 4, h))
        surface.fill(INK, (x + 7, rect.y, 1, h))
        surface.fill(LOSS, (x + 14, rect.y + 1, 4, h - 2))
        mid = rect.y + h // 2
        for k in range(3):                 # a little diamond
            surface.fill(INK, (x + 10 - k, mid - k, 1 + 2 * k, 1))
            surface.fill(INK, (x + 10 - k, mid + k, 1 + 2 * k, 1))
    pygame.draw.line(surface, INK, (rect.x, rect.y), (rect.right - 1, rect.y))
    pygame.draw.line(surface, INK, (rect.x, rect.bottom - 1), (rect.right - 1, rect.bottom - 1))
    surface.set_clip(clip)


def ribbon(surface, center, label: str, fill=GAIN, size: int = 2, color=WHITE, min_w: int = 0) -> pygame.Rect:
    """A banner with folded ends and a label in the middle."""
    tw = width(label, size, True)
    w = max(min_w, tw + 28)
    h = 10 * size + 6
    rect = pygame.Rect(0, 0, w, h)
    rect.center = (round(center[0]), round(center[1]))
    dark = shade(fill, 0.6)
    for side in (-1, 1):                   # the folded tails
        tx = rect.left - 8 if side < 0 else rect.right - 8
        tail = pygame.Rect(tx, rect.y + 5, 16, h)
        pts = [(tail.x, tail.y), (tail.right, tail.y), (tail.right, tail.bottom), (tail.x, tail.bottom)]
        if side < 0:
            pts[3] = (tail.x + 6, tail.centery)
            pts = [(tail.x, tail.y), (tail.right, tail.y), (tail.right, tail.bottom), (tail.x, tail.bottom),
                   (tail.x + 6, tail.centery)]
        else:
            pts = [(tail.x, tail.y), (tail.right, tail.y), (tail.right - 6, tail.centery),
                   (tail.right, tail.bottom), (tail.x, tail.bottom)]
        pygame.draw.polygon(surface, dark, pts)
        pygame.draw.polygon(surface, INK, pts, 1)
    panel(surface, rect, fill, INK, chamfer=1, shadow=False)
    text(surface, label, rect.center, size, color, "center", True, shadow=shade(fill, 0.45))
    return rect


class Button:
    """A chunky 3D option button: number badge and a wrapped label. It sinks in
    when the mouse is over it."""

    SIZE = 2
    PAD = 7
    BADGE = 18
    DEPTH = 4

    def __init__(self, rect, number: int, label: str, color=CREAM):
        self.rect = pygame.Rect(rect)
        self.number = number
        self.label = label
        self.color = color

    @classmethod
    def label_width(cls, width: int) -> int:
        return width - 2 * cls.PAD - cls.BADGE - 6

    @classmethod
    def height_for(cls, label: str, width: int) -> int:
        lines = max(2, len(wrap(label, cls.SIZE, cls.label_width(width), True)))
        return 2 * cls.PAD + lines * line_h(cls.SIZE) - 2

    def draw(self, surface, hover: bool = False, rise: int = 0) -> None:
        r = self.rect.move(0, -rise)
        sink = 2 if hover else 0
        face = r.move(0, sink)
        panel(surface, face, GOLD_LIGHT if hover else self.color, INK, depth=self.DEPTH - sink,
              side=GOLD_DARK if hover else CREAM_DARK, shadow=True)
        badge = pygame.Rect(face.x + self.PAD, face.y + self.PAD - 1, self.BADGE, self.BADGE)
        panel(surface, badge, INK, None, chamfer=2, shadow=False, light=GREY_DARK, dark=INK)
        text(surface, self.number, badge.center, 2, GOLD_LIGHT, "center", True)
        x = badge.right + 6
        for i, line in enumerate(wrap(self.label, self.SIZE, self.label_width(r.w), True)):
            text(surface, line, (x, face.y + self.PAD + i * line_h(self.SIZE)), self.SIZE, INK, bold=True)

    def hit(self, pos) -> bool:
        return self.rect.inflate(0, self.DEPTH).collidepoint(pos)


def prompt(surface, label: str, center, t: float, dark: bool = True) -> pygame.Rect:
    """The "press space" button: a dark pill whose text fades out and in."""
    tw = width(label, 2, True)
    rect = pygame.Rect(0, 0, tw + 30, 26)
    rect.center = (round(center[0]), round(center[1] + 1.5 * math.sin(t * 3)))
    panel(surface, rect, INK if dark else CREAM, GOLD if dark else INK, chamfer=3, shadow=True,
          light=GREY_DARK if dark else None, dark=INK if dark else None)
    text(surface, label, rect.center, 2, GOLD_LIGHT if dark else INK, "center", True,
         alpha=50 + pulse(t) * 205 // 255)
    return rect


# ---------------------------------------------------------------------------
# Pixel icons
# ---------------------------------------------------------------------------

_ICON_COLORS = {
    "k": INK, "y": GOLD, "Y": GOLD_DARK, "l": GOLD_LIGHT, "g": GAIN, "G": GAIN_DARK, "L": GAIN_LIGHT,
    "r": LOSS, "R": LOSS_DARK, "w": WHITE, "c": CREAM, "s": (0xB8, 0xB0, 0xBC), "S": GREY_DARK,
    "b": BLUE, "B": (0x1F, 0x5C, 0x96), "n": (0x9A, 0x5B, 0x2E), "N": (0x5E, 0x33, 0x1C), "o": ORANGE,
}

ICONS = {
    "up": ["...k...", "..kLk..", ".kLggk.", "kgggggk", "kkgggkk", ".kgggk.", ".kgGgk.", ".kkkkk."],
    "down": [".kkkkk.", ".krRrk.", ".krrrk.", "kkrrrkk", "krrrrrk", ".krrrk.", "..krk..", "...k..."],
    "bag": ["..kk.kk....", "...kyk.....", "..kyyyk....", ".kyylyyk...", "kyyykyyyk..", "kyykkkyyk..",
            "kyyykyyyk..", "kyykkkyyk..", "kyyykyyyk..", ".kyyYyyk...", "..kkkkk...."],
    "bolt": ["......kkk..", ".....klyk..", "....klyk...", "...klyk....", "..klyyykk..", "..kkkyyyk..",
             "....kyyk...", "...kyyk....", "..kyyk.....", "..kyk......", "..kk......."],
    "camera": ["...........", "..kkkk.....", ".kssssk....", "kkkkkkkkkk.", "kssskkksssk", "ksskwbbkssk",
               "ksskbbbkssk", "ksskbbbkssk", "kssskkksssk", "kkkkkkkkkkk", "..........."],
    "sun": [".....o.....", ".o...o...o.", "..o.kkk.o..", "...kyyyk...", "ookyllyyko.", "...kyyyYk..",
            "..okyyYk.o.", ".o..kkk..o.", ".....o.....", "...........", "..........."],
    "battery": ["...........", "...........", "kkkkkkkkk..", "kLLggsssk..", "kLggsssskk.", "kggssssskk.",
                "kggssssskk.", "kgsssssskk.", "kkkkkkkkk..", "...........", "..........."],
    "case": ["...........", "....kkk....", "...k...k...", "kkkkkkkkkkk", "knnnnnnnnnk", "knnnkykknnk",
             "kkkkkkkkkkk", "knnnnnnnnnk", "kNnnnnnnnNk", "kkkkkkkkkkk", "..........."],
    "ball": ["...kkkkk...", "..kwwkwwk..", ".kwwkkkwwk.", "kwwwwkwwwwk", "kkwwwwwwwkk", "kkkwwwwwkkk",
             "kwwkwwwkwwk", ".kwwwkwwwk.", "..kwkkkwk..", "...kkkkk...", "..........."],
    "ship": [".....k.....", ".....krr...", ".....krrr..", ".....k.....", "..kkkkkkk..", "..kwbwbwk..",
             "kkkkkkkkkkk", "knnnnnnnnnk", ".knnnnnnnk.", "..kkkkkkk..", "bbbbbbbbbbb"],
    "die": ["kkkkkkkkk", "kwwwwwwwk", "kwkwwwwwk", "kwwwwwwwk", "kwwwkwwwk", "kwwwwwwwk",
            "kwwwwwkwk", "kwwwwwwwk", "kkkkkkkkk"],
    "card": ["kkkkkkkkk", "kcccccck.", "kcyyyyyck", "kcccccck.", "kcsssssck", "kcsssssck", "kcsssssck",
             "kcccccck.", "kkkkkkkkk"],
    "chart": ["k........", "k......g.", "k.....gg.", "k..g.gg..", "k.gggg...", "kgg......", "k........",
              "kkkkkkkkk", "........."],
    "crown": ["k..k..k", "kyk.kyk", "kylyyyk", "kyyyyyk", "kyrygyk", "kkkkkkk"],
    "star": ["....k....", "...kyk...", "kkkkykkkk", "kyyylyyyk", ".kyyyyyk.", "..kyyyk..", ".kyykyyk.",
             ".kyk.kyk.", ".kk...kk."],
    "speaker": ["....kk....", "...kwk..k.", "kkkwwk.k.k", "kwwwwk.k.k", "kwwwwk.k.k", "kkkwwk.k.k",
                "...kwk..k.", "....kk...."],
    "note": ["..kkkk", "..kwwk", "..k..k", "..k..k", "kkk.kk", "kwk.wk", "kkk.kk"],
}

_EVENT_ICONS = (("invest", "bag"), ("money", "bag"), ("blackout", "bolt"), ("power", "bolt"),
                ("touris", "camera"), ("travel", "camera"), ("drought", "sun"), ("rain", "sun"),
                ("electric", "battery"), ("car", "battery"), ("unemploy", "case"), ("job", "case"),
                ("cup", "ball"), ("football", "ball"), ("ship", "ship"), ("port", "ship"))


def event_icon(event) -> str:
    """A pixel icon that fits an event's title (or the good/bad arrow)."""
    title = str(getattr(event, "title", "")).lower()
    for word, name in _EVENT_ICONS:
        if word in title:
            return name
    return "up" if getattr(event, "kind", "good") == "good" else "down"


def icon(name: str, scale: int = 1) -> pygame.Surface:
    key = (name, scale)
    surf = _icon_cache.get(key)
    if surf is None:
        rows = ICONS[name]
        w = max(len(r) for r in rows)
        surf = pygame.Surface((w, len(rows)), pygame.SRCALPHA)
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in _ICON_COLORS:
                    surf.set_at((x, y), _ICON_COLORS[ch])
        if scale != 1:
            surf = pygame.transform.scale(surf, (w * scale, len(rows) * scale))
        surf = prep(surf)
        _icon_cache[key] = surf
    return surf


def draw_icon(surface, name: str, center, scale: int = 1) -> pygame.Rect:
    surf = icon(name, scale)
    rect = surf.get_rect(center=(round(center[0]), round(center[1])))
    surface.blit(surf, rect)
    return rect


def trend_mark(surface, center, value, scale: int = 1) -> None:
    """Green up arrow for growth, red down arrow for a drop, nothing for 0."""
    if value > 0:
        draw_icon(surface, "up", center, scale)
    elif value < 0:
        draw_icon(surface, "down", center, scale)


# ---------------------------------------------------------------------------
# Pawns, coins, rays
# ---------------------------------------------------------------------------

_PAWN = ["....ooo....", "...olllo...", "..ollbbbo..", "..olbbbdo..", "..obbbddo..", "...obddo...",
         "....ooo....", "...obbbo...", "...olbdo...", "...olbdo...", "..olbbbdo..", ".olbbbbbdo.",
         "olbbbbbbbdo", "o" + "d" * 9 + "o", ".ooooooooo."]


def pawn_sprite(color, scale: int = 1) -> pygame.Surface:
    key = (rgb(color), scale)
    surf = _pawn_cache.get(key)
    if surf is None:
        cols = {"o": INK, "l": shade(color, 1.45), "b": rgb(color), "d": shade(color, 0.62)}
        surf = pygame.Surface((11, len(_PAWN)), pygame.SRCALPHA)
        for y, row in enumerate(_PAWN):
            for x, ch in enumerate(row):
                if ch in cols:
                    surf.set_at((x, y), cols[ch])
        if scale != 1:
            surf = pygame.transform.scale(surf, (11 * scale, len(_PAWN) * scale))
        surf = prep(surf)
        _pawn_cache[key] = surf
    return surf


def pawn(surface, foot, color, scale: int = 1, lift: float = 0, squash: float = 1.0, shadow: bool = True) -> pygame.Rect:
    """A team pawn standing at `foot` (bottom centre); `lift` raises it in the air."""
    x, y = round(foot[0]), round(foot[1])
    sprite = pawn_sprite(color, scale)
    if shadow:
        sw = max(4, round((9 - min(6, lift / 4)) * scale))
        pygame.draw.ellipse(surface, shade(INK, 0.9), (x - sw // 2 - 1, y - 2 * scale, sw + 2, 3 * scale))
    if squash != 1.0:
        w = max(1, round(sprite.get_width() / squash))
        h = max(1, round(sprite.get_height() * squash))
        sprite = pygame.transform.scale(sprite, (w, h))
    rect = sprite.get_rect(midbottom=(x, y - round(lift)))
    surface.blit(sprite, rect)
    return rect


def coin(surface, center, r: int, phase: float) -> None:
    """A gold coin spinning around its upright axis (phase in turns)."""
    cx, cy = round(center[0]), round(center[1])
    w = max(1, round(r * abs(math.cos(phase * 2 * math.pi))))
    rect = pygame.Rect(cx - w, cy - r, 2 * w + 1, 2 * r + 1)
    pygame.draw.ellipse(surface, GOLD_DARK, rect.move(1 if w > 2 else 0, 0))
    pygame.draw.ellipse(surface, GOLD, rect)
    if w > 2:
        pygame.draw.ellipse(surface, GOLD_LIGHT, rect.inflate(-max(2, w), -max(2, r)))
        pygame.draw.line(surface, GOLD_DARK, (cx, cy - r // 2), (cx, cy + r // 2))
    pygame.draw.ellipse(surface, INK, rect, 1)


def rays(surface, center, radius: int, color, angle: float, count: int = 12) -> None:
    """A sunburst: `count` wedges turning with `angle` (radians)."""
    cx, cy = center
    step = 2 * math.pi / count
    for i in range(count):
        a = angle + i * step
        pts = [(cx, cy), (cx + math.cos(a) * radius, cy + math.sin(a) * radius),
               (cx + math.cos(a + step / 2) * radius, cy + math.sin(a + step / 2) * radius)]
        pygame.draw.polygon(surface, color, pts)


def africa_points(cx: float, cy: float, scale: float, squeeze: float = 1.0) -> list[tuple[float, float]]:
    """Outline of Africa (rough, from longitude and latitude) around a centre point."""
    pts = AFRICA
    return [(cx + (lon - 17) * scale * squeeze, cy - (lat - 2) * scale) for lon, lat in pts]


AFRICA = [(-6, 36), (2, 37), (10, 37), (11, 33), (15, 32), (20, 31), (25, 32), (32, 31), (34, 28),
          (35, 24), (38, 18), (43, 12), (51, 12), (51, 10), (48, 5), (42, -1), (40, -5), (40, -10),
          (40, -15), (35, -24), (33, -27), (31, -30), (27, -34), (20, -35), (18, -34), (15, -27),
          (12, -18), (12, -10), (9, -1), (10, 3), (9, 4), (5, 4), (0, 5), (-5, 5), (-8, 4), (-12, 7),
          (-15, 11), (-17, 15), (-17, 21), (-16, 24), (-13, 28), (-10, 30), (-9, 33)]
MADAGASCAR = [(49, -12), (51, -16), (48, -25), (44, -24), (44, -17)]


# ---------------------------------------------------------------------------
# Timing
# ---------------------------------------------------------------------------

def ease_out(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_back(t: float) -> float:
    """Overshoots a little, then settles (for things that pop in)."""
    t = min(1.0, max(0.0, t))
    c = 1.9
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def bounce(t: float) -> float:
    """0 -> 1 with a bounce at the end (for things that drop in)."""
    t = min(1.0, max(0.0, t))
    if t < 1 / 2.75:
        return 7.5625 * t * t
    if t < 2 / 2.75:
        t -= 1.5 / 2.75
        return 7.5625 * t * t + 0.75
    if t < 2.5 / 2.75:
        t -= 2.25 / 2.75
        return 7.5625 * t * t + 0.9375
    t -= 2.625 / 2.75
    return 7.5625 * t * t + 0.984375


def _speed() -> float:
    try:
        speed = float(config.ANIMATION_SPEED)
    except (AttributeError, TypeError, ValueError):
        return 1.0
    return speed if speed > 0 else 1.0


def secs(x: float) -> float:
    """Animation duration in seconds, scaled by config.ANIMATION_SPEED."""
    return x / _speed()


def pulse(t: float, period: float = 1.0) -> int:
    """Alpha (0..255) that fades out and back in smoothly once per `period` seconds."""
    return round(255 * (0.5 + 0.5 * math.cos(2 * math.pi * t / period)))


# ---------------------------------------------------------------------------
# Particles
# ---------------------------------------------------------------------------

class Particles:
    """Small pixel particles: confetti squares, sparks, coins and dust."""

    GRAVITY = 260.0

    def __init__(self):
        self.parts: list[list] = []

    def add(self, x, y, vx, vy, life, color, size=2, kind="square", gravity=1.0, drag=1.2) -> None:
        self.parts.append([float(x), float(y), float(vx), float(vy), 0.0, float(life), color, size,
                           kind, gravity, drag, random.random()])

    def burst(self, origin, count: int, colors, speed=(60, 160), up: bool = True, kind="square",
              life=(0.8, 1.6), size=(1, 3), gravity=1.0) -> None:
        for _ in range(count):
            a = random.uniform(-math.pi * 0.95, -math.pi * 0.05) if up else random.uniform(0, 2 * math.pi)
            v = random.uniform(*speed)
            self.add(origin[0], origin[1], math.cos(a) * v, math.sin(a) * v, random.uniform(*life),
                     random.choice(colors), random.randint(*size), kind, gravity)

    def update(self, dt: float) -> None:
        if not self.parts:
            return
        step = dt * _speed()
        alive = []
        for p in self.parts:
            p[4] += step
            if p[4] >= p[5]:
                continue
            damp = math.exp(-p[10] * step)
            p[3] += self.GRAVITY * p[9] * step
            p[2] *= damp
            p[3] *= damp
            p[0] += p[2] * step
            p[1] += p[3] * step
            alive.append(p)
        self.parts = alive

    def draw(self, surface) -> None:
        for x, y, _vx, _vy, age, life, color, size, kind, _g, _d, seed in self.parts:
            left = 1 - age / life
            if kind == "coin":
                coin(surface, (x, y), size, age * 1.8 + seed)
            elif kind == "confetti":
                flip = abs(math.cos(age * 9 + seed * 6))
                w = max(1, round(size * 2 * flip))
                surface.fill(color, (round(x), round(y), w, size))
            elif kind == "spark":
                s = max(1, round(size * left))
                surface.fill(color, (round(x) - s // 2, round(y) - s // 2, s, s))
            else:
                s = size if left > 0.3 else max(1, size - 1)
                surface.fill(color, (round(x), round(y), s, s))

    def clear(self) -> None:
        self.parts = []


class Confetti(Particles):
    """Confetti for the final screen (same use as before: burst, update, draw)."""

    def __init__(self, colors: list):
        super().__init__()
        self.colors = [rgb(c) for c in colors] or [GAIN]

    def burst(self, origin, count: int = 140, *args, **kw) -> None:   # noqa: D401
        cols = self.colors + [GOLD, GOLD_LIGHT, WHITE]
        for _ in range(count):
            a = random.uniform(-math.pi * 0.92, -math.pi * 0.08)
            v = random.uniform(120, 330)
            self.add(origin[0] + random.uniform(-40, 40), origin[1], math.cos(a) * v, math.sin(a) * v,
                     random.uniform(2.0, 3.2), random.choice(cols), random.randint(2, 3), "confetti",
                     0.55, 1.6)

    @property
    def done(self) -> bool:
        return not self.parts


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------

def image(name: str, height: int, smooth: bool = True) -> pygame.Surface | None:
    """assets/images/{name} scaled to `height` canvas pixels, or None."""
    key = (name, int(height), smooth)
    if key in _image_cache:
        return _image_cache[key]
    surf = None
    path = Path(_assets) / "images" / name
    if path.is_file():
        try:
            img = pygame.image.load(str(path))
            if img.get_bitsize() not in (24, 32):
                rgba = pygame.Surface(img.get_size(), pygame.SRCALPHA)
                rgba.blit(img, (0, 0))
                img = rgba
            w = max(1, round(img.get_width() * height / img.get_height()))
            scaler = pygame.transform.smoothscale if smooth else pygame.transform.scale
            surf = prep(scaler(img, (w, int(height))))
        except Exception:
            surf = None
    _image_cache[key] = surf
    return surf
