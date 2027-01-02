"""Use controller saves to exercise both sides of each shared clock layout."""
import json
from pathlib import Path
import subprocess
import tempfile
from catalog import TOTAL, fixture, walk
from file_pool import load
from flank_history import profile
from packed_history import solve
from pool_writes import ram, boot, call
from still import (BTN_LEFT, BTN_RIGHT, BTN_DOWN, BTN_UP, BTN_START,
                   picker, nt, NT0)


def record(bot, mode):
    # Force a fresh upgrade through the picker. Then revisit earlier
    # files in the same save. Check the PB after every cold start.
    r = picker()
    if mode:
        r.press(BTN_START,gap=24)
    for _ in range(3):
        r.press(BTN_LEFT,gap=14)
    current = 1081
    for name,first,cases in (
            ("revisit",1081,(17,0)), ("bridge",1063,(17,0)), ("space",1045,(17,0)), ("depth",1027,(17,0)), ("slot",1009,(0,)), ("salvage",685,(0,)),
            ("sweep",667,(17,0)), ("triage",649,(17,16,15,14,13,0)),
            ("turn",631,(17,0)), ("span",613,(17,0)),
            ("flip",595,(17,0)), ("three",577,(17,14,13,0)),
            ("height",559,(17,0)), ("finish",541,(17,11,0)),
            ("angles",505,(0,)), ("cross",433,(17,)), ("flank",451,(0,))):
        boards = json.loads(Path(f'test/{name}_cases.json').read_text())
        for index in cases:
            def tap(key):
                r.press(key,gap=12)
            group,local = divmod(current-1,18)
            target = (first-1)//18
            for _ in range(abs(group-target)):
                tap(BTN_RIGHT if group<target else BTN_LEFT)
            tap(BTN_DOWN)
            for _ in range((index//6-local//6)%3):
                tap(BTN_RIGHT)
            tap(BTN_DOWN)
            for _ in range((index-local)%6):
                tap(BTN_RIGHT)
            tap(BTN_UP)
            tap(BTN_UP)
            current = first+index
            screen = nt(r,NT0)
            assert f"#{current} (-)".encode() in screen,(current,screen[448:480])
            board = boards[index]
            ticks, grade = solve(r,bot,mode,index//6,board['queue'],board['route'])
            image = bytearray(profile(r))
            assert load(image)[0] == r.nes[0x7801] and r.nes[0x7805]==12
            r = picker(image)
            screen = nt(r,NT0)
            assert f"#{current} (".encode() in screen and f"PB {ticks/60:06.2f}S".encode() in screen[512:544], (current,ticks,screen[512:544])
            print("PASS shared clock",mode,current,ticks,flush=True)


def tap_after_fall(image):
    # Reproduce a swallowed first direction while committing the setting.
    # A second DOWN then RIGHT must move the case, not the difficulty.
    for start in (0,1):
        r = picker(image)
        if start:
            r.press(BTN_START,gap=32)
        r.press(BTN_START,gap=18)
        for key in (BTN_DOWN, BTN_DOWN, BTN_RIGHT):
            r.press(key,gap=7)
        assert r.ram(0x7813,4)==[0,0,1,1], r.ram(0x7813,4)
        assert r.nes[0xc6]==9*(1-start)
        assert picker(profile(r)).nes[0xc6]==9*(1-start)
    print('PASS both FALL changes accept next case tap',flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary=Path(tmp)/"bot"
        subprocess.run(['g++','-O3','-std=c++17','tools/robot_input.cpp','-o',binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            try:
                for mode in (0,1):
                    record(bot,mode)
            finally:
                bot.stdin.close()
    b = bytearray(fixture(TOTAL))
    tap_after_fall(b)
    walk(BTN_RIGHT,b)
    m = boot(b,12)
    m[0x7813] = 0
    call(m,'sram_begin_save_bank')
    call(m,'sram_commit_save_bank')
    walk(BTN_LEFT,ram(m))
