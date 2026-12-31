"""Replay misses and compare both locks on the exact pre-clear board."""
import json
from drop_review import check_board, check_markers, check_preview, gp
from pause_commentary import nt, NT0
from puzzle_mode import CUE_BUTTONS
from puzzle_mode import (Rom, ROM, LAB, direct_keys, puzzle_records, solve_active, to_menu,
                         BTN_A, BTN_B, BTN_RIGHT, BTN_LEFT, BTN_START, BTN_DOWN, BTN_UP, BTN_SEL)


def first_card(r, screen):
    # The screen ID changes before the PPU is ready. Wait for blanking
    # and stop on the very first frame with the new card visible.
    blank = False
    for _ in range(20):
        pixels = r.frame[16:224,16:240,:3]
        if (pixels == pixels[0,0]).all():
            blank = True
        elif blank and r.nes[0x7811] == screen:
            return
        r.step(0)
    raise AssertionError(("no visible card", screen, r.nes[0x7811]))


def check_card_edges(rom, lab):
    def check(screen, actions, *, held):
        transition = r.nes.save()
        first_card(r, screen)
        visible = r.nes.save()
        for key, expected in actions:
            for port in (0,1):
                r.nes.load(visible)
                r.step(0 if port else key, btn2=key if port else 0)
                r.step(0,30)
                actual = 0 if r.r("mode") == 2 else r.nes[0x7811]
                assert actual == expected, (screen,port,key,actual,expected)
        # Holding through the redraw must still require release. A new
        # action on the other port cannot bypass this guard.
        r.nes.load(transition)
        r.step(held,14)
        r.step(held,8,btn2=BTN_B)
        assert r.r("mode") == 3 and r.nes[0x7811] == screen
        r.step(0,3)
        r.press(BTN_B,gap=25)
        assert r.nes[0x7811] == (4 if screen == 5 else 1)
        r.nes.load(visible)

    r = Rom(rom,lab)
    to_menu(r)
    for key in [BTN_RIGHT]*5+[BTN_START]+[BTN_RIGHT]*3+[BTN_DOWN]*2+[BTN_RIGHT]+[BTN_A]:
        r.press(key,hold=2,gap=12)
    solve_active(r,55,puzzle_records()[55],{"solution":[(2,13,0)]},expect_pass=False)
    check(5, [(BTN_SEL,0),(BTN_A,0),(BTN_START,0),(BTN_B,4)], held=BTN_SEL)

    r = Rom(rom,lab)
    to_menu(r)
    for key in [BTN_RIGHT]*4+[BTN_START]:
        r.press(key,hold=2,gap=16)
    r.step(BTN_A)
    check(2, [(BTN_START,0),(BTN_A,0),(BTN_B,1)], held=BTN_A)
    r.press(BTN_A,gap=30)
    for _ in range(900):
        if r.r("mode") != 2:
            break
        r.step(BTN_DOWN)
    check(3, [(BTN_SEL,0),(BTN_START,0),(BTN_A,0),(BTN_B,1)], held=BTN_START)
    print("OK both pads on the first visible coach and result frames",rom)


def check_list_edges(rom, lab):
    # A one-frame START releases during the redraw. The next tap on
    # the first visible list belongs to that list, on either controller.
    for count, screen in ((4,1),(5,4),(6,6)):
        r = Rom(rom,lab)
        to_menu(r)
        for _ in range(count):
            r.press(BTN_RIGHT,gap=10)
        r.step(BTN_START)
        entering = r.nes.save()
        first_card(r,screen)
        ready = r.nes.save()
        actions = [BTN_B,BTN_START]
        if screen != 6:
            actions += [BTN_A, BTN_DOWN if screen == 1 else BTN_RIGHT]
        else:
            actions.append(BTN_SEL)
        for key in actions:
            for port in (0,1):
                r.nes.load(ready)
                r.step(0 if port else key,btn2=key if port else 0)
                r.step(0,25)
                if key == BTN_B or (key == BTN_START and screen == 6):
                    assert r.r("mode") == 1, (screen,key,port)
                elif key == BTN_SEL:
                    assert b"MIRROR" in nt(r,NT0)
                elif key == BTN_START and screen == 4:
                    assert r.r("mode") == 3 and r.nes[0x7811] == screen
                    assert b"START:FALL  NORMAL >STILL" in nt(r,NT0)
                    r.press(BTN_A, gap=20)
                    assert r.r("mode") == 2 and r.nes[0x7815] == 0
                    r.step(0, 100)
                    assert r.r("P1::py") == 0
                elif key in (BTN_A,BTN_START):
                    if screen == 1:
                        assert r.nes[0x7811] == 2
                    else:
                        assert r.r("mode") == 2 and r.nes[0x7815] == 0
                else:
                    assert r.nes[0x7812 if screen == 1 else 0x7813] == 1
        r.nes.load(entering)
        r.step(BTN_START,18)
        r.step(BTN_START,8,btn2=BTN_B)
        assert r.r("mode") == 3 and r.nes[0x7811] == screen
        r.step(0,3)
        r.press(BTN_B,gap=20)
        assert r.r("mode") == 1
    print("OK Training, Puzzle and Records react on their first visible frame",rom)


def check_repeat_taps(rom, lab):
    # Press once, release during blanking, then tap the same button
    # on the first visible frame. Holding throughout must act only once.
    def repeat(screen, key, first, second):
        start = r.nes.save()
        saved = r.ram(0x6000,0x1800)
        for port in (0,1):
            def press(frames):
                r.step(0 if port else key, frames, key if port else 0)
            r.nes.load(start)
            press(1)
            first_card(r,screen)
            visible = nt(r,NT0)
            assert first in visible, (screen,port,first)
            press(1)
            r.step(0,20)
            assert second in nt(r,NT0) and nt(r,NT0) != visible, (screen,port,second)
            assert r.ram(0x6000,0x1800) == saved
            r.nes.load(start)
            press(28)
            assert nt(r,NT0) == visible, (screen,port,"held")
        r.nes.load(start)

    r = Rom(rom,lab)
    to_menu(r)
    for key in [BTN_RIGHT]*4+[BTN_START,BTN_A]:
        r.press(key,gap=16)
    repeat(2,BTN_UP,b"01. ORIENTATION       MIRROR",b"01. ORIENTATION".ljust(28))
    # An action begun during the redraw and held into the next page
    # still belongs to the new screen.
    r.step(BTN_UP)
    r.step(BTN_A,32)
    assert r.r("mode") == 2 and nt(r,NT0)[130:136] == b"MIRROR"
    r = Rom(rom,lab)
    to_menu(r)
    for key in [BTN_RIGHT]*6+[BTN_START]:
        r.press(key,gap=16)
    repeat(6,BTN_SEL,b"MIRROR 00/85",b"CLEAR: 00/85")
    r = Rom(rom,lab)
    to_menu(r)
    for key in [BTN_RIGHT]*5+[BTN_START]+[BTN_RIGHT]*3+[BTN_DOWN]*2+[BTN_RIGHT,BTN_A]:
        r.press(key,gap=16)
    solve_active(r,55,puzzle_records()[55],{"solution":[(2,13,0)]},expect_pass=False)
    r.step(0,18)
    repeat(5,BTN_RIGHT,b"RIGHT: COMPARE",b"YOURS    #56    COACH")
    print("OK repeat taps during study, Records and review",rom)


def main():
    check_list_edges(ROM, LAB)
    check_card_edges(ROM, LAB)
    check_repeat_taps(ROM, LAB)
    cases = puzzle_records()
    solutions = json.load(open("test/puzzle_solutions.json"))
    for pid,turn,wrong in ((6,0,(0,12,0)), (36,0,(6,12,0)), (26,0,(2,8,0)),
                           (26,1,(0,12,0)),
                           (120,1,(2,2,0)), (216,1,(3,12,3)),
                           (178,4,None), (79,1,None), (203,1,None)):
        r = Rom(ROM,LAB)
        to_menu(r)
        def tap(btn):
            r.press(btn,hold=2,gap=14)
            return nt(r,NT0)
        cat,sub = divmod(pid,18)
        diff,sub = divmod(sub,6)
        for btn in ([BTN_RIGHT]*5+[BTN_START]+[BTN_RIGHT]*cat+
                    [BTN_DOWN]+[BTN_RIGHT]*diff+[BTN_DOWN]+[BTN_RIGHT]*sub+[BTN_A]):
            tap(btn)
        rec = cases[pid]
        board = r.ram(0x400,128)
        route = list(solutions[pid]["solution"])
        for move,pill in zip(route[:turn],rec["queue"]):
            board,_,_ = gp.lock_capsule(board,pill,*move)
        pill = rec["queue"][turn]
        target = gp.place_capsule(board,pill,*route[turn])
        if wrong is None:
            wrong = next(m for m in sorted(gp.reachable_locks(board))
                         if gp.count_viruses(gp.lock_capsule(board,pill,*m)[0]))
        locked = gp.place_capsule(board,pill,*wrong)
        route[turn] = wrong
        if pid == 26 and turn == 0:
            route[-1] = (0,13,0)
        if pid == 120:
            route[0] = (3,8,3)
        solve_active(r,pid,rec,{"solution": route},expect_pass=False)
        r.step(0,14)
        saved = r.ram(0x6000,0x1800)
        final = r.ram(0x400,128)
        result = nt(r,NT0)
        if pid == 178:
            assert rec["targets"][turn] & 128
        hint = tap(BTN_RIGHT)
        assert b"RIGHT: COMPARE" in hint
        # Revealing the cue must leave the other review controls visible.
        for page in (result, hint):
            assert b"LEFT:DROPS  UP:LAST" in page[5*32:6*32]
        state = r.nes.save()
        for key, index in ((BTN_LEFT, 0), (BTN_UP, rec["par"])):
            r.nes.load(state)
            page = tap(key)
            assert r.nes[0x7857] == index and b"CASE REVIEW" in page
            assert tap(BTN_LEFT) == result
        r.nes.load(state)
        if not rec["targets"][turn] & 128:
            _, keys = direct_keys(pill, solutions[pid]["solution"][turn])
            buttons = keys.encode().translate(CUE_BUTTONS)
            expected = b"".join(bytes([key,32]) for key in buttons) + b"DROP"
            assert hint[20*32+4:20*32+29].rstrip() == expected, pid
        # Read the two new cells in screen order, including flipped pairs.
        # The text must name the same pair shown on the coach board.
        cells = [i for i,(a,b) in enumerate(zip(board,target)) if a != b]
        words = [b"",b"RED",b"YELLOW",b"BLUE"]
        joiner = b" LEFT OF " if cells[1]-cells[0]==1 else b" OVER "
        label = joiner.join(words[target[i]&3] for i in cells)
        assert hint[22*32+4:22*32+29].rstrip() == label, (pid,label,hint[704:736])
        compare = tap(BTN_RIGHT)
        assert r.nes[0x7857] == turn+1
        assert compare[4*32+5:4*32+26] == f"YOURS    #{pid+1:02}".ljust(16).encode()+b"COACH"
        approach = hint[19*32+4:19*32+29]
        heading = approach if approach.strip() else hint[21*32+4:21*32+29]
        assert compare[2*32+4:2*32+29] == heading
        assert compare[25*32+4:25*32+29] == hint[20*32+4:20*32+29]
        check_markers(r, compare, wrong, solutions[pid]["solution"][turn])
        # The two anchors can differ on both axes. Tucked routes use
        # the actual row, with no extra 16 from the blocked-drop bit.
        for axis,(row,label) in enumerate(((15,b"COL"),(18,b"ROW"))):
            goal = solutions[pid]["solution"][turn][axis]
            assert compare[(row-1)*32+14:(row-1)*32+17] == label
            arrow = bytes([0x82])
            expected = f"{wrong[axis]+1:02}".encode()+arrow+f"{goal+1:02}".encode()
            assert compare[row*32+13:row*32+18] == expected, (pid,axis,expected)
        check_board(compare,4,locked)
        check_board(compare,20,target)
        check_preview(compare,rec["queue"][turn+1])
        assert b"R:SWAP" in compare
        after = tap(BTN_RIGHT)
        assert b"R:SWAP" in after and b"LOCKED          AFTER" in after
        for axis,(row,label) in enumerate(((15,"COL"),(18,"ROW"))):
            assert after[row*32+13:row*32+19] == f"{label} {wrong[axis]+1:2}".encode()
            assert not after[(row-1)*32+14:(row-1)*32+17].strip()
        check_markers(r, after,wrong)
        check_board(after,4,locked)
        check_board(after,20,gp.settle_board(locked)[0])
        assert tap(BTN_RIGHT) == compare
        # Resume the ordinary replay from the compared turn. A trip
        # down and back must recover the actual outcome, even across wrap.
        assert b"R:SWAP" not in tap(BTN_DOWN)
        actual = tap(BTN_UP)
        assert actual == after
        check_markers(r, actual, wrong)
        check_board(actual,4,locked)
        check_board(actual,20,gp.settle_board(locked)[0])
        assert tap(BTN_LEFT) == result
        tap(BTN_LEFT)
        for _ in range(turn+1):
            review = tap(BTN_DOWN)
        check_board(review,4,locked)
        check_board(review,20,gp.settle_board(locked)[0])
        assert final == r.ram(0x400,128) and saved == r.ram(0x6000,0x1800)
        tap(BTN_SEL)
        solve_active(r,pid,rec,solutions[pid])
        print("OK hint comparison",pid+1,"drop",turn+1)


if __name__ == "__main__":
    main()
