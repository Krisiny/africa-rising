"""Cartoon animals in pixel art: the lion on the singleplayer "Your final
progress" screen and the hippo with headphones on the "SOUND ON!!!" screen.

The lion reacts to the GDP growth shown on screen while that number counts up:

* gains make its belly bigger; at the maximum it fills the whole screen
* it looks more and more surprised as it gets fatter
* above FLOAT_FROM % it floats like a balloon
* losses make it skinny and sad, and at SKELETON_AT % or lower only its
  skeleton is left

Everything is drawn with simple shapes on the small pixel canvas, so the
outlines come out crisp and pixelated. The lion faces left, towards the bar.
"""

from __future__ import annotations

import math

import pygame

from game import ui

FUR = (0xE8, 0xA8, 0x3E)
LIGHT = (0xF8, 0xDA, 0x98)       # belly and muzzle
MANE = (0xA8, 0x55, 0x1E)
MANE_DARK = (0x7A, 0x38, 0x14)
OUTLINE = ui.INK
BONE = (0xF4, 0xF0, 0xE4)
DARK = ui.INK
SHADOW = (0x2A, 0x10, 0x2C)

FLOAT_FROM = 5                # % growth from which the lion floats like a balloon
SKELETON_AT = -5              # % growth at or below which only bones are left
BODY_RX, BODY_RY = 50, 33     # body size at 0 %
LEG = 30                      # leg length
HEAD_R = 23                   # head size at 0 %


def draw_lion(surface, value: float, scale: float, t: float, home=(527, 312)) -> None:
    """Draw the lion for a shown GDP growth of `value` %.

    `scale` is the biggest possible growth (the lion then fills the screen),
    `t` is the time in seconds (for bobbing and breathing), `home` is where
    its feet stand at 0 %.
    """
    gain = min(1.0, value / scale) if value > 0 and scale > 0 else 0.0
    loss = min(1.0, value / SKELETON_AT) if value < 0 else 0.0
    if value <= SKELETON_AT:
        _skeleton(surface, home, t)
        return

    breathe = 1 + 0.02 * math.sin(t * 3)
    rx = BODY_RX * (1 + 3.6 * gain) * (1 - 0.30 * loss) * breathe
    ry = BODY_RY * (1 + 5.0 * gain) * (1 - 0.55 * loss) * breathe
    hr = HEAD_R * (1 + 0.8 * gain) * (1 - 0.15 * loss)

    gx, gy = home
    stand = (gx, gy - LEG - ry * 0.75)
    fly = (gx + (ui.W / 2 - gx) * gain, 157 + 6 * math.sin(t * 2.2))
    floating = max(0.0, min(1.0, (value - FLOAT_FROM) / 2))
    cx = stand[0] + (fly[0] - stand[0]) * floating
    cy = stand[1] + (fly[1] - stand[1]) * floating

    shadow_w = rx * 1.7 * (1 - 0.7 * floating)
    if shadow_w > 4:
        pygame.draw.ellipse(surface, SHADOW, _rect(gx, gy, shadow_w, 7))
    if floating > 0:
        _balloon_string(surface, cx, cy + ry, t)
    _tail(surface, cx + rx * 0.92, cy - ry * 0.15, rx, loss)
    lw = 12 * (1 + 0.6 * gain) * (1 - 0.45 * loss)
    for dx in (0.45, 0.2, -0.25, -0.5):            # back legs first, then front legs
        _leg(surface, cx + rx * dx, cy + ry * 0.35, cy + ry * 0.75 + LEG, lw)

    body = _rect(cx, cy, rx * 2, ry * 2)
    pygame.draw.ellipse(surface, OUTLINE, body.inflate(2, 2))
    pygame.draw.ellipse(surface, FUR, body)
    pygame.draw.ellipse(surface, ui.shade(FUR, 0.85), _rect(cx + rx * 0.1, cy + ry * 0.12, rx * 1.85, ry * 1.8))
    pygame.draw.ellipse(surface, FUR, _rect(cx - rx * 0.05, cy - ry * 0.05, rx * 1.8, ry * 1.75))
    pygame.draw.ellipse(surface, LIGHT, _rect(cx - rx * 0.08, cy + ry * 0.22, rx * 1.25, ry * 1.2))
    if gain > 0.15:
        pygame.draw.circle(surface, OUTLINE, (round(cx - rx * 0.05), round(cy + ry * 0.45)), max(1, round(ry * 0.03)))
    if floating > 0:                                  # balloon shine
        shine = _rect(cx - rx * 0.45, cy - ry * 0.55, rx * 0.5, ry * 0.3)
        pygame.draw.arc(surface, (255, 255, 255), shine, math.radians(100), math.radians(200), max(2, round(rx * 0.04)))
    if loss > 0.3:                                    # ribs show when it gets thin
        for i in range(3):
            rib = _rect(cx + rx * 0.1, cy - ry * 0.35 + i * ry * 0.32, rx * 1.1, ry * 0.7)
            pygame.draw.arc(surface, OUTLINE, rib, math.radians(205), math.radians(335), 1)

    hx = max(hr * 1.5, cx - rx * 0.78)                # the head always stays on the screen
    hy = max(hr * 1.5, cy - ry * 0.55)
    _head(surface, hx, hy, hr, gain, loss)


def _rect(cx, cy, w, h) -> pygame.Rect:
    r = pygame.Rect(0, 0, max(1, round(w)), max(1, round(h)))
    r.center = (round(cx), round(cy))
    return r


def _thick_line(surface, points, width: int, color, outline=OUTLINE) -> None:
    pygame.draw.lines(surface, outline, False, points, width + 2)
    pygame.draw.lines(surface, color, False, points, width)
    for p in (points[0], points[-1]):
        pygame.draw.circle(surface, color, (round(p[0]), round(p[1])), max(1, width // 2))


def _tail(surface, x, y, rx, loss) -> None:
    length = 40 + rx * 0.15
    points = [(x + length * s, y - length * 0.9 * s * s) for s in (i / 12 for i in range(13))]
    _thick_line(surface, points, max(2, round(4 * (1 - 0.4 * loss))), FUR)
    tip = (round(points[-1][0]), round(points[-1][1]))
    pygame.draw.circle(surface, OUTLINE, tip, 8)
    pygame.draw.circle(surface, MANE, tip, 7)


def _leg(surface, x, top, bottom, width) -> None:
    leg = pygame.Rect(0, 0, max(3, round(width)), max(3, round(bottom - top)))
    leg.midtop = (round(x), round(top))
    pygame.draw.rect(surface, OUTLINE, leg.inflate(2, 2), border_radius=leg.w // 2)
    pygame.draw.rect(surface, FUR, leg, border_radius=leg.w // 2)
    paw = _rect(x - width * 0.15, bottom - 2, width * 1.5, width * 0.7)
    pygame.draw.ellipse(surface, OUTLINE, paw.inflate(2, 2))
    pygame.draw.ellipse(surface, LIGHT, paw)


def _balloon_string(surface, x, y, t) -> None:
    points = [(x + 5 * math.sin(i * 0.5 + t * 3), y + i * 5) for i in range(14)]
    pygame.draw.lines(surface, OUTLINE, False, points, 1)
    knot = [(x - 4, y + 5), (x + 4, y + 5), (x, y - 1)]
    pygame.draw.polygon(surface, FUR, knot)
    pygame.draw.polygon(surface, OUTLINE, knot, 1)


def _head(surface, hx, hy, hr, gain, loss) -> None:
    puffs = 14
    for ring, color in ((1.08, OUTLINE), (1.0, MANE_DARK), (0.95, MANE)):
        for i in range(puffs):
            a = 2 * math.pi * i / puffs
            p = (round(hx + math.cos(a) * hr * 1.02), round(hy + math.sin(a) * hr * 1.02))
            pygame.draw.circle(surface, color, p, round(hr * 0.45 * ring) + (1 if color == OUTLINE else 0))
    for side in (-1, 1):
        ear = (round(hx + side * hr * 0.62), round(hy - hr * 0.78))
        pygame.draw.circle(surface, OUTLINE, ear, round(hr * 0.26) + 1)
        pygame.draw.circle(surface, FUR, ear, round(hr * 0.26))
        pygame.draw.circle(surface, LIGHT, ear, max(1, round(hr * 0.13)))
    head = (round(hx), round(hy))
    pygame.draw.circle(surface, OUTLINE, head, round(hr) + 1)
    pygame.draw.circle(surface, FUR, head, round(hr))
    pygame.draw.circle(surface, ui.shade(FUR, 1.15), (round(hx - hr * 0.25), round(hy - hr * 0.3)), round(hr * 0.45))

    muzzle = _rect(hx - hr * 0.05, hy + hr * 0.38, hr * 0.95, hr * 0.6)
    pygame.draw.ellipse(surface, LIGHT, muzzle)
    nose = [(hx - hr * 0.2, hy + hr * 0.12), (hx + hr * 0.1, hy + hr * 0.12), (hx - hr * 0.05, hy + hr * 0.3)]
    pygame.draw.polygon(surface, DARK, nose)
    for side in (-1, 1):
        for k in (-1, 1):
            start = (hx - hr * 0.05 + side * hr * 0.3, hy + hr * 0.38)
            end = (hx - hr * 0.05 + side * hr * 0.75, hy + hr * (0.32 + 0.1 * k))
            pygame.draw.line(surface, OUTLINE, start, end, 1)

    surprise = min(1.0, gain * 4)
    for side in (-1, 1):
        _eye(surface, hx - hr * 0.08 + side * hr * 0.35, hy - hr * 0.18, hr, surprise, loss)
    _mouth(surface, hx - hr * 0.05, hy + hr * 0.6, hr, surprise, loss)


def _eye(surface, ex, ey, hr, surprise, loss) -> None:
    er = max(2, hr * (0.15 + 0.1 * surprise))
    eye = (round(ex), round(ey))
    pygame.draw.circle(surface, DARK, eye, round(er) + 1)
    pygame.draw.circle(surface, (255, 255, 255), eye, round(er))
    pupil = (round(ex - er * 0.2), round(ey + er * 0.15))
    pygame.draw.circle(surface, DARK, pupil, max(1, round(hr * 0.07 * (1 - 0.45 * surprise))))
    if loss > 0:                                      # sad: heavy eyelids
        lid = pygame.Rect(0, 0, round(er * 2.3) + 2, round(er * (0.4 + 0.8 * loss)) + 1)
        lid.midtop = (eye[0], round(ey - er * 1.1) - 1)
        pygame.draw.rect(surface, FUR, lid)
        pygame.draw.line(surface, DARK, (lid.left, lid.bottom), (lid.right, lid.bottom), 1)
    brow_y = ey - er - hr * (0.08 + 0.18 * surprise)
    tilt = hr * 0.12 * loss
    pygame.draw.line(surface, DARK, (ex - er, brow_y - tilt * 0.3), (ex + er, brow_y + tilt), 2)


def _mouth(surface, mx, my, hr, surprise, loss) -> None:
    if surprise > 0.2:
        o = _rect(mx, my, max(2, hr * 0.22 * (0.6 + surprise)), max(3, hr * 0.3 * (0.6 + surprise)))
        pygame.draw.ellipse(surface, DARK, o)
    elif loss > 0.1:
        pygame.draw.arc(surface, DARK, _rect(mx, my + hr * 0.12, hr * 0.5, hr * 0.3),
                        math.radians(20), math.radians(160), 1)
    else:
        pygame.draw.arc(surface, DARK, _rect(mx, my - hr * 0.05, hr * 0.5, hr * 0.3),
                        math.radians(200), math.radians(340), 1)


def _skeleton(surface, home, t) -> None:
    """What is left at SKELETON_AT % or lower: just the bones (and three mane hairs)."""
    gx, gy = home
    rx, ry = BODY_RX * 0.75, BODY_RY * 0.6
    cx, cy = gx, gy - LEG - ry * 1.3
    pygame.draw.ellipse(surface, SHADOW, _rect(gx, gy, rx * 2, 7))
    for dx in (0.6, 0.35, -0.35, -0.6):
        top, bottom = (cx + rx * dx, cy + ry * 0.2), (cx + rx * dx - 3, gy - 3)
        _thick_line(surface, [top, ((top[0] + bottom[0]) / 2 + 3, (top[1] + bottom[1]) / 2), bottom], 3, BONE)
        for p in (top, bottom):
            pygame.draw.circle(surface, OUTLINE, (round(p[0]), round(p[1])), 4)
            pygame.draw.circle(surface, BONE, (round(p[0]), round(p[1])), 3)
    spine_y = cy - ry * 0.55
    for i in range(4):
        x = cx - rx * 0.42 + i * rx * 0.26
        rib = _rect(x, spine_y, rx * 0.5, ry * (2.3 - 0.25 * i))
        pygame.draw.arc(surface, OUTLINE, rib, math.radians(180), math.radians(360), 4)
        pygame.draw.arc(surface, BONE, rib.inflate(-2, -2), math.radians(183), math.radians(357), 2)
    pelvis = _rect(cx + rx * 0.62, cy - ry * 0.1, rx * 0.45, ry * 0.8)
    pygame.draw.ellipse(surface, OUTLINE, pelvis.inflate(2, 2))
    pygame.draw.ellipse(surface, BONE, pelvis)
    spine = [(cx + rx * (1.0 - 1.9 * s), cy - ry * 0.55 - 6 * math.sin(math.pi * s)) for s in (i / 11 for i in range(12))]
    tail = [(cx + rx * 1.0 + 5 * i, cy - ry * 0.55 - 3 * i * i / 4) for i in range(1, 8)]
    for p in tail + spine:
        pygame.draw.circle(surface, OUTLINE, (round(p[0]), round(p[1])), 4)
        pygame.draw.circle(surface, BONE, (round(p[0]), round(p[1])), 3)

    hx, hy, hr = cx - rx * 1.05, cy - ry * 1.1, HEAD_R * 0.85
    for i, lean in enumerate((-0.5, 0.0, 0.5)):
        base = (hx + (i - 1) * hr * 0.3, hy - hr * 0.9)
        sway = math.sin(t * 2 + i)
        pygame.draw.lines(surface, MANE, False, [base, (base[0] + lean * 7 + sway, base[1] - 10),
                                                 (base[0] + lean * 13 + 2 * sway, base[1] - 15)], 1)
    skull = (round(hx), round(hy))
    pygame.draw.circle(surface, OUTLINE, skull, round(hr) + 1)
    pygame.draw.circle(surface, BONE, skull, round(hr))
    jaw = _rect(hx, hy + hr * 0.75, hr * 1.1, hr * 0.55)
    pygame.draw.rect(surface, OUTLINE, jaw.inflate(2, 2), border_radius=4)
    pygame.draw.rect(surface, BONE, jaw, border_radius=4)
    for side in (-1, 1):
        pygame.draw.ellipse(surface, DARK, _rect(hx + side * hr * 0.38, hy - hr * 0.1, hr * 0.42, hr * 0.5))
    pygame.draw.polygon(surface, DARK, [(hx - hr * 0.12, hy + hr * 0.38), (hx + hr * 0.12, hy + hr * 0.38), (hx, hy + hr * 0.2)])
    for i in range(5):
        tooth = pygame.Rect(0, 0, max(2, round(hr * 0.15)), max(2, round(hr * 0.2)))
        tooth.midtop = (round(hx - hr * 0.4 + i * hr * 0.2), round(hy + hr * 0.62))
        pygame.draw.rect(surface, (255, 255, 255), tooth)
        pygame.draw.rect(surface, OUTLINE, tooth, 1)


# ----- The hippo on the "SOUND ON!!!" screen -----------------------------------------------

HIPPO = (0x9B, 0x8D, 0xB5)
HIPPO_LIGHT = (0xC6, 0xBA, 0xD8)
HIPPO_DARK = (0x74, 0x64, 0x92)
HIPPO_LINE = ui.INK
BLUSH = (0xE8, 0x96, 0xAC)
PHONES = (0xD6, 0x45, 0x41)
PHONES_DARK = (0x28, 0x28, 0x30)
BEAT = 0.6                     # seconds per beat (100 beats per minute)

_hippo_head: pygame.Surface | None = None


def _blob(s, color, rect, line=HIPPO_LINE) -> None:
    pygame.draw.ellipse(s, line, rect.inflate(2, 2))
    pygame.draw.ellipse(s, color, rect)


def draw_hippo(surface, t: float, feet=(537, 320)) -> None:
    """A hippo with headphones, nodding its head from side to side to the beat."""
    gx, gy = feet
    bounce = round(3 * abs(math.sin(math.pi * t / BEAT)))
    cx, cy = gx, gy - 47 - bounce

    pygame.draw.ellipse(surface, SHADOW, _rect(gx, gy, 100, 8))
    for side in (-1, 1):
        _blob(surface, HIPPO, _rect(cx + side * 27, gy - 15, 30, 37))
        for k in (-1, 0, 1):
            pygame.draw.ellipse(surface, HIPPO_LIGHT, _rect(cx + side * 27 + k * 7, gy - 3, 6, 4))
    _blob(surface, HIPPO, _rect(cx, cy, 100, 83))
    pygame.draw.ellipse(surface, HIPPO_DARK, _rect(cx + 8, cy + 8, 84, 66))
    pygame.draw.ellipse(surface, HIPPO, _rect(cx - 2, cy - 3, 92, 72))
    pygame.draw.ellipse(surface, HIPPO_LIGHT, _rect(cx, cy + 10, 63, 53))

    head = _hippo_head_surface()
    tilt = 20 * math.sin(2 * math.pi * t / (2 * BEAT))
    turned = pygame.transform.rotate(head, tilt)
    surface.blit(turned, turned.get_rect(center=(cx, cy - 32)))
    _music_notes(surface, t, (cx + 50, cy - 87))


def _hippo_head_surface() -> pygame.Surface:
    global _hippo_head
    if _hippo_head is not None:
        return _hippo_head
    s = pygame.Surface((188, 188), pygame.SRCALPHA)
    cx, cy = 94, 94 - 40
    for side in (-1, 1):
        ear = _rect(cx + side * 28, cy - 32, 15, 20)
        _blob(s, HIPPO, ear)
        pygame.draw.ellipse(s, BLUSH, ear.inflate(-7, -8))
    _blob(s, HIPPO, _rect(cx, cy - 7, 77, 60))
    snout = _rect(cx, cy + 23, 93, 57)
    _blob(s, HIPPO_LIGHT, snout)
    for side in (-1, 1):
        pygame.draw.ellipse(s, HIPPO_LINE, _rect(cx + side * 17, cy + 12, 9, 6))
        pygame.draw.ellipse(s, BLUSH, _rect(cx + side * 35, cy + 28, 15, 9))
        pygame.draw.arc(s, DARK, _rect(cx + side * 17, cy - 15, 15, 11), math.radians(20), math.radians(160), 2)
    pygame.draw.arc(s, HIPPO_LINE, _rect(cx, cy + 25, 57, 30), math.radians(200), math.radians(340), 2)
    for side in (-1, 1):
        tooth = pygame.Rect(0, 0, 7, 8)
        tooth.midtop = (cx + side * 7, cy + 39)
        pygame.draw.rect(s, (255, 255, 255), tooth)
        pygame.draw.rect(s, HIPPO_LINE, tooth, 1)
    pygame.draw.arc(s, PHONES_DARK, _rect(cx, cy - 3, 97, 90), math.radians(10), math.radians(170), 5)
    for side in (-1, 1):
        cup = _rect(cx + side * 47, cy - 2, 21, 37)
        pygame.draw.rect(s, PHONES_DARK, cup.inflate(2, 2), border_radius=8)
        pygame.draw.rect(s, PHONES, cup, border_radius=8)
        pygame.draw.rect(s, PHONES_DARK, cup.inflate(-10, -17), border_radius=3)
        pygame.draw.line(s, ui.shade(PHONES, 1.4), (cup.x + 3, cup.y + 4), (cup.x + 3, cup.bottom - 6))
    _hippo_head = ui.prep(s)
    return _hippo_head


def _music_notes(surface, t: float, origin) -> None:
    """Three notes floating up from the headphones and fading away."""
    ox, oy = origin
    for k in range(3):
        phase = (t / (3 * BEAT) + k / 3) % 1.0
        x = ox + 17 * phase + 6 * math.sin(phase * 9 + k)
        y = oy - 77 * phase
        if phase > 0.85 and int(t * 20) % 2:          # blink out at the top (pixel style)
            continue
        ui.draw_icon(surface, "note", (x, y), 2)
