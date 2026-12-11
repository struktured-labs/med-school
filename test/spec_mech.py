#!/usr/bin/env python3
"""Spec conformance: gravity / speed tables, fall periods, speed-up schedule, virus placement.

Spec (owner only): MECHANICS_NES.md section 4 + dr-mario-te experiments/tuck_enum.py constants
(GRAVITY_TABLE 81 entries, SPEED_BASE LOW/MED/HI = 15/25/31, speed-up cap 49, P = table + 1,
soft drop 2 frames/row) and section 2 (virus count 4(L+1) capped at 84, no 4-runs).
  1. ROM gravity_tab / speed_base bytes equal the spec constants
  2. measured natural fall period == table[base + ups] + 1 for each speed, several speed-ups
  3. soft drop (DOWN only) == 2 frames per row
  4. speed-up schedule: +1 after every 10th lock, capped at 49, reset by a new round
  5. virus count == min(4(L+1), 84), all in rows >= min(6, 16-ceil(n/8)), no 4-runs; the 3-run
     rate is reported (spec says at most 2 same-colour in a line at L11)
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
ROM, LAB = os.environ.get("ROM", "build/medschool.nes"), os.environ.get("LAB", "build/medschool.labels")
GRAVITY_TABLE = (
    69, 67, 65, 63, 61, 59, 57, 55, 53, 51, 49, 47, 45, 43, 41, 39, 37, 35, 33, 31,
    29, 27, 25, 23, 21, 19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 9, 9, 8, 8, 7,
    7, 6, 6, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 4, 4, 4, 4, 4,
    3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0)
SPEED_BASE = (15, 25, 31); NAME = ("LOW", "MED", "HI"); CAP = 49
BTN_DOWN = 0x04
fails = []
def BOARD(r): return r.L.get("board", r.L.get("board1", 0x0400))
def check(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok: fails.append(msg)

def boot(speed, level=0):
    r = Rom(ROM, LAB)
    r.start_game(level, speed, 0x12, 0x34, mode=0)
    for _ in range(400):
        if r.r("state") == 1 and r.r("throw_t") == 0: break
        r.step(0)
    return r

def clear_board(r):
    b = BOARD(r)
    for i in range(128): r.w(b + i, 0)
    return b

def plant(r, speed, ups, px=3, py=0, po=0):
    clear_board(r)
    r.w(r.L["speedups"], ups); r.w(r.L["speed"], speed)
    r.w(r.L["px"], px); r.w(r.L["py"], py); r.w(r.L["po"], po)
    r.w(r.L["pcnt"], 0); r.w(r.L["pdas"], 0); r.w(r.L["throw_t"], 0); r.w(r.L["down_ok"], 1)
    r.w(r.L["state"], 1)

# 1 ----------------------------------------------------------------------------------------
r = boot(1)
tab = tuple(r.nes[r.L["gravity_tab"] + i] for i in range(81))
check(tab == GRAVITY_TABLE, "gravity table (81 entries) equals the spec")
base = tuple(r.nes[r.L["speed_base"] + i] for i in range(3))
check(base == SPEED_BASE, "speed bases LOW/MED/HI = %s (spec %s)" % (base, SPEED_BASE))

# 2 / 3 ------------------------------------------------------------------------------------
for speed in (0, 1, 2):
    r = boot(speed)
    for ups in (0, 5, 12):
        g = GRAVITY_TABLE[min(80, SPEED_BASE[speed] + ups)]
        plant(r, speed, ups)
        rows = []; last = r.r("py"); t = 0
        for _ in range(8 * (g + 1) + 5):
            r.step(0); t += 1
            if r.r("state") != 1: break
            if r.r("py") != last:
                rows.append(t); last = r.r("py")
        per = [b - a for a, b in zip(rows, rows[1:])]
        check(len(per) >= 3 and all(p == g + 1 for p in per),
              "%s ups=%d natural fall period %s (spec table %d + 1 = %d)" % (NAME[speed], ups, per[:4], g, g + 1))
    plant(r, speed, 0)
    rows = []; last = r.r("py"); t = 0
    r.step(0)  # settle one frame, then hold DOWN
    for _ in range(40):
        r.step(BTN_DOWN); t += 1
        if r.r("state") != 1: break
        if r.r("py") != last:
            rows.append(t); last = r.r("py")
    per = [b - a for a, b in zip(rows, rows[1:])]
    check(len(per) >= 5 and set(per) == {2}, "%s soft drop periods %s (spec: 2 frames/row)" % (NAME[speed], per[:8]))

# 4 ----------------------------------------------------------------------------------------
def lock_one(r):
    """plant a capsule on the floor with the gravity counter primed; step until it locks."""
    plant(r, r.r("speed"), r.r("speedups"), px=3, py=15, po=0)
    r.w(r.L["pcnt"], 90)  # past any threshold: next gravity step is a failed drop -> lock
    for _ in range(4):
        r.step(0)
        if r.r("state") != 1: break
    for _ in range(300):
        if r.r("state") == 1 and r.r("throw_t") == 0: return True
        if r.r("mode") != 2: return False
        r.step(0)
    return False
r = boot(1)
r.w(r.L["speedups"], 0); r.w(r.L["locked"], 0)
seq = []
for n in range(1, 21):
    if not lock_one(r): print("note: game left play state at lock", n); break
    seq.append(r.r("speedups"))
exp = [n // 10 for n in range(1, 21)]
check(seq == exp, "speed-up +1 after every 10th lock: speedups after locks 1..%d = %s (expected %s)" % (len(seq), seq, exp[:len(seq)]))
r = boot(1); r.w(r.L["speedups"], CAP); r.w(r.L["locked"], 9)
lock_one(r)
check(r.r("speedups") == CAP, "speed-ups cap at %d (got %d)" % (CAP, r.r("speedups")))

# 5 ----------------------------------------------------------------------------------------
def virus_board(level, s0, s1):
    r = Rom(ROM, LAB); r.start_game(level, 1, s0, s1, mode=0)
    b = BOARD(r); cells = [r.nes[b + i] for i in range(128)]
    return [(c & 3) if (c & 4) else 0 for c in cells], r.r("vcount")
def runs(cols, n):
    mx3 = 0; mx4 = 0
    for line in [[cols[y * 8 + x] for x in range(8)] for y in range(16)] + [[cols[y * 8 + x] for y in range(16)] for x in range(8)]:
        k = 0; prev = 0
        for c in line + [0]:
            if c and c == prev: k += 1
            else:
                if prev and k >= 3: mx3 += 1
                if prev and k >= 4: mx4 += 1
                k = 1 if c else 0
            prev = c
    return mx3, mx4
import random
rnd = random.Random(5)
print("virus placement (level: boards with a 3-run / boards with a 4-run of 20)")
for level in (0, 3, 8, 11, 14, 17, 20):
    n3 = n4 = 0; badcount = badrow = 0
    want = min(4 * (level + 1), 84); vtop = min(6, 16 - (want + 7) // 8)
    for _ in range(20):
        cols, vc = virus_board(level, rnd.randrange(1, 256), rnd.randrange(1, 256))
        if sum(1 for c in cols if c) != want or vc != want: badcount += 1
        if any(cols[i] for i in range(vtop * 8)): badrow += 1
        a, b = runs(cols, 0); n3 += a > 0; n4 += b > 0
    print("  L%-2d: 3-run %2d/20, 4-run %2d/20, wrong count %d, above top row %d" % (level, n3, n4, badcount, badrow))
    check(badcount == 0, "L%d virus count == %d" % (level, want))
    check(badrow == 0, "L%d all viruses at or below row %d" % (level, vtop))
    check(n4 == 0, "L%d no 4-run of viruses" % level)
    if level == 11: check(n3 == 0, "L11 no 3-run of same-colour viruses (spec section 2: max 2 in a line)")
print("PASS" if not fails else "FAIL: %d" % len(fails))
sys.exit(1 if fails else 0)
