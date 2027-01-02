#!/usr/bin/env python3
"""Automated emulator test for Case Files (Puzzle Mode, Bank 2).
Verifies:
  1. Menu -> PUZZLE -> Case Files Selector (categories, difficulties, Random, Daily Dose)
  2. Solving puzzles across all 14 categories using verified solutions from test/puzzle_solutions.json
     (including 2-move combo, 2x gravity chain, lateral tuck under overhang, neck escape)
  3. Out-of-moves fail detection, streak reset, and SELECT instant retry
  4. SRAM persistence of solved flags, SV_PUZ_SOLVED, and SV_PUZ_BEST_STR across reset
  5. Board density: two-drop Easy can be busy, Medium is denser on average,
     Hard is a busy bottle; busy Hard puzzles still solve cleanly in the emulator
  6. Every one of the 252 records is re-verified offline by tools/gen_puzzles.py physics
"""
import json, os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_A, BTN_B, BTN_SEL, BTN_START = 0x80, 0x40, 0x20, 0x10
BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 0x08, 0x04, 0x02, 0x01

from pathlib import Path
ROBOT_FRAMES = [tuple(map(int, line.split()))
                for line in Path("src/robot_frames.txt").read_text().splitlines()]


def timed_grade(r, grade=5):
    ticks = r.r("gframe") + 256*r.r("gframe", 1)
    robot = ROBOT_FRAMES[r.nes[0x7815]][bool(r.nes[0xC6])]
    return grade + int(grade == 5 and ticks*9 <= 10*robot)


def to_menu(r):
    r.step(0, 40)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=10)
    assert r.r("mode") == 1
    r.step(0, 4)

def active_slot_base(r):
    return 0x6C00 if r.nes[0x7801] == 1 else 0x6000

def steer_and_drop(r, target_x, target_o, tuck_entry_x=None, tuck_row=15, *, max_frames=900, stop_at_lock=False):
    """Steer P1 capsule to (target_x, target_o). If tuck_entry_x is set, drop in tuck_entry_x
    until the requested row and then slide laterally into target_x."""
    for _ in range(120):
        if r.r("mode") != 2:
            return
        if r.r("P1::state") == 1 and r.r("P1::throw_t") == 0:
            break
        r.step(0)
    assert r.r("P1::state") == 1
    for f in range(max_frames):
        if r.r("mode") != 2:
            return
        st = r.r("P1::state")
        if st != 1:
            if stop_at_lock:
                return
            r.step(0)
            if r.r("mode") != 2 or r.r("P1::state") == 0:
                return
            continue
        px = r.r("P1::px")
        py = r.r("P1::py")
        po = r.r("P1::po")
        want_x = tuck_entry_x if (tuck_entry_x is not None and py < tuck_row) else target_x
        btn = 0
        if po != target_o:
            if f % 2 == 0:
                btn = BTN_A
        elif px > want_x:
            if f % 2 == 0:
                btn = BTN_LEFT
        elif px < want_x:
            if f % 2 == 0:
                btn = BTN_RIGHT
        else:
            btn = BTN_DOWN
        r.step(btn)
    for _ in range(120):
        if r.r("mode") != 2 or r.r("P1::state") == 0:
            return
        r.step(0)

def puzzle_records():
    """Parse src/puzzle_data.inc into {id: {...}}."""
    import re
    # Rebuild the symbol expansions independently from the emitted table.
    source = open("src/puzzle_data.inc").read()
    def table(label):
        line = source.split(label+":")[1].splitlines()[1]
        return [int(x) for x in re.findall(r"\d+", line)]
    flags, goals = table("puz_flags"), table("puz_goals")
    assert len(flags) == len(goals)
    spans, splits = table("puz_spans"), table("puz_splits")
    words = bytes(table("puz_words"))
    steps = table("puz_steps")
    approach = table("puz_prep")
    endings = []
    for start in table("puz_ends"):
        text = b""
        for token in steps[start:]:
            text += words[token & 127:].split(b"\0",1)[0]
            if token & 128:
                break
        endings.append(text)
    pairs = source.split("puz_pairs:")[1].split(".segment")[0]
    numbers = [int(x) for x in re.findall(r"\d+", pairs)]
    assert len(numbers) == 256
    symbols = [bytes([i]) for i in range(128)]
    for a,b in zip(numbers[::2],numbers[1::2]):
        symbols.append(symbols[a]+symbols[b])
    recs = {}
    cur = None
    for line in open("src/puzzle_data.inc"):
        m = re.search(r"puz_rec_(\d+): ; cat=(\d+) diff=(\d+) par=(\d+)", line)
        if m:
            cur = int(m.group(1))
            recs[cur] = {"cat": int(m.group(2)), "diff": int(m.group(3)), "par": int(m.group(4)), "bytes": []}
            continue
        if cur is not None and line.strip().startswith(".byte"):
            recs[cur]["bytes"] += [int(x, 16) for x in re.findall(r"\$([0-9A-Fa-f]{2})", line)]
    # Verify each split against the actual emitted record boundaries,
    # independent of the cart's pointer walk and sharing logic.
    assert len(recs) == 2*len(spans) == 4*len(splits)
    for i, span in enumerate(spans):
        first, second = (len(recs[j]["bytes"]) for j in (2*i, 2*i+1))
        assert first + second == span & 127
        bias = (splits[i//2] >> (4*(i%2))) & 15
        assert first == (first+second)//2 + bias - 8, i
    for pid, rec in recs.items():
        rec["endings"] = endings
        bs = rec["bytes"]
        group, sub = divmod(pid, 6)
        assert divmod(group,3) == (rec["cat"],rec["diff"])
        if goals[group] >= 128:
            group = goals[group] - 128 + sub
        assert flags[group] & 7 == rec["par"]
        rec["speed"] = (flags[group] >> 3) & 3
        rec["obj"] = goals[group]
        rec["obj_param"] = flags[group] >> 5
        n = rec["par"]
        if pid % 2 and spans[pid//2] & 128:
            previous = recs[pid-1]
            assert previous["par"] == n
            cycle = (1, 2, 0)
            rec["queue"] = [3*cycle[p//3]+cycle[p%3] for p in previous["queue"]]
            rec["turns"] = 0
            rec["targets"] = []
            for step, pos in enumerate(previous["targets"]):
                orientation = previous["turns"] >> (2*step) & 3
                rec["turns"] |= (2,1,0,3)[orientation] << (2*step)
                row, x = divmod(pos, 8)
                rec["targets"].append(row*8 + (7 if orientation % 2 else 6) - x)
            vals = bs
        else:
            offset = 0 if n == 2 else (n+3)//4
            rec["turns"] = bs[1] >> 4 if n == 2 else int.from_bytes(bs[:offset], "little")
            start = offset + (n+2)//2
            rec["queue"] = [(bs[offset+i//2] >> (4*(i%2))) & 15 for i in range(n+1)]
            rec["targets"] = bs[start:start+n]
            vals = bs[start+n:]
        assert all(pill < 9 for pill in rec["queue"])
        # Each blocked target consumes one instruction, with an optional
        # pre-landing row. Adjacent shared records carry independent cues.
        rec["approaches"] = []
        for target in rec["targets"]:
            prep = []
            rec["approaches"].append(prep)
            if target & 128:
                if vals[0] >= 240:
                    assert vals[0]-240 < (target & 127)//8
                    vals = vals[1:]
                if vals[0] >= 160:
                    for token in approach[vals[0]-160:]:
                        row = ((token & 127) >> 2)-1
                        assert 0 <= row < (target & 127)//8
                        prep.append((row,"LRAB"[token & 3]))
                        if token & 128:
                            break
                    else:
                        raise AssertionError(("unterminated approach",pid))
                    vals = vals[1:]
                assert vals[0] < 160
                vals = vals[1:]
        # Decode in column order and convert back to row-major RAM.
        cells = {}
        assert vals and len(bs) < 256
        rec["stream"] = vals
        expanded = b"".join(symbols[k] for k in vals)
        assert len(expanded) <= 128
        stream = iter(expanded)
        cursor = 0
        for token in stream:
            if token < 48:
                code, gap = divmod(token, 8)
            elif token >= 120:
                assert token < 126
                code, gap = token-120, 8
            else:
                pair, position = divmod(token-48, 4)
                code, gap = pair+6, (0, 1, 6, 2 if pair < 9 else 7)[position]
            if gap in (4, 5, 7, 8):
                index = ((cursor+15)//16)*16 + {4: 16, 5: 1, 7: 0, 8: 32}[gap]
            else:
                index = next(stream) if gap == 6 else cursor+gap
            assert cursor <= index < 128
            x,height = divmod(index,16)
            pos = (15-height)*8+x
            assert pos not in cells
            if code < 6:
                cells[pos] = (1,2,3,5,6,7)[code]
            else:
                assert code < 24
                vertical, pair = divmod(code - 6, 9)
                partner = pos + (-8 if vertical else 1)
                assert 0 <= partner < 128 and partner not in cells
                assert vertical or pos//8 == partner//8
                cells[pos] = (0x11 if vertical else 0x41) + pair//3
                cells[partner] = (0x21 if vertical else 0x31) + pair%3
            cursor = index+1
        rec["cells"] = sorted(cells.items())
    return recs

# Other plans besides the coach's. The number is the count of matching
# initial locks. Keep these choices available without forbidding new ones.
OTHER_PLANS = {
    118: [(0, [(5,11,0),(2,11,0),(1,9,1)]),
          (1, [(5,11,1),(6,12,1),(1,9,1)])],
    119: [(0, [(1,11,2),(4,11,0),(6,9,1)]),
          (1, [(2,11,1),(0,12,0),(6,9,1)]),
          (0, [(1,11,2),(0,12,0),(6,9,1)])],
    144: [(0, [(6,11,3),(0,12,0)])],
    219: [(0, [(3,14,2),(4,13,3)]),
          (1, [(4,14,1),(3,12,2)])],
}


def verify_all_puzzles_offline(recs, sols):
    sys.path.insert(0, "tools")
    import gen_puzzles as gp
    # One row above the floor, links can use skip-one even though
    # their four position codes have no floor-plus-one abbreviation.
    assert gp.pack_cells([(112, 0x41), (113, 0x31)]) == (1, [49])
    assert gp.pack_cells([(112, 0x11), (104, 0x21)]) == (1, [85])
    # The last link code differs by axis. For a horizontal red pair
    # it skips two cells, while a vertical pair starts a fresh column.
    assert gp.pack_cells([(104,0x41),(105,0x31)]) == (1,[51])
    assert gp.pack_cells([(120,1),(121,0x11),(113,0x21)])[1] == [7,87]
    # The first anchor may skip two empty columns. A later skip
    # starts from the next floor, not the previous occupied column.
    for tag, value in enumerate((1,2,3,5,6,7)):
        assert gp.pack_cells([(122,value)]) == (1, [120+tag])
    assert gp.pack_cells([(120,5),(123,7)]) == (2, [31,125])
    layouts = set()
    for pid, rec in recs.items():
        board = [0] * 128
        for ci, cv in rec["cells"]:
            board[ci] = cv
        # Training uses the generator dictionary at build time. A stale
        # puzzle include would make both modes decode through a different table.
        assert gp.pack_cells(rec["cells"])[1] == rec["stream"], pid
        assert gp.is_board_clean(board), f"puzzle {pid} starts unsettled"
        sol = [tuple(m) for m in sols[pid]["solution"]]
        ok, _, _, _, _ = gp.replay_solution(board, rec["queue"], sol, rec["obj"], rec["obj_param"])
        assert len(sol) == rec["par"]
        # Audit the ROM's hint bytes against the independent route file.
        current = board
        pulse = []
        for step, (x, y, orientation) in enumerate(sol):
            anchor = rec["targets"][step]
            assert anchor & 127 == y*8+x, (pid, step)
            assert rec["turns"] >> (step*2) & 3 == orientation, (pid, step)
            assert bool(anchor & 128) != gp.is_straight_drop_reachable(
                current, x, y, orientation), (pid, step)
            if pid == 52:
                # Reject shortcuts including alternate tucks. The two reds
                # are interchangeable, so compare their occupied cells.
                assert anchor & 128
                assert rec["obj"] == gp.OBJ_CHAIN_2X and rec["obj_param"] == 4
                pill = rec["queue"][step]
                intended = gp.place_capsule(current, pill, x, y, orientation)
                for other in gp.reachable_locks(current):
                    if gp.place_capsule(current, pill, *other) == intended:
                        continue
                    post, depth, hits = gp.lock_capsule(current, pill, *other)
                    assert not gp.check_objective(post, depth, hits, rec["obj"], 4)
                    if step < 2 and gp.count_viruses(post):
                        assert depth < 4
                        assert not gp.solve_puzzle(post, rec["queue"][step+1:],
                                                   rec["obj"], 4, 2-step), (step, other)
            current, waves, lines = gp.lock_capsule(current, rec["queue"][step], x, y, orientation)
            if pid == 101:
                assert (waves, lines, gp.count_viruses(current)) == [(1,1,5),(1,2,2),(1,2,0)][step]
                if not step:
                    assert current[12*8+3] == 3 and not current[11*8+3]
            if pid == 52:
                assert (waves, lines) == [(1,1),(0,0),(4,4)][step]
            if pid in (29,31,33) and not step:
                # Check all openings and finishes, including tucked locks.
                # Case 30 allows two finishes after the same setup.
                wins = []
                for first in gp.reachable_locks(board):
                    mid, w, l = gp.lock_capsule(board, rec["queue"][0], *first)
                    for last in gp.reachable_locks(mid):
                        end, depth, hits = gp.lock_capsule(mid, rec["queue"][1], *last)
                        if not gp.count_viruses(end):
                            wins.append((first, last, w, l, depth, hits))
                if pid == 29:
                    assert current[108:110] == [0x43, 0x32] and not current[116]
                    assert {(m[0], m[4], m[5]) for m in wins if m[5] >= 2} == {(sol[0],3,4)}
                elif pid == 31:
                    assert wins == [((2,9,0), (2,12,2), 1,1,1,3)], wins
                else:
                    assert board[86:88] == [0x43,0x32] and current[110] == 3
                    assert wins == [((7,9,3), (5,12,2), 2,2,1,2)], wins
            if pid == 32:
                assert (waves, lines) == (2, 2)
            if pid == 106:
                assert (waves, lines) == (1, (2,1,2,2)[step])
                assert bool(anchor & 128) == (step == 3)
            if 211 <= pid <= 215 and step in (2,3):
                assert orientation & 1 and (waves, lines) == (1, 3), (pid, step)
            if pid in (18,19,20,21,23,34,35):
                expected = {18:((2,2),(1,1)), 19:((1,1),(1,2)), 20:((2,2),(1,1)),
                            21:((0,0),(2,3)), 23:((0,0),(3,3)),
                            34:((1,1),(1,2)), 35:((1,1),(1,2))}
                assert (waves,lines) == expected[pid][step], (pid,step,waves,lines)
            if rec["cat"] == 13:
                assert bool(waves) == (step == rec["par"]-1), (pid, step, waves)
            if rec["cat"] == 10:
                pulse.append(waves)
            if rec["cat"] == 9:
                assert waves >= 2, (pid, step)
        if pulse:
            assert sorted(pulse) == sorted(1+j%2 for j in range(rec["par"]))
        if pid in (18,19,20,21,23,34,35):
            # Count distinct placements, allowing either rotation of a
            # double. A scoring decoy must lose even with perfect follow-up.
            wins, traps = set(), set()
            first, second = rec["queue"][:2]
            for move in gp.reachable_locks(board):
                post, hit, _ = gp.lock_capsule(board, first, *move)
                assert gp.count_viruses(post)
                if any(not gp.count_viruses(gp.lock_capsule(post,second,*end)[0])
                       for end in gp.reachable_locks(post)):
                    wins.add(move[:2])
                elif hit:
                    traps.add(move)
            assert wins == {sol[0][:2]} and traps, (pid,wins,traps)
        if pid in (2,3,4,72,74,76):
            assert gp.count_viruses(board) == 2 and lines == 2
            assert waves == (1 if pid in (3,72) else 2)
        if pid in (74,76):
            wins = []
            for pose in gp.reachable_locks(board):
                end, w, l = gp.lock_capsule(board, rec["queue"][0], *pose)
                if not gp.count_viruses(end):
                    wins.append(pose)
            assert wins == sol, (pid, wins)
        if rec["diff"] and rec["cat"] in (0,4):
            assert len(rec["cells"]) >= (24 if rec["cat"] == 0 else 38)
            assert rec["par"] == (1 if rec["cat"] == 0 else 1 + rec["diff"])
            # Try every other opening on the decoded ROM board. A partial
            # germ clear must be possible and the only winning cell is the
            # recorded one (both rotations can work on the same cell).
            bait = False
            for move in gp.reachable_locks(board):
                post, waves, lines = gp.lock_capsule(board, rec["queue"][0], *move)
                left = gp.count_viruses(post)
                if rec["cat"] == 4:
                    assert left, pid
                    wins = gp.solve_puzzle(post, rec["queue"][1:], gp.OBJ_NECK_CLR, 0, rec["par"] - 1)
                else:
                    wins = not left
                if wins:
                    assert move[:2] == sol[0][:2] and lines >= 2, (pid,move)
                    if rec["cat"] == 4:
                        assert move[:2] == (3,2) and not any(post[27:29])
                    else:
                        if rec["diff"] == 2:
                            assert waves >= 3, (pid, move)
                        elif pid % 6 < 4:
                            assert waves >= 2, pid
                        if pid % 6 >= 4:
                            assert not gp.is_straight_drop_reachable(board,*move)
                elif 0 < left < gp.count_viruses(board):
                    bait = True
            assert bait, pid
            if pid == 86:
                # Compare the adjacent two-stack clears. Only the smaller
                # score leaves a winning finish, even allowing tucks.
                post, _, _ = gp.lock_capsule(board, rec["queue"][0], *sol[0])
                for x in (5,6):
                    move = (x,6,0)
                    assert move in gp.reachable_locks(post)
                    end, _, lines = gp.lock_capsule(post, rec["queue"][1], *move)
                    assert lines == (3 if x == 5 else 2)
                    win = gp.solve_puzzle(end, rec["queue"][2:], gp.OBJ_NECK_CLR, 0, 1)
                    assert win == (None if x == 5 else [(7,9,1)])
            if pid in (79, 88, 89):
                assert rec["targets"][-1] & 128
                assert not gp.solve_puzzle(board, rec["queue"], rec["obj"], 0, rec["par"],
                                           straight=True), pid
        if rec["diff"] == 1 and rec["cat"] in (1,2,3):
            # Test the actual encoded board. Find a legal opening clear
            # whose *best* second move still leaves at least one germ.
            assert rec["par"] == 2 and len(rec["cells"]) >= 24, pid
            first, second = rec["queue"][:2]
            for move in gp.reachable_locks(board):
                post, hit, _ = gp.lock_capsule(board, first, *move)
                if not hit or not gp.count_viruses(post):
                    continue
                replies = gp.reachable_locks(post)
                if replies and all(gp.count_viruses(gp.lock_capsule(post, second, *m)[0])
                                   for m in replies):
                    gp.controller_route(board, move)
                    break
            else:
                raise AssertionError(f"No losing opening clear on {pid}")
            post, hit, _ = gp.lock_capsule(board, first, *sol[0])
            if rec["cat"] == 3:
                assert hit and rec["targets"][1] & 128
                assert not gp.solve_puzzle(board, rec["queue"], gp.OBJ_CLEAR_ALL,
                                           0, 2, straight=True), pid
            else:
                assert not hit and gp.count_viruses(post) == gp.count_viruses(board)
                assert not gp.solve_puzzle(board, rec["queue"], gp.OBJ_CLEAR_ALL, 0, 1)
        # Compare the decoded silhouettes across all categories and tiers.
        rows = tuple(bytes(bool(c) for c in board[i:i+8]) for i in range(0,128,8))
        assert rows not in layouts and tuple(row[::-1] for row in rows) not in layouts, pid
        layouts.add(rows)
        if pid in (114,115):
            paths = gp.winning_routes(board,rec["queue"],gp.OBJ_CHAIN_2X,4,3)
            assert {(0,0),(1,1)} <= {tuple(o%2 for x,y,o in route[:2]) for route in paths}
        if pid in OTHER_PLANS:
            paths = list(gp.winning_routes(board,rec["queue"],rec["obj"],rec["obj_param"],rec["par"]))
            assert len({path[0] for path in paths}) >= 2, (pid,paths)
            for _,route in OTHER_PLANS[pid]:
                assert route in paths and route != sol, (pid,route)
            if pid in (118,119):
                assert len({path[1][0] for path in paths}) >= 2
            assert gp.has_losing_clear(board,rec["queue"])
        if rec["diff"] == 0:
            if pid in (145,147,149):
                opening = gp.lock_capsule(board,rec["queue"][0],*sol[0])
                expected = (1,1,2,3) if pid == 147 else (2,2,2,2)
                assert (*opening[1:],waves,lines) == expected, pid
                # Count every winning finish from the prepared board.
                # The bridge has two usable ends, the slide only one.
                finishes = []
                for move in gp.reachable_locks(opening[0]):
                    final,w,_ = gp.lock_capsule(opening[0],rec["queue"][1],*move)
                    if not gp.count_viruses(final) and max(opening[1],w) >= 2:
                        finishes.append(move)
                assert len(finishes) == (1 if pid == 149 else 2), (pid,finishes)
            if pid in (127,129,131):
                # Both sends are necessary. Check that even the triple
                # cascade cannot replace the second attack.
                wins = []
                for first in gp.reachable_locks(board):
                    after,w,l = gp.lock_capsule(board,rec["queue"][0],*first)
                    if l < 2:
                        continue
                    for last in gp.reachable_locks(after):
                        final,w2,l2 = gp.lock_capsule(after,rec["queue"][1],*last)
                        if l2 >= 2 and not gp.count_viruses(final):
                            wins.append(([first,last],w,w2))
                assert wins == [(sol, *{127:(1,2),129:(3,1),131:(2,1)}[pid])], (pid,wins)
            if pid in (109,111,113):
                assert (waves,lines) == (3,3), pid
                # The doubles may turn either way, but a different
                # opening column cannot leave a winning chain.
                for move in gp.reachable_locks(board):
                    if move[0] == sol[0][0]:
                        continue
                    post,w,_ = gp.lock_capsule(board,rec["queue"][0],*move)
                    assert w < 3 and not gp.solve_puzzle(
                        post,rec["queue"][1:],gp.OBJ_CHAIN_2X,3,1), (pid,move)
            if pid in (90,92,94):
                # Both wall stacks clear together, leaving the real
                # cap in place. No second placement can then win.
                wall = (0 if pid == 94 else 6,12,0)
                assert wall in gp.reachable_locks(board)
                mid, w, hits = gp.lock_capsule(board, rec["queue"][0], *wall)
                assert (w,hits) == (1,2)
                assert not gp.solve_puzzle(mid, rec["queue"][1:], rec["obj"], 0, 1)
                if pid == 92:
                    assert not gp.solve_puzzle(board, rec["queue"], rec["obj"], 0, 2, straight=True)
                else:
                    # The released half falls either one or two rows.
                    mid, _, _ = gp.lock_capsule(board, rec["queue"][0], *sol[0])
                    if pid == 90:
                        assert board[115] == 0x31 and mid[123] == 1 and not mid[115]
                    else:
                        assert board[93] == 0x33 and mid[109] == 3 and not mid[93]
            if pid in (91,93,95):
                assert gp.has_losing_clear(board, rec["queue"]), pid
                first = gp.lock_capsule(board, rec["queue"][0], *sol[0])
                assert (first[2], lines) == {91:(1,2), 93:(2,1), 95:(2,2)}[pid]
                if pid == 93:
                    assert not gp.solve_puzzle(board,rec["queue"],rec["obj"],0,2,straight=True)
                if pid == 95:
                    # A vertical opener can also collapse the two lids
                    # one after another. Both drops then chain.
                    alt = board
                    for pill, lock in zip(rec["queue"], [(3,9,1), (2,9,3)]):
                        assert lock in gp.reachable_locks(alt)
                        alt, w, l = gp.lock_capsule(alt,pill,*lock)
                        assert (w,l) == (2,2)
                    assert not gp.count_viruses(alt)
            if pid in (235,237,239):
                assert gp.has_losing_clear(board, rec["queue"])
                assert (waves, lines) == ((3,3) if pid == 237 else (1,2))
                if pid == 239:
                    assert sol[0][1] == 14 and sol[0][2] & 1
            if pid in (217,219,221):
                assert gp.has_losing_clear(board, rec["queue"])
                assert lines == 3 and waves == (3 if pid == 219 else 1)
                if pid != 221:
                    _, first_waves, _ = gp.lock_capsule(board, rec["queue"][0], *sol[0])
                    assert not first_waves
            if pid in (5,77):
                assert sol[0][2] & 1 and waves == 1 and lines == 2
            if pid in (22,40,41,75):
                assert waves == 2 and lines == 2, pid
            if pid == 22:
                _, first_waves, _ = gp.lock_capsule(board, rec["queue"][0], *sol[0])
                assert not first_waves and gp.has_losing_clear(board, rec["queue"])
        if rec["cat"] == 3 and rec["diff"] == 0:
            winners = {move[:2] for move in gp.reachable_locks(board)
                       if not gp.count_viruses(gp.lock_capsule(board, rec["queue"][0], *move)[0])}
            assert winners == {sol[0][:2]}, (pid, winners)
            assert not gp.solve_puzzle(board, rec["queue"], gp.OBJ_CLEAR_ALL, 0, 1,
                                       straight=True), pid
            if pid == 57:
                assert sol[0][2] & 1 and waves == 1 and lines == 2
            if pid == 59:
                assert waves == 2 and lines == 2
        if rec["cat"] == 3 and rec["diff"] == 2:
            # The second and third entries must land a row above
            # the previous one, including after debris settles.
            required = 3 if pid >= 70 else 2
            assert all(a & 128 for a in rec["targets"][-required:]), pid
            steps = sol[-required:]
            for (x,y,_),(nx,ny,_) in zip(steps,steps[1:]):
                assert x == nx and ny == y-1, pid
            assert not gp.solve_puzzle(board, rec["queue"], gp.OBJ_CLEAR_ALL, 0,
                                       rec["par"], max_tucks=required-1), pid
        if rec["cat"] == 13:
            assert rec["obj"] == gp.OBJ_HOLD and rec["par"] == rec["diff"]+2
            if pid in (247,249,251):
                assert all(tag & 128 for tag in rec["targets"][:2]), pid
                assert (waves,lines) == {247:(2,3), 249:(1,3), 251:(2,4)}[pid]
                assert gp.count_viruses(board) >= {247:4,249:7,251:9}[pid]
            if pid % 6 >= 4 or pid in (247,249):
                assert rec["targets"][0] & 128
                assert not gp.solve_puzzle(board, rec["queue"], gp.OBJ_HOLD, 1,
                                           rec["par"], max_tucks=1 if pid in (247,249,251) else 0), pid
        if rec["cat"] == 12:
            assert rec["obj"] == gp.OBJ_COMBO_2L and rec["obj_param"] == 3
            assert rec["par"] == rec["diff"]+2
            if pid % 6 >= 4:
                assert sol[-1][2] & 1 and rec["targets"][-1] & 128
                assert not gp.solve_puzzle(board, rec["queue"], rec["obj"], 3,
                                           rec["par"], straight=True), pid
        if rec["cat"] == 11:
            assert rec["obj"] == gp.OBJ_EMPTY and not any(current), pid
            assert rec["par"] == (2,3,5)[rec["diff"]], pid
            if rec["diff"] < 2 and pid % 6 >= 4:
                assert not gp.solve_puzzle(board, rec["queue"], gp.OBJ_EMPTY, 0,
                                           rec["par"], straight=True), pid
        if rec["cat"] in (9,10):
            goal = gp.OBJ_RELAY if rec["cat"] == 9 else gp.OBJ_PULSE
            assert rec["obj"] == goal and rec["obj_param"] == rec["par"]
            assert rec["par"] == (2,3,5)[rec["diff"]], pid
            if pid % 6 >= 4:
                assert not gp.solve_puzzle(board, rec["queue"], rec["obj"], rec["par"],
                                           rec["par"], straight=True), pid
        if rec["cat"] == 8:
            assert rec["par"] == rec["diff"] + 2, pid
            assert rec["obj"] == gp.OBJ_CHAIN_2X and rec["obj_param"] == 2, pid
            assert any(v >> 4 == 4 and not (board[i+8] and board[i+9])
                       for i, v in enumerate(board[:120])), pid
            if pid % 6 >= 4:
                assert not gp.solve_puzzle(board, rec["queue"], rec["obj"], 2,
                                           rec["par"], straight=True), pid
        if rec["cat"] == 7:
            assert rec["par"] == rec["diff"] + 2, pid
            assert rec["obj"] == gp.OBJ_SEND and rec["obj_param"] == rec["par"], pid
            if pid % 6 >= 4:
                assert not gp.solve_puzzle(board, rec["queue"], gp.OBJ_SEND, rec["par"],
                                           rec["par"], straight=True), pid
        if rec["cat"] == 6:
            assert rec["par"] == rec["diff"] + 2, pid
            assert rec["obj"] == gp.OBJ_CHAIN_2X and rec["obj_param"] == 3 + rec["diff"], pid
            if rec["diff"] == 1:
                assert len(rec["cells"]) >= 30, pid
        if pid == 106:
            assert not gp.solve_puzzle(board, rec["queue"], rec["obj"],
                                       rec["obj_param"], rec["par"], straight=True)
        if rec["diff"]:
            budget = rec["diff"] + int(rec["par"] > 1)
            if pid in (8,9,11):
                budget = 3
            assert not gp.cheap_win(board, rec["queue"], rec["par"], rec["obj"],
                                    rec["obj_param"], budget), pid
        if rec["cat"] == 5:
            assert rec["par"] == rec["diff"] + 2, pid
        if rec["diff"] == 2 and rec["cat"] >= 2:
            assert rec["par"] >= 3, pid
        if rec["diff"] == 2 and rec["cat"] == 2:
            assert rec["obj"] == gp.OBJ_CHAIN_2X and rec["obj_param"] >= 3, pid
        assert ok, f"puzzle {pid} recorded solution no longer works"
        if rec["par"] >= 2:
            short_goal = gp.OBJ_CLEAR_ALL if rec["cat"] in (4, 7, 8, 12, 13) else rec["obj"]
            assert gp.solve_puzzle(board, rec["queue"], short_goal, rec["obj_param"], rec["par"] - 1) is None, f"puzzle {pid} has a shortcut"
    assert len(layouts) == 252
    print("OK  All 252 puzzle records re-verified offline (solution intact, no shortcut, solvable within par)")

def direct_keys(pill, move):
    import gen_puzzles as gp
    x, y, rotation = move
    if rotation == 2 and gp.PILL_A[pill] == gp.PILL_B[pill]:
        rotation = 0
    turns = ("", "B", "AA", "A")[rotation]
    return (x,y,rotation), turns + ("L" if x < 3 else "R") * abs(x-3)


def play_route(r, board, target, keys=None):
    import gen_puzzles as gp
    taps = (list(gp.controller_route(board, target)) if keys is None else
            [(0, key) for key in keys])
    last_row = taps[-1][0] if taps else None
    landing = []
    buttons = dict(A=BTN_A, B=BTN_B, L=BTN_LEFT, R=BTN_RIGHT)
    for _ in range(240):
        if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
            break
        r.step(0)
    else:
        raise AssertionError("capsule never arrived")
    if r.nes[0x7819] in (gp.OBJ_EMPTY, gp.OBJ_HOLD):
        from preset_status import rows
        left = r.nes[0x7818] - r.nes[0x7817]
        goal = "CLEAR NOW" if left == 1 else "NO CLEARS"
        if r.nes[0x7819] == gp.OBJ_EMPTY:
            goal = f"CELLS  {sum(map(bool,board)):02}"
        assert rows(r) == (f"LEFT    {left}",goal), (r.nes[0x7815],rows(r))
    for _ in range(120):
        if r.r("P1::state") != 1:
            break
        pos = tuple(r.r("P1::" + key) for key in ("px", "py", "po"))
        if taps and pos[1] >= taps[0][0]:
            y, key = taps.pop(0)
            assert pos[1] == y, (target, pos, key)
            if y == last_row:
                landing.append((pos, key))
            r.press(buttons[key], hold=1, gap=1)
        else:
            r.step(BTN_DOWN)
    else:
        raise AssertionError("soft drop never locked")
    assert not taps and pos == target, (target, pos, taps)
    for _ in range(1200):
        if r.r("mode") == 3 or r.r("P1::state") == 0:
            return landing
        r.step(0)
    raise AssertionError("lock never resolved")


CUE_BUTTONS = bytes.maketrans(b"LRAB", bytes((0x9C, 0x9D, 0x9E, 0x9F)))


def cue_tiles(text):
    """Map button tokens only. Keep the R in R13 and A in TAP intact."""
    def token(word):
        if b":" in word:
            row, keys = word.split(b":")
            return row + b":" + keys.translate(CUE_BUTTONS)
        if word in (b"L", b"R", b"A", b"B", b"LEFT", b"RIGHT"):
            return word[:1].translate(CUE_BUTTONS)
        return word
    return b" ".join(map(token, text.split()))


def cue_line(taps, target):
    """Describe the actual pose just before the last group of taps."""
    (x,y,o),_ = taps[0]
    start = f"FROM {x+1}" if y == target[1] else f"C{x+1} R{y+1:02}"
    turn = ("FLAT", "B", "A A", "A")[o]
    keys = [key for _,key in taps]
    words = " ".join({"L":"LEFT","R":"RIGHT"}.get(key,key) for key in keys)
    prefix = f"{start} {turn} TAP "
    if len(prefix + words) > 25:
        words = " ".join(keys)
    return (prefix + words).encode()


def solve_active(r, pid, rec, solution, *, expect_pass=True, matched=None):
    import gen_puzzles as gp
    for _ in range(60):
        if r.r("mode") == 2:
            break
        r.step(0)
    assert r.nes[0x7815] == pid and r.r("mode") == 2, (pid,r.r("mode"),r.ram(0x7810,32))
    board = [0]*128
    for ci, cv in rec["cells"]:
        board[ci] = cv
    # Verify the cartridge reconstructed the entire coaching route,
    # including tucked anchors, preview pill and fifth orientation.
    par = rec["par"]
    assert r.ram(0x311, 127) == rec["queue"] + [rec["queue"][-1]] * (126-par), pid
    assert r.ram(0xA9, par) == rec["targets"], pid
    assert list(map(bool,r.ram(0xE1,par))) == list(map(bool,rec["approaches"])), pid
    rotation_bits = r.nes[0x784C] | r.nes[0x7848] << 8
    assert rotation_bits & ((1 << (2*par))-1) == rec["turns"], pid
    assert r.r("P1::speed") == rec["speed"]
    assert r.ram(0x7818, 3) == [rec["par"], rec["obj"], rec["obj_param"]]
    for index, (pill, move) in enumerate(zip(rec["queue"], solution["solution"])):
        assert r.ram(0x0400, 128) == board, (pid, move)
        assert r.nes[0x7826] == sum(map(bool,board)), (pid,move)
        target = tuple(move)
        if expect_pass and matched is None and rec["targets"][index] & 128:
            target = gp.tuck_target(board, pill, target)
            if pid == 203 and index == 0:
                # Enter upright and turn under the linked roof.
                assert gp.controller_route(board,target) == ((14,"A"),(14,"R"),(15,"A"))
            if pid == 185 and index == 0:
                # The second turn must wait until the pair clears the lip.
                assert gp.controller_route(board,target) == ((13,"A"),(15,"A"))
            if (pid+1,index+1) in {(52,1),(66,2),(198,5),(210,2)}:
                # Same-color pairs can arrive unturned even when the
                # reflected header encodes a half turn.
                keys = "".join(k for _,k in gp.controller_route(board,target))
                assert keys == ("LL" if pid == 51 else "R"), (pid,index,keys)
        keys = None
        if expect_pass and matched is None and not rec["targets"][index] & 128:
            # Execute exactly the straight cue, including every edge shift.
            target, keys = direct_keys(pill, move)
        taps = play_route(r, board, target, keys)
        if expect_pass and matched is None and rec["targets"][index] & 128:
            # Compare each real pre-tap pose to the cue installed by
            # the loader, including records that borrow another route.
            (x, y, entry_turn), _ = taps[0]
            earlier = [(row,k) for row,k in gp.controller_route(board,target) if row < y]
            if gp.is_straight_drop_reachable(board,x,y,entry_turn):
                earlier = []
            assert rec["approaches"][index] == earlier, (pid,index,earlier)
            entry = r.nes[0xD7+index]
            assert entry % 8 == x, (pid,index,taps)
            assert r.nes[0xDC+index] == (0 if y == move[1] else y+1), (pid,index)
            assert cue_line(taps,move)[6:] == rec["endings"][entry//8], (pid,index,taps)
        board, _, _ = gp.lock_capsule(board, pill, *move)
    # Mode and screen are separate stores. A frame can end between
    # them, or while the result is still committing its SRAM slot.
    for _ in range(45):
        if r.nes[0x7811] == 5:
            break
        r.step(0)
    assert r.nes[0x7811] == 5 and r.nes[0x781E] == (1 if expect_pass else 2), (
        pid, r.r("mode"), r.r("P1::state"), r.r("P1::vcount"), r.ram(0x7810, 32))
    assert r.nes[0x7817] == len(solution["solution"]), pid
    assert r.ram(0x0400, 128) == board, pid
    if expect_pass:
        expected = rec["par"] if matched is None else matched
        assert r.nes[0x784D] == expected, (pid, "wrong number of coach moves matched")
    if expect_pass and rec["obj"] in (gp.OBJ_SEND, gp.OBJ_RELAY):
        assert r.nes[0x783E] == rec["par"], pid
    if rec["obj"] == gp.OBJ_PULSE:
        assert r.nes[0x783E] == sum(r.ram(0xB7, rec["par"])), pid
    if expect_pass and pid == 26:
        assert r.ram(0xAF,2) == [0,2] and r.ram(0xB7,2) == [0,3]
    if expect_pass and pid == 204:
        assert not any(board) and r.ram(0xAF,3) == [2,2,2]
        assert r.ram(0xB7,3) == [4,3,3]
    if expect_pass and pid in (205,207) and matched is None:
        assert not any(board) and r.ram(0x781B,2) == [2,3]
    if expect_pass and 211 <= pid <= 215:
        assert not any(board)
        assert r.nes[0x781B] == (1 if pid == 211 else 2), pid
    if expect_pass and pid in (64,208):
        assert r.ram(0x781B,2) == ([2,2] if pid == 64 else [2,4])
    if expect_pass and matched is None and pid in (84,85):
        assert r.ram(0xB7,3) == ([2,1,2] if pid == 84 else [2,2,2])
        assert r.ram(0xAF,3) == ([1,1,1] if pid == 84 else [1,1,2])
    if expect_pass and pid == 79:
        assert r.ram(0xB7,2) == [2,2] and r.ram(0xAF,2) == [1,1]
    if expect_pass and pid == 86:
        assert r.ram(0xAF,3) == [1,1,2] and r.ram(0x781B,2) == [2,2]
    if expect_pass and pid in (81,83):
        assert r.ram(0x781B,2) == ([1,2] if pid == 81 else [2,2])
    if expect_pass and pid in (8,9,11):
        assert r.ram(0x781B,2) == [2, 3 if pid == 11 else 2]
    if expect_pass and pid in (8,47,78):
        assert r.ram(0xAF,rec["par"]) == {8:[2],47:[0,2],78:[1,2]}[pid], pid
    if expect_pass and pid in (36,37,38,39):
        assert r.ram(0x781B,2) == {36:[2,2], 37:[2,2], 38:[2,3], 39:[3,3]}[pid], pid
    if expect_pass and 12 <= pid <= 17:
        assert r.nes[0x781B] >= 3, pid
    if expect_pass and rec["obj"] == gp.OBJ_CHAIN_2X:
        assert r.nes[0x781B] >= rec["obj_param"], pid


def check_case_label(r, pid):
    from pause_commentary import nt, NT0
    names = (b"1-MOVE CLEAR", b"2-MOVE COMBO", b"CHAIN SETUP", b"TUCK & SLIDE",
             b"NECK ESCAPE", b"DEEP DIG", b"CASCADE LAB", b"CROSS FIRE",
             b"LINK BREAK", b"CHAIN RELAY", b"PULSE CHECK", b"CLEAN SWEEP",
             b"TRIPLE PLAY", b"HOLD FIRE")
    tier = (b"EASY", b"MED ", b"HARD")[pid // 6 % 3]
    line = nt(r, NT0)[8*32:9*32]
    assert line[5:22] == names[pid//18].ljust(13) + tier, (pid, line)


def check_live_goal(r, pid, solution, param):
    """Match the visible budget and extra rule to the verified route."""
    from pause_commentary import nt, NT0
    import gen_puzzles as gp
    panel = nt(r, NT0)
    budget = f"PAR {len(solution['solution'])}".encode()
    label = {
        gp.OBJ_CLEAR_ALL: "", gp.OBJ_CHAIN_2X: f"{param}X CHAIN",
        gp.OBJ_COMBO_2L: f"{param}L ONCE", gp.OBJ_NECK_CLR: "NECK 2X4",
        gp.OBJ_EMPTY: "EMPTY", gp.OBJ_SEND: "2L/DROP", gp.OBJ_RELAY: "2X/DROP",
        gp.OBJ_PULSE: "PULSE", gp.OBJ_HOLD: "END ONLY",
    }[solution["obj_type"]]
    assert panel[16*32+2:16*32+7] == budget, (pid, panel[512:522])
    assert panel[18*32+2:18*32+10] == label.ljust(8).encode(), (pid, panel[576:586])


def replay_buckets(recs, sols):
    """Drive the real picker and result advance. No writes to game RAM."""
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    to_menu(r)

    def tap(btn):
        r.step(0, 14)
        r.press(btn, hold=2, gap=10)

    for _ in range(5):
        tap(BTN_RIGHT)
    tap(BTN_START)
    initial_attempts = r.ram(r.L["attempts"], 2)
    # Scoring moves that leave the board unsolved at par.
    traps = {
        3: ([(0,12,0)], 1),
        4: ([(5,15,1)], 1),
        6: ([(0,12,0)], 1),
        8: ([(0,9,2)], 2),
        9: ([(6,12,0)], 1),
        11: ([(6,15,2)], 2),
        31: ([(2,9,0),(3,12,1)], 2),
        33: ([(5,12,3),(6,9,0)], 1),
        47: ([(4,15,3),(4,13,0)], 1),
        55: ([(2,13,0)], 1),
        57: ([(0,11,3)], 1),
        59: ([(0,9,0)], 3),
        36: ([(6,12,0)], 2),
        37: ([(2,9,0)], 1),
        38: ([(0,11,0)], 5),
        39: ([(5,15,1)], 1),
        19: ([(0,12,2),(2,12,0)], 1),
        20: ([(2,9,0),(3,12,0)], 1),
        21: ([(7,10,1),(3,15,1)], 1),
        23: ([(1,15,3),(0,13,0)], 1),
        16: ([(1,12,0)], 5),
        88: ([(2,2,0),(5,14,1),(6,13,1)], 5),
        78: ([(2,2,0),(2,5,0)], 3),
        29: ([(4,14,3),(5,14,3)], 2),
        26: ([(1,13,2),(0,12,0)], 1),
        42: ([(2,14,2),(0,9,0)], 2),
        64: ([(3,12,0),(0,11,0)], 3),
        90: ([(6,12,0),(2,13,1)], 1),
        92: ([(6,12,0),(3,13,0)], 2),
        94: ([(0,12,0),(4,10,2)], 2),
        91: ([(7,13,1),(3,12,0)], 1),
        93: ([(0,12,0),(2,12,0)], 2),
        95: ([(1,9,0),(1,12,2)], 1),
        111: ([(0,13,1),(6,12,1)], 1),
        113: ([(0,13,1),(6,15,3)], 1),
        # Parking the opening double still chains but skips the side
        # stack. Parking the bridge instead stops the shelf at two waves.
        114: ([(7,14,1),(3,10,1),(0,8,1)], 2),
        115: ([(5,10,1),(4,10,1),(7,8,1)], 1),
        118: ([(5,11,1),(7,11,1),(1,9,1)], 2),
        119: ([(2,11,1),(5,11,1),(6,9,1)], 2),
        127: ([(5,12,1),(0,12,1)], 1),
        129: ([(6,12,2),(0,12,2)], 2),
        131: ([(2,12,2),(3,15,2)], 1),
        144: ([(6,11,2),(0,12,1)], 3),
        145: ([(0,12,0),(6,12,2)], 1),
        147: ([(0,12,0),(2,14,2)], 1),
        149: ([(2,12,2),(3,15,2)], 1),
        163: ([(6,9,2),(1,11,0)], 1),
        165: ([(0,12,3),(5,12,2)], 1),
        167: ([(0,9,2),(3,15,2)], 1),
        183: ([(0,9,0),(0,12,0)], 1),
        208: ([(3,12,3),(2,13,0),(3,11,0)], 6),
        # Reversing the first pair still completes red but breaks the relay.
        219: ([(4,14,3),(4,12,1)], 4),
    }
    for first in range(0, 252, 6):
        if first:
            tap(BTN_B)
            if first % 18 == 0:
                tap(BTN_RIGHT)  # next category
            tap(BTN_DOWN)
            tap(BTN_RIGHT)      # next difficulty, wrapping Hard to Easy
            tap(BTN_DOWN)
            tap(BTN_RIGHT)      # wrap case 6 to 1
        for pid in range(first, first+6):
            tap(BTN_A)
            check_live_goal(r, pid, sols[pid], recs[pid]["obj_param"])
            if pid in (0,1):
                # Both wall doubles clear junk only. Turning the second
                # pair upright triggers a cascade but misses the far tower.
                misses = [((6,12,0),1,1)] if not pid else [((0,12,0),1,2), ((1,12,1),2,1)]
                for miss,waves,left in misses:
                    solve_active(r,pid,recs[pid],{"solution":[miss]},expect_pass=False)
                    assert r.ram(0x781B,2) == [waves,2] and r.r("P1::vcount") == left, (pid,miss)
                    assert not r.nes[active_slot_base(r)+0xC0+pid]
                    tap(BTN_SEL)
            if pid == 24:
                # A flat finisher at the wall frees only one end. The
                # support clears but the floor row is still one short.
                miss = [(0,13,2),(0,12,0)]
                solve_active(r,pid,recs[pid],{"solution":miss},expect_pass=False)
                assert r.ram(0x781B,2) == [1,1] and r.r("P1::vcount") == 2
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (5,22):
                # A cascade on the wrong wall, or a clear from either
                # end of the raised row, leaves the marked target.
                misses = [[(7,9,1)]] if pid == 5 else [
                    [(2,14,3),(1,12,0)], [(6,14,3),(1,12,0)]]
                for moves in misses:
                    solve_active(r,pid,recs[pid],{"solution":moves},expect_pass=False)
                    assert r.r("P1::vcount") == (2 if pid == 5 else 1)
                    assert r.ram(0x781B,2) == ([2,2] if pid == 5 else [1,1])
                    assert not r.nes[active_slot_base(r)+0xC0+pid]
                    tap(BTN_SEL)
            if pid in (2,47,72,74,76,79):
                # Each of these used to solve itself with DOWN held.
                for _ in range(100):
                    r.step(BTN_DOWN, 6)
                    if r.nes[0x7811] == 5:
                        break
                r.step(0, 12)
                assert r.nes[0x7811] == 5 and r.nes[0x781E] == 2, pid
                if pid == 2:
                    assert r.ram(0x781B,2) == [2,2]
                    assert r.r("P1::vcount") == 1 and r.nes[0x470] == 5
                assert not r.nes[active_slot_base(r)+0xC0+pid], pid
                tap(BTN_SEL)
            if pid == 79:
                # Stopping after one left tap scores just as many lines
                # as the win but leaves the germ under the overhang.
                miss = [(3,2,2),(2,5,0)]
                solve_active(r,pid,recs[pid],{"solution":miss},expect_pass=False)
                assert r.ram(0xB7,2) == [2,2] and r.r("P1::vcount") == 1
                assert r.nes[0x784D] == 1
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                for row in (20,25):
                    tap(BTN_RIGHT)
                    assert nt(r,NT0)[row*32+4:row*32+29] == cue_tiles(b"FROM 4 FLAT TAP LEFT LEFT").ljust(25)
                tap(BTN_SEL)
            if pid == 86:
                miss = [(3,2,2),(5,6,0),(7,6,1)]
                solve_active(r,pid,recs[pid],{"solution":miss},expect_pass=False)
                assert r.r("P1::vcount") == 3 and r.ram(0x781B,2) == [1,3]
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (84,85):
                # The tempting center clear still lets the last pair score
                # twice. Check the surviving germs and the unsaved grade.
                miss = ([(3,2,2),(4,5,1),(3,5,2)] if pid == 84 else
                        [(3,2,2),(3,5,0),(7,6,3)])
                solve_active(r,pid,recs[pid],{"solution":miss},expect_pass=False)
                assert r.r("P1::vcount") == (2 if pid == 84 else 1)
                assert r.ram(0xAF,3) == [1,1,2]
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
                if pid == 84:
                    # A horizontal bridge also works, but only if the
                    # last half drops through it to close the third line.
                    alt = [(3,2,2),(4,5,0),(4,4,3)]
                    solve_active(r,pid,recs[pid],{"solution":alt},matched=1)
                    assert r.ram(0xB7,3) == [2,0,3]
                    tap(BTN_SEL)
            if pid in (34,35,87):
                # A center flip no longer solves either combo. Even after
                # opening the neck, repeating the same shift misses a germ.
                moves = {34: [(3,6,2),(3,5,0)], 35: [(3,3,0),(3,2,2)],
                         87: [(3,2,2),(4,5,0),(4,8,0)]}[pid]
                solve_active(r,pid,recs[pid],{"solution":moves},expect_pass=False)
                assert r.r("P1::vcount") == (1 if pid == 87 else 5)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (81,83):
                # The former solutions only needed one right tap or turn
                # after an untouched opener. Both now leave the caps intact.
                last = (4,1,0) if pid == 81 else (3,1,1)
                solve_active(r,pid,recs[pid],{"solution":[(3,2,0),last]},expect_pass=False)
                assert r.r("P1::vcount") == 5 and r.nes[0x781B] == 0
                assert r.nes[0x784D] == 0
                tap(BTN_SEL)
                # Clear both caps, then take the wrong side or play flat.
                # The second lock scores but misses exactly one germ.
                last = (3,5,2) if pid == 81 else (3,5,0)
                solve_active(r,pid,recs[pid],{"solution":[(3,2,2),last]},expect_pass=False)
                assert r.r("P1::vcount") == 1 and r.nes[0x784D] == 1
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (74,76):
                # The flat double in 75 only hits one germ. In 77 the
                # upright release delivers three halves instead of four.
                miss = (2,2,0) if pid == 74 else (3,2,1)
                solve_active(r,pid,recs[pid],{"solution":[miss]},expect_pass=False)
                assert r.r("P1::vcount") == 1
                assert r.ram(0x781B,2) == ([1,2] if pid == 74 else [1,1])
                if pid == 76:
                    assert [r.nes[0x400+8*y+2] for y in (13,14,15)] == [3,3,7]
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 73:
                # The stack is gone but the loose half lands in the
                # fourth row of the neck, outside the actual spawn cells.
                solve_active(r,pid,recs[pid],{"solution":[(3,2,2)]},expect_pass=False)
                r.step(0,12)
                assert not r.r("P1::vcount") and r.nes[0x400+27] == 3
                assert b"BLOCK AT COL 4 ROW 4" in nt(r,NT0)[9*32:10*32]
                assert b"NECK BLOCKED: 01/00" in nt(r,NT0)[11*32:12*32]
                assert b"GERMS CLEARED" in nt(r,NT0)[12*32:13*32]
                assert b"GERMS LEFT" not in nt(r,NT0)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
                # An upright pair also works, even though the hint is flat.
                steer_and_drop(r,4,1)
                r.step(0,12)
                assert r.nes[0x781E] == 1 and r.nes[0x784D] == 0
                assert b"BLOCK AT" not in nt(r,NT0)
                assert b"NECK BLOCKED: 00/00" in nt(r,NT0)[11*32:12*32]
                assert r.nes[active_slot_base(r)+0xC0+pid] == 0x84
                tap(BTN_SEL)
            if pid == 18:
                # SELECT during play used to carry points from the first
                # tower into the next attempt, unlike retry on a result.
                opening = r.ram(0x400,128)
                assert opening[106:108] == [0x43,0x33]
                steer_and_drop(r,0,0)
                r.step(0,8)
                assert r.r("P1::vcount") == 1 and r.r("P1::score") > 0
                assert r.ram(0x469,4) == [0]*4 and r.nes[0xAF] == 2
                tap(BTN_SEL)
                assert r.ram(r.L["P1::score"],3) == [0,0,0]
                assert r.ram(0x400,128) == opening and r.r("P1::vcount") == 2
                # Upright red scores immediately too. Its spare blue
                # cannot dislodge the linked row above yellow.
                steer_and_drop(r,0,1)
                r.step(0,8)
                assert r.r("P1::vcount") == 1 and r.r("P1::score") > 0
                assert r.ram(0x46A,2) == [0x43,0x33] and r.nes[0xAF] == 1
                steer_and_drop(r,3,1)
                r.step(0,12)
                assert r.nes[0x781E] == 2 and r.r("P1::vcount") == 1
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (64,208):
                # Former route: untouched opener, left at the floor,
                # then an untouched finisher in Clean Sweep.
                steer_and_drop(r,3,0)
                steer_and_drop(r,2,0,3)
                if pid == 208:
                    steer_and_drop(r,3,0)
                r.step(0,60)
                assert r.nes[0x781E] == 2 and r.nes[0x7817] == recs[pid]["par"]
                assert r.r("P1::vcount") == (3 if pid == 64 else 10)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 109:
                # All germs are gone, but two waves are one short.
                solve_active(r,pid,recs[pid],{"solution":[(1,15,0),(7,12,1)]},expect_pass=False)
                assert r.r("P1::vcount") == 0 and r.nes[0x781B] == 2
                r.step(0,12)
                assert b"BEST CHAIN:   02/03" in nt(r,NT0)
                assert b"GERMS CLEARED" in nt(r,NT0)[12*32:13*32]
                assert b"GERMS LEFT" not in nt(r,NT0)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (180,181,185):
                # Same required waves and germs, with the cascade first.
                # Preserve the state so the coach route also runs fresh.
                before = r.nes.save()
                moves = {180:list(reversed(sols[pid]["solution"])),
                         181:[(0,11,2),(5,12,2)],185:[(1,11,0),(3,15,0)]}[pid]
                solve_active(r,pid,recs[pid],{"solution":moves},matched=0)
                r.step(0,12)
                assert r.ram(0xAF,2) == [2,1] and r.ram(0xCE,2) == [1,1]
                assert not r.nes[0xD5] and b"MISSED" not in nt(r,NT0)
                assert r.nes[0x781F] == timed_grade(r) and r.nes[active_slot_base(r)+0xC0+pid] == 0x80+timed_grade(r)
                tap(BTN_LEFT)
                for _ in range(2):
                    tap(BTN_DOWN)
                    assert nt(r,NT0)[237:243].strip() == b"HIT"
                r.nes.load(before)
            if pid == 78:
                # The former flat blue finish clears neither the exposed
                # tower nor the low side row after a correct opening.
                moves = [(3,2,2),(3,5,0)]
                solve_active(r,pid,recs[pid],{"solution":moves},expect_pass=False)
                assert r.r("P1::vcount") == 2 and r.ram(0xB7,2) == [2,0]
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 106:
                # The upright finish still makes a line. It leaves both
                # germs under the lip despite having met the double goal.
                moves = [(4,8,2),(4,11,1),(4,13,1),(4,15,3)]
                solve_active(r,pid,recs[pid],{"solution":moves},expect_pass=False)
                assert r.r("P1::vcount") == 2 and r.ram(0xB7,4) == [2,1,2,1]
                assert r.nes[0x784D] == 3 and not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in OTHER_PLANS:
                start = r.nes.save()
                for matched,route in OTHER_PLANS[pid]:
                    solve_active(r,pid,recs[pid],{"solution":route},matched=matched)
                    assert r.nes[0x781F] == timed_grade(r) and not r.r("P1::vcount")
                    assert r.nes[active_slot_base(r)+0xC0+pid] == 0x80+timed_grade(r)
                    if pid == 144:
                        assert r.ram(0xAF,2) == [2,3] and r.ram(0xB7,2) == [2,4]
                    if pid == 219:
                        assert r.ram(0xAF,2) == [0,3]
                    r.nes.load(start)
            if pid in traps:
                if pid == 26:
                    assert b"2L ONCE" in nt(r,NT0)
                    assert bytes(r.ram(0x06A8+42,9)) == b"LINES 0/2"
                    # Both formerly winning flat finishes leave the
                    # same yellow germ despite earning a double.
                    moves = [(1,13,2),(1,12,2)]
                    solve_active(r,pid,recs[pid],{"solution":moves},expect_pass=False)
                    assert r.ram(0x781B,2) == [2,2] and r.nes[0x478] == 6
                    assert r.r("P1::vcount") == 1 and r.nes[0x784D] == 1
                    tap(BTN_SEL)
                moves, left = traps[pid]
                solve_active(r,pid,recs[pid],{"solution": moves},expect_pass=False)
                assert r.r("P1::vcount") == left and r.nes[0x781B] >= 1
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                assert r.nes[0x784D] == (1 if pid in (26,31,118,119,144) else 0)
                r.step(0,12)
                assert f"GERMS LEFT:   {left:02d}".encode() in nt(r,NT0)
                if pid == 36:
                    assert r.ram(0x781B,2) == [1,2] and r.nes[0x781E] == 2
                if pid == 208:
                    # Clearing one crossing leaves the floor entry blocked.
                    assert r.ram(0x781B,2) == [1,2]
                if pid in (127,129,131):
                    assert r.ram(0xCE,2) == [0xff,1]
                    assert b"2L+ DROPS:    01/02" in nt(r,NT0)
                if pid in (114,115,118,119):
                    chain = 4 if pid < 116 else 2
                    assert f"BEST CHAIN:   {chain:02d}/04".encode() in nt(r,NT0)
                if pid == 144:
                    # A vertical cut earns the chain, leaving the upper row.
                    assert b"BEST CHAIN:   02/02" in nt(r,NT0)
                    assert r.ram(0x0400+12*8+2,3) == [7,7,7]
                if pid == 111:
                    assert b"BEST CHAIN:   03/03" in nt(r,NT0)
                if pid in (39,111):
                    # The chain target alone cannot earn a pass.
                    assert r.ram(0x781B,2) == ([2,2] if pid == 39 else [3,3])
                if pid in (26,31):
                    assert b"BEST LINES:   02/02" in nt(r,NT0)
                if pid == 31:
                    tap(BTN_RIGHT)
                    hint = nt(r,NT0)
                    assert b"MOVE 2 COL 3 ROW 13 TUCK" in hint
                    assert cue_tiles(b"FROM 3 A TAP A") in hint and b"BLUE LEFT OF RED" in hint
                tap(BTN_SEL)
            if pid == 92:
                # A different double opens the same floor slide.
                solve_active(r,pid,recs[pid],{"solution":[(5,15,1),(3,15,0)]}, matched=0)
                assert r.ram(0x781B,2) == [1,2]
                tap(BTN_SEL)
            if pid == 95:
                solve_active(r,pid,recs[pid],{"solution":[(3,9,1),(2,9,3)]}, matched=0)
                assert r.ram(0x781B,2) == [2,2]
                tap(BTN_SEL)
            if pid == 70:
                # Hit both lower rows. A straight drop in the correct
                # column lands above the roof, leaving three germs.
                miss = {"solution": [(3,15,0),(3,14,0),(3,5,0)]}
                solve_active(r, pid, recs[pid], miss, expect_pass=False)
                assert r.r("P1::vcount") == 3 and r.nes[0x784D] == 2
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_RIGHT)
                hint = nt(r,NT0)
                assert b"MOVE 3" in hint and b"TUCK" in hint
                tap(BTN_SEL)
            if pid in (249,251):
                # Hit the crossing early, or drop above the first roof
                # and play out the remaining three correct placements.
                miss = [(4,12,1)] if pid == 249 else [(5,3,1)] + sols[pid]["solution"][1:]
                solve_active(r, pid, recs[pid], {"solution": miss}, expect_pass=False)
                r.step(0,12)
                screen = nt(r, NT0)
                assert (b"CLEARED TOO SOON" in screen) == (pid == 249)
                assert r.r("P1::vcount") == (4 if pid == 249 else 5)
                assert r.nes[0x781C] == (1 if pid == 249 else 3)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                if pid == 251:
                    tap(BTN_RIGHT)
                    assert b"MOVE 1 COL 6 ROW 13 TUCK" in nt(r,NT0)
                tap(BTN_SEL)
            if pid in (234,235,237,239):
                assert b"END ONLY" in nt(r,NT0)
                # Finish a tempting loose stack immediately. All germs survive.
                germs = r.r("P1::vcount")
                miss = {"solution": [(7,12,3) if pid == 234 else (0,12,1)]}
                solve_active(r, pid, recs[pid], miss, expect_pass=False)
                r.step(0,12)
                assert r.r("P1::vcount") == germs and b"CLEARED TOO SOON" in nt(r,NT0)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 212:
                # An upright finish takes the crossing but drops its
                # survivor one column too far from the floor row.
                miss = {"solution": sols[pid]["solution"][:4] + [(4,12,3)]}
                solve_active(r,pid,recs[pid],miss,expect_pass=False)
                assert r.r("P1::vcount") == 3 and r.nes[0x784D] == 4
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                r.step(0,12)
                assert b"CELLS LEFT:   04/00" in nt(r, NT0)
                tap(BTN_SEL)
            if pid == 221:
                # The column is correct, but approaching from above
                # strands the pair on the pin five rows too early.
                miss = {"solution": [sols[pid]["solution"][0], (4,9,3)]}
                solve_active(r,pid,recs[pid],miss,expect_pass=False)
                assert r.r("P1::vcount") == 9 and r.nes[0x784D] == 1
                tap(BTN_RIGHT)
                assert cue_tiles(b"FROM 4 A TAP RIGHT") in nt(r,NT0)
                assert b"MOVE 2 COL 5 ROW 15 TUCK" in nt(r,NT0)
                tap(BTN_SEL)
            if pid == 216:
                # The upright finish hits the cross but misses the loose
                # third column. Clearing all germs with two lines fails.
                assert b"3L ONCE" in nt(r,NT0)
                miss = {"solution": [(7,13,1),(3,12,3)]}
                solve_active(r,pid,recs[pid],miss,expect_pass=False)
                r.step(0,12)
                assert not r.r("P1::vcount") and b"BEST LINES:   02/03" in nt(r,NT0)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 204:
                # The upright double opens only the left wall. The
                # last capsule lands on the untouched red shelf.
                miss = [(3,6,3),(0,9,1),(7,6,3)]
                solve_active(r,pid,recs[pid],{"solution":miss},expect_pass=False)
                r.step(0,12)
                assert r.ram(0xB7,3) == [2,3,0] and r.r("P1::vcount") == 9
                assert b"CELLS LEFT:   18/00" in nt(r,NT0)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (205,207):
                # A misplaced cap leaves four cells. Only one of the two
                # misses still has a germ, but both fail Clean Sweep.
                miss = ([(2,11,0),(0,9,1),(7,9,1)] if pid == 205 else
                        [(3,6,0),(5,15,1),(3,9,1)])
                solve_active(r,pid,recs[pid],{"solution":miss},expect_pass=False)
                r.step(0,12)
                assert r.r("P1::vcount") == int(pid == 205)
                assert b"CELLS LEFT:   04/00" in nt(r,NT0)
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
                if pid == 205:
                    # Instead of clearing both edges first, park the
                    # middle pair above the two arms of the crossing.
                    alt = [(3,11,2),(0,9,1),(7,9,1)]
                    solve_active(r,pid,recs[pid],{"solution":alt},matched=0)
                    assert not any(r.ram(0x400,128))
                    tap(BTN_SEL)
            if pid in (199,201):
                # A scoring opening can strand a germ even after a second clear.
                wrong = [(6,9,2),(1,12,2)] if pid == 199 else [(1,9,0),(1,12,0)]
                solve_active(r,pid,recs[pid],{"solution":wrong},expect_pass=False)
                assert r.r("P1::vcount") == 1 and r.nes[0x784D] == 0
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid in (200,203):
                # Clear every germ but strand four halves on the wrong side.
                miss = {"solution": [sols[pid]["solution"][0], (7,12,3) if pid == 200 else (0,15,3)]}
                solve_active(r,pid,recs[pid],miss,expect_pass=False)
                assert not r.r("P1::vcount") and sum(map(bool,r.ram(0x400,128))) == 4
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                r.step(0,12)
                assert b"CELLS LEFT:   04/00" in nt(r, NT0)
                tap(BTN_SEL)
            if pid == 166:
                # Park above the roof, then tuck underneath to clear all
                # six germs in one cascade. Both drops must chain to win.
                miss = {"solution": [(3, 10, 0), (3, 15, 0)]}
                solve_active(r, pid, recs[pid], miss, expect_pass=False)
                assert r.r("P1::vcount") == 0 and r.nes[0x783E] == 1
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 126:
                # Clear all three germs but miss one of the two attacks.
                miss = {"solution": [(1, 12, 2), (5, 12, 1)]}
                solve_active(r, pid, recs[pid], miss, expect_pass=False)
                assert r.r("P1::vcount") == 0 and r.nes[0x783E] == 1
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 120:
                # Park the yellow pair over the center instead of priming
                # the last tower. The cascade stops one wave short.
                # Flip the first solid-color capsule. It still matches.
                miss = {"solution": [(3, 8, 3), (2, 2, 0), (3, 10, 1), (0, 8, 1)]}
                solve_active(r, pid, recs[pid], miss, expect_pass=False)
                assert r.r("P1::vcount") == 1 and r.nes[0x781B] == 4
                assert not r.nes[active_slot_base(r) + 0xC0 + pid]
                assert r.nes[0x784D] == 1  # first miss stays put after later correct moves
                before = r.ram(0x6000, 0x1800)
                tap(BTN_RIGHT)
                assert r.nes[0x7811] == 5 and r.nes[0x784D] == 1
                assert r.ram(0x6000, 0x1800) == before
                tap(BTN_SEL)
            if pid == 101:
                # The last pair still scores upright but misses the red stack.
                miss = [(4,10,1),(4,12,1),(3,12,3)]
                solve_active(r, pid, recs[pid], {"solution":miss}, expect_pass=False)
                assert r.r("P1::vcount") == 1 and r.nes[0x784D] == 2
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
                # Bridging first can turn the second drop into three waves.
                alt = [(3,10,0),(4,9,3),(2,12,0)]
                solve_active(r, pid, recs[pid], {"solution":alt}, matched=0)
                assert r.nes[0x781B] == 3
                tap(BTN_SEL)
            if pid == 52:
                # Reversing the two setups puts yellow above the first red.
                # The floor still clears but there is no fourth wave.
                early = {"solution": [(2,15,1),(6,12,0),(6,15,1)]}
                solve_active(r, pid, recs[pid], early, expect_pass=False)
                r.step(0,12)
                assert r.r("P1::vcount") == 0 and r.nes[0x781B] == 3
                assert b"BEST CHAIN:   03/04" in nt(r,NT0)
                assert b"GERMS CLEARED" in nt(r,NT0)[12*32:13*32]
                assert not r.nes[active_slot_base(r)+0xC0+pid]
                tap(BTN_SEL)
            if pid == 49:
                # This alternate setup clears every germ but peaks at
                # two waves. A fixed two-wave threshold would accept it.
                early = {"solution": [(5, 13, 0), (1, 12, 1), (5, 12, 0)]}
                solve_active(r, pid, recs[pid], early, expect_pass=False)
                assert r.r("P1::vcount") == 0 and r.nes[0x781B] == 2
                tap(BTN_SEL)
            solve_active(r, pid, recs[pid], sols[pid])
            r.step(0, 12)
            dest = first+1 if pid == first+5 else pid+2
            action = "CASE 1/6" if pid == first+5 else "NEXT CASE"
            footer = nt(r, NT0)[25*32+4:25*32+29].rstrip()
            assert footer == f"A/START: {action} #{dest:02}".encode(), (pid,footer)
            assert r.nes[0x7815] == pid
            if pid in (18,20,64):
                # The first drop cascades. The last one clears a single
                # line. Reporting the case maxima here would show 02/02.
                assert r.ram(0x781B,2) == [2,2]
                assert nt(r,NT0)[354:378] == b"LAST LINES: 01 WAVES: 01"
            if pid in (247,249,251):
                expected = {247:b"LAST LINES: 03 WAVES: 02", 249:b"LAST LINES: 03 WAVES: 01",
                            251:b"LAST LINES: 04 WAVES: 02"}
                assert expected[pid] in nt(r,NT0)[11*32:12*32]
            # A preset must never spend frames placing a throwaway random board.
            assert r.ram(r.L["attempts"], 2) == initial_attempts, pid
        check_case_label(r, first+5)
        assert r.nes[active_slot_base(r) + 0x11] == first + 6
        print(f"OK  Controller routes {first} through {first+5}", flush=True)


    # Mixed gauntlet: replay the first success and confirm that it
    # neither skips a category nor credits the step a second time.
    tap(BTN_B)
    from catalog import EXTRA
    for _ in range(EXTRA//18 + 2):
        tap(BTN_RIGHT)
    assert r.nes[0x7813] == 15
    selected = None
    for step in (0, 0, 1, 2, 3, 4):
        tap(BTN_SEL if step == 0 and r.nes[0x7811] == 5 else BTN_A)
        pid = r.nes[0x7815]
        if selected is None:
            selected = r.ram(0x782A, 5)
            assert len({case // 18 for case in selected}) == 5, selected
            assert all(case < 252 for case in selected)
        assert pid == selected[step]
        solve_active(r, pid, recs[pid], sols[pid])
        assert r.nes[0x7821] == step + 1
        assert r.nes[active_slot_base(r) + 0x14] == step + 1
        r.step(0,12)
        check_case_label(r, pid)
        label = b"END DAILY DOSE" if step == 4 else f"NEXT CASE #{selected[step+1]+1:02}".encode()
        assert b"A/START: " + label in nt(r,NT0)[25*32:26*32], step
        tap(BTN_UP)
        key = b"A:LIST" if step == 4 else b"A:NEXT"
        assert key in nt(r,NT0)[26*32:27*32], step
    tap(BTN_A)
    assert r.nes[0x7811] == 4
    r.nes.reset()
    r.step(0, 40)
    base = active_slot_base(r)
    assert r.nes[base + 0x11] == 252
    assert all(v & 0x80 for v in r.ram(base + 0xC0, 252))
    assert r.nes[base + 0x14] == 5
    print("OK  Five distinct Daily Dose categories, 252 solved flags after reset")


def check_solved(r, pid):
    # The two stores at puz_result_enter can straddle a frame boundary.
    # Require the win now and allow just the screen ID one more frame.
    assert r.r("mode") == 3 and r.nes[0x781E] == 1, (pid,r.ram(0x7810,16))
    if r.nes[0x7811] == 0:
        r.step(0)
    assert r.r("mode") == 3 and r.nes[0x7811] == 5 and r.nes[0x781E] == 1, pid


def main():
    sols = {s["id"]: s for s in json.load(open("test/puzzle_solutions.json"))}
    assert len(sols) == 252, f"expected 252 puzzles in puzzle_solutions.json, got {len(sols)}"

    r = Rom(ROM, LAB)
    to_menu(r)
    # Select MODE = PUZZLE (5)
    for _ in range(5):
        r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=3)
    assert r.ram(0x0305)[0] == 5
    r.step(0, 6); r.press(BTN_START, hold=2, gap=8)
    assert r.r("mode") == 3 and r.nes[0x7811] == 4, f"not on PUZ_PICK: mode={r.r('mode')} scr={r.nes[0x7811]}"
    print("OK  Entered Case Files Selector (ESCR_PUZ_PICK)")

    # Test 1: Solve Cat 0 Easy #1 (id=0, 1-MOVE CLEAR)
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    assert r.r("mode") == 2 and r.nes[0x7810] == 2 and r.nes[0x7815] == 0
    for (tx, ty, to) in sols[0]["solution"]:
        steer_and_drop(r, tx, to)
    check_solved(r,0)
    assert r.nes[0x781F] == timed_grade(r)
    print("OK  Cat 0 (1-MOVE CLEAR) #1 solved -> S or better, streak=1")

    # Test 2: Back to picker -> Cat 1 Med #1 (id=24, 2-MOVE COMBO, par=2)
    r.step(0, 6); r.press(BTN_B, hold=2, gap=8)
    assert r.nes[0x7811] == 4
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # cat=1
    r.step(0, 6); r.press(BTN_DOWN, hold=1, gap=4)   # cursor=1 (diff)
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # diff=1 (MED)
    assert r.nes[0x7815] == 24, f"expected puz_idx=24, got {r.nes[0x7815]}"
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    for (tx, ty, to) in sols[24]["solution"]:
        steer_and_drop(r, tx, to)
    check_solved(r,24)
    print("OK  Cat 1 (2-MOVE COMBO) #25 solved in 2 moves -> Grade S, streak=2")

    # Test 3: Cat 2 Med #1 (id=42, CHAIN SETUP 2x gravity cascade)
    r.step(0, 6); r.press(BTN_B, hold=2, gap=8)
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # cat=2
    assert r.nes[0x7815] == 42, f"expected puz_idx=42, got {r.nes[0x7815]}"
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    for (tx, ty, to) in sols[42]["solution"]:
        steer_and_drop(r, tx, to)
    check_solved(r,42)
    assert r.nes[0x781B] >= 2
    print(f"OK  Cat 2 (CHAIN SETUP) #43 solved (waves={r.nes[0x781B]}) -> Grade S, streak=3")

    # Test 4: Cat 3 Easy #1 (id=54, TUCK & SLIDE under overhang!)
    r.step(0, 6); r.press(BTN_B, hold=2, gap=8)
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # cat=3
    r.step(0, 6); r.press(BTN_DOWN, hold=1, gap=4)   # cursor=1 (diff)
    r.step(0, 6); r.press(BTN_LEFT, hold=1, gap=4)   # diff=0 (EASY)
    assert r.nes[0x7815] == 54, f"expected puz_idx=54, got {r.nes[0x7815]}"
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    # Tuck under overhang at (13,3): drop in cols 4-5 down to row 15, then slide LEFT to x=3!
    steer_and_drop(r, target_x=3, target_o=0, tuck_entry_x=4)
    check_solved(r,54)
    print("OK  Cat 3 (TUCK & SLIDE) #55 solved via lateral tuck -> Grade S, streak=4")

    # Test 5: Cat 4 Easy #1 (id=72, NECK ESCAPE): fail first (out of moves), then SELECT retry + solve!
    r.step(0, 6); r.press(BTN_B, hold=2, gap=8)
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # cat=4
    assert r.nes[0x7815] == 72, f"expected puz_idx=72, got {r.nes[0x7815]}"
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    from preset_status import rows
    r.step(0, 6)
    assert rows(r) == ("LEFT    1", "BLOCKED 1"), rows(r)
    steer_and_drop(r, target_x=0, target_o=0)  # wrong column -> out of moves!
    r.step(0, 8)
    assert r.r("mode") == 3 and r.nes[0x7811] == 5 and r.nes[0x781E] == 2, f"expected FAIL, res={r.nes[0x781E]}"
    base = active_slot_base(r)
    assert r.nes[base + 0x12] == 0, f"expected current streak reset to 0, got {r.nes[base+0x12]}"
    assert r.nes[base + 0x13] == 4, f"expected best streak preserved at 4, got {r.nes[base+0x13]}"
    from pause_commentary import nt, NT0
    assert b"NECK BLOCKED: 01/00" in nt(r,NT0)[11*32:12*32]
    assert b"GERMS LEFT:   02" in nt(r,NT0)[12*32:13*32]
    # Retry with SELECT and solve!
    r.step(0, 6); r.press(BTN_SEL, hold=2, gap=8)
    for (tx, ty, to) in sols[72]["solution"]:
        steer_and_drop(r, tx, to)
    check_solved(r,72)
    assert r.nes[0x781F] == 4  # Grade A after retry
    r.step(0,12)
    assert b"NECK BLOCKED: 00/00" in nt(r,NT0)[11*32:12*32]
    assert b"GERMS LEFT" not in nt(r,NT0)
    print("OK  Cat 4 (NECK ESCAPE) #73 fail->streak-reset->SELECT retry->PASS verified")

    # Test 6: Verify RANDOM CASE & DAILY DOSE 5 launch cleanly
    r.step(0, 6); r.press(BTN_B, hold=2, gap=8)
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Deep Dig
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Cascade Lab
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Cross Fire
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Link Break
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Chain Relay
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Pulse Check
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Clean Sweep
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Triple Play
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Hold Fire
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Fault Lines
    assert r.nes[0x7813] == 16
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Late Bloom
    assert r.nes[0x7813] == 16 and r.nes[0x7815] >= 18
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Pinch Point
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Forked Path
    assert r.nes[0x7813] == 16 and r.nes[0x7815] >= 54
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Split Shift
    assert r.nes[0x7813] == 16 and 72 <= r.nes[0x7815] < 90
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # High Wire
    assert r.nes[0x7813] == 16 and 90 <= r.nes[0x7815] < 108
    for start in (108,126,144,162,180,198,216,234):
        r.press(BTN_RIGHT, gap=10)
        assert r.nes[0x7813] == 16 and start <= r.nes[0x7815] < start+18
    r.press(BTN_RIGHT, gap=10)
    assert r.nes[0x7813] == 17 and r.nes[0x7815] < 18
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 18 <= r.nes[0x7815] < 36
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 36 <= r.nes[0x7815] < 54
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 54 <= r.nes[0x7815] < 72
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 72 <= r.nes[0x7815] < 90
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 90 <= r.nes[0x7815] < 108
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 108 <= r.nes[0x7815] < 126
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 126 <= r.nes[0x7815] < 144
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 144 <= r.nes[0x7815] < 162
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 162 <= r.nes[0x7815] < 180
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 180 <= r.nes[0x7815] < 198
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 17 and 198 <= r.nes[0x7815] < 216
    r.press(BTN_RIGHT, gap=10)
    assert r.nes[0x7813] == 17 and 216 <= r.nes[0x7815] < 234
    r.press(BTN_RIGHT, gap=10)
    assert r.nes[0x7813] == 17 and 234 <= r.nes[0x7815] < 252
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 0 <= r.nes[0x7815] < 18
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 18 <= r.nes[0x7815] < 36
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 36 <= r.nes[0x7815] < 54
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 54 <= r.nes[0x7815] < 72
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 72 <= r.nes[0x7815] < 90
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 90 <= r.nes[0x7815] < 108
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 108 <= r.nes[0x7815] < 126
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 126 <= r.nes[0x7815] < 144
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 144 <= r.nes[0x7815] < 162
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 162 <= r.nes[0x7815] < 180
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 180 <= r.nes[0x7815] < 198
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 198 <= r.nes[0x7815] < 216
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 216 <= r.nes[0x7815] < 234
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 18 and 234 <= r.nes[0x7815] < 252
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 19 and 162 <= r.nes[0x7815] < 180
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 19 and 180 <= r.nes[0x7815] < 198
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 19 and 198 <= r.nes[0x7815] < 216
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 19 and 216 <= r.nes[0x7815] < 234
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 19 and 234 <= r.nes[0x7815] < 252
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)  # Random
    assert r.nes[0x7813] == 14
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    assert r.r("mode") == 2 and r.nes[0x7810] == 2 and r.nes[0x7815] < 252
    print(f"OK  RANDOM CASE launched puzzle #{r.nes[0x7815]+1}")

    # Reset NES and verify SRAM persistence across reset!
    r.nes.reset()
    r.step(0, 40)
    base = active_slot_base(r)
    solved = r.nes[base + 0x11]
    cur_str = r.nes[base + 0x12]
    best_str = r.nes[base + 0x13]
    assert solved == 5, f"expected SV_PUZ_SOLVED=5 after reset, got {solved}"
    assert cur_str == 1, f"expected SV_PUZ_STREAK=1 after reset, got {cur_str}"
    assert best_str == 4, f"expected SV_PUZ_BEST_STR=4 after reset, got {best_str}"
    for pid in (0, 24, 42, 54, 72):
        assert r.nes[base + 0xC0 + pid] & 0x80, f"puzzle {pid} solved bit lost after reset!"
    print(f"OK  SRAM persistence verified across reset (solved={solved}/252, streak={cur_str}, best={best_str})")
    # Busy two-drop boards still belong in Easy when the trigger is readable.
    recs = puzzle_records()
    assert len(recs) == 252
    dens = {0: [], 1: [], 2: []}
    for rec in recs.values():
        dens[rec["diff"]].append(len(rec["cells"]))
    avg = {d: sum(v)/len(v) for d, v in dens.items()}
    assert all(len(recs[i]["cells"]) >= 24 for i in OTHER_PLANS)
    assert avg[1] >= avg[0] + 8, f"Medium should be moderately busier than Easy: {avg}"
    assert avg[2] >= avg[1] + 8 and min(dens[2]) >= 48, f"Hard should be busy: {avg} min={min(dens[2])}"
    print(f"OK  Board density Easy avg {avg[0]:.1f} (max {max(dens[0])}), Medium avg {avg[1]:.1f}, Hard avg {avg[2]:.1f} (min {min(dens[2])})")
    verify_all_puzzles_offline(recs, sols)

    replay_buckets(recs, sols)
    print("PASS test/puzzle_mode.py")

if __name__ == "__main__":
    main()
