"""Grade only surplus movement. Drop, gravity, slides and kicks are legal."""
from still import (BTN_A, BTN_B, BTN_DOWN, BTN_LEFT, BTN_RIGHT, BTN_SEL, BTN_START,
                   NT0, active_slot_base, nt, picker, result, timed_grade, wait_pair)
from puzzle_mode import play_route


def main():
    r = picker()
    menu = r.nes.save()
    assert b"EXTRA MOVES -1 EACH MAX20" in nt(r, NT0)

    def launch(case, still=False):
        r.nes.load(menu)
        if still:
            r.press(BTN_START, gap=16)
        i = case-1
        for off, val in enumerate((i//18, i//6 % 3, i, i % 6)):
            r.w(0x7813+off, val)
        r.press(BTN_A, gap=12)
        wait_pair(r)

    def play(keys, pauses=0, still=False):
        for _ in range(pauses):
            r.press(BTN_START)
            r.press(BTN_START)
        for k in keys:
            r.press(dict(A=BTN_A, B=BTN_B, L=BTN_LEFT, R=BTN_RIGHT)[k], hold=1, gap=1)
        if still:
            r.step(BTN_SEL)
        else:
            for _ in range(80):
                if r.r("P1::state") != 1:
                    break
                r.step(BTN_DOWN)
        return result(r)

    for case, taps, pauses, excess, base in (
            (3, "B", 0, 0, 5), (3, "AAA", 0, 2, 5), (6, "BBB", 1, 2, 5),
            (3, "AAA", 2, 2, 4), (1, "LL", 0, 0, 5),
            (1, "LR"*3+"LL", 0, 6, 4), (1, "AB"*12+"LL", 0, 24, 3)):
        launch(case)
        card = play(taps, pauses)
        grade = timed_grade(r, base)
        assert r.ram(0x781e, 2) == [1, grade], (case, taps, r.ram(0x781e, 2))
        assert r.nes[active_slot_base(r)+0xc0+case-1] == 0x80 | grade
        if not excess:
            assert b"EXTRA" not in card
            continue
        receipt = f"PAUSE {pauses:02} -{2*pauses:02} EXTRA {excess:02} -{min(excess,20):02}".encode()
        assert receipt in card[480:512], (case, card[480:512])
        r.press(BTN_LEFT, gap=18)
        assert receipt in nt(r, NT0)[800:832]
        if case == 1:
            r.press(BTN_SEL, gap=18)
            wait_pair(r)
            assert b"EXTRA" not in play("LL") and r.ram(0x781e,2) == [1,4]
    launch(1, True)
    assert b"EXTRA" not in play("LR"*4+"LL", still=True)
    assert r.ram(0x781e,2) == [1,timed_grade(r)]

    # Case 17 needs a right-left detour. Case 194 needs a low tuck
    # and uses a kick to reach the left wall on the fourth lock.
    for case, route in [(17, [389]), (194, [398,256,313,354,319])]:
        launch(case)
        for c in route:
            target = c//4 % 8, c//32, c % 4
            play_route(r, r.ram(0x400,128), target)
            assert not r.r("puz_moves"), (case, target, r.r("puz_moves"))
        assert b"EXTRA" not in result(r)
        assert r.ram(0x781e,2) == [1,timed_grade(r)]
    print("PASS inverse turns, surplus shifts, pause stacking, cap, retry, STILL and tucks")


if __name__ == "__main__":
    main()
