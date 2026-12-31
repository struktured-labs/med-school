"""Play On Call from a complete 32-lesson profile with all 144 cases solved."""
from training_mode import (Rom, ROM, LAB, BTN_SEL, BTN_A, BTN_START, active_slot_base,
                           enter_picker, back_to_picker, select_lesson, retry_from_result,
                           on_result, wait_for_play)
from puzzle_mode import steer_and_drop
from fellowship import frames, old_profile
from mmc1_sram import SLOT_A, SLOT_B, verify_slot, write_sram, slot_crc_python

DRILLS = [
    ([(6,0)], [(3,2,4,14)]),
    ([(6,0),(4,0,3)], [(1,3),(4,0,3)]),
    ([(4,0),(3,0,4)], [(4,0),(3,0,4)]),
    ([(3,2),(2,0),(4,0,3)], [(3,2),(2,0,3),(4,0,3)]),
    ([(2,1),(6,3)], [(2,1),(6,1)]),
    ([(1,1),(3,0),(7,1)], [(1,1),(3,1),(7,1)]),
    ([(1,0),(5,1),(1,0)], [(1,0),(5,0),(1,0)]),
    ([(4,0),(6,0),(4,0),(3,0)], [(4,0),(6,0),(4,0),(3,0,4)]),
]


def play(r, idx, moves, late=False):
    deliveries = 0
    for turn, move in enumerate(moves):
        if turn and idx >= 36:
            assert r.nes[0x390] == 2, (idx, turn, r.nes[0x390])
            deliveries += 1
            for _ in range(480):
                if r.r("P1::state") == 1:
                    break
                r.step()
            assert r.nes[0x7817] == turn
            assert r.r("P1::state") == 1
        if late and turn == 0:
            r.step(0, 110)
        steer_and_drop(r, *move)
    if idx == 36:
        assert r.nes[0x390] == 2
        deliveries += 1
    for _ in range(480):
        if on_result(r):
            break
        r.step()
    assert on_result(r) and r.nes[0x7817] == len(moves)
    assert deliveries == (0, 0, 0, 0, 2, 2, 2, 3)[idx-32]


def main():
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    profile[0x15:0x17] = bytes([32, 96])
    profile[0x11] = 144
    profile[0xC0:0x150] = bytes([0x85, 0x84])*72
    for i, caps in enumerate((2,2,2,1,2,2,3,4,3,3,3,3,1,2,2,4)):
        profile[0x1C0+i*4:0x1C4+i*4] = bytes([1,5,caps,3])
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2, "little"))
    enter_picker(r)
    for page in (16, 24, 32):
        r.press(BTN_SEL, hold=2, gap=10)
        assert r.nes[0x7812] == page
    for idx, (bad, good) in enumerate(DRILLS, 32):
        if idx != 32:
            back_to_picker(r)
        select_lesson(r, idx)
        print("Lesson", idx+1)
        assert r.nes[0x7818] == len(good)
        if idx == 33:
            # Old double slide, inverted first pair, then a correct cross
            # followed by a top clear instead of the second slide.
            for route, germs, attacks in (([(2,0,3),(4,0,3)], 8, 0),
                                           ([(1,1),(4,0,3)], 8, 0),
                                           ([(1,3),(4,0)], 1, 1)):
                play(r, idx, route)
                assert r.nes[0x781E] == 2 and r.r("P1::vcount") == germs
                assert r.nes[0x783E] == attacks
                retry_from_result(r)
        if idx == 32:
            # The old slide still fits but puts yellow under the reds.
            play(r, idx, [(3,0,4,14)])
            assert r.nes[0x781E] == 2 and r.ram(0x781B,2) == [0,0]
            retry_from_result(r)
        play(r, idx, bad, idx == 34)
        if idx == 32:
            # Both exposed triples clear. An attack alone cannot pass.
            assert r.nes[0x783E] == 1 and r.r("P1::vcount") == 5
            assert r.ram(0x781B,2) == [1,2]
        if idx == 33:
            # The far stack matches loose red halves but sends nothing.
            assert r.nes[0x781C] == 1 and not r.nes[0x783E]
            assert r.r("P1::vcount") == 8
        print("Miss", r.nes[0x781E], frames(r), r.r("P1::vcount"))
        assert r.nes[0x781E] == 2 and r.nes[0x7829] == 0
        if idx == 34:
            assert frames(r) > 240 and not r.r("P1::vcount")
        if idx == 37:
            assert not r.r("P1::vcount") and any(r.ram(0x400, 128))
        offset = 0x200 + 4*(idx-32)
        assert not r.nes[active_slot_base(r)+offset]
        retry_from_result(r)
        play(r, idx, good)
        print("Pass", r.nes[0x781E], frames(r), r.r("P1::vcount"))
        assert r.nes[0x781E] == 1 and not r.r("P1::vcount")
        if idx == 32:
            assert r.ram(0x781B,2) == [2,3]  # cross then the blue floor row
        if idx == 34:
            assert frames(r) <= 240
        if idx in (35,37):
            assert not any(r.ram(0x400, 128))
        if idx in (32,33,38,39):
            assert r.nes[0x783E] == len(good)
        base = active_slot_base(r)
        verify_slot(r, base)
        assert r.ram(base+offset, 4) == [1,4,len(good),2]
    assert r.ram(base+0x15, 2) == [40,112]
    # Advance to Link Lab, return to On Call, and take the entire
    # series again through the NEXT LESSON path for the top grades.
    r.step(0, 8)
    r.press(BTN_START, hold=2, gap=10)
    assert r.nes[0x7811] == 2 and r.nes[0x7812] == 40
    back_to_picker(r)
    for page in (48, 56, 64, 72, 80, 0, 16, 24, 32):
        r.press(BTN_SEL, hold=2, gap=10)
        assert r.nes[0x7812] == page
    for idx, (_, good) in enumerate(DRILLS, 32):
        r.step(0, 8)
        r.press(BTN_A, hold=2, gap=10)
        assert r.nes[0x7811] == 2 and r.nes[0x7812] == idx
        r.press(BTN_A, hold=2, gap=10)
        wait_for_play(r)
        play(r, idx, good)
        assert r.nes[0x781F] == 5 and r.nes[0x7829] == 3
    r.nes.reset()
    r.step(0, 40)
    base = active_slot_base(r)
    verify_slot(r, base, 23)
    assert r.ram(base+0x15, 2) == [40,120]
    assert bytes(r.ram(base+0x80, 0x180)) == profile[0x80:0x200]
    assert r.ram(base+0x21C, 4) == [1,5,4,3]
    # A corrupt star in the new page must invalidate precisely that commit.
    r.w(base+0x21F, 0)
    r.nes.reset()
    r.step(0, 40)
    previous = active_slot_base(r)
    assert previous != base
    verify_slot(r, previous, 22)
    assert r.ram(previous+0x15, 2) == [40,119]
    assert bytes(r.ram(previous+0x80, 0x180)) == profile[0x80:0x200]
    print("PASS On Call, repeated attacks, 120 stars and CRC recovery")


if __name__ == "__main__":
    main()
