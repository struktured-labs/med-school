#!/usr/bin/env python3
"""Generate Med School CHR + nametables. All art is original, drawn here as ASCII."""
import sys, os
OUT = sys.argv[1] if len(sys.argv) > 1 else "build"
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- 5x7 font (original)
FONT = {
' ': ["     "]*7,
'0': [" ### ","#   #","#  ##","# # #","##  #","#   #"," ### "],
'1': ["  #  "," ##  ","  #  ","  #  ","  #  ","  #  "," ### "],
'2': [" ### ","#   #","    #","  ## "," #   ","#    ","#####"],
'3': ["#### ","    #","    #"," ### ","    #","    #","#### "],
'4': ["   # ","  ## "," # # ","#  # ","#####","   # ","   # "],
'5': ["#####","#    ","#### ","    #","    #","#   #"," ### "],
'6': [" ### ","#    ","#    ","#### ","#   #","#   #"," ### "],
'7': ["#####","    #","   # ","  #  "," #   "," #   "," #   "],
'8': [" ### ","#   #","#   #"," ### ","#   #","#   #"," ### "],
'9': [" ### ","#   #","#   #"," ####","    #","    #"," ### "],
'A': [" ### ","#   #","#   #","#####","#   #","#   #","#   #"],
'B': ["#### ","#   #","#   #","#### ","#   #","#   #","#### "],
'C': [" ### ","#   #","#    ","#    ","#    ","#   #"," ### "],
'D': ["#### ","#   #","#   #","#   #","#   #","#   #","#### "],
'E': ["#####","#    ","#    ","#### ","#    ","#    ","#####"],
'F': ["#####","#    ","#    ","#### ","#    ","#    ","#    "],
'G': [" ### ","#   #","#    ","# ###","#   #","#   #"," ####"],
'H': ["#   #","#   #","#   #","#####","#   #","#   #","#   #"],
'I': [" ### ","  #  ","  #  ","  #  ","  #  ","  #  "," ### "],
'J': ["  ###","   # ","   # ","   # ","   # ","#  # "," ##  "],
'K': ["#   #","#  # ","# #  ","##   ","# #  ","#  # ","#   #"],
'L': ["#    ","#    ","#    ","#    ","#    ","#    ","#####"],
'M': ["#   #","## ##","## ##","# # #","# # #","#   #","#   #"],
'N': ["#   #","##  #","# # #","#  ##","#   #","#   #","#   #"],
'O': [" ### ","#   #","#   #","#   #","#   #","#   #"," ### "],
'P': ["#### ","#   #","#   #","#### ","#    ","#    ","#    "],
'Q': [" ### ","#   #","#   #","#   #","# # #","#  # "," ## #"],
'R': ["#### ","#   #","#   #","#### ","# #  ","#  # ","#   #"],
'S': [" ### ","#   #","#    "," ### ","    #","#   #"," ### "],
'T': ["#####","  #  ","  #  ","  #  ","  #  ","  #  ","  #  "],
'U': ["#   #","#   #","#   #","#   #","#   #","#   #"," ### "],
'V': ["#   #","#   #","#   #","#   #","#   #"," # # ","  #  "],
'W': ["#   #","#   #","# # #","# # #","## ##","## ##","#   #"],
'X': ["#   #","#   #"," # # ","  #  "," # # ","#   #","#   #"],
'Y': ["#   #","#   #"," # # ","  #  ","  #  ","  #  ","  #  "],
'Z': ["#####","    #","   # ","  #  "," #   ","#    ","#####"],
'!': ["  #  ","  #  ","  #  ","  #  ","  #  ","     ","  #  "],
'-': ["     ","     ","     ","#####","     ","     ","     "],
'.': ["     ","     ","     ","     ","     ","  ## ","  ## "],
':': ["     ","  ## ","  ## ","     ","  ## ","  ## ","     "],
'>': [" #   ","  #  ","   # ","    #","   # ","  #  "," #   "],
'/': ["    #","    #","   # ","  #  "," #   ","#    ","#    "],
'(': ["   # ","  #  "," #   "," #   "," #   ","  #  ","   # "],
')': [" #   ","  #  ","   # ","   # ","   # ","  #  "," #   "],
}

tiles = [[[0]*8 for _ in range(8)] for _ in range(256)]

def put_glyph(t, rows, col=1, shadow=0):   # Dec 2026: no drop shadow (crisp 1px strokes)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == '#':
                tiles[t][y][x + 1] = col
    if shadow:                       # 1px drop shadow (colour 2) down-right
        for y in range(6, -1, -1):
            for x in range(6, -1, -1):
                if tiles[t][y][x] == col and tiles[t][y + 1][x + 1] == 0:
                    tiles[t][y + 1][x + 1] = shadow

for ch, g in FONT.items():
    put_glyph(ord(ch), g)

def art(t, rows):
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            tiles[t][y][x] = 0 if ch in ' .' else int(ch)

# --------------------------------------------------------------- pill + germ shapes
# '1' = body colour (swapped per colour), '3' never used here; highlights use 0 holes.
SHAPES = {
 # Dec 2026 hand-pixeled redraw: every half has a 1px backdrop outline on its open sides, a
 # 2px shine streak (backdrop hole) along its lit top / left edge, and a 1px seam groove that stays bridged at the two outer
 # rows, so two halves of one capsule read as joined while two same-coloured capsules (or loose
 # halves) next to each other are always split by a full 2px gap. One colour per tile, no new colours.
 0: ["        ","  1111  "," 1  111 "," 111111 "," 111111 "," 111111 ","  1111  ","        "],  # single / orphan
 1: ["        ","  111111"," 1  111 "," 111111 "," 111111 "," 111111 ","  111111","        "],  # left half: groove col 7, bridged rows 1/6
 2: ["        ","111111  ","1  1111 ","1111111 ","1111111 ","1111111 ","111111  ","        "],  # right half: seam col 0 solid
 3: ["        ","  1111  "," 1 1111 "," 1 1111 "," 111111 "," 111111 "," 111111 "," 1    1 "],  # top half: groove row 7, bridged cols 1/6
 4: [" 111111 "," 1 1111 "," 1 1111 "," 111111 "," 111111 "," 111111 ","  1111  ","        "],  # bottom half: seam row 0 solid
 5: ["  1  1  "," 111111 ","1 1  1 1","11111111","11    11"," 111111 "," 1    1 ","1      1"],  # germ idle: eyes + mouth as holes
 6: ["1 1  1 1","  1  1  ","1 1  1 1","  1  1  ","11    11","  1  1  ","1  11  1"," 1    1 "],  # pop: same face breaking into bits
}
for shape, rows in SHAPES.items():
    for color in (1, 2, 3):
        t = 0x80 + shape * 4 + color
        art(t, [r.replace('1', str(color)) for r in rows])

# virus wiggle frames 1 and 2 (frame 0 = SHAPES[5]); tiles $60+c / $64+c
VFR = [
 # wiggle 1: lean left, left foot out; both eye holes kept
 [" 1  1   "," 11111  ","1 1  1 1","1111111 ","1    11 "," 11111  ","1    1  ","1     1 "],
 # wiggle 2: lean right, right foot out; both eye holes kept
 ["   1  1 ","  11111 ","1 1  1 1"," 1111111"," 11    1","  11111 ","  1    1"," 1     1"],
]
for f, rows in enumerate(VFR):
    for color in (1, 2, 3):
        art(0x60 + f * 4 + color, [r.replace('1', str(color)) for r in rows])
# wallpaper (palette 2, colour 1): sparse medical crosses on a diagonal lattice
art(0x68, ["1       ","        ","  1     ","        ","    1   ","        ","      1 ","        "])   # dotted lattice
art(0x69, ["        ","      1 ","        ","    1   ","        ","  1     ","        ","1       "])
art(0x5E, ["   1    ","  121   ","   1    ","        ","        ","        ","        ","        "])   # lattice node: small cross
# bold 2px "!" for the spawn-blocked warning sprite in the bottle neck (sprite palette 0, colour 1 = red)
art(0x72, ["  1111  ","  1111  ","  1111  ","   11   ","   11   ","        ","   11   ","   11   "])
# menu: thin section rule + solid fill for the cursor-row highlight sprite (colour 1)
art(0x73, ["        ","        ","        ","22222222","33333333","        ","        ","        "])
art(0x74, ["        ","        ","        ","        ","        ","        ","11111111","11111111"])
# panel frame (colour 3 outer line, colour 2 inner line)
art(0x6A, ["        ","        ","  333333","  322222","  32    ","  32    ","  32    ","  32    "])
art(0x6B, ["        ","        ","33333333","22222222","        ","        ","        ","        "])
art(0x6C, ["        ","        ","333333  ","222223  ","    23  ","    23  ","    23  ","    23  "])
art(0x6D, ["  32    "]*8)
art(0x6E, ["    23  "]*8)
art(0x6F, ["  32    ","  32    ","  32    ","  32    ","  322222","  333333","        ","        "])
art(0x70, ["        ","        ","        ","        ","22222222","33333333","        ","        "])
art(0x71, ["    23  ","    23  ","    23  ","    23  ","222223  ","333333  ","        ","        "])

# --------------------------------------------------------------- avatars (16x16, original)
# 0 = transparent, 1 red, 2 yellow, 3 blue (sprite palette 0).  Tiles $E0 + 4*n: TL TR BL BR.
AVATARS = [
 ("GRADCAP", [   # grad-cap virus mascot
  "      3333      ", "   3333333333   ", "333333333333333 ", "   3333333333 2 ",
  "    11111111  2 ", "   1111111111 22", "  111221122111  ", "  111221122111  ",
  " 11111111111111 ", " 11111111111111 ", "  111122221111  ", "  111112211111  ",
  "   1111111111   ", "  1 11111111 1  ", " 1   1    1   1 ", "                "]),
 ("MONITOR", [   # heart-monitor robot with headphones
  "    11111111    ", "   1        1   ", "  11 333333 11  ", " 111333333331111",
  " 111322333331111", " 113323233331 1 ", "  13333233233   ", "  13333332333   ",
  "   3333333333   ", "    22222222    ", "    2 2222 2    ", "   22 2222 22   ",
  "      2222      ", "     22  22     ", "    222  222    ", "                "]),
 ("CAPSULE", [   # capsule with a stethoscope (clearer split + continuous tube)
  "     111222     ", "    1111222 3   ", "   11111222233  ", "   1133122333   ",
  "   11331223  3  ", "   11111222  3  ", "   11111222  3  ", "   11111222 3   ",
  "   111112223    ", "   11111222     ", "    1113222     ", "    1113332     ",
  "     33333      ", "    3     3     ", "    3     33    ", "     33333 33   "]),
 ("BANDAGE", [   # walking bandage (new design)
  "                ", "   2222222222   ", "  222222222222  ", "  22 2 22 2 22  ",
  "  222222222222  ", "  2213222213 2  ", "  221322221322  ", "  222222222222  ",
  "  222211112222  ", "  22 2 22 2 22  ", "  222222222222  ", "   2222222222   ",
  "    22    22    ", "    22    22    ", "   222    222   ", "                "]),
 ("PETRI", [     # petri-dish slime (new design)
  "                ", "      1111      ", "    11111111    ", "   1122112211   ",
  "   1122112211   ", "   1111111111   ", "  111111111111  ", "  111133331111  ",
  " 11111111111111 ", "3333333333333333", "3              3", "3  2   2   2   3",
  " 33333333333333 ", "                ", "                ", "                "]),
]
for n, (name, rows) in enumerate(AVATARS):
    assert len(rows) == 16 and all(len(r) == 16 for r in rows), name
    for q, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
        art(0xE0 + n * 4 + q, [rows[oy + y][ox:ox + 8] for y in range(8)])

# Review brackets sit in the empty border around each locked half.
# Flip the open end for the opposite half. A neck clip leaves one cell.
art(0x7C, ["333     ", "3       ", "3       ", "        ",
           "        ", "3       ", "3       ", "333     "])
art(0x7D, ["        ", "        ", "        ", "        ",
           "        ", "3      3", "3      3", "333  333"])
art(0x7E, ["333  333", "3      3", "3      3", "        ",
           "        ", "3      3", "3      3", "333  333"])

# RANDOM character placeholder on the setup menu: a question mark in avatar slot 5.
# Tiles $78-$7B (sprite pattern table 0; unused by gameplay BG and sprites). $F4-$FF belong to the
# Training/Puzzle professor tutor, so the preview cannot use avatar slot 5's natural $F4-$F7.
QUESTION = [
  "                ",
  "     333333     ",
  "   3333333333   ",
  "  3333    3333  ",
  "  333      333  ",
  "           333  ",
  "          333   ",
  "        3333    ",
  "       333      ",
  "       333      ",
  "       333      ",
  "                ",
  "       333      ",
  "       333      ",
  "                ",
  "                ",
]
for q, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
    art(0x78 + q, [QUESTION[oy + y][ox:ox + 8] for y in range(8)])

# win / lose pose frames per avatar (original art, sprite palette 0)
POSES = [  # (win, lose) per avatar, 16x16, 0/space transparent, 1 red 2 yellow 3 blue
 ("GRADCAP", [
  "     3333   2   ", "  3333333333 2  ", "      22        ", "                ",
  "1   11111111   1", " 1 1111111111 1 ", "  112221122211  ", "  111111111111  ",
  " 11113333331111 ", " 11111111111111 ", "  111111111111  ", "   1111111111   ",
  "    11    11    ", "   11      11   ", "  11        11  ", "                "], [
  "                ", "        2       ", "     3333    2  ", "  3333333333  2 ",
  " 333333333333   ", "  1113333311    ", "  111111111111  ", "  111111111111  ",
  " 11111222211111 ", " 11112111121111 ", "  111111111111  ", "   1111111111   ",
  "    11111111    ", "   1  11  1     ", "  1    11   1   ", "                "]),
 ("MONITOR", [
  "2              2", " 2  11111111  2 ", "  21        12  ", "  1 33333333 1  ",
  " 1133 3333 3311 ", " 1133 3  3 3311 ", " 1133 3333 3311 ", "  133      331  ",
  "   3333333333   ", "    22222222    ", "    21122112    ", "    21111112    ",
  "     211112     ", "     22  22     ", "    222  222    ", "                "], [
  "                ", "                ", "    11111111    ", "   1        1   ",
  "  11 333333 11  ", " 111323323231111", " 111332333231111", " 113323233231 1 ",
  "  13333333333   ", "  12222222222   ", "   3333333333   ", "    22222222    ",
  "   222 22 222   ", "  22   22   22  ", "      2222      ", "                "]),
 ("CAPSULE", [
  " 2   111222   2 ", "    1111222  3  ", "2  111112222  32", "   113312233  3 ",
  "   11331223   3 ", "   11111222   3 ", "   11111222  3  ", " 3 111112223 3  ",
  "  3111112223    ", "   31111222     ", "    3131322     ", "    3311322     ",
  "     3     3    ", "                ", "   2        2   ", "                "], [
  "                ", "                ", "                ", "           3    ",
  "          33    ", "  11112222  3   ", " 1111122222  3  ", " 1133112232  3  ",
  " 1111112222  3  ", "  11112222  3   ", "      333333    ", "     3      3   ",
  "     3      33  ", "      333333 33 ", "                ", "                "]),
 ("BANDAGE", [
  "2              2", " 22          22 ", "  22222222222   ", "  222222222222  ",
  "  22 2 22 2 22  ", "  2232222232 2  ", "  223332233322  ", "  2232222232 2  ",
  "  222222222222  ", "  222111111222  ", "  22 211112 22  ", "  222222222222  ",
  "   2222222222   ", "    22    22    ", "   222    222   ", "                "], [
  "                ", "                ", "                ", "                ",
  "     222222     ", "   2222222222   ", "  22  2222  22  ", "  2231    1322  ",
  "  222 1111 222  ", "   2222222222   ", "   22 2222 22   ", "  222      222  ",
  " 22  22  22  22 ", "2222222222222222", "                ", "                "]),
 ("PETRI", [
  "   1   11   1   ", "   11 1111 11   ", "   1111111111   ", "   1122112211   ",
  "   1222112221   ", "   1111111111   ", "  111111111111  ", "  111333333111  ",
  " 11111333311111 ", "3333333333333333", "3              3", "3  2   2   2   3",
  " 33333333333333 ", "                ", "                ", "                "], [
  "                ", "                ", "                ", "                ",
  "                ", "     111111     ", "   1111111111   ", "  1122 11 2211  ",
  "  111 1111 111  ", "  111111111111  ", "3333333333333333", "3              3",
  "3  2   2   2   3", " 33333333333333 ", "                ", "                "]),
]

POSE_TILES = [0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18, 0x1C, 0xA8, 0xAC]  # win0, lose0, win1, ...
for n, (name, win, lose) in enumerate(POSES):
    for k, rows in enumerate((win, lose)):
        assert len(rows) == 16 and all(len(r) == 16 for r in rows), name
        base = POSE_TILES[n * 2 + k]
        for q, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
            art(base + q, [rows[oy + y][ox:ox + 8] for y in range(8)])

# bottle: glass tube (palette 1: 1 white highlight, 2 grey, 3 light-blue rim)
# sharper 1px white highlight (was a 2px white band)
V = "  3122  "
art(0xA0, [V]*8)
art(0xA1, ["        ","        ","33333333","11111111","22222222","22222222","        ","        "])
art(0xA2, ["        ","        ","  333333","  311111","  312222","  312222",V,V])
art(0xA3, ["        ","        ","333333  ","111113  ","222213  ","222213  ",V,V])
art(0xA4, [V,V,"  333333","  311111","  322222","  222222","        ","        "])
art(0xA5, [V,V,"333333  ","111113  ","222222  ","222222  ","        ","        "])

# big 2x title letters with red drop-shadow, colour 2 face
BIG = "MEDSCHOL"
for i, ch in enumerate(BIG):
    g = FONT[ch]
    canvas = [[0]*16 for _ in range(16)]
    for y in range(7):
        for x in range(5):
            if g[y][x] == '#':
                for dy in range(2):
                    for dx in range(2):
                        yy, xx = 1 + y*2 + dy, 2 + x*2 + dx
                        if yy+1 < 16 and xx+1 < 16 and canvas[yy+1][xx+1] == 0:
                            canvas[yy+1][xx+1] = 1
                        canvas[yy][xx] = 2
    base = 0xC0 + i * 4
    for q, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
        for y in range(8):
            for x in range(8):
                tiles[base + q][y][x] = canvas[oy + y][ox + x]

# Dec 2026 battle polish: quilted-diamond backdrop for the battle screens (original, hand-drawn).
# One 16x16 metatile = tiles $B0 (TL) $B1 (TR) $B2 (BL) $B3 (BR), drawn in BG palette 2:
# colour 1 = field, 0 = dark seam (backdrop), 2 = soft bevel under each seam, 3 = small cross in every diamond.
# Palette 2 is swapped per stage at round start (stage_palette in src/main.s), so the same tiles
# come out navy / teal / indigo / forest / umber. The bottle interior and the HUD panels stay plain.
QUILT = [
  ".211111333111111",
  "2.1111113111111.",
  "11.11111111111.2",
  "111.111111111.21",
  "1111.1111111.211",
  "11111.11111.2111",
  "111111.111.21111",
  "1111111.1.211111",
  "11111111.2111111",
  "1111111.2.111111",
  "111111.211.11111",
  "11111.21111.1111",
  "1111.2111111.111",
  "111.211111111.11",
  "11.21111111111.1",
  "1.2111113111111.",
]
for q, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
    art(0xB0 + q, [QUILT[oy + y][ox:ox + 8] for y in range(8)])

# Dec 2026 battle polish: match-win trophies beside the VS cards (original, hand-drawn).
# 16x16 gold cup with a medical-cross emblem, BG palette 3 (1 white glint, 2 orange shade/cross,
# 3 pale-gold body). TROPHY = $B4-$B7 (TL TR BL BR), TROPHY_EMPTY (outline slot) = $B8-$BB.
TROPHY = [
  "................",
  "..113333333332..",
  ".22313333333222.",
  "2..3133223332..2",
  "2..3132222332..2",
  "2..3132222332..2",
  ".22313322333222.",
  "....31322332....",
  ".....333332.....",
  "......3332......",
  ".......32.......",
  ".......32.......",
  ".....133332.....",
  "....22222222....",
  "................",
  "................",
]
TROPHY_EMPTY = [
  "................",
  "..222222222222..",
  ".22..........22.",
  "2..2........2..2",
  "2..2........2..2",
  "2..2........2..2",
  ".222........222.",
  "....2......2....",
  ".....2....2.....",
  "......2..2......",
  ".......22.......",
  ".......22.......",
  ".....22..22.....",
  "....22222222....",
  "................",
  "................",
]
for base, rows in ((0xB4, TROPHY), (0xB8, TROPHY_EMPTY)):
    for q, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
        art(base + q, [rows[oy + y][ox:ox + 8] for y in range(8)])

# The setup screen uses pattern table 1 for its background (sprites stay in table 0).
# This gives every menu character an exact one-row highlighted counterpart without
# changing gameplay graphics or spilling 16x16 attribute colours into adjacent rows.
MENU_LEFT, MENU_RIGHT, MENU_CURSOR = 0x80, 0x81, 0x82
MENU_LARROW, MENU_RARROW, MENU_DIGIT = 0x83, 0x84, 0x85
MENU_RULE, MENU_DIAMOND, MENU_END = 0x73, 0x75, 0x76
MENU_HEADERS = ("MED SCHOOL", "STAGE SELECT", "PLAYER 1", "PLAYER 2", "OPTIONS")
MENU_HEAD_CHARS = "".join(dict.fromkeys(c for h in MENU_HEADERS for c in h if c != " "))
assert len(MENU_HEAD_CHARS) <= 32

def menu_chr():
    mt = [[row[:] for row in t] for t in tiles]
    def put(t, rows):
        assert len(rows) == 8 and all(len(r) == 8 for r in rows), (hex(t), rows)
        mt[t] = [[0 if c in " ." else int(c) for c in row] for row in rows]

    for c in range(0x80, 0x100):
        put(c, ["22222222"] * 8)
    for ch in FONT:
        c = ord(ch)
        mt[c | 0x80] = [[0 if tiles[c][y][x] else 2 for x in range(8)] for y in range(8)]

    put(MENU_LEFT, [
        "   22222",
        "  222222",
        " 2222222",
        " 2222222",
        " 2222222",
        " 2222222",
        "  222222",
        "   22222"])
    put(MENU_RIGHT, [r[::-1] for r in [
        "   22222",
        "  222222",
        " 2222222",
        " 2222222",
        " 2222222",
        " 2222222",
        "  222222",
        "   22222"]])
    put(MENU_CURSOR, [
        "22022222",
        "22002222",
        "22000222",
        "22000022",
        "22000222",
        "22002222",
        "22022222",
        "22222222"])
    put(MENU_LARROW, [
        "22222222",
        "22202222",
        "22002222",
        "20002222",
        "22002222",
        "22202222",
        "22222222",
        "22222222"])
    put(MENU_RARROW, [
        "22222222",
        "22220222",
        "22220022",
        "22220002",
        "22220022",
        "22220222",
        "22222222",
        "22222222"])
    for i, ch in enumerate("0123456789ABCDEF"):
        c = ord(ch)
        # Selected seed digit: gold character on black, cut out of the gold bar.
        mt[MENU_DIGIT + i] = [[2 if tiles[c][y][x] else 0 for x in range(8)] for y in range(8)]

    for i, ch in enumerate(MENU_HEAD_CHARS):
        mt[i] = [[2 if v else 0 for v in row] for row in tiles[ord(ch)]]

    put(MENU_RULE, [
        "        ",
        "        ",
        "        ",
        "33333333",
        "        ",
        "        ",
        "        ",
        "        "])
    put(MENU_DIAMOND, [
        "        ",
        "   2    ",
        "  222   ",
        " 22222  ",
        "  222   ",
        "   2    ",
        "        ",
        "        "])
    put(MENU_END, [
        "        ",
        "        ",
        "        ",
        "33332   ",
        "        ",
        "        ",
        "        ",
        "        "])

    # Uniform blue frame with a quieter inner edge; menu-only copies.
    frame = {
      0x6A: ["        ","        ","   33333","  3     ","  3     ","  3     ","  3     ","  3     "],
      0x6B: ["        ","        ","33333333","        ","        ","        ","        ","        "],
      0x6C: ["        ","        ","33333   ","     3  ","     3  ","     3  ","     3  ","     3  "],
      0x6D: ["  3     "]*8,
      0x6E: ["     3  "]*8,
      0x6F: ["  3     ","  3     ","  3     ","  3     ","  3     ","   33333","        ","        "],
      0x70: ["        ","        ","        ","        ","        ","33333333","        ","        "],
      0x71: ["     3  ","     3  ","     3  ","     3  ","     3  ","33333   ","        ","        "],
    }
    for t, rows in frame.items():
        put(t, rows)
    return mt


# Cartoon professor tutor (Training / Puzzle), original hand-drawn 16x24, three poses.
# Head rows: 1 auburn hair, 2 skin, 3 outline/glasses (sprite palette 2).
# Body row: 1 coat shade, 2 white coat, 3 teal scrubs/stethoscope (sprite palette 3).
# All poses share hair. The worried pose also shares the neutral coat.
TUTOR_POSES = [
 ('IDLE', [
  ".....11...11....",
  "...1.111.111.1..",
  "..1111111111111.",
  ".11111111111111.",
  ".11111111111111.",
  "..111111111111..",
  "..112222222211..",
  "..321222222123..",
  "..33333333333.3.",
  "..32332233223.3.",
  "..32332233223.3.",
  "..33332233333.3.",
  "..23222222232.3.",
  "...32233322333..",
  "...332222233....",
  ".....3223.......",
  "....33333333....",
  "..222233332222..",
  ".22223233232222.",
  ".22223222232222.",
  ".21223222232212.",
  ".21222322322212.",
  ".21122222222212.",
  ".11122222222111.",
 ]),
 ('WORRIED', [
  "...3333333333.3.",
  "..33223332233.3.",
  "..32332233223.3.",
  "..33332233333.3.",
  "..23223332232.3.",
  "...32322232333..",
  "...332222233....",
  ".....3223.......",
 ]),
 ('CHEER', [
  "..33333333333.3.",
  "..33332233323.3.",
  "..32332233223.3.",
  "..33332233333.3.",
  "..23222222232.3.",
  "...32333332333..",
  "...332333233....",
  ".....3333.......",
  "22..33333333..22",
  "222.223333222.22",
  ".22223233232222.",
  "..222322223222..",
  "..212322223212..",
  "..212232232212..",
  "..211222222112..",
  "..111222222111..",
 ]),
]
for (_base, _height), (_name, _rows) in zip(((0xF4,24),(0xFA,8),(0xFC,16)), TUTOR_POSES, strict=True):
    assert len(_rows) == _height and all(len(r) == 16 for r in _rows), _name
    for _q in range(_height // 4):
        _oy, _ox = (_q // 2) * 8, (_q % 2) * 8
        art(_base + _q, [_rows[_oy + y][_ox:_ox + 8] for y in range(8)])

def embed_times(out):
    # One unused gameplay tile, then unused menu highlight slots.
    # Neither the playfield nor sprites use the table-one highlights.
    import json
    from pathlib import Path
    slots = [0xa6, *range(0x195,0x19c), *range(0x1a2,0x1a8), *range(0x1aa,0x1ad),
             0x1bb,0x1bc,0x1bd,0x1bf,0x1c0,0x1dd,0x1de,0x1df,*range(0x1f8,0x1ff)]
    assert len(set(slots)) == len(slots) == 32
    for slot in slots:
        assert out[16*slot:16*(slot+1)] == bytes(8)+bytes([255 if slot>255 else 0])*8
    rows = Path("src/robot_frames.txt").read_text().splitlines()
    cases = json.loads(Path("test/puzzle_solutions.json").read_text())
    assert len(rows) == len(cases) == 252
    for i, (row, case) in enumerate(zip(rows, cases)):
        normal, still = (10*int(t)//9 for t in row.split())
        base = normal - 64*case["par"]
        assert 0 <= base < 512 and 0 <= normal-still < 128
        offset = slots[i//8]*16 + 2*(i%8)
        out[offset:offset+2] = (base&255, (base>>8) | ((normal-still)<<1))
    with open(f"{OUT}/time_slots.inc","w") as table:
        for op in "<>":
            table.write("  .byte "+",".join(f"{op}${slot*16:04X}" for slot in slots)+"\n")


def chr_bytes():
    out = bytearray()
    for t in tiles:
        lo = bytes(sum(((t[y][x] & 1) << (7 - x)) for x in range(8)) for y in range(8))
        hi = bytes(sum((((t[y][x] >> 1) & 1) << (7 - x)) for x in range(8)) for y in range(8))
        out += lo + hi
    # second pattern table: shared by the setup menu (grok/menu-polish) and the
    # pause commentary screen (grok/pause-commentary), both of which select BG
    # pattern table 1. Starts as the menu table (a copy of table 0 plus the
    # menu-only highlight, heading and frame tiles), then adds the pause
    # frames, meters, icons and two extra fonts in slots the menu leaves alone.
    from pause_chr import pause_chr, tile_bytes
    # Invert button glyphs on the live HUD without changing nearby
    # bottle palettes. These spare slots belong only to table zero.
    for slot, key in zip((0xbc, 0xbd, 0xbe, 0xbf, 0x75, 0x76, 0x77, 0xdd,
                          0x22, 0x23, 0x24, 0x25), "BSTARELCDOWN"):
        pos = 16 * slot
        assert not any(out[pos:pos+16]), hex(slot)
        # Six ink rows leave a light border above and below the glyph.
        glyph = tiles[ord(key)]
        cap = [[1]*8] + [[int(not pixel) for pixel in glyph[y]]
                         for y in (0, 1, 3, 4, 5, 6)] + [[3]*8]
        out[pos:pos+16] = tile_bytes([cap])
    # The pause strip fits PLAN and two pairs on the first line.
    glyph = [[2 if p == '#' else 0 for c in "PLAN" for p in FONT[c][y]+" "]
             for y in range(7)] + [[0]*24]
    for i, slot in enumerate((0x26,0x27,0x2a)):
        pos = 16*slot
        assert not any(out[pos:pos+16])
        out[pos:pos+16] = tile_bytes([[row[i*8:i*8+8] for row in glyph]])
    menu = pause_chr(menu_chr())
    # The same controller instructions appear in both background tables.
    # Slots $9C..$9F follow the final pop frame and are unused by setup.
    for i, key in enumerate("LRAB", 0x9c):
        assert not any(map(any, tiles[i])) and all(p == 2 for row in menu[i] for p in row)
        if key in "LR":
            arrow = (0, 8, 24, 56, 120, 56, 24, 8)
            cap = [[int(not (row & (128 >> x))) for x in range(8)] for row in arrow]
            if key == "R":
                cap = [row[::-1] for row in cap]
        else:
            cap = [[1]*8] + [[int(not p) for p in tiles[ord(key)][y]]
                             for y in (0, 1, 3, 4, 5, 6)] + [[1]*8]
        menu[i] = cap
        out[16*i:16*(i+1)] = tile_bytes([cap])
    # The menu highlights uppercase text only. Use the spare lower-case
    # highlight slots for the Training study board (table 0 + $60).
    assert not any(0x60 <= ord(c) < 0x78 for c in FONT)
    menu[0xE0:0xF8] = tiles[0x80:0x98]
    # The zero-color linked halves are never drawn. Use these four
    # table-1 slots for row numbers beside the study and review boards.
    digits = {"1": (2,6,2,2,2,2,7), "2": (7,1,1,7,4,4,7),
              "4": (5,5,5,7,1,1,1), "6": (7,4,4,7,5,5,7),
              "8": (7,5,5,7,5,5,7), " ": (0,)*7}
    for row in (4,8,12,16):
        assert not any(map(any,menu[0xE0+row]))
        tick = menu[0xE0+row] = [[0]*8 for _ in range(8)]
        left, right = str(row).rjust(2)
        for y, (a,b) in enumerate(zip(digits[left], digits[right])):
            bits = (a << 5) | (b << 1)
            tick[y] = [1 if bits & (128 >> x) else 0 for x in range(8)]
    # The zero-colour germ is never drawn. A heavy gold S with cut
    # corners reads separately from inverse rectangular button labels.
    assert not any(map(any, menu[0xf4]))
    badge = (0x3e,0x63,0x60,0x3e,0x03,0x63,0x3e,0)
    def gold_s(ink):
        return [[ink if row & (128 >> x) else 0 for x in range(8)] for row in badge]
    menu[0xf4] = gold_s(2)
    # Table zero uses ASCII + for the gold S badge. Keep a separate
    # plus for the stage subtotal, drawn with the score digits.
    assert not any(out[16*0x3b:16*0x3c])
    out[16*0x3b:16*0x3c] = tile_bytes([[[int((x == 3 or y == 3) and
        1 <= x <= 5 and 1 <= y <= 5) for x in range(8)] for y in range(8)]])
    assert not any(out[16*0x2b:16*0x2c])
    out[16*0x2b:16*0x2c] = tile_bytes([gold_s(3)])
    # Gold S+ is a single tile, including the raised plus.
    plus = (0x72,0x87,0x82,0x60,0x10,0x10,0xe0,0)
    assert all(p == 2 for row in menu[0xff] for p in row)
    menu[0xff] = [[2 if row & (128 >> x) else 0 for x in range(8)] for row in plus]
    out += tile_bytes(menu)
    embed_times(out)
    return out


def pack_nt(data):
    assert len(data) == 1024
    out = bytearray(); i = 0; n = 1024
    while i < n:
        if i + 3 < n and data[i:i+2] == data[i+2:i+4]:
            pat = data[i:i+2]; k = 0
            while i + 2 * (k + 1) <= n and data[i+2*k:i+2*k+2] == pat and k < 64:
                k += 1
            if k >= 2:
                out.append(0x40 + (k - 1)); out.extend(pat); i += 2 * k
                continue
        j = i + 1
        while j < n and data[j] == data[i] and (j - i) < 64:
            j += 1
        if j - i >= 2:
            out.append(j - i - 1); out.append(data[i]); i = j
            continue
        j = i
        while j < n and (j - i) < 64:
            if j + 1 < n and data[j] == data[j + 1]:
                break
            if j + 3 < n and data[j:j+2] == data[j+2:j+4]:
                break
            j += 1
        if j == i:
            j = i + 1
        out.append(0x80 + (j - i - 1)); out.extend(data[i:j]); i = j
    return bytes(out)


def lzss_nt(data):
    """LZSS for draw_nt: flag byte + 8 tokens (LSB first); bit 1 = literal,
    bit 0 = match (distance-1, length 2..255) within the previous 256 bytes."""
    window, maxlen, minlen = 256, 255, 2
    n = len(data); i = 0; toks = []
    def best(i):
        bl = 0; bo = 0
        ml = min(maxlen, n - i)
        if ml < minlen:
            return 0, 0
        for j in range(max(0, i - window), i):
            if data[j] != data[i]:
                continue
            l = 0
            while l < ml and data[j + l] == data[i + l]:
                l += 1
            if l > bl:
                bl = l; bo = i - j
                if l == ml:
                    break
        return bl, bo
    while i < n:
        l, off = best(i)
        if l >= minlen:
            if i + 1 < n and best(i + 1)[0] > l:
                toks.append((1, data[i])); i += 1; continue
            toks.append((0, off, l)); i += l
        else:
            toks.append((1, data[i])); i += 1
    out = bytearray(); k = 0
    while k < len(toks):
        flag = 0; chunk = bytearray()
        for b in range(8):
            if k >= len(toks):
                break
            t = toks[k]; k += 1
            if t[0] == 1:
                flag |= 1 << b; chunk.append(t[1])
            else:
                chunk.append(t[1] - 1); chunk.append(t[2])
        out.append(flag); out += chunk
    return bytes(out)

open(f"{OUT}/chr.bin", "wb").write(chr_bytes())

# ---------------------------------------------------------------- nametables
class NT:
    def __init__(self):
        self.t = [0x20] * 960
        self.pal = [[1] * 32 for _ in range(30)]
    def text(self, x, y, s):
        for i, ch in enumerate(s):
            self.t[y*32 + x + i] = ord(ch)
    def tile(self, x, y, v, pal=None):
        self.t[y*32 + x] = v
        if pal is not None:
            self.pal[y][x] = pal
    def region(self, x0, y0, x1, y1, pal):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.pal[y][x] = pal
    def big(self, x, y, s):
        for i, ch in enumerate(s):
            if ch == ' ':
                continue
            b = 0xC0 + BIG.index(ch) * 4
            self.tile(x + 2*i, y, b, 0); self.tile(x + 2*i + 1, y, b + 1, 0)
            self.tile(x + 2*i, y + 1, b + 2, 0); self.tile(x + 2*i + 1, y + 1, b + 3, 0)
    def bytes(self):
        attr = bytearray(64)
        for by in range(15):
            for bx in range(16):
                p = self.pal[by*2][bx*2] & 3
                a = (by // 2) * 8 + (bx // 2)
                shift = ((by & 1) << 2) | ((bx & 1) << 1)
                attr[a] |= p << shift
        return bytes(self.t) + bytes(attr)

def bottle(nt, x0, y0):
    # x0,y0 = top-left playfield cell (8 wide, 16 tall)
    nt.tile(x0 - 1, y0 - 1, 0xA2); nt.tile(x0 + 8, y0 - 1, 0xA3)
    for c in range(8):
        nt.tile(x0 + c, y0 - 1, 0xA1 if c not in (3, 4) else 0x20)
    nt.tile(x0 + 2, y0 - 1, 0xA5); nt.tile(x0 + 5, y0 - 1, 0xA4)
    nt.tile(x0 + 2, y0 - 2, 0xA0); nt.tile(x0 + 5, y0 - 2, 0xA0)
    for r in range(16):
        nt.tile(x0 - 1, y0 + r, 0xA0); nt.tile(x0 + 8, y0 + r, 0xA0)
        for c in range(8):
            nt.tile(x0 + c, y0 + r, 0x80)
    nt.tile(x0 - 1, y0 + 16, 0xA4); nt.tile(x0 + 8, y0 + 16, 0xA5)
    for c in range(8):
        nt.tile(x0 + c, y0 + 16, 0xA1)

def box(nt, x0, y0, x1, y1, pal=1):
    nt.tile(x0, y0, 0x6A, pal); nt.tile(x1, y0, 0x6C, pal)
    nt.tile(x0, y1, 0x6F, pal); nt.tile(x1, y1, 0x71, pal)
    for x in range(x0 + 1, x1):
        nt.tile(x, y0, 0x6B, pal); nt.tile(x, y1, 0x70, pal)
    for y in range(y0 + 1, y1):
        nt.tile(x0, y, 0x6D, pal); nt.tile(x1, y, 0x6E, pal)

def wallpaper(nt):
    """every blank tile in a palette-2 area becomes the lattice wallpaper"""
    for y in range(30):
        for x in range(32):
            if nt.t[y * 32 + x] == 0x20 and nt.pal[(y // 2) * 2][(x // 2) * 2] == 2:
                nt.t[y * 32 + x] = 0x5E if (x % 4 == 0 and y % 4 == 0) else (0x68 if (x + y) % 2 == 0 else 0x69)

def quilt(nt):
    """battle screens: every blank palette-2 tile becomes the quilted backdrop (16x16 metatile)"""
    for y in range(30):
        for x in range(32):
            if nt.t[y * 32 + x] == 0x20 and nt.pal[(y // 2) * 2][(x // 2) * 2] == 2:
                nt.t[y * 32 + x] = 0xB0 + (x & 1) + (y & 1) * 2

def screen():
    nt = NT()
    nt.pal = [[2] * 32 for _ in range(30)]
    return nt

def bottle_regions(nt, x0):
    nt.region(x0 - 2, 8, x0 + 9, 27, 1)          # glass + neck (palette 1)
    nt.region(x0, 10, x0 + 7, 25, 0)             # playfield (palette 0)

title = screen()
title.region(4, 4, 27, 17, 3); box(title, 4, 4, 27, 17, 3)
title.big(6, 7, "MED SCHOOL")
for i, x in enumerate(range(9, 23, 4)):
    title.tile(x, 13, 0x84 + (i % 3) + 1, 0); title.tile(x + 1, 13, 0x88 + ((i+1) % 3) + 1, 0)
for i, x in enumerate(range(7, 25, 3)):
    title.tile(x, 15, 0x94 + (i % 3) + 1, 0)
title.region(6, 6, 25, 15, 0)
title.region(2, 18, 29, 29, 1)
title.text(10, 19, "PRESS")
for x, glyph in enumerate((0xbd, 0xbe, 0xbf, 0x75, 0xbe), 16):
    title.tile(x, 19, glyph)
# Small hand-drawn rules frame the single title action; the title has no row cursor.
for x in (7, 8, 23, 24):
    title.tile(x, 19, 0x70, 1)
title.text(5, 25, "2026 STRUKTURED LABS")
wallpaper(title)
open(f"{OUT}/nt_title.bin", "wb").write(lzss_nt(title.bytes()))

menu = screen()
# Attribute-aligned colour bands; selection itself is drawn with one-row tiles.
menu.region(2, 1, 29, 28, 1); box(menu, 2, 1, 29, 28)

def menu_heading(x, y, text):
    for i, ch in enumerate(text):
        menu.tile(x + i, y, 0x20 if ch == " " else MENU_HEAD_CHARS.index(ch))

menu.region(2, 1, 29, 3, 1)
menu_heading(11, 2, "MED SCHOOL")
menu.text(10, 3, "STAGE SELECT")
menu.tile(8, 2, MENU_DIAMOND)
menu.tile(23, 2, MENU_DIAMOND)

menu.region(3, 4, 28, 5, 1)
for x in range(4, 28):
    menu.tile(x, 4, MENU_RULE, 1)
menu.text(7, 5, "MODE")

def menu_section(y0, y1, pal, heading):
    menu.region(3, y0, 28, y1, pal)
    y = y0 + 1
    menu.tile(5, y, MENU_DIAMOND, pal)
    menu_heading(7, y, heading)
    end = 27 if heading == "OPTIONS" else 24
    for x in range(7 + len(heading) + 1, end):
        menu.tile(x, y, MENU_RULE, pal)
    menu.tile(end, y, MENU_END, pal)

menu_section(6, 11, 0, "PLAYER 1")
menu.text(7, 8, "LEVEL")
menu.text(7, 9, "SPEED")
menu.text(7, 10, "CHAR")

menu_section(12, 17, 1, "PLAYER 2")
menu.text(7, 14, "LEVEL")
menu.text(7, 15, "SPEED")
menu.text(7, 16, "CHAR")

menu_section(18, 25, 1, "OPTIONS")
menu.text(7, 20, "BOARDS")
menu.text(7, 21, "RNG")
menu.text(7, 22, "SEED")
menu.text(7, 23, "MUSIC")
menu.text(7, 24, "CODE")

# Footer divider sits in the otherwise blank row 25.
for x in range(4, 28):
    menu.tile(x, 25, MENU_RULE, 1)
menu.region(3, 26, 28, 27, 1)
# The same gold key columns serve both lines of the control panel.
menu.region(4, 26, 11, 27, 3)
menu.region(18, 26, 23, 27, 3)
menu.text(4, 26, "UP/DOWN MOVE  L/R   SET")
menu.text(4, 27, "A/B     DIGIT START BEGIN")
wallpaper(menu)
open(f"{OUT}/nt_menu.bin", "wb").write(lzss_nt(menu.bytes()))

vs = screen()
for x0, lab in ((4, "1P"), (20, "2P")):
    vs.region(x0 - 2, 0, x0 + 9, 7, 1); box(vs, x0 - 2, 0, x0 + 9, 6)
    vs.text(x0, 1, lab + " HUMAN"); vs.text(x0, 2, "LV")
    vs.text(x0, 3, "VIRUS"); vs.text(x0, 4, "WINS")
    bottle_regions(vs, x0)
    bottle(vs, x0, 10)
# trophy shelf between the cards: 3 slots per player (first to 3 wins / best of 5), P1 cols 14-15, P2 cols 16-17
vs.region(14, 0, 17, 7, 3)
for slot in range(3):
    for x in (14, 16):
        y = 1 + slot * 2
        vs.tile(x, y, 0xB8); vs.tile(x + 1, y, 0xB9); vs.tile(x, y + 1, 0xBA); vs.tile(x + 1, y + 1, 0xBB)
# Keep the live cue and result controls above the last 16 scanlines.
# The bottle bases frame the ends of the top edge.
vs.region(10, 26, 21, 29, 1)
for x in range(13, 19):
    vs.tile(x, 26, 0x6B, 1)
vs.tile(10, 27, 0x6D, 1)
vs.tile(21, 27, 0x6E, 1)
vs.tile(10, 28, 0x6F, 1)
vs.tile(21, 28, 0x71, 1)
for x in range(11, 21):
    vs.tile(x, 28, 0x70, 1)
vs.text(11, 27, "FIRST TO 3")
quilt(vs)
open(f"{OUT}/nt_vs.bin", "wb").write(lzss_nt(vs.bytes()))

game = screen()
game.region(0, 2, 10, 23, 1); box(game, 0, 2, 10, 23)
game.region(22, 2, 29, 9, 1); box(game, 22, 2, 29, 9)
game.region(22, 22, 29, 27, 1); box(game, 22, 22, 29, 27)  # rows 28-29 fall in TV/MiSTer overscan
bottle_regions(game, 12)
bottle(game, 12, 10)
# Solo grade at (8,16). Both palettes keep ordinary text white.
game.region(8, 16, 9, 17, 3)
game.text(2, 4, "LEVEL"); game.text(2, 7, "SPEED"); game.text(2, 10, "VIRUS")
game.text(2, 13, "SCORE"); game.text(23, 4, "NEXT")
game.text(23, 24, "MED")
game.text(23, 25, "SCHOOL")
quilt(game)
open(f"{OUT}/nt_game.bin", "wb").write(lzss_nt(game.bytes()))
print("assets ok")
