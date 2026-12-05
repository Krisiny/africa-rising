"""Drawing for every screen, in pixel art on the 640 x 360 canvas.

These functions only draw. What happens on a key press lives in app.py.
Each function gets the App, reads what it needs and draws on `surface`.
"""

from __future__ import annotations

import math

import pygame

import config
from config import TEXT
from game import board, gfx, scenery, ui
from game.mascot import draw_hippo, draw_lion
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
    """The savanna, the 3D board with pawns and die, the scoreboard and the turn banner."""
    state = app.state
    t = 0.0 if still else app.scene_time
    clock = 0.0 if still else app.clock
    scenery.draw(surface, "day", clock)
    layout = app.layout

    # top bar: logo and round
    ui.text(surface, config.GAME_TITLE, (8, 6), 2, ui.GOLD, bold=True, outline=ui.INK, depth=2,
            depth_color=ui.GOLD_DARK)
    ui.ribbon(surface, (300, 18), TEXT["round"].format(round=state.display_round, rounds=state.rounds),
              ui.PLUM, 2, ui.GOLD_LIGHT)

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

    board.draw_platform(surface, layout)
    _draw_tray(surface, layout)
    events = [state.event_at(i) for i in range(1, state.n_tiles + 1)]
    board.draw_tiles(surface, layout, app.content, highlight, landed, clock, press, t, events,
                     None if still else app.flip, app.clock)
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

    leaders = [s.code for s in state.ranking() if s.place == 1] if state.history else []
    flash = app.record.code if app.scene == "score" and app.record else None
    board.draw_scoreboard(surface, app.content, app.shown_scores, leaders, current, clock, flash, t)
    if flash:
        _score_popup(surface, app, t)

    country = app.content.country(current)
    ui.ribbon(surface, (board.BOARD_CENTER[0], 306), TEXT["turn"].format(name=country.name), country.color,
              2, ui.WHITE, min_w=160)
    if app.scene == "turn" and not still:
        ui.prompt(surface, _say(app, "space_to_roll"), (board.BOARD_CENTER[0], 338), t)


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
    shadow_w = max(10, 30 - height / 2)
    gfx.fellipse(surface, (0x24, 0x48, 0x2A), x + dx + 2, y + dy + 3, shadow_w, shadow_w * 0.42)
    board.draw_die(surface, (x + dx, y + dy - 0.87 * size - 3 - height), size, angles)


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
    """The board, frozen and darkened, behind the question and the answer."""
    if app.backdrop is None:
        app.backdrop = gfx.surface((W, H), alpha=False)
        draw_board_scene(app.backdrop, app, still=True)
        ui.darken(app.backdrop, gfx.screen_rect(), 120)
    surface.blit(app.backdrop, (0, 0))


def draw_event(surface, app) -> None:
    _board_backdrop(surface, app)
    t = app.scene_time
    state = app.state
    code = state.current_team
    country = app.content.country(code)
    event = state.current_event
    slide = round((1 - ui.ease_back(min(1.0, t / 0.45))) * 300)
    card = CARD.move(0, slide)

    ui.panel(surface, card, ui.CREAM, depth=5)
    head = pygame.Rect(card.x + 1, card.y + 1, card.w - 2, 20)
    gfx.rect(surface, country.color, head, 0, 6)
    ui.kente(surface, (card.x + 1, head.bottom, card.w - 2, 5), t * 12)
    ui.pawn(surface, (card.x + 16, head.bottom - 2), country.color, 1, shadow=False)
    ui.text(surface, TEXT["turn"].format(name=country.name), (card.x + 28, head.centery), 2, ui.WHITE,
            "midleft", True, shadow=ui.shade(country.color, 0.45))
    if config.TIMER_SECONDS > 0:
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
    rect = ui.paragraph(surface, event.description, (x, y + 44), 2, ui.INK, width)
    _draw_options_and_card(surface, app, event, country, x, width, rect.bottom + 8, slide, t)


def _draw_timer(surface, app, card) -> None:
    seconds = max(0, math.ceil(app.timer_left - 1e-6))
    last = app.timer_left <= 5
    label = TEXT["times_up"] if app.timer_left <= 0 else TEXT["seconds_left"].format(seconds=seconds)
    ui.text(surface, label, (card.right - 10, card.y + 11), 2, ui.WHITE if not last else ui.GOLD_LIGHT,
            "midright", True, outline=ui.INK)


def _draw_options_and_card(surface, app, event, country, x: int, width: int, top: int,
                           slide: int, t: float) -> None:
    """The three option buttons and, below them, the country card."""
    gap = 10
    bw = (width - 2 * gap) // 3
    options = _in_order(app, event.options)
    bh = max(ui.Button.height_for(o, bw) for o in options)
    hover = _hover(app)
    app.buttons = []
    for i, option in enumerate(options):
        rect = pygame.Rect(x + i * (bw + gap), top - slide, bw, bh)
        button = ui.Button(rect.move(0, slide), i + 1, option)       # where it ends up (for taps)
        app.buttons.append(button)
        rise = round(14 * (1 - ui.ease_back(min(1.0, max(0.0, (t - 0.25 - i * 0.08) / 0.3)))))
        shown = ui.Button(rect, i + 1, option)
        if t > 0.25 + i * 0.08:
            shown.draw(surface, hover is not None and button.hit(hover), rise)

    if app.show_card:
        y = top - slide + bh + 14
        room = CARD.bottom - 8 - (y + slide)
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


def draw_reveal(surface, app) -> None:
    _board_backdrop(surface, app)
    t = app.scene_time
    record = app.record
    country = app.content.country(record.code)
    event = app.content.event_by_id(record.event_id)
    result = app.content.result(record.event_id, record.code)
    delta = record.delta
    main, dark = ui.value_color(delta), ui.value_dark(delta)
    if delta == 0:
        main, dark = ui.GREY, ui.GREY_DARK

    # a soft, turning sunburst in green (growth), red (a drop) or grey (no change)
    cx, cy = REVEAL_NUMBER
    global _ray_layer
    if _ray_layer is None or _ray_layer.get_size() != surface.get_size():
        _ray_layer = gfx.surface((W, H))
    _ray_layer.fill((0, 0, 0, 0))
    ui.rays(_ray_layer, (cx, cy), 430, (*ui.shade(main, 1.4), 80), t * 0.3, 14)
    surface.blit(_ray_layer, (0, 0))
    _medallion(surface, (cx, cy), 64, main, dark, t)
    app.fx.draw(surface)

    # who chose what, on a ribbon in the team's colour
    ui.ribbon(surface, (W // 2, 18), TEXT["chose"].format(name=country.name, option=event.options[record.choice]),
              country.color, 2, ui.WHITE)

    # the big number: drops in, then counts up
    shown = app.count_value()
    label = ui.signed_pct(shown)
    full = 9
    while full > 5 and ui.width(ui.signed_pct(delta), full, True) > 150:
        full -= 1
    pop = ui.ease_back(min(1.0, t / 0.3))
    size = full if pop > 0.98 else max(3, round(full * (0.55 + 0.45 * pop)))
    ui.text(surface, label, (cx + 2, cy - 2), size, ui.WHITE, "center", True,
                  outline=ui.INK, depth=4, depth_color=dark, gradient=[ui.WHITE, ui.shade(main, 1.6), ui.shade(main, 1.3)])

    if app.counted:
        since = t - app.counted_at
        if record.best:
            k = ui.ease_back(min(1.0, since / 0.3))
            ui.ribbon(surface, (cx, 206 - 20 * (1 - k)), TEXT["best_move"], ui.GOLD, 3, ui.INK)
            for side in (-1, 1):
                ui.draw_icon(surface, "star", (cx + side * (110 + 4 * math.sin(t * 6)), 204), 2)
        else:
            names = TEXT["options_join"].join(event.options[i] for i in result.best_indices)
            line = TEXT["best_for"].format(name=country.name, options=names, value=ui.signed_pct(result.best_value))
            box_w = min(W - 20, ui.width(line, 2, True) + 24)
            box = pygame.Rect(0, 0, box_w, 22)
            box.center = (cx, 206)
            ui.panel(surface, box, ui.INK, ui.GOLD, chamfer=2, light=ui.GREY_DARK, dark=ui.INK)
            ui.text(surface, line, box.center, 2, ui.GOLD_LIGHT, "center", True)

    # all three options with their values, in the order they were shown
    order = _shown_order(app, event.options)
    col_w = (REVEAL.w - 20) // 3
    y = 224
    for slot, i in enumerate(order):
        rect = pygame.Rect(REVEAL.x + 10 + slot * col_w, y, col_w - 8, 44)
        appear = ui.ease_back(min(1.0, max(0.0, (t - 0.35 - slot * 0.1) / 0.3)))
        if appear <= 0:
            continue
        rect.y += round(12 * (1 - appear))
        chosen = i == record.choice
        best = i in result.best_indices
        ui.panel(surface, rect, ui.GOLD_LIGHT if chosen else ui.CREAM, ui.INK, depth=3,
                 side=ui.GOLD_DARK if chosen else ui.CREAM_DARK)
        size = 2 if len(ui.wrap(event.options[i], 2, rect.w - 74, True)) <= 2 else 1
        lines = ui.wrap(event.options[i], size, rect.w - 74, True)[:2]
        step = 18 if size == 2 else 12
        top = rect.y + (rect.h - 3 - len(lines) * step) // 2 + (1 if size == 2 else 2)
        for k, line in enumerate(lines):
            ui.text(surface, line, (rect.x + 8, top + k * step), size, ui.INK, bold=size == 1)
        value = result.values[i]
        v = ui.text(surface, ui.signed_pct(value), (rect.right - 8, rect.centery), 2, ui.value_color(value),
                    "midright", True)
        ui.trend_mark(surface, (v.left - 8, rect.centery), value, 1)
        if best:
            ui.draw_icon(surface, "star", (rect.right - 4, rect.y + 2), 1)

    # why, on a paper strip
    box = pygame.Rect(REVEAL.x + 10, 276, REVEAL.w - 20, 50)
    if t > 0.5:
        ui.panel(surface, box, ui.CREAM, ui.INK, depth=3)
        ui.paragraph(surface, result.reason, (box.x + 10, box.y + 6), 2, ui.INK, box.w - 20, max_lines=2,
                     gap=20)
    ui.prompt(surface, _say(app, "space_continue"), (W // 2, 344), t)


def _medallion(surface, center, r: int, main, dark, t: float) -> None:
    """A big 3D coin behind the number, with a rim, an inner ring and a shine."""
    cx, cy = center
    wob = 2 * math.sin(t * 5)
    gfx.circle(surface, ui.INK, (cx, cy + 6), r + 3 + wob)
    gfx.circle(surface, dark, (cx, cy + 6), r + 2 + wob)
    gfx.circle(surface, ui.INK, (cx, cy), r + 3 + wob)
    gfx.circle(surface, ui.shade(main, 1.25), (cx, cy), r + 2 + wob)
    gfx.circle(surface, main, (cx, cy), r - 2 + wob)
    gfx.circle(surface, ui.shade(main, 0.8), (cx, cy), r - 8 + wob, 1.5)
    for k in range(12):                                   # little studs around the rim
        a = k * math.pi / 6 + t * 0.4
        gfx.circle(surface, ui.shade(main, 1.5), (cx + math.cos(a) * (r - 4 + wob), cy + math.sin(a) * (r - 4 + wob)), 1.2)
    shine = pygame.Rect(0, 0, r, r)
    shine.center = (round(cx - r / 3), round(cy - r / 3))
    gfx.arc(surface, ui.shade(main, 1.7), shine, math.radians(100), math.radians(170), 2.5)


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
        h = max(6, round(h * grow))
        rect = pygame.Rect(cx - 36, base_y - h, 72, h)
        top = pygame.Rect(rect.x, rect.y - 8, rect.w, 8)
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
            ui.text(surface, str(s.place), (rect.centerx, rect.y + min(26, h // 2 + 4)), 4, ui.WHITE, "center", True,
                    outline=ui.INK)
            country = app.content.country(s.code)
            jump = 6 * abs(math.sin(t * 5 + k)) if s.place == 1 else 0
            ui.pawn(surface, (rect.centerx + 4, rect.y - 3), country.color, 2, lift=jump)
            ui.text(surface, country.name, (rect.centerx + 4, rect.y - 46 - jump), 1, ui.WHITE, "center", True,
                    outline=ui.INK)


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

    app.confetti.draw(surface)
    draw_lion(surface, shown, scale, t)                     # behind the text, so that stays readable
    x = 214
    size = 4
    while size > 2 and ui.width(TEXT["single_final_title"], size, True) > 2 * x - 16:
        size -= 1
    ui.text(surface, TEXT["single_final_title"], (x, 36), size, ui.GOLD, "center", True, outline=ui.INK,
            depth=3, depth_color=ui.GOLD_DARK)
    label_w = 16 + ui.width(country.name, 3, True)
    ui.pawn(surface, (x - label_w // 2 + 6, 90), country.color, 2, shadow=False)
    ui.text(surface, country.name, (x - label_w // 2 + 20, 80), 3, ui.WHITE, "midleft", True, outline=ui.INK)
    main = ui.value_color(value) if value else ui.GREY
    num = ui.text(surface, ui.signed_pct(value), (x + 8, 140), 8, ui.WHITE, "center", True, outline=ui.INK,
                  depth=5, depth_color=ui.value_dark(value),
                  gradient=[ui.WHITE, ui.shade(main, 1.5), ui.shade(main, 1.2)])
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
        mask = gfx.surface(bar.size)
        gfx.rect(mask, ui.WHITE, (0, 0, bar.w, bar.h), 0, 12)
        layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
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
        face = panel.move(0, round(60 * (1 - appear)) + sink + round(2 * math.sin(t * 2.5 + k * 1.6)))
        ui.panel(surface, face, ui.GAIN if not sink else ui.shade(ui.GAIN, 1.15), ui.INK, depth=7 - sink,
                 side=ui.GAIN_DARK, chamfer=4)
        ui.kente(surface, (face.x + 1, face.y + 1, face.w - 2, 7), t * 10 * (1 if k else -1))
        ui.text(surface, label, (face.centerx, face.bottom - 30), 3, ui.WHITE, "center", True,
                shadow=ui.GAIN_DARK, outline=ui.INK)
        if k == 0:
            ui.pawn(surface, (face.centerx, face.y + 96), colors[0], 4, shadow=False,
                    lift=4 * abs(math.sin(t * 3)))
        else:
            for i, col in enumerate(colors[:5]):
                px = face.centerx + (i - (min(5, len(colors)) - 1) / 2) * 34
                ui.pawn(surface, (px, face.y + 96), col, 3, shadow=False, lift=4 * abs(math.sin(t * 3 + i * 0.7)))
    ui.prompt(surface, _say(app, "mode_prompt"), (W // 2, 326), t)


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
            jump = round(18 * math.sin(min(1.0, since / 0.35) * math.pi))
        face = card.move(0, round(70 * (1 - appear)) + sink - jump)
        fill = ui.GAIN_LIGHT if picked else ui.CREAM
        ui.panel(surface, face, fill, ui.GAIN_DARK if picked else ui.INK, depth=6 - sink,
                 side=ui.GAIN if picked else ui.CREAM_DARK, chamfer=4)
        gfx.rect(surface, country.color, (face.x + 1, face.y + 1, face.w - 2, 12), 0, 7)
        badge = pygame.Rect(0, 0, 26, 26)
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
    for k in range(3):                                   # sound waves going out
        phase = (t * 0.9 + k / 3) % 1.0
        r = round(70 + 60 * phase)
        if phase < 0.85:
            gfx.circle(surface, ui.GOLD_LIGHT if k % 2 else ui.WHITE, center, r, 1.5)
    gfx.circle(surface, ui.INK, center, 72 + 3 * beat)
    gfx.circle(surface, ui.GOLD, center, 70.5 + 3 * beat)
    gfx.circle(surface, ui.CREAM, center, 67.5 + 3 * beat)
    icon = ui.image("sound.png", 100)
    if icon is not None:
        gfx.place(surface, icon, center, "center")
    else:
        ui.draw_icon(surface, "speaker", center, 8)
    for i in range(14):                                  # equaliser bars along the ground
        h = 6 + round(26 * abs(math.sin(t * (3 + i % 4) + i * 1.7)) * (0.5 + 0.5 * beat))
        x = 22 + i * 13
        for j in range(0, h, 4):
            color = ui.GAIN if j < 14 else (ui.GOLD if j < 24 else ui.LOSS)
            gfx.rect(surface, color, (x, 300 - j, 10, 3), 0, 1.5)
    draw_hippo(surface, t, (562, 322))
    shake = (round(3 * math.sin(t * 43)), round(2 * math.sin(t * 57 + 1.3)))
    ui.text(surface, TEXT["sound_title"], (282 + shake[0], 232 + shake[1]), 7, ui.WHITE, "center", True,
            outline=ui.INK, depth=5, depth_color=ui.LOSS_DARK, gradient=[ui.WHITE, ui.GOLD_LIGHT, ui.GOLD])
    ui.prompt(surface, _say(app, "sound_continue"), (W // 2, 330), t)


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
    photo_h, gap, label = 118, 70, 18
    y = 16
    for people in rows:
        pictures = [ui.image(file, photo_h) for file, _role in people]
        widths = [round(gfx.size_of(p)[0]) if p else photo_h * 3 // 4 for p in pictures]
        x = (W - sum(widths) - gap * (len(people) - 1)) // 2
        for (file, role), picture, width in zip(people, pictures, widths):
            frame = pygame.Rect(x, y, width, photo_h)
            ui.panel(surface, frame.inflate(12, 12), ui.GOLD, ui.INK, depth=4, side=ui.GOLD_DARK, radius=10)
            if picture is not None:
                gfx.blit(surface, _rounded(picture, 6), frame.topleft)
            else:
                gfx.rect(surface, ui.CREAM_DARK, frame, 0, 6)
            ui.text(surface, role, (frame.centerx, frame.bottom + 13), 2, ui.INK, "midtop", True,
                    shadow=ui.CREAM_DARK)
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
