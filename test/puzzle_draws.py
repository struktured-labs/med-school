"""Controller launches with known puzzle-selector seeds, independent of game RNG."""
from puzzle_mode import Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_START, BTN_DOWN, to_menu


def launch(seed, category, difficulty=0):
    r = Rom(ROM, LAB)
    to_menu(r)
    for button in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*(13-category):
        r.press(button, hold=2, gap=12)
    assert r.nes[0x7813] == category
    if difficulty:
        r.press(BTN_DOWN,hold=1,gap=5)
        for btn in ([BTN_LEFT] if difficulty == 3 else [BTN_RIGHT]*difficulty):
            r.press(btn,hold=1,gap=5)
        assert r.nes[0x7849] == difficulty
    # Fix only the independent selector seed. Let the ROM draw the cases.
    r.w(0x7822, seed & 255)
    r.w(0x7823, seed >> 8)
    r.press(BTN_A, hold=2, gap=24)
    assert r.r("mode") == 2 and r.nes[0x7810] == 2
    return r


def check_hard_run():
    import json
    import sys
    sys.path.insert(0, "tools")
    from puzzle_mode import (BTN_SEL, active_slot_base, puzzle_records, solve_active,
                             steer_and_drop)
    cases = puzzle_records()
    solutions = json.load(open("test/puzzle_solutions.json"))
    r = launch(17,12,3)
    order = [157,105,179,140,17]
    for turn,pid in enumerate(order):
        if turn:
            r.press(BTN_A, hold=2, gap=14)
        solve_active(r,pid,cases[pid],solutions[pid])
        r.step(0,12)
        if turn == 0:
            # Even reviewing and solving the first case again counts once.
            r.press(BTN_LEFT, hold=2, gap=14)
            r.press(BTN_SEL, hold=2, gap=14)
            solve_active(r,pid,cases[pid],solutions[pid])
            r.step(0,12)
        base = active_slot_base(r)
        assert r.ram(base+0x11,4) == [turn+1]*4
        assert r.nes[base+0x18] == pid+1
    r.press(BTN_A,hold=2,gap=14)
    assert r.nes[0x7811] == 4 and r.nes[0x7849] == 3
    r.nes.reset()
    to_menu(r)
    for btn in [BTN_RIGHT]*5+[BTN_START,BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT,BTN_A]:
        r.press(btn,hold=2,gap=14)
    assert not r.nes[0x7849]
    solve_active(r,17,cases[17],solutions[17])
    r.step(0,12)
    assert r.ram(active_slot_base(r)+0x11,4) == [5]*4
    r.press(BTN_SEL,hold=2,gap=14)
    steer_and_drop(r,3,0)
    r.step(0,16)
    base = active_slot_base(r)
    assert r.nes[0x781E] == 2 and r.ram(base+0x11,4) == [5,0,5,5]
    assert r.nes[base+0x18] == 0
    r.press(BTN_A,hold=2,gap=14)
    solve_active(r,17,cases[17],solutions[17])
    r.step(0,12)
    assert r.ram(active_slot_base(r)+0x11,4) == [5,1,5,5]
    print("PASS Hard run, replay credit across reset and restart after a miss")


def main():
    # $E5 falls outside the complete bucket. $8F maps to case 144.
    random_case = launch(0x0482, 11)
    assert random_case.ram(0x7822, 2) == [0xBA, 0x8F]
    assert random_case.nes[0x7815] == 143
    assert random_case.nes[0x7818] == 4 and random_case.nes[0x781A] == 4
    assert random_case.r("P1::vcount") > 0

    # $FD is rejected and $C5 reaches the very last case.
    last = launch(1103, 11)
    assert last.ram(0x7822, 2) == [0xD7,0xC5]
    assert last.nes[0x7815] == 197 and last.ram(0x7818,3) == [5,9,5]

    # $BA now belongs to Pulse Check. Accept three distinct high categories.
    daily = launch(0x23, 12)
    assert daily.ram(0x782A, 5) == [186,179,79,158,53]
    assert daily.ram(0x7822, 2) == [0xE8,0x35]

    # Reject repeated category 47 after accepting 181.
    daily = launch(1, 12)
    assert daily.ram(0x782A, 5) == [129, 96, 46, 181, 69]
    assert daily.nes[0x7815] == 129
    assert daily.ram(0x7822, 2) == [0xF9, 0x45]
    # Accept both high categories then reject 170, 163 and 154,
    # which would duplicate them before the fourth pick.
    daily = launch(17, 12)
    assert daily.ram(0x782A, 5) == [157, 105, 179, 140, 45]
    assert daily.nes[0x7815] == 157
    assert daily.ram(0x7822, 2) == [0x8E, 0x2D]
    # All five Daily slots must obey the chosen band, even after removing
    # a duplicate specialty. Random uses exactly the same first draw.
    for diff, (picks,final) in enumerate((
            ([163,147,90,110,57], 0x39AB),
            ([170,154,45,187,97], 0x6172),
            ([157,105,179,140,17], 0x11FB)),1):
        daily = launch(17,12,diff)
        assert daily.ram(0x782A,5) == picks
        assert daily.ram(0x7822,2) == [final & 255,final >> 8]
        assert daily.r("P1::speed") == diff-1
        random_case = launch(17,11,diff)
        assert random_case.nes[0x7815] == picks[0]
    print("PASS Random Case rejection, case 198 and Daily Dose without replacement")


if __name__ == "__main__":
    main()
    check_hard_run()
