"""Check promotion with both physical layouts of every legacy save."""
from pathlib import Path
import tempfile
from extended_sram import driver, HARNESS, write_sram, read_sram
from recovery import OK, boot, head, parts, private
from catalog import fixture
from still import picker, nt, NT0
from mmc1_sram import slot_crc_python

code=HARNESS.split('  lda #4')[0]+'''
  lda #4
  jsr mmc1_set_bank
  jmp probe_loop
.segment "BANK4"
probe_loop:
  lda $7807
  beq probe_loop
  jsr v10_promote
  lda #0
  sta $7807
  jmp probe_loop
'''


def relocate(image, dest):
    b = bytearray(image)
    origin = b[0x1801]
    if origin != dest:
        for (x, n), (y, _) in zip([(head(origin), 3072), *parts(origin)], [(head(dest), 3072), *parts(dest)]):
            if n == 1080:
                continue
            b[y:y+n] = b[x:x+n]
        b[head(origin)+12] = 0
    return b


def migrate(tmp, total, origin):
    r = driver(tmp, code)
    old = relocate(fixture(total), origin)
    write_sram(r, 0x6000, old)
    r.step(0, 20)
    assert r.nes[0x7801] == origin
    r.w(0x7807, 1)
    for tick in range(52):
        r.step()
        raw = read_sram(r, 0x6000, 8192)
        if r.nes[0x7807] == 0:
            break
        if not any(raw[v:v+4] == OK and int.from_bytes(raw[v-2:v], "little") == slot_crc_python(r, 0x6000+v-12) for v in (12, 3084)):
            raise AssertionError((total, origin, tick))
    else:raise AssertionError('conversion hung')
    active, gen, body, ext = boot(raw)
    assert active == 1 and not any(ext[-1080:])
    assert body == raw[16:3072] and raw[4] == 9
    assert private(raw, 0)[:984] == ext[:984]
    assert slot_crc_python(r, 0x6000) == int.from_bytes(raw[10:12], "little")
    if total == 684:
        assert body == old[head(origin)+16:head(origin)+3072]
        assert private(old, origin)[:984] == ext[:984]
    cold = picker(raw)
    assert cold.nes[0x7805] == 10
    assert f"{total}/846".encode() in nt(cold, NT0)
    print('PASS', total, origin, tick+1, flush = True)

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        for total in (684, 666, 450, 552, 576, 594, 612, 630, 648):
            for side in (0, 1):
                migrate(Path(d), total, side)
