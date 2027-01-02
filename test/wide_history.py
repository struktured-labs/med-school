"""Check the cartridge's shared extension migration and every battery write."""
from random import Random

from file_pool import directory, load, publish, slot, WIDE
from pool_writes import boot, call, ram
from recovery import head, record, OK


def migrate(data):
    m = boot(data,11)
    assert not m.writes
    m[0x7813],m[0x7815] = 19,234
    call(m,'v10_promote')
    assert m[0x7805]==12 and m[0x7801]==1
    return m


def verify(side):
    rng = Random(486+side)
    b = bytearray(rng.randbytes(8192))
    for k,v in record(b,side^1,65534,[],rng.randbytes(2064)):
        b[k]=v
    for k,v in publish(b,load(b)):
        b[k]=v
    old = load(b)
    assert old[:2] == (side,65535)
    m = migrate(b)
    # A source in B needs one ordinary commit to anchor its private
    # extensions in A. A cut on either side must preserve all records.
    for j,(k,v) in enumerate(m.writes):
        b[k]=v
        assert load(b)[2:]==old[2:], (side,j,k)
    count = len(m.writes)
    assert b[head(1):head(1)+6]==WIDE
    assert b[0x1b00:0x1d00]+b[0x1e00:0x1f00]+b[0x1f80:]==bytes(896)
    assert load(b)==(1,side,*old[2:])
    m = boot(b,12)
    assert not m.writes
    print("PASS wide migration",side,count,flush=True)

    # Touch both ends of every new file, plus each old extension,
    # including two writes to one address. Test both target sides.
    new_files = [0x1b00+j*90 for j in range(5)]+[0x1e00,0x1e5a,0x1f80]
    edits = [0x10,0xbff,0x1900,0x1aff,0x1d00,0x1dff,0x1f00,0x1f7f,
             0x1dff,0x1fff] + [x+d for x in new_files for d in (0,89)]
    for target in (0,1):
        old = load(b)
        m[0x7813] = 0
        call(m,'sram_begin_save_bank')
        expected = b[:]
        for pos in edits:
            m[0xfd:0xff] = (0x6000+pos-7).to_bytes(2,'little')
            expected[pos] = (expected[pos]+1)%256
            call(m,'v10_store',expected[pos],7)
        call(m,'sram_commit_save_bank')
        new = load(ram(m))
        assert new[:2] == (target,old[1]+1)
        assert new[2]==expected[16:3072]
        assert ram(m)[0x1900:]==expected[0x1900:]
        for j,(k,v) in enumerate(m.writes):
            b[k]=v
            live = b[head(target)+12:head(target)+16]==OK and b[head(target)+6:head(target)+8]==new[1].to_bytes(2,"little")
            assert load(b)==(new if live else old), (j,k)
        count+=len(m.writes)
        assert load(b)==new
        m = boot(b,12)
        assert not m.writes

        # A corrupted newest directory forces journal rollback. Check
        # the reserved file bytes too, including unchanged padding.
        damaged = b[:]
        damaged[directory(target)+58] ^= 1
        repaired = ram(boot(damaged,12))
        assert load(repaired)==old
        for pos in edits:
            expected[pos] = (expected[pos]-1)%256
        assert repaired[0x1900:]==expected[0x1900:]

        # Repair a whole shared stripe and a separate mapped file.
        for start in range(0x1900,8192,192):
            damaged = b[:]
            end = min(start+192,8192)
            damaged[start:end] = rng.randbytes(end-start)
            p = slot(damaged[directory(target)])
            damaged[p:p+90] = rng.randbytes(90)
            repaired = ram(boot(damaged,12))
            assert repaired[0x1900:]==b[0x1900:]
            assert repaired[p:p+90]==b[p:p+90]
            assert load(repaired)==new

    # No partial update escapes if the undo log fills.
    m[0x7813] = 0
    call(m,'sram_begin_save_bank')
    m[0xfd:0xff] = (0x7900).to_bytes(2,'little')
    for i in range(80):
        call(m,'v10_store',255,i)
    call(m,'sram_commit_save_bank')
    assert ram(m)[0x1900:]==b[0x1900:] and load(ram(m))==new
    print('PASS wide cartridge writes',side,count,flush=True)


if __name__=='__main__':
    verify(0)
    verify(1)
