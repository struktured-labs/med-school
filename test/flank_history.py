"""Promote a full 450-case slot at the picker, then save both clocks."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from mmc1_sram import read_sram, write_sram, verify_slot, slot_crc_python
from packed_history import solve
from still import picker, active_slot_base, nt, NT0, BTN_LEFT, BTN_START, BTN_A


def profile(r):
    return read_sram(r,0x6000,8192)


def launch(first):
    r = picker(fixture(450))
    base = active_slot_base(r)
    r.w(base+0x1a,9*first)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    write_sram(r,0x7900,b'\x55'*1024)
    r = picker(profile(r))
    original = read_sram(r,base,3072)
    for _ in range(34):
        r.press(BTN_LEFT,gap=12)
    assert b'#451 (-)' in nt(r,NT0)
    state = r.nes.save()
    versions = set()
    for tick in range(34):
        r.step(0 if tick else BTN_A)
        cold = picker(profile(r))
        active = active_slot_base(cold)
        version = cold.nes[active+4]
        versions.add(version)
        verify_slot(cold,active,version=version)
        assert read_sram(cold,base,3072) == original
        if version == 2:
            assert b'#451 (!)' in nt(cold,NT0)
            ext = bytearray(512)
            ext[102+204*first] = 1
            assert read_sram(cold,0x7900+512*cold.nes[0x7801],512) == ext
            break
    assert versions == {1,2}
    r.nes.load(state)
    return r, bytearray(original)


def check(first, bot):
    r, expected = launch(first)
    case = json.loads(Path('test/flank_cases.json').read_text())[0]
    ext = bytearray(512)
    for mode in (first,1-first):
        if mode != first:
            r.press(BTN_START,gap=18)
            assert b'#451 (-)' in nt(r,NT0)
        total,grade = solve(r,bot,mode,0,case['queue'],case['route'])
        assert grade in (5,6)
        ext[0] |= (grade+8) << (4*mode)
        pos = 102+mode*204
        ext[pos:pos+2] = (total+512).to_bytes(2,'big')
        expected[0x1a] = 9*mode
        expected[0x1b] = 199
        for offset,value in ((0x12,1),(0x13,1),(0x18,255),(0x1c,199),(0x1d,199)):
            expected[mode*0x900+offset] = value
        r = picker(profile(r))
        active = active_slot_base(r)
        verify_slot(r,active,version=2)
        assert read_sram(r,0x7900+512*r.nes[0x7801],512) == ext
        actual = read_sram(r,active,3072)
        assert actual[16:] == expected[16:], [(hex(i),v,expected[i]) for i,v in
                                             enumerate(actual) if i>=16 and v!=expected[i]][:10]
        assert b'451/1026' in nt(r,NT0)
        assert f'PB {total/60:06.2f}S'.encode() in nt(r,NT0)
    print("PASS interrupted promotion, full profile and both PBs, first mode",first)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for first in range(2):
                check(first,bot)
            bot.stdin.close()
