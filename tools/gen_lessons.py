#!/usr/bin/env python3
"""Pack bottom-aligned Training maps for the common case and drill loader."""
from collections import Counter
import re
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


def dictionary(strings, packed, literals):
    """Learn pairs along all shortest encodings of each message.

    Each edge costs one ROM byte and points past the text it represents.
    A pair can save a byte wherever two consecutive edges are on a
    shortest path, even if a previous greedy split would hide that pair.
    Count only physical messages (some goals share storage).
    """
    phrases = [bytes([i]) for i in range(literals)]
    depth = [0]*literals
    pairs = []

    def candidates(edges):
        cost = [0]*len(edges)
        for i in range(len(edges)-2, -1, -1):
            cost[i] = 1 + min(cost[j] for j, _ in edges[i])
        reachable = {0}
        for i, first in enumerate(edges):
            if i not in reachable:
                continue
            for j, a in first:
                if cost[i] != cost[j]+1:
                    continue
                reachable.add(j)
                for k, b in edges[j]:
                    if cost[j] == cost[k]+1 and max(depth[a],depth[b]) < 8:
                        yield a, b

    # Only messages containing the new phrase need another pass.
    graphs = [[[(i+1,c)] for i,c in enumerate(line)] + [[]] for line in packed]
    local = [list(candidates(edges)) for edges in graphs]
    freq = Counter(pair for row in local for pair in row)
    for symbol in range(literals, 256):
        # Prefer recent phrases on ties. Break the remaining ties by
        # code so a different Python hash seed cannot change the ROM.
        if not freq:
            break
        a, b = max(freq, key=lambda p: (freq[p], sum(p), p))
        if freq[a,b] <= 2:  # the dictionary entry itself takes two bytes
            break
        word = phrases[a] + phrases[b]
        phrases.append(word)
        depth.append(1+max(depth[a],depth[b]))
        pairs.extend((a,b))
        for i, line in enumerate(packed):
            pos = line.find(word)
            if pos < 0:
                continue
            while pos >= 0:
                graphs[i][pos].append((pos+len(word),symbol))
                pos = line.find(word,pos+1)
            freq.subtract(local[i])
            local[i] = list(candidates(graphs[i]))
            freq.update(local[i])

    table = {}
    for line, edges in zip(packed, graphs):
        best = [b""]*len(edges)
        for i in range(len(line)-1, -1, -1):
            best[i] = min((bytes([token])+best[j] for j,token in edges[i]), key=len)
        table[line] = best[0]
    return phrases, pairs, [table[line] for line in strings]


def case_text():
    """Bank 2 accepts ASCII or a two-symbol phrase in the upper half."""
    labels = {}
    for line in Path("src/case_labels.txt").read_text().splitlines():
        name, literal = line.split(" ",1)
        assert literal[0] == literal[-1] == '"' and name not in labels
        labels[name] = literal[1:-1].encode("ascii") + b"\0"
    # Both NMI fields overwrite their whole display width. A missing
    # space would shift the caption or leave a stale tile behind.
    for group, count, width in (("category", 16, 12), ("caption", 11, 18)):
        for i in range(count):
            name = f"picker_{group}_{i}"
            assert len(labels[name]) == width+1, name
    strings = list(labels.values())
    phrases, pairs, encoded = dictionary(strings, strings, 128)
    lines = ['.pushseg', '.segment "BANK2_RO"', 'b2_pairs:']
    for i in range(0,len(pairs),16):
        lines.append("  .byte " + ", ".join(map(str,pairs[i:i+16])))
    for name, data in zip(labels, encoded):
        assert b"".join(phrases[n] for n in data) == labels[name]
        lines += [name+":", "  .byte " + ", ".join(map(str,data))]
    return lines + [".popseg"]


def coach_text(source):
    """Each dictionary code expands to two earlier symbols. Limit stack use."""
    strings = [line.encode("ascii") for _, tips, _, _ in cards(source) for line in tips]
    count = len(strings)
    ui = []
    for row in Path("src/lesson_labels.txt").read_text().splitlines():
        name, literal = row.split(" ",1)
        assert literal[0] == literal[-1] == '"' and name not in ui
        if name in ("st_no_improve","st_no_new","st_prev_page"):
            assert len(literal[1:-1]) == (23 if name == "st_prev_page" else 25), name
        if name in ("trn_grad","trn_monitr","trn_pill","trn_bandge","trn_petri"):
            assert len(literal[1:-1]) <= 17, name  # staged instructor width
        if name in ("str_coach_low","str_coach_med","str_coach_hi"):
            assert len(literal[1:-1]) <= 12, name  # speed after the par digit
        ui.append(name)
        strings.append(literal[1:-1].encode("ascii"))
    # Include the terminator in dictionary phrases. It can only appear at
    # the end of a phrase, so the decoder never needs to discard a suffix.
    assert all(32 <= min(line) and max(line) <= 95 for line in strings)
    # Only the three coach lines change sides. Keep UI directions
    # (including LEFT to exit) and words like UPRIGHT literal.
    sides = (b"LEFT", b"RIGHT", b"TAP A TWICE", b"COL 7", b"PRESS A",
             b"RIGHT", b"LEFT", b"NO TURNS", b"COL 2", b"PRESS B")
    stride = len(sides)//2
    terms = re.compile(rb"\b(" + b"|".join(sides[:stride]) + rb")\b")
    for i in range(count):
        if i % 5 in (1,2,3):
            line = strings[i]
            for side in (0,stride):
                shown = terms.sub(lambda m: sides[side+sides.index(m[0])], line)
                assert len(shown) <= 26, shown
            strings[i] = terms.sub(lambda m: bytes([7+sides.index(m[0])]), line)
    # The pause chart shares Bank 1 and the decoder. Substitutions
    # are literal bytes below the printable range, expanded at runtime.
    tokens = ("WHO", "COL", "A", "B", "P1", "P2")
    chart = []
    for row in Path("src/chart_labels.txt").read_text().splitlines():
        name, literal = row.split(" ",1)
        assert name not in chart and literal[0] == literal[-1] == '"'
        text = literal[1:-1]
        for i, token in enumerate(tokens, 1):
            text = text.replace("{" + token + "}", chr(i))
        assert "{" not in text and "}" not in text and "\0" not in text
        chart.append(name)
        ui.append("pcstr_" + name)
        strings.append(text.encode("ascii"))
    # Commentary indexes these adjacent runs by the analysis result.
    for run in (["BURIED", "CHOKED", "NECKD", "NECKB"],
                ["NOCOMBO", "PAIR", "HOR", "VER", "CROSS", "CHAIN", "TWIN", "SPLIT"]):
        start = chart.index(run[0])
        assert chart[start:start+len(run)] == run
    # Substitutions in the first eleven slots are their own byte codes.
    # Side words use ordinary literals only, so they cannot refer back
    # to a direction token when expanded during pause or on a coach card.
    first_glyph = 7 + stride
    assert all(min(word) >= first_glyph for word in sides)
    strings.extend(sides)
    alphabet = bytes(sorted(set(b"".join(strings))))
    assert alphabet[:first_glyph-1] == bytes(range(1, first_glyph))
    code = {c:i for i,c in enumerate(alphabet, 1)}
    strings = [bytes(code[c] for c in line) + b"\0" for line in strings]
    # Shared objectives occur just once in ROM.
    goals = dict.fromkeys(strings[4:count:5])
    packed = [line for i,line in enumerate(strings) if i >= count or i%5 != 4]
    packed.extend(goals)
    literals = len(alphabet) + 1
    phrases, pairs, packed = dictionary(strings, packed, literals)
    for original, encoded in zip(strings, packed):
        assert b"".join(phrases[k] for k in encoded) == original
    packed, side_codes = packed[:-len(sides)], packed[-len(sides):]

    def data(values):
        return "  .byte " + ", ".join(f"${v:02X}" for v in values)

    letters = b"ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    assert alphabet.endswith(letters)
    lines = ['.pushseg', '.segment "BANK1_RO"', 'trn_alphabet:', data(alphabet[first_glyph-1:-len(letters)]),
             f"TRN_LETTER_A = {code[ord('A')]}",
             f"TRN_LITERALS = {literals}"]
    lines.extend(f"T_{token} = {i}" for i, token in enumerate(tokens, 1))
    lines.append(f"TRN_SIDE_COUNT = {stride}")
    words = bytearray()
    indices = []
    for encoded in side_codes:
        if encoded not in words:
            words.extend(encoded)
        indices.append(words.index(encoded))
    assert len(words) < 256
    lines += ["trn_side_offsets:", data(indices), "trn_side_words:", data(words)]
    indexed = [f"trn_line_{i}" for i in range(0, count, 5)]
    for name in chart:
        lines.append(f"S_{name} = {len(indexed)}")
        indexed.append("pcstr_" + name)
    assert len(indexed) <= 256
    for offset in (0, 1):
        lines.append(f"trn_part{offset}:")
        part = pairs[offset::2]
        for start in range(0, len(part), 16):
            lines.append(data(part[start:start+16]))
    # Tips follow the title. The coach advances over each terminator.
    for i in range(count):
        if i % 5 != 4:
            lines += [f"trn_line_{i}:", data(packed[i])]
    # Place the indexed chart messages immediately after the cards so
    # the shared page lookup can spot every wrap from low bytes alone.
    labels = list(zip(ui, packed[count:]))
    for name, encoded in labels[-len(chart):] + labels[:-len(chart)]:
        lines += [name + ":", data(encoded)]

    lines.append("trn_name_lo:")
    for i, label in enumerate(indexed):
        lines.append(f"  .byte <{label}")
        if i:
            lines.append(f'  .assert {label} - {indexed[i-1]} < 256, error, "text record too long"')
    lines.append("trn_name_hi:")
    for label in indexed[::8]:
        lines.append(f"  .byte >{label}")

    # A single window covers every distinct rule. Store identical
    # goals only once, including rules shared by different pages.
    lines.append("trn_goals:")
    offsets = {}
    size = 0
    indices = []
    for record, (_, _, header, _) in zip(packed[4:count:5], cards(source)):
        obj, param, _, *queue, instructor = header.split()
        target = int(param)
        assert 0 <= target <= 7, header
        if obj in ("OBJ_SEND", "OBJ_RELAY", "OBJ_RUN", "OBJ_PULSE"):
            assert target == len(queue)-1, header
            target = 15  # use par for every-drop goals
        rule = (record, obj, target)
        if rule not in offsets:
            offsets[rule] = size
            lines.append(f'  .assert {obj} < 16, error, "lesson objective overflow"')
            lines.append(f"  .byte {obj} | ({target} << 4)")
            lines.append(data(record))
            size += 1 + len(record)
        indices.append(offsets[rule])
    assert max(indices) < 256, "goal outside its lookup window"
    lines += ["trn_obj_offset:", data(indices)]
    return lines + [".popseg"]


def lessons(source):
    for idx, (title, _, header, rows) in enumerate(cards(source)):
        assert int(title.split()[0]) == idx+1, title
        objective, param, speed, *pairs = header.split()
        pairs.pop()  # instructor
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
        if objective == "OBJ_TIME":
            assert 4 <= int(param) <= 6, (title, "deadline outside trn_limit")
        yield title, objective, int(param), int(speed), pills, board


def assemble(source):
    lines = coach_text(source) + case_text()
    roster = ("GRAD","MONITR","PILL","BANDGE","PETRI")
    lines.append("trn_budgets:")
    for _, _, header, _ in cards(source):
        _, _, speed, *queue, instructor = header.split()
        budget = len(queue)-1
        assert 1 <= budget <= 7 and 0 <= int(speed) <= 2
        lines.append(f"  .byte {(int(speed) << 6) | (budget << 3) | roster.index(instructor)}")
    paths = [list(map(int, row.split("#")[0].split()))
             for row in Path("src/lesson_paths.txt").read_text().splitlines()
             if row.split("#")[0].strip()]
    assert all(len(path)==5 for path in paths)
    assert sorted(sum(paths, [])) == list(range(1, 1+len(list(cards(source)))))
    lines += [f'.assert PATH_COUNT = {len(paths)}, error, "incomplete paths"', "trn_paths:"]
    for stage in zip(*paths):
        lines.append("  .byte " + ", ".join(str(n-1) for n in stage))
    lines.append('.segment "BANK2_RO"')
    for idx, (title, obj, param, speed, queue, board) in enumerate(lessons(source)):
        cells = [(i,v) for i,v in enumerate(board) if v]
        count, data = pack_cells(cells)
        assert len(pack_queue(queue)) + count < 256, title
        lines += [f"; {title}",
                  f"trn_rec_{idx}:",
                  "  .byte " + ", ".join(map(str, pack_queue(queue)))]
        for start in range(0, len(data), 12):
            lines.append("  .byte " + ", ".join(f"${v:02X}" for v in data[start:start+12]))
    lines.append(f'.assert TRN_LESSONS = {idx+1}, error, "wrong lesson count"')
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    Path("build").mkdir(exist_ok=True)
    Path("build/lesson_data.inc").write_text(assemble(Path("src/lessons.txt").read_text()))
