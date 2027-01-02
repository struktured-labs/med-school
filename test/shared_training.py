"""Win each lesson with every puzzle clock populated and check the entire save."""
from catalog import fixture, full_mapped
from mirror import (routes, rotate_left, Rom, ROM, LAB, enter_picker, BTN_A,
                    BTN_B, BTN_UP, BTN_DOWN, wait_for_play, steer_and_drop,
                    active_slot_base, on_result, frames, REVISED)
from mmc1_sram import read_sram, write_sram, slot_crc_python, verify_slot
from fellowship import kick


def lesson_record(i):
    return 0x80 + 4*i + 256*((i >= 16) + (i >= 64))


def empty_training():
    r = Rom(ROM, LAB)
    write_sram(r, 0x6000, fixture())
    base = next(a for a in (0x6000, 0x6c00) if read_sram(r,a,4) == b'MSAV')
    for side in (0,0x400):
        for i in range(85):
            addr = base + side + lesson_record(i)
            for n,mask in enumerate((1,7,7,3)):
                r.w(addr+n,r.nes[addr+n] & ~mask)
        write_sram(r,base+side+0x15,b'\0\0')
    write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,'little'))
    return read_sram(r,0x6000,0x2000), bytearray(read_sram(r,base,0xc00))


def sweep(mirror, version=9):
    image, expected = empty_training()
    if version >= 11:
        from file_pool import load
        from recovery import block, EXTRA, seal
        full = full_mapped()
        full[16:3072] = expected[16:]
        r = Rom(ROM, LAB)
        write_sram(r,0x6000,full)
        write_sram(r,0x6000+block(1)+EXTRA,seal(expected[16:]))
        write_sram(r,0x6c0a,slot_crc_python(r,0x6c00).to_bytes(2,'little'))
        image = read_sram(r,0x6000,8192)
        if version == 12:
            from wide_history import migrate, ram
            image = bytes(ram(migrate(bytearray(image))))
        start,_,_,extra = load(bytearray(image))
        assert start == 1
    if version == 10:
        from recovery import record, private
        full = bytearray(fixture(702))
        full[16:3072] = expected[16:]
        extra = private(full,1)
        for k,v in record(full,1,65535,[],extra):
            full[k] = v
        image = bytes(full)
    r = Rom(ROM, LAB)
    write_sram(r,0x6000,image)
    enter_picker(r)
    side = 0x400 if mirror else 0
    plans = routes()
    assert len(plans) == 85
    for i,moves in enumerate(plans):
        if i:
            r.press(BTN_B,gap=14)
            r.press(BTN_DOWN,gap=12)
        assert r.nes[0x7812] == i
        r.press(BTN_A,gap=14)
        if mirror:
            r.press(BTN_UP,gap=14)
        r.press(BTN_A,gap=14)
        wait_for_play(r)
        for x,o,*entry in moves:
            if i == 19:
                (rotate_left if mirror else kick)(r)
                break
            for _ in range(480):
                if r.r('mode') != 2 or r.r('P1::state') == 1:
                    break
                r.step()
            if mirror:
                right = 7 if o&1 else 6
                steer_and_drop(r,right-x,o if o&1 else o^2,
                               right-entry[0] if entry else None,*entry[1:])
            else:
                steer_and_drop(r,x,o,*entry)
        for _ in range(480):
            if on_result(r):
                break
            r.step()
        r.step(0,16)
        assert r.ram(0x781e,2) == [1,5], (mirror,i)
        pos = side + lesson_record(i)
        for n,v in enumerate((1,5,len(moves),3)):
            expected[pos+n] |= v
        expected[side+0x15:side+0x17] = bytes([i+1,3*(i+1)])
        slot = side + (REVISED[i][2] if i in REVISED else 0x280+2*i)
        expected[slot:slot+2] = frames(r).to_bytes(2,'little')
        base = active_slot_base(r)
        verify_slot(r,base,version=min(version,10))
        if version >= 11:
            assert load(bytearray(read_sram(r,0x6000,8192)))[3] == extra
            base = 0x6000
        if version == 10:
            base = 0x6000
            assert private(read_sram(r,0x6000,8192), r.nes[0x7801]) == extra
        assert read_sram(r,0x7850+88*r.nes[0x7801],88) == image[0x1850:0x18a8], (mirror,i)
        legacy = 0 if version==12 else r.nes[0x7801]
        if version == 12:
            assert read_sram(r,0x7900,1792) == image[0x1900:]
        assert read_sram(r,0x7d00+256*legacy,256) == image[0x1d00:0x1e00], (mirror,i)
        assert read_sram(r,0x7f00+128*legacy,128) == image[0x1f00:0x1f80]
        ext = 0x1900 + 512*legacy
        assert read_sram(r,0x6000+ext,512) == image[0x1900:0x1b00]
        actual = read_sram(r,base,0xc00)
        assert actual[16:] == expected[16:], (mirror,i,[(hex(k),actual[k],expected[k])
            for k in range(16,0xc00) if actual[k] != expected[k]][:12])
    r.nes.reset()
    enter_picker(r)
    assert read_sram(r,(0x6000 if version>=10 else active_slot_base(r))+16,0xbf0) == expected[16:]
    print('PASS',mirror,85,'lessons and every clock')


if __name__ == '__main__':
    for side in (0,1):
        sweep(side)
