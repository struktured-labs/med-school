"""Reference model for the version 10 battery layout. Two 1528-byte generation records in the former B payload.
Nothing here writes a real cartridge save. All addresses are offsets into an
8192-byte bytearray. Keep the v9 A payload at $6010-$6BFF. Only this payload
is shared. A write appends a preimage *before* changing a shared byte.
"""
from binascii import crc_hqx
from struct import pack, unpack_from
from random import Random
from functools import reduce
from operator import xor

BASE = 16
N = 3056
STRIPE = 192
EXTRA = 216*5
META = 192+16*2
LIMIT = 74
OK = b'OK!\0'


def head(i):
    return i*3072


def block(i):
    return 3088+1528*i


def wal(i):return block(i)+EXTRA+META


def parts(i):
    yield 0x1900+512*i, 512
    yield 0x1f00+128*i, 128
    yield 0x1d00+256*i, 256
    yield 0x1850+88*i, 88
    yield block(i), EXTRA
assert wal(1)+224 == 6144


def private(b, i):
    return b''.join(b[x:x+n] for x, n in parts(i))


def crc(b):
    return pack('<H', crc_hqx(b, 65535))


def stripe(data, j):
    return data[j*STRIPE:(j+1)*STRIPE]


def parity(data):
    return reduce(xor, (int.from_bytes(stripe(data, k), 'little') for k in range(16))).to_bytes(STRIPE, 'little')


def checks(data):
    return b''.join(crc(stripe(data, k)) for k in range(16))


def seal(data):
    return parity(data)+checks(data)


def header(i, gen, data, ext, check):
    prefix = b'MSAV'+bytes([10, 0])+pack('<HH', gen, len(data+ext+check))
    return prefix+crc(prefix+data+ext+check)+OK


def store(x, s):
    for j, c in enumerate(s):
        yield x+j, c


def record(b, i, gen, changed, extras):
    assert len(changed) <= LIMIT
    yield from store(head(i)+12, bytes(4))
    yield wal(i), 0
    for j, (pos, new) in enumerate(changed):
        assert 0 <= pos < N
        yield from store(wal(i)+2+j*3, pack('<HB', pos, b[BASE+pos]))
        yield wal(i), j+1
        yield BASE+pos, new
    for x, n in parts(i):
        yield from store(x, extras[:n])
        extras = extras[n:]
    assert not extras
    data = b[BASE:BASE+N]
    check = seal(data)
    yield from store(block(i)+EXTRA, check)
    yield from store(head(i), header(i, gen, data, private(b, i), check))


def undo(b, i):
    w = wal(i)
    if b[w] > LIMIT:
        return
    for j in reversed(range(b[w])):
        k, v = unpack_from('<HB', b, w+2+3*j)
        if k >= N:
            return
        yield BASE+k, v


def candidate(b, i, prior):
    h = b[head(i):head(i)+16]
    data = bytearray(b[BASE:BASE+N])
    if prior:
        for k, v in undo(b, 1-i):
            data[k-BASE] = v
    ext = private(b, i)
    p = block(i)+EXTRA
    check = b[p:p+META]
    gen = unpack_from('<H', h, 6)[0]
    if header(i, gen, data, ext, check) == h and seal(data) == check:
        return gen, data, ext
    # An interrupted transaction, damaged saved byte, or bad parity.
    wrong = [j for j in range(16) if crc(stripe(data, j)) != check[192+2*j:194+2*j]]
    if len(wrong) != 1:
        return
    j = wrong[0]
    pos = j*STRIPE
    mask = bytes(a^b for a, b in zip(check, parity(data)))
    for k in range(len(stripe(data, j))):
        data[pos+k] ^= mask[k]
    if checks(data) == check[192:] and header(i, gen, data, ext, check) == h:
        return gen, data, ext


def boot(b):
    eligible = []
    for i in range(2):
        h = b[head(i):head(i)+16]
        if h[:6] == b'MSAV\x0a\0' and h[12:] == OK:
            eligible.append(i)
    if len(eligible) == 2:
        g0, g1 = [unpack_from('<H', b, head(i)+6)[0] for i in eligible]
        if 0 < ((g1-g0)&65535) < 32768:eligible.reverse()
    for i in eligible:
        for prior in (False, True):
            c = candidate(b, i, prior)
            if c is not None:return (i, *c)
    raise AssertionError('no recoverable generation')


def verify(seed):
    rng = Random(seed)
    b = bytearray(rng.randbytes(8192))
    old = seed&1
    new = old^1
    g = 65535 if old else 0
    for k, v in record(b, old, g, [], rng.randbytes(2064)):b[k] = v
    original = boot(b)
    assert original[0] == old
    edits = [(rng.randrange(N), rng.randrange(256)) for _ in range(LIMIT)]
    edits[8] = edits[3]
    target = rng.randbytes(2064)
    expected = bytearray(original[2])
    for k, v in edits:expected[k] = v
    updated = (new, (g+1)&65535, expected, target)
    for n, (k, v) in enumerate(record(b, new, updated[1], edits, target)):
        b[k] = v
        assert boot(b) == (updated if b[head(new)+12:head(new)+16] == OK else original), (n, k)
    print('PASS transaction', old, new, n+1, 'prefixes', flush = True)
    for pos in range(8192):
        b[pos] ^= 0x55
        found = boot(b)
        b[pos] ^= 0x55
        assert found in (original, updated), (pos, found[0])
    print('PASS damaged byte at all 8192 positions', flush = True)
    for j in range(16):
        d = b[:]
        off = BASE+STRIPE*j
        count = min(N-j*STRIPE, STRIPE)
        d[off:off+count] = rng.randbytes(count)
        assert boot(d) == updated, j
    print('PASS 16 damaged data stripes', flush = True)

if __name__ == '__main__':
    verify(684)
    verify(685)
