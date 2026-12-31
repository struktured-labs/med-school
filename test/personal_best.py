"""Race an existing clear with the same inputs, then beat it on retry."""
from training_mode import (Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_START, active_slot_base,
                           back_to_picker, retry_from_result, wait_for_play, enter_picker)
from pause_commentary import nt, NT0, pause
from fellowship import attempt, frames, old_profile
from mmc1_sram import verify_slot

MOVES = [(2,0), (7,1)]


def best(r):
    return int.from_bytes(r.ram(active_slot_base(r)+0x280, 2), "little")


def revised_drill(idx, name, moves, clock):
    from mmc1_sram import SLOT_A, write_sram, slot_crc_python
    from training_mode import BTN_DOWN, BTN_UP
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    if idx >= 16:
        drops = {16:2, 17:2, 20:2, 21:2, 32:1, 33:2, 42:2, 45:1, 48:5, 49:5, 66:2, 80:1, 81:2, 82:4, 83:2}[idx]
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
        assert name in card and b"S 3/3" in card
        if idx >= 16:
            r.press(BTN_UP,gap=14)
            study = nt(r,NT0)
            assert b"MIRROR GRADE A" in study and b"DOWN: RACE" not in study
            r.press(BTN_LEFT,gap=12)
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
    r.press(BTN_DOWN, gap=9)
    wait_for_play(r)
    assert nt(r,NT0)[130:136] == b"M RACE" and stamp in nt(r,NT0)
    attempt(r, mirror, delay=60)
    r.step(0,12)
    assert frames(r) == clock and r.nes[0x781E] == 2
    assert b"BEST GRADE: S" in nt(r,NT0)
    assert b"TIED BEST" in nt(r,NT0) and r.ram(0x6000,0x1800) == saved
    retry_from_result(r)
    assert nt(r,NT0)[130:136] == b"M RACE"
    attempt(r, mirror)
    r.step(0,12)
    assert r.nes[0x781E] == 1 and frames(r) < clock
    assert not best(r)
    assert r.ram(active_slot_base(r)+0x680,2) == list(frames(r).to_bytes(2,"little"))


def main():
    study_race()
    grade_only()
    revised_drill(21, b"CHAIN RELAY", [(1,2),(5,2)], 0x35C)
    revised_drill(17, b"DOUBLE SEND", [(4,0),(5,0)], 0x35A)
    revised_drill(16, b"CLEAN SWEEP", [(3,2),(2,0)], 0x358)
    revised_drill(10, b"BURIED RED", [(6,1),(6,1)], 0x356)
    revised_drill(49, b"MIXED WARD", [(0,1),(1,2),(3,2),(4,2),(3,1)], 0x354)
    revised_drill(48, b"FIVE BEATS", [(0,1),(1,1),(5,0),(6,1),(0,2)], 0x352)
    revised_drill(42, b"BUILD A BRIDGE", [(3,2),(0,1)], 0x350)
    revised_drill(32, b"CROSS CUT", [(3,2,4,14)], 0x34E)
    revised_drill(20, b"TWIN TUCKS", [(3,3,4),(4,0,3,14)], 0x34C)
    revised_drill(81, b"DOUBLE BRIDGE", [(1,3,2),(2,1)], 0x34A)
    revised_drill(83, b"DELAYED FALL", [(1,1),(0,1)], 0x346)
    revised_drill(45, b"LOW RELEASE", [(4,2,5)], 0x348)
    revised_drill(33, b"TWIN CROSSES", [(1,3),(4,0,3)], 0x344)
    revised_drill(66, b"DOUBLE DIVE", [(2,3,3,13),(4,0,3)], 0x342)
    revised_drill(82, b"SAVE THE GAP", [(2,1),(3,3),(5,3),(4,1)], 0x340)
    revised_drill(80, b"LEVEL FIRST", [(0,1),(0,0)], 0x33E)
    revised_drill(12, b"UNDER THE LIP", [(3,0,4,13)], 0x334)
    revised_drill(13, b"FAST RETURN", [(4,3,3)], 0x336)
    revised_drill(14, b"CRITICAL NECK", [(2,2),(7,1)], 0x338)
    revised_drill(4, b"VERTICAL DRILL", [(6,1)], 0x33A)
    revised_drill(6, b"2X CHAIN REACTION", [(0,2)], 0x33C)
    revised_drill(8, b"NECK RESCUE", [(2,0)], 0x330)
    revised_drill(5, b"JUNK CAPSULE PARK", [(0,0),(0,0)], 0x332)
    r = Rom(ROM, LAB)
    old_profile(r)
    enter_picker(r)
    r.press(BTN_A, gap=12)
    assert nt(r,NT0)[22*32+23:22*32+28] == b"S 3/3"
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
    r.nes.load(card)
    r.press(BTN_LEFT, gap=9)
    wait_for_play(r)
    assert nt(r,NT0)[130:136] == b"RACE  " and stamp in nt(r,NT0)
    saved = r.ram(0x6000,0x1800)
    attempt(r, MOVES, delay=60)
    r.step(0,12)
    assert frames(r) == t and r.nes[0x781E] == 2 and not r.r("P1::vcount")
    assert b"TIME NOT BEATEN" in nt(r,NT0) and r.ram(0x6000,0x1800) == saved
    assert b"BEST GRADE: S" in nt(r,NT0)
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
    assert new < t and best(r) == new and r.nes[0x781E] == 1
    assert r.ram(active_slot_base(r)+0x80,4) == [1,5,2,3]
    verify_slot(r, active_slot_base(r))
    saved = r.ram(0x6000,0x1800)
    # A slower ordinary clear must still pass and preserve the faster clock.
    back_to_picker(r)
    r.press(BTN_A, gap=12)
    r.press(BTN_START, gap=9)
    wait_for_play(r)
    attempt(r, MOVES, delay=80)
    r.step(0,12)
    assert frames(r) > t and best(r) == new and r.nes[0x781E] == 1
    assert b"NEW BEST" not in nt(r,NT0)
    assert r.ram(0x6000,0x1800) == saved
    print("PASS personal clock, tie, retry, pause, reset and slower ordinary clear")


if __name__ == "__main__":
    main()
