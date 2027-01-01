#!/usr/bin/env python3
"""Automated emulator test for Med School Residency (Training / Story Mode, Bank 1).
Residency lessons 1–16. See fellowship.py for lessons 17–24 and chief_rounds.py for 25–32.
Verifies:
  1. Menu -> TRAINING -> Lesson Picker -> Coach Card -> Active Drill
  2. Lesson 1 (Orientation) solved with scripted inputs (Grade S, 3 stars)
  3. Lesson 4 (Horizontal Clear): flat capsule shaves both sides of the row;
     standing it up fails the drill
  4. Lesson 5 (Vertical Drill): upright capsule clears the column; a flat drop fails
  5. Lesson 6 (Junk Capsule Park): the blue clear wastes a turn; parking flat
     lifts the next pair to the target row
  6. Lesson 7 (2x Chain Reaction) genuine 2-wave cascade
  7. Lesson 8 (Build a 3x Combo): player stages the bridge and the overhang, then
     triggers a 3-wave cascade. Triggering before staging fails.
  8. Lesson 9 (Neck Rescue): fail + SELECT instant retry + completion
  9. SRAM persistence of cleared count, stars, and per-lesson grades (incl. lessons 6..9)
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom, check_tutor, check_next_box

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_A, BTN_B, BTN_SEL, BTN_START = 0x80, 0x40, 0x20, 0x10
BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 0x08, 0x04, 0x02, 0x01
TRN_LESSONS = 85

def first_after(r):
    """Read the first resolved review board, inferring partners from anchors."""
    board = []
    for pair in r.ram(0x7d40,64):
        for code in (pair & 15, pair >> 4):
            if code < 13:
                board.append((0,1,2,3,5,6,7,17,18,19,65,66,67)[code])
            else:
                left = len(board) % 8 and board[-1] >= 0x40
                board.append((0x30 if left else 0x20) + code - 12)
    return board


def to_menu(r):
    r.step(0, 40)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=10)
    assert r.r("mode") == 1, f"expected menu mode=1, got {r.r('mode')}"
    r.step(0, 4)

def active_slot_base(r):
    return 0x6C00 if r.nes[0x7801] == 1 else 0x6000

def steer_and_drop(r, target_x, target_o, max_frames=900):
    """Steer current P1 capsule to (target_x, target_o) and soft-drop until locked & resolved."""
    for _ in range(120):
        if r.r("mode") != 2:
            return
        if r.r("P1::state") == 1 and r.r("P1::throw_t") == 0:
            break
        r.step(0)
    assert r.r("P1::state") == 1, f"never reached ST_FALL, state={r.r('P1::state')}"
    for f in range(max_frames):
        if r.r("mode") != 2:
            return
        st = r.r("P1::state")
        if st != 1:
            r.step(0)
            if r.r("mode") != 2:
                return
            if r.r("P1::state") == 0:
                return
            continue
        px = r.r("P1::px")
        po = r.r("P1::po")
        btn = 0
        if po != target_o:
            if f % 2 == 0:
                btn = BTN_A
        elif px > target_x:
            if f % 2 == 0:
                btn = BTN_LEFT
        elif px < target_x:
            if f % 2 == 0:
                btn = BTN_RIGHT
        else:
            btn = BTN_DOWN
        r.step(btn)
    for _ in range(120):
        if r.r("mode") != 2 or r.r("P1::state") == 0:
            return
        r.step(0)

def back_to_picker(r):
    r.step(0, 6); r.press(BTN_B, hold=2, gap=8)
    assert r.nes[0x7811] == 1, f"expected picker, scr={r.nes[0x7811]}"

def wait_for_play(r):
    # Random board initialization can take several frames before the
    # staged preset replaces it, especially at higher lesson numbers.
    for _ in range(60):
        if r.r("mode") == 2:
            return
        r.step(0)
    raise AssertionError(f"drill did not start, screen={r.nes[0x7811]}")


def select_lesson(r, idx):
    """From the picker, move the cursor to lesson idx, open the coach card and start."""
    cur = r.nes[0x7812]
    while cur != idx:
        if (idx - cur) % TRN_LESSONS <= TRN_LESSONS // 2:
            r.step(0, 6); r.press(BTN_DOWN, hold=1, gap=4)
            cur = (cur + 1) % TRN_LESSONS
        else:
            r.step(0, 6); r.press(BTN_UP, hold=1, gap=4)
            cur = (cur - 1) % TRN_LESSONS
    assert r.nes[0x7812] == idx, f"expected exp_lesson={idx}, got {r.nes[0x7812]}"
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)  # Coach Card
    assert r.nes[0x7811] == 2, f"not on coach card, scr={r.nes[0x7811]}"
    check_tutor(r, 208, 36)
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)  # Start
    wait_for_play(r)
    assert r.nes[0x7810] == 1, f"not playing training lesson {idx}"
    assert r.nes[0x7812] == idx

def on_result(r):
    return r.r("mode") == 3 and r.nes[0x7811] == 3

def retry_from_result(r):
    r.step(0, 6); r.press(BTN_SEL, hold=2, gap=8)
    wait_for_play(r)

def enter_picker(r):
    to_menu(r)
    for _ in range(4):
        r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=3)
    assert r.ram(0x0305)[0] == 4, f"expected cfg_mode=4, got {r.ram(0x0305)[0]}"
    r.step(0, 6); r.press(BTN_START, hold=2, gap=8)
    assert r.r("mode") == 3 and r.nes[0x7811] == 1, f"not on TRN_PICK: mode={r.r('mode')} scr={r.nes[0x7811]}"
    print("OK  Entered Residency Lesson Picker (ESCR_TRN_PICK)")


def legacy_save(final_moves):
    """Load a v1 nine-lesson profile and write the last reserved record."""
    from mmc1_sram import SLOT_A, SLOT_B, SLOT_SIZE, slot_crc_python, verify_slot, write_sram
    r = Rom(ROM, LAB)
    profile = bytearray(SLOT_SIZE)
    profile[:16] = b"MSAV\x01\x00\x07\x00\xf0\x0b\x00\x00OK!\x00"
    profile[0x15:0x17] = bytes([9, 27])
    for i, caps in enumerate((2, 1, 2, 1, 1, 2, 1, 3, 1)):
        profile[0x80+i*4:0x84+i*4] = bytes([1, 5, caps, 3])
    profile[0x11] = 2
    profile[0xC0], profile[0x119] = 0x85, 0x84
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2, "little"))
    enter_picker(r)
    verify_slot(r, SLOT_A, 7)
    select_lesson(r, 15)
    for move in final_moves:
        steer_and_drop(r, *move)
    assert on_result(r) and r.nes[0x781E] == 1
    r.nes.reset()
    r.step(0, 40)
    assert active_slot_base(r) == SLOT_B
    verify_slot(r, SLOT_B, 8)
    assert r.ram(SLOT_B+0x15, 2) == [10, 30]
    assert bytes(r.ram(SLOT_B+0x80, 60)) == profile[0x80:0xBC]
    assert r.ram(SLOT_B+0xBC, 4) == [1, 5, 4, 3]
    assert bytes(r.ram(SLOT_B+0xC0, 90)) == profile[0xC0:0x11A]
    print("OK  Nine-lesson v1 save retained grades and both puzzle boundaries")


def reject_center_drop(r):
    start = r.nes.save()
    saved = r.ram(0x6000,0x1800)
    for _ in range(90):
        r.step(BTN_DOWN,6)
        if on_result(r):
            break
    assert on_result(r) and r.nes[0x781E] == 2, r.nes[0x7812]
    assert r.ram(0x6000,0x1800) == saved
    r.nes.load(start)


def check_opposing_edges(r):
    from pause_commentary import nt, NT0
    # Conflicts must not open a review, change the case or start a race.
    before = nt(r, NT0)
    state = r.ram(0x7810, 6)
    for one, two in ((BTN_UP, BTN_DOWN), (BTN_RIGHT, BTN_LEFT)):
        r.step(one, 2, btn2=two)
        r.step(0, 14)
        assert r.ram(0x7810, 6) == state and nt(r, NT0) == before, (one, two)


def check_picker_edges():
    r = Rom(ROM, LAB)
    enter_picker(r)
    from pause_commentary import nt, NT0
    # With no completed lessons, LEFT has no target. A simultaneous
    # Back from the other controller still needs to reach setup.
    start = r.nes.save()
    for edit in (BTN_LEFT, BTN_DOWN, BTN_UP | BTN_SEL):
        r.nes.load(start)
        r.step(edit, 2, btn2=BTN_B)
        r.step(0, 24)
        assert r.r("mode") == 1
        r.press(BTN_START, gap=24)
        assert r.nes[0x7811] == 1 and r.nes[0x7812] == 0, (edit,r.nes[0x7812])
    r.nes.load(start)
    screen = nt(r, NT0)
    for row, title in ((11, b"JUNK CAPSULE PARK"), (12, b"2X CHAIN REACTION")):
        assert screen[row*32+8:row*32+30] == title + b" (-) "
    for one, two, expected in (
        (BTN_UP, BTN_DOWN, 0),
        (BTN_RIGHT, BTN_LEFT | BTN_DOWN, 1),
        (BTN_UP | BTN_SEL, BTN_DOWN, 16),
        (BTN_DOWN | BTN_A, BTN_UP, 16),
    ):
        r.step(one, 3, two)
        r.step(0, 10)
        assert r.nes[0x7812] == expected, (one, two, r.nes[0x7812])
    assert r.nes[0x7811] == 2  # A still opens the selected coach card
    check_opposing_edges(r)
    r.press(BTN_RIGHT, gap=14)
    check_opposing_edges(r)
    # A still works on the study card when the two directions cancel.
    r.step(BTN_UP | BTN_A, 2, btn2=BTN_DOWN)
    wait_for_play(r)
    assert r.nes[0x785F] == 0


def check_picker_release():
    # The first-page par row stages text even on entry. Pressing A
    # before releasing the menu START must leave the picker open.
    r = Rom(ROM, LAB)
    to_menu(r)
    for _ in range(4):
        r.press(BTN_RIGHT, gap=10)
    r.step(BTN_START, 20)
    assert r.nes[0x7811] == 1
    r.step(BTN_START | BTN_A, 12)
    assert r.nes[0x7811] == 1
    r.step(0, 4)
    r.press(BTN_A, gap=12)
    assert r.nes[0x7811] == 2


def main():
    check_picker_release()
    from pause_commentary import nt, NT0
    check_picker_edges()
    r = Rom(ROM, LAB)
    enter_picker(r)
    # Cursor wraps through all 85 lessons
    r.step(0, 6); r.press(BTN_UP, hold=1, gap=4)
    assert r.nes[0x7812] == TRN_LESSONS - 1, f"UP from lesson 1 should wrap to lesson {TRN_LESSONS}, got {r.nes[0x7812]}"
    r.step(0, 6); r.press(BTN_DOWN, hold=1, gap=4)
    assert r.nes[0x7812] == 0
    print(f"OK  Picker wraps across {TRN_LESSONS} lessons")

    # Lesson 1 Orientation
    select_lesson(r, 0)
    assert r.r("P1::vcount") == 2, f"expected 2 viruses in Lesson 1, got {r.r('P1::vcount')}"
    check_next_box(r)
    steer_and_drop(r, target_x=2, target_o=0)
    steer_and_drop(r, target_x=7, target_o=1)
    assert on_result(r) and r.nes[0x781E] == 1, f"Lesson 1 should PASS, res={r.nes[0x781E]}"
    r.step(0, 12)
    check_tutor(r, 208, 72, cheering=True)
    assert r.nes[0x781F] == 5 and r.nes[0x7829] == 3
    print("OK  Lesson 1 (Orientation) PASSED: Grade S, 3/3 stars")

    # A straight drop with the right colors hits the roof. Sliding
    # without turning the capsule also misses the red row.
    from puzzle_mode import steer_and_drop as play
    back_to_picker(r)
    select_lesson(r, 1)
    reject_center_drop(r)
    for move in [(3,2), (3,0,4)]:
        play(r,*move)
        assert on_result(r) and r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
        retry_from_result(r)
    play(r, 3, 2, 4)
    assert on_result(r) and r.nes[0x781E] == 1

    # Repeat the first placement despite the reversed preview.
    back_to_picker(r)
    select_lesson(r, 2)
    reject_center_drop(r)
    play(r, 2, 0)
    play(r, 2, 0)
    assert on_result(r) and r.nes[0x781E] == 2 and r.r("P1::vcount") == 2
    retry_from_result(r)
    play(r, 2, 0)
    play(r, 2, 2)
    assert on_result(r) and r.nes[0x781E] == 1 and r.nes[0x781C] == 2
    print("OK  Lessons 2 and 3 require rotation under a roof and reading NEXT")

    # Lesson 4 Horizontal Clear (index 3)
    back_to_picker(r)
    select_lesson(r, 3)
    reject_center_drop(r)
    assert r.r("P1::vcount") == 2
    steer_and_drop(r, target_x=3, target_o=1)   # standing up in the gap: does not shave both sides
    assert on_result(r) and r.nes[0x781E] == 2, f"vertical drop should fail Horizontal Clear, res={r.nes[0x781E]}"
    r.step(0, 12)
    check_tutor(r, 208, 72)
    assert nt(r,NT0)[354:378] == b"LAST LINES: 00 WAVES: 00"
    retry_from_result(r)
    steer_and_drop(r, target_x=3, target_o=2)   # flat R-Y across cols 3-4
    assert on_result(r) and r.nes[0x781E] == 1, f"flat drop should pass Horizontal Clear, res={r.nes[0x781E]} vc={r.r('P1::vcount')}"
    assert r.r("P1::vcount") == 0
    r.step(0,12)
    assert nt(r,NT0)[354:378] == b"LAST LINES: 02 WAVES: 01"
    print("OK  Lesson 4 (Horizontal Clear) flat drop PASSED, upright drop failed")

    # Lesson 5 Vertical Drill (index 4)
    back_to_picker(r)
    select_lesson(r, 4)
    assert r.r("P1::vcount") == 2
    steer_and_drop(r, target_x=0, target_o=1)
    assert on_result(r) and r.nes[0x781E] == 2
    assert r.nes[0x781B] == 1 and r.r("P1::vcount") == 2
    retry_from_result(r)
    steer_and_drop(r, target_x=5, target_o=0)   # flat: one red lands beside the column
    assert on_result(r) and r.nes[0x781E] == 2, f"flat drop should fail Vertical Drill, res={r.nes[0x781E]}"
    retry_from_result(r)
    steer_and_drop(r, target_x=6, target_o=1)   # upright R-R in col 6
    assert on_result(r) and r.nes[0x781E] == 1, f"upright drop should pass Vertical Drill, res={r.nes[0x781E]}"
    assert r.nes[0x781B] == 1 and r.nes[0x781C] == 2
    print("OK  Lesson 5 crossing cleared both lines, decoy and flat drops failed")

    # Lesson 6 Junk Capsule Park (index 5)
    back_to_picker(r)
    select_lesson(r, 5)
    assert r.r("P1::vcount") == 1
    steer_and_drop(r, target_x=5, target_o=0)  # easy blue clear on the right
    assert r.r("mode") == 2 and r.nes[0x781B] == 1
    assert all(not r.nes[0x400+row*8+6] for row in range(13,16))
    steer_and_drop(r, target_x=0, target_o=0)
    assert on_result(r) and r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
    retry_from_result(r)
    steer_and_drop(r, target_x=0, target_o=1)  # correct wall, wrong height
    steer_and_drop(r, target_x=0, target_o=0)
    assert on_result(r) and r.nes[0x781E] == 2
    retry_from_result(r)
    steer_and_drop(r, target_x=0, target_o=0)
    assert r.ram(0x400+15*8,2) == [0x42,0x33]
    steer_and_drop(r, target_x=0, target_o=0)
    assert on_result(r) and r.nes[0x781E] == 1
    assert not r.r("P1::vcount") and r.ram(0x400+14*8,4) == [0]*4
    print("OK  Lesson 6 blue decoy and upright park failed, flat support passed")

    # Lesson 7 2x Chain (index 6)
    back_to_picker(r)
    select_lesson(r, 6)
    assert r.r("P1::vcount") == 3
    # The old trigger still makes two waves but leaves the blue germ.
    steer_and_drop(r, target_x=1, target_o=1)
    assert on_result(r) and r.nes[0x781E] == 2
    assert r.nes[0x781B] == 2 and r.r("P1::vcount") == 1
    retry_from_result(r)
    steer_and_drop(r, target_x=0, target_o=2)
    assert on_result(r) and r.nes[0x781E] == 1
    assert r.nes[0x781B] == 2 and r.nes[0x781C] == 3
    print("OK  Lesson 7 single trigger failed, double trigger cascaded")

    # Lesson 8 Build a 3x Combo (index 7)
    back_to_picker(r)
    select_lesson(r, 7)
    assert r.r("P1::vcount") == 5, f"expected 5 viruses, got {r.r('P1::vcount')}"
    assert r.nes[0x7818] == 3, f"expected par 3, got {r.nes[0x7818]}"
    # Taking the exposed yellow row immediately spends the second
    # wave. Follow with the intended blue bridge and red trigger.
    steer_and_drop(r, target_x=2, target_o=3)
    assert r.r("P1::vcount") == 4 and r.nes[0x7858] == 1
    steer_and_drop(r, target_x=5, target_o=0)
    steer_and_drop(r, target_x=1, target_o=1)
    r.step(0,12)
    assert not r.r("P1::vcount")
    assert r.ram(0x7858,3) == [1,1,1] and r.ram(0x7860,3) == [1,2,1]
    assert b"GERMS CLEARED" in nt(r,NT0) and b"BEST CHAIN: 01/03" in nt(r,NT0)
    assert not r.nes[active_slot_base(r)+0x80+7*4]
    assert on_result(r) and r.nes[0x781E] == 2, f"triggering before staging should fail 3x lesson, res={r.nes[0x781E]} waves={r.nes[0x781B]}"
    retry_from_result(r)
    steer_and_drop(r, target_x=1, target_o=0)   # stage red-yellow bridge
    assert r.r("mode") == 2, "staging capsule 1 should not end the drill"
    steer_and_drop(r, target_x=5, target_o=0)   # stage blue overhang
    assert r.r("mode") == 2, "staging capsule 2 should not end the drill"
    steer_and_drop(r, target_x=1, target_o=1)   # trigger
    assert on_result(r) and r.nes[0x781E] == 1, f"staged 3x combo should PASS, res={r.nes[0x781E]} waves={r.nes[0x781B]} vc={r.r('P1::vcount')}"
    assert r.ram(0x7858,3) == [0,0,3]
    assert r.ram(0x7860,3) == [0,0,4]
    assert r.ram(0x781B,2) == [3,4]
    assert r.r("P1::vcount") == 0
    print(f"OK  Lesson 8 (Build a 3x Combo) staged setup PASSED: max_chain={r.nes[0x781B]}; early trigger failed")

    # Lesson 9 Neck Rescue (index 8)
    back_to_picker(r)
    select_lesson(r, 8)
    opening = r.nes.save()
    steer_and_drop(r, target_x=3, target_o=0)
    r.step(0,14)
    assert b"BLOCK AT COL 4 ROW 3" in nt(r,NT0)[9*32:10*32]
    assert b"NECK BLOCKED: 03" in nt(r,NT0)[11*32:12*32]
    assert b"GERMS LEFT: 02" in nt(r,NT0)[21*32:22*32]
    r.nes.load(opening)
    reject_center_drop(r)
    assert r.r("P1::vcount") == 2
    # A center flip frees the neck but strands the yellow germ.
    steer_and_drop(r, target_x=3, target_o=2)
    assert on_result(r) and r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
    r.step(0,14)
    assert b"BLOCK AT" not in nt(r,NT0)
    assert b"NECK BLOCKED: 00" in nt(r,NT0)[11*32:12*32]
    assert b"GERMS LEFT: 01" in nt(r,NT0)[21*32:22*32]
    retry_from_result(r)
    r.step(0, 6); r.press(BTN_SEL, hold=2, gap=8)
    assert r.r("mode") == 2, "in-game SELECT should instant-retry"
    steer_and_drop(r, target_x=2, target_o=0)
    assert on_result(r) and r.nes[0x781E] == 1 and r.nes[0x781B] == 2
    assert not any(r.nes[0x400+row*8+x] for row in range(4) for x in (3,4))
    assert r.nes[0x781F] == 4, f"expected Grade A after retry, got {r.nes[0x781F]}"
    print("OK  Lesson 9 (Neck Rescue) SELECT instant-retry + PASS verified (Grade A)")

    # Wrong plan first, then solve the same board on retry. The third
    # coordinate is the entry column. The fourth changes the slide height.
    drills = [
        ([(2,2),(3,0)], [(1,0),(3,0)]),  # clear two but separate the reds
        ([(6,1),(2,1)], [(6,1),(6,1)]),  # close only the exposed row
        ([(6,0),(2,0)], [(2,2),(2,0)]),  # the wall double releases nothing
        ([(3,0,4)], [(3,0,4,13)]),       # a floor slide misses the raised gap
        ([(3,0,2)], [(4,3,3)]),          # flat slide clears only yellow
        ([(3,2)], [(2,2),(7,1)]),        # plug the spawn row
        ([(0,0),(5,0),(1,0),(6,1)], [(0,1),(5,0),(1,0),(6,1)]),
    ]
    for idx, (mistake, solution) in enumerate(drills, 9):
        back_to_picker(r)
        select_lesson(r, idx)
        assert r.nes[0x7818] == len(solution)
        assert r.r("P1::speed") == (2 if idx >= 13 else 1)
        for move in mistake:
            play(r, *move)
        r.step(0, 12)
        assert on_result(r) and r.nes[0x781E] == 2, (idx, r.r("mode"), r.nes[0x781E])
        if idx == 9:
            assert r.ram(0x7860,2) == [2,1]
            assert r.r("P1::vcount") == 1 and r.nes[0x400+11*8+1] == 5
        if idx == 10:
            # The exposed end also completes the row, but the germ
            # below the former yellow cap remains at the bottom.
            assert r.ram(0x7860,2) == [1,1]
            assert r.r("P1::vcount") == 1 and r.nes[0x47E] == 5
            assert b"GERMS LEFT: 01" in nt(r,NT0)
        if idx == 11:
            assert r.ram(0x7860,2) == [2,0] and r.r("P1::vcount") == 2
            assert r.nes[0x400+12*8+1] == 0x43 and r.nes[0x400+11*8+4] == 0x33
        if idx == 13:
            assert r.r("P1::vcount") == 1 and r.nes[0x781B] == 1
        assert r.nes[0x7817] == len(mistake), idx
        assert r.nes[active_slot_base(r) + 0x80 + idx*4] == 0
        if idx == 15:
            # The flat yellow releases blue but covers it. The right
            # wall leaves it hanging. Neither lets wave three fire.
            assert r.ram(0x7858,4) == [1,0,0,2] and r.r("P1::vcount") == 1
            assert first_after(r)[12*8+1] == 2
        retry_from_result(r)
        if idx == 15:
            for move in [(7,1)] + solution[1:]:
                play(r, *move)
            assert on_result(r) and r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
            assert r.ram(0x7858,4) == [1,0,0,2]
            assert first_after(r)[11*8+1] == 0x33
            retry_from_result(r)
        if idx == 14:
            # The old straight drop leaves the yellow tower intact.
            play(r, 3, 0)
            play(r, 7, 1)
            r.step(0, 12)
            assert on_result(r) and r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
            retry_from_result(r)
        for move in solution:
            assert r.r("mode") == 2
            play(r, *move)
        assert on_result(r) and r.nes[0x781E] == 1, idx
        assert r.r("P1::vcount") == 0 and r.nes[0x7817] == len(solution)
        assert r.nes[0x781F] == 4 and r.nes[0x7829] == 2
        if idx == 15:
            assert r.ram(0x7858,4) == [1,0,0,3]
            assert first_after(r)[12*8+1] == 0 and first_after(r)[13*8+1] == 3
        if idx in (9,10,11):
            expected_lines = {9:[2,2], 10:[1,2], 11:[2,1]}
            assert r.ram(0x7860,2) == expected_lines[idx], idx
        if idx == 11:
            # The first resolved snapshot now has a two-wide gap.
            assert first_after(r)[13*8:13*8+6] == [7,3,0,0,3,7]
            assert r.ram(0x400+13*8,6) == [0]*6
        if idx == 9:
            assert r.ram(0x7870,2) == [9,9]
            # The first clear leaves the two-wide shaft open. Drop
            # through it and slide twice to match from underneath.
            retry_from_result(r)
            play(r,1,0)
            play(r,3,0,1,12)
            r.step(0,12)
            assert on_result(r) and r.nes[0x781E] == 1
            assert r.ram(0x7860,2) == [2,2]
            assert r.ram(0x7870,2) == [9,13] and r.nes[0x7869] == 4
        print(f"OK  Lesson {idx+1} failed then passed")
    assert r.nes[0x781B] >= 3

    r.nes.reset()
    r.step(0, 40)
    base = active_slot_base(r)
    cleared = r.nes[base + 0x15]
    stars = r.nes[base + 0x16]
    grades = [r.nes[base + 0x80 + i*4 + 1] for i in range(16)]
    # Only Orientation was solved without retrying.
    assert cleared == 16, f"expected SV_RES_CLEARED=16 after reset, got {cleared}"
    assert stars == 33, f"expected SV_RES_STARS=33 after reset, got {stars}"
    assert grades == [5] + [4]*15, f"unexpected grades {grades}"
    print(f"OK  SRAM persistence verified across reset (cleared={cleared}/85, stars={stars}, grades={grades})")
    legacy_save(drills[-1][1])
    print("PASS test/training_mode.py")

if __name__ == "__main__":
    main()
