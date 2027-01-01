"""Race an existing clear with the same inputs, then beat it on retry."""
from training_mode import (Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_START, active_slot_base,
                           back_to_picker, retry_from_result, wait_for_play, enter_picker)
from pause_commentary import nt, NT0, pause
from fellowship import attempt, frames, old_profile
from mmc1_sram import verify_slot

MOVES = [(2,0), (7,1)]


def check_live_clock(r, stamp):
    state = r.nes.save()
    # The last completed tick is on screen. Exercise every hundredth
    # rounding case, the 255/256 carry and running past the target.
    r.step(0, 12)
    for _ in range(300):
        before = frames(r)
        r.step()
        assert frames(r) == before+1
        page = nt(r,NT0)
        assert page[449:457] == f" {before/60:05.2f}S ".encode(), before
    pause(r)
    r.step(0, 60)
    pause(r)
    assert frames(r) == before+1
    page = nt(r,NT0)
    assert page[449:457] == f" {(before+1)/60:05.2f}S ".encode()
    for row, text in ((13,b"TIME "), (16,b"BEST "), (17,stamp), (19,b"PAR 2")):
        assert page[row*32+2:row*32+2+len(text)] == text
    assert page[641:650] == b"LEFT    2"
    r.nes.load(state)


def best(r):
    return int.from_bytes(r.ram(active_slot_base(r)+0x280, 2), "little")


def revised_drill(idx, name, moves, clock):
    from mmc1_sram import SLOT_A, write_sram, slot_crc_python
    from training_mode import BTN_DOWN, BTN_UP
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    if idx >= 16:
        drops = {16:2, 17:2, 18:2, 20:2, 21:2, 25:3, 26:3, 32:1, 33:2, 40:1, 41:1, 42:2, 44:2, 45:1, 48:5, 49:5, 66:2, 80:1, 81:2, 82:4, 83:2}[idx]
        grade = 0x1C0+4*(idx-16) if idx < 64 else 0x380+4*(idx-64)
        mirror_time = 0x680+2*idx
        write_sram(r,SLOT_A+grade,bytes([1,5,drops,3]))
        write_sram(r,SLOT_A+0x15,bytes([17,51]))
        write_sram(r,SLOT_A+grade+0x400,bytes([1,4,drops,2]))
        write_sram(r,SLOT_A+0x415,bytes([1,2]))
        write_sram(r,SLOT_A+mirror_time,bytes([47,0]))
    # Keep the old clock intact without using it as a target on a new board.
    original = 0x280+2*idx
    old = (40 if idx >= 12 else 88).to_bytes(2, "little")
    write_sram(r,SLOT_A+original,old)
    write_sram(r,SLOT_A+10,slot_crc_python(r,SLOT_A).to_bytes(2,"little"))
    for visit in range(2):
        enter_picker(r)
        for _ in range(85-idx if idx >= 32 else idx):
            r.press(BTN_UP if idx >= 32 else BTN_DOWN,gap=9)
        expected = f"BEST {time/60:05.2f}S".encode() if visit else b" "*11
        assert nt(r,NT0)[4*32+10:4*32+21] == expected, (idx, visit)
        r.press(BTN_A,gap=12)
        card = nt(r,NT0)
        assert name in card and b"\xf4 3/3" in card
        if idx >= 16:
            r.press(BTN_UP,gap=14)
            study = nt(r,NT0)
            assert study[88:94] == b"MIRROR" and study[825:830] == b"A 2/3" and b"DOWN: RACE" not in study
            r.press(BTN_LEFT,gap=12)
            mirror = nt(r,NT0)
            assert b"A 2/3" in mirror[22*32:23*32] and b"LEFT: RACE" not in mirror
            # Return to the ordinary board before replaying the old route.
            r.press(BTN_UP,gap=14)
            r.press(BTN_LEFT,gap=14)
            assert nt(r,NT0) == card, (idx,visit)
        if visit:
            assert b"LEFT: RACE" in card
            assert f"BEST {time/60:05.2f}S".encode() in card
            break
        assert b"LEFT: RACE" not in card
        r.press(BTN_A,gap=9)
        wait_for_play(r)
        attempt(r,moves,delay=16)
        r.step(0,14)
        time = frames(r)
        assert time > int.from_bytes(old, "little") and b"NEW BEST" in nt(r,NT0)
        r.nes.reset()
    base = active_slot_base(r)
    verify_slot(r,base,8)
    if idx >= 16:
        assert r.ram(base+grade,4) == [1,5,drops,3]
        assert r.ram(base+0x15,2) == [17,51]
        assert r.ram(base+mirror_time,2) == [47,0]
        assert r.ram(base+grade+0x400,4) == [1,4,drops,2]
        assert r.ram(base+clock+0x400,2) == [0,0]
    assert bytes(r.ram(base+original,2)) == old
    assert bytes(r.ram(base+clock,2)) == time.to_bytes(2,"little")
    assert bytes(r.ram(base+0x80,64)) == profile[0x80:0xC0]


def check_gain(r, previous):
    # Subtract before rounding. The tutor begins at column 26.
    now = frames(r)
    expected = f"WAS {previous/60:05.2f}S SAVED {(previous-now)/60:05.2f}S".encode()
    actual = nt(r,NT0)[9*32+3:9*32+28]
    assert actual == expected+b"  ", (actual,expected)


def ordinary_record():
    from mmc1_sram import SLOT_A, write_sram, slot_crc_python
    from training_mode import BTN_RIGHT
    # Find the natural clear time, then repeat it from two valid saves.
    for extra in (0,1,257):
        r = Rom(ROM,LAB)
        old_profile(r)
        if extra:
            previous = baseline+extra
            write_sram(r,SLOT_A+0x280,previous.to_bytes(2,"little"))
            write_sram(r,SLOT_A+10,slot_crc_python(r,SLOT_A).to_bytes(2,"little"))
        enter_picker(r)
        r.press(BTN_A,gap=12)
        r.press(BTN_START,gap=9)
        wait_for_play(r)
        attempt(r,MOVES)
        r.step(0,12)
        assert best(r) == frames(r) and b"NEW BEST" in nt(r,NT0)
        if not extra:
            baseline = frames(r)
            assert b"WAS " not in nt(r,NT0)
            continue
        assert frames(r) == baseline
        check_gain(r, previous)
        saved = r.ram(0x6000,0x1800)
        r.press(BTN_RIGHT,gap=14)
        r.press(BTN_LEFT,gap=14)
        check_gain(r, previous)
        assert r.ram(0x6000,0x1800) == saved
        verify_slot(r,active_slot_base(r))


def grade_only():
    from mmc1_sram import SLOT_A, write_sram, slot_crc_python
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    # A retry earned a fast A. A slower first try must still raise both
    # the lesson grade and total stars without replacing that clock.
    profile[0x16] = 47
    profile[0x80:0x84] = bytes([1,4,2,2])
    profile[0x280:0x282] = (205).to_bytes(2,"little")
    write_sram(r,SLOT_A,profile)
    write_sram(r,SLOT_A+10,slot_crc_python(r,SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    r.press(BTN_A,gap=12)
    r.press(BTN_START,gap=9)
    wait_for_play(r)
    attempt(r,MOVES,delay=60)
    r.step(0,12)
    assert frames(r) > 205 and r.nes[0x781E] == 1
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    verify_slot(r,base,8)
    assert r.ram(base+0x80,4) == [1,5,2,3]
    assert r.ram(base+0x15,2) == [16,48] and best(r) == 205


def study_race():
    from training_mode import BTN_UP, BTN_RIGHT, BTN_DOWN
    r = Rom(ROM, LAB)
    enter_picker(r)
    r.press(BTN_A, gap=12)
    r.press(BTN_UP, gap=12)
    assert b"DOWN: RACE" not in nt(r,NT0)
    r.press(BTN_DOWN, gap=8)
    assert r.nes[0x7811] == 2
    r.press(BTN_A, gap=9)
    wait_for_play(r)
    mirror = [(4,2),(0,1)]
    attempt(r, mirror, delay=60)
    r.step(0,12)
    clock = frames(r)
    assert b"BEST GRADE:" not in nt(r,NT0)
    assert not best(r) and r.nes[0x781E] == 1
    r.nes.reset()
    enter_picker(r)
    r.press(BTN_A, gap=12)
    r.press(BTN_RIGHT, gap=12)
    assert b"DOWN: RACE" not in nt(r,NT0)
    saved = r.ram(0x6000,0x1800)
    stamp = f"{clock/60:05.2f}S".encode()
    for flipped in (True, False, True):
        r.press(BTN_UP, gap=12)
        assert (b"MIRROR" in nt(r,NT0)) == flipped
        if flipped:
            assert b"DOWN: RACE BEST "+stamp in nt(r,NT0)
        else:
            assert b"DOWN: RACE" not in nt(r,NT0)
    study = r.nes.save()
    r.press(BTN_LEFT,gap=14)
    tips = nt(r,NT0)
    assert b"UP:BASE" in tips and stamp in tips and b"LEFT: RACE" in tips
    assert b"\xf4 3/3" in tips[22*32:23*32]
    r.press(BTN_LEFT,gap=9)
    wait_for_play(r)
    assert nt(r,NT0)[130:136] == b"M RACE" and stamp in nt(r,NT0)
    check_live_clock(r,stamp)
    r.nes.load(study)
    r.press(BTN_DOWN, gap=9)
    wait_for_play(r)
    assert nt(r,NT0)[130:136] == b"M RACE" and stamp in nt(r,NT0)
    attempt(r, mirror, delay=60)
    r.step(0,12)
    assert frames(r) == clock and r.nes[0x781E] == 2
    assert b"BEST GRADE: \xf4" in nt(r,NT0)
    assert b"TIED BEST" in nt(r,NT0) and r.ram(0x6000,0x1800) == saved
    retry_from_result(r)
    assert nt(r,NT0)[130:136] == b"M RACE"
    attempt(r, mirror)
    r.step(0,12)
    assert r.nes[0x781E] == 1 and frames(r) < clock
    check_gain(r,clock)
    assert not best(r)
    assert r.ram(active_slot_base(r)+0x680,2) == list(frames(r).to_bytes(2,"little"))


def main():
    study_race()
    grade_only()
    ordinary_record()
    from clock_cases import REVISED
    for idx, (name, moves, clock) in REVISED.items():
        revised_drill(idx, name, moves, clock)
    r = Rom(ROM, LAB)
    old_profile(r)
    enter_picker(r)
    r.press(BTN_A, gap=12)
    assert nt(r,NT0)[22*32+23:22*32+28] == b"\xf4 3/3"
    assert not best(r) and b"LEFT: RACE" not in nt(r, NT0)
    r.press(BTN_LEFT, gap=9)
    assert r.ram(0x7811,2) == [2,0]
    r.press(BTN_A, gap=9)
    wait_for_play(r)
    attempt(r, MOVES, delay=60)
    r.step(0,12)
    t = frames(r)
    assert t > 255 and best(r) == t and b"NEW BEST" in nt(r, NT0)
    r.nes.reset()
    enter_picker(r)
    r.press(BTN_A, gap=12)
    stamp = f"{t/60:05.2f}S".encode()
    assert nt(r,NT0)[17*32+3:17*32+30] == (b"BEST "+stamp+b"   LEFT: RACE").ljust(27)
    from training_mode import BTN_RIGHT, BTN_DOWN
    card = r.nes.save()
    r.press(BTN_RIGHT, gap=12)
    assert b"DOWN: RACE BEST "+stamp in nt(r,NT0)
    r.press(BTN_DOWN, gap=9)
    wait_for_play(r)
    assert nt(r,NT0)[130:136] == b"RACE  " and stamp in nt(r,NT0)
    check_live_clock(r,stamp)
    r.nes.load(card)
    r.press(BTN_LEFT, gap=9)
    wait_for_play(r)
    assert nt(r,NT0)[130:136] == b"RACE  " and stamp in nt(r,NT0)
    saved = r.ram(0x6000,0x1800)
    attempt(r, MOVES, delay=60)
    r.step(0,12)
    assert frames(r) == t and r.nes[0x781E] == 2 and not r.r("P1::vcount")
    assert b"TIME NOT BEATEN" in nt(r,NT0) and r.ram(0x6000,0x1800) == saved
    assert b"BEST GRADE: \xf4" in nt(r,NT0)
    assert b"TIED BEST" in nt(r,NT0)
    retry_from_result(r)
    attempt(r, MOVES, delay=61)
    r.step(0,12)
    assert frames(r) == t+2 and r.nes[0x781E] == 2
    assert b"OVER BY 00.03S" in nt(r,NT0)
    assert r.ram(0x6000,0x1800) == saved
    retry_from_result(r)
    assert b"RACE " in nt(r,NT0)
    before = frames(r)
    pause(r)
    r.step(0,300)
    pause(r)
    assert frames(r) == before
    attempt(r, MOVES)
    r.step(0,12)
    new = frames(r)
    assert f"UNDER BY {(t-new)/60:05.2f}S".encode() in nt(r, NT0)
    check_gain(r,t)
    assert new < t and best(r) == new and r.nes[0x781E] == 1
    assert r.ram(active_slot_base(r)+0x80,4) == [1,5,2,3]
    verify_slot(r, active_slot_base(r))
    saved = r.ram(0x6000,0x1800)
    # A slower ordinary clear must still pass and preserve the faster clock.
    back_to_picker(r)
    r.press(BTN_A, gap=12)
    r.press(BTN_START, gap=9)
    wait_for_play(r)
    assert nt(r,NT0)[418:423] == b"SCORE" and nt(r,NT0)[449:457] == b"00000000"
    attempt(r, MOVES, delay=80)
    r.step(0,12)
    assert frames(r) > t and best(r) == new and r.nes[0x781E] == 1
    assert b"NEW BEST" not in nt(r,NT0) and b"WAS " not in nt(r,NT0)
    assert r.ram(0x6000,0x1800) == saved
    print("PASS personal clock, tie, retry, pause, reset and slower ordinary clear")


if __name__ == "__main__":
    main()
