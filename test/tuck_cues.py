"""Check Tuck & Slide hints against the actual pad route on the landing row."""
import json
import sys

from pause_commentary import nt, NT0
from puzzle_mode import (Rom, ROM, LAB, puzzle_records, play_route, to_menu,
                         BTN_A, BTN_B, BTN_RIGHT, BTN_START, BTN_DOWN)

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
    print("OK verified",checked,"landing cues against successful controller inputs")


if __name__ == "__main__":
    main()
