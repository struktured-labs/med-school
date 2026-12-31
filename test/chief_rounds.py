"""Chief Rounds. Verify pad routes and incoming attacks on a full Fellowship save."""
from fellowship import old_profile, attempt
from training_mode import (Rom, ROM, LAB, BTN_A, BTN_SEL, active_slot_base, enter_picker,
                           back_to_picker, select_lesson, retry_from_result, wait_for_play)
from puzzle_mode import steer_and_drop
from mmc1_sram import SLOT_A, write_sram, verify_slot, slot_crc_python


# Near miss, winning route. No memory writes during gameplay.
DRILLS = [
    ([(0,1),(4,2),(6,1)], [(1,1),(4,2),(6,1)]),
    ([(0,2),(3,2),(6,3)], [(0,2),(3,2),(6,2)]),
    ([(0,0),(2,0),(6,1)], [(0,0),(2,0),(6,0)]),
    ([(0,1),(1,1),(5,3)], [(1,1),(1,1),(5,3)]),
    ([(2,2)], [(2,0)]),
    ([(3,2)], [(3,0),(3,3)]),
    ([(1,1),(7,0)], [(1,1),(7,1)]),
    ([(7,1),(0,3),(3,1),(6,2)], [(7,1),(0,1),(3,1),(6,2)]),
]
HITS = {27: {1:2,5:3}, 28: {2:1,6:3}, 29: {3:2,7:3}, 30: {1:1,3:3,5:1,7:2}}


def play(r, idx, moves):
    if idx in HITS:
        steer_and_drop(r, *moves[0])
        assert r.nes[0x7817] == 1
        for _ in range(20):
            if r.r("P1::state") == 4:
                break
            r.step(0)
        assert r.r("P1::state") == 4
        for x, color in HITS[idx].items():
            if idx == 29 and moves == [(3,2)] and x == 3:
                assert r.nes[0x403] & 3 == 3  # occupied neck rejects the hit
                continue
            assert r.nes[0x400+x] == color
        for _ in range(400):
            if r.r("mode") != 2 or r.r("P1::state") == 1:
                break
            r.step(0)
        assert r.nes[0x7817] == 1
        if len(moves) > 1:
            assert r.r("mode") == 2 and r.r("P1::state") == 1
            assert r.nes[0x7824] == 0
        moves = moves[1:]
    attempt(r, moves)


def main():
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    profile[0x15:0x17] = bytes([24, 72])
    for i, caps in enumerate((2, 2, 2, 1, 2, 2, 3, 4)):
        profile[0x1C0+i*4:0x1C4+i*4] = bytes([1, 5, caps, 3])
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2, "little"))
    enter_picker(r)
    for _ in range(2):
        r.press(BTN_SEL, hold=2, gap=10)
    assert r.nes[0x7812] == 24
    for idx, (bad, good) in enumerate(DRILLS, 24):
        print("Lesson", idx+1)
        if idx > 24:
            back_to_picker(r)
        select_lesson(r, idx)
        assert r.nes[0x7818] == len(good)
        play(r, idx, bad)
        assert r.nes[0x781E] == 2 and r.nes[0x7829] == 0
        if idx == 28:
            # An exhausted final volley shares the lose state with
            # a blocked neck, but no more capsules were scheduled.
            from pause_commentary import nt, NT0
            r.step(0,14)
            assert r.r("P1::state") == 6 and not any(r.ram(0x403,2))
            assert b"DRILL FAILED" in nt(r,NT0)[64:96]
        if idx <= 26:
            assert not r.r("P1::vcount") and r.nes[0x783E] == 2
        if idx == 26:
            # Standing blue on the last germ clears it without the
            # second wave. A two-line cross on the far wall earns
            # no relay credit either, even though both lines score.
            assert r.ram(0x7858,3) == [2,2,1]
            retry_from_result(r)
            steer_and_drop(r,7,1)
            assert r.ram(0x7858,1) == [1] and r.nes[0x7860] == 2
            assert r.r("P1::vcount") == 4 and r.nes[0x783E] == 0
            attempt(r,[(2,0),(6,0)])
            assert r.nes[0x781E] == 2
        if idx == 25:
            # A single line on the last drop cleared the germs but
            # missed an attack. Each upright shortcut earlier can
            # instead earn all three attacks and miss a different germ.
            assert r.ram(0x7860,3) == [3,3,1]
            for moves, germ in (([(1,1),(3,2),(6,2)], 88),
                                ([(0,2),(4,1),(6,2)], 91)):
                retry_from_result(r)
                play(r, idx, moves)
                assert r.nes[0x781E] == 2 and r.nes[0x783E] == 3
                assert r.r("P1::vcount") == 1 and r.nes[0x400+germ]&4
        offset = 0x1E0 + 4*(idx-24)
        assert not r.nes[active_slot_base(r)+offset]
        retry_from_result(r)
        play(r, idx, good)
        assert r.nes[0x781E] == 1 and not r.r("P1::vcount")
        assert r.nes[0x7817] == len(good)
        if idx <= 26:
            assert r.nes[0x783E] == 3
        if idx == 25:
            assert r.ram(0x7858,3) == [1,2,1] and r.ram(0x7860,3) == [3,3,2]
        if idx == 26:
            assert r.ram(0x7858,3) == [2,2,2] and r.ram(0x7860,3) == [2,2,2]
        if idx == 30:
            assert not any(r.ram(0x400, 128))
        if idx == 31:
            assert r.nes[0x781B] == 5
        base = active_slot_base(r)
        verify_slot(r, base)
        assert r.ram(base+offset, 4) == [1, 4, len(good), 2]
    assert r.ram(base+0x15, 2) == [32, 88]
    for _ in range(2):
        r.step(0, 8)
        r.press(BTN_A, hold=2, gap=10)
        assert r.nes[0x7811] == 2 and r.nes[0x7812] == 32
        if _ == 1:
            break
        back_to_picker(r)
        for page in (40, 48, 56, 64, 72, 80, 0, 16, 24):
            r.press(BTN_SEL, hold=2, gap=10)
            assert r.nes[0x7812] == page
        for idx, (bad, good) in enumerate(DRILLS, 24):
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
    verify_slot(r, base)
    assert r.ram(base+0x15, 2) == [32, 96]
    assert bytes(r.ram(base+0x80, 0x160)) == profile[0x80:0x1E0]
    assert r.ram(base+0x1FC, 4) == [1, 5, 4, 3]
    print("PASS Chief Rounds, VS delivery and 96 stars")


if __name__ == "__main__":
    main()
