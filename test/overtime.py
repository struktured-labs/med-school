"""Overtime on a complete 64-lesson save, including both new SRAM ranges."""
from training_mode import (Rom, ROM, LAB, enter_picker, active_slot_base,
                           select_lesson, retry_from_result, back_to_picker, BTN_START)
from fellowship import frames, attempt, old_profile
from puzzle_mode import steer_and_drop
from mmc1_sram import SLOT_A, write_sram, slot_crc_python, verify_slot
from pause_commentary import nt, NT0

ROUTES = [
    [(1,1),(6,1)],
    [(0,2),(6,0)],
    [(2,3,3,13),(4,0,3)],
    [(1,0),(6,1)],
    [(1,1),(4,0,3)],
    [(6,1),(7,1),(2,0,3)],
    [(0,0),(4,3),(6,1)],
    [(4,1),(2,0,3),(6,0)],
]

def check_deadlines():
    # Above 255 frames the clock needs both bytes. Change only elapsed
    # time after the final lock so the drop cadence stays identical.
    for i,limit in ((4,300), (5,360)):
        r = Rom(ROM, LAB)
        enter_picker(r)
        select_lesson(r,64+i)
        for move in ROUTES[i][:-1]:
            steer_and_drop(r,*move)
        steer_and_drop(r,*ROUTES[i][-1],stop_at_lock=True)
        assert r.r("mode") == 2 and r.r("P1::state") != 1
        start = r.nes.save()
        attempt(r,[])
        baseline = frames(r)
        for delta,text in ((-1,b"UNDER BY 00.02S"),(0,b"ON TIME"),(1,b"OVER BY 00.02S")):
            r.nes.load(start)
            clock = frames(r)+limit+delta-baseline
            r.w(r.L["gframe"],clock & 255)
            r.w(r.L["gframe"]+1,clock >> 8)
            saved = r.ram(0x6000,0x1800)
            attempt(r,[])
            r.step(0,12)
            assert frames(r) == limit+delta and not r.r("P1::vcount")
            assert r.nes[0x781E] == (1 if delta <= 0 else 2)
            assert text in nt(r,NT0)[21*32:22*32]
            if delta > 0:
                assert r.ram(0x6000,0x1800) == saved


def check_late_cut():
    # Both openings clear the same germs. With half a second spent
    # at the neck, only the flat pair leaves enough time to slide.
    r = Rom(ROM, LAB)
    enter_picker(r)
    select_lesson(r,68)
    initial = r.nes.save()
    for opening, result in (((1,1),2), ((0,2),1)):
        r.nes.load(initial)
        steer_and_drop(r,*opening)
        for _ in range(200):
            if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
                break
            r.step(0)
        else:
            raise AssertionError("second capsule never reached the neck")
        attempt(r,[(4,0,3)],delay=30)
        print("Late Cut",opening,frames(r))
        assert not r.r("P1::vcount")
        assert r.nes[0x781E] == result, (opening,frames(r))
        assert (frames(r) <= 300) == (result == 1)


def main():
    check_deadlines()
    check_late_cut()
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    profile[0x15:0x17] = bytes([64,192])
    profile[0x11] = 216
    profile[0xC0:0x198] = bytes([0x85,0x84])*108
    for i, caps in enumerate((2,2,2,1,2,2,3,4,3,3,3,3,1,2,2,4,1,2,2,3,
                              2,3,3,4,1,1,2,2,2,1,3,4,5,5,5,6,6,5,7,7,
                              2,2,3,4,4,5,5,7)):
        profile[0x1C0+i*4:0x1C4+i*4] = bytes([1,5,caps,3])
    for i in range(64):
        profile[0x280+i*2:0x282+i*2] = (300+i).to_bytes(2,"little")
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    times = []
    for i, route in enumerate(ROUTES):
        if i:
            back_to_picker(r)
        select_lesson(r,64+i)
        limit = (4,4,4,4,5,6,6,6)[i]*60
        grade = 0x380 + 4*i
        clock = 0x342 if i == 2 else 0x300 + 2*i
        if i == 0:
            # Either tall stack scores. Both lines can clear within
            # the limit and still leave a germ on the shorter pair.
            start = r.nes.save()
            for first,last,remaining in ((2,6,121),(1,5,126)):
                attempt(r,[(first,1),(last,1)])
                assert r.nes[0x781E] == 2 and frames(r) < limit
                assert r.ram(0x7860,2) == [1,1] and r.r("P1::vcount") == 1
                assert r.nes[0x400+remaining] & 4
                assert not r.nes[active_slot_base(r)+grade]
                r.nes.load(start)
            attempt(r,[(1,3),(6,3)])
            assert r.nes[0x781E] == 1 and frames(r) == 186
            r.nes.load(start)
        if i == 1:
            # Skipping the first flip or repeating it on NEXT still
            # scores four lines in time. Only the outside pairs win.
            start = r.nes.save()
            for first, last, walls, lines in (
                    ((1,0),(6,0),[0],2), ((0,2),(5,2),[7],2),
                    ((1,0),(5,2),[0,7],2),
                    # Uprights must not complete rows on the floor.
                    ((1,1),(6,1),[0,7],1)):
                attempt(r,[first,last])
                assert r.nes[0x781E] == 2
                if lines == 2:
                    assert frames(r) < limit
                assert r.ram(0x7860,2) == [lines,lines]
                assert r.r("P1::vcount") == len(walls)
                assert all(r.nes[0x478+x] & 4 for x in walls)
                base = active_slot_base(r)
                assert not r.nes[base+grade] and not any(r.ram(base+clock,2))
                r.nes.load(start)
        if i == 2:
            # The former two-slide route and a tempting loose triple
            # each leave the sheltered yellow germ in place.
            for opener, left, lines in (((2,0,3), 2, 0), ((0,0), 1, 1)):
                attempt(r,[opener,(4,0,3)])
                assert r.nes[0x781E] == 2 and r.r("P1::vcount") == left
                assert r.nes[0x781C] == lines and frames(r) < limit
                assert r.nes[0x400+14*8+2] == 6
                retry_from_result(r)
        # A miss on the last placement and a late but complete clear
        # must both fail without awarding a personal record.
        attempt(r, route[:-1]+[(3,0)])
        assert r.nes[0x781E] == 2 and r.r("P1::vcount")
        r.step(0,12)
        left = r.r("P1::vcount")
        assert f"GERMS LEFT: {left:02d}".encode() in nt(r,NT0)[11*32:12*32]
        if not i:
            assert left == 1 and frames(r) < limit and b"UNDER BY" in nt(r,NT0)
        retry_from_result(r)
        attempt(r,route,delay=120)
        r.step(0,12)
        print(i+65, "late", frames(r), r.r("P1::vcount"))
        assert r.nes[0x781E] == 2 and not r.r("P1::vcount")
        assert b"GERMS CLEARED" in nt(r,NT0)[11*32:12*32]
        assert b"GERMS LEFT" not in nt(r,NT0)
        assert frames(r) > limit and b"OVER BY" in nt(r,NT0)
        base = active_slot_base(r)
        assert not r.nes[base+grade] and not any(r.ram(base+clock,2))
        retry_from_result(r)
        attempt(r,route)
        assert r.ram(active_slot_base(r)+grade,4) == [1,4,len(route),2]
        r.step(0,12)
        assert b"GERMS CLEARED" not in nt(r,NT0)
        back_to_picker(r)
        select_lesson(r,64+i)
        attempt(r,route)
        assert r.nes[0x781E] == 1 and not r.r("P1::vcount")
        assert frames(r) <= limit
        print(i+65, "pass", frames(r))
        times.append(frames(r))
        assert r.ram(active_slot_base(r)+grade,4) == [1,5,len(route),3]
    r.step(0,8)
    r.press(BTN_START,gap=12)
    assert r.ram(0x7811,2) == [2,72]
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    verify_slot(r,base,23)
    assert r.ram(base+0x15,2) == [72,216]
    assert bytes(r.ram(base+0x80,0x280)) == profile[0x80:0x300]
    for i,t in enumerate(times):
        clock = 0x342 if i == 2 else 0x300 + 2*i
        assert int.from_bytes(r.ram(base+clock,2),"little") == t
    r.w(base+0x39F,0)
    r.nes.reset()
    r.step(0,40)
    other = active_slot_base(r)
    verify_slot(r,other,22)
    assert other != base and r.ram(other+0x15,2) == [72,215]
    print("PASS Overtime, late clears, 216 stars and CRC fallback")


if __name__ == "__main__":
    main()
