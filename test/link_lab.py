"""Link Lab from a complete v1 On Call save. Play each near miss and full clear."""
from drop_review import check_board
from pause_commentary import nt, NT0
from training_mode import (Rom, ROM, LAB, BTN_START, BTN_SEL, BTN_RIGHT, BTN_LEFT, enter_picker,
                           active_slot_base, select_lesson, retry_from_result, back_to_picker)
from fellowship import old_profile, attempt, frames
from mmc1_sram import SLOT_A, write_sram, slot_crc_python, verify_slot

# Change one placement on each line, including a missed slide in 46 and 47.
DRILLS = [
    ([(0,3)], [(0,1)]),
    ([(0,3)], [(0,1)]),
    ([(3,0),(0,1)], [(3,2),(0,1)]),
    ([(3,2),(0,1)], [(3,0),(0,1)]),
    ([(1,1),(6,1)], [(1,1),(6,3)]),
    ([(3,0,5)], [(4,2,5)]),
    ([(6,2),(4,0),(4,2)], [(6,2),(4,0),(3,2,4)]),
    ([(1,0),(6,2),(4,0),(3,2,4)], [(2,0),(6,2),(4,0),(3,2,4)]),
]


def split_landing(r):
    from puzzle_mode import steer_and_drop, BTN_B, BTN_DOWN
    steer_and_drop(r,3,0)
    for _ in range(120):
        if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
            break
        r.step(0)
    r.press(BTN_B,hold=1,gap=1)
    for _ in range(3):
        r.press(BTN_LEFT,hold=1,gap=1)
    # Sample each clear animation, before the next gravity step.
    left = []
    for _ in range(360):
        r.step(BTN_DOWN)
        if r.r("mode") == 3:
            break
        if r.r("P1::state") == 3:
            germs = [v for v in r.ram(0x400,128) if v & 4]
            if not left or left[-1] != germs:
                left.append(germs)
    assert left == [[6,7],[7],[]], left  # red, then yellow, then blue
    assert r.nes[0x781E] == 1


def check_link_passes():
    # Run both engines on the same frame. One clears through both ends
    # of horizontal and vertical links while the other drops rigid pairs.
    r = Rom(ROM, LAB)
    r.start_game(0, 0, 27, 37, mode=2)
    r.step(0, 20)

    def board(cells):
        return [cells.get(i, 0) for i in range(128)]

    clear = {41:6, 42:2, 43:2, 44:2, 100:0x22, 104:0x42, 105:0x31,
             106:0x41, 107:0x31, 108:0x11, 109:0x21, 110:0x41, 111:0x33,
             117:0x13, 121:7}
    # A stacked vertical pair and loose half at the ceiling, a free
    # horizontal pair, and two pairs supported on just one side each.
    fall = {0:0x21, 8:0x13, 16:2, 82:0x41, 83:0x32,
            104:0x42, 105:0x31, 113:7, 110:0x41, 111:0x33, 118:5}
    for base, cells in ((0x400, clear), (0x500, fall)):
        for i, value in enumerate(board(cells)):
            r.w(base+i, value)
    for side, state, timer in (("P1::", 2, 0), ("P2::", 4, 15)):
        for name, value in (("state", state), ("timer", timer), ("vcount", 2)):
            r.w(r.L[side+name], value)
    r.step()
    assert r.r("P1::state") == 3 and r.r("P1::vcount") == 1
    assert r.ram(0x400, 128) == board({100:2, 104:2, 111:3, 117:3, 121:7})
    assert r.ram(0x500, 128) == board({
        8:0x21, 16:0x13, 24:2, 90:0x41, 91:0x32,
        104:0x42, 105:0x31, 113:7, 110:0x41, 111:0x33, 118:5})
    assert r.r("P2::state") == 4 and r.r("P2::timer") == 0
    # Clear animation lasts 16 ticks. The loose halves wait another 16.
    r.step(0, 31)
    assert r.ram(0x400, 128) == board({100:2, 104:2, 111:3, 117:3, 121:7})
    r.step()
    assert r.ram(0x400, 128) == board({108:2, 112:2, 119:3, 125:3, 121:7})


def main():
    check_link_passes()
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    profile[0x15:0x17] = bytes([40, 120])
    profile[0x11] = 144
    profile[0xC0:0x150] = bytes([0x85,0x84])*72
    for i, caps in enumerate((2,2,2,1,2,2,3,4,3,3,3,3,1,2,2,4,1,2,2,3,2,3,3,4)):
        profile[0x1C0+i*4:0x1C4+i*4] = bytes([1,5,caps,3])
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2, "little"))
    enter_picker(r)
    for page in (16, 24, 32, 40):
        r.press(BTN_SEL, gap=10)
        assert r.nes[0x7812] == page
    for i, (bad, good) in enumerate(DRILLS):
        print("Lesson", 41+i)
        offset = 0x220+4*i
        select_lesson(r, 40+i)
        opening = r.ram(0x400,128)
        if i < 2:
            # The upright red on the opposite wall also scores, but
            # releases the wrong half in 41 and misses the bridge in 42.
            start = r.nes.save()
            attempt(r, [(7,1)])
            assert r.nes[0x781E] == 2 and r.ram(0x781B,2) == [1,1]
            assert r.r("P1::vcount") == 2+i
            assert not r.nes[active_slot_base(r)+offset]
            if i == 0:
                assert r.nes[126+0x400] == 3 and r.ram(0x400+104,2) == [0x41,0x32]
            else:
                assert r.ram(0x400+107,2) == [0x42,0x33]
            r.nes.load(start)
        if i == 2:
            # The old two-upright shortcut used to skip the bridge.
            start = r.nes.save()
            attempt(r, [(3,3), (4,3)])
            assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 3
            assert r.nes[0x781B] == 1 and not r.nes[active_slot_base(r)+offset]
            r.nes.load(start)
        if i == 3:
            start = r.nes.save()
            split_landing(r)
            r.nes.load(start)
        if i == 4:
            start = r.nes.save()
            for moves, sends, left in (([(6,3),(3,1)],1,2), ([(1,0),(5,0)],0,4)):
                attempt(r,moves)
                assert r.nes[0x781E] == 2 and r.nes[0x783E] == sends
                assert r.r("P1::vcount") == left
                assert not r.nes[active_slot_base(r)+offset]
                r.nes.load(start)
        attempt(r, bad)
        assert r.nes[0x781E] == 2 and r.nes[0x7829] == 0
        assert not r.nes[active_slot_base(r)+offset]
        if i == 5:
            # Overshooting with yellow on the left clears the column
            # but leaves the blue and yellow layers out of alignment.
            assert r.ram(0x781B,2) == [1,1] and r.r("P1::vcount") == 2
        final = r.ram(0x400,128)
        assert final != opening
        stats = r.ram(0x7817,9)
        saved = r.ram(0x6000,0x1800)
        r.step(0,8)
        for button, page in ((BTN_RIGHT,2), (BTN_LEFT,1), (BTN_RIGHT,2)):
            r.press(button, gap=10)
            assert r.nes[0x7811] == 3 and r.nes[0x782F] == page
            if page == 2:
                screen = nt(r, NT0)
                check_board(screen, 4, opening)
                check_board(screen, 20, final)
            assert r.ram(0x400,128) == final
            assert r.ram(0x7817,9) == stats
            assert r.ram(0x6000,0x1800) == saved
        retry_from_result(r)
        assert r.ram(0x400,128) == opening
        attempt(r, good)
        assert r.nes[0x781E] == 1 and r.r("P1::vcount") == 0
        assert r.nes[0x781B] == (2,2,3,3,2,3,2,2)[i]
        if i < 2:
            assert r.nes[0x781C] == 3 and frames(r) == (193,181)[i]
        if i == 4:
            assert r.nes[0x783E] == 2
        if i >= 5:
            assert not any(r.ram(0x400,128))
        assert r.ram(active_slot_base(r)+offset,4) == [1,4,len(good),2]
        first_time = frames(r)
        clock = {0:0x36C, 1:0x36E, 2:0x350, 4:0x370, 5:0x348}.get(i, 0x2D0+2*i)
        assert int.from_bytes(r.ram(active_slot_base(r)+clock,2), "little") == first_time
        back_to_picker(r)
        select_lesson(r, 40+i)
        attempt(r, good)
        assert r.ram(active_slot_base(r)+offset,4) == [1,5,len(good),3]
        assert int.from_bytes(r.ram(active_slot_base(r)+clock,2), "little") == min(first_time, frames(r))
        if i < 7:
            back_to_picker(r)
    r.step(0,8)
    r.press(BTN_START, gap=12)
    assert r.ram(0x7811,2) == [2,48]
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    verify_slot(r, base, 23)
    assert r.ram(base+0x15,2) == [48,144]
    assert bytes(r.ram(base+0x80,0x1A0)) == profile[0x80:0x220]
    r.w(base+0x23F,0)
    r.nes.reset()
    r.step(0,40)
    prev = active_slot_base(r)
    verify_slot(r, prev, 22)
    assert prev != base and r.ram(prev+0x15,2) == [48,143]
    print("PASS 48 drills, 144 stars, old records and CRC fallback")


if __name__ == "__main__":
    main()
