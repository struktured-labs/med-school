"""Upgrade complete 396-, 414- and 432-case profiles, including the final shared clock."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture, anchor_cells, cross_cells
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from packed_history import solve
from still import active_slot_base, picker, nt, NT0

PAIRS = ((0x40e,0x410,0x412,0x417,0x419),(0x41b,0x41d,0x5bc,0x5be,0x7fc))


def check(bot, mode, j, old, total, pack):
    start = total-252+1
    r = picker(old)
    base = active_slot_base(r)
    r.w(base+0x1a,9*mode)
    r.w(base+0x1b,start+j)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,'little'))
    expected = bytearray(read_sram(r,base,0xc00))
    r = picker(read_sram(r,0x6000,0x1800))
    number = f"#{total+1+j} ".encode()
    assert number+b'(-)' in nt(r,NT0)
    case = json.loads(Path(f"test/{pack}_cases.json").read_text())[j]
    ticks, grade = solve(r,bot,mode,j//6,case['queue'],case['route'])
    profile = mode*0x900
    side = mode*0x400
    expected[profile+0x12:profile+0x14] = bytes([1,1])
    expected[profile+0x18] = 255
    expected[profile+0x1c:profile+0x1e] = bytes([start+j,start])
    grade_pos = 0xabc+mode*18 if pack=="anchor" else side+0x3d4
    if pack != "cross":
        expected[grade_pos+j] |= (8+grade)<<3
    damage = 0x80
    if pack=="cross":
        value = ((8+grade)<<16) | (ticks+512)
        for a,mask,n,shift in cross_cells(mode,j):
            expected[a] |= (value>>shift)<<n & mask
            if shift == 0:
                pos = a
                damage = mask & -mask
    elif pack=="anchor":
        for pos,mask,n,shift in anchor_cells(mode,j):
            expected[pos] |= ((ticks+512)>>shift)<<n & mask
        damage = mask & -mask
    elif j < 13:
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
    assert f'{total+1}/1062'.encode() in nt(cold,NT0)
    assert f'PB {ticks/60:06.2f}S'.encode() in nt(cold,NT0)
    # Damage only the newest clock. The prior attempt must be recoverable.
    image[base-0x6000+pos] ^= damage
    recovered = picker(image)
    prior = active_slot_base(recovered)
    assert prior != base
    verify_slot(recovered,prior)
    assert number+b'(!)' in nt(recovered,NT0)
    assert f'{total}/1062'.encode() in nt(recovered,NT0)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for total,pack in ((432,"cross"),(414,"anchor"),(396,"fuse")):
                old = fixture(total)
                for mode in (0,1):
                    for j in range(18):
                        check(bot,mode,j,old,total,pack)
            bot.stdin.close()
    print('PASS 108 upgrades from 396, 414 and 432 cases, complete payloads and CRC fallback')
