"""Play every expansion win with pad inputs and compare settled boards."""
import argparse
from collections import deque
import subprocess
import tempfile
from pathlib import Path
from file_pool import file_address
from field import gen_field
from catalog import cross_record
from fellowship import frames
from still import (picker, wait_pair, result, active_slot_base, BTN_START, BTN_LEFT,
                   BTN_RIGHT, BTN_A, BTN_B, BTN_SEL, nt, NT0, gp)


def minimum_moves(board, pill, target):
    """Independent 0-1 search. Descending is free, a kicked turn costs one."""
    x, y, o = target
    goals = {target}
    if gp.PILL_A[pill] == gp.PILL_B[pill]:
        goals.add((x,y,o ^ 2))
    queue = deque([(0, (3,0,0))])
    seen = set()
    while queue:
        cost, pose = queue.popleft()
        if pose in seen:
            continue
        if pose in goals:
            return cost
        seen.add(pose)
        x, y, o = pose
        if y < target[1] and gp.can_place(board,x,y+1,o):
            queue.appendleft((cost,(x,y+1,o)))
        for dx in (-1,1):
            if gp.can_place(board,x+dx,y,o):
                queue.append((cost+1,(x+dx,y,o)))
            turn = (o+dx) % 4
            if gp.can_place(board,x,y,turn):
                queue.append((cost+1,(x,y,turn)))
            elif not turn % 2 and gp.can_place(board,x-1,y,turn):
                queue.append((cost+1,(x-1,y,turn)))
    raise AssertionError(target)


def replay(search, cases, times, mode, start=0):
    r = picker()
    if mode:
        r.press(BTN_START, gap=18)
    for _ in range((len(cases)-start)//18+2):
        r.press(BTN_LEFT, gap=12)
    for i, case in enumerate(cases[start:],start):
        r.press(BTN_RIGHT if i>start else BTN_A, gap=12)
        initial = r.nes.save()
        for path in case['wins']:
            r.nes.load(initial)
            b = case['board']
            excess = 0
            for pill, pose in zip(case['queue'],path):
                wait_pair(r)
                assert nt(r,NT0)[161:165] == f"{i+253:4}".encode(), i
                assert r.ram(0x400,128) == b and r.nes[0x7815] == (i%252 if i<756 else i-558)
                occupied = ''.join('1' if v else '0' for v in b)
                print(mode,case['speed'],frames(r)%2,*pose,occupied,file=search.stdin,flush=True)
                moves, *keys = map(int,search.stdout.readline().split())
                if not mode:
                    minimum = minimum_moves(b, pill, pose)
                    assert moves >= minimum
                    excess += moves - minimum
                assert keys
                for key in keys:
                    r.step(key)
                assert r.r("P1::state") == 2
                b, _, _ = gp.lock_capsule(b,pill,*pose)
            card = result(r)
            assert r.ram(0x400,128) == b and not gp.count_viruses(b)
            assert b'MISSED' not in card and r.nes[0x781e] == 1
            assert frames(r) >= times[i][mode]
            # Replaying an exact orientation can add two real turns
            # to flip a same-color pair. Keep testing those inputs too.
            penalty = min(excess,20)
            receipt = f"EXTRA {excess:02} -{penalty:02}".encode()
            if penalty:
                assert receipt in card, (i,mode,path,receipt,card)
            else:
                assert b"EXTRA" not in card, (i,mode,path,card)
            grade = 3 if penalty > 15 else 4 if penalty > 5 else 5
            if grade == 5 and frames(r)*9 <= 10*times[i][mode]:
                grade = 6
            assert r.nes[0x781f] == grade, (i,mode,path,card)
            offset = 0x3d4+mode*0x400+i if i<18 else 0xabc+18*mode+i-18
            if i < 36:
                assert r.nes[active_slot_base(r)+offset] == grade+128
            elif i>=432:
                addr = file_address(r,(i-432)//18)+i%18
                assert (r.nes[addr] >> (4*mode)) & 7 == grade
            elif i>=414:
                addr = 0x7850+88*r.nes[0x7801]+i-414
                assert (r.nes[addr] >> (4*mode)) & 7 == grade
            elif i>=360:
                addr = (0x7d00 if i>=396 else 0x7d40 if i>=378 else 0x7da0)+256*r.nes[0x7801]+i%18
                assert (r.nes[addr] >> (4*mode)) & 7 == grade
            elif i>=342:
                addr = 0x7f00+128*r.nes[0x7801]+108+i-342
                assert (r.nes[addr] >> (4*mode)) & 7 == grade
            elif i>=324:
                addr = 0x7f00+128*r.nes[0x7801]+90+i-324
                assert (r.nes[addr] >> (4*mode)) & 15 == grade+8
            elif i>=306:
                addr = 0x7f00+128*r.nes[0x7801]+i-306
                assert (r.nes[addr] >> (4*mode)) & 15 == grade+8
            elif i>=300:
                slot = active_slot_base(r)
                assert (r.nes[slot+0x58+i-300] >> (4*mode)) & 15 == grade+8
            elif i>=198:
                ext = 0x7900+512*r.nes[0x7801]
                assert (r.nes[ext+i-198] >> (4*mode)) & 15 == grade+8
            elif i>=180:
                assert cross_record(r,active_slot_base(r),mode,i-180) >> 16 == grade+8
            else:
                addr = (0xabc+mode*18+i-162 if i>=162 else
                        0x3d4+mode*0x400+i-144 if i>=144 else
                        0xc0+mode*0x900+i-36+72*(i>=54)+72*(i>=72))
                value = r.nes[active_slot_base(r)+addr]
                assert ((value>>3)&15) == grade+8
        print(mode,i+253,len(case['wins']),flush=True)
    # Cold boot on case 1062 and wrap SELECT within the completed file.
    r = picker(r.ram(0x6000,0x2000))
    assert r.ram(0x7813,4) == [19,2,251,5]
    screen = nt(r,NT0)
    assert f'#{252+len(cases)}'.encode() in screen and f'{len(cases)-start}/{252+len(cases)}'.encode() in screen, (screen[448:480],screen[608:640])
    if start:
        r.press(BTN_SEL,gap=12)
        assert b'#253 (-)' in nt(r,NT0)
        return
    r.press(BTN_SEL,gap=12)
    assert b'ALL SOLVED' in nt(r,NT0)
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 14
    r.press(BTN_RIGHT,gap=10)
    r.press(BTN_RIGHT,gap=10)
    assert r.nes[0x7813] == 0
    r.press(BTN_A,gap=12)
    wait_pair(r)
    r = picker(r.ram(0x6000,0x2000))
    assert r.nes[0x7813] == 0 and b'(!)' in nt(r,NT0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fall', choices=['normal', 'still', 'both'], default='both')
    parser.add_argument('--half', choices=['even','odd'],
                        help="run both halves separately to divide a long controller audit")
    parser.add_argument('--latest',action='store_true',help='replay only the newest set')
    args = parser.parse_args()
    fall = args.fall
    modes = {'normal': (0,), 'still': (1,), 'both': (0,1)}[fall]
    cases = gen_field.verify()
    start = len(cases)-18 if args.latest else 0
    if args.half:
        # The solver requires two distinct winning opening columns. Both
        # workers therefore play every case and check their own cold reload.
        for case in cases:
            case["wins"] = case["wins"][int(args.half == "odd")::2]
            assert case["wins"]
    times = [tuple(map(int,l.split())) for l in Path('src/field_frames.txt').read_text().splitlines()]
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary = Path(tmp)/'robot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary,"--moves"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as search:
            for mode in modes:
                replay(search,cases,times,mode,start)
            search.stdin.close()
    print('PASS',sum(len(r['wins']) for r in cases[start:]),'routes', fall, args.half or 'all')
