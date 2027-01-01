"""Exercise STILL using pad input only, including every numbered case."""
import json
from pathlib import Path
import sys

sys.path[:0] = ["test", "tools"]
import gen_puzzles as gp
from mmc1_sram import verify_slot, write_sram
from pause_commentary import nt, NT0
from puzzle_mode import (timed_grade, Rom, ROM, LAB, BTN_A, BTN_B, BTN_LEFT, BTN_RIGHT, BTN_UP,
                         BTN_DOWN, BTN_SEL, BTN_START, to_menu, active_slot_base,
                         puzzle_records)


def picker(image=None):
    r = Rom(ROM, LAB)
    if image:
        write_sram(r, 0x6000, image)
    to_menu(r)
    for key in [BTN_RIGHT]*5+[BTN_START]:
        r.press(key, gap=14)
    return r


def pose(r):
    return tuple(r.r("P1::"+k) for k in ("px", "py", "po"))


def wait_pair(r):
    for _ in range(1200):
        if r.r("mode") == 2 and r.r("P1::state") == 1 and not r.r("P1::throw_t"):
            assert pose(r) == (3, 0, 0)
            return
        r.step()
    raise AssertionError(("no pair", r.ram(0x7810, 16)))


def result(r):
    for _ in range(1200):
        if r.nes[0x7811] == 5:
            r.step(0, 16)
            return nt(r, NT0)
        r.step()
    raise AssertionError(("no verdict", r.ram(0x7810, 16)))


def check_hud(r, pid, paused=False):
    board = nt(r, NT0)
    assert board[760:764] == bytes((0x22,0x23,0x24,0x25))
    for y,word in enumerate((b"STEP", b"THEN", b"LOCK"),24):
        assert board[y*32+24:y*32+28] == word
    assert board[129:138].strip() == b"STILL"
    assert board[162:165] == f"{pid+1:02}".rjust(3).encode(), (pid, board[161:170])
    assert board[225:234].strip() == bytes((0xbd, 0x76, 0x77, 0x76, 0xdd, 0xbe))
    assert board[257:266].strip() == (b"RETRY" if paused else b"DROP")


def play(r, pid, rec, moves, grade=5, step_lock=False, pause_plan=False):
    board = [0]*128
    for c, value in rec["cells"]:
        board[c] = value
    assert len(moves) == rec["par"]
    buttons = dict(A=BTN_A, B=BTN_B, L=BTN_LEFT, R=BTN_RIGHT)
    low = 0
    for n, move in enumerate(moves):
        wait_pair(r)
        assert r.ram(0x400, 128) == board and r.nes[0x7815] == pid, (pid, n)
        check_hud(r, pid)
        if pause_plan:
            from preset_status import check_pause_strip
            live = nt(r, NT0)
            r.press(BTN_START)
            check_pause_strip(r, rec["queue"][n:rec["par"]])
            r.press(BTN_START)
            restored = nt(r, NT0)
            assert restored[140:180] == live[140:180]
            assert restored[960:] == live[960:]
        for row, key in gp.controller_route(board, tuple(move)):
            for y in range(pose(r)[1], row):
                r.press(BTN_DOWN, hold=1, gap=1)
                assert pose(r)[1] == y+1, (pid, n, move, pose(r))
            assert pose(r)[1] == row
            low += row > 0
            r.press(buttons[key], hold=1, gap=1)
        if step_lock:
            for y in range(pose(r)[1], move[1]):
                r.press(BTN_DOWN, hold=1, gap=1)
                assert pose(r)[1] == y+1 and r.r("P1::state") == 1
            assert pose(r) == tuple(move) and gp.is_grounded(board, *pose(r))
        r.step(BTN_DOWN if step_lock else BTN_SEL)
        assert r.r("P1::state") == 2 and not r.r("paused"), (pid,n,move)
        r.step()
        assert pose(r) == tuple(move), (pid, n, pose(r), move)
        board, _, _ = gp.lock_capsule(board, rec["queue"][n], *move)
    card = result(r)
    grade = timed_grade(r, grade)
    assert b"STILL MODE" in card and b"CASE SOLVED!" in card, (pid, card)
    assert r.ram(0x400, 128) == board and r.ram(0x781E, 2) == [1, grade], pid
    assert r.nes[0x7817] == len(moves) and not r.nes[0x787E], pid
    base = active_slot_base(r)
    assert r.nes[base+0x9C0+pid] == (0x80 | grade), pid
    return low


def check_ledge_lock():
    # Hard case 17. Walk to it with the pad, then use several real
    # contacts as opportunities to turn or slide under a shelf.
    for variant in ("medschool", "medschool_pastel"):
        r = Rom(f"build/{variant}.nes", f"build/{variant}.labels")
        to_menu(r)
        for key in [BTN_RIGHT]*5 + [BTN_START, BTN_START, BTN_DOWN, BTN_LEFT,
                                     BTN_DOWN, BTN_LEFT, BTN_LEFT, BTN_A]:
            r.press(key, gap=18)
        wait_pair(r)
        assert r.nes[0x7815] == 16
        board = r.ram(0x400, 128)
        start = r.nes.save()
        for port in (1, 2):
            r.nes.load(start)

            def hold(key, ticks):
                r.step(key if port == 1 else 0, ticks, key if port == 2 else 0)

            for steps, key, target in ((3, BTN_RIGHT, (4,3,0)), (4, BTN_LEFT, (3,7,0)),
                                       (0, BTN_B, (3,7,1)), (4, BTN_LEFT, (2,11,1)),
                                       (1, BTN_LEFT, (1,12,1))):
                for _ in range(steps):
                    r.step(0, 2)
                    hold(BTN_DOWN, 4)
                assert gp.is_grounded(board, *pose(r))
                # Roll from DOWN to LEFT without lifting the D-pad.
                if target == (1,12,1):
                    hold(BTN_DOWN, 50)
                    assert pose(r) == (2,12,1)
                    assert not gp.can_place(board, 1, 11, 1)
                    key |= BTN_DOWN
                hold(key, 4)
                r.step(0, 3)
                assert pose(r) == target and r.r("P1::state") == 1
                assert not r.nes[0x7817] and r.ram(0x400,128) == board

            resting = r.nes.save()
            for key in (BTN_DOWN, BTN_SEL, BTN_UP|BTN_SEL, BTN_LEFT|BTN_SEL,
                        BTN_DOWN|BTN_SEL, BTN_START|BTN_SEL):
                r.nes.load(resting)
                hold(key, 1)
                assert r.r("P1::state") == 2 and pose(r) == (1,12,1), (port,key)
                assert not r.r("paused") and not r.nes[0x781D]
                locked = r.ram(0x400,128)
                assert [i for i in range(128) if board[i] != locked[i]] == [89,97]
                hold(key, 8)
                assert b"CASE SOLVED!" in result(r)
                assert r.nes[0x7817] == 1 and not r.nes[0x787F]
                assert r.nes[active_slot_base(r)+0x9C0+16] == 0x80+timed_grade(r)
    print("PASS case 17 ledges, held DOWN, underhang, lock chords and saved S on both ports")


def check_landing(r):
    """Hold only the final pair while either half of the bottle updates."""
    start = r.nes.save()
    for delay in (0, 1):
        for turn in (0, BTN_A, BTN_B):
            r.nes.load(start)
            r.press(BTN_LEFT)
            if turn:
                r.press(turn)
            r.step(0, 8+delay)
            # Both halves stay visible at column 2, even above the rim.
            if turn:
                assert r.ram(0x204, 1) == [71]
            x, y, rotation = pose(r)
            assert (x, y) == (2, 0)
            board = r.ram(0x400, 128)
            while gp.can_place(board, x, y+1, rotation):
                y += 1
            assert y > 1
            assert r.frame[80:88, 112:120, :3].max() > 60
            r.step(BTN_SEL)
            assert pose(r) == (x, y, rotation)
            r.step()
            assert r.frame[80:88, 112:128, :3].max() < 60, (delay, turn)
            for col, row in ((x, y), (x, y-1) if turn else (x+1, y)):
                px, py = 96+8*col, 80+8*row
                assert r.frame[py:py+8, px:px+8, :3].max() > 60, (delay, turn, col, row)
    r.nes.load(start)
    # A chord while airborne drops from the current pose. No sideways
    # move, picker shortcut, pause or retry can take the SELECT edge.
    for port in (1,2):
        for extra in (BTN_UP, BTN_LEFT, BTN_RIGHT, BTN_DOWN, BTN_START, BTN_A, BTN_B):
            r.nes.load(start)
            x,y,o = pose(r)
            board = r.ram(0x400,128)
            while gp.can_place(board,x,y+1,o):
                y += 1
            chord = BTN_SEL | extra
            r.step(chord if port == 1 else 0, btn2=chord if port == 2 else 0)
            assert y > 0 and pose(r) == (x,y,o) and r.r("P1::state") == 2
            assert not r.r("paused") and not r.nes[0x781D]
    r.nes.load(start)
    print("PASS hard drop, SELECT chords and both landing halves")


def check_lock_resume():
    # Case 19 has a second turn. Pause immediately after hard drop,
    # before both halves of the bottle have reached the background.
    r = picker()
    r.press(BTN_LEFT | BTN_SEL, gap=18)
    r.press(BTN_RIGHT, gap=18)
    assert r.nes[0x7815] == 18
    r.press(BTN_A, gap=11)
    wait_pair(r)
    r.press(BTN_LEFT)
    initial = r.nes.save()
    for delay in (0, 1):
        r.nes.load(initial)
        r.step(0, 8+delay)
        r.step(BTN_SEL)
        x, y, orientation = pose(r)
        assert x == 2 and y >= 8 and orientation == 0
        assert r.r("P1::state") == 2
        cells = r.ram(0x400+y*8+x, 2)
        assert all(cells)
        for tick, key in enumerate((BTN_START, 0, 0, 0, 0, BTN_START, 0, 0, 0)):
            frame = r.step(key)
            assert bool(r.r("paused")) == (tick < 5)
            for col in (x, x+1):
                pixels = frame[80+y*8:88+y*8, 96+col*8:104+col*8, :3]
                assert pixels.max() > 60, (delay, col, r.r("paused"), r.r("P1::state"))
        assert not r.r("paused") and r.r("P1::state") == 1
        assert r.ram(0x400+y*8+x, 2) == cells
    print("PASS Puzzle pause at lock keeps both halves visible through resume")


def check_edges():
    r = picker()
    r.press(BTN_LEFT | BTN_SEL, gap=18)
    r.press(BTN_A, gap=11)
    for _ in range(80):
        if r.r("P1::throw_t") == 2:
            break
        r.step()
    assert r.r("P1::throw_t") == 2
    before = r.nes.save()
    moves = {BTN_LEFT: (2, 0, 0), BTN_RIGHT: (4, 0, 0), BTN_DOWN: (3, 1, 0),
             BTN_A: (3, 0, 3), BTN_B: (3, 0, 1), BTN_UP: (3, 0, 0), BTN_SEL: None}
    for port in (1, 2):
        for key, expected in moves.items():
            for delay in range(5):
                r.nes.load(before)
                if delay:
                    r.step(0, delay)
                r.step(key if port == 1 else 0, btn2=key if port == 2 else 0)
                r.step(0, 5)
                if key == BTN_SEL:
                    assert (r.r("P1::state") != 1) == (delay >= 2)
                else:
                    assert pose(r) == (expected if delay >= 2 else (3, 0, 0)), (port, delay, key)
    r.nes.load(before)
    wait_pair(r)
    r.press(BTN_START, gap=8)
    paused = r.nes.save()
    for port in (1, 2):
        for key in (BTN_START, BTN_SEL):
            r.nes.load(paused)
            r.step(key if port == 1 else 0, 85, btn2=key if port == 2 else 0)
            assert not r.r("paused") and r.r("P1::state") == 1
            assert pose(r) == (3, 0, 0) and not r.nes[0x7817]
            assert r.nes[0x787F] == int(key == BTN_START)
    print("PASS 70 taps across the throw boundary and held retry/resume on both ports")


def check_picker_ink():
    # Check the actual rendered colors. Correct attributes alone would
    # miss a palette alias or a blank font in one of the variants.
    for variant in ("medschool", "medschool_pastel"):
        r = Rom(f"build/{variant}.nes", f"build/{variant}.labels")
        to_menu(r)
        for key in [BTN_RIGHT]*5 + [BTN_START]:
            r.press(key, gap=14)

        def ink(y, word):
            line = nt(r, NT0)[32*y:32*y+32]
            x = line.index(word)
            colors = {tuple(px) for row in r.frame[y*8:y*8+8, x*8:(x+len(word))*8]
                      for px in row if any(px)}
            assert len(colors) == 1, (variant, word, colors)
            return colors.pop()

        gold, white = ink(4, b"START"), ink(4, b"FALL")
        # A raw '+' in nametable memory used to draw a border tee.
        # Check the inset cross and its color on both chord labels.
        for y in (25, 27):
            line = nt(r, NT0)[y*32:(y+1)*32]
            x = line.index(b"+")
            glyph = r.frame[8*y:8*y+8, 8*x:8*x+8]
            assert glyph.any(axis=2).sum(axis=1).tolist() == [0,1,1,5,1,1,0,0]
            assert ink(y, b"+") == gold
        assert gold != white
        assert ink(6, b"GOAL") == ink(25, b"A") == ink(27, b"SEL") == gold
        assert ink(6, b"CLEAR") == ink(25, b"PLAY") == ink(27, b"NEW") == white
        r.press(BTN_START, gap=16)
        assert ink(18, b"DOWN") == ink(19, b"A/B") == ink(18, b"SEL") == gold
        assert ink(18, b"STEP OR LOCK") == ink(19, b"TURN") == ink(18, b"DROP") == white
        assert ink(19, b"L/R") == gold and ink(19, b"MOVE") == white
        r.press(BTN_A, gap=24)
        wait_pair(r)
        r.press(BTN_START, gap=12)
        assert r.r("paused") and not r.r("pc_view")
        # Inverted B and SELECT must have a continuous light top edge
        # and dark letter strokes, unlike the regular action text.
        for y, x, width in ((22, 2, 1), (7, 2, 6)):
            cap = r.frame[y*8:y*8+7, x*8:(x+width)*8]
            assert cap[0].min() > 190, (variant, y)
            for i in range(width):
                assert cap[1:, i*8:i*8+8].min() == 0, (variant, y, i)
        assert b":LIST" in nt(r, NT0)[22*32:23*32]


def check_selector():
    for port in (1, 2):
        r = picker()
        for key in (BTN_RIGHT, BTN_DOWN, BTN_RIGHT, BTN_DOWN, BTN_RIGHT):
            r.press(key, gap=10)
        selection = r.ram(0x7813, 4)
        assert selection == [1,1,25,1], selection
        for stationary in (True, False):
            # A held START must change the setting once without launching.
            r.step(BTN_START if port == 1 else 0, 50, BTN_START if port == 2 else 0)
            r.step(0, 10)
            assert r.r("mode") == 3 and r.nes[0x7811] == 4
            assert r.ram(0x7813, 4) == selection
            page = nt(r, NT0)
            label = b"START:FALL  NORMAL >STILL" if stationary else b"START:FALL >NORMAL  STILL"
            assert page[132:157] == label, page[128:160]
            # Each two-column group uses the selected gold or inactive cyan.
            def color(x):
                return (page[968+x//4] >> (x & 2)) & 3
            assert all(color(x) == 1 for x in range(4,9))
            assert all(color(x) == (2 if stationary else 1) for x in range(16,22))
            assert all(color(x) == (1 if stationary else 2) for x in range(24,29))
            verify_slot(r, active_slot_base(r))
            cold = picker(r.ram(0x6000,0x1800))
            assert nt(cold,NT0)[132:157] == label
            cold.press(BTN_A, gap=18)
            wait_pair(cold)
            cold.step(0, 110)
            assert (pose(cold)[1] == 0) == stationary
    print("PASS one-button fall choice on both ports, colors, cold boot, motion")


def check_speed_badge():
    from fellowship import frames

    r = picker()
    for key in (BTN_START, BTN_A):
        r.press(key, gap=12)
    # Case 1 takes 111 ticks with immediate inputs. 1110/9 = 123.33.
    for delay, grade in ((12,6), (13,5)):
        wait_pair(r)
        r.step(0,delay)
        for key in (BTN_LEFT,0,BTN_LEFT,BTN_SEL):
            r.step(key)
        card = result(r)
        assert frames(r) == 111+delay and r.nes[0x781f] == grade
        assert card[435] == (0xff if grade==6 else 0xf4)
        assert r.nes[active_slot_base(r)+0x9c0] == 0x86
        if grade == 5:
            assert card[467] == 0xff
        r.press(BTN_B,gap=20)
        assert b"#01 (\xff)" in nt(r, NT0) and nt(r, NT0)[528] == 0xff
        if grade == 6:
            r = picker(r.ram(0x6000,0x1800))
            r.press(BTN_A,gap=12)
    for key in (BTN_B,BTN_RIGHT,BTN_START):
        r.press(key,gap=20)
    assert nt(r, NT0)[855:859] == b"\xff 01"
    r.press(BTN_LEFT, gap=20)
    assert nt(r, NT0)[855:859] == b"\xff 00"


def check_times():
    from fellowship import frames
    from puzzle_mode import solve_active

    def stamp(n):
        return f"{n/60:06.2f}S".encode()

    r = picker()
    for key in (BTN_START, BTN_A):
        r.press(key, gap=20)
    wait_pair(r)
    start = r.nes.save()

    def finish(wait=0):
        if wait:
            r.step(0, wait)
        for key in (BTN_LEFT, BTN_LEFT, BTN_SEL):
            r.press(key)
        card = result(r)
        n = frames(r)
        assert stamp(n) in card
        return n, card

    # Two otherwise identical runs with different pause lengths.
    for hold in (8, 300):
        r.nes.load(start)
        r.press(BTN_START, gap=hold)
        r.press(BTN_START, gap=8)
        n, card = finish(165)
        assert b"NEW BEST TIME " + stamp(n) in card
        if hold == 8:
            first = n
        assert n == first and n > 255
    r = picker(r.ram(0x6000, 0x1800))
    assert b"PB " + stamp(first) in nt(r, NT0)
    r.press(BTN_A, gap=20)
    wait_pair(r)
    n, card = finish(300)
    assert n > first and b"NEW BEST" not in card and stamp(first) in card
    r.press(BTN_SEL, gap=20)
    wait_pair(r)
    faster, card = finish()
    assert faster < first and b"NEW BEST TIME " + stamp(faster) in card
    base = active_slot_base(r)
    assert r.nes[base+0x9c0] == 0x85 and r.nes[0x781f] == 4
    # A separate NORMAL solve, followed by a return to the first profile.
    r.press(BTN_B, gap=20)
    r.press(BTN_START, gap=20)
    assert b"PB " not in nt(r, NT0)
    r.press(BTN_A, gap=20)
    solve_active(r, 0, puzzle_records()[0], json.loads(Path("test/puzzle_solutions.json").read_text())[0])
    normal = frames(r)
    r = picker(r.ram(0x6000, 0x1800))
    assert b"PB " + stamp(normal) in nt(r, NT0)
    r.press(BTN_START, gap=20)
    assert b"PB " + stamp(faster) in nt(r, NT0)
    # Near saturation a long idle must never wrap into a new record.
    r.press(BTN_A, gap=20)
    wait_pair(r)
    r.w(r.L["gframe"], 59998 & 255)
    r.w(r.L["gframe"]+1, 59998 >> 8)
    n, card = finish(10)
    assert n == 59999 and stamp(faster) in card
    print("PASS independent puzzle times, cold boot, pause exclusion, retries and cap")


def check_five_pairs():
    r = picker()
    for key in [BTN_START]+[BTN_LEFT]*23+[BTN_DOWN,BTN_LEFT,BTN_A]:
        r.press(key, gap=18)
    solution = json.loads(Path("test/puzzle_solutions.json").read_text())[210]
    play(r, 210, puzzle_records()[210], solution["solution"], grade=4, pause_plan=True)
    assert b"PAUSE 05 -10 EXTRA 00 -00" in nt(r, NT0)


def check_controls():
    check_speed_badge()
    check_times()
    check_five_pairs()
    r = picker()
    cases = puzzle_records()
    sols = json.loads(Path("test/puzzle_solutions.json").read_text())
    assert b"START:FALL >NORMAL  STILL" in nt(r, NT0)
    r.press(BTN_START, gap=20)
    assert b"START:FALL  NORMAL >STILL" in nt(r, NT0)
    assert b"DOWN:STEP OR LOCK   SEL:DROP" in nt(r, NT0)
    # A cold boot carries only the two CRC slots, never the input latch.
    r = picker(r.ram(0x6000, 0x1800))
    assert b"START:FALL  NORMAL >STILL" in nt(r, NT0)
    r.press(BTN_A, gap=20)
    wait_pair(r)
    check_landing(r)
    ready = r.nes.save()
    r.step(0, 600)
    assert pose(r) == (3, 0, 0) and r.nes[0x7817] == 0
    r.step(0, 90, btn2=BTN_LEFT)
    assert pose(r) == (2, 0, 0)
    r.press(BTN_RIGHT, hold=90)
    assert pose(r) == (3, 0, 0)
    r.press(BTN_B, hold=90)
    assert pose(r) == (3, 0, 1)
    r.press(BTN_A, hold=90)
    assert pose(r) == (3, 0, 0)
    r.press(BTN_DOWN, hold=90)
    r.press(BTN_UP)
    assert pose(r) == (3, 1, 0)
    r.press(BTN_LEFT)
    r.press(BTN_LEFT)
    for y in range(2, 13):
        r.press(BTN_DOWN, hold=1, gap=1)
        assert pose(r) == (1, y, 0)
    assert pose(r) == (1, 12, 0) and r.r("P1::state") == 1
    assert r.nes[0x7817] == 0 and not r.nes[0x781E]
    r.step(BTN_DOWN)
    assert r.r("P1::state") == 2 and pose(r) == (1, 12, 0)
    assert b"CASE SOLVED!" in result(r)
    assert r.nes[active_slot_base(r)+0x9C0] == 0x85
    # A fresh NORMAL solve is still available. Its picker, attempted
    # flags, solved count and streak must be independent.
    r = picker(r.ram(0x6000, 0x1800))
    assert b"#01 (\xf4)" in nt(r, NT0)
    r.press(BTN_START, gap=20)
    assert b"#01 (-)" in nt(r, NT0) and b"START:FALL >NORMAL  STILL" in nt(r, NT0)
    r.press(BTN_A, gap=18)
    wait_pair(r)
    r.step(0, 85)
    assert nt(r, NT0)[225:234].strip() == b"SPEED"
    assert nt(r, NT0)[257:266].strip() == b"LOW"
    assert pose(r)[1] > 0
    r.press(BTN_SEL, gap=16)
    assert r.nes[0x781D]
    from puzzle_mode import solve_active
    solve_active(r, 0, cases[0], sols[0])
    r.step(0, 20)
    base = active_slot_base(r)
    verify_slot(r, base)
    assert r.nes[base+0xC0] == 0x84 and r.nes[base+0x9C0] == 0x85
    assert r.ram(base+0x11, 3) == r.ram(base+0x911, 3) == [1, 1, 1]
    assert b"START:FALL >NORMAL  STILL" in nt(picker(r.ram(0x6000, 0x1800)), NT0)
    r.nes.load(ready)
    r.press(BTN_SEL, gap=8)
    assert b"CASE MISSED" in result(r)
    assert not r.nes[active_slot_base(r)+0x9C0]
    r.press(BTN_B, gap=20)
    assert b"#01 (!)" in nt(r, NT0)
    r.press(BTN_A, gap=14)
    wait_pair(r)
    r.press(BTN_START, gap=10)
    assert r.r("paused") and not r.r("pc_view")
    r.press(BTN_SEL, gap=16)
    assert not r.r("paused") and r.nes[0x781D] and not r.nes[0x787F]
    play(r, 0, cases[0], sols[0]["solution"], grade=4)
    # Pulse case 181 accepts a double first. Hold SELECT through the
    # cascade and the next throw to prove it cannot spend both turns.
    r.press(BTN_B, gap=20)
    for _ in range(24):
        r.press(BTN_LEFT, gap=7)
    assert r.nes[0x7815] == 180
    r.press(BTN_A, gap=16)
    wait_pair(r)
    launch = r.nes.save()
    first, second = reversed(sols[180]["solution"])
    for row, key in gp.controller_route(r.ram(0x400, 128), tuple(first)):
        for _ in range(pose(r)[1], row):
            r.press(BTN_DOWN)
        assert pose(r)[1] == row
        r.press(dict(L=BTN_LEFT, R=BTN_RIGHT, A=BTN_A, B=BTN_B)[key])
    r.step(BTN_SEL, 360)
    assert r.nes[0x7817] == 1 and pose(r) == (3, 0, 0) and not r.nes[0x781E]
    r.nes.load(launch)
    play(r, 180, cases[180], [first, second])
    assert r.ram(0x7858, 2) == [2, 1] and r.ram(0x7877, 2) == [1, 1]
    print("PASS idle, grounded steps, both pads, retry, cold boot, split grades and reordered win")


def check_daily():
    """Charge a pause deduction on a Daily draw without touching NORMAL."""
    r = picker()
    r.press(BTN_LEFT | BTN_SEL, gap=18)
    r.press(BTN_LEFT, gap=12)
    assert r.nes[0x7813] == 15
    r.press(BTN_A, gap=20)
    wait_pair(r)
    pid = r.nes[0x7815]
    for _ in range(3):
        r.press(BTN_START, gap=8)
        assert r.r("paused") and not r.r("pc_view")
        check_hud(r, pid, paused=True)
        r.press(BTN_START, gap=8)
        check_hud(r, pid)
    moves = json.loads(Path("test/puzzle_solutions.json").read_text())[pid]["solution"]
    play(r, pid, puzzle_records()[pid], moves, grade=4)
    assert b"PAUSE 03 -06 EXTRA 00 -00" in nt(r, NT0)
    r.press(BTN_LEFT, gap=16)
    assert b"PAUSE 03 -06 EXTRA 00 -00 A" in nt(r, NT0)
    base = active_slot_base(r)
    verify_slot(r, base)
    assert r.ram(base+0x911, 4) == [1, 1, 1, 1]
    assert r.ram(base+0x11, 4) == [0, 0, 0, 0]
    assert r.nes[base+0xB00+pid] >= 2 and not r.nes[base+0x800+pid]
    r = picker(r.ram(0x6000, 0x1800))
    assert r.nes[0x7815] == pid and b" (A)" in nt(r, NT0)
    r.press(BTN_LEFT | BTN_SEL, gap=18)
    assert r.nes[0x7815] == pid and b" (-)" in nt(r, NT0)
    print("PASS STILL Daily, pause deduction, review and cold-boot history")


def check_records():
    # Save a STILL Daily win, leave for setup, then visit Records.
    # Switching to NORMAL must show zeroes and never update the profile.
    r = picker()
    r.press(BTN_START, gap=20)
    r.press(BTN_LEFT, gap=12)
    r.press(BTN_A, gap=16)
    pid = r.nes[0x7815]
    moves = json.loads(Path("test/puzzle_solutions.json").read_text())[pid]["solution"]
    play(r, pid, puzzle_records()[pid], moves)
    saved = r.ram(0x6000, 0x1800)
    for btn in (BTN_B, BTN_B, BTN_RIGHT, BTN_START):
        r.press(btn, gap=20)

    def check(stationary, mirror):
        panel = nt(r, NT0)
        assert r.nes[0x7811] == 6
        assert (b"MIRROR " if mirror else b"CLEAR: ") in panel[384:416]
        assert (b"PUZZLE STILL" if stationary else b"PUZZLE NORMAL") in panel[832:864]
        n = int(stationary)
        assert f"PB {n:02}".encode() in panel[864:896]
        assert f"SOLVED: {n:02}/576 STREAK: {n:02}".encode() in panel[768:800]
        assert f"BEST: {n:02}    DAILY: {n}/5".encode() in panel[800:832]
        assert r.ram(0x6000, 0x1800) == saved

    check(True, False)
    r.step(BTN_LEFT, btn2=BTN_RIGHT)
    r.step(0, 20)
    check(True, False)
    r.step(0, 32, btn2=BTN_LEFT)
    r.step(0, 8)
    check(False, False)
    r.press(BTN_SEL, gap=20)
    check(False, True)
    r.press(BTN_RIGHT, gap=20)
    check(True, True)
    r.press(BTN_LEFT, gap=20)
    check(False, True)
    for btn in (BTN_B, BTN_LEFT, BTN_START):
        r.press(btn, gap=20)
    assert b"START:FALL  NORMAL >STILL" in nt(r, NT0) and r.nes[0x7815] == pid
    assert r.ram(0x6000, 0x1800) == saved
    print("PASS Records compares fall settings independently of Training without changing the next case")


def sweep():
    from fellowship import frames
    times = []
    grades = []
    cases = puzzle_records()
    sols = json.loads(Path("test/puzzle_solutions.json").read_text())
    assert len(cases) == len(sols) == 252
    r = picker()
    r.press(BTN_LEFT | BTN_SEL, gap=18)
    low = 0
    for pid in range(252):
        rec = cases[pid]
        r.press(BTN_RIGHT if pid else BTN_A, gap=12)
        low += play(r, pid, rec, sols[pid]["solution"], step_lock=True)
        times.append(frames(r))
        grades.append(0x80+timed_grade(r))
        if pid % 18 == 17:
            print("STILL solved through", pid+1, flush=True)
    base = active_slot_base(r)
    verify_slot(r, base)
    assert r.ram(base+0x911, 3) == [252]*3
    assert r.ram(base+0x11, 3) == [0]*3
    assert r.ram(base+0xC0, 252) == [0]*252
    low_bytes = r.ram(base+0x420,96) + r.ram(base+0x920,156)
    assert [lo + 256*(hi-2) for lo,hi in zip(low_bytes,r.ram(base+0xb00,252))] == times
    assert r.ram(base+0x9C0, 252) == grades
    assert low > 0
    print("PASS all 252 STILL cases with resting DOWN locks and", low, "below-spawn actions")


if __name__ == "__main__":
    check_ledge_lock()
    check_lock_resume()
    check_picker_ink()
    check_edges()
    check_selector()
    check_controls()
    check_daily()
    check_records()
    sweep()
