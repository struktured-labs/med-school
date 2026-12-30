"""Controller launches with known puzzle-selector seeds, independent of game RNG."""
from puzzle_mode import Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_START, to_menu


def launch(seed, category):
    r = Rom(ROM, LAB)
    to_menu(r)
    for button in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*(9-category):
        r.press(button, hold=2, gap=12)
    assert r.nes[0x7813] == category
    # Fix only the independent selector seed. Let the ROM draw the cases.
    r.w(0x7822, seed & 255)
    r.w(0x7823, seed >> 8)
    r.press(BTN_A, hold=2, gap=24)
    assert r.r("mode") == 2 and r.nes[0x7810] == 2
    return r


def main():
    # $FC falls outside the two complete buckets. $FB maps to case 126.
    random_case = launch(0x3AA2, 7)
    assert random_case.ram(0x7822, 2) == [0x4C, 0xFB]
    assert random_case.nes[0x7815] == 125
    assert random_case.nes[0x7818] == 4 and random_case.nes[0x781A] == 5
    assert random_case.r("P1::vcount") > 0

    # Draws 118,167,204,114,233,252,168,66. Skip repeated categories
    # (114 and 168) and reject 252 before accepting the final case.
    daily = launch(498, 8)
    assert daily.ram(0x782A, 5) == [118, 41, 78, 107, 66]
    assert daily.nes[0x7815] == 118
    assert daily.ram(0x7822, 2) == [0xF8, 0x42]
    print("PASS Random Case rejection, case 126 and Daily Dose without replacement")


if __name__ == "__main__":
    main()
