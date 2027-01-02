"""Upgrade populated profiles through Color Flip, Long Reach and Late Turn."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from flank_history import profile
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from packed_history import solve
from still import picker, active_slot_base, wait_pair, BTN_LEFT, BTN_A, nt, NT0


def check(bot, mode, batch=0):
    first, name, version = ((595, "flip", 5), (613, "span", 6), (631, "turn", 7), (649, "triage", 8), (667, "sweep", 9))[batch]
    case = json.loads(Path(f"test/{name}_cases.json").read_text())[0]
    label = f"#{first} (".encode()
    total = f"{first-1}/1026".encode()
    r = picker(fixture(first-1))
    base = active_slot_base(r)
    r.w(base+0x1a,9*mode)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    if version == 7:
        # Unauthenticated bytes in a v6 file can contain planner residue.
        for address in (0x7d40, 0x7e40):
            write_sram(r,address,bytes([255])*96)
    r = picker(profile(r))
    for _ in range(26-batch):
        r.press(BTN_LEFT,gap=14)
    assert label+b"-)" in nt(r,NT0) and total in nt(r,NT0), (nt(r,NT0)[448:480],nt(r,NT0)[640:864],r.ram(0x7813,4))
    r.press(BTN_A,gap=14)
    wait_pair(r)
    assert r.ram(0x400,128)==case["board"]
    r = picker(profile(r))
    assert label+b"!)" in nt(r,NT0)
    ticks,grade=solve(r,bot,mode,0,case["queue"],case["route"])
    assert grade in (5,6)
    cold=picker(profile(r))
    slot=active_slot_base(cold)
    verify_slot(cold,slot,version=version)
    card=nt(cold,NT0)
    assert label in card and f"{first}/1026".encode() in card,card[448:820]
    assert f"PB {ticks/60:06.2f}S".encode() in card,card[512:544]
    clock = (0x7d40 if batch==2 else 0x7da0)+256*r.nes[0x7801]+18+36*mode if batch else slot+0x3d4+0x400*mode
    if version == 9:
        clock=0x7850+88*r.nes[0x7801]+18+36*mode
    if version == 8:
        clock=0x7d00+256*r.nes[0x7801]+18+20*mode
    if version == 7:
        assert read_sram(cold,0x7d40+256*cold.nes[0x7801]+1,17)==bytes(17)
    r.w(clock,r.nes[clock]^128)
    fallback=picker(profile(r))
    assert label+b"!)" in nt(fallback,NT0) and total in nt(fallback,NT0)
    print(f"PASS V{version} migration, solve, cold start and CRC fallback",mode)

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                for batch in range(5):
                    check(bot,mode,batch)
            bot.stdin.close()
