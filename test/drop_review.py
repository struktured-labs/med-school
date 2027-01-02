"""Reconstruct every reviewed lock from the live playfield and controller route."""
import sys
from training_mode import (BTN_A, BTN_B, BTN_START, check_opposing_edges, Rom, ROM, LAB, BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT, BTN_SEL,
                           enter_picker, select_lesson, on_result, wait_for_play)
from pause_commentary import nt, NT0
from puzzle_mode import steer_and_drop
from pulse import ROUTES
from endurance import DRILLS

sys.path.insert(0, "tools")
import gen_puzzles as gp


def check_board(screen, x, board):
    for i, cell in enumerate(board):
        base = 0xF4 if cell & 4 else (0xE0,0xF0,0xEC,0xE8,0xE4)[cell >> 4]
        index = (6+i//8)*32 + x + i%8
        assert screen[index] == base + (cell & 3), (x,i,cell,screen[index])


def check_markers(r, screen, player=None, coach=None):
    # Coordinates are zero-based left or lower halves, as in the solver.
    for origin, edge, arrow, lock in ((4,2,0x82,player), (20,29,0x83,coach)):
        # The rendered outer corners must be white even on a yellow
        # pair. Check the actual pixels so missing CHR also fails.
        sprites = r.ram(0x200 if origin == 4 else 0x208, 8)
        if not lock:
            assert sprites[0] == sprites[4] == 255
        else:
            x, y = origin+lock[0], 6+lock[1]
            tile = screen[32*y+x] & 0xFC
            assert tile in (0xE0,0xE4,0xF0)
            right = x + (tile == 0xE4)
            top = y - (tile == 0xF0)
            for px in (8*x, 8*right+7):
                for py in (8*top, 8*y+7):
                    assert min(r.frame[py,px]) > 200, (origin, lock, px, py, r.frame[py,px])
            if tile == 0xE0:
                assert sprites[4] == 255
        digits = bytearray(b"12345678")
        if lock:
            digits[lock[0]] |= 0x80
        start = 23*32 + origin
        assert screen[start:start+8] == digits, (origin,lock,screen[start:start+8])
        for row in (4,8,12,16):
            marker = arrow if lock and lock[1]+1 == row else 0xE0+row
            assert screen[(5+row)*32+edge] == marker, (row,edge,lock)
        rows = [row for row in range(16) if screen[(6+row)*32+edge] == arrow]
        assert rows == ([lock[1]] if lock else []), (origin, lock, rows)
    keys = (b"A/SEL RETRY  B LIST" if r.nes[0x781E] == 2 else
            b" A:NEXT SEL:RETRY  B:LIST")
    assert screen[26*32+3:26*32+29] == keys.ljust(26)
    # Both lines share these two-column attribute groups. Verify that
    # the labels stay gold and every action stays cyan in either layout.
    for row in (26, 27):
        line = screen[32*row:32*row+32]
        for word in (b"RETRY", b"LIST", b"STEP", b"SCORE", b"NEXT", b"SWAP"):
            x = line.find(word)
            if x < 0:
                continue
            for col in range(x, x+len(word)):
                assert (screen[1008+col//4] >> (4+(col & 2))) & 3 == 2, line
            button = len(line[:x].rstrip(b": ")) - 1
            assert (screen[1008+button//4] >> (4+(button & 2))) & 3 == 1, line


def check_credit(screen, objective, turn, waves, lines, history):
    # Judge the placed board independently of the cartridge counters.
    earned = {gp.OBJ_SEND: lines >= 2, gp.OBJ_RELAY: waves >= 2,
              8: lines >= 1, gp.OBJ_PULSE: True if waves else None}.get(objective)
    expected = b"" if earned is None else b"HIT" if earned else b"MISS"
    assert screen[7*32+13:7*32+19].strip() == expected, (objective, turn, waves, lines)


def check_preview(screen, pill):
    assert screen[21*32+14:21*32+18] == b"NEXT"
    assert screen[22*32+15:22*32+17] == bytes((0xE5+pill//3, 0xE9+pill%3))
    assert screen[0x3EB:0x3ED] == bytes((0x2A,0x8A))


def check_actions(r, puzzle):
    """Both pads can act. Exit beats retry, and retry beats advance."""
    state = r.nes.save()
    saved = r.ram(0x6000, 0x1800)
    index = 0x7815 if puzzle else 0x7812
    current = r.nes[index]
    passed = r.nes[0x781E] == 1
    # These first attempts either earned S or missed with no prior mark.
    from puzzle_mode import timed_grade
    mark = b"\xff" if puzzle and timed_grade(r)==6 else b"\xf4"
    label = b"GRADE:        " if puzzle else b"GRADE:      "
    start = 13*32+5
    assert nt(r,NT0)[start:start+len(label)+1] == label + (mark if passed else b"-")
    assert b"BEST GRADE" not in nt(r,NT0)
    tile = 0xFC if passed else 0xFA
    assert r.ram(0x208,8) == [79,tile,2,208,79,tile+1,2,216]
    # Enter review and use its displayed action on the second pad.
    r.press(BTN_UP, gap=14)
    keys = b"A:NEXT" if passed else b"A/SEL RETRY"
    assert keys in nt(r,NT0)[26*32:27*32]
    r.step(0,2,BTN_A)
    r.step(0,26)
    if not passed:
        assert r.r("mode") == 2 and r.nes[index] == current and r.nes[0x781D]
    elif puzzle:
        assert r.r("mode") == 2 and r.nes[index] == current - 5
    else:
        assert r.nes[0x7811] == 2 and r.nes[index] == current + 1

    def check_save():
        if puzzle and passed and r.nes[index] != current:
            from puzzle_draws import check_bookmark_save
            check_bookmark_save(r,saved,current-5)
        else:
            assert r.ram(0x6000,0x1800) == saved

    check_save()
    for first, second in ((BTN_A, BTN_B), (BTN_B, BTN_SEL), (BTN_A, BTN_SEL),
                          (BTN_SEL, BTN_START), (0, BTN_A), (BTN_START, 0),
                          (BTN_LEFT, BTN_B), (BTN_B, BTN_UP),
                          (BTN_RIGHT, BTN_SEL), (BTN_SEL, BTN_UP),
                          (BTN_A, BTN_LEFT), (BTN_UP, BTN_START)):
        r.nes.load(state)
        r.step(first, 2, second)
        r.step(0, 26)
        if BTN_B in (first, second):
            assert r.nes[0x7811] == (4 if puzzle else 1)
        elif BTN_SEL in (first, second) or not passed:
            assert r.r("mode") == 2 and r.nes[index] == current
            assert r.nes[0x781D] == 1 and r.nes[0x7817] == 0
        else:
            if puzzle:
                assert r.r("mode") == 2 and r.nes[index] == current - 5
            else:
                assert r.nes[0x7811] == 2 and r.nes[index] == current + 1
            assert not r.nes[0x781D]
        check_save()
    r.nes.load(state)


def check_drill(idx, route, result, missed=None):
    r = Rom(ROM, LAB)
    enter_picker(r)
    guard = [(i*31+9)&255 for i in range(256)]
    for i,value in enumerate(guard):
        r.w(0x7f00+i,value)
        r.w(0x7d00+i,value)
        if i < 176:
            r.w(0x7850+i,value)
        r.w(0x7e00+i,value^255)
    # Leave a 24-byte red zone between the last split snapshot and
    # the live stack. Detect a deep call even if its pixels look right.
    for i in range(24):
        r.w(0x188+i,guard[i])
    select_lesson(r,idx)
    opening = r.ram(0x400,128)
    history = []
    for move in route:
        for _ in range(480):
            if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
                break
            r.step()
        x,o = move[:2]
        board = r.ram(0x400,128)
        y = max(y for cx,y,co in gp.reachable_locks(board) if (cx,co)==(x,o))
        preview = r.r("P1::nxt_id")
        locked = gp.place_capsule(board, r.r("P1::cur_id"), x,y,o)
        after,waves,lines = gp.settle_board(list(locked))
        steer_and_drop(r,*move)
        assert r.ram(0x400,128) == after
        history.append((locked,after,waves,lines,x+1,y+1,preview))
    r.step(0,12)
    assert on_result(r) and r.nes[0x781E] == result
    save = r.ram(0x6000,0x1800)
    def press(button):
        r.press(button,hold=2,gap=14)
        return nt(r,NT0)
    if idx == 63:
        check_actions(r, False)
    check_opposing_edges(r)
    score = nt(r,NT0)
    assert b"UP:LAST" in score
    last = press(BTN_UP)
    check_board(last,4,history[-1][0])
    check_board(last,20,history[-1][1])
    check_preview(last,history[-1][-1])
    assert press(BTN_LEFT) == score
    if result == 2:
        from pathlib import Path
        from gen_lessons import cards
        assert b"L:TIPS R:BOARD UP:LAST" in score
        tips = press(BTN_LEFT)
        lines = list(cards(Path("src/lessons.txt").read_text()))[idx][1]
        for row, text in zip((11,13,15),lines[1:4]):
            assert tips[row*32+3:row*32+29].rstrip() == text.encode()
        assert b"A/START: RETRY DRILL" in tips and b"LEFT: SCORE  RIGHT: BOARD" in tips
        assert press(BTN_LEFT) == score
        assert press(BTN_LEFT) == tips
    else:
        assert b"L:TIPS" not in score and press(BTN_LEFT) == score
    if missed:
        assert f"DOWN: MISSED DROP {missed:02d}".encode() in score
        assert b"BEFORE          AFTER" in press(BTN_RIGHT)
        assert press(BTN_LEFT) == score
        screen = press(BTN_DOWN)
        before,after,_,_,x,y,preview = history[missed-1]
        assert screen[6*32+13:6*32+19] == f"DROP{missed:2d}".encode()
        check_board(screen,4,before)
        check_board(screen,20,after)
        check_markers(r, screen,(x-1,y-1))
        check_preview(screen,preview)
        assert press(BTN_LEFT) == score
    else:
        if result == 2:
            assert press(BTN_DOWN) == tips
            assert press(BTN_LEFT) == score
        assert b"MISSED DROP" not in score and press(BTN_DOWN) == score
    overview = press(BTN_RIGHT)
    check_markers(r, overview)
    check_board(overview,4,opening)
    check_board(overview,20,history[-1][1])
    for direction in (BTN_DOWN,BTN_UP):
        order = list(enumerate(history,1))
        if direction == BTN_UP:
            order.reverse()
        for turn,(before,after,waves,lines,x,y,preview) in order:
            screen = press(direction)
            check_credit(screen,r.nes[0x7819],turn,waves,lines,[h[2] for h in history])
            check_preview(screen,preview)
            check_board(screen,4,before)
            check_board(screen,20,after)
            check_markers(r, screen, (x-1,y-1))
            for i,(label,value) in enumerate(zip(("DROP","WAVE","LINE","COL ","ROW "),(turn,waves,lines,x,y))):
                start = (6+i*3)*32+13
                assert screen[start:start+6] == f"{label}{value:2d}".encode(), (turn,label,value,screen[start:start+6])
        assert press(direction) == overview
    press(BTN_DOWN)
    press(BTN_LEFT)
    assert on_result(r) and r.nes[0x781E] == result and r.ram(0x400,128)==history[-1][1]
    assert r.ram(0x6000,0x1800) == save
    press(BTN_RIGHT)
    press(BTN_UP)
    press(BTN_SEL)
    wait_for_play(r)
    assert r.ram(0x400,128) == opening and r.nes[0x7817] == 0
    assert r.ram(0x7f00,256) == guard
    assert r.ram(0x188,24) == guard[:24]
    assert r.ram(0x7d00,256) == guard
    assert r.ram(0x7850,176) == guard[:176]
    assert r.ram(0x7e00,256) == [v^255 for v in guard]
    print("OK drop review",idx+1,result)



def check_case(pid, miss, late=False):
    import json
    from puzzle_mode import to_menu, puzzle_records, solve_active, BTN_START, BTN_A
    r = Rom(ROM, LAB)
    to_menu(r)
    # The two complete pages can hold persistent clocks on a v8 cart.
    guard = [(i*53+17)&255 for i in range(512)]
    for i,value in enumerate(guard):
        r.w(0x7d00+i,value)
        if i < 176:
            r.w(0x7850+i,value)
    def tap(btn):
        r.press(btn, hold=2, gap=14)
        return nt(r,NT0)
    for btn in [BTN_RIGHT]*5+[BTN_START]+[BTN_LEFT]*(47-pid//18):
        tap(btn)
    if pid % 18 == 17:
        for btn in (BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT):
            tap(btn)
    elif pid % 18 == 1:
        for btn in (BTN_DOWN,BTN_DOWN,BTN_RIGHT):
            tap(btn)
    assert r.nes[0x7815] == pid
    rec = puzzle_records()[pid]
    sol = json.load(open("test/puzzle_solutions.json"))[pid]
    if late:
        # Leave the coach route immediately, but still hit the first beat.
        sol["solution"] = [(1,12,3),(3,15,0)]
    elif miss:
        sol["solution"] = [(3,15,0),(0,12,0)]
    screen = tap(BTN_A)
    assert screen[5*32+2:5*32+5] == str(pid+1).encode()
    solve_active(r,pid,rec,sol,expect_pass=not miss)
    r.step(0,15)
    saved = r.ram(0x6000,0x1800)
    if pid in (180, 197):
        check_actions(r, True)
    check_opposing_edges(r)
    score = nt(r,NT0)
    assert f"CASE NUMBER:  #{pid+1}".encode() in score
    assert b"LEFT:DROPS  UP:LAST" in score
    board = [0]*128
    for i,v in rec["cells"]:
        board[i] = v
    if miss:
        assert f"TOTAL LINES:  {sum(r.ram(0xB7,2)):02d}/03".encode() in score
        assert r.r("P1::vcount") and b"GERMS LEFT" in score
        hint = tap(BTN_RIGHT)
        assert b"MOVE 1 COL 1 ROW 13" in hint and tap(BTN_DOWN) == hint
        assert b"CASE REVIEW" in tap(BTN_LEFT)
        assert tap(BTN_LEFT) == score
    assert b"MISSED DROP" not in score
    overview = tap(BTN_LEFT)
    assert f"CASE REVIEW   #{pid+1}".encode() in overview
    check_board(overview,4,board)
    check_board(overview,20,r.ram(0x400,128))
    for turn,(pill, move) in enumerate(zip(rec["queue"], sol["solution"]),1):
        screen = tap(BTN_DOWN)
        check_markers(r, screen, move)
        check_preview(screen,rec["queue"][turn])
        locked = gp.place_capsule(board,pill,*move)
        check_board(screen,4,locked)
        board,waves,lines = gp.settle_board(locked)
        check_board(screen,20,board)
        check_credit(screen,rec["obj"],turn,waves,lines,r.ram(0xAF,rec["par"]))
        assert f"WAVE{waves:2d}".encode() in screen
    assert tap(BTN_DOWN) == overview
    assert tap(BTN_UP) == screen
    assert tap(BTN_LEFT) == score
    assert tap(BTN_UP) == screen
    r.step(BTN_UP,2,BTN_DOWN)
    r.step(0,12)
    assert nt(r,NT0) == screen
    assert tap(BTN_LEFT) == score
    tap(BTN_LEFT)
    if miss:
        assert b"MOVE 1 COL 1 ROW 13" in tap(BTN_RIGHT)
    assert saved == r.ram(0x6000,0x1800)
    assert r.ram(0x7d00,512) == guard
    assert r.ram(0x7850,176) == guard[:176]
    tap(BTN_A)
    wait_for_play(r)
    assert r.nes[0x7815] == (pid if miss else pid//6*6+(pid+1)%6)
    if late:
        solve_active(r,pid,rec,json.load(open("test/puzzle_solutions.json"))[pid])
        r.step(0,15)
        win = nt(r,NT0)
        assert b"MISSED DROP" not in win and tap(BTN_DOWN) == win
    print("OK case review",pid+1,miss)


def check_blocked_spawn():
    from training_mode import BTN_A, BTN_START, to_menu
    for drill in (True,False):
        r = Rom(ROM,LAB)
        if drill:
            enter_picker(r)
            select_lesson(r,14)
        else:
            to_menu(r)
            for key in [BTN_RIGHT]*5+[BTN_START]+[BTN_LEFT]*36+[BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_RIGHT,BTN_A]:
                r.press(key,hold=2,gap=16)
            assert r.nes[0x7815] == 211
        opening = r.ram(0x400,128)
        assert not any(opening[3:5])
        if drill:
            # Put yellow below red at the ceiling. Only the bottom
            # half enters the bottle, so there is no second bracket.
            state = r.nes.save()
            steer_and_drop(r,3,3)
            r.step(0,40)
            assert r.nes[0x403] == 2 and on_result(r)
            r.press(BTN_UP,gap=18)
            check_markers(r, nt(r,NT0), (3,0))
            r.nes.load(state)
        steer_and_drop(r,2 if drill else 3,0)
        r.step(0,35)
        card = nt(r,NT0)
        assert b"SPAWN BLOCKED" in card[64:96]
        assert r.nes[0x781E] == 2 and r.nes[0x7817] == 1 < r.nes[0x7818]
        board = r.ram(0x400,128)
        assert board[3]
        r.press(BTN_UP,gap=18)
        review = nt(r,NT0)
        assert b"DROP 1" in review
        check_board(review,20,board)
        r.press(BTN_LEFT,gap=18)
        assert nt(r,NT0) == card
        r.press(BTN_SEL,gap=18)
        wait_for_play(r)
        assert not r.nes[0x7817] and r.ram(0x400,128) == opening
    print("PASS blocked spawns show the cause and count one actual drop")


if __name__ == "__main__":
    check_blocked_spawn()
    check_drill(63, ROUTES[-1], 1)
    check_drill(63, ROUTES[-1][:-1]+[(3,2)], 2)
    check_drill(56, ROUTES[0][::-1], 1)
    check_drill(48, [(0,1),(1,1),(3,1),(5,1),(7,1)], 2, missed=3)
    start,_,tuck = DRILLS[-1]
    check_drill(55, start+[tuck], 1)
    check_case(180, True)
    check_case(180, True, late=True)
    check_case(197, False)
    for pid in (143,161,198,199,215,233,251):
        check_case(pid, False)
