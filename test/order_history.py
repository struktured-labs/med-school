"""Reverse a two-drop win on a complete 468-case battery image."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from flank_history import profile
from mmc1_sram import read_sram, verify_slot
from packed_history import solve
from still import picker, active_slot_base, nt, NT0, BTN_LEFT, BTN_START


def check(bot):
    r = picker(fixture(468))
    base = active_slot_base(r)
    expected = bytearray(read_sram(r,base,3072))
    ext = bytearray(read_sram(r,0x7900+512*r.nes[0x7801],512))
    case = json.loads(Path('test/order_cases.json').read_text())[0]
    assert case['queue'][0] == case['queue'][1]
    for _ in range(3):
        r.press(BTN_LEFT,gap=12)
    for mode in (0,1):
        if mode:
            r.press(BTN_START,gap=18)
        assert b'#469 (-)' in nt(r,NT0)
        best,mark = 65536,0
        for path in (case['route'][::-1],case['route']):
            ticks,grade = solve(r,bot,mode,0,case['queue'],path)
            assert grade in (5,6)
            best,mark = min(best,ticks),max(mark,grade)
            ext[18] = (ext[18] & (0xf0 if not mode else 15)) | ((8+mark) << (4*mode))
            pos = 102+mode*204+36
            ext[pos:pos+2] = (best+512).to_bytes(2,'big')
            expected[0x1a] = 9*mode
            expected[0x1b] = 217
            for offset,value in ((0x12,1),(0x13,1),(0x18,255),(0x1c,217),(0x1d,217)):
                expected[mode*0x900+offset] = value
            r = picker(profile(r))
            active = active_slot_base(r)
            verify_slot(r,active,version=2)
            assert read_sram(r,0x7900+512*r.nes[0x7801],512) == ext
            assert read_sram(r,active+16,3056) == expected[16:]
            assert b'469/486' in nt(r,NT0)
            assert f'PB {best/60:06.2f}S'.encode() in nt(r,NT0)
        print("PASS case 469 both orders, full profile, grade and time",mode,mark,best)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            check(bot)
            bot.stdin.close()
