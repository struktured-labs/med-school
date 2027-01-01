"""Upgrade populated v4 profiles and replay the first Color Flip case."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from flank_history import profile
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from packed_history import solve
from still import picker, active_slot_base, wait_pair, BTN_LEFT, BTN_A, nt, NT0


def check(bot, mode):
    case = json.loads(Path("test/flip_cases.json").read_text())[0]
    r = picker(fixture(594))
    base = active_slot_base(r)
    r.w(base+0x1a,9*mode)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    r = picker(profile(r))
    for _ in range(3):
        r.press(BTN_LEFT,gap=14)
    assert b"#595 (-)" in nt(r,NT0) and b"594/612" in nt(r,NT0), (nt(r,NT0)[448:480],nt(r,NT0)[640:864],r.ram(0x7813,4))
    r.press(BTN_A,gap=14)
    wait_pair(r)
    assert r.ram(0x400,128)==case["board"]
    r = picker(profile(r))
    assert b"#595 (!)" in nt(r,NT0)
    ticks,grade=solve(r,bot,mode,0,case["queue"],case["route"])
    assert grade in (5,6)
    cold=picker(profile(r))
    slot=active_slot_base(cold)
    verify_slot(cold,slot,version=5)
    card=nt(cold,NT0)
    assert b"#595 (" in card and b"595/612" in card,card[448:820]
    assert f"PB {ticks/60:06.2f}S".encode() in card,card[512:544]
    r.w(slot+0x3d4+0x400*mode,r.nes[slot+0x3d4+0x400*mode]^128)
    fallback=picker(profile(r))
    assert b"#595 (!)" in nt(fallback,NT0) and b"594/612" in nt(fallback,NT0)
    print("PASS V5 migration, solve, cold start and CRC fallback",mode)

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                check(bot,mode)
            bot.stdin.close()
