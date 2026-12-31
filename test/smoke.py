"""Boot and soft-drop two horizontal capsules in a fresh solo game."""
import os
import zlib
from pathlib import Path

from PIL import Image
from emu import Rom

shots = Path(os.environ.get("SMOKE_DIR", "shots"))
shots.mkdir(parents=True, exist_ok=True)
r = Rom("build/medschool.nes", "build/medschool.labels")
r.step(0, 60)
assert r.r("mode") == 0
Image.fromarray(r.frame).save(shots / "smoke_title.png")
r.start_game(5, 1, 0x12, 0x34)
r.step(0, 41)
assert r.r("mode") == 2 and r.r("P1::state") == 1
assert r.r("P1::pidx") == 2 and r.r("P1::py") == 0
opening = r.ram(0x400, 128)
germs = {i:c for i,c in enumerate(opening) if c}
assert len(germs) == r.r("P1::vcount") == 24
assert set(germs.values()) == {5,6,7}
first = r.r("P1::cur_id")
second = r.r("P1::nxt_id")
r.step(0x04, 79)
assert r.r("mode") == 2 and r.r("P1::state") == 1
assert r.r("P1::pidx") == 4 and r.r("P1::vcount") == 24
# The seed puts support at row 6. A continuous DOWN press must carry
# into the next throw. Check the colors and both horizontal links.
expected = opening.copy()
for row,pill in ((5,first),(4,second)):
    expected[row*8+3:row*8+5] = [0x41+pill//3,0x31+pill%3]
assert r.ram(0x400,128) == expected
Image.fromarray(r.frame).save(shots / "smoke_game.png")
print("PASS title, solo spawn, 24 germs, two linked drops and next throw")


def check_random_openings():
    # Vary just the title wait, keeping the confirm cadence identical.
    # Then move the same wait into setup. These used to cancel when
    # the title counter and frame counter were combined with XOR.
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.step(0, 60)
    title = r.nes.save()
    for wait_in_title in (True, False):
        boards, queues = set(), set()
        for delay in range(32):
            r.nes.load(title)
            if wait_in_title and delay:
                r.step(0, delay)
            r.press(0x10, gap=17 if wait_in_title else 17+delay)
            r.step(0x10)
            for _ in range(60):
                if r.r("mode") == 2:
                    break
                r.step()
            assert r.r("mode") == 2 and not r.nes[0x309]
            boards.add(bytes(r.ram(0x400, 128)))
            queues.add(bytes(r.ram(0x310, 128)))
        assert len(boards) == len(queues) == 32, (wait_in_title, len(boards), len(queues))
        # Re-enter the displayed seed. A different wait must not
        # change either the deal or the stream for the next round.
        seed = 0
        for digit in r.ram(0x30A, 4):
            seed = 16*seed + digit
        replay = fixed_opening(seed, 0, 0, level=r.nes[0x300])
        assert replay == ([r.ram(0x400, 128)], r.ram(0x310, 128), (r.r("s0"), r.r("s1")))
    print("PASS RANDOM deals vary with either title or setup timing")


def fixed_opening(seed, mode, rng, level=20, limit=240):
    # Set the four visible digits, leaving the harness seed lock off.
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.step(0, 30)
    r.press(0x10)
    r.step(0, 10)
    r.w(0x300, level)
    r.w(0x305, mode)
    r.w(0x306, level)
    r.w(0x308, 1)  # independent boards
    r.w(0x309, 1)  # fixed
    r.w(0x3A2, rng)
    for i, digit in enumerate(f"{seed:04X}"):
        r.w(0x30A+i, int(digit, 16))
    r.step(0x10)
    for _ in range(limit):
        if r.r("mode") == 2:
            break
        r.step()
    assert r.r("mode") == 2 and r.ram(0x302, 2) == [seed >> 8, seed & 255]
    boards = []
    for player in range(1, 3 if mode else 2):
        cells = r.ram(0x300+256*player, 128)
        assert sum(bool(c) for c in cells) == r.r(f"P{player}::vcount") == 4*(level+1), (seed, mode, rng)
        boards.append(cells)
    if mode:
        assert boards[0] != boards[1]
    return boards, r.ram(0x310, 128), (r.r("s0"), r.r("s1"))


check_random_openings()
for mode in (0, 2):
    for rng in (0, 1):
        fallback = fixed_opening(0x8988, mode, rng)
        assert fixed_opening(0, mode, rng) == fallback
        assert fixed_opening(1, mode, rng) == fallback
        neighbor = fixed_opening(2, mode, rng)
        assert neighbor != fallback
        if not mode and not rng:
            assert neighbor[2] == (0x65, 0x2D)  # unchanged CLASSIC opening
print("PASS fixed seeds 0000 and 0001 deal full boards and queues in solo and VS")


# Slow openings from a sweep of the fixed seeds. Before the lookup
# these spent 124-132 frames in setup. Preserve both the exact deals
# (queue followed by board) and the stream used for later rounds.
for rng, level, seed, checksum, end in (
    (0, 19, 0x6F3A, 0x597B1BB5, (0x5A, 0xA8)),
    (0, 20, 0x5336, 0xA2F21662, (0xAA, 0xD3)),
    (1, 19, 0xAA6E, 0x7210336E, (0x5A, 0xA8)),
    (1, 20, 0xB252, 0x31ABAA52, (0xAA, 0xD3)),
):
    boards, queue, stream = fixed_opening(seed, 0, rng, level, limit=60)
    assert zlib.crc32(bytes(queue + boards[0])) == checksum
    assert stream == end
print("PASS dense openings preserve boards, queues and streams within 60 frames")


def versus_opening(level1, level2, same=False):
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.start_game(level1, 1, 0x12, 0x34, mode=2, level2=level2,
                 boards=0 if same else 1, nocopro=True)
    for _ in range(180):
        if r.r("P1::state") == r.r("P2::state") == 1:
            break
        r.step()
    else:
        raise AssertionError(("VS spawn", level1, level2))
    rows = []
    for player, level in enumerate((level1, level2), 1):
        board = r.ram(0x300 + player*0x100, 128)
        germs = {i:c for i,c in enumerate(board) if c}
        assert set(germs.values()) <= {5,6,7}
        assert len(germs) == r.r(f"P{player}::vcount") == 4*(level+1)
        rows.append(germs)
    return rows, (r.r("s0"),r.r("s1"))


# The same seed must advance past both placements, including when the
# second board gets replaced by a copy. Use the pre-refactor openings.
(light, heavy), seed = versus_opening(0, 20)
assert light == {49:7, 50:7, 64:7, 90:7} and seed == (0x18,0x48)
(heavy, light), seed = versus_opening(20, 0)
assert light == {53:6, 72:5, 73:5, 84:5} and seed == (0xC0,0xC1)
(left, right), seed = versus_opening(11, 11)
copies, copied_seed = versus_opening(11, 11, same=True)
assert left != right and copies == [left,left]
assert seed == copied_seed == (0x4E,0xA0)
print("PASS asymmetric VS placement, shared boards and seed progression")


def check_attacks():
    # Finish a VS clear with known line totals and colors on each side.
    # A queued attack must survive a second send without consuming RNG.
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.start_game(0,1,0x12,0x34,mode=2,level2=0,boards=0,nocopro=True)
    for _ in range(180):
        if r.r("P1::state") == r.r("P2::state") == 1:
            break
        r.step()
    else:
        raise AssertionError("missing VS spawn")
    initial = r.nes.save()
    layouts = {2: ((1,5),(2,6),(3,7)), 3: ((1,3,6),(2,5,7)),
               4: ((1,3,5,7),(2,3,6,7))}
    for sender in (0,1):
        side = f"P{sender+1}::"
        target = 1-sender
        colors = [2,1,3,1]
        for lines, patterns in [*layouts.items(), (6,layouts[4]), (1,[()]), (0,[()])]:
            for index, cols in enumerate(patterns):
                r.nes.load(initial)
                # Equal feedback bits give the requested next pattern index.
                seed = (2*index,0x30+2*index)
                r.w(r.L["s0"],seed[0])
                r.w(r.L["s1"],seed[1])
                r.w(r.L[side+"state"],2)
                r.w(r.L[side+"from_lock"],1)
                r.w(r.L[side+"lines"],lines or 4)
                for j,color in enumerate(colors):
                    r.w(r.L[side+"gcol"]+j,color)
                if not lines:
                    r.w(0x390+target,1)
                    r.w(0x392+4*target,7)
                    r.w(0x39A+4*target,3)
                r.step()
                assert r.r(side+"state") == 0
                assert (r.r("s0"),r.r("s1")) == ((index,seed[1]>>1) if cols else seed)
                expected = list(zip(cols,colors)) if lines else [(7,3)]
                n = r.nes[0x390+target]
                assert n == len(expected) and not r.nes[0x390+sender]
                got = list(zip(r.ram(0x392+4*target,n),r.ram(0x39A+4*target,n)))
                assert got == expected, (sender,lines,got,expected)


check_attacks()
print("PASS both VS queues, attack patterns, overflow cap and seed consumption")


def check_backdrop(r, name, dynamic):
    """Compare static tiles and all palette attributes to the packed screen."""
    source = iter(Path(f"build/nt_{name}.bin").read_bytes())
    expected = bytearray()
    for flags in source:
        for bit in range(8):
            if flags & (1 << bit):
                expected.append(next(source))
            else:
                distance = next(source) + 1
                for _ in range(next(source)):
                    expected.append(expected[-distance])
            if len(expected) >= 1024:
                break
    assert len(expected) == 1024
    # Skip just the live HUD, blinking prompt, selectors and playfields.
    actual = bytes(r.nes.save())[9186:10210]
    if name == "vs":
        for side, start in ((1, 70), (2, 86)):
            level = r.r(f"P{side}::level")
            speed = ("LOW", "MED", " HI")[r.r(f"P{side}::speed")]
            expected[start:start+6] = f"{level:02} {speed}".encode()
    for top, left, height, width in dynamic:
        for y in range(top, top+height):
            start = y*32 + left
            expected[start:start+width] = actual[start:start+width]
    assert actual == expected, (name, [i for i in range(1024) if expected[i] != actual[i]])


def check_transitions():
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.step(0, 48)
    check_backdrop(r, "title", [(27, 10, 1, 8)])
    r.press(0x10, gap=22)
    check_backdrop(r, "menu", [(5, 4, 1, 25), (8, 16, 17, 7)])
    setup = r.nes.save()
    for mode, name, dynamic in (
        (0, "game", [(5, 1, 10, 8), (10, 12, 16, 8)]),
        (2, "vs", [(3, 4, 2, 24), (10, 4, 16, 8), (10, 20, 16, 8)]),
    ):
        r.nes.load(setup)
        r.w(0x305, mode)
        r.step(0, 6)
        r.press(0x10, gap=38)
        assert r.r("mode") == 2
        check_backdrop(r, name, dynamic)


check_transitions()
print("PASS all four compressed screens and their palette attributes")
