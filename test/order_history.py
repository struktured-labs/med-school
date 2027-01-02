"""Compare alternate finishes after upgrading full 468- and 486-case profiles."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from flank_history import profile
from mmc1_sram import read_sram, verify_slot
from packed_history import solve
from still import picker, active_slot_base, nt, NT0, BTN_LEFT, BTN_START


def check(bot, pack, prior, taps):
    index = prior - 450
    local = prior - 252 + 1
    r = picker(fixture(prior))
    base = active_slot_base(r)
    expected = bytearray(read_sram(r,base,3072))
    ext = bytearray(read_sram(r,0x7900+512*r.nes[0x7801],512))
    case = json.loads(Path(f'test/{pack}_cases.json').read_text())[0]
    if pack == "order":
        assert case['queue'][0] == case['queue'][1]
        alternate = case['route'][::-1]
    else:
        # Knock out two groups independently instead of setting up a cascade.
        import gen_puzzles as gp
        alternate = [(0,8,3),(0,6,0)]
        for path,waves in ((alternate,[1,1]),(case['route'],[0,2])):
            board = case['board']
            for capsule,pose,count in zip(case['queue'],path,waves):
                board,n,_ = gp.lock_capsule(board,capsule,*pose)
                assert n == count
            assert not gp.count_viruses(board)
    for _ in range(taps):
        r.press(BTN_LEFT,gap=12)
    for mode in (0,1):
        if mode:
            r.press(BTN_START,gap=18)
        assert f'#{prior+1} (-)'.encode() in nt(r,NT0)
        best,mark = 65536,0
        for path in (alternate,case['route']):
            ticks,grade = solve(r,bot,mode,0,case['queue'],path)
            assert grade in (5,6)
            best,mark = min(best,ticks),max(mark,grade)
            ext[index] = (ext[index] & (0xf0 if not mode else 15)) | ((8+mark) << (4*mode))
            pos = 102+mode*204+2*index
            ext[pos:pos+2] = (best+512).to_bytes(2,'big')
            expected[0x1a] = 9*mode
            expected[0x1b] = local
            for offset,value in ((0x12,1),(0x13,1),(0x18,255),(0x1c,local),(0x1d,local)):
                expected[mode*0x900+offset] = value
            r = picker(profile(r))
            active = active_slot_base(r)
            verify_slot(r,active,version=2)
            assert read_sram(r,0x7900+512*r.nes[0x7801],512) == ext
            assert read_sram(r,active+16,3056) == expected[16:]
            assert f'{prior+1}/1080'.encode() in nt(r,NT0)
            assert f'PB {best/60:06.2f}S'.encode() in nt(r,NT0)
        print(f"PASS case {prior+1} both paths, full profile, grade and time",mode,mark,best)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            check(bot,"order",468,36)
            check(bot,"tempo",486,35)
            bot.stdin.close()
