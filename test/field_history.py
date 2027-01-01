"""Exercise high IDs on a populated pre-Fault Lines save, including power loss."""
import json
from pathlib import Path

from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from still import (picker, active_slot_base, BTN_DOWN, BTN_LEFT, BTN_A, BTN_START,
                   BTN_UP, BTN_SEL, nt, NT0, puzzle_records, wait_pair)


def distinct_layouts():
    layouts = set()

    def check(cells):
        occupied = tuple(sorted(i for i, v in cells if v))
        key = min(occupied, tuple(sorted(i ^ 7 for i in occupied)))
        assert key not in layouts, key
        layouts.add(key)

    for record in puzzle_records().values():
        check(record['cells'])
    for record in json.loads(Path("test/field_cases.json").read_text()):
        check(enumerate(record['board']))
    assert len(layouts) == 270


def cold_attempt(mode):
    r = picker()
    base = active_slot_base(r)
    # Populate every classic puzzle and both Training layouts. Include
    # the final revised clock and the last extended grade on each side.
    for delta in (0, 0x400):
        for start, count in ((0x80,16), (0x1c0,48), (0x380,21)):
            write_sram(r,base+delta+start,bytes([1,5,3,3])*count)
        write_sram(r,base+delta+0x280,bytes([11,2])*121)
    for delta in (0, 0x900):
        r.w(base+delta+0x11,252)
        write_sram(r,base+delta+0xc0,bytes([0x86])*252)
    for start, count in ((0x4c0,252),(0x420,96),(0x920,156),(0x800,252),(0xb00,252)):
        write_sram(r,base+start,bytes([4])*count)
    r.w(base+0x1a,mode*9)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    verify_slot(r,base)
    original = bytearray(read_sram(r,base,0xc00))
    r = picker(read_sram(r,0x6000,0x1800))
    for key in [BTN_LEFT]*3+[BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT]:
        r.press(key,gap=15)
    assert b"#270 (-)" in nt(r,NT0)
    seen = set()
    for tick in range(16):
        r.step(0 if tick else BTN_A)
        cold = picker(read_sram(r,0x6000,0x1800))
        slot = active_slot_base(cold)
        verify_slot(cold,slot)
        expected = original.copy()
        selected = cold.nes[slot+0x1b]
        assert selected in (0,18)
        seen.add(selected)
        if selected:
            expected[0x1b] = 18
            expected[0x3f7+mode*0x400] = 1
            assert b"#270 (!)" in nt(cold,NT0)
        assert read_sram(cold,slot+16,0xbf0) == expected[16:]
        if r.r("mode") == 2:
            break
    assert seen == {0,18}
    wait_pair(r)
    assert nt(r,NT0)[162:165] == b'270'
    cold.press(BTN_SEL,gap=15)
    assert cold.ram(0x7813,4)==[16,0,0,0]
    cold.press(BTN_UP|BTN_SEL,gap=15)
    assert cold.ram(0x7813,4)==[16,2,17,5]
    cold.press(BTN_START,gap=18)
    assert b'#270 (-)' in nt(cold,NT0)


if __name__ == '__main__':
    distinct_layouts()
    for mode in (0,1):
        cold_attempt(mode)
    print('PASS 270 unique layouts, power cuts, last case, wrap and independent attempts')
