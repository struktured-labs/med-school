#!/usr/bin/env python3
"""CPU character (mascot) RANDOM: VS CPU defaults P2's character to RANDOM (5) and shows a
'?' in the P2 avatar slot; CPU difficulty defaults to MED (1) and cycles EASY/MED/HARD.
Starting a match rolls RANDOM into char_pick1/2 (0..4) and keeps that exact character
(sprite avatar + AI personality) across every round of the best-of-5; the menu still shows
RANDOM afterwards so the next match rolls again.  Explicit picks 0..4 are unchanged."""
import sys
from collections import Counter
sys.path[:0] = ["test", "ref"]
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
CHAR1, CHAR2 = 0x30E, 0x30F
DIFF1, DIFF2 = 0x3E0, 0x3E1
PICK1, PICK2 = 0x783A, 0x783B
RANDOM = 5
RIGHT, LEFT, DOWN, START = 0x01, 0x02, 0x04, 0x10

def menu(delay=0, mode=1):
    r = Rom(ROM, LAB)
    r.step(0, 30 + delay)
    r.press(START)
    r.step(0, 12)
    assert r.r("mode") == 1
    r.w(0x305, mode)
    r.step(0, 10)
    return r

def goto_row(r, row):
    for _ in range(20):
        if r.r("menu_row") == row:
            r.step(0, 6)
            return
        r.press(DOWN)
        r.step(0, 4)
    raise AssertionError(f"row {row} not reached")

def start(r):
    r.step(0, 4)
    r.press(START)
    for _ in range(120):
        r.step(0)
        if r.r("mode") == 2:
            break
    assert r.r("mode") == 2, "match did not start"
    r.step(0, 10)

def next_round(r, winner=1):
    prev = r.r("round_no")
    r.w(r.L["P1::state" if winner == 1 else "P2::state"], 5)  # ST_WIN
    for _ in range(200):
        r.step(0)
        if r.r("mstate") != 0:
            break
    assert r.r("mstate") == 1, ("expected round over, not match over", r.r("mstate"))
    r.step(0, 10)
    r.press(START)
    for _ in range(200):
        r.step(0)
        if r.r("mode") == 2 and r.r("mstate") == 0 and r.r("round_no") != prev:
            r.step(0, 8)
            return
    raise AssertionError("next round did not start")

def finish_match_to_menu(r, winner=1):
    r.w(r.L["P1::wins" if winner == 1 else "P2::wins"], 2)
    r.w(r.L["P1::state" if winner == 1 else "P2::state"], 5)
    for _ in range(200):
        r.step(0)
        if r.r("mstate") == 2:
            break
    assert r.r("mstate") == 2, r.r("mstate")
    r.step(0, 20)
    r.press(START)
    for _ in range(200):
        r.step(0)
        if r.r("mode") == 1:
            break
    assert r.r("mode") == 1
    r.step(0, 40)

def knobs(r, p):
    return tuple(r.r(f"{p}::k_{k}") for k in ("wr", "wm", "wg", "wc", "tp", "nz", "pace", "react", "soft", "tuck", "mist", "live", "alt"))

def preview_tiles(r, slot):
    base = 0x200 + 64 + slot
    return [r.nes[base + 4 * i + 1] for i in range(4)]

def check_auto_rematch():
    # A spectator leaves the exhibition running. Accelerate only the
    # result countdown. No START press or trip through setup between sets.
    deals = {}
    for picks in ((RANDOM,RANDOM),(2,RANDOM),(RANDOM,4),(3,0)):
        r = menu(7,mode=3)
        r.w(0x304,0xA5)
        r.w(0x302,27)
        r.w(0x303,37)
        r.w(CHAR1,picks[0])
        r.w(CHAR2,picks[1])
        start(r)
        seen = [set(),set()]
        profiles = {}
        for match in range(6):
            # At the same round boundary and with no completed moves,
            # changing the cast must leave both boards and queue alone.
            if match:
                deal = tuple(bytes(r.ram(a,128)) for a in (0x310,0x400,0x500))
                assert deals.setdefault(match,deal) == deal, (picks,match)
            pair = tuple(r.ram(PICK1,2))
            assert tuple(r.ram(CHAR1,2)) == picks
            for side,choice in enumerate(pair):
                name = f'P{side+1}'
                assert choice in range(5) and r.r(name+'::avatar') == choice
                seen[side].add(choice)
                assert profiles.setdefault(choice,knobs(r,name)) == knobs(r,name)
            if match == 5:
                break
            for wins in range(1,4):
                r.w(r.L['P1::state'],5)
                for _ in range(12):
                    r.step()
                    if r.r('mstate'):
                        break
                assert r.r('mstate') == (2 if wins == 3 else 1)
                assert r.r('P1::wins') == wins
                r.w(r.L['mtimer'],198)
                for _ in range(80):
                    r.step()
                    if r.r('mode') == 2 and r.r('mstate') == 0:
                        break
                r.step(0,8)
                assert r.r('mode') == 2 and r.r('mstate') == 0
                assert r.r('P1::wins') == wins%3
                if wins<3:
                    assert tuple(r.ram(PICK1,2)) == pair
        for side,pick in enumerate(picks):
            if pick == RANDOM:
                assert len(seen[side])>1, (picks,seen)
            else:
                assert seen[side] == {pick}
        assert len(set(profiles.values())) == len(profiles)
    print('PASS exhibition rematches reroll only RANDOM slots between matches')


def check_difficulty_profiles():
    # Pair unlike opponents so an offset error or using P1's difficulty for
    # both players cannot pass. Each side sees all 15 profiles.
    medium = (
        (2, 6,  4, 24, 4,  0, 2, 6, 1, 1,  4, 0,  0),
        (3, 5,  3, 24, 6,  0, 0, 2, 1, 1,  4, 0,  0),
        (1, 6, 10, 28, 3,  1, 0, 0, 1, 1,  8, 1,  0),
        (2, 6,  4, 24, 4, 15, 1, 4, 2, 1, 10, 0, 40),
        (0, 8,  2, 12, 2,  1, 0, 0, 1, 1,  6, 1,  0),
    )
    hard_weights = {0: (1, 7, 3, 16, 3), 1: (2, 6, 4, 24, 6)}
    for c in range(5):
        for d in range(3):
            chars = (c, (c + 1) % 5)
            diff = (d, (d + 1) % 3)
            r = Rom(ROM, LAB)
            r.start_game(6, 1, 0x12, 0x34, mode=3, level2=6,
                         nocopro=True, chars=chars, diff=diff)
            r.step(0, 10)
            for side, avatar, level in zip(("P1", "P2"), chars, diff):
                assert r.r(side + "::avatar") == avatar
                expected = medium[avatar]
                nz, pace, react, soft, _, _, live, alt = expected[5:]
                if level == 0:
                    expected = expected[:5] + (nz | 7, pace + 6, react + 30, 0, 0, 64, 0, alt)
                elif level == 2:
                    expected = hard_weights.get(avatar, expected[:5]) + (
                        nz // 2, 0, 0, soft, 1, 0, live, alt // 2)
                assert knobs(r, side) == expected, (side, avatar, level, knobs(r, side))
                assert r.r(side + "::k_sdt") == (0 if level == 0 else 5)
    print("PASS independent difficulty and personality settings on both sides")

def simultaneous_spawn():
    """Wrap one queue and overflow one mistake counter on the same frame."""
    r = Rom(ROM, LAB)
    r.start_game(0,0,27,37,mode=3,level2=0,speed2=1,boards=0,nocopro=True)
    r.step(0,14)
    for pos, pill in ((127,7),(0,4),(41,2),(42,5)):
        r.w(0x310+pos,pill)

    # One quick player with soft drops and a deliberate mistake, one slow
    # player with the alternative planner. Swap ports to catch fixed writes.
    keys = "pidx crng k_soft k_alt k_mist k_react".split()
    profiles = ((127,43,1,0,255,2), (41,175,0,255,0,32))
    read = "pidx cur_id nxt_id cur_a cur_b pflags crng react_t".split()
    # Each seed advances three times. Both final draws add one jitter
    # frame to the quick reaction floor (12) or slow throw delay (24).
    expected = ((0,7,4,3,2,5,69,15), (42,2,5,1,3,2,17,57))
    for swap in (0,1):
        for side, port in enumerate(("P1::","P2::")):
            r.w(r.L[port+"state"],0)
            for name, value in zip(keys,profiles[side^swap]):
                r.w(r.L[port+name],value)
            counter = r.L[port+"mist_n"]
            r.w(counter,255)
            r.w(counter+1,0)
        r.step()
        for side, port in enumerate(("P1::","P2::")):
            who = side^swap
            assert (r.r(port+"state"),r.r(port+"throw_t")) == (1,24)
            got = tuple(r.r(port+key) for key in read)
            assert got == expected[who], (port,swap,got)
            assert r.ram(r.L[port+"mist_n"],2) == ([255,0] if who else [0,1])
    print("PASS simultaneous queue wrap, CPU rolls, reaction and mistake carry on both ports")


def main():
    check_auto_rematch()
    simultaneous_spawn()
    check_difficulty_profiles()
    # 1. cold boot defaults
    r = menu()
    assert r.nes[DIFF1] == 1 and r.nes[DIFF2] == 1, ("difficulty default MED", r.nes[DIFF1], r.nes[DIFF2])
    assert r.nes[CHAR1] == 0 and r.nes[CHAR2] == RANDOM, ("P1 GRAD, P2 RANDOM", r.nes[CHAR1], r.nes[CHAR2])
    r.step(0, 4)
    p1t, p2t = preview_tiles(r, 0), preview_tiles(r, 16)
    assert p1t == [0xE0, 0xE1, 0xE2, 0xE3], ("P1 preview GRAD", [hex(t) for t in p1t])
    assert p2t == [0x78, 0x79, 0x7A, 0x7B], ("P2 preview ? for RANDOM", [hex(t) for t in p2t])
    print("PASS defaults: difficulty MED, P1 GRAD, P2 character RANDOM with ? preview")

    # 2. difficulty rows cycle EASY/MED/HARD with bounds
    goto_row(r, 8)
    seq = [r.nes[DIFF2]]
    for _ in range(3):
        r.press(RIGHT); r.step(0, 6); seq.append(r.nes[DIFF2])
    assert seq == [1, 2, 2, 2], seq
    for _ in range(3):
        r.press(LEFT); r.step(0, 6); seq.append(r.nes[DIFF2])
    assert seq[4:] == [1, 0, 0], seq
    print("PASS P2 CPU difficulty cycles EASY/MED/HARD only", seq)
    r = menu(mode=3)
    goto_row(r, 4)
    seq = [r.nes[DIFF1]]
    for b in (RIGHT, RIGHT, LEFT, LEFT, LEFT):
        r.press(b); r.step(0, 6); seq.append(r.nes[DIFF1])
    assert seq == [1, 2, 2, 1, 0, 0], seq
    print("PASS CPU VS CPU P1 difficulty cycles EASY/MED/HARD only", seq)

    # 3. character rows include RANDOM (5) at the right end, with ? preview
    r = menu()
    goto_row(r, 7)
    seq = [r.nes[CHAR2]]
    for _ in range(6):
        r.press(LEFT); r.step(0, 6); seq.append(r.nes[CHAR2])
    assert seq == [5, 4, 3, 2, 1, 0, 0], seq
    seen_prev = {}
    for want in range(1, 6):
        r.press(RIGHT); r.step(0, 6)
        assert r.nes[CHAR2] == want, (want, r.nes[CHAR2])
        seen_prev[want] = preview_tiles(r, 16)
    for c in range(1, 5):
        assert seen_prev[c] == [0xE0 + 4 * c + i for i in range(4)], (c, seen_prev[c])
    assert seen_prev[5] == [0x78, 0x79, 0x7A, 0x7B], seen_prev[5]
    goto_row(r, 3)
    r.press(RIGHT); r.step(0, 6)
    for _ in range(4):
        r.press(RIGHT); r.step(0, 6)
    assert r.nes[CHAR1] == 5, ("P1 row reaches RANDOM", r.nes[CHAR1])
    r.press(RIGHT); r.step(0, 6)
    assert r.nes[CHAR1] == 5
    assert preview_tiles(r, 0) == [0x78, 0x79, 0x7A, 0x7B]
    print("PASS character rows cycle GRAD..PETRI,RANDOM with bounds; RANDOM shows ?")

    # 4. RANDOM rolls 0..4, locked across all rounds of one best-of-5, personality matches
    ref = {}
    for c in range(5):
        r = menu(5)
        r.w(CHAR2, c)
        start(r)
        assert r.nes[PICK2] == c and r.r("P2::avatar") == c, (c, r.nes[PICK2], r.r("P2::avatar"))
        ref[c] = knobs(r, "P2")
    assert len(set(ref.values())) == 5, "personalities differ per character"
    picks = Counter()
    for delay in range(60):
        r = menu(delay)
        start(r)
        assert r.nes[CHAR2] == RANDOM
        pick = r.nes[PICK2]
        assert pick in range(5), pick
        assert r.r("P2::avatar") == pick, (pick, r.r("P2::avatar"))
        assert r.r("P1::avatar") == 0 and r.nes[PICK1] == 0
        assert knobs(r, "P2") == ref[pick], ("personality != rolled character", delay, pick)
        for rnd, w in enumerate((1, 2, 1, 2)):
            next_round(r, w)
            assert r.r("round_no") == rnd + 2, r.r("round_no")
            assert r.nes[PICK2] == pick, ("re-rolled within match", delay, rnd)
            assert r.r("P2::avatar") == pick, ("avatar changed within match", delay, rnd)
            assert knobs(r, "P2") == ref[pick], ("CPU personality changed within match", delay, rnd)
            assert r.nes[CHAR2] == RANDOM
        picks[pick] += 1
    assert set(picks) == set(range(5)), picks
    print("PASS RANDOM character locked across rounds 1-5 of a match; picks seen", dict(sorted(picks.items())))

    # 5. returning to the menu keeps RANDOM, and new matches re-roll
    r = menu(2)
    start(r)
    seqm = [r.nes[PICK2]]
    for m in range(14):
        finish_match_to_menu(r)
        r.step(0, 3 * m)
        assert r.nes[CHAR2] == RANDOM, "menu lost RANDOM after returning"
        assert preview_tiles(r, 16) == [0x78, 0x79, 0x7A, 0x7B], "? preview after returning"
        start(r)
        seqm.append(r.nes[PICK2])
        assert r.r("P2::avatar") == r.nes[PICK2]
    assert len(set(seqm)) >= 3, seqm
    print("PASS fresh matches re-roll (sequence", seqm, "); menu keeps RANDOM + ? on return")

    # 6. explicit picks preserved unchanged across rounds and on return
    for c in range(5):
        r = menu(3)
        r.w(CHAR2, c)
        start(r)
        for _ in range(2):
            next_round(r)
            assert r.nes[PICK2] == c and r.r("P2::avatar") == c
        finish_match_to_menu(r)
        assert r.nes[CHAR2] == c, ("explicit pick changed", c, r.nes[CHAR2])
    print("PASS explicit character picks 0..4 unchanged")

    # 7. CPU VS CPU: both RANDOM roll independently and stay valid
    pairs = Counter()
    for delay in range(40):
        r = menu(delay, mode=3)
        r.w(CHAR1, RANDOM)
        start(r)
        a, b = r.nes[PICK1], r.nes[PICK2]
        assert a in range(5) and b in range(5), (a, b)
        assert (r.r("P1::avatar"), r.r("P2::avatar")) == (a, b)
        pairs[(a, b)] += 1
    assert len({a for a, _ in pairs}) >= 3 and len({b for _, b in pairs}) >= 3, pairs
    print("PASS CPU VS CPU both RANDOM roll valid characters", len(pairs), "distinct pairs")

    # 8. P1 RANDOM in 1 PLAYER rolls a real mascot
    r = menu(7, mode=0)
    r.w(CHAR1, RANDOM)
    start(r)
    assert r.nes[PICK1] in range(5) and r.r("P1::avatar") == r.nes[PICK1]
    print("PASS 1 PLAYER P1 RANDOM rolls", r.nes[PICK1])
    print("PASS")

if __name__ == "__main__":
    main()
