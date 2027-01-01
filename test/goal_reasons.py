"""Germ-free misses must name the failed target and show the exact deficit."""
from puzzle_mode import play_route
from still import BTN_A, BTN_START, gp, picker, pose, result, wait_pair, BTN_SEL, BTN_DOWN
from still import BTN_LEFT, BTN_RIGHT, BTN_B


# Six distinct causes of failure. For example 47 clears once on each
# drop while 167 sets up a single long cascade on the second drop.
MISSES = {
    47: ([(4,15,1), (4,15,3)], b"BEST CHAIN:   01/02"),
    74: ([(3,2,2)], b"NECK BLOCKED: 01/00"),
    127: ([(1,12,2), (5,12,1)], b"2L+ DROPS:    01/02"),
    167: ([(3,10,0), (3,15,0)], b"2X+ DROPS:    01/02"),
    201: ([(0,12,2), (7,12,3)], b"CELLS LEFT:   04/00"),
    217: ([(7,13,1), (3,12,3)], b"BEST LINES:   02/03"),
}


def check(still):
    r = picker()
    if still:
        r.press(BTN_START, gap=18)
    menu = r.nes.save()
    keys = dict(L=BTN_LEFT, R=BTN_RIGHT, A=BTN_A, B=BTN_B)
    for case, (path, reason) in MISSES.items():
        r.nes.load(menu)
        index = case-1
        for off, value in enumerate((index//18, index//6 % 3, index, index % 6)):
            r.w(0x7813+off, value)
        r.press(BTN_A, gap=12)
        for target in path:
            wait_pair(r)
            board = r.ram(0x400, 128)
            if still:
                for row, key in gp.controller_route(board, target):
                    for _ in range(pose(r)[1], row):
                        r.press(BTN_DOWN, hold=1, gap=1)
                    r.press(keys[key], hold=1, gap=1)
                r.step(BTN_SEL)
            else:
                play_route(r, board, target)
        card = result(r)
        assert r.ram(0x781e, 2) == [2, 0] and not r.r("P1::vcount")
        assert b"GOAL SHORT" in card[64:96] and b"CASE MISSED" not in card
        assert b"GERMS CLEARED" in card[384:416] and reason in card[352:384], case
        print(case, "STILL" if still else "NORMAL", reason.decode())


if __name__ == "__main__":
    check(False)
    check(True)
