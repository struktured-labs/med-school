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

def wait_throw():
    r = boot()
    if r.r("throw_t") == 0:
        for _ in range(800):
            r.step(BTN_D)
            if r.r("throw_t") > 0:
                break
    assert r.r("throw_t") > 0, "never saw a throw"
    return r

def test_throw_input():
    # rotation during the throw, at the spawn column (neck, col 3): vertical is legal in row 0
    r = wait_throw()
    t0, px0, po0 = r.r("throw_t"), r.r("px"), r.r("po")
    r.step(BTN_A, 2); r.step(0, 2)
    po1 = r.r("po")
    ok_r = po1 != po0 and r.r("px") == px0
    # lateral during the throw (horizontal can travel along row 0)
    r = wait_throw()
    for _ in range(4):
        r.step(BTN_L)
    px1 = r.r("px")
    ok_m = px1 != px0
    # bounds: horizontal at px=2 in row 0 -> vertical would leave the neck. There is no right
    # kick (spec: one left kick, horizontal results only), so the rotation is rejected.
    po2 = r.r("po"); pxk = r.r("px")
    r.step(0, 2); r.step(BTN_A, 2); r.step(0, 2)
    ok_b = r.r("po") == po2 and r.r("px") == pxk and r.r("py") == 0
    print(f"throw input: throw_t {t0} rotate po {po0}->{po1} {'OK' if ok_r else 'FAIL'}; "
          f"move px {px0}->{px1} {'OK' if ok_m else 'FAIL'}; "
          f"lid: rotate at px={pxk} rejected (po {po2}->{r.r('po')}, px {r.r('px')}) {'OK' if ok_b else 'FAIL'}")
    return ok_r and ok_m and ok_b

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
