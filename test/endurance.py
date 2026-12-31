"""Five to seven drops under pressure. Miss the finish, retry, then earn S."""
from training_mode import (Rom, ROM, LAB, BTN_START, BTN_SEL, enter_picker,
                           active_slot_base, select_lesson, retry_from_result, back_to_picker,
                           on_result)
from pause_commentary import nt, NT0
from fellowship import old_profile
from mmc1_sram import SLOT_A, write_sram, slot_crc_python, verify_slot
from puzzle_mode import steer_and_drop

# Opening moves, then the wrong and correct finishes.
DRILLS = [
    ([(0,1),(1,1),(5,0),(6,1)], (0,0), (0,2)),
    ([(0,1),(1,2),(3,2),(4,2)], (2,2), (3,1)),
    ([(0,0),(6,0),(3,0),(0,0)], (6,2), (6,0)),
    ([(3,0),(3,0),(3,0),(3,2),(0,0)], (6,2), (6,0)),
    ([(3,2),(3,0),(3,0),(3,0),(2,0,3)], (3,0), (4,0,3)),
    ([(6,2),(0,1),(6,0),(3,2)], (0,1), (0,3)),
    ([(0,0),(6,0),(4,0),(0,0),(0,0),(2,0)], (6,2), (6,0)),
    ([(4,0),(6,0),(4,0),(6,0),(4,0),(6,0)], (3,0), (3,0,4)),
]


def play(r, idx, moves):
    for turn, move in enumerate(moves):
        assert r.r("mode") == 2, (idx, turn, r.ram(0x7817,9))
        if idx == 55 and 1 <= turn <= 3:
            assert r.nes[0x390] == 2
            for _ in range(480):
                if r.r("P1::state") == 1:
                    break
                r.step()
            assert r.nes[0x7817] == turn
        if idx == 49:
            if turn == 2:
                assert r.ram(0x454, 2) == [0x43, 0x32]  # suspended yellow
            if turn == 3:
                assert r.ram(0x454, 2) == [0, 0] and r.nes[0x46D] == 2
            if turn == 4:
                assert r.ram(0x478, 8) == [1,1,1,7,0,0,0,0]
        steer_and_drop(r,*move)
    for _ in range(300):
        if on_result(r):
            break
        r.step()
    print(idx+1,r.ram(0x7817,9),r.nes[0x783E],r.r("P1::vcount"))
    assert on_result(r) and r.nes[0x7817] == len(moves)


def main():
    r = Rom(ROM, LAB)
    profile = old_profile(r)
    profile[0x15:0x17] = bytes([48,144])
    profile[0x11] = 162
    profile[0xC0:0x162] = bytes([0x85,0x84])*81
    for i, caps in enumerate((2,2,2,1,2,2,3,4,3,3,3,3,1,2,2,4,1,2,2,3,2,3,3,4,1,1,2,2,2,1,3,4)):
        profile[0x1C0+i*4:0x1C4+i*4] = bytes([1,5,caps,3])
    for i in range(48):
        profile[0x280+i*2:0x282+i*2] = (200+i).to_bytes(2,"little")
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    for page in (16,24,32,40,48):
        r.press(BTN_SEL,gap=10)
        assert r.nes[0x7812] == page
    for idx,(start,bad,good) in enumerate(DRILLS,48):
        if idx != 48:
            back_to_picker(r)
        select_lesson(r,idx)
        offset = 0x240+4*(idx-48)
        if idx == 51:
            # An upright triple now clears only one crossing and
            # leaves the second wall blocked on the fourth drop.
            opening = r.nes.save()
            saved = r.ram(0x6000,0x1800)
            play(r,idx,[(3,0),(3,0),(3,1),(4,3),(0,0),(6,0)])
            r.step(0,12)
            assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 4
            assert r.ram(0x7860,6) == [2,2,3,0,2,0]
            assert b"DOWN: MISSED DROP 04" in nt(r,NT0)
            assert r.ram(0x6000,0x1800) == saved
            r.nes.load(opening)
        play(r,idx,start+[bad])
        assert r.nes[0x781E] == 2 and not r.nes[active_slot_base(r)+offset]
        r.step(0,12)
        feedback = nt(r,NT0)[12*32:13*32]
        if idx == 49:
            # Blue clears the last germ in either orientation. A flat
            # finish stacks red on the floor row instead of extending it.
            assert not r.r("P1::vcount") and r.ram(0x478,8) == [1,1,1,0,0,0,0,0]
            assert r.ram(0x470,8) == [0,0,1,0,0,0,0,0]
            assert sum(map(bool, r.ram(0x400,128))) == 4
            assert b"CELLS LEFT: 04" in nt(r, NT0)
            assert b"GERMS CLEARED" in nt(r, NT0)[11*32:12*32]
        if idx in (49,53):  # Empty and single-chain goals allow quiet setups.
            assert b"MISSED DROP" not in feedback
        else:
            assert f"MISSED DROP {len(start)+1:02d}".encode() in feedback, (idx,feedback)
        retry_from_result(r)
        play(r,idx,start+[good])
        assert r.nes[0x781E] == 1 and not r.r("P1::vcount")
        if idx == 49:
            assert not any(r.ram(0x400,128)) and r.nes[0x781B] == 2
        elif idx == 53:
            assert r.nes[0x781B] == 3
        else:
            assert r.nes[0x783E] == len(start)+1
        if idx == 51:
            assert r.ram(0x7860,6) == [2,2,2,4,2,2]
            assert r.ram(0x7858,6) == [1]*6
        assert r.ram(active_slot_base(r)+offset,4) == [1,4,len(start)+1,2]
        back_to_picker(r)
        select_lesson(r,idx)
        play(r,idx,start+[good])
        assert r.ram(active_slot_base(r)+offset,4) == [1,5,len(start)+1,3]
    r.step(0,8)
    r.press(BTN_START,gap=12)
    assert r.ram(0x7811,2) == [2,56]
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    verify_slot(r,base,23)
    assert r.ram(base+0x15,2) == [56,168]
    assert bytes(r.ram(base+0x80,0x1C0)) == profile[0x80:0x240]
    assert bytes(r.ram(base+0x280,96)) == profile[0x280:0x2E0]
    assert int.from_bytes(r.ram(base+0x2EE,2),"little") > 255
    r.w(base+0x2EF,0)
    r.nes.reset()
    r.step(0,40)
    other = active_slot_base(r)
    verify_slot(r,other,22)
    assert other != base and r.ram(other+0x15,2) == [56,167]
    print("PASS Endurance, 168 stars and rollback after clock corruption")


if __name__ == "__main__":
    main()
