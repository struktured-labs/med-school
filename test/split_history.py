"""Exercise both owners of shared SRAM bytes, including fallback after corruption."""
import json
from pathlib import Path
import subprocess
import tempfile

from packed_history import solve
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from still import (picker, active_slot_base, BTN_UP, BTN_LEFT, BTN_A,
                   Rom, ROM, LAB, nt, NT0)
from training_mode import enter_picker, wait_for_play
from puzzle_mode import steer_and_drop


def full_profile(r, base):
    # Recreate both pre-Split profiles with all 324 old grades and clocks.
    # Distinct low bytes make overlapping writes visible even on page edges.
    def fill(offset, size):
        write_sram(r,base+offset,bytes((i*37+offset)%256 for i in range(size)))

    for m in (0,1):
        profile = base+0x900*m
        r.w(profile+0x11,252)
        r.w(profile+0x1d,72)
        write_sram(r,profile+0xc0,bytes([0x84])*252)
        write_sram(r,base+0x800+m*0x300,bytes([4])*252)
        for start in (0,90):
            for i in range(18):
                for k,nibble in enumerate((13,4,0,i%16,(i+7)%16)):
                    r.w(profile+0xc0+start+18*k+i,0x84 | (nibble<<3))
        side = 0x400*m
        write_sram(r,base+side+0x3d4,bytes([0x85])*18+bytes([5])*18)
        fill(side+0x372,14)
        fill(side+0x3f8,4)
        write_sram(r,base+0xabc+18*m,bytes([0x84])*18)
        write_sram(r,base+0x3fc+0x500*m,bytes([3])*18)
        fill(0xae0+18*m,14 if m else 18)
        for start,n in ((0x80,16),(0x1c0,48),(0x380,21)):
            write_sram(r,base+side+start,bytes([1,4,3,2])*n)
        write_sram(r,base+side+0x15,bytes([85,170]))
        for i in range(121):
            write_sram(r,base+side+0x280+2*i,bytes([i+5,4]))
    for offset,n in ((0x4c0,252),(0x420,96),(0x920,156),(0x1bc,4)):
        fill(offset,n)


def upgrade(mode, bot):
    r = picker()
    base = active_slot_base(r)
    full_profile(r,base)
    r.w(base+0x1a,9*mode)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,'little'))
    expected = bytearray(read_sram(r,base,0xc00))
    r = picker(read_sram(r,0x6000,0x1800))
    for _ in range(42):
        r.press(BTN_LEFT,gap=12)
    assert b"324/1044" in nt(r,NT0) and b"#325 (-)" in nt(r,NT0)
    case = json.loads(Path("test/split_cases.json").read_text())[0]
    ticks, grade = solve(r,bot,mode,0,case["queue"],case["route"])
    expected[0x1b] = 73
    profile = mode*0x900
    expected[profile+0x12:profile+0x14] = bytes([1,1])
    expected[profile+0x18] = 255
    expected[profile+0x1c:profile+0x1e] = bytes([73,73])
    expected[profile+0xc0+180] |= (8+grade)<<3
    for i,shift in enumerate((12,8,4,0)):
        expected[0x400*mode+0x80+i] |= ((ticks+512)>>shift & 15)<<4
    cold = picker(read_sram(r,0x6000,0x1800))
    base = active_slot_base(cold)
    verify_slot(cold,base)
    actual = read_sram(cold,base,0xc00)
    assert actual[16:] == expected[16:], [(hex(i),actual[i],expected[i])
        for i in range(16,0xc00) if actual[i]!=expected[i]]
    assert b"325/1044" in nt(cold,NT0)


def check(mode, bot):
    case = json.loads(Path("test/split_cases.json").read_text())[0]
    r = picker()
    base = active_slot_base(r)
    side = mode*0x400
    old_grade = 0xc0+mode*0x900+180
    r.w(base+0x1a,9*mode)
    r.w(base+old_grade,0x84)
    r.w(base+0x11+mode*0x900,1)
    # A previous grade without a time, and an untouched opposite side.
    for offset in (0,0x400):
        write_sram(r,base+offset+0x80,bytes([1,2,3,1]))
        write_sram(r,base+offset+0x15,bytes([1,1]))
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,'little'))
    r = picker(read_sram(r,0x6000,0x1800))
    for _ in range(42):
        r.press(BTN_LEFT,gap=12)
    assert b"#325 (-)" in nt(r,NT0)
    ticks, grade = solve(r,bot,mode,0,case["queue"],case["route"])
    assert grade >= 5
    base = active_slot_base(r)
    verify_slot(r,base)
    saved = read_sram(r,0x6000,0x1800)
    addr = 0x80+side
    encoded = ticks+512
    high = [(encoded >> shift & 15) << 4 for shift in (12,8,4,0)]
    def verify(r, record):
        base = active_slot_base(r)
        verify_slot(r,base)
        assert r.nes[base+old_grade] == 0x84 | ((8+grade)<<3)
        assert r.ram(base+addr,4) == [a+b for a,b in zip(high,record)]
        assert r.ram(base+(addr^0x400),4) == [1,2,3,1]
    verify(r,[1,2,3,1])

    # A lost bit in a shared clock must invalidate the *whole* new slot.
    # The previous commit should show attempted, without a PB or a win.
    damaged = bytearray(saved)
    damaged[base-0x6000+addr+3] ^= 0x10
    cold = picker(damaged)
    prior = active_slot_base(cold)
    assert prior != base
    verify_slot(cold,prior)
    assert b"#325 (!)" in nt(cold,NT0)
    assert cold.nes[prior+old_grade] == 0x84
    assert cold.ram(prior+addr,4) == [1,0x12,3,1]
    assert cold.nes[prior+mode*0x900+0x1d] == 0

    r = Rom(ROM, LAB)
    write_sram(r,0x6000,saved)
    enter_picker(r)
    r.press(BTN_A,gap=14)
    if mode:
        r.press(BTN_UP,gap=14)
    assert b"C 1/3" in nt(r,NT0), nt(r,NT0)[768:928]
    r.press(BTN_A,gap=14)
    wait_for_play(r)
    for x,o in ([(4,2),(0,1)] if mode else [(2,0),(7,1)]):
        steer_and_drop(r,x,o)
    r.step(0,18)
    assert r.ram(0x781e,2) == [1,5]
    verify(r,[1,5,2,3])
    assert r.ram(active_slot_base(r)+side+0x15,2)==[1,3]
    cold = picker(read_sram(r,0x6000,0x1800))
    verify(cold,[1,5,2,3])
    card = nt(cold,NT0)
    assert b"#325 (" in card and f"{ticks/60:06.2f}S".encode() in card, card[512:544]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                check(mode,bot)
                upgrade(mode,bot)
            bot.stdin.close()
    print("PASS both shared clocks, Training improvements and corrupted-slot fallback")
