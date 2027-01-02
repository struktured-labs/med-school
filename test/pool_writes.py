"""Replay every battery write of the real cartridge against the save model.

Requires py65. Uses only this build's PRG and synthetic SRAM.
"""
from pathlib import Path
from random import Random
from py65.devices.mpu6502 import MPU

from file_pool import directory, load, slot, SIZE
from recovery import record, head, OK

ROM = Path('build/medschool.nes').read_bytes()[16:]
LAB = {s[2][1:]: int(s[1], 16) for s in map(str.split,Path('build/medschool.labels').read_text().splitlines()) if len(s)==3}


class Trace(list):
    def __init__(self, b):
        super().__init__(bytes(0x6000)+b+ROM[4*16384:5*16384]+ROM[15*16384:16*16384])
        self.writes = []

    def __setitem__(self, addr, value):
        if isinstance(addr,int) and 0x6000 <= addr < 0x8000 and not 0x7800 <= addr < 0x7850:
            self.writes.append((addr-0x6000, value))
        super().__setitem__(addr, value)


def call(mem, name, a=0, y=0):
    cpu = MPU(memory=mem, pc=LAB[name])
    cpu.a, cpu.y = a,y
    cpu.stPushWord(0x3fff)
    for _ in range(2000000):
        cpu.step()
        if cpu.pc == 0x4000:
            return
    raise AssertionError((name, cpu.pc))


def ram(m):
    return bytearray(m[0x6000:0x8000])


def boot(b, version):
    mem = Trace(b)
    call(mem,'sram_boot_bank')
    assert mem[0x7800]&128 and mem[0x7805]==version, mem[0x7800:0x7810]
    return mem


def cuts(b, m, old, new):
    for i, (addr, value) in enumerate(m.writes):
        b[addr] = value
        committed = b[head(new[0])+12:head(new[0])+16]==OK
        assert load(b)==(new if committed else old), (i,addr)
    assert load(b)==new
    return len(m.writes)


def verify(side):
    rng = Random(300+side)
    b = bytearray(rng.randbytes(8192))
    for k,v in record(b,side,65535,[],rng.randbytes(2064)):
        b[k]=v
    old = load(b)
    m = boot(b,10)
    assert not m.writes
    call(m,'pool_promote')
    new = (side^1,0,old[2],old[3]+bytes(7*SIZE))
    assert load(ram(m)) == new, m[0x7800:0x7810]
    count = cuts(b,m,old,new)
    m = boot(b,11)
    assert not m.writes
    old = new
    for j in (11,0,4):
        m[0x7813] = 17+(j>=4)
        m[0x7815] = (180 if j<4 else 0-72)+18*j
        call(m,'sram_begin_save_bank')
        target = old[0]^1
        off = slot(m[0x6000+directory(target)+j])
        assert off == slot(b[directory(old[0])+19])
        ext = bytearray(old[3])
        for pos in (0,19,89):
            m[0x6000+off+pos] ^= 55
            ext[984+SIZE*j+pos] ^= 55
        call(m,'sram_commit_save_bank')
        new = (target, old[1]+1, old[2], ext)
        assert load(ram(m))==new
        count += cuts(b,m,old,new)
        m = boot(b,11)
        assert not m.writes
        for pos in range(8192):
            b[pos] ^= 0x55
            assert load(b) in (new, old), (j, pos)
            b[pos] ^= 0x55
        previous = old
        old = new
    # Real boot must repair two independent erasures before gameplay.
    d = b[:]
    p = slot(d[directory(new[0])])
    d[p:p+90] = bytes(90)
    d[16:208] = bytes(192)
    m = boot(d,11)
    assert ram(m)[p:p+90] == b[p:p+90] and ram(m)[16:208]==b[16:208]
    d = b[:]
    d[directory(new[0])] ^= 1
    m = boot(d,11)
    assert m[0x7801] == previous[0] and load(ram(m)) == previous
    for n in range(20):
        d = b[:]
        d[slot(n):slot(n)+90]=rng.randbytes(90)
        m = boot(d,11)
        assert load(ram(m))==new and m[0x7801]==new[0]
        if n != b[directory(new[0])+19]:
            assert ram(m)[slot(n):slot(n)+90]==b[slot(n):slot(n)+90]
    print('PASS cartridge writes',side,count,flush=True)


if __name__=='__main__':
    verify(0)
    verify(1)
