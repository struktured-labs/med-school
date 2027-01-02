"""Keep both expanded save areas intact while two CPUs plan in the same pages."""
from catalog import fixture
from still import picker, BTN_START, Rom
from mmc1_sram import read_sram, write_sram, verify_slot


def populated_slots():
    r = picker(fixture())
    r.press(BTN_START, gap=24)  # Commit the other slot by switching fall mode.
    for base in (0x6000, 0x6c00):
        verify_slot(r, base, version=9)
    return read_sram(r, 0x6000, 8192)


def check(image, suffix):
    path = 'build/medschool' + suffix
    r = Rom(path + '.nes', path + '.labels')
    write_sram(r, 0x6000, image)
    r.start_game(5, 1, 73, 147, mode=3, level2=5, speed2=1, boards=0, nocopro=True)
    expected = image[0x1d00:0x1e00]
    assert any(expected)
    for tick in range(0, 7201, 60):
        if tick:
            r.step(0, 60)
        assert r.r('mode') == 2
        assert read_sram(r, 0x7850, 176) == image[0x1850:0x1900], (path, tick)
        for address in (0x7d00, 0x7e00):
            assert read_sram(r, address, 256) == expected, (path, address, tick)
    for name in ('P1', 'P2'):
        assert r.r(name + '::vcount') < 24
    for base in (0x6000, 0x6c00):
        verify_slot(r, base, version=9)
    print('PASS CPU save guards', path, flush=True)


if __name__ == '__main__':
    image = populated_slots()
    for suffix in ('', '_pastel', '_silent'):
        check(image, suffix)
