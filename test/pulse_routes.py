"""Replay every Pulse Check all-clear, including delayed clears and extra waves."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path[:0] = ["test", "tools"]
from fellowship import frames
from order_audit import cases
from still import (BTN_A, BTN_START, active_slot_base, gp, picker,
                   puzzle_records, result, timed_grade, wait_pair)


def enumerate_clears(source):
    # No per-lock pruning or coach data. Include the original orientation
    # of a monochrome pair as well as its half-turn.
    request = StringIO()
    with redirect_stdout(request):
        for case, (board, queue) in source.items():
            print(case, 9, len(queue), len(queue), *board)
            for pill in queue:
                print(pill, 0)
    _, search = gp.route_binary()
    stream = subprocess.check_output([search], input=request.getvalue(), text=True)
    routes = {case: [] for case in source}
    for line in stream.splitlines():
        case, *codes = map(int, line.split())
        if codes == [-1]:
            assert routes[case], case
            continue
        board, queue = source[case]
        path = [(c//4 % 8, c//32, c % 4) for c in codes]
        assert len(path) == len(queue), (case, path)
        assert gp.replay_solution(board, queue, path, gp.OBJ_PULSE, len(queue))[0]
        routes[case].append(path)
    return routes


def replay(search, mode, source, routes):
    r = picker()
    if mode:
        r.press(BTN_START, gap=18)
    menu = r.nes.save()
    records = puzzle_records()
    patterns = Counter()
    for case, paths in routes.items():
        index = case - 1
        board, queue = source[case]
        r.nes.load(menu)
        for off, value in enumerate((index//18, index//6 % 3, index, index % 6)):
            r.w(0x7813+off, value)
        r.press(BTN_A, gap=12)
        initial = r.nes.save()
        for path in paths:
            r.nes.load(initial)
            before = board
            waves, lines = [], []
            for pill, pose in zip(queue, path):
                wait_pair(r)
                assert r.ram(0x400, 128) == before
                occupied = ''.join('1' if x else '0' for x in before)
                print(mode, records[index]["speed"], frames(r) % 2, *pose, occupied,
                      file=search.stdin, flush=True)
                keys = list(map(int, search.stdout.readline().split()))
                assert keys
                for key in keys:
                    r.step(key)
                assert r.r("P1::state") == 2, (case, pose, keys)
                before, w, l = gp.lock_capsule(before, pill, *pose)
                waves.append(w)
                lines.append(l)
                if case == 194 and pose == (3, 12, 2):
                    # Blue on the left, yellow on the right, over the
                    # occupied third row. Both disappear in wave one.
                    assert r.ram(0x463, 2) == [0x43, 0x32]
                    assert before[99:101] == [0, 0] and (w, l) == (1, 2)
            card = result(r)
            n = len(queue)
            patterns[case, tuple(waves)] += 1
            assert not gp.count_viruses(before) and r.ram(0x400, 128) == before
            assert r.ram(0x7858, n) == waves and r.ram(0x7860, n) == lines
            assert r.ram(0x7877, n) == [int(x > 0) for x in lines]
            assert b"MISSED" not in card and not r.nes[0x787e]
            assert f"TOTAL LINES:  {sum(lines):02d}/{n*3//2:02d}".encode() in card
            assert r.ram(0x781e, 2) == [1, timed_grade(r)], (case, mode, path)
            assert r.nes[active_slot_base(r)+0xc0+mode*0x900+index] == 128+timed_grade(r)
        print(("NORMAL", "STILL")[mode], case, len(paths), flush=True)
    assert {w: n for (i, w), n in patterns.items() if i == 194} == {
        (1, 2, 2, 2, 2): 4, (2, 2, 2, 2, 1): 4, (1, 2, 1, 2, 1): 2, (1, 2, 2, 1, 1): 2}
    assert patterns[187, (0, 2, 4)] and patterns[197, (2, 2, 0, 2, 1)]
    return patterns


def main():
    source = {i: (b, q) for i, b, q, g, *_ in cases() if g == gp.OBJ_PULSE and i <= 252}
    routes = enumerate_clears(source)
    assert len(routes) == 18 and sum(map(len, routes.values())) == 101
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++", "-O3", "-std=c++17", "tools/robot_input.cpp",
                        "-o", binary], check=True)
        with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True) as search:
            normal = replay(search, 0, source, routes)
            assert replay(search, 1, source, routes) == normal
            search.stdin.close()
    print("PASS 101 Pulse clears in both settings")


if __name__ == "__main__":
    main()
