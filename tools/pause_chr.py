# Pause-screen tiles for pattern table 1 (BG only while paused).
# Slots avoid tiles that grok/menu-polish redefines or shows on its setup
# screen, so the two pattern-table-1 uses can be merged later.
# Use the unused highlight slot for [ so ASCII # can label case numbers.
PT_TL, PT_TR, PT_BL, PT_BR = 0x22, 0xDB, 0x24, 0x25
PT_H, PT_V = 0x2C, 0x27
PT_ML, PT_MR = 0x2A, 0xDC          # left / right tee (divider joins outer frame)
PT_BAR = [0x3B, 0x3C, 0x3D]        # meter cell in colour 1, 2, 3
PT_EMPTY, PT_HALF = 0x3F, 0x40
PT_CROSS, PT_PILL = 0x5B, 0x5C
PT_VIRUS = [0x5D, 0x5F, 0x60]      # small virus in colour 1, 2, 3
PT_SOLID = 0x12                   # solid block, colour 3
_inv_slots = [0x77,0x78,0x79,0x7A,0x7B,0x7C,0x7D,0x7E,0x7F,0x72,0x74]
INV = {c: t for c, t in zip("ADENOPRSUW-", _inv_slots)}
INV[' '] = PT_SOLID
_bold_slots = list(range(0x13, 0x20)) + [0x61, 0x62, 0x63, 0x64]
BOLD = {c: t for c, t in zip("ABCDEGILNOPRSTUVX12", _bold_slots)}

def pause_chr(tiles):
    pt = [[row[:] for row in t] for t in tiles]
    def put(t, rows):
        assert len(rows) == 8 and all(len(r) == 8 for r in rows), (hex(t), rows)
        pt[t] = [[0 if c in " ." else int(c) for c in row] for row in rows]
    put(PT_TL,  ["........","........","..333333","..333333","..33....","..33....","..33....","..33...."])
    # Right-hand corners/tee: the vertical stroke sits in pixel columns 2..3,
    # exactly where PT_V draws it, so the right border is one straight line.
    # (They used to mirror the left tiles with the stroke in columns 4..5,
    # which jogged the right border 2 px outward at every corner and divider.)
    put(PT_TR,  ["........","........","3333....","3333....","..33....","..33....","..33....","..33...."])
    put(PT_BL,  ["..33....","..33....","..33....","..33....","..333333","..333333","........","........"])
    put(PT_BR,  ["..33....","..33....","..33....","..33....","3333....","3333....","........","........"])
    put(PT_H,   ["........","........","33333333","33333333","........","........","........","........"])
    put(PT_V,   ["..33...."]*8)
    put(PT_ML,  ["..33....","..33....","..333333","..333333","..33....","..33....","..33....","..33...."])
    # Reserve ASCII + for goals and simultaneous controls. Like
    # the top-right corner, the tee takes an unused highlight slot.
    assert all(v == 2 for row in pt[PT_MR] for v in row)
    put(ord("+"), ["........", "...1....", "...1....", ".11111..",
                   "...1....", "...1....", "........", "........"])
    put(PT_MR,  ["..33....","..33....","3333....","3333....","..33....","..33....","..33....","..33...."])
    # Training and Case Files both print ASCII & in this pattern table.
    # Move the rule to the former dotted leader and keep $26 printable.
    put(ord("#"), [
        "..1.1...",
        "..1.1...",
        ".11111..",
        "..1.1...",
        ".11111..",
        "..1.1...",
        "..1.1...",
        "........"])
    put(ord("&"), [
        "..11....",
        ".1..1...",
        ".1..1...",
        "..11....",
        ".1.1.1..",
        ".1..1...",
        "..11.1..",
        "........"])

    for c, t in zip("123", PT_BAR):
        put(t, ["........", "........"] + ["." + c*6 + "."]*4 + ["........", "........"])
    put(PT_EMPTY, ["........", "........", ".333333.", ".3....3.", ".3....3.", ".3....3.", ".333333.", "........"])
    put(PT_HALF,  ["........", "........", ".333333.", ".333..3.", ".333..3.", ".333..3.", ".333333.", "........"])
    put(PT_CROSS, ["........", "..3333..", "..3333..", "33333333", "33333333", "..3333..", "..3333..", "........"])
    put(PT_PILL,  ["........", "........", "..333333", ".33..333", ".3333.33", "..333333", "........", "........"])
    put(PT_VIRUS[0], ["..1..1..", ".111111.", "1.11.11.", "11111111", ".111111.", ".1....1.", "1......1", "........"])
    for i, c in enumerate("23"):
        src = pt[PT_VIRUS[0]]
        pt[PT_VIRUS[i+1]] = [[int(c) if v else 0 for v in row] for row in src]
    put(PT_SOLID, ["33333333"]*8)
    for ch, t in INV.items():
        if ch == ' ':
            continue
        src = tiles[ord(ch)]
        pt[t] = [[3 if src[y][x] == 0 else 0 for x in range(8)] for y in range(8)]
    for ch, t in BOLD.items():
        src = tiles[ord(ch)]
        out = [[0]*8 for _ in range(8)]
        for y in range(8):
            for x in range(8):
                if src[y][x]:
                    out[y][x] = 3
                    if x + 1 < 8 and not src[y][x+1]:
                        out[y][x+1] = 3
        pt[t] = out
    return pt

def tile_bytes(pt):
    out = bytearray()
    for t in pt:
        out += bytes(sum(((t[y][x] & 1) << (7 - x)) for x in range(8)) for y in range(8))
        out += bytes(sum((((t[y][x] >> 1) & 1) << (7 - x)) for x in range(8)) for y in range(8))
    return bytes(out)
