"""Follow a single run from outside the top six to first, then recover a checkpoint."""
from catalog import fixture
from leaderboards import (Rom, ROM, LAB, BTN_DOWN, BTN_START, active_slot_base,
                          check_result, read_1p_entry)
from mmc1_sram import read_sram, write_sram, verify_slot, slot_crc_python


def finish_stage(r, level, lose):
    for _ in range(240):
        if (r.r("P1::level") == level and r.r("P1::state") == 1
                and not r.r("P1::throw_t") and not r.r("mstate")):
            break
        r.step()
    else:
        raise AssertionError(("no active capsule", level))
    # Match three germs with the left half, or block the next spawn.
    for j in range(128):
        r.w(0x400+j, 0)
    for j in (107, 115, 123):
        r.w(0x400+j, 4+r.r("P1::cur_a"))
    r.w(r.L["P1::vcount"], 3)
    if lose:
        r.w(0x403, 7)
        r.w(r.L["P1::state"], 0)
    for _ in range(240):
        r.step(BTN_DOWN)
        if r.r("mstate"):
            return
    raise AssertionError(("stage did not end", level))


def main():
    r = Rom(ROM, LAB)
    image = fixture()
    write_sram(r, 0x6000, image)
    base = 0x6000 + image.index(b"MSAV")
    prior = [(v, 10+i, i%3, 3 if v >= 20 else 2, i%2, 1)
             for i, v in enumerate((42, 35, 28, 21, 14, 10))]
    r.w(base+16, len(prior))
    for i, entry in enumerate(prior):
        write_sram(r, base+32+i*8, bytes((entry[0], 0, 0, *entry[1:])))
    write_sram(r, base+10, slot_crc_python(r, base).to_bytes(2, "little"))
    gen, _ = verify_slot(r, base, version=9)
    payload = read_sram(r, base, 0xc00)
    r.start_game(1, 0, 27, 37)
    for level in range(1, 9):
        lose = level == 8
        finish_stage(r, level, lose)
        base = active_slot_base(r)
        verify_slot(r, base, gen+level, version=9)
        assert read_sram(r,0x7f00+128*r.nes[0x7801],128)==image[0x1f00:0x1f80]
        assert read_sram(r,0x7900+512*r.nes[0x7801],512) == image[0x1900:0x1b00]
        score = 7*min(level, 7)
        entry = (score, level, 0, 3 if score >= 20 else 2, 0, 1)
        expected = sorted(prior+[entry], key=lambda row: -row[0])
        actual = [read_1p_entry(r, j) for j in range(6)]
        assert actual == expected[:6], (level, actual, expected)
        assert r.nes[base+16] == 7, level
        for a, b in ((17, 32), (80, 0xc00)):
            assert read_sram(r, base+a, b-a) == payload[a:b]
        rank = expected.index(entry)+1
        check_result(r, "B" if score >= 20 else "C", rank if rank <= 6 else "-",
                     cleared=not lose, best=level == 7, gain=700)
        if not lose:
            r.press(BTN_START, gap=12)

    # A damaged final save must leave the previous clear intact.
    cold = Rom(ROM, LAB)
    write_sram(cold, 0x6000, read_sram(r, 0x6000, 0x2000))
    cold.w(base+32, 0)
    cold.step(0, 60)
    verify_slot(cold, active_slot_base(cold), gen+7, version=9)
    assert read_sram(cold,0x7900+512*cold.nes[0x7801],512) == image[0x1900:0x1b00]
    assert read_1p_entry(cold, 0)[:2] == (49, 7)
    # Start again from setup on the same console. Two genuinely separate
    # runs with identical scores must occupy separate rows in arrival order.
    r = Rom(ROM, LAB)
    r.start_game(1, 0, 27, 37)
    for i in (1, 2):
        finish_stage(r, i, False)
        r.press(BTN_START, gap=40)
        finish_stage(r, i+1, True)
        r.step(0, 20)
        if i == 1:
            r.press(BTN_START, gap=42)
            r.press(BTN_START, gap=52)
    assert r.nes[active_slot_base(r)+16] == 2
    assert [read_1p_entry(r, j)[:2] for j in range(2)] == [(7, 2), (7, 3)]
    print("PASS solo run, stable ties, top-out and fallback")


if __name__ == "__main__":
    main()
