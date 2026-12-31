"""Controller-only skill path selection, recovery, advancement and exit."""
from training_mode import (Rom, ROM, LAB, BTN_DOWN, BTN_UP, BTN_A, BTN_B, BTN_SEL,
                           BTN_RIGHT, BTN_LEFT, BTN_START, active_slot_base,
                           enter_picker, wait_for_play)
from fellowship import attempt
from pause_commentary import nt, NT0


def tap(r,btn):
    r.press(btn,hold=2,gap=12)
    return nt(r,NT0)


def main():
    r = Rom(ROM,LAB)
    enter_picker(r)
    saved = r.ram(0x6000,0x1800)
    # Jump from the end of Finals to the start, study and exit. The
    # ordinary coach must no longer advance along this path.
    tap(r,BTN_UP)
    assert b"SEL: 5 DRILLS" in tap(r,BTN_A)
    card = tap(r,BTN_SEL)
    assert b"PATH 1/5" in card and b"LEVEL FIRST" in card
    tap(r,BTN_RIGHT)
    assert tap(r,BTN_LEFT) == card
    tap(r,BTN_B)
    assert r.nes[0x7820] == 0
    assert b"SEL: 5 DRILLS" in tap(r,BTN_A)
    tap(r,BTN_B)
    assert saved == r.ram(0x6000,0x1800)

    # Lesson 53 belongs with the opening tuck, not the other
    # Endurance drills. The next card after a clear should be 13.
    for _ in range(6):
        tap(r,BTN_SEL)
    for _ in range(4):
        tap(r,BTN_DOWN)
    assert b"HIDDEN WINGS" in tap(r,BTN_A)
    assert b"ROTATION & TUCKS" in tap(r,BTN_SEL)
    tap(r,BTN_A)
    wait_for_play(r)
    attempt(r,[(3,0,4)])
    r.step(0,14)
    assert r.nes[0x781E] == 1
    card = tap(r,BTN_A)
    assert b"PATH 2/5\x8220" in card and b"UNDER THE LIP" in card
    tap(r,BTN_B)

    # Start Foundations from lesson 6, fail a middle drill, retry
    # exactly that one and finish. Every grade stays with its lesson.
    for _ in range(7):
        tap(r,BTN_UP)
    assert b"JUNK CAPSULE PARK" in tap(r,BTN_A)
    card = tap(r,BTN_SEL)
    moves = [[(2,0),(7,1)],[(3,0),(3,0)],[(3,0)],[(6,1)],[(0,0),(4,1)]]
    for step,(idx,route) in enumerate(zip([0,2,3,4,5],moves),1):
        assert r.ram(0x7811,2) == [2,idx]
        assert f"PATH {step}/5".encode() in card
        if step < 5:
            dest = [3,4,5,6][step-1]
            assert f"PATH {step}/5".encode()+bytes([0x82])+f"{dest:02}".encode() in card
        else:
            assert b"PATH 5/5 " in card
        tap(r,BTN_START)
        wait_for_play(r)
        if idx == 3:
            attempt(r,[(3,1)])
            r.step(0,14)
            assert r.nes[0x781E] == 2 and r.nes[0x7820] == step
            tap(r,BTN_SEL)
            wait_for_play(r)
        attempt(r,route)
        r.step(0,14)
        assert r.nes[0x781E] == 1 and r.nes[0x7820] == step
        if step == 5:
            assert b"A/START: END PATH" in nt(r,NT0)
        card = tap(r,BTN_A)
    assert r.ram(0x7811,2) == [1,5] and r.nes[0x7820] == 0
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    assert r.ram(base+0x15,2) == [6,17]
    assert r.ram(base+0x80,24)[1::4] == [5,5,5,4,5,5]
    print("PASS Finals, Tucks, Foundations, retry, exit and six saved grades")


if __name__ == "__main__":
    main()
