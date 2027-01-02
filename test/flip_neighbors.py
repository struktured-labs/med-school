"""Improve a grade under each shared clock, then check the relocated times."""
import json
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import catalog
from flank_history import profile
from mmc1_sram import slot_crc_python, verify_slot, write_sram
from packed_history import solve
from still import picker, active_slot_base, nt, NT0

# First record in each run of sixteen grades that hosts a Color Flip clock.
FILES = ("field late pinch fork split high door echo fuse anchor cross flank "
         "order tempo angles decoy finish height three flip span turn triage").split()
SHARED = (253,271,289,307,325,341,357,373,397,415,451,467,483,499,515,531,559,577)


def clocks(r, mode):
    base = active_slot_base(r)
    for j in range(18):
        pos, bit = catalog.flip_cells(mode,j)
        start = catalog.flip_address(r,0x6000 if pos<3072 and r.nes[0x7805]==10 else base,pos)
        yield sum(((v>>bit)&1)<<(15-k) for k,v in enumerate(r.ram(start,16)))-512


def bookmark(r, number, mode):
    base = 0x6000 if r.nes[0x7805]==10 else active_slot_base(r)
    r.w(base+0x1a,9*mode)
    r.w(base+0x1b,min(253,number-252))
    if number>504:
        r.w(base+0x19,number-306 if number<=558 else 181-18*((number-559)//18)+(number-559)%18)
    if r.nes[0x7805]==10:
        from recovery import private, record
        data = bytearray(profile(r))
        side = data[0x1801]
        gen = int.from_bytes(data[0x1802:0x1804],"little")
        for k,v in record(data,side,gen,[],private(data,side)):
            data[k]=v
        return picker(data)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    return picker(profile(r))


def check(bot, mode, version=9):
    # Exercise both polarities of a borrowed bit at every address.
    def time(i,m):
        return (10000 if m==0 else 40000)+i if i>=594 else 59999
    with patch.object(catalog,"grade",return_value=1), patch.object(catalog,"frames",time):
        r = picker(catalog.fixture(702 if version==10 else 684))
    updated = {}
    for number in (*SHARED,591,592,593,594,595,610,613,628,631,646,649,664):
        group,j = divmod(number-253,18)
        case = json.loads(Path(f"test/{FILES[group]}_cases.json").read_text())[j]
        r = bookmark(r,number,mode)
        assert f"#{number} (D)".encode() in nt(r,NT0), (number, nt(r,NT0)[448:480])
        ticks,grade = solve(r,bot,mode,j//6,case["queue"],case["route"])
        r = picker(profile(r))
        verify_slot(r,active_slot_base(r),version=version)
        card = nt(r,NT0)
        assert grade in (5,6)
        assert f"#{number} (".encode()+bytes([0xff if grade==6 else 0xf4])+b")" in card, (number,card[448:480])
        assert f"PB {ticks/60:06.2f}S".encode() in card, (number,ticks,card[512:544])
        updated[number,mode] = ticks
        for m in (0,1):
            assert list(clocks(r,m)) == [updated.get((i+1,m),time(i,m)) for i in range(594,612)], (number,m)
            # Neither the new best nor its grade can touch a Triage
            # time stored across these marks, even at either end.
            for k in range(14,18):
                expected = ticks if m==mode and number==649+k else time(648+k,m)
                assert catalog.triage_clock(r,m,k)==expected+512, (number,m,k)
        print("PASS shared clock grade upgrade",mode,number)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++","-O3","-std=c++17","tools/robot_input.cpp","-o",binary],check=True)
        with subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as bot:
            for mode in (0,1):
                import sys
                check(bot,mode,10 if "--journal" in sys.argv else 9)
            bot.stdin.close()
