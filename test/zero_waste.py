"""Empty the bottle, including the last loose half, on a 72-lesson save."""
from training_mode import (Rom, ROM, LAB, enter_picker, active_slot_base,
                           select_lesson, retry_from_result, back_to_picker, BTN_START)
from fellowship import frames, attempt, old_profile
from mmc1_sram import SLOT_A, write_sram, slot_crc_python, verify_slot
from pause_commentary import nt, NT0

ROUTES = [
    [(7,1),(1,0)],
    [(6,1),(1,0)],
    [(3,0),(0,1),(6,0)],
    [(6,0),(5,1),(3,0,4)],
    [(2,0,3),(3,0),(6,2)],
    [(3,0),(3,0),(6,0),(1,1)],
    [(6,2),(6,0),(4,0),(3,0,4)],
    [(3,0),(3,0),(0,0),(6,0),(2,0)],
]

# On most boards a vertical finish clears the germ and strands the other
# color. Low Bridge and Deep Cut go wrong earlier. Double Shift misses a slide.
MISSES = [
    [(7,1),(1,1)],
    [(6,1),(1,1)],
    [(3,0),(0,1),(6,1)],
    [(6,1),(5,1),(3,0,4)],
    [(2,0,3),(3,0),(6,3)],
    [(3,0),(3,0),(6,1),(1,1)],
    [(6,2),(6,0),(4,0),(4,0)],
    [(3,0),(3,0),(0,0),(6,0),(2,1)],
]


def profile72(r):
    import overtime
    profile = old_profile(r)
    profile[0x15:0x17] = bytes([72,216])
    profile[0x11] = 216
    profile[0xC0:0x198] = bytes([0x85,0x84])*108
    budgets = [2,2,2,1,2,2,3,4,3,3,3,3,1,2,2,4,1,2,2,3,
               2,3,3,4,1,1,2,2,2,1,3,4,5,5,5,6,6,5,7,7,2,2,3,4,4,5,5,7]
    for i, caps in enumerate(budgets):
        profile[0x1C0+i*4:0x1C4+i*4] = bytes([1,5,caps,3])
    for i, moves in enumerate(overtime.ROUTES):
        profile[0x380+i*4:0x384+i*4] = bytes([1,5,len(moves),3])
    for i in range(72):
        profile[0x280+i*2:0x282+i*2] = (300+i).to_bytes(2,"little")
    return profile


def main():
    r = Rom(ROM, LAB)
    profile = profile72(r)
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    times = []
    for i, route in enumerate(ROUTES):
        if i:
            back_to_picker(r)
        select_lesson(r,72+i)
        grade = 0x3A0+4*i
        if i == 0:
            # A five-wide row looks good but consumes both blues.
            # Even the correct second drop cannot empty the bottle.
            attempt(r,[(2,0),(1,0)])
            assert r.nes[0x781E] == 2 and r.ram(0x7860,2) == [1,2]
            assert r.r("P1::vcount") == 4 and sum(map(bool,r.ram(0x400,128))) == 5
            assert not r.nes[active_slot_base(r)+grade]
            retry_from_result(r)
        attempt(r,MISSES[i])
        r.step(0,12)
        assert r.nes[0x781E] == 2 and r.r("P1::vcount") == (0,0,0,0,0,1,4,0)[i]
        debris = sum(map(bool,r.ram(0x400,128)))
        assert debris == (9 if i == 6 else 4)
        assert f"CELLS LEFT: {debris:02d}".encode() in nt(r,NT0)
        assert not r.nes[active_slot_base(r)+grade]
        retry_from_result(r)
        attempt(r,route)
        assert not any(r.ram(0x400,128)) and r.nes[0x781E] == 1
        assert r.ram(active_slot_base(r)+grade,4) == [1,4,len(route),2]
        back_to_picker(r)
        select_lesson(r,72+i)
        attempt(r,route)
        assert r.nes[0x781E] == 1 and not any(r.ram(0x400,128))
        if i == 0:
            assert r.ram(0x7860,2) == [3,2] and frames(r) == 186
        times.append(frames(r))
        assert r.ram(active_slot_base(r)+grade,4) == [1,5,len(route),3]
        print("OK empty finish",i+73)
    r.step(0,8)
    r.press(BTN_START,gap=12)
    assert r.ram(0x7811,2) == [2,80]
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    verify_slot(r,base,23)
    assert r.ram(base+0x15,2) == [80,240]
    for start,end in ((0x80,0x310),(0x380,0x3A0)):
        assert bytes(r.ram(base+start,end-start)) == profile[start:end]
    for i,t in enumerate(times):
        assert int.from_bytes(r.ram(base+0x310+2*i,2),"little") == t
    r.w(base+0x3BF,0)
    r.nes.reset()
    r.step(0,40)
    other = active_slot_base(r)
    verify_slot(r,other,22)
    assert other != base and r.ram(other+0x15,2) == [80,239]
    print("PASS Zero Waste, debris, 240 stars and CRC fallback")


if __name__ == "__main__":
    main()
