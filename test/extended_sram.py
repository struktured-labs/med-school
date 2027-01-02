"""Exercise the actual slot driver across promotion, power loss and CRC fallback."""
from binascii import crc_hqx
from pathlib import Path
import subprocess
import tempfile

from emu import Rom
from mmc1_sram import SLOT_A, SLOT_B, SLOT_SIZE, read_sram, write_sram

# A test reset vector calls the shipping driver. Stop before committing so
# the host can simulate a power cut and fill the extension with records.
HARNESS = """
  lda #4
  jsr mmc1_set_bank
  jmp extension_boot

.segment "BANK4"
extension_boot:
  ; The shipping trampoline restores the caller's bank. Call it
  ; from bank 4 to keep the reset stub within fixed-bank space.
  jsr sram_boot
extension_loop:
  lda #0
  sta $7807
@wait:
  lda $7807
  beq @wait
  cmp #10
  bne :+
  jsr review_read_after
  jmp extension_loop
:
  cmp #4
  beq @store
  cmp #5
  beq @load
  cmp #3
  beq @commit
  jsr sram_begin_save
  lda $7807
  cmp #13
  bne :+
  jsr sram_sweep_target
  jmp extension_loop
:
  cmp #12
  bne :+
  jsr sram_triage_target
  jmp extension_loop
:
  cmp #11
  bne :+
  jsr sram_turn_target
  jmp extension_loop
:
  cmp #9
  bne :+
  jsr sram_span_target
  jmp extension_loop
:
  cmp #8
  bne :+
  jsr sram_flip_target
  jmp extension_loop
:
  cmp #7
  bne :+
  jsr sram_compact_target
  jmp extension_loop
:
  cmp #6
  bne :+
  jsr sram_more_target
  jmp extension_loop
:
  cmp #2
  bne extension_loop
  jsr sram_extend_target
  jmp extension_loop
@store:
  ldx $7806
  jsr review_encode
  jmp extension_loop
@load:
  ldx $7806
  jsr review_decode
  jmp extension_loop
@commit:
  jsr sram_commit_save
  jmp extension_loop
"""
SLOTS = SLOT_A, SLOT_B
EXT = 0x7900, 0x7b00


def driver_startup(source, stub):
    """Replace the first VBlank wait with an equal-size test entry.

    The real reset path sets the stack, disables interrupts and initializes
    MMC1. The headless drivers never enable rendering or return to reset.
    Keep the production fixed-bank routines at their original addresses.
    """
    wait = "  bit PPUSTATUS\n@v1: bit PPUSTATUS\n  bpl @v1"
    assert source.count(wait) == 1
    entry = 'driver_entry:\n' + stub + '\n.assert *-driver_entry = 8, error, "driver entry size"'
    return source.replace(wait, entry)


def driver(tmp, harness=HARNESS):
    stub, body = harness.split('.segment', 1)
    src = driver_startup(Path("src/main.s").read_text(), stub)
    (tmp/"driver.s").write_text(src+'.segment'+body)
    subprocess.run(["ca65","-g","-I","src","-I",".","-D","PASTEL=0","-D","AUDIO=1",
                    tmp/"driver.s","-o",tmp/"driver.o"],check=True)
    subprocess.run(["ld65","-C","src/mmc1.cfg",tmp/"driver.o","build/audio.o",
                    "-o",tmp/"driver.nes","-Ln",tmp/"driver.labels"],check=True)
    return Rom(str(tmp/"driver.nes"), str(tmp/"driver.labels"))


def command(r, n):
    r.w(0x7807,n)
    for _ in range(12):
        r.step()
        if r.nes[0x7807] == 0:
            return
    raise AssertionError(("driver hung", n))


def image(gen, body, extension=b"", version=None):
    data = body + extension
    header = (b"MSAV" + bytes([version or {0:1,512:2,640:3}[len(extension)], 0]) +
              gen.to_bytes(2,"little") + len(data).to_bytes(2,"little"))
    return header + crc_hqx(header+data, 65535).to_bytes(2,"little") + b"OK!\0" + body


def boot(r, active, status):
    r.nes.reset()
    r.step(0,25)
    assert r.ram(0x7800,2) == [status,active], (r.ram(0x7800,2),status,active)
    assert r.ram(0x780a,2) == [0,SLOTS[active]>>8]


def exercise(r, a):
    b = 1-a
    body = bytes((i*17+i//256)&255 for i in range(SLOT_SIZE-16))
    old = image(65535,body)
    write_sram(r,SLOTS[a],old)
    write_sram(r,SLOTS[b],image(65534,body[::-1]))
    write_sram(r,EXT[0],b'\x55'*1024)
    boot(r,a,0x83)
    for attempt in range(2):
        command(r,2)
        assert read_sram(r,EXT[b],512) == bytes(512)
        assert read_sram(r,EXT[a],512) == b'\x55'*512
        assert read_sram(r,SLOTS[a],SLOT_SIZE) == old
        assert read_sram(r,SLOTS[b]+12,4) == bytes(4)
        blob = bytes((i*31+i//256)&255 for i in range(512))
        write_sram(r,EXT[b],blob)
        if not attempt:
            boot(r,a,0x80 | (1<<a))
    command(r,3)
    migrated = image(0,body,blob)
    assert read_sram(r,SLOTS[b],SLOT_SIZE) == migrated
    assert read_sram(r,SLOTS[a],SLOT_SIZE) == old
    boot(r,b,0x83)
    for offset in (0,255,256,511):
        r.w(EXT[b]+offset,blob[offset]^1)
        boot(r,a,0x80 | (1<<a))
        r.w(EXT[b]+offset,blob[offset])
    boot(r,b,0x83)
    # An ordinary save must clone both pages even without requesting extension access.
    command(r,1)
    assert read_sram(r,EXT[a],512) == blob
    r.w(SLOTS[a]+16,71)
    command(r,3)
    assert read_sram(r,SLOTS[a],SLOT_SIZE) == image(1,b'G'+body[1:],blob)
    boot(r,a,0x83)
    r.w(EXT[a]+511,blob[511]^1)
    boot(r,b,0x80 | (1<<b))
    assert read_sram(r,SLOTS[b],SLOT_SIZE) == migrated
    assert read_sram(r,EXT[b],512) == blob
    print("PASS promotion from slot",a,"power cut, generation wrap, CRC and fallback")


def more(r, a, version):
    b = 1-a
    body = bytes((i*17+i//256)&255 for i in range(SLOT_SIZE-16))
    ext = bytes((i*33+i//256)&255 for i in range(512)) if version==2 else b""
    old = image(65535,body,ext)
    write_sram(r,SLOTS[a],old)
    write_sram(r,EXT[a],ext)
    write_sram(r,0x7f00,b'X'*256)
    new = 0x7f00+128*b
    other = 0x7f00+128*a
    private = bytes(range(128))
    for attempt in range(2):
        boot(r,a,0x80 | (1<<a))
        command(r,6)
        assert read_sram(r,SLOTS[b]+12,4)==bytes(4)
        assert read_sram(r,new,128)==bytes(128)
        assert read_sram(r,other,128)==b'X'*128
        assert read_sram(r,EXT[b],512)==(ext or bytes(512))
        write_sram(r,new,private)
        assert read_sram(r,SLOTS[a],SLOT_SIZE)==old
    command(r,3)
    full = (ext or bytes(512))+private
    assert read_sram(r,SLOTS[b],SLOT_SIZE)==image(0,body,full)
    boot(r,b,0x83)
    for off in (0,63,64,127):
        r.w(new+off,private[off]^1)
        boot(r,a,0x80 | (1<<a))
        r.w(new+off,private[off])
    boot(r,b,0x83)
    command(r,2)
    assert read_sram(r,other,128)==private
    r.w(other+127,17)
    command(r,3)
    boot(r,a,0x83)
    assert read_sram(r,SLOTS[a],SLOT_SIZE)==image(1,body,full[:-1]+bytes([17]))
    assert read_sram(r,new,128)==private
    print("PASS v3 promotion, interruption, wrap, corruption, inactive copy",a,version)


def compact(r,a,version):
    b = 1-a
    data = bytearray((29*i+i//256)&255 for i in range(SLOT_SIZE-16))
    # Every valid grade, the old clear with no grade, and unsolved.
    # Put unrelated records in each upper nibble.
    expected = data.copy()
    for mode in (0,1):
        for i in range(252):
            pos = 0xb0+0x900*mode+i
            mark = (i+3*mode)%8
            keep = ((i//8+i)%16)<<3
            data[pos] = keep | ((128+mark%7) if mark else 0)
            expected[pos] = keep | mark
    ext = bytes((i*13+i//256)&255 for i in range((0,512,640)[version-1]))
    original = image(65535,data,ext)
    write_sram(r,SLOTS[a],original)
    write_sram(r,EXT[a],ext[:512])
    head = 0x7f00+128*a
    other = 0x7f00+128*b
    write_sram(r,head,ext[512:])
    write_sram(r,other,b'X'*128)
    tail = ext[:602].ljust(640,b'\0')
    for _ in range(2):
        boot(r,a,0x80|(1<<a))
        command(r,7)
        assert read_sram(r,SLOTS[a],SLOT_SIZE)==original
        assert read_sram(r,SLOTS[b]+12,4)==bytes(4)
        assert read_sram(r,SLOTS[b]+16,len(data))==expected
        assert read_sram(r,EXT[b],512)==tail[:512]
        assert read_sram(r,other,128)==tail[512:]
    command(r,3)
    assert read_sram(r,SLOTS[b],SLOT_SIZE)==image(0,expected,tail,4)
    boot(r,b,0x83)
    for offset in (0xc0,0x9c0):
        cell = SLOTS[b]+offset+223
        r.w(cell,r.nes[cell]^128)
        boot(r,a,0x80|(1<<a))
        r.w(cell,r.nes[cell]^128)
    boot(r,b,0x83)
    command(r,7)
    command(r,3)
    boot(r,a,0x83)
    assert read_sram(r,SLOTS[a],SLOT_SIZE)==image(1,expected,tail,4)
    print('PASS compact migration and interruption',a,version)


def flip_migration(r, a, total):
    """Compare all stored bytes with a separately encoded 612-case fixture."""
    from catalog import fixture, flip_cells
    b = 1-a
    battery = fixture(total)
    s = battery[0x1801]

    def part(offset, n):
        return battery[offset+n*s:offset+n*(1+s)]

    version = {450:1,552:2,576:3,594:4}[total]
    data = part(0,3072)
    extension = part(0x1900,512) if version>=2 else b""
    more = part(0x1f00,128) if version>=3 else b""
    old = image(65535,data[16:],extension+more,version)
    write_sram(r,SLOTS[a],old)
    write_sram(r,EXT[a],extension)
    write_sram(r,0x7f00+a*128,more)
    expected = bytearray(data+extension.ljust(512,b'\0')+more.ljust(128,b'\0'))
    for mode in (0,1):
        page = 0x900*mode
        for k in range(252 if version<4 else 0):
            expected[page+0xc0+k] &= 127
        for index in range(18):
            pos,bit = flip_cells(mode,index)
            size = 18 if index in (0,1,2,3,8,9,16,17) else 24 if index==7 else 22 if index==15 else 16
            for j in range(size):
                expected[pos+j] &= ~(1<<bit)
        start=3584+108+mode*8
        expected[0x78+4*mode:0x7c+4*mode] = expected[start:start+4]
        ticks=int.from_bytes(expected[start+4:start+6],"big")
        for k in range(16):
            pos=page+0xc0+224+k
            expected[pos]=(expected[pos]&127)|(((ticks>>(15-k))&1)<<7)
        pos=3710 if mode else 3582
        expected[pos:pos+2]=expected[start+6:start+8]
    expected[3692:3710]=bytes(18)
    for _ in range(2):
        boot(r,a,0x80|(1<<a))
        command(r,8)
        assert read_sram(r,SLOTS[a],3072)==old
        assert read_sram(r,SLOTS[b]+12,4)==bytes(4)
        assert read_sram(r,SLOTS[b]+16,3056)==expected[16:3072]
        assert read_sram(r,EXT[b],512)==expected[3072:3584]
        assert read_sram(r,0x7f00+128*b,128)==expected[3584:]
    command(r,3)
    boot(r,b,0x83)
    assert read_sram(r,SLOTS[b],3072)==image(0,expected[16:3072],expected[3072:],5)
    r.w(SLOTS[b]+0x78,r.nes[SLOTS[b]+0x78]^1)
    boot(r,a,0x80|(1<<a))
    print('PASS interrupted upgrade to v5 and CRC fallback',a,version)


def tail_migration(r, a, total, target):
    """Interrupt promotion from every earlier layout on each physical side."""
    from catalog import fixture
    addr = {6:0x7da0,7:0x7d40,8:0x7d00,9:0x7850}[target]
    stride = 88 if target == 9 else 256
    size = 88 if target == 9 else 64 if target == 8 else 96
    b = 1-a
    profile = fixture(total)
    side = profile[0x1801]
    slot = profile[3072*side:3072*(side+1)]
    version = slot[4]
    ext = profile[0x1900+512*side:0x1b00+512*side] if version >= 2 else b""
    more = profile[0x1f00+128*side:0x1f80+128*side] if version >= 3 else b""
    span = profile[0x1da0+256*side:0x1e00+256*side] if version == 6 else b""
    if version == 8:
        span = profile[0x1d00+256*side:0x1e00+256*side]
    if version == 7:
        span = profile[0x1d40+256*side:0x1e00+256*side]
    write_sram(r,0x7e00-len(span)+256*a,span)
    old = image(65535, slot[16:], ext+more+span, version)
    write_sram(r,SLOTS[a],old)
    write_sram(r,EXT[a],ext)
    write_sram(r,0x7f00+128*a,more)
    for i in (0,1):
        write_sram(r,addr+stride*i,b"\xa5"*size)
    for _ in range(2):
        boot(r,a,0x80|(1<<a))
        command(r,{6:9,7:11,8:12,9:13}[target])
        assert read_sram(r,SLOTS[a],3072) == old
        assert read_sram(r,SLOTS[b]+12,4) == bytes(4)
        assert read_sram(r,addr+stride*a,size) == b"\xa5"*size
        assert read_sram(r,addr+stride*b,size) == bytes(size)
    new = bytes(range(size))
    write_sram(r,addr+stride*b,new)
    command(r,3)
    boot(r,b,0x83)
    assert r.nes[SLOTS[b]+4] == target
    if version == target-1:
        assert read_sram(r,SLOTS[b],3072) == image(0,slot[16:],ext+more+(span+new if target == 9 else new+span),target)
        assert read_sram(r,EXT[b],512) == ext
        assert read_sram(r,0x7f00+128*b,128) == more
    if span:
        assert read_sram(r,0x7e00-len(span)+256*b,len(span)) == span
    for k in (0,17,18,38,53,54,size-2,size-1):
        r.w(addr+stride*b+k,k^1)
        boot(r,a,0x80|(1<<a))
        r.w(addr+stride*b+k,k)
    boot(r,b,0x83)
    command(r,1)
    assert read_sram(r,addr+stride*a,size) == new
    command(r,3)
    boot(r,a,0x83)
    print(f"PASS v{target} interruption, fallback and clone",a,version)


def review(r):
    # Every color of every link type, including partners at both page
    # edges, adjacent to other links and across packed byte boundaries.
    r.step(0,25)
    protected = bytes((i*37+i//256)&255 for i in range(1536))
    write_sram(r,EXT[0],protected[:1024])
    write_sram(r,0x7f00,protected[-256:])
    for k in (0,1):
        write_sram(r,0x7d00+256*k,protected[:256])
    boards = {}
    for i in range(13):
        cells = []
        for row in range(8):
            a,b,c = (1+(row+i+j)%3 for j in range(3))
            cells.extend([32+a,64+c,48+a,0,4+b,c,64+a,48+b,
                          16+b,4+c,a,64+b,48+c,0,4+a,b])
        cells[3] = i//4
        cells[13] = i%4
        slot = i//2 | ((i%2)<<7)
        if not i%2 and i >= 8:
            # Locks five to seven replace the preceding AFTER image.
            # Recover horizontal, vertical and clipped placements.
            offset = (8,14,3)[i//2-4]
            # Start with no unrelated links at the overwritten cells.
            cells = [0]*128
            cells[123] = 1+i//2%3
            boards[0x80+i//2-1] = bytes(cells)
            r.w(0xBF+i//2,1+offset%8)
            r.w(0xC7+i//2,1+offset//8)
            if i == 8:
                cells[8:10] = [65,51]
            elif i == 10:
                cells[6],cells[14] = 34,19
            else:
                cells[3] = 2
        boards[slot] = bytes(cells)
        write_sram(r,0x400,boards[slot])
        r.w(0x7806,slot)
        command(r,4)
        command(r,5)
        assert read_sram(r,0x700,128) == boards[slot]
    r.w(0x7817,7)
    write_sram(r,0x400,bytes(128))
    for slot, expected in boards.items():
        write_sram(r,0x700,b'\xff'*128)
        r.w(0x7806,slot)
        if slot >= 128:
            r.w(0xAE,slot-127)
            command(r,10)
        else:
            command(r,5)
        assert read_sram(r,0x700,128) == expected, slot
    assert read_sram(r,EXT[0],1024) == protected[:1024]
    assert read_sram(r,0x7f00,256) == protected[-256:]
    for k in (0,1):
        assert read_sram(r,0x7d00+256*k,256) == protected[:256]
    print("PASS 13 review boards, all colors and links, protected extensions")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        review(driver(Path(folder)))
        for side in range(2):
            exercise(driver(Path(folder)),side)
            for total in (450,552,576,594,612):
                tail_migration(driver(Path(folder)),side,total,6)
            for total in (450,552,576,594,612,630):
                tail_migration(driver(Path(folder)),side,total,7)
            for total in (450,552,576,594,612,630,648):
                tail_migration(driver(Path(folder)),side,total,8)
            for total in (450,552,576,594,612,630,648,666):
                tail_migration(driver(Path(folder)),side,total,9)
            for total in (450,552,576,594):
                flip_migration(driver(Path(folder)),side,total)
            for version in (1,2,3):
                compact(driver(Path(folder)),side,version)
            for version in (1,2):
                more(driver(Path(folder)),side,version)
