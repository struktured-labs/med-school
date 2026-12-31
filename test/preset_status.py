"""Watch real HUD updates across locks, incoming junk, pause and retry."""
from training_mode import (Rom, ROM, LAB, BTN_SEL, BTN_START, BTN_A, BTN_LEFT, BTN_DOWN, enter_picker,
                           select_lesson, wait_for_play, on_result)
from puzzle_mode import steer_and_drop
from fellowship import frames
from pause_commentary import nt, NT0


def rows(r):
    return tuple(bytes(r.ram(0x06A8 + i, 9)).decode() for i in (30, 42))


def start(idx):
    r = Rom(ROM, LAB)
    enter_picker(r)
    select_lesson(r, idx)
    r.step(0, 12)
    return r


def main():
    for idx, label in ((16, b"EMPTY"), (24, b"1L/DROP"), (25, b"2L/DROP"), (26, b"2X/DROP"), (56, b"PULSE")):
        panel = nt(start(idx), NT0)
        assert panel[18*32+2:18*32+2+len(label)] == label, panel[18*32:19*32]

    for idx, label, move in ((24, "DROPS", (1,1)), (25, "SENDS", (0,2)),
                             (26, "RELAY", (0,0))):
        r = start(idx)
        assert rows(r) == ("LEFT    3", label+" 0/3"), rows(r)
        steer_and_drop(r, *move)
        r.step(0, 8)
        assert rows(r) == ("LEFT    2", label+" 1/3"), rows(r)
        r.press(BTN_SEL, hold=2, gap=10)
        wait_for_play(r)
        r.step(0, 8)
        assert rows(r) == ("LEFT    3", label+" 0/3"), rows(r)

    for idx, move, first, last in (
        (16,(1,0),"CELLS  12","CELLS  06"),
        (80,(0,1),"NO CLEARS","CLEAR NOW"),
    ):
        r = start(idx)
        assert rows(r) == ("LEFT    2",first)
        steer_and_drop(r,*move)
        r.step(0,10)
        assert rows(r) == ("LEFT    1",last), rows(r)
        assert nt(r,NT0)[22*32+1:22*32+10] == last.encode()
        r.press(BTN_SEL,hold=2,gap=12)
        wait_for_play(r)
        r.step(0,8)
        assert rows(r) == ("LEFT    2",first)

    # The tall opener locks high and starts popping within 100 frames.
    # Rescanning on the pop frame used to cost an extra display frame.
    r = start(79)
    assert rows(r) == ("LEFT    5","CELLS  42")
    begin = frames(r)
    r.step(0,100)
    assert frames(r) - begin == 100 and r.nes[0x7817] == 1
    assert rows(r) == ("LEFT    4","CELLS  30")

    # The adjacent yellow tower is outside the neck. Clearing both tall
    # stacks empties its three occupied cells while the last germ remains.
    r = start(14)
    assert nt(r,NT0)[18*32+2:18*32+10] == b"NECK 2X4"
    assert rows(r) == ("LEFT    2", "BLOCKED 3"), rows(r)
    steer_and_drop(r, 2, 2)
    r.step(0, 8)
    assert r.r("P1::score") > 0
    assert r.r("P1::vcount") == 1 and rows(r) == ("LEFT    1", "BLOCKED 0"), rows(r)
    r.press(BTN_SEL, hold=2, gap=10)
    wait_for_play(r)
    r.step(0, 8)
    assert rows(r) == ("LEFT    2", "BLOCKED 3")
    assert r.ram(r.L["P1::score"],3) == [0,0,0]

    # The target follows the turn even after a mistimed cascade.
    for x, hits in ((0, 1), (6, 0)):
        r = start(56)
        assert rows(r) == ("LEFT    2", "1X OK 0/2")
        steer_and_drop(r, x, 0)
        r.step(0, 8)
        assert rows(r) == ("LEFT    1", f"2X OK {hits}/2"), rows(r)

    # Follow the two waves before the result card replaces the game.
    r = start(6)
    for _ in range(60):
        if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
            break
        r.step()
    for button in (BTN_A, BTN_A, BTN_LEFT, BTN_LEFT, BTN_LEFT):
        r.press(button, hold=1, gap=1)
    changes = []
    for _ in range(320):
        if on_result(r):
            break
        line = rows(r)[1]
        if not changes or changes[-1] != line:
            changes.append(line)
        r.step(BTN_DOWN)
    assert changes == ["CHAIN 0/2", "CHAIN 1/2", "CHAIN 2/2"], changes
    assert on_result(r) and r.nes[0x781E] == 1

    # At the old byte rollover a retry incorrectly became a fresh S.
    r = start(24)
    r.w(0x781D, 255)
    r.press(BTN_SEL, hold=2, gap=10)
    wait_for_play(r)
    for move in ((1,1), (4,2), (6,1)):
        steer_and_drop(r, *move)
    r.step(0, 12)
    assert on_result(r) and r.nes[0x781F] == 4 and r.nes[0x7829] == 2

    r = start(28)
    steer_and_drop(r, 2, 0)
    r.step(0, 25)
    assert r.r("P1::state") == 4 and rows(r)[0] == "LEFT    0", rows(r)
    for _ in range(350):
        if on_result(r):
            break
        r.step()
    assert r.nes[0x781E] == 1

    r = start(18)
    # Sample several tenths, including the zero clamp.
    for target in (22, 82, 144, 242):
        for _ in range(120):
            if frames(r) >= target:
                break
            assert r.r("mode") == 2, (target,frames(r))
            r.step()
        assert frames(r) >= target
        ticks = max(0, 40 - frames(r)//6)
        assert rows(r)[1] == f"TIME {ticks//10}.{ticks%10}S", (frames(r), rows(r))
        if target == 82:
            r.press(BTN_START)
            assert r.r("paused")
            frozen = frames(r)
            r.step(0, 70)
            assert frames(r) == frozen
            r.press(BTN_START)
    print("PASS live locks, retry, volley at zero, timer and pause")


if __name__ == "__main__":
    main()
