"""cynes-based headless driver for Med School."""
import re, numpy as np
from cynes.emulator import NES
from cynes import *  # noqa

KEY_START = bytes((0xbd, 0xbe, 0xbf, 0x75, 0xbe))

def labels(path):
    """name -> address; per-player zero-page names map to P1 (lower) and 'P2::name' (higher)."""
    multi = {}
    for line in open(path):
        m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
        if m:
            multi.setdefault(m.group(2), set()).add(int(m.group(1), 16))
    out = {}
    for k, v in multi.items():
        v = sorted(v)
        out[k] = v[0]
        if len(v) == 2:
            out["P1::" + k] = v[0]
            out["P2::" + k] = v[1]
    return out

# our byte layout (A=$80 ... Right=$01) -> cynes controller bits
def to_cynes(b):
    m = 0
    if b & 0x80: m |= NES_INPUT_A
    if b & 0x40: m |= NES_INPUT_B
    if b & 0x20: m |= NES_INPUT_SELECT
    if b & 0x10: m |= NES_INPUT_START
    if b & 0x08: m |= NES_INPUT_UP
    if b & 0x04: m |= NES_INPUT_DOWN
    if b & 0x02: m |= NES_INPUT_LEFT
    if b & 0x01: m |= NES_INPUT_RIGHT
    return m

class Rom:
    def __init__(self, rom, lab):
        self.nes = NES(rom)
        self.L = labels(lab)
        self.frame = None
    def step(self, btn=0, n=1, btn2=0):
        self.nes.controller = to_cynes(btn) | (to_cynes(btn2) << 8)
        self.frame = self.nes.step(frames=n)
        return self.frame
    def r(self, name, off=0):
        return self.nes[self.L[name] + off]
    def ram(self, addr, n=1):
        return [self.nes[addr + i] for i in range(n)]
    def w(self, addr, v):
        self.nes[addr] = v
    def press(self, btn, hold=2, gap=4):
        self.step(btn, hold); self.step(0, gap)
    def start_game(self, level, speed, s0, s1, mode=0, level2=0, speed2=1, boards=1, rng=0, nocopro=False, chars=(0, 0), diff=(2, 2)):
        self.step(0, 30)
        self.press(0x10)            # title -> menu
        self.step(0, 10)
        self.w(0x300, level); self.w(0x301, speed)
        self.w(0x305, mode); self.w(0x308, boards); self.w(0x306, level2); self.w(0x307, speed2)
        self.w(0x302, s0); self.w(0x303, s1); self.w(0x304, 0xA5); self.w(0x3A2, rng); self.w(0x30E, chars[0]); self.w(0x30F, chars[1]); self.w(0x3E0, diff[0]); self.w(0x3E1, diff[1])
        if nocopro is not False: self.w(self.L['copro_ok'], 0 if nocopro is True else nocopro)
        self.step(0x10, 1)          # START pressed -> game setup
        self.step(0, 1)
        for _ in range(400):
            if self.r("mode") == 2:
                break
            self.step(0, 1)


def check_tutor(r, left, top, *, cheering=False, first_sprite=0):
    """Check six OAM entries and the visible colors of both sprite palettes."""
    face = 0xFC if cheering else 0xFA if top == 72 else 0xF6
    coat = 0xFE if cheering else 0xF8
    for i in range(6):
        sprite = r.ram(0x200 + 4 * (first_sprite + i), 4)
        tile = (0xF4,face,coat)[i//2] + i%2
        expected = [top - 1 + 8 * (i // 2), tile, 2 if i < 4 else 3, left + 8 * (i % 2)]
        assert sprite == expected, (i, sprite, expected)
    # PPU palette RAM in cynes save states. Skip mirrored transparent entries.
    palette = bytes(r.nes.save())[13545:13577]
    assert palette[25:28] == bytes([0x17, 0x36, 0x00]), palette.hex()
    assert palette[29:32] == bytes([0x10, 0x30, 0x2C]), palette.hex()


def check_next_box(r):
    """Check actual OAM bounds against the label, both halves and frame."""
    left = r.nes[0x243]
    top = r.nes[0x240]+1
    cheering = r.nes[0x249] == 0xFC
    check_tutor(r,left,top,cheering=cheering,first_sprite=16)
    # NEXT occupies y=32..39. The inner right and bottom edges
    # are x=231 and y=71, even at the extremes of the bounce.
    assert 40 <= top and top+24 <= 72, top
    assert 184 <= left and left+16 <= 232, left
    for i in (4,5):
        y,tile,_,x = r.ram(0x200+4*i,4)
        assert 0x85 <= tile <= 0x8B
        assert y == 47+2*max(0,r.r("P1::throw_t")-19)
        assert y+8 < 72
        assert x+8 <= left, (x,left)
    return cheering,top


def setup_combo(r, player, lines, *, finish=False):
    """Stage a double, a crossing or a crossing followed by a cascade."""
    assert player in (1, 2) and lines in (2, 3, 4)
    side = f"P{player}::"
    a, b = r.r(side+"cur_a"), r.r(side+"cur_b")
    assert a != b
    c = 6 - a - b
    board = [0]*128
    if not finish:
        board[127] = 7
    for y in range(13, 16):
        board[8*y+3:8*y+5] = [4+a, 4+b]
        if lines == 4:
            board[8*y+1] = 4+c
    if lines >= 3:
        board[96:99] = [4+a]*3
    if lines == 4:
        board[89] = c  # falls onto the third stack after the cross
    for i, cell in enumerate(board):
        r.w(0x400+256*(player-1)+i, cell)
    r.w(r.L[side+"vcount"], sum(v >= 5 for v in board))
