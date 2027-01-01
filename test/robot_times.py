"""Calculate perfect pad times for every winning route in either fall mode."""
import functools
import itertools
import argparse
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import sys

sys.path[:0] = ["test", "tools"]
import order_audit
import gen_puzzles as gp
from puzzle_mode import puzzle_records


def resolve(b):
    # Each check costs a tick, including the final check after gravity.
    ticks = 1
    while True:
        mask, lines = gp.find_clears(b)
        if not lines:
            return b, ticks
        b = gp.apply_clear(b, mask)
        ticks += 16 + 1
        while True:
            b, moved = gp.gravity_step(b)
            ticks += 16
            if not moved:
                break


def fastest(search, winners, sources=None, records=None):
    @functools.lru_cache(None)
    def moves(still, speed, odd, pose, occupied):
        print(still, speed, odd, *pose, occupied, file=search.stdin, flush=True)
        keys = list(map(int, search.stdout.readline().split()))
        assert keys, (pose, occupied)
        return keys

    if sources is None:
        sources = order_audit.cases()
        records = puzzle_records()
    for (case, b, queue, *_), (i, routes) in zip(sources, winners):
        assert i == case
        speed = records[i-1]["speed"]
        best = []
        for still in (0, 1):
            candidates = []
            for poses, _ in routes:
                board = b
                total = 0
                trace = []
                for pill, pose in zip(queue, poses):
                    total += 25  # spawn and 24-tick throw
                    occupied = ''.join('1' if x else '0' for x in board)
                    odd = 0 if still else total % 2
                    keys = moves(still, speed, odd, pose, occupied)
                    if not still:
                        # Later locks can flip the next start parity. Prove
                        # the change can never save more than the delay.
                        other = moves(still, speed, 1-odd, pose, occupied)
                        assert abs(len(keys)-len(other)) <= 1, (case, pose, keys, other)
                    board, cost = resolve(gp.place_capsule(board, pill, *pose))
                    trace.append(keys)
                    total += len(keys) + cost
                candidates.append((total, trace))
            best.append(min(candidates))
        yield best
        if i % 18 == 0:
            print(i, moves.cache_info(), flush=True)


def calculate():
    """Run the exhaustive placement search, then optimize the pad inputs."""
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        for src in ("route_search", "robot_input"):
            subprocess.run(["g++", "-O3", "-std=c++17", "-Wall", "-Wextra",
                            f"tools/{src}.cpp", "-o", f"{tmp}/{src}"], check=True)
        with tempfile.TemporaryFile("w+") as inputs, tempfile.TemporaryFile("w+") as stream:
            with redirect_stdout(inputs):
                for i, b, queue, goal, target, _ in itertools.islice(order_audit.cases(), 252):
                    print(i, goal, target, len(queue), *b)
                    for pill in queue:
                        print(pill, 0)
            inputs.seek(0)
            subprocess.run([f"{tmp}/route_search"], stdin=inputs, stdout=stream, check=True)
            stream.seek(0)
            with subprocess.Popen([f"{tmp}/robot_input"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True) as search:
                groups = itertools.islice(order_audit.verify(stream), 252)
                results = list(fastest(search, groups))
                search.stdin.close()
            assert len(results) == 252 and search.returncode == 0
            return results


def replay(results):
    from fellowship import frames
    from still import picker, wait_pair, result, active_slot_base, BTN_START, BTN_RIGHT, BTN_A
    from mmc1_sram import verify_slot

    for mode in (0, 1):
        r = picker()
        if mode:
            r.press(BTN_START, gap=18)
        for i, both in enumerate(results):
            total, traces = both[mode]
            r.press(BTN_RIGHT if i else BTN_A, hold=1, gap=10)
            for turn, keys in enumerate(traces):
                wait_pair(r)
                assert r.nes[0x7815] == i
                assert int.from_bytes(r.ram(0x784e,2), "little") == total*10//9
                for key in keys:
                    r.step(key)
                assert r.r("P1::state") == 2, (i, mode, turn, keys)
            card = result(r)
            assert frames(r) == total, (i, mode, frames(r), total)
            assert r.ram(0x781e,2) == [1,6] and card[435] == 0xff, (i, mode)
            if (i+1)%18 == 0:
                print("Verified", ("NORMAL","STILL")[mode], i+1, flush=True)
        base = active_slot_base(r)
        verify_slot(r, base)
        assert r.ram(base+0xc0+mode*0x900,252) == [0x86]*252


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true",
                        help="update the source table, then rebuild before verifying")
    args = parser.parse_args()
    results = calculate()
    data = ''.join(f'{a[0]} {b[0]}\n' for a, b in results)
    table = Path("src/robot_frames.txt")
    if args.write:
        table.write_text(data)
    else:
        assert data == table.read_text()
        replay(results)
