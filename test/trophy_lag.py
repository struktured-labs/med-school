"""VS trophy shelf lag (Carmelo 2026-12-07): after the match-win counts change, the whole shelf
must show the new cups within 2 frames.

CPU-vs-CPU VS game; the test pokes P1::wins/P2::wins through every transition (including the
3-0 -> 0-3 and 3-2 cases that exposed the old 9-frame lag) and counts the frames until the
shelf pixels show exactly those cups. The frame of the poke is frame 0.
  .venv/bin/python test/trophy_lag.py
"""
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
from pause_commentary import nt, NT0
ROM, LAB = "build/medschool.nes", "build/medschool.labels"
import numpy as np
def banners(game):
    page = nt(game, NT0)
    return [page[i:i+8] for i in (0xA4, 0xB4)]


def check_warning():
    # Both mascots see identical low bottles. Move one germ across
    # each upper warning row. Only that side's center should shake.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 27, 37, mode=2, level2=0, chars=(3, 4))
    game.step(0, 24)
    state = game.nes.save()
    for side in (0, 1):
        for row in (2, 3):
            for col in range(8):
                game.nes.load(state)
                game.w(0x400 + 256*side + 8*row + col, 5)
                samples = set()
                for _ in range(8):
                    game.step()
                    samples.add((game.nes[0x243], game.nes[0x253]))
                expected = {(80, 208)}
                if 2 <= col <= 5:
                    expected.add((80,210) if side else (82,208))
                assert samples == expected, (side, row, col, samples)
    print("PASS mascot shake follows each bottle's own center")


def check_banners():
    for side in (1, 2):
        for wins in (0, 2):
            game = Rom(ROM, LAB)
            game.start_game(6, 1, 27, 37, mode=2, level2=6, nocopro=True, chars=(3, 4))
            game.step(0, 32)
            assert banners(game) == [b" " * 8] * 2
            game.w(game.L[f"P{side}::wins"], wins)
            game.w(game.L[f"P{side}::state"], 5)  # ST_WIN
            game.step(0, 16)
            assert game.r("mstate") == (2 if wins else 1)
            expected = [b"CHAMPION", b"  LOSE  "] if wins else [b"  WIN!  ", b"  LOSE  "]
            if side == 2:
                expected.reverse()
            assert banners(game) == expected, (side, wins, banners(game))
            for n, pose in enumerate((0x18, 0xA8), 1):
                slot = 0x240 + (n-1)*16
                lost = n != side
                assert game.nes[slot+1] == pose + 4*lost
                assert game.nes[slot+2] & 3 == int(lost)
            if not wins:
                game.press(0x10)
                game.step(0, 45)
                assert game.r("mstate") == 0 and banners(game) == [b" " * 8] * 2
    print("PASS round and match banners for either winner")


check_banners()
check_warning()
LIMIT = 2
r = Rom(ROM, LAB); r.start_game(6, 1, 0x12, 0x34, mode=3, level2=6, speed2=1, nocopro=True)
def run(n=1):
    for _ in range(n):
        r.step(0)
run(300)
EXP = {0: [0, 0, 0], 1: [1, 0, 0], 2: [1, 1, 0], 3: [1, 1, 1]}
def shelf():
    f = np.asarray(r.frame).astype(int); out = []
    for x0 in (112, 128):
        row = []
        for y0 in (8, 24, 40):
            blk = f[y0:y0+16, x0:x0+16, :3]
            row.append(1 if ((blk[..., 0] > 200) & (blk[..., 1] > 180) & (blk[..., 2] < 200)).sum() > 40 else 0)
        out.append(sum(row) if row in EXP.values() else -1)
    return out
seq = [(0, 0), (1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (3, 0), (0, 3), (3, 2), (2, 3), (0, 0), (3, 3)]
ok = True; worst = 0
for w1, w2 in seq:
    r.w(r.L["P1::wins"], w1); r.w(r.L["P2::wins"], w2)
    lag = None
    for f in range(30):
        run(1)
        if (r.r("P1::wins"), r.r("P2::wins")) != (w1, w2):
            print(f"wins {w1}-{w2}: game changed the win counts (round ended)"); break
        if shelf() == [w1, w2]:
            lag = f; break
    if lag is None:
        raise AssertionError(f"trophy shelf never reached {w1}-{w2}")
    good = lag <= LIMIT; ok &= good; worst = max(worst, lag)
    print(f"wins {w1}-{w2}: shelf correct after {lag} frame(s) {'OK' if good else 'FAIL'}")
    run(20)
print(f"worst lag {worst} (limit {LIMIT})")
print("PASS  trophy shelf lag" if ok else "FAIL  trophy shelf lag")
sys.exit(0 if ok else 1)
