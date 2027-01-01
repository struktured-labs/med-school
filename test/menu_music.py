#!/usr/bin/env python3
"""MUSIC selector: RANDOM default, per-round non-repeating tracks, matching
danger variants, and unchanged fixed-track / OFF behaviour.
Six gameplay tracks: ROUNDS, PULSE, VITALS, SWING (upbeat jazz), TRANCE, WEIRD
(quirky wonky battle groove). Selector order: RANDOM ROUNDS PULSE VITALS SWING
TRANCE WEIRD OFF."""
import sys
from collections import Counter
sys.path[:0] = ["test", "ref"]
from emu import Rom
import numpy as np

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
CFG_MUSIC = 0x03E2
CALM = {0: 0, 1: 2, 2: 7, 5: 10, 6: 11, 7: 12}
DANGER = {0: 1, 1: 8, 2: 9, 5: 13, 6: 14, 7: 15}
POOL = [0, 1, 2, 5, 6, 7]
NAMES = {4: "RANDOM", 0: "ROUNDS", 1: "PULSE", 2: "VITALS", 3: "OFF",
         5: "SWING", 6: "TRANCE", 7: "WEIRD"}

rom = open(ROM, "rb").read()
prg_sz = rom[4] * 16384
chr0 = rom[16 + prg_sz:16 + prg_sz + 4096]

def glyph(c):
    t = chr0[c*16:c*16+16]
    return np.array([[((t[y] | t[y+8]) >> (7-x)) & 1 for x in range(8)]
                     for y in range(8)], dtype=bool)

GLYPHS = {ch: glyph(ord(ch)) for ch in " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}

def music_text(r):
    """Decode the rendered MUSIC value, whether or not its row is highlighted."""
    out = ""
    for col in range(16, 22):
        tile = r.frame[23*8:24*8, col*8:col*8+8, :3]
        gold = np.all(tile == (160, 170, 0), axis=2)
        if gold.sum() > 20:
            mask = ~gold
        else:
            mask = np.any(tile != 0, axis=2)
        matches = [ch for ch, g in GLYPHS.items() if np.array_equal(mask, g)]
        assert len(matches) == 1, (col, matches, tile.tolist())
        out += matches[0]
    return out.strip()

def menu(delay=0):
    r = Rom(ROM, LAB)
    r.step(0, 30 + delay)
    r.press(0x10)
    r.step(0, 12)
    assert r.r("mode") == 1
    return r

def goto_music(r):
    for _ in range(20):
        if r.r("menu_row") == 12:
            r.step(0, 8)
            return
        r.press(0x04)
    raise AssertionError("MUSIC row not reached")

def wait_round(r, previous):
    for _ in range(120):
        r.step(0)
        if r.r("mode") == 2 and r.r("mstate") == 0 and r.r("round_no") != previous:
            r.step(0, 8)
            return
    raise AssertionError("next round did not start")

def next_round(r):
    previous = r.r("round_no")
    r.w(r.L["P1::state"], 5)  # ST_WIN
    for _ in range(120):
        r.step(0)
        if r.r("mstate") != 0:
            break
    assert r.r("mstate") != 0
    r.step(0, 10)
    r.press(0x10)
    wait_round(r, previous)

def check_danger(r, choice):
    # Clear the danger zone, then fill it, and verify the matching tempo variants.
    for i in range(128):
        r.w(0x400+i, 0)
        r.w(0x500+i, 0)
    r.w(r.L["P1::state"], 1)
    r.w(r.L["P2::state"], 1)
    r.step(0, 2)
    if choice == 3:
        assert r.r("song_cur") == 0x7F, r.r("song_cur")
    else:
        track = r.nes[0x03F6] if choice == 4 else choice
        assert r.r("song_cur") == CALM[track], (choice, track, r.r("song_cur"))

    r.w(0x400+2, 1)
    r.step(0, 2)
    if choice == 3:
        assert r.r("song_cur") == 0x7F
    else:
        assert r.r("song_pend") == DANGER[track] or r.r("song_cur") == DANGER[track], (
            choice, track, r.r("song_cur"), r.r("song_pend"))
    r.w(0x400+2, 0)
    r.step(0, 2)
    if choice != 3:
        assert r.r("song_pend") == CALM[track] or r.r("song_cur") == CALM[track]

def check_parallel_gravity():
    # A human locks into row 3 while the opposite volley still has
    # several bars to fall. Only the locked stack should change tempo.
    r = Rom(ROM, LAB)
    r.step(0,5)
    r.w(CFG_MUSIC,0)
    r.start_game(0,0,27,37,mode=2,level2=0,speed2=0)
    r.step(0,36)
    for base in (0x400,0x500):
        for i in range(128):
            r.w(base+i,5 if i == 120 else 0)
    for p in ("P1::","P2::"):
        r.w(r.L[p+"vcount"],1)
    initial = r.nes.save()
    for side in (0,1):
        r.nes.load(initial)
        other = 1-side
        base = 0x400+256*side
        falling = f"P{other+1}::"
        for y in range(4,16):
            r.w(base+y*8+3,1+y%2)
        r.w(r.L[falling+"state"],0)
        r.w(0x390+other,2)
        for i,x in enumerate((3,7)):
            r.w(0x392+4*other+i,x)
            r.w(0x39a+4*other+i,3)
        r.step(0,3)
        assert r.r(falling+"state") == 4 and r.r("song_pend") == 255
        assert r.r("song_cur") == CALM[0]
        for _ in range(12):
            r.step(0 if side else 4, btn2=4 if side else 0)
            if r.nes[base+27]:
                break
        assert r.nes[base+27] and r.r(falling+"state") == 4
        assert r.r("song_pend") == DANGER[0], (side,r.r("song_pend"))
        r.step(0,96)
        assert r.r(falling+"state") == 4 and r.r("song_cur") == DANGER[0]
        # Removing the stack should restore calm on the next bar,
        # without having to wait for the other bottle to settle.
        r.w(base+27,0)
        r.w(base+28,0)
        r.step(0,80)
        assert r.r(falling+"state") == 4 and r.r("song_cur") == CALM[0]
    print("PASS each VS stack updates danger during the other side's gravity")


def check_boundary_locks():
    # Two halves fill rows 2 and 3, then clear themselves one tick
    # later. Put the music boundary exactly between the two events.
    for choice in POOL:
        r = Rom(ROM, LAB)
        r.step(0,5)
        r.w(CFG_MUSIC,choice)
        r.start_game(0,0,27,37,mode=2,level2=0,speed2=0)
        r.step(0,36)
        # Trance and Weird now use 16 six-frame rows, like Rounds and Pulse.
        period = 96 if choice in (0, 1, 6, 7) else 80
        for side in (0,1):
            base = 0x400+side*256
            player = f"P{side+1}::"
            for i in range(128):
                y,x = divmod(i,8)
                cell = 0
                if x == 3 and y >= 4:
                    cell = 5 if y <= 5 else 6+y%2
                r.w(base+i,cell)
            r.w(r.L[player+"vcount"],12)
            r.w(r.L[player+"cur_a"],1)
            r.w(r.L[player+"cur_b"],1)
        r.step(0x40,btn2=0x40)
        r.step(0,6)
        initial = r.nes.save()
        for side in (0,1):
            p = f"P{side+1}::"
            for case in ("clear","both","survive","other"):
                r.nes.load(initial)
                if case == "survive":
                    r.w(r.L[p+"cur_b"],2)
                pads = [0,0]
                pads[side] = 4
                if case == "both":
                    pads = [4,4]
                if case == "other":
                    r.w(0x500-256*side+26,6)
                for _ in range(10):
                    r.step(pads[0],btn2=pads[1])
                    if r.r(p+"state") == 2:
                        break
                assert r.r(p+"state") == 2 and r.r("song_pend") == DANGER[choice]
                r.w(r.L["bar_timer"],period-1)
                r.step()
                assert r.r(p+"vcount") == (12 if case == "survive" else 10)
                assert r.r("song_cur") == (DANGER if case == "other" else CALM)[choice]
                r.step()
                if case in ("clear","both"):
                    assert r.r("song_cur") == CALM[choice] and r.r("song_pend") == 255
                    assert r.r("bar_timer") == 1
                else:
                    assert r.r("song_cur") == DANGER[choice]
    print("PASS immediate clears, genuine danger and simultaneous locks at bar boundaries")


def check_random_followups():
    # Replay one round transition with the same game RNG and different
    # music histories. A six-track pool must reach all five alternatives
    # from each track without changing the next deal.
    r = Rom(ROM, LAB)
    r.start_game(0,1,27,37,mode=2,level2=0,speed2=1)
    r.step(0,40)
    initial = r.nes.save()
    deal = None
    for index,previous in enumerate(POOL):
        seen = set()
        for seed in range(64):
            r.nes.load(initial)
            r.w(0x3F7,index+1)    # previous pool index, one-based
            r.w(0x3F8,seed)       # independent music RNG
            r.w(0x3F9,seed*97 & 255)
            next_round(r)
            track = r.nes[0x3F6]
            assert track in POOL and track != previous, (previous,track)
            assert r.r("song_cur") == CALM[track]
            seen.add(track)
            current = (r.ram(0x310,128), r.ram(0x400,128), r.ram(0x500,128),
                       r.r("s0"), r.r("s1"))
            if deal is None:
                deal = current
            assert current == deal, (previous,seed)
            if len(seen) == len(POOL)-1:
                break
        assert seen == set(POOL)-{previous}, (previous,seen)
    print("PASS all 30 non-repeating track transitions with identical deals")


def main():
    check_random_followups()
    check_boundary_locks()
    check_parallel_gravity()
    r = menu()
    assert r.nes[CFG_MUSIC] == 4
    goto_music(r)
    order = [4, 0, 1, 2, 5, 6, 7, 3]
    for i, choice in enumerate(order):
        assert r.nes[CFG_MUSIC] == choice, (i, r.nes[CFG_MUSIC])
        assert music_text(r) == NAMES[choice], (music_text(r), NAMES[choice])
        if i < len(order)-1:
            r.press(0x01)
            r.step(0, 8)
    r.press(0x01)  # upper bound
    assert r.nes[CFG_MUSIC] == 3
    for choice in reversed(order[:-1]):
        r.press(0x02)
        r.step(0, 8)
        assert r.nes[CFG_MUSIC] == choice
        assert music_text(r) == NAMES[choice]
    r.press(0x02)  # lower bound
    assert r.nes[CFG_MUSIC] == 4
    print("PASS selector order, displayed text, default and bounds")

    first = Counter()
    transitions = Counter()
    for mode in (0, 1, 2):
        for delay in (0, 3, 7, 11):
            r = Rom(ROM, LAB)
            r.step(0, delay)
            r.start_game(0, 1, 0x12 + delay, 0x34, mode=mode)
            r.step(0, 8)
            assert r.nes[CFG_MUSIC] == 4
            prev = None
            for n in range(3):
                if n:
                    next_round(r)
                track = r.nes[0x03F6]
                assert track in POOL, track
                assert r.r("song_cur") == CALM[track], (mode, n, track, r.r("song_cur"))
                assert track != prev, ("repeated track", mode, n, track)
                if n == 0:
                    first[track] += 1
                else:
                    transitions[(prev, track)] += 1
                check_danger(r, 4)
                prev = track

    # More first-round samples with different start times.
    for delay in range(18):
        r = Rom(ROM, LAB)
        r.step(0, delay)
        r.start_game(0, 1, 0x21 + delay, 0x43, mode=0)
        r.step(0, 4)
        first[r.nes[0x03F6]] += 1
    assert set(first) == set(POOL), first
    print("PASS random rounds", dict(first), "transitions", dict(transitions))

    for choice in [0, 1, 2, 3, 5, 6, 7]:
        for mode in (0, 2):
            r = Rom(ROM, LAB)
            r.step(0, 5)
            r.w(CFG_MUSIC, choice)
            r.start_game(0, 1, 0x12, 0x34, mode=mode)
            r.step(0, 8)
            for n in range(2):
                if n:
                    next_round(r)
                want = CALM[choice] if choice != 3 else 0x7F
                assert r.r("song_cur") == want, (choice, mode, n, r.r("song_cur"))
                check_danger(r, choice)
            assert r.nes[CFG_MUSIC] == choice
    print("PASS fixed tracks and OFF across rounds, including danger variants")

    # Returning to the menu preserves the chosen setting.
    r = Rom(ROM, LAB)
    r.start_game(0, 1, 0x12, 0x34, mode=0)
    r.w(CFG_MUSIC, 2)
    r.w(r.L["P1::state"], 6)  # ST_LOSE
    r.step(0, 20)
    r.press(0x10)
    for _ in range(120):
        if r.r("mode") == 1:
            break
        r.step(0)
    assert r.r("mode") == 1
    r.step(0, 40)
    goto_music(r)
    assert music_text(r) == "VITALS", music_text(r)
    print("PASS selection persists on returning to menu")

    # Attract demo keeps its title music.
    r = Rom(ROM, LAB)
    r.step(0, 5)
    r.w(r.L["copro_ok"], 0)
    for _ in range(1300):
        r.step(0)
        if r.r("attract") and r.r("mode") == 2:
            break
    r.step(0, 8)
    assert r.r("attract") == 1
    assert r.r("song_cur") == 3, r.r("song_cur")
    print("PASS attract title music")
    print("PASS")

if __name__ == "__main__":
    main()
