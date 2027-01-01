#!/usr/bin/env python3
"""Offline physics-verified puzzle generator for Med School Case Files (Bank 2).

Generates 252 verified puzzles: 14 categories x 3 difficulties x 6 puzzles each:
  Cat 0: 1-MOVE CLEAR  (6 Easy, 6 Med, 6 Hard)
  Cat 1: 2-MOVE COMBO  (6 Easy, 6 Med, 6 Hard)
  Cat 2: CHAIN SETUP   (6 Easy, 6 Med, 6 Hard)
  Cat 3: TUCK & SLIDE  (6 Easy, 6 Med, 6 Hard)
  Cat 4: NECK ESCAPE   (6 Easy, 6 Med, 6 Hard)
  Cat 5: DEEP DIG      (2, 3 and 4 moves)
  Cat 6: CASCADE LAB   (3, 4 and 5 waves)
  Cat 7: CROSS FIRE    (2, 3 and 4 attacks)

  Cat 8: LINK BREAK    (release a linked pair)

  Cat 9: CHAIN RELAY   (2, 3 or 5 cascades)
  Cat 10: PULSE CHECK (minimum total lines)
  Cat 11: CLEAN SWEEP (no debris)
  Cat 12: TRIPLE PLAY (three lines in one lock)
  Cat 13: HOLD FIRE (clear only on the last drop)

Outputs:
  src/puzzle_data.inc         (ca65 BANK2_RO tables)
  test/puzzle_solutions.json  (verified solution placements for emulator tests)
"""
import random
import json
import os
from collections import deque
from functools import lru_cache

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
OBJ_HOLD      = 10
OBJ_EMPTY     = 4
OBJ_SEND      = 5
OBJ_RELAY     = 7
OBJ_RUN       = 8
OBJ_PULSE     = 9

def idx(r, c): return r * 8 + c

# Each cell occupies one byte. A bit in its low position represents
# membership in a color, preserving the board's original indexing.
_CELLS = int.from_bytes(b"\x01" * 128, "little")
_GERMS = _CELLS << 2
# A four-cell horizontal window may only start in columns 0..4.
_ROW_STARTS = int.from_bytes((b"\x01"*5 + b"\0"*3)*16, "little")


def count_viruses(board):
    return (int.from_bytes(bytes(board), "little") & _GERMS).bit_count()


def find_clears(board):
    """Return simultaneous clear mask and maximal line count, including crosses."""
    cells = int.from_bytes(bytes(board), "little")
    low = cells & _CELLS
    high = (cells >> 1) & _CELLS
    both = low & high
    marked = lines = 0
    for color in (low ^ both, high ^ both, both):
        pairs = color & (color >> 8)
        across = pairs & (pairs >> 16) & _ROW_STARTS
        pairs = color & (color >> 64)
        down = pairs & (pairs >> 128)
        # Overlapping windows in the same direction and color count once.
        if across:
            lines += (across & ~(across << 8)).bit_count()
            pairs = across | (across << 8)
            marked |= pairs | (pairs << 16)
        if down:
            lines += (down & ~(down << 64)).bit_count()
            pairs = down | (down << 64)
            marked |= pairs | (pairs << 128)
    return list(marked.to_bytes(128, "little")), lines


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

def settle_board(board, cleared=None):
    b = list(board)
    waves = 0
    total_lines = 0
    while True:
        mask, lines = find_clears(b)
        if lines == 0:
            break
        waves += 1
        total_lines += lines
        if cleared is not None:
            cleared.update(i for i, marked in enumerate(mask) if marked)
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
        if cy == -1 and y == 0 and o & 1:
            continue  # upper half clipped at the neck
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

# Different rotations and color choices frequently leave identical geometry.
# Only reuse collision searches. Colors and links still matter for resolution.
_OCCUPIED = bytes([0]) + bytes([1])*255


def reachable_locks(board):
    return _geometry_locks(bytes(board).translate(_OCCUPIED))


@lru_cache(maxsize=1024)
def _geometry_locks(board):
    if not can_place(board, 3, 0, 0):
        return ()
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
    return tuple(locks)

def place_capsule(board, pid, x, y, o):
    b = list(board)
    ca, cb = PILL_A[pid], PILL_B[pid]
    if y == 0 and o & 1:
        b[x] = ca if o == 1 else cb
    elif o == 0:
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
    return b

def lock_capsule(board, pid, x, y, o):
    return settle_board(place_capsule(board, pid, x, y, o))

def drop_credit(obj, waves, lines):
    """Credit a settled drop, independent of the hint or placement order."""
    if obj == OBJ_PULSE:
        return lines
    if obj in (OBJ_HOLD, OBJ_RUN):
        return int(lines > 0)
    return int((waves if obj == OBJ_RELAY else lines) >= 2)


def check_objective(board_after, waves, lines, obj_type, obj_param, sends=0):
    if obj_type == OBJ_EMPTY:
        return not any(board_after)
    if count_viruses(board_after) > 0:
        return False
    if obj_type == OBJ_HOLD:
        return sends == 1
    if obj_type == OBJ_PULSE:
        return sends >= obj_param + obj_param//2
    if obj_type in (OBJ_SEND, OBJ_RELAY, OBJ_RUN):
        return sends >= obj_param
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

def solve_puzzle(board, queue, obj_type, obj_param, max_caps, straight=False, *, max_tucks=None):
    """Return the first winning sequence, or None if the budget is too small."""
    return next(winning_routes(board, queue, obj_type, obj_param, max_caps,
                               straight, max_tucks=max_tucks), None)


@lru_cache(None)
def route_binary():
    import subprocess
    import tempfile
    from pathlib import Path
    tmp = tempfile.TemporaryDirectory()
    binary = Path(tmp.name) / "route_search"
    subprocess.run(["g++", "-std=c++17", "-O3", Path(__file__).with_name("route_search.cpp"),
                    "-o", binary], check=True)
    return tmp, binary


def pulse_routes(board, queue, target, budget, max_tucks):
    """Include setup drops. Recheck every candidate using the Python physics."""
    import subprocess
    _, binary = route_binary()
    request = [1, OBJ_PULSE, target, budget, *board]
    for pill in queue[:budget]:
        request.extend((pill, 0))
    result = subprocess.run([binary], text=True, capture_output=True, check=True,
                            input=" ".join(map(str, request)))
    for line in result.stdout.splitlines():
        _, *codes = map(int, line.split())
        if codes == [-1]:
            return
        b, total, tucks, path = board, 0, 0, []
        for pill, c in zip(queue, codes):
            pose = c//4 % 8, c//32, c % 4
            if pose[2] >= 2 and PILL_A[pill] == PILL_B[pill]:
                break
            assert pose in reachable_locks(b)
            tucks += not is_straight_drop_reachable(b, *pose)
            b, _, lines = lock_capsule(b, pill, *pose)
            total += lines
            path.append(pose)
        else:
            assert not count_viruses(b)
            if total >= target*3//2 and (max_tucks is None or tucks <= max_tucks):
                yield path
    raise ValueError("incomplete Pulse search")


def winning_routes(board, queue, obj_type, obj_param, max_caps, straight=False, *, max_tucks=None):
    """Search all winning routes within the capsule and optional tuck budgets."""
    if straight:
        max_tucks = 0

    if obj_type == OBJ_PULSE and 4 <= max_caps <= 7:
        return pulse_routes(board, queue, obj_param, max_caps, max_tucks)

    def dfs(b, depth, max_waves, max_lines, sends, path, remaining):
        if depth == max_caps or (obj_type in (OBJ_SEND, OBJ_RELAY, OBJ_RUN) and sends + max_caps - depth < obj_param):
            return None
        pid = queue[depth]
        for (x, y, o) in reachable_locks(b):
            if o >= 2 and PILL_A[pid] == PILL_B[pid]:
                continue  # both orientations leave exactly the same cells
            budget = remaining
            if budget is not None and not is_straight_drop_reachable(b, x, y, o):
                if not budget:
                    continue
                budget -= 1
            nb, w, l = lock_capsule(b, pid, x, y, o)
            if obj_type == OBJ_HOLD and w and count_viruses(nb):
                continue
            attacks = sends + drop_credit(obj_type, w, l)
            nw = max(max_waves, w)
            nl = max(max_lines, l)
            npath = path + [(x, y, o)]
            if check_objective(nb, nw, nl, obj_type, obj_param, attacks):
                yield npath
                continue
            if depth + 1 < max_caps and count_viruses(nb):
                if nb[idx(0, 3)] == 0 and nb[idx(0, 4)] == 0:
                    yield from dfs(nb, depth + 1, nw, nl, attacks, npath, budget)
    return dfs(board, 0, 0, 0, 0, [], max_tucks)

def is_straight_drop_reachable(board, x, y, o):
    (x1, y1), (x2, y2) = capsule_cells(x, y, o)
    for cx, cy in ((x1, y1), (x2, y2)):
        for ry in range(0, cy):
            if board[idx(ry, cx)] != 0:
                return False
    return True

def rot_colors(c, shift):
    return ((c - 1 + shift) % 3) + 1

def easy_columns(var, cols, pills, goal, roof=None):
    board, colors = paint_columns(cols, roof, var)
    queue = [PILL_ID[colors[a], colors[b]] for a,b in pills]
    return board, queue, len(queue)-1, goal, 2 if goal == OBJ_CHAIN_2X else 0, 0


def build_cat0(diff, var):
    if diff == 0:
        if var == 5:
            # Cap two short rows with the same upright pair.
            return easy_columns(var, ['RY','ry','ry','','','b','b','rrryyy'], ['yr','bb'], OBJ_CLEAR_ALL)
        if var == 2:
            # Two equal rows, one germ. A flat drop also chains,
            # but its loose half falls into the wrong row.
            return easy_columns(var, ['.Y','by','by','bRrr','r','by','by','ry'],
                                ['ry','yb'], OBJ_CLEAR_ALL)
        if var == 3:
            # Reverse across the two marked stacks. The third is a decoy.
            return easy_columns(var, ['b','Rrr','Yyy','b','','rrr','yy','b'], ['yr','bb'], OBJ_CLEAR_ALL)
        if var == 4:
            # Clear the right tower and let its partner fall into the gap.
            return easy_columns(var, ['rrr','by','y','Y','y','','Rrr','b'], ['yr','bb'], OBJ_CLEAR_ALL)
        if var == 0:
            # The first case accepts several angles at the marked
            # tower. The two-line clear at the wall is all loose junk.
            return easy_columns(var, ['','Rrr','','','b','','rrr','yyy'], ['ry','yb'], OBJ_CLEAR_ALL)
        # Bridge the raised stripe to the tower. The upright
        # cascade on the left still misses the germ on the right.
        return easy_columns(var, ['rrr','bbb','...R','','yby','','Bbb','y'],
                            ['rb','yb'], OBJ_CLEAR_ALL, (12,3,'rr'))


def build_cat1(diff, var):
    if diff == 0:
        # A flat red clear releases blue into the row covering yellow.
        # Standing red up clears the same germ but strands the second.
        if var == 0:
            return easy_columns(var, ['Rrr','yr','byb','Yyb','brb','','bb',''],
                                ['rb','yy','ry'], OBJ_CLEAR_ALL, (13,2,'bb'))
        # Columns run upward from the floor.
        cols, pills = [
            # Split the pair so the loose half primes a double finish.
            (['y','Rrr','Bb','Yyy','','r','bb',''], ['rb','by','yb']),
            # One upright pair drills through both layers of the shaft.
            (['y','bb','Bbbrrr','','Yyy','','rrr','b'], ['rb','yy','yb']),
            # A flat support lifts the second pair into both rows.
            (['bY','ry','ry','','','bR','yr','brbbb'], ['bb','ry','yy']),
            # Save the tempting yellow row until the red stack releases it.
            (['b','bRr','r','bY','ry','by','r','byy'], ['ry','rb','bb']),
            # Suspend yellow until red releases it and blue follows.
            (['Rr','','Y','y','yb','B','b','brrr'], ['ry','rb','yb']),
        ][var-1]
        return easy_columns(var, cols, pills, OBJ_CLEAR_ALL)


def build_cat2(diff, var):
    # Columns run from the floor up. Keep the original row trigger
    # first, then teach different ways to release the second color.
    if var == 0:
        return easy_columns(var, ['Y','Ry','ry','ry','','by','rrr','bbb'], ['rb','yb'], OBJ_CHAIN_2X, (14,1,'yy'))
    if var == 1:
        # Drill through the upper half of the tower into the lower one.
        return easy_columns(var, ['rrr','b','YyyRrr','b','y','yy','b',''], ['ry','bb'], OBJ_CHAIN_2X)
    if var == 2:
        # Drop an intact bridge to finish both halves of the floor.
        return easy_columns(var, ['Yrrr','y','yR','.R','.R','bb','B','b'], ['ry','bb'], OBJ_CHAIN_2X,
                            (13,3,'yb'))
    if var == 3:
        # Going straight into the gap gets two waves but leaves red.
        return easy_columns(var, ['b','B','yb','yb','Y','','Rrr','byb'], ['yr','bb'], OBJ_CHAIN_2X)
    if var == 4:
        # Cut the red end to drop the linked yellow into the floor row.
        return easy_columns(var, ['','Rr','','Y','y','y','','bb'], ['br','yr'], OBJ_CHAIN_2X,
                            (13,1,'ry'))
    # A suspended row holds the last yellow above its own column.
    return easy_columns(var, ['byb','YyyRy','...R','...R','byb','','',''], ['rb','yy'], OBJ_CHAIN_2X)


def build_cat3(diff, var):
    # Columns read upward. Each linked roof blocks the winning drop.
    # Introduce a floor slide, two-cell finish, raised support, upright
    # double, capped column, then a release into the column below.
    cases = [
        (['R','r','rb','','','','',''], (13,2,'by'), 'ry'),
        (['brr','yrr','by','','','','R','r'], (14,5,'yb'), 'rr'),
        (['byb','yR','br','yr','','b','',''], (13,3,'by'), 'rb'),
        (['RYyy','ry','ry','','','y','br','rr'], (13,2,'br'), 'ry'),
        (['','','b','','','Rrr','bryb',''], (11,5,'by'), 'yr'),
        (['...Rrr','...R','...Rb','Yyy','','','ybr','rr'], (10,2,'by'), 'ry'),
    ]
    cols, pair, pill = cases[var]
    return easy_columns(var, cols, [pill, 'bb'], OBJ_CLEAR_ALL, pair)


def build_cat4(diff, var):
    if diff == 0:
        if var == 3:
            # Drop a hanging half onto a raised shelf.
            return easy_columns(var, ['','','','b','by........Rrr','b','rY','by'], ['yr','by'], OBJ_NECK_CLR)
        if var == 5:
            # Clear both the stack and the high row with an upright pair.
            return easy_columns(var, ['r','by','','','..........Rrr','..............Y',
                                      '..............Y','..............Y'], ['ry','by'], OBJ_NECK_CLR)
        if var == 2:
            # The obvious double hits a junk tower. Stand upright so
            # the top color drops through the vacated stack instead.
            return easy_columns(var, ['b','by','...........yy','.......Yyy.Rr','rb','b','',''],
                                ['yr','yb'], OBJ_NECK_CLR, (5,2,'yr'))
        if var == 4:
            # Stack the spare on a hanging half. Both fall to the pair
            # below when the neighboring tower breaks.
            return easy_columns(var, ['yr','b','Yy','..........R.r','rb','by','','rb'],
                                ['ry','yb'], OBJ_NECK_CLR, (4,2,'yr'))
        if var == 0:
            return easy_columns(var, ['','','..........Yyy','b.........Rrr','','','',''],
                                ['yr','yb'], OBJ_NECK_CLR)
        # The loose half left of the germ stack would land on the
        # junk column at row 3, still inside the neck.
        assert var == 1
        return easy_columns(var, ['','','b','bybrybyrbbyr','..........Rrr','','',''],
                            ['ry','yb'], OBJ_NECK_CLR)


def replay_solution(board, queue, sol, obj_type, obj_param):
    """Replay recorded lock positions. Returns (ok, final_board, waves, lines, cleared_cells)."""
    b = list(board)
    mw = ml = sends = 0
    cleared = set()
    for depth, (x, y, o) in enumerate(sol):
        if (x, y, o) not in reachable_locks(b):
            return False, b, mw, ml, cleared
        pid = queue[depth]
        nb = place_capsule(b, pid, x, y, o)
        nb, waves, lines_total = settle_board(nb, cleared)
        if obj_type == OBJ_HOLD and waves and count_viruses(nb):
            return False, nb, mw, ml, cleared
        sends += drop_credit(obj_type, waves, lines_total)
        mw = max(mw, waves)
        ml = max(ml, lines_total)
        b = nb
        if not count_viruses(b):  # ST_WIN ends play even on a missed objective
            break
    return check_objective(b, mw, ml, obj_type, obj_param, sends), b, mw, ml, cleared

def add_busy_clutter(board, queue, par, obj_type, obj_param, sol, diff, seed, minimum=0):
    """Add non-interfering clutter for Medium/Hard. Keeps the recorded solution,
    and keeps the board settled. Check shortcuts and tucks on the final board."""
    rng = random.Random(seed)
    target = max(12, minimum-sum(map(bool,board))) if diff == 1 else 52 - sum(bool(v) for v in board)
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
        if par == 2 and solve_puzzle(nb, queue, obj_type, obj_param, par - 1) is not None:
            continue
        b = nb

    while added < target and attempts < (1800 if diff == 2 else 400):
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
        if par == 2 and solve_puzzle(nb, queue, obj_type, obj_param, par - 1) is not None:
            continue
        b = nb
        added += cells_added
    return b, added

BUILDERS = [build_cat0, build_cat1, build_cat2, build_cat3, build_cat4]

def controller_route(board, target):
    """Return (row, button) taps for a real gravity window.

    Use single-frame edges separated by a neutral frame. Even HI starts
    at gravity 12 (13 frames/row, ref/medsim.py), with no speedup in
    these queues. Reserve two frames for release/drop. A descent always
    enters a new row with a reset counter. Free lateral/rotation BFS is
    an overestimate for excluding shortcuts, never a timing certificate.
    """
    start = (3, 0, 0)
    assert can_place(board, *start) and is_grounded(board, *target)
    todo = deque([(start, (), 0)])
    best = {}
    while todo:
        state, route, taps = todo.popleft()
        x, y, o = state
        if state == target:
            return route
        if best.get(state, 6) <= taps:
            continue
        best[state] = taps
        if can_place(board, x, y+1, o):
            todo.append(((x, y+1, o), route, 0))
        if taps == 5:
            continue
        for key, dx, turn in (('L',-1,0), ('R',1,0), ('A',0,-1), ('B',0,1)):
            nx, no = x+dx, (o+turn) & 3
            if not can_place(board, nx, y, no):
                if not turn or no & 1 or not can_place(board, x-1, y, no):
                    continue
                nx = x-1
            todo.append(((nx,y,no), route + ((y,key),), taps+1))
    raise ValueError(f"No timed path to {target}")


def has_losing_clear(board, queue):
    """A reachable scoring move that strands a germ even with optimal follow-up."""
    for move in sorted(reachable_locks(board)):
        post, waves, _ = lock_capsule(board, queue[0], *move)
        if waves and count_viruses(post) and not solve_puzzle(post, queue[1:], OBJ_CLEAR_ALL, 0, 1):
            controller_route(board, move)
            return True
    return False


def medium_edges(cat, var):
    shape = var // 2
    cols = ['']*8
    pair = None
    if cat == 0:
        if shape == 0:
            cols[1:5] = ['Rrr','Y','y','y']
            queue, moves = ['yr'], [(1,3)]
        elif var == 2:
            # Keep red above the yellow cap. A flat cut loses the
            # upper half beside the buried triple.
            cols[:4] = ['RrrYyy','bbry','yrr','bbb']
            queue, moves = ['ry'], [(0,3)]
        elif var == 3:
            # The upper half falls into a row after the column clears.
            cols[:6] = ['bbb','Rrr','Y','y','y','brr']
            queue, moves = ['ry'], [(1,1)]
        elif var == 4:
            cols[:3] = ['RY','ry','ry']
            pair = (13,2,'br')
            queue, moves = ['yr'], [(3,3)]
        else:
            # Enter from the wall under the link. The opposite end
            # can complete the upper row alone.
            cols[2:7] = ['RY','ry','ry','b','by']
            pair = (13,1,'rb')
            queue, moves = ['yr'], [(1,3)]
        cols[7] = 'yyy'
        obj = OBJ_CLEAR_ALL
    else:
        # The two high stacks hide the real target. Take both caps off
        # with one lock and save the other capsule for the lower layer.
        cols[3:5] = ['byrbyry'+'Bbb'+'Rrr','rbyrbyr'+'Bbb'+'Yyy']
        queue, moves = ['yr','bb'], [(3,2),(3,0)]
        if var == 0:
            # Turn over the blue shaft. Its partner must drop through
            # the disappearing stack into the three-wide side row.
            cols[:5] = ['byrbyrbY','rybryrby','ybrybyry',
                        'byrbyrrBbbRrr','rbyrbyrbybYyy']
            queue[1], moves[1] = 'yb', (3,3)
        if var == 1:
            # Open the neck to reach a three-wide landing. The
            # exposed two stacks score, but only a slide cuts both germs.
            cols[3:] = ['byrbyryrrrYyy','rbyrbyrbbbRrr','byryryrBbb',
                        'rybryryBbb','rybryryryry']
            pair = (4,6,'ry')
            queue, moves = ['yr','bb'], [(3,0),(5,2)]
        if shape == 1:
            cols[4]='rbyrbybyyb'+'Yyy'
            cols[2]='rybryrb'+'Rrr'
            queue[1]='br'
            moves[1]=(2,2)
        elif shape == 2:
            cols[4]='rbyrbyby'+'Bb'+'Yyy'
            cols[3]='byrbyry'+'bbb'+'Rrr'
            queue[1]='bb'
            moves[1]=(4,1)
        if var in (3,5):
            # The reflected neck must also require turning the first pair.
            queue[0], moves[0] = 'ry', (3,0)
        if var == 3:
            # Two matching side towers, only one beside buried yellow.
            cols[2] = 'rybryryBbb'
            cols[3] = 'byrbyrbYyyRrr'
            cols[5] = 'rbybyrybbb'
            queue[1] = 'yb'
        if var == 5:
            # Drop red through the short blue stack into the side row.
            cols[4:] = ['rbyrbyrBbbYyy','byryrybR','brybybyr','ryrbyryr']
            queue[1] = 'br'
        obj = OBJ_NECK_CLR
    return compose_case(cols,pair,queue,moves,obj,0,var,1)


def edge_trap(board, queue, goal, var, hard):
    """Demand a partial germ clear and only one winning opening cell."""
    bait = False
    winning = set()
    for move in sorted(reachable_locks(board)):
        post, waves, lines = lock_capsule(board, queue[0], *move)
        if goal == OBJ_NECK_CLR:
            if not count_viruses(post):
                return False
            wins = solve_puzzle(post, queue[1:], goal, 0, 2 if hard else 1)
        else:
            wins = not count_viruses(post)
        if wins:
            if lines < 2:
                return False
            if goal == OBJ_CLEAR_ALL:
                if hard and waves < 3:
                    return False
                if var < 4 and waves < 2:
                    return False
                if var >= 4 and is_straight_drop_reachable(board, *move):
                    return False
            winning.add(move[:2])
        elif not bait and 0 < count_viruses(post) < count_viruses(board):
            controller_route(board, move)
            bait = True
    return bait and len(winning) == 1


def medium_setup(cat, var):
    """Two-drop studies between the exposed Easy triggers and Hard excavations."""
    k = var // 2
    cols = [''] * 8
    pair = None
    if cat == 1:
        # Form two parallel rows on end, or split one component off
        # a column to reach the germ on the floor.
        # Bridge the gap at the wall. Both freed ends must fall into the low row.
        if var == 0:
            cols[:4] = ["Rr", "", "Y", "y"]
            queue, moves = ["yr","ry"], [(0,2),(0,1)]
        elif k == 0:
            cols[:2] = ['RY','ry']
            queue, moves = ['yr','ry'], [(2,3),(3,1)]
        elif var == 5:
            # Span the low shelf. Clearing the vertical blue stack
            # detaches the red end one row above its target.
            cols[2:7] = ['Bb','y','bR','yr','br']
            queue, moves = ['br','yb'], [(2,0),(2,3)]
        elif var == 2:
            # Release both spare halves. One falls to the floor and
            # the other stops on the shelf, completing two rows at once.
            cols[:6] = ['B','Rr','b','bY','ry','by']
            queue, moves = ['yr','br'], [(1,2),(1,3)]
        elif k == 1:
            cols[1:5] = ['Rr','','Y','y']
            cols[5] = 'y'
            queue, moves = ['yr','br'], [(1,2),(1,3)]
        else:
            cols[2:6] = ['Ry','','','rY']
            queue, moves = ['ry','yr'], [(3,1),(4,3)]
        obj, param = OBJ_COMBO_2L, 2
        cols[7] = 'yyy'
    elif cat == 2:
        # The first capsule must survive intact until red clears. Its
        # loose yellow end then falls into the gap ahead of the row.
        x = 2 if var == 5 else 1 + k
        cols[x:x+5] = ['Rr' if k != 1 else 'R', '', 'Y', 'y', 'y']
        queue = ['ry' if k == 0 else 'yr', ('rb','rr','br')[k]]
        moves = [(x,0 if k == 0 else 2),(x,1 if k != 2 else 3)]
        cols[0] = 'yyy'
        if var == 5:
            # The neighboring short stack invites an immediate clear.
            # Turn the bridge around and save both ends for the chain.
            cols[1] = 'rr'
            queue[0], moves[0] = 'ry', (2,0)
        obj, param = OBJ_CHAIN_2X, 2
    else:
        # A germ occupies the approach. Excavate a one- or two-cell
        # landing before entering under a horizontal pair.
        span = 3 if k == 0 else 2
        cols[:span] = ['R'] + ['r']*(span-1)
        pair = (14,span-1,'by')
        cols[span+1] = 'Bb' if k != 2 else 'Bbb'
        queue = ['bb' if k != 2 else 'by','rb' if k == 0 else 'rr']
        if k == 2:
            cols[span+2] = 'Yyy'
        moves = [(span+1,0 if k == 2 else 1),(span,0)]
        if var == 4:
            # The upper half must fall through blue into the side row
            # before there is floor space beside the overhang.
            cols[4:] = ['Y','y','y','']
            queue[0], moves[0] = 'by', (3,1)
        obj, param = OBJ_CLEAR_ALL, 0
    return compose_case(cols, pair, queue, moves, obj, param, var, 1)


def triple_wave(var):
    # Red releases yellow, which drops the blue keystone. The final
    # pair of boards requires an upright slide under a linked roof.
    shape = var // 2
    pair = None
    if shape == 0:
        cols = ['Rrr', 'Y', 'y', 'yb', 'B', 'b', 'b', 'yyy']
        queue, moves = ['yr'], [(0, 3)]
    elif shape == 1:
        cols = ['B', 'b', 'b', 'yb', 'Y', 'y', '', 'Rrr']
        queue, moves = ['yr'], [(6, 0)]
    else:
        cols = ['byrby', 'Rrr', 'Y', 'y', 'yb', 'B', 'b', 'b']
        pair = (10, 0, 'by')
        queue, moves = ['ry'], [(1, 1)]
    return compose_case(cols, pair, queue, moves, OBJ_CLEAR_ALL, 0, var, 2)


def pressure_neck(var):
    # Open both columns on row two. Then use the exposed blue stacks
    # to set up a side double, a buried red or a slide under the roof.
    cols = [''] * 8
    pair = None
    if var == 1:
        # Open the shifted double, then cut through the cap at the wall.
        cols[:5] = ["byrYyyBbb","rybryryryr","bryrbyrBbb","byrbyryBbbYyy","rbyrbyryybRrr"]
        cols[5:] = ["brr","rrb","by"]
        pair = (12,5,"yb")
        queue, moves = ["yr","bb","yb"], [(3,0),(2,2),(0,3)]
    elif var == 0:
        # Cut the short stack upright or leave a bridge for the final turn.
        cols[2:6] = ["bryrybb","rbyrbyrbbbRrr","byrbrYyyBbYyy","rybyrBbb"]
        queue, moves = ['yr', 'bb', 'yb'], [(3, 2), (4, 1), (4, 0)]
    elif var == 3:
        # The second double exposes the buried red on the outside.
        cols[2:5] = ['byryRrrBbb', 'rybryryBbbRrr', 'rbyrbyryybYyy']
        queue, moves = ['ry', 'bb', 'ry'], [(3, 0), (2, 2), (2, 1)]
    elif var == 2:
        # Three blue caps compete for two halves. Take the outside
        # pair so the final upright can cut through both buried colors.
        cols[3:5] = ['byryrbybybRrr', 'rbyrbyryybYyy']
        cols[5:] = ['rybyrybbb', 'ybryryBbb', 'YyyRrrBbb']
        queue, moves = ['yr', 'bb', 'ry'], [(3, 2), (6, 0), (7, 1)]
    else:
        cols[:5] = ['byrby', 'Rrr', 'yryBbb', 'byrbyrybrbRrr', 'rbyrbyrbybYyy']
        pair = (10, 0, 'by')
        queue, moves = ['yr', 'bb', 'ry'], [(3, 2), (2, 1), (1, 1)]
    return compose_case(cols, pair, queue, moves, OBJ_NECK_CLR, 0, var, 2)


def layered_slide(var):
    # A germ on each upper row holds the shelf up when its support
    # vanishes. Leave a half beside the gap to support the next entry.
    if var == 0:
        cols = ['RY', 'rY', 'rY', '', '', 'Bb', '', '']
        pair = (13, 2, 'br')
        queue, moves = ['bb', 'rb', 'yb'], [(5,1), (3,0), (3,0)]
    elif var == 1:
        cols = ['', 'RY', 'rY', 'rY', '', '', 'Rr', '']
        pair = (13, 3, 'yr')
        queue, moves = ['rr', 'br', 'by'], [(6,1), (4,2), (4,2)]
    elif var == 2:
        cols = ['RY', 'rY', 'rY', '', 'Bbb', 'Rrr', '', '']
        pair = (13, 2, 'by')
        queue, moves = ['rb', 'br', 'yb'], [(4,2), (3,2), (3,0)]
    elif var == 3:
        cols = ['bRY', 'yrY', 'brY', 'y', 'b', 'yBbb', 'rYyy', '']
        pair = (12, 2, 'rb')
        queue, moves = ['by', 'rb', 'by'], [(5,0), (3,0), (3,2)]
    elif var == 4:
        cols = ['RYR', 'rYR', 'rYR', '', '', '', '', '']
        pair = (12, 2, 'br')
        queue, moves = ['rb', 'yb', 'rb'], [(3,0), (3,0), (3,0)]
    else:
        cols = ['', 'ybRYB', 'ryrYB', 'byrYB', 'br', 'ry', 'by', '']
        pair = (10, 3, 'yb')
        queue, moves = ['br', 'yr', 'br'], [(4,2), (4,0), (4,0)]
    return compose_case(cols, pair, queue, moves, OBJ_CLEAR_ALL, 0, var, 2)


def hard_case(cat, var):
    """Compose the working part of a Hard board, bottom-up. Lowercase
    halves are loose, uppercase are germs. Reflect each layout as a pair.
    Plans are anchors and orientations, with row determined by physics.
    """
    cols = [''] * 8
    pair = None
    k = var // 2
    obj, param = OBJ_CLEAR_ALL, 0
    if cat == 0:
        return triple_wave(var)
    elif cat == 1 and var == 1:
        # Clearing the cap leaves two stacks level. An upright
        # cross meets the line quota but misses the adjacent germs.
        cols = ['rrr','rybB','yrbb','ryrb','Bbbrrr','Yy','rbr','yyy']
        queue, moves = ['yr','by'], [(4,2),(4,0)]
        obj, param = OBJ_COMBO_2L, 2
    elif cat == 1 and var == 2:
        # Stand over the outside column. The cap clears first, dropping
        # the other half onto the buried red stack. Repeat on yellow.
        cols = ['Rrrbbb','Yyyrrr','bbb','','','rrr','bbb','r']
        queue, moves = ['rb','yr'], [(0,3),(1,3)]
        obj, param = OBJ_COMBO_2L, 2
    elif cat == 1 and var == 3:
        # Pop the yellow cap to free the hanging blue. Red drops
        # through the cap while blue builds the second triple.
        cols[:3] = ['Rrryy', 'Bb', 'Yyy']
        pair = (10,0,'yb')
        queue, moves = ['ry','by'], [(0,3),(1,0)]
        obj, param = OBJ_COMBO_2L, 2
    elif cat == 1 and var in (4, 5):
        # The loose red half must complete a buried triple. Drop it
        # through its own blue support or across the edge of the cap.
        if var == 4:
            cols[1:3] = ['Rrbbb', 'Yyy']
            queue, moves = ['br', 'yr'], [(1,1), (1,2)]
        else:
            cols[1:3] = ['Yyybbb', 'Rr']
            queue, moves = ['br', 'yr'], [(1,0), (1,0)]
        cols[6] = 'bbb'
        obj, param = OBJ_COMBO_2L, 2
    elif cat == 1:
        # Peel two junk columns to reach the aligned virus stacks.
        x = 1 + k
        cols[x:x+2] = ['Rrrbbb', 'Yyyrrr']
        cols[6] = 'bbb'
        queue, moves = ['rb','ry'], [(x,2),(x,0)]
        obj, param = OBJ_COMBO_2L, 2
    elif cat == 2 and var == 4:
        # Clear the right shaft, then stand the blues in the left gap.
        # The lower blue completes wave two. The upper waits until the
        # yellow row above the trigger gives way and joins wave four.
        cols = ['B','b','','Rbyb','ryb','ryb','bbb','r']
        queue, moves = ['br','bb','ry'], [(6,0),(2,1),(6,1)]
        obj, param = OBJ_CHAIN_2X, 4
    elif cat == 2:
        # The first bridge frees yellow when red pops. Losing yellow
        # removes the pedestal supporting blue. Vary the pedestal height
        # and which of the three colors acts as the trigger.
        cols[1:7] = ['Rr', '', 'Y', 'y', 'y' + 'b' * k + 'rrr', 'r' * k + 'Bbb']
        queue, moves = ['yr','bb','rr'], [(1,2),(5,0),(1,1)]
        if k == 1:
            queue[:2], moves[:2] = queue[1::-1], moves[1::-1]
        obj, param = OBJ_CHAIN_2X, 3
    elif cat == 3:
        return layered_slide(var)
    else:
        return pressure_neck(var)

    return compose_case(cols, pair, queue, moves, obj, param, var, 2)


def deep_dig(diff, var):
    """Remove a cap, then use the space it protected. Columns read upward.
    Easy varies the required lid clears. Later pairs add debris.
    """
    cols = [''] * 8
    pair = None
    obj, param = OBJ_CLEAR_ALL, 0
    layout = var // 2
    if diff == 0:
        if var == 1:
            # The two yellow stacks look alike. Only one exposes a
            # red germ level with the blue tower for the mixed pair.
            cols = ['yy', '', 'Rrryy', 'Bbb', '', 'r', 'by', 'y']
            queue, moves = ['yy', 'rb'], [(2, 1), (2, 0)]
        elif var == 3:
            # Clear two pillars together to open the floor slide.
            cols = ['Y', 'y', 'yb', '', 'Bbb', 'Rrr', '', 'bbb']
            pair = (14, 2, 'br')
            queue, moves = ['br', 'yb'], [(4, 0), (3, 0)]
        elif var == 5:
            # Match two different caps before taking both buried germs.
            cols = ['rrr', '', 'y', '', 'Bbbrrr', 'Yyybbb', '', '']
            queue, moves = ['rb', 'yb'], [(4, 0), (4, 2)]
        elif layout == 0:
            # Cut the yellow support. The loose red drops into the
            # far end of a broken row, leaving the shaft open.
            cols = ['R','r','y','','b','','yyy','yyy']
            pair = (14, 2, 'yr')
            queue, moves = ['yy', 'rb'], [(2, 1), (2, 1)]
        elif layout == 1:
            # The only entry to the lip is plugged by blue.
            # A vertical drop in the adjacent gap can also open the
            # shaft by cutting both rows. The wall double cannot.
            cols = ['R','r','rb','','Bb','','bbb','bbb']
            pair = (14, 2, 'by')
            queue, moves = ['bb', 'ry'], [(4, 1), (3, 0)]
        else:
            # Drop the hanging half to level both towers for the double.
            cols = ['rrr','rrr','','y','Bbbr','Yy','','b']
            pair = (11, 4, 'ry')
            queue, moves = ['rr', 'yb'], [(4, 1), (4, 2)]
    elif diff == 1:
        if layout == 0:
            cols[2:4] = ['Rrrbb', 'Yyyrr']
            queue, moves = ['bb', 'rr', 'yr'], [(2, 1), (3, 1), (2, 2)]
        elif layout == 1:
            # Blue locks the yellow bridge shaft. After digging, trigger
            # red to drop the yellow half into a horizontal four.
            cols[1:6] = ['Rr', 'Bb', 'Y', 'y', 'y']
            queue, moves = ['bb', 'yr', 'rb'], [(2, 1), (1, 2), (1, 1)]
            obj, param = OBJ_CHAIN_2X, 2
        elif var == 5:
            # Split a link to fill the sideways gap. Cross the shaft
            # and finish on the two adjacent stacks.
            cols = ['', '', 'ybry', 'Rrrb', 'Bbb', 'YyyR', 'brbr', 'yby']
            pair = (11, 3, 'br')
            queue, moves = ['bb', 'rb', 'yb'], [(3, 1), (3, 1), (4, 2)]
        else:
            # Excavate two layers before joining the adjacent stack.
            cols[4:6] = ['Yyyrrbb', 'Bbb']
            queue, moves = ['bb', 'rr', 'yb'], [(4, 1), (4, 1), (4, 0)]

    elif layout == 0:
        # Dig through two layers in the entry shaft, then slide at floor
        # level. Take care of the remaining wall germ with the last pair.
        cols[:3] = ['R', 'r', 'rb']
        pair = (14, 2, 'by')
        cols[4], cols[7] = 'Bbyy', 'Yy'
        queue = ['yy', 'bb', 'rb', 'yy']
        moves = [(4, 1), (4, 1), (3, 0), (7, 1)]
    elif layout == 1:
        # Excavate the trigger first. A two-wave finish misses the goal.
        cols[1:7] = ['Rrbb', '', 'Y', 'y', 'yrrr', 'Bbb']
        queue = ['bb', 'yr', 'bb', 'rb']
        moves = [(1, 1), (1, 2), (5, 0), (1, 1)]
        obj, param = OBJ_CHAIN_2X, 3
    elif var == 4:
        # Unplug the shaft in three stages. Slide the last pair under
        # the link to join two different triples across the floor.
        cols = ['R','r','rb','','rryyrrr','Bbrybbb','b','brrr']
        pair = (14,2,'by')
        queue = ['br','yy','rr','rb']
        moves = [(4,2),(4,1),(4,1),(3,0)]
        obj, param = OBJ_COMBO_2L, 2
    else:
        # Clear a double lid, peel two different plugs, then split the
        # final capsule between two buried targets in one lock.
        cols[2:4] = ['Rrryybbb', 'Yyyrryyy']
        queue = ['yb', 'rr', 'yy', 'yr']
        moves = [(2, 2), (3, 1), (2, 1), (2, 2)]
        obj, param = OBJ_COMBO_2L, 2
    return compose_case(cols, pair, queue, moves, obj, param, var, diff)


def cascade_lab(diff, var):
    """One continuous chain. Each successive level adds a dependent wave.
    Columns read upward, with capitals for germs and lowercase for loose halves.
    """
    shape = var // 2
    if diff == 0:
        # Expose the three triggers. Suspended germs mark the row that
        # will vanish, leaving room to see where each loose half falls.
        layouts = [
            (['bybRrr', '...Y', '...Y', 'BbbY', '', '', '', ''],
             ['br', 'ry'], [(3, 1), (0, 1)]),
            (['YyyR', 'b..R', 'b..R', 'Bry', '', '', '', ''],
             ['yb', 'ry'], [(0, 1), (3, 1)]),
            (['', 'Rrr', 'Y', 'y', 'yb', 'B', '', ''],
             ['bb', 'ry'], [(2, 0), (1, 1)]),
        ]
        if var == 1:
            # Complete the blue row only when yellow disappears.
            # Clearing blue first can win the bottle but lose the chain.
            cols = ['Rrr','Yb','Yb','Y','B','','','bb']
            queue, moves = ['bb','ry'], [(3,1),(0,1)]
        elif var == 3:
            # Only one of the two caps contains a germ. The other
            # still lets the three waves fire, stranding the last germ.
            cols = ['','Yyy','Rb','Rb','RbYy','B','','yy']
            queue, moves = ['yy','yr'], [(4,1),(1,1)]
        elif var == 5:
            # A flat bridge releases yellow into the empty shaft.
            cols = ['Rrrbb','','Yb','Yb','Yb','B','','bb']
            queue, moves = ['bb','ry'], [(0,1),(0,0)]
        else:
            cols, queue, moves = layouts[shape]
    elif shape == 0:
        # Switchback: each falling half turns the corner into another row.
        cols = ['bybyRrr', 'yrbyY', 'ybyry', 'rBbby', '', '', '', '']
        queue, moves = ['br', 'ry'], [(3, 1), (0, 1)]
        if diff == 1:
            # An uncleared side stack must cost the player a germ.
            cols[4:7] = ['bRBb', 'yr', 'br']
            queue.insert(0, 'bb')
            moves.insert(0, (4, 1))
        if diff == 2:
            cols[4:7] = ['bR', 'yr', 'Yry']
            cols[3] += 'rr'
            queue[:0] = ['rr', 'yy']
            moves[:0] = [(3, 1), (6, 1)]
    elif shape == 1:
        # The top row releases a vertical stack, which in turn drops
        # blue into the middle row. Save the second end for the finish.
        cols = ['rybrYyyR', 'byryBrbrBb', 'yrbybbyr', 'yRrrbry', '', '', '', '']
        queue, moves = ['bb', 'yb', 'ry'], [(1, 1), (0, 1), (3, 1)]
        if diff == 2:
            cols[4:7] = ['bYr', 'ryb', 'byr']
            cols[0] += 'bb'  # remove cap before installing yellow
            queue.insert(0, 'bb')
            moves.insert(0, (0, 1))
    else:
        # When the yellow shelf clears, three pieces fall together to
        # meet the stationary blue on the right.
        cols = ['', 'bybRrr', 'yrbY', 'ryry', 'yrryb', 'RrrB', '', '']
        queue, moves = ['ry', 'bb', 'ry'], [(5, 1), (2, 0), (1, 1)]
        if diff == 2:
            cols[4], cols[6:8] = 'Yrryb', ['ybbr', 'yrr']
            cols[1] += 'bb'
            queue.insert(0, 'bb')
            moves.insert(0, (1, 1))
    return compose_case(cols, None, queue, moves, OBJ_CHAIN_2X, 3+diff, var, diff)


def crossfire(diff, var):
    """Make a VS attack with every capsule. A two-line crossing counts
    once, just like two lines in successive waves on the same lock.
    """
    shape = var // 2
    if not diff and var == 1:
        # Clear two towers at once, then let the top half turn the corner.
        cols = ['yyy','Rrr','Yyy','','r','r','R','Bbb']
        queue, moves = ['yr','br'], [(1,2),(7,1)]
    elif not diff and var == 3:
        # A triple cascade is still just one send. Save the two
        # adjacent columns for the second attack.
        cols = ['Rrr','Yb','yb','yb','B','','Rrr','Bbb']
        queue, moves = ['ry','rb'], [(0,1),(6,0)]
    elif not diff and var == 5:
        # Sweep the entire entrance before sliding into the crossing.
        cols = ['R','r','r','.RRR','Bbb','y','y','Y']
        queue, moves = ['by','rb'], [(4,1),(3,0)]
    elif shape == 0:
        # Uncover paired columns from the top down. Extra columns on
        # either side invite a plausible one-line play.
        cols = ['', 'Rrr', 'Yyy', '', '', 'Bbb', 'rrr', '']
        queue, moves = ['yr', 'br'], [(1, 2), (5, 0)]
        if diff:
            cols[1:3] = ['Rrrbbb', 'Yyyrrr']
            queue.insert(0, 'br')
            moves.insert(0, (1, 0))
        if diff == 2:
            cols[5:7] = ['Bbbyyy', 'rrrbbb']
            queue.insert(1, 'by')
            moves.insert(1, (5, 2))
    elif shape == 1:
        # Each top half has to drop onto its shorter neighbor.
        cols = ['yRrr', 'bbb', '', '', '', '', 'rrr', 'bYyy']
        queue, moves = ['rb', 'yr'], [(0, 0), (6, 2)]
        if diff:
            cols[3:5] = ['rBbb', 'yyy']
            queue.insert(1, 'yb')
            moves.insert(1, (3, 2))
        if diff == 2:
            cols[3] += 'yyy'
            cols[4] += 'rrr'
            queue.insert(0, 'yr')
            moves.insert(0, (3, 0))
    else:
        # Two vertical lines open the entry. Slide under the suspended
        # red column to hit the row and column in the same cell.
        cols = ['R', 'r', 'r', '.RRR', 'Bbb', 'Yyy', '', '']
        queue, moves = ['by', 'rb'], [(4, 0), (3, 0)]
        if diff:
            cols[6:8] = ['bYyy', 'rrr']
            queue.insert(0, 'ry')
            moves.insert(0, (6, 2))
        if diff == 2:
            cols[4] += 'yyy'
            cols[5] += 'bbb'
            queue.insert(0, 'by')
            moves.insert(0, (4, 2))
    return compose_case(cols, None, queue, moves, OBJ_SEND, len(queue), var, diff)


def link_break(diff, var):
    """Release the overhang, clear the linked pair and trigger a cascade."""
    shape = var // 2
    if not diff and var == 0:
        # Take both towers together or stack yellow over blue and
        # let it fall into the side row. Cutting the pin also releases
        # the loose pieces buried above the blue shelf.
        cols = ["Rr","","YbrBry","yrbB","yyrBby","ry","rBbb","rYyy"]
        pair = (13,0,"ry")
        queue, moves = ["yb","rb"], [(6,2),(0,0)]
    elif not diff and var == 1:
        # A split over staggered towers, then a second cascade when
        # the overhang loses one end.
        cols = ['Rr','','Y','y','y','rBbb','Yyy','bb']
        pair = (13,0,'ry')
        queue, moves = ['by','rb'], [(5,0),(0,1)]
    elif not diff and var == 3:
        # Keep the blue floor intact. Dig out the other end to fire
        # the red support, dropping both halves into different lines.
        cols = ['YBb','yr','yr','.R','','b','b','Bbb']
        pair = (13,3,'yb')
        queue, moves = ['bb','ry'], [(0,1),(0,1)]
    elif not diff and var == 5:
        # The loose red must sweep the entire floor entrance before
        # the last capsule slides under the suspended stack.
        cols = ['Y','y','','.RRR','Bbb','r','r','R']
        pair = (11,2,'yy')
        queue, moves = ['br','ry'], [(4,1),(3,0)]
    elif shape == 0:
        # An overhanging yellow has to fall past the red pin.
        cols = ['Rr', '', 'Y', 'y', 'y', '', 'Bbb', '']
        pair = (13,0,'ry')
        queue, moves = ['br','rb'], [(6,1),(0,1)]
        if diff:
            cols[0] += '.bb'
            queue.insert(0,'bb')
            moves.insert(0,(0,1))
        if diff == 2:
            cols[6] += 'Yyy'
            queue.insert(0,'yy')
            moves.insert(0,(6,1))
    elif shape == 1:
        # A single support holds both ends above the double gap.
        cols = ['Y','yr','yr','.R','','b','b','BYyy']
        pair = (13,3,'yb')
        queue, moves = ['yr','rb'], [(7,1),(0,1)]
        if diff:
            cols[0] += 'bb'
            queue.insert(0,'bb')
            moves.insert(0,(0,1))
        if diff == 2:
            cols[5] += 'rr'
            queue.insert(0,'rr')
            moves.insert(0,(5,1))
    else:
        # Open a lane on the right, tuck to release the hanging pair.
        cols = ['Y','y','','.RRR','Bbb','Yyy','','']
        pair = (11,2,'yy')
        queue, moves = ['by','ry'], [(4,0),(3,0)]
        if diff:
            cols[6:8] = ['Rrr','Bbb']
            queue.insert(0,'br')
            moves.insert(0,(6,2))
        if diff == 2:
            cols[4] += 'yyy'
            cols[5] += 'rrr'
            queue.insert(0,'ry')
            moves.insert(0,(4,2))
    return compose_case(cols, pair, queue, moves, OBJ_CHAIN_2X, 2, var, diff)


def verify_release(before, pill, target, var):
    """On the final lock the hanging pair must supply the second wave."""
    # Left cell of each intended overhang, accounting for mirrored layouts.
    top = (104, 110, 107, 107, 90, 92)[var]
    assert before[top] >> 4 == 4 and before[top+1] >> 4 == 3
    assert not (before[top+8] and before[top+9])
    locked = place_capsule(before, pill, *target)
    first, _ = find_clears(locked)
    falling = apply_clear(locked, first)
    moving = True
    while moving:
        falling, moving = gravity_step(falling)
    second, _ = find_clears(falling)
    bottom = 120 + top % 8
    if var < 2:
        pin = var % 2
        free = 1 - pin
        assert first[top+pin] and not first[top+free]
        assert falling[bottom+free] == before[top+free] & 3
        assert second[bottom+free]
    else:
        assert not any(first[top:top+2])
        assert falling[bottom:bottom+2] == before[top:top+2]
        assert all(second[bottom:bottom+2])


def chain_relay(diff, var):
    """Make a multi-wave clear on every lock, including the entry to a tuck."""
    shape = var // 2
    pair = None
    if shape == 0:
        cols = ['rYyy','Bbb','','','','','Rrr','yBbb']
        queue, moves = ['by','rb'], [(0,2),(6,0)]
        if diff:
            cols[3:5] = ['bRrr','Yyy']
            queue.insert(1,'ry')
            moves.insert(1,(3,0))
        if diff == 2:
            cols[0] += 'bbb'
            cols[1] += 'rrr'
            cols[6] += 'yyy'
            cols[7] += 'rrr'
            queue[:0] = ['ry','br']
            moves[:0] = [(6,2),(0,0)]
    elif shape == 1:
        # Cut the far left link only after opening the right ledges.
        cols = ['Rr','','Y','y','y','','Bbb','rYyy']
        pair = (13,0,'ry')
        queue, moves = ['yb','rb'], [(6,2),(0,1)]
        if diff:
            cols[6] += 'rrr'
            cols[7] += 'bbb'
            queue.insert(0,'br')
            moves.insert(0,(6,2))
        if diff == 2:
            cols[6] += 'yyy'
            cols[7] += 'rrr'
            cols[3] += 'rrr'
            cols[4] += 'bYYY'
            queue[:0] = ['ry','yr']
            moves[:0] = [(3,0),(6,0)]
    else:
        # A floating germ leaves no stub to obstruct the final slide.
        cols = ['Y','y','','.RRR','.Bbb','Yyy','','']
        pair = (11,2,'yy')
        queue, moves = ['yb','ry'], [(4,2),(3,0)]
        if diff:
            cols[6:8] = ['rYyy','Bbb']
            queue.insert(0,'by')
            moves.insert(0,(6,2))
        if diff == 2:
            cols[4] += 'rrr'
            cols[5] += 'bbb'
            cols[6] += 'bbb'
            cols[7] += 'rrr'
            queue[:0] = ['br','br']
            moves[:0] = [(4,2),(6,0)]
    if not diff and var == 1:
        cols, pair = ['BbbYyy', '', 'r', '', '', 'bRrr', 'Yyy', ''], None
        queue, moves = ['yb', 'yr'], [(0, 1), (5, 2)]
    elif not diff and var == 3:
        cols, pair = ['', 'Rr', '', 'Y', 'y', 'y', 'rBbb', 'Yyy'], (13, 1, 'ry')
        queue, moves = ['by', 'rb'], [(6, 0), (1, 1)]
    elif not diff and var == 5:
        cols, pair = ['R', 'r', '', '.YYY', '', 'b', 'BbbYyy', ''], (11, 2, 'rr')
        queue, moves = ['yb', 'yr'], [(6, 1), (3, 0)]
    if not diff and var == 0:
        cols = ['','rYyy','Bbb','','','b','Rrr','yBbb']
        moves[0] = (1,2)
    return compose_case(cols, pair, queue, moves, OBJ_RELAY, len(queue), var, diff)


def pulse_check(diff, var):
    """Flat double clears alternate with delayed matches under pressure."""
    pair = None
    if var < 2:
        cols = ['Yyy','Bbb','','','','','rYyy','Bbb']
        queue, moves = ['yb','yb'], [(0,0),(6,0)]
        if diff:
            cols[3:5] = ['Rrr','Yyy']
            queue.append('yr')
            moves.append((3,2))
        if diff == 2:
            cols[0] += 'rrr'
            cols[1] += 'yyy'
            cols[6] += 'bbb'
            cols[7] += 'rrr'
            queue[:0] = ['ry','rb']
            moves[:0] = [(0,0),(6,2)]
    elif var < 4:
        cols = ['','RrrYyy','','','','Bbb','Rrr','']
        queue, moves = ['rb','ry'], [(5,2),(1,3)]
        if diff:
            cols[3] = 'Yy'
            queue.append('yy')
            moves.append((3,1))
        if diff == 2:
            cols[1] += 'bbbrrr'
            cols[5] += 'yyy'
            cols[6] += 'bbb'
            queue[:0] = ['by','rb']
            moves[:0] = [(5,2),(1,1)]
    else:
        cols = ['R','r','','','','','YyyBbb','']
        pair = (14,1,'by')
        queue, moves = ['rr','by'], [(2,0),(6,1)]
        if diff:
            cols[4:6] = ['Bbb','Rrr']
            queue, moves = ['rb','by','rr'], [(4,2),(6,1),(2,0)]
        if diff == 2:
            cols[4] += 'yyy'
            cols[5] += 'bbb'
            cols[6] += 'yyyrrr'
            queue[:0] = ['yb','yr']
            moves[:0] = [(4,0),(6,3)]
    if not diff and var == 1:
        cols, pair = ['', 'Rrr', 'Bbb', '', '', 'y', 'bRrr', 'Bbb'], None
        queue, moves = ['rb', 'rb'], [(1, 0), (6, 0)]
    elif not diff and var == 3:
        cols, pair = ['B', 'b', '', 'b', 'r', '', 'RrrYyy', 'r'], None
        queue, moves = ['by', 'yr'], [(2, 1), (6, 1)]
    elif not diff and var == 5:
        cols, pair = ['R', 'r', 'r', '', '', 'Yyy', 'bRrr', 'b'], (14, 2, 'bb')
        queue, moves = ['ry', 'yr'], [(3, 0), (5, 0)]
    return compose_case(cols, pair, queue, moves, OBJ_PULSE, len(queue), var, diff)


def split_sweep(var):
    """Clear the two ceilings, then open a three-line well on each side."""
    left, right = [(1,5),(0,4),(2,4),(1,7),(3,5)][var-1]
    if var == 1:
        # Bridge the two floor rows in a single wave.
        cols = ['Y','Y','Y','','','B','B','B']
        finish = (3,2)
    elif var <= 3:
        # One end clears the raised crossing. Its partner drops three rows.
        cols = ['Y','Y','Y','','Bbb','...B','...B','...B']
        finish = (3,0)
    else:
        # Both rows need the very same cell. Stand the capsule upright.
        cols = ['Y','Y','Y','','B','B','B','']
        finish = (3,1)
    for x in range(8):
        if x in (left,right):
            cols[x] = cols[x].ljust(3,'.') + ('Bbb' if x == left else 'Rrr')
        else:
            cols[x] = cols[x].ljust(6,'.') + ('BR' if x < 4 else 'RY')
    queue = ['yb', 'br', 'br', 'yr', 'by' if var == 1 else 'yb']
    moves = [(3,0),(3,0),(left,1),(right,3),finish]
    if var in (3,5):
        queue[2:4] = reversed(queue[2:4])
        moves[2:4] = reversed(moves[2:4])
    for h, colors in [(8,'br'),(12,'yb')]:
        for x in range(8):
            c = colors[x//4]
            cols[x] = cols[x].ljust(h if x in (3,4) else h+3,'.')
            cols[x] += c.upper()+c*2 if x in (3,4) else c.upper()
    return compose_case(cols,None,queue,moves,OBJ_EMPTY,0,var,2, rows=(0,4,9,9,12 if var in (2,3) else 15))


def clean_sweep(diff, var):
    """All germs and all halves must disappear on the same finish."""
    shape = var // 2
    pair = None
    if not diff and var == 1:
        cols, pair = ['BbbYyy', '', '', '', '', 'Rrr', 'Yyy', ''], None
        queue, moves = ['yb', 'ry'], [(0, 1), (5, 0)]
    elif not diff and var == 3:
        cols, pair = ['Br', 'br', '', 'br', '', 'YyyRrr', '', ''], None
        queue, moves = ['br', 'ry'], [(2, 1), (5, 1)]
    elif not diff and var == 5:
        cols, pair = ['Ry', 'r', '', '', 'B', 'b', 'b', ''], (14, 1, 'yy')
        queue, moves = ['rr', 'yb'], [(2, 0), (3, 1)]
    elif shape == 0:
        cols = ['YyyBbb','','','','','','','RrrYyy']
        queue, moves = ['by','ry'], [(0,1),(7,3)]
    elif shape == 1:
        cols = ['Yyy','Rrr','','','','','bbb','Yyy']
        queue, moves = ['ry','by'], [(0,2),(6,0)]
    else:
        cols = ['R','r','','','','Y','','']
        pair = (14,1,'yy')
        queue, moves = ['rr','yy'], [(2,0),(3,0)]
    if diff == 1 and var == 0:
        # The flat pair releases both outer stacks. Either upright
        # crossing leaves the other wall capped for the next drop.
        cols = ['YyyBbb...B','...Y.....B','...Y.....B','...Y..Bbb',
                '...R.Rrr','...R....R','...R....R','RrrYyy..R']
        queue, moves = ['rb','by','ry'], [(3,2),(0,1),(7,3)]
    elif diff == 1 and var == 1:
        # Clear both crosses, or hang the final pair between them first.
        cols = ['YyyBbb', '...Y', '...Y', 'BbbY', 'YyyR', '...R', '...R', 'RrrYyy']
        queue, moves = ['by', 'yr', 'by'], [(0, 1), (7, 1), (3, 0)]
    elif diff == 1 and var == 3:
        # Split the high pair over unequal supports. The upright floor
        # clear leaves the last crossing for the third drop.
        cols = ['Br', 'br', '', 'br', 'YyyRrrbbb', '...Yrrr', '...Y', '...Y']
        queue, moves = ['br', 'br', 'ry'], [(4, 0), (2, 1), (4, 1)]
    elif diff == 1 and shape == 2:
        cols = ['R..Y','r..Y','...Y','Yyy','Bbb','Y..B','...B','...B']
        if var == 4:
            # Raise the blue crossing. The yellow half must drop into
            # the lower crossing before the roof can be released.
            cols[4:] = ['.Bbb','Y...B','....B','....B']
            queue.insert(0,'by')
            moves.insert(0,(3,2))
        else:
            queue.insert(0,'yb')
            moves.insert(0,(3,0))
    elif diff == 1:
        cols[3:5] = ['Bbb','Rrr']
        queue.insert(0,'rb')
        moves.insert(0,(3,2))
    if diff == 2:
        if var:
            return split_sweep(var)
        cols = ['YyyBbb','...Y','...Y','...Y','...R','...R','...R','RrrYyy']
        queue, moves = ['by','ry'], [(0,1),(7,3)]
        layers = ['by','rb','yr']
        for h, colors in enumerate(layers):
            for col,color in enumerate(colors):
                c = 3+col
                cols[c] = cols[c].ljust(4+4*h,'.')+color.upper()+color*2
                for j in (range(3) if col==0 else range(5,8)):
                    cols[j]=cols[j].ljust(7+4*h,'.')+color.upper()
            flip = (h + shape) % 2
            queue.insert(0,colors[::-1] if flip else colors)
            moves.insert(0,(3,2*flip))
    return compose_case(cols,pair,queue,moves,OBJ_EMPTY,0,var,diff)


def easy_triples(var):
    if var == 1:
        # Grow red to match the yellow height, avoiding the red decoy.
        cols = ['...R','...R','...R','R','Yyy','','','rrr']
        queue, moves = ['rr','yr'], [(3,1),(3,2)]
    elif var == 3:
        # Fit yellow below blue. Red releases the far blue into its
        # gap, then the yellow above the blue germ drops into place.
        # The space beside the gap also admits a flat setup. Then
        # turn the second pair over to put red at the same height.
        cols = ['.Y.Rb','r.BRy','.YBR','r','b','rbyby','brby','bbb']
        queue, moves = ['yb','rb'], [(3,1),(3,1)]
    else:
        # Slide above the floor. The blue stub catches the upright pair.
        cols = ['.RY','.RY','.RY','b..YYY','Bb','','','']
        queue, moves = ['bb','yr'], [(4,1),(3,3)]
    return compose_case(cols,None,queue,moves,OBJ_COMBO_2L,3,var,0)


def triple_play(diff, var):
    """Complete three lines on one lock, including a mandatory upright tuck."""
    if not diff and var % 2:
        return easy_triples(var)
    shape = var // 2
    if shape == 0:
        # One end fills a cross and its partner completes the third line.
        cols = ['...R','...R','...R','Rrr','Yyy' if diff else 'yyy','','','Bb']
        queue, moves = ['bb','yr'], [(7,1),(3,2)]
        if diff:
            cols[3] += 'Bbb'
            cols[4] += 'Rrr'
            queue.insert(0,'br')
            moves.insert(0,(3,0))
        if diff == 2:
            cols[7] += 'Yyy'
            queue.insert(0,'yy')
            moves.insert(0,(7,1))
    elif shape == 1:
        # Two vertical matches drop the suspended yellow into its row.
        cols = ['Y','y','','yRr','yBbb','','','Yy']
        # Cut the red end by matching the blue tower with a horizontal
        # pair. The loose yellow completes a row on the floor.
        pair = (12,2,'yr')
        queue, moves = ['yy','rb'], [(7,1),(3,0)]
        if diff:
            cols[6:8] = ['Bbb','Yyy']
            queue = ['rb','by','rb']
            moves = [(6,0),(6,0),(3,0)]
            cols[6] += 'Rrr'
            cols[7] += 'Bbb'
        if diff == 2:
            cols[6] += 'Yyy'
            cols[7] += 'Rrr'
            queue.insert(0,'ry')
            moves.insert(0,(6,2))
    else:
        # Clear the shaft then slide upright underneath the yellow pin.
        cols = ['RY','ry','ry','..YYY','Bb','','','']
        queue, moves = ['bb','ry'], [(4,1),(3,1)]
        if diff:
            cols[6:8] = ['Rrr','Yyy']
            queue.insert(0,'yr')
            moves.insert(0,(6,2))
        if diff == 2:
            cols[4] += 'Rrr'
            queue.insert(0,'rr')
            moves.insert(0,(4,1))
    return compose_case(cols, pair if shape == 1 else None, queue, moves, OBJ_COMBO_2L, 3, var, diff)


def hold_fire(diff,var):
    """Stage supports, then take all germs in a single resolving drop."""
    pair = None
    shape = var // 2
    if diff == 2 and var == 1:
        # Split the tips by color. Red drops both trios to the outer germs.
        cols = ['B','Rb','','','','','Ry','Y']
        queue,moves = ['rb','yr','br','ry'],[(2,1),(5,3),(3,3),(4,1)]
    elif diff == 2 and var == 3:
        # Save the crossing above the red shaft for last.
        cols = ['ybyRY','byb','yyb','Rrr','byb','ybyRY','','rrr']
        queue,moves = ['ry','yr','ry','yr'],[(1,1),(4,3),(2,1),(3,3)]
    elif diff == 2 and var == 5:
        # Fill both outer pockets before the center. Two lines release
        # the roof pairs, completing the two buried blue columns.
        cols = ['b','BbbRY','yby','byb','yby','byb','BbbRY','y']
        queue,moves = ['ry','yr','ry','yr'],[(2,1),(5,3),(4,1),(3,3)]
        return compose_case(cols,(10,1,'by'),queue,moves,OBJ_HOLD,1,var,diff,
                            second_pair=(10,5,'yb'))
    elif not diff and var == 1:
        # Keep the two short towers level until both reach four.
        cols = ['Rr','Yy','','','b','yb','','rrr']
        queue,moves = ['ry','yr'],[(0,0),(0,2)]
    elif not diff and var == 3:
        # Red releases the blue cap. Its row supports the fourth yellow.
        cols = ['Y','y','y','By','b','b','R','rrr']
        queue,moves = ['rr','rb'],[(6,1),(6,1)]
    elif not diff and var == 5:
        # Enter above the floor before filling the access column.
        cols = ['yRB','brb','y','b','yRB','','','rrr']
        pair = (12,1,'yr')
        queue,moves = ['rb','br'],[(2,1),(3,3)]
    elif shape == 0:
        # Prime yellow over the missing tile. Red must break first.
        cols = ['R','','Y','y','y','','','yyy' if not diff else '']
        queue,moves = ['ry','rr'],[(0,0),(0,1)]
        if diff:
            cols[5:] = ['B','b','b']
            queue.insert(0,'by')
            moves.insert(0,(4,1))
        if diff == 2:
            cols[3] = ''
            queue.insert(0,'yb')
            moves.insert(0,(3,1))
    elif shape == 1:
        # Both endpoints must be in each of the two completed rows.
        cols = ['RY'] + ['']*(2+diff) + ['RY'] + ['']*(4-diff)
        cols[7] = 'yyy'
        queue = ['ry','yr','ry','yr'][:2+diff]
        moves = [(x,1 if x%2 else 3) for x in range(1,3+diff)]
        if diff==2:
            moves[-2:] = [(4,1),(3,3)]
    else:
        # Only one red per pill. Thread the first one under a bridge.
        cols = ['R','rb'] + ['']*(2+diff) + ['R'] + ['']*(3-diff)
        cols[7] = 'bbb'
        pair = (13,1,'yb')
        queue = ['rb','yr','br','ry'][:2+diff]
        moves = [(x,1 if p[0]=='r' else 3) for x,p in zip([2]+list(range(4,4+diff))+[3],queue)]
    return compose_case(cols,pair,queue,moves,OBJ_HOLD,1,var,diff)


def paint_columns(cols, pair, var, second_pair=None):
    red, yellow, blue = (rot_colors(c, var) for c in (1, 2, 3))
    colors = dict(r=red, y=yellow, b=blue)
    b = [0]*128
    for x, col in enumerate(cols):
        for h, ch in enumerate(col):
            if ch == ".":
                continue
            color = colors[ch.lower()]
            b[idx(15-h,x)] = germ(color) if ch.isupper() else color
    for roof in (pair,second_pair):
        if not roof:
            continue
        y, x, (a, d) = roof
        b[idx(y,x)] = link_l(colors[a])
        b[idx(y,x+1)] = link_r(colors[d])
    return b, colors


def compose_case(cols, pair, queue, moves, obj, param, var, speed, *, rows=None, second_pair=None):
    b, colors = paint_columns(cols, pair, var, second_pair)
    red, blue = colors["r"], colors["b"]
    if var % 2:
        b = [b[i ^ 7] for i in range(128)]
        for i,v in enumerate(b):
            if v >> 4 in (3,4):
                b[i] = v ^ 0x70
        moves = [(7-x if o & 1 else 6-x, o if o & 1 else o ^ 2) for x,o in moves]
    pills = [PILL_ID[colors[a], colors[d]] for a,d in queue] + [PILL_ID[red, blue]]
    assert is_board_clean(b), (cols,var)
    board = b
    sol = []
    for pid, (x,o) in zip(pills, moves):
        y = rows[len(sol)] if rows else max(y for cx,y,co in reachable_locks(board) if (cx,co) == (x,o))
        sol.append((x,y,o))
        board,_,_ = lock_capsule(board,pid,x,y,o)
    assert replay_solution(b,pills,sol,obj,param)[0], (cols,var,sol)
    return b,pills,len(sol),obj,param,speed,sol


def pack_queue(queue):
    """One nibble per capsule. The unused high nibble is zero."""
    assert all(0 <= pid < 9 for pid in queue)
    return [a + (b << 4) for a,b in zip(queue[::2], queue[1::2]+[0])]


# Adjacent byte pairs learned from the 252 cases and 85 lessons.
# Freeze the dictionary so the lesson build never needs the solver.
CELL_PAIRS = bytes([
    0, 0, 16, 16, 8, 8, 16, 8, 16, 0, 24, 128, 47, 129, 8, 0,
    39, 130, 31, 128, 40, 129, 15, 0, 32, 130, 23, 0, 8, 16, 16, 135,
    40, 16, 24, 0, 32, 8, 15, 16, 8, 130, 23, 135, 0, 128, 7, 8,
    16, 129, 31, 0, 7, 16, 39, 8, 23, 8, 40, 40, 47, 16, 7, 128,
    32, 32, 0, 8, 0, 16, 15, 130, 24, 24, 15, 132, 31, 7, 7, 131,
    23, 47, 15, 8, 23, 129, 28, 128, 15, 15, 39, 40, 32, 146, 142, 142,
    7, 142, 15, 138, 15, 133, 39, 16, 23, 142, 7, 140, 36, 130, 32, 15,
    9, 8, 47, 0, 7, 0, 167, 162, 24, 145, 1, 8, 15, 162, 15, 161,
    37, 160, 7, 138, 137, 134, 23, 133, 16, 108, 31, 38, 155, 32, 47, 24,
    17, 0, 9, 0, 29, 164, 23, 161, 149, 143, 139, 143, 132, 140, 137, 136,
    44, 129, 25, 128, 144, 40, 40, 35, 24, 32, 211, 27, 31, 8, 39, 0,
    23, 162, 45, 157, 40, 144, 137, 140, 137, 138, 134, 136, 134, 133, 15, 131,
    27, 43, 43, 35, 146, 32, 153, 24, 128, 24, 104, 17, 1, 16, 96, 9,
    36, 8, 24, 225, 32, 224, 47, 144, 150, 134, 132, 131, 12, 130, 7, 129,
    39, 32, 145, 24, 23, 23, 8, 23, 31, 16, 96, 1, 23, 168, 161, 162,
    153, 162, 156, 161, 16, 7, 16, 15, 16, 161, 136, 150, 31, 145, 0, 145,
])


def cell_phrases():
    words = [bytes([n]) for n in range(128)]
    depth = [0]*128
    options = [[] for _ in words]
    for a, b in zip(CELL_PAIRS[::2], CELL_PAIRS[1::2]):
        word = words[a] + words[b]
        options[word[0]].append((word, bytes([len(words)])))
        words.append(word)
        depth.append(1 + max(depth[a], depth[b]))
    assert len(words) == 256 and max(depth) <= 6
    return options


CELL_PHRASES = cell_phrases()


def pack_cells(cells):
    """Scan up each column starting at the floor. Encode a pair once,
    at the bottom of a vertical pair or the left of a horizontal pair."""
    board = dict(cells)
    cursor = 0
    data = []
    for j in range(128):
        i = (15-j%16)*8 + j//16
        value = board.get(i,0)
        link = value >> 4
        if not value or link in (2,3):
            continue
        tag = value - (1 if value < 4 else 2)
        if link:
            partner = board[i + LINK_DELTA[link]]
            assert (link, partner >> 4) in ((4,3),(1,2))
            tag = (6 if link == 4 else 15) + PILL_ID[value & 3, partner & 3]
        assert 0 <= tag < 24 and cursor <= j
        gap = j-cursor
        # A short skip can name the same cell as a floor-relative
        # offset. Keep both choices until we see the surrounding words.
        floor = (cursor+15) & ~15
        relative = {0: 7, 1: 5, 16: 4}.get(j-floor)
        if link:
            base = 48 + (tag-6)*4
            # For horizontal links two skipped cells are more common
            # than a jump to the next floor. Uprights keep the floor code.
            shortcut = gap == 2 if link == 4 else relative == 7
            codes = [3] if shortcut else []
            limit, escape = 2, 2
        else:
            base = tag << 3
            codes = [relative] if relative is not None else []
            limit, escape = 4, 6
        if gap < limit:
            codes.append(gap)
        if not link and j-floor == 32:
            # Two empty columns before a loose half or germ on the floor.
            data.append(bytes([120+tag]))
        elif codes:
            data.append(bytes(base+c for c in codes))
        else:
            data.extend((bytes([base+escape]), bytes([j])))
        cursor = j+1
    assert 0 < len(data) <= 128  # mask2 scratch
    # Minimize suffix length over all matching phrases and literal choices.
    best = [b""]*(len(data)+1)
    for i in reversed(range(len(data))):
        best[i] = data[i][:1] + best[i+1]
        for start in data[i]:
            for word, token in CELL_PHRASES[start]:
                end = i+len(word)
                if end <= len(data) and len(best[end])+1 < len(best[i]):
                    if all(c in data[k] for k, c in enumerate(word, i)):
                        best[i] = token + best[end]
    return len(best[0]), list(best[0])


def shared_route(previous, current, solutions):
    """Omit only a fully predictable header. Boards are always independent."""
    if previous["par"] != current["par"]:
        return False
    if [(pill//3 + 1) % 3 * 3 + (pill%3 + 1) % 3
            for pill in previous["queue"]] != current["queue"]:
        return False
    old, new = (solutions[p["id"]]["solution"] for p in (previous, current))
    for (x, y, o), target in zip(old, new):
        reflected = (7-x, y, o) if o & 1 else (6-x, y, o ^ 2)
        if tuple(target) != reflected:
            return False
    # A different piece of clutter may change a straight drop to a tuck.
    return all((a ^ b) < 128 for a,b in zip(previous["targets"], current["targets"]))


def tuck_target(board, pill, target):
    """Keep the shared route header, but skip redundant turns on doubles."""
    if PILL_A[pill] == PILL_B[pill]:
        x, y, turn = target
        other = (x, y, turn ^ 2)
        if (other in reachable_locks(board) and
                len(controller_route(board, other)) < len(controller_route(board, target))):
            assert place_capsule(board, pill, *target) == place_capsule(board, pill, *other)
            return other
    return target


def tuck_cue(board, target):
    """Pose and taps on the last row that needs controller input."""
    route = controller_route(board, target)
    row = route[-1][0]
    x, o = 3, 0
    finish = []
    for y, key in route:
        if y == row:
            finish.append(dict(L="LEFT", R="RIGHT", A="A", B="B")[key])
        elif key in ("L", "R"):
            x += 1 if key == "R" else -1
        else:
            o = (o + (1 if key == "B" else -1)) % 4
            if not can_place(board, x, y, o):
                x -= 1
        if y < row:
            assert can_place(board, x, y, o)
    assert finish
    turn = ("FLAT", "B", "A A", "A")[o]
    suffix = " " + turn + " TAP " + " ".join(finish)
    if len("FROM 8" + suffix) > 25:
        suffix = " " + turn + " TAP " + " ".join(key[0] for key in finish)
    assert len("FROM 8" + suffix) <= 25
    # Some shelves block even the entry pose. Show earlier inputs only
    # when the final instruction cannot be set up by a straight drop.
    prep = []
    if not is_straight_drop_reachable(board, x, row, o):
        last = -1
        width = 0
        for y, key in route:
            if y == row:
                break
            if y != last:
                width += 4 + bool(prep)
                last = y
            prep.append(4*(y+1) + "LRAB".index(key))
            width += 1
        assert prep and width <= 25
        prep[-1] |= 128
    return x, row, suffix, prep


def cheap_locks(board, budget, spawn_only):
    """Count shifts and quarter turns. Gravity is free at every row."""
    if not can_place(board, 3, 0, 0):
        return
    todo = deque([(3, 0, 0, 0)])
    seen = set()
    while todo:
        x, y, o, cost = todo.popleft()
        pose = x, y, o
        if pose in seen:
            continue
        seen.add(pose)  # zero-cost edges go first, so this is minimum cost
        if can_place(board, x, y+1, o):
            todo.appendleft((x, y+1, o, cost))
        else:
            yield pose, cost
        if cost == budget or (spawn_only and y):
            continue
        for dx, turn in ((-1,0), (1,0), (0,1), (0,-1)):
            nx, no = x+dx, (o+turn) & 3
            if not can_place(board, nx, y, no):
                if not turn or no & 1 or not can_place(board, x-1, y, no):
                    continue
                nx = x-1
            todo.append((nx, y, no, cost+1))


def cheap_win(board, queue, par, obj, param, budget, *, spawn_only=False):
    """Find a shortcut across the whole queue, including last-row slides."""
    def search(current, route, remaining):
        for move, cost in cheap_locks(current, remaining, spawn_only):
            after, _, _ = lock_capsule(current, queue[len(route)], *move)
            path = route + [move]
            if not count_viruses(after):
                if replay_solution(board, queue, path, obj, param)[0]:
                    return path
            elif len(path) < par:
                win = search(after, path, remaining-cost)
                if win:
                    return win
    return search(board, [], budget)


def main():
    puzzles = []
    solutions = []
    seen_boards = set()
    layouts = {}
    endings = []
    approaches = bytearray()
    for cat in range(14):
        for diff in range(3):
            for var in range(6):
                if cat == 13:
                    board, queue, par, obj_type, obj_param, speed, sol = hold_fire(diff, var)
                elif cat == 12:
                    board, queue, par, obj_type, obj_param, speed, sol = triple_play(diff,var)
                elif cat == 11:
                    board, queue, par, obj_type, obj_param, speed, sol = clean_sweep(diff, var)
                elif cat == 10:
                    board, queue, par, obj_type, obj_param, speed, sol = pulse_check(diff, var)
                elif cat == 9:
                    board, queue, par, obj_type, obj_param, speed, sol = chain_relay(diff, var)
                elif cat == 8:
                    board, queue, par, obj_type, obj_param, speed, sol = link_break(diff, var)
                elif cat == 7:
                    board, queue, par, obj_type, obj_param, speed, sol = crossfire(diff, var)
                elif cat == 6:
                    board, queue, par, obj_type, obj_param, speed, sol = cascade_lab(diff, var)
                elif cat == 5:
                    board, queue, par, obj_type, obj_param, speed, sol = deep_dig(diff, var)
                elif diff == 1 and cat in (0,4):
                    board, queue, par, obj_type, obj_param, speed, sol = medium_edges(cat, var)
                elif diff == 1 and cat in (1,2,3):
                    board, queue, par, obj_type, obj_param, speed, sol = medium_setup(cat, var)
                elif diff == 2:
                    board, queue, par, obj_type, obj_param, speed, sol = hard_case(cat, var)
                else:
                    board, queue, par, obj_type, obj_param, speed = BUILDERS[cat](diff, var)
                    sol = solve_puzzle(board, queue, obj_type, obj_param, par)
                case = cat, diff, var
                assert sol and len(sol) == par and len(queue) == par + 1, case
                if cat == 5 and diff == 0 and not var % 2:
                    assert has_losing_clear(board, queue), case
                if 5 <= cat <= 11 and diff == 0 and var % 2 and case != (11,0,5):
                    assert has_losing_clear(board, queue), case
                    assert not cheap_win(board, queue, par, obj_type, obj_param, 2), case
                if diff == 0 and ((cat == 0 and var) or (cat == 2 and var in (0,1,2,3))):
                    wins = [move for move in reachable_locks(board)
                            if not count_viruses(lock_capsule(board,queue[0],*move)[0])]
                    assert wins == [sol[0]] and is_straight_drop_reachable(board,*wins[0]), case
                    assert has_losing_clear(board, queue), case
                if cat == 3 and diff == 0 and var % 2:
                    # The exposed clear on the left is legal but never
                    # enough. In 58 and 60 it even takes out one germ.
                    bait = {1:(2,13,0), 3:(0,11,3), 5:(0,9,0)}[var]
                    controller_route(board, bait)
                    end, waves, lines = lock_capsule(board, queue[0], *bait)
                    assert (waves,lines) == (1,1) and count_viruses(end), case
                    assert count_viruses(board)-count_viruses(end) == int(var != 1), case
                    if var == 3:
                        # A shelf forces the slide one row before the turn.
                        assert controller_route(board, sol[0])[-2:] == ((14,"L"),(15,"B"))
                if case == (1,0,0):
                    assert sum(map(bool, board)) <= 16 and sol[0] == (0,12,0)
                    controller_route(board,(0,12,1))
                    for pose in reachable_locks(board):
                        after, waves, lines = lock_capsule(board,queue[0],*pose)
                        if pose == sol[0]:
                            assert (waves,lines) == (2,2) and not after[idx(13,3)]
                        else:
                            assert not solve_puzzle(after,queue[1:],obj_type,0,1), pose
                if case == (2,0,0):
                    assert sum(map(bool, board)) <= 16 and sol == [(4,15,1)]
                    # The two towers are two lines but only one wave.
                    trap = (6,12,0)
                    controller_route(board,trap)
                    after, waves, lines = lock_capsule(board,queue[0],*trap)
                    assert (waves, lines, count_viruses(after)) == (1,2,2)
                    assert lock_capsule(board,queue[0],*sol[0])[1:] == (2,2)
                if case == (4,0,1):
                    # A reachable germ clear must still block the neck.
                    miss = (3,2,2)
                    controller_route(board,miss)
                    post,waves,lines = lock_capsule(board,queue[0],*miss)
                    assert not count_viruses(post) and post[idx(3,3)]
                    assert not check_objective(post,waves,lines,obj_type,obj_param)
                if cat == 1 and diff == 0 and var:
                    assert has_losing_clear(board, queue), case
                    assert solve_puzzle(board, queue, obj_type, obj_param, par, straight=True), case
                if obj_type in (OBJ_CHAIN_2X, OBJ_COMBO_2L):
                    assert obj_param >= 2, case
                staged = diff == 1 and cat in (1,2,3)
                base = board
                for attempt in range(20):
                    if diff and cat != 11:
                        seed = 10000 * attempt + 1000 * cat + 100 * diff + var
                        board, _ = add_busy_clutter(base, queue, par, obj_type, obj_param,
                                                    sol, diff, seed, minimum=24 if cat < 5 else 0)
                    assert is_board_clean(board) and count_viruses(board), case
                    assert replay_solution(board, queue, sol, obj_type, obj_param)[0], case
                    if diff and cat in (0,4):
                        if sum(map(bool, board)) < 24 or not edge_trap(board, queue, obj_type, var, diff == 2):
                            continue
                    if case == (5, 1, 5):
                        after, waves, lines = lock_capsule(board, queue[0], *sol[0])
                        if (waves, lines) != (1, 1) or after[idx(12, 3)] != 3:
                            continue
                        mid, waves, lines = lock_capsule(after, queue[1], *sol[1])
                        if (waves, lines) != (1, 2) or lock_capsule(mid, queue[2], *sol[2])[1:] != (1, 2):
                            continue
                    if cat == 1 and diff == 2 and var == 3:
                        after, waves, lines = lock_capsule(board, queue[0], *sol[0])
                        if (waves,lines) != (2,2) or after[idx(13,6)] != 3:
                            continue
                        if lock_capsule(after,queue[1],*sol[1])[1:] != (1,2):
                            continue
                    if cat == 1 and diff == 2 and var >= 4:
                        if lock_capsule(board, queue[0], *sol[0])[1:] != (1,1):
                            continue
                        if not has_losing_clear(board, queue):
                            continue
                    if staged:
                        if sum(map(bool,board)) < 24 or not has_losing_clear(board, queue):
                            continue
                        after, waves, _ = lock_capsule(board, queue[0], *sol[0])
                        if cat in (1,2) and (waves or solve_puzzle(board, queue, OBJ_CLEAR_ALL, 0, 1)):
                            continue
                        if case == (1,1,2):
                            if lock_capsule(after,queue[1],*sol[1])[1:] != (2,3):
                                continue
                        if case == (1,1,5):
                            # Keep the lesson on releasing the bridge. The side row
                            # starts a third wave, with no tuck needed on either drop.
                            if not all(is_straight_drop_reachable(b,*m)
                                       for b,m in zip((board,after),sol)):
                                continue
                            if lock_capsule(after,queue[1],*sol[1])[1:] != (3,4):
                                continue
                        if cat == 3 and (not waves or is_straight_drop_reachable(after, *sol[1])):
                            continue
                    if diff == 2 and sum(bool(v) for v in board) < 48:
                        continue
                    # Check for early germ clears even if the player
                    # ignores the attack or chain objective.
                    short_goal = OBJ_CLEAR_ALL if cat in (4,7,8,12,13) else obj_type
                    if par > 1 and solve_puzzle(board, queue, short_goal, obj_param, par - 1):
                        continue
                    if cat == 6 and diff == 1 and var >= 4:
                        # Let the double feed the falling shelf from either
                        # side. On 119 it can also stand in the side shaft.
                        routes = list(winning_routes(board, queue, obj_type, obj_param, par))
                        if len({r[0][2] % 2 for r in routes}) < 2:
                            continue
                        if len({r[1][0] for r in routes}) < 2:
                            continue
                        if var == 4 and not any(r[1] == (6,12,1) for r in routes):
                            continue
                    dig_tuck = cat == 5 and ((diff, var // 2) in ((0, 1), (2, 0)) or (diff, var) == (2, 4))
                    end_tuck = (cat in (7,8,9,10,12,13) or (cat == 4 and diff == 2)) and var >= 4
                    end_tuck |= case == (4,1,1)
                    sweep_tuck = cat == 11 and diff < 2 and var >= 4
                    chain_tucks = case == (2,2,4)
                    if chain_tucks or (diff == 2 and (cat == 3 or (cat == 13 and var % 2))):
                        required = 3 if chain_tucks or (cat == 3 and var >= 4) else 2
                        if solve_puzzle(board, queue, obj_type, obj_param, par, max_tucks=required-1):
                            continue
                    elif (cat == 3 or dig_tuck or end_tuck or sweep_tuck) and solve_puzzle(
                            board, queue, obj_type, obj_param, par, straight=True):
                        continue
                    break
                else:
                    raise ValueError(f"No valid layout for {case}")
                if case == (11,1,0):
                    for bait in ((3,6,3),(4,7,1)):
                        controller_route(board,bait)
                        assert lock_capsule(board,queue[0],*bait)[1:] == (1,2)
                    assert lock_capsule(board,queue[0],*sol[0])[1:] == (2,4)
                if case in ((3,1,4), (11,1,0), (11,1,4)):
                    # No opening without a second wave can win at par.
                    for first in reachable_locks(board):
                        after, waves, _ = lock_capsule(board, queue[0], *first)
                        if waves < 2:
                            assert not solve_puzzle(after, queue[1:], obj_type, obj_param,
                                                    par-1), (case, first)
                # Keep the one-tap introduction. Its partner needs three inputs.
                intro = case == (11,0,4)
                if diff:
                    # Even a free descent through the entire queue should
                    # need extra shifts and turns as difficulty rises.
                    budget = diff if par == 1 else diff+1
                else:
                    budget = 0 if par == 1 else 2 if case == (11,0,5) else 1
                if cat == 0 and diff == 1 and var in (2,3,5):
                    budget = 3  # read the stack and commit to the outer columns
                if case == (4,2,0):
                    budget = 4
                    bridge = [sol[0], (4,5,0), (4,4,3)]
                    assert replay_solution(board,queue,bridge,obj_type,obj_param)[0]
                    mid = board
                    for pill, move in zip(queue,bridge):
                        controller_route(mid,move)
                        mid,_,_ = lock_capsule(mid,pill,*move)
                if case == (4,2,1):
                    budget = 6
                if case == (4,2,2):
                    budget = 9  # reverse, cross to the wall and stand upright
                if case in ((8,0,0), (12,0,3), (6,1,4), (6,1,5)):
                    # Count placement choices, ignoring flips of a double.
                    # Also check timed controller inputs for each branch.
                    wins = list(winning_routes(board,queue,obj_type,obj_param,par))
                    assert len({path[0] for path in wins}) >= 2, case
                    assert has_losing_clear(board,queue), case
                    assert not solve_puzzle(board,queue,OBJ_CLEAR_ALL,0,par-1), case
                    for path in wins:
                        current = board
                        for pill, move in zip(queue,path):
                            controller_route(current,move)
                            current,_,_ = lock_capsule(current,pill,*move)
                    after, waves, opened = lock_capsule(board,queue[0],*sol[0])
                if case == (8,0,0):
                    # The upright route chains twice, once on each cut.
                    assert any(lock_capsule(board,queue[0],*path[0])[1] >= 2 for path in wins)
                    assert (waves,opened) == (1,2)
                    assert lock_capsule(after,queue[1],*sol[1])[1:] == (2,3)
                    # The upright pin cut still earns the chain but
                    # leaves the entire raised blue row behind.
                    upright = (0,12,1)
                    controller_route(after,upright)
                    end, depth, lines = lock_capsule(after,queue[1],*upright)
                    assert (depth,lines,count_viruses(end)) == (2,2,3)
                    assert end[idx(12,2):idx(12,5)] == [germ(3)]*3
                if case == (12,0,3):
                    assert any(not path[0][2] & 1 for path in wins)
                    assert waves == 0 and lock_capsule(after,queue[1],*sol[1])[1:] == (3,3)
                if case == (1,1,2):
                    wins = list(winning_routes(board,queue,obj_type,obj_param,par))
                    assert wins == [sol], wins
                    after, waves, opened = lock_capsule(board,queue[0],*sol[0])
                    # Both flat finishes hit the line goal but strand yellow.
                    for flat in ((0,12,0), (1,12,2)):
                        controller_route(after,flat)
                        end, depth, lines = lock_capsule(after,queue[1],*flat)
                        assert (depth,lines,count_viruses(end)) == (2,2,1)
                        assert end[idx(15,0)] == germ(2)
                if case == (1,1,0):
                    budget = 5
                    for pose in reachable_locks(board):
                        post, _, _ = lock_capsule(board, queue[0], *pose)
                        if pose != sol[0]:
                            assert not solve_puzzle(post,queue[1:],obj_type,obj_param,1), pose
                        else:
                            assert lock_capsule(post,queue[1],*sol[1])[1:] == (2,2)
                shortcut = cheap_win(board, queue, par, obj_type, obj_param,
                                     budget, spawn_only=intro)
                assert not shortcut, (case, shortcut)
                # Record a route for optional coaching. The first four rotations
                # use one byte. The fifth gets a second byte. Each move adds its anchor cell
                # (left or bottom half) and a flag for an obstructed drop.
                assert par <= 5, case
                targets, cues = [], []
                current = board
                for pill, target in zip(queue, sol):
                    controller_route(current, target)
                    x, y, orientation = target
                    assert y or not orientation & 1, "coach needs both halves visible"
                    blocked = not is_straight_drop_reachable(current, *target)
                    targets.append(idx(y, x) | (0x80 if blocked else 0))
                    if blocked:
                        entry, row, suffix, prep = tuck_cue(current, tuck_target(current, pill, target))
                        if suffix not in endings:
                            endings.append(suffix)
                        if row != y:
                            assert row < y
                            cues.append(0xF0 + row)
                        if prep:
                            # Each tap contains its row and key. The final bit
                            # allows another route to share the same suffix.
                            if bytes(prep) not in approaches:
                                approaches.extend(prep)
                            cues.append(0xA0 + approaches.index(bytes(prep)))
                        cues.append(8*endings.index(suffix) + entry)
                    if cat == 8 and len(targets) == par:
                        verify_release(current, pill, target, var)
                    current, _, _ = lock_capsule(current, pill, *target)
                # Compare the final occupied cells, after adding clutter.
                # Neither palette swaps nor reflections count as new layouts.
                occupied = tuple(i for i, cell in enumerate(board) if cell)
                shape = min(occupied, tuple(sorted(i ^ 7 for i in occupied)))
                assert shape not in layouts, (case, layouts.get(shape))
                layouts[shape] = case
                if case in ((11,1,1), (11,1,3)):
                    assert has_losing_clear(board, queue), case
                    assert not solve_puzzle(board,queue,OBJ_CLEAR_ALL,0,par-1), case
                    assert not cheap_win(board,queue,par,obj_type,obj_param,3), case
                sig = (tuple(board), tuple(queue[:par]), obj_type)
                assert sig not in seen_boards, f"Duplicate puzzle sig cat={cat} diff={diff} var={var}"
                seen_boards.add(sig)
                cells = [(i, v) for i, v in enumerate(board) if v != 0]
                pid_idx = len(puzzles)
                puzzles.append({"id": pid_idx, "cat": cat, "diff": diff, "var": var, "par": par, "obj_type": obj_type, "obj_param": obj_param, "speed": speed, "queue": queue, "cells": cells, "targets": targets, "cues": cues})
                solutions.append({"id": pid_idx, "cat": cat, "diff": diff, "par": par, "obj_type": obj_type, "queue": queue, "solution": sol})
    os.makedirs("src", exist_ok=True)
    os.makedirs("test", exist_ok=True)
    # Share rules across groups of six. For a mixed group the high bit
    # of the goal identifies the first of six individual entries.
    rules = []
    for p in puzzles:
        assert 1 <= p["par"] <= 5 and p["obj_param"] <= 7 and p["speed"] <= 2
        assert p["obj_type"] < 128
        flags = p["par"] | (p["speed"] << 3) | (p["obj_param"] << 5)
        rules.append((flags, p["obj_type"]))
    assert len(rules) % 6 == 0
    groups, extra = [], []
    for i in range(0,len(rules),6):
        bucket = rules[i:i+6]
        if len(set(bucket)) == 1:
            groups.append(bucket[0])
        else:
            groups.append((0, 128 + len(rules)//6 + len(extra)))
            extra.extend(bucket)
    headers = groups + extra
    assert len(headers) <= 128
    assert len(endings) <= 20
    # Each instruction is a pose and up to three button names. Share
    # words across combinations, marking the final offset with bit 7.
    starts, tokens, words = [], [], bytearray()
    for ending in endings:
        starts.append(len(tokens))
        pose, keys = ending.split(" TAP ")
        for word in [pose+" TAP"] + [" "+key for key in keys.split()]:
            raw = word.encode("ascii") + b"\0"
            if raw not in words:
                words.extend(raw)
            tokens.append(words.index(raw))
        tokens[-1] |= 128
    assert len(tokens) <= 256 and len(words) <= 128
    cue_bytes = len(starts) + len(tokens) + len(words)
    share = bytearray((len(puzzles)+15)//16)
    for i in range(1, len(puzzles), 2):
        if shared_route(puzzles[i-1], puzzles[i], solutions):
            share[i//16] |= 1 << ((i//2) % 8)
    assert 0 < len(approaches) <= 80
    total_bytes = len(approaches) + len(CELL_PAIRS) + 2*len(headers) + cue_bytes
    out = [
        "; Auto-generated by tools/gen_puzzles.py — DO NOT EDIT BY HAND",
        f"; {len(puzzles)} verified puzzles ({len(puzzles)//18} categories x 3 difficulties x 6 each)",
        "",
        f"PUZ_COUNT = {len(puzzles)}",
        "PUZ_PER_BUCKET = 6",
        "",
        '.segment "BANK2_RO"',
        "",
        "puz_ends:",
        "  .byte " + ", ".join(map(str, starts)),
        "puz_steps:",
        "  .byte " + ", ".join(map(str, tokens)),
        "puz_words:",
        "  .byte " + ", ".join(map(str, words)),
        "puz_prep:",
        "  .byte " + ", ".join(map(str, approaches)),
        "puz_flags:",
        "  .byte " + ", ".join(str(flags) for flags,_ in headers),
        "puz_goals:",
        "  .byte " + ", ".join(str(goal) for _,goal in headers),
        "puz_pairs:",
        *["  .byte " + ", ".join(map(str,CELL_PAIRS[i:i+16])) for i in range(0,len(CELL_PAIRS),16)],
    ]
    # Fault Lines uses its own three uniform tiers.
    out[out.index("puz_flags:")+1] += ", 2, 11, 20"
    out[out.index("puz_goals:")+1] += ", 0, 0, 0"
    index_pos = len(out)
    lengths = []
    for p in puzzles:
        route = solutions[p["id"]]["solution"]
        rotations = sum(o << (2*i) for i, (_, _, o) in enumerate(route))
        q_bytes = pack_queue(p["queue"])
        _, tags = pack_cells(p["cells"])
        tags = p["cues"] + tags
        hdr = list(rotations.to_bytes(2 if p["par"] == 5 else 1, "little"))
        i = p["id"]
        if i % 2 and share[i//16] & (1 << ((i//2)%8)):
            hdr, q_bytes, packed = [], [], tags
            assert rec_size + len(tags) < 256
        else:
            if p["par"] == 2:
                # Four rotation bits fit above the third and final pill.
                q_bytes[-1] |= rotations << 4
                hdr = []
            packed = p["targets"] + tags
        rec_size = len(hdr) + len(q_bytes) + len(packed)
        assert rec_size < 256  # the 6502 indexes this record with Y
        lengths.append(rec_size)
        total_bytes += rec_size
        out.append(f"puz_rec_{p['id']}: ; cat={p['cat']} diff={p['diff']} par={p['par']} cells={len(p['cells'])} ({rec_size}B)")
        for part in (hdr, q_bytes):
            if part:
                out.append("  .byte " + ", ".join(f"${b:02X}" for b in part))
        for k in range(0, len(packed), 16):
            out.append("  .byte " + ", ".join(f"${b:02X}" for b in packed[k:k+16]))
    # Similar neighbors split close to the midpoint. Store the length
    # of each pair and a biased four-bit adjustment to the first record.
    # A set high bit means the second case borrows the first route.
    spans, splits = [], []
    assert len(lengths) % 4 == 0
    for i in range(0, len(lengths), 2):
        span = lengths[i] + lengths[i+1]
        split = lengths[i] - span//2 + 8
        assert span < 128 and 0 <= split < 16, (i, span, split)
        shared = share[i//16] >> (i//2 % 8) & 1
        spans.append(span | shared << 7)
        splits.append(split)
    packed_splits = [a | b << 4 for a,b in zip(splits[::2],splits[1::2])]
    out[index_pos:index_pos] = [
        '.segment "BANK3_RO"',
        "puz_spans:", "  .byte " + ", ".join(map(str, spans)),
        "puz_splits:", "  .byte " + ", ".join(map(str, packed_splits)), ""]
    total_bytes += len(spans) + len(packed_splits)
    out.append("puz_records_end:")
    with open("src/puzzle_data.inc", "w") as f:
        f.write("\n".join(out) + "\n")
    with open("test/puzzle_solutions.json", "w") as f:
        json.dump(solutions, f, indent=2)
    print(f"OK generated {len(puzzles)} verified puzzles -> src/puzzle_data.inc ({total_bytes} bytes across BANK2_RO and BANK3_RO)")
    print(f"OK wrote test/puzzle_solutions.json ({len(solutions)} solutions)")

if __name__ == "__main__":
    main()
