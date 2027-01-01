"""A live upright must keep every colored pixel while crossing the rim."""
from still import (BTN_A, BTN_B, BTN_LEFT, BTN_RIGHT, BTN_START, Rom,
                   pose, to_menu, wait_pair)


def check(variant):
    r = Rom(f"build/{variant}.nes", f"build/{variant}.labels")
    to_menu(r)
    for key in [BTN_RIGHT]*5+[BTN_START]:
        r.press(key, gap=14)
    menu = r.nes.save()
    for still in (False, True):
        r.nes.load(menu)
        if still:
            r.press(BTN_START, gap=18)
        r.press(BTN_A, gap=12)
        wait_pair(r)
        for button in (BTN_A, BTN_B):
            start = r.nes.save()
            r.press(button, hold=1, gap=3)
            assert pose(r)[:2] == (3, 0)
            ref = r.frame[72:88, 120:128, :3].copy()
            mask = ref.max(axis=2) > 60
            assert mask[:8].sum() >= 16 and mask[8:].sum() >= 16
            for col in range(8):
                r.nes.load(start)
                r.press(button, hold=1, gap=1)
                for _ in range(abs(col-3)):
                    r.press(BTN_LEFT if col < 3 else BTN_RIGHT, hold=1, gap=1)
                r.step(0, 60 if still else 3)
                assert pose(r)[:2] == (col, 0)
                x = 96 + col*8
                actual = r.frame[72:88, x:x+8, :3]
                assert (actual[mask] == ref[mask]).all(), (variant, still, col, button)
            r.nes.load(start)
    print("PASS", variant, "both rotations across eight columns in NORMAL and STILL")


if __name__ == "__main__":
    for variant in ("medschool", "medschool_pastel"):
        check(variant)
