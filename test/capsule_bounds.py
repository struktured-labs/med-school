#!/usr/bin/env python3
"""Exhaustive in-bounds check: a capsule half never occupies a cell outside
the 8x16 bottle, and never sits above row 0 except as the clipped top half of a
vertical capsule at row 0 (legal in every column, spec tuck_enum _legal_table). Every column, row 0..15, both orientations, both
rotation directions, empty / walled / occupied neighbors, and the throw window.

Also checks every move against the spec rules exactly (owner's MECHANICS_NES.md +
dr-mario-te tuck_enum): a lateral tap moves one column if legal; a rotation lands
in place if legal, else -- only when the result is horizontal -- ONE left kick
(x-1), else it is rejected. No right kick, no kick for vertical results. A vertical
capsule in row 0 is legal in every column (top half off the field, clipped; Dec 2026 spawn fix
removed the old "lid" that allowed it only in the neck, cols 3-4).
"""
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_R, BTN_L, BTN_A, BTN_B = 0x01, 0x02, 0x80, 0x40
NECK = (3, 4)

def halves(px, py, po):
    if po & 1:
        return [(px, py), (px, py - 1)]
    return [(px, py), (px + 1, py)]

def legal_cells(cells):
    for x, y in cells:
        if x < 0 or x > 7 or y > 15:
            return False
        if y < 0 and y != -1:
            return False
    return True

def boot():
    r = Rom(ROM, LAB)
    r.start_game(0, 1, 0x12, 0x34, mode=0)
    for _ in range(300):
        if r.r("state") == 1 and r.r("throw_t") == 0:
            break
        r.step(0)
    assert r.r("state") == 1, "never entered ST_FALL"
    return r

def clear_board(r, occupied):
    base = r.L.get("board", r.L.get("board1", 0x0400))
    for i in range(128):
        r.w(base + i, 0)
    for (x, y) in occupied:
        if 0 <= x <= 7 and 0 <= y <= 15:
            r.w(base + y * 8 + x, 1)
    return base

def plant(r, px, py, po, throw_t=0, occupied=()):
    clear_board(r, occupied)
    r.w(r.L["px"], px)
    r.w(r.L["py"], py)
    r.w(r.L["po"], po)
    r.w(r.L["throw_t"], throw_t)
    r.w(r.L["pcnt"], 0)
    r.w(r.L["pdas"], 0)
    r.w(r.L["down_ok"], 1)
    r.w(r.L["state"], 1)

def pose(r):
    return r.r("px"), r.r("py"), r.r("po")

def check_pose(px, py, po, ctx):
    cells = halves(px, py, po)
    if cells[0] == cells[1] or not legal_cells(cells):
        print(f"FAIL {ctx} pose=({px},{py},{po}) cells={cells}")
        return False
    return True

def model_legal(px, py, po, occ):
    if px < 0 or px > 7 or py < 0 or py > 15:
        return False
    if po & 1 == 0 and px > 6:
        return False
    cells = halves(px, py, po)
    if not legal_cells(cells):
        return False
    return not any(c in occ for c in cells)

def expected(px, py, po, btn, occ):
    if btn in (BTN_L, BTN_R):
        nx = px + (1 if btn == BTN_R else -1)
        return (nx, py, po) if model_legal(nx, py, po, occ) else (px, py, po)
    cand = (po - 1) & 3 if btn == BTN_A else (po + 1) & 3
    if model_legal(px, py, cand, occ):
        return (px, py, cand)
    if cand & 1 == 0 and px > 0 and model_legal(px - 1, py, cand, occ):
        return (px - 1, py, cand)
    return (px, py, po)

def neighbors(px, py, po):
    sets = {
        "empty": [],
        "left":  [(px - 1, py)] if px > 0 else [],
        "right": [],
        "below": [(px, min(15, py + 1))],
        "above": [(px, py - 1)] if py > 0 else [],
        "sides": [],
    }
    if po & 1:
        if px < 7:
            sets["right"] = [(px + 1, py)]
            sets["sides"].append((px + 1, py))
        if px > 0:
            sets["sides"].append((px - 1, py))
    else:
        if px + 2 <= 7:
            sets["right"] = [(px + 2, py)]
        if px > 0:
            sets["sides"].append((px - 1, py))
        if px + 2 <= 7:
            sets["sides"].append((px + 2, py))
    return sets

def run():
    r = boot()
    fails = 0
    cases = 0
    for throw in (0, 12):
        for occ_name, _ in (("empty", None), ("left", None), ("right", None),
                            ("below", None), ("above", None), ("sides", None)):
            for py in range(16):
                for px in range(8):
                    for po in range(4):
                        if not legal_cells(halves(px, py, po)):
                            continue
                        cap = set(halves(px, py, po))
                        occupied = [(x, y) for x, y in neighbors(px, py, po)[occ_name]
                                    if (x, y) not in cap]
                        for btn, name in ((BTN_A, "rotA"), (BTN_B, "rotB"),
                                          (BTN_L, "left"), (BTN_R, "right")):
                            plant(r, px, py, po, throw_t=throw, occupied=occupied)
                            r.step(0)
                            plant(r, px, py, po, throw_t=throw, occupied=occupied)
                            r.step(btn)
                            nx, ny, no = pose(r)
                            ctx = f"t={throw} {occ_name} ({px},{py},{po}) {name} -> ({nx},{ny},{no})"
                            if not check_pose(nx, ny, no, ctx):
                                fails += 1
                            exp = expected(px, py, po, btn, set(occupied))
                            if throw:
                                exp = (px, py, po)       # throw lock (Carmelo 2026-12-08): no input while thrown
                            if (nx, ny, no) != exp:
                                print(f"FAIL rule {ctx} expected {exp}")
                                fails += 1
                            cases += 1
                            if r.r("state") != 1:
                                r.w(r.L["state"], 1)
    print(f"capsule_bounds: {cases} moves, {fails} failures")
    print("PASS" if fails == 0 else "FAIL")
    return fails == 0

if __name__ == "__main__":
    sys.exit(0 if run() else 1)
