"""Exercise high IDs on a populated pre-Fault Lines save, including power loss."""
import json
from pathlib import Path
from file_pool import file_address

from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from still import (picker, active_slot_base, BTN_DOWN, BTN_LEFT, BTN_A, BTN_START,
                   BTN_B, BTN_RIGHT, BTN_UP, BTN_SEL, nt, NT0, puzzle_records, wait_pair)


def distinct_layouts():
    layouts = set()

    def check(cells):
        occupied = tuple(sorted(i for i, v in cells if v))
        key = min(occupied, tuple(sorted(i ^ 7 for i in occupied)))
        assert key not in layouts, key
        layouts.add(key)

    for record in puzzle_records().values():
        check(record['cells'])
    for pack in ("field", "late", "pinch", "fork", "split", "high", "door", "echo", "fuse", "anchor", "cross", "flank", "order", "tempo", "angles", "decoy", "finish", "height", "three", "flip", "span", "turn", "triage", "sweep", "salvage", "lastcolor", "axis", "gravity", "relay", "tandem", "buried", "lead", "shared", "trade", "flash", "peak", "choice", "long", "break", "debris", "double", "after", "slot", "depth", "space", "bridge", "revisit"):
        for record in json.loads(Path(f"test/{pack}_cases.json").read_text()):
            check(enumerate(record["board"]))
    assert len(layouts) == 1098


def cold_attempt(mode, count):
    r = picker()
    base = active_slot_base(r)
    # Populate every classic puzzle and both Training layouts. Include
    # the final revised clock and the last extended grade on each side.
    for delta in (0, 0x400):
        for start, length in ((0x80,16), (0x1c0,48), (0x380,21)):
            write_sram(r,base+delta+start,bytes([1,5,3,3])*length)
        write_sram(r,base+delta+0x280,bytes([11,2])*121)
    for delta in (0, 0x900):
        r.w(base+delta+0x11,252)
        write_sram(r,base+delta+0xc0,bytes([0x86])*252)
    for start, length in ((0x4c0,252),(0x420,96),(0x920,156),(0x800,252),(0xb00,252)):
        write_sram(r,base+start,bytes([4])*length)
    r.w(base+0x1a,mode*9)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    verify_slot(r,base)
    original = bytearray(read_sram(r,base,0xc00))
    r = picker(read_sram(r,0x6000,0x1800))
    for key in [BTN_LEFT]*(50-count//18)+[BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT]:
        r.press(key,gap=15)
    assert f"#{252+count} (-)".encode() in nt(r,NT0), (mode,count,nt(r,NT0)[448:480],r.ram(0x7813,4))
    seen = set()
    for tick in range(16):
        r.step(0 if tick else BTN_A)
        cold = picker(read_sram(r,0x6000,0x1800))
        slot = active_slot_base(cold)
        verify_slot(cold,slot)
        expected = original.copy()
        selected = cold.nes[slot+0x1b]
        assert selected in (0,count)
        seen.add(selected)
        if selected:
            expected[0x1b] = count
            if count == 198:
                expected[0x915+4*mode] = 1
            elif count == 180:
                expected[(0x9be,0xbfe)[mode]] = 1
            elif count == 162:
                expected[(0x419,0x7fc)[mode]] = 1
            elif count == 144:
                expected[0x39d+mode*0x400] |= 0x10
            elif count == 126:
                expected[0x255+mode*0x400] |= 0x10
            elif count == 108:
                expected[0x20d+mode*0x400] |= 0x10
            elif count == 90:
                expected[0x1c5+mode*0x400] |= 0x10
            elif count == 36:
                expected[0x40d+mode*0x500] = 1
            else:
                expected[0xc0+mode*0x900+35+(90 if count==72 else 0)] |= 8
            assert f"#{252+count} (!)".encode() in nt(cold,NT0)
        assert read_sram(cold,slot+16,0xbf0) == expected[16:]
        if r.r("mode") == 2:
            break
    assert seen == {0,count}
    wait_pair(r)
    assert nt(r,NT0)[161:165] == f"{252+count:4}".encode()
    cold.press(BTN_SEL,gap=15)
    assert cold.ram(0x7813,4)==[16,0,count%252,0]
    cold.press(BTN_UP|BTN_SEL,gap=15)
    assert cold.ram(0x7813,4)==[16,2,count-1,5]
    cold.press(BTN_START,gap=18)
    assert f"#{252+count} (-)".encode() in nt(cold,NT0)


def cross_grades(r,base,mode,mark):
    from catalog import cross_cells
    for j in range(18):
        for off,mask,n,shift in cross_cells(mode,j):
            if shift >= 16:
                r.w(base+off,(r.nes[base+off]&~mask) | (((mark<<16)>>shift)<<n & mask))


def search_then_start(mode):
    # The only eligible grade is the final one before wrap. A one-frame
    # START immediately after the search must reach the selected case.
    r = picker()
    if mode:
        r.press(BTN_START,gap=16)
    for _ in range(49):
        r.press(BTN_LEFT,gap=12)
    base = active_slot_base(r)
    assert b"#253 (-)" in nt(r,NT0)
    for offset in (0x3d4+mode*0x400,0xabc+mode*18):
        write_sram(r,base+offset,bytes([0x85])*18)
    for offset in (0,90,180,198,216,234):
        write_sram(r,base+0xc0+mode*0x900+offset,bytes([0xed])*18)
    write_sram(r,base+0x3d4+mode*0x400,bytes([0xed])*18)
    write_sram(r,base+0xabc+mode*18,bytes([0xed])*18)
    cross_grades(r,base,mode,13)
    last = base+0x917+4*mode
    cases = json.loads(Path("test/cross_cases.json").read_text())
    for action, value in ((BTN_SEL,0x85),(BTN_SEL|BTN_DOWN,0xe5)):
        r.w(last,value)
        start = r.nes.save()
        r.step(action)
        r.step(BTN_START)
        wait_pair(r)
        assert r.ram(0x7813,4) == [16,2,197,5]
        assert r.ram(0x400,128) == cases[-1]["board"]
        r.nes.load(start)


def wrap_with_clock(mode):
    # The last eligible grade is the one already selected. Scanning all 846
    # grades and formatting a long time must leave the next frame's pad live.
    from catalog import fixture, cross_cells
    r = picker(fixture(1098))
    if mode:
        r.press(BTN_START,gap=18)
    for key in (BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_LEFT,BTN_DOWN,BTN_LEFT,BTN_DOWN,
                BTN_LEFT,BTN_LEFT):
        r.press(key,gap=10)
    assert b"#449 " in nt(r,NT0), (mode,r.ram(0x7813,4),nt(r,NT0)[448:480])
    start = r.nes.save()
    # Test a miss and a late hit. Incomplete saves exercise the long
    # zero-grade path of IMPROVE. Keep START on the very next frame.
    for filled in (True, False):
        for target in (16, 15):
            r.nes.load(start)
            check_wrap(r, mode, filled, target)


def check_wrap(r, mode, filled, target):
    from catalog import cross_cells
    base = 0x6000
    for offset in (0x3d4+mode*0x400,0xabc+mode*18):
        write_sram(r,base+offset,bytes([0xed if filled else 0])*18)
    for offset in (0,90,180,198,216,234):
        write_sram(r,base+0xc0+mode*0x900+offset,bytes([0xed if filled else 0])*18)
    cross_grades(r,base,mode,13 if filled else 0)
    write_sram(r,0x7900,bytes([0xdd if filled else 0])*102)
    write_sram(r,base+0x76,b"T6")
    write_sram(r,base+0x58,bytes([0xdd if filled else 0])*6)
    write_sram(r,0x7f00,bytes([0xdd if filled else 0])*18)
    write_sram(r,0x7f00+90,bytes([0xdd if filled else 0])*18)
    write_sram(r,0x7f00+108,bytes([0x55 if filled else 0])*18)
    write_sram(r,0x7da0,bytes([0x55 if filled else 0])*18)
    write_sram(r,0x7d40,bytes([0x55 if filled else 0])*18)
    write_sram(r,0x7d00,bytes([0x55 if filled else 0])*18)
    write_sram(r,0x7850+88*r.nes[0x7801],bytes([0x55 if filled else 0])*18)
    from catalog import TOTAL
    for offset in range(0, 5*(TOTAL-684), 90):
        write_sram(r, file_address(r,offset//90), bytes([0x55 if filled else 0])*18)
    value = (12<<16) + 59999 + 512
    for off,mask,n,shift in cross_cells(mode,target):
        a = base+off
        r.w(a,(r.nes[a]&~mask) | ((value>>shift)<<n & mask))
    r.step(BTN_DOWN|BTN_SEL)
    r.step(BTN_START)
    wait_pair(r)
    assert r.ram(0x7813,4) == [16,2,180+target,target%6], r.ram(0x7813,4)
    assert r.ram(0x400,128) == json.loads(Path('test/cross_cases.json').read_text())[target]['board']


def journal_edges(mode):
    # Only one eligible mark in the active generation. A wrong pointer
    # or off-by-one at a grade/clock boundary picks a different case.
    from catalog import TOTAL, fixture
    r = picker(fixture(TOTAL))
    if mode:
        r.press(BTN_START, gap=18)
    for _ in range(3+(TOTAL-685)//18):
        r.press(BTN_LEFT, gap=12)
    assert b"#685 " in nt(r, NT0)
    for side in (0,1):
        r.w(0x7801, side)
        for offset in range(0, 5*(TOTAL-684), 90):
            write_sram(r, file_address(r,offset//90), bytes([0x55])*18)
        start = r.nes.save()
        for first in range(685, TOTAL+1, 18):
            for j in (0, 17):
                for mark, buttons in ((0, BTN_SEL), (4, BTN_SEL|BTN_DOWN)):
                    if first+j == 685:
                        continue  # both shortcuts start after the current case
                    r.nes.load(start)
                    pos = file_address(r,(first-685)//18)+j
                    r.w(pos, 0x55 ^ ((5^mark) << (4*mode)))
                    r.press(buttons, gap=10)
                    assert f"#{first+j} ".encode() in nt(r, NT0), (
                        mode, side, first+j, buttons, nt(r, NT0)[448:480])
        r.nes.load(start)
    print("PASS journal boundary searches", mode)


def records_across_boundary():
    # Model a completed 270-case NORMAL save and a 450-case STILL save.
    # Both totals exceed the range of the old one-byte counters.
    r = picker()
    base = active_slot_base(r)
    for i in range(2):
        profile = base + 0x900*i
        r.w(profile+0x11,252)
        r.w(profile+0x1d,18+i*180)
        write_sram(r,profile+0xc0,bytes([0x86])*252)
        write_sram(r,base+0x800+i*0x300,bytes([4])*252)
        write_sram(r,base+0x3d4+i*0x400,bytes([0x86])*18+bytes([2])*18)
    write_sram(r,base+0x7d4,bytes([0xf6])*18)
    write_sram(r,base+0xace,bytes([0xf6])*18)
    write_sram(r,base+0x8fc,bytes([2])*18)
    write_sram(r,base+0x9c0,bytes([0xf6])*18)
    write_sram(r,base+0x9c0+18,bytes([0x96])*18)
    write_sram(r,base+0x9c0+90,bytes([0xf6])*18)
    write_sram(r,base+0x9c0+108,bytes([0x96])*18)
    write_sram(r,base+0x9c0+180,bytes([0xf6])*72)
    cross_grades(r,base,1,14)
    r.w(base+0x1b,18)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    saved = read_sram(r,0x6000,0x1800)
    r = picker(saved)
    assert b"#270 (\xff)" in nt(r,NT0)
    r.press(BTN_SEL,gap=14)
    assert b"#271 (-)" in nt(r,NT0) and b"LATE BLOOM  " in nt(r,NT0)
    for key in (BTN_B,BTN_RIGHT,BTN_START):
        r.press(key,gap=20)
    for n in (270,450):
        card = nt(r,NT0)
        assert f"SOLVED {n}/1098".encode() in card[768:800], card[768:800]
        assert b"\xff "+str(n).encode() in card[832:864], card[832:864]
        assert f"PB {n}".encode() in card[864:896], card[864:896]
        assert read_sram(r,0x6000,0x1800) == saved
        r.press(BTN_LEFT,gap=20)


if __name__ == '__main__':
    distinct_layouts()
    records_across_boundary()
    for mode in (0,1):
        search_then_start(mode)
        wrap_with_clock(mode)
        journal_edges(mode)
        for count in (36,54,72,90,108,126,144,162,180,198):
            cold_attempt(mode,count)
    print('PASS 1098 unique layouts, power cuts, last case, wrap and independent attempts')
