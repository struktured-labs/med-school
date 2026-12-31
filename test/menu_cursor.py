#!/usr/bin/env python3
"""Stage-select cursor: exactly one full-width highlight on the logical row,
no leftover bar and no sprite-per-scanline overflow.
Walks every row up/down and nudges each value left/right, 1P, VS-CPU and 2P.
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
from PIL import Image
import numpy as np

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
OUT = os.environ.get("MENU_OUT", "shots/menu_cursor")
os.makedirs(OUT, exist_ok=True)
ASSERT = os.environ.get("MENU_ASSERT", "1") != "0"
OAM = 0x200
# Selected row: a gold background bar, exactly eight pixels high.
CUR_Y = [5*8-1, 8*8-1, 9*8-1, 10*8-1, 11*8-1, 14*8-1, 15*8-1, 16*8-1, 17*8-1,
         20*8-1, 21*8-1, 22*8-1, 23*8-1, 24*8-1, 24*8-1, 24*8-1, 24*8-1]
GOLD = (160, 170, 0)

def oam(r):
    raw = r.ram(OAM, 256)
    return [(raw[i*4], raw[i*4+1], raw[i*4+2], raw[i*4+3], i) for i in range(64)]

def overflow_lines(sprites):
    counts = [0] * 240
    for y, tile, attr, x, i in sprites:
        if y >= 0xEF:
            continue
        for s in range(y, min(240, y + 8)):
            counts[s] += 1
    return [(s, c) for s, c in enumerate(counts) if c > 8]

def check_frame(r, tag, fails):
    row = r.r("menu_row")
    want_y = CUR_Y[row] if row < len(CUR_Y) else None
    spr = oam(r)
    ov = overflow_lines(spr)
    ok = True
    if ov:
        fails.append(f"{tag} overflow {ov[:4]}")
        ok = False
    gold = np.all(r.frame[:, 32:232, :3] == GOLD, axis=2)
    highlighted = [y for y in range(240) if gold[y].sum() >= 60]
    want = list(range(want_y + 1, want_y + 9)) if want_y is not None else []
    if highlighted != want:
        fails.append(f"{tag} highlighted scanlines={highlighted} want={want} row={row}")
        ok = False
    # The bar must span the row, and must stay inside the panel.
    if want:
        y = want[0]
        if not (gold[y, 4] and gold[y, 232-32-5]):
            fails.append(f"{tag} incomplete highlight row={row}")
            ok = False
    outside = np.all(r.frame[:, :32, :3] == GOLD, axis=2).any() or np.all(r.frame[:, 232:, :3] == GOLD, axis=2).any()
    if outside:
        fails.append(f"{tag} highlight outside panel row={row}")
        ok = False
    avatars = [s for s in spr if 16 <= s[4] <= 23 and s[0] < 0xEF]
    if len(avatars) != 8:
        fails.append(f"{tag} missing avatar previews")
        ok = False
    return ok, spr, row, want_y

def to_menu(r):
    if r.r("mode") != 1:
        r.step(0, 40)
        r.press(0x10, hold=2, gap=8)  # title -> menu, then release
        for _ in range(20):
            if r.r("mode") == 1:
                break
            r.step(0)
    assert r.r("mode") == 1, f"not on menu mode={r.r('mode')}"
    r.step(0, 4)

def walk(r, frames, name):
    dest = os.path.join(OUT, name)
    os.makedirs(dest, exist_ok=True)
    fails = []
    # down through all rows, nudge right then left on each, then up again
    def snap(tag):
        r.step(0)
        fr = r.frame.copy()
        ok, spr, row, y = check_frame(r, tag, fails)
        frames.append((tag, fr, row, y, ok))
        if len(frames) <= 80 or not ok:
            Image.fromarray(fr).save(os.path.join(dest, f"{len(frames):03d}_{tag}.png"))
        return row

    to_menu(r)
    start_row = r.r("menu_row")
    # go down until wrap
    seen = []
    for i in range(20):
        row = snap(f"idle_{i}")
        seen.append(row)
        r.step(0x04, 1)  # Down press 1 frame
        r.step(0, 3)
        if r.r("menu_row") == 0 and i > 0:
            snap("wrapped_down")
            break
    # on each logical row (from 0), Right then Left
    # return to row 0
    for _ in range(20):
        if r.r("menu_row") == 0:
            break
        r.step(0x08, 1)
        r.step(0, 2)
    for step in range(16):
        row = r.r("menu_row")
        r.step(0x01, 1)  # Right
        r.step(0, 2)
        snap(f"r_row{row}")
        r.step(0x02, 1)  # Left
        r.step(0, 2)
        snap(f"l_row{row}")
        r.step(0x04, 1)
        r.step(0, 2)
        if r.r("menu_row") == 0 and step > 0:
            break
    # up through all
    r.step(0x08, 1)
    r.step(0, 2)
    for i in range(20):
        snap(f"up_{i}")
        r.step(0x08, 1)
        r.step(0, 2)
        if r.r("menu_row") == 0:
            snap("wrapped_up")
            break
    return fails

def strip(frames, path, band=(40, 200)):
    y0, y1 = band
    thumbs = []
    for tag, fr, row, y, ok in frames[::2][:48]:
        im = Image.fromarray(fr).crop((0, y0, 256, y1))
        thumbs.append(im)
    if not thumbs:
        return
    w, h = thumbs[0].size
    out = Image.new("RGB", (len(thumbs) * (w + 2) - 2, h), (0, 0, 0))
    x = 0
    for im in thumbs:
        out.paste(im, (x, 0)); x += w + 2
    out.save(path)

def check_cpu_rows():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    to_menu(r)
    for mode in range(7):
        if mode:
            r.press(0x01, gap=10)
        assert r.nes[0x305] == mode
        expected = {1:{8}, 3:{4,8}}.get(mode, set())
        screen = nt(r, NT0)
        for logical, row in ((4,11), (8,17)):
            cells = screen[row*32+7:row*32+29]
            if logical in expected:
                assert cells.startswith(b"CPU"), (mode, cells)
            else:
                assert cells == b" "*22, (mode, cells)
        rows = [i for i in range(1,14) if i not in (4,8) or i in expected]
        for btn, order in ((0x04, rows), (0x08, reversed(rows))):
            for target in [*order, 0]:
                r.press(btn, hold=1, gap=3)
                assert r.r("menu_row") == target, (mode, btn, target, r.r("menu_row"))
    print("OK CPU labels and cursor stops in all seven modes")


def check_card_release():
    # Hold START on pad one. Pad two must not open, launch or leave a
    # screen until both controllers release the entry buttons.
    for mode, screen in ((4,1), (5,4), (6,6)):
        r = Rom(ROM, LAB)
        to_menu(r)
        for _ in range(mode):
            r.press(0x01, gap=8)
        r.step(0x10, 20)
        r.step(0x10, 2, btn2=0x40)
        r.step(0, 10, btn2=0x40)
        assert r.r("mode") == 3 and r.nes[0x7811] == screen
        r.step(0, 6)
        if mode == 4:
            # SELECT starts a path on the coach. It also delays arming
            # until released, even after A is released on the other pad.
            r.step(0x80, 15)
            r.step(0x80, 2, btn2=0x20)
            r.step(0, 4, btn2=0x20)
            r.step(0x80, 2, btn2=0x20)
            r.step(0, 10)
            assert r.nes[0x7811] == 2 and r.r("mode") == 3
            r.press(0x40, gap=12)
        # Exit is deliberate. A new tap from either controller should
        # work as soon as setup appears, even during the old 30-frame delay.
        card = r.nes.save()
        for pad in (1, 2):
            r.nes.load(card)
            r.press(0x40, gap=8)
            assert r.r("mode") == 1 and r.nes[0x305] == mode
            r.step(0x02 if pad == 1 else 0, 1, btn2=0x02 if pad == 2 else 0)
            r.step(0, 5)
            assert r.nes[0x305] == mode-1, (mode, pad, "lost fresh LEFT")
        if mode == 6:
            # START can close Records. Holding it must not open it again.
            r.nes.load(card)
            r.step(0x10, 45)
            assert r.r("mode") == 1 and r.nes[0x305] == mode
            r.step(0, 4)
            r.press(0x10, gap=12)
            assert r.nes[0x7811] == screen


def check_seed_repeat():
    r = Rom(ROM, LAB)
    to_menu(r)
    r.press(0x08, gap=10)  # UP wraps to the seed digits
    r.step(0x01, 18)
    assert r.r("menu_row") == 14
    before = r.ram(0x30A, 4)
    held = r.nes.save()
    r.step(0x01)
    r.step(0, 6)
    assert r.r("menu_row") == 15
    for key, delta in ((0x80, 1), (0x40, -1)):
        r.nes.load(held)
        r.step(0x01 | key)
        r.step(0x01, 24)
        expected = before.copy()
        expected[1] = (before[1] + delta) % 16
        assert r.r("menu_row") == 14 and r.ram(0x30A, 4) == expected


def check_value_rows():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    to_menu(r)
    # Change all three batches together. Use different values on
    # each side to catch a swapped destination even on identical rows.
    for addr,value in ((0x300,20),(0x301,2),(0x305,3),(0x306,4),(0x307,0),
                       (0x308,1),(0x309,1),(0x30A,10),(0x30B,0),(0x30C,4),
                       (0x30D,15),(0x30E,4),(0x30F,1),(0x3E0,0),(0x3E1,2),
                       (0x3A2,1),(0x3E2,3)):
        r.w(addr,value)
    r.step(0,35)
    def field(row, col=16):
        # The highlight selects the upper half of the font.
        return bytes(c & 127 for c in nt(r,NT0)[32*row+col:32*row+27])
    for row,value in ((5,"CPU VS CPU"),(8,"20"),(9," HI"),(10,"PETRI"),
                      (11,"AGGRO  EASY"),(14,"04"),(15,"LOW"),(16,"MONITR"),
                      (17,"DEFEND HARD"),(20,"RANDOM"),(21,"FAIR"),
                      (22,"FIXED"),(23,"OFF"),(24,"A 0 4 F")):
        assert field(row) == value.encode().ljust(11), (row,field(row))
    for _ in range(3):
        r.press(0x02,gap=12)
    r.step(0,16)
    assert field(5) == b"1 PLAYER   "
    assert field(11,7) == field(17,7) == b" "*20


def check_conflicts():
    r = Rom(ROM, LAB)
    to_menu(r)

    def tap(one, two=0):
        r.step(one, 2, btn2=two)
        r.step(0, 6)

    # From CPU VS CPU, opposing inputs used to select Training. Keep
    # a simultaneous move on the other axis, including from pad two.
    for _ in range(3):
        tap(1)
    assert r.nes[0x305] == 3
    tap(2, 1)
    assert r.nes[0x305] == 3
    tap(1, 2 | 8)
    assert r.r("menu_row") == 13
    for _ in range(3):
        tap(1)
    tap(4, 8)
    tap(1, 2)
    assert r.r("menu_row") == 16
    tap(0x80, 0x40)
    assert not r.nes[0x309] and r.ram(0x30A, 4) == [0]*4
    tap(0, 0x40)
    assert r.nes[0x309] == 1 and r.ram(0x30A, 4) == [0, 0, 0, 15]
    tap(0x80)
    assert r.ram(0x30A, 4) == [0]*4
    tap(2 | 0x80, 1)
    assert r.ram(0x30A, 4) == [0, 0, 0, 1]
    print("OK opposite setup inputs cancel without losing other edits")


def check_training_launch():
    r = Rom(ROM, LAB)
    to_menu(r)
    for _ in range(4):
        r.press(1, gap=12)
    r.press(0x10, gap=25)
    assert r.ram(0x7811,2) == [1,0]
    # Up wraps to the final page. Holding A should enter that coach
    # once and wait for release instead of starting the drill.
    r.step(0x88, 25)
    assert r.ram(0x7811,2) == [2,84] and r.r("mode") == 3
    r.step(0, 10)
    r.press(0x40, gap=25)
    assert r.ram(0x7811,2) == [1,84]
    r.step(0, 2, btn2=0x14)
    r.step(0, 25)
    assert r.ram(0x7811,2) == [2,0] and r.r("mode") == 3


def check_puzzle_ports():
    r = Rom(ROM, LAB)
    to_menu(r)
    for _ in range(5):
        r.press(1, gap=12)
    r.press(0x10, gap=25)
    assert r.nes[0x7811] == 4

    def both(one, two, row, tier):
        r.step(one, 2, btn2=two)
        assert (r.r("raw1"), r.r("raw2")) == (one, two)
        assert r.nes[0x7825] == row and r.ram(0x7813,3) == [0, tier, tier*6]
        r.step(0, 6)

    both(1, 2, 0, 0)
    both(8, 4, 0, 0)
    both(6, 1, 1, 0)    # Left and Right cancel, still move down
    both(9, 4, 1, 1)    # Up and Down cancel, still change tier
    both(0, 2, 1, 0)
    both(0, 4, 2, 0)

    changes = []
    for frame in range(112):
        old = r.nes[0x7816]
        r.step(btn2=1)
        if old != r.nes[0x7816]:
            assert r.ram(0x7815,2) == [(old+1)%6]*2
            changes.append(frame)
    assert changes == [0, *range(18,90,8), *range(90,112,3)], changes
    r.step(0, 6)
    # Select the adjacent case and launch in the same poll.
    target = (r.nes[0x7816]+1)%6
    r.step(0, 2, btn2=0x11)
    r.step(0, 30)
    assert r.r("mode") == 2 and r.nes[0x7815] == target, (r.r("mode"), target)
    print("OK independent controller inputs, second-pad repeat and same-frame launch")


def check_transitions():
    # Keep the old card intact on the button frame. While rendering
    # is off, even a few scanlines of palette data can flash visibly.
    for mode, keys in ((4, (16, 128, 1, 128)), (5, (16, 128)), (6, (16, 64))):
        r = Rom(ROM, LAB)
        to_menu(r)
        for _ in range(mode):
            r.press(1, gap=10)
        for key in keys:
            # The lower text area excludes the animated coach and cursor.
            text = r.step()[144:224, 24:232].copy()
            outgoing = r.step(key)
            if key != 16:
                assert np.array_equal(outgoing[144:224, 24:232], text), (mode, key, "old card torn")
            levels = []
            for _ in range(8):
                frame = r.step()
                levels.append(np.count_nonzero(np.any(frame != 0, axis=2)))
            # A complete redraw takes one or more dark frames, then
            # returns to a full card or bottle with no partial frame.
            assert 0 in levels and levels[-1] > 3000, (mode, key, levels)
            dark = levels.index(0)
            assert all(n > 3000 for n in levels[:dark]), levels
            first = next(i for i,n in enumerate(levels) if i > dark and n)
            assert min(levels[first:]) > 3000, (mode, key, levels)
    print("OK clean transitions through Training, Study, Puzzle, play and Records")


def check_delayed_launch():
    # A previous live match can leave either generator selected. Rapid
    # launches alone miss the extra frame after idling on CASE FILES.
    for variant in ("medschool", "medschool_pastel", "medschool_silent"):
        r = Rom(f"build/{variant}.nes", f"build/{variant}.labels")
        to_menu(r)
        r.step(0, 1)
        for _ in range(5):
            r.press(1, gap=10)
        r.press(16, hold=1, gap=8)
        fresh = r.nes.save()
        for generator, draws in enumerate((128, 120)):
            for gap in (0, 1, 5, 8, 16, 30, 46, 97):
                r.nes.load(fresh)
                r.w(r.L["rng_mode"], generator)
                r.w(r.L["s0"], 0xAB)
                r.w(r.L["s1"], 0xCD)
                if gap:
                    r.step(0, gap)
                r.step(128)
                dark = False
                for _ in range(8):
                    frame = r.step()
                    if not frame.any():
                        dark = True
                    elif dark:
                        assert np.count_nonzero(np.any(frame, axis=2)) > 3000
                        break
                else:
                    raise AssertionError(("delayed launch", variant, generator, gap))
                assert r.r("mode") == 2
                seed = 0xABCD
                for _ in range(draws):
                    feedback = ((seed >> 9) ^ (seed >> 1)) & 1
                    seed = (seed >> 1) | (feedback << 15)
                assert (r.r("s0"), r.r("s1")) == divmod(seed, 256), (generator, gap)
    print("OK delayed puzzle launches and generator state after both queue modes")


def check_opening_bottle(frame, page, cells, colors, case):
    # The frame and wallpaper alone can satisfy the full-screen pixel
    # threshold. Match the very first visible bottle against the record,
    # independently of the live board RAM and its tile buffers.
    board = frame[80:208, 96:160].reshape(16, 8, 8, 8, 3)
    lit = board.any(axis=(1, 3, 4)).ravel()
    occupied = np.zeros(128, dtype=bool)
    for pos, cell in cells:
        occupied[pos] = True
        y, x = divmod(pos, 8)
        tile = page[(10+y)*32+12+x]
        color = cell & 3
        assert (tile & 3) == color, (case, pos, tile, cell)
        if cell & 4:
            assert (tile & 0xFC) in (0x94, 0x60, 0x64), (case, pos, tile)
        else:
            shape = (0x80, 0x90, 0x8C, 0x88, 0x84)[cell >> 4]
            assert (tile & 0xFC) == shape, (case, pos, tile, cell)
        # A correct tile number can still point to blank CHR or be
        # rendered through the wrong palette on a partial redraw.
        rgb = tuple(board[y, :, x].max(axis=(0, 1)))
        assert colors.setdefault(color, rgb) == rgb, (case, pos, color, rgb)
    assert np.array_equal(lit, occupied), (case, np.flatnonzero(lit != occupied))


def check_launch_budget():
    # Isolate record decoding and the bookmark write from navigation.
    # Restore a fresh picker each time so every launch changes its slot.
    from still import picker, BTN_LEFT, BTN_SEL, BTN_A, puzzle_records, nt, NT0
    records = puzzle_records()
    r = picker()
    for stationary in (False, True):
        if stationary:
            r.press(BTN_LEFT | BTN_SEL, gap=20)
        state = r.nes.save()
        colors = {}
        for pid in range(252):
            r.nes.load(state)
            for offset, value in enumerate((pid//18, pid//6 % 3, pid, pid % 6)):
                r.w(0x7813+offset, value)
            r.step()
            r.step(BTN_A)
            dark = 0
            for _ in range(8):
                frame = r.step()
                if not frame.any():
                    dark += 1
                else:
                    assert np.count_nonzero(np.any(frame != 0, axis=2)) > 3000, (stationary, pid)
                    if dark:
                        break
            else:
                raise AssertionError(("late launch", stationary, pid+1, dark))
            assert r.r("mode") == 2 and r.nes[0x7815] == pid
            assert bool(r.nes[0x786F]) == stationary
            check_opening_bottle(frame, nt(r, NT0), records[pid]["cells"],
                                 colors, (stationary, pid+1))
        assert len(set(colors.values())) == 3, colors
        r.nes.load(state)
    print("OK all 504 NORMAL and STILL launches reach a full bottle within eight frames")


def main():
    check_delayed_launch()
    check_launch_budget()
    check_transitions()
    check_training_launch()
    check_puzzle_ports()
    check_conflicts()
    check_value_rows()
    check_card_release()
    check_seed_repeat()
    check_cpu_rows()
    all_fails = []
    all_frames = []
    for mode, name in ((0, "1p"), (1, "vs_cpu"), (2, "2p")):
        r = Rom(ROM, LAB)
        to_menu(r)
        r.w(0x305, mode)  # cfg_mode
        r.step(0, 4)
        fails = walk(r, all_frames, name)
        all_fails.extend([f"{name}: {x}" for x in fails])
        print(f"{name}: fails={len(fails)}")
        for line in fails[:8]:
            print(" ", line)
    os.makedirs(OUT, exist_ok=True)
    if all_frames:
        Image.fromarray(all_frames[0][1]).save(os.path.join(OUT, "menu_first.png"))
        strip(all_frames, os.path.join(OUT, "strip_long.png"))
    print(f"total issue lines={len(all_fails)} -> {OUT}")
    if ASSERT:
        if all_fails:
            print("FAIL")
            sys.exit(1)
        print("PASS")
    else:
        print("CAPTURE_ONLY")

if __name__ == "__main__":
    main()
