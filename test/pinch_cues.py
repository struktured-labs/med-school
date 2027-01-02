"""Miss each sheltered landing, read its cue, and verify the actual pad approach."""
import json
from pathlib import Path

from still import (picker, wait_pair, result, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_DOWN,
                   NT0, nt, gp)
from puzzle_mode import cue_line, cue_tiles, play_route


def main():
    r = picker()
    for _ in range(40):
        r.press(BTN_LEFT,gap=12)
    checked = 0
    for i, case in enumerate(json.loads(Path("test/pinch_cases.json").read_text())):
        r.press(BTN_RIGHT if i else BTN_A,gap=12)
        board = case['board']
        tucked = 0
        for turn,(pill,target) in enumerate(zip(case['queue'], case['route'])):
            wait_pair(r)
            assert r.nes[0x7815] == 36+i and r.ram(0x400,128)==board
            blocked = not gp.is_straight_drop_reachable(board,*target)
            if blocked:
                state = r.nes.save()
                for _ in range(300):
                    r.step(BTN_DOWN,6)
                    if r.nes[0x7811]==5:
                        break
                r.step(0,16)
                assert r.nes[0x781e]==2 and r.nes[0x784d]==turn, (i,turn)
                r.press(BTN_RIGHT,hold=2,gap=16)
                cue = nt(r,NT0)[20*32+4:20*32+29].rstrip()
                r.nes.load(state)
            taps = play_route(r,board,tuple(target))
            if blocked:
                assert cue == cue_tiles(cue_line(taps,target)), (i,turn,cue,taps)
                tucked += 1
            board,_,_ = gp.lock_capsule(board,pill,*target)
        assert tucked and b'CASE SOLVED!' in result(r)
        checked += tucked
    print('PASS',checked,'tuck cues across all 18 Pinch Point boards')


if __name__ == '__main__':
    main()
