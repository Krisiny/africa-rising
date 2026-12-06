"""Cartoon animals: the lion on the singleplayer "Your final
progress" screen and the hippo with headphones on the "SOUND ON!!!" screen.

The lion reacts to the GDP growth shown on screen while that number counts up:

* gains make its belly bigger; at the maximum it fills the whole screen
* it looks more and more surprised as it gets fatter
* above FLOAT_FROM % it floats like a balloon
* losses make it skinny and sad, and at SKELETON_AT % or lower only its
  skeleton is left

Everything is drawn with smooth simple shapes. The lion faces left, towards the bar.
"""

from __future__ import annotations

import math
import time

import pygame

from game import gfx, ui

FUR = (0xE8, 0xA8, 0x3E)
LIGHT = (0xF8, 0xDA, 0x98)       # belly and muzzle
MANE = (0xA8, 0x55, 0x1E)
MANE_DARK = (0x7A, 0x38, 0x14)
OUTLINE = ui.INK
BONE = (0xF4, 0xF0, 0xE4)
DARK = ui.INK
SHADOW = (0x2A, 0x10, 0x2C)

def _f(v):
    """Positions stay fractional here, so the drawing moves smoothly."""
    return v


FLOAT_FROM = 5                # % growth from which the lion floats like a balloon
SKELETON_AT = -5              # % growth at or below which only bones are left
BODY_RX, BODY_RY = 50, 33     # body size at 0 %
LEG = 30                      # leg length
HEAD_R = 23                   # head size at 0 %


# Drawing the lion takes about 150 smooth shapes, far too slow to repeat every
# frame in the browser. So each pose (the growth rounded to a small step) is
# drawn once, a few shapes per frame in the background, and kept as a picture.
# Every frame then only places that picture, its shadow and the balloon string.
BUILD_MS = 5                   # time per frame spent drawing poses that are not ready yet
BREATHS = (-2, -1, 0, 1, 2)    # breathing poses (0.6 % bigger or smaller per step), once it has stopped growing
_MAX_PIXELS = 12_000_000       # kept poses (about 50 MB); the oldest are dropped first

_poses: dict = {}              # key -> (picture, top-left in real pixels, pose)
_queue: list = []              # keys to draw next, in the order the count will need them
_building = None               # (key, generator) of the pose being drawn
_shown = None                  # the key last put on the screen
_scratch = None                # a screen-sized drawing sheet, shared by all builds


class _Pose:
    """Where everything goes for one (rounded) growth value."""

    def __init__(self, value: float, scale: float, breath: int, home):
        self.value, self.home = value, home
        self.bones = value <= SKELETON_AT
        self.gain = gain = min(1.0, value / scale) if value > 0 and scale > 0 else 0.0
        self.loss = loss = min(1.0, value / SKELETON_AT) if value < 0 else 0.0
        breathe = 1 + 0.006 * breath
        self.rx = BODY_RX * (1 + 3.6 * gain) * (1 - 0.30 * loss) * breathe
        self.ry = BODY_RY * (1 + 5.0 * gain) * (1 - 0.55 * loss) * breathe
        self.hr = HEAD_R * (1 + 0.8 * gain) * (1 - 0.15 * loss)
        gx, gy = home
        stand = (gx, gy - LEG - self.ry * 0.75)
        fly = (gx + (ui.W / 2 - gx) * gain, 157)
        self.floating = f = max(0.0, min(1.0, (value - FLOAT_FROM) / 2))
        self.cx = stand[0] + (fly[0] - stand[0]) * f
        self.cy = stand[1] + (fly[1] - stand[1]) * f
        self.hx = max(self.hr * 1.5, self.cx - self.rx * 0.78)    # the head always stays on the screen
        self.hy = max(self.hr * 1.5, self.cy - self.ry * 0.55)
        self.lw = 12 * (1 + 0.6 * gain) * (1 - 0.45 * loss)

    def bounds(self) -> pygame.FRect:
        """Everything that goes into the picture, in layout units."""
        gx, gy = self.home
        if self.bones:
            return pygame.FRect(gx - 75, gy - 115, 165, 128)
        cx, cy, rx, ry, hr = self.cx, self.cy, self.rx, self.ry, self.hr
        tail = 40 + rx * 0.15
        x0 = min(cx - rx, self.hx - hr * 1.6) - 4
        x1 = cx + rx * 0.92 + tail + 12
        y0 = min(cy - ry, self.hy - hr * 1.6, cy - ry * 0.15 - tail * 0.9 - 12) - 4
        y1 = cy + ry * 0.75 + LEG + self.lw + 6
        return pygame.FRect(x0, y0, x1 - x0, y1 - y0)


def _round_value(value: float, scale: float) -> float:
    """The growth rounded to the step the lion changes in."""
    if value <= SKELETON_AT:
        return float(SKELETON_AT)
    step = max(0.5, scale / 32) if value > 0 else 0.25
    return round(value / step) * step


def _key(value, scale, breath, home):
    v = _round_value(value, scale)
    return (v, 0 if v <= SKELETON_AT else breath, scale, tuple(home), gfx.S)


def prepare_lion(values, scale: float, home=(527, 312)) -> None:
    """Start drawing the poses for these values (in this order) in the background."""
    global _queue
    keys = []
    for v in values:
        k = _key(v, scale, 0, home)
        if k not in keys:
            keys.append(k)
    _queue = keys


def draw_lion(surface, value: float, scale: float, t: float, home=(527, 312), settled: bool = False) -> None:
    """Draw the lion for a shown GDP growth of `value` %.

    `scale` is the biggest possible growth (the lion then fills the screen),
    `t` is the time in seconds (for bobbing and breathing), `home` is where
    its feet stand at 0 %. `settled`: the value has stopped changing, so the
    lion breathes.
    """
    global _shown
    breath = 0
    if settled:                                        # up and down: -2 -1 0 1 2 1 0 -1
        cycle = BREATHS + BREATHS[-2:0:-1]
        breath = cycle[int(t * 3 / (2 * math.pi) * len(cycle)) % len(cycle)]
        for b in BREATHS:
            k = _key(value, scale, b, home)
            if k not in _poses and k not in _queue:
                _queue.append(k)
    want = _key(value, scale, breath, home)
    _work(want, time.perf_counter() + BUILD_MS / 1000, surface.get_size())
    key = want if want in _poses else _key(value, scale, 0, home)
    if key not in _poses:
        key = _shown
    if key not in _poses:
        return
    _shown = key
    picture, (x, y), pose = _poses[key]
    if pose.bones:
        surface.blit(picture, (x, y))
        _skeleton_hairs(surface, home, t)
        return
    bob = 6 * math.sin(t * 2.2) * pose.floating
    shadow_w = pose.rx * 1.7 * (1 - 0.7 * pose.floating)
    if shadow_w > 4:
        _ell(surface, SHADOW, _rect(home[0], home[1], shadow_w, 7))
    if pose.floating > 0:
        _balloon_string(surface, pose.cx, pose.cy + bob + pose.ry, t)
    surface.blit(picture, (x, y + round(bob * gfx.S)))


def _work(want, deadline: float, canvas) -> None:
    """Draw poses until the time is up: the one on screen first, then the queue."""
    global _building
    while True:
        if _building is None:
            if want not in _poses:
                key = want
            else:
                while _queue and _queue[0] in _poses:
                    _queue.pop(0)
                if not _queue:
                    return
                key = _queue.pop(0)
            _building = (key, _build(key, canvas))
        key, steps = _building
        try:
            next(steps)
        except StopIteration as done:
            _keep(key, done.value)
            _building = None
        if time.perf_counter() >= deadline:
            return


def _keep(key, entry) -> None:
    _poses[key] = entry
    total = sum(p.get_width() * p.get_height() for p, _, _ in _poses.values())
    for old in list(_poses):
        if total <= _MAX_PIXELS or old == key:
            break
        picture = _poses.pop(old)[0]
        total -= picture.get_width() * picture.get_height()


def _build(key, canvas):
    """A generator that draws one pose a few shapes at a time and returns
    (picture, top-left in real pixels, pose)."""
    global _scratch
    value, breath, scale, home, _s = key
    pose = _Pose(value, scale, breath, home)
    if _scratch is None or _scratch.get_size() != tuple(canvas):
        _scratch = pygame.Surface(canvas, pygame.SRCALPHA)
    s = _scratch
    box = gfx.R(pose.bounds()).clip(s.get_rect())
    s.fill((0, 0, 0, 0), box)
    if pose.bones:
        yield from _skeleton(s, home)
    else:
        yield from _lion_steps(s, pose)
    return s.subsurface(box).copy(), box.topleft, pose


def _lion_steps(surface, pose: _Pose):
    cx, cy, rx, ry = pose.cx, pose.cy, pose.rx, pose.ry
    gain, loss, floating = pose.gain, pose.loss, pose.floating
    _tail(surface, cx + rx * 0.92, cy - ry * 0.15, rx, loss)
    yield
    for dx in (0.45, 0.2, -0.25, -0.5):            # back legs first, then front legs
        _leg(surface, cx + rx * dx, cy + ry * 0.35, cy + ry * 0.75 + LEG, pose.lw)
        yield

    body = _rect(cx, cy, rx * 2, ry * 2)
    _ell(surface, OUTLINE, body.inflate(2, 2))
    _ell(surface, FUR, body)
    yield
    _ell(surface, ui.shade(FUR, 0.85), _rect(cx + rx * 0.1, cy + ry * 0.12, rx * 1.85, ry * 1.8))
    _ell(surface, FUR, _rect(cx - rx * 0.05, cy - ry * 0.05, rx * 1.8, ry * 1.75))
    yield
    _ell(surface, LIGHT, _rect(cx - rx * 0.08, cy + ry * 0.22, rx * 1.25, ry * 1.2))
    if gain > 0.15:
        gfx.circle(surface, OUTLINE, (_f(cx - rx * 0.05), _f(cy + ry * 0.45)), max(1, _f(ry * 0.03)))
    if floating > 0:                                  # balloon shine
        shine = _rect(cx - rx * 0.45, cy - ry * 0.55, rx * 0.5, ry * 0.3)
        _arc(surface, (255, 255, 255), shine, math.radians(100), math.radians(200), max(2, _f(rx * 0.04)))
    if loss > 0.3:                                    # ribs show when it gets thin
        for i in range(3):
            rib = _rect(cx + rx * 0.1, cy - ry * 0.35 + i * ry * 0.32, rx * 1.1, ry * 0.7)
            _arc(surface, OUTLINE, rib, math.radians(205), math.radians(335), 1)
    yield
    yield from _head(surface, pose.hx, pose.hy, pose.hr, gain, loss)


class _E:
    """An ellipse (centre and size in layout units, may be fractional)."""

    def __init__(self, cx, cy, w, h):
        self.cx, self.cy, self.w, self.h = cx, cy, max(0.5, w), max(0.5, h)

    def inflate(self, dw, dh):
        return _E(self.cx, self.cy, self.w + dw, self.h + dh)

    @property
    def rect(self):
        r = pygame.Rect(0, 0, max(1, int(self.w)), max(1, int(self.h)))
        r.center = (int(self.cx), int(self.cy))
        return r


def _rect(cx, cy, w, h) -> _E:
    return _E(cx, cy, w, h)


def _ell(surface, color, e: _E, width: float = 0) -> None:
    gfx.fellipse(surface, color, e.cx, e.cy, e.w, e.h, width)


def _arc(surface, color, e: _E, a0, a1, width) -> None:
    gfx.farc(surface, color, e.cx, e.cy, e.w, e.h, a0, a1, width)


def _box(surface, color, e: _E, radius: float = 0, width: float = 0) -> None:
    gfx.rect(surface, color, pygame.Rect(int(e.cx - e.w / 2), int(e.cy - e.h / 2), int(e.w), int(e.h)),
             width, radius)


def _thick_line(surface, points, width: int, color, outline=OUTLINE) -> None:
    gfx.lines(surface, outline, False, points, width + 2)
    gfx.lines(surface, color, False, points, width)
    for p in (points[0], points[-1]):
        gfx.circle(surface, color, (_f(p[0]), _f(p[1])), max(1, width // 2))


def _tail(surface, x, y, rx, loss) -> None:
    length = 40 + rx * 0.15
    points = [(x + length * s, y - length * 0.9 * s * s) for s in (i / 12 for i in range(13))]
    _thick_line(surface, points, max(2, _f(4 * (1 - 0.4 * loss))), FUR)
    tip = (_f(points[-1][0]), _f(points[-1][1]))
    gfx.circle(surface, OUTLINE, tip, 8)
    gfx.circle(surface, MANE, tip, 7)


def _leg(surface, x, top, bottom, width) -> None:
    w, h = max(3, width), max(3, bottom - top)
    _box(surface, OUTLINE, _E(x, top + h / 2, w + 2, h + 2), (w + 2) / 2)
    _box(surface, FUR, _E(x, top + h / 2, w, h), w / 2)
    paw = _rect(x - width * 0.15, bottom - 2, width * 1.5, width * 0.7)
    _ell(surface, OUTLINE, paw.inflate(2, 2))
    _ell(surface, LIGHT, paw)


def _balloon_string(surface, x, y, t) -> None:
    points = [(x + 5 * math.sin(i * 0.5 + t * 3), y + i * 5) for i in range(14)]
    gfx.lines(surface, OUTLINE, False, points, 1)
    knot = [(x - 4, y + 5), (x + 4, y + 5), (x, y - 1)]
    gfx.polygon(surface, FUR, knot)
    gfx.polygon(surface, OUTLINE, knot, 1)


def _head(surface, hx, hy, hr, gain, loss):
    """Drawn in a few steps (a generator)."""
    puffs = 14
    for ring, color in ((1.08, OUTLINE), (1.0, MANE_DARK), (0.95, MANE)):
        for i in range(puffs):
            a = 2 * math.pi * i / puffs
            p = (_f(hx + math.cos(a) * hr * 1.02), _f(hy + math.sin(a) * hr * 1.02))
            gfx.circle(surface, color, p, _f(hr * 0.45 * ring) + (1 if color == OUTLINE else 0))
        yield
    for side in (-1, 1):
        ear = (_f(hx + side * hr * 0.62), _f(hy - hr * 0.78))
        gfx.circle(surface, OUTLINE, ear, _f(hr * 0.26) + 1)
        gfx.circle(surface, FUR, ear, _f(hr * 0.26))
        gfx.circle(surface, LIGHT, ear, max(1, _f(hr * 0.13)))
    head = (_f(hx), _f(hy))
    gfx.circle(surface, OUTLINE, head, _f(hr) + 1)
    gfx.circle(surface, FUR, head, _f(hr))
    gfx.circle(surface, ui.shade(FUR, 1.15), (_f(hx - hr * 0.25), _f(hy - hr * 0.3)), _f(hr * 0.45))
    yield

    muzzle = _rect(hx - hr * 0.05, hy + hr * 0.38, hr * 0.95, hr * 0.6)
    _ell(surface, LIGHT, muzzle)
    nose = [(hx - hr * 0.2, hy + hr * 0.12), (hx + hr * 0.1, hy + hr * 0.12), (hx - hr * 0.05, hy + hr * 0.3)]
    gfx.polygon(surface, DARK, nose)
    for side in (-1, 1):
        for k in (-1, 1):
            start = (hx - hr * 0.05 + side * hr * 0.3, hy + hr * 0.38)
            end = (hx - hr * 0.05 + side * hr * 0.75, hy + hr * (0.32 + 0.1 * k))
            gfx.line(surface, OUTLINE, start, end, 1)

    surprise = min(1.0, gain * 4)
    for side in (-1, 1):
        _eye(surface, hx - hr * 0.08 + side * hr * 0.35, hy - hr * 0.18, hr, surprise, loss)
    _mouth(surface, hx - hr * 0.05, hy + hr * 0.6, hr, surprise, loss)


def _eye(surface, ex, ey, hr, surprise, loss) -> None:
    er = max(2, hr * (0.15 + 0.1 * surprise))
    eye = (_f(ex), _f(ey))
    gfx.circle(surface, DARK, eye, _f(er) + 1)
    gfx.circle(surface, (255, 255, 255), eye, _f(er))
    pupil = (_f(ex - er * 0.2), _f(ey + er * 0.15))
    gfx.circle(surface, DARK, pupil, max(1, _f(hr * 0.07 * (1 - 0.45 * surprise))))
    if loss > 0:                                      # sad: heavy eyelids
        lw, lh = er * 2.3 + 2, er * (0.4 + 0.8 * loss) + 1
        top = ey - er * 1.1 - 1
        gfx.frect(surface, FUR, ex - lw / 2, top, lw, lh)
        gfx.line(surface, DARK, (ex - lw / 2, top + lh), (ex + lw / 2, top + lh), 1)
    brow_y = ey - er - hr * (0.08 + 0.18 * surprise)
    tilt = hr * 0.12 * loss
    gfx.line(surface, DARK, (ex - er, brow_y - tilt * 0.3), (ex + er, brow_y + tilt), 2)


def _mouth(surface, mx, my, hr, surprise, loss) -> None:
    if surprise > 0.2:
        o = _rect(mx, my, max(2, hr * 0.22 * (0.6 + surprise)), max(3, hr * 0.3 * (0.6 + surprise)))
        _ell(surface, DARK, o)
    elif loss > 0.1:
        _arc(surface, DARK, _rect(mx, my + hr * 0.12, hr * 0.5, hr * 0.3),
                        math.radians(20), math.radians(160), 1)
    else:
        _arc(surface, DARK, _rect(mx, my - hr * 0.05, hr * 0.5, hr * 0.3),
                        math.radians(200), math.radians(340), 1)


def _bones_frame(home):
    gx, gy = home
    rx, ry = BODY_RX * 0.75, BODY_RY * 0.6
    cx, cy = gx, gy - LEG - ry * 1.3
    return rx, ry, cx, cy, (cx - rx * 1.05, cy - ry * 1.1, HEAD_R * 0.85)


def _skeleton(surface, home):
    """What is left at SKELETON_AT % or lower: just the bones (a generator;
    the three mane hairs that sway are drawn every frame by _skeleton_hairs)."""
    gx, gy = home
    rx, ry, cx, cy, (hx, hy, hr) = _bones_frame(home)
    _ell(surface, SHADOW, _rect(gx, gy, rx * 2, 7))
    for dx in (0.6, 0.35, -0.35, -0.6):
        top, bottom = (cx + rx * dx, cy + ry * 0.2), (cx + rx * dx - 3, gy - 3)
        _thick_line(surface, [top, ((top[0] + bottom[0]) / 2 + 3, (top[1] + bottom[1]) / 2), bottom], 3, BONE)
        for p in (top, bottom):
            gfx.circle(surface, OUTLINE, (_f(p[0]), _f(p[1])), 4)
            gfx.circle(surface, BONE, (_f(p[0]), _f(p[1])), 3)
    yield
    spine_y = cy - ry * 0.55
    for i in range(4):
        x = cx - rx * 0.42 + i * rx * 0.26
        rib = _rect(x, spine_y, rx * 0.5, ry * (2.3 - 0.25 * i))
        _arc(surface, OUTLINE, rib, math.radians(180), math.radians(360), 4)
        _arc(surface, BONE, rib.inflate(-2, -2), math.radians(183), math.radians(357), 2)
    pelvis = _rect(cx + rx * 0.62, cy - ry * 0.1, rx * 0.45, ry * 0.8)
    _ell(surface, OUTLINE, pelvis.inflate(2, 2))
    _ell(surface, BONE, pelvis)
    yield
    spine = [(cx + rx * (1.0 - 1.9 * s), cy - ry * 0.55 - 6 * math.sin(math.pi * s)) for s in (i / 11 for i in range(12))]
    tail = [(cx + rx * 1.0 + 5 * i, cy - ry * 0.55 - 3 * i * i / 4) for i in range(1, 8)]
    for p in tail + spine:
        gfx.circle(surface, OUTLINE, (_f(p[0]), _f(p[1])), 4)
        gfx.circle(surface, BONE, (_f(p[0]), _f(p[1])), 3)
    yield

    skull = (_f(hx), _f(hy))
    gfx.circle(surface, OUTLINE, skull, _f(hr) + 1)
    gfx.circle(surface, BONE, skull, _f(hr))
    jaw = _rect(hx, hy + hr * 0.75, hr * 1.1, hr * 0.55)
    _box(surface, OUTLINE, jaw.inflate(2, 2), 4)
    _box(surface, BONE, jaw, 3)
    for side in (-1, 1):
        _ell(surface, DARK, _rect(hx + side * hr * 0.38, hy - hr * 0.1, hr * 0.42, hr * 0.5))
    gfx.polygon(surface, DARK, [(hx - hr * 0.12, hy + hr * 0.38), (hx + hr * 0.12, hy + hr * 0.38), (hx, hy + hr * 0.2)])
    for i in range(5):
        tw, th = max(2, hr * 0.15), max(2, hr * 0.2)
        tx, ty = hx - hr * 0.4 + i * hr * 0.2, hy + hr * 0.62
        gfx.frect(surface, OUTLINE, tx - tw / 2 - 0.6, ty - 0.6, tw + 1.2, th + 1.2)
        gfx.frect(surface, (255, 255, 255), tx - tw / 2, ty, tw, th)


def _skeleton_hairs(surface, home, t) -> None:
    """Three mane hairs on the skull, swaying."""
    hx, hy, hr = _bones_frame(home)[4]
    for i, lean in enumerate((-0.5, 0.0, 0.5)):
        base = (hx + (i - 1) * hr * 0.3, hy - hr * 0.97)
        sway = math.sin(t * 2 + i)
        gfx.lines(surface, MANE, False, [base, (base[0] + lean * 7 + sway, base[1] - 10),
                                                 (base[0] + lean * 13 + 2 * sway, base[1] - 15)], 1)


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
    _ell(s, line, rect.inflate(2, 2))
    _ell(s, color, rect)


def draw_hippo(surface, t: float, feet=(537, 320)) -> None:
    """A hippo with headphones, nodding its head from side to side to the beat."""
    gx, gy = feet
    bounce = 3 * abs(math.sin(math.pi * t / BEAT))
    cx, cy = gx, gy - 47 - bounce

    _ell(surface, SHADOW, _rect(gx, gy, 100, 8))
    gfx.place(surface, _hippo_body(), (cx, cy), "center")
    tilt = 20 * math.sin(2 * math.pi * t / (2 * BEAT))
    gfx.place(surface, _hippo_head_turned(tilt), (cx, cy - 32), "center")
    _music_notes(surface, t, (cx + 50, cy - 87))


_hippo_parts: dict = {}


def _hippo_body() -> pygame.Surface:
    """Body and legs, drawn once (the whole thing bounces together)."""
    key = ("body", gfx.S)
    if key not in _hippo_parts:
        def draw(s):
            cx, cy = 60, 50
            for side in (-1, 1):
                _blob(s, HIPPO, _rect(cx + side * 27, cy + 32, 30, 37))
                for k in (-1, 0, 1):
                    _ell(s, HIPPO_LIGHT, _rect(cx + side * 27 + k * 7, cy + 44, 6, 4))
            _blob(s, HIPPO, _rect(cx, cy, 100, 83))
            _ell(s, HIPPO_DARK, _rect(cx + 8, cy + 8, 84, 66))
            _ell(s, HIPPO, _rect(cx - 2, cy - 3, 92, 72))
            _ell(s, HIPPO_LIGHT, _rect(cx, cy + 10, 63, 53))
        _hippo_parts[key] = ui.supersample((120, 100), draw)
    return _hippo_parts[key]


def _hippo_head_turned(tilt: float) -> pygame.Surface:
    """The head turned by `tilt` degrees (made in 2-degree steps and kept)."""
    step = round(tilt / 2) * 2
    key = ("head", step, gfx.S)
    if key not in _hippo_parts:
        _hippo_parts[key] = pygame.transform.rotozoom(_hippo_head_surface(), step, 1)
    return _hippo_parts[key]


def _hippo_head_surface() -> pygame.Surface:
    global _hippo_head
    if _hippo_head is not None:
        return _hippo_head
    def draw(s):
        cx, cy = 94, 94 - 40
        for side in (-1, 1):
            ear = _rect(cx + side * 28, cy - 32, 15, 20)
            _blob(s, HIPPO, ear)
            _ell(s, BLUSH, ear.inflate(-7, -8))
        _blob(s, HIPPO, _rect(cx, cy - 7, 77, 60))
        snout = _rect(cx, cy + 23, 93, 57)
        _blob(s, HIPPO_LIGHT, snout)
        for side in (-1, 1):
            _ell(s, HIPPO_LINE, _rect(cx + side * 17, cy + 12, 9, 6))
            _ell(s, BLUSH, _rect(cx + side * 35, cy + 28, 15, 9))
            _arc(s, DARK, _rect(cx + side * 17, cy - 15, 15, 11), math.radians(20), math.radians(160), 2)
        _arc(s, HIPPO_LINE, _rect(cx, cy + 25, 57, 30), math.radians(200), math.radians(340), 2)
        for side in (-1, 1):
            gfx.rect(s, HIPPO_LINE, (cx + side * 7 - 4, cy + 38, 8, 9), 0, 2)
            gfx.rect(s, (255, 255, 255), (cx + side * 7 - 3, cy + 39, 6, 7), 0, 1.5)
        _arc(s, PHONES_DARK, _rect(cx, cy - 3, 97, 90), math.radians(10), math.radians(170), 5)
        for side in (-1, 1):
            cup = _rect(cx + side * 47, cy - 2, 21, 37)
            _box(s, PHONES_DARK, cup.inflate(2, 2), 9)
            _box(s, PHONES, cup, 8)
            _box(s, PHONES_DARK, cup.inflate(-10, -17), 3)
            gfx.line(s, ui.shade(PHONES, 1.4), (cup.cx - cup.w / 2 + 3, cup.cy - cup.h / 2 + 5),
                     (cup.cx - cup.w / 2 + 3, cup.cy + cup.h / 2 - 7), 1)
    _hippo_head = ui.supersample((188, 188), draw)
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
