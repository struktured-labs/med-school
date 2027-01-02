"""Follow a legal winning prefix, then miss the last lock on each expansion board."""
import argparse
from field import gen_field
from puzzle_mode import play_route
from still import (picker, wait_pair, result, pose, active_slot_base, nt, NT0, gp,
                   BTN_START, BTN_LEFT, BTN_RIGHT, BTN_DOWN, BTN_UP, BTN_A,
                   BTN_B, BTN_SEL)


def near_miss(board, pill):
    choices = []
    for target in gp.reachable_locks(board):
        if not gp.is_straight_drop_reachable(board, *target):
            continue
        after, waves, _ = gp.lock_capsule(board, pill, *target)
        left = gp.count_viruses(after)
        if left and not (after[3] or after[4]):
            choices.append((left, -waves, target))
    # Prefer the smallest deficit, then an actual clear over no clear.
    return min(choices)[2]


def tempting_opening(case):
    board = case["board"]
    pill = case["queue"][0]
    def removed(pose):
        after, _, _ = gp.lock_capsule(board, pill, *pose)
        return gp.count_viruses(board) - gp.count_viruses(after)
    winners = {path[0] for path in case["wins"]}
    choices = [pose for pose in gp.reachable_locks(board) if pose not in winners]
    target = max(choices, key=lambda pose: (removed(pose),
                                            gp.is_straight_drop_reachable(board, *pose)))
    assert removed(target) >= 2 and removed(target) > removed(case["route"][0])
    return target


def miss(r, case, index, still, decoy=False):
    r.press(BTN_A, gap=14)
    board = case["board"]
    for turn, (pill, placement) in enumerate(zip(case["queue"],case["route"])):
        wait_pair(r)
        assert r.ram(0x400,128) == board and r.nes[0x7815] == (index%252 if index<504 else index-450)
        goal = tuple(placement)
        if decoy and 342 <= index < 360:
            if turn:
                goal = near_miss(board, pill)
            else:
                x,y,o=goal
                goal=(x,y,o^2)
                assert goal in gp.reachable_locks(board) and all(route[0]!=goal for route in case['wins'])
        elif decoy:
            # Take the attractive clear, then try to save the position
            # by removing as many germs as possible on each later drop.
            goal = near_miss(board, pill) if turn else tempting_opening(case)
        elif turn+1 == len(case["queue"]):
            goal = near_miss(board, pill)
        if still:
            keys = dict(A=BTN_A, B=BTN_B, L=BTN_LEFT, R=BTN_RIGHT)
            for row, key in gp.controller_route(board, goal):
                for _ in range(pose(r)[1],row):
                    r.press(BTN_DOWN, hold=1, gap=1)
                r.press(keys[key], hold=1, gap=1)
            r.step(BTN_SEL)
        else:
            play_route(r,board,goal)
        board, _, _ = gp.lock_capsule(board,pill,*goal)
    card = result(r)
    left = gp.count_viruses(board)
    assert r.ram(0x400,128) == board and r.r("P1::vcount") == left > 0
    assert r.ram(0x781e,2) == [2,0]
    assert b"CASE MISSED" in card and f"GERMS LEFT:   {left:02}".encode() in card, (index,card[352:416])
    profile = 0x6000 if r.nes[0x7805]>=10 else active_slot_base(r)
    assert r.nes[profile+0x1d+0x900*still] == 0
    r.press(BTN_B,gap=20)
    card = nt(r,NT0)
    assert f"#{253+index} (!)".encode() in card and b"PB " not in card[512:544]
    return left


def check(cases, still, offset=0):
    r = picker()
    if still:
        r.press(BTN_START,gap=18)
    def tap(key):
        r.press(key,gap=10)
    for _ in range(len(cases)//18+2):
        tap(BTN_LEFT)
    singles = 0
    for index,case in enumerate(cases,offset):
        if index % 18 == 0:
            tap(BTN_DOWN)
        if index % 6 == 0:
            tap(BTN_DOWN)
        start = r.nes.save()
        if 270 <= index < 288 or 342 <= index < 360:
            miss(r,case,index,still,decoy=True)
            r.nes.load(start)
        singles += miss(r,case,index,still) == 1
        r.nes.load(start)
        tap(BTN_RIGHT)
        if index % 6 == 5:
            tap(BTN_UP)
            tap(BTN_RIGHT)
        if index % 18 == 17:
            tap(BTN_UP)
            tap(BTN_RIGHT)
            print("checked",still,index+253,flush=True)
    print("PASS",len(cases),"losses",singles,"one-germ misses",still)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--latest',action='store_true',help='replay only the newest set')
    args = parser.parse_args()
    cases = gen_field.verify()
    offset = len(cases)-18 if args.latest else 0
    for mode in (0,1):
        check(cases[offset:],mode,offset)
