"""Controller launches with known puzzle-selector seeds, independent of game RNG."""
from puzzle_mode import Rom, ROM, LAB, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_START, to_menu


def launch(seed, category):
    r = Rom(ROM, LAB)
    to_menu(r)
    for button in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*(8-category):
        r.press(button, hold=2, gap=12)
    assert r.nes[0x7813] == category
    # Fix only the independent selector seed. Let the ROM draw the cases.
    r.w(0x7822, seed & 255)
    r.w(0x7823, seed >> 8)
    r.press(BTN_A, hold=2, gap=24)
    assert r.r("mode") == 2 and r.nes[0x7810] == 2
    return r


def main():
    # Draw $DB is outside the two full buckets. The next draw is $D7,
    # the very last member of the second bucket, case number 108.
    random_case = launch(0x0C77, 6)
    assert random_case.ram(0x7822, 2) == [0xFA, 0xD7]
    assert random_case.nes[0x7815] == 107
    assert random_case.nes[0x7818] == 4
    assert random_case.r("P1::vcount") > 0

    # Seed 1 skips category 1. Two out-of-range draws are discarded.
    daily = launch(1, 7)
    assert daily.ram(0x782A, 5) == [6, 46, 55, 83, 105]
    assert daily.nes[0x7815] == 6
    assert daily.ram(0x7822, 2) == [0xF9, 0x45]
    print("PASS Random Case rejection, case 108 and Daily Dose with Deep Dig")


if __name__ == "__main__":
    main()
