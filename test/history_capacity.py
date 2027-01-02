"""Test the reserved puzzle slots without inventing playable cases.

A test-only reset vector drives the assembled game routines. Stamp unique
thresholds into the fixture and compare the physical SRAM after every write.
"""
from pathlib import Path
import subprocess
import tempfile

from emu import Rom
from catalog import anchor_cells, cross_cells
from mmc1_sram import read_sram, write_sram

HARNESS = """
.segment "CODE"
capacity_reset:
  sei
  cld
  ldx #$ff
  txs
  jsr mmc1_init
  lda #2
  jsr mmc1_set_bank
  jmp capacity_loop

.segment "BANK2"
capacity_loop:
  lda #PUZ_FIELD
  sta exp_puz_cat
  lda #$80
  sta sram_status
  lda #0
  sta $7fff
@wait:
  lda $7fff
  beq @wait
  cmp #1
  beq @clock
  lda $7ffe
  sta sram_slot_ptr+1
  sta sram_target_ptr+1
  ldy exp_puz_idx
  jsr split_save_time
  ldy exp_puz_idx
  jsr packed_target
  lda #14
  jsr packed_put
  ldy exp_puz_idx
  jsr puz_grade_at_y
  sta $7ffd
  jsr puz_read_best
  jmp capacity_loop
@clock:
  ldy #3
  ldx #FIELD_TIME_VECTOR
  jsr bank_call_y
  jmp capacity_loop
"""


def fixture(tmp):
    # Reuse the lesson-length table in this test-only cartridge. No
    # lesson loads here. Keep the driver within those 85 bytes so the
    # production storage routines retain their original addresses.
    main = Path("src/main.s").read_text().replace(".word nmi, reset, irq",
                                                  ".word nmi, capacity_reset, irq")
    field = Path("src/field_data.inc").read_text()
    table = 'field_times:\n  .repeat 630, i\n    .word 101+i, 601+i\n  .endrepeat\n'
    field = field[:field.index("field_times:")] + table + field[field.index('.segment',field.index("field_times:")):]
    source = main.replace('.include "field_data.inc"',field)
    reset, loop = HARNESS.split('.segment "BANK2"')
    boards = Path("src/lesson_boards.inc").read_text()
    start = boards.index(".repeat TRN_LESSONS, number")
    end = boards.index(".endrepeat", start) + len(".endrepeat")
    boards = (boards[:start] + loop +
              ".res TRN_LESSONS-(*-trn_length), 0\n" + boards[end:])
    training = Path("src/training.inc").read_text().replace('.include "lesson_boards.inc"', boards)
    source = source.replace('.include "training.inc"', training)
    (tmp/"test.s").write_text(source+reset)
    subprocess.run(["ca65","-g","-I","src","-I",".","-D","PASTEL=0","-D","AUDIO=1",
                    tmp/"test.s","-o",tmp/"test.o"],check=True)
    subprocess.run(["ld65","-C","src/mmc1.cfg",tmp/"test.o","build/audio.o",
                    "-o",tmp/"test.nes","-Ln",tmp/"test.labels"],check=True)
    r = Rom(str(tmp/"test.nes"),str(tmp/"test.labels"))
    r.step(0,4)
    return r


def invoke(r, command, index, mode, expected):
    r.w(0x7813,16+index//252)
    r.w(0x7815,index%252 if index<504 else index-378)
    r.w(0xC6,mode*9)
    r.w(0x7fff,command)
    r.step()
    assert not r.nes[0x7fff]
    actual = int.from_bytes(r.ram(0x784e,2),"little")
    assert actual == expected, (index+253,mode,expected,actual)


def history(r):
    # An arbitrary prior payload catches changes to any adjacent bit.
    original = bytearray((i*37+51)%256 for i in range(0x1800))
    write_sram(r,0x6000,original)
    for slot in (0,0xc00):
        r.w(0x7ffe,0x60+slot//256)
        for mode in (0,1):
            for j in range(126):
                elapsed = 59999-473*j-11*mode
                write_sram(r,r.L["gframe"],elapsed.to_bytes(2,"little"))
                invoke(r,2,72+j,mode,elapsed)
                assert r.nes[0x7ffd] == 0x86
                grade = slot+(mode*0x400+0x3d4+j-72 if j>=72 else mode*0x900+0xc0+180+j)
                if j>=108:
                    value = (14<<16) | (elapsed+512)
                    for a,mask,n,shift in cross_cells(mode,j-108):
                        original[slot+a] = (original[slot+a]&~mask) | ((value>>shift)<<n & mask)
                    assert read_sram(r,0x6000,len(original)) == original, (slot,mode,j)
                    continue
                if j>=90:
                    grade = slot+0xabc+18*mode+j-90
                original[grade] = (original[grade]&0x87) | 0x70
                addr = slot+mode*0x400+(0x80 if j<16 else 0x180 if j<64 else 0x280)+4*j
                if j>=90:
                    for a,mask,n,shift in anchor_cells(mode,j-90):
                        original[slot+a] = (original[slot+a]&~mask) | (((elapsed+512)>>shift)<<n & mask)
                elif j>=85:
                    pairs = (0x40e,0x410,0x412,0x417,0x419,0x41b,0x41d,0x5bc,0x5be,0x7fc)
                    addr = slot+pairs[mode*5+j-85]
                    original[addr:addr+2] = (elapsed+512).to_bytes(2,"big")
                else:
                    for k,shift in enumerate((12,8,4,0)):
                        n = (elapsed+512)>>shift & 15
                        original[addr+k] = (original[addr+k]&15) | n<<4
                assert read_sram(r,0x6000,len(original)) == original, (slot,mode,j)
    print("PASS 504 clock and grade writes across both slots and both profiles")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as folder:
        r = fixture(Path(folder))
        history(r)
        for mode in (0,1):
            for index in range(630):
                invoke(r,1,index,mode,101+index+500*mode)
        print("PASS 1260 expansion thresholds through case 882")
