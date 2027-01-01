"""Enumerate independent permutations and all reachable equivalent victories."""
from pathlib import Path
import sys
sys.path[:0] = ["test", "tools"]
import gen_puzzles as gp
from gen_lessons import lessons
from puzzle_mode import puzzle_records, timed_grade
from mirror import reflected

# Incoming loose halves after each lock, as (column, color).
BATCHES = {
    28: [[(1, 2), (5, 3)]], 29: [[(2, 1), (6, 3)]], 30: [[(3, 2), (7, 3)]],
    31: [[(1, 1), (3, 3), (5, 1), (7, 2)]],
    37: [[(2, 2), (6, 2)], [(2, 2), (6, 3)]],
    38: [[(1, 1), (5, 1)], [(1, 1), (5, 3)]],
    39: [[(1, 3), (5, 1)], [(2, 1), (6, 3)]],
    40: [[(2, 3), (6, 3)], [(1, 2), (5, 2)], [(2, 1), (6, 3)]],
    56: [[(4, 3), (5, 1)], [(6, 3), (7, 2)], [(4, 1), (5, 2)]],
}


def cases():
    for i, rec in puzzle_records().items():
        b = [0]*128
        for j, v in rec["cells"]:
            b[j] = v
        yield i+1, b, rec["queue"][:-1], rec["obj"], rec["obj_param"], []
    for i, (_, obj, n, _, q, b) in enumerate(lessons(Path("src/lessons.txt").read_text()), 1):
        goal = 6 if obj == "OBJ_TIME" else getattr(gp, obj)
        batches = BATCHES.get(i, [])
        yield 1000+i, b, q[:-1], goal, n, batches
        yield 2000+i, reflected(b), q[:-1], goal, n, [[(7-x, c) for x, c in batch] for batch in batches]


def inputs():
    for i, b, q, obj, n, junk in cases():
        if obj in (5, 7, 8, 9):
            assert len(q) == n, i
        print(i, obj, n, len(q), *b)
        for j, p in enumerate(q):
            batch = junk[j] if j < len(junk) else []
            print(p, len(batch), *(v for pair in batch for v in pair))


def deliver(board, batch):
    board = board.copy()
    for x, color in batch:
        if not board[x]:
            board[x] = color
    while True:
        board, moved = gp.gravity_step(board)
        if not moved:
            return gp.settle_board(board)[0]


def verify(stream):
    from functools import lru_cache
    for i, board, q, goal, n, batches in cases():
        @lru_cache(1024)
        def step(path):
            if not path:
                return board, ()
            b, stats = step(path[:-1])
            depth = len(path)-1
            pose = path[-1]
            assert pose in gp.reachable_locks(b), (i, path)
            b, w, l = gp.lock_capsule(b, q[depth], *pose)
            if depth < len(batches) and gp.count_viruses(b):
                b = deliver(b, batches[depth])
            return b, stats+((w, l),)

        winners = []
        for line in stream:
            current, *codes = map(int, line.split())
            assert current == i
            if codes == [-1]:
                break
            path = tuple((x//4 % 8, x//32, x % 4) for x in codes)
            after, stats = step(path)
            assert not gp.count_viruses(after), (i, path)
            waves, lines = zip(*stats)
            if goal == 9:
                passed = sum(lines) >= n + n//2
            elif goal in (5, 7, 8):
                passed = sum(v >= (1 if goal == 8 else 2) for v in (waves if goal == 7 else lines)) >= n
            elif goal == 10:
                passed = not any(lines[:-1])
            else:
                passed = gp.check_objective(after, max(waves), max(lines), goal, n)
            if passed:
                assert len(path) == len(q), (i, path)
                if not batches:
                    assert gp.replay_solution(board, q, path, goal, n)[0], (i, path)
                winners.append((path, stats))
        assert winners, i
        yield i, winners


def emulate(groups):
    """Only preselect the index. The controller plays every drop, including tucks."""
    from emu import Rom
    from puzzle_mode import to_menu, play_route
    from study_board import incoming
    from pause_commentary import nt, NT0
    from training_mode import enter_picker
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.step(0, 5)
    boot = r.nes.save()
    pickers = {}
    for training in (True, False):
        r.nes.load(boot)
        if training:
            enter_picker(r)
        else:
            to_menu(r)
            for _ in range(5):
                r.press(1, gap=6)
            r.press(16, gap=15)
        pickers[training] = r.nes.save()
    source = {i: rec for i, *rec in cases()}
    for i, wins in groups:
        board, q, goal, n, junk = source[i]
        training = i > 1000
        r.nes.load(pickers[training])
        if training:
            r.w(0x7812, i % 1000-1)
            r.press(128, gap=14)
            r.press(8 if i > 2000 else 1, gap=16)
            assert incoming(nt(r, NT0)) == [sorted(batch) for batch in junk], i
        else:
            for off, value in enumerate(((i-1)//18, (i-1)//6 % 3, i-1, (i-1) % 6)):
                r.w(0x7813+off, value)
        r.press(128, gap=18)
        assert r.r('mode') == 2 and r.ram(0x400, 128) == board, i
        assert r.ram(0x7818, 3) == [len(q), goal, n] and r.ram(0x311, len(q)) == q, i
        states = [r.nes.save()]
        previous = ()
        late = 0
        for path, stats in sorted(wins):
            shared = 0
            while shared < len(previous) and path[shared] == previous[shared]:
                shared += 1
            states = states[:shared+1]
            r.nes.load(states[-1])
            for depth in range(shared, len(path)):
                for _ in range(900):
                    if r.r('P1::state') == 1 or r.r('mode') == 3:
                        break
                    r.step()
                assert r.r('mode') == 2, (i, path, depth)
                play_route(r, r.ram(0x400, 128), tuple(path[depth]))
                states.append(r.nes.save())
            previous = path
            for _ in range(1200):
                if r.nes[0x7811] in (3, 5):
                    break
                r.step()
            r.step(0, 12)
            actual = list(zip(r.ram(0x7858, len(q)), r.ram(0x7860, len(q))))
            assert actual == list(map(tuple, stats)), (i, path, stats, actual)
            if goal == 6 and r.r('gframe')+256*r.nes[r.L["gframe"]+1] > 60*n:
                assert r.nes[0x781E] == 2
                late += 1
                continue
            assert r.ram(0x781E, 2) == [1, 5 if training else timed_grade(r)], (i, path, stats, r.ram(0x7817, 10))
            assert not r.nes[0x787E] and b"MISSED DROP" not in nt(r, NT0), (i, path)
            if goal == 9:
                assert r.nes[0x783E] == sum(l for _, l in stats)
                assert r.ram(0x7877, len(q)) == [int(l > 0) for _, l in stats]
            if goal in (5, 7, 8):
                assert r.ram(0x7877, len(q)) == [1]*len(q), (i, path)
            if training:
                assert r.nes[0x7829] == 3
            else:
                base = 0x6C00 if r.nes[0x7801] == 1 else 0x6000
                assert r.nes[base+0xC0+i-1] == 0x80+timed_grade(r), (i, path)
        print(i, len(wins)-late, late, flush=True)


def emulate_still(groups):
    """Replay each stationary win from a fresh, ungraded attempt."""
    from still import picker, play, BTN_LEFT, BTN_SEL, BTN_A, active_slot_base, nt, NT0
    records = puzzle_records()
    r = picker()
    r.press(BTN_LEFT | BTN_SEL, gap=18)
    menu = r.nes.save()
    for i, wins in groups:
        pid = i - 1
        r.nes.load(menu)
        for off, value in enumerate((pid//18, pid//6 % 3, pid, pid % 6)):
            r.w(0x7813+off, value)
        r.press(BTN_A, gap=12)
        assert not r.nes[active_slot_base(r)+0x9C0+pid] & 0x7F, i
        start = r.nes.save()
        for path, stats in wins:
            r.nes.load(start)
            play(r, pid, records[pid], path)
            actual = list(zip(r.ram(0x7858, len(path)), r.ram(0x7860, len(path))))
            assert actual == list(map(tuple, stats)), (i, path, stats, actual)
            assert b"MISSED DROP" not in nt(r, NT0), (i, path)
            assert r.nes[active_slot_base(r)+0xC0+pid] == 0, (i, path)
        print("STILL", i, len(wins), flush=True)


def report(groups):
    """Count every distinct reordering of the supplied solution, by lock position and orientation."""
    from itertools import permutations
    import json
    from mirror import routes
    plans = routes()
    hints = json.loads(Path("test/puzzle_solutions.json").read_text())
    total = swaps = examined = 0
    for i, wins in groups:
        paths = {tuple(map(tuple, path)) for path, _ in wins}
        if i <= 252:
            coach = tuple(map(tuple, hints[i-1]["solution"]))
        else:
            moves = [(m[0], m[1]) for m in plans[i % 1000-1]]
            if i > 2000:
                moves = [(7-x, t) if t % 2 else (6-x, t ^ 2) for x, t in moves]
            coach = next(p for p in paths if [(x, t) for x, y, t in p] == moves)
        assert coach in paths, i
        orders = set(permutations(coach))
        swapped = (orders & paths)-{coach}
        total += len(paths)
        swaps += len(swapped)
        examined += len(orders)
        print(i, "permutations", len(orders), "winning reorders", len(swapped), "total", len(paths))
    print("Boards", len(groups), "permutations", examined, "winning reorders", swaps, "routes", total)


def main():
    from contextlib import redirect_stdout
    import argparse
    import subprocess
    import tempfile
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--still", action="store_true", help="replay only stationary Puzzle routes")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=1,
                        help="number of independent emulator processes")
    mode.add_argument("--offline", action="store_true", help="omit headless controller replay")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as temp:
        exe = Path(temp)/"search"
        subprocess.run(["g++", "-std=c++17", "-O3", "-Wall", "-Wextra",
                       "tools/route_search.cpp", "-o", exe], check=True)
        with tempfile.TemporaryFile("w+") as source, tempfile.TemporaryFile("w+") as results:
            with redirect_stdout(source):
                inputs()
            source.seek(0)
            subprocess.run([exe], stdin=source, stdout=results, check=True)
            results.seek(0)
            groups = list(verify(results))
    assert len(groups) == 252+2*85
    report(groups)
    if args.offline:
        return
    replay = emulate_still if args.still else emulate
    if args.still:
        groups = [(i, wins) for i, wins in groups if i <= 252]
        assert len(groups) == 252
    if args.jobs == 1:
        replay(groups)
    else:
        from multiprocessing import Pool
        # Keep paths for one board together so its shared prefixes
        # can use the same emulator snapshots.
        parts = [[] for _ in range(args.jobs)]
        for entry in sorted(groups, key=lambda item: -len(item[1])):
            min(parts, key=lambda part: sum(len(w) for _, w in part)).append(entry)
        with Pool(args.jobs) as pool:
            pool.map(replay, parts)
    print("PASS", len(groups), "boards,", sum(len(w) for _, w in groups), "controller routes")


if __name__ == "__main__":
    main()
