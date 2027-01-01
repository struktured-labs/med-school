"""Solve reflected openings through the controller, including all junk deliveries."""
from training_mode import (Rom, ROM, LAB, BTN_A, BTN_B, BTN_DOWN, BTN_UP, BTN_SEL,
                           BTN_LEFT, BTN_RIGHT, BTN_START, to_menu, enter_picker, wait_for_play,
                           active_slot_base, on_result)
from pause_commentary import nt, NT0
from puzzle_mode import steer_and_drop
import chief_rounds, on_call, link_lab, endurance, pulse, overtime, zero_waste, finals
from pathlib import Path
from study_board import lessons, incoming, check_turns
from fellowship import old_profile, frames, check_wall_turn
from clock_cases import REVISED
from mmc1_sram import verify_slot

def routes():
    result = [
        [(2,0),(7,1)], [(3,2,4)], [(2,0),(2,2)], [(3,2)], [(6,1)],
        [(0,0),(0,0)], [(0,2)], [(1,0),(5,0),(1,1)], [(2,0)],
        [(1,0),(3,0)], [(6,1),(6,1)], [(2,2),(2,0)], [(3,0,4,13)], [(4,3,3)],
        [(2,2),(7,1)], [(0,1),(5,0),(1,0),(6,1)],
        [(3,2),(2,0)], [(4,0),(5,0)], [(0,1),(7,1)], [(6,0,5)],
        [(3,3,4),(4,0,3,14)], [(1,2),(5,2)], [(3,1),(7,1),(0,1)],
        [(0,1),(4,1),(7,1),(0,0)],
    ]
    for suite in chief_rounds, on_call, link_lab:
        result.extend(row[1] for row in suite.DRILLS)
    result.extend(row[0]+[row[2]] for row in endurance.DRILLS)
    result.extend(pulse.ROUTES + overtime.ROUTES + zero_waste.ROUTES)
    result.extend(row[0] for row in finals.CASES)
    return result


def reflected(board):
    result = []
    for start in range(0,128,8):
        for cell in reversed(board[start:start+8]):
            if cell >> 4 == 3:
                cell += 16
            elif cell >> 4 == 4:
                cell -= 16
            result.append(cell)
    return result



def rotate_left(r):
    for _ in range(80):
        if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
            break
        r.step(0)
    r.press(BTN_B, hold=1, gap=1)
    for _ in range(3):
        r.press(BTN_LEFT, hold=1, gap=1)
    for _ in range(50):
        if r.r("P1::py") == 15:
            break
        r.step(BTN_DOWN)
    assert (r.r("P1::px"), r.r("P1::py"), r.r("P1::po")) == (0, 15, 1)
    check_wall_turn(r, mirror=True)
    r.step(BTN_B)
    assert (r.r("P1::px"), r.r("P1::po")) == (0, 2)
    r.step(BTN_DOWN, 4)



def main():
    source = list(lessons(Path("src/lessons.txt").read_text()))
    r = Rom(ROM, LAB)
    regular = old_profile(r)
    enter_picker(r)
    plans = routes()
    assert len(plans) == len(source) == 85
    clocks = []
    for i, moves in enumerate(plans):
        if i:
            r.press(BTN_B,gap=12)
            r.press(BTN_DOWN,gap=10)
        assert r.nes[0x7812] == i
        r.press(BTN_A,gap=12)
        path = nt(r,NT0)[23*32:24*32]
        r.press(BTN_UP,gap=14)
        title, _, _, _, queue, original = source[i]
        board = reflected(original)
        assert b"L:TIPS UP:FLIP A:GO B:LIST" in nt(r,NT0), title
        header = (title[:2]+". "+title[3:]).encode().ljust(22)+b"MIRROR"
        assert nt(r,NT0)[66:94] == header, title
        assert nt(r,NT0)[825:830] == b"- 0/3", title
        assert r.ram(0x400,128) == board, title
        assert r.ram(0x311,len(queue)) == queue
        check_turns(nt(r,NT0), queue)
        deliveries = incoming(nt(r,NT0))
        if i == 30:
            # Original volley hits columns 1,3,5,7 in zero-based notation.
            assert nt(r,NT0)[17*32+18:17*32+26] == bytes(
                [0xE2,0xE0,0xE1,0xE0,0xE3,0xE0,0xE1,0xE0])
        if i in (1, 41, 84):
            saved = r.ram(0x6000, 0x1800)
            r.press(BTN_B, gap=14)
            assert r.ram(0x7811, 2) == [1, i]
            assert r.ram(0x6000, 0x1800) == saved
            r.press(BTN_A, gap=14)
            r.press(BTN_UP, gap=14)
            assert r.ram(0x400,128) == board
            r.press(BTN_UP,gap=14)
            assert r.ram(0x400,128) == original
            r.press(BTN_UP,gap=14)
            assert r.ram(0x400,128) == board
        study = nt(r,NT0)
        r.press(BTN_LEFT,gap=14)
        advice = nt(r,NT0)
        assert b"MIRROR" in advice[64:96] and b"UP:BASE" in advice, title
        assert b"PATH:" in path
        assert advice[23*32:24*32] == path.replace(b"PATH:",b"BASE:"), title
        assert b"RIGHT:STUDY  SEL:BASE PATH" in advice, title
        if i % 2:
            r.press(BTN_RIGHT,gap=14)
            assert nt(r,NT0) == study, title
        else:
            r.press(BTN_UP,gap=14)
            assert r.ram(0x400,128) == original, title
            r.press(BTN_UP,gap=14)
            r.press(BTN_LEFT,gap=14)
            assert nt(r,NT0) == advice, title
        r.press(BTN_A,gap=6)
        wait_for_play(r)
        assert r.ram(0x400,128) == board
        assert nt(r,NT0)[130:136] == b"MIRROR", title
        start = r.nes.save()
        if i == 8:
            # The lone obstruction changes sides with the board.
            steer_and_drop(r,0,0)
            r.step(0,14)
            assert r.nes[0x400+28] and not r.nes[0x400+27]
            assert b"BLOCK AT COL 5 ROW 4" in nt(r,NT0)[9*32:10*32]
            r.nes.load(start)
        # Drop without aiming. For a center clear, repeat against the wall.
        for direction in (0, BTN_LEFT):
            if direction:
                r.nes.load(start)
            for _ in range(250):
                r.step(direction | BTN_DOWN, 6)
                if on_result(r):
                    break
            assert on_result(r), title
            if r.nes[0x781E] == 2:
                break
        else:
            raise AssertionError(title)
        # Rereading a miss must describe the side actually played.
        # Check a flat slide, a column number, the left wall rotation,
        # direction words in one line, and a vertical instruction.
        examples = {
            2: (b"NO TURNS FOR RED RIGHT.", b"DROP LEFT OF THE ROOF.", b"LET GO OF DOWN. TAP RIGHT."),
            5: (b"FIND TWO REDS IN COL 2.",),
            13: (b"PUT RED ON THE RIGHT.", b"LAND ON BLUE TWO ROWS UP.", b"LET GO OF DOWN. TAP RIGHT."),
            20: (b"TAP B. HUG THE LEFT WALL.", b"AT THE FLOOR PRESS B.", b"END WITH RED ON THE RIGHT."),
            54: (b"YELLOW RIGHT AT LEFT WALL.",),
            56: (b"COUNT FROM THE RIGHT.", b"5 THEN 7. THREE TIMES.", b"FROM 5 TAP RIGHT AT FLOOR."),
            66: (b"USE THE OUTSIDE PAIRS.", b"NO TURNS. RED AT WALL.", b"NEXT PUT BLUE ON RIGHT."),
            67: (b"TURN YELLOW UPRIGHT.", b"SLIDE RIGHT TWO ROWS UP.", b"TUCK RED LEFT AT FLOOR."),
        }
        if i+1 in examples:
            r.step(0,14)
            saved = r.ram(0x6000,0x1800)
            score = nt(r,NT0)
            assert b"L:TIPS" in score
            r.press(BTN_LEFT,gap=16)
            tips = nt(r,NT0)
            assert b"MIRROR" in tips[64:96] and b"LEFT: SCORE" in tips
            for row,line in zip((11,13,15),examples[i+1]):
                assert advice[row*32+3:row*32+29].rstrip() == line, (title,line)
                assert tips[row*32+3:row*32+29].rstrip() == line, (title,line,tips[row*32:row*32+32])
            r.press(BTN_LEFT,gap=16)
            assert nt(r,NT0) == score
            r.press(BTN_LEFT,gap=16)
            r.press(BTN_SEL,gap=14)
            wait_for_play(r)
            assert nt(r,NT0)[130:136] == b"MIRROR"
            assert r.ram(0x400,128) == board and r.ram(0x6000,0x1800) == saved
        r.nes.load(start)
        for turn,(x,o,*entry) in enumerate(moves):
            if i == 19:
                rotate_left(r)
                break
            for _ in range(480):
                if r.r('mode') != 2 or r.r('P1::state') == 1:
                    break
                r.step()
            if r.r('mode') != 2:
                break
            right = 7 if o & 1 else 6
            steer_and_drop(r,right-x,o if o & 1 else o^2,
                           right-entry[0] if entry else None, *entry[1:])
            if turn < len(deliveries):
                # Observe the live queue at spawn, before an occupied
                # column can reject a hit. The preview reads left to right.
                n = r.nes[0x390]
                assert 0 < n <= 4, (title,turn,n)
                queued = sorted(zip(r.ram(0x392,n),r.ram(0x39A,n)))
                assert queued == deliveries[turn], (title,turn,queued,deliveries)
        for _ in range(480):
            if on_result(r):
                break
            r.step()
        r.step(0,12)
        assert on_result(r) and r.ram(0x781E,2) == [1,5], title
        assert b"MIRROR" in nt(r,NT0)[64:96], title
        clocks.append(frames(r))
        if i in (0,5,6,84):
            r.press(BTN_RIGHT,gap=16)
            assert nt(r,NT0)[66:94] == header
            assert nt(r,NT0)[825:830] == b"\xf4 3/3"
            r.press(BTN_LEFT,gap=16)
        base = active_slot_base(r)
        assert bytes(r.ram(base+16,0x3F0)) == regular[16:0x400], title
        assert r.ram(base+0x415,2) == [i+1,3*(i+1)], title
        if i % 8 == 0:
            print("OK mirrored through",title)

    r.nes.reset()
    to_menu(r)
    base = active_slot_base(r)
    verify_slot(r,base,7+85)
    for i, clock in enumerate(clocks):
        offset = 0x480 + 4*i + (0 if i < 16 else 0x100 if i < 64 else 0x200)
        assert r.ram(base+offset,4) == [1,5,len(plans[i]),3], i
        old = 0x680 + 2*i
        slot = old
        if i in REVISED:
            slot = 0x400 + REVISED[i][2]
            assert r.ram(base+old,2) == [0,0], (i, "wrote obsolete Mirror clock")
        assert r.ram(base+slot,2) == list(clock.to_bytes(2,"little")), i
    for _ in range(6):
        r.press(BTN_RIGHT,gap=10)
    r.press(BTN_START,gap=16)
    before = nt(r,NT0)
    assert b"CLEAR: 16/85 STARS: 48/255" in before, before[384:416]
    r.press(BTN_SEL,gap=18)
    after = nt(r,NT0)
    assert b"MIRROR 85/85 STARS: 255/255" in after, after[384:416]
    assert after[24*32:26*32] == before[24*32:26*32]
    assert b"\xf4 \xf4 \xf4 \xf4 \xf4 \xf4 \xf4 \xf4" in after[21*32:22*32]
    r.press(BTN_SEL,gap=18)
    assert nt(r,NT0) == before
    print("OK all 85 reflected passes, misses, separate clocks and grades after reset")


if __name__ == '__main__':
    main()
