#!/usr/bin/env python3
"""Offline physics-verified puzzle generator for Med School Case Files (Bank 2).

Generates 90 verified puzzles: 5 categories x 3 difficulties x 6 puzzles each:
  Cat 0: 1-MOVE CLEAR  (6 Easy, 6 Med, 6 Hard)
  Cat 1: 2-MOVE COMBO  (6 Easy, 6 Med, 6 Hard)
  Cat 2: CHAIN SETUP   (6 Easy, 6 Med, 6 Hard)
  Cat 3: TUCK & SLIDE  (6 Easy, 6 Med, 6 Hard)
  Cat 4: NECK ESCAPE   (6 Easy, 6 Med, 6 Hard)

Outputs:
  src/puzzle_data.inc         (ca65 BANK2_RO tables)
  test/puzzle_solutions.json  (verified solution placements for emulator tests)
"""
import json
import os
from collections import deque

PILL_A = (1, 1, 1, 2, 2, 2, 3, 3, 3)
PILL_B = (1, 2, 3, 1, 2, 3, 1, 2, 3)
PILL_ID = {(PILL_A[i], PILL_B[i]): i for i in range(9)}

def germ(c): return c | 0x04
def single(c): return c
def link_l(c): return c | 0x40
def link_r(c): return c | 0x30
def link_u(c): return c | 0x20
def link_d(c): return c | 0x10

LINK_DELTA = (0, -8, 8, -1, 1)

OBJ_CLEAR_ALL = 0
OBJ_CHAIN_2X  = 1
OBJ_COMBO_2L  = 2
OBJ_NECK_CLR  = 3

def idx(r, c): return r * 8 + c

def count_viruses(board):
    return sum(1 for v in board if v & 0x04)

def find_clears(board):
    mask = [0] * 128
    lines = 0
    for r in range(16):
        c = 0
        while c < 8:
            col = board[r * 8 + c] & 3
            if col == 0:
                c += 1
                continue
            c2 = c
            while c2 < 8 and (board[r * 8 + c2] & 3) == col:
                c2 += 1
            if c2 - c >= 4:
                lines += 1
                for k in range(c, c2):
                    mask[r * 8 + k] = 1
            c = c2
    for c in range(8):
        r = 0
        while r < 16:
            col = board[r * 8 + c] & 3
            if col == 0:
                r += 1
                continue
            r2 = r
            while r2 < 16 and (board[r2 * 8 + c] & 3) == col:
                r2 += 1
            if r2 - r >= 4:
                lines += 1
                for k in range(r, r2):
                    mask[k * 8 + c] = 1
            r = r2
    return mask, lines

def apply_clear(board, mask):
    b = list(board)
    for i in range(128):
        if mask[i]:
            lnk = b[i] >> 4
            if lnk in (1, 2, 3, 4):
                p = i + LINK_DELTA[lnk]
                if 0 <= p < 128 and not mask[p]:
                    b[p] &= 0x07
    for i in range(128):
        if mask[i]:
            b[i] = 0
    return b

def gravity_step(board):
    b = list(board)
    moved = False
    for r in range(14, -1, -1):
        for c in range(8):
            i = r * 8 + c
            v = b[i]
            if v == 0 or (v & 0x04):
                continue
            lnk = v >> 4
            if lnk == 0:
                if b[i + 8] == 0:
                    b[i + 8] = v
                    b[i] = 0
                    moved = True
            elif lnk == 4:
                if b[i + 8] == 0 and b[i + 9] == 0:
                    b[i + 8] = v
                    b[i + 9] = b[i + 1]
                    b[i] = 0
                    b[i + 1] = 0
                    moved = True
            elif lnk == 1:
                if b[i + 8] == 0:
                    b[i + 8] = v
                    b[i] = b[i - 8]
                    b[i - 8] = 0
                    moved = True
    return b, moved

def settle_board(board):
    b = list(board)
    waves = 0
    total_lines = 0
    while True:
        mask, lines = find_clears(b)
        if lines == 0:
            break
        waves += 1
        total_lines += lines
        b = apply_clear(b, mask)
        while True:
            b, moved = gravity_step(b)
            if not moved:
                break
    return b, waves, total_lines

def is_board_clean(board):
    if board[idx(0, 3)] != 0 or board[idx(0, 4)] != 0:
        return False
    _, lines = find_clears(board)
    if lines > 0:
        return False
    _, moved = gravity_step(board)
    if moved:
        return False
    for i, v in enumerate(board):
        lnk = v >> 4
        if lnk:
            p = i + LINK_DELTA[lnk]
            if not (0 <= p < 128) or board[p] == 0:
                return False
            opp = {1: 2, 2: 1, 3: 4, 4: 3}[lnk]
            if (board[p] >> 4) != opp:
                return False
    return True

def capsule_cells(x, y, o):
    if o in (0, 2):
        return (x, y), (x + 1, y)
    else:
        return (x, y), (x, y - 1)

def can_place(board, x, y, o):
    (x1, y1), (x2, y2) = capsule_cells(x, y, o)
    for cx, cy in ((x1, y1), (x2, y2)):
        if cx < 0 or cx >= 8 or cy < 0 or cy >= 16:
            return False
        if board[idx(cy, cx)] != 0:
            return False
    return True

def is_grounded(board, x, y, o):
    (x1, y1), (x2, y2) = capsule_cells(x, y, o)
    if o in (0, 2):
        return y1 == 15 or board[idx(y1 + 1, x1)] != 0 or board[idx(y2 + 1, x2)] != 0
    else:
        return y1 == 15 or board[idx(y1 + 1, x1)] != 0

def reachable_locks(board):
    if not can_place(board, 3, 0, 0):
        return []
    start = (3, 0, 0)
    vis = {start}
    q = deque([start])
    locks = []
    while q:
        x, y, o = q.popleft()
        if is_grounded(board, x, y, o):
            locks.append((x, y, o))
        for dx in (-1, 1):
            nx = x + dx
            if can_place(board, nx, y, o) and (nx, y, o) not in vis:
                vis.add((nx, y, o))
                q.append((nx, y, o))
        if can_place(board, x, y + 1, o) and (x, y + 1, o) not in vis:
            vis.add((x, y + 1, o))
            q.append((x, y + 1, o))
        for no in ((o + 1) & 3, (o - 1) & 3):
            if can_place(board, x, y, no):
                if (x, y, no) not in vis:
                    vis.add((x, y, no))
                    q.append((x, y, no))
            elif no in (0, 2) and can_place(board, x - 1, y, no):
                if (x - 1, y, no) not in vis:
                    vis.add((x - 1, y, no))
                    q.append((x - 1, y, no))
    return locks

def lock_capsule(board, pid, x, y, o):
    b = list(board)
    ca, cb = PILL_A[pid], PILL_B[pid]
    if o == 0:
        b[idx(y, x)] = link_l(ca)
        b[idx(y, x + 1)] = link_r(cb)
    elif o == 2:
        b[idx(y, x)] = link_l(cb)
        b[idx(y, x + 1)] = link_r(ca)
    elif o == 1:
        b[idx(y, x)] = link_d(ca)
        b[idx(y - 1, x)] = link_u(cb)
    else:
        b[idx(y, x)] = link_d(cb)
        b[idx(y - 1, x)] = link_u(ca)
    return settle_board(b)

def check_objective(board_after, waves, lines, obj_type, obj_param):
    if count_viruses(board_after) > 0:
        return False
    if obj_type == OBJ_CHAIN_2X:
        return waves >= max(2, obj_param)
    if obj_type == OBJ_COMBO_2L:
        return lines >= max(2, obj_param)
    if obj_type == OBJ_NECK_CLR:
        for r in range(4):
            for c in (3, 4):
                if board_after[idx(r, c)] != 0:
                    return False
        return True
    return True

def solve_puzzle(board, queue, obj_type, obj_param, max_caps):
    def dfs(b, depth, max_waves, max_lines, path):
        if depth == max_caps:
            return None
        pid = queue[depth]
        for (x, y, o) in reachable_locks(b):
            nb, w, l = lock_capsule(b, pid, x, y, o)
            nw = max(max_waves, w)
            nl = max(max_lines, l)
            npath = path + [(x, y, o)]
            if check_objective(nb, nw, nl, obj_type, obj_param):
                return npath
            if depth + 1 < max_caps:
                if nb[idx(0, 3)] == 0 and nb[idx(0, 4)] == 0:
                    res = dfs(nb, depth + 1, nw, nl, npath)
                    if res is not None:
                        return res
        return None
    return dfs(board, 0, 0, 0, [])

def is_straight_drop_reachable(board, x, y, o):
    (x1, y1), (x2, y2) = capsule_cells(x, y, o)
    for cx, cy in ((x1, y1), (x2, y2)):
        for ry in range(0, cy):
            if board[idx(ry, cx)] != 0:
                return False
    return True

def rot_colors(c, shift):
    return ((c - 1 + shift) % 3) + 1

def build_cat0(diff, var):
    b = [0] * 128
    c1 = rot_colors(1, var)
    c2 = rot_colors(2, var)
    c3 = rot_colors(3, var)
    if diff == 0:
        col = 1 + (var % 6)
        if var % 2 == 0:
            b[idx(15, col)] = germ(c1)
            b[idx(14, col)] = single(c1)
            b[idx(13, col)] = single(c1)
            if var >= 2:
                b[idx(15, (col + 2) % 8)] = single(c2)
            pid = PILL_ID[(c1, c2)]
        else:
            c0 = 1 + (var % 4)
            b[idx(15, c0)] = germ(c1)
            b[idx(15, c0 + 1)] = single(c1)
            b[idx(15, c0 + 2)] = single(c1)
            pid = PILL_ID[(c1, c3)]
        return b, [pid, PILL_ID[(c2, c3)]], 1, OBJ_CLEAR_ALL, 0, 0
    elif diff == 1:
        c0 = 1 + (var % 5)
        if var % 2 == 0:
            b[idx(15, c0)] = germ(c1)
            b[idx(14, c0)] = single(c1)
            b[idx(13, c0)] = single(c1)
            b[idx(15, c0 + 1)] = germ(c2)
            b[idx(14, c0 + 1)] = single(c2)
            b[idx(13, c0 + 1)] = single(c2)
            pid = PILL_ID[(c1, c2)]
        else:
            c0 = 1 + (var % 4)
            b[idx(15, c0)] = germ(c1)
            b[idx(15, c0 + 3)] = germ(c1)
            pid = PILL_ID[(c1, c1)]
        return b, [pid, PILL_ID[(c2, c3)]], 1, OBJ_CLEAR_ALL, 0, 1
    else:
        c0 = 1 + (var % 4)
        if var % 2 == 0:
            b[idx(15, c0)] = single(c3)
            b[idx(14, c0)] = germ(c1)
            b[idx(13, c0)] = single(c1)
            b[idx(12, c0)] = single(c1)
            b[idx(15, c0 + 1)] = single(c1)
            b[idx(14, c0 + 1)] = germ(c2)
            b[idx(13, c0 + 1)] = single(c2)
            b[idx(12, c0 + 1)] = single(c2)
            dc = (c0 + 3) % 8
            b[idx(15, dc)] = single(c1)
            b[idx(14, dc)] = single(c2)
            pid = PILL_ID[(c2, c1)]
        else:
            col = 1 + (var % 6)
            b[idx(15, col)] = germ(c1)
            b[idx(14, col)] = germ(c1)
            b[idx(15, (col + 1) % 8)] = single(c2)
            b[idx(14, (col + 1) % 8)] = single(c2)
            b[idx(15, (col - 1) % 8)] = single(c3)
            pid = PILL_ID[(c1, c1)]
        return b, [pid, PILL_ID[(c2, c3)]], 1, OBJ_CLEAR_ALL, 0, 2

def build_cat1(diff, var):
    b = [0] * 128
    c1 = rot_colors(1, var)
    c2 = rot_colors(2, var)
    c3 = rot_colors(3, var)
    if diff == 0:
        col1 = (var % 4)
        col2 = col1 + (3 if var < 3 else 4)
        b[idx(15, col1)] = germ(c1)
        b[idx(14, col1)] = single(c1)
        b[idx(13, col1)] = single(c1)
        b[idx(15, col2)] = germ(c2)
        b[idx(14, col2)] = single(c2)
        b[idx(13, col2)] = single(c2)
        if var >= 3:
            b[idx(15, (col1 + 2) % 8)] = single(c3)
        q = [PILL_ID[(c1, c3)], PILL_ID[(c2, c3)], PILL_ID[(c1, c2)]]
        return b, q, 2, OBJ_CLEAR_ALL, 0, 0
    elif diff == 1:
        col = 1 + (var % 4)
        b[idx(15, col)] = germ(c1)
        b[idx(14, col)] = single(c1)
        b[idx(15, col + 1)] = germ(c2)
        b[idx(14, col + 1)] = single(c2)
        q = [PILL_ID[(c1, c2)], PILL_ID[(c2, c1)], PILL_ID[(c3, c3)]]
        return b, q, 2, OBJ_COMBO_2L, 2, 1
    else:
        col = 1 + (var % 4)
        b[idx(15, col)] = germ(c1)
        b[idx(14, col)] = germ(c1)
        b[idx(15, col + 1)] = germ(c2)
        b[idx(14, col + 1)] = single(c2)
        b[idx(15, (col + 2) % 8)] = single(c3)
        b[idx(14, (col + 2) % 8)] = single(c3)
        q = [PILL_ID[(c2, c1)], PILL_ID[(c1, c2)], PILL_ID[(c3, c1)]]
        return b, q, 2, OBJ_COMBO_2L, 2, 2

def build_cat2(diff, var):
    b = [0] * 128
    c1 = rot_colors(1, var)
    c2 = rot_colors(2, var)
    c3 = rot_colors(3, var)
    if diff == 0:
        c0 = 1 + (var % 4)
        b[idx(15, c0)] = germ(c2)
        b[idx(14, c0)] = single(c2)
        b[idx(13, c0)] = single(c2)
        b[idx(15, c0 + 1)] = single(c3)
        b[idx(14, c0 + 1)] = single(c3)
        b[idx(13, c0 + 1)] = single(c1)
        b[idx(15, c0 + 2)] = single(c3)
        b[idx(14, c0 + 2)] = single(c2)
        b[idx(13, c0 + 2)] = single(c3)
        b[idx(12, c0)] = single(c1)
        b[idx(12, c0 + 1)] = germ(c1)
        b[idx(12, c0 + 2)] = single(c1)
        b[idx(11, c0)] = single(c2)
        b[idx(15, c0 + 3)] = single(c2)
        b[idx(14, c0 + 3)] = single(c3)
        b[idx(13, c0 + 3)] = single(c2)
        q = [PILL_ID[(c1, c3)], PILL_ID[(c2, c3)]]
        return b, q, 1, OBJ_CHAIN_2X, 2, 0
    elif diff == 1:
        c0 = 1 + (var % 3)
        b[idx(15, c0)] = germ(c1)
        b[idx(14, c0)] = single(c1)
        b[idx(13, c0)] = link_l(c1)
        b[idx(13, c0 + 1)] = link_r(c2)
        b[idx(15, c0 + 2)] = germ(c2)
        b[idx(15, c0 + 3)] = single(c2)
        b[idx(15, c0 + 4)] = single(c2)
        if var >= 3:
            b[idx(15, 0)] = single(c3)
        q = [PILL_ID[(c1, c3)], PILL_ID[(c2, c3)]]
        return b, q, 1, OBJ_CHAIN_2X, 2, 1
    else:
        c0 = 1 + (var % 3)
        b[idx(15, c0)] = germ(c1)
        b[idx(14, c0)] = link_l(c1)
        b[idx(14, c0 + 1)] = link_r(c2)
        b[idx(15, c0 + 2)] = germ(c2)
        b[idx(15, c0 + 3)] = single(c2)
        b[idx(15, c0 + 4)] = single(c2)
        if var >= 3:
            b[idx(15, 0)] = single(c3)
        q = [PILL_ID[(c1, c3)], PILL_ID[(c3, c1)], PILL_ID[(c2, c2)]]
        return b, q, 2, OBJ_CHAIN_2X, 2, 2

def build_cat3(diff, var):
    b = [0] * 128
    c1 = rot_colors(1, var)
    c2 = rot_colors(2, var)
    c3 = rot_colors(3, var)
    if diff == 0:
        side = var % 2
        if side == 0:
            b[idx(15, 0)] = germ(c1)
            b[idx(15, 1)] = single(c1)
            b[idx(15, 2)] = single(c1)
            b[idx(14, 2)] = single(c3)
            b[idx(13, 2)] = link_l(c3)
            b[idx(13, 3)] = link_r(c2)
            pid = PILL_ID[(c1, c2)]
        else:
            b[idx(15, 7)] = germ(c1)
            b[idx(15, 6)] = single(c1)
            b[idx(15, 5)] = single(c1)
            b[idx(14, 5)] = single(c3)
            b[idx(13, 5)] = link_r(c3)
            b[idx(13, 4)] = link_l(c2)
            pid = PILL_ID[(c2, c1)]
        return b, [pid, PILL_ID[(c3, c3)]], 1, OBJ_CLEAR_ALL, 0, 0
    elif diff == 1:
        side = var % 2
        if side == 0:
            b[idx(15, 0)] = germ(c1)
            b[idx(15, 1)] = germ(c1)
            b[idx(15, 2)] = single(c1)
            b[idx(14, 1)] = single(c3)
            b[idx(14, 2)] = link_l(c3)
            b[idx(14, 3)] = link_r(c2)
            pid = PILL_ID[(c1, c3)]
        else:
            b[idx(15, 7)] = germ(c1)
            b[idx(15, 6)] = germ(c1)
            b[idx(15, 5)] = single(c1)
            b[idx(14, 6)] = single(c3)
            b[idx(14, 5)] = link_r(c3)
            b[idx(14, 4)] = link_l(c2)
            pid = PILL_ID[(c3, c1)]
        return b, [pid, PILL_ID[(c2, c2)]], 1, OBJ_CLEAR_ALL, 0, 1
    else:
        side = var % 2
        if side == 0:
            b[idx(15, 0)] = germ(c1)
            b[idx(15, 1)] = single(c1)
            b[idx(15, 2)] = single(c1)
            b[idx(14, 2)] = link_l(c3)
            b[idx(14, 3)] = link_r(c2)
            b[idx(15, 7)] = germ(c2)
            b[idx(14, 7)] = single(c2)
            b[idx(13, 7)] = single(c2)
            q = [PILL_ID[(c1, c3)], PILL_ID[(c2, c3)], PILL_ID[(c1, c2)]]
        else:
            b[idx(15, 7)] = germ(c1)
            b[idx(15, 6)] = single(c1)
            b[idx(15, 5)] = single(c1)
            b[idx(14, 5)] = link_r(c3)
            b[idx(14, 4)] = link_l(c2)
            b[idx(15, 0)] = germ(c2)
            b[idx(14, 0)] = single(c2)
            b[idx(13, 0)] = single(c2)
            q = [PILL_ID[(c3, c1)], PILL_ID[(c2, c3)], PILL_ID[(c1, c2)]]
        return b, q, 2, OBJ_CLEAR_ALL, 0, 2

def build_cat4(diff, var):
    b = [0] * 128
    c1 = rot_colors(1, var)
    c2 = rot_colors(2, var)
    c3 = rot_colors(3, var)
    col = 3 + (var % 2)
    ocol = 7 - col
    if diff == 0:
        for r in range(15, 5, -1):
            b[idx(r, col)] = single(c2 if (r % 2 == 0) else c3)
        b[idx(5, col)] = single(c1)
        b[idx(4, col)] = single(c1)
        b[idx(3, col)] = germ(c1)
        q = [PILL_ID[(c1, c2)], PILL_ID[(c2, c3)]]
        return b, q, 1, OBJ_NECK_CLR, 0, 0
    elif diff == 1:
        for r in range(15, 5, -1):
            b[idx(r, 3)] = single(c2 if (r % 2 == 0) else c3)
            b[idx(r, 4)] = single(c3 if (r % 2 == 0) else c1)
        b[idx(5, 3)] = single(c1)
        b[idx(4, 3)] = single(c1)
        b[idx(3, 3)] = germ(c1)
        b[idx(5, 4)] = single(c2)
        b[idx(4, 4)] = single(c2)
        b[idx(3, 4)] = germ(c2)
        if var >= 3:
            b[idx(15, 0 if var % 2 == 0 else 7)] = single(c3)
        q = [PILL_ID[(c1, c3)], PILL_ID[(c2, c3)], PILL_ID[(c1, c2)]]
        return b, q, 2, OBJ_NECK_CLR, 0, 1
    else:
        for r in range(15, 4, -1):
            b[idx(r, col)] = single(c2 if (r % 2 == 0) else c3)
        b[idx(4, col)] = single(c1)
        b[idx(3, col)] = germ(c1)
        b[idx(2, col)] = single(c1)
        for r in range(15, 5, -1):
            b[idx(r, ocol)] = single(c3 if (r % 2 == 0) else c1)
        b[idx(5, ocol)] = single(c2)
        b[idx(4, ocol)] = single(c2)
        b[idx(3, ocol)] = germ(c2)
        q = [PILL_ID[(c1, c3)], PILL_ID[(c2, c3)], PILL_ID[(c1, c2)]]
        return b, q, 2, OBJ_NECK_CLR, 0, 2


import random

def replay_solution(board, queue, sol, obj_type, obj_param):
    """Replay recorded lock positions. Returns (ok, final_board, waves, lines, cleared_cells)."""
    b = list(board)
    mw = ml = 0
    cleared = set()
    for depth, (x, y, o) in enumerate(sol):
        if (x, y, o) not in reachable_locks(b):
            return False, b, mw, ml, cleared
        pid = queue[depth]
        nb = list(b)
        ca, cb = PILL_A[pid], PILL_B[pid]
        if o == 0:
            nb[idx(y, x)] = link_l(ca); nb[idx(y, x + 1)] = link_r(cb)
        elif o == 2:
            nb[idx(y, x)] = link_l(cb); nb[idx(y, x + 1)] = link_r(ca)
        elif o == 1:
            nb[idx(y, x)] = link_d(ca); nb[idx(y - 1, x)] = link_u(cb)
        else:
            nb[idx(y, x)] = link_d(cb); nb[idx(y - 1, x)] = link_u(ca)
        # settle, tracking cleared cells
        waves = lines_total = 0
        while True:
            mask, lines = find_clears(nb)
            if lines == 0:
                break
            waves += 1
            lines_total += lines
            for i, m in enumerate(mask):
                if m:
                    cleared.add(i)
            nb = apply_clear(nb, mask)
            while True:
                nb, moved = gravity_step(nb)
                if not moved:
                    break
        mw = max(mw, waves)
        ml = max(ml, lines_total)
        b = nb
        if check_objective(b, mw, ml, obj_type, obj_param):
            return True, b, mw, ml, cleared
    return check_objective(b, mw, ml, obj_type, obj_param), b, mw, ml, cleared

def _supported_ok(board):
    return is_board_clean(board)

def add_busy_clutter(board, queue, par, obj_type, obj_param, sol, diff, seed, cat):
    """Add non-interfering clutter for Medium/Hard. Keeps the recorded solution,
    forbids solutions shorter than par, keeps the board settled, and preserves
    the tuck-only requirement of tuck puzzles."""
    rng = random.Random(seed)
    target = 12 if diff == 1 else 30
    if diff == 2 and cat == 4:
        target = 22
    b = list(board)
    added = 0
    attempts = 0
    # First, turn some singles that the solution clears into viruses (extra viruses
    # that the verified line still removes).
    ok, _, _, _, cleared = replay_solution(b, queue, sol, obj_type, obj_param)
    assert ok
    singles = [i for i in cleared if b[i] and not (b[i] & 0x04) and (b[i] >> 4) == 0]
    rng.shuffle(singles)
    want_v = 1 if diff == 1 else 3
    for i in singles[:want_v]:
        nb = list(b)
        nb[i] = (nb[i] & 3) | 0x04
        if not is_board_clean(nb):
            continue
        ok, _, _, _, _ = replay_solution(nb, queue, sol, obj_type, obj_param)
        if not ok:
            continue
        if par >= 2 and solve_puzzle(nb, queue, obj_type, obj_param, par - 1) is not None:
            continue
        b = nb

    while added < target and attempts < 400:
        attempts += 1
        nb = list(b)
        kind = rng.choice(("single", "single", "vpair", "hpair", "virus"))
        c = rng.randrange(8)
        r = rng.randrange(3, 16)
        color = rng.randrange(1, 4)
        cells_added = 0
        if kind == "virus":
            if nb[idx(r, c)] != 0:
                continue
            # virus must rest on something or floor, and not be in the neck top
            if r < 15 and nb[idx(r + 1, c)] == 0:
                continue
            if r <= 3 and c in (3, 4):
                continue
            nb[idx(r, c)] = germ(color)
            cells_added = 1
        elif kind == "single":
            if nb[idx(r, c)] != 0:
                continue
            if r < 15 and nb[idx(r + 1, c)] == 0:
                continue
            nb[idx(r, c)] = single(color)
            cells_added = 1
        elif kind == "vpair":
            if r < 4 or nb[idx(r, c)] != 0 or nb[idx(r - 1, c)] != 0:
                continue
            if r < 15 and nb[idx(r + 1, c)] == 0:
                continue
            c2 = rng.randrange(1, 4)
            nb[idx(r, c)] = link_d(color)
            nb[idx(r - 1, c)] = link_u(c2)
            cells_added = 2
        else:
            if c >= 7 or nb[idx(r, c)] != 0 or nb[idx(r, c + 1)] != 0:
                continue
            # horizontal pair needs support under at least one half
            sup_l = r == 15 or nb[idx(r + 1, c)] != 0
            sup_r = r == 15 or nb[idx(r + 1, c + 1)] != 0
            if not (sup_l or sup_r):
                continue
            c2 = rng.randrange(1, 4)
            nb[idx(r, c)] = link_l(color)
            nb[idx(r, c + 1)] = link_r(c2)
            cells_added = 2
        if not is_board_clean(nb):
            continue
        ok, _, _, _, _ = replay_solution(nb, queue, sol, obj_type, obj_param)
        if not ok:
            continue
        if par >= 2 and solve_puzzle(nb, queue, obj_type, obj_param, par - 1) is not None:
            continue
        if par == 1 and solve_puzzle(nb, queue, obj_type, obj_param, 1) is None:
            continue
        b = nb
        added += cells_added
    return b, added

BUILDERS = [build_cat0, build_cat1, build_cat2, build_cat3, build_cat4]

def main():
    puzzles = []
    solutions = []
    seen_boards = set()
    for cat in range(5):
        for diff in range(3):
            for var in range(6):
                board, queue, par, obj_type, obj_param, speed = BUILDERS[cat](diff, var)
                assert is_board_clean(board), f"Dirty initial board cat={cat} diff={diff} var={var}"
                assert count_viruses(board) >= 1, f"No viruses cat={cat} diff={diff} var={var}"
                if par >= 2:
                    s1 = solve_puzzle(board, queue, obj_type, obj_param, 1)
                    assert s1 is None, f"Par-{par} puzzle solvable in 1 move: cat={cat} diff={diff} var={var} -> {s1}"
                sol = solve_puzzle(board, queue, obj_type, obj_param, par)
                assert sol is not None, f"Unsolvable puzzle! cat={cat} diff={diff} var={var}"
                if diff >= 1:
                    board, n_added = add_busy_clutter(board, queue, par, obj_type, obj_param, sol, diff, 1000 * cat + 100 * diff + var, cat)
                    assert is_board_clean(board), f"Clutter unsettled cat={cat} diff={diff} var={var}"
                    ok, _, _, _, _ = replay_solution(board, queue, sol, obj_type, obj_param)
                    assert ok, f"Recorded solution broken by clutter cat={cat} diff={diff} var={var}"
                    if par >= 2:
                        s1 = solve_puzzle(board, queue, obj_type, obj_param, par - 1)
                        assert s1 is None, f"Clutter created a shortcut cat={cat} diff={diff} var={var} -> {s1}"
                    sol2 = solve_puzzle(board, queue, obj_type, obj_param, par)
                    assert sol2 is not None, f"Clutter made puzzle unsolvable cat={cat} diff={diff} var={var}"
                if cat == 3 and par == 1:
                    tuck_sol = None
                    for (x, y, o) in reachable_locks(board):
                        nb, w, l = lock_capsule(board, queue[0], x, y, o)
                        if check_objective(nb, w, l, obj_type, obj_param):
                            assert not is_straight_drop_reachable(board, x, y, o), f"Tuck solvable by straight drop! diff={diff} var={var}"
                            tuck_sol = [(x, y, o)]
                            break
                    assert tuck_sol is not None
                    sol = tuck_sol
                sig = (tuple(board), tuple(queue[:par]), obj_type)
                assert sig not in seen_boards, f"Duplicate puzzle sig cat={cat} diff={diff} var={var}"
                seen_boards.add(sig)
                cells = [(i, v) for i, v in enumerate(board) if v != 0]
                pid_idx = len(puzzles)
                puzzles.append({"id": pid_idx, "cat": cat, "diff": diff, "var": var, "par": par, "obj_type": obj_type, "obj_param": obj_param, "speed": speed, "queue": queue, "cells": cells})
                solutions.append({"id": pid_idx, "cat": cat, "diff": diff, "par": par, "obj_type": obj_type, "queue": queue, "solution": sol})
    os.makedirs("src", exist_ok=True)
    os.makedirs("test", exist_ok=True)
    total_bytes = 0
    out = [
        "; Auto-generated by tools/gen_puzzles.py — DO NOT EDIT BY HAND",
        f"; {len(puzzles)} verified puzzles (5 categories x 3 difficulties x 6 each)",
        "",
        f"PUZ_COUNT = {len(puzzles)}",
        "PUZ_PER_BUCKET = 6",
        "",
        '.segment "BANK2_RO"',
        "",
        "puz_ptr_lo:",
    ]
    for p in puzzles:
        out.append(f"  .byte <puz_rec_{p['id']}")
    out.append("puz_ptr_hi:")
    for p in puzzles:
        out.append(f"  .byte >puz_rec_{p['id']}")
    total_bytes += len(puzzles) * 2
    out.append("")
    for p in puzzles:
        cat_diff = (p["cat"] << 2) | p["diff"]
        q_bytes = p["queue"][:p["par"] + 1]
        while len(q_bytes) < p["par"] + 1:
            q_bytes.append(0)
        hdr = [cat_diff, p["par"], p["obj_type"], p["obj_param"], p["speed"], len(p["cells"])]
        rec_size = len(hdr) + len(q_bytes) + len(p["cells"]) * 2
        total_bytes += rec_size
        out.append(f"puz_rec_{p['id']}: ; cat={p['cat']} diff={p['diff']} par={p['par']} cells={len(p['cells'])} ({rec_size}B)")
        out.append("  .byte " + ", ".join(f"${b:02X}" for b in hdr))
        out.append("  .byte " + ", ".join(f"${b:02X}" for b in q_bytes))
        if p["cells"]:
            flat = []
            for ci, cv in p["cells"]:
                flat.append(f"${ci:02X}")
                flat.append(f"${cv:02X}")
            for k in range(0, len(flat), 16):
                out.append("  .byte " + ", ".join(flat[k:k+16]))
    with open("src/puzzle_data.inc", "w") as f:
        f.write("\n".join(out) + "\n")
    with open("test/puzzle_solutions.json", "w") as f:
        json.dump(solutions, f, indent=2)
    print(f"OK generated {len(puzzles)} verified puzzles -> src/puzzle_data.inc ({total_bytes} bytes in BANK2_RO)")
    print(f"OK wrote test/puzzle_solutions.json ({len(solutions)} solutions)")

if __name__ == "__main__":
    main()
