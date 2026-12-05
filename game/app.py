"""The game window: scenes, keys, timer and the main loop.

Scenes, in the order a game goes through them:
  resume -> title -> howto -> mode -> (singleplayer: country ->) sound -> turn -> rolling
  -> moving -> landed -> event -> reveal -> score -> turn (next team) ... -> final -> credits
  -> title
plus "error" when content.xlsx has a problem and "crash" as a last-resort net.

All timing goes through update(dt), so tests can drive the App without a window.
"""

from __future__ import annotations

import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "best")      # smooth scaling to the screen

import asyncio
import json
import random
import sys
import time
import traceback
from pathlib import Path

import pygame

import config
from config import TEXT
from game import board, gfx, screens, ui
from game.audio import Audio, pre_init
from game.board import BoardLayout
from game.content import ContentError, load_content
from game.state import GameState, delete_save, load_game, persist
from game.webstore import WEB, download, held_upright, keep, restore, setup_touch, touch_screen
from game.webstore import toggle_fullscreen as web_fullscreen

# The game folder. In the Windows .exe (see make_exe.py) it is the folder of the .exe.
ROOT = (Path(sys.executable).parent if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent.parent)

INPUT_LOCK = 0.4          # seconds to ignore keys after every screen change
DOUBLE_PRESS = 2.0        # seconds to press E or Esc a second time
TOAST_TIME = 2.0
TUMBLE = 0.8              # die tumble (at most 1 s)
HOP = 0.4                 # per tile: the token moves slowly from tile to tile
LAND_HOLD = 2.0           # the landing tile is green this long before the question opens
PICK_HOLD = 1.0           # singleplayer: the chosen country lights up this long
FINAL_FILL = 6.0          # singleplayer: the progress bar fills this long (slow and smooth)
COUNT_UP = 0.8            # reveal number
SCORE_ANIM = 0.7          # scoreboard number
SCORE_HOLD = 0.3          # short pause before the next team
MAX_DT = 0.25             # a very slow frame never jumps the game ahead more than this
TRANSITION = 0.35         # the crossfade between two screens

GAME_SCENES = ("turn", "rolling", "moving", "landed", "event", "reveal", "score")
BOARD_SCENES = ("turn", "rolling", "moving", "landed", "score")
DIGITS = {getattr(pygame, f"K_{n}"): n for n in range(1, 10)}
DIGITS.update({getattr(pygame, f"K_KP{n}"): n for n in range(1, 10)})
CONTINUE_KEYS = (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER)
# screens where a tap anywhere does what Space does
TAP_TO_CONTINUE = ("title", "howto", "sound", "turn", "rolling", "moving", "landed", "reveal",
                   "score", "credits")


class App:
    HOP = HOP
    TUMBLE = TUMBLE

    def __init__(self, windowed: bool, headless: bool = False,
                 content_path=None, save_path=None, log_path=None):
        default_content = ROOT / ("content.json" if WEB else config.CONTENT_FILE)
        self.content_path = Path(content_path) if content_path else default_content
        self.save_path = Path(save_path) if save_path else ROOT / "savegame.json"
        self.log_path = Path(log_path) if log_path else ROOT / "game_log.csv"
        self.headless = headless

        pre_init()
        pygame.init()
        if WEB and touch_screen():
            gfx.S = 2             # phones and tablets: 1280 x 720 (looks the same on a small screen, runs faster)
        self.screen = gfx.surface((ui.W, ui.H), alpha=False) if headless else _open_display(windowed)
        ui.init(ROOT / "assets")
        self.audio = Audio(ROOT / "assets", config.SOUND_ON, config.MUSIC_VOLUME)

        self.running = True
        self.scene = ""
        self.scene_time = 0.0
        self.lock = 0.0
        self.toast, self.toast_left = "", 0.0
        self.esc_left = self.e_left = 0.0
        self.show_help = False
        self.show_card = config.SHOW_COUNTRY_CARD
        self.touch = touch_screen()       # played by touch: "Tap ..." texts and the menu button
        self.menu_open = False
        self.menu_backdrop = None         # the darkened game behind the open menu
        self.end_armed = 0.0              # touch menu: "End game now" was tapped once
        self.upright = False              # a phone held upright (web version)
        self.upright_skipped = False      # "Tap to play anyway" was tapped
        self.download_rect = None
        if WEB:
            setup_touch()

        self.content = None           # what the current game uses (one country in singleplayer)
        self.all_content = None       # everything in content.xlsx
        self.saved_content = None
        self.player: str | None = None   # singleplayer: the chosen country code
        self.picked_at = 0.0
        self.problems = []
        self.state: GameState | None = None
        self.saved: GameState | None = None
        self.layout = None
        self.shown_scores: dict[str, float] = {}
        self.buttons = []
        self.order = [0, 1, 2]            # shown order of the options (shuffled for every question)
        self.mover = None
        self.die_face = 1
        self.timer_left = 0.0
        self.paused = False
        self.record = None
        self.counted = False
        self.score_from = 0.0
        self.confetti = ui.Confetti([])
        self.backdrop = None
        self.clock = 0.0                  # seconds since the start (for the moving landscape)
        self.flip = None                  # (old board, start time): the tiles flip to new events
        self.fx = ui.Particles()          # dust, sparks and coins
        self.counted_at = 0.0
        self.shake = 0.0                  # the screen shakes for a moment after a big loss
        self.canvas = gfx.surface((ui.W, ui.H), alpha=False)
        self.trans_from = None            # the old screen during the pixel wipe
        self.trans_t = 0.0

        try:
            self.content = self.all_content = load_content(self.content_path)
        except ContentError as err:
            self.problems = err.problems
            self.set_scene("error")
            return
        self.layout = BoardLayout(self.content.n_tiles)
        restore(self.save_path)
        restore(self.log_path)
        self.saved = self._load_saved()
        self.set_scene("resume" if self.saved else "title")

    # ----- Small helpers ------------------------------------------------------------

    def set_scene(self, name: str) -> None:
        old = self.scene
        if old and name != old and not (old in BOARD_SCENES and name in BOARD_SCENES) \
                and not getattr(self, "headless", False):
            self.trans_from = self.canvas.copy()          # fade from the last picture to the new screen
            self.trans_t = 0.0
            self.fx.clear()
        self.scene = name
        self.scene_time = 0.0
        self.backdrop = None          # redrawn once for the new screen (see screens._backdrop)
        self.menu_open = False
        self.lock = INPUT_LOCK
        if name in ("resume", "title", "howto", "mode", "country", "sound", "final", "credits"):
            self.audio.music("title")
        elif name in GAME_SCENES:
            self.audio.music(self.turn_team())
        else:
            self.audio.music(None)

    def input_ready(self) -> bool:
        return self.lock <= 0

    def turn_team(self) -> str:
        """The team the board is about: the one that just chose, or whose turn it is."""
        if self.scene in ("reveal", "score") and self.record is not None:
            return self.record.code
        return self.state.current_team

    def in_game(self) -> bool:
        """True on the screens of a running game (board, question, answer)."""
        return self.scene in GAME_SCENES and self.state is not None

    def can_undo_now(self) -> bool:
        return self.scene in ("turn", "reveal", "score") and self.state is not None and self.state.can_undo

    def single(self) -> bool:
        """True while a singleplayer game is on (one country)."""
        return self.state is not None and len(self.state.codes) == 1

    def _load_saved(self) -> GameState | None:
        """The unfinished game in savegame.json (multiplayer or singleplayer), or None."""
        self.saved_content = self.all_content
        state = load_game(self.save_path, self.all_content)
        if state is not None:
            return state
        try:          # a singleplayer save lists just one country
            codes = json.loads(self.save_path.read_text(encoding="utf-8"))["codes"]
        except Exception:
            return None
        if isinstance(codes, list) and len(codes) == 1 and codes[0] in self.all_content.codes:
            self.saved_content = self.all_content.only(codes[0])
            return load_game(self.save_path, self.saved_content)
        return None

    def show_toast(self, message: str) -> None:
        self.toast, self.toast_left = message, TOAST_TIME

    def save(self) -> None:
        if self.state is not None:
            persist(self.state, self.save_path, self.log_path)
            keep(self.save_path)
            keep(self.log_path)

    def hop_position(self) -> tuple[float, float]:
        """Pixel position of the hopping token, with a small arc per hop."""
        m = self.mover
        hop = ui.secs(HOP)
        step = min(len(m["path"]) - 1e-6, self.scene_time / hop)
        index = int(step)
        frac = step - index
        before = m["start"] if index == 0 else m["path"][index - 1]
        a = self.layout.hop_point(before)
        b = self.layout.hop_point(m["path"][index])
        x = a[0] + (b[0] - a[0]) * frac
        y = a[1] + (b[1] - a[1]) * frac - board.HOP_HEIGHT * (4 * frac * (1 - frac))
        return x, y

    def count_value(self) -> int:
        """The reveal number while it counts up."""
        if self.counted:
            return self.record.delta
        t = ui.ease_out(self.scene_time / ui.secs(COUNT_UP))
        return round(self.record.delta * t)

    # ----- Moving between scenes --------------------------------------------------------

    def new_game(self) -> None:
        delete_save(self.save_path)
        if self.player:       # singleplayer: only the chosen country, more rounds
            self.content = self.all_content.only(self.player)
            self.state = GameState(self.content, config.SINGLE_ROUNDS)
        else:
            self.content = self.all_content
            self.state = GameState(self.content, config.ROUNDS)
        self.shown_scores = dict(self.state.scores)
        self.reshuffle()
        self.set_scene("turn")

    def reshuffle(self) -> None:
        """New turn: the events move to new tiles, and the tiles flip over to show it."""
        old = self.state.shuffle_board()
        self.flip = (old, self.clock + 0.25)
        self.save()

    def resume(self) -> None:
        self.content = self.saved_content
        self.state, self.saved = self.saved, None
        self.shown_scores = dict(self.state.scores)
        if self.state.phase == "choose":
            self.open_event()
        elif self.state.phase == "over":
            self.go_final()
        else:
            self.set_scene("turn")

    def start_roll(self, value: int, real_die: bool) -> None:
        code = self.state.current_team
        start = self.state.positions[code]
        path = self.state.roll(value)
        self.save()
        self.mover = {"code": code, "start": start, "path": path, "steps": 0}
        self.die_face = value
        if real_die:
            self.set_scene("moving")
        else:
            self.audio.play("dice")
            self.die_face = random.randint(1, 6)
            self.set_scene("rolling")

    def open_event(self) -> None:
        event = self.state.current_event
        self.board_still = None
        # prepare the answer screen's numbers and coin a little at a time (no hiccup later)
        self.warm_jobs = screens.reveal_texts(self, self.state.current_team, event) if event else []
        count = len(event.options) if event else 3
        self.order = random.sample(range(count), count)    # the answers in a new random order
        self.timer_left = float(config.TIMER_SECONDS)
        self.paused = False
        self.set_scene("event")

    def choose(self, option: int) -> None:
        self.record = self.state.choose(option)
        self.save()
        self.counted = self.record.delta == 0
        if self.record.delta > 0:
            self.audio.play("good")
        elif self.record.delta < 0:
            self.audio.play("bad")
        self.set_scene("reveal")
        if self.counted:
            self.finish_count()

    def finish_count(self) -> None:
        self.counted = True
        self.counted_at = self.scene_time
        delta = self.record.delta
        center = screens.REVEAL_NUMBER
        if delta > 0:          # coins fly out of the number (copper, silver or gold)
            self.fx.burst(center, 10 + 4 * delta, [ui.GOLD], speed=(140, 260), kind=ui.medal_kind(delta),
                          size=(3, 5), life=(1.4, 2.2), gravity=1.0)
            self.fx.burst(center, 30, [ui.WHITE, ui.GOLD_LIGHT, ui.GAIN_LIGHT], speed=(60, 200), up=False,
                          kind="spark", size=(2, 4), life=(0.4, 0.9), gravity=0.2)
        elif delta < 0:        # the screen shakes and red pieces fall off
            self.shake = 0.45
            self.fx.burst(center, 24, [ui.LOSS, ui.LOSS_DARK, ui.INK], speed=(60, 160), up=False,
                          kind="square", size=(2, 4), life=(0.8, 1.4), gravity=1.2)
        if self.record.best:
            self.audio.play("best")
            self.fx.burst((center[0], 206), 26, [ui.GOLD, ui.GOLD_LIGHT, ui.WHITE], speed=(80, 200),
                          kind="spark", size=(2, 4), life=(0.5, 1.0), gravity=0.4)

    def go_score(self) -> None:
        self.score_from = self.shown_scores[self.record.code]
        self.set_scene("score")

    def after_score(self) -> None:
        self.shown_scores = dict(self.state.scores)
        if self.state.phase == "over":
            self.go_final()
        else:
            self.reshuffle()
            self.set_scene("turn")

    def undo(self) -> None:
        if self.state.undo() is None:
            return
        self.save()
        self.shown_scores = dict(self.state.scores)
        self.open_event()

    def go_final(self) -> None:
        if self.state.phase == "over":
            self.state.finish()              # all rounds played
        elif self.state.phase != "finished":
            self.state.end_now()             # E pressed twice
        self.save()
        self.shown_scores = dict(self.state.scores)
        colors = [self.content.country(c).color for c in self.state.winners()]
        self.confetti = ui.Confetti(colors)
        if self.single() and self.state.scores[self.state.codes[0]] <= 0:
            self.audio.play("bad")            # no party for a loss
        else:
            self.confetti.burst((ui.W // 2, 90))
            self.audio.play("win")
        self.set_scene("final")

    def back_to_start(self) -> None:
        """After the credits (or a quit on the web): ready for a new game."""
        self.state = None
        self.player = None
        self.content = self.all_content

    def quit(self) -> None:
        if self.state is not None and self.state.phase != "finished":
            self.save()
        if WEB:      # a web page can't close its own tab: say it's safe to close it
            self.back_to_start()
            self.toast_left = 0.0         # hide "Press Esc again to quit"
            self.set_scene("closed")
            return
        self.running = False

    # ----- Input ---------------------------------------------------------------------

    def handle(self, event) -> None:
        if event.type == pygame.QUIT:
            self.quit()
            return
        if WEB and event.type in (pygame.FINGERDOWN, pygame.MOUSEBUTTONDOWN):
            _note_tap(event)
        if event.type == pygame.FINGERDOWN:
            self.touch = True             # the tap itself arrives as a mouse click
            return
        if event.type not in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            return
        if self.upright:                  # "Turn your phone sideways": a tap hides it for good
            if event.type == pygame.MOUSEBUTTONDOWN:
                self.upright, self.upright_skipped = False, True
                self.lock = INPUT_LOCK
            return
        if self.lock > 0:
            return
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if getattr(event, "touch", False):
                    self.touch = True
                self.tap((event.pos[0] / gfx.S, event.pos[1] / gfx.S))
            return

        key = event.key
        if self.menu_open and key == pygame.K_ESCAPE:
            self.menu_open = False
            return
        if self._global_key(key):
            return
        handler = getattr(self, f"_key_{self.scene}", None)
        if handler is not None:
            handler(key)

    def _global_key(self, key) -> bool:
        """Keys that work on every screen. Returns True if the key was used."""
        if key == pygame.K_ESCAPE:
            if self.scene in ("final", "credits", "error", "crash") or self.esc_left > 0:
                self.quit()
            else:
                self.esc_left = DOUBLE_PRESS
                self.show_toast(TEXT["press_esc_again"])
            return True
        if key == pygame.K_e and self.scene in GAME_SCENES:
            if self.e_left > 0:
                self.e_left = 0
                self.go_final()
            else:
                self.e_left = DOUBLE_PRESS
                self.show_toast(TEXT["press_e_again"])
            return True
        if key == pygame.K_m:
            muted = self.audio.toggle_mute()
            self.show_toast(TEXT["sound_off"] if muted else TEXT["sound_on"])
            return True
        if key == pygame.K_F11:
            self.toggle_fullscreen()
            return True
        if key == pygame.K_h:
            self.show_help = not self.show_help
            return True
        if key == pygame.K_c:
            self.show_card = not self.show_card
            return True
        if key in (pygame.K_u, pygame.K_BACKSPACE):
            if self.scene in ("turn", "reveal", "score") and self.state.can_undo:
                self.undo()
            return True
        return False

    def toggle_fullscreen(self) -> None:
        if self.headless:
            return
        if WEB:
            web_fullscreen()
            return
        try:
            pygame.display.toggle_fullscreen()
            if not pygame.display.is_fullscreen():
                _fit_window(_display_index())
        except pygame.error:
            pass

    # ----- Taps (touch screens) and mouse clicks -------------------------------------------

    def tap(self, pos) -> None:
        """A tap does the same as the matching key."""
        if self.touch and self.scene not in ("error", "crash") and screens.menu_button_hit(pos):
            self.menu_open = not self.menu_open
            self.menu_backdrop = None
            self.end_armed = 0.0
            return
        if self.menu_open:
            self._tap_menu(pos)
            return
        handler = getattr(self, f"_tap_{self.scene}", None)
        if handler is not None:
            handler(pos)
        elif self.scene in TAP_TO_CONTINUE:
            getattr(self, f"_key_{self.scene}")(pygame.K_SPACE)

    def _tap_menu(self, pos) -> None:
        for action, _label, usable, rect in screens.menu_items(self):
            if rect.collidepoint(pos):
                if usable:
                    self._menu_action(action)
                return
        self.menu_open = False            # a tap next to the menu closes it

    def _menu_action(self, action: str) -> None:
        if action == "undo":
            self.menu_open = False
            self.undo()
        elif action == "sound":
            muted = self.audio.toggle_mute()
            self.show_toast(TEXT["sound_off"] if muted else TEXT["sound_on"])
        elif action == "fullscreen":
            self.toggle_fullscreen()
        elif action == "end":
            if self.end_armed > 0:        # second tap: really end the game
                self.menu_open = False
                self.end_armed = 0.0
                self.go_final()
            else:
                self.end_armed = DOUBLE_PRESS
        else:
            self.menu_open = False

    def _tap_resume(self, pos) -> None:
        resume, new = screens.resume_buttons()
        if resume.collidepoint(pos):
            self._key_resume(pygame.K_r)
        elif new.collidepoint(pos):
            self._key_resume(pygame.K_n)

    def _tap_closed(self, pos) -> None:
        self._key_closed(pygame.K_r)

    def _tap_mode(self, pos) -> None:
        for number, panel in enumerate(screens.mode_panels(), start=1):
            if panel.collidepoint(pos):
                self._key_mode(pygame.K_0 + number)

    def _tap_country(self, pos) -> None:
        for number, card in enumerate(screens.country_cards(len(self.all_content.codes)), start=1):
            if card.collidepoint(pos):
                self._key_country(pygame.K_0 + number)

    def _tap_event(self, pos) -> None:
        for i, button in enumerate(self.buttons):
            if button.hit(pos):
                self.choose(self.order[i])
                return

    def _tap_final(self, pos) -> None:
        if WEB and self.download_rect is not None and self.download_rect.inflate(60, 40).collidepoint(pos):
            self._key_final(pygame.K_l)
        else:
            self._key_final(pygame.K_SPACE)

    # ----- Keys per screen ------------------------------------------------------------------

    def _key_resume(self, key) -> None:
        if key == pygame.K_r:
            self.resume()
        elif key == pygame.K_n:
            self.saved = None
            delete_save(self.save_path)
            keep(self.save_path)
            self.set_scene("title")

    def _key_closed(self, key) -> None:
        if key == pygame.K_r:
            self.saved = self._load_saved() if self.all_content else None
            self.set_scene("resume" if self.saved else "title")

    def _key_title(self, key) -> None:
        if key in CONTINUE_KEYS:
            self.set_scene("howto")

    def _key_howto(self, key) -> None:
        if key in CONTINUE_KEYS:
            self.set_scene("mode")

    def _key_mode(self, key) -> None:
        if DIGITS.get(key) == 1:          # singleplayer: choose a country first
            self.player = None
            self.set_scene("country")
        elif DIGITS.get(key) == 2:        # multiplayer: the game as before
            self.player = None
            self.set_scene("sound")

    def _key_country(self, key) -> None:
        codes = self.all_content.codes
        number = DIGITS.get(key, 0)
        if self.player is None and 1 <= number <= len(codes):
            self.player = codes[number - 1]
            self.picked_at = self.scene_time
            self.backdrop = None              # redraw with the chosen card lit up
            self.audio.play("select")
            card = screens.country_cards(len(codes))[number - 1]
            self.fx.burst(card.center, 40, [ui.GOLD, ui.GOLD_LIGHT, ui.WHITE, ui.GAIN_LIGHT], speed=(60, 180),
                          up=False, kind="spark", size=(2, 4), life=(0.4, 0.9), gravity=0.3)

    def _key_sound(self, key) -> None:
        if key in CONTINUE_KEYS:
            self.new_game()

    def _key_turn(self, key) -> None:
        if key in CONTINUE_KEYS:
            self.start_roll(random.randint(1, 6), real_die=False)
        elif DIGITS.get(key, 0) in range(1, 7):
            self.start_roll(DIGITS[key], real_die=True)

    def _key_rolling(self, key) -> None:
        if key in CONTINUE_KEYS:
            self.open_event()

    _key_moving = _key_landed = _key_rolling     # Space skips to the question

    def _key_event(self, key) -> None:
        if DIGITS.get(key, 0) in (1, 2, 3):
            self.choose(self.order[DIGITS[key] - 1])
        elif key == pygame.K_p and config.TIMER_SECONDS > 0:
            self.paused = not self.paused

    def _key_reveal(self, key) -> None:
        if key in CONTINUE_KEYS:
            if self.counted:
                self.go_score()
            else:
                self.finish_count()

    def _key_score(self, key) -> None:
        if key in CONTINUE_KEYS:
            self.after_score()

    def _key_final(self, key) -> None:
        if key == pygame.K_l and WEB:
            if self.log_path.exists() and download(self.log_path):
                self.show_toast(TEXT["log_downloaded"])
            else:
                self.show_toast(TEXT["log_missing"])
        elif key in CONTINUE_KEYS:
            self.set_scene("credits")

    def _key_credits(self, key) -> None:
        if key in CONTINUE_KEYS:
            self.back_to_start()
            self.set_scene("title")

    # ----- Time -------------------------------------------------------------------------

    def update(self, dt: float) -> None:
        self.scene_time += dt
        self.clock += dt
        self.trans_t += dt
        self.shake = max(0.0, self.shake - dt)
        self.fx.update(dt)
        self.lock = max(0.0, self.lock - dt)
        self.toast_left = max(0.0, self.toast_left - dt)
        self.esc_left = max(0.0, self.esc_left - dt)
        self.e_left = max(0.0, self.e_left - dt)
        self.end_armed = max(0.0, self.end_armed - dt)
        if WEB and int(self.scene_time * 2) != int((self.scene_time - dt) * 2):
            self.upright = held_upright() and not self.upright_skipped   # checked twice a second
        self.audio.update(dt)                 # next background song when one ends
        handler = getattr(self, f"_update_{self.scene}", None)
        if handler is not None:
            handler(dt)

    def _update_rolling(self, dt) -> None:
        if self.scene_time >= ui.secs(TUMBLE):
            self.die_face = self.state.last_roll
            x, y = self.layout.middle
            self.fx.burst((x, y), 14, [ui.CREAM, ui.CREAM_DARK, ui.WHITE], speed=(30, 80), kind="square",
                          size=(1, 2), life=(0.3, 0.6), gravity=0.3)
            self.set_scene("moving")
        elif int(self.scene_time / 0.08) != int((self.scene_time - dt) / 0.08):
            self.die_face = random.choice([f for f in range(1, 7) if f != self.die_face])

    def _update_moving(self, dt) -> None:
        hops = int(self.scene_time / ui.secs(HOP))
        if hops > self.mover["steps"] and self.mover["steps"] < len(self.mover["path"]):
            self.mover["steps"] = min(hops, len(self.mover["path"]))
            self.audio.play("step")
            x, y = self.layout.hop_point(self.mover["path"][self.mover["steps"] - 1])
            self.fx.burst((x, y), 8, [ui.CREAM, ui.CREAM_DARK], speed=(20, 60), kind="square", size=(1, 2),
                          life=(0.25, 0.5), gravity=0.2)
        if self.scene_time >= len(self.mover["path"]) * ui.secs(HOP):
            self.set_scene("landed")
            x, y = self.layout.point(self.state.tile)
            self.fx.burst((x, y), 30, [ui.GAIN_LIGHT, ui.GOLD_LIGHT, ui.WHITE], speed=(60, 170), kind="spark",
                          size=(2, 3), life=(0.5, 1.0), gravity=0.5)

    def _update_landed(self, dt) -> None:
        if self.scene_time >= ui.secs(LAND_HOLD):
            self.open_event()

    def _update_event(self, dt) -> None:
        jobs = getattr(self, "warm_jobs", None)
        if jobs and self.scene_time > 0.6:
            screens.warm(jobs.pop())
        if self.paused or self.timer_left <= 0:
            return
        before = self.timer_left
        self.timer_left = max(0.0, before - dt)
        # tick once per second during the last 5 seconds (at 5, 4, 3, 2 and 1 s left)
        for mark in range(1, 6):
            if self.timer_left <= mark < before:
                self.audio.play("tick")

    def _update_reveal(self, dt) -> None:
        if not self.counted and self.scene_time >= ui.secs(COUNT_UP):
            self.finish_count()

    def _update_score(self, dt) -> None:
        t = ui.ease_out(self.scene_time / ui.secs(SCORE_ANIM))
        code = self.record.code
        self.shown_scores[code] = self.score_from + (self.state.scores[code] - self.score_from) * t
        if self.scene_time >= ui.secs(SCORE_ANIM + SCORE_HOLD):
            self.after_score()

    def _update_turn(self, dt) -> None:
        if self.flip is not None:
            since = self.clock - self.flip[1]
            if since >= 0 and since - dt < 0:
                self.audio.play("select")          # the cards turn over
            if since > 1.4:
                self.flip = None

    def _update_country(self, dt) -> None:
        if self.player is not None and self.scene_time - self.picked_at >= ui.secs(PICK_HOLD):
            self.set_scene("sound")

    def final_progress(self) -> float:
        """Singleplayer final screen: the shown percentage while the bar fills."""
        t = ui.ease_in_out(self.scene_time / ui.secs(FINAL_FILL))   # gentle start and finish
        return self.state.scores[self.state.codes[0]] * t

    def _update_final(self, dt) -> None:
        self.confetti.update(dt)

    # ----- Drawing ----------------------------------------------------------------------

    def draw(self, surface) -> None:
        if self.menu_open and self.menu_backdrop is not None:
            surface.blit(self.menu_backdrop, (0, 0))      # the game stays still behind the menu
        else:
            self._draw_scene(surface)
            if self.menu_open:
                # The menu just opened: darken the game behind it once and keep that
                # picture, so phones don't redraw everything 60 times a second (that
                # made the sound crackle in the browser).
                ui.darken(surface, gfx.screen_rect(), 130)
                self.menu_backdrop = surface.copy()
        screens.draw_overlays(surface, self)
        if self.upright:
            screens.draw_rotate(surface, self)

    def _draw_scene(self, surface) -> None:
        """The current screen (into self.canvas), with the screen shake and the pixel wipe."""
        canvas = self.canvas
        canvas.fill(ui.INK)
        if self.scene in BOARD_SCENES:
            screens.draw_board_scene(canvas, self)
        else:
            draw = getattr(screens, f"draw_{self.scene}", None)
            if draw is not None:
                draw(canvas, self)
        if self.shake > 0:
            amount = self.shake * 8 * gfx.S
            surface.fill(ui.INK)
            surface.blit(canvas, (round(random.uniform(-amount, amount)), round(random.uniform(-amount, amount))))
        else:
            surface.blit(canvas, (0, 0))
        if self.trans_from is not None:
            t = self.trans_t / TRANSITION
            if t >= 1:
                self.trans_from = None
            else:
                self.trans_from.set_alpha(round(255 * (1 - ui.ease_in_out(t))))
                surface.blit(self.trans_from, (0, 0))

    # ----- Main loop --------------------------------------------------------------------

    def frame(self, dt: float) -> None:
        """One frame: keys, time, drawing. Never lets an error escape."""
        try:
            for event in pygame.event.get():
                if WEB and event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.FINGERDOWN,
                                          pygame.FINGERUP, pygame.WINDOWFOCUSLOST, pygame.WINDOWLEAVE):
                    _note_event(event)
                self.handle(event)
            dt = min(MAX_DT, dt)
            if dt < 0.05:          # even out small timing jitter, so movement looks steady
                dt = self._dt = 0.5 * dt + 0.5 * getattr(self, "_dt", dt)
            self.update(dt)
            self.draw(self.screen)
            pygame.display.flip()
        except Exception:
            self._crash()

    def run(self) -> None:
        clock = pygame.time.Clock()
        last = time.perf_counter()
        while self.running:
            clock.tick(60)                       # at most 60 frames per second
            now = time.perf_counter()
            self.frame(now - last)
            last = now
        pygame.quit()

    async def run_async(self) -> None:
        """The same loop for the web version: the browser draws the next frame
        when we pause with asyncio.sleep(0), so time is measured, not ticked."""
        last = time.perf_counter()
        frames, work, since = 0, 0.0, last
        while self.running:
            now = time.perf_counter()
            self.frame(now - last)
            last = now
            frames += 1
            work += time.perf_counter() - now
            if now - since >= 2.0:          # a hidden frame-rate note in the page (for testing)
                _note_speed(frames / (now - since), 1000 * work / frames)
                frames, work, since = 0, 0.0, now
            await asyncio.sleep(0)

    def _crash(self) -> None:
        """Last-resort safety net: log the error, save, and show a calm message."""
        try:
            with (ROOT / "error_log.txt").open("a", encoding="utf-8") as f:
                f.write(traceback.format_exc() + "\n")
        except OSError:
            pass
        self.save()
        if self.scene == "crash":       # crashing while showing the crash screen: give up
            self.running = False
            return
        self.set_scene("crash")


def _open_display(windowed: bool) -> pygame.Surface:
    """The high-resolution canvas, scaled smoothly to the screen (letterboxed if needed)."""
    if WEB:      # the web page scales the canvas to the browser window itself
        pygame.display.set_caption(config.GAME_TITLE)
        return pygame.display.set_mode((gfx.p(ui.W), gfx.p(ui.H)))
    fullscreen = config.FULLSCREEN and not windowed
    flags = pygame.SCALED | (pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE)
    index = _display_index()
    pygame.display.set_caption(config.GAME_TITLE)
    try:
        screen = pygame.display.set_mode((gfx.p(ui.W), gfx.p(ui.H)), flags, display=index, vsync=1)
    except pygame.error:
        screen = pygame.display.set_mode((gfx.p(ui.W), gfx.p(ui.H)), flags, display=index)
    if not fullscreen:
        _fit_window(index)
    return screen


def _note_speed(fps: float, ms: float) -> None:
    try:
        import platform
        platform.window.arSpeed = f"{fps:.0f} fps, {ms:.1f} ms per frame"
    except Exception:
        pass


_events: list = []


def _note_event(event) -> None:
    try:
        import platform
        _events.append(f"{pygame.event.event_name(event.type)}{getattr(event, 'pos', '')}")
        del _events[:-10]
        platform.window.arEvents = " | ".join(_events)
    except Exception:
        pass


def _note_tap(event) -> None:
    try:
        import platform
        info = (event.type, getattr(event, "pos", None), getattr(event, "x", None), getattr(event, "y", None),
                getattr(event, "touch", None), pygame.display.get_window_size(), pygame.display.get_surface().get_size())
        platform.window.arTap = str(info)
    except Exception:
        pass


def _display_index() -> int:
    """config.DISPLAY_INDEX, or 0 if that screen isn't connected."""
    try:
        if 0 <= config.DISPLAY_INDEX < pygame.display.get_num_displays():
            return config.DISPLAY_INDEX
    except (pygame.error, TypeError):
        pass
    return 0


def _fit_window(index: int) -> None:
    """Shrink the window (keeping 16:9) if it doesn't fit on the desktop."""
    try:
        desk_w, desk_h = pygame.display.get_desktop_sizes()[index]
        cw, ch = gfx.p(ui.W), gfx.p(ui.H)
        scale = min(1.0, desk_w * 0.9 / cw, desk_h * 0.85 / ch)
        if scale < 1.0:
            window = pygame.Window.from_display_module()
            window.minimum_size = (480, 270)   # SCALED starts with the full canvas as minimum
            window.size = (int(cw * scale), int(ch * scale))
            window.position = pygame.WINDOWPOS_CENTERED
    except Exception:
        pass


def run(windowed: bool = False) -> None:
    """Entry point used by main.py."""
    try:
        app = App(windowed)
    except pygame.error as err:
        print(f"Could not open the game window: {err}")
        return
    app.run()


async def run_web() -> None:
    """Entry point for the web version (see make_web.py)."""
    await App(windowed=True).run_async()
