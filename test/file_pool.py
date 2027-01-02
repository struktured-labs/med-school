"""Power cuts and corruption in the 10.1 case file pool. Synthetic RAM only."""
from functools import reduce
from operator import xor
from random import Random
from struct import pack, unpack_from

from recovery import (BASE, EXTRA, META, N, OK, STRIPE, block, candidate,
                      crc, head, parts, private, record, seal, store, undo, wal)

SIZE = 90
FILES = 19
PREFIX = b'MSAV\x0a\x01'


def slot(n):
    return block(n // 10) + SIZE*(n % 10)


def directory(i):
    return block(i) + 900


WIDE_FILES = (0x1b00,0x1b5a,0x1bb4,0x1c0e,0x1c68,0x1e00,0x1e5a,0x1f80)


def file_address(r, j):
    if j >= FILES:
        assert r.nes[0x7805]==12
        return 0x6000+WIDE_FILES[j-FILES]
    side = r.nes[0x7801]
    if r.nes[0x7805] == 10:
        assert j < 12
        return 0x6000 + block(side) + SIZE*j
    assert r.nes[0x7805] in (11,12)
    physical = r.nes[0x6000+directory(side)+j]
    assert physical < 20
    return 0x6000 + slot(physical)


def xor_files(files):
    bits = 0
    for f in files:
        bits ^= int.from_bytes(f, 'little')
    return bits.to_bytes(SIZE, 'little')


def extract(b, order):
    return [b[slot(n):slot(n)+SIZE] for n in order[:FILES]]


def prefix(gen):
    return PREFIX+pack('<HH', gen, N+984+180+META)


def read_pool(b, i, prior):
    h = b[head(i):head(i)+16]
    gen = unpack_from('<H', h, 6)[0]
    data = b[BASE:BASE+N]
    if prior:
        for k, v in undo(b, i^1):
            data[k-BASE] = v
    ext = private(b, i)[:984]
    p = directory(i)
    meta = b[p:p+180+META]
    check = meta[180:]
    actual = seal(data)
    wrong = [j for j in range(16) if actual[192+2*j:194+2*j] != check[192+2*j:194+2*j]]
    if len(wrong) == 1:
        start = STRIPE*wrong[0]
        for k, (v, w) in enumerate(zip(actual[:192], check)):
            if k+start < N:
                data[k+start] ^= v ^ w
    if seal(data) != check or prefix(gen)+crc(h[:10]+data+ext+meta)+OK != h:
        return
    return logical(gen, data, ext, meta, b)


def logical(gen, data, ext, meta, b):
    order = meta[:20]
    if sorted(order) != list(range(20)):
        return
    files = extract(b, order)
    wrong = [j for j, f in enumerate(files) if crc(f) != meta[20+2*j:22+2*j]]
    if len(wrong) == 1:
        j = wrong[0]
        files[j] = xor_files([meta[90:180], *files[:j], *files[j+1:]])
    if xor_files(files) != meta[90:180] or b''.join(map(crc, files)) != meta[20:58]:
        return
    return gen, data, ext+b''.join(files)


WIDE = PREFIX[:5]+b'\2'
HIGH = 0x1900


def wide_seal(data, high):
    stripes = [chunk[j:j+STRIPE] for chunk in (data, high)
               for j in range(0,len(chunk),STRIPE)]
    parity = reduce(xor,(int.from_bytes(s,'little') for s in stripes))
    checks = b''.join(map(crc,stripes))
    return parity.to_bytes(STRIPE,'little')+checks


def read_wide(b,i,prior):
    h = b[head(i):head(i)+16]
    gen = unpack_from('<H', h, 6)[0]
    data = bytearray(b[BASE:BASE+N])
    high = bytearray(b[HIGH:8192])
    if prior:
        w = wal(1-i)
        if b[w] > 74:
            return
        for j in reversed(range(b[w])):
            pos, v = unpack_from('<HB', b, w+2+j*3)
            if pos < N:
                data[pos] = v
            elif HIGH <= BASE+pos < 8192:
                high[pos+BASE-HIGH] = v
    p = directory(i)
    meta = b[p:p+180+META]
    check = meta[180:]+meta[58:78]
    actual = wide_seal(data,high)
    wrong = [j for j in range(26) if actual[192+2*j:194+2*j] != check[192+2*j:194+2*j]]
    if len(wrong)==1:
        j = wrong[0]
        chunk,start = (data,j*192) if j<16 else (high,(j-16)*192)
        for k,(v,w) in enumerate(zip(actual[:192],check)):
            if start+k < len(chunk):
                chunk[start+k] ^= v^w
    sweep = b[0x1850+88*i:0x18a8+88*i]
    expected = WIDE+pack('<HH',gen,N+1792+88+404)
    if (wide_seal(data,high)!=check or
            expected+crc(expected+data+high+sweep+meta)+OK != h):
        return
    ext = high[:512]+high[1536:1664]+high[1024:1280]+sweep
    return logical(gen,data,ext,meta,b)


def load(b):
    g0, g1 = (unpack_from('<H', b, head(i)+6)[0] for i in range(2))
    first = int(0 < ((g1-g0)&65535) < 32768)
    for i in (first, first^1):
        if b[head(i)+12:head(i)+16] != OK:
            continue
        read = {PREFIX: read_pool, WIDE: read_wide}.get(bytes(b[head(i):head(i)+6]), candidate)
        for prior in (False, True):
            found = read(b, i, prior)
            if found is not None:
                return (i, *found)
    raise AssertionError('no intact generation')


def publish(b, old, edits=(), change=None):
    side, gen, _, ext = old
    i = side^1
    yield from store(head(i)+12, bytes(4))
    yield wal(i), 0
    for p, n in list(parts(i))[:-1]:
        yield from store(p, ext[:n])
        ext = ext[n:]
    if len(ext) == EXTRA:
        assert change is None
        order = [(side*10+k)%20 for k in range(20)]
        for j in range(10, FILES):
            yield from store(slot(order[j]), ext[j*SIZE:(j+1)*SIZE].ljust(SIZE, b'\0'))
    else:
        order = b[directory(side):directory(side)+20]
        if change:
            j, f = change
            order[j], order[-1] = order[-1], order[j]
            yield from store(slot(order[j]), f)
    for j, (pos, new) in enumerate(edits):
        yield from store(wal(i)+2+j*3, pack('<HB', pos, b[BASE+pos]))
        yield wal(i), j+1
        yield BASE+pos, new
    files = extract(b, order)
    data = b[BASE:BASE+N]
    meta = (bytes(order)+b''.join(map(crc, files))).ljust(SIZE,b'\0')+xor_files(files)+seal(data)
    yield from store(directory(i), meta)
    h = prefix((gen+1)&65535)
    yield from store(head(i), h+crc(h+data+private(b,i)[:984]+meta)+OK)


def verify(side):
    rng = Random(900+side)
    b = bytearray(rng.randbytes(8192))
    for k, v in record(b, side, 65535, [], rng.randbytes(2064)):
        b[k] = v
    old = load(b)
    for j in [None, 12, 0, 18, *range(FILES)]:
        ext = bytearray(old[3])
        data = old[2][:]
        edits, change = [], None
        if j is None:
            ext.extend(bytes(7*SIZE))
        else:
            change = j, rng.randbytes(SIZE)
            ext[984+SIZE*j:984+SIZE*(j+1)] = change[1]
            edits = [(0, 5), (0, 7), (1024, j), (N-1, j)]
            for x, y in edits:
                data[x] = y
        new = (old[0]^1, (old[1]+1)&65535, data, ext)
        for k, v in publish(b, old, edits, change):
            b[k] = v
            if new[1] <= 2:
                assert load(b) == (new if b[head(new[0])+12:head(new[0])+16] == OK else old), (j,k)
        assert load(b) == new
        if new[1] in (0, 2):
            for pos in range(8192):
                b[pos] ^= 0x55
                assert load(b) in (new, old), (pos, j)
                b[pos] ^= 0x55
        for n in range(20):
            damaged = b[:]
            damaged[slot(n):slot(n)+SIZE] = rng.randbytes(SIZE)
            assert load(damaged) == new
        old = new
    print('PASS pool migration, resets, corruption and rotation from', side)


if __name__ == '__main__':
    verify(0)
    verify(1)


def wide_fixture(image, new_files):
    # Assemble both generations independently of the ROM. Reserve
    # unused bytes as zero and retain the old directory permutation.
    b = bytearray(image)
    side,gen,data,ext = load(b)
    b[HIGH:] = bytes(1792)
    b[0x1900:0x1b00] = ext[:512]
    b[0x1f00:0x1f80] = ext[512:640]
    b[0x1d00:0x1e00] = ext[640:896]
    sweep = ext[896:984]
    b[0x1850:HIGH] = sweep*2
    for j,f in enumerate(new_files):
        assert len(f)==90
        k = WIDE_FILES[j]
        b[k:k+90] = f
    p = directory(side)
    meta = b[p:p+180+META]
    checks = wide_seal(data,b[HIGH:])
    meta[180:] = checks[:META]
    meta[58:78] = checks[META:]
    for i in (0,1):
        p = directory(i)
        b[p:p+len(meta)] = meta
        h = WIDE+pack('<HH',(gen+i+1)&65535,N+1792+88+404)
        b[head(i):head(i)+16] = h+crc(h+data+b[HIGH:]+sweep+meta)+OK
    assert load(b)[2:]==(data,ext)
    return b
