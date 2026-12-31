"""Check landing and early-turn instructions against the actual controller route."""
import json
import sys

from pause_commentary import nt, NT0
from puzzle_mode import (Rom, ROM, LAB, puzzle_records, play_route, cue_line, to_menu,
                         BTN_A, BTN_B, BTN_RIGHT, BTN_LEFT, BTN_START, BTN_DOWN)

sys.path.insert(0, "tools")


def main():
    r = Rom(ROM, LAB)
    to_menu(r)
    cases = puzzle_records()
    solutions = json.load(open("test/puzzle_solutions.json"))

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
                assert line[4:29].rstrip() == b"FROM 4 FLAT TAP RIGHT"
                move = (4,15,0)
            taps = play_route(r,board,tuple(move))
            if rec["targets"][index] & 128:
                (x,y,o),_ = taps[0]
                names = {"L":"LEFT", "R":"RIGHT", "A":"A", "B":"B"}
                turn = ("FLAT", "B", "A A", "A")[o]
                keys = " ".join(names[key] for _,key in taps)
                cue = f"FROM {x+1} {turn} TAP {keys}".encode()
                assert y == move[1] and len(cue) <= 25
                assert line[4:29].rstrip() == cue, (pid,index,line,cue)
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
    assert line == cue_line(taps,target) == b"FROM 5 FLAT TAP R B R", line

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
    assert hint[20*32+4:20*32+29].rstrip() == cue_line(taps,turn)
    play_route(r,r.ram(0x400,128),tuple(finish))
    r.step(0,15)
    assert r.nes[0x781E] == 1
    print("OK verified early turn and",checked,"landing cues against successful controller inputs")


if __name__ == "__main__":
    main()
