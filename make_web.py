"""Build the web version of the game into the docs/ folder.

    python make_web.py

1. Checks content.xlsx (stops if it has problems) and saves it as content.json,
   because the browser can't read Excel files.
2. Copies only what the game needs into build_web/africa-rising/, and turns
   .mp3/.wav music and sounds into .ogg there (browsers need .ogg; your own
   files in assets/ are left as they are).
3. Packs it with pygbag into docs/: index.html plus the game file. Publish
   docs/ (for example with GitHub Pages) and share the link.
4. Puts the music in docs/music/ and the sounds in docs/sounds/, outside the
   game file. The page plays them with the browser's own audio player
   (MUSIC_PLAYER below), which keeps running smoothly even when the game is
   busy for a moment, and the game starts sooner because it doesn't have to
   download the music first.

Needs: python -m pip install pygbag soundfile

Run it again after every change to the game or to content.xlsx.
"""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import config
from game.content import ContentError, load_content

ROOT = Path(__file__).resolve().parent
STAGE = ROOT / "build_web" / "africa-rising"
DOCS = ROOT / "docs"
CONVERT_TO_OGG = (".mp3", ".wav", ".aiff")   # pygbag refuses these formats
MUSIC_OUT = ROOT / "build_web" / "music"
SOUNDS_OUT = ROOT / "build_web" / "sounds"

# The page's music player (game/audio.py calls it in the web version). The song
# is decoded and mixed by the browser, not by the game, so a busy frame can't
# make it stutter. A Web Audio gain node sets the volume and the fades (phones
# ignore the volume of a plain audio element). Browsers only allow sound after a
# click or a key, so the first one starts it.
MUSIC_PLAYER = """
<script>
window.arMusic = (function () {
    var el = new Audio(), ctx = null, gain = null, want = false, level = 1, token = 0;
    var sounds = SOUND_FILES, buffers = {};
    el.preload = "auto";
    function setup() {
        if (ctx) return;
        try {
            var AC = window.AudioContext || window.webkitAudioContext;
            ctx = new AC();
            gain = ctx.createGain();
            gain.gain.value = 0;
            ctx.createMediaElementSource(el).connect(gain);
            gain.connect(ctx.destination);
        } catch (e) { ctx = null; gain = null; return; }
        Object.keys(sounds).forEach(function (name) {
            fetch(sounds[name]).then(function (r) { return r.arrayBuffer(); }).then(function (data) {
                ctx.decodeAudioData(data, function (buffer) { buffers[name] = buffer; }, function () {});
            }).catch(function () {});
        });
    }
    function ramp(to, ms) {
        if (gain) {
            var now = ctx.currentTime, g = gain.gain;
            g.cancelScheduledValues(now);
            g.setValueAtTime(g.value, now);
            g.linearRampToValueAtTime(to, now + Math.max(0.01, ms / 1000));
        } else {
            el.volume = Math.max(0, Math.min(1, to));
        }
    }
    function start() {
        if (!want) return;
        setup();
        if (ctx && ctx.state !== "running") ctx.resume().catch(function () {});
        if (el.paused) el.play().catch(function () {});
    }
    ["pointerdown", "touchend", "mousedown", "keydown"].forEach(function (type) {
        document.addEventListener(type, start, true);
    });
    document.addEventListener("visibilitychange", function () {
        if (document.hidden) { el.pause(); if (ctx) ctx.suspend().catch(function () {}); }
        else start();
    });
    return {
        play: function (url, loop, volume, fadeMs) {
            token++; want = true; level = volume;
            setup();
            ramp(0, 1);
            el.src = url; el.loop = !!loop;
            start();
            ramp(level, fadeMs);
        },
        stop: function (fadeMs) {
            var mine = ++token; want = false;
            ramp(0, fadeMs);
            setTimeout(function () { if (mine === token) el.pause(); }, fadeMs + 50);
        },
        volume: function (volume) { level = volume; ramp(volume, 60); },
        sfx: function (name, volume) {
            setup();
            var buffer = buffers[name];
            if (!ctx || !buffer || ctx.state !== "running") return;
            var source = ctx.createBufferSource(), g = ctx.createGain();
            source.buffer = buffer; g.gain.value = volume;
            source.connect(g); g.connect(ctx.destination);
            source.start();
        },
        busy: function () { return (want && !el.ended) ? 1 : 0; },
        position: function () { return el.paused ? -1 : el.currentTime; }
    };
})();
</script>
"""

WEB_MAIN = '''"""Web entry point (written by make_web.py)."""
import asyncio
import pygame  # pygbag loads the packages it sees imported here, so pygame must be named

from game.app import run_web

asyncio.run(run_web())
'''


def main() -> int:
    try:
        content = load_content(ROOT / config.CONTENT_FILE)
    except ContentError as err:
        print(f"content.xlsx has {len(err.problems)} problem(s). Run python main.py --check and fix them first.")
        return 1

    print("Copying the game files...")
    shutil.rmtree(STAGE.parent, ignore_errors=True)
    STAGE.mkdir(parents=True)
    shutil.copy2(ROOT / "config.py", STAGE)
    shutil.copytree(ROOT / "game", STAGE / "game", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "assets", STAGE / "assets", ignore=shutil.ignore_patterns("*.txt"))
    (STAGE / "content.json").write_text(json.dumps(content.to_json(), ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    (STAGE / "main.py").write_text(WEB_MAIN, encoding="utf-8")
    if not convert_audio(STAGE / "assets"):
        return 1
    take_out_music(STAGE / "assets" / "music")
    sound_files = take_out_sounds(STAGE / "assets" / "sounds")

    print("Packing with pygbag (the first time this downloads its web template)...")
    done = subprocess.run([sys.executable, "-m", "pygbag", "--build", "--title", config.GAME_TITLE,
                           str(STAGE)])
    built = STAGE / "build" / "web"
    if done.returncode != 0 or not (built / "index.html").exists():
        print("pygbag failed; see the messages above.")
        return 1

    shutil.rmtree(DOCS, ignore_errors=True)
    shutil.copytree(built, DOCS)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")   # GitHub Pages: serve files as they are
    for out in (MUSIC_OUT, SOUNDS_OUT):
        if out.exists():
            shutil.copytree(out, DOCS / out.name)
    add_version(DOCS, STAGE.name, sound_files)
    print(f"Done: the web version is in {DOCS}")
    return 0


def add_version(folder: Path, name: str, sound_files: dict) -> None:
    """Make index.html ask for the game file as name.tar.gz?v=<fingerprint>.

    Browsers keep downloaded files for a while, so after an update they could
    keep playing the old game. A new fingerprint for every build means a
    reload always fetches the new game file.
    """
    archive = folder / f"{name}.tar.gz"
    version = hashlib.sha1(archive.read_bytes()).hexdigest()[:10]
    page = folder / "index.html"
    html = page.read_text(encoding="utf-8")
    for file in (f"{name}.tar.gz", f"{name}.apk"):
        html = html.replace(f'"{file}"', f'"{file}?v={version}"')
    player = MUSIC_PLAYER.replace("SOUND_FILES", json.dumps(sound_files))
    html = html.replace("</head>", player + "</head>", 1)
    page.write_text(html, encoding="utf-8")


def take_out_music(folder: Path) -> None:
    """Move the music out of the game file into build_web/music/ (it goes to docs/music/).

    An empty stand-in with the same name stays behind, so the game still sees
    which songs there are. It holds a short fingerprint of the song, which the
    game adds to the address so browsers fetch a changed song again.
    """
    if not folder.exists():
        return
    MUSIC_OUT.mkdir(parents=True, exist_ok=True)
    for song in folder.iterdir():
        if song.is_file() and song.suffix.lower() == ".ogg":
            data = song.read_bytes()
            (MUSIC_OUT / song.name).write_bytes(data)
            song.write_text(hashlib.sha1(data).hexdigest()[:10], encoding="utf-8")


def take_out_sounds(folder: Path) -> dict:
    """Put the sounds in build_web/sounds/ (they go to docs/sounds/) for the page's player.

    Missing sounds get the game's simple placeholder beeps, made here once
    instead of in the browser at every start. Returns {name: address}.
    """
    from game import audio
    SOUNDS_OUT.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in audio.SOUND_NAMES:
        own = audio._find(folder, name, (".ogg",)) if folder.exists() else None
        data = own.read_bytes() if own is not None else audio._wav_bytes(audio._placeholder(name)).getvalue()
        file = f"{name}{own.suffix.lower() if own is not None else '.wav'}"
        (SOUNDS_OUT / file).write_bytes(data)
        files[name] = f"sounds/{file}?v={hashlib.sha1(data).hexdigest()[:10]}"
    if folder.exists():
        shutil.rmtree(folder)             # the game file doesn't need them any more
    folder.mkdir(parents=True)
    return files


def convert_audio(folder: Path) -> bool:
    """Turn every .mp3/.wav/.aiff under `folder` into .ogg (in the build copy only)."""
    files = [p for p in folder.rglob("*") if p.suffix.lower() in CONVERT_TO_OGG]
    if not files:
        return True
    try:
        import soundfile
    except ImportError:
        print("Music or sounds need converting to .ogg for the browser. Run this once, then try again:")
        print("    python -m pip install soundfile")
        return False
    for src in files:
        out = src.with_suffix(".ogg")
        if not out.exists():
            print(f"Converting {src.relative_to(folder)} to .ogg for the browser...")
            with soundfile.SoundFile(src) as f_in, soundfile.SoundFile(
                    out, "w", samplerate=f_in.samplerate, channels=f_in.channels,
                    format="OGG", subtype="VORBIS", compression_level=0.65) as f_out:   # ~125 kbit/s
                for block in f_in.blocks(blocksize=8192, dtype="float32"):   # small blocks: large ones crash
                    f_out.write(block)
        src.unlink()
    return True


if __name__ == "__main__":
    sys.exit(main())
