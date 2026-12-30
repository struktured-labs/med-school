"""Controller launches with known puzzle-selector seeds, independent of game RNG."""
from puzzle_mode import Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_START, to_menu


def launch(seed, category):
    r = Rom(ROM, LAB)
    to_menu(r)
    for button in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*(10-category):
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
    random_case = launch(0x0482, 8)
    assert random_case.ram(0x7822, 2) == [0xBA, 0x8F]
    assert random_case.nes[0x7815] == 143
    assert random_case.nes[0x7818] == 4 and random_case.nes[0x781A] == 4
    assert random_case.r("P1::vcount") > 0

    # Draws 129,96,233,46,181,217,47,69,156,108. Skip the repeated
    # category (47) and reject all four draws outside the full bucket.
    daily = launch(1, 9)
    assert daily.ram(0x782A, 5) == [129, 96, 46, 69, 108]
    assert daily.nes[0x7815] == 129
    assert daily.ram(0x7822, 2) == [0xE2, 0x6C]
    print("PASS Random Case rejection, case 144 and Daily Dose without replacement")


if __name__ == "__main__":
    main()
