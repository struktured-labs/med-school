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
# ---------------------------------------------------------------- Dec 2026 art pass v2
# Hand-pixeled at native 8x8. Palette 0 holds only black + red/yellow/blue, and the attribute
# grid is 16x16, so a board cell cannot get its own light/mid/dark ramp. Shading is done
# with backdrop dithering instead, and the dither pattern differs per colour so colour is
# also readable by texture (colourblind cue):
#   red   = checker,  yellow = horizontal lines,  blue = vertical lines.
# Mask: '#' body, ' ' backdrop, 's' shaded body (dithered per colour).
def _shade(c, x, y):
    if c == 1: return (x + y) % 2 == 0
    if c == 2: return y % 2 == 1
    return x % 2 == 0
def art_mask(t, rows, c):
    out = []
    for y, row in enumerate(rows):
        r = ""
        for x, ch in enumerate(row):
            if ch == '#': r += str(c)
            elif ch == 's': r += str(c) if _shade(c, x, y) else ' '
            else: r += ' '
        out.append(r)
    art(t, out)

PILL2 = {
 0: ["        ","  ####  "," #  ### "," ###### "," ###ss# "," ##sss# ","  ####  ","        "],  # single / orphan
 1: ["        ","  ######"," #  ### "," ###### "," ####ss "," ##ssss ","  ######","        "],  # left half: groove col 7
 2: ["        ","######  ","####### ","####### ","####ss# ","#ssss## ","######  ","        "],  # right half: seam col 0
 3: ["        ","  ####  "," #  ### "," # #### "," ####s# "," ###ss# "," ##sss# "," #    # "],  # top half: groove row 7
 4: [" ###### "," # #### "," # ###s "[:7]+" "," ####s# "," ###ss# "," ##sss# ","  ####  ","        "],  # bottom half: seam row 0
}
for shape, rows in PILL2.items():
    for c in (1, 2, 3):
        art_mask(0x80 + shape * 4 + c, rows, c)

# Germs: one silhouette per colour (shape cue), 3 wiggle frames + a pop burst.
# eyes / mouths are backdrop holes.
GERM2 = {
 1: [  # red: horned imp, angry brow, fangs
  ["#      #","##    ##","########","#  ##  #","########","#      #","# #### #"," ##  ## "],
  ["        ","#      #","##    ##","#  ##  #","########","#      #","# #### #","##    ##"],
  ["#      #"," #    # ","########","## ## ##","########","##    ##","# #  # #"," #    # "],
 ],
 2: [  # yellow: round grinning blob with a bobbing antenna
  ["   ##   ","    #   ","  ####  "," ###### ","## ## ##","########"," #    # ","  ####  "],
  ["  ##    ","   #    ","  ####  "," ###### ","## ## ##","# #### #"," ###### "," #    # "],
  ["    ##  ","    #   ","  ####  "," ###### ","##  # ##","########","##    ##"," ##  ## "],
 ],
 3: [  # blue: droopy jelly with tentacles
  ["  ####  "," ###### ","########","#  ##  #","## ## ##","########","## ## ##","# #  # #"],
  ["        ","  ####  "," ###### ","#  ##  #","## ## ##","########"," # ## # ","#  ##  #"],
  ["  ####  "," ###### ","########","#  ##  #","## ## ##","########","# ## ## "," #  #  #"],
 ],
}
for c, frames in GERM2.items():
    for f, rows in enumerate(frames):
        tile = (0x94, 0x60, 0x64)[f] + c
        art_mask(tile, rows, c)
POP2 = ["#  ##  #"," #    # ","   ##   ","# #  # #","# #  # #","   ##   "," #    # ","#  ##  #"]
for c in (1, 2, 3):
    art_mask(0x98 + c, POP2, c)

# wallpaper (palette 2, colour 1): sparse medical crosses on a diagonal lattice
art(0x68, ["1       ","        ","  1     ","        ","    1   ","        ","      1 ","        "])   # dotted lattice
art(0x69, ["        ","      1 ","        ","    1   ","        ","  1     ","        ","1       "])
art(0x5E, ["   1    ","  121   ","   1    ","        ","        ","        ","        ","        "])   # lattice node: small cross
# bold 2px "!" for the spawn-blocked warning sprite in the bottle neck (sprite palette 0, colour 1 = red)
art(0x72, ["  1111  ","  1111  ","  1111  ","   11   ","   11   ","        ","   11   ","   11   "])
# menu: thin section rule + solid fill for the cursor-row highlight sprite (colour 1)
art(0x73, ["        ","        ","        ","22222222","33333333","        ","        ","        "])
art(0x74, ["        ","        ","        ","        ","        ","        ","11111111","11111111"])
# panel frame, bevelled: colour 3 outer line, colour 1 lit inner edge on top/left,
# colour 2 shaded inner edge on bottom/right, rivet in each corner (Dec 2026 v2)
art(0x6A, ["        ","        ","  333333","  311111","  31 2  ","  31    ","  31    ","  31    "])
art(0x6B, ["        ","        ","33333333","11111111","        ","        ","        ","        "])
art(0x6C, ["        ","        ","333333  ","111123  ","  2 23  ","    23  ","    23  ","    23  "])
art(0x6D, ["  31    "]*8)
art(0x6E, ["    23  "]*8)
art(0x6F, ["  31    ","  31    ","  31    ","  31 2  ","  312222","  333333","        ","        "])
art(0x70, ["        ","        ","        ","        ","22222222","33333333","        ","        "])
art(0x71, ["    23  ","    23  ","    23  ","  2 23  ","222223  ","333333  ","        ","        "])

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

# bottle: bevelled glass (palette 1: 1 white shine, 2 grey edge, 3 light-blue glass).
# Dec 2026 v2: left/right walls are mirrored tiles, rounded shoulders, a flared neck lip,
# separate floor and neck-base tiles, and a brighter glint segment on each wall.
def mirror(rows): return [r[::-1] for r in rows]
WALL_L = ["  23132 "]*8
GLINT_L = ["  23132 ","  21132 ","  21112 ","  21112 ","  21132 ","  23132 ","  23132 ","  23132 "]
SHOULDER_L = ["        ","        ","        ","    2222","   23333","  231111","  231333","  231322"]
RIM = ["        ","        ","        ","22222222","33333333","11111111","33333333","22222222"]
NECKBASE_L = ["  23132 ","  23132 ","  23132 ","2222132 ","3333132 ","1111132 ","3333332 ","2222222 "]
LIP_L = [" 222222 "," 311132 "," 223132 ","  23132 ","  23132 ","  23132 ","  23132 ","  23132 "]
art(0xA0, WALL_L);             art(0xA6, mirror(WALL_L))
art(0xBC, GLINT_L);            art(0xBD, mirror(GLINT_L))
art(0xA1, RIM);                art(0x9D, RIM[::-1])
art(0xA2, SHOULDER_L);         art(0xA3, mirror(SHOULDER_L))
art(0xA4, SHOULDER_L[::-1]);   art(0xA5, mirror(SHOULDER_L[::-1]))
art(0xA7, NECKBASE_L);         art(0x9C, mirror(NECKBASE_L))
art(0x9E, LIP_L);              art(0x9F, mirror(LIP_L))

# wallpaper v2 (palette 2): bevelled 16x16 wall panels with a small embossed cross, 4 tiles $F4-$F7
def _panel():
    # subtle: a 1px mid-blue groove line with a dark shadow line under/right of it, a tiny dark
    # plus emblem with a mid-blue centre, and four sparse dark dither dots; interior stays black
    g = [[0]*16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if y == 0 or x == 0:
                g[y][x] = 2
            elif y == 1 or x == 1:
                g[y][x] = 1
            elif (x, y) in ((8, 6), (8, 7), (6, 8), (7, 8), (9, 8), (10, 8), (8, 9), (8, 10)):
                g[y][x] = 1
            elif (x, y) == (8, 8):
                g[y][x] = 2
            elif (x, y) in ((4, 4), (12, 4), (4, 12), (12, 12)):
                g[y][x] = 1
    return g
_pg = _panel()
for q, (oy, ox) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
    for y in range(8):
        for x in range(8):
            tiles[0xF4 + q][y][x] = _pg[oy + y][ox + x]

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
    # Dec 2026 v2: 1px colour-3 (blue) outline around face + shadow, so the wordmark has a
    # dark keyline, yellow face and red extrusion (all three palette-0 colours)
    ol = [[0]*16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if canvas[y][x] == 0 and any(0 <= y+dy < 16 and 0 <= x+dx < 16 and canvas[y+dy][x+dx]
                                         for dy, dx in ((-1,0),(1,0),(0,-1),(0,1))):
                ol[y][x] = 3
    for y in range(16):
        for x in range(16):
            if ol[y][x]: canvas[y][x] = 3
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

def chr_bytes():
    out = bytearray()
    for t in tiles:
        lo = bytes(sum(((t[y][x] & 1) << (7 - x)) for x in range(8)) for y in range(8))
        hi = bytes(sum((((t[y][x] >> 1) & 1) << (7 - x)) for x in range(8)) for y in range(8))
        out += lo + hi
    out += bytes(4096)  # second pattern table unused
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
    nt.tile(x0 + 2, y0 - 1, 0xA7); nt.tile(x0 + 5, y0 - 1, 0x9C)    # neck base
    nt.tile(x0 + 2, y0 - 2, 0x9E); nt.tile(x0 + 5, y0 - 2, 0x9F)    # flared lip
    for r in range(16):
        nt.tile(x0 - 1, y0 + r, 0xBC if r in (1, 9) else 0xA0)
        nt.tile(x0 + 8, y0 + r, 0xBD if r == 5 else 0xA6)
        for c in range(8):
            nt.tile(x0 + c, y0 + r, 0x80)
    nt.tile(x0 - 1, y0 + 16, 0xA4); nt.tile(x0 + 8, y0 + 16, 0xA5)
    for c in range(8):
        nt.tile(x0 + c, y0 + 16, 0x9D)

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
                nt.t[y * 32 + x] = 0xF4 + (y % 2) * 2 + (x % 2)   # v2 bevelled panels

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
title.text(10, 19, "PRESS START")
title.text(5, 25, "2026 STRUKTURED LABS")
wallpaper(title)
open(f"{OUT}/nt_title.bin", "wb").write(pack_nt(title.bytes()))

menu = screen()
# one outer framed panel; colour bands are attribute-aligned (2-row groups)
menu.region(2, 2, 29, 27, 1); box(menu, 2, 2, 29, 27)
# title (rows 2-5 share pal 3 with the top of the frame — gold/cream)
menu.region(2, 2, 29, 5, 3)
menu.text(11, 3, "MED SCHOOL")
menu.text(10, 4, "STAGE SELECT")
# MODE (rows 6-7, pal 1 white) with a divider above the 1P block
menu.region(3, 6, 28, 7, 1)
for x in range(3, 29):
    menu.tile(x, 6, 0x73, 1)
menu.text(7, 7, "MODE")
# PLAYER 1 (rows 8-11 pal 0 cyan); CPU + PLAYER 2 header on 12-13 (pal 1, attribute-aligned)
menu.region(3, 8, 28, 11, 0)
for x in range(3, 29):
    menu.tile(x, 8, 0x73, 0)
menu.text(7, 8, "PLAYER 1")
menu.text(7, 9, "LEVEL")
menu.text(7, 10, "SPEED")
menu.text(7, 11, "CHAR")
menu.region(3, 12, 28, 13, 1)
menu.region(3, 14, 28, 17, 1)
for x in range(3, 29):
    menu.tile(x, 13, 0x73, 1)
menu.text(7, 13, "PLAYER 2")
menu.text(7, 14, "LEVEL")
menu.text(7, 15, "SPEED")
menu.text(7, 16, "CHAR")
# OPTIONS (rows 18-23 pal 3 cream/gold)
menu.region(3, 18, 28, 23, 3)
for x in range(3, 29):
    menu.tile(x, 18, 0x73, 3)
menu.text(7, 18, "OPTIONS")
menu.text(7, 19, "BOARDS")
menu.text(7, 20, "RNG")
menu.text(7, 21, "SEED")
menu.text(7, 22, "MUSIC")
menu.text(7, 23, "CODE")
# help (rows 24-26 pal 1)
menu.region(3, 24, 28, 26, 1)
menu.text(4, 24, "UP/DOWN  MOVE   L/R  SET")
menu.text(4, 25, "A/B      CODE DIGIT")
menu.text(4, 26, "START    BEGIN")
wallpaper(menu)
open(f"{OUT}/nt_menu.bin", "wb").write(pack_nt(menu.bytes()))

vs = screen()
for x0, lab in ((4, "1P"), (20, "2P")):
    vs.region(x0 - 2, 0, x0 + 9, 7, 1); box(vs, x0 - 2, 0, x0 + 9, 6)
    vs.text(x0, 2, lab); vs.text(x0, 3, "VIRUS"); vs.text(x0, 4, "WINS")
    bottle_regions(vs, x0)
    bottle(vs, x0, 10)
# trophy shelf between the cards: 3 slots per player (first to 3 wins / best of 5), P1 cols 14-15, P2 cols 16-17
vs.region(14, 0, 17, 7, 3)
for slot in range(3):
    for x in (14, 16):
        y = 1 + slot * 2
        vs.tile(x, y, 0xB8); vs.tile(x + 1, y, 0xB9); vs.tile(x, y + 1, 0xBA); vs.tile(x + 1, y + 1, 0xBB)
vs.region(10, 28, 21, 29, 1)
vs.text(11, 28, "MED SCHOOL")
quilt(vs)
open(f"{OUT}/nt_vs.bin", "wb").write(pack_nt(vs.bytes()))

game = screen()
game.region(0, 2, 10, 23, 1); box(game, 0, 2, 10, 23)
game.region(22, 2, 29, 9, 1); box(game, 22, 2, 29, 9)
game.region(22, 22, 29, 27, 1); box(game, 22, 22, 29, 27)  # rows 28-29 fall in TV/MiSTer overscan
bottle_regions(game, 12)
bottle(game, 12, 10)
game.text(2, 4, "LEVEL"); game.text(2, 7, "SPEED"); game.text(2, 10, "VIRUS")
game.text(2, 13, "SCORE"); game.text(23, 4, "NEXT")
game.text(23, 24, "MED")
game.text(23, 25, "SCHOOL")
quilt(game)
open(f"{OUT}/nt_game.bin", "wb").write(pack_nt(game.bytes()))
print("assets ok")
