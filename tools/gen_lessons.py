#!/usr/bin/env python3
"""Pack bottom-aligned Training maps for the common case and drill loader."""
from collections import Counter
from pathlib import Path
from gen_puzzles import LINK_DELTA, PILL_ID, is_board_clean, pack_cells, pack_queue


def color(c):
    return 1 + "ryb".index(c.lower())


def cards(source):
    blocks = "\n".join(line for line in source.splitlines() if not line.startswith("#"))
    for block in blocks.strip().split("\n\n"):
        title, first, second, third, goal, header, *rows = block.splitlines()
        tips = [title[3:], first, second, third, goal]
        for line, limit in zip(tips, (17,26,26,26,21)):
            assert 0 < len(line) <= limit and line.isascii(), (title, line)
        yield title, tips, header, rows


def coach_text(source):
    """Each dictionary code expands to two earlier symbols. Limit stack use."""
    labels = ("name", "tip1", "tip2", "tip3", "obj")
    strings = [line.encode("ascii") for _, tips, _, _ in cards(source) for line in tips]
    count = len(strings)
    ui = []
    for row in Path("src/lesson_labels.txt").read_text().splitlines():
        name, literal = row.split(" ",1)
        assert literal[0] == literal[-1] == '"' and name not in ui
        ui.append(name)
        strings.append(literal[1:-1].encode("ascii"))
    # Reserve zero for terminators and shift printable tile codes down.
    strings = [bytes(c-31 for c in line) for line in strings]
    packed = strings.copy()
    phrases = [bytes([i]) for i in range(65)]
    assert all(0 < min(line) and max(line) < 65 for line in strings), "coach text must use uppercase tiles"
    depth = [0]*65
    pairs = []
    for symbol in range(65, 256):
        freq = Counter((a,b) for s in packed for a,b in zip(s,s[1:])
                       if max(depth[a],depth[b]) < 8)
        if not freq:
            break
        (a,b), times = freq.most_common(1)[0]
        if times <= 2:
            break
        pairs.extend((a,b))
        phrases.append(phrases[a]+phrases[b])
        depth.append(1+max(depth[a],depth[b]))
        packed = [s.replace(bytes([a,b]), bytes([symbol])) for s in packed]

    # A longer phrase can straddle the greedy replacement boundaries.
    # Use the shortest encoding for each suffix with the final dictionary.
    options = {p[0]: [] for p in phrases}
    for symbol, word in enumerate(phrases):
        options[word[0]].append((word,bytes([symbol])))
    for i,line in enumerate(strings):
        best = [b""]*(len(line)+1)
        for j in reversed(range(len(line))):
            best[j] = min((token+best[j+len(word)] for word,token in options[line[j]]
                           if line.startswith(word,j)),key=len)
        packed[i] = best[0]

    # Keep raw ASCII labels valid. Codes 1..31 follow 96..255
    # in the expansion table, with one unused entry for the zero terminator.
    def wire(v):
        return 0 if not v else (v+31 if v < 225 else v-224)

    def data(values):
        return "  .byte " + ", ".join(f"${wire(v):02X}" for v in values)

    lines = ['.pushseg', '.segment "BANK1_RO"']
    for offset in (0, 1):
        lines.append(f"trn_part{offset}:")
        part = pairs[offset::2]
        part.insert(160,0)
        for start in range(0, len(part), 16):
            lines.append(data(part[start:start+16]))
    for i, (original, encoded) in enumerate(zip(strings, packed)):
        assert b"".join(phrases[k] for k in encoded) == original
        # Keep the three tips immediately after each title. The coach
        # advances over each terminator instead of storing three pointers per card.
        if i >= count:
            lines += [f"{ui[i-count]}:", data(encoded + b"\0")]
        elif i % 5 != 4 or original not in strings[:i]:
            lines += [f"trn_line_{i}:", data(encoded + b"\0")]
    for j in (0, 4):
        label = labels[j]
        for part, op in (("lo","<"), ("hi",">")):
            lines.append(f"trn_{label}_{part}:")
            for i in range(j,count,len(labels)):
                ref = i if j == 0 else strings.index(strings[i])
                lines.append(f"  .byte {op}trn_line_{ref}")
    return lines + [".popseg"]


def lessons(source):
    for idx, (title, _, header, rows) in enumerate(cards(source)):
        assert int(title.split()[0]) == idx+1, title
        objective, param, speed, *pairs = header.split()
        pills = [PILL_ID[color(a), color(b)] for a, b in pairs]
        assert 2 <= len(pills) <= 8 and int(speed) in range(3), title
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
    lines = coach_text(source)
    for idx, (title, obj, param, speed, queue, board) in enumerate(lessons(source)):
        cells = [(i,v) for i,v in enumerate(board) if v]
        count, data = pack_cells(cells)
        assert 3 + len(pack_queue(queue)) + count <= 128, title
        lines += [f"; {title}",
                  f"lesson {idx}, {len(queue)-1}, {obj}, {param}, {speed}, {count}",
                  "  .byte " + ", ".join(map(str, pack_queue(queue)))]
        for start in range(0, len(data), 12):
            lines.append("  .byte " + ", ".join(f"${v:02X}" for v in data[start:start+12]))
    lines.append(f'.assert TRN_LESSONS = {idx+1}, error, "wrong lesson count"')
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    Path("build").mkdir(exist_ok=True)
    Path("build/lesson_data.inc").write_text(assemble(Path("src/lessons.txt").read_text()))
