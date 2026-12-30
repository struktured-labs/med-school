#!/usr/bin/env python3
"""Pack bottom-aligned Training maps for the common case and drill loader."""
from pathlib import Path
from gen_puzzles import LINK_DELTA, PILL_ID, is_board_clean, pack_cells


def color(c):
    return 1 + "ryb".index(c.lower())


def lessons(source):
    blocks = "\n".join(line for line in source.splitlines() if not line.startswith("#"))
    for idx, block in enumerate(blocks.strip().split("\n\n")):
        title, header, *rows = block.splitlines()
        assert int(title.split()[0]) == idx+1, title
        objective, param, speed, *pairs = header.split()
        pills = [PILL_ID[color(a), color(b)] for a, b in pairs]
        assert 2 <= len(pills) <= 10 and int(speed) in range(3), title
        assert 1 <= len(rows) <= 16, title
        board = [0]*128
        for y, row in enumerate(rows, 16-len(rows)):
            assert len(row.split()) == 8, title
            for x, token in enumerate(row.split()):
                if token == ".":
                    continue
                c = token[0]
                link = ["", "^", "v", "<", ">"].index(token[1:])
                assert not (link and c.isupper()), title
                board[y*8+x] = (link << 4) | (4 if c.isupper() else 0) | color(c)
        for i, cell in enumerate(board):
            link = cell >> 4
            if link:
                other = i + LINK_DELTA[link]
                assert 0 <= other < 128 and abs(i%8-other%8) <= 1, title
                assert board[other] >> 4 == (0, 2, 1, 4, 3)[link], title
        assert is_board_clean(board), title
        yield title, objective, int(param), int(speed), pills, board


def assemble(source):
    lines = []
    for idx, (title, obj, param, speed, queue, board) in enumerate(lessons(source)):
        cells = [(i,v) for i,v in enumerate(board) if v]
        lines += [f"; {title}",
                  f"lesson {idx}, {len(queue)-1}, {obj}, {param}, {speed}, {len(cells)}",
                  "  .byte " + ", ".join(map(str, queue))]
        data = pack_cells(cells)
        for start in range(0, len(data), 12):
            lines.append("  .byte " + ", ".join(f"${v:02X}" for v in data[start:start+12]))
    lines.append(f'.assert TRN_LESSONS = {idx+1}, error, "wrong lesson count"')
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    Path("build").mkdir(exist_ok=True)
    Path("build/lesson_data.inc").write_text(assemble(Path("src/lessons.txt").read_text()))
