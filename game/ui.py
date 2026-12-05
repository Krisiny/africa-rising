"""Drawing helpers for Africa Rising: palette, smooth text, round-cornered
panels, 3D buttons, icons, pawns, coins and particles.

Positions and sizes are in layout units on a 640 x 360 grid; gfx turns them
into real pixels on the high-resolution canvas, so everything is smooth.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import pygame

import config
from game import gfx

W, H = gfx.W, gfx.H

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

_assets = Path("assets")
_fonts: dict = {}
_font_files: dict = {}
_text_cache: dict = {}
_image_cache: dict = {}
_icon_cache: dict = {}
_pawn_cache: dict = {}
_shadow_cache: dict = {}
_TEXT_CACHE_MAX = 700


def init(assets_dir: Path) -> None:
    global _assets
    _assets = Path(assets_dir)
    for cache in (_fonts, _text_cache, _image_cache, _icon_cache, _pawn_cache, _shadow_cache, _panel_cache):
        cache.clear()
    folder = _assets / "fonts"
    _font_files.clear()
    for style, words in (("text", ("atkinson", "regular")), ("bold", ("atkinson", "bold")),
                         ("display", ("bigshoulders", "extrabold")), ("display", ("bigshoulders", "black"))):
        if style in _font_files:
            continue
        try:
            for f in sorted(folder.iterdir()):
                name = f.name.lower().replace(" ", "").replace("-", "").replace("_", "")
                if f.suffix.lower() in (".ttf", ".otf") and all(w in name for w in words):
                    _font_files[style] = f
                    break
        except OSError:
            pass


def prep(surface: pygame.Surface) -> pygame.Surface:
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

def _style(size: int, bold: bool) -> str:
    if bold and size >= 4 and "display" in _font_files:
        return "display"
    return "bold" if bold else "text"


def _font(size: int, bold: bool) -> pygame.font.Font:
    style = _style(size, bold)
    k = 11.5 if style == "display" else 9.0
    px = max(8, round(size * k * gfx.S))
    key = (style, px)
    f = _fonts.get(key)
    if f is None:
        if not pygame.font.get_init():
            pygame.font.init()
        path = _font_files.get(style) or _font_files.get("bold" if bold else "text")
        try:
            f = pygame.font.Font(str(path), px) if path else pygame.font.SysFont("segoeui,arial", px, bold=bold)
        except Exception:
            f = pygame.font.SysFont("segoeui,arial", px, bold=bold)
        _fonts[key] = f
    return f


def _metrics(size: int, bold: bool) -> tuple[int, int, int]:
    """(space above the capitals, capital height, descent) in real pixels."""
    f = _font(size, bold)
    try:
        cap = f.metrics("H")[0][3]
    except Exception:
        cap = round(f.get_ascent() * 0.72)
    return (f.get_ascent() - cap, cap, -f.get_descent())


def line_h(size: int) -> float:
    return 11 * size + (1 if size == 1 else 0)


def width(s, size: int = 2, bold: bool = False) -> float:
    if not s:
        return 0
    return _font(size, bold).size(str(s))[0] / gfx.S


def wrap(s, size: int, max_width: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for paragraph_text in str(s).split("\n"):
        current = ""
        for word in paragraph_text.split():
            candidate = f"{current} {word}" if current else word
            if width(candidate, size, bold) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines or [""]


def _remember(key, value):
    if len(_text_cache) >= _TEXT_CACHE_MAX:
        _text_cache.clear()
    _text_cache[key] = value
    return value


def _plain(s: str, size: int, color, bold: bool) -> pygame.Surface:
    key = ("plain", s, size, rgb(color), bold)
    surf = _text_cache.get(key)
    if surf is None:
        surf = _remember(key, prep(_font(size, bold).render(s, True, rgb(color))))
    return surf


def _ring(r: int) -> list[tuple[int, int]]:
    n = max(8, r * 6)
    return [(round(math.cos(2 * math.pi * i / n) * r), round(math.sin(2 * math.pi * i / n) * r)) for i in range(n)]


def render(s, size: int = 2, color=INK, bold: bool = False, outline=None, shadow=None,
           depth: int = 0, depth_color=None, gradient=None):
    """(surface, left padding, top padding) in real pixels. Cached."""
    s = str(s)
    if outline is None and shadow is None and not depth and not gradient:
        return _plain(s, size, color, bold), 0, 0
    key = ("style", s, size, rgb(color), bold, outline and rgb(outline), shadow and rgb(shadow), depth,
           depth_color and rgb(depth_color), tuple(rgb(c) for c in gradient) if gradient else None)
    hit = _text_cache.get(key)
    if hit is not None:
        return hit
    face = _plain(s, size, color, bold)
    if gradient:
        top, cap, _desc = _metrics(size, bold)
        mask = _plain(s, size, WHITE, bold).copy()
        bands = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
        cols = [rgb(c) for c in gradient]
        h = mask.get_height()
        for y in range(h):
            f = min(1.0, max(0.0, (y - top) / max(1, cap))) * (len(cols) - 1)
            i = min(len(cols) - 2, int(f)) if len(cols) > 1 else 0
            k = f - i
            a, b = cols[i], cols[min(len(cols) - 1, i + 1)]
            bands.fill((round(a[0] + (b[0] - a[0]) * k), round(a[1] + (b[1] - a[1]) * k),
                        round(a[2] + (b[2] - a[2]) * k), 255), (0, y, mask.get_width(), 1))
        mask.blit(bands, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        face = mask
    o = max(1, round(gfx.S * (0.9 if size < 4 else 1.4))) if outline is not None else 0
    dpx = round(depth * gfx.S)
    sh = max(1, round(size * 0.6 * gfx.S)) if shadow is not None else 0
    w = face.get_width() + 2 * o + sh
    h = face.get_height() + 2 * o + dpx + sh
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    ring = _ring(o) if o else [(0, 0)]
    if shadow is not None:
        shade_s = _plain(s, size, shadow, bold)
        for dy in range(0, dpx + 1, max(1, gfx.S // 2)):
            for ox, oy in ring:
                surf.blit(shade_s, (o + ox + sh, o + oy + sh + dy))
    if outline is not None:
        line = _plain(s, size, outline, bold)
        for dy in range(0, dpx + 1, 1 if dpx < 8 else 2):
            for ox, oy in ring:
                surf.blit(line, (o + ox, o + oy + dy))
        if dpx:
            for ox, oy in ring:
                surf.blit(line, (o + ox, o + oy + dpx))
    if dpx:
        side = _plain(s, size, depth_color or (0, 0, 0), bold)
        for dy in range(dpx, 0, -1):
            surf.blit(side, (o, o + dy))
    surf.blit(face, (o, o))
    return _remember(key, (prep(surf), o, o))


def text(surface, s, pos, size: int = 2, color=INK, anchor: str = "topleft", bold: bool = False,
         outline=None, shadow=None, depth: int = 0, depth_color=None, gradient=None,
         alpha: int = 255) -> pygame.Rect:
    """Draw one line of text. `pos` (layout units) is where the `anchor` point of
    the capital letters goes. Returns the covered rect in layout units."""
    s = str(s)
    surf, padx, pady = render(s, size, color, bold, outline, shadow, depth, depth_color, gradient)
    top, cap, desc = _metrics(size, bold)
    tw = _font(size, bold).size(s)[0]
    box = pygame.Rect(0, 0, tw, cap)                       # the capitals, in real pixels
    setattr(box, anchor, gfx.pt(pos))
    x, y = box.x - padx, box.y - top - pady
    if alpha < 255:
        if alpha <= 0:
            return gfx.L(pygame.Rect(box.x, box.y, tw, cap + desc))
        surf = surf.copy()
        surf.set_alpha(int(alpha))
    surface.blit(surf, (x, y))
    return gfx.L(pygame.Rect(box.x, box.y, tw, cap + desc))


def paragraph(surface, s, pos, size: int, color, max_width: float, bold: bool = False,
              align: str = "left", gap: float | None = None, max_lines: int = 0, **style) -> pygame.Rect:
    x, y = pos
    step = gap or line_h(size)
    lines = wrap(s, size, max_width, bold)
    if max_lines:
        lines = lines[:max_lines]
    covered = pygame.Rect(round(x), round(y), 0, 0)
    anchor = {"left": "topleft", "center": "midtop", "right": "topright"}[align]
    for i, line in enumerate(lines):
        r = text(surface, line, (x, y + i * step), size, color, anchor, bold, **style)
        covered = r if i == 0 else covered.union(r)
    return covered


def signed_pct(value) -> str:
    value = int(round(value))
    if value > 0:
        return f"+{value}%"
    if value == 0:
        return "0%"
    return f"−{abs(value)}%"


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

def darken(surface, rect, amount: int = 110) -> None:
    k = max(0, 255 - amount)
    gfx.fill(surface, (k, k, min(255, k + 18)), rect, pygame.BLEND_RGB_MULT)


def soft_shadow(surface, rect, radius: float, offset=(2, 3), strength: int = 70) -> None:
    """A soft rounded shadow under a panel."""
    r = pygame.Rect(rect)
    key = (r.w, r.h, round(radius), strength)
    layer = _shadow_cache.get(key)
    if layer is None:
        pad = 3
        small = pygame.Surface((max(1, r.w + 2 * pad), max(1, r.h + 2 * pad)), pygame.SRCALPHA)
        rr = pygame.Rect(pad, pad, r.w, r.h)
        pygame.draw.rect(small, (20, 8, 24, strength), rr, border_radius=max(0, round(radius)))
        big = (gfx.p(small.get_width()), gfx.p(small.get_height()))
        layer = prep(pygame.transform.smoothscale(pygame.transform.smoothscale(small, (max(1, small.get_width() // 2), max(1, small.get_height() // 2))), big))
        if len(_shadow_cache) > 200:
            _shadow_cache.clear()
        _shadow_cache[key] = layer
    gfx.blit(surface, layer, (r.x - 3 + offset[0], r.y - 3 + offset[1]))


_panel_cache: dict = {}


def panel(surface, rect, fill=CREAM, border=INK, depth: float = 0, side=None, chamfer: float = 3,
          shadow: bool = True, light=None, dark=None, radius: float | None = None) -> pygame.Rect:
    """A round-cornered panel with a thin outline, a soft shadow, a light top
    edge and a darker bottom edge. `depth` makes it a 3D slab. Each look is
    drawn once and then reused (fast)."""
    rect = pygame.Rect(rect)
    key = (rect.w, rect.h, rgb(fill), border and rgb(border), depth, side and rgb(side), chamfer, shadow,
           light and rgb(light), dark and rgb(dark), radius)
    sprite = _panel_cache.get(key)
    if sprite is None:
        sprite = gfx.surface((rect.w + 12, rect.h + depth + 12))
        _panel_raw(sprite, pygame.Rect(4, 4, rect.w, rect.h), fill, border, depth, side, chamfer, shadow,
                   light, dark, radius)
        sprite = prep(sprite)
        if len(_panel_cache) > 400:
            _panel_cache.clear()
        _panel_cache[key] = sprite
    gfx.blit(surface, sprite, (rect.x - 4, rect.y - 4))
    return rect


def _panel_raw(surface, rect, fill, border, depth, side, chamfer, shadow, light, dark, radius) -> None:
    rad = radius if radius is not None else max(3.0, chamfer * 2.2)
    rad = min(rad, rect.h / 2, rect.w / 2)
    if shadow:
        soft_shadow(surface, rect.inflate(0, depth).move(0, depth / 2), rad)
    if depth:
        body = rect.move(0, depth)
        if border is not None:
            gfx.rect(surface, border, body, 0, rad)
            gfx.rect(surface, side or shade(fill, 0.6), body.inflate(-2, -2), 0, max(0, rad - 1))
        else:
            gfx.rect(surface, side or shade(fill, 0.6), body, 0, rad)
    if border is not None:
        gfx.rect(surface, border, rect, 0, rad)
        inner = rect.inflate(-2, -2)
        irad = max(0, rad - 1)
    else:
        inner, irad = rect, rad
    gfx.rect(surface, dark or shade(fill, 0.86), inner, 0, irad)
    gfx.rect(surface, light or shade(fill, 1.3), pygame.Rect(inner.x, inner.y, inner.w, inner.h - 2), 0, irad)
    gfx.rect(surface, fill, pygame.Rect(inner.x, inner.y + 1, inner.w, inner.h - 3), 0, irad)


def card(surface, rect, fill=CREAM, border=INK, *_args, **_kw) -> None:
    panel(surface, rect, fill or CREAM, border, shadow=False)


_kente_cache: dict = {}


def kente(surface, rect, offset: float = 0, radius: float = 3) -> None:
    """A strip in the style of kente cloth (gold, green, red and black), with
    rounded ends."""
    rect = pygame.Rect(rect)
    unit = 24
    shift = int(offset) % unit
    key = (rect.w, rect.h, shift, round(radius))
    layer = _kente_cache.get(key)
    if layer is None:
        layer = gfx.surface(rect.size)
        gfx.fill(layer, GOLD)
        h = rect.h
        for x in range(-unit + shift, rect.w + unit, unit):
            gfx.fill(layer, INK, (x, 0, 2, h))
            gfx.fill(layer, GAIN, (x + 3, 0, 4, h))
            gfx.fill(layer, LOSS, (x + 14, 1, 4, h - 2))
            mid = h / 2
            gfx.polygon(layer, INK, [(x + 10, mid - 2.5), (x + 12.5, mid), (x + 10, mid + 2.5), (x + 7.5, mid)])
        mask = gfx.surface(rect.size)
        gfx.rect(mask, WHITE, (0, 0, rect.w, rect.h), 0, radius)
        layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        layer = prep(layer)
        if len(_kente_cache) > 160:
            _kente_cache.clear()
        _kente_cache[key] = layer
    gfx.blit(surface, layer, rect.topleft)


def ribbon(surface, center, label: str, fill=GAIN, size: int = 2, color=WHITE, min_w: float = 0) -> pygame.Rect:
    """A banner with folded tails and a label in the middle."""
    tw = width(label, size, True)
    w = max(min_w, tw + 28)
    h = 10 * size + 6
    rect = pygame.Rect(0, 0, round(w), round(h))
    rect.center = (round(center[0]), round(center[1]))
    dark = shade(fill, 0.6)
    for side in (-1, 1):
        tx = rect.left - 9 if side < 0 else rect.right - 7
        top, bottom = rect.y + 5, rect.y + 5 + h
        if side < 0:
            pts = [(tx + 16, top), (tx, top), (tx + 6, (top + bottom) / 2), (tx, bottom), (tx + 16, bottom)]
        else:
            pts = [(tx, top), (tx + 16, top), (tx + 10, (top + bottom) / 2), (tx + 16, bottom), (tx, bottom)]
        gfx.polygon(surface, INK, [(x + (-1 if side < 0 else 1) * 0.0, y) for x, y in pts])
        inner = [(x + (0.8 if side < 0 else -0.8) * (i not in (0, 4)), y + (0.8 if i in (0, 1) else -0.8 if i in (3, 4) else 0))
                 for i, (x, y) in enumerate(pts)]
        gfx.polygon(surface, dark, inner)
    panel(surface, rect, fill, INK, radius=4, shadow=False)
    text(surface, label, rect.center, size, color, "center", True, shadow=shade(fill, 0.5))
    return rect


class Button:
    """A chunky 3D option button: number badge and a wrapped label."""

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
    def label_width(cls, width: float) -> float:
        return width - 2 * cls.PAD - cls.BADGE - 6

    @classmethod
    def height_for(cls, label: str, width: float) -> int:
        lines = max(2, len(wrap(label, cls.SIZE, cls.label_width(width), True)))
        return round(2 * cls.PAD + lines * line_h(cls.SIZE) - 2)

    def draw(self, surface, hover: bool = False, rise: int = 0) -> None:
        r = self.rect.move(0, -rise)
        sink = 2 if hover else 0
        face = r.move(0, sink)
        panel(surface, face, GOLD_LIGHT if hover else self.color, INK, depth=self.DEPTH - sink,
              side=GOLD_DARK if hover else CREAM_DARK, radius=6)
        badge = pygame.Rect(face.x + self.PAD, face.y + self.PAD - 1, self.BADGE, self.BADGE)
        gfx.circle(surface, INK, badge.center, self.BADGE / 2)
        text(surface, self.number, badge.center, 2, GOLD_LIGHT, "center", True)
        x = badge.right + 6
        for i, line in enumerate(wrap(self.label, self.SIZE, self.label_width(r.w), True)):
            text(surface, line, (x, face.y + self.PAD + 2 + i * line_h(self.SIZE)), self.SIZE, INK, bold=True)

    def hit(self, pos) -> bool:
        return self.rect.inflate(0, self.DEPTH).collidepoint(pos)


def prompt(surface, label: str, center, t: float, dark: bool = True) -> pygame.Rect:
    """The "press space" button: a dark pill whose text fades out and in."""
    tw = width(label, 2, True)
    rect = pygame.Rect(0, 0, round(tw + 32), 26)
    rect.center = (round(center[0]), round(center[1] + 1.5 * math.sin(t * 3)))
    panel(surface, rect, INK if dark else CREAM, GOLD if dark else INK, radius=13,
          light=GREY_DARK if dark else None, dark=INK if dark else None)
    text(surface, label, rect.center, 2, GOLD_LIGHT if dark else INK, "center", True,
         alpha=50 + pulse(t) * 205 // 255)
    return rect


# ---------------------------------------------------------------------------
# Icons (small drawings, smoothed)
# ---------------------------------------------------------------------------

_ICON_COLORS = {
    "k": INK, "y": GOLD, "Y": GOLD_DARK, "l": GOLD_LIGHT, "g": GAIN, "G": GAIN_DARK, "L": GAIN_LIGHT,
    "r": LOSS, "R": LOSS_DARK, "w": WHITE, "c": CREAM, "s": (0xB8, 0xB0, 0xBC), "S": GREY_DARK,
    "b": BLUE, "B": (0x1F, 0x5C, 0x96), "n": (0x9A, 0x5B, 0x2E), "N": (0x5E, 0x33, 0x1C), "o": ORANGE,
}

ICONS = {
    "bag": ["..kk.kk....", "...kyk.....", "..kyyyk....", ".kyylyyk...", "kyyykyyyk..", "kyykkkyyk..",
            "kyyykyyyk..", "kyykkkyyk..", "kyyykyyyk..", ".kyyYyyk...", "..kkkkk...."],
    "bolt": ["......kkk..", ".....klyk..", "....klyk...", "...klyk....", "..klyyykk..", "..kkkyyyk..",
             "....kyyk...", "...kyyk....", "..kyyk.....", "..kyk......", "..kk......."],
    "camera": ["...........", "..kkkk.....", ".kssssk....", "kkkkkkkkkk.", "kssskkksssk", "ksskwbbkssk",
               "ksskbbbkssk", "ksskbbbkssk", "kssskkksssk", "kkkkkkkkkkk", "..........."],
    "battery": ["...........", "...........", "kkkkkkkkk..", "kLLggsssk..", "kLggsssskk.", "kggssssskk.",
                "kggssssskk.", "kgsssssskk.", "kkkkkkkkk..", "...........", "..........."],
    "case": ["...........", "....kkk....", "...k...k...", "kkkkkkkkkkk", "knnnnnnnnnk", "knnnkykknnk",
             "kkkkkkkkkkk", "knnnnnnnnnk", "kNnnnnnnnNk", "kkkkkkkkkkk", "..........."],
    "ship": [".....k.....", ".....krr...", ".....krrr..", ".....k.....", "..kkkkkkk..", "..kwbwbwk..",
             "kkkkkkkkkkk", "knnnnnnnnnk", ".knnnnnnnk.", "..kkkkkkk..", "bbbbbbbbbbb"],
    "card": ["kkkkkkkkk", "kcccccck.", "kcyyyyyck", "kcccccck.", "kcsssssck", "kcsssssck", "kcsssssck",
             "kcccccck.", "kkkkkkkkk"],
    "chart": ["k........", "k......g.", "k.....gg.", "k..g.gg..", "k.gggg...", "kgg......", "k........",
              "kkkkkkkkk", "........."],
    "crown": ["k..k..k", "kyk.kyk", "kylyyyk", "kyyyyyk", "kyrygyk", "kkkkkkk"],
    "speaker": ["....kk....", "...kwk..k.", "kkkwwk.k.k", "kwwwwk.k.k", "kwwwwk.k.k", "kkkwwk.k.k",
                "...kwk..k.", "....kk...."],
}
_VECTOR_ICONS = ("up", "down", "star", "sun", "ball", "die", "note")
_ICON_SIZE = {"up": (7, 8), "down": (7, 8), "star": (9, 9), "sun": (11, 11), "ball": (11, 11),
              "die": (9, 9), "note": (6, 7)}

_EVENT_ICONS = (("invest", "bag"), ("money", "bag"), ("blackout", "bolt"), ("power", "bolt"),
                ("touris", "camera"), ("travel", "camera"), ("drought", "sun"), ("rain", "sun"),
                ("electric", "battery"), ("car", "battery"), ("unemploy", "case"), ("job", "case"),
                ("cup", "ball"), ("football", "ball"), ("ship", "ship"), ("port", "ship"))


def event_icon(event) -> str:
    title = str(getattr(event, "title", "")).lower()
    for word, name in _EVENT_ICONS:
        if word in title:
            return name
    return "up" if getattr(event, "kind", "good") == "good" else "down"


def _vector_icon(name: str, w: float, h: float) -> pygame.Surface:
    s = gfx.surface((w, h))
    if name in ("up", "down"):
        body, light, dark = (GAIN, GAIN_LIGHT, GAIN_DARK) if name == "up" else (LOSS, LOSS_LIGHT, LOSS_DARK)
        pts = [(w / 2, 0.3), (w - 0.3, h * 0.5), (w * 0.7, h * 0.5), (w * 0.7, h - 0.4), (w * 0.3, h - 0.4),
               (w * 0.3, h * 0.5), (0.3, h * 0.5)]
        if name == "down":
            pts = [(x, h - y) for x, y in pts]
        gfx.polygon(s, INK, pts)
        inner = [(w / 2 + (x - w / 2) * 0.72, h / 2 + (y - h / 2) * 0.8) for x, y in pts]
        gfx.polygon(s, body, inner)
    elif name == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            r = (w / 2 - 0.3) if i % 2 == 0 else w / 4.6
            pts.append((w / 2 + math.cos(a) * r, h / 2 + 0.4 + math.sin(a) * r))
        gfx.polygon(s, INK, pts)
        gfx.polygon(s, GOLD, [(w / 2 + (x - w / 2) * 0.78, h / 2 + 0.4 + (y - h / 2 - 0.4) * 0.78) for x, y in pts])
    elif name == "sun":
        for i in range(8):
            a = i * math.pi / 4
            gfx.line(s, ORANGE, (w / 2 + math.cos(a) * 3.2, h / 2 + math.sin(a) * 3.2),
                     (w / 2 + math.cos(a) * 5.2, h / 2 + math.sin(a) * 5.2), 1)
        gfx.circle(s, INK, (w / 2, h / 2), 3.3)
        gfx.circle(s, GOLD, (w / 2, h / 2), 2.6)
        gfx.circle(s, GOLD_LIGHT, (w / 2 - 0.8, h / 2 - 0.8), 1.0)
    elif name == "ball":
        gfx.circle(s, INK, (w / 2, h / 2), w / 2 - 0.2)
        gfx.circle(s, WHITE, (w / 2, h / 2), w / 2 - 1)
        pent = [(w / 2 + math.cos(-math.pi / 2 + i * 2 * math.pi / 5) * 1.8,
                 h / 2 + math.sin(-math.pi / 2 + i * 2 * math.pi / 5) * 1.8) for i in range(5)]
        gfx.polygon(s, INK, pent)
        for x, y in pent:
            gfx.line(s, INK, (x, y), (w / 2 + (x - w / 2) * 2.6, h / 2 + (y - h / 2) * 2.6), 0.6)
    elif name == "die":
        gfx.rect(s, INK, (0, 0, w, h), 0, 2)
        gfx.rect(s, WHITE, (0.8, 0.8, w - 1.6, h - 1.6), 0, 1.5)
        for x, y in ((2.6, 2.6), (w / 2, h / 2), (w - 2.6, h - 2.6)):
            gfx.circle(s, INK, (x, y), 0.9)
    elif name == "note":
        gfx.fellipse(s, INK, 1.8, h - 1.4, 3.4, 2.6)
        gfx.fellipse(s, INK, w - 1.6, h - 2.0, 3.0, 2.4)
        gfx.line(s, INK, (3.2, h - 1.6), (3.2, 0.8), 0.9)
        gfx.line(s, INK, (w - 0.3, h - 2.2), (w - 0.3, 0.2), 0.9)
        gfx.line(s, INK, (3.2, 0.9), (w - 0.3, 0.2), 1.2)
    return s


def icon(name: str, scale: float = 1) -> pygame.Surface:
    """An icon `scale` times its normal size, drawn smooth (cached)."""
    key = (name, scale)
    surf = _icon_cache.get(key)
    if surf is not None:
        return surf
    if name in _VECTOR_ICONS:
        w, h = _ICON_SIZE[name]
        # drawn bigger, then scaled down: smooth edges
        big = _vector_icon(name, w * scale, h * scale)
        surf = big
    else:
        rows = ICONS[name]
        w = max(len(r) for r in rows)
        tiny = pygame.Surface((w, len(rows)), pygame.SRCALPHA)
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in _ICON_COLORS:
                    tiny.set_at((x, y), _ICON_COLORS[ch])
        big = pygame.transform.scale2x(pygame.transform.scale2x(pygame.transform.scale2x(tiny)))  # rounds the steps
        surf = pygame.transform.smoothscale(big, (gfx.p(w * scale), gfx.p(len(rows) * scale)))
    surf = prep(surf)
    _icon_cache[key] = surf
    return surf


def draw_icon(surface, name: str, center, scale: float = 1) -> pygame.Rect:
    return gfx.place(surface, icon(name, scale), center, "center")


def trend_mark(surface, center, value, scale: float = 1) -> None:
    if value > 0:
        draw_icon(surface, "up", center, scale)
    elif value < 0:
        draw_icon(surface, "down", center, scale)


# ---------------------------------------------------------------------------
# Pawns, coins, rays
# ---------------------------------------------------------------------------

def pawn_sprite(color, scale: float = 1) -> pygame.Surface:
    """A smooth, shaded team pawn (11 x 15 layout units at scale 1)."""
    key = (rgb(color), scale)
    surf = _pawn_cache.get(key)
    if surf is not None:
        return surf
    k = scale
    s = gfx.surface((11 * k + 2, 15 * k + 2))
    ox, oy = 1, 1
    body, light, dark = rgb(color), shade(color, 1.45), shade(color, 0.62)
    o = 0.8
    base = (ox + 5.5 * k, oy + 12.6 * k)
    torso = [(ox + 4.0 * k, oy + 6.0 * k), (ox + 7.0 * k, oy + 6.0 * k), (ox + 8.7 * k, oy + 12.2 * k),
             (ox + 2.3 * k, oy + 12.2 * k)]
    head = (ox + 5.5 * k, oy + 3.0 * k)
    # outline first, a bit bigger
    gfx.fellipse(s, INK, base[0], base[1], 10.6 * k + 2 * o, 3.6 * k + 2 * o)
    gfx.polygon(s, INK, [(x + (o if x > ox + 5.5 * k else -o), y - (o if y < oy + 7 * k else 0)) for x, y in torso])
    gfx.circle(s, INK, head, 2.7 * k + o)
    gfx.fellipse(s, INK, ox + 5.5 * k, oy + 6.2 * k, 5.4 * k + 2 * o, 1.9 * k + 2 * o)
    # the pawn
    gfx.fellipse(s, dark, base[0], base[1] + 0.4 * k, 10.6 * k, 3.4 * k)
    gfx.fellipse(s, body, base[0], base[1] - 0.3 * k, 10.0 * k, 2.8 * k)
    gfx.polygon(s, body, torso)
    gfx.polygon(s, dark, [(ox + 6.0 * k, oy + 6.0 * k), (ox + 7.0 * k, oy + 6.0 * k), (ox + 8.7 * k, oy + 12.2 * k),
                          (ox + 6.6 * k, oy + 12.2 * k)])
    gfx.polygon(s, light, [(ox + 4.2 * k, oy + 6.5 * k), (ox + 4.9 * k, oy + 6.5 * k), (ox + 4.0 * k, oy + 11.6 * k),
                           (ox + 3.0 * k, oy + 11.6 * k)])
    gfx.fellipse(s, body, ox + 5.5 * k, oy + 6.2 * k, 5.4 * k, 1.9 * k)
    gfx.circle(s, body, head, 2.7 * k)
    gfx.circle(s, dark, (head[0] + 0.5 * k, head[1] + 0.5 * k), 2.1 * k)
    gfx.circle(s, body, (head[0] - 0.2 * k, head[1] - 0.2 * k), 2.1 * k)
    gfx.circle(s, light, (head[0] - 0.9 * k, head[1] - 0.9 * k), 0.9 * k)
    surf = prep(s)
    _pawn_cache[key] = surf
    return surf


def pawn(surface, foot, color, scale: float = 1, lift: float = 0, squash: float = 1.0,
         shadow: bool = True) -> pygame.Rect:
    """A team pawn standing at `foot` (bottom centre); `lift` raises it in the air."""
    x, y = foot
    sprite = pawn_sprite(color, scale)
    if shadow:
        sw = max(4, (10 - min(6, lift / 4)) * scale)
        layer_alpha = (20, 8, 24, 90)
        sh = gfx.surface((sw + 2, 4 * scale))
        gfx.fellipse(sh, layer_alpha, (sw + 2) / 2, 2 * scale, sw, 3 * scale)
        gfx.place(surface, sh, (x, y - 0.5 * scale), "center")
    if squash != 1.0:
        sprite = pygame.transform.smoothscale(sprite, (max(1, round(sprite.get_width() / squash)),
                                                       max(1, round(sprite.get_height() * squash))))
    return gfx.place(surface, sprite, (x, y - lift + 1), "midbottom")


def coin(surface, center, r: float, phase: float) -> None:
    """A gold coin spinning around its upright axis (phase in turns)."""
    cx, cy = center
    w = max(0.6, r * abs(math.cos(phase * 2 * math.pi)))
    gfx.fellipse(surface, INK, cx, cy, 2 * w + 1.2, 2 * r + 1.2)
    gfx.fellipse(surface, GOLD_DARK, cx + 0.4, cy, 2 * w, 2 * r)
    gfx.fellipse(surface, GOLD, cx, cy, 2 * w - 0.6, 2 * r - 0.6)
    if w > 1.6:
        gfx.fellipse(surface, GOLD_LIGHT, cx - w * 0.25, cy - r * 0.25, w * 0.8, r * 0.8)


def rays(surface, center, radius: float, color, angle: float, count: int = 12) -> None:
    cx, cy = center
    step = 2 * math.pi / count
    for i in range(count):
        a = angle + i * step
        pts = [(cx, cy), (cx + math.cos(a) * radius, cy + math.sin(a) * radius),
               (cx + math.cos(a + step / 2) * radius, cy + math.sin(a + step / 2) * radius)]
        gfx.polygon(surface, color, pts)


def africa_points(cx: float, cy: float, scale: float, squeeze: float = 1.0) -> list[tuple[float, float]]:
    return [(cx + (lon - 17) * scale * squeeze, cy - (lat - 2) * scale) for lon, lat in AFRICA]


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
    t = min(1.0, max(0.0, t))
    c = 1.9
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def bounce(t: float) -> float:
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
    return x / _speed()


def pulse(t: float, period: float = 1.0) -> int:
    return round(255 * (0.5 + 0.5 * math.cos(2 * math.pi * t / period)))


# ---------------------------------------------------------------------------
# Particles
# ---------------------------------------------------------------------------

class Particles:
    """Small round particles: confetti, sparks, coins and dust."""

    GRAVITY = 260.0

    def __init__(self):
        self.parts: list[list] = []

    def add(self, x, y, vx, vy, life, color, size=2, kind="dot", gravity=1.0, drag=1.2) -> None:
        self.parts.append([float(x), float(y), float(vx), float(vy), 0.0, float(life), color, size,
                           kind, gravity, drag, random.random()])

    def burst(self, origin, count: int, colors, speed=(60, 160), up: bool = True, kind="dot",
              life=(0.8, 1.6), size=(1, 3), gravity=1.0) -> None:
        for _ in range(count):
            a = random.uniform(-math.pi * 0.95, -math.pi * 0.05) if up else random.uniform(0, 2 * math.pi)
            v = random.uniform(*speed)
            self.add(origin[0], origin[1], math.cos(a) * v, math.sin(a) * v, random.uniform(*life),
                     random.choice(colors), random.uniform(*size), kind, gravity)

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
                gfx.fellipse(surface, color, x, y, max(0.6, size * 2 * flip), size)
            elif kind == "spark":
                gfx.circle(surface, color, (x, y), max(0.5, size * left * 0.7))
            else:
                gfx.circle(surface, color, (x, y), max(0.5, size * (0.5 if left > 0.3 else 0.35)))

    def clear(self) -> None:
        self.parts = []


class Confetti(Particles):
    def __init__(self, colors: list):
        super().__init__()
        self.colors = [rgb(c) for c in colors] or [GAIN]

    def burst(self, origin, count: int = 140, *args, **kw) -> None:
        cols = self.colors + [GOLD, GOLD_LIGHT, WHITE]
        for _ in range(count):
            a = random.uniform(-math.pi * 0.92, -math.pi * 0.08)
            v = random.uniform(120, 330)
            self.add(origin[0] + random.uniform(-40, 40), origin[1], math.cos(a) * v, math.sin(a) * v,
                     random.uniform(2.0, 3.2), random.choice(cols), random.uniform(1.6, 2.6), "confetti",
                     0.55, 1.6)

    @property
    def done(self) -> bool:
        return not self.parts


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------

def image(name: str, height: float, smooth: bool = True) -> pygame.Surface | None:
    """assets/images/{name} scaled smoothly to `height` layout units, or None."""
    key = (name, float(height))
    if key in _image_cache:
        return _image_cache[key]
    surf = None
    path = Path(_assets) / "images" / name
    if path.is_file():
        try:
            img = pygame.image.load(str(path))
            h = gfx.p(height)
            w = max(1, round(img.get_width() * h / img.get_height()))
            surf = prep(gfx.smooth(img, (w, h)))
        except Exception:
            surf = None
    _image_cache[key] = surf
    return surf
