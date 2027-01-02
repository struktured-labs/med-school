"""Verify every expansion route and build the queue, hint and board tables."""
import json
import re
from pathlib import Path
import subprocess
import gen_puzzles as gp


def saves_opener(board, queue, route):
    """The original link stays put until a final-drop match uses it."""
    first = gp.place_capsule(board,queue[0],*route[0])
    link = [j for j,v in enumerate(first) if v and not board[j]]
    if gp.find_clears(first)[1]:
        return False
    b = first
    for pill, pose in zip(queue[1:-1],route[1:-1]):
        b = gp.place_capsule(b,pill,*pose)
        while True:
            mask,lines = gp.find_clears(b)
            if not lines:
                break
            if any(mask[j] for j in link):
                return False
            b = gp.apply_clear(b,mask)
            while True:
                b,moved = gp.gravity_step(b)
                if any(b[j] != first[j] for j in link):
                    return False
                if not moved:
                    break
    mask,_ = gp.find_clears(gp.place_capsule(b,queue[-1],*route[-1]))
    return any(mask[j] for j in link)


def has_long_run(board, queue, route):
    """Look at every flash, including after gravity. A cross can
    remove seven cells with no line longer than four."""
    for pill, pose in zip(queue, route):
        board = gp.place_capsule(board, pill, *pose)
        while True:
            mask, lines = gp.find_clears(board)
            if not lines:
                break
            for i, marked in enumerate(mask):
                if not marked:
                    continue
                for step in (1, 8):
                    if (i%8 > 3 if step == 1 else i >= 96):
                        continue
                    if all(board[i+k*step] & 3 == board[i] & 3 for k in range(1,5)):
                        return True
            board = gp.apply_clear(board, mask)
            while True:
                board, moved = gp.gravity_step(board)
                if not moved:
                    break
    return False


def verify():
    cases = json.loads(Path("test/field_cases.json").read_text())
    cases += json.loads(Path("test/late_cases.json").read_text())
    cases += json.loads(Path("test/pinch_cases.json").read_text())
    cases += json.loads(Path("test/fork_cases.json").read_text())
    cases += json.loads(Path("test/split_cases.json").read_text())
    cases += json.loads(Path("test/high_cases.json").read_text())
    cases += json.loads(Path("test/door_cases.json").read_text())
    cases += json.loads(Path("test/echo_cases.json").read_text())
    cases += json.loads(Path("test/fuse_cases.json").read_text())
    cases += json.loads(Path("test/anchor_cases.json").read_text())
    cases += json.loads(Path("test/cross_cases.json").read_text())
    cases += json.loads(Path("test/flank_cases.json").read_text())
    cases += json.loads(Path("test/order_cases.json").read_text())
    cases += json.loads(Path("test/tempo_cases.json").read_text())
    cases += json.loads(Path("test/angles_cases.json").read_text())
    cases += json.loads(Path("test/decoy_cases.json").read_text())
    cases += json.loads(Path("test/finish_cases.json").read_text())
    cases += json.loads(Path("test/height_cases.json").read_text())
    cases += json.loads(Path("test/three_cases.json").read_text())
    cases += json.loads(Path("test/flip_cases.json").read_text())
    cases += json.loads(Path("test/span_cases.json").read_text())
    cases += json.loads(Path("test/turn_cases.json").read_text())
    cases += json.loads(Path("test/triage_cases.json").read_text())
    cases += json.loads(Path("test/sweep_cases.json").read_text())
    cases += json.loads(Path("test/salvage_cases.json").read_text())
    cases += json.loads(Path("test/lastcolor_cases.json").read_text())
    cases += json.loads(Path("test/axis_cases.json").read_text())
    cases += json.loads(Path("test/gravity_cases.json").read_text())
    cases += json.loads(Path("test/relay_cases.json").read_text())
    cases += json.loads(Path("test/tandem_cases.json").read_text())
    cases += json.loads(Path("test/buried_cases.json").read_text())
    cases += json.loads(Path("test/lead_cases.json").read_text())
    cases += json.loads(Path("test/shared_cases.json").read_text())
    cases += json.loads(Path("test/trade_cases.json").read_text())
    cases += json.loads(Path("test/flash_cases.json").read_text())
    cases += json.loads(Path("test/peak_cases.json").read_text())
    cases += json.loads(Path("test/choice_cases.json").read_text())
    cases += json.loads(Path("test/long_cases.json").read_text())
    cases += json.loads(Path("test/break_cases.json").read_text())
    cases += json.loads(Path("test/debris_cases.json").read_text())
    cases += json.loads(Path("test/double_cases.json").read_text())
    cases += json.loads(Path("test/after_cases.json").read_text())
    cases += json.loads(Path("test/slot_cases.json").read_text())
    cases += json.loads(Path("test/depth_cases.json").read_text())
    assert len(cases) == 792
    cases += json.loads(Path("test/space_cases.json").read_text())
    cases += json.loads(Path("test/bridge_cases.json").read_text())
    cases += json.loads(Path("test/revisit_cases.json").read_text())
    request = []
    for i, case in enumerate(cases):
        b, q = case['board'], case['queue']
        assert gp.is_board_clean(b) and len(b) == 128 and len(q) == 2+i%18//6
        assert any(v > 7 for v in b) and any(v & 4 and b[k-8] and b[k-16]
                                              for k, v in enumerate(b) if k >= 16)
        request.append(' '.join(map(str, [i, 0, 0, len(q), *b, *[v for p in q for v in (p,0)]])))
    tmp, binary = gp.route_binary()
    with tmp:
        lines = iter(subprocess.check_output([binary], input='\n'.join(request)+'\n', text=True).splitlines())
    for i, case in enumerate(cases):
        b, q = case['board'], case['queue']
        legal = set(gp.reachable_locks(b))
        wins = []
        approaches = set()
        for line in lines:
            number, *codes = map(int, line.split())
            assert number == i
            if codes == [-1]:
                break
            route = [(k//4%8, k//32, k%4) for k in codes]
            assert len(route) == len(q), (i, "shortcut", route)
            c = b
            peak = clearing_drops = cascades = 0
            simultaneous = False
            tucked = False
            for p, pose in zip(q, route):
                assert pose in gp.reachable_locks(c)
                tucked |= not gp.is_straight_drop_reachable(c, *pose)
                c, waves, line_count = gp.lock_capsule(c, p, *pose)
                simultaneous |= line_count > waves
                clearing_drops += bool(waves)
                cascades += waves >= 2
                peak = max(peak, waves)
            assert not gp.count_viruses(c)
            if i < 36:
                assert peak >= 2
            elif i < 54:
                assert tucked
            elif 72 <= i < 90:
                assert clearing_drops >= 2
            elif 90 <= i < 108:
                # The board forces a rescue. The evaluator still just counts germs.
                assert b[27] or b[28]
                assert not (c[27] or c[28])
            elif 108 <= i < 126:
                approaches.add(tucked)
            elif 126 <= i < 144:
                assert cascades >= 2
            elif i >= 234:
                approaches.add((peak > 1, route[0][0]))
            elif i >= 198:
                if peak > 1:
                    approaches.add("cascade")
            elif i >= 180:
                if simultaneous:
                    approaches.add("together")
                elif peak > 1:
                    approaches.add("cascade")
            elif i >= 162:
                if gp.lock_capsule(b,q[0],*route[0])[1]:
                    approaches.add("clear")
                elif saves_opener(b,q,route):
                    approaches.add("setup")
            elif i >= 144:
                # Both immediate clears and quiet setups ending in a
                # three-wave cascade must work. Neither is a win rule.
                if gp.lock_capsule(b,q[0],*route[0])[1]:
                    approaches.add("clear")
                elif waves >= 3:
                    approaches.add("setup")
            if 18 <= i < 36:
                # A setup is a property of the board, never an added goal.
                assert gp.lock_capsule(b,q[0],*route[0])[1] == 0
            wins.append(route)
        assert len({r[0][0] for r in wins}) >= 2
        assert len(legal - {r[0] for r in wins}) >= 3
        if 108 <= i < 126:
            assert approaches == {True, False}
        if i >= 828:
            # A vertical pair uses one column. Count a repeat only
            # when two separate drops touch the same column.
            def returns(route):
                played = set()
                for pose in route:
                    columns = {x for x,y in gp.capsule_cells(*pose)}
                    if played & columns:
                        return True
                    played.update(columns)
                return False

            coach = case["route"]
            assert sum(map(bool,b)) >= 49 and returns(coach)
            assert any(r[0][0] != coach[0][0] and not returns(r) for r in wins), i
            if len(q) > 2:
                assert any(chain for chain,_ in approaches)
                assert any(gp.lock_capsule(b,q[0],*p)[1]
                           for p in legal - {r[0] for r in wins})
        elif i >= 810:
            # Compare support under the horizontal pair before any
            # clears. The second opening must sit flush on both cells.
            def supports(route):
                x,y,o = route[0]
                if o & 1:
                    return 0
                if y == 15:
                    return 2
                return sum(bool(b[8*(y+1)+j]) for j in (x,x+1))

            coach = case["route"]
            assert sum(map(bool,b)) >= 52 and supports(coach) == 1
            assert any(r[0][0] != coach[0][0] and supports(r)==2 for r in wins), i
            if len(q) > 2:
                assert any(chain for chain,_ in approaches)
                assert any(gp.lock_capsule(b,q[0],*p)[1]
                           for p in legal - {r[0] for r in wins})
        elif i >= 792:
            # A cleared landing and a finish in the original open space.
            # Distinct opening columns prevent a flip from counting twice.
            def reclaimed(route):
                return any(b[y*8+x] for x,y in gp.capsule_cells(*route[-1]) if y >= 0)

            coach = case["route"]
            assert sum(map(bool,b)) >= 45 and reclaimed(coach)
            assert any(r[0][0] != coach[0][0] and not reclaimed(r) for r in wins), i
            if len(q) > 2:
                assert any(chain for chain,_ in approaches)
                assert any(gp.lock_capsule(b,q[0],*p)[1]
                           for p in legal - {r[0] for r in wins})
        elif i >= 774:
            # One buried germ and a higher germ can go in either
            # order, from distinct first columns. Count entire drops.
            def order(route):
                board = b
                cleared = {}
                for turn, (pill, pose) in enumerate(zip(q,route)):
                    after = gp.lock_capsule(board,pill,*pose)[0]
                    for k,v in enumerate(board):
                        if v & 4 and not after[k] & 4:
                            cleared[k] = turn
                    board = after
                return {(a,d) for a in cleared for d in cleared
                        if cleared[a] < cleared[d] and abs(a//8-d//8) >= 3
                        and b[max(a,d)-8] and b[max(a,d)-16]}

            coach = case["route"]
            pairs = order(coach)
            assert sum(map(bool,b)) >= 46
            assert any(r[0][0] != coach[0][0] and
                       any((d,a) in pairs for a,d in order(r)) for r in wins), i
            if len(q) > 2:
                assert any(chain for chain,_ in approaches)
                assert any(gp.lock_capsule(b,q[0],*p)[1]
                           for p in legal - {r[0] for r in wins})
        elif i >= 756:
            # The same color group can go first or last. Measure germs
            # after the whole cascade, ignoring loose halves of that color.
            first, last = set(), set()
            for route in wins:
                board = b
                for j, (pill, pose) in enumerate(zip(q, route)):
                    if j == len(q)-1:
                        last.update((v, route[0][0]) for v in (5,6,7)
                                    if b.count(v) >= 2 and board.count(v) == b.count(v))
                    board = gp.lock_capsule(board, pill, *pose)[0]
                    if j == 0:
                        first.update((v, route[0][0]) for v in (5,6,7)
                                     if b.count(v) >= 2 and v not in board)
            assert any(v == w and x != y for v,x in first for w,y in last), i
        elif i >= 738:
            # On the final lock the last germ can disappear either on
            # contact or in a later wave. Ignore leftover capsule clears.
            def direct(route):
                board = b
                for pill, pose in zip(q[:-1], route):
                    board = gp.lock_capsule(board, pill, *pose)[0]
                final = gp.place_capsule(board, q[-1], *route[-1])
                mask, _ = gp.find_clears(final)
                return all(mask[k] for k,v in enumerate(board) if v & 4)

            coach = case["route"]
            immediate = direct(coach)
            assert sum(map(bool,b)) >= 48
            assert any(r[0][0] != coach[0][0] and direct(r) != immediate for r in wins), i
            assert any(gp.lock_capsule(b,q[0],*p)[1]
                       for p in legal - {r[0] for r in wins})
        elif i >= 720:
            # The same two germs can fall to a single drop or to
            # different drops. Include the entire cascade in each turn.
            def groups(route):
                board = b
                result = set()
                for pill, pose in zip(q, route):
                    after, _, _ = gp.lock_capsule(board, pill, *pose)
                    gone = frozenset(k for k,v in enumerate(board)
                                     if v & 4 and not after[k] & 4)
                    if gone:
                        result.add(gone)
                    board = after
                return result

            coach = case["route"]
            plan = groups(coach)
            assert sum(map(bool,b)) >= 50 and any(chain for chain,x in approaches)
            assert any(r[0][0] != coach[0][0] and groups(r) != plan for r in wins), i
            assert any(gp.lock_capsule(b,q[0],*p)[1]
                       for p in legal - {r[0] for r in wins})
        elif i >= 702:
            # One plan clears only capsule halves in its first flash.
            # Another hits a germ immediately, from a different column.
            def germ_flash(route):
                placed = gp.place_capsule(b, q[0], *route[0])
                mask, lines = gp.find_clears(placed)
                if lines:
                    return any(cell & 4 and hit for cell, hit in zip(b, mask))

            coach = case["route"]
            direct = germ_flash(coach)
            assert direct is not None and sum(map(bool,b)) >= 40
            assert any(r[0][0] != coach[0][0] and
                       germ_flash(r) == (not direct) for r in wins), i
            assert not any(all(x == 3 and o == 0 for x,y,o in r) for r in wins)
        elif i >= 684:
            # Compare the first flash on the original links only.
            # In one plan the player frees a single loose half.
            # Another starts with a clear that splits no old pairs.
            def cuts_link(route):
                placed = gp.place_capsule(b, q[0], *route[0])
                mask, lines = gp.find_clears(placed)
                if not lines:
                    return None
                return any(v >> 4 and mask[k] != mask[k+gp.LINK_DELTA[v >> 4]]
                           for k,v in enumerate(b))

            coach = case["route"]
            split = cuts_link(coach)
            assert split is not None and sum(map(bool,b)) >= 50
            assert any(v & 4 and b[k-8] and b[k-16]
                       for k,v in enumerate(b) if k >= 16)
            assert any(r[0][0] != coach[0][0] and
                       cuts_link(r) == (not split) for r in wins), i
        elif i >= 666:
            coach = case["route"]
            long_line = has_long_run(b,q,coach)
            assert sum(map(bool,b)) >= 50
            assert any(v & 4 and b[k-8] and b[k-16]
                       for k,v in enumerate(b) if k >= 16)
            assert any(r[0][0] != coach[0][0] and
                       has_long_run(b,q,r) != long_line for r in wins), i
        elif i >= 648:
            # Opposite final landings can clean up entirely different
            # groups of germs. This constrains generation only.
            def last_targets(route):
                board = b
                for pill, pose in zip(q, route[:-1]):
                    board, _, _ = gp.lock_capsule(board, pill, *pose)
                return {k for k, v in enumerate(board) if v & 4}

            coach = case["route"]
            targets = last_targets(coach)
            assert targets and sum(map(bool, b)) >= 50
            assert any(v & 4 and b[k-8] and b[k-16]
                       for k,v in enumerate(b) if k >= 16)
            assert any(gp.lock_capsule(b,q[0],*p)[1]
                       for p in legal - {r[0] for r in wins})
            assert any(r[0][0] != coach[0][0] and r[-1][0]//4 != coach[-1][0]//4
                       and targets.isdisjoint(last_targets(r)) for r in wins), i
        elif i >= 630:
            # Compare the longest cascade per route, never a sum of
            # separate drops. The coach may take either approach.
            def depth(route):
                c, longest = b, 0
                for pill, pose in zip(q, route):
                    c, waves, _ = gp.lock_capsule(c, pill, *pose)
                    longest = max(longest, waves)
                return longest

            coach = case["route"]
            top = depth(coach)
            assert sum(map(bool,b)) >= 50
            assert any(v & 4 and b[k-8] and b[k-16]
                       for k,v in enumerate(b) if k >= 16)
            assert any(r[0][0] != coach[0][0] and other != top and
                       max(top, other) >= 3 for r in wins for other in [depth(r)]), i
        elif i >= 612:
            # Count only the newly placed cells in the first flash.
            # A remaining half can clear again during the cascade.
            def first_flash(route):
                placed = gp.place_capsule(b, q[0], *route[0])
                mask, _ = gp.find_clears(placed)
                return sum(bool(v and not b[k] and mask[k])
                           for k,v in enumerate(placed))

            coach = case["route"]
            opening = first_flash(coach)
            assert opening in (1,2) and sum(map(bool,b)) >= 42
            assert any(v & 4 and b[k-8] and b[k-16]
                       for k,v in enumerate(b) if k >= 16)
            assert any(gp.lock_capsule(b,q[0],*p)[1]
                       for p in legal - {r[0] for r in wins})
            assert any(r[0][0] != coach[0][0] and
                       first_flash(r) == 3-opening for r in wins), i
        elif i >= 594:
            # A tempting opening clear fails. Two other starts win
            # with final landings separated by at least four rows.
            coach = case["route"]
            assert sum(map(bool,b)) >= 45
            assert any(v & 4 and b[k-8] and b[k-16]
                       for k,v in enumerate(b) if k >= 16)
            assert any(gp.lock_capsule(b,q[0],*p)[1]
                       for p in legal - {r[0] for r in wins})
            assert any(r[0][0] != coach[0][0] and
                       abs(r[-1][1]-coach[-1][1]) >= 4 for r in wins), i
            assert not any(all(x == 3 and o == 0 for x,y,o in r) for r in wins)
        elif i >= 576:
            # Two different openings can finish at the same pose even
            # though they leave different germs for the final capsule.
            def remaining(route):
                c = b
                for pill, pose in zip(q, route[:-1]):
                    c, _, _ = gp.lock_capsule(c, pill, *pose)
                return {k for k, v in enumerate(c) if v & 4}

            coach = case["route"]
            targets = remaining(coach)
            assert targets and sum(map(bool,b)) >= 38
            assert any(r[0][0] != coach[0][0] and r[-1] == tuple(coach[-1])
                       and remaining(r) != targets for r in wins), i
        elif i >= 558:
            # Either color of the mixed opening capsule can make the
            # first line. Count the first flash before any gravity.
            def lead(route):
                placed = gp.place_capsule(b, q[0], *route[0])
                mask, _ = gp.find_clears(placed)
                return {v & 3 for j, v in enumerate(placed) if mask[j]}
            coach = case["route"]
            opening = lead(coach)
            assert len(opening) == 1 and sum(map(bool, b)) >= 42
            colors = {gp.PILL_A[q[0]], gp.PILL_B[q[0]]}
            assert len(colors) == 2
            assert any(r[0][0] != coach[0][0] and lead(r) == colors - opening
                       for r in wins), i
        elif i >= 540:
            # The same germ, covered by three cells, can go on the
            # opening or final drop. This checks variety, never scoring.
            coach = case["route"]
            after, _, _ = gp.lock_capsule(b, q[0], *coach[0])
            targets = {j for j in range(24, 128) if b[j] & 4 and not after[j] & 4
                       and b[j-8] and b[j-16] and b[j-24]}
            def saved_for_last(route):
                board = b
                for pill, pose in zip(q, route[:-1]):
                    board = gp.lock_capsule(board, pill, *pose)[0]
                return any(board[j] & 4 for j in targets)
            assert sum(map(bool, b)) >= 42 and any(chain for chain, _ in approaches)
            assert any(r[0][0] != coach[0][0] and saved_for_last(r) for r in wins), i
        elif i >= 522:
            # A simultaneous finish or one line at a time, from
            # distinct opening columns. Neither is a play requirement.
            def together(route):
                board = b
                for pill, pose in zip(q, route):
                    board, waves, lines = gp.lock_capsule(board, pill, *pose)
                return lines > waves
            coach = case["route"]
            assert sum(map(bool, b)) >= 42 and together(coach)
            assert any(r[0][0] != coach[0][0] and not together(r) for r in wins), i
        elif i >= 504:
            # Both plans chain, but the cascade turns do not overlap.
            def cascades(route):
                board, turns = b, set()
                for turn, (pill, pose) in enumerate(zip(q, route)):
                    board, waves, _ = gp.lock_capsule(board, pill, *pose)
                    if waves > 1:
                        turns.add(turn)
                return turns
            coach = case["route"]
            turns = cascades(coach)
            assert sum(map(bool, b)) >= 42 and turns
            assert any(r[0][0] != coach[0][0] and other and turns.isdisjoint(other)
                       for r in wins for other in [cascades(r)]), i
        elif i >= 486:
            # Two chain routes clear the same buried germ directly
            # or after gravity. Players may use any route within par.
            def plan(route):
                direct, delayed = set(), set()
                board = b
                chain = False
                for pill, pose in zip(q, route):
                    placed = gp.place_capsule(board, pill, *pose)
                    marked, _ = gp.find_clears(placed)
                    board, waves, _ = gp.lock_capsule(board, pill, *pose)
                    chain |= waves > 1
                    for j in range(16, 128):
                        if (placed[j] & 4 and not board[j]
                                and b[j-8] and b[j-16]):
                            (direct if marked[j] else delayed).add(j)
                return (direct, delayed) if chain else (set(), set())
            coach = case["route"]
            early, late = plan(coach)
            assert sum(map(bool, b)) >= 42
            assert any(early & y or late & x for r in wins
                       if r[0][0] != coach[0][0] for x, y in [plan(r)]), i
        elif i >= 468:
            # Two openings take the same germ along perpendicular lines.
            # Ignore simultaneous crosses so one hit cannot stand for both.
            def axes(route):
                board = b
                row, column = set(), set()
                for pill, pose in zip(q, route):
                    cells = gp.place_capsule(board, pill, *pose)
                    for step, hits in ((1, row), (8, column)):
                        for start in range(128 - 3*step):
                            if step == 1 and start % 8 > 4:
                                continue
                            color = cells[start] & 3
                            run = range(start, start + 4*step, step)
                            if color and all(cells[j] & 3 == color for j in run):
                                hits.update(j for j in run if cells[j] & 4)
                    board = gp.lock_capsule(board, pill, *pose)[0]
                return row - column, column - row
            coach = case["route"]
            rows, columns = axes(coach)
            assert sum(map(bool, b)) >= 42
            assert any(rows & v or columns & h for r in wins
                       if r[0][0] != coach[0][0] for h, v in [axes(r)]), i
        elif i >= 450:
            # Distinct opening columns leave disjoint colors of germs
            # for the last capsule. Either finish is equally valid.
            def colors(route):
                c = b
                for p, pose in zip(q, route[:-1]):
                    c = gp.lock_capsule(c, p, *pose)[0]
                return {v for v in c if v in (5,6,7)}
            coach = case["route"]
            target = colors(coach)
            assert sum(map(bool, b)) >= 42 and target
            assert any(r[0][0] != coach[0][0] and colors(r) and
                       target.isdisjoint(colors(r)) for r in wins), i
        elif i >= 432:
            # Opening choices lead to visibly different amounts of debris.
            # Clearing extra halves is never a requirement.
            def debris(route):
                c = b
                for p, pose in zip(q, route):
                    c = gp.lock_capsule(c, p, *pose)[0]
                return sum(map(bool, c))
            coach = case["route"]
            assert sum(map(bool, b)) >= 42
            assert any(r[0][0] != coach[0][0] and
                       abs(debris(r) - debris(coach)) >= 4 for r in wins), i
        elif i >= 414:
            # Different opening columns can leave different numbers
            # of germs for the last drop. Neither approach is required.
            def left(route):
                c = b
                for p, pose in zip(q, route[:-1]):
                    c = gp.lock_capsule(c, p, *pose)[0]
                return gp.count_viruses(c)
            coach = case["route"]
            assert sum(map(bool, b)) >= 40
            assert any(r[0][0] != coach[0][0] and left(r) != left(coach) for r in wins), i
        elif i >= 396:
            def killed(route):
                after = gp.lock_capsule(b,q[0],*route[0])[0]
                return {k for k,v in enumerate(b) if v&4 and not after[k]&4}
            coach = case["route"]
            assert killed(coach)
            assert any(r[0][0] != coach[0][0] and killed(r)
                       and killed(coach).isdisjoint(killed(r)) for r in wins), i
            assert sum(map(bool,b)) >= 42
            assert any(v & 4 and b[k-8] and b[k-16] for k,v in enumerate(b) if k >= 16)
        elif i >= 378:
            # A shared opening leaves both horizontal and upright finishes.
            # Neither orientation is required for credit.
            prefix = list(map(tuple, case["route"][:min(2, len(q)-1)]))
            assert {r[-1][2] & 1 for r in wins if list(r[:len(prefix)]) == prefix} == {0,1}, i
            assert sum(map(bool,b)) >= 42
            assert any(v & 4 and b[k-8] and b[k-16] for k,v in enumerate(b) if k >= 16)
        elif i >= 360:
            # Long or short transitions between successive locks. Neither
            # is a requirement in play. The two starts use different columns.
            def span(route):
                return max(abs(a[0]-b[0]) for a,b in zip(route,route[1:]))
            coach = case["route"]
            assert span(coach) >= 4 and sum(map(bool,b)) >= 42
            assert any(span(r) <= (3 if len(q)==4 else 2)
                       and r[0][0] != coach[0][0] for r in wins), i
        elif i >= 342:
            assert gp.PILL_A[q[0]] != gp.PILL_B[q[0]]
            losses = legal - {r[0] for r in wins}
            assert len({x for (x,y,o),*_ in wins if y and (x,y,o^2) in losses}) >= 2
            x,y,o = case["route"][0]
            assert (x,y,o^2) in losses and sum(map(bool,b))>=42
        elif i >= 324:
            assert len({r[0][0] for r in wins}) >= 3
            assert sum(map(bool,b)) >= 42
        elif i >= 306:
            # Offer a high and a low landing on different first columns.
            # Only clearing the germs within par is required in play.
            first = case['route'][0]
            assert sum(map(bool,b)) >= 50
            assert any(abs(r[0][1]-first[1]) >= 4 and r[0][0]!=first[0]
                       for r in wins), i
        elif i >= 288:
            # The final pair can finish entirely on either side of the
            # bottle. Each finish has a different winning opener.
            def side(pose):
                x, _, orientation = pose
                if x >= 4:
                    return 1
                if x + (orientation % 2 == 0) <= 3:
                    return -1
                return 0
            coach = case['route']
            assert sum(map(bool,b)) >= 42
            assert any(r[0][0] != coach[0][0]
                       and abs(r[-1][0] - coach[-1][0]) >= 3
                       and side(r[-1])*side(coach[-1]) == -1 for r in wins), i
        elif i >= 270:
            # A big first clear is tempting, but the coach can win
            # with fewer germs removed on the first drop.
            def removed(pose):
                after, _, _ = gp.lock_capsule(b, q[0], *pose)
                return gp.count_viruses(b) - gp.count_viruses(after)
            start = removed(case['route'][0])
            assert sum(map(bool, b)) >= 50
            assert any(removed(pose) >= max(2, start+1)
                       for pose in legal - {r[0] for r in wins}), i
        elif i >= 252:
            # A standing opener and a flat one win from different columns.
            first = case["route"][0]
            assert any(r[0][0] != first[0] and r[0][2]%2 != first[2]%2 for r in wins)
            assert any(chain for chain,x in approaches)
            assert any(gp.lock_capsule(b,q[0],*pose)[1] for pose in legal-{r[0] for r in wins})
        elif i >= 234:
            # Link a cascade or use individual clears from another
            # opening column. Neither style changes the win condition.
            assert any(chain and not plain and x != y for chain,x in approaches
                       for plain,y in approaches)
            assert any(gp.lock_capsule(b,q[0],*pose)[1] for pose in legal-{r[0] for r in wins})
        elif i >= 216:
            # Compare the exact colored cells and links played on the
            # board, including reversed colors on the second capsule.
            def placement_key(route):
                return tuple(bytes(gp.place_capsule([0]*128,p,*pose))
                             for p,pose in zip(q,route))
            ways = {placement_key(route) for route in wins}
            first,second,*rest = placement_key(case["route"])
            assert first != second and (second,first,*rest) in ways
            assert case["route"][0][0] != case["route"][1][0]
            assert "cascade" in approaches
        elif i >= 198:
            # The two flanks offer genuinely different starts. A tempting
            # first germ clear strands the rest beyond par.
            openings = {w[0] for w in wins}
            assert max(p[0] for p in openings)-min(p[0] for p in openings) >= 4
            assert "cascade" in approaches
            assert any(gp.count_viruses(gp.lock_capsule(b,q[0],*pose)[0]) <
                       gp.count_viruses(b) for pose in legal-openings)
        elif i >= 180:
            assert approaches == {"together", "cascade"}, i
        elif i >= 144:
            assert approaches == {"clear", "setup"}, i
        if 54 <= i < 108:
            # These sets include plausible clears that cannot finish in par.
            openings = {r[0] for r in wins}
            def clears(pose):
                return bool(gp.lock_capsule(b,q[0],*pose)[1])
            if i < 72:
                assert {clears(pose) for pose in openings} == {False,True}
            assert any(clears(pose) for pose in legal-openings)
        reference = list(map(tuple, case['route']))
        assert reference in wins
        for p, pose in zip(q, reference):
            if not 36 <= i < 54:
                assert gp.is_straight_drop_reachable(b, *pose)
            b, _, _ = gp.lock_capsule(b, p, *pose)
        case['wins'] = wins
        case['speed'] = i%18//6
    return cases


def tuck_vocabulary():
    source = Path("src/puzzle_data.inc").read_text()

    def table(label):
        line = source.split(label+":")[1].splitlines()[1]
        return bytes(map(int, re.findall("[0-9]+", line)))

    words, steps = table("puz_words"), table("puz_steps")
    for pos in table("puz_ends"):
        value = ""
        for token in steps[pos:]:
            value += words[token & 127:].split(b"\0", 1)[0].decode()
            if token & 128:
                break
        yield value


def generate(cases, times):
    vocabulary = list(tuck_vocabulary())
    out = ['; Generated by tools/gen_field.py', '.segment "BANK3_RO"', 'field_times:']
    assert len(times) == len(cases)
    for normal, still in times:
        out.append(f'  .word {normal*10//9}, {still*10//9}')
    # Each bank uses local byte indices, even after case 756.
    sizes = []
    for i, case in enumerate(cases):
        if i % 252 == 0:
            if sizes:
                out.append(f'{page}_size: .byte '+','.join(map(str, sizes)))
                sizes.clear()
            page = ("field", "plus", "relay", "slot")[i//252]
            out.append(f'.segment "BANK{5+i//252}_RO"')
            group = range(i, min(len(cases), i+252))
            for name, prefix in [('lo','<'), ('hi','>')]:
                out.append(f'{page}_{name}: .byte ' + ','.join(f'{prefix}field_{j}' for j in group))
        q, path = case['queue'], case['route']
        turns = sum(o << (2*k) for k, (_, _, o) in enumerate(path))
        pills = gp.pack_queue(q+[q[0]])
        if len(q) == 2:
            pills[-1] |= turns << 4
        else:
            pills.insert(0, turns)
        raw, tags = gp.pack_cells(enumerate(case['board']))
        board = case['board']
        anchors, cues = [], []
        for p, pose in zip(q, path):
            x, y, _ = pose
            blocked = not gp.is_straight_drop_reachable(board, *pose)
            anchors.append(8*y+x+128*blocked)
            if blocked:
                entry, row, suffix, prep = gp.tuck_cue(board, tuple(pose))
                assert not prep and row <= y
                if row != y:
                    cues.append(0xf0+row)
                cues.append(vocabulary.index(suffix)*8+entry)
            board, _, _ = gp.lock_capsule(board,p,*pose)
        data = pills+anchors+cues+tags
        assert len(data) <= 128 and raw <= 128
        sizes.append(len(data))
        out.append(f'field_{i}: .byte ' + ','.join(map(str,data)))
    out.append(f'{page}_size: .byte '+','.join(map(str,sizes)))
    return '\n'.join(out)+'\n'


if __name__ == '__main__':
    times = [list(map(int, line.split())) for line in Path('src/field_frames.txt').read_text().splitlines()]
    Path('src/field_data.inc').write_text(generate(verify(), times))
