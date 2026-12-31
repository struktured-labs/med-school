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
    total = 0
    rows = (range(y, y+8) for y in range(0,128,8))
    columns = (range(x,128,8) for x in range(8))
    for line in itertools.chain(rows, columns):
        for color, group in itertools.groupby(line, lambda i: board[i] & 3):
            cells = list(group)
            if color and len(cells) >= 4:
                total += 1
                for i in cells:
                    expected[i] = 1
    assert gp.count_viruses(board) == sum(5 <= v <= 7 for v in board)
    assert gp.find_clears(board) == (expected, total), board


def main():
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

    # Examine each lock and every later wave, including the no-match scan.
    solutions = json.load(open("test/puzzle_solutions.json"))
    for pid,rec in puzzle_records().items():
        board = [0]*128
        for i,cell in rec["cells"]:
            board[i] = cell
        check(board)
        for pill,move in zip(rec["queue"],solutions[pid]["solution"]):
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
    print("PASS row boundaries, long runs, crosses, mixed cells and every recorded wave")


if __name__ == "__main__":
    main()
