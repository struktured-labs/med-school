"""A classic solve must preserve a shared expansion grade and all sixteen clock bits."""
from still import puzzle_records
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from flank_history import profile
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from packed_history import solve
from still import picker, active_slot_base, BTN_LEFT, nt, NT0


def check(bot, mode):
    case = puzzle_records()[0]
    route = json.loads(Path("test/puzzle_solutions.json").read_text())[0]["solution"]
    r = picker(fixture(594))
    base = active_slot_base(r)
    offset = mode*0x900
    index = offset+0xc0
    high = 0x800+mode*0x300
    low = 0x420 if mode else 0x4c0
    r.w(base+0x1a,9*mode)
    r.w(base+offset+0x11,251)
    r.w(base+high,0)
    r.w(base+low,0)
    # Exercise both values of the shared top bit, independently of
    # catalog size. Forcing bits on a generated PB can exceed 59999.
    pb = (0x5aa5, 0xe5a5)[mode] - 512
    for k in range(16):
        addr = base+index+k
        mask = 0x78 if k == 0 else 0x7f
        r.w(addr, (r.nes[addr]&mask) | (((pb+512)>>(15-k)&1)<<7))
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    r = picker(profile(r))
    assert b"#01 (-)" in nt(r,NT0) and b"593/1062" in nt(r,NT0)
    shared = bytearray(read_sram(r,base+index,252))
    ticks, grade = solve(r,bot,mode,case["speed"],case["queue"],route)
    assert grade in (5,6)
    shared[0] |= grade
    cold = picker(profile(r))
    slot = active_slot_base(cold)
    verify_slot(cold,slot,version=4)
    assert read_sram(cold,slot+index,252)==shared
    assert cold.nes[slot+offset+0x11]==252
    assert (cold.nes[slot+high]-2)*256+cold.nes[slot+low]==ticks
    assert b"594/1062" in nt(cold,NT0)
    for _ in range(29):
        cold.press(BTN_LEFT,gap=14)
    assert b"#577 (" in nt(cold,NT0)
    assert f"PB {pb/60:06.2f}S".encode() in nt(cold,NT0)
    print("PASS classic solve preserves shared grades and clocks",mode)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                check(bot,mode)
            bot.stdin.close()
