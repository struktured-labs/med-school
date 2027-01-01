"""Drive consecutive title previews on a stock cart with both built-in CPUs."""
from itertools import combinations

import numpy as np

from emu import Rom
from pause_commentary import nt, NT0

PLAYERS = ("P1::", "P2::")


def wait_mode(r, target, timeout):
    for f in range(timeout):
        if r.r("mode") == target:
            return f
        r.step()
    raise AssertionError((target, r.r("mode"), r.r("attract")))


def check_parade(r):
    # Follow the lead sprite of each mascot for a full trip across
    # the screen. The old eight-bit clock jumped back at pixel 127.
    seen = [set() for _ in range(5)]
    last = None
    hops = []
    frames = 512
    for tick in range(frames):
        sprites = r.ram(0x240,80)
        x = sprites[3::16]
        if last is not None:
            assert all((a-b)%256 <= 1 for a,b in zip(x,last)), (tick,last,x)
        for i,pos in enumerate(x):
            seen[i].add(pos)
        last = x
        airborne = [i for i,y in enumerate(sprites[::16]) if y < 183]
        assert len(airborne) == 1, (tick,airborne)
        if not hops or hops[-1][0] != airborne[0]:
            hops.append((airborne[0],tick))
        r.step()
    assert all(len(xs) == 256 for xs in seen)
    for (a,t),(b,u) in zip(hops,hops[1:]):
        assert b == (a+1)%5 and (t == 0 or u-t == 16), hops
    return frames


def check_final_start(r):
    # No input must still launch the preview on schedule after restore.
    boot = r.nes.save()
    pair = r.r("show_pair")
    r.w(r.L["title_idle"], 253)
    r.w(r.L["title_idle"] + 1, 3)
    r.step()
    prompt = r.frame[152:160, 80:168].copy()
    assert np.any(prompt != prompt[0, 0])
    for tick in range(2):
        r.step()
        assert np.array_equal(prompt, r.frame[152:160, 80:168])
        visible = r.nes.save()
        for port in (1, 2):
            r.nes.load(visible)
            r.step(16 if port == 1 else 0, 1, 16 if port == 2 else 0)
            r.step(0, 40)
            assert r.r("mode") == 1, (tick, port)
            assert not r.r("attract") and r.r("show_pair") == pair
        r.nes.load(visible)
    r.nes.load(boot)
    print("PASS final title START before preview on both ports")


def main():
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.step(0, 40)
    assert r.r("mode") == 0
    r.w(r.L["copro_ok"], 0)
    check_final_start(r)
    settings = r.ram(0x300, 16) + r.ram(0x3E0, 3)
    saves = r.ram(0x6000, 0x1800)
    pairs, layouts, queues = set(), set(), set()
    for run in range(11):
        if run >= 2:
            # Skip most of the title wait after exercising two natural cycles.
            r.w(r.L["title_idle"], 250)
            r.w(r.L["title_idle"] + 1, 3)
        elapsed = check_parade(r) if run == 0 else 0
        delay = elapsed + wait_mode(r, 2, 1200)
        if run < 2:
            assert 960 <= delay < 1100, delay
        r.step(0, 15)
        assert r.r("attract") == 1 and r.r("game_mode") == 3
        assert all(r.r(side+"cpu") == 1 for side in PLAYERS)
        screen = nt(r, NT0)
        assert screen[36:44] == b"1P   CPU" and screen[52:60] == b"2P   CPU"
        assert r.r("song_cur") == 3
        pair = tuple(sorted(r.r(side+"avatar") for side in PLAYERS))
        if run < 10:
            assert pair not in pairs and pair[0] < pair[1] < 5, pair
            pairs.add(pair)
        for address in (0x400, 0x500):
            layout = bytes(r.ram(address, 128))
            assert any(layout) and layout not in layouts
            layouts.add(layout)
        queue = bytes(r.ram(0x310, 128))
        assert queue not in queues
        queues.add(queue)
        if run < 2:
            # Let the CPUs pick and execute live plans. Both should make
            # progress on their independent boards before the preview ends.
            germs = [r.r(side+"vcount") for side in PLAYERS]
            plans = [set(), set()]
            for elapsed in range(1800):
                if r.r("mode") == 0:
                    break
                for i, side in enumerate(PLAYERS):
                    if r.r(side+"ai_have") == 2:
                        plans[i].add(r.r(side+"pidx"))
                r.step()
            assert 900 <= elapsed < 1799, elapsed
            for i, side in enumerate(PLAYERS):
                assert len(plans[i]) >= 4, plans
                assert r.r(side+"vcount") < germs[i], (side, germs)
        else:
            # START on either port must exit and a held press must not
            # fall through into the menu.
            r.step(0 if run % 2 else 16, 12, 16 if run % 2 else 0)
            assert r.r("mode") == 0
        r.step(0, 12)
        assert r.r("attract") == 0 and r.r("song_cur") == 3
        assert r.ram(0x300, 16) + r.ram(0x3E0, 3) == settings
        assert r.ram(0x6000, 0x1800) == saves
    assert pairs == set(combinations(range(5), 2))
    r.press(16, gap=16)
    assert r.r("mode") == 1
    print("PASS live previews, all ten pairings, fresh boards and both START buttons")


if __name__ == "__main__":
    main()
