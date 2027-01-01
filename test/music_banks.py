"""Compare actual MMC1 playback with a flat link of the same score.

Use a menu session to avoid round transitions. Compare the decoded note and
repeat counters on every channel, including during SFX and across a loop.
"""
from pathlib import Path
import subprocess
import tempfile

from emu import Rom


def reference(directory, song):
    obj, rom, labels = [directory / ("stub." + ext) for ext in ("o", "nes", "labels")]
    subprocess.run(["ca65", "-D", f"SONG={song}", "music/test/stub.s", "-o", obj], check=True)
    subprocess.run(["ld65", "-C", "music/test/nrom.cfg", obj, "build/audio.o",
                    "-o", rom, "-Ln", labels], check=True)
    return Rom(str(rom), str(labels))


def state(r):
    return tuple(r.r(name, ch) for name in ("famistudio_chn_note", "famistudio_chn_repeat")
                 for ch in range(5))


def check(directory):
    game = Rom("build/medschool.nes", "build/medschool.labels")
    game.step(n=35)
    game.press(0x10)
    game.step(n=40)
    for song in (10, 11, 12, 13, 14, 15, 0, 1, 6):
        ref = reference(directory, song)
        # Power-on phase varies. The second sequencer tick is unambiguous.
        for _ in range(10):
            ref.step()
            if ref.r("famistudio_tempo_env_counter") == 2:
                break
        assert ref.r("famistudio_tempo_env_counter") == 2
        game.w(game.L["song_req"], 0x80 | song)
        game.step(n=2)
        for frame in range(3700 if song >= 10 else 200):
            assert game.r("song_cur") == song, (song, frame)
            assert state(game) == state(ref), (song, frame, state(game), state(ref))
            if frame % 241 == 12:
                game.w(game.L["sfx_q"], 1 << ((frame // 241) % 8))
            game.step()
            ref.step()
        print("PASS banked playback", song)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as temp:
        check(Path(temp))
