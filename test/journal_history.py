"""Launch, power-cycle, solve and corrupt one record per journal file."""
import json
from pathlib import Path
import subprocess
import tempfile

from catalog import TOTAL, fixture
from flank_history import profile
from packed_history import solve
from recovery import block, boot
from mmc1_sram import write_sram
from still import Rom, ROM, LAB, BTN_RIGHT, to_menu
from still import (picker, wait_pair, nt, NT0, BTN_START, BTN_LEFT, BTN_A)


def check(bot, first, name, mode):
    case = json.loads(Path(f"test/{name}_cases.json").read_text())[0]
    r = picker(fixture(first-1))
    if mode:
        r.press(BTN_START, gap=24)
    for _ in range(3+(TOTAL-first)//18):
        r.press(BTN_LEFT, gap=14)
    label = f"#{first} (".encode()
    assert label+b"-)" in nt(r, NT0)
    r.press(BTN_A, gap=18)
    wait_pair(r)
    assert r.ram(0x400,128) == case["board"]
    pending = profile(r)
    target = boot(pending)
    r = picker(pending)
    assert label+b"!)" in nt(r,NT0)
    ticks, grade = solve(r,bot,mode,0,case["queue"],case["route"])
    assert grade in (5,6)
    saved = profile(r)
    side, gen, common, extra = boot(saved)
    assert side != target[0] and gen == (target[1]+1)&65535
    offset = 90*((first-685)//18)
    k = offset+18+36*mode
    assert common[0x19-16] == (55-(first-685) if first < 757 else first-756)
    assert common[0x1b-16] == (253 if first < 757 else 254)
    expected = bytearray(target[3])
    assert expected[984+k:986+k] == bytes([1,0])
    expected[984+k:986+k] = (ticks+512).to_bytes(2,"big")
    expected[984+offset] = grade << (4*mode)
    assert extra == expected
    card = nt(picker(saved),NT0)
    assert f"{first}/{TOTAL}".encode() in card
    assert f"PB {ticks/60:06.2f}S".encode() in card[512:544]
    corrupt = bytearray(saved)
    corrupt[block(side)+k] ^= 1
    # A CRC failure requires an extra pass before the title appears.
    restored = Rom(ROM, LAB)
    write_sram(restored, 0x6000, corrupt)
    restored.step(0, 160)
    to_menu(restored)
    for key in [BTN_RIGHT]*5+[BTN_START]:
        restored.press(key, gap=14)
    assert label+b"!)" in nt(restored,NT0)
    assert boot(profile(restored)) == target
    print("PASS recovery after solve", first, mode, ticks)


def shared_number(bot, mode):
    from file_pool import load
    # All three files use stored number 1. A page
    # change must count as a different clear, even after a cold boot.
    r = picker()
    if mode:
        r.press(BTN_START, gap=24)
    for _ in range(3+(TOTAL-739)//18):
        r.press(BTN_LEFT, gap=14)
    clocks = {}
    for number, name, step, streak in (
            (739, "gravity", None, 1), (757, "relay", BTN_RIGHT, 2),
            (757, "relay", None, 2), (739, "gravity", BTN_LEFT, 3),
            (1009, "slot", BTN_RIGHT, 4), (1009, "slot", None, 4),
            (757, "relay", BTN_LEFT, 5)):
        if number == 1009 and step:
            for _ in range(14):
                r.press(step, gap=14)
        elif number == 757 and step == BTN_LEFT:
            for _ in range(13):
                r.press(step, gap=14)
        if step is not None:
            r.press(step, gap=14)
        assert f"#{number} (".encode() in nt(r, NT0)
        case = json.loads(Path(f"test/{name}_cases.json").read_text())[0]
        ticks, grade = solve(r, bot, mode, 0, case["queue"], case["route"])
        assert grade in (5, 6)
        clocks[number] = min(ticks, clocks.get(number, ticks))
        image = profile(r)
        _, _, common, extra = load(bytearray(image)) if 1009 in clocks else boot(image)
        assert common[0x12-16+mode*0x900] == streak
        assert common[0x18-16+mode*0x900] == {739: 254, 757: 253, 1009: 0}[number]
        assert common[0x1c-16+mode*0x900] == 1
        for n, best in clocks.items():
            k = 984+90*((n-685)//18)+18+36*mode
            assert int.from_bytes(extra[k:k+2], "big") == best+512
        r = picker(image)
        assert f"#{number} (".encode() in nt(r, NT0)
    print("PASS independent same-number clocks and streak", mode)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for first,name in ((685,"salvage"),(703,"lastcolor"),(721,"axis"),(739,"gravity"),(757,"relay"),(775,"tandem"),(793,"buried"),(811,"lead"),(829,"shared"),(847,"trade"),(865,"flash"),(883,"peak")):
                for mode in (0,1):
                    check(bot, first, name, mode)
            for mode in (0,1):
                shared_number(bot, mode)
            bot.stdin.close()
