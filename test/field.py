"""Replay the fastest controller paths through every expansion case."""
from pathlib import Path
from file_pool import file_address
import subprocess
import sys
import tempfile
sys.path[:0] = ["test", "tools"]
import gen_field
from robot_times import fastest


def calculate(cases):
    sources = [(i, r["board"], r["queue"]) for i,r in enumerate(cases,1)]
    winners = [(i, [(tuple(route), None) for route in r['wins']]) for i,r in enumerate(cases,1)]
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        binary = Path(tmp)/"robot"
        subprocess.run(["g++", "-O3", "-std=c++17", "tools/robot_input.cpp",
                        "-o", binary], check=True)
        with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True) as search:
            out = list(fastest(search, winners, sources, cases))
            search.stdin.close()
    assert len(out) == len(cases) and search.returncode == 0
    return out


def replay(cases, results):
    from still import (picker, wait_pair, result, active_slot_base, BTN_START, BTN_LEFT,
                       BTN_RIGHT, BTN_A, nt, NT0)
    from fellowship import frames
    from catalog import anchor_cells, cross_record
    from mmc1_sram import verify_slot
    for mode in (0, 1):
        r = picker()
        if mode:
            r.press(BTN_START, gap=18)
        for _ in range(len(cases)//18+2):
            r.press(BTN_LEFT, gap=12)
        assert b'FAULT LINES' in nt(r, NT0)
        for i, (case, both) in enumerate(zip(cases, results)):
            total, traces = both[mode]
            r.press(BTN_RIGHT if i else BTN_A, gap=12)
            for turn, keys in enumerate(traces):
                wait_pair(r)
                assert nt(r,NT0)[161:165] == f"{i+253:4}".encode(), i
                assert r.nes[0x7813] == 16+i//252 and r.nes[0x7815] == (i%252 if i<756 else i-540), (i,r.ram(0x7810,12))
                if not turn:
                    assert r.ram(0x400,128)==case['board'], i
                assert int.from_bytes(r.ram(0x784e,2),"little")==total*10//9
                for key in keys:
                    r.step(key)
                assert r.r("P1::state")==2, (i, mode, turn)
            card = result(r)
            assert frames(r) == total, (i, mode, frames(r), total)
            assert str(253+i).encode() in card, (i,card)
            assert r.ram(0x781e,2)==[1,6], (i, mode, r.ram(0x781e,2))
            base = active_slot_base(r)
            verify_slot(r, base, version=10 if i>=432 else 9 if i>=414 else 8 if i>=396 else 7 if i>=378 else 6 if i>=360 else 5 if i>=342 else 4 if i>=324 else 3 if i>=306 else 2 if i>=198 else 1)
            start = base+0x300+mode*0x400
            if i < 18:
                grade = start+0xd4+i
                high = start+0xe6+i
                low = start+(0x72 if i<14 else 0xea)+i
            elif i < 36:
                j = i-18
                grade = base+0xabc+18*mode+j
                high = base+(0x8fc if mode else 0x3fc)+j
                low = base+0xae0+18*mode+j
                if mode and j >= 14:
                    low = base+0x1bc+j-14
            if i < 36:
                assert r.nes[grade] == 0x86, i
                assert r.nes[high] == (total>>8)+2, i
                assert r.nes[low] == total%256, i
            elif i >= 432:
                group,j = divmod(i-432,18)
                head = file_address(r,group)
                assert r.nes[head+j] == 6 << (4*mode)
                clock = head+18+36*mode+2*j
                assert int.from_bytes(r.ram(clock,2),"big")==total+512
            elif i >= 414:
                from catalog import sweep_clock
                j = i-414
                head = 0x7850+88*r.nes[0x7801]
                assert r.nes[head+j] == 6 << (4*mode)
                assert sweep_clock(r,mode,j)==total+512
            elif i >= 396:
                from catalog import triage_clock
                j = i-396
                head = 0x7d00+256*r.nes[0x7801]
                assert r.nes[head+j] & 0x77 == 6 << (4*mode)
                assert triage_clock(r,mode,j)==total+512
            elif i >= 360:
                j = i%18
                head = (0x7d40 if i>=378 else 0x7da0)+256*r.nes[0x7801]
                assert r.nes[head+j] == 6 << (4*mode)
                assert int.from_bytes(r.ram(head+18+36*mode+2*j,2),"big")==total+512
            elif i >= 342:
                from catalog import flip_cells, flip_address
                j = i-342
                head = 0x7f00+128*r.nes[0x7801]
                assert r.nes[head+108+j] == 6 << (4*mode)
                offset,bit=flip_cells(mode,j)
                start=flip_address(r,base,offset)
                value=sum(((v>>bit)&1)<<(15-k) for k,v in enumerate(r.ram(start,16)))
                assert value==total+512, (i,value,total)
            elif i >= 324:
                j = i-324
                head = 0x7f00+128*r.nes[0x7801]
                assert r.nes[head+90+j] == 14 << (4*mode)
                if j<14:
                    value = sum((v>>7)<<(15-k) for k,v in enumerate(r.ram(base+0xc0+mode*0x900+16*j,16)))
                else:
                    value = int.from_bytes(r.ram(head+108+8*mode+2*(j-14),2),"big")
                assert value == total+512, (i,value,total)
            elif i >= 306:
                addr = 0x7f00+128*r.nes[0x7801]
                j = i-306
                assert r.nes[addr+j] == 14 << (4*mode)
                assert r.ram(addr+18+36*mode+2*j,2) == [(total>>8)+2,total%256]
            elif i >= 300:
                assert r.ram(base+0x76,2) == list(b'T6')
                j = i-300
                assert r.nes[base+0x58+j] == 14 << (4*mode)
                assert r.ram(base+0x5e+12*mode+2*j,2) == [(total>>8)+2,total%256]
            elif i >= 198:
                ext = 0x7900+512*r.nes[0x7801]
                j = i-198
                assert r.nes[ext+j] == 14 << (4*mode)
                addr = ext+102+mode*204+2*j
                assert r.ram(addr,2) == [(total>>8)+2,total%256]
            elif i >= 180:
                assert cross_record(r,base,mode,i-180) == (14<<16)+total+512
            elif i >= 162:
                assert r.nes[base+0xabc+mode*18+i-162] == 0xf6
                stored = sum(((r.nes[base+a]&mask)>>n)<<shift
                             for a,mask,n,shift in anchor_cells(mode,i-162))
                assert stored == total+512, (i,stored,total)
            elif i >= 72:
                j = i-72
                pos = 0x3d4+mode*0x400+j-72 if j>=72 else mode*0x900+0xc0+180+j
                value = r.nes[base+pos]
                assert value == (0xf6 if j>=72 else 14<<3), (i,value)
                if j >= 85:
                    pairs = ((0x40e,0x410,0x412,0x417,0x419),(0x41b,0x41d,0x5bc,0x5be,0x7fc))
                    assert r.ram(base+pairs[mode][j-85],2) == [(total>>8)+2,total%256]
                else:
                    addr = base+mode*0x400+0x80+j*4+256*((j>=16)+(j>=64))
                    a,b,c,d = r.ram(addr,4)
                    assert (a+(b>>4),c+(d>>4)) == (2+(total>>8),total&255), (i,total,a,b,c,d)
                    assert (a|b|c|d)&15 == 0
            else:
                first = base+0xc0+mode*0x900+i-36+72*(i>=54)
                g, a, b, c, d = [(r.nes[first+18*k]>>3)&15 for k in range(5)]
                assert g == 14 and a+b*16 == (total>>8)+2 and c+d*16 == total%256, i
            if i >= 432:
                # Version 10 has separate headers and a shared profile.
                assert r.nes[0x780b] == 0x60
                base = 0x6000
            assert r.nes[base+0x1d+mode*0x900] == min(i+1,252)
            assert r.nes[base+0x1b]==(min(i+1,253) if i<504 else 254 if i<756 else 255)
            assert not any(v & (7 if i>=324 else 0x87) for v in r.ram(base+0xc0+mode*0x900,252))
            print('verified',mode,i+253,flush=True)


if __name__ == "__main__":
    cases = gen_field.verify()
    results = calculate(cases)
    times = [(a[0], b[0]) for a,b in results]
    data = ''.join(f'{a} {b}\n' for a,b in times)
    table = Path("src/field_frames.txt")
    if "--write" in sys.argv:
        table.write_text(data)
    else:
        assert data == table.read_text()
        assert gen_field.generate(cases,times) == Path('src/field_data.inc').read_text()
        replay(cases, results)
