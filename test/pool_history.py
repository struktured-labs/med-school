"""Real picker, attempt, solve, repair and rollback on mapped records."""
import json
from pathlib import Path
import subprocess
import tempfile
from catalog import TOTAL, fixture, walk
from file_pool import load, directory, publish, slot
from flank_history import profile
from packed_history import solve
from still import BTN_LEFT, BTN_RIGHT, BTN_START, BTN_A, picker, wait_pair, nt, NT0


def mapped(total):
    if total>1026:
        from file_pool import wide_fixture
        src = fixture(total)
        return wide_fixture(mapped(1026), [src[k:k+90] for k in (0x1b00,0x1b5a,0x1bb4,0x1c0e)])
    b = bytearray(fixture(max(685,total)))
    for k,v in publish(b,load(b)):
        b[k]=v
    if total == 684:
        for k,v in publish(b,load(b),change=(0,bytes(90))):
            b[k]=v
    for j in range(12):
        old = load(b)
        data = old[3][984+90*j:1074+90*j]
        for k,v in publish(b,old,change=(j,data)):
            b[k]=v
    return b


def replay(bot, first, name, mode):
    case = json.loads(Path(f"test/{name}_cases.json").read_text())[0]
    # First new file must convert a complete 900-case legacy profile.
    image = fixture(900) if first == 901 else mapped(first-1)
    r = picker(image)
    if mode:
        r.press(BTN_START,gap=28)
    for _ in range(3+(TOTAL-first)//18):
        r.press(BTN_LEFT,gap=14)
    label = f"#{first} (".encode()
    assert label+b'-)' in nt(r,NT0)
    r.press(BTN_A,gap=20)
    wait_pair(r)
    pending = load(bytearray(profile(r)))
    if first == 901:
        assert pending[3][:2064] == load(bytearray(image))[3]
        assert pending[2][9] == 145 and pending[2][11] == 254
    r = picker(profile(r))
    assert label+b'!)' in nt(r,NT0)
    ticks, grade = solve(r,bot,mode,0,case['queue'],case['route'])
    saved = bytearray(profile(r))
    side,gen,_,ext = load(saved)
    assert gen == pending[1]+1 and side != pending[0]
    j = (first-685)//18
    expected = bytearray(pending[3])
    k = 984+90*j
    expected[k] = grade << (4*mode)
    k += 18+36*mode
    assert expected[k:k+2]==bytes([1,0])
    expected[k:k+2]=(ticks+512).to_bytes(2,'big')
    assert ext==expected
    p = slot(saved[directory(side)+j])
    damaged = saved[:]
    damaged[p:p+90] = bytes([0xa5])*90
    restored = picker(damaged)
    assert f"PB {ticks/60:06.2f}S".encode() in nt(restored,NT0)[512:544]
    assert profile(restored)[p:p+90] == saved[p:p+90]
    saved[directory(side)+8] ^= 1
    from still import Rom, ROM, LAB, write_sram, to_menu
    r = Rom(ROM, LAB)
    write_sram(r,0x6000,saved)
    r.step(0,160)
    to_menu(r)
    for key in [BTN_RIGHT]*5+[BTN_START]:
        r.press(key,gap=14)
    assert label+b'!)' in nt(r,NT0)
    assert load(bytearray(profile(r))) == pending
    print('PASS mapped replay', first,mode,flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir='build') as tmp:
        binary=Path(tmp)/'bot'
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            try:
                for m in (0,1):
                    replay(bot,901,"choice",m)
                    replay(bot,919,"long",m)
                    replay(bot,937,"break",m)
                    replay(bot,955,"debris",m)
                    replay(bot,973,"double",m)
                    replay(bot,991,"after",m)
                    replay(bot,1009,"slot",m)
                for i,name in enumerate('salvage lastcolor axis gravity relay tandem buried lead shared trade flash peak'.split()):
                    for mode in (0,1):
                        replay(bot,685+18*i,name,mode)
            finally:
                bot.stdin.close()
    from journal_play import check
    check(mapped=True)
    walk(BTN_RIGHT,mapped(TOTAL))
    walk(BTN_LEFT,mapped(TOTAL))
