#!/usr/bin/env python3
"""Automated emulator test for Med School Residency (Training / Story Mode, Bank 1).
Verifies:
  1. Menu -> TRAINING -> Lesson Picker -> Coach Card -> Active Drill
  2. Completing Lesson 1 (Orientation) with scripted controller inputs (Grade S, 3 stars)
  3. Completing Lesson 4 (2x Chain Reaction) verifying genuine 2-wave gravity cascade
  4. Fail + SELECT instant retry + completion on Lesson 5 (Neck Rescue)
  5. SRAM persistence of cleared count, stars, and per-lesson grades across reset
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_A, BTN_B, BTN_SEL, BTN_START = 0x80, 0x40, 0x20, 0x10
BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 0x08, 0x04, 0x02, 0x01

def to_menu(r):
    r.step(0, 40)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=10)
    assert r.r("mode") == 1, f"expected menu mode=1, got {r.r('mode')}"
    r.step(0, 4)

def active_slot_base(r):
    return 0x6C00 if r.nes[0x7801] == 1 else 0x6000

def steer_and_drop(r, target_x, target_o, max_frames=900):
    """Steer current P1 capsule to (target_x, target_o) and soft-drop until locked & resolved."""
    # Wait for ST_FALL (state == 1) and throw_t == 0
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
            # Wait for clear/gravity/check to finish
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
    # Wait a few more frames for post-lock evaluation
    for _ in range(120):
        if r.r("mode") != 2 or r.r("P1::state") == 0:
            return
        r.step(0)

def main():
    r = Rom(ROM, LAB)
    to_menu(r)
    # Select MODE = TRAINING (4)
    for _ in range(4):
        r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=3)
    assert r.ram(0x0305)[0] == 4, f"expected cfg_mode=4, got {r.ram(0x0305)[0]}"
    r.step(0, 6); r.press(BTN_START, hold=2, gap=8)
    assert r.r("mode") == 3 and r.nes[0x7811] == 1, f"not on TRN_PICK: mode={r.r('mode')} scr={r.nes[0x7811]}"
    print("OK  Entered Residency Lesson Picker (ESCR_TRN_PICK)")

    # Open Coach Card for Lesson 1 (Orientation)
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    assert r.r("mode") == 3 and r.nes[0x7811] == 2, f"not on TRN_COACH: scr={r.nes[0x7811]}"
    print("OK  Opened Mascot Coach Card (Lesson 1 - GRAD)")

    # Launch Lesson 1
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    assert r.r("mode") == 2 and r.nes[0x7810] == 1, f"not playing training: mode={r.r('mode')} exp={r.nes[0x7810]}"
    assert r.r("P1::vcount") == 2, f"expected 2 viruses in Lesson 1, got {r.r('P1::vcount')}"

    # Solve Lesson 1:
    # Cap 1 = id 2 (R-B): place at x=2, o=0 (Red@col 2 clears col 2 Red stack)
    steer_and_drop(r, target_x=2, target_o=0)
    # Cap 2 = id 5 (Y-B): place at x=6, o=2 (Blue@6, Yel@7 -> wait: Yel@4,5,6 -> need Yel@7! o=2 puts A(Yel) at x+1=7!)
    steer_and_drop(r, target_x=7, target_o=1)
    assert r.r("mode") == 3 and r.nes[0x7811] == 3, f"expected TRN_RES after Lesson 1, mode={r.r('mode')} scr={r.nes[0x7811]} vc={r.r('P1::vcount')}"
    assert r.nes[0x781E] == 1, f"Lesson 1 should PASS, got exp_result={r.nes[0x781E]}"
    assert r.nes[0x781F] == 5 and r.nes[0x7829] == 3, f"expected Grade S (5) / 3 stars, got {r.nes[0x781F]}/{r.nes[0x7829]}"
    print("OK  Lesson 1 (Orientation) PASSED: Grade S, 3/3 stars")

    # Back to picker (B), navigate to Lesson 4 (2x Chain Reaction, index 3)
    r.step(0, 6); r.press(BTN_B, hold=2, gap=8)
    assert r.nes[0x7811] == 1
    for _ in range(3):
        r.step(0, 6); r.press(BTN_DOWN, hold=1, gap=4)
    assert r.nes[0x7812] == 3, f"expected exp_lesson=3, got {r.nes[0x7812]}"
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)  # Coach Card
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)  # Start Lesson 4
    assert r.r("mode") == 2 and r.r("P1::vcount") == 2
    # Cap 1 = id 2 (R-B): place vertical o=1 at x=1 (A=Red at bottom (12,1)) -> clears col 1 Red -> unlinks Yel@(13,2) -> 2x gravity chain!
    steer_and_drop(r, target_x=1, target_o=1)
    assert r.r("mode") == 3 and r.nes[0x7811] == 3, f"expected TRN_RES after Lesson 4, mode={r.r('mode')} scr={r.nes[0x7811]}"
    assert r.nes[0x781E] == 1, f"Lesson 4 should PASS, exp_result={r.nes[0x781E]} max_chain={r.nes[0x781B]}"
    assert r.nes[0x781B] >= 2, f"expected 2x chain wave, got {r.nes[0x781B]}"
    print(f"OK  Lesson 4 (2x Chain Reaction) PASSED: max_chain={r.nes[0x781B]}, Grade S")

    # Advance to Lesson 5 (Neck Rescue) via A from result card -> Coach Card -> Start
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    assert r.nes[0x7811] == 2 and r.nes[0x7812] == 4
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    assert r.r("mode") == 2 and r.r("P1::vcount") == 1

    # Test FAIL on Lesson 5: drop away from col 3 (x=0, o=0)
    steer_and_drop(r, target_x=0, target_o=0)
    assert r.r("mode") == 3 and r.nes[0x7811] == 3 and r.nes[0x781E] == 2, f"expected FAIL on Lesson 5, res={r.nes[0x781E]}"
    print("OK  Lesson 5 intentional fail detected (DRILL FAILED)")

    # Retry via SELECT -> live drill -> test in-game SELECT instant retry too!
    r.step(0, 6); r.press(BTN_SEL, hold=2, gap=8)
    assert r.r("mode") == 2 and r.nes[0x781D] == 1
    r.step(0, 6); r.press(BTN_SEL, hold=2, gap=8)
    assert r.r("mode") == 2 and r.nes[0x781D] == 2, f"in-game SELECT should instant-retry (retries={r.nes[0x781D]})"
    # Now solve Lesson 5: Cap 1 = id 1 (R-Y), drop at x=3, o=0 (Red@col 3, row 2 -> clears rows 2..5!)
    steer_and_drop(r, target_x=3, target_o=0)
    assert r.r("mode") == 3 and r.nes[0x7811] == 3 and r.nes[0x781E] == 1, f"Lesson 5 retry should PASS, res={r.nes[0x781E]}"
    assert r.nes[0x781F] == 4, f"expected Grade A (4) after retry, got {r.nes[0x781F]}"
    print("OK  Lesson 5 SELECT instant-retry + PASS verified (Grade A)")

    # Reset NES and verify SRAM persistence!
    r.nes.reset()
    r.step(0, 40)
    base = active_slot_base(r)
    cleared = r.nes[base + 0x15]
    stars = r.nes[base + 0x16]
    g0 = r.nes[base + 0x80 + 0*4 + 1]
    g3 = r.nes[base + 0x80 + 3*4 + 1]
    g4 = r.nes[base + 0x80 + 4*4 + 1]
    assert cleared == 3, f"expected SV_RES_CLEARED=3 after reset, got {cleared}"
    assert stars == 8, f"expected SV_RES_STARS=8 (3+3+2) after reset, got {stars}"
    assert (g0, g3, g4) == (5, 5, 4), f"expected grades (5,5,4), got {(g0,g3,g4)}"
    print(f"OK  SRAM persistence verified across reset (cleared={cleared}/5, stars={stars}/15, grades={g0},{g3},{g4})")
    print("PASS test/training_mode.py")

if __name__ == "__main__":
    main()
