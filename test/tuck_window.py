#!/usr/bin/env python3
"""Measure the single-tap tuck window at each speed (and a few speedups).

Board: a 2-wide shaft in columns 0-1 with a side hole at row 6 (the tuck
row) and a floor at row 7. A horizontal capsule falling in the shaft can
only shift right once it is at row 6.

  row 5: ..######   (cannot shift right)
  row 6: ....####   (tuck: shift right to px=2)
  row 7: ########

We plant the capsule at (0,5) and, for every frame offset k, replay from the
plant with a single one-frame Right tap on frame k (fresh setup each time).

Spec (owner's MECHANICS_NES.md + dr-mario-te tuck_enum frame rules): per frame
gravity, then lateral, then rotation; the pill locks on the first failed drop
and the drop period is P = gravityTable[...] + 1. So a tap tucks on the frame
the pill drops onto row 6 (lateral runs after that drop) and on every later
frame until the failed drop P frames after arrival, which locks first:
the window is exactly P = g + 1 frames, and a tap one frame before arrival
(still on row 5, blocked) must NOT tuck (no retry after the drop).
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = os.environ.get("ROM", "build/medschool.nes"), os.environ.get("LAB", "build/medschool.labels")
BTN_R = 0x01

# gravity_tab[speed_base[s] + ups], speed_base = 15,25,31
GRAV_TAB = (
    [69,67,65,63,61,59,57,55,53,51,49,47,45,43,41,39,37,35,33,31]
    + [29,27,25,23,21,19,18,17,16,15,14,13,12,11,10, 9, 9, 8, 8, 7]
    + [7, 6, 6, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 4, 4, 4, 4, 4]
    + [3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    + [0]
)
SPEED_BASE = (15, 25, 31)
SPEED_NAME = ("LOW", "MED", "HI")

# Windows on earlier ROMs under this measurement (frames, arrival frame included):
#   inc7-inc9 (input before gravity + fall_retry): g + 2 (the lock-frame tap also tucked)
BEFORE_NOTE = "inc7-inc9: g+2 (input ran before the failing drop, so a tap on the lock frame also tucked)"

def grav_g(speed, ups):
    return GRAV_TAB[min(80, SPEED_BASE[speed] + ups)]

def boot(speed):
    r = Rom(ROM, LAB)
    r.start_game(0, speed, 0x12, 0x34, mode=0)
    for _ in range(300):
        if r.r("state") == 1 and r.r("throw_t") == 0:
            break
        r.step(0)
    return r

def setup(r, speed, ups):
    board = r.L.get("board", r.L.get("board1", 0x0400))
    for i in range(128):
        r.w(board + i, 0)
    # rows 0-4 empty; row 5: cols 2-7 filled; row 6: cols 4-7 filled; row 7: all
    for x in range(2, 8):
        r.w(board + 5 * 8 + x, 1)
    for x in range(4, 8):
        r.w(board + 6 * 8 + x, 1)
    for x in range(8):
        r.w(board + 7 * 8 + x, 1)
    if "speedups" in r.L:
        r.w(r.L["speedups"], ups)
    r.w(r.L["px"], 0)
    r.w(r.L["py"], 5)
    r.w(r.L["po"], 0)
    r.w(r.L["pcnt"], 0)
    r.w(r.L["pdas"], 0)
    r.w(r.L["throw_t"], 0)
    r.w(r.L["down_ok"], 1)
    r.w(r.L["state"], 1)
    r.w(r.L["speed"], speed)
    return r, board

def try_offset(r, speed, ups, k):
    """Plant, idle k frames, tap Right for one frame. -> (tucked, state-before-tap py)"""
    setup(r, speed, ups)
    for _ in range(k):
        if r.r("state") != 1:
            return False, None
        r.step(0)
    if r.r("state") != 1:
        return False, None
    py_before = r.r("py")
    r.step(BTN_R)
    return r.r("px") >= 1, py_before

def window_for(speed, ups):
    g = grav_g(speed, ups)
    r = boot(speed)
    res = []
    for k in range(0, 2 * (g + 1) + 6):
        ok, pyb = try_offset(r, speed, ups, k)
        res.append((k, ok, pyb))
        if pyb is None:
            break
    hits = [k for k, ok, _ in res if ok]
    # arrival frame = the frame on which gravity moves the pill from row 5 to 6:
    # the tap on that frame starts with py == 5 (before the step)
    arrival = max(k for k, _, pyb in res if pyb == 5)
    return hits, arrival, res, g

def run():
    configs = [(0, 0), (1, 0), (2, 0), (0, 5), (1, 5), (2, 5), (1, 10)]
    ok_all = True
    print("tuck window (single Right tap; frames that still tuck, arrival frame included):")
    print(f"{'speed':<6} {'ups':>3} {'g':>3} {'P=g+1':>5} {'window':>6} {'first':>5} {'arrival':>7}  note")
    for speed, ups in configs:
        hits, arrival, res, g = window_for(speed, ups)
        width = len(hits)
        contiguous = bool(hits) and hits == list(range(hits[0], hits[0] + width))
        ok = contiguous and width == g + 1 and hits[0] == arrival
        if not ok:
            ok_all = False
        print(f"{SPEED_NAME[speed]:<6} {ups:>3} {g:>3} {g + 1:>5} {width:>6} {hits[0] if hits else '-':>5} {arrival:>7}  {'OK' if ok else 'FAIL'}")
        if not ok:
            print("   details:", res)
    print("(" + BEFORE_NOTE + ")")
    print("PASS" if ok_all else "FAIL")
    return ok_all
if __name__ == "__main__":
    sys.exit(0 if run() else 1)
