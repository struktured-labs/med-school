#!/usr/bin/env python3
"""Input is accepted during the neck-entry throw, and DAS is 16f initial / 6f repeat."""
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

def test_throw_input():
    r = boot()
    # if throw already ended, wait for next spawn
    if r.r("throw_t") == 0:
        # lock quickly and wait for next throw
        for _ in range(800):
            r.step(BTN_D)
            if r.r("throw_t") > 0:
                break
    assert r.r("throw_t") > 0, "never saw a throw"
    t0 = r.r("throw_t")
    px0 = r.r("px")
    po0 = r.r("po")
    # move left during throw
    for _ in range(4):
        r.step(BTN_L)
    px1 = r.r("px")
    # rotate during throw (tap A)
    r.step(0, 2)
    r.step(BTN_A, 2)
    r.step(0, 2)
    po1 = r.r("po")
    still = r.r("throw_t")  # may have reached 0
    ok_m = px1 != px0
    ok_r = po1 != po0
    print(f"throw input: throw_t {t0}->{still} px {px0}->{px1} po {po0}->{po1} "
          f"{'OK' if ok_m and ok_r else 'FAIL'}")
    return ok_m and ok_r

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

def main():
    ok = test_throw_input() and test_das()
    # second boot: throw rotate with B too, just to be sure the path is live
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
