"""Exercise a full journal profile through the actual solo game and cold boot."""
from catalog import fixture, full_mapped
from recovery import boot, private, record, block, wal
from solo_run import Rom, ROM, LAB, finish_stage
from mmc1_sram import read_sram, write_sram, verify_slot


def restart(image):
    r = Rom(ROM, LAB)
    write_sram(r, 0x6000, image)
    r.step(0, 220)
    return r


def check(mapped=False, wide=False):
    b = bytearray(fixture(702))
    extra = private(b, 1)
    # All six ranks must shift when the first stage ends.
    b[16] = 6
    for j in range(6):
        b[32+8*j:40+8*j] = bytes([6-j, 0, 0, 10+j, 0, 0, 0, 0])
    for k, v in record(b, 1, 65535, [], extra):
        b[k] = v
    decode = boot
    if mapped:
        from file_pool import load, directory
        from recovery import seal, EXTRA
        body = b[16:3072]
        b = full_mapped()
        b[16:3072] = body
        h = block(1)+EXTRA
        b[h:h+224] = seal(body)
        from recovery import crc
        b[3082:3084] = crc(b[3072:3082]+body+private(b,1)[:984]+b[directory(1):h+224])
        if wide:
            from wide_history import migrate, ram
            b = ram(migrate(b))
        decode = load
        extra = decode(b)[3]
    r = Rom(ROM, LAB)
    write_sram(r, 0x6000, b)
    r.start_game(1, 0, 27, 37)
    old = decode(b)
    for level in range(1, 4):
        finish_stage(r, level, False)
        raw = read_sram(r, 0x6000, 8192)
        current = decode(bytearray(raw))
        side, gen, body, ext = current
        assert side == 1-old[0] and gen == ((old[1]+1)&65535) and ext == extra
        assert list(body[16:64:8]) == [7*level, 6, 5, 4, 3, 2]
        assert body[64:] == b[80:3072]
        assert body[1:16] == b[17:32]
        assert 0 < raw[wal(side)] <= 49
        verify_slot(r, 0x6000+3072*side, gen, 10)


        def expect(data, target):
            cold = restart(data)
            assert cold.nes[0x7801] == target[0] and cold.nes[0x7805] == 10+mapped+wide
            assert read_sram(cold, 0x6010, 3056) == target[2]
            assert decode(bytearray(read_sram(cold, 0x6000, 8192))) == target
            verify_slot(cold, 0x6000+3072*target[0], target[1], 10)
        broken = bytearray(raw)
        broken[(directory(side) if mapped else block(side))+14] ^= 1
        expect(broken, old)
        broken = bytearray(raw)
        broken[16:208] = bytes(192)
        expect(broken, current)
        broken[400] ^= 1
        # Beyond repair. Don't initialize a new profile over either slot.
        cold = restart(broken)
        assert cold.nes[0x7800] == 0
        assert read_sram(cold, 0x6000, 6144) == broken[:6144]
        assert read_sram(cold, 0x7850, 1968) == broken[0x1850:]
        print("PASS checkpoint", level, raw[wal(side)], "writes, rollback, recovery, refusal")
        old = current
        r.press(0x10, gap = 12)


if __name__ == "__main__":
    check()
