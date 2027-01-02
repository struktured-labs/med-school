"""Upgrade populated v3 profiles and verify all 504 classic grades during a solve."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import TOTAL, fixture
from flank_history import profile
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from packed_history import solve
from still import picker, active_slot_base, wait_pair, BTN_LEFT, BTN_A, nt, NT0


def check(bot, mode):
    case = json.loads(Path("test/three_cases.json").read_text())[0]
    r = picker(fixture(576))
    base = active_slot_base(r)
    r.w(base+0x1a,9*mode)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    r = picker(profile(r))
    for _ in range(2+(TOTAL-576)//18):
        r.press(BTN_LEFT,gap=14)
    assert b"#577 (-)" in nt(r,NT0) and b"576/1008" in nt(r,NT0)
    prior = read_sram(r,base,3072)
    ext = read_sram(r,0x7900+512*r.nes[0x7801],512)
    extra = bytearray(read_sram(r,0x7f00+128*r.nes[0x7801],128))
    expected = bytearray(prior)
    for start in (0xc0,0x9c0):
        for j in range(252):
            expected[start+j] &= 127
    expected[0x19] = 163
    expected[0x1b] = 253
    clock = 0xc0+0x900*mode
    expected[clock+7] |= 128
    r.step(BTN_A)
    seen = set()
    for _ in range(30):
        cold = picker(profile(r))
        slot = active_slot_base(cold)
        verify_slot(cold,slot,version=3 if slot==base else 4)
        seen.add(slot)
        if slot==base:
            assert read_sram(cold,slot+16,3056) == prior[16:]
        else:
            assert read_sram(cold,slot+16,3056) == expected[16:]
            assert b"#577 (!)" in nt(cold,NT0)
        if r.r("mode")==2:
            break
        r.step()
    assert seen == {0x6000,0x6c00}
    wait_pair(r)
    assert r.ram(0x400,128)==case["board"]
    r = picker(profile(r))
    ticks, grade = solve(r,bot,mode,0,case["queue"],case["route"])
    assert grade in (5,6)
    extra[90] = (8+grade) << (4*mode)
    for j in range(16):
        expected[clock+j] = (prior[clock+j]&127) | (((ticks+512)>>(15-j)&1)<<7)
    for offset,value in ((0x12,1),(0x13,1),(0x18,254),(0x1c,163)):
        expected[mode*0x900+offset]=value
    cold = picker(profile(r))
    slot = active_slot_base(cold)
    assert slot == base
    verify_slot(cold,slot,version=4)
    assert read_sram(cold,slot+16,3056)==expected[16:]
    assert read_sram(cold,0x7900+512*cold.nes[0x7801],512)==ext
    assert read_sram(cold,0x7f00+128*cold.nes[0x7801],128)==extra
    assert b"577/1008" in nt(cold,NT0)
    assert f"PB {ticks/60:06.2f}S".encode() in nt(cold,NT0)
    r.w(base+clock,r.nes[base+clock]^128)
    fallback = picker(profile(r))
    assert active_slot_base(fallback)!=base
    assert b"#577 (!)" in nt(fallback,NT0) and b"576/1008" in nt(fallback,NT0)
    print("PASS v4 upgrade, interruption, first solve and fallback",mode)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                check(bot,mode)
            bot.stdin.close()
