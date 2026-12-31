"""Hold every match until the finishing lock on an 80-lesson profile."""
from training_mode import (Rom, ROM, LAB, enter_picker, active_slot_base,
                           select_lesson, retry_from_result, back_to_picker, BTN_START, BTN_UP)
from fellowship import frames, attempt
from mmc1_sram import SLOT_A, write_sram, slot_crc_python, verify_slot
from pause_commentary import nt, NT0
import zero_waste

# Winning route, premature clear, remaining germs.
CASES = [
    ([(0,1),(0,0)], [(0,0)], 1),
    ([(1,3,2),(2,1)], [(6,1)], 5),
    ([(2,1),(3,3),(5,3),(4,1)], [(2,1),(3,3),(4,3)], 2),
    ([(1,1),(0,1)], [(7,1)], 5),
    ([(2,1,3),(4,3),(5,1),(3,3)], [(2,1,3),(3,3)], 2),
]


def main():
    r = Rom(ROM, LAB)
    profile = zero_waste.profile72(r)
    profile[0x15:0x17] = bytes([80,240])
    profile[0x11] = 252
    profile[0xC0:0x1BC] = bytes([0x85,0x84])*126
    for i, moves in enumerate(zero_waste.ROUTES):
        profile[0x3A0+i*4:0x3A4+i*4] = bytes([1,5,len(moves),3])
        profile[0x310+i*2:0x312+i*2] = (450+i).to_bytes(2,"little")
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    times = []
    for i, (route, miss, left) in enumerate(CASES):
        if i:
            back_to_picker(r)
        select_lesson(r,80+i)
        grade = 0x3C0+4*i
        assert b"END ONLY" in nt(r,NT0)
        attempt(r,miss)
        r.step(0,12)
        assert r.nes[0x781E] == 2 and r.r("P1::vcount") == left
        assert r.nes[0x7817] == len(miss) < len(route) and r.nes[0x781B]
        assert not r.nes[active_slot_base(r)+grade]
        assert b"CLEARED TOO SOON" in nt(r,NT0)
        retry_from_result(r)
        if i == 0:
            # The same clear after a quiet first drop is incomplete, not early.
            # Play the former floor-row shortcut, then take the crossing.
            attempt(r, [(2,0),(0,0)])
            r.step(0,12)
            assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
            assert r.nes[0x7817] == 2 and r.nes[0x781C] == 2
            screen = nt(r,NT0)
            assert b"GERMS LEFT: 01" in screen[21*32:22*32]
            assert screen.count(b"GERMS LEFT") == 1
            assert b"LAST LINES: 02 WAVES: 01" in screen[11*32:12*32]
            assert b"CLEARED TOO SOON" not in nt(r,NT0)
            assert not r.nes[active_slot_base(r)+grade]
            retry_from_result(r)
        if i == 1:
            # Filling the easy gap first closes off the pocket. Even a
            # second upright pair aimed at the pocket lands on the roof.
            attempt(r,[(2,3),(1,1)])
            r.step(0,12)
            assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 5
            assert not r.nes[0x781B] and not r.nes[0x400+15*8+1]
            assert not r.nes[active_slot_base(r)+grade]
            retry_from_result(r)
        if i == 2:
            # Swap the first two columns. The full red bridge still clears
            # on time, but the left blue lands one column off its stack.
            attempt(r, [(3,1),(2,3),(5,3),(4,1)])
            r.step(0,12)
            assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
            assert r.ram(0x781B,2) == [2,2]
            screen = nt(r,NT0)
            assert b"GERMS LEFT: 01" in screen and b"CLEARED TOO SOON" not in screen
            assert not r.nes[active_slot_base(r)+grade]
            retry_from_result(r)
        if i == 3:
            # The old flat shortcut and former upright route both
            # miss the gap. Neither earns a grade.
            for old in ([(3,0),(2,2)], [(2,1),(3,1)]):
                attempt(r,old)
                r.step(0,12)
                assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 5
                assert not r.nes[active_slot_base(r)+grade]
                retry_from_result(r)
        attempt(r,route)
        assert r.ram(active_slot_base(r)+grade,4) == [1,4,len(route),2]
        back_to_picker(r)
        select_lesson(r,80+i)
        attempt(r,route)
        assert r.nes[0x781E] == 1 and not r.r("P1::vcount")
        if i == 0:
            assert r.ram(0x7860,2) == [0,3]
            assert r.ram(0x7858,2) == [0,1]
        if i == 1:
            assert r.ram(0x7860,2) == [0,3]
            assert r.ram(0x7858,2) == [0,2]
        if i == 2:
            assert r.ram(0x781B,2) == [2,3]  # red bridge then both blue stacks
        if i == 3:
            assert r.ram(0x781B,2) == [4,4]
            assert r.ram(0x7858,2) == [0,4]
        times.append(frames(r))
        assert r.ram(active_slot_base(r)+grade,4) == [1,5,len(route),3]
        r.step(0,10)
        footer = nt(r,NT0)[25*32:26*32]
        action = b"FINISH" if i == 4 else b"CONTINUE"
        upcoming = (b"NEXT: 82 DOUBLE BRIDGE", b"NEXT: 83 SAVE THE GAP",
                    b"NEXT: 84 DELAYED FALL", b"NEXT: 85 LAST WORD", b"")[i]
        assert nt(r,NT0)[24*32+3:24*32+29] == upcoming.ljust(26)
        assert b"A/START: " + action in footer, footer
        print("OK final clear",i+81)
    r.press(BTN_UP,gap=16)
    assert b"A:LIST  SEL:RETRY  B:LIST" in nt(r,NT0)[26*32:27*32]
    r.press(BTN_START,gap=12)
    assert r.ram(0x7811,2) == [1,0]
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    verify_slot(r,base,17)
    assert r.ram(base+0x15,2) == [85,255]
    for start,end in ((0x80,0x320),(0x380,0x3C0)):
        assert bytes(r.ram(base+start,end-start)) == profile[start:end]
    for i,t in enumerate(times):
        assert int.from_bytes(r.ram(base+({0:0x33E,1:0x34A,2:0x340,3:0x346}.get(i,0x320+2*i)),2),"little") == t
    r.w(base+0x3D3,0)
    r.nes.reset()
    r.step(0,40)
    other = active_slot_base(r)
    verify_slot(r,other,16)
    assert other != base and r.ram(other+0x15,2) == [85,254]
    print("PASS Finals, 255 stars and CRC fallback")


if __name__ == "__main__":
    main()
