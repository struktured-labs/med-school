"""Cross the expansion page boundary with complete version 2 saves."""
import json
from pathlib import Path
import subprocess
import tempfile

import catalog
from flank_history import profile
from mmc1_sram import read_sram, verify_slot
from packed_history import solve
from still import (picker, active_slot_base, wait_pair, BTN_LEFT, BTN_RIGHT,
                   BTN_B, BTN_DOWN, BTN_START, BTN_SEL, BTN_A, nt, NT0)


def jump(r):
    for _ in range(35):
        r.press(BTN_LEFT, gap=12)
    assert b'NEW ANGLES' in nt(r,NT0) and b'#505 (-)' in nt(r,NT0)


def totals():
    for count in (504, 511, 512, 522, 540, 552, 553, 558, 559, 576, 577, 590, 591, 594, 595, 599, 600, 612, 613, 629, 630, 631, 647, 648, 649, 655, 656, 657, 665, 666, 667, 683, 684, 685, 701, 702, 703, 719, 720, 721, 737, 738, 739, 755, 756, 757, 767, 768, 773, 774, 775, 791, 792, 793, 799, 800, 809, 810, 811, 827, 828, 829, 845, 846, 847, 863, 864, 865, 881, 882, 883, 899, 900, 901, 917, 918, 919, 935, 936, 937, 953, 954, 955, 971, 972, 973, 989, 990, 991, 999, 1000, 1007, 1008, 1009, 1023, 1024, 1025, 1026, 1027, 1043, 1044, 1045, 1061, 1062, 1063, 1079, 1080, 1081, 1097, 1098):
        r = picker(catalog.fixture(count))
        assert f'{count}/1098'.encode() in nt(r,NT0)
        for key in (BTN_B, BTN_RIGHT, BTN_START):
            r.press(key,gap=20)
        for mode in (0, 1):
            card = nt(r,NT0)
            stars = sum(catalog.grade(i,mode)==6 for i in range(count))
            assert f'SOLVED {count}/1098'.encode() in card[768:800], card[768:800]
            assert b'\xff '+str(stars).encode() in card[832:864], card[832:864]
            assert f'SEL: FLIP PB {count:<4} B:MENU'.encode() == card[868:892], card[864:896]
            r.press(BTN_LEFT,gap=20)
    print("PASS totals through 512 and the full 1098-case file")


def boundary(bot):
    r = picker(catalog.fixture(503))
    for key in [BTN_LEFT]*36 + [BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT]:
        r.press(key,gap=12)
    assert b'#504 (-)' in nt(r,NT0)
    case = json.loads(Path('test/tempo_cases.json').read_text())[-1]
    solve(r,bot,0,2,case['queue'],case['route'])
    r.step(0,16)
    assert b'RIGHT: NEXT OPEN #505' in nt(r,NT0), nt(r,NT0)[672:704]
    assert r.ram(0x7813,4) == [16,2,251,5]
    r.press(BTN_RIGHT,gap=14)
    wait_pair(r)
    assert nt(r,NT0)[162:165] == b'505'
    assert r.ram(0x400,128) == json.loads(Path('test/angles_cases.json').read_text())[0]['board']
    cold = picker(profile(r))
    assert b'#505 (!)' in nt(cold,NT0)
    print("PASS case 504 preview, jump to 505 and cold bookmark")


def upgrade(bot,mode,pack,prior):
    local = prior - 504 + 199
    case = json.loads(Path(f'test/{pack}_cases.json').read_text())[0]
    r = picker(catalog.fixture(prior))
    if mode:
        r.press(BTN_START, gap=18)
    if prior == 504:
        jump(r)
    else:
        for _ in range(34):
            r.press(BTN_LEFT, gap=12)
        assert b'FALSE LEADS' in nt(r,NT0) and b'#523 (-)' in nt(r,NT0)
    slot = active_slot_base(r)
    expected = bytearray(read_sram(r,slot,3072))
    ext = bytearray(read_sram(r,0x7900+512*r.nes[0x7801],512))
    r.press(BTN_A,gap=14)
    wait_pair(r)
    assert r.ram(0x400,128) == case['board']
    r = picker(profile(r))
    assert f'#{prior+1} (!)'.encode() in nt(r,NT0)
    pending = active_slot_base(r)
    verify_slot(r,pending,version=2)
    status = 102+mode*204+2*(prior-450)
    expected[0x19] = local
    expected[0x1b] = 253
    ext[status] = 1
    assert read_sram(r,pending+16,3056)==expected[16:]
    assert read_sram(r,0x7900+512*r.nes[0x7801],512)==ext
    ticks, mark = solve(r,bot,mode,0,case['queue'],case['route'])
    assert mark in (5,6)
    r.step(0,16)
    next_low = next(i+1 for i in range(252,504) if catalog.grade(i,mode)<5)
    assert f'DOWN: IMPROVE #{next_low}'.encode() in nt(r,NT0), nt(r,NT0)[608:640]
    assert f'RIGHT: NEXT OPEN #{prior+2}'.encode() in nt(r,NT0)
    slot = active_slot_base(r)
    verify_slot(r,slot,version=2)
    for offset,value in ((0x12,1),(0x13,1),(0x18,254),(0x1c,local)):
        expected[mode*0x900+offset] = value
    ext[prior-450] = (8+mark) << (4*mode)
    ext[status:status+2] = (ticks+512).to_bytes(2,'big')
    addr = 0x7900+512*r.nes[0x7801]
    assert read_sram(r,addr,512)==ext
    assert read_sram(r,slot+16,3056)==expected[16:]
    cold = picker(profile(r))
    assert f'{prior+1}/1098'.encode() in nt(cold,NT0)
    cold.press(BTN_SEL,gap=16)
    assert f'#{prior+2} (-)'.encode() in nt(cold,NT0)
    r.w(addr+status+1,r.nes[addr+status+1]^1)
    fallback = picker(profile(r))
    assert active_slot_base(fallback)==pending
    assert f'#{prior+1} (!)'.encode() in nt(fallback,NT0) and f'{prior}/1098'.encode() in nt(fallback,NT0)
    print("PASS save, solve and damaged-clock fallback",prior,mode)


if __name__ == '__main__':
    totals()
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            boundary(bot)
            for mode in (0,1):
                upgrade(bot,mode,"angles",504)
                upgrade(bot,mode,"decoy",522)
            bot.stdin.close()
