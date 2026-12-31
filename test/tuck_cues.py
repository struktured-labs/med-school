"""Check landing and early-turn instructions against the actual controller route."""
import json
import sys

from pause_commentary import nt, NT0
from puzzle_mode import (Rom, ROM, LAB, puzzle_records, play_route, cue_line, cue_tiles, to_menu,
                         BTN_A, BTN_B, BTN_RIGHT, BTN_LEFT, BTN_START, BTN_DOWN)

sys.path.insert(0, "tools")


def check_direction_icons(r, row):
    # Case 58 asks for Right on row 13 and Left on row 15. Check
    # the arrowheads themselves in both background pattern tables.
    for x, tip, back in ((8, 6, 1), (14, 1, 6)):
        tile = r.frame[row*8:row*8+8, x*8:x*8+8]
        assert not tile[4, tip].any() and tile[4, back].any()
        assert tile[0].max(axis=1).min() > 120


def check_approaches(cases, solutions):
    """Compare the extra instruction with the inputs used on the winning run."""
    import gen_puzzles as gp
    from itertools import groupby
    from puzzle_draws import launch
    checked = 0
    for number in (11,17,44,51,52,54,58,61,64,69,71,105,227,228,239,249):
        pid = number-1
        if number == 58:
            # Exercise the Daily score, comparison prompt and both cue lines together.
            r = launch(333,15)
        else:
            r = Rom(ROM, LAB)
            to_menu(r)
            keys = [BTN_RIGHT]*5 + [BTN_START] + [BTN_RIGHT]*(pid//18)
            keys += [BTN_DOWN] + [BTN_RIGHT]*(pid//6%3) + [BTN_DOWN] + [BTN_RIGHT]*(pid%6)
            for key in keys + [BTN_A]:
                r.press(key, hold=2, gap=12)
        assert r.nes[0x7815] == pid
        for index, move in enumerate(solutions[pid]["solution"]):
            board = r.ram(0x400,128)
            target = tuple(move)
            if cases[pid]["targets"][index] & 128:
                target = gp.tuck_target(board,cases[pid]["queue"][index],target)
            before = r.nes.save()
            taps = play_route(r,board,target)
            if not taps or gp.is_straight_drop_reachable(board,*taps[0][0]):
                continue
            after = r.nes.save()
            r.nes.load(before)
            for _ in range(200):
                r.step(BTN_DOWN,6)
                if r.nes[0x7811] == 5:
                    break
            r.step(0,14)
            assert r.nes[0x781E] == 2 and r.nes[0x784D] == index, (number,index)
            r.press(BTN_RIGHT,hold=2,gap=16)
            screen = nt(r,NT0)
            route = gp.controller_route(board,target)
            groups = groupby(route[:-len(taps)],key=lambda step: step[0])
            text = " ".join(f"R{row+1:02}:" + "".join(k for _,k in group) for row,group in groups)
            assert screen[19*32+4:19*32+29].rstrip() == cue_tiles(text.encode()), (number,index,screen[608:640],text)
            if number == 58:
                check_direction_icons(r, 19)
                assert b"DAILY SCORE:  0/5" in screen[17*32:18*32]
                assert b"RIGHT: COMPARE" in screen[18*32:19*32]
                assert text == "R13:R R15:L" and cue_tiles(b"FROM 4 FLAT TAP B") in screen
            r.press(BTN_RIGHT,hold=2,gap=16)
            compare = nt(r,NT0)
            if number == 58:
                check_direction_icons(r, 2)
            assert compare[2*32+4:2*32+29].rstrip() == cue_tiles(text.encode())
            assert compare[25*32+4:25*32+29] == screen[20*32+4:20*32+29]
            assert compare[4*32+14:4*32+18].rstrip() == f"#{number:02}".encode()
            checked += 1
            r.nes.load(after)
        r.step(0,15)
        assert r.nes[0x781E] == 1, number
    assert checked == 19, checked
    print("OK verified",checked,"approaches to sheltered entries")



def main():
    r = Rom(ROM, LAB)
    to_menu(r)
    cases = puzzle_records()
    solutions = json.load(open("test/puzzle_solutions.json"))
    check_approaches(cases, solutions)

    def tap(btn):
        r.press(btn, hold=2, gap=13)

    for btn in [BTN_RIGHT]*5 + [BTN_START] + [BTN_RIGHT]*3:
        tap(btn)
    checked = 0
    for pid in range(54, 72):
        if pid != 54 and pid % 6 == 0:
            for btn in (BTN_B, BTN_DOWN, BTN_RIGHT, BTN_DOWN, BTN_RIGHT):
                tap(btn)
        tap(BTN_A)
        assert r.nes[0x7815] == pid
        rec = cases[pid]
        for index, move in enumerate(solutions[pid]["solution"]):
            state = r.nes.save()
            board = r.ram(0x400,128)
            # Let the capsule hit the roof and waste any remaining drops.
            if rec["targets"][index] & 128:
                for _ in range(150):
                    r.step(BTN_DOWN,6)
                    if r.nes[0x7811] == 5:
                        break
                r.step(0,14)
                assert r.nes[0x781E] == 2 and r.nes[0x784D] == index, (pid,index)
                tap(BTN_RIGHT)
                line = nt(r,NT0)[20*32:21*32]
                r.nes.load(state)
            if pid == 65 and index == 1:
                assert line[4:29].rstrip() == cue_tiles(b"FROM 4 FLAT TAP RIGHT")
                move = (4,15,0)
            taps = play_route(r,board,tuple(move))
            if rec["targets"][index] & 128:
                (x,y,o),_ = taps[0]
                names = {"L":"LEFT", "R":"RIGHT", "A":"A", "B":"B"}
                turn = ("FLAT", "B", "A A", "A")[o]
                keys = " ".join(names[key] for _,key in taps)
                cue = f"FROM {x+1} {turn} TAP {keys}".encode()
                assert y == move[1] and len(cue) <= 25
                assert line[4:29].rstrip() == cue_tiles(cue), (pid,index,line,cue)
                checked += 1
        r.step(0,15)
        assert r.nes[0x781E] == 1
    # The long right-turn-right sequence in case 18 needs compact
    # direction names to fit between the frame edges.
    r = Rom(ROM, LAB)
    to_menu(r)
    for key in [BTN_RIGHT]*5 + [BTN_START, BTN_DOWN, BTN_LEFT, BTN_DOWN, BTN_LEFT, BTN_A]:
        tap(key)
    assert r.nes[0x7815] == 17
    start = r.nes.save()
    r.step(BTN_DOWN, 150)
    tap(BTN_RIGHT)
    line = nt(r,NT0)[20*32+4:20*32+29].rstrip()
    r.nes.load(start)
    target = tuple(solutions[17]["solution"][0])
    taps = play_route(r,r.ram(0x400,128),target)
    assert cue_line(taps,target) == b"FROM 5 FLAT TAP R B R"
    assert line == cue_tiles(cue_line(taps,target)), line

    # Case 49 turns five rows before landing. Check both the earlier
    # controller instruction and the final destination on the same card.
    r = Rom(ROM, LAB)
    to_menu(r)
    for key in [BTN_RIGHT]*5 + [BTN_START, BTN_RIGHT, BTN_RIGHT, BTN_DOWN, BTN_RIGHT, BTN_RIGHT, BTN_A]:
        tap(key)
    assert r.nes[0x7815] == 48
    first, turn, finish = solutions[48]["solution"]
    play_route(r,r.ram(0x400,128),tuple(first))
    state = r.nes.save()
    for _ in range(150):
        r.step(BTN_DOWN,6)
        if r.nes[0x7811] == 5:
            break
    r.step(0,14)
    assert r.nes[0x781E] == 2 and r.nes[0x784D] == 1
    tap(BTN_RIGHT)
    hint = nt(r,NT0)
    assert b"MOVE 2 COL 6 ROW 12 TUCK" in hint
    r.nes.load(state)
    taps = play_route(r,r.ram(0x400,128),tuple(turn))
    assert taps[0][0][1] == 6
    assert hint[20*32+4:20*32+29].rstrip() == cue_tiles(cue_line(taps,turn))
    play_route(r,r.ram(0x400,128),tuple(finish))
    r.step(0,15)
    assert r.nes[0x781E] == 1
    print("OK verified early turn and",checked,"landing cues against successful controller inputs")


if __name__ == "__main__":
    main()
