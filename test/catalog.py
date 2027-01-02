"""Walk every picker position with a distinct clock and a rotating grade."""
from pathlib import Path

from mmc1_sram import read_sram, write_sram, slot_crc_python
from still import (picker, active_slot_base, BTN_START, BTN_LEFT, BTN_RIGHT,
                   BTN_UP, BTN_DOWN, nt, NT0)

EXTRA = len(Path("src/field_frames.txt").read_text().splitlines())
TOTAL = 252 + EXTRA


def grade(case, mode):
    return (case*5 + case//6 + mode*3) % 6 + 1


def frames(case, mode):
    return 59999 - (case + mode*TOTAL)*(59000//(2*TOTAL))


def anchor_cells(mode, index):
    """Slot-relative offsets, masks and shifts for a 16-bit encoded time."""
    if index >= 14:
        tail = ((0x1e,0x7fe,0x9bc,0x9be),(0x90e,0x91e,0xbfc,0xbfe))
        a = tail[mode][index-14]
        yield a,255,0,8
        yield a+1,255,0,0
        return
    for k, shift in enumerate((0,3,6,8,11,14)):
        lesson = index+14*k
        page = 0 if lesson<16 else 1 if lesson<64 else 2
        yield mode*0x400+page*256+0x80+4*lesson, (6 if k%3==2 else 14), 1, shift


def cross_cells(mode,index):
    """Bits 0..15 are clock, 16..19 are solved and grade."""
    if index==17:
        addr = 0x915+4*mode
        yield addr,255,0,8
        yield addr+1,255,0,0
        yield addr+2,0x78,3,16
        return
    for k,shift in enumerate((16,0,4,8,12)):
        j = 17*k+index
        pos = 0x80+4*j+mode*0x400+256*((j>=16)+(j>=64))
        yield pos+1,8,3,shift
        yield pos+2,8,3,shift+1
        yield pos+3,12,2,shift+2


def cross_record(r,base,mode,index):
    return sum(((r.nes[base+a]&mask)>>n)<<shift
               for a,mask,n,shift in cross_cells(mode,index))


def flip_cells(mode, index):
    early,late = 0x3d4+0x400*mode,0xabc+18*mode
    if index < 2:
        return (early,late)[index],7
    if index < 8:
        return 0xc0+mode*0x900+(0,90,180,196,212,228)[index-2],6
    if index < 10:
        return (early,late)[index-8],6
    if index < 16:
        return 3072+16*(index-10),3+mode*4
    return 3584+90*(index-16),3+mode*4


def flip_address(r, base, offset):
    slot = (base-0x6000)//3072
    if offset < 3072:
        return base+offset
    if offset < 3584:
        return 0x7900+512*slot+offset-3072
    return 0x7f00+128*slot+offset-3584


def triage_clock(r,mode,j,value=None):
    slot=r.nes[0x7801]
    page=0x7d00+slot*256
    if j<14:
        off=18+20*mode+2*j if j<10 else 58+96*mode+2*(j-10) if j<13 else 250+2*mode
        if value is not None:
            write_sram(r,page+off,value.to_bytes(2,"big"))
        return int.from_bytes(read_sram(r,page+off,2),"big")
    start=(0x7f00+128*slot+108,page+160,page+64,page)[j-14]
    bit=3+4*mode
    if value is not None:
        for k in range(16):
            r.w(start+k,(r.nes[start+k]&~(1<<bit))|(((value>>(15-k))&1)<<bit))
    return sum(((r.nes[start+k]>>bit)&1)<<(15-k) for k in range(16))


def sweep_clock(r,mode,j,value=None):
    slot=r.nes[0x7801]
    pos=0x7850+88*slot+18+36*mode+2*j
    if mode and j==17:
        pos=0x7dfe+256*slot
    if value is not None:
        write_sram(r,pos,value.to_bytes(2,"big"))
    return int.from_bytes(read_sram(r,pos,2),"big")


def full_mapped():
    """Start on side B even when the number of added files is even."""
    from file_pool import load, publish
    b = bytearray(fixture(1026))
    old = load(b)
    if old[0] == 0:
        for k,v in publish(b,old):
            b[k]=v
    assert load(b)[0] == 1
    return b


def fixture(total=684):
    if total > 1026:
        from file_pool import wide_fixture
        files = []
        for first in range(1026,total,18):
            f = bytearray(90)
            for j in range(min(18,total-first)):
                for mode in (0,1):
                    f[j] |= grade(first+j,mode) << (4*mode)
                    k = 18+36*mode+2*j
                    f[k:k+2] = (frames(first+j,mode)+512).to_bytes(2,"big")
            files.append(f)
        return bytes(wide_fixture(full_mapped(), files))
    if total > 900:
        from file_pool import load, publish
        b = bytearray(fixture(900))
        for k,v in publish(b,load(b)):
            b[k]=v
        for first in range(900,total,18):
            f = bytearray(90)
            for j in range(min(18,total-first)):
                for m in (0,1):
                    f[j] |= grade(first+j,m) << (4*m)
                    k = 18+36*m+2*j
                    f[k:k+2] = (frames(first+j,m)+512).to_bytes(2,"big")
            for k,v in publish(b,load(b),change=((first-684)//18,f)):
                b[k]=v
        return bytes(b)
    if total > 684:
        from recovery import record, private
        b = bytearray(fixture(684))
        side = b[0x1801]
        b[16:3072] = b[16+3072*side:3072+3072*side]
        extra = bytearray(1080)
        for j in range(total-684):
            for mode in (0,1):
                group,index = divmod(j,18)
                extra[group*90+index] |= grade(684+j,mode) << (4*mode)
                k = group*90+18+36*mode+2*index
                extra[k:k+2] = (frames(684+j,mode)+512).to_bytes(2,"big")
        for k,v in record(b,1,65535,[],private(b,side)[:984]+extra):
            b[k]=v
        return bytes(b)
    r = picker()
    if total > 450:
        write_sram(r,0x7900+512*r.nes[0x7801],bytes(512))
    base = active_slot_base(r)
    more = 0x7f00+128*r.nes[0x7801]
    if total>558:
        write_sram(r,more,bytes(128))
    for mode in (0,1):
        page = base+mode*0x900
        side = base+mode*0x400
        r.w(page+0x11,252)
        r.w(page+0x1d,min(252,total-252))
        for i in range(total):
            mark = grade(i,mode)
            clock = frames(i,mode)
            hi,lo = divmod(clock+512,256)
            if i < 252:
                r.w(page+0xc0+i,(128 if total<=576 else 0)+mark)
                r.w(base+0x800+mode*0x300+i,hi)
                low = 0x4c0 if not mode else 0x420 if i < 96 else 0x8c0
                r.w(base+low+i,lo)
            elif i < 270:
                j = i-252
                r.w(side+0x3d4+j,128+mark)
                r.w(side+0x3e6+j,hi)
                r.w(side+(0x372 if j < 14 else 0x3ea)+j,lo)
            elif i < 288:
                j = i-270
                r.w(base+0xabc+mode*18+j,128+mark)
                r.w(base+0x3fc+mode*0x500+j,hi)
                low = 0x1bc+j-14 if mode and j >= 14 else 0xae0+mode*18+j
                r.w(base+low,lo)
            elif i < 324:
                pos = page+0xc0+(i-288)//18*90+i%18
                for n in (8+mark,hi%16,hi//16,lo%16,lo//16):
                    r.w(pos,r.nes[pos] | n<<3)
                    pos += 18
            elif i >= 594:
                break
            elif i >= 576:
                j = i-576
                r.w(more+90+j,r.nes[more+90+j] | ((8+mark) << (4*mode)))
                if j < 14:
                    for k in range(16):
                        cell = page+0xc0+16*j+k
                        r.w(cell,r.nes[cell] | (((clock+512)>>(15-k)&1)<<7))
                else:
                    write_sram(r,more+108+mode*8+2*(j-14),bytes((hi,lo)))
            elif i >= 558:
                j = i-558
                r.w(more+j,r.nes[more+j] | ((8+mark) << (4*mode)))
                write_sram(r,more+18+36*mode+2*j,bytes((hi,lo)))
            elif i >= 552:
                j = i-552
                write_sram(r,base+0x76,b'T6')
                r.w(base+0x58+j,r.nes[base+0x58+j] | ((8+mark) << (4*mode)))
                write_sram(r,base+0x5e+12*mode+2*j,bytes((hi,lo)))
            elif i >= 450:
                start = 0x7900 + 512*r.nes[0x7801]
                j = i-450
                r.w(start+j,r.nes[start+j] | ((8+mark) << (4*mode)))
                write_sram(r,start+102+mode*204+2*j,bytes((hi,lo)))
            elif i >= 432:
                value = ((8+mark)<<16) | (clock+512)
                for a,mask,n,shift in cross_cells(mode,i-432):
                    r.w(base+a,r.nes[base+a] | ((value>>shift)<<n & mask))
            elif i >= 414:
                pos = base+0xabc+mode*18+i-414
                r.w(pos,r.nes[pos] | (8+mark)<<3)
                for a,mask,n,shift in anchor_cells(mode,i-414):
                    r.w(base+a,r.nes[base+a] | (((clock+512)>>shift)<<n & mask))
            else:
                j = i-324
                pos = side+0x3d4+j-72 if j>=72 else page+0xc0+180+j
                r.w(pos,r.nes[pos] | (8+mark)<<3)
                if j>=85:
                    addr = ((0x40e,0x410,0x412,0x417,0x419),(0x41b,0x41d,0x5bc,0x5be,0x7fc))
                    write_sram(r,base+addr[mode][j-85],bytes((hi,lo)))
                    continue
                offset = 0x80+4*j+256*((j>=16)+(j>=64))
                for k,n in enumerate((hi//16,hi%16,lo//16,lo%16)):
                    r.w(side+offset+k,n<<4 | (1,4,3,2)[k])
    if total > 450:
        r.w(base+4,2)
        r.w(base+9,13)
    if total>558:
        r.w(base+4,4 if total>576 else 3)
        write_sram(r,base+8,bytes([0x70,14]))
    if total>594:
        r.w(base+4,5)
        write_sram(r,more+108,bytes(20))
        for mode in (0,1):
            page=base+mode*0x900
            for j in range(4):
                n=frames(590+j,mode)+512
                if j<2:
                    write_sram(r,base+0x78+4*mode+2*j,n.to_bytes(2,"big"))
                elif j==2:
                    for k in range(16):
                        pos=page+0xc0+224+k
                        r.w(pos,(r.nes[pos]&127)|(((n>>(15-k))&1)<<7))
                else:
                    pos=flip_address(r,base,3710 if mode else 3582)
                    write_sram(r,pos,n.to_bytes(2,"big"))
            for j in range(18):
                n=0
                if 594+j<total:
                    n=frames(594+j,mode)+512
                    pos=more+108+j
                    r.w(pos,r.nes[pos] | grade(594+j,mode) << (mode*4))
                offset,bit=flip_cells(mode,j)
                start=flip_address(r,base,offset)
                size=18 if j in (0,1,2,3,8,9,16,17) else 24 if j==7 else 22 if j==15 else 16
                for k in range(size):
                    val=(n>>(15-k))&1 if k<16 else 0
                    r.w(start+k,(r.nes[start+k]&~(1<<bit)) | val<<bit)
    if total>612:
        r.w(base+4,6)
        r.w(base+8,0xd0)
        span = 0x7da0+256*r.nes[0x7801]
        write_sram(r,span,bytes(96))
        for k in range(min(total,630)-612):
            for m in (0,1):
                r.w(span+k,r.nes[span+k] | grade(k+612,m) << (4*m))
                write_sram(r,span+18+36*m+2*k,(frames(612+k,m)+512).to_bytes(2,"big"))
    if total>630:
        r.w(base+4,7)
        r.w(base+8,0x30)
        r.w(base+9,0x0f)
        turn = 0x7d40+256*r.nes[0x7801]
        write_sram(r,turn,bytes(96))
        for k in range(min(total,648)-630):
            for m in (0,1):
                r.w(turn+k,r.nes[turn+k] | grade(k+630,m) << (4*m))
                write_sram(r,turn+18+36*m+2*k,(frames(630+k,m)+512).to_bytes(2,"big"))
    if total>648:
        r.w(base+4,8)
        r.w(base+8,0x70)
        triage=0x7d00+256*r.nes[0x7801]
        write_sram(r,triage,bytes(64))
        for k in range(min(total,666)-648):
            for m in (0,1):
                r.w(triage+k,r.nes[triage+k] | grade(k+648,m) << (4*m))
                triage_clock(r,m,k,frames(648+k,m)+512)
    if total>666:
        r.w(base+4,9)
        r.w(base+8,0xc8)
        sweep=0x7850+88*r.nes[0x7801]
        write_sram(r,sweep,bytes(88))
        for k in range(total-666):
            for m in (0,1):
                r.w(sweep+k,r.nes[sweep+k] | grade(k+666,m) << (4*m))
                sweep_clock(r,m,k,frames(666+k,m)+512)
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,"little"))
    return read_sram(r,0x6000,0x2000)


def walk(direction, image=None):
    r = picker(fixture(TOTAL) if image is None else image)
    step = 1 if direction == BTN_RIGHT else -1
    def tap(k):
        r.press(k,hold=1,gap=7)
    for mode in (0,1):
        if mode:
            r.press(BTN_START,gap=20)
        def glyph(i):
            return b'-DCBA\xf4\xff'[grade(i,mode)]
        seen = set()
        for group in range(TOTAL//18):
            if step < 0 and group == 1:
                tap(direction)
                tap(direction)
            tap(BTN_DOWN)
            for tier in range(3):
                tap(BTN_DOWN)
                for slot in range(6):
                    i = (18*group*step)%TOTAL + 6*((tier*step)%3) + (slot*step)%6
                    card = nt(r,NT0)
                    row = card[512:544]
                    assert r.nes[0x7815] == (i%252 if i<1008 else 252-(TOTAL-i)), (mode,i,r.ram(0x7813,4))
                    assert row[16:27:2] == bytes(glyph(i-i%6+j) for j in range(6)), (i,row)
                    assert f"#{i+1:02} (".encode()+bytes([glyph(i)])+b')' in card, (i,card[448:480])
                    assert f"PB {frames(i,mode)/60:06.2f}S".encode() in row, (mode,i,row)
                    seen.add(i)
                    tap(direction)
                tap(BTN_UP)
                tap(direction)
            tap(BTN_UP)
            tap(direction)
        if step > 0:
            tap(direction)
            tap(direction)
        assert r.nes[0x7813] == 0 and len(seen) == TOTAL
        print("PASS",TOTAL,"picker grades and clocks",mode,step)


if __name__ == "__main__":
    walk(BTN_RIGHT)
    walk(BTN_LEFT)
