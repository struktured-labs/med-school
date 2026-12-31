"""Any wave order earns credit. Missing a quota or leaving a germ fails."""
from endurance import play
from training_mode import (Rom, ROM, LAB, enter_picker, active_slot_base,
                           select_lesson, retry_from_result, back_to_picker, BTN_START)
from fellowship import old_profile
from pause_commentary import nt, NT0
from mmc1_sram import SLOT_A, write_sram, slot_crc_python, verify_slot

ROUTES = [
    [(0,0),(6,0)],
    [(3,0),(0,3)],
    [(2,0,3),(5,1),(6,0)],
    [(2,0),(0,1),(4,0),(7,3)],
    [(0,0),(2,0),(6,0),(4,0)],
    [(3,0),(0,1),(3,0),(7,1),(3,0)],
    [(3,0),(1,1),(2,0,3),(6,1),(4,0,3)],
    [(3,0),(0,1),(3,0),(1,1),(3,0),(7,1),(3,0)],
]


def main():
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    profile[0x15:0x17] = bytes([56,168])
    profile[0x11] = 180
    profile[0xC0:0x174] = bytes([0x85,0x84])*90
    for i, caps in enumerate((2,2,2,1,2,2,3,4,3,3,3,3,1,2,2,4,1,2,2,3,
                              2,3,3,4,1,1,2,2,2,1,3,4,5,5,5,6,6,5,7,7)):
        profile[0x1C0+i*4:0x1C4+i*4] = bytes([1,5,caps,3])
    for i in range(56):
        profile[0x280+i*2:0x282+i*2] = (300+i).to_bytes(2,"little")
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    for idx, route in enumerate(ROUTES,56):
        if idx != 56:
            back_to_picker(r)
        select_lesson(r,idx)
        offset = 0x260+4*(idx-56)
        miss = route[:-1]+[(3,0)] if route[-1] != (3,0) else route[:-1]+[(3,2)]
        if idx in (56,57):
            opening = r.nes.save()
            saved = r.ram(0x6000,0x1800)
            reverse = route[::-1] if idx==56 else [(0,1),(3,2)]
            play(r,idx,reverse)
            r.step(0,12)
            assert r.ram(0x781E,2) == [1,5] and r.ram(0x7858,2) == [2,1]
            assert r.ram(0x7877,2) == [1,1] and not r.nes[0x787E]
            assert r.ram(active_slot_base(r)+offset,4) == [1,5,2,3]
            r.nes.load(opening)
            if idx == 57:
                # Both wave quotas met, but a blue germ remains.
                play(r,idx,[(4,3),(0,3)])
                r.step(0,12)
                assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
                assert r.ram(0x7858,2) == [1,2] and r.ram(0x7860,2) == [2,2]
                assert r.nes[0x783E] == 2
                assert r.ram(0x6000,0x1800) == saved
                r.nes.load(opening)
        if idx == 59:
            # Both of these flat wall clears used to win. Each must
            # now strand two germs and exhaust the single-wave quota.
            opening = r.nes.save()
            saved = r.ram(0x6000,0x1800)
            for wrong, drop in (([(2,1),(0,0),(4,0),(7,3)], 3),
                                ([(2,0),(0,1),(4,1),(6,0)], 4)):
                play(r,idx,wrong)
                r.step(0,12)
                assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 2
                assert r.nes[0x783E] == 3
                assert f"MISSED DROP {drop:02d}".encode() in nt(r,NT0)
                assert r.ram(0x6000,0x1800) == saved
                r.nes.load(opening)
        play(r,idx,miss)
        assert r.nes[0x781E] == 2 and not r.nes[active_slot_base(r)+offset]
        r.step(0,12)
        assert f"MISSED DROP {len(route):02d}".encode() in nt(r,NT0)[12*32:13*32], idx
        retry_from_result(r)
        play(r,idx,route)
        assert r.nes[0x781E] == 1 and not r.r("P1::vcount")
        assert r.nes[0x783E] == len(route)
        if idx == 57:
            assert r.ram(0x7860,2) == [3,2] and r.ram(0x7858,2) == [1,2]
        r.step(0,12)
        assert b"MISSED DROP" not in nt(r,NT0)
        assert f"ON BEAT: {len(route):02d}/{len(route):02d}".encode() in nt(r,NT0)
        assert r.ram(active_slot_base(r)+offset,4) == [1,4,len(route),2]
        back_to_picker(r)
        select_lesson(r,idx)
        play(r,idx,route)
        assert r.ram(active_slot_base(r)+offset,4) == [1,5,len(route),3]
    r.step(0,8)
    r.press(BTN_START,gap=12)
    assert r.ram(0x7811,2) == [2,64]
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    verify_slot(r,base,23)
    assert r.ram(base+0x15,2) == [64,192]
    assert bytes(r.ram(base+0x80,0x1E0)) == profile[0x80:0x260]
    assert bytes(r.ram(base+0x280,112)) == profile[0x280:0x2F0]
    assert int.from_bytes(r.ram(base+0x2FE,2),"little") > 255
    r.w(base+0x2FF,0)
    r.nes.reset()
    r.step(0,40)
    other = active_slot_base(r)
    verify_slot(r,other,22)
    assert other != base and r.ram(other+0x15,2) == [64,191]
    print("PASS Pulse Lab, 192 stars and rollback after final clock corruption")


if __name__ == "__main__":
    main()
