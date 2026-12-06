"""Drawing helpers for Africa Rising: palette, smooth text, round-cornered
panels, 3D buttons, icons, pawns, coins and particles.

Positions and sizes are in layout units on a 640 x 360 grid (they may be
fractional, so things glide smoothly); gfx turns them into real pixels on the
high-resolution canvas. Anything detailed (icons, outlined text, coins) is
drawn at double size and scaled down smoothly, then kept for reuse.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from types import GeneratorType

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
BLUE_DARK = (0x1F, 0x5C, 0x96)
BROWN = (0x9A, 0x5B, 0x2E)
BROWN_DARK = (0x5E, 0x33, 0x1C)
SILVER = (0xC4, 0xCB, 0xD6)
LINE = CREAM_DARK
LANDED = GAIN_LIGHT

_assets = Path("assets")
_fonts: dict = {}
_font_files: dict = {}
_metric_cache: dict = {}
_text_cache: dict = {}
_image_cache: dict = {}
_icon_cache: dict = {}
_pawn_cache: dict = {}
_shadow_cache: dict = {}
_panel_cache: dict = {}
_kente_cache: dict = {}
_medal_cache: dict = {}
_TEXT_CACHE_MAX = 900


def init(assets_dir: Path) -> None:
    global _assets
    _assets = Path(assets_dir)
    for cache in (_fonts, _metric_cache, _text_cache, _image_cache, _icon_cache, _pawn_cache, _shadow_cache,
                  _panel_cache, _kente_cache, _medal_cache):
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


def mix(a, b, k: float) -> tuple[int, int, int]:
    k = min(1.0, max(0.0, k))
    a, b = rgb(a), rgb(b)
    return tuple(round(a[i] + (b[i] - a[i]) * k) for i in range(3))


def supersample(size, draw, k: int = 2) -> pygame.Surface:
    """Draw at `k` times the resolution, then scale down smoothly (very clean edges).
    `size` is in layout units; `draw(surface)` uses layout units as usual."""
    old = gfx.S
    gfx.S = old * k
    try:
        big = gfx.surface(size)
        draw(big)
    finally:
        gfx.S = old
    return prep(pygame.transform.smoothscale(big, (max(1, round(size[0] * old)), max(1, round(size[1] * old)))))


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

def _style(size: float, bold: bool) -> str:
    if bold and size >= 4 and "display" in _font_files:
        return "display"
    return "bold" if bold else "text"


def _px(size: float, bold: bool, s: float | None = None) -> int:
    k = 11.5 if _style(size, bold) == "display" else 9.0
    return max(6, round(size * k * (s or gfx.S)))


def _font_px(style: str, px: int, bold: bool) -> pygame.font.Font:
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


def _font(size: float, bold: bool) -> pygame.font.Font:
    return _font_px(_style(size, bold), _px(size, bold), bold)


def _metrics(size: float, bold: bool) -> tuple[int, int, int]:
    """(space above the capitals, capital height, descent) in real pixels (cached)."""
    key = (_style(size, bold), _px(size, bold))
    m = _metric_cache.get(key)
    if m is None:
        f = _font(size, bold)
        try:
            cap = f.metrics("H")[0][3]
        except Exception:
            cap = round(f.get_ascent() * 0.72)
        m = _metric_cache[key] = (f.get_ascent() - cap, cap, -f.get_descent())
    return m


def line_h(size: float) -> float:
    return 11 * size + (1 if size == 1 else 0)


def _size_px(s: str, size: float, bold: bool) -> int:
    key = ("w", s, _style(size, bold), _px(size, bold))
    w = _text_cache.get(key)
    if w is None:
        w = _remember(key, _font(size, bold).size(s)[0])
    return w


def width(s, size: float = 2, bold: bool = False) -> float:
    if not s:
        return 0
    return _size_px(str(s), size, bold) / gfx.S


def wrap(s, size: float, max_width: float, bold: bool = False) -> list[str]:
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


def _plain(s: str, size: float, color, bold: bool) -> pygame.Surface:
    key = ("plain", s, size, rgb(color), bold, gfx.S)
    surf = _text_cache.get(key)
    if surf is None:
        surf = _remember(key, prep(_font(size, bold).render(s, True, rgb(color))))
    return surf


def _disc(r: int) -> pygame.Surface:
    d = pygame.Surface((2 * r + 1, 2 * r + 1), pygame.SRCALPHA)
    pygame.draw.circle(d, (255, 255, 255, 255), (r, r), r)
    return d


def render(s, size: float = 2, color=INK, bold: bool = False, outline=None, shadow=None,
           depth: float = 0, depth_color=None, gradient=None):
    """(surface, left padding, top padding) in real pixels. Cached.

    Outlined, 3D and gradient text is built at twice the size and scaled down,
    which gives smooth edges."""
    s = str(s)
    if outline is None and shadow is None and not depth and not gradient:
        return _plain(s, size, color, bold), 0, 0
    build = render_later(s, size, color, bold, outline, shadow, depth, depth_color, gradient)
    if not isinstance(build, GeneratorType):
        return build                         # it was ready
    while True:
        try:
            next(build)
        except StopIteration as done:
            return done.value


def render_later(s, size: float = 2, color=INK, bold: bool = False, outline=None, shadow=None,
                 depth: float = 0, depth_color=None, gradient=None):
    """The same as render(), for styled text, but as small steps: a generator that
    builds the text a few pieces at a time (one step per frame keeps the game
    smooth) and returns render()'s result at the end. If the text is already
    built, the result itself is returned instead."""
    s = str(s)
    key = ("style", s, size, rgb(color), bold, outline and rgb(outline), shadow and rgb(shadow), depth,
           depth_color and rgb(depth_color), tuple(rgb(c) for c in gradient) if gradient else None, gfx.S)
    hit = _text_cache.get(key)
    if hit is not None:
        return hit
    return _build_styled(key, s, size, color, bold, outline, shadow, depth, depth_color, gradient)


BLITS_PER_STEP = 5


def _build_styled(key, s, size, color, bold, outline, shadow, depth, depth_color, gradient):
    k = 2                                                    # supersampling factor
    S2 = gfx.S * k
    style = _style(size, bold)
    f = _font_px(style, _px(size, bold, S2), bold)
    mask = f.render(s, True, WHITE)
    try:
        cap = f.metrics("H")[0][3]
    except Exception:
        cap = round(f.get_ascent() * 0.72)
    top = f.get_ascent() - cap
    if gradient:
        cols = [rgb(c) for c in gradient]
        column = pygame.Surface((1, mask.get_height()), pygame.SRCALPHA)   # one pixel wide, then stretched
        for y in range(mask.get_height()):
            g = min(1.0, max(0.0, (y - top) / max(1, cap))) * (len(cols) - 1)
            i = min(len(cols) - 2, int(g)) if len(cols) > 1 else 0
            column.set_at((0, y), (*mix(cols[i], cols[min(len(cols) - 1, i + 1)], g - i), 255))
        bands = pygame.transform.scale(column, mask.get_size())
        face = mask.copy()
        face.blit(bands, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    else:
        face = f.render(s, True, rgb(color))
    yield
    o = round((0.9 if size < 4 else 1.5) * S2) if outline is not None else 0
    dpx = round(depth * S2)
    sh = round(size * 0.6 * S2) if shadow is not None else 0
    w = face.get_width() + 2 * o + sh
    h = face.get_height() + 2 * o + dpx + sh
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    count = 0

    # a thick silhouette (the letters grown by the outline width), built once
    if o:
        grown = pygame.Surface((mask.get_width() + 2 * o, mask.get_height() + 2 * o), pygame.SRCALPHA)
        for dx in range(-o, o + 1, max(1, o // 3)):
            for dy in range(-o, o + 1, max(1, o // 3)):
                if dx * dx + dy * dy <= o * o + 1:
                    grown.blit(mask, (o + dx, o + dy), special_flags=pygame.BLEND_RGBA_MAX)
                    count += 1
                    if count % BLITS_PER_STEP == 0:
                        yield
    else:
        grown = mask

    def tinted(src, color):
        t = src.copy()
        t.fill((*rgb(color), 255), special_flags=pygame.BLEND_RGBA_MULT)
        return t

    if shadow is not None:
        sil = tinted(grown, shadow)
        for dy in range(0, dpx + 1, max(1, dpx // 6 or 1)):
            surf.blit(sil, (sh, sh + dy))
        yield
    if outline is not None:
        sil = tinted(grown, outline)
        step = max(1, S2 // 3)
        for dy in list(range(0, dpx, step)) + [dpx]:
            surf.blit(sil, (0, dy))
            count += 1
            if count % BLITS_PER_STEP == 0:
                yield
    if dpx:
        side = tinted(mask, depth_color or (0, 0, 0))
        step = max(1, S2 // 3)
        for dy in list(range(dpx, 0, -step)):
            surf.blit(side, (o, o + dy))
            count += 1
            if count % BLITS_PER_STEP == 0:
                yield
    surf.blit(face, (o, o))
    yield
    small = pygame.transform.smoothscale(surf, (max(1, round(w / k)), max(1, round(h / k))))
    return _remember(key, (prep(small), round(o / k), round(o / k)))


def text(surface, s, pos, size: float = 2, color=INK, anchor: str = "topleft", bold: bool = False,
         outline=None, shadow=None, depth: float = 0, depth_color=None, gradient=None,
         alpha: int = 255, scale: float = 1.0) -> pygame.Rect:
    """Draw one line of text. `pos` (layout units, may be fractional) is where the
    `anchor` point of the capital letters goes. `scale` grows or shrinks it
    smoothly around that point (for pop-in effects). Returns the covered rect."""
    s = str(s)
    surf, padx, pady = render(s, size, color, bold, outline, shadow, depth, depth_color, gradient)
    top, cap, desc = _metrics(size, bold)
    tw = _size_px(s, size, bold)
    box = pygame.FRect(0, 0, tw, cap)
    setattr(box, anchor, (pos[0] * gfx.S, pos[1] * gfx.S))
    x, y = box.x - padx, box.y - top - pady
    if scale != 1.0 and scale > 0:
        ax, ay = getattr(box, anchor)
        w2, h2 = max(1, round(surf.get_width() * scale)), max(1, round(surf.get_height() * scale))
        surf = pygame.transform.smoothscale(surf, (w2, h2))
        x, y = ax + (x - ax) * scale, ay + (y - ay) * scale
    if alpha < 255:
        if alpha <= 0:
            return gfx.L(pygame.Rect(round(box.x), round(box.y), tw, cap + desc))
        surf = surf.copy()
        surf.set_alpha(int(alpha))
    surface.blit(surf, (round(x), round(y)))
    return gfx.L(pygame.Rect(round(box.x), round(box.y), tw, cap + desc))


def paragraph(surface, s, pos, size: float, color, max_width: float, bold: bool = False,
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
    r = pygame.FRect(rect)
    key = (round(r.w), round(r.h), round(radius), strength, gfx.S)
    layer = _shadow_cache.get(key)
    if layer is None:
        pad = 3
        small = pygame.Surface((max(1, round(r.w) + 2 * pad), max(1, round(r.h) + 2 * pad)), pygame.SRCALPHA)
        pygame.draw.rect(small, (20, 8, 24, strength), (pad, pad, round(r.w), round(r.h)),
                         border_radius=max(0, round(radius)))
        big = (gfx.p(small.get_width()), gfx.p(small.get_height()))
        half = pygame.transform.smoothscale(small, (max(1, small.get_width() // 2), max(1, small.get_height() // 2)))
        layer = prep(pygame.transform.smoothscale(half, big))
        if len(_shadow_cache) > 200:
            _shadow_cache.clear()
        _shadow_cache[key] = layer
    gfx.blit(surface, layer, (r.x - 3 + offset[0], r.y - 3 + offset[1]))


def panel(surface, rect, fill=CREAM, border=INK, depth: float = 0, side=None, chamfer: float = 3,
          shadow: bool = True, light=None, dark=None, radius: float | None = None):
    """A round-cornered panel with a thin outline, a soft shadow, a light top edge
    and a darker bottom edge. `depth` makes it a 3D slab. The position may be
    fractional (smooth motion). Each look is drawn once and then reused."""
    rect = pygame.FRect(rect)
    w, h = round(rect.w), round(rect.h)
    key = (w, h, rgb(fill), border and rgb(border), round(depth, 2), side and rgb(side), chamfer, shadow,
           light and rgb(light), dark and rgb(dark), radius, gfx.S)
    sprite = _panel_cache.get(key)
    if sprite is None:
        sprite = gfx.surface((w + 12, h + depth + 12))
        _panel_raw(sprite, pygame.Rect(4, 4, w, h), fill, border, depth, side, chamfer, shadow,
                   light, dark, radius)
        sprite = prep(sprite)
        if len(_panel_cache) > 500:
            _panel_cache.clear()
        _panel_cache[key] = sprite
    gfx.blit(surface, sprite, (rect.x - 4, rect.y - 4))
    return rect


def _panel_raw(surface, rect, fill, border, depth, side, chamfer, shadow, light, dark, radius) -> None:
    rad = radius if radius is not None else max(3.0, chamfer * 2.2)
    rad = min(rad, rect.h / 2, rect.w / 2)
    if shadow:
        soft_shadow(surface, pygame.FRect(rect).inflate(0, depth).move(0, depth / 2), rad)
    if depth:
        body = pygame.FRect(rect).move(0, depth)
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


def kente(surface, rect, offset: float = 0, radius: float = 3) -> None:
    """A strip in the style of kente cloth (gold, green, red and black) with
    rounded ends. Drawn once per size and reused."""
    rect = pygame.FRect(rect)
    key = (round(rect.w), round(rect.h), round(radius), gfx.S)
    layer = _kente_cache.get(key)
    if layer is None:
        w, h = round(rect.w), round(rect.h)

        def draw(s):
            gfx.fill(s, GOLD)
            unit = 24
            for x in range(-unit, w + unit, unit):
                gfx.rect(s, INK, (x, 0, 2, h), 0, 0)
                gfx.rect(s, GAIN, (x + 3, 0.8, 4, h - 1.6), 0, 1)
                gfx.rect(s, LOSS, (x + 14, 1.2, 4, h - 2.4), 0, 1)
                mid = h / 2
                gfx.polygon(s, INK, [(x + 10, mid - 2.6), (x + 12.6, mid), (x + 10, mid + 2.6), (x + 7.4, mid)])
            mask = gfx.surface((w, h))
            gfx.rect(mask, WHITE, (0, 0, w, h), 0, radius)
            s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        layer = supersample((w, h), draw)
        if len(_kente_cache) > 80:
            _kente_cache.clear()
        _kente_cache[key] = layer
    gfx.blit(surface, layer, rect.topleft)


def ribbon(surface, center, label: str, fill=GAIN, size: float = 2, color=WHITE, min_w: float = 0):
    """A banner with folded tails and a label in the middle (smooth position)."""
    tw = width(label, size, True)
    w = round(max(min_w, tw + 28))
    h = round(10 * size + 6)
    rect = pygame.FRect(0, 0, w, h)
    rect.center = center
    dark = shade(fill, 0.6)
    for side in (-1, 1):
        tx = rect.left - 9 if side < 0 else rect.right - 7
        top, bottom = rect.y + 5, rect.y + 5 + h
        if side < 0:
            pts = [(tx + 16, top), (tx, top), (tx + 6, (top + bottom) / 2), (tx, bottom), (tx + 16, bottom)]
        else:
            pts = [(tx, top), (tx + 16, top), (tx + 10, (top + bottom) / 2), (tx + 16, bottom), (tx, bottom)]
        gfx.polygon(surface, INK, pts)
        cx = sum(x for x, _ in pts) / 5
        cy = (top + bottom) / 2
        gfx.polygon(surface, dark, [(cx + (x - cx) * 0.88, cy + (y - cy) * 0.86) for x, y in pts])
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

    def draw(self, surface, hover: bool = False, rise: float = 0, offset: float = 0) -> None:
        face = pygame.FRect(self.rect).move(0, offset - rise + (2 if hover else 0))
        sink = 2 if hover else 0
        panel(surface, face, GOLD_LIGHT if hover else self.color, INK, depth=self.DEPTH - sink,
              side=GOLD_DARK if hover else CREAM_DARK, radius=6)
        bx, by = face.x + self.PAD + self.BADGE / 2, face.y + self.PAD - 1 + self.BADGE / 2
        gfx.circle(surface, INK, (bx, by), self.BADGE / 2)
        text(surface, self.number, (bx, by), 2, GOLD_LIGHT, "center", True)
        x = face.x + self.PAD + self.BADGE + 6
        for i, line in enumerate(wrap(self.label, self.SIZE, self.label_width(self.rect.w), True)):
            text(surface, line, (x, face.y + self.PAD + 2 + i * line_h(self.SIZE)), self.SIZE, INK, bold=True)

    def hit(self, pos) -> bool:
        return self.rect.inflate(0, self.DEPTH).collidepoint(pos)


def prompt(surface, label: str, center, t: float, dark: bool = True):
    """The "press space" button: a dark pill that floats gently; its text fades out and in."""
    tw = width(label, 2, True)
    rect = pygame.FRect(0, 0, round(tw + 32), 26)
    rect.center = (center[0], center[1] + 1.6 * math.sin(t * 2.6))
    panel(surface, rect, INK if dark else CREAM, GOLD if dark else INK, radius=13,
          light=GREY_DARK if dark else None, dark=INK if dark else None)
    text(surface, label, rect.center, 2, GOLD_LIGHT if dark else INK, "center", True,
         alpha=60 + pulse(t, 1.4) * 195 // 255)
    return rect


# ---------------------------------------------------------------------------
# Icons (smooth drawings)
# ---------------------------------------------------------------------------

_EVENT_ICONS = (("mobile", "phone"), ("debt", "debt"), ("trade", "truck"), ("brain", "plane"),
                ("gas", "flame"), ("disease", "medical"), ("flood", "wave"), ("gold", "gold"),
                ("invest", "bag"), ("money", "bag"), ("blackout", "bolt"), ("power", "bolt"),
                ("touris", "camera"), ("travel", "camera"), ("drought", "sun"), ("rain", "sun"),
                ("electric", "battery"), ("car", "battery"), ("unemploy", "case"), ("job", "case"),
                ("cup", "ball"), ("football", "ball"), ("ship", "ship"), ("port", "ship"))


def event_icon(event) -> str:
    title = str(getattr(event, "title", "")).lower()
    for word, name in _EVENT_ICONS:
        if word in title:
            return name
    return "up" if getattr(event, "kind", "good") == "good" else "down"


def _outlined(s, color, pts, o=0.7) -> None:
    """A filled polygon with an ink outline."""
    gfx.lines(s, INK, True, pts, 2 * o)
    gfx.polygon(s, INK, pts)
    gfx.polygon(s, color, pts)
    gfx.lines(s, INK, True, pts, o)


def _orect(s, color, rect, radius=1.2, o=0.7) -> None:
    r = pygame.FRect(rect)
    gfx.rect(s, INK, r.inflate(2 * o, 2 * o), 0, radius + o)
    gfx.rect(s, color, r, 0, radius)


def _ocircle(s, color, c, r, o=0.7) -> None:
    gfx.circle(s, INK, c, r + o)
    gfx.circle(s, color, c, r)


def _draw_icon(s, name: str) -> None:
    """Icons are drawn in a 12 x 12 box (layout units)."""
    if name in ("up", "down"):
        body = GAIN if name == "up" else LOSS
        pts = [(6, 0.8), (11.2, 6), (8.2, 6), (8.2, 11.2), (3.8, 11.2), (3.8, 6), (0.8, 6)]
        if name == "down":
            pts = [(x, 12 - y) for x, y in pts]
        _outlined(s, body, pts, 0.8)
        hl = [(6, 2.4), (9, 5.4), (6.8, 5.4), (6.8, 6.2)] if name == "up" else [(4.6, 2.2), (5.6, 2.2), (5.6, 6.6), (4.6, 6.6)]
        gfx.polygon(s, shade(body, 1.4), hl)
    elif name == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            r = 5.4 if i % 2 == 0 else 2.4
            pts.append((6 + math.cos(a) * r, 6.6 + math.sin(a) * r))
        _outlined(s, GOLD, pts, 0.7)
        gfx.circle(s, GOLD_LIGHT, (5, 5.4), 1.0)
    elif name == "sun":
        for i in range(8):
            a = i * math.pi / 4
            gfx.line(s, ORANGE, (6 + math.cos(a) * 3.8, 6 + math.sin(a) * 3.8),
                     (6 + math.cos(a) * 5.6, 6 + math.sin(a) * 5.6), 1.1)
        _ocircle(s, GOLD, (6, 6), 3.0)
        gfx.circle(s, GOLD_LIGHT, (5.1, 5.1), 1.1)
    elif name == "ball":
        _ocircle(s, WHITE, (6, 6), 5.0)
        pent = [(6 + math.cos(-math.pi / 2 + i * 2 * math.pi / 5) * 1.9,
                 6 + math.sin(-math.pi / 2 + i * 2 * math.pi / 5) * 1.9) for i in range(5)]
        gfx.polygon(s, INK, pent)
        for x, y in pent:
            gfx.line(s, INK, (x, y), (6 + (x - 6) * 2.5, 6 + (y - 6) * 2.5), 0.6)
    elif name == "bag":
        _ocircle(s, GOLD, (6, 7.5), 4.2)
        _outlined(s, GOLD, [(4.2, 2.0), (7.8, 2.0), (7.0, 3.8), (5.0, 3.8)], 0.6)
        gfx.line(s, GOLD_DARK, (4.6, 3.9), (7.4, 3.9), 0.8)
        gfx.circle(s, GOLD_LIGHT, (4.6, 6.0), 1.1)
        text(s, "$", (6.1, 7.7), 0.75, GOLD_DARK, "center", True)
    elif name == "bolt":
        _outlined(s, GOLD, [(7.6, 0.6), (2.6, 6.8), (5.8, 6.8), (4.4, 11.4), (9.6, 4.8), (6.4, 4.8), (8.4, 0.6)], 0.7)
        gfx.line(s, GOLD_LIGHT, (7.2, 1.6), (4.4, 5.6), 0.6)
    elif name == "camera":
        _orect(s, SILVER, (4, 2.4, 4, 2.4), 0.8)
        _orect(s, SILVER, (1, 3.6, 10, 7), 1.6)
        _ocircle(s, BLUE_DARK, (6, 7.1), 2.5, 0.7)
        gfx.circle(s, BLUE, (6, 7.1), 1.7)
        gfx.circle(s, WHITE, (5.3, 6.4), 0.6)
        gfx.circle(s, LOSS, (9.2, 5.0), 0.6)
    elif name == "battery":
        _orect(s, SILVER, (1, 3.6, 9, 5.6), 1.2)
        _orect(s, SILVER, (10.2, 5.4, 1.0, 2.0), 0.4, 0.5)
        gfx.rect(s, GAIN, (1.8, 4.4, 4.6, 4.0), 0, 0.8)
        gfx.rect(s, GAIN_LIGHT, (1.8, 4.4, 4.6, 1.2), 0, 0.6)
        gfx.polygon(s, GOLD, [(7.6, 4.2), (6.0, 6.6), (7.2, 6.6), (6.6, 8.6), (8.6, 5.8), (7.4, 5.8)])
    elif name == "case":
        gfx.lines(s, INK, False, [(4.2, 4), (4.2, 2.4), (7.8, 2.4), (7.8, 4)], 1.0)
        _orect(s, BROWN, (1, 4, 10, 6.6), 1.4)
        gfx.rect(s, BROWN_DARK, (1, 6.6, 10, 0.8), 0, 0)
        _orect(s, GOLD, (5.2, 6.0, 1.6, 1.6), 0.4, 0.5)
    elif name == "ship":
        gfx.line(s, INK, (6, 0.6), (6, 5.4), 0.8)
        _outlined(s, LOSS, [(6.4, 0.8), (9.0, 1.8), (6.4, 2.8)], 0.5)
        _orect(s, WHITE, (3.4, 4.4, 5.2, 2.0), 0.4, 0.6)
        _outlined(s, BROWN, [(0.6, 6.4), (11.4, 6.4), (9.6, 9.4), (2.4, 9.4)], 0.7)
        pts = [(x / 2, 10.6 + 0.6 * math.sin(x * 0.9)) for x in range(0, 25)]
        gfx.lines(s, BLUE, False, pts, 1.0)
    elif name == "phone":
        _orect(s, INK, (3.2, 0.8, 5.6, 10.4), 1.4, 0.4)
        gfx.rect(s, BLUE, (3.9, 1.9, 4.2, 7.2), 0, 0.6)
        gfx.rect(s, GAIN_LIGHT, (4.6, 3.0, 2.8, 1.6), 0, 0.5)
        gfx.rect(s, WHITE, (4.6, 5.4, 2.8, 0.7), 0, 0.3)
        gfx.rect(s, WHITE, (4.6, 6.6, 2.0, 0.7), 0, 0.3)
        gfx.circle(s, SILVER, (6, 10.1), 0.5)
    elif name == "debt":
        for i, y in enumerate((9.4, 7.8, 6.2)):
            gfx.fellipse(s, INK, 4.8, y + 0.6, 8.6, 3.6)
            gfx.fellipse(s, GOLD_DARK, 4.8, y + 0.4, 7.4, 2.6)
            gfx.fellipse(s, GOLD, 4.8, y - 0.2, 7.4, 2.4)
        _outlined(s, LOSS, [(9.0, 1.0), (11.0, 1.0), (11.0, 5.0), (12.0, 5.0), (10.0, 7.6), (8.0, 5.0), (9.0, 5.0)], 0.6)
    elif name == "truck":
        _orect(s, GOLD, (0.8, 2.8, 7, 5.6), 0.8)
        _outlined(s, LOSS, [(8.2, 4.4), (10.2, 4.4), (11.4, 6.2), (11.4, 8.4), (8.2, 8.4)], 0.6)
        gfx.rect(s, BLUE, (8.8, 5.0, 1.4, 1.4), 0, 0.3)
        for x in (3.0, 9.4):
            _ocircle(s, GREY_DARK, (x, 9.2), 1.4, 0.5)
            gfx.circle(s, SILVER, (x, 9.2), 0.5)
    elif name == "plane":
        body = [(1.0, 6.6), (9.6, 5.0), (11.4, 5.6), (11.0, 6.6), (2.4, 7.6)]
        _outlined(s, WHITE, body, 0.6)
        _outlined(s, BLUE, [(5.0, 6.0), (7.4, 1.6), (8.6, 1.8), (7.4, 5.6)], 0.5)
        _outlined(s, BLUE, [(4.6, 7.0), (6.6, 10.4), (7.8, 10.2), (7.0, 6.8)], 0.5)
        _outlined(s, BLUE, [(1.4, 6.4), (1.0, 3.6), (2.2, 3.8), (3.0, 6.2)], 0.5)
    elif name == "flame":
        def drop(scale, color):
            pts = [(6 + math.sin(a) * 4.2 * scale, 7.4 + math.cos(a) * 3.8 * scale) for a in
                   [i * math.pi / 10 for i in range(-14, 15)] if abs(a) <= math.pi * 0.72]
            pts.insert(len(pts) // 2, (6, 7.4 + 3.8 * scale))
            tip = (6.6, 7.4 - 6.6 * scale)
            return [tip] + sorted(pts, key=lambda q: math.atan2(q[0] - 6, q[1] - 7.4))
        _outlined(s, ORANGE, drop(1.0, ORANGE), 0.7)
        gfx.polygon(s, GOLD, drop(0.62, GOLD))
        gfx.polygon(s, GOLD_LIGHT, [(6, 9.6), (5.2, 8.6), (6.2, 6.6), (6.8, 8.6)])
    elif name == "medical":
        _ocircle(s, WHITE, (6, 6), 5.0)
        gfx.rect(s, LOSS, (4.7, 2.6, 2.6, 6.8), 0, 0.5)
        gfx.rect(s, LOSS, (2.6, 4.7, 6.8, 2.6), 0, 0.5)
    elif name == "wave":
        for k, (y, col) in enumerate(((4.4, BLUE), (7.8, BLUE_DARK))):
            pts = [(x / 3, y + 1.3 * math.sin(x / 3 * 1.1 + k)) for x in range(0, 37)]
            band = pts + [(12, y + 3.4), (0, y + 3.4)]
            gfx.polygon(s, col, band)
            gfx.lines(s, WHITE if k == 0 else BLUE, False, pts, 0.7)
        gfx.rect(s, BLUE_DARK, (0, 10.6, 12, 1.2), 0, 0)
    elif name == "gold":
        for x, y in ((0.8, 6.4), (6.2, 6.4), (3.5, 2.4)):
            _outlined(s, GOLD, [(x + 1.2, y), (x + 4.2, y), (x + 5.2, y + 3.6), (x, y + 3.6)], 0.6)
            gfx.line(s, GOLD_LIGHT, (x + 1.5, y + 0.8), (x + 3.9, y + 0.8), 0.6)
    elif name == "crown":
        pts = [(1, 9.6), (1, 3.4), (3.8, 6.0), (6, 2.0), (8.2, 6.0), (11, 3.4), (11, 9.6)]
        _outlined(s, GOLD, pts, 0.7)
        for x, col in ((3.4, LOSS), (6, GAIN), (8.6, BLUE)):
            gfx.circle(s, col, (x, 8.0), 0.8)
    elif name == "card":
        _orect(s, CREAM, (1.6, 1.0, 8.8, 10.0), 1.0)
        gfx.rect(s, GOLD, (3.0, 2.6, 6.0, 1.6), 0, 0.5)
        for y in (5.4, 7.0, 8.6):
            gfx.rect(s, SILVER, (3.0, y, 6.0, 0.8), 0, 0.3)
    elif name == "chart":
        gfx.lines(s, INK, False, [(1.2, 1.0), (1.2, 10.8), (11.2, 10.8)], 0.9)
        gfx.lines(s, GAIN, False, [(2.4, 9.0), (4.8, 6.4), (6.8, 7.6), (10.2, 3.0)], 1.2)
        _outlined(s, GAIN, [(10.8, 2.2), (10.8, 5.2), (8.4, 3.0)], 0.4)
    elif name == "speaker":
        _outlined(s, WHITE, [(1, 4.4), (3.8, 4.4), (6.6, 1.6), (6.6, 10.4), (3.8, 7.6), (1, 7.6)], 0.7)
        gfx.farc(s, INK, 6.6, 6, 5, 6, -0.9, 0.9, 0.9)
        gfx.farc(s, INK, 6.6, 6, 8.4, 9, -0.9, 0.9, 0.9)
    elif name == "note":
        gfx.fellipse(s, INK, 3.4, 9.6, 4.0, 3.0)
        gfx.fellipse(s, INK, 9.2, 8.6, 4.0, 3.0)
        gfx.line(s, INK, (5.2, 9.4), (5.2, 2.0), 1.0)
        gfx.line(s, INK, (11.0, 8.4), (11.0, 1.0), 1.0)
        gfx.polygon(s, INK, [(5.2, 2.0), (11.0, 1.0), (11.0, 2.6), (5.2, 3.6)])
    elif name == "die":
        from game import board            # the same 3D die as on the board
        board.draw_die(s, (6, 6.6), 3.6, board.die_angles(5, 0, 1))


def icon(name: str, scale: float = 1) -> pygame.Surface:
    """An icon `scale` times its normal size (12 x 12 layout units), drawn smooth (cached)."""
    key = (name, scale, gfx.S)
    surf = _icon_cache.get(key)
    if surf is not None:
        return surf

    def draw(s):
        old = gfx.S
        gfx.S = old * scale                # draw the 12 x 12 icon scaled up
        try:
            _draw_icon(s, name)
        finally:
            gfx.S = old
    surf = supersample((12 * scale, 12 * scale), draw, 2)
    _icon_cache[key] = surf
    return surf


def draw_icon(surface, name: str, center, scale: float = 1) -> pygame.Rect:
    return gfx.place(surface, icon(name, scale * 0.85), center, "center")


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
    key = (rgb(color), scale, gfx.S)
    surf = _pawn_cache.get(key)
    if surf is not None:
        return surf
    k = scale
    body, light, dark = rgb(color), shade(color, 1.45), shade(color, 0.62)

    def draw(s):
        ox, oy = 1, 1
        o = 0.8
        base = (ox + 5.5 * k, oy + 12.6 * k)
        torso = [(ox + 4.0 * k, oy + 6.0 * k), (ox + 7.0 * k, oy + 6.0 * k), (ox + 8.7 * k, oy + 12.2 * k),
                 (ox + 2.3 * k, oy + 12.2 * k)]
        head = (ox + 5.5 * k, oy + 3.0 * k)
        gfx.fellipse(s, INK, base[0], base[1], 10.6 * k + 2 * o, 3.6 * k + 2 * o)
        gfx.lines(s, INK, True, torso, 2 * o)
        gfx.polygon(s, INK, torso)
        gfx.circle(s, INK, head, 2.7 * k + o)
        gfx.fellipse(s, INK, ox + 5.5 * k, oy + 6.2 * k, 5.4 * k + 2 * o, 1.9 * k + 2 * o)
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
    surf = supersample((11 * k + 2, 15 * k + 2), draw)
    _pawn_cache[key] = surf
    return surf


def _pawn_shadow(sw: float, scale: float) -> pygame.Surface:
    key = ("shadow", round(sw * 2) / 2, scale, gfx.S)
    sh = _pawn_cache.get(key)
    if sh is None:
        sh = gfx.surface((sw + 2, 4 * scale))
        gfx.fellipse(sh, (20, 8, 24, 90), (sw + 2) / 2, 2 * scale, sw, 3 * scale)
        sh = _pawn_cache[key] = prep(sh)
    return sh


def pawn(surface, foot, color, scale: float = 1, lift: float = 0, squash: float = 1.0,
         shadow: bool = True) -> pygame.Rect:
    """A team pawn standing at `foot` (bottom centre); `lift` raises it in the air."""
    x, y = foot
    sprite = pawn_sprite(color, scale)
    if shadow:
        sw = max(4, (10 - min(6, lift / 4)) * scale)
        gfx.place(surface, _pawn_shadow(sw, scale), (x, y - 0.5 * scale), "center")
    if squash != 1.0:
        sprite = pygame.transform.smoothscale(sprite, (max(1, round(sprite.get_width() / squash)),
                                                       max(1, round(sprite.get_height() * squash))))
    rect = sprite.get_rect()
    rect.midbottom = (round(x * gfx.S), round((y - lift + 1) * gfx.S))
    surface.blit(sprite, rect)
    return gfx.L(rect)


def coin(surface, center, r: float, phase: float, metal: str = "gold") -> None:
    """A small coin spinning around its upright axis (phase in turns)."""
    cx, cy = center
    base, light, dark = METALS.get(metal, METALS["gold"])[:3]
    w = max(0.6, r * abs(math.cos(phase * 2 * math.pi)))
    gfx.fellipse(surface, INK, cx, cy, 2 * w + 1.2, 2 * r + 1.2)
    gfx.fellipse(surface, dark, cx + 0.4, cy, 2 * w, 2 * r)
    gfx.fellipse(surface, base, cx, cy, 2 * w - 0.6, 2 * r - 0.6)
    if w > 1.6:
        gfx.fellipse(surface, light, cx - w * 0.25, cy - r * 0.25, w * 0.8, r * 0.8)


METALS = {   # face, light, dark, rim
    "gold": ((0xF6, 0xB8, 0x3C), (0xFF, 0xEA, 0x9E), (0xB8, 0x6A, 0x1E), (0x7E, 0x44, 0x10)),
    "silver": ((0xC6, 0xCD, 0xD8), (0xF6, 0xF8, 0xFC), (0x84, 0x8E, 0x9E), (0x52, 0x5A, 0x68)),
    "copper": ((0xD2, 0x7C, 0x46), (0xF6, 0xB8, 0x8A), (0x8E, 0x44, 0x22), (0x5E, 0x28, 0x12)),
}


def medal_kind(delta: int) -> str:
    """Copper for +1, silver for +2, gold for +3 or more; an empty dark outline for a loss."""
    if delta >= 3:
        return "gold"
    if delta == 2:
        return "silver"
    if delta == 1:
        return "copper"
    return "empty" if delta < 0 else "none"


def medal_sprite(kind: str, r: float) -> pygame.Surface:
    """A big shiny 3D coin face (or an empty dark outline), drawn once and reused."""
    key = (kind, r, gfx.S)
    surf = _medal_cache.get(key)
    if surf is not None:
        return surf
    size = 2 * r + 16

    def draw(s):
        c = (size / 2, size / 2 - 3)
        if kind in ("empty", "none"):
            hole = (0x2A, 0x10, 0x1C) if kind == "empty" else (0x3A, 0x34, 0x40)
            ring = LOSS_DARK if kind == "empty" else GREY_DARK
            gfx.circle(s, (*hole, 200), c, r)
            for i in range(28):                       # a dashed outline: "a coin should be here"
                a0 = i * 2 * math.pi / 28
                gfx.farc(s, ring, c[0], c[1], 2 * r, 2 * r, a0, a0 + math.pi / 28 * 1.1, 2.4)
            gfx.circle(s, (*shade(hole, 1.15), 160), c, r * 0.7, 1.2)
            return
        face, light, dark, rim = METALS[kind]
        gfx.circle(s, INK, (c[0], c[1] + 6), r + 1.5)        # the coin's edge (it is thick)
        gfx.circle(s, rim, (c[0], c[1] + 6), r)
        for i in range(40):                                   # milled edge
            a = math.pi * i / 39
            x = c[0] + math.cos(a) * r * 0.98
            y = c[1] + 6 + math.sin(a) * r * 0.98
            gfx.line(s, dark, (x, y - 3.5), (x, y + 0.5), 0.8)
        gfx.circle(s, INK, c, r + 1.5)
        steps = 14                                            # face: light at the top left
        for i in range(steps):
            k = i / (steps - 1)
            rr = r * (1 - 0.55 * k)
            off = -r * 0.18 * k
            gfx.circle(s, mix(dark, light, 0.25 + 0.75 * k), (c[0] + off, c[1] + off), rr)
        gfx.circle(s, dark, c, r * 0.8, 1.6)                 # raised rim ring
        gfx.circle(s, light, (c[0] - 0.6, c[1] - 0.6), r * 0.8 - 1.6, 0.8)
        for i in range(24):                                   # beads around the rim
            a = i * 2 * math.pi / 24
            gfx.circle(s, light, (c[0] + math.cos(a) * r * 0.9, c[1] + math.sin(a) * r * 0.9), 1.1)
        pts = africa_points(c[0] + r * 0.02, c[1] + r * 0.05, r * 0.016)   # Africa stamped in the middle
        gfx.polygon(s, mix(face, dark, 0.35), pts)
    surf = supersample((size, size), draw)
    _medal_cache[key] = surf
    return surf


def medal(surface, center, r: float, kind: str, t: float, spin: float = 0.0) -> None:
    """Draw the coin; `spin` (0..1) turns it edge-on (for a flip-in)."""
    sprite = medal_sprite(kind, r)
    sx = abs(math.cos(spin * math.pi / 2)) if spin else 1.0
    bob = 1.6 * math.sin(t * 2.2)
    if sx < 0.999:
        sprite = pygame.transform.smoothscale(sprite, (max(1, round(sprite.get_width() * sx)), sprite.get_height()))
    gfx.place(surface, sprite, (center[0], center[1] + bob), "center")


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
    c = 1.7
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
            if kind == "coin" or kind in METALS:
                coin(surface, (x, y), size, age * 1.8 + seed, "gold" if kind == "coin" else kind)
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
    key = (name, float(height), gfx.S)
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
