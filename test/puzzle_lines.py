"""Check the solver's packed match scan against simple row and column runs."""
import itertools
import json
import random
import sys

sys.path.insert(0, "tools")
import gen_puzzles as gp
from puzzle_mode import puzzle_records


def check(board):
    expected = [0]*128
    colors = []
    rows = (range(y, y+8) for y in range(0,128,8))
    columns = (range(x,128,8) for x in range(8))
    for line in itertools.chain(rows, columns):
        for color, group in itertools.groupby(line, lambda i: board[i] & 3):
            cells = list(group)
            if color and len(cells) >= 4:
                colors.append(color)
                for i in cells:
                    expected[i] = 1
    assert gp.count_viruses(board) == sum(5 <= v <= 7 for v in board)
    assert gp.find_clears(board) == (expected, len(colors)), board
    return [v & 3 if hit else 0 for v,hit in zip(board,expected)], colors


def check_cartridge():
    from puzzle_mode import Rom, ROM, LAB
    r = Rom(ROM, LAB)
    r.start_game(3,1,27,37,mode=2,level2=3,nocopro=True)
    # mode=2 precedes nametable decompression, full uploads and music.
    # Capture a live game tick so the scan budget excludes screen setup.
    for _ in range(20):
        if r.r("gframe"):
            break
        r.step()
    assert r.r("mode") == 2 and r.r("gframe") == 1
    assert all(r.r(side+"state") == 1 for side in ("P1::","P2::"))
    # Fill both masks on the last frame of a previous flash. Let
    # the cartridge retire them before testing the next scan.
    for base,side in ((0x400,"P1::"),(0x500,"P2::")):
        assert not any(r.ram(base+128,128))
        for i in range(128):
            r.w(base+128+i,3)
        r.w(r.L[side+"state"],3)
        r.w(r.L[side+"timer"],1)
    r.step()
    for base,side in ((0x400,"P1::"),(0x500,"P2::")):
        assert r.r(side+"state")==4
        assert not any(r.ram(base+128,128)), side
    initial = r.nes.save()
    rng = random.Random(872)
    cases = [[0]*128, [1]*128, [1]*4+[2]*4+[0]*120,
             [3 if i%8==7 or i>=120 else 0 for i in range(128)]]
    # Every possible start and end, including the final row and
    # column. Short prefixes force the scan to resume immediately
    # after a mismatch. Tails can contain another complete run.
    for stride, size, base in ((1, 8, 120), (8, 16, 7)):
        for start in range(size-3):
            for end in range(start+4, size+1):
                board = [0]*128
                for n in range(size):
                    color = 1 if n < start else 2 if n < end else 3
                    board[base+stride*n] = color + 4*(n % 2)
                cases.append(board)
    # Multiple runs of the same color separated by exactly one gap.
    for split in range(4, 12):
        board = [0]*128
        board[::8] = [3]*16
        board[8*split] = 0
        cases.append(board)
    for cut in range(8,128,8):
        cases.append([2 if cut-2 <= i < cut+2 else 0 for i in range(128)])
    for _ in range(80):
        cases.append([rng.choice((0,1,2,3,5,6,7)) for _ in range(128)])
    # Pack all 4**8 possible rows into 4096 boards, including empty
    # cells. The independent scan also checks any vertical matches
    # and attack order created by placing these rows together.
    patterns = ([bits >> (2*x) & 3 for bits in range(first, first+16)
                 for x in range(8)] for first in range(0, 65536, 16))
    for board in itertools.chain(cases, patterns):
        r.nes.load(initial)
        for base,side in ((0x400,"P1::"),(0x500,"P2::")):
            for i,v in enumerate(board):
                r.w(base+i,v)
            for name,v in (("state",2),("lines",0),("from_lock",0),("vcount",gp.count_viruses(board))):
                r.w(r.L[side+name],v)
        mask,colors = check(board)
        for _ in range(3):
            r.step(0)
            if all(r.r(side+"state")!=2 for side in ("P1::","P2::")):
                break
        for base,side in ((0x400,"P1::"),(0x500,"P2::")):
            assert r.r(side+"state")!=2
            assert r.ram(base+128,128)==mask, (side,board)
            assert r.r(side+"lines")==len(colors)
            assert r.ram(r.L[side+"gcol"],min(4,len(colors)))==colors[:4]


def check_simultaneous_scans():
    """Two busy, settled bottles must finish their checks in one tick."""
    from puzzle_mode import Rom, ROM, LAB
    r = Rom(ROM, LAB)
    r.start_game(12, 2, 0x55, 0xaa, mode=2, level2=12, speed2=2, nocopro=True)
    r.step(0, 40)
    for side in (1, 2):
        base = 0x300 + 256*side
        for i in range(128):
            # Twelve filled rows with no like-colored neighbors.
            r.w(base+i, 0 if i < 32 else 5 + (i+side)%3)
        r.w(r.L[f"P{side}::state"], 2)
        r.w(r.L[f"P{side}::vcount"], 96)
    tick = r.r("ticks")
    for delay, state in ((1, 0), (2, 1)):
        r.step()
        assert r.r("ticks") == (tick + delay) % 256
        assert r.r("nmi_ready") == 3, "board and HUD missed vblank"
        assert r.r("P1::state") == r.r("P2::state") == state


def check_locks(board):
    """Flood legal poses one row at a time, with no color or link assumptions."""
    falling = {(3,0)}
    expected = set()
    above = set(range(8))
    for row in range(16):
        empty = {x for x in range(8) if not board[row*8+x]}
        legal = {(x,o) for x in empty for o in range(4)
                 if (x in above if o & 1 else x+1 in empty)}
        for x,o in falling - legal:
            if row:
                expected.add((x,row-1,o))
        falling &= legal
        pending = list(falling)
        while pending:
            x,o = pending.pop()
            adjacent = {(x-1,o),(x+1,o)}
            for turn in ((o+1)%4,(o-1)%4):
                if (x,turn) in legal:
                    adjacent.add((x,turn))
                elif not turn & 1:
                    adjacent.add((x-1,turn))
            more = (adjacent & legal) - falling
            pending.extend(more)
            falling.update(more)
        above = empty
    expected.update((x,15,o) for x,o in falling)
    found = gp.reachable_locks(board)
    assert set(found) == expected and len(found) == len(expected), (board, expected ^ set(found))


def main():
    check_cartridge()
    check_simultaneous_scans()
    # Four identical cells straddling a row boundary are never a line.
    for cut in range(8,128,8):
        for left in (1,2,3):
            board = [0]*128
            board[cut-left:cut-left+4] = [5,1,0x41,0x31]
            check(board)
    # Full columns, a maximal horizontal run and adjacent different colors.
    check([7]*128)
    check(([1]*4+[2]*4)*16)
    board = [0]*128
    board[7::8] = [6]*16
    board[120:] = [2]*8
    check(board)
    rng = random.Random(821)
    for _ in range(500):
        check([rng.choice((0,1,2,3,5,6,7,0x11,0x22,0x33,0x41)) for _ in range(128)])

    # The search must revisit a changed silhouette on the same mutable
    # list, including roofs, top clipping and completely blocked spawns.
    board = [0]*128
    for _ in range(64):
        check_locks(board)
        board[rng.randrange(128)] = rng.choice((1,5,0x41,0x32))
    board[3] = 1
    check_locks(board)

    # Examine each lock and every later wave, including the no-match scan.
    solutions = json.load(open("test/puzzle_solutions.json"))
    for pid,rec in puzzle_records().items():
        board = [0]*128
        for i,cell in rec["cells"]:
            board[i] = cell
        check(board)
        for pill,move in zip(rec["queue"],solutions[pid]["solution"]):
            check_locks(board)
            board = gp.place_capsule(board,pill,*move)
            while True:
                check(board)
                mask,lines = gp.find_clears(board)
                if not lines:
                    break
                board = gp.apply_clear(board,mask)
                while True:
                    board,moved = gp.gravity_step(board)
                    if not moved:
                        break
    print("PASS reachable locks, row boundaries, long runs, crosses, mixed cells and every recorded wave")


if __name__ == "__main__":
    main()
