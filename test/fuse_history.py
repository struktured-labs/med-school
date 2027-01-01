"""Upgrade a complete 396-case profile, including the final shared clock."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from packed_history import solve
from still import active_slot_base, picker, nt, NT0

PAIRS = ((0x40e,0x410,0x412,0x417,0x419),(0x41b,0x41d,0x5bc,0x5be,0x7fc))


def check(bot, mode, j, old):
    r = picker(old)
    base = active_slot_base(r)
    r.w(base+0x1a,9*mode)
    r.w(base+0x1b,145+j)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,'little'))
    expected = bytearray(read_sram(r,base,0xc00))
    r = picker(read_sram(r,0x6000,0x1800))
    number = f"#{397+j} ".encode()
    assert number+b'(-)' in nt(r,NT0)
    case = json.loads(Path('test/fuse_cases.json').read_text())[j]
    ticks, grade = solve(r,bot,mode,j//6,case['queue'],case['route'])
    profile = mode*0x900
    side = mode*0x400
    expected[profile+0x12:profile+0x14] = bytes([1,1])
    expected[profile+0x18] = 255
    expected[profile+0x1c:profile+0x1e] = bytes([145+j,145])
    expected[side+0x3d4+j] |= (8+grade)<<3
    if j < 13:
        pos = side+0x3a0+4*j
        for k,shift in enumerate((12,8,4,0)):
            expected[pos+k] |= ((ticks+512)>>shift & 15)<<4
    else:
        pos = PAIRS[mode][j-13]
        expected[pos:pos+2] = (ticks+512).to_bytes(2,'big')
    image = bytearray(read_sram(r,0x6000,0x1800))
    cold = picker(image)
    base = active_slot_base(cold)
    verify_slot(cold,base)
    actual = read_sram(cold,base,0xc00)
    assert actual[16:] == expected[16:], [(hex(i),actual[i],expected[i])
        for i in range(16,0xc00) if actual[i]!=expected[i]]
    assert b'397/414' in nt(cold,NT0)
    assert f'PB {ticks/60:06.2f}S'.encode() in nt(cold,NT0)
    # Damage only the newest clock. The prior attempt must be recoverable.
    image[base-0x6000+pos] ^= 0x80
    recovered = picker(image)
    prior = active_slot_base(recovered)
    assert prior != base
    verify_slot(recovered,prior)
    assert number+b'(!)' in nt(recovered,NT0)
    assert b'396/414' in nt(recovered,NT0)


if __name__ == '__main__':
    old = fixture(396)
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                for j in range(18):
                    check(bot,mode,j,old)
            bot.stdin.close()
    print('PASS 36 upgrades from 396 cases, complete payloads and CRC fallback')
