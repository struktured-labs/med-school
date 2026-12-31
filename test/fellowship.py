"""Play Fellowship lessons from a populated version 1 save, using the pad."""
import sys
sys.path.insert(0, "tools")
from training_mode import (Rom, ROM, LAB, BTN_A, BTN_B, BTN_DOWN, BTN_RIGHT,
                           BTN_SEL, BTN_START, active_slot_base, enter_picker,
                           back_to_picker, select_lesson, retry_from_result, on_result,
                           wait_for_play)
from pause_commentary import nt, NT0
from puzzle_mode import steer_and_drop, play_route
from mmc1_sram import SLOT_A, SLOT_B, SLOT_SIZE, write_sram, verify_slot, slot_crc_python


def old_profile(r):
    profile = bytearray(SLOT_SIZE)
    profile[:16] = b"MSAV\x01\x00\x07\x00\xf0\x0b\x00\x00OK!\x00"
    profile[0x15:0x17] = bytes([16, 48])
    for i, caps in enumerate((2, 1, 2, 1, 1, 2, 1, 3, 1, 2, 2, 2, 1, 1, 2, 4)):
        profile[0x80+i*4:0x84+i*4] = bytes([1, 5, caps, 3])
    profile[0x11] = 108
    profile[0xC0:0x12C] = bytes([0x84, 0x85])*54
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2, "little"))
    return profile


def frames(r):
    return r.r("gframe") + 256*r.r("gframe", 1)


def check_wall_turn(r, mirror=False):
    """The same upright entry needs opposite turns at the two walls."""
    from pause_commentary import NT1, wait_done
    entry = r.nes.save()
    r.press(BTN_START, gap=10)
    wait_done(r)
    tip = nt(r, NT1)[18*32+2:18*32+30].rstrip()
    assert tip == (b"AT THE FLOOR PRESS B." if mirror else b"AT THE FLOOR PRESS A."), tip
    r.nes.load(entry)
    r.step(BTN_A if mirror else BTN_B)
    assert (r.r("P1::px"),r.r("P1::po")) == ((0,0) if mirror else (6,2))
    for _ in range(100):
        r.step(BTN_DOWN, 4)
        if on_result(r):
            break
    assert on_result(r) and r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
    r.nes.load(entry)


def kick(r):
    for _ in range(80):
        if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
            break
        r.step(0)
    r.press(BTN_B, hold=1, gap=1)
    for _ in range(4):
        r.press(BTN_RIGHT, hold=1, gap=1)
    for _ in range(50):
        if r.r("P1::py") == 15:
            break
        r.step(BTN_DOWN)
    assert (r.r("P1::px"), r.r("P1::py"), r.r("P1::po")) == (7, 15, 1)
    check_wall_turn(r)
    r.step(BTN_A)
    assert (r.r("P1::px"), r.r("P1::po")) == (6, 0)
    r.step(BTN_DOWN, 4)


def attempt(r, moves, delay=0):
    for i, move in enumerate(moves):
        assert r.r("mode") == 2
        if delay and i == len(moves)-1:
            r.step(0, delay)
        if move == "kick":
            kick(r)
        else:
            steer_and_drop(r, *move)
    for _ in range(150):
        if on_result(r):
            return
        r.step(0)
    raise AssertionError((moves, r.ram(0x7810, 16)))


def check_deadline():
    # The drop cadence can skip odd finish times. Offset only the active
    # clock, keeping both placements and all resolution frames identical.
    for target, message in ((None, None), (239, b"UNDER BY 00.02S"),
                            (240, b"ON TIME"), (241, b"OVER BY 00.02S")):
        r = Rom(ROM, LAB)
        enter_picker(r)
        select_lesson(r, 18)
        steer_and_drop(r, 0, 1)
        for _ in range(80):
            if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
                break
            r.step()
        r.press(BTN_A, hold=1, gap=1)
        for _ in range(4):
            r.press(BTN_RIGHT, hold=1, gap=1)
        for _ in range(50):
            if r.r("P1::state") != 1:
                break
            r.step(BTN_DOWN)
        assert r.r("P1::state") != 1 and not on_result(r)
        if target:
            r.w(r.L["gframe"], frames(r) + target - baseline)
        attempt(r, [])
        r.step(0, 12)
        if target is None:
            baseline = frames(r)
            continue
        assert frames(r) == target and not r.r("P1::vcount"), (baseline, target, frames(r))
        assert r.nes[0x781E] == (1 if target <= 240 else 2)
        assert message in nt(r, NT0)
    print("OK four-second deadline and adjacent frames")


def main():
    check_deadline()
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    enter_picker(r)
    verify_slot(r, SLOT_A, 7)
    r.press(BTN_SEL, hold=2, gap=10)
    assert r.nes[0x7812] == 16

    # Each row is a near miss, the winning sequence and extra frames
    # before the last capsule on a late attempt. Third coordinate = entry shaft.
    drills = [
        ([(3,2),(3,1)], [(3,2),(2,0)], 0),
        ([(4,0),(5,1)], [(4,0),(5,0)], 0),
        ([(0,1),(7,1)], [(0,1),(7,1)], 125),
        ([(6,0)], ["kick"], 0),
        ([(3,3,4),(4,0)], [(3,3,4),(4,0,3,14)], 0),
        ([(1,2),(5,3)], [(1,2),(5,2)], 0),
        ([(3,0),(7,1),(0,1)], [(3,1),(7,1),(0,1)], 0),
        ([(0,1),(0,0),(7,1),(0,0)], [(0,1),(4,1),(7,1),(0,0)], 0),
    ]
    for idx, (bad, good, delay) in enumerate(drills, 16):
        if idx > 16:
            back_to_picker(r)
        select_lesson(r, idx)
        assert r.nes[0x7818] == len(good)
        attempt(r, bad, delay)
        print("Miss", idx+1, r.nes[0x781E], r.r("P1::vcount"), frames(r))
        assert r.nes[0x781E] == 2 and r.nes[0x7829] == 0
        if idx == 16:
            r.step(0, 12)
            board = r.ram(0x400, 128)
            assert [i for i,v in enumerate(board) if v] == [120,121,123]
            assert b"CELLS LEFT: 03" in nt(r,NT0)
            assert b"GERMS CLEARED" in nt(r,NT0)[11*32:12*32]
        if idx == 17:
            assert r.ram(0x7860,2) == [2,1] and r.ram(0x7877,2) == [1,255]
            assert r.nes[0x783E] == 1
        if idx == 21:
            # The upright blue finish clears the last germ in one wave.
            assert r.r("P1::vcount") == 0
            assert r.ram(0x7858,2) == [2,1] and r.nes[0x783E] == 1
            retry_from_result(r)
            # On the right, an immediate cascade scores a relay point
            # but leaves both germs and the yellow cap over blue.
            steer_and_drop(r,6,1)
            r.step(0,8)
            assert r.nes[0x783E] == 1 and r.r("P1::vcount") == 2
            assert r.nes[0x400+9*8+5] == 2
            attempt(r,[(5,2)])
            assert r.nes[0x781E] == 2 and r.r("P1::vcount")
        if idx == 20:
            # Clearing both left rows cannot rescue a drop onto the right roof.
            assert r.r("P1::vcount") == 1 and r.ram(0x7860,2) == [2,0]
            retry_from_result(r)
            # Turn flat at the floor instead. It makes a real match but
            # leaves the upper row behind, even after a good second tuck.
            play_route(r, r.ram(0x400, 128), (3, 15, 2))
            # The left roof is still up, so enter upright and rotate
            # under the other lip instead of sliding in from the left.
            play_route(r, r.ram(0x400, 128), (4, 14, 0))
            attempt(r, [])
            assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
            assert r.ram(0x7860,2) == [1,1]
        if idx in (16, 17, 18, 22):
            assert r.r("P1::vcount") == 0  # clearing germs alone is insufficient
        if idx in (18, 22):
            limit = 240 if idx == 18 else 360
            assert frames(r) > limit
            r.step(0, 12)
            assert f"OVER BY {abs(frames(r)-limit)/60:05.2f}S".encode() in nt(r, NT0)
        assert not r.nes[active_slot_base(r)+0x1C0+4*(idx-16)]
        retry_from_result(r)
        if idx == 18:
            # Take both red germs quickly from above the link. Blue
            # stays one row too high for the wall finish.
            attempt(r, [(4,1),(7,1)])
            assert frames(r) < 240 and r.nes[0x781E] == 2
            assert r.r("P1::vcount") == 1 and r.ram(0x7860,2) == [1,0]
            assert r.nes[0x400+9*8+4] == 0x33
            retry_from_result(r)
        attempt(r, good)
        if idx == 18:
            assert r.ram(0x7860,2) == [2,1]
            assert not r.nes[0x400+9*8+4] and not r.nes[0x400+10*8+4]
        print("Pass", idx+1, r.nes[0x781E], r.r("P1::vcount"), frames(r))
        assert r.nes[0x781E] == 1 and r.r("P1::vcount") == 0
        if idx in (18, 22):
            limit = 240 if idx == 18 else 360
            assert frames(r) <= limit
            r.step(0, 12)
            assert f"UNDER BY {abs(frames(r)-limit)/60:05.2f}S".encode() in nt(r, NT0)
        if idx == 16:
            assert not any(r.ram(0x400, 128))
        if idx == 17:
            assert r.ram(0x7858,2) == r.ram(0x7860,2) == [2,2]
        if idx == 21:
            assert r.ram(0x7858,2) == [2,2] and r.ram(0x7860,2) == [3,2]
        if idx in (17, 21):
            assert r.nes[0x783E] == 2
        if idx == 23:
            assert r.nes[0x781B] == 4
        base = active_slot_base(r)
        assert r.ram(base+0x1C0+4*(idx-16), 4) == [1, 4, len(good), 2]
        verify_slot(r, base, 8 + idx - 16)
    r.step(0, 8)
    r.press(BTN_START, hold=2, gap=12)
    assert r.nes[0x7811] == 2 and r.nes[0x7812] == 24
    r.nes.reset()
    r.step(0, 40)
    base = active_slot_base(r)
    assert base == SLOT_A
    assert r.ram(base+0x15, 2) == [24, 64]
    assert bytes(r.ram(base+0x80, 0x140)) == profile[0x80:0x1C0]
    # Damage just the extension in the latest slot. Reset must fall back
    # to the previous seven completions without losing any puzzle flags.
    r.w(base+0x1DC, 0)
    r.nes.reset()
    r.step(0, 40)
    assert active_slot_base(r) == SLOT_B
    assert r.ram(SLOT_B+0x15, 2) == [23, 62]
    assert bytes(r.ram(SLOT_B+0x80, 0x140)) == profile[0x80:0x1C0]
    # On the recovered profile, use NEXT to walk every coach card.
    # Upgrade all eight grades, then check that a retry cannot downgrade.
    enter_picker(r)
    r.press(BTN_SEL, hold=2, gap=10)
    for step, (_, good, _) in enumerate(drills):
        r.step(0, 8)
        r.press(BTN_A, hold=2, gap=10)
        assert r.nes[0x7811] == 2 and r.nes[0x7812] == 16 + step
        if step == 3:
            card = nt(r, NT0)
            assert b"TAP B. HUG THE RIGHT WALL." in card
            assert b"AT THE FLOOR PRESS A." in card
            assert b"END WITH RED ON THE LEFT." in card
        r.press(BTN_A, hold=2, gap=10)
        wait_for_play(r)
        if step == 2:
            r.step(0, 6)
            r.press(BTN_START, hold=2, gap=12)
            assert r.r("paused")
            frozen = frames(r)
            r.step(0, 250)
            assert frames(r) == frozen
            r.press(BTN_START, hold=2, gap=8)
            assert not r.r("paused")
        attempt(r, good)
        if step == 2:
            assert r.ram(0x7860,2) == [2,1]
            assert not r.nes[0x400+9*8+4] and not r.nes[0x400+10*8+4]
        assert r.nes[0x781F] == 5 and r.nes[0x7829] == 3, step
    retry_from_result(r)
    attempt(r, drills[-1][1])
    assert r.nes[0x781F] == 4
    r.nes.reset()
    r.step(0, 40)
    base = active_slot_base(r)
    verify_slot(r, base)
    assert r.ram(base+0x15, 2) == [24, 72]
    assert r.ram(base+0x1DC, 4) == [1, 5, 4, 3]
    assert bytes(r.ram(base+0x80, 0x140)) == profile[0x80:0x1C0]
    print("PASS Fellowship, v1 profile upgrade, CRC fallback and 72-star recovery")


if __name__ == "__main__":
    main()
