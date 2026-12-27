#!/usr/bin/env python3
"""VS CPU 'CPU' row (difficulty): RANDOM default, display order RANDOM/EASY/MED/HARD,
one random roll per best-of-5 match kept across its rounds, explicit picks unchanged,
and RANDOM still selected after returning to the menu."""
import sys
from collections import Counter
sys.path[:0] = ["test", "ref"]
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
DIFF1, DIFF2 = 0x3E0, 0x3E1
PICK1, PICK2 = 0x783A, 0x783B
RANDOM = 3

def menu(delay=0, mode=1):
    r = Rom(ROM, LAB)
    r.step(0, 30 + delay)
    r.press(0x10)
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
        r.press(0x04)
        r.step(0, 4)
    raise AssertionError(f"row {row} not reached")

def start(r):
    r.step(0, 4)
    r.press(0x10)
    for _ in range(120):
        r.step(0)
        if r.r("mode") == 2:
            break
    assert r.r("mode") == 2, "match did not start"
    r.step(0, 10)

def next_round(r, winner=1):
    # winner 1: P1 wins the round; winner 2: P2 wins it
    prev = r.r("round_no")
    if winner == 1:
        r.w(r.L["P1::state"], 5)  # ST_WIN
    else:
        r.w(r.L["P2::state"], 5)
    for _ in range(200):
        r.step(0)
        if r.r("mstate") != 0:
            break
    assert r.r("mstate") == 1, ("expected round over, not match over", r.r("mstate"))
    r.step(0, 10)
    r.press(0x10)
    for _ in range(200):
        r.step(0)
        if r.r("mode") == 2 and r.r("mstate") == 0 and r.r("round_no") != prev:
            r.step(0, 8)
            return
    raise AssertionError("next round did not start")

def knobs(r, p):
    return tuple(r.r(f"{p}::k_{k}") for k in ("mist", "pace", "react", "tuck", "sdt", "soft", "nz"))

def main():
    # 1. cold boot default + selector order and bounds on the P2 CPU row (VS CPU)
    r = menu()
    assert r.nes[DIFF1] == RANDOM and r.nes[DIFF2] == RANDOM, (r.nes[DIFF1], r.nes[DIFF2])
    goto_row(r, 8)
    order = [3, 0, 1, 2]
    for i, want in enumerate(order):
        assert r.nes[DIFF2] == want, (i, r.nes[DIFF2])
        if i < 3:
            r.press(0x01); r.step(0, 6)
    r.press(0x01); r.step(0, 6)
    assert r.nes[DIFF2] == 2, "right bound"
    for want in (1, 0, 3):
        r.press(0x02); r.step(0, 6)
        assert r.nes[DIFF2] == want, (want, r.nes[DIFF2])
    r.press(0x02); r.step(0, 6)
    assert r.nes[DIFF2] == 3, "left bound"
    assert r.nes[DIFF1] == RANDOM
    print("PASS VS CPU menu defaults to RANDOM; order RANDOM/EASY/MED/HARD with bounds")

    # CPU VS CPU: P1 CPU row too
    r = menu(mode=3)
    goto_row(r, 4)
    assert r.r("menu_row") == 4
    seq = [r.nes[DIFF1]]
    for _ in range(3):
        r.press(0x01); r.step(0, 6)
        seq.append(r.nes[DIFF1])
    assert seq == order, seq
    assert r.nes[DIFF2] == RANDOM
    print("PASS CPU VS CPU P1 CPU row cycles the same way")

    # 2. RANDOM rolls a valid pick, locked across rounds of one best-of-5
    picks = Counter()
    for delay in range(48):
        r = menu(delay)
        start(r)
        assert r.nes[DIFF2] == RANDOM
        pick = r.nes[PICK2]
        assert pick in (0, 1, 2), pick
        k0 = knobs(r, "P2")
        seen = [pick]
        # alternate winners so the best-of-5 runs all five rounds (2-2 before round 5)
        for rnd, w in enumerate((1, 2, 1, 2)):
            next_round(r, w)
            assert r.r("round_no") == rnd + 2, r.r("round_no")
            assert r.nes[PICK2] == pick, ("re-rolled within match", delay, rnd, pick, r.nes[PICK2])
            assert knobs(r, "P2") == k0, ("CPU knobs changed within match", delay, rnd)
            assert r.nes[DIFF2] == RANDOM
            seen.append(r.nes[PICK2])
        picks[pick] += 1
    assert set(picks) == {0, 1, 2}, picks
    print("PASS RANDOM pick locked across rounds 1-4 of a match; picks seen", dict(picks))

    # 3. fresh matches can roll different picks
    fresh = []
    for delay in range(48):
        r = menu(delay)
        start(r)
        fresh.append(r.nes[PICK2])
        # finish the match (P1 wins 3 rounds) and return to the menu, then start again
    assert len(set(fresh)) > 1, fresh
    # same boot: play a match, return to menu, start a new match; picks may differ
    r = menu(2)
    start(r)
    seqm = [r.nes[PICK2]]
    for m in range(12):
        for rnd in range(2):
            next_round(r)
        # third P1 win ends the match
        r.w(r.L["P1::state"], 5)
        for _ in range(200):
            r.step(0)
            if r.r("mstate") == 2:
                break
        assert r.r("mstate") == 2, r.r("mstate")
        assert r.nes[PICK2] == seqm[-1], "pick changed on the deciding round"
        r.step(0, 10)
        r.press(0x10)
        for _ in range(200):
            r.step(0)
            if r.r("mode") == 1:
                break
        assert r.r("mode") == 1
        r.step(0, 40 + 3 * m)
        assert r.nes[DIFF2] == RANDOM, "menu lost RANDOM after returning"
        start(r)
        seqm.append(r.nes[PICK2])
    assert len(set(seqm)) > 1, seqm
    print("PASS fresh matches re-roll (sequence", seqm, "); menu keeps RANDOM on return")

    # 4. explicit picks behave exactly as before (compare knobs to a reference run)
    ref = {}
    for d in (0, 1, 2):
        r = menu(5)
        r.w(DIFF2, d)
        start(r)
        assert r.nes[PICK2] == d, (d, r.nes[PICK2])
        ref[d] = knobs(r, "P2")
        for _ in range(2):
            next_round(r)
            assert r.nes[PICK2] == d and knobs(r, "P2") == ref[d]
        assert r.nes[DIFF2] == d
    assert len(set(ref.values())) == 3, ref
    print("PASS explicit EASY/MED/HARD unchanged across rounds", ref)

    # RANDOM resolves to exactly one of the explicit difficulty setups
    matched = Counter()
    for delay in range(48):
        r = menu(delay)
        start(r)
        k = knobs(r, "P2")
        which = [d for d in ref if ref[d] == k]
        assert which == [r.nes[PICK2]], (delay, k, which, r.nes[PICK2])
        matched[which[0]] += 1
    print("PASS rolled pick plays exactly that difficulty", dict(matched))

    # explicit pick persists on return to menu
    r = menu(1)
    r.w(DIFF2, 2)
    start(r)
    r.w(r.L["P2::wins"], 2)
    r.w(r.L["P1::state"], 6)  # P2's third win: match over
    for _ in range(200):
        r.step(0)
        if r.r("mstate") == 2:
            break
    assert r.r("mstate") == 2
    r.step(0, 20)
    r.press(0x10)
    for _ in range(200):
        r.step(0)
        if r.r("mode") == 1:
            break
    r.step(0, 40)
    assert r.r("mode") == 1 and r.nes[DIFF2] == 2
    print("PASS explicit HARD persists on returning to menu")
    print("PASS")

if __name__ == "__main__":
    main()
