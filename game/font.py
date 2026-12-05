"""A hand-made pixel font, so every letter is sharp and pixelated.

Each glyph is drawn on a grid: capitals and digits are 7 rows tall, lowercase
letters use rows 2 to 6, and g, j, p, q, y hang 2 rows below the line.
The game draws everything on a small 640 x 360 canvas that is scaled up
without smoothing, so one font pixel becomes a big square on the screen.
"""

from __future__ import annotations

import pygame

ROWS = 9          # 7 rows above the line + 2 rows for descenders
LINE = 11         # distance between two lines (scale 1)
SPACE = 3         # width of a space

# "." = empty, "#" = ink. Rows are separated by "/". Glyphs with fewer than
# 9 rows are padded at the bottom.
_GLYPHS = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".###./#...#/#..../#..../#..../#...#/.###.",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".###./#...#/#..../#.###/#...#/#...#/.####",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": "###/.#./.#./.#./.#./.#./###",
    "J": "..###/...#./...#./...#./#..#./#..#./.##..",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#..../#..../#..../#..../#..../#..../#####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/#...#/##..#/#.#.#/#..##/#...#/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/#.#.#/.#.#.",
    "X": "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "a": "...../...../.###./....#/.####/#...#/.####",
    "b": "#..../#..../####./#...#/#...#/#...#/####.",
    "c": "...../...../.###./#..../#..../#..../.###.",
    "d": "....#/....#/.####/#...#/#...#/#...#/.####",
    "e": "...../...../.###./#...#/#####/#..../.###.",
    "f": "..##/.#../###./.#../.#../.#../.#..",
    "g": "...../...../.####/#...#/#...#/#...#/.####/....#/.###.",
    "h": "#..../#..../####./#...#/#...#/#...#/#...#",
    "i": "#/./#/#/#/#/#",
    "j": "..#/.../..#/..#/..#/..#/..#/#.#/.#.",
    "k": "#.../#.../#..#/#.#./##../#.#./#..#",
    "l": "#./#./#./#./#./#./.#",
    "m": "...../...../##.#./#.#.#/#.#.#/#.#.#/#.#.#",
    "n": "...../...../####./#...#/#...#/#...#/#...#",
    "o": "...../...../.###./#...#/#...#/#...#/.###.",
    "p": "...../...../####./#...#/#...#/#...#/####./#..../#....",
    "q": "...../...../.####/#...#/#...#/#...#/.####/....#/....#",
    "r": "..../..../#.##/##../#.../#.../#...",
    "s": "...../...../.####/#..../.###./....#/####.",
    "t": ".#../.#../####/.#../.#../.#../..##",
    "u": "...../...../#...#/#...#/#...#/#...#/.####",
    "v": "...../...../#...#/#...#/#...#/.#.#./..#..",
    "w": "...../...../#...#/#...#/#.#.#/#.#.#/.#.#.",
    "x": "...../...../#...#/.#.#./..#../.#.#./#...#",
    "y": "...../...../#...#/#...#/#...#/#...#/.####/....#/.###.",
    "z": "...../...../#####/...#./..#../.#.../#####",
    "0": ".###./#...#/#..##/#.#.#/##..#/#...#/.###.",
    "1": ".#./##./.#./.#./.#./.#./###",
    "2": ".###./#...#/....#/...#./..#../.#.../#####",
    "3": "####./....#/....#/.###./....#/....#/####.",
    "4": "...#./..##./.#.#./#..#./#####/...#./...#.",
    "5": "#####/#..../####./....#/....#/#...#/.###.",
    "6": ".###./#..../#..../####./#...#/#...#/.###.",
    "7": "#####/....#/...#./..#../.#.../.#.../.#...",
    "8": ".###./#...#/#...#/.###./#...#/#...#/.###.",
    "9": ".###./#...#/#...#/.####/....#/....#/.###.",
    ".": "./././././.#",
    ",": "../../../../../.#/#.",
    "'": "#/#",
    '"': "#.#/#.#",
    "!": "#/#/#/#/#/./#",
    "?": ".###./#...#/....#/...#./..#../...../..#..",
    ":": "./././#/././#",
    ";": "../../../.#/../.#/#.",
    "-": "..../..../..../####",
    "+": "...../..#../..#../#####/..#../..#..",
    "=": "...../...../####/..../####",
    "%": "##..#/##.#./...#./..#../.#.../.#.##/#..##",
    "&": ".##../#..#./#.#../.#.../#.#.#/#..#./.##.#",
    "$": "..#../.####/#.#../.###./..#.#/####./..#..",
    "(": "..#/.#./#../#../#../.#./..#",
    ")": "#../.#./..#/..#/..#/.#./#..",
    "[": "##/#./#./#./#./#./##",
    "]": "##/.#/.#/.#/.#/.#/##",
    "/": "....#/...#./...#./..#../.#.../.#.../#....",
    "_": "...../...../...../...../...../...../#####",
    "*": "...../#.#.#/.###./#####/.###./#.#.#",
    "#": ".#.#./#####/.#.#./.#.#./#####/.#.#.",
    "<": "...#/..#./.#../#.../.#../..#./...#",
    ">": "#.../.#../..#./...#/..#./.#../#...",
    "@": ".###./#...#/#.###/#.#.#/#.###/#..../.###.",
    "~": "...../...../.#.../#.#.#/...#.",
    "^": "..#../.#.#./#...#",
}
_GLYPHS["−"] = _GLYPHS["-"]      # true minus sign

_base: dict[tuple[str, bool], pygame.Surface] = {}

# Bold versions drawn by hand where simply thickening would fill the gaps.
_BOLD = {
    "m": "......./......./######./##.#.##/##.#.##/##.#.##/##.#.##",
    "w": "......./......./##...##/##...##/##.#.##/##.#.##/.##.##.",
    "M": "##...##/###.###/##.#.##/##.#.##/##...##/##...##/##...##",
    "W": "##...##/##...##/##...##/##.#.##/##.#.##/##.#.##/.##.##.",
}
_cache: dict[tuple, pygame.Surface] = {}
_CACHE_MAX = 900


def _glyph(ch: str, bold: bool) -> pygame.Surface:
    """White glyph on a transparent background, scale 1."""
    key = (ch, bold)
    surf = _base.get(key)
    if surf is not None:
        return surf
    if ch == " ":
        surf = pygame.Surface((SPACE + (1 if bold else 0), ROWS), pygame.SRCALPHA)
    else:
        hand_bold = bold and ch in _BOLD
        rows = (_BOLD[ch] if hand_bold else _GLYPHS.get(ch, _GLYPHS["?"])).split("/")
        width = max([x + 1 for r in rows for x, cell in enumerate(r) if cell == "#"] or [1])   # no empty right edge
        extra = 1 if bold and not hand_bold else 0
        surf = pygame.Surface((width + extra, ROWS), pygame.SRCALPHA)
        for y, row in enumerate(rows[:ROWS]):
            for x, cell in enumerate(row):
                if cell == "#":
                    surf.set_at((x, y), (255, 255, 255, 255))
                    if extra:
                        surf.set_at((x + 1, y), (255, 255, 255, 255))
    _base[key] = surf
    return surf


def width(s: str, scale: int = 1, bold: bool = False) -> int:
    """Width of one line of text in canvas pixels."""
    if not s:
        return 0
    return (sum(_glyph(ch, bold).get_width() + 1 for ch in str(s)) - 1) * scale


def mask(s: str, scale: int = 1, bold: bool = False) -> pygame.Surface:
    """White text on a transparent background, scaled up without smoothing (cached)."""
    key = ("mask", s, scale, bold)
    surf = _cache.get(key)
    if surf is not None:
        return surf
    s = str(s)
    w = max(1, width(s, 1, bold))
    surf = pygame.Surface((w, ROWS), pygame.SRCALPHA)
    x = 0
    for ch in s:
        g = _glyph(ch, bold)
        surf.blit(g, (x, 0))
        x += g.get_width() + 1
    if scale != 1:
        surf = pygame.transform.scale(surf, (w * scale, ROWS * scale))
    _remember(key, surf)
    return surf


def _remember(key, surf) -> None:
    if len(_cache) >= _CACHE_MAX:
        _cache.clear()
    _cache[key] = surf


def colored(s: str, scale: int, color, bold: bool = False) -> pygame.Surface:
    """Text in one color (cached)."""
    color = tuple(pygame.Color(color))
    key = ("color", s, scale, bold, color)
    surf = _cache.get(key)
    if surf is None:
        surf = mask(s, scale, bold).copy()
        surf.fill(color, special_flags=pygame.BLEND_RGBA_MULT)
        _remember(key, surf)
    return surf


def styled(s: str, scale: int, color, bold: bool = False, outline=None, shadow=None,
           depth: int = 0, depth_color=None, gradient=None) -> pygame.Surface:
    """Text with an optional 1-pixel outline, a drop shadow, a 3D extrusion
    (`depth` pixels down in `depth_color`) and a top-to-bottom `gradient`
    (a list of colors, one band each). Cached."""
    key = ("style", s, scale, bold, tuple(pygame.Color(color)),
           None if outline is None else tuple(pygame.Color(outline)),
           None if shadow is None else tuple(pygame.Color(shadow)),
           depth, None if depth_color is None else tuple(pygame.Color(depth_color)),
           None if not gradient else tuple(tuple(pygame.Color(c)) for c in gradient))
    surf = _cache.get(key)
    if surf is not None:
        return surf
    face = colored(s, scale, color, bold)
    if gradient:
        face = mask(s, scale, bold).copy()
        bands = pygame.Surface(face.get_size(), pygame.SRCALPHA)
        h = face.get_height()
        cap = 7 * scale                      # the bands follow the capital letters
        for i, c in enumerate(gradient):
            top = round(i * cap / len(gradient))
            bottom = h if i == len(gradient) - 1 else round((i + 1) * cap / len(gradient))
            bands.fill(pygame.Color(c), (0, top, face.get_width(), bottom - top))
        face.blit(bands, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pad = 1 if outline is not None else 0
    sh = (max(1, scale // 2) if shadow is not None else 0)
    w = face.get_width() + 2 * pad + sh
    h = face.get_height() + 2 * pad + depth + sh
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    if shadow is not None:
        shade = colored(s, scale, shadow, bold)
        for dy in range(depth + 1):
            for ox, oy in _around(pad):
                surf.blit(shade, (pad + ox + sh, pad + oy + sh + dy))
    if outline is not None:                  # one outline around the whole 3D letter
        line = colored(s, scale, outline, bold)
        for dy in range(depth + 1):
            for ox, oy in _around(1):
                surf.blit(line, (pad + ox, pad + oy + dy))
    if depth:
        side = colored(s, scale, depth_color or (0, 0, 0), bold)
        for dy in range(depth, 0, -1):
            surf.blit(side, (pad, pad + dy))
    surf.blit(face, (pad, pad))
    _remember(key, surf)
    return surf


def _around(pad: int) -> list[tuple[int, int]]:
    if not pad:
        return [(0, 0)]
    return [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)]


def wrap(s: str, scale: int, max_width: int, bold: bool = False) -> list[str]:
    """Greedy word wrap by pixel width. Newlines start a new line."""
    lines: list[str] = []
    for paragraph in str(s).split("\n"):
        current = ""
        for word in paragraph.split():
            candidate = f"{current} {word}" if current else word
            if width(candidate, scale, bold) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
            while width(current, scale, bold) > max_width and len(current) > 1:   # a very long word
                cut = len(current)
                while cut > 1 and width(current[:cut], scale, bold) > max_width:
                    cut -= 1
                lines.append(current[:cut])
                current = current[cut:]
        lines.append(current)
    return lines or [""]
