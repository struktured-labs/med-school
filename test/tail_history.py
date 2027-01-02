"""Protect the final six records on first use, writes and fallback."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import fixture
from flank_history import profile
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from packed_history import solve
from still import (picker, active_slot_base, wait_pair, BTN_LEFT, BTN_DOWN,
                   BTN_START, BTN_A, nt, NT0)


def check(bot, mode):
    case = json.loads(Path("test/finish_cases.json").read_text())[12]
    r = picker(fixture(552))
    base = active_slot_base(r)
    # Earlier cartridges had no tail tag. Even nonzero bytes here
    # must not become phantom times or solves.
    write_sram(r,base+0x50,bytes(range(80,128)))
    r.w(base+0x1a,9*mode)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    r = picker(profile(r))
    for key in [BTN_LEFT]*28+[BTN_DOWN,BTN_LEFT]:
        r.press(key,gap=14)
    assert b"#553 (-)" in nt(r,NT0) and b"552/1008" in nt(r,NT0)
    assert b"PB " not in nt(r,NT0)[512:544]
    expected = bytearray(read_sram(r,base,3072))
    ext = read_sram(r,0x7900+512*r.nes[0x7801],512)
    addr = 0x5e + 12*mode
    expected[0x58:0x78] = bytes(30)+b"T6"
    expected[addr] = 1
    expected[0x19] = 247
    expected[0x1b] = 253
    r.step(BTN_A)
    observed = set()
    for _ in range(30):
        cold = picker(profile(r))
        slot = active_slot_base(cold)
        verify_slot(cold,slot,version=2)
        observed.add(slot)
        if slot == base:
            assert read_sram(cold,slot+0x50,48) == bytes(range(80,128))
        else:
            assert read_sram(cold,slot+16,3056)==expected[16:]
            assert b"#553 (!)" in nt(cold,NT0)
        if r.r("mode")==2:
            break
        r.step()
    assert observed == {0x6000,0x6c00}
    wait_pair(r)
    assert r.ram(0x400,128)==case["board"]
    r = picker(profile(r))
    ticks, grade = solve(r,bot,mode,2,case["queue"],case["route"])
    assert grade in (5,6)
    expected[0x58] = (8+grade) << (4*mode)
    expected[addr:addr+2] = (ticks+512).to_bytes(2,"big")
    for offset,value in ((0x12,1),(0x13,1),(0x18,254),(0x1c,247)):
        expected[mode*0x900+offset]=value
    cold = picker(profile(r))
    slot = active_slot_base(cold)
    assert slot == base
    verify_slot(cold,slot,version=2)
    assert read_sram(cold,slot+16,3056)==expected[16:]
    assert read_sram(cold,0x7900+512*cold.nes[0x7801],512)==ext
    assert b"553/1008" in nt(cold,NT0)
    assert f"PB {ticks/60:06.2f}S".encode() in nt(cold,NT0)
    r.w(base+addr+1,r.nes[base+addr+1]^1)
    fallback = picker(profile(r))
    assert active_slot_base(fallback)!=base
    assert b"#553 (!)" in nt(fallback,NT0) and b"552/1008" in nt(fallback,NT0)
    print("PASS tail upgrade, power cuts, full profile, solve and fallback",mode)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                check(bot,mode)
            bot.stdin.close()
