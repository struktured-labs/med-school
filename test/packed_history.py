"""Write every overlapping classic grade after a tuck clear, then cold boot."""
import json
from pathlib import Path
import subprocess
import tempfile

from field import gen_field
from fellowship import frames
from mmc1_sram import verify_slot, read_sram, write_sram, slot_crc_python
from still import (picker, wait_pair, result, active_slot_base, BTN_A, BTN_B,
                   BTN_LEFT, BTN_RIGHT, NT0, nt, puzzle_records, gp)


def solve(r, bot, mode, speed, queue, poses):
    r.press(BTN_A, gap=14)
    for p, pose in zip(queue,poses):
        wait_pair(r)
        before = r.ram(0x400,128)
        occupied = ''.join('1' if v else '0' for v in before)
        print(mode,speed,frames(r)%2,*pose,occupied,file=bot.stdin,flush=True)
        keys = list(map(int,bot.stdout.readline().split()))
        assert keys
        for key in keys:
            r.step(key)
        assert r.r("P1::state") == 2
        after, _, _ = gp.lock_capsule(before,p,*pose)
    assert b'CASE SOLVED!' in result(r) and not gp.count_viruses(after)
    return frames(r),r.nes[0x781f]


def check(mode, bot, second):
    r = picker()
    records = puzzle_records()
    solutions = json.loads(Path('test/puzzle_solutions.json').read_text())
    name = 'fork' if second else 'pinch'
    number = 307 if second else 289
    from catalog import EXTRA
    steps = EXTRA // 18
    first = 90 if second else 0
    board = json.loads(Path(f'test/{name}_cases.json').read_text())[0]
    base = active_slot_base(r)
    offset = mode*0x900
    r.w(base+0x1a,9*mode)
    r.w(base+offset+0x11,5)
    for i in range(5):
        r.w(base+offset+0xc0+first+18*i,0x84)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,'little'))
    r = picker(read_sram(r,0x6000,0x1800))
    for _ in range(steps-second):
        r.press(BTN_LEFT,gap=12)
    assert f'#{number} (-)'.encode() in nt(r,NT0)
    total,grade = solve(r,bot,mode,0,board['queue'],board['route'])
    packed = [8+grade, ((total>>8)+2)&15, ((total>>8)+2)>>4, total&15, total>>4&15]

    def verify():
        base = active_slot_base(r)
        verify_slot(r,base)
        values = [r.nes[base+offset+0xc0+first+18*i] for i in range(5)]
        assert [(v>>3)&15 for v in values] == packed, values
        assert r.nes[base+offset+0x11] == 5 and r.nes[base+offset+0x1d] == 1
        return [v&0x87 for v in values]

    assert verify() == [0x84]*5
    for i in range(5):
        if not i:
            r.press(BTN_B,gap=20)
        for _ in range(1 if i else steps+4*second):
            r.press(BTN_RIGHT,gap=12)
        index = first+18*i
        assert r.nes[0x7815] == index
        rec = records[index]
        _,new = solve(r,bot,mode,rec['speed'],rec['queue'],solutions[index]['solution'])
        assert new >= 5 and verify()[i] == 128+new
        r = picker(read_sram(r,0x6000,0x1800))
        verify()
    for _ in range(steps+4+4*second):
        r.press(BTN_LEFT,gap=12)
    panel = nt(r,NT0)
    assert f'#{number} ('.encode() in panel and f'{total/60:06.2f}S'.encode() in panel, panel[512:544]


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                for second in (0,1):
                    check(mode,bot,second)
            bot.stdin.close()
    print('PASS shared bits survive ten improved classic grades in both modes')
