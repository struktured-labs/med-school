#!/usr/bin/env python3
"""Measure the single-tap tuck window at each speed (and a few speedups).

Board: a 2-wide shaft in columns 0-1 with a side hole at row 6 (the tuck
row) and a floor at row 7. A horizontal capsule falling in the shaft can
only shift right once it is at row 6.

  row 5: ..######   (cannot shift right)
  row 6: ....####   (tuck: shift right to px=2)
  row 7: ########

For each (speed, speedups) we plant the capsule at (0,5), let it fall into
row 6, then on each subsequent frame try a one-frame Right tap (fresh
emulator each time) and count how many offsets still tuck.

Public classic rule (community documentation, not a commercial ROM):
lateral input before gravity; a landed capsule locks on the next gravity
tick, so the full gravity period at the tuck row is usable. After the
fix the window must be at least grav_g+1 frames at 0 speedups (arrival
retry + the period + the lock-frame tap, minus the pre-drop frame).
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = os.environ.get("ROM", "build/medschool.nes"), os.environ.get("LAB", "build/medschool.labels")
BTN_R = 0x01

# gravity_tab[speed_base[s] + ups], speed_base = 15,20,31
GRAV_TAB = (
    [69,67,65,63,61,59,57,55,53,51,49,47,45,43,41,39,37,35,33,31]
    + [29,27,25,23,21,19,18,17,16,15,14,13,12,11,10, 9, 9, 8, 8, 7]
    + [7, 6, 6, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 4, 4, 4, 4, 4]
    + [3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    + [0]
)
SPEED_BASE = (15, 20, 31)
SPEED_NAME = ("LOW", "MED", "HI")

# Window measured on inc6 (gravity-then-lock, no input on the lock frame),
# recorded here so the test can print before/after even after the ROM moves on.
# Filled in by running this file against the inc6 ROM; 0 means "not recorded".
BEFORE = {  # inc6 (gravity/lock before input): the lock frame did not tuck
    (0, 0): 39, (1, 0): 29, (2, 0): 13,
    (0, 5): 29, (1, 5): 19, (2, 5): 9,
    (1, 10): 14,
}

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

def wait_arrival(r, limit=200):
    """Step with no input until py==6 (landed on the tuck row) or we lock/fail."""
    for i in range(limit):
        py = r.r("py")
        st = r.r("state")
        if st != 1:
            return None
        if py == 6:
            return i
        if py > 6:
            return None
        r.step(0)
    return None

def try_offset(r, speed, ups, offset):
    """Arrive at row 6, wait `offset` idle frames, tap Right for one frame.
    Success = px moved to 2 (tucked) or later dropped into the hole."""
    setup(r, speed, ups)
    if wait_arrival(r) is None:
        return False, "no-arrival", None
    # offset 0 = tap on the arrival frame (already at py=6 when wait_arrival returns,
    # but arrival was the previous step). wait_arrival returns AFTER the step that
    # first shows py==6, so we are already on the first frame at the tuck row
    # and have not yet applied a tap on that frame. For offset>0, idle first.
    for _ in range(offset):
        if r.r("state") != 1 or r.r("py") != 6:
            return False, "left-early", (r.r("state"), r.r("py"), r.r("px"))
        r.step(0)
    if r.r("state") != 1:
        return False, "locked", None
    r.step(BTN_R)
    px, py, st = r.r("px"), r.r("py"), r.r("state")
    # one tap shifts one column; locking after that shift (ST_CHECK=2) still counts
    tucked = px >= 1
    return tucked, f"px={px} py={py} st={st}", (px, py, st)

def window_for(speed, ups, max_scan=None):
    g = grav_g(speed, ups)
    if max_scan is None:
        max_scan = g + 8
    r = boot(speed)
    hits = []
    first_fail_after = None
    details = []
    for off in range(max_scan + 1):
        ok, why, _ = try_offset(r, speed, ups, off)
        details.append((off, ok, why))
        if ok:
            hits.append(off)
        elif hits and first_fail_after is None:
            first_fail_after = off
            # keep scanning a couple more to show the edge
            if off > hits[-1] + 2:
                break
    # consecutive window from the first success
    width = 0
    if hits:
        start = hits[0]
        while start + width in hits:
            width += 1
    return width, hits, details, g

def run():
    configs = [(0, 0), (1, 0), (2, 0), (0, 5), (1, 5), (2, 5), (1, 10)]
    ok_all = True
    print("tuck window (single Right tap, frames at the tuck row that still land):")
    print(f"{'speed':<10} {'ups':>3} {'g':>4} {'before':>7} {'after':>6}  hits  note")
    for speed, ups in configs:
        width, hits, details, g = window_for(speed, ups)  # boots inside
        before = BEFORE.get((speed, ups), 0)
        # After the fix: at least the gravity period, plus the lock-frame tap,
        # and the arrival-frame retry. Allow g or g+1 or g+2 depending on
        # whether arrival is counted in this measurement (we count frames
        # starting at the first frame py==6 is visible, which is the arrival
        # frame after the drop step).
        min_ok = g + 1
        measure = os.environ.get("MEASURE_ONLY")
        status = "OK" if (measure or width >= min_ok) else "FAIL"
        if not measure and width < min_ok:
            ok_all = False
        print(f"{SPEED_NAME[speed]:<10} {ups:>3} {g:>4} {before:>7} {width:>6}  {hits[:8]}{'...' if len(hits)>8 else ''}  {status}")
        if width < min_ok:
            print("   details:", details[: min(len(details), g + 6)])
    if os.environ.get("MEASURE_ONLY"):
        print("MEASURE_ONLY (no pass/fail on width)")
        print("BEFORE = {")
        # widths were printed per row; re-state for easy paste is done above
        print("}")
        return True
    print("PASS" if ok_all else "FAIL")
    return ok_all

if __name__ == "__main__":
    sys.exit(0 if run() else 1)
