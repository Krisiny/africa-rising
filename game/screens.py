"""Drawing for every screen, in pixel art on the 640 x 360 canvas.

These functions only draw. What happens on a key press lives in app.py.
Each function gets the App, reads what it needs and draws on `surface`.
"""

from __future__ import annotations

import math
from types import GeneratorType

import pygame

import config
from config import TEXT
from game import board, gfx, scenery, ui
from game.mascot import draw_hippo, draw_lion, prepare_lion
from game.webstore import WEB

W, H = ui.W, ui.H
CARD = pygame.Rect(36, 18, 568, 324)          # the question card
REVEAL = pygame.Rect(20, 34, 600, 298)        # the answer screen


def _say(app, key: str) -> str:
    """TEXT[key], or its "Tap ..." version when the game is being played by touch."""
    if app.touch and f"{key}_touch" in TEXT:
        return TEXT[f"{key}_touch"]
    return TEXT[key]


def _hover(app):
    """Mouse position for hover effects (not on touch screens)."""
    if app.touch or app.headless:
        return None
    try:
        x, y = pygame.mouse.get_pos()
        return (x / gfx.S, y / gfx.S)
    except pygame.error:
        return None


# ----- Where things can be tapped (also used for drawing) ---------------------------------

MENU_BUTTON = ((622, 18), 13)                  # centre and radius of the menu button


def menu_button_hit(pos) -> bool:
    (x, y), r = MENU_BUTTON
    return (pos[0] - x) ** 2 + (pos[1] - y) ** 2 <= (r + 6) ** 2


def mode_panels() -> list[pygame.Rect]:
    panels = []
    for i in range(2):
        panel = pygame.Rect(0, 0, 230, 160)
        panel.center = (W // 2 + (130 if i else -130), 168)
        panels.append(panel)
    return panels


def country_cards(count: int) -> list[pygame.Rect]:
    gap = 10
    width = min(110, (612 - gap * (count - 1)) // count)
    x = (W - width * count - gap * (count - 1)) // 2
    return [pygame.Rect(x + i * (width + gap), 92, width, 186) for i in range(count)]


def resume_buttons() -> list[pygame.Rect]:
    buttons = []
    for i in range(2):
        button = pygame.Rect(0, 0, 150, 34)
        button.center = (W // 2 + (90 if i else -90), 232)
        buttons.append(button)
    return buttons


def menu_items(app) -> list[tuple[str, str, bool, pygame.Rect]]:
    """The touch menu: (action, label, can be used now, where it is)."""
    items = [
        ("undo", TEXT["menu_undo"], app.can_undo_now()),
        ("sound", TEXT["menu_sound_on"] if app.audio.muted else TEXT["menu_sound_off"], True),
        ("fullscreen", TEXT["menu_fullscreen"], True),
        ("end", TEXT["menu_end_confirm"] if app.end_armed > 0 else TEXT["menu_end"], app.in_game()),
        ("close", TEXT["menu_close"], True),
    ]
    top = 92
    result = []
    for i, (action, label, usable) in enumerate(items):
        rect = pygame.Rect(0, 0, 250, 32)
        rect.center = (W // 2, top + i * 42)
        result.append((action, label, usable, rect))
    return result


# ----- Shared pieces ---------------------------------------------------------------------

def _title_text(surface, s: str, center, size: int, t: float = 0.0, wave: float = 0.0,
                colors=None, depth: int = 4, drop: float = 1.0) -> pygame.Rect:
    """Big 3D gold letters; `wave` makes them bob one after another, `drop` (0..1)
    lets them fall in with a bounce."""
    colors = colors or [ui.GOLD_LIGHT, ui.GOLD, ui.ORANGE]
    total = ui.width(s, size, True)
    x = round(center[0] - total / 2)
    rect = None
    for i, ch in enumerate(s):
        w = ui.width(ch, size, True) + size
        if ch != " ":
            k = ui.bounce(min(1.0, max(0.0, (drop * 1.6 - i * 0.05))))
            dy = -140 * (1 - k) + wave * math.sin(t * 3 + i * 0.55)
            r = ui.text(surface, ch, (x, center[1] + dy), size, colors[0], "midleft", True,
                        outline=ui.INK, depth=depth, depth_color=ui.GOLD_DARK if colors[0] == ui.GOLD_LIGHT
                        else ui.shade(colors[-1], 0.55), gradient=colors)
            rect = r if rect is None else rect.union(r)
        x += w
    return rect or pygame.Rect(center, (0, 0))


def _country_line(surface, app, code: str, pos, size: int = 2, label: str | None = None, color=ui.INK) -> pygame.Rect:
    """Pawn plus country name (or `label`) in one line; pos is the left middle."""
    country = app.content.country(code)
    x, cy = pos
    ui.pawn(surface, (x + 6, cy + 8), country.color, 1, shadow=False)
    return ui.text(surface, label or country.name, (x + 16, cy), size, color, "midleft", True)


def _cached(surface, app, draw_static) -> None:
    """Draw the parts of a screen that don't move only once, then reuse them."""
    if app.backdrop is None:
        app.backdrop = gfx.surface((W, H), alpha=False)
        draw_static(app.backdrop, app)
    surface.blit(app.backdrop, (0, 0))


# ----- Simple screens ---------------------------------------------------------------

def draw_resume(surface, app) -> None:
    scenery.draw(surface, "sunset", app.scene_time)
    box = pygame.Rect(0, 0, 420, 150)
    box.center = (W // 2, 190)
    ui.panel(surface, box, ui.CREAM, depth=4)
    ui.kente(surface, (box.x + 1, box.y + 1, box.w - 2, 7), app.scene_time * 10)
    ui.text(surface, TEXT["resume_found"], (W // 2, box.y + 30), 3, ui.INK, "center", True)
    ui.text(surface, _say(app, "resume_prompt"), (W // 2, box.y + 60), 2, ui.INK, "center")
    hover = _hover(app)
    for rect, label, main in zip(resume_buttons(), (TEXT["resume_button"], TEXT["new_game_button"]), (True, False)):
        sink = 2 if hover and rect.collidepoint(hover) else 0
        face = rect.move(0, sink)
        ui.panel(surface, face, ui.GAIN if main else ui.CREAM, depth=4 - sink,
                 side=ui.GAIN_DARK if main else ui.CREAM_DARK)
        ui.text(surface, label, face.center, 2, ui.WHITE if main else ui.INK, "center", True,
                shadow=ui.GAIN_DARK if main else None)
    _logo_small(surface, (W // 2, 50), app.scene_time)


def _logo_small(surface, center, t) -> None:
    _title_text(surface, config.GAME_TITLE, center, 4, t, wave=1.5, depth=3)


def draw_title(surface, app) -> None:
    t = app.scene_time
    scenery.draw(surface, "sunset", t)
    _title_text(surface, "AFRICA", (190, 92), 8, t, wave=3, depth=6, drop=t)
    _title_text(surface, "RISING", (190, 168), 8, t, wave=3, depth=6, drop=max(0.0, t - 0.25))
    if t > 0.9:
        k = ui.ease_back(min(1.0, (t - 0.9) / 0.4))
        half = (ui.width(TEXT["subtitle"], 2, True) + 28) // 2 + 14
        ui.ribbon(surface, (max(190, half), 228 + 30 * (1 - k)), TEXT["subtitle"], ui.LOSS)
    if t > 1.1 and TEXT.get("created_by"):
        ui.text(surface, TEXT["created_by"], (max(190, half), 266), 1.5, ui.WHITE, "center", True,
                outline=ui.INK, alpha=round(255 * min(1.0, (t - 1.1) / 0.5)))
    if t > 1.3:
        ui.prompt(surface, _say(app, "press_start"), (W // 2, 326), t)


def draw_howto(surface, app) -> None:
    _cached(surface, app, _howto_static)
    t = app.scene_time
    for i, code in enumerate(app.content.codes):           # the team pawns bounce
        x, y = _team_spot(i)
        ui.pawn(surface, (x, y), app.content.country(code).color, 1,
                lift=3 * abs(math.sin(t * 4 + i * 0.8)))
    ui.prompt(surface, _say(app, "how_continue"), (W // 2, 334), t)


def _team_spot(i: int) -> tuple[int, int]:
    col, row = i % 3, i // 3
    return (78 + col * 180, 266 + row * 24)


def _howto_static(surface, app) -> None:
    scenery.draw(surface, "sunset", 0.0)
    box = pygame.Rect(40, 18, 560, 290)
    ui.panel(surface, box, ui.CREAM, depth=4)
    ui.kente(surface, (box.x + 1, box.y + 1, box.w - 2, 8))
    ui.text(surface, TEXT["how_title"], (box.centerx, box.y + 32), 4, ui.GOLD, "center", True,
            outline=ui.INK, depth=3, depth_color=ui.GOLD_DARK)
    steps = [TEXT["how_step_1"],
             TEXT["how_step_2"].format(seconds=config.TIMER_SECONDS) if config.TIMER_SECONDS > 0
             else TEXT["how_step_2_no_timer"],
             TEXT["how_step_3"].format(rounds=config.ROUNDS)]
    y = box.y + 66
    for number, (step, icon) in enumerate(zip(steps, ("die", "card", "chart")), start=1):
        badge = pygame.Rect(box.x + 18, y, 22, 22)
        ui.panel(surface, badge, ui.INK, None, chamfer=2, shadow=False, light=ui.GREY_DARK, dark=ui.INK)
        ui.text(surface, str(number), badge.center, 2, ui.GOLD_LIGHT, "center", True)
        ui.draw_icon(surface, icon, (box.x + 58, y + 11), 2)
        r = ui.paragraph(surface, step, (box.x + 80, y + 3), 2, ui.INK, box.w - 100)
        y = max(r.bottom, badge.bottom) + 12
    ui.text(surface, TEXT["how_teams"], (box.x + 18, 222), 2, ui.GOLD_DARK, bold=True)
    for i, code in enumerate(app.content.codes):
        x, y = _team_spot(i)
        ui.text(surface, app.content.country(code).name, (x + 10, y - 8), 2, ui.INK, "midleft", True)


def draw_error(surface, app) -> None:
    surface.fill(ui.CREAM)
    ui.kente(surface, (0, 0, W, 8))
    x, width = 16, W - 32
    ui.text(surface, TEXT["error_title"], (x, 16), 2, ui.LOSS, bold=True)
    y = 40
    shown = 0
    for number, problem in enumerate(app.problems, start=1):
        where = problem.where() or "content.xlsx"
        body = f"{problem.message} Fix: {problem.fix}"
        lines = ui.wrap(body, 1, width - 20)
        needed = 12 + len(lines) * 11 + 4
        if y + needed > 318:
            break
        ui.text(surface, f"{number}. {where}", (x, y), 1, ui.INK, bold=True)
        for i, line in enumerate(lines):
            ui.text(surface, line, (x + 14, y + 12 + i * 11), 1, ui.INK)
        y += needed
        shown += 1
    if shown < len(app.problems):
        ui.text(surface, TEXT["error_more"].format(count=len(app.problems) - shown), (x, y), 1, ui.LOSS, bold=True)
    ui.text(surface, TEXT["error_fix_hint"], (x, 326), 1, ui.INK)
    ui.text(surface, TEXT["error_quit"], (x, 340), 1, ui.INK, bold=True)


def draw_closed(surface, app) -> None:
    """Web version only: shown after Esc twice, because a web page can't close its tab."""
    scenery.draw(surface, "sunset", app.scene_time)
    box = pygame.Rect(0, 0, 440, 120)
    box.center = (W // 2, 170)
    ui.panel(surface, box, ui.CREAM, depth=4)
    ui.text(surface, TEXT["closed_title"], (W // 2, box.y + 36), 4, ui.INK, "center", True)
    ui.text(surface, TEXT["closed_body"], (W // 2, box.y + 84), 2, ui.INK, "center")
    ui.prompt(surface, _say(app, "closed_resume"), (W // 2, 320), app.scene_time)


def draw_crash(surface, app) -> None:
    surface.fill(ui.CREAM)
    ui.text(surface, TEXT["crash_title"], (W // 2, 150), 4, ui.INK, "center", True)
    ui.text(surface, TEXT["crash_body"], (W // 2, 190), 2, ui.INK, "center")
    ui.text(surface, TEXT["error_quit"], (W // 2, 300), 2, ui.INK, "center", True)


# ----- Board ---------------------------------------------------------------------

def draw_board_scene(surface, app, still: bool = False) -> None:
    """The savanna, the 3D board with pawns and die, the scoreboard and the turn banner.

    Everything that stands still is combined into one picture (rebuilt only when
    something on it changes), so each frame is one fast copy plus the moving parts."""
    state = app.state
    t = 0.0 if still else app.scene_time
    clock = 0.0 if still else app.clock
    layout = app.layout
    mover = app.mover if app.scene in ("rolling", "moving") else None
    current = app.turn_team()
    positions = dict(state.positions)
    if app.scene == "rolling":
        positions[mover["code"]] = mover["start"]
    highlight = None if app.scene in ("rolling", "moving", "landed") else (state.positions.get(current) or None)
    landed = state.tile if app.scene == "landed" else None
    press = {}
    if app.scene == "moving" and mover:
        press = board.landing_press(layout, mover, app.scene_time, ui.secs(app.HOP))
    events = [state.event_at(i) for i in range(1, state.n_tiles + 1)]
    leaders = [s.code for s in state.ranking() if s.place == 1] if state.history else []
    flash = app.record.code if app.scene == "score" and app.record else None
    flipping = (not still and app.flip is not None and app.clock < app.flip[1] + 1.4)

    def background(surf):
        scenery.draw(surf, "day", 0.0, parallax=False)
        ui.text(surf, config.GAME_TITLE, (8, 6), 2, ui.GOLD, bold=True, outline=ui.INK, depth=2,
                depth_color=ui.GOLD_DARK)
        ui.ribbon(surf, (300, 18), TEXT["round"].format(round=state.display_round, rounds=state.rounds),
                  ui.PLUM, 2, ui.GOLD_LIGHT)
        board.draw_scoreboard(surf, app.content, app.shown_scores, leaders, current)
        country = app.content.country(current)
        ui.ribbon(surf, (board.BOARD_CENTER[0], 306), TEXT["turn"].format(name=country.name), country.color,
                  2, ui.WHITE, min_w=160)

    def tiles(surf, live: bool):
        board.draw_platform(surf, layout)
        _draw_tray(surf, layout)
        board.draw_tiles(surf, layout, app.content, highlight, landed if live else None, clock,
                         press if live else None, t, events, app.flip if (live and flipping) else None, app.clock)

    scores = tuple(round(app.shown_scores[c]) for c in state.codes)
    bg_key = (state.display_round, current, scores, tuple(leaders))
    if still:
        background(surface)
        tiles(surface, True)
    elif flipping or press or landed:
        surface.blit(_comp(app, "board_bg", bg_key, background), (0, 0))
        tiles(surface, True)
    else:
        def full(surf):
            surf.blit(_comp(app, "board_bg", bg_key, background), (0, 0))
            tiles(surf, False)
        surface.blit(_comp(app, "board_full", (bg_key, tuple(state.board), highlight), full), (0, 0))

    hidden = mover["code"] if mover and app.scene == "moving" else None
    board.draw_tokens(surface, layout, app.content, positions, hidden,
                      current if app.scene in ("turn", "score") else None, clock)
    if mover and app.scene == "moving":
        board.draw_hopper(surface, layout, mover, app.content.country(mover["code"]).color,
                          app.scene_time, ui.secs(app.HOP))
    _draw_die(surface, app, t)
    if landed:
        board.draw_label(surface, layout, landed, state.event_at(landed), t)
    if not still:
        app.fx.draw(surface)
    if flash:
        board.draw_scoreboard(surface, app.content, app.shown_scores, leaders, current, clock, flash, t)
        _score_popup(surface, app, t)
    if app.scene == "turn" and not still:
        ui.prompt(surface, _say(app, "space_to_roll"), (board.BOARD_CENTER[0], 338), t)


def _comp(app, name: str, key, draw):
    """An opaque full-screen picture, redrawn only when `key` changes."""
    comps = app.__dict__.setdefault("comps", {})
    held = comps.get(name)
    if held is None or held[0] != (key, gfx.S):
        surf = held[1] if held is not None and held[1].get_size() == (gfx.p(W), gfx.p(H)) else \
            gfx.surface((W, H), alpha=False)
        draw(surf)
        comps[name] = held = ((key, gfx.S), surf)
    return held[1]


def _board_area(layout) -> pygame.Rect:
    pts = layout.outline()
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return pygame.Rect(int(min(xs)) - 10, int(min(ys)) - 12, int(max(xs) - min(xs)) + 30,
                       int(max(ys) - min(ys)) + board.PLATFORM_DEPTH + 30)


def _layer(surface, app, name: str, key, area: pygame.Rect, draw) -> None:
    """Keep a drawn layer (only redrawn when `key` changes) and copy its `area` onto the screen."""
    layers = app.__dict__.setdefault("layers", {})
    held = layers.get(name)
    if held is None or held[0] != (key, gfx.S):
        surf = held[1] if held is not None else gfx.surface((W, H))
        surf.fill((0, 0, 0, 0))
        draw(surf)
        surf = ui.prep(surf)
        layers[name] = held = ((key, gfx.S), surf)
    r = gfx.R(area)
    surface.blit(held[1], r.topleft, r)


def _draw_tray(surface, layout) -> None:
    """A green felt tray in the middle of the board, where the die rolls."""
    x, y = layout.middle
    board._block(surface, x, y, (0x3E, 0x7A, 0x44), (0x2A, 0x58, 0x30), (0x1E, 0x44, 0x26),
                 a=board.A - 8, b=board.B - 4, d=4)


def _draw_die(surface, app, t: float) -> None:
    """The die rolls in across the felt, bounces, tumbles and settles with the
    number on top."""
    x, y = app.layout.middle
    state = app.state
    value = state.last_roll or 1
    seed = len(state.history)
    size = 12
    height, dx, dy = 0.0, 0.0, 0.0
    if app.scene == "rolling":
        k = min(1.0, t / ui.secs(app.TUMBLE))
        e = ui.ease_out(k)
        angles = board.die_angles(value, 1 - e, seed)
        height = 34 * abs(math.cos(math.pi * 2.5 * k)) * (1 - k) ** 1.4
        dx, dy = -34 * (1 - e), -12 * (1 - e)
    else:
        angles = board.die_angles(value, 0, seed)
        if app.scene == "moving" and t < 0.25:            # a tiny wobble as it settles
            angles = (angles[0] + 0.06 * math.sin(t * 40) * (1 - t / 0.25), angles[1], angles[2])
        else:                                             # resting: a ready-made picture (fast)
            gfx.fellipse(surface, (0x24, 0x48, 0x2A), x + 2, y + 3, 30, 12.6)
            gfx.place(surface, _die_sprite(value, seed, size), (x, y - 0.87 * size - 3), "center")
            return
    shadow_w = max(10, 30 - height / 2)
    gfx.fellipse(surface, (0x24, 0x48, 0x2A), x + dx + 2, y + dy + 3, shadow_w, shadow_w * 0.42)
    board.draw_die(surface, (x + dx, y + dy - 0.87 * size - 3 - height), size, angles)


_die_cache: dict = {}


def _die_sprite(value: int, seed: int, size: float):
    key = (value, seed % 4, size, gfx.S)
    if key not in _die_cache:
        box = size * 3.2
        _die_cache[key] = ui.supersample((box, box), lambda s: board.draw_die(
            s, (box / 2, box / 2), size, board.die_angles(value, 0, seed)))
    return _die_cache[key]


def _score_popup(surface, app, t: float) -> None:
    """The points rise out of the scoreboard row."""
    record = app.record
    codes = [c.code for c in app.content.countries]
    i = codes.index(record.code)
    n = len(codes)
    row_h = min(46, (board.SCOREBOARD.h - 34) // max(1, n))
    y = board.SCOREBOARD.y + 32 + i * row_h + 10 - 26 * ui.ease_out(t / 0.9)
    ui.text(surface, ui.signed_pct(record.delta), (board.SCOREBOARD.x - 10, y), 3,
            ui.value_color(record.delta), "midright", True, outline=ui.INK,
            alpha=255 if t < 0.6 else max(0, 255 - int((t - 0.6) * 900)))


# ----- Event card ------------------------------------------------------------------

def _board_backdrop(surface, app) -> None:
    """The board, frozen and darkened, behind the question (and later the answer)."""
    if app.backdrop is None:
        app.backdrop = gfx.surface((W, H), alpha=False)
        draw_board_scene(app.backdrop, app, still=True)
        ui.darken(app.backdrop, gfx.screen_rect(), 120)
        app.board_still = app.backdrop
    surface.blit(app.backdrop, (0, 0))


def draw_event(surface, app) -> None:
    t = app.scene_time
    if t > 1.0:                                  # everything has arrived: one picture + the moving bits
        key = (id(app.backdrop), app.state.current_event.id, tuple(app.order), app.show_card, app.touch)
        surface.blit(_comp(app, "event", key, lambda surf: _draw_event_card(surf, app, 10.0, hover=False)), (0, 0))
        hover = _hover(app)
        for button in app.buttons:
            if hover is not None and button.hit(hover):
                button.draw(surface, True)
        if config.TIMER_SECONDS > 0:
            _draw_timer(surface, app, CARD)
        return
    _draw_event_card(surface, app, t)


def _draw_event_card(surface, app, t: float, hover: bool = True) -> None:
    _board_backdrop(surface, app)
    state = app.state
    code = state.current_team
    country = app.content.country(code)
    event = state.current_event
    slide = (1 - ui.ease_back(min(1.0, t / 0.5))) * 300
    card = pygame.FRect(CARD).move(0, slide)

    ui.panel(surface, card, ui.CREAM, depth=5)
    head = pygame.FRect(card.x + 1, card.y + 1, card.w - 2, 20)
    gfx.rect(surface, country.color, head, 0, 6)
    ui.kente(surface, (card.x + 1, head.bottom, card.w - 2, 5), t * 12)
    ui.pawn(surface, (card.x + 16, head.bottom - 2), country.color, 1, shadow=False)
    ui.text(surface, TEXT["turn"].format(name=country.name), (card.x + 28, head.centery), 2, ui.WHITE,
            "midleft", True, shadow=ui.shade(country.color, 0.45))
    if config.TIMER_SECONDS > 0 and t < 5:
        _draw_timer(surface, app, card)

    x, width = card.x + 14, card.w - 28
    y = head.bottom + 12
    name = ui.event_icon(event)
    ui.draw_icon(surface, name, (x + 11, y + 11), 2 if name not in ("up", "down") else 2)
    good = event.kind == "good"
    tsize = 4 if ui.width(event.title, 4, True) < width - 60 else 3
    title = ui.text(surface, event.title, (x + 28, y + (0 if tsize == 4 else 3)), tsize, ui.INK, bold=True,
                    shadow=ui.CREAM_DARK)
    ui.draw_icon(surface, "up" if good else "down", (title.right + 10, title.centery - 1), 2)
    lines = len(ui.wrap(event.description, 2, width))
    ui.paragraph(surface, event.description, (x, y + 44), 2, ui.INK, width)
    top = CARD.y + 21 + 12 + 44 + lines * ui.line_h(2) + 4
    _draw_options_and_card(surface, app, event, country, x, width, top, slide, t, hover)


def _draw_timer(surface, app, card) -> None:
    """A round timer that drains smoothly: green, then gold, then red for the last seconds."""
    total = max(1, config.TIMER_SECONDS)
    left = max(0.0, app.timer_left)
    frac = left / total
    cx, cy = card.right - 26, card.y + 26
    r = 17
    last = left <= 10
    beat = (1 + 0.06 * math.sin(app.scene_time * 2 * math.pi)) if last and left > 0 else 1.0
    color = ui.mix(ui.GOLD, ui.GAIN, (frac - 0.25) / 0.35) if frac > 0.25 else ui.mix(ui.LOSS, ui.GOLD, frac / 0.25)
    gfx.circle(surface, ui.INK, (cx, cy + 2), r * beat + 2.5)
    gfx.circle(surface, ui.INK, (cx, cy), r * beat + 2.5)
    gfx.circle(surface, ui.CREAM, (cx, cy), r * beat + 1)
    gfx.farc(surface, ui.CREAM_DARK, cx, cy, 2 * (r - 2) * beat, 2 * (r - 2) * beat, 0, 2 * math.pi, 3.6)
    if frac > 0.002:
        gfx.farc(surface, color, cx, cy, 2 * (r - 2) * beat, 2 * (r - 2) * beat,
                 math.pi / 2, math.pi / 2 + 2 * math.pi * frac, 3.6)
        end = math.pi / 2 + 2 * math.pi * frac
        gfx.circle(surface, ui.shade(color, 1.3), (cx + math.cos(end) * (r - 2) * beat, cy - math.sin(end) * (r - 2) * beat), 2.2)
    seconds = math.ceil(left - 1e-6)
    ui.text(surface, str(seconds), (cx, cy), 2, ui.LOSS if left <= 5 else ui.INK, "center", True, scale=beat)
    if left <= 0 and int(app.scene_time * 2) % 2 == 0:
        ui.text(surface, TEXT["times_up"], (cx - r - 10, cy), 2, ui.LOSS, "midright", True, outline=ui.WHITE)


def _draw_options_and_card(surface, app, event, country, x: float, width: float, top: float,
                           slide: float, t: float, use_hover: bool = True) -> None:
    """The three option buttons and, below them, the country card. `top` is where
    the buttons end up; `slide` moves everything while the card slides in."""
    gap = 10
    x = round(x)
    bw = (round(width) - 2 * gap) // 3
    options = _in_order(app, event.options)
    bh = max(ui.Button.height_for(o, bw) for o in options)
    hover = _hover(app) if use_hover else None
    app.buttons = []
    for i, option in enumerate(options):
        button = ui.Button(pygame.Rect(x + i * (bw + gap), round(top), bw, bh), i + 1, option)   # final place (taps)
        app.buttons.append(button)
        k = (t - 0.28 - i * 0.08) / 0.35
        if k > 0:
            rise = 14 * (1 - ui.ease_back(min(1.0, k)))
            button.draw(surface, hover is not None and button.hit(hover), rise, slide)

    if app.show_card:
        y = top + slide + bh + 14
        room = CARD.bottom - 8 - (y - slide)
        size = 2 if room >= 20 + 4 * 20 else 1
        step = 20 if size == 2 else 12
        ui.text(surface, country.name, (x, y), size, country.color, bold=True, shadow=ui.CREAM_DARK)
        for i, fact in enumerate(country.card):
            fy = y + (step + 2) + i * step
            gfx.circle(surface, ui.GOLD, (x + 2 + size, fy + 4 * size), 1.2 * size)
            ui.text(surface, fact, (x + 4 * size + 6, fy), size, ui.INK)


def _shown_order(app, options) -> list[int]:
    """The option numbers in the order they are shown (shuffled for every question)."""
    order = list(getattr(app, "order", []))
    return order if sorted(order) == list(range(len(options))) else list(range(len(options)))


def _in_order(app, options) -> list[str]:
    return [options[i] for i in _shown_order(app, options)]


# ----- Reveal ----------------------------------------------------------------------

REVEAL_NUMBER = (320, 116)
_ray_layer = None


def _reveal_backdrop(surface, app, main) -> None:
    """The frozen board with soft light rays and a glow, drawn once per answer."""
    if app.backdrop is None:
        base = getattr(app, "board_still", None)
        app.backdrop = gfx.surface((W, H), alpha=False)
        if base is not None:
            app.backdrop.blit(base, (0, 0))
        else:
            draw_board_scene(app.backdrop, app, still=True)
            ui.darken(app.backdrop, gfx.screen_rect(), 120)
        ui.darken(app.backdrop, gfx.screen_rect(), 40)
        app.backdrop.blit(_reveal_glow(main), (0, 0))
    surface.blit(app.backdrop, (0, 0))


_glows: dict = {}


def _reveal_glow(main) -> pygame.Surface:
    """The light rays and glow behind the answer's number, drawn once per colour."""
    key = (ui.rgb(main), gfx.S)
    glow = _glows.get(key)
    if glow is None:
        glow = gfx.surface((W, H))
        ui.rays(glow, REVEAL_NUMBER, 430, (*ui.shade(main, 1.4), 55), 0.12, 16)
        for i in range(16):
            gfx.circle(glow, (*ui.shade(main, 1.5), 9), REVEAL_NUMBER, 150 - i * 7)
        _glows[key] = glow
    return glow


def draw_reveal(surface, app) -> None:
    t = app.scene_time
    if t > 1.6 and app.counted and t - app.counted_at > 0.6:
        key = (id(app.record), app.touch)
        surface.blit(_comp(app, "reveal", key, lambda surf: _draw_reveal(surf, app, 20.0, moving=False)), (0, 0))
        _draw_reveal(surface, app, t, still=False)
        return
    _draw_reveal(surface, app, t)


def _draw_reveal(surface, app, t: float, moving: bool = True, still: bool = True) -> None:
    """still=False draws only the moving parts (coin, number, stars, prompt) on top of the
    finished picture; moving=False draws only the parts that stand still."""
    record = app.record
    country = app.content.country(record.code)
    event = app.content.event_by_id(record.event_id)
    result = app.content.result(record.event_id, record.code)
    delta = record.delta
    main, dark = ui.value_color(delta), ui.value_dark(delta)
    if delta == 0:
        main, dark = ui.GREY, ui.GREY_DARK
    cx, cy = REVEAL_NUMBER
    if not still:
        _reveal_moving(surface, app, t, delta, main, dark, record)
        return
    _reveal_backdrop(surface, app, main)

    # the coin: copper (+1), silver (+2) or gold (+3 and more) flips in;
    # a loss leaves only a dark outline where the coin should be
    if moving:
        _reveal_moving(surface, app, t, delta, main, dark, record, prompt=False)

    ui.ribbon(surface, (W // 2, 18), TEXT["chose"].format(name=country.name, option=event.options[record.choice]),
              country.color, 2, ui.WHITE)

    if app.counted:
        since = t - app.counted_at
        if record.best:
            k = ui.ease_back(min(1.0, since / 0.35)) if moving else 1.0
            ui.ribbon(surface, (cx, 210 - 20 * (1 - k)), TEXT["best_move"], ui.GOLD, 3, ui.INK)
        else:
            names = TEXT["options_join"].join(event.options[i] for i in result.best_indices)
            line = TEXT["best_for"].format(name=country.name, options=names, value=ui.signed_pct(result.best_value))
            box = pygame.FRect(0, 0, min(W - 20, ui.width(line, 2, True) + 24), 22)
            box.center = (cx, 210 + 6 * (1 - ui.ease_out(min(1.0, since / 0.3))))
            ui.panel(surface, box, ui.INK, ui.GOLD, light=ui.GREY_DARK, dark=ui.INK, radius=11)
            ui.text(surface, line, box.center, 2, ui.GOLD_LIGHT, "center", True)

    # all three options with their values, in the order they were shown
    order = _shown_order(app, event.options)
    col_w = (REVEAL.w - 20) // 3
    for slot, i in enumerate(order):
        appear = ui.ease_back(min(1.0, max(0.0, (t - 0.35 - slot * 0.1) / 0.35)))
        if appear <= 0:
            continue
        rect = pygame.FRect(REVEAL.x + 10 + slot * col_w, 228 + 12 * (1 - appear), col_w - 8, 44)
        chosen = i == record.choice
        ui.panel(surface, rect, ui.GOLD_LIGHT if chosen else ui.CREAM, ui.INK, depth=3,
                 side=ui.GOLD_DARK if chosen else ui.CREAM_DARK, radius=7)
        size = next((sz for sz in (2, 1.6, 1.35) if len(ui.wrap(event.options[i], sz, rect.w - 74, True)) <= 2), 1.25)
        lines = ui.wrap(event.options[i], size, rect.w - 74, True)[:3]
        step = ui.line_h(size) - 2
        top = rect.y + (rect.h - 3 - len(lines) * step) / 2 + 1
        for k, line in enumerate(lines):
            ui.text(surface, line, (rect.x + 9, top + k * step), size, ui.INK, bold=True)
        value = result.values[i]
        v = ui.text(surface, ui.signed_pct(value), (rect.right - 9, rect.centery), 2, ui.value_color(value),
                    "midright", True)
        ui.trend_mark(surface, (v.left - 8, rect.centery), value, 1)
        if i in result.best_indices:
            ui.draw_icon(surface, "star", (rect.right - 4, rect.y + 2), 1.2)

    box = pygame.FRect(REVEAL.x + 10, 280, REVEAL.w - 20, 48)
    k = ui.ease_out(min(1.0, max(0.0, (t - 0.5) / 0.35)))
    if k > 0:
        box.y += 10 * (1 - k)
        ui.panel(surface, box, ui.CREAM, ui.INK, depth=3, radius=8)
        ui.paragraph(surface, result.reason, (box.x + 10, box.y + 7), 2, ui.INK, box.w - 20, max_lines=2, gap=20)
    if moving:
        ui.prompt(surface, _say(app, "space_continue"), (W // 2, 345), t)


def _reveal_moving(surface, app, t, delta, main, dark, record, prompt: bool = True) -> None:
    """The coin, the number, the stars and the prompt (they keep moving)."""
    cx, cy = REVEAL_NUMBER
    kind = ui.medal_kind(delta)
    spin = 1 - ui.ease_out(min(1.0, t / 0.55)) if kind in ui.METALS else 0.0
    if kind in ui.METALS or t > 0.05:
        ui.medal(surface, (cx, cy + 4), 66, kind, t, spin)
    app.fx.draw(surface)
    label = ui.signed_pct(app.count_value())
    pop = 0.5 + 0.5 * ui.ease_back(min(1.0, t / 0.35))
    ui.text(surface, label, (cx + 1, cy - 2), _number_size(delta), ui.WHITE, "center", True, outline=ui.INK,
            depth=4, depth_color=dark, gradient=[ui.WHITE, ui.shade(main, 1.6), ui.shade(main, 1.3)], scale=pop)
    if app.counted and record.best:
        for side in (-1, 1):
            ui.draw_icon(surface, "star", (cx + side * (112 + 4 * math.sin(t * 5)), 208), 2)
    if prompt:
        ui.prompt(surface, _say(app, "space_continue"), (W // 2, 345), t)


def _number_size(delta: int) -> int:
    size = 9
    while size > 5 and ui.width(ui.signed_pct(delta), size, True) > 150:
        size -= 1
    return size


def reveal_texts(app, code: str, event) -> list:
    """Everything the answer screen will need for this event, to prepare ahead (no hiccup)."""
    result = app.content.result(event.id, code)
    jobs = []
    for value in set(result.values):
        main, dark = (ui.value_color(value), ui.value_dark(value)) if value else (ui.GREY, ui.GREY_DARK)
        for shown in range(0, value + (1 if value >= 0 else -1), 1 if value >= 0 else -1):
            jobs.append((ui.signed_pct(shown), _number_size(value), main, dark))
        jobs.append(("medal", ui.medal_kind(value)))
        jobs.append(("glow", main))
    return jobs


def warm(job):
    """Prepare one thing from reveal_texts(). Big numbers come back as a generator
    of small steps (see ui.render_later); anything else is done at once (None)."""
    if job[0] == "medal":
        ui.medal_sprite(job[1], 66)
        return None
    if job[0] == "glow":
        _reveal_glow(job[1])
        return None
    label, size, main, dark = job
    build = ui.render_later(label, size, ui.WHITE, True, ui.INK, None, 4, dark,
                            [ui.WHITE, ui.shade(main, 1.6), ui.shade(main, 1.3)])
    return build if isinstance(build, GeneratorType) else None


# ----- Final results ------------------------------------------------------------------

def draw_final(surface, app) -> None:
    if app.single():
        _draw_final_single(surface, app)
        return
    t = app.scene_time
    scenery.draw(surface, "sunset", app.clock)
    state = app.state
    ranking = state.ranking()
    winners = [s.code for s in ranking if s.place == 1]
    names = [app.content.country(c).name for c in winners]
    if len(names) == 1:
        headline = TEXT["winner"].format(name=names[0])
    else:
        headline = TEXT["winners"].format(names=TEXT["names_join"].join(names))
    size = 6
    while size > 2 and ui.width(headline, size, True) > 600:
        size -= 1
    _title_text(surface, headline, (W // 2, 34), size, t, wave=2, depth=4, drop=t * 1.2)

    _podium(surface, app, ranking[:3], t)
    app.confetti.draw(surface)

    # the full ranking on the right
    box = pygame.Rect(318, 76, 306, 214)
    ui.panel(surface, box, ui.CREAM, depth=4)
    ui.kente(surface, (box.x + 1, box.y + 1, box.w - 2, 6), t * 8)
    ui.text(surface, TEXT["final_title"], (box.x + 10, box.y + 12), 2, ui.GOLD_DARK, bold=True)
    row_h = min(36, (box.h - 36) // max(1, len(ranking)))
    for k, s in enumerate(ranking):
        appear = min(1.0, max(0.0, (t - 0.6 - k * 0.15) / 0.25))
        if appear <= 0:
            continue
        y = box.y + 32 + k * row_h
        row = pygame.Rect(box.x + 6, y, box.w - 12, row_h - 3)
        if s.place == 1:
            ui.panel(surface, row, ui.GOLD_LIGHT, ui.GOLD_DARK, chamfer=2, shadow=False)
        ui.text(surface, TEXT["place"].format(place=s.place), (row.x + 6, row.centery), 2, ui.INK, "midleft", True)
        _country_line(surface, app, s.code, (row.x + 26, row.centery - 4), 2)
        ui.text(surface, TEXT["best_moves"].format(best=s.best_moves, turns=s.turns),
                (row.x + 42, row.centery + 9), 1, ui.GREY_DARK, "midleft")
        ui.text(surface, ui.signed_pct(s.score), (row.right - 6, row.centery), 3, ui.value_color(s.score),
                "midright", True)

    if WEB:
        app.download_rect = ui.text(surface, _say(app, "download_log"), (W // 2, 308), 1, ui.WHITE, "center",
                                    True, outline=ui.INK)
    ui.prompt(surface, _say(app, "final_continue"), (W // 2, 336), t)


def _podium(surface, app, top3, t) -> None:
    """3D podium blocks with the best three teams standing on them."""
    base_y = 292
    spots = [(150, 86, 1), (68, 58, 2), (232, 40, 3)]        # (centre x, height, which of the three)
    heights = {1: 86, 2: 58, 3: 40}
    for k, s in enumerate(top3):
        cx, _h, _ = spots[k]
        h = heights.get(s.place, 36)
        grow = ui.ease_out(min(1.0, max(0.0, (t - 0.2 - k * 0.15) / 0.5)))
        h = max(6, h * grow)
        rect = pygame.FRect(cx - 36, base_y - h, 72, h)
        top = pygame.FRect(rect.x, rect.y - 8, rect.w, 8)
        color = (ui.GOLD, ui.GREY, ui.ORANGE)[min(2, s.place - 1)]
        gfx.polygon(surface, ui.INK, [(top.x - 1, top.bottom + 1), (top.x + 8, top.y - 1), (top.right + 9, top.y - 1),
                                      (top.right + 9, rect.bottom - 8), (rect.right, rect.bottom + 1),
                                      (rect.x - 1, rect.bottom + 1)])
        gfx.polygon(surface, ui.shade(color, 1.3), [(top.x, top.bottom), (top.x + 8, top.y),
                                                     (top.right + 8, top.y), (top.right, top.bottom)])
        gfx.polygon(surface, ui.shade(color, 0.6), [(rect.right, rect.y), (rect.right + 8, rect.y - 8),
                                                     (rect.right + 8, rect.bottom - 8), (rect.right, rect.bottom)])
        gfx.fill(surface, color, rect)
        gfx.fill(surface, ui.shade(color, 1.15), (rect.x, rect.y, rect.w, 3))
        if grow > 0.95:
            ui.text(surface, str(s.place), (rect.centerx, rect.y + min(26, h / 2 + 4)), 4, ui.WHITE, "center", True,
                    outline=ui.INK)
            country = app.content.country(s.code)
            jump = 6 * abs(math.sin(t * 5 + k)) if s.place == 1 else 0
            ui.pawn(surface, (rect.centerx + 4, rect.y - 3), country.color, 2, lift=jump)
            ui.text(surface, country.name, (rect.centerx + 4, rect.y - 46 - jump), 1, ui.WHITE, "center", True,
                    outline=ui.INK)


def _final_number_style(value: int) -> dict:
    main = ui.value_color(value) if value else ui.GREY
    return dict(outline=ui.INK, depth=5, depth_color=ui.value_dark(value),
                gradient=[ui.WHITE, ui.shade(main, 1.5), ui.shade(main, 1.2)])


_final_prep: dict = {}
_bar_masks: dict = {}
NUMBER_BUILD_MS = 3          # time per frame spent making the numbers the count will show next


def _prepare_final_single(app, final: float, scale: float) -> None:
    """The count-up needs a new lion and a new big number again and again. Both
    are made ahead, a little every frame, so the screen never stops to draw them."""
    import time
    key = (id(app.state), final, scale, gfx.S)
    if _final_prep.get("key") != key:
        steps = 64
        prepare_lion([final * i / steps for i in range(steps + 1)], scale)
        last = round(final)
        sign = 1 if last >= 0 else -1
        _final_prep.update(key=key, numbers=list(range(0, last + sign, sign)), build=None)
    deadline = time.perf_counter() + NUMBER_BUILD_MS / 1000
    while time.perf_counter() < deadline:
        build = _final_prep["build"]
        if build is None:
            if not _final_prep["numbers"]:
                return
            v = _final_prep["numbers"].pop(0)
            st = _final_number_style(v)
            build = ui.render_later(ui.signed_pct(v), 8, ui.WHITE, True, st["outline"], None, st["depth"],
                                    st["depth_color"], st["gradient"])
            if not isinstance(build, GeneratorType):
                continue                                    # it was ready
            _final_prep["build"] = build
        if next(build, StopIteration) is StopIteration:
            _final_prep["build"] = None


def _bar_mask(size) -> pygame.Surface:
    key = (tuple(size), gfx.S)
    if key not in _bar_masks:
        mask = gfx.surface(size)
        gfx.rect(mask, ui.WHITE, (0, 0, size[0], size[1]), 0, 12)
        _bar_masks[key] = mask
    return _bar_masks[key]


def _draw_final_single(surface, app) -> None:
    """Singleplayer: the progress as a number and a bar that fills from the middle,
    with a lion on the right that gets fat (gains) or thin (losses) as it fills."""
    t = app.scene_time
    scenery.draw(surface, "sunset", app.clock, sun=False)
    state = app.state
    code = state.codes[0]
    country = app.content.country(code)
    shown = app.final_progress()
    value = round(shown)
    scale = state.rounds * max(abs(v) for r in app.content.results.values() for v in r.values)
    final = state.scores[code]
    _prepare_final_single(app, final, scale)

    app.confetti.draw(surface)
    settled = shown == final                                # the count is over: the lion breathes
    draw_lion(surface, shown, scale, t, settled=settled)   # behind the text, so that stays readable
    x = 214
    size = 4
    while size > 2 and ui.width(TEXT["single_final_title"], size, True) > 2 * x - 16:
        size -= 1
    ui.text(surface, TEXT["single_final_title"], (x, 36), size, ui.GOLD, "center", True, outline=ui.INK,
            depth=3, depth_color=ui.GOLD_DARK)
    label_w = 16 + ui.width(country.name, 3, True)
    ui.pawn(surface, (x - label_w // 2 + 6, 90), country.color, 2, shadow=False)
    ui.text(surface, country.name, (x - label_w // 2 + 20, 80), 3, ui.WHITE, "midleft", True, outline=ui.INK)
    num = ui.text(surface, ui.signed_pct(value), (x + 8, 140), 8, ui.WHITE, "center", True,
                  **_final_number_style(value))
    if value:
        ui.draw_icon(surface, "up" if value > 0 else "down", (num.left - 18, 140), 3)

    bar = pygame.Rect(0, 196, 360, 24)
    bar.centerx = x
    half = bar.w // 2
    ui.panel(surface, bar.inflate(6, 6), ui.INK, ui.INK, radius=15)
    gfx.rect(surface, ui.CREAM_DARK, bar, 0, 12)
    fill = min(half, round(half * abs(shown) / max(1, scale)))
    if fill > 0:
        color = ui.GAIN if shown > 0 else ui.LOSS
        part = pygame.Rect(bar.centerx if shown > 0 else bar.centerx - fill, bar.y, fill, bar.h)
        layer = gfx.surface(bar.size)
        local = part.move(-bar.x, -bar.y)
        gfx.fill(layer, color, local)
        for sx in range(local.x - 24 + int(t * 30) % 12, local.right + 12, 12):      # moving stripes like fuel
            gfx.polygon(layer, ui.shade(color, 1.12), [(sx, local.bottom), (sx + 5, local.bottom),
                                                        (sx + 11, local.y), (sx + 6, local.y)])
        gfx.fill(layer, (0, 0, 0, 0), (0, 0, local.x, bar.h))
        gfx.fill(layer, (0, 0, 0, 0), (local.right, 0, bar.w - local.right, bar.h))
        gfx.frect(layer, ui.shade(color, 1.35), local.x, 3, local.w, 3)
        gfx.frect(layer, ui.shade(color, 0.75), local.x, bar.h - 5, local.w, 4)
        layer.blit(_bar_mask(bar.size), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        gfx.blit(surface, layer, bar.topleft)
    gfx.line(surface, ui.INK, (bar.centerx, bar.y - 6), (bar.centerx, bar.bottom + 5), 2)
    for bx, v in ((bar.left, -scale), (bar.centerx, 0), (bar.right, scale)):
        ui.text(surface, ui.signed_pct(v), (bx, bar.bottom + 8), 2, ui.WHITE, "midtop", True, outline=ui.INK)

    if WEB:
        app.download_rect = ui.text(surface, _say(app, "download_log"), (x, 290), 1, ui.WHITE, "center", True,
                                    outline=ui.INK)
    ui.prompt(surface, _say(app, "final_continue"), (x, 330), t)


# ----- Game style and country choice ------------------------------------------------------

def draw_mode(surface, app) -> None:
    """Two big 3D panels: singleplayer and multiplayer."""
    t = app.scene_time
    scenery.draw(surface, "sunset", app.clock)
    _logo_small(surface, (W // 2, 38), app.clock)
    hover = _hover(app)
    colors = [c.color for c in app.all_content.countries] or [ui.GAIN]
    for k, (panel, label) in enumerate(zip(mode_panels(), (TEXT["mode_single"], TEXT["mode_multi"]))):
        appear = ui.ease_back(min(1.0, max(0.0, (t - k * 0.12) / 0.4)))
        if appear <= 0:
            continue
        sink = 3 if hover and panel.collidepoint(hover) else 0
        face = pygame.FRect(panel).move(0, 60 * (1 - appear) + sink + 2.2 * math.sin(t * 2.2 + k * 1.6))
        gfx.blit(surface, _mode_card(label, face.w, face.h, bool(sink)), (face.x - 4, face.y - 4))
        if k == 0:
            ui.pawn(surface, (face.centerx, face.y + 96), colors[0], 4, shadow=False,
                    lift=4 * abs(math.sin(t * 3)))
        else:
            for i, col in enumerate(colors[:5]):
                px = face.centerx + (i - (min(5, len(colors)) - 1) / 2) * 34
                ui.pawn(surface, (px, face.y + 96), col, 3, shadow=False, lift=4 * abs(math.sin(t * 3 + i * 0.7)))
    ui.prompt(surface, _say(app, "mode_prompt"), (W // 2, 326), t)


_card_cache: dict = {}


def _mode_card(label: str, w: float, h: float, lit: bool):
    """A whole game-style panel (panel, kente strip and label) as one ready picture."""
    key = (label, w, h, lit, gfx.S)
    if key not in _card_cache:
        def draw(s):
            face = pygame.Rect(4, 4, round(w), round(h))
            ui.panel(s, face, ui.shade(ui.GAIN, 1.15) if lit else ui.GAIN, ui.INK, depth=4 if lit else 7,
                     side=ui.GAIN_DARK, chamfer=4)
            ui.kente(s, (face.x + 6, face.y + 4, face.w - 12, 7))
            ui.text(s, label, (face.centerx, face.bottom - 30), 3, ui.WHITE, "center", True,
                    shadow=ui.GAIN_DARK, outline=ui.INK)
        _card_cache[key] = ui.prep(_surface_with(draw, (w + 12, h + 22)))
    return _card_cache[key]


def _surface_with(draw, size):
    surf = gfx.surface(size)
    draw(surf)
    return surf


def draw_country(surface, app) -> None:
    """Singleplayer: one 3D card per country, chosen with its number."""
    t = app.scene_time
    scenery.draw(surface, "sunset", app.clock)
    ui.text(surface, TEXT["country_title"], (W // 2, 40), 4, ui.GOLD, "center", True, outline=ui.INK, depth=3,
            depth_color=ui.GOLD_DARK)
    countries = app.all_content.countries
    hover = _hover(app)
    for number, (country, card) in enumerate(zip(countries, country_cards(len(countries))), start=1):
        appear = ui.ease_back(min(1.0, max(0.0, (t - number * 0.07) / 0.35)))
        if appear <= 0:
            continue
        picked = country.code == app.player
        sink = 3 if (hover and card.collidepoint(hover) and app.player is None) else 0
        jump = 0
        if picked:
            since = t - app.picked_at
            jump = 18 * math.sin(min(1.0, since / 0.4) * math.pi)
        face = pygame.FRect(card).move(0, 70 * (1 - appear) + sink - jump)
        fill = ui.GAIN_LIGHT if picked else ui.CREAM
        ui.panel(surface, face, fill, ui.GAIN_DARK if picked else ui.INK, depth=6 - sink,
                 side=ui.GAIN if picked else ui.CREAM_DARK, chamfer=4)
        gfx.rect(surface, country.color, (face.x + 1, face.y + 1, face.w - 2, 12), 0, 7)
        badge = pygame.FRect(0, 0, 26, 26)
        badge.center = (face.centerx, face.y + 30)
        ui.panel(surface, badge, ui.INK, None, chamfer=3, shadow=False, light=ui.GREY_DARK, dark=ui.INK)
        ui.text(surface, str(number), badge.center, 2, ui.GOLD_LIGHT, "center", True)
        ui.pawn(surface, (face.centerx, face.y + 118), country.color, 4,
                lift=3 * abs(math.sin(t * 3 + number)) if picked or sink else 0)
        for i, line in enumerate(ui.wrap(country.name, 2, face.w - 10, True)[:2]):
            ui.text(surface, line, (face.centerx, face.y + 134 + i * 20), 2, ui.INK, "midtop", True)
    app.fx.draw(surface)
    if app.player is None:
        prompt = _say(app, "country_prompt").format(count=len(countries))
        ui.prompt(surface, prompt, (W // 2, 326), t)


# ----- Sound check and credits ----------------------------------------------------------

def draw_sound(surface, app) -> None:
    """A big speaker with a pulsing equaliser, a grooving hippo and a shaking "SOUND ON!!!"."""
    t = app.scene_time
    scenery.draw(surface, "sunset", app.clock, sun=False)
    center = (W // 2, 112)
    beat = abs(math.sin(math.pi * t / 0.6))
    for k in range(2):                                   # sound waves going out
        phase = (t * 0.9 + k / 2) % 1.0
        r = 70 + 60 * phase
        if phase < 0.85:
            gfx.circle(surface, ui.GOLD_LIGHT if k % 2 else ui.WHITE, center, r, 1.5)
    gfx.place(surface, _speaker_disc(), center, "center")
    for i in range(14):                                  # equaliser bars along the ground
        h = 6 + 26 * abs(math.sin(t * (3 + i % 4) + i * 1.7)) * (0.5 + 0.5 * beat)
        x = 22 + i * 13
        color = ui.GAIN if h < 14 else (ui.GOLD if h < 24 else ui.LOSS)
        gfx.frect(surface, color, x, 303 - h + 5, 10, h - 5)
        gfx.circle(surface, color, (x + 5, 303 - h + 5), 5)
    draw_hippo(surface, t, (562, 322))
    shake = (round(3 * math.sin(t * 43)), round(2 * math.sin(t * 57 + 1.3)))
    ui.text(surface, TEXT["sound_title"], (282 + shake[0], 232 + shake[1]), 7, ui.WHITE, "center", True,
            outline=ui.INK, depth=5, depth_color=ui.LOSS_DARK, gradient=[ui.WHITE, ui.GOLD_LIGHT, ui.GOLD])
    ui.prompt(surface, _say(app, "sound_continue"), (W // 2, 330), t)


def _speaker_disc():
    key = ("speaker", gfx.S)
    if key not in _card_cache:
        def draw(s):
            c = (78, 78)
            gfx.circle(s, ui.INK, c, 73.5)
            gfx.circle(s, ui.GOLD, c, 72)
            gfx.circle(s, ui.CREAM, c, 69)
            icon = ui.image("sound.png", 100)
            if icon is not None:
                gfx.place(s, icon, c, "center")
            else:
                ui.draw_icon(s, "speaker", c, 8)
        _card_cache[key] = ui.prep(_surface_with(draw, (156, 156)))
    return _card_cache[key]


def draw_credits(surface, app) -> None:
    """The team's photos and roles."""
    _cached(surface, app, _credits_static)
    t = app.scene_time
    ui.kente(surface, (0, 0, W, 8), t * 14)
    ui.kente(surface, (0, H - 8, W, 8), -t * 14)
    app.fx.draw(surface)
    ui.prompt(surface, _say(app, "play_again"), (W // 2, 339), t)


_round_cache: dict = {}


def _rounded(picture, radius: float):
    """A photo with smooth round corners."""
    key = (id(picture), radius)
    if key not in _round_cache:
        w, h = gfx.size_of(picture)
        mask = gfx.surface((w, h))
        gfx.rect(mask, ui.WHITE, (0, 0, round(w), round(h)), 0, radius)
        out = picture.copy().convert_alpha() if pygame.display.get_surface() else picture.copy()
        if out.get_bitsize() != 32 or not (out.get_flags() & pygame.SRCALPHA):
            tmp = pygame.Surface(out.get_size(), pygame.SRCALPHA)
            tmp.blit(out, (0, 0))
            out = tmp
        out.blit(pygame.transform.smoothscale(mask, out.get_size()), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        _round_cache[key] = out
    return _round_cache[key]


def _credits_rows():
    rows = TEXT["credits"]
    if rows and isinstance(rows[0], tuple):               # an old flat list: one row
        rows = [rows]
    return rows


def _credits_static(surface, app) -> None:
    surface.fill(ui.CREAM_LIGHT)
    for y in range(20, H - 10, 22):                       # soft dots
        for x in range((y // 22) % 2 * 22, W + 22, 44):
            gfx.circle(surface, ui.CREAM, (x, y), 6)
    rows = _credits_rows()
    nicknames = any(len(person) > 2 and person[2] for people in rows for person in people)
    photo_h, gap, label = (106, 90, 34) if nicknames else (118, 70, 18)
    y = 16
    for people in rows:
        pictures = [ui.image(person[0], photo_h) for person in people]
        widths = [round(gfx.size_of(p)[0]) if p else photo_h * 3 // 4 for p in pictures]
        x = (W - sum(widths) - gap * (len(people) - 1)) // 2
        for person, picture, width in zip(people, pictures, widths):
            role, nickname = person[1], (person[2] if len(person) > 2 else "")
            frame = pygame.Rect(x, y, width, photo_h)
            ui.panel(surface, frame.inflate(12, 12), ui.GOLD, ui.INK, depth=4, side=ui.GOLD_DARK, radius=10)
            if picture is not None:
                gfx.blit(surface, _rounded(picture, 6), frame.topleft)
            else:
                gfx.rect(surface, ui.CREAM_DARK, frame, 0, 6)
            ui.text(surface, role, (frame.centerx, frame.bottom + 13), 2, ui.INK, "midtop", True,
                    shadow=ui.CREAM_DARK)
            if nickname:
                ui.text(surface, nickname, (frame.centerx, frame.bottom + 31), 1.5, ui.GOLD_DARK, "midtop", True)
            x += width + gap
        y += photo_h + 13 + label + 7


# ----- Overlays ----------------------------------------------------------------------

def draw_overlays(surface, app) -> None:
    if app.show_help:
        rows = TEXT["controls"]
        if config.TIMER_SECONDS <= 0:
            rows = [r for r in rows if r[0] != "P"]
        box = pygame.Rect(300, 34, 330, 34 + len(rows) * 22)
        ui.panel(surface, box, ui.CREAM, depth=3)
        ui.text(surface, TEXT["controls_title"], (box.x + 10, box.y + 8), 2, ui.INK, bold=True)
        for i, (key, action) in enumerate(rows):
            y = box.y + 32 + i * 22
            ui.text(surface, key, (box.x + 10, y), 1, ui.GOLD_DARK, bold=True)
            ui.paragraph(surface, action, (box.x + 112, y), 1, ui.INK, box.w - 120, max_lines=2)
    if app.touch and app.scene not in ("error", "crash"):
        _menu_button(surface)
    if app.menu_open:
        _draw_menu(surface, app)
    if app.toast_left > 0 and app.toast:
        tw = ui.width(app.toast, 2, True)
        box = pygame.Rect(0, 0, tw + 30, 24)
        box.center = (W // 2, 300)
        ui.panel(surface, box, ui.INK, ui.GOLD, chamfer=3, light=ui.GREY_DARK, dark=ui.INK)
        ui.text(surface, app.toast, box.center, 2, ui.GOLD_LIGHT, "center", True)


def _menu_button(surface) -> None:
    (x, y), r = MENU_BUTTON
    rect = pygame.Rect(0, 0, 2 * r, 2 * r)
    rect.center = (x, y)
    ui.panel(surface, rect, ui.INK, ui.GOLD, chamfer=3, light=ui.GREY_DARK, dark=ui.INK)
    for dy in (-5, 0, 5):
        gfx.line(surface, ui.GOLD_LIGHT, (x - 5, y + dy), (x + 5, y + dy), 2)


def _draw_menu(surface, app) -> None:
    """Big buttons for what the keyboard keys do: undo, sound, fullscreen, end."""
    items = menu_items(app)
    box = items[0][3].unionall([rect for *_, rect in items]).inflate(30, 30)
    box.y -= 26
    box.h += 26
    ui.panel(surface, box, ui.CREAM, depth=4)
    ui.kente(surface, (box.x + 1, box.y + 1, box.w - 2, 7), app.scene_time * 10)
    ui.text(surface, TEXT["menu_title"], (box.centerx, box.y + 20), 3, ui.INK, "center", True)
    for action, label, usable, rect in items:
        armed = action == "end" and app.end_armed > 0
        fill = ui.LOSS if armed else (ui.CREAM if usable else ui.CREAM_DARK)
        ui.panel(surface, rect, fill, ui.INK, depth=3 if usable else 0, side=ui.shade(fill, 0.7), chamfer=3,
                 shadow=False)
        ui.text(surface, label, rect.center, 2, ui.WHITE if armed else (ui.INK if usable else ui.GREY), "center", True)


def draw_rotate(surface, app) -> None:
    """Shown on a phone held upright: the game is made for a sideways screen."""
    scenery.draw(surface, "sunset", app.clock, sun=False)
    t = app.scene_time
    turn = 90 * (0.5 - 0.5 * math.cos(t * 2.2))
    phone = gfx.surface((70, 120))
    ui.panel(phone, (0, 0, 70, 120), ui.INK, ui.GOLD, shadow=False, light=ui.GREY_DARK, dark=ui.INK, radius=12)
    gfx.rect(phone, ui.CREAM, (8, 14, 54, 88), 0, 4)
    turned = pygame.transform.rotozoom(phone, -turn, 1)
    gfx.place(surface, turned, (W // 2, 100), "center")
    ui.text(surface, TEXT["rotate_1"], (W // 2, 200), 5, ui.WHITE, "center", True, outline=ui.INK, depth=3,
            depth_color=ui.GOLD_DARK)
    ui.text(surface, TEXT["rotate_2"], (W // 2, 252), 5, ui.WHITE, "center", True, outline=ui.INK, depth=3,
            depth_color=ui.GOLD_DARK)
    ui.prompt(surface, TEXT["rotate_skip"], (W // 2, 320), t)
