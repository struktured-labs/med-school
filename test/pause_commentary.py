"""Headless pause commentary tests: native analysis, progressive display,
cancellation at every stage, and deterministic resumption."""
import os, sys
from pathlib import Path
sys.path[:0] = ["test", "ref"]
from emu import Rom
import numpy as np
from PIL import Image

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
START = 0x10
RED, YELLOW, BLUE = 1, 2, 3
NT0, NT1 = 9186, 10210       # nametables in cynes save states
SCRATCH = range(0x0274, 0x02FC)
OUT = os.environ.get("PC_SHOTS")

def V(c): return c | 4

class Board:
    def __init__(self):
        self.b = [0] * 128
    def put(self, row, col, value):
        self.b[row * 8 + col] = value
        return self
    def column(self, col, values):
        """values from the bottom upward"""
        for i, v in enumerate(values):
            self.put(15 - i, col, v)
        return self

def nt(r, base=NT1):
    return bytes(r.nes.save())[base:base + 1024]

# Styled pause screen: frames, banner, bold labels, icons and meters use
# dedicated tiles in BG pattern table 1. Map them back so the content checks
# still compare the commentary text itself.
FRAME = {0x22, 0xDB, 0x24, 0x25, 0x2C, 0x27, 0x2A, 0xDC}
DECOR = {0x12, 0x3B, 0x3C, 0x3D, 0x3F, 0x5C, 0x5D, 0x5F, 0x60}
INV = {0x77: "A", 0x78: "D", 0x79: "E", 0x7A: "N", 0x7B: "O", 0x7C: "P",
       0x7D: "R", 0x7E: "S", 0x7F: "U", 0x72: "W", 0x74: "-"}
BOLD = {0x13: "A", 0x14: "B", 0x15: "C", 0x16: "D", 0x17: "E", 0x18: "G",
        0x19: "I", 0x1A: "L", 0x1B: "N", 0x1C: "O", 0x1D: "P", 0x1E: "R",
        0x1F: "S", 0x61: "T", 0x62: "U", 0x63: "V", 0x64: "X"}

def decode(c):
    if c in FRAME or c in DECOR:
        return " "
    if c in INV:
        return INV[c]
    if c in BOLD:
        return BOLD[c]
    return chr(c) if 32 <= c < 127 else "."

def text(r):
    b = nt(r)
    return ["".join(decode(c) for c in b[y*32:(y+1)*32]).strip()
            for y in range(30)]

def boot(mode=0, seed_hi=0x12):
    r = Rom(ROM, LAB)
    r.start_game(3, 1, seed_hi, 0x34, mode=mode, level2=3, nocopro=True)
    for _ in range(120):
        r.step(0)
        if r.r("mode") == 2 and r.r("P1::state") == 1 and r.r("P1::throw_t") == 0:
            if not mode or (r.r("P2::state") == 1 and r.r("P2::throw_t") == 0):
                break
    r.step(0, 4)
    assert r.r("mode") == 2 and r.r("paused") == 0
    return r

def install(r, p, board):
    base = 0x400 + p * 0x100
    tb = 0x700 + p * 0x80
    for i, v in enumerate(board.b):
        r.w(base + i, v)
        r.w(base + 0x80 + i, 0)
        if not v:
            t = 0x80
        elif v & 4:
            t = 0x94 + (v & 3)
        else:
            t = 0x80 + (v & 3)
        r.w(tb + i, t)
    pre = "P1::" if p == 0 else "P2::"
    r.w(r.L[pre + "vcount"], sum(1 for v in board.b if v & 4))

def pause(r, p2=False):
    """Toggle pause. On resume, return on the frame the play screen is restored."""
    was_paused = r.r("paused")
    if p2:
        r.step(0, 1, btn2=START)
    else:
        r.step(START, 1)
    if not was_paused:
        r.step(0, 3)
        return
    for _ in range(5):
        if r.r("paused") == 0:
            return
        r.step(0, 1)
    raise AssertionError("unpause did not restore the play screen")

def wait_done(r, limit=600):
    seen = []
    for f in range(limit):
        st = r.r("pc_state")
        if not seen or seen[-1] != st:
            seen.append(st)
        if st == 7:
            r.step(0, 2)
            return seen
        r.step(0, 1)
    raise AssertionError(f"commentary did not finish: {seen}")

def protected(r):
    """RAM that pause analysis must not change."""
    ram = r.ram(0, 0x800)
    allowed = set(SCRATCH) | {0xFD, 0xFE, 0xFF}
    allowed |= set(range(0x0180, 0x0200))       # CPU stack
    allowed |= set(range(0x06A8, 0x0700))       # HUD upload queue
    allowed |= set(range(0x0600, 0x06A8))       # audio engine (runs in NMI)
    for n in ["tmp0", "tmp1", "tmp2", "nmi_count", "nmi_ready", "pad1", "pad2",
              "padprev", "padprev2", "raw1", "raw2", "padnew", "paused", "pause_last",
              "song_req", "song_cur", "song_pend", "sfx_q", "sfx_q2", "bar_timer",
              "sfx_last", "mute_shadow"]:
        allowed.add(r.L[n])
    # The NMI continues playing audio. Track the four scratch registers
    # and two pointers by symbol so unrelated bytes stay protected.
    audio = r.L["famistudio_r0"]
    assert r.L["famistudio_ptr1"] + 2 == audio + 8
    allowed.update(range(audio, audio+8))
    return {i: v for i, v in enumerate(ram) if i not in allowed}

def diff(a, b):
    return [(hex(i), a[i], b[i]) for i in a if a[i] != b[i]]

def clean():
    b = Board()
    for c, col in enumerate([RED, YELLOW, BLUE, RED, YELLOW, BLUE]):
        b.put(15, c, V(col))
    return b

def choked():
    b = Board()
    vals = [V(BLUE)] + [YELLOW if i % 2 == 0 else BLUE for i in range(12)]
    b.column(1, vals)
    for c in [0, 3, 5, 6, 7]:
        b.put(15, c, V(RED))
    b.put(14, 7, V(RED))
    return b

def combo():
    b = Board()
    for c in range(3):
        b.put(15, c, V(RED))
    b.put(15, 6, V(YELLOW))
    b.put(15, 7, V(BLUE))
    return b

def many(n=10):
    b = Board()
    cols = [0, 2, 4, 6, 1, 3, 5, 7, 0, 2, 4, 6]
    for i in range(n):
        c = cols[i]
        row = 15
        while b.b[row*8+c]:
            row -= 1
        b.put(row, c, V(1 + (i % 3)))
    return b

def neck(blocked=False):
    b = Board()
    h = 16 if blocked else 14
    b.column(3, [V(1 + (i % 3)) for i in range(h)])
    b.put(15, 0, V(RED))
    b.put(15, 7, V(YELLOW))
    return b

def chain():
    b = Board()
    b.put(15, 0, V(YELLOW))
    b.put(15, 1, V(YELLOW))
    b.put(15, 2, V(BLUE))
    b.put(15, 4, V(BLUE))
    b.put(15, 5, V(BLUE))
    b.put(15, 6, V(BLUE))
    for c in [1, 2, 3]:
        b.put(14, c, V(RED))
    b.put(13, 3, BLUE)       # loose half drops when the red row clears
    return b

def red_pair(r, side):
    for field, value in (("cur_id", 0), ("cur_a", RED), ("cur_b", RED)):
        r.w(r.L[f"P{side+1}::"+field], value)


def test_competing_warnings():
    r = boot(2)
    # Move the live pairs away from the center cells before staging
    # two uneven stacks. Each has a single germ underneath loose halves.
    r.step(2, 1, 1)
    r.step(0, 2)
    assert (r.r("P1::px"), r.r("P2::px")) == (2, 4)
    initial = r.nes.save()
    for heights in ((13, 16), (16, 13), (13, 15), (15, 13), (14, 14)):
        r.nes.load(initial)
        for side, h in enumerate(heights):
            cells = [V(RED)] + [1+i%3 for i in range(1, h)]
            install(r, side, Board().column(4-side, cells))
        before = gameplay(r)
        pause(r)
        wait_done(r)
        rows = text(r)
        player = 2 if heights[1] > heights[0] else 1
        assert rows[6] == f"P{player} UNDER PRESSURE!", rows
        assert rows[22] == f"RX: P{player} MUST CLEAR THE NECK", rows
        for side, h in enumerate(heights):
            warning = "BLOCKED" if h == 16 else "DANGER"
            suffix = "!" if h == 16 else ""
            assert rows[12+side*6] == f"NECK {warning}: COL {5-side}{suffix}", rows
        pause(r)
        assert gameplay(r) == before

    for batches in ((2, 4), (4, 2), (3, 3)):
        r.nes.load(initial)
        for side, size in enumerate(batches):
            r.w(0x390+side, size)
        pause(r)
        wait_done(r)
        player = 2 if batches[1] > batches[0] else 1
        assert text(r)[6] == f"P{player}: {max(batches)} GARBAGE INCOMING", text(r)
    print("PASS competing warnings, heights, ties and incoming volleys")


def test_live_pair():
    from puzzle_mode import steer_and_drop
    r = boot()
    assert (r.r("P1::cur_a"), r.r("P1::cur_b")) == (BLUE, YELLOW)
    board = chain().column(7, [V(YELLOW)] * 3)
    install(r, 0, board)
    pause(r)
    wait_done(r)
    rows = text(r)
    assert rows[13] == "YELLOW 3-STACK: COL 8", rows
    assert rows[22] == "RX: P1 CLEAR SETUP", rows
    pause(r)
    steer_and_drop(r, 7, 3)
    # The loose blue above yellow drops into the three blue germs.
    assert r.r("P1::vcount") == 6 and r.r("P1::lines") == 2
    assert r.ram(0x47c, 4) == [0]*4

    # Each bottle owns its colors. A matching row beats the other
    # player's red chain if that player has no red in hand.
    for side in (0, 1):
        r = boot(2)
        install(r, side, combo())
        install(r, 1-side, chain().column(7, [V(YELLOW)]))
        red_pair(r, side)
        pause(r)
        wait_done(r)
        rows = text(r)
        assert rows[13+6*side] == "RED 3-ROW: GAP IN COL 4", rows
        assert rows[19-6*side] == "CHAIN: RED INTO COL 1", rows
        assert rows[22] == f"RX: P{side+1} CLEAR SETUP", rows

    # The yellow landing is now above the pair. It cannot move up.
    r = boot()
    install(r, 0, combo().column(7, [V(YELLOW)] * 3))
    for _ in range(36):
        if r.r("P1::py") > 12:
            break
        r.step(4)
    assert r.r("P1::py") == 13
    pause(r)
    wait_done(r)
    assert text(r)[22] == "RX: P1 PLAN FOR LATER", text(r)
    print("PASS live pair, competing setups, actual clear and passed landing")


def test_live_paths():
    # Same piece, stack and landing height. Only a one-row opening
    # in the wall allows the horizontal pair to reach column eight.
    for mode, side in ((0,0),(2,0),(2,1)):
        r = boot(mode)
        initial = r.nes.save()
        p = f"P{side+1}::"
        def tap(key):
            r.step(0 if side else key, btn2=key if side else 0)

        for gap in (False, True):
            r.nes.load(initial)
            b = Board().column(7, [V(YELLOW)]*3)
            for y in range(7,16):
                if not gap or y != 10:
                    b.put(y,5,V(1+y%2))
            install(r,side,b)
            if mode:
                install(r,1-side,clean())
            for _ in range(24):
                if r.r(p+"py") == 7:
                    break
                tap(4)
            assert (r.r(p+"px"),r.r(p+"py")) == (3,7)
            before = gameplay(r)
            pause(r,p2=bool(side))
            wait_done(r)
            rows = text(r)
            assert rows[13+side*6] == "YELLOW 3-STACK: COL 8", rows
            advice = "CLEAR SETUP" if gap else "PLAN FOR LATER"
            assert rows[22] == f"RX: P{side+1} {advice}", rows
            pause(r,p2=bool(side))
            assert gameplay(r) == before
            for _ in range(12):
                if r.r(p+"py") == 10:
                    break
                tap(4)
            for _ in range(3):
                tap(1)
                tap(0)
            assert r.r(p+"px") == (6 if gap else 3)
            for _ in range(15):
                tap(4)
            assert r.r(p+"lines") == int(gap)
            assert r.r(p+"vcount") == (8 if gap else 12)
    print("PASS chart distinguishes an open slide from a sealed wall on both ports")


def test_tunnel_stack():
    # The roof hides a blue stack. Past the entrance the capsule
    # cannot turn over, so only blue on the outer end can clear it.
    for mode, side in ((0, 0), (2, 0), (2, 1)):
        r = boot(mode)
        initial = r.nes.save()
        p = f"P{side+1}::"
        def tap(key):
            r.step(0 if side else key, btn2=key if side else 0)

        for direction, target in ((1, 7), (2, 0)):
            def column(x):
                return x if target else 7-x
            for pose, blocked in ((0, False), (2, False), (0, True)):
                r.nes.load(initial)
                b = Board().column(target, [V(BLUE)]*3)
                for x in range(4, 8):
                    b.put(11, column(x), V(1+x%2))
                    b.put(13, column(x-1), V(1+x%2))
                if blocked:
                    b.put(12, column(6), V(YELLOW))
                install(r, side, b)
                if mode:
                    install(r, 1-side, clean())
                tap(3-direction)
                if pose:
                    for key in (0x80, 0, 0x80):
                        tap(key)
                for _ in range(32):
                    if r.r(p+"py") == 12:
                        break
                    tap(4)
                for key in (direction, 0, direction):
                    tap(key)
                assert r.r(p+"py") == 12 and r.r(p+"px") == (4 if target else 2)
                assert r.r(p+"po") == pose
                outer = "cur_a" if bool(target) == bool(pose) else "cur_b"
                clear = r.r(p+outer) == BLUE
                before = gameplay(r)
                pause(r, p2=bool(side))
                wait_done(r)
                rows = text(r)
                cue = f"TUCK: BLUE INTO COL {target+1}" if not blocked else "NO CLEAR SETUP - BUILD PAIRS"
                assert rows[13+6*side] == cue, rows
                pause(r, p2=bool(side))
                assert gameplay(r) == before
                inside = r.nes.save()
                for key in (0x80, direction, 0, direction):
                    tap(key)
                assert r.r(p+"po") == pose
                stop = 2 if blocked else 0
                assert r.r(p+"px") == (6-stop if target else stop)
                for _ in range(3):
                    tap(4)
                if blocked:
                    assert not r.r(p+"lines") and r.r(p+"vcount") == 12
                    continue
                assert r.r(p+"lines") == int(clear)
                assert r.r(p+"vcount") == (8 if clear else 11)
                if not clear:
                    # Back out to the entrance, reverse and re-enter.
                    r.nes.load(inside)
                    for key in (0, 3-direction, 0, 3-direction, 0x80, 0, 0x80):
                        tap(key)
                    for _ in range(4):
                        tap(direction)
                        tap(0)
                    tap(4)
                    tap(4)
                    tap(4)
                    assert r.r(p+"lines") == 1 and r.r(p+"vcount") == 8
        if mode:
            # The shared recommendation favors the other player's
            # chain over this single tucked clear, on either port.
            r.nes.load(initial)
            b = Board().column(7, [V(BLUE)]*3).put(11, 7, V(RED))
            install(r, side, b)
            b = Board().column(0, [V(BLUE)]*3).put(15, 7, V(RED))
            for x in (1, 2, 3):
                b.put(12, x, V(YELLOW))
            install(r, 1-side, b)
            pause(r, p2=bool(side))
            wait_done(r)
            rows = text(r)
            assert rows[13+6*side] == "TUCK: BLUE INTO COL 8", rows
            assert rows[19-6*side] == "CHAIN: YELLOW LOW IN COL 1", rows
            assert rows[22] == f"RX: P{2-side} CHAIN SETUP", rows
    print("PASS tucked stack, reversed approach and blocked tunnel on both ports")


def test_trapped_colors():
    # The shaft admits either upright pose but is too narrow to
    # reverse the two colors once the capsule is below the rim.
    for mode,side in ((0,0),(2,0),(2,1)):
        r = boot(mode)
        initial = r.nes.save()
        p = f"P{side+1}::"
        def tap(key):
            r.step(0 if side else key,btn2=key if side else 0)

        for key,clear in ((0x80,False),(0x40,True)):
            r.nes.load(initial)
            b = Board().column(3,[V(BLUE)]*3)
            for y in range(7,16):
                for x in (2,4):
                    b.put(y,x,V(1+y%2))
            install(r,side,b)
            if mode:
                install(r,1-side,clean())
            tap(key)
            for _ in range(20):
                if r.r(p+"py")==8:
                    break
                tap(4)
            assert r.r(p+"py")==8 and r.r(p+"po")== (1 if clear else 3)
            before = gameplay(r)
            pause(r,p2=bool(side))
            wait_done(r)
            rows = text(r)
            assert rows[13+6*side] == "BLUE 3-STACK: COL 4", rows
            advice = "CLEAR SETUP" if clear else "PLAN FOR LATER"
            assert rows[22] == f"RX: P{side+1} {advice}", rows
            pause(r,p2=bool(side))
            assert gameplay(r) == before
            # Both rotations and a sideways move are blocked.
            for button in (0x80,0,0x40,0,1,0):
                tap(button)
            assert r.r(p+"po")== (1 if clear else 3) and r.r(p+"px")==3
            for _ in range(18):
                tap(4)
            assert r.r(p+"lines")==int(clear)
            assert r.r(p+"vcount")== (18 if clear else 21)
    print("PASS pause chart checks the lower color inside a narrow shaft")


def test_tucked_pairs():
    # Two red halves clear the buried pair only if both fit below
    # the roof. Check the forecast against a real sideways tap.
    for mode, side in ((0,0), (2,0), (2,1)):
        r = boot(mode,9)
        p = f"P{side+1}::"
        assert (r.r(p+"cur_a"),r.r(p+"cur_b")) == (RED,RED)
        initial = r.nes.save()
        def tap(key):
            r.step(0 if side else key, btn2=key if side else 0)
        for col, direction in ((4,1),(2,2)):
            for roof in (11,12):
                r.nes.load(initial)
                b = Board().column(col,[V(RED)]*2).put(roof,col,V(BLUE))
                install(r,side,b)
                if mode:
                    install(r,1-side,clean())
                if roof == 11 and mode == 0:
                    # An open pair takes priority over a harder slide.
                    saved = r.nes.save()
                    edge = 0 if col == 4 else 7
                    install(r,side,b.column(edge,[V(RED)]*2))
                    pause(r)
                    wait_done(r)
                    assert text(r)[13] == f"STACK RED PAIR IN COL {edge+1}", text(r)[13]
                    r.nes.load(saved)
                tap(0x80)
                for _ in range(40):
                    if r.r(p+"py")==13:
                        break
                    tap(4)
                assert r.r(p+"py")==13 and r.r(p+"po")&1
                before = gameplay(r)
                pause(r,p2=bool(side))
                wait_done(r)
                rows = text(r)
                pause(r)
                assert gameplay(r)==before
                tap(direction)
                clear = roof==11
                assert r.r(p+"px")== (col if clear else 3)
                for _ in range(10):
                    tap(4)
                    if r.r(p+"state") != 1:
                        break
                tap(0)
                tap(0)
                assert r.r(p+"vcount")== (1 if clear else 3)
                expected = f"TUCK: STACK RED IN COL {col+1}"
                assert (rows[13+6*side]==expected) == clear, rows
                assert (rows[22]==f"RX: P{side+1} CLEAR SETUP") == clear, rows
    print("PASS upright tucks below two-cell roofs, one-cell slit blocks entry")


def test_flat_tucks():
    # The outside half slides under a blue roof to meet two red germs.
    # A ledge below either half is enough. With neither support, the
    # capsule can visit the same square but must fall past the match.
    for mode, side in ((0, 0), (2, 0), (2, 1)):
        r = boot(mode, 9)
        p = f"P{side+1}::"
        initial = r.nes.save()

        def tap(key):
            r.step(0 if side else key, btn2=key if side else 0)

        for key, x, roof, end in ((1, 4, 5, 6), (2, 2, 2, 0)):
            for y, support, sealed in ((15, None, False), (13, x, False),
                                       (13, x+1, False), (13, None, False),
                                       (15, None, True)):
                r.nes.load(initial)
                b = Board().put(y-1, roof, V(BLUE))
                for col in (end, end+1):
                    b.put(y, col, V(RED))
                if support is not None:
                    b.put(y+1, support, V(YELLOW))
                if sealed:
                    b.put(y, roof, V(YELLOW))
                install(r, side, b)
                if mode:
                    install(r, 1-side, clean())
                for _ in range(40):
                    if r.r(p+"py") == y:
                        break
                    tap(4)
                assert r.r(p+"py") == y
                start = r.r(p+"vcount")
                frozen = gameplay(r)
                pause(r, p2=bool(side))
                wait_done(r)
                rows = text(r)
                pause(r)
                assert gameplay(r) == frozen
                tap(key)
                assert r.r(p+"px") == (3 if sealed else x)
                for _ in range(12):
                    tap(4)
                    if r.r(p+"state") != 1:
                        break
                tap(0)
                tap(0)
                clear = not sealed and (y == 15 or support is not None)
                assert start - r.r(p+"vcount") == (2 if clear else 0)
                cue = f"TUCK: RED PAIR IN {x+1}-{x+2}"
                assert (rows[13+6*side] == cue) == clear, rows
                assert (rows[22] == f"RX: P{side+1} CLEAR SETUP") == clear, rows
    print("PASS flat tucks on floor and ledges, blocked and unsupported gaps")


def test_last_slide():
    # Only the floor permits this slide. The final tick first tries
    # gravity, so the identical RIGHT tap then locks short of the gap.
    from medsim import GRAVITY_TABLE, SPEED_BASE
    for mode, side in ((0, 0), (2, 0), (2, 1)):
        r = boot(mode, 9)
        p = f"P{side+1}::"
        def tap(key):
            r.step(0 if side else key, btn2=key if side else 0)

        install(r, side, Board().put(14,5,V(BLUE)).put(15,6,V(RED)).put(15,7,V(RED)))
        if mode:
            install(r, 1-side, clean())
        for _ in range(40):
            if r.r(p+"py") == 14:
                break
            tap(4)
        # With one row left the forced fall succeeds. The player
        # can still shift on that very tick, even at maximum speed.
        above = r.nes.save()
        r.w(r.L[p+"speed"], 2)
        r.w(r.L[p+"speedups"], 49)
        pause(r)
        wait_done(r)
        assert text(r)[13+6*side] == "TUCK: RED PAIR IN 5-6"
        pause(r)
        tap(1)
        assert (r.r(p+"px"), r.r(p+"py")) == (4, 15)
        # At the floor the clear is now inevitable without further input.
        pause(r)
        wait_done(r)
        assert text(r)[13+6*side] == "TUCK: RED PAIR IN 5-6"
        pause(r)
        for _ in range(4):
            tap(0)
        assert r.r(p+"vcount") == 1
        r.nes.load(above)
        for _ in range(2):
            tap(4)
            if r.r(p+"py") == 15:
                break
        assert r.r(p+"py") == 15 and not r.r(p+"pcnt")
        floor = r.nes.save()
        for speed, boosts in ((0, 0), (1, 4), (2, 48), (2, 49)):
            threshold = GRAVITY_TABLE[SPEED_BASE[speed]+boosts]
            for left in range(min(1, threshold), -1, -1):
                r.nes.load(floor)
                r.w(r.L[p+"speed"], speed)
                r.w(r.L[p+"speedups"], boosts)
                for _ in range(threshold-left):
                    tap(0)
                assert r.r(p+"pcnt") == threshold-left
                before = gameplay(r)
                pause(r, p2=bool(side))
                wait_done(r)
                rows = text(r)
                pause(r)
                assert gameplay(r) == before
                tap(1)
                assert r.r(p+"px") == 3+left
                for _ in range(5):
                    tap(4)
                assert r.r(p+"vcount") == (1 if left else 3)
                assert (rows[13+6*side] == "TUCK: RED PAIR IN 5-6") == bool(left), (side, speed, boosts, left, rows)
                assert (rows[22] == f"RX: P{side+1} CLEAR SETUP") == bool(left), rows
    print("PASS last legal slide and automatic lock on both controllers")


def test_shaft_exit():
    # Drop upright through column 3. The roof forces a turn in place
    # before either shift, so RIGHT needs a release on the third tick.
    from medsim import GRAVITY_TABLE, SPEED_BASE
    for mode, side in ((0, 0), (2, 0), (2, 1)):
        r = boot(mode, 9)
        p = f"P{side+1}::"

        def tap(key):
            r.step(0 if side else key, btn2=key if side else 0)

        b = Board().put(15, 6, V(RED)).put(15, 7, V(RED))
        for x in (1, 3, 4, 5):
            b.put(14, x, V(BLUE))
        install(r, side, b)
        if mode:
            install(r, 1-side, clean())
        tap(0x82)
        for _ in range(40):
            if r.r(p+"py") == 15:
                break
            tap(4)
        assert [r.r(p+field) for field in ("px", "py", "po", "pcnt")] == [2, 15, 3, 0]
        floor = r.nes.save()
        for ticks, keys in ((3, (64, 1, 1)), (4, (64, 1, 0, 1))):
            r.nes.load(floor)
            r.step(0, GRAVITY_TABLE[SPEED_BASE[r.r(p+"speed")]] - ticks)
            pause(r, p2=bool(side))
            wait_done(r)
            rows = text(r)
            assert (rows[13+6*side] == "TUCK: RED PAIR IN 5-6") == (ticks == 4), rows
            assert (rows[22] == f"RX: P{side+1} CLEAR SETUP") == (ticks == 4), rows
            pause(r)
            for key in keys:
                tap(key)
            r.step(0, 4)
            assert r.r(p+"vcount") == (4 if ticks == 4 else 6)
    print("PASS turn before sliding out of a shaft on both ports")


def test_chart_travel():
    # At the ledge, shift + turn fits in a single tick. A second
    # column needs another shift before gravity locks the pair.
    from medsim import GRAVITY_TABLE, SPEED_BASE
    for mode, side in ((0, 0), (2, 0), (2, 1)):
        r = boot(mode, 9)
        p = f"P{side+1}::"
        initial = r.nes.save()

        def tap(key):
            r.step(0 if side else key, btn2=key if side else 0)

        for x in (4, 5, 6):
            r.nes.load(initial)
            b = Board().column(x, [V(RED), V(RED)])
            for col in range(3, x):
                b.put(14, col, V(BLUE))
            install(r, side, b)
            if mode:
                install(r, 1-side, clean())
            for _ in range(40):
                if r.r(p+"py") == 13:
                    break
                tap(4)
            assert r.r(p+"py") == 13 and not r.r(p+"pcnt")
            state = r.nes.save()
            limit = GRAVITY_TABLE[SPEED_BASE[r.r(p+"speed")]]
            for ticks in sorted({2*(x-3)-1, x-4, 2}, reverse=True):
                r.nes.load(state)
                r.step(0, limit-ticks)
                pause(r, p2=bool(side))
                wait_done(r)
                rows = text(r)
                pause(r)
                if not mode and x == 5 and ticks == 2:
                    # The hint assumes one pad. Solo still accepts a
                    # second RIGHT edge on the other controller.
                    ready = r.nes.save()
                    tap(0x81)
                    r.step(0, btn2=1)
                    r.step(0, 4)
                    assert r.r(p+"lines") == 1 and r.r(p+"vcount") == 2
                    r.nes.load(ready)
                tap(0x81)
                for _ in range(x-4):
                    tap(0)
                    tap(1)
                r.step(0, 5)
                hit = ticks >= 2*(x-3)-1
                assert r.r(p+"lines") == int(hit)
                assert r.r(p+"vcount") == x-3 + (0 if hit else 2)
                assert (rows[13+6*side] == f"STACK RED PAIR IN COL {x+1}") == hit, rows
                assert (rows[22] == f"RX: P{side+1} CLEAR SETUP") == hit, rows
    print("PASS shift and turn together, one and two tick travel limits")


def test_same_color_clears():
    from puzzle_mode import steer_and_drop
    r = boot(seed_hi=9)
    assert (r.r("P1::cur_a"),r.r("P1::cur_b")) == (RED,RED)
    initial = r.nes.save()

    def play(b, x, turn, hint):
        r.nes.load(initial)
        install(r,0,b)
        before = gameplay(r)
        pause(r)
        wait_done(r)
        rows = text(r)
        assert rows[13] == hint and rows[22] == "RX: P1 CLEAR SETUP", rows
        pause(r)
        assert gameplay(r) == before
        steer_and_drop(r,x,turn)
        assert r.r("P1::vcount")==1 and r.r("P1::lines")==1

    play(Board().column(7,[V(RED)]*2).put(15,0,V(BLUE)),7,3,"STACK RED PAIR IN COL 8")
    for x, start, stop in ((0,2,4),(6,4,3)):
        b = Board().put(15,start,V(RED)).put(15,start+1,V(RED)).put(15,stop,V(BLUE))
        play(b,x,0,f"RED PAIR: COLS {x+1}-{x+2}")

    # The gap is two cells wide. Either end alone can support the pair.
    for support in (3,4):
        b = Board().put(14,2,V(RED)).put(14,5,V(RED)).put(15,support,V(BLUE))
        play(b,3,0,"RED PAIR: COLS 4-5")

    # A mixed pair can't complete a two-germ stack. Matching halves
    # can't bridge a gap that is wider than the capsule, either.
    for game,b in ((boot(),Board().column(7,[V(YELLOW)]*2)),
                   (boot(seed_hi=9),Board().put(15,2,V(RED)).put(15,6,V(RED)))):
        install(game,0,b)
        pause(game)
        wait_done(game)
        assert text(game)[22] == "RX: GROUP MATCHING COLORS", text(game)
    print("PASS live matching pairs, outer columns, one-sided support and near misses")


def test_flat_row_doubles():
    from puzzle_mode import steer_and_drop
    r = boot()
    initial = r.nes.save()
    for x, turn in ((3,0),(3,2),(0,2),(6,0)):
        left, right = (BLUE,YELLOW) if not turn else (YELLOW,BLUE)
        for height in ((0,2) if x == 3 else (3,)):
            y = 15-height
            supports = [(x,x+1)]
            if height and x != 6:
                supports.append((x,))
            if height and x != 0:
                supports.append((x+1,))
            if height and x == 3:
                supports.append(())  # Both runs are too high to reach on landing.
            for columns in supports:
                for short in (False,True):
                    r.nes.load(initial)
                    board = Board().put(6,0 if x == 6 else 7,V(RED))
                    for col in columns:
                        for row in range(y+1,16):
                            board.put(row,col,V(RED))
                    for i in range(3):
                        if x == 0:
                            board.put(y+i+1,x,V(left))
                        else:
                            board.put(y,x-1-i,V(left))
                        if short and i == 2:
                            continue
                        if x == 6:
                            board.put(y+i+1,x+1,V(right))
                        else:
                            board.put(y,x+2+i,V(right))
                    install(r,0,board)
                    pause(r)
                    wait_done(r)
                    cue = text(r)[13]
                    name = 'BLUE' if left == BLUE else 'YELLOW'
                    if short or not columns:
                        assert 'DOUBLE' not in cue, cue
                    else:
                        assert cue == f'DOUBLE: {name} LEFT IN {x+1}-{x+2}', cue
                    pause(r)
                    steer_and_drop(r,x,turn)
                    expected = 2-short if columns else 0
                    assert r.r('P1::lines') == expected, (x,turn,height,columns,short)
    r = boot(seed_hi=9)
    initial = r.nes.save()
    for x in (0,3,6):
        r.nes.load(initial)
        y = 12 if x != 3 else 15
        board = Board().put(6,0 if x else 7,V(BLUE))
        for i in range(3):
            if x == 3:
                board.put(y,i,V(RED)).put(y,5+i,V(RED))
            else:
                col = 0 if not x else 7
                board.put(y+1+i,col,V(RED)).put(y+1+i,1 if not x else 6,V(BLUE))
                board.put(y,2+i if not x else 5-i,V(RED))
        install(r,0,board)
        pause(r)
        wait_done(r)
        cue = text(r)[13]
        assert ('DOUBLE' in cue) == (x != 3), cue
        pause(r)
        steer_and_drop(r,x,0)
        assert r.r('P1::lines') == 1+(x != 3)
    print("PASS flat double on floor, ledges, raised rows, mixed axes and short runs")


def test_adjacent_stacks():
    from puzzle_mode import steer_and_drop
    for seed, a, b in ((0x12, BLUE, YELLOW), (9, RED, RED)):
        r = boot(seed_hi=seed)
        initial = r.nes.save()
        for x, turn in ((0, 0), (3, 2), (6, 2)):
            left, right = (a, b) if not turn else (b, a)
            name = ("", "RED", "YELLOW", "BLUE")[left]
            for short in (False, True):
                r.nes.load(initial)
                board = Board().column(x, [V(left)]*3).column(x+1, [V(right)]*(3-short))
                board.put(15, 0 if x else 7, V(RED))
                install(r, 0, board)
                before = gameplay(r)
                pause(r)
                wait_done(r)
                cue = text(r)[13]
                if short:
                    assert "DOUBLE" not in cue, cue
                else:
                    assert cue == f"DOUBLE: {name} LEFT IN {x+1}-{x+2}", cue
                pause(r)
                assert before == gameplay(r)
                steer_and_drop(r, x, turn)
                assert r.r("P1::lines") == 2-short
                assert r.r("P1::vcount") == (3 if short else 1)
    print("PASS adjacent triples, reversed pairs and unequal supports")


def test_upright_forecast():
    from puzzle_mode import steer_and_drop
    r = boot()
    initial = r.nes.save()
    for col,lower,upper,turn in ((0,YELLOW,BLUE,3),(7,BLUE,YELLOW,1)):
        for double,stack in ((False,True),(True,True),(True,False),(False,False)):
            r.nes.load(initial)
            b = Board().put(15,7-col,V(RED))
            if stack:
                b.column(col,[V(upper)]*3)
            else:
                b.put(13,col,V(RED))
            for dx in (1,2,3):
                x = col ^ dx
                b.put(12,x,V(lower))
                if double:
                    b.put(11,x,V(upper))
            install(r,0,b)
            before = gameplay(r)
            pause(r)
            wait_done(r)
            rows = text(r)
            color = "YELLOW" if lower == YELLOW else "BLUE"
            if double or stack:
                label = "DOUBLE" if double else "CHAIN"
                assert rows[13] == f"{label}: {color} LOW IN COL {col+1}", rows
            else:
                assert rows[13] == f"{color} 3-ROW: GAP IN COL {col+1}", rows
            chain = stack and not double
            assert rows[22] == ("RX: P1 CHAIN SETUP" if chain else "RX: P1 CLEAR SETUP"), rows
            pause(r)
            assert gameplay(r) == before
            steer_and_drop(r,col,turn)
            assert r.r("P1::lines") == 1+int(double or stack)
            assert r.nes[0x7824] == 1+int(chain)  # exp_cur_waves
            assert r.r("P1::vcount") == (4 if double and stack else 1 if stack else 2)
    print("PASS upright hints distinguish simultaneous clears, delayed chains and singles")


def test_released_halves():
    from puzzle_mode import steer_and_drop

    def play(b, col, expected, left):
        r = boot()
        install(r, 0, b)
        for key, value in (("cur_id", 0), ("cur_a", RED), ("cur_b", RED)):
            r.w(r.L["P1::"+key], value)
        pause(r)
        wait_done(r)
        assert text(r)[13] == expected + str(col+1), text(r)[13]
        assert r.ram(0x400,128) == b.b
        pause(r)
        steer_and_drop(r, col, 1)
        assert r.r("P1::vcount") == left, (col, r.ram(0x400,128))

    chain_hint = "CHAIN: RED INTO COL "
    single_hint = "RED 3-ROW: GAP IN COL "
    # Two loose halves fall two rows. Neither can complete the second
    # line alone. Change just one color and the blue germs must survive.
    for flip in (False, True):
        for color in (BLUE, YELLOW):
            b = Board()
            for x in (0,1):
                b.put(15, x, V(YELLOW))
            for x in (4,5):
                b.put(15, x, V(BLUE))
            for x in (1,2,3):
                b.put(14, x, V(RED))
            b.put(13, 2, BLUE).put(13, 3, color)
            if flip:
                b.b = [b.b[i^7] for i in range(128)]
            play(b, 3 if flip else 0, chain_hint if color == BLUE else single_hint,
                 2 if color == BLUE else 4)

    # A release can also land in the cleared row, atop a vertical three.
    b = Board().put(13, 0, V(YELLOW)).column(2, [V(BLUE)]*3)
    for x in (1,2,3):
        b.put(12, x, V(RED))
    b.put(11, 2, BLUE)
    play(b, 0, chain_hint, 1)

    # Cutting the bottom of an upright pair frees its top. Turn
    # the same cap yellow and the three blue germs stay put.
    for flip in (False, True):
        for top in (BLUE, YELLOW):
            b = Board().put(13, 0, V(YELLOW)).column(2, [V(BLUE)]*3)
            b.put(12, 1, V(RED)).put(12, 3, V(RED))
            b.put(12, 2, 0x10 | RED).put(11, 2, 0x20 | top)
            if flip:
                b.b = [b.b[i^7] for i in range(128)]
            play(b, 7 if flip else 0, chain_hint if top == BLUE else single_hint,
                 1 if top == BLUE else 4)

    # The entire upright can ride a loose half or stand on the cut.
    # It needs both blues to finish the vertical line. A yellow top
    # leaves the pair intact, with only the red row gone.
    for loose in (0, 1):
        for color in (BLUE, YELLOW):
            b = Board().put(13, 0, V(YELLOW))
            b.put(12, 1, V(RED)).put(12, 3, V(RED))
            b.column(2, [V(YELLOW)]*(1+loose) + [V(BLUE)]*(2-loose)
                     + [V(RED)] + [BLUE]*loose + [0x10 | BLUE, 0x20 | color])
            play(b, 0, chain_hint if color == BLUE else single_hint,
                 2+loose if color == BLUE else 4)

    # Both ends lose support. Check a second clear under either end.
    for other in (1, 3):
        b = Board().put(13, 0, V(YELLOW))
        b.column(2, [V(BLUE)]*3 + [V(RED)])
        b.put(12, 1, V(RED)).put(12, 3, V(RED))
        b.put(13, other, V(YELLOW))
        b.put(11, min(2, other), 0x40 | BLUE)
        b.put(11, max(2, other), 0x30 | BLUE)
        play(b, 0, chain_hint, 2)

    # One end sits on a yellow germ outside the cut. Neither moves.
    for flip in (0, 7):
        b = Board().put(13, 0^flip, V(YELLOW)).put(12, 4^flip, V(YELLOW))
        b.column(3^flip, [V(BLUE)]*3 + [V(RED)])
        b.put(12, 1^flip, V(RED)).put(12, 2^flip, V(RED))
        b.put(11, 3, 0x40 | BLUE).put(11, 4, 0x30 | BLUE)
        play(b, flip, single_hint, 5)

    # With a deeper gap under one end, a single support still holds
    # the whole pair up. Remove it and two falling blues finish four.
    for support in (False, True):
        b = Board().put(13, 0, V(YELLOW))
        for x in (1, 2, 3):
            b.put(12, x, V(RED))
        b.put(11, 1, 0x40 | YELLOW).put(11, 2, 0x30 | BLUE)
        b.put(10, 2, BLUE).put(14, 2, V(BLUE)).put(15, 2, V(BLUE))
        if support:
            b.put(13, 1, V(YELLOW))
        play(b, 0, single_hint if support else chain_hint, 4 if support else 1)

    # Two loose halves have to move together to complete the stack.
    # A germ above the falling blue stays fixed and cannot count.
    for top in (BLUE, YELLOW, V(BLUE)):
        b = Board().put(13, 0, V(YELLOW))
        b.column(2, [V(YELLOW), V(BLUE), V(BLUE), V(RED), BLUE, top])
        b.put(12, 1, V(RED)).put(12, 3, V(RED))
        play(b, 0, chain_hint if top == BLUE else single_hint,
             {BLUE:2, YELLOW:4, V(BLUE):5}[top])


def test_tall_release_inputs():
    # A row spanning the central gap releases 84 loose halves. The
    # repeating two-cell stripes never form a line, so the chart must
    # search to the end. Every frame still has to poll the controllers.
    r = boot(2)
    b = Board()
    for x in (0,1,2,4,5,6):
        b.column(x, [V(RED)] + [YELLOW + ((y//2+x//2)%2) for y in range(14)])
    install(r, 0, b)
    install(r, 1, clean())
    pause(r)
    count = 0
    for _ in range(100):
        if r.r("pc_state") == 3:
            state = r.nes.save()
            for port in (1,2):
                r.step(START if port == 1 else 0, 1, btn2=START if port == 2 else 0)
                r.step(0,5)
                assert not r.r("paused"), (count,port)
                r.nes.load(state)
            count += 1
        elif count:
            break
        r.step(0)
    assert 0 < count < 100
    wait_done(r)
    assert text(r)[13] == "RED 3-ROW: GAP IN COL 4", text(r)
    assert r.ram(0x400,128) == b.b


def buried():
    b = Board()
    b.column(6, [V(YELLOW), RED, BLUE, RED, BLUE, RED])
    b.put(15, 0, V(YELLOW))
    b.put(15, 2, V(BLUE))
    return b

def colors(*germs):
    b = Board()
    for col, color in enumerate(germs):
        b.put(15, col, V(color))
    return b


SCENARIOS = [
    # A new maximum must not become a zero minimum. Yellow leads
    # 1:2:0 while blue leads 2:2:3 by one, below the heavy threshold.
    ("vs_color_extremes", 2, lambda: colors(RED,YELLOW,YELLOW),
     lambda: colors(RED,YELLOW,BLUE,RED,YELLOW,BLUE,BLUE),
     ["BLUE SHORTAGE", "BLUE LEADS THE VIRUS COUNT"]),
    ("1p_clean", 0, clean, None,
     ["CLEAN BOARD - NO CAPSULES", "VIRUS COLORS ARE BALANCED", "COLUMNS STABLE - TOP 1"]),
    ("1p_choked", 0, choked, None,
     ["DANGER HIGH - CUT THE STACK", "RED HEAVY (6)", "COL 2 CHOKED - HEIGHT 13"]),
    ("vs_p1_combo", 2, combo, many,
     ["P1 LEADS BY 5", "RED 3-ROW: GAP IN COL 4", "P2  R:4  Y:3  B:3"]),
    ("vs_cpu_neck", 1, neck, combo,
     ["CPU LEADS BY 11", "P1 UNDER PRESSURE!", "NECK DANGER: COL 4", "RX: P1 MUST CLEAR THE NECK"]),
    ("1p_chain", 0, chain, None,
     ["CHAIN: RED INTO COL 1", "RX: P1 CHAIN SETUP"]),
    ("1p_buried", 0, buried, None,
     ["COL 7 BURIED: 5 ROWS ABOVE", "ALMOST CLEAR - 3 TO GO"]),
    ("2p_blocked", 2, combo, lambda: neck(True),
     ["NECK BLOCKED: COL 4!", "P2 UNDER PRESSURE!"]),
    ("vs_even", 2, clean, clean,
     ["DEAD EVEN - ANYONE CAN WIN"]),
]

def check_meter_ink(ink):
    # Sample actual meter pixels rather than palette indices. The red
    # doubles as warning text, and blue draws the VITALS header.
    colors = [np.array(ink(col), dtype=float) for col in (10, 17, 24)]
    red, yellow, blue = colors
    assert red[0] > max(red[1:]) and blue[2] > max(blue[:2]), colors
    assert min(yellow[:2]) > yellow[2], colors
    for rgb in colors:
        linear = np.where(rgb <= 10, rgb/3294.6, ((rgb/255 + .055)/1.055)**2.4)
        contrast = 1 + 20 * np.dot(linear, [.2126, .7152, .0722])
        assert contrast >= 4.5, (rgb, contrast)


def run_scenario(name, mode, b1, b2, expected):
    # Deal red/red for the red chain, including the normal sprite cache.
    r = boot(mode, seed_hi=9 if name == "1p_chain" else 0x12)
    install(r, 0, b1())
    if b2:
        install(r, 1, b2())
    before = protected(r)
    pause(r, p2=(mode == 2))
    assert r.r("paused") == 1 and r.r("pc_view") == 1, name
    play_nt = nt(r, NT0)     # entering pause flushes any pending board upload
    initial = text(r)
    assert "READING THE CHART..." in initial, (name, initial)
    raw = nt(r)
    assert "PAUSE - WARD ROUNDS" in initial, (name, initial)
    assert raw[2*32 + 6] == 0x7C and raw[2*32 + 2] == 0x12, f"{name}: banner title not in the inverted font"
    assert raw[1*32 + 1] == 0x22 and raw[28*32 + 30] == 0x25, f"{name}: outer frame missing"
    # The relocated horizontal rule still needs a solid two-pixel stroke.
    tiles = Path(ROM).read_bytes()[-4096:]
    rule = raw[32+2]
    assert tiles[16*rule:16*rule+16] == bytes([0,0,255,255,0,0,0,0])*2
    assert raw[4*32 + 3] == 0x63, f"{name}: VITALS label not in the bold font"
    seen = wait_done(r)
    lines = text(r)
    print(f"== {name}: states {seen}")
    for y in [5, 6, 10, 11, 12, 13, 16, 17, 18, 19, 22]:
        if lines[y]:
            print("   ", lines[y])
    for e in expected:
        assert e in lines, f"{name}: missing {e!r}\n" + "\n".join(lines)
    raw = nt(r)
    # A rail drawn after the horizontal dividers erases all six tees.
    for row in range(2, 28):
        ends = (raw[row*32+1], raw[row*32+30])
        if row in (8, 20, 25):
            assert ends == (0x2A, 0xDC) and raw[row*32+2:row*32+30] == bytes([0x2C])*28
        else:
            assert ends == (0x27, 0x27), (name, row, ends)
    # colour-coded virus meters: one small virus icon per colour on the meter rows
    meter_rows = [14] + ([15] if mode else [])
    for y in meter_rows:
        row = raw[y*32:(y+1)*32]
        board = (b1 if y == 14 else b2)().b
        for color, column in enumerate((11,18,25),1):
            filled = min(5, board.count(V(color)))
            expected_bar = bytes([0x3A+color]*filled + [0x3F]*(5-filled))
            assert row[column:column+5] == expected_bar, (name,y,color,filled,row)
        assert row[10] == 0x5D and row[17] == 0x5F and row[24] == 0x60, f"{name}: virus meter missing on row {y}"
        # A palette boundary used to split the red meter after cell one.
        # Inspect the actual pixels, including both player rows.
        def ink(x):
            return tuple(r.frame[y*8+3, x*8+3])
        check_meter_ink(ink)
        red = ink(10)
        assert all(ink(x) == red for x in range(11,11+min(5,board.count(V(RED)))))
    attr = raw[0x3C0:]
    danger = name in ("1p_choked", "vs_cpu_neck", "2p_blocked")
    if danger:
        # Long warnings used to end with white letters. Both rails
        # stay cyan while all ink between them uses the meter red.
        pixels = r.frame[5*8:7*8,2*8:30*8].reshape(-1,3)
        assert set(map(tuple,np.unique(pixels,axis=0))) == {(0,0,0),red}, name
    want = [0x11] + [0]*6 + [0x44] if danger else [0x55]*8
    assert list(attr[8:16]) == want, f"{name}: VITALS band colour {list(attr[8:16])} != {want}"
    # Check each full band including the right edge. A short run
    # moves every subsequent palette boundary by one attribute.
    plain = bytes([0x55]*8)
    bands = [bytes.fromhex("d5 f5 f5 f5 f5 f5 f5 75"),
             bytes(want), plain,
             bytes.fromhex("55 55 05 05 05 05 05 45"), plain,
             bytes.fromhex("99 aa aa aa aa aa aa 66"),
             bytes.fromhex("55 d5 f5 55 55 f5 55 55"), plain]
    assert attr == b"".join(bands), (name, attr.hex())
    assert 2 in seen and 3 in seen and 4 in seen and 6 in seen
    d = diff(before, protected(r))
    assert not d, f"{name}: RAM changed while paused: {d}"
    assert nt(r, NT0) == play_nt, f"{name}: play nametable changed during pause"
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        Image.fromarray(r.frame).save(os.path.join(OUT, name + ".png"))
    pause(r, p2=(mode == 2))
    assert r.r("paused") == 0 and r.r("pc_view") in (0, 2), name
    assert all(r.nes[a] == 0xFF for a in SCRATCH), f"{name}: scratch not restored"
    # Unpausing rebuilds the display: virus animation tiles and the VS trophy
    # refresh counter are display-only. Everything else must remain identical.
    after = protected(r)
    for addr in list(range(0x700, 0x800)) + list(range(0x200, 0x260)) + [0xFC]:
        before.pop(addr, None)
        after.pop(addr, None)
    d = diff(before, after)
    assert not d, f"{name}: RAM changed after unpause: {d}"
    # Let the normal split upload refresh the injected board, without changing it.
    return r

def gameplay(r):
    names = ["s0", "s1", "gframe", "ticks", "mode", "mstate"]
    out = [r.r(n) for n in names]
    out += r.ram(r.L["gframe"], 2)
    out += r.ram(0x400, 0x200)
    out += r.ram(0x310, 0x92)
    for p in ["P1::", "P2::"]:
        for n in ["state", "px", "py", "po", "pcnt", "cur_id", "nxt_id", "pidx",
                  "vcount", "locked", "throw_t", "crng", "wins"]:
            out.append(r.r(p+n))
        out += r.ram(r.L[p+"score"], 3)
    return out

def canonical(t):
    # Virus wiggle frames represent the same cell.
    if 0x61 <= t <= 0x63:
        return 0x94 + (t - 0x60)
    if 0x65 <= t <= 0x67:
        return 0x94 + (t - 0x64)
    return t

def same_screen(a, b):
    return all(canonical(x) == canonical(y) for x, y in zip(a, b))

def test_shared_resume():
    # A held button changes hands during pause. A continuous hold
    # on either original pad must still suppress a duplicate tap.
    for mode in (0,1):
        r = Rom(ROM, LAB)
        r.start_game(0,0,27,37,mode=mode,level2=0,speed2=0,nocopro=True)
        r.step(0,36)
        initial = r.nes.save()
        for port in (0,1):
            def play(a,b,n=1):
                r.step(b if port else a,n,btn2=a if port else b)
            for key,field,held,fresh in ((1,"px",4,5),(2,"px",2,1),
                                         (128,"po",3,2),(64,"po",1,2)):
                for original in ("first","both"):
                    r.nes.load(initial)
                    other = key if original=="both" else 0
                    play(key,other)
                    assert r.r("P1::"+field)==held
                    play(START|key,other)
                    play(key,other,12)
                    play(0x20|key,other,4)
                    play(key,other,5)
                    assert r.r("paused") and r.r("pc_view")==3
                    play(key,key,3)
                    play(0,key,4)
                    play(0,key|START)
                    play(0,key,3)
                    assert not r.r("paused")
                    expected = held if original=="both" else fresh
                    assert r.r("P1::"+field)==expected, (mode,port,key,original)
    print("PASS pause handoff with overlapping taps and uninterrupted holds")


def test_resume_edges():
    # Releasing a button during pause must rearm it. A continuous
    # hold, or a tap released before resuming, must not repeat.
    for mode, port in ((0, 1), (1, 2), (2, 1), (2, 2)):
        r = Rom(ROM, LAB)
        r.start_game(3, 0, 34, 37, mode=mode, level2=3, nocopro=True)
        r.step(0, 55)
        initial = r.nes.save()
        side = "P2::" if mode == 2 and port == 2 else "P1::"
        def play(keys, count=1):
            r.step(keys if port == 1 else 0, count, keys if port == 2 else 0)
        for key, field, first, second in ((128,"po",3,2), (64,"po",1,2),
                                           (1,"px",4,5), (2,"px",2,1)):
            for action in ("repress", "hold", "tap"):
                r.nes.load(initial)
                play(key)
                assert r.r(side+field) == first
                held = key if action == "hold" else 0
                play(START | held, 4)
                play(held, 28)
                play(0x20 | held, 4)  # frozen board allows B
                play(held, 8)
                assert r.r("paused") and r.r("pc_view") == 3, (mode, port, key, action, r.r("pc_view"))
                play(key, 4)
                end = 0 if action == "tap" else key
                play(end, 3)
                assert r.r(side+field) == first
                play(START | end)
                play(end, 2)
                expected = second if action == "repress" else first
                assert not r.r("paused")
                assert r.r(side+field) == expected, (mode, port, key, action, r.r(side+field))
    # START redraws the chart over multiple video frames. Release
    # for only one frame, including each of the redraw samples.
    r = Rom(ROM, LAB)
    r.start_game(3, 0, 34, 37, mode=0)
    r.step(0, 55)
    r.step(0x80)
    initial = r.nes.save()
    for release in range(8):
        r.nes.load(initial)
        for tick in range(9):
            r.step((0 if tick == release else 0x80) | (START if tick == 0 else 0))
        r.step(0x80, 12)
        assert r.r("paused") and r.r("P1::po") == 3
        r.step(START | 0x80)
        r.step(0x80, 3)
        assert not r.r("paused") and r.r("P1::po") == 2, release
    print("PASS held, tapped and re-pressed controls across pause on each human port")


def test_cancel_and_determinism():
    for mode in [0, 1, 2]:
        a, b = boot(mode), boot(mode)
        for k, delay in enumerate([0, 1, 2, 4, 10, 18, 20, 30, 36, 40, 60, 120, 400]):
            original_nt = nt(a, NT0)
            original_frame = np.array(a.frame).copy()
            pause(a)
            # Entering pause flushes any board upload that was still pending.
            # The restored screen must match that latest paused playfield.
            original_nt = nt(a, NT0)
            a.step(0, delay) if delay else None
            pause(a)
            assert a.r("paused") == 0, (mode, delay)
            assert all(a.nes[x] == 0xFF for x in SCRATCH)
            assert gameplay(a) == gameplay(b), f"mode {mode} delay {delay}: unpause changed gameplay"
            now_nt = nt(a, NT0)
            assert same_screen(original_nt, now_nt), (f"mode {mode} delay {delay}: nametable not restored "
                f"{[(i, original_nt[i], now_nt[i]) for i in range(1024) if original_nt[i] != now_nt[i]][:12]}")
            a.step(0, 1)
            b.step(0, 1)
            assert a.r("pc_view") == 0
            # The chart borrows the upload queue. Compare all six
            # commands with uninterrupted play, including addresses.
            # Rotating trophy rows have their own refresh schedule.
            size = 40 if mode else 52
            assert a.ram(0x06A8,size) == b.ram(0x06A8,size), (mode,delay)
            # The restored image must be the playfield, not the commentary overlay.
            # Allow only small differences from virus/avatar animation.
            fr = np.array(a.frame)
            changed = int(np.any(fr != original_frame, axis=2).sum())
            assert changed < 1200, f"mode {mode} delay {delay}: restored frame differs ({changed} pixels)"
            # Backdrop corner is never part of the black commentary overlay.
            assert np.array_equal(fr[0, 0], original_frame[0, 0])
            assert gameplay(a) == gameplay(b), f"mode {mode} delay {delay}: first resumed frame diverged"
            for f in range(12):
                inp = [0, 0x01, 0, 0x02, 0, 0x04][f % 6]
                if f == 11:
                    inp = 0
                a.step(inp, 1)
                b.step(inp, 1)
                assert gameplay(a) == gameplay(b), f"mode {mode} delay {delay} frame {f}: diverged"
            for _ in range(4):
                a.step(0, 1)
                b.step(0, 1)
            assert gameplay(a) == gameplay(b)
        print(f"== cancel/determinism mode {mode}: 13 interruption points OK")

def test_oam_clean_and_board_toggle():
    BTN_SELECT = 0x20
    for mode in (0, 1):
        r = boot(mode)
        # Regression: draw_nt LZSS window in OAM must be cleared so slots 29..63 are $FF
        stray = [(i, r.nes[0x0200 + i*4]) for i in range(29, 64) if r.nes[0x0200 + i*4] < 0xEF]
        assert not stray, f"mode {mode}: stray OAM sprites after start_round: {stray[:8]}"
        play_frame = np.array(r.frame).copy()
        gp0 = gameplay(r)
        # Pause -> commentary chart (pc_view == 1)
        pause(r)
        assert r.r("paused") == 1 and r.r("pc_view") == 1
        r.step(0, 20)
        st_before = r.r("pc_state")
        # SELECT -> paused board view (pc_view == 3)
        r.step(BTN_SELECT, 1)
        r.step(0, 4)
        assert r.r("paused") == 1 and r.r("pc_view") == 3, f"mode {mode}: SELECT did not enter board view ({r.r('pc_view')})"
        board_fr = np.array(r.frame)
        assert np.array_equal(board_fr[0, 0], play_frame[0, 0]), f"mode {mode}: board view backdrop mismatch"
        diff_px = int(np.any(board_fr != play_frame, axis=2).sum())
        assert diff_px < 1200, f"mode {mode}: board view differs from playfield ({diff_px} px)"
        assert gameplay(r) == gp0, f"mode {mode}: gameplay ticked during board view"
        assert r.r("pc_state") == st_before, f"mode {mode}: commentary state mutated during board view"
        # SELECT again -> back to commentary chart (pc_view == 1), commentary continues cleanly
        r.step(BTN_SELECT, 1)
        r.step(0, 4)
        assert r.r("paused") == 1 and r.r("pc_view") == 1, f"mode {mode}: second SELECT did not return to chart"
        for _ in range(420):
            r.step(0, 1)
            if r.r("pc_state") == 7 and r.r("nmi_ready") == 0:
                break
        assert r.r("pc_state") == 7, f"mode {mode}: commentary did not finish after returning from board view (state={r.r('pc_state')})"
        # SELECT -> board view, then START directly from board view -> clean unpause
        r.step(BTN_SELECT, 1)
        r.step(0, 4)
        assert r.r("paused") == 1 and r.r("pc_view") == 3
        pause(r)
        assert r.r("paused") == 0 and r.r("pc_view") in (0, 2)
        assert all(r.nes[x] == 0xFF for x in range(0x0200 + 29*4, 0x0300)), f"mode {mode}: unused OAM not $FF after unpause from board view"
        r.step(0, 2)
        assert r.r("pc_view") == 0
        resumed_fr = np.array(r.frame)
        assert np.array_equal(resumed_fr[0, 0], play_frame[0, 0]), f"mode {mode}: resumed backdrop mismatch"
    print("== OAM clean + SELECT board-view toggle OK")

def test_chart_poll():
    # Open channels above staggered supports keep the path search busy.
    # Tap on every frame through both forecasts, independent of how the
    # analysis is divided up. A held START would hide a missed poll.
    supports = (
        [(6, 0), (7, 2), (7, 7), (9, 3), (9, 7), (12, 2), (15, 0), (15, 7)],
        [(3, 3), (4, 3), (4, 7), (5, 0), (5, 2), (6, 1), (6, 6), (6, 7),
         (7, 2), (9, 3), (9, 6), (11, 1), (13, 0), (14, 1), (14, 7), (15, 5), (15, 6)],
    )
    for mode, frames in ((0, 12), (2, 32)):
        r = boot(mode, 9)
        for side in range(2 if mode else 1):
            prefix = f"P{side + 1}::"
            r.w(r.L[prefix + "speed"], side)
            r.w(r.L[prefix + "speedups"], 4 * side)
            r.w(r.L[prefix + "pcnt"], (24, 7)[side])
            board = Board()
            for row, col in supports[side]:
                board.put(row, col, V(1 + (col + 2 * row) % 3))
            install(r, side, board)
        original = gameplay(r)
        pause(r)
        for frame in range(frames):
            r.step()
            assert r.r("paused") and gameplay(r) == original
            saved = r.nes.save()
            for port in (0, 1):
                r.step(START if port == 0 else 0, btn2=START if port else 0)
                r.step(0, 6)
                assert not r.r("paused"), (mode, frame, port)
                r.nes.load(saved)
    print("== single-frame START during path search on both ports OK")


def test_start_edges():
    # Either pad can pause the match. Holding through the chart redraw
    # must not unpause, and a new one-frame tap must work on release.
    for port in (0, 1):
        r = boot(2)
        original = gameplay(r)
        r.step(START if port == 0 else 0, 8, btn2=START if port else 0)
        assert r.r("paused") and r.r("pc_view") == 1
        r.step(0)
        pause(r, p2=bool(port))
        assert not r.r("paused") and gameplay(r) == original
        r.step(0, 4)
        pause(r, p2=bool(port))
        assert r.r("paused") and not (r.r("pad2" if port else "pad1") & START)
        pause(r, p2=bool(port))
        assert not r.r("paused")


def test_chart_transition_frames():
    # The typewriter may advance below the header on the button frame.
    # SELECT must not swap the header to gameplay tiles mid-scanline.
    for mode in (0, 1, 2):
        r = boot(mode)
        pause(r)
        r.step(0, 35)
        chart = r.frame[16:80].copy()
        assert np.count_nonzero(chart) > 100
        assert np.array_equal(r.step(0x20)[16:80], chart), (mode, "torn chart")
        r.step(0, 4)
        board = r.frame.copy()
        assert r.r("pc_view") == 3
        assert np.array_equal(r.step(0x20), board), (mode, "torn board")
        r.step(0, 4)
        assert r.r("pc_view") == 1
        # Resume directly from the chart. There must be no black
        # frame before the same frozen board reappears.
        assert np.array_equal(r.step(START)[16:80], chart), (mode, "chart vanished")
        frame = r.step()
        assert np.array_equal(frame, board), (mode, "restored board differs")
    print("== complete chart and board frames through SELECT and START OK")


def test_chart_entry_edges():
    # Sweep the relative timing of the pending VS upload and chart draw.
    # A fresh one-frame press can arrive just as rendering comes back on.
    for port in (0,1):
        for offset in range(24):
            r = boot(2)
            if offset:
                r.step(0, offset)
            original = gameplay(r)
            pause(r, p2=bool(port))
            assert r.r("paused") and r.r("pc_view") == 1, (offset,port)
            pause(r, p2=bool(port))
            assert gameplay(r) == original, (offset,port)
    print("== chart entry: one-frame START at 24 offsets on both ports OK")


def test_quit():
    a, b, select = 0x80, 0x40, 0x20
    hint = b"     B: LEAVE           "
    def prompt(port):
        return f"P{port+1}  A:  QUIT    B:  BACK".encode()

    for mode in range(4):
        for port in (0,1):
            r = boot(mode)
            # A nonzero score would commit if this went through game over.
            r.w(r.L["P1::score"], 99)
            saved = r.ram(0x6000, 0x1800)
            game = gameplay(r)
            settings = r.ram(0x300,16)
            pause(r, p2=bool(port))
            r.step(0, 4)

            def tap(button, pad=port):
                r.step(0 if pad else button, 1, button if pad else 0)
                r.step(0, 6)

            def footer():
                assert r.r("paused") and r.r("pc_view") == 1
                return nt(r)[868:892]

            assert footer() == hint
            # The controller that paused need not be the one leaving.
            tap(b, 1-port)
            assert footer() == prompt(1-port)
            tap(a)
            assert footer() == prompt(1-port)
            tap(b)
            assert footer() == hint
            tap(a|b)
            assert footer() == prompt(port)
            tap(a, 1-port)
            assert footer() == prompt(port)
            tap(b)
            assert footer() == hint
            tap(a)
            assert footer() == hint
            tap(b)
            tap(select)
            tap(b)
            tap(a)
            assert r.r("paused") and r.r("pc_view") == 3
            tap(select)
            assert footer() == hint
            tap(b)
            assert footer() == prompt(port)
            paused = r.nes.save()
            pause(r, p2=bool(port))
            assert not r.r("paused") and gameplay(r) == game
            r.nes.load(paused)
            tap(a)
            r.step(0, 44)
            assert r.r("mode") == 1 and not r.r("paused") and not r.r("pc_view")
            assert r.r("song_cur") == 6 and r.ram(0x300,16) == settings
            assert r.ram(0x6000,0x1800) == saved
            tap(START)
            r.step(0, 42)
            assert r.r("mode") == 2 and r.r("game_mode") == mode
            assert r.ram(r.L["P1::score"], 3) == [0,0,0]
    print("== confirmed exit, cancel, board view and resume on both ports OK")


def test_blocked_volley():
    # Both target columns are full but the spawn lanes are clear.
    # The queue drains without changing a single board cell.
    r = boot(2)
    initial = r.nes.save()
    for side in (0, 1):
        r.nes.load(initial)
        pile = colors(RED)
        for col in (1, 5):
            pile.column(col, [BLUE, YELLOW]*8)
        install(r, side, pile)
        p = f"P{side+1}::"
        r.w(r.L[p+"state"], 0)
        r.w(0x390+side, 2)
        for i, col in enumerate((1, 5)):
            r.w(0x392+4*side+i, col)
            r.w(0x39a+4*side+i, RED)
        r.step(0, 5)
        assert r.r(p+"state") == 4 and not r.nes[0x390+side]
        offset = 0xA4+16*side
        message = nt(r, NT0)[offset:offset+8]
        frozen = protected(r)
        pause(r, p2=bool(side))
        wait_done(r)
        label = text(r)[12+6*side]
        assert (message, label) == (b"0 GOT IN", "JUNK BLOCKED"), (side, message, label)
        assert not diff(frozen, protected(r))
        pause(r)
        r.step(0, 35)
        assert r.r(p+"state") == 1 and nt(r, NT0)[offset:offset+8] == b" "*8
        assert r.ram(0x400+256*side,128) == pile.b
    print("PASS fully blocked junk on both sides, pause, resume and expiry")


def test_settling():
    from emu import setup_combo
    # Compare an empty landing lane with a neck-high stack rescued
    # by a match. Both start with red junk in the spawn row.
    r = boot(2)
    initial = r.nes.save()
    for side in (0, 1):
        r.nes.load(initial)
        pile = colors(RED,YELLOW,BLUE)
        if side:
            pile.column(3, [YELLOW,BLUE]*6 + [RED]*3)
        install(r, side, pile)
        install(r, 1-side, combo())
        p = f"P{1+side}::"
        base = 0x400+256*side
        r.w(r.L[p+"state"], 0)
        r.w(0x390+side, 2)
        for i,col in enumerate((3,7)):
            r.w(0x392+4*side+i, col)
            r.w(0x39a+4*side+i, RED)
        r.step(0,4)
        assert r.nes[base+3] == RED and r.r(p+"state") == 4
        frozen = protected(r)
        pause(r, p2=bool(side))
        wait_done(r)
        rows = text(r)
        assert "BOARD STILL SETTLING" in rows and rows[12+6*side] == "JUNK FALLING", rows
        assert "NECK BLOCKED" not in " ".join(rows)
        assert rows[13+6*(1-side)] == "RED 3-ROW: GAP IN COL 4"
        assert rows[22] == "RX: RESUME TO SEE RESULT"
        assert not diff(frozen, protected(r))
        pause(r)
        for _ in range(600):
            r.step()
            if r.r(p+"state") == 1:
                break
        assert r.r(p+"state") == 1 and not r.nes[base+3]
        assert r.nes[base+123] == (YELLOW if side else RED)
        pause(r)
        wait_done(r)
        rows = text(r)
        assert "BOARD STILL SETTLING" not in rows and "JUNK FALLING" not in rows
        assert rows[12+6*side].startswith("COL"), rows
    # Pause the same real four-line cascade on either side of its
    # gravity pass. The final germ disappears before the chain ends.
    r = Rom(ROM, LAB)
    r.start_game(0,0,27,37)
    r.step(0,36)
    setup_combo(r,1,4,finish=True)
    for total in (3,4):
        for _ in range(150):
            r.step(4)
            if r.r("P1::state") == 3 and r.r("P1::lines") == total:
                break
        pause(r)
        wait_done(r)
        rows = text(r)
        assert rows[12:14] == ["CLEAR IN PROGRESS", f"LINES CLEARED: {total}"], rows
        assert "ALL CLEAR" not in " ".join(rows)
        pause(r)
    r.step(0,80)
    assert r.r("mstate") and r.r("P1::state") == 5
    print("== midair junk, rescued neck and evolving cascade chart OK")


def test_soft_reset():
    r = boot(0)
    pause(r)
    chord = 0x20 | START | 0x80 | 0x40
    r.step(chord, 35)
    r.step(0, 10)
    assert r.r("mode") == 0 and r.r("paused") == 0 and r.r("pc_view") == 0
    print("== soft reset from pause OK")

if __name__ == "__main__":
    selected = set(sys.argv[1:])
    failures = []
    for s in SCENARIOS:
        if selected and s[0] not in selected:
            continue
        try:
            run_scenario(*s)
        except AssertionError as e:
            failures.append(str(e))
            print("FAIL", e)
    if not selected:
        test_competing_warnings()
        test_live_pair()
        test_live_paths()
        test_trapped_colors()
        test_tunnel_stack()
        test_tucked_pairs()
        test_flat_tucks()
        test_last_slide()
        test_shaft_exit()
        test_chart_travel()
        test_same_color_clears()
        test_upright_forecast()
        test_adjacent_stacks()
        test_flat_row_doubles()
        test_released_halves()
        test_tall_release_inputs()
        test_oam_clean_and_board_toggle()
        test_cancel_and_determinism()
        test_chart_poll()
        test_start_edges()
        test_chart_transition_frames()
        test_chart_entry_edges()
        test_resume_edges()
        test_shared_resume()
        test_quit()
        test_blocked_volley()
        test_settling()
        test_soft_reset()
    if failures:
        print(f"FAIL ({len(failures)})")
        sys.exit(1)
    print("PASS")
