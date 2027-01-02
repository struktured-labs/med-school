"""Cross-check journal writes and rollback in the assembled ROM."""
from pathlib import Path
import tempfile
from random import Random
from extended_sram import driver, HARNESS, write_sram, read_sram
from recovery import N, boot, block, private, record
code=HARNESS.split('  jsr sram_boot')[0]+'''
  lda #4
  jsr mmc1_set_bank
  jmp probe_loop
.segment "BANK4"
probe_loop:
  lda $7807
  beq probe_loop
  cmp #1
  bne @restart
  jsr v10_begin
  ldx #0
@edit:
  lda $0400,x
  sta exp_ui_ptr
  lda $0500,x
  sta exp_ui_ptr+1
  ldy $0600,x
  lda $0700,x
  jsr v10_store
  inx
  cpx $03FF
  bcc @edit
  jsr v10_publish
  jmp @end
@restart:
  jsr v10_boot
@end:
  lda #0
  rol
  sta $7808
  lda #0
  sta $7807
  jmp probe_loop
'''


def command(r, n):
    r.w(0x7807, n)
    for t in range(130):
        r.step()
        if not r.nes[0x7807]:
            return t+1
    raise AssertionError("driver hung")


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        r = driver(Path(tmp), code)
        r.step(0, 6)
        for side in (0, 1):
            rng = Random(912+side)
            b = bytearray(rng.randbytes(8192))
            for k, v in record(b, 1-side, 65534, [], rng.randbytes(2064)):b[k] = v
            for k, v in record(b, side, 65535, [], rng.randbytes(2064)):b[k] = v
            orig = b[:]
            for n in (1, 49, 74, 75):
                b = orig[:]
                write_sram(r, 0x6000, b)
                r.w(0x7801, side)
                r.w(0x7802, 255)
                r.w(0x7803, 255)
                r.w(0x7804, 10)
                edits = [(rng.randrange(N), rng.randrange(256)) for _ in range(n)]
                for j, (pos, v) in enumerate(edits):
                    y = rng.randrange(256)
                    addr = 0x6010+pos-y
                    for base, val in zip([0x400, 0x500, 0x600, 0x700], [addr&255, addr>>8, y, v]):
                        r.w(base+j, val)
                r.w(0x3ff, n)
                ticks = command(r, 1)
                actual = read_sram(r, 0x6000, 8192)
                if n <= 74:
                    for k, v in record(b, 1-side, 0, edits, private(b, side)):b[k] = v
                    for k in list(range(6144))+list(range(0x1850, 8192)):
                        assert actual[k] == b[k], (n, hex(0x6000+k), actual[k], b[k])
                    assert boot(actual) == boot(b)
                    r.w(0x6000+block(1-side), actual[block(1-side)]^1)
                else:
                    assert not r.nes[0x7808]
                    assert actual[16:3072] == orig[16:3072]
                recovered = command(r, 2)
                assert r.nes[0x7808] and r.nes[0x7806] == side
                assert read_sram(r, 0x6010, 3056) == orig[16:3072]
                print('PASS', side, n, ticks, recovered, flush = True)
