"""Controller launches with known puzzle-selector seeds, independent of game RNG."""
from emu import check_tutor
from puzzle_mode import timed_grade, Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_START, BTN_DOWN, to_menu


def launch(seed, category, difficulty=0):
    r = Rom(ROM, LAB)
    to_menu(r)
    for button in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*((27-category if category < 14 else 16-category) % 27):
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


def check_picker_conflicts():
    from puzzle_mode import BTN_B, BTN_UP, BTN_SEL
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    to_menu(r)
    for key in [BTN_RIGHT]*5 + [BTN_START] + [BTN_RIGHT, BTN_DOWN]*3:
        r.press(key, gap=12)
    for row in range(3):
        start = r.nes.save()
        before = nt(r, NT0)
        if row == 0:
            initial = before
        for one, two in ((BTN_LEFT, BTN_RIGHT), (BTN_UP, BTN_DOWN),
                         (BTN_RIGHT, BTN_B), (BTN_SEL | BTN_RIGHT, BTN_B)):
            r.nes.load(start)
            r.step(one, 2, btn2=two)
            r.step(0, 24)
            if two == BTN_B:
                assert r.r("mode") == 1
                r.press(BTN_START, gap=24)
            assert r.ram(0x7813, 4) == [1,1,25,1], (row,one,two,r.ram(0x7813,3))
            assert nt(r, NT0) == (initial if two == BTN_B else before), (row,one,two)
        r.nes.load(start)
        r.press(BTN_DOWN, gap=12)
    print("PASS Back cancels edits and opposite directions leave all three rows still")


def check_repeat_actions():
    from puzzle_mode import BTN_B, BTN_UP
    r = Rom(ROM, LAB)
    to_menu(r)
    for key in [BTN_RIGHT]*5 + [BTN_START, BTN_UP]:
        r.press(key, gap=12)
    start = r.nes.save()
    for delay, direction in ((18, BTN_RIGHT), (90, BTN_LEFT)):
        r.nes.load(start)
        r.step(direction, delay)
        selected = r.nes[0x7815]
        held = r.nes.save()
        # A control run proves the very next frame would scroll.
        r.step(direction)
        r.step(0, 8)
        assert r.nes[0x7815] != selected
        for key, mode in ((BTN_A, 2), (BTN_START, 2), (BTN_B, 1)):
            r.nes.load(held)
            if delay == 18:
                r.step(direction | key)
            else:
                r.step(direction, btn2=key)
            r.step(0, 24)
            assert r.r("mode") == mode and r.nes[0x7815] == selected, (delay, key)
    print("PASS play and back on slow and accelerated repeat frames")


def check_tier_totals():
    from puzzle_mode import active_slot_base, BTN_UP
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    to_menu(r)
    base = active_slot_base(r) + 0xC0
    # Spread grades across both SRAM pages. Include the last record,
    # one full tier and a decimal carry from 09 to 10.
    for pid in range(252):
        if pid % 18 < 6 or pid in range(6,12) or pid in range(24,28) or pid == 251:
            r.w(base + pid, 0x84 + pid % 2)
    saved = r.ram(0x6000,0x1800)
    for key in [BTN_RIGHT]*5 + [BTN_START]:
        r.press(key,gap=12)
    for category in (15,14):
        r.press(BTN_LEFT,gap=10)
        assert r.nes[0x7813] == category
        r.press(BTN_DOWN,gap=10)
        for pos in (None, 6, 11, 16):
            expected = bytearray(b"SOLVED E:84 M:10 H:01 ")
            if pos is not None:
                expected[pos] = 0x82
            assert nt(r,NT0)[517:539] == expected, nt(r,NT0)[512:544]
            r.press(BTN_RIGHT,gap=8)
        r.press(BTN_UP,gap=8)
    r.press(BTN_LEFT,gap=8)
    assert b"GRADES:" in nt(r,NT0)[512:544]
    assert r.ram(0x6000,0x1800) == saved


def check_hard_run():
    from pause_commentary import nt, NT0
    import json
    import sys
    sys.path.insert(0, "tools")
    from puzzle_mode import (BTN_SEL, active_slot_base, puzzle_records, solve_active,
                             steer_and_drop)
    cases = puzzle_records()
    solutions = json.load(open("test/puzzle_solutions.json"))
    r = launch(17,15,3)
    order = [157,105,179,140,17]
    for turn,pid in enumerate(order):
        if turn:
            r.press(BTN_A, hold=2, gap=14)
        label = f"{pid+1:3} {turn+1}/5".encode()
        assert nt(r,NT0)[162:169] == label, (pid, nt(r,NT0)[160:171])
        solve_active(r,pid,cases[pid],solutions[pid])
        r.step(0,12)
        expected = "END DAILY DOSE" if turn == 4 else f"NEXT CASE #{order[turn+1]+1:02}"
        assert nt(r,NT0)[25*32+4:25*32+29].rstrip() == f"A/START: {expected}".encode()
        assert r.nes[0x7820] == turn and r.nes[0x7815] == pid
        if turn == 0:
            check_tutor(r, 208, 72, cheering=True)
            before = r.ram(0x6000,0x1800)
            # Even reviewing and solving the first case again counts once.
            r.press(BTN_LEFT, hold=2, gap=14)
            r.press(BTN_SEL, hold=2, gap=14)
            assert nt(r,NT0)[162:169] == label
            solve_active(r,pid,cases[pid],solutions[pid])
            r.step(0,12)
            assert r.ram(0x6000,0x1800) == before
        base = active_slot_base(r)
        assert r.ram(base+0x11,4) == [turn+1]*4
        assert r.nes[base+0x18] == pid+1
    r.press(BTN_A,hold=2,gap=14)
    assert r.nes[0x7811] == 4 and r.nes[0x7849] == 3
    assert b"SOLVED E:00 M:00\x82H:05" in nt(r,NT0)
    # Leave the final step for Random without resetting the shared index.
    for button in (BTN_LEFT, BTN_A):
        r.press(button,hold=2,gap=18)
    assert r.r("mode") == 2 and r.nes[0x7813] == 14
    assert nt(r,NT0)[166:169] == b"   "
    drawn = r.nes[0x7815]
    r.nes.reset()
    to_menu(r)
    for btn in [BTN_RIGHT]*5+[BTN_START]:
        r.press(btn,hold=2,gap=14)
    assert r.ram(0x7813,4) == [drawn//18,drawn//6%3,drawn,drawn%6]
    for btn in ([BTN_LEFT]*(drawn//18) + [BTN_DOWN] +
                [BTN_RIGHT]*(2-drawn//6%3) + [BTN_DOWN] +
                [BTN_RIGHT]*(5-drawn%6) + [BTN_A]):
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
    from puzzle_mode import check_case_label
    check_case_label(r, 17)
    check_tutor(r, 208, 72)
    # Another miss changes neither the active slot nor the rollback copy.
    before = r.ram(0x6000,0x1800)
    r.press(BTN_SEL,hold=2,gap=14)
    steer_and_drop(r,3,0)
    r.step(0,16)
    assert r.nes[0x781E] == 2 and r.ram(0x6000,0x1800) == before
    r.press(BTN_A,hold=2,gap=14)
    solve_active(r,17,cases[17],solutions[17])
    r.step(0,12)
    assert r.ram(active_slot_base(r)+0x11,4) == [5,1,5,5]
    assert b"A/START: CASE 1/6 #13" in nt(r,NT0)[25*32:26*32]
    r.press(BTN_START,hold=2,gap=14)
    assert r.r("mode") == 2 and r.ram(0x7813,4) == [0,2,12,0]
    print("PASS Hard run, replay credit across reset and restart after a miss")


def check_repeat_draws():
    import json
    import sys
    sys.path.insert(0, "tools")
    from puzzle_mode import puzzle_records, solve_active, check_case_label
    from pause_commentary import nt, NT0
    cases = puzzle_records()
    solutions = json.load(open("test/puzzle_solutions.json"))
    # Each seed draws the same case twice before the expected next one.
    # In the tiered runs the rejected duplicate can follow off-tier draws.
    for diff,(seed,first,second,state) in enumerate((
            (287,86,129,0x81F2), (70,167,236,0xEC19),
            (9,100,207,0xCFA0), (99,140,194,0xC2E0))):
        r = launch(seed,14,diff)
        solve_active(r,first,cases[first],solutions[first])
        r.step(0,14)
        check_case_label(r, first)
        assert nt(r,NT0)[25*32+4:25*32+29].rstrip() == b"A/START: NEXT CASE"
        r.press(BTN_A,hold=2,gap=14)
        assert r.nes[0x7815] == second, (diff, r.nes[0x7815], second)
        assert r.ram(0x7822,2) == [state&255,state>>8]
        solve_active(r,second,cases[second],solutions[second])
    print("PASS Random Case skips immediate repeats in all four filters")


def check_shorter_rows():
    from pause_commentary import nt, NT0
    from puzzle_mode import BTN_UP
    r = Rom(ROM, LAB)
    to_menu(r)
    for key in [BTN_RIGHT]*5 + [BTN_START]:
        r.press(key, gap=12)
    # Verify the number sign and the relocated top-right corner on
    # the rendered card. Correct text bytes alone cannot catch a tile clash.
    screen = nt(r, NT0)
    for pos, rows in ((screen.index(b"#01"), [2,2,5,2,5,2,2,0]),
                      (32+30, [0,0,4,4,2,2,2,2])):
        row, col = divmod(pos, 32)
        tile = r.frame[row*8:row*8+8, col*8:col*8+8]
        assert (tile != tile[0,0]).any(axis=2).sum(axis=1).tolist() == rows
    # The longest case value ends at column 29. Check every trailing
    # space after changing category and after shortening a mixed draw.
    for key, diff, case in (
        (BTN_LEFT, b"MIXED", b"5-CASE GAUNTLET"),
        (BTN_LEFT, b"MIXED", b"RANDOM / 252"),
        (BTN_DOWN, b"MIXED", b"RANDOM / 252"),
        (BTN_RIGHT, b"EASY", b"RANDOM / 84"),
        (BTN_UP, b"EASY", b"RANDOM / 84"),
        (BTN_RIGHT, b"EASY", b"5-CASE GAUNTLET"),
        (BTN_RIGHT, b"EASY PAR 1", b"1/6 #01 (-)"),
    ):
        r.press(key, gap=8)
        screen = nt(r, NT0)
        for row, value in ((11, diff), (14, case)):
            assert screen[row*32+15:row*32+30] == value.ljust(15), (key,row,screen[row*32:row*32+32])

    # Both new suffixes end beside the border. Check the whole field
    # on arrival and departure, scrolling in both directions.
    field = 11*32 + 15
    border = screen[field+15]
    expected = {3: b"EASY PAR 1", 4: b"EASY PAR 1 NECK", 5: b"EASY PAR 2",
                10: b"EASY PAR 2 3L", 11: b"EASY PAR 2 0PCS", 12: b"EASY PAR 2 3L"}
    for key, sequence in ((BTN_RIGHT, range(1,13)), (BTN_LEFT, range(11,2,-1))):
        for cat in sequence:
            r.press(key, gap=8)
            screen = nt(r, NT0)
            if cat in expected:
                actual = screen[field:field+15]
                assert actual == expected[cat].ljust(15), (cat, actual)
                assert screen[field+15] == border


def check_tutor_clearance():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    to_menu(r)
    for key in [BTN_RIGHT]*5 + [BTN_START]:
        r.press(key, gap=12)
    # Nametable text can be correct while the tutor hides its last digits.
    # Check every background tile intersected by each of the six sprites.
    for category in range(27):
        screen = nt(r, NT0)
        check_tutor(r, 216, 56)
        for i in range(6):
            top, tile, _, left = r.ram(0x200+4*i,4)
            assert tile == 0xF4+i
            top += 1
            assert top <= 232 and left <= 248
            for row in range(top//8, (top+7)//8+1):
                for col in range(left//8, (left+7)//8+1):
                    assert screen[row*32+col] == 32, (category,row,col,screen[row*32:row*32+32])
        r.press(BTN_RIGHT, gap=8)
    print("PASS tutor leaves selector labels clear in all categories")


def check_picker_improvement():
    from puzzle_mode import BTN_SEL, BTN_UP, active_slot_base, puzzle_records
    from pause_commentary import nt, NT0

    r = Rom(ROM, LAB)
    to_menu(r)
    def tap(key):
        r.press(key, hold=2, gap=10)

    for btn in [BTN_RIGHT]*5 + [BTN_START]:
        tap(btn)
    assert b"SEL:NEW   DOWN+SEL:IMPROVE" in nt(r,NT0)[27*32:28*32]
    base = active_slot_base(r)+0xC0
    for i in range(252):
        r.w(base+i,0 if i%2 else 0x85)
    tap(BTN_SEL | BTN_DOWN | BTN_A)
    assert r.r("mode") == 3 and nt(r,NT0)[517:539] == b"NONE D-A  \x82\xf4 - \xf4 - \xf4 -"
    r.w(base+251,0x81)
    r.w(base,0x84)
    start = r.nes.save()
    # Search all 251 other cases. The current A comes last after wrap.
    tap(BTN_SEL | BTN_DOWN)
    assert r.ram(0x7813,4) == [13,2,251,5] and b"#252 (D)" in nt(r,NT0)
    tap(BTN_SEL | BTN_DOWN)
    assert r.nes[0x7815] == 0 and b"#01 (A)" in nt(r,NT0)
    # A held DOWN on pad two and a fresh SELECT on pad one.
    r.nes.load(start)
    r.step(0,3,btn2=BTN_DOWN)
    r.step(BTN_SEL,btn2=BTN_DOWN)
    r.step(BTN_START)
    r.step(0,24)
    assert r.r("mode") == 2 and r.nes[0x7815] == 251
    cases = puzzle_records()
    assert [(i,v) for i,v in enumerate(r.ram(0x400,128)) if v] == sorted(cases[251]["cells"])
    r.nes.load(start)
    r.step(BTN_DOWN|BTN_SEL,btn2=BTN_UP)
    r.step(0,10)
    assert r.nes[0x7815] == 1, "opposite directions must leave SELECT searching unsolved"
    for category in (15,14):
        r.nes.load(start)
        for _ in range(16-category):
            tap(BTN_LEFT)
        tap(BTN_DOWN)
        for tier in range(3):
            tap(BTN_RIGHT)
            state = r.nes.save()
            # The first and last cases in other tiers cannot satisfy this search.
            r.w(base,0x85)
            r.w(base+251,0x85)
            r.w(base+(tier+1)%3*6,0x83)
            tap(BTN_DOWN|BTN_SEL|BTN_A)
            assert r.r("mode") == 3 and r.nes[0x7813] == category
            assert nt(r,NT0)[517:539] == b"NONE D-A".ljust(22)
            target = 239+tier*6
            r.w(base+target,0x82)
            saved = r.ram(0x6000,0x1800)
            tap(BTN_DOWN|BTN_SEL|BTN_A)
            r.step(0,20)
            assert r.r("mode") == 2 and r.ram(0x7813,4) == [13,tier,target,5]
            check_bookmark_save(r,saved,target)
            r.nes.load(state)
    print("PASS picker improvement wrap, held DOWN and every Random and Daily filter")


def check_filtered_search():
    from puzzle_mode import BTN_SEL, BTN_UP, BTN_B, active_slot_base, puzzle_records
    from pause_commentary import nt, NT0
    cases = puzzle_records()

    for category in (14, 15):
        r = Rom(ROM, LAB)
        to_menu(r)
        def tap(key):
            r.press(key, hold=2, gap=10)

        for key in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*(16-category):
            tap(key)
        tap(BTN_UP)
        assert r.nes[0x7825] == 1, "UP landed on read-only case count"
        tap(BTN_DOWN)
        assert r.nes[0x7825] == 0
        tap(BTN_DOWN)
        base = active_slot_base(r)+0xC0
        for tier in range(3):
            tap(BTN_RIGHT)
            assert r.nes[0x7849] == tier+1
            for pid in range(252):
                r.w(base+pid, 0x85 if pid%18//6 == tier else 0)
            before = r.ram(0x6000,0x1800)
            tap(BTN_SEL)
            assert r.nes[0x7813] == category and r.nes[0x7825] == 1
            assert r.ram(0x6000,0x1800) == before
            assert nt(r,NT0)[517:539] == b"TIER CLEAR".ljust(22)
            tap(BTN_UP)
            assert b"SOLVED" in nt(r,NT0)[517:539]
            tap(BTN_DOWN)
            # No match must never turn a confirm into an unrelated draw.
            state = r.nes.save()
            tap(BTN_SEL | BTN_A)
            assert r.r("mode") == 3 and b"TIER CLEAR" in nt(r,NT0)
            tap(BTN_SEL | BTN_B)
            assert r.r("mode") == 1
            r.nes.load(state)
            last = 239+tier*6
            r.w(base+last, 0)
            before_launch = r.ram(0x6000,0x1800)
            state = r.nes.save()
            tap(BTN_SEL)
            assert r.ram(0x7813,4) == [13,tier,last,5]
            assert f"#{last+1} (-)".encode() in nt(r,NT0)
            # Resolve the search first, even at the final case in a tier.
            for key in (BTN_A, BTN_START):
                r.nes.load(state)
                if key == BTN_A:
                    tap(BTN_SEL | key)
                else:
                    r.step(BTN_SEL, 2, btn2=key)
                r.step(0, 24)
                assert r.r("mode") == 2 and r.ram(0x7813,4) == [13,tier,last,5]
                cells = [(i,v) for i,v in enumerate(r.ram(0x400,128)) if v]
                assert cells == sorted(cases[last]["cells"])
                check_bookmark_save(r,before_launch,r.nes[0x7815])
            r.nes.load(state)
            first = tier*6
            r.w(base+first, 0)
            state = r.nes.save()
            tap(BTN_SEL)
            assert r.ram(0x7813,4) == [0,tier,first,0]
            r.nes.load(state)
        # Keep holding RIGHT while jumping from HARD to MIXED to case 1.
        # The old repeat timer must not start moving the CASE cursor.
        r.step(BTN_RIGHT, 10)
        assert r.nes[0x7849] == 0
        r.step(BTN_RIGHT | BTN_SEL, 2)
        r.step(BTN_RIGHT, 34)
        assert r.ram(0x7813,4) == [0,0,0,0]
        assert r.nes[0x7825] == 2
        r.step(0, 5)
        tap(BTN_RIGHT)
        assert r.nes[0x7815] == 1
        for pid in range(252):
            r.w(base+pid, 0x85)
        tap(BTN_SEL)
        screen = nt(r,NT0)
        assert screen[517:539] == b"ALL SOLVED \xf4\x82\xf4 \xf4 \xf4 \xf4 \xf4"
        assert b"#02 (\xf4)" in screen, screen[448:480]
        tap(BTN_UP)
        assert b"GRADES:" in nt(r,NT0)[517:539]
        tap(BTN_UP)
        tap(BTN_LEFT)
        tap(BTN_SEL)
        assert nt(r,NT0)[517:539] == b"ALL SOLVED".ljust(22)

        # Mixed starts before case 1. Search the whole file, then
        # confirm on the other pad on the very next frame.
        r.w(base+251,0)
        before_launch = r.ram(0x6000,0x1800)
        r.step(BTN_SEL)
        r.step(0, btn2=BTN_A)
        r.step(0,24)
        assert r.r("mode") == 2 and r.ram(0x7813,4) == [13,2,251,5]
        cells = [(i,v) for i,v in enumerate(r.ram(0x400,128)) if v]
        assert cells == sorted(cases[251]["cells"])
        check_bookmark_save(r,before_launch,r.nes[0x7815])
    print("PASS filtered SELECT, full tiers and two-row navigation")


def check_replay_updates():
    import json
    import sys
    sys.path.insert(0, "tools")
    from puzzle_mode import (BTN_B, BTN_SEL, active_slot_base, puzzle_records, solve_active)
    from mmc1_sram import verify_slot

    # Seed 17 starts both Hard draw modes on the same case. A retry earns A,
    # a fresh attempt improves it to S, and Daily still deserves its first point.
    r = launch(17,14,3)
    pid = 157
    case = puzzle_records()[pid]
    solution = json.load(open("test/puzzle_solutions.json"))[pid]
    # Even with an eligible grade, a draw cannot leave for practice.
    r.w(active_slot_base(r)+0x11,1)
    r.w(active_slot_base(r)+0xC0+251,0x84)
    original = r.ram(0x6000,0x1800)
    r.press(BTN_SEL, hold=2, gap=18)
    for turn, (grade, daily) in enumerate(((4,0), (5,0), (5,1), (5,1), (5,1))):
        if turn:
            r.press(BTN_B, hold=2, gap=14)
            if turn == 2:
                r.press(BTN_RIGHT, hold=2, gap=12)
            r.w(0x7822,17)
            r.w(0x7823,0)
            r.press(BTN_A, hold=2, gap=24)
        if turn == 4:
            r.press(BTN_SEL, hold=2, gap=18)
        solve_active(r,pid,case,solution)
        r.step(0,14)
        base = active_slot_base(r)
        verify_slot(r,base)
        assert r.ram(base+0x11,4) == [2,1,1,daily], turn
        assert r.nes[base+0xC0+pid] == 0x80+grade, turn
        after = r.ram(0x6000,0x1800)
        assert (after == original) == (turn >= 3), turn
        from pause_commentary import nt, NT0
        assert r.nes[0x781F] == (4 if turn == 4 else grade)
        assert (b"BEST GRADE:   \xf4" in nt(r,NT0)) == (turn == 4)
        assert b"NEXT UNSOLVED" not in nt(r,NT0)
        assert b"IMPROVE" not in nt(r,NT0)
        r.press(BTN_DOWN,hold=2,gap=12)
        r.press(BTN_RIGHT,hold=2,gap=12)
        assert r.nes[0x7811] == 5 and r.nes[0x7815] == pid
        original = after
    print("PASS grade and Daily upgrades on repeated case, no duplicate save")


def check_next_unsolved():
    import json
    import sys
    sys.path.insert(0, "tools")
    from puzzle_mode import BTN_SEL, active_slot_base, puzzle_records, solve_active
    from pause_commentary import nt, NT0
    from mmc1_sram import verify_slot

    r = Rom(ROM, LAB)
    to_menu(r)
    for btn in [BTN_RIGHT]*5 + [BTN_START, BTN_DOWN, BTN_LEFT, BTN_DOWN, BTN_LEFT]:
        r.press(btn, hold=2, gap=12)
    base = active_slot_base(r)
    r.w(base+0x11,249)
    for pid in range(252):
        r.w(base+0xC0+pid,0 if pid in (3,17,20) else 0x85)
    r.press(BTN_A,hold=2,gap=24)
    r.press(BTN_SEL,hold=2,gap=24)
    cases = puzzle_records()
    solutions = json.load(open("test/puzzle_solutions.json"))
    for count,pid in enumerate((17,20,3),250):
        assert r.ram(0x7813,4) == [pid//18,pid//6%3,pid,pid%6], (pid,r.ram(0x7810,16))
        solve_active(r,pid,cases[pid],solutions[pid])
        r.step(0,16)
        base = active_slot_base(r)
        verify_slot(r,base)
        assert r.nes[base+0x11] == count
        assert r.nes[base+0xC0+pid] == (0x84 if pid == 17 else 0x80+timed_grade(r))
        screen = nt(r,NT0)
        assert (b"RIGHT: NEXT UNSOLVED" in screen) == (count < 252)
        if count < 252:
            dest = 21 if pid == 17 else 4
            assert f"RIGHT: NEXT UNSOLVED #{dest:02}".encode() in screen
            assert r.nes[0x7815] == pid  # preview must not advance the list
        # Case 18 has the only A. It should not offer itself, but both
        # the wrap from 21 and forward search from 4 should find it.
        assert (b"DOWN: IMPROVE #18" in screen) == (pid != 17), screen[608:640]
        before = r.ram(0x6000,0x1800)
        r.press(BTN_RIGHT,hold=2,gap=24)
        if count < 252:
            check_bookmark_save(r,before,dest-1)
        else:
            assert r.ram(0x6000,0x1800) == before
    assert r.nes[0x7811] == 5 and r.nes[0x7815] == 3
    score = r.nes.save()
    r.press(BTN_DOWN,hold=2,gap=24)
    assert r.r("mode") == 2 and r.ram(0x7813,4) == [0,2,17,5]
    assert not r.nes[0x781D]
    check_bookmark_save(r,before,17)
    # The last record is in a different SRAM page. Confirm all three
    # digits and both ends of the selected bucket before restoring.
    start = r.nes.save()
    r.w(active_slot_base(r)+0xC0+251,0)
    r.w(active_slot_base(r)+0x11,251)
    solve_active(r,17,cases[17],solutions[17])
    r.step(0,16)
    assert nt(r,NT0)[21*32+5:21*32+30] == b"RIGHT: NEXT UNSOLVED #252"
    assert r.nes[0x7815] == 17
    r.press(BTN_RIGHT,hold=2,gap=24)
    assert r.r("mode") == 2 and r.ram(0x7813,4) == [13,2,251,5]
    assert [(i,v) for i,v in enumerate(r.ram(0x400,128)) if v] == sorted(cases[251]["cells"])
    r.nes.load(start)
    r.w(active_slot_base(r)+0xC0+251,0x84)
    solve_active(r,17,cases[17],solutions[17])
    r.step(0,16)
    assert b"DOWN: IMPROVE #252" in nt(r,NT0)
    r.step(0,2,BTN_DOWN)
    r.step(0,24)
    assert r.r("mode") == 2 and r.ram(0x7813,4) == [13,2,251,5]
    assert [(i,v) for i,v in enumerate(r.ram(0x400,128)) if v] == sorted(cases[251]["cells"])
    r.nes.load(start)
    solve_active(r,17,cases[17],solutions[17])
    r.step(0,16)
    base = active_slot_base(r)
    verify_slot(r,base)
    assert r.nes[base+0x11] == 252 and r.nes[base+0xC0+17] == 0x80+timed_grade(r)
    assert b"IMPROVE" not in nt(r,NT0)
    r.press(BTN_DOWN,hold=2,gap=16)
    assert r.nes[0x7811] == 5 and r.nes[0x7815] == 17
    r.nes.load(score)
    r.press(BTN_A,hold=2,gap=24)
    assert r.r("mode") == 2 and r.nes[0x7815] == 4
    print("PASS next unsolved skips grades, crosses categories, wraps and stops")


def check_picker_axes():
    from puzzle_mode import BTN_UP
    r = Rom(ROM, LAB)
    to_menu(r)
    for key in [BTN_RIGHT]*5 + [BTN_START, BTN_DOWN, BTN_DOWN]:
        r.press(key, hold=2, gap=15)
    for a,b in ((BTN_RIGHT,BTN_LEFT),(BTN_LEFT,BTN_RIGHT),(BTN_DOWN,BTN_UP)):
        r.step(a, 24, b)
        assert (r.r("pad1"),r.r("pad2")) == (a,b)
        assert r.ram(0x7813,4) == [0,0,0,0] and r.nes[0x7825] == 2
        r.step(0,6)
    # Independent axes still combine. Change row first and edit that field.
    r.step(BTN_UP, 2, BTN_RIGHT)
    r.step(0,6)
    assert r.ram(0x7813,4) == [0,1,6,0] and r.nes[0x7825] == 1
    # One pad holding Left cannot suppress a fresh Right on the other.
    r.step(BTN_LEFT, 3)
    assert r.nes[0x7814] == 0
    r.step(BTN_LEFT, 3, BTN_RIGHT)
    assert r.nes[0x7814] == 1


def main():
    check_picker_axes()
    check_next_unsolved()
    # $FC falls outside the complete bucket. $8F maps to case 144.
    random_case = launch(3655, 14)
    assert random_case.ram(0x7822, 2) == [0x1B, 0x8F]
    assert random_case.nes[0x7815] == 143
    assert random_case.nes[0x7818] == 4 and random_case.nes[0x781A] == 4
    assert random_case.r("P1::vcount") > 0

    # $FC is rejected and $FB reaches the very last case.
    last = launch(15010, 14)
    assert last.ram(0x7822, 2) == [0x4C,0xFB]
    assert last.nes[0x7815] == 251 and last.ram(0x7818,3) == [4,10,1]

    # $BA now belongs to Pulse Check. Accept four distinct high categories.
    daily = launch(0x23, 15)
    assert daily.ram(0x782A, 5) == [186,179,79,199,221]
    assert daily.ram(0x7822, 2) == [0x8A,0xDD]

    # The last Triple Play case can appear in the middle of a mixed run.
    daily = launch(1, 15)
    assert daily.ram(0x782A, 5) == [129, 96, 233, 46, 181]
    assert daily.nes[0x7815] == 129
    assert daily.ram(0x7822, 2) == [0x9E, 0xB5]
    # Span low and high categories in one run, including Triple Play.
    daily = launch(17, 15)
    assert daily.ram(0x782A, 5) == [157, 105, 179, 220, 200]
    assert daily.nes[0x7815] == 157
    assert daily.ram(0x7822, 2) == [0x36, 0xC8]
    # Before slot five, cases 59, 131, 26 and 8 revisit each of the four
    # prior specialties with a different case ID. Skip all four.
    daily = launch(2427, 15)
    assert daily.ram(0x782A, 5) == [21, 134, 55, 16, 156]
    assert daily.ram(0x7822, 2) == [0x99, 0x9C]
    # All five Daily slots must obey the chosen band, even after removing
    # a duplicate specialty. Random uses exactly the same first draw.
    for diff, (picks,final) in enumerate((
            ([220,163,200,147,90], 0x5A2A),
            ([170,227,154,45,187], 0xBBBD),
            ([157,105,179,140,17], 0x11FB)),1):
        daily = launch(17,15,diff)
        assert daily.ram(0x782A,5) == picks
        assert daily.ram(0x7822,2) == [final & 255,final >> 8]
        assert daily.r("P1::speed") == diff-1
        random_case = launch(17,14,diff)
        assert random_case.nes[0x7815] == picks[0]
    print("PASS Random Case rejection, case 252 and Daily Dose without replacement")


def check_bookmark_save(r, before, pid):
    from mmc1_sram import verify_slot
    from puzzle_mode import active_slot_base
    base = active_slot_base(r)
    verify_slot(r,base)
    source = 0xC00 if base == 0x6000 else 0
    assert r.ram(0x6000+source,0xC00) == before[source:source+0xC00]
    payload = before[source:source+0xC00]
    payload[0x19] = pid+1
    # Returning to a timed case must preserve the high byte of its best.
    payload[0x800+pid] = max(1, payload[0x800+pid])
    assert r.ram(base+16,0xBF0) == payload[16:]


def check_last_case():
    from puzzle_mode import BTN_B, BTN_UP, BTN_SEL, active_slot_base
    from mmc1_sram import write_sram
    from pause_commentary import nt,NT0

    def boot(image):
        r = Rom(ROM,LAB)
        write_sram(r,0x6000,image)
        to_menu(r)
        for key in [BTN_RIGHT]*5+[BTN_START]:
            r.press(key,gap=14)
        return r

    # A populated pre-bookmark save has a streak and grades but no
    # last case. SELECT with UP must leave the selection alone.
    from mmc1_sram import slot_crc_python
    old = boot(bytes(0x1800))
    base = active_slot_base(old)
    old.w(base+0x11,1)
    old.w(base+0x12,1)
    old.w(base+0x13,1)
    old.w(base+0x18,1)
    old.w(base+0xC0,0x85)
    write_sram(old,base+10,slot_crc_python(old,base).to_bytes(2,"little"))
    r = boot(old.ram(0x6000,0x1800))
    r.press(BTN_UP|BTN_SEL,gap=8)
    assert b"#01 (\xf4)" in nt(r,NT0)
    for key in (BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT):
        r.press(key,gap=10)
    assert b"#252 (-)" in nt(r,NT0)
    before = r.ram(0x6000,0x1800)
    # A power cut on each frame of the first launch may reveal only
    # the untouched profile or the complete new case and attempt flag.
    seen = set()
    for tick in range(16):
        r.step(0 if tick else BTN_A)
        image = r.ram(0x6000,0x1800)
        restarted = boot(image)
        slot = active_slot_base(restarted)
        status = (restarted.nes[slot+0x19],restarted.nes[slot+0x800+251])
        assert status in ((0,0),(252,1))
        assert restarted.nes[slot+0xC0] == 0x85
        seen.add(status)
        if r.r("mode") == 2:
            break
    assert seen == {(0,0),(252,1)}
    r.step(0,12)
    check_bookmark_save(r,before,251)
    saved = r.ram(0x6000,0x1800)
    # Power cut while playing. Restore only the two battery slots.
    cold = boot(saved)
    for key in (BTN_START,BTN_B,BTN_LEFT,BTN_B,BTN_START):
        r.press(key,gap=16)
    for game in (r,cold):
        assert game.ram(0x7813,4) == [13,2,251,5]
        assert b"#252 (!)" in nt(game,NT0)
        game.press(BTN_LEFT,gap=10)
        assert b"#234 (-)" in nt(game,NT0)
        game.press(BTN_UP|BTN_SEL,gap=10)
        assert b"#252 (!)" in nt(game,NT0)
        game.press(BTN_A,gap=18)
        assert game.r("mode") == 2 and game.ram(0x6000,0x1800) == saved
    r.press(BTN_START,gap=10)
    r.press(BTN_B,gap=16)
    for key in (BTN_DOWN,BTN_DOWN,BTN_LEFT,BTN_A):
        r.press(key,gap=16)
    check_bookmark_save(r,saved,250)
    image = r.ram(0x6000,0x1800)
    latest = boot(image)
    assert b"#251 (!)" in nt(latest,NT0) and b"! !" in nt(latest,NT0)
    image[active_slot_base(r)-0x6000+0x19] ^= 1
    rollback = boot(image)
    assert b"#252 (!)" in nt(rollback,NT0)
    print("PASS attempted cases, cold boot, setup reentry, LAST and CRC rollback")


if __name__ == "__main__":
    check_last_case()
    check_repeat_actions()
    check_picker_conflicts()
    check_tier_totals()
    check_tutor_clearance()
    check_shorter_rows()
    check_picker_improvement()
    check_filtered_search()
    main()
    check_hard_run()
    check_repeat_draws()
    check_replay_updates()
