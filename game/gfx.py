"""Smooth drawing on a high-resolution canvas.

All game code places things in "layout units" on a 640 x 360 grid. The real
canvas is S times bigger (1280 x 720 in the browser, 1920 x 1080 on a
computer), and these helpers turn layout units into real pixels and draw with
smooth (anti-aliased) edges and round corners.
"""

from __future__ import annotations

import math
import sys

import pygame

W, H = 640, 360                                 # layout units
S = 3                                           # real pixels per layout unit (2 on phones, see app.py)


def p(v: float) -> int:
    return round(v * S)


def pt(xy) -> tuple[int, int]:
    return (round(xy[0] * S), round(xy[1] * S))


def R(rect) -> pygame.Rect:
    """Layout rect -> real-pixel rect."""
    r = pygame.Rect(rect)
    return pygame.Rect(r.x * S, r.y * S, r.w * S, r.h * S)


def L(rect: pygame.Rect) -> pygame.Rect:
    """Real-pixel rect -> layout rect (rounded outwards)."""
    x0, y0 = math.floor(rect.x / S), math.floor(rect.y / S)
    x1, y1 = math.ceil(rect.right / S), math.ceil(rect.bottom / S)
    return pygame.Rect(x0, y0, x1 - x0, y1 - y0)


def screen_rect() -> pygame.Rect:
    return pygame.Rect(0, 0, W, H)


def surface(size, alpha: bool = True) -> pygame.Surface:
    """A new surface of `size` layout units."""
    w, h = max(1, p(size[0])), max(1, p(size[1]))
    return pygame.Surface((w, h), pygame.SRCALPHA) if alpha else pygame.Surface((w, h))


# ----- Shapes -----------------------------------------------------------------------------

def fill(surf, color, rect=None, special_flags: int = 0) -> None:
    if rect is None:
        surf.fill(color, None, special_flags)
    else:
        r = pygame.Rect(rect)
        surf.fill(color, (round(r.x * S), round(r.y * S), round(r.w * S), round(r.h * S)), special_flags)


def frect(surf, color, x: float, y: float, w: float, h: float) -> None:
    """Fill a rect given in (possibly fractional) layout units."""
    surf.fill(color, (round(x * S), round(y * S), max(1, round(w * S)), max(1, round(h * S))))


def _rrect_px(surf, color, r: pygame.Rect, rad: int) -> None:
    """Filled rect with smooth round corners, in real pixels."""
    rad = max(0, min(rad, r.w // 2, r.h // 2))
    if rad < 2:
        surf.fill(color, r)
        return
    surf.fill(color, (r.x + rad, r.y, r.w - 2 * rad, r.h))
    surf.fill(color, (r.x, r.y + rad, r.w, r.h - 2 * rad))
    for cx, cy, flags in ((r.x + rad, r.y + rad, "draw_top_left"), (r.right - rad - 1, r.y + rad, "draw_top_right"),
                          (r.x + rad, r.bottom - rad - 1, "draw_bottom_left"),
                          (r.right - rad - 1, r.bottom - rad - 1, "draw_bottom_right")):
        try:
            pygame.draw.aacircle(surf, color, (cx, cy), rad, **{flags: True})
        except TypeError:
            pygame.draw.circle(surf, color, (cx, cy), rad)


def rect(surf, color, rect, width: float = 0, radius: float = 0) -> None:
    """A (round-cornered) rect. `width` > 0 draws only the outline."""
    r = R(rect)
    rad = p(radius)
    if width <= 0:
        _rrect_px(surf, color, r, rad)
        return
    wpx = max(1, p(width))
    if rad < 2:
        pygame.draw.rect(surf, color, r, wpx)
        return
    # outline: draw on a small layer, then cut the middle out
    layer = pygame.Surface(r.size, pygame.SRCALPHA)
    _rrect_px(layer, color, layer.get_rect(), rad)
    inner = layer.get_rect().inflate(-2 * wpx, -2 * wpx)
    if inner.w > 0 and inner.h > 0:
        _rrect_px(layer, (0, 0, 0, 0), inner, max(0, rad - wpx))
    surf.blit(layer, r)


def polygon(surf, color, points, width: float = 0) -> None:
    pts = [pt(q) for q in points]
    if len(pts) < 3:
        return
    if width <= 0:
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.aalines(surf, color, True, pts)
    else:
        _thick(surf, color, pts + [pts[0]], max(1, p(width)))


def circle(surf, color, center, radius: float, width: float = 0) -> None:
    c = pt(center)
    r = max(1, p(radius))
    try:
        pygame.draw.aacircle(surf, color, c, r, 0 if width <= 0 else max(1, p(width)))
    except TypeError:
        pygame.draw.circle(surf, color, c, r, 0 if width <= 0 else max(1, p(width)))


def ellipse(surf, color, rect, width: float = 0) -> None:
    r = pygame.Rect(rect)
    fellipse(surf, color, r.centerx, r.centery, r.w, r.h, width)


def _ellipse_points(cx, cy, rx, ry, a0=0.0, a1=2 * math.pi):
    """Points (real pixels) along an ellipse given in real pixels."""
    n = max(12, min(96, int((rx + ry) * abs(a1 - a0) / 5)))
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * rx, cy - math.sin(a0 + (a1 - a0) * i / n) * ry)
            for i in range(n + 1)]


def fellipse(surf, color, cx: float, cy: float, w: float, h: float, width: float = 0) -> None:
    """A smooth ellipse from a (fractional) centre and size in layout units."""
    rx, ry = w * S / 2, h * S / 2
    if rx < 0.5 or ry < 0.5:
        return
    if abs(rx - ry) < 0.01 and width <= 0:
        try:
            pygame.draw.aacircle(surf, color, (round(cx * S), round(cy * S)), max(1, round(rx)))
            return
        except TypeError:
            pass
    pts = _ellipse_points(cx * S, cy * S, rx, ry)[:-1]
    if width <= 0:
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.aalines(surf, color, True, pts)
    else:
        _thick(surf, color, pts + [pts[0]], max(1, p(width)))


def farc(surf, color, cx: float, cy: float, w: float, h: float, start: float, stop: float,
         width: float = 1) -> None:
    """A smooth arc of an ellipse (angles like pygame.draw.arc)."""
    if stop < start:
        stop += 2 * math.pi
    pts = _ellipse_points(cx * S, cy * S, w * S / 2, h * S / 2, start, stop)
    _thick(surf, color, pts, max(1, p(width)))


def _thick(surf, color, pts, wpx: int) -> None:
    if wpx <= 1:
        pygame.draw.aalines(surf, color, False, pts)
        return
    for a, b in zip(pts, pts[1:]):
        try:
            pygame.draw.aaline(surf, color, a, b, wpx)
        except TypeError:
            pygame.draw.line(surf, color, a, b, wpx)
    if wpx >= 3 and len(pts) <= 24:
        for q in pts:
            try:
                pygame.draw.aacircle(surf, color, q, wpx // 2)
            except TypeError:
                pygame.draw.circle(surf, color, q, wpx // 2)


def line(surf, color, a, b, width: float = 1) -> None:
    _thick(surf, color, [pt(a), pt(b)], max(1, p(width)))


def lines(surf, color, closed: bool, points, width: float = 1) -> None:
    pts = [pt(q) for q in points]
    if closed:
        pts.append(pts[0])
    _thick(surf, color, pts, max(1, p(width)))


def arc(surf, color, rect, start: float, stop: float, width: float = 1) -> None:
    r = pygame.Rect(rect)
    farc(surf, color, r.centerx, r.centery, r.w, r.h, start, stop, width)


# ----- Blitting and clipping ----------------------------------------------------------------

def blit(surf, src, pos, area=None, special_flags: int = 0) -> None:
    surf.blit(src, pt(pos), area, special_flags)


def place(surf, src, pos, anchor: str = "topleft", alpha: int = 255) -> pygame.Rect:
    """Blit `src` (real pixels) so its `anchor` point lands on `pos` (layout units).
    Returns the covered rect in layout units."""
    rect = src.get_rect()
    setattr(rect, anchor, pt(pos))
    if alpha < 255:
        if alpha <= 0:
            return L(rect)
        src = src.copy()
        src.set_alpha(int(alpha))
    surf.blit(src, rect)
    return L(rect)


def size_of(src) -> tuple[float, float]:
    """Size of a real-pixel surface in layout units."""
    return (src.get_width() / S, src.get_height() / S)


def set_clip(surf, rect=None) -> None:
    surf.set_clip(None if rect is None else R(rect))


def smooth(src: pygame.Surface, size) -> pygame.Surface:
    """Smoothly scale a surface to `size` real pixels."""
    if src.get_bitsize() not in (24, 32):
        rgba = pygame.Surface(src.get_size(), pygame.SRCALPHA)
        rgba.blit(src, (0, 0))
        src = rgba
    return pygame.transform.smoothscale(src, (max(1, int(size[0])), max(1, int(size[1]))))
