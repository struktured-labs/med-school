#!/usr/bin/env python3
"""Input is NOT accepted during the neck-entry throw (throw lock, OG behaviour), and DAS is 16f initial / 6f repeat."""
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_R, BTN_L, BTN_A, BTN_B, BTN_D = 0x01, 0x02, 0x80, 0x40, 0x04

def boot():
    r = Rom(ROM, LAB)
    # 1P, level 11, medium (defaults) 
    r.start_game(11, 1, 0x12, 0x34, mode=0)
    # wait until P1 is in ST_FALL with a throw in progress or just starting
    for _ in range(200):
        if r.r("state") == 1:
            break
        r.step(0)
    return r

def wait_throw():
    r = boot()
    if r.r("throw_t") == 0:
        for _ in range(800):
            r.step(BTN_D)
            if r.r("throw_t") > 0:
                break
    assert r.r("throw_t") > 0, "never saw a throw"
    return r

def landed(r):
    for _ in range(80):
        if r.r("throw_t") == 0 and r.r("state") == 1:
            break
        r.step(0)
    assert r.r("throw_t") == 0

def test_throw_input():
    # Throw lock (Carmelo 2026-12-08, OG behaviour): nothing is accepted while the capsule is thrown
    # into the bottle; it works from the first frame after it lands.
    r = wait_throw()
    t0 = r.r("throw_t")
    for _ in range(6):
        r.step(BTN_A, 1); r.step(0, 1)
    ok_r = r.r("po") == 0 and r.r("px") == 3
    for _ in range(6):
        r.step(BTN_L)
    ok_m = r.r("px") == 3 and r.r("throw_t") > 0
    landed(r)
    r.step(0, 1)
    r.step(BTN_A, 1); r.step(0, 2)
    ok_a = r.r("po") == 3 and r.r("px") == 3 and r.r("py") == 0
    r.step(BTN_L, 1); r.step(0, 2)
    ok_l = r.r("px") == 2 and r.r("po") == 3
    print(f"throw lock: in-flight rotate ignored={ok_r} move ignored={ok_m} (throw_t {t0}); "
          f"after landing rotate ok={ok_a}; move ok={ok_l} (px {r.r('px')}, po {r.r('po')})")
    return ok_r and ok_m and ok_a and ok_l

def test_das():
    r = boot()
    # wait until throw ends so we're in the bottle
    for _ in range(80):
        if r.r("throw_t") == 0 and r.r("state") == 1:
            break
        r.step(0)
    assert r.r("state") == 1 and r.r("throw_t") == 0
    # go to left wall so we have room to DAS right
    for _ in range(10):
        r.step(BTN_L)
    r.step(0, 4)
    px = [r.r("px")]
    r.step(BTN_R, 1)
    px.append(r.r("px"))  # first move on the press frame
    # hold Right, record px each frame
    for i in range(40):
        r.step(BTN_R, 1)
        px.append(r.r("px"))
    # first move should be on the press (index 1) or we already moved
    moves = [i for i in range(1, len(px)) if px[i] != px[i-1]]
    gaps = [moves[i] - moves[i-1] for i in range(1, len(moves))]
    # first gap: 16 frames of hold after the initial press-frame move
    # subsequent: 6
    ok_first = bool(moves) and moves[0] <= 1
    ok_das = len(gaps) >= 2 and gaps[0] == 16 and all(g == 6 for g in gaps[1:])
    print(f"DAS: moves at frames {moves[:8]} gaps={gaps[:6]} first_immediate={ok_first} 16/6={ok_das} "
          f"{'OK' if ok_first and ok_das else 'FAIL'}")
    if not (ok_first and ok_das):
        print(f"  px trace {px[:24]}")
    return ok_first and ok_das

def test_arcs():
    # Follow the actual sprite pairs from NEXT to the neck on both pads.
    for mode in (0, 1, 2):
        r = Rom(ROM, LAB)
        r.start_game(3, 1, 31, 57, mode=mode, level2=3, nocopro=True)
        trace = {}
        for _ in range(300):
            r.step(BTN_A | BTN_L, 1, BTN_B | BTN_R)
            t = r.r("throw_t")
            if not t:
                continue
            trace[t] = r.ram(0x200, 16)
            for i in range(2 if mode else 1):
                prefix = f"P{i+1}::"
                assert r.r(prefix+"px") == 3 and r.r(prefix+"po") == 0
                pair = trace[t][8*i:8*i+8]
                assert pair[0] == pair[4] and pair[7] == pair[3]+8
                if mode:
                    assert pair[3] == 56+128*i, (mode, t, pair)
            if t == 1:
                break
        assert sorted(trace) == list(range(1, 25)), (mode, sorted(trace))
        if not mode:
            xs = [trace[t][3] for t in range(1, 25)]
            assert xs == sorted(xs) and (xs[0], xs[-1]) == (120, 192)
        assert min(pair[0] for pair in trace.values()) == (53 if mode else 30)
    print("OK  All throw frames in solo, VS CPU and two-player play")


def main():
    test_arcs()
    ok = test_throw_input() and test_das()
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
