"""Controller launches with known puzzle-selector seeds, independent of game RNG."""
from puzzle_mode import Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_START, to_menu


def launch(seed, category):
    r = Rom(ROM, LAB)
    to_menu(r)
    for button in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*(12-category):
        r.press(button, hold=2, gap=12)
    assert r.nes[0x7813] == category
    # Fix only the independent selector seed. Let the ROM draw the cases.
    r.w(0x7822, seed & 255)
    r.w(0x7823, seed >> 8)
    r.press(BTN_A, hold=2, gap=24)
    assert r.r("mode") == 2 and r.nes[0x7810] == 2
    return r


def main():
    # $E5 falls outside the complete bucket. $8F maps to case 144.
    random_case = launch(0x0482, 10)
    assert random_case.ram(0x7822, 2) == [0xBA, 0x8F]
    assert random_case.nes[0x7815] == 143
    assert random_case.nes[0x7818] == 4 and random_case.nes[0x781A] == 4
    assert random_case.r("P1::vcount") > 0

    # $BD is outside the full bucket. $A1 launches the last Link Break.
    last = launch(0x10EA, 10)
    assert last.ram(0x7822, 2) == [0xF0, 0xA1]
    assert last.nes[0x7815] == 161 and last.ram(0x7818,3) == [4,1,2]

    # $BA is rejected and $B3 reaches the very last case.
    last = launch(0x23, 10)
    assert last.ram(0x7822, 2) == [0x5C,0xB3]
    assert last.nes[0x7815] == 179 and last.ram(0x7818,3) == [5,7,5]

    # Draws 129,96,233,46,181,217,47,69,156. Skip repeated category 47.

    daily = launch(1, 11)
    assert daily.ram(0x782A, 5) == [129, 96, 46, 69, 156]
    assert daily.nes[0x7815] == 129
    assert daily.ram(0x7822, 2) == [0x25, 0x9C]
    # Accept both high categories then reject 170, 163 and 154,
    # which would duplicate them before the fourth pick.
    daily = launch(17, 11)
    assert daily.ram(0x782A, 5) == [157, 105, 179, 140, 45]
    assert daily.nes[0x7815] == 157
    assert daily.ram(0x7822, 2) == [0x8E, 0x2D]
    print("PASS Random Case rejection, case 180 and Daily Dose without replacement")


if __name__ == "__main__":
    main()
