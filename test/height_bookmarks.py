"""Open every previous second-page bookmark without rewriting either v2 slot."""
from catalog import fixture, frames, grade
from flank_history import profile
from mmc1_sram import slot_crc_python, write_sram
from still import picker, active_slot_base, nt, NT0


def check():
    r = picker(fixture(558))
    base = active_slot_base(r)
    assert r.nes[base+4] == 2
    for mode in (0,1):
        r.w(base+0x1a,9*mode)
        r.w(base+0x1b,253)
        for number in range(505,559):
            # The v2 release wrote local IDs 199..252, one-based.
            r.w(base+0x19,number-306)
            write_sram(r,base+10,slot_crc_python(r,base).to_bytes(2,'little'))
            prior = profile(r)
            cold = picker(prior)
            current = profile(cold)
            assert current[:0x1800] == prior[:0x1800]
            assert current[0x1900:0x1d00] == prior[0x1900:0x1d00]
            card = nt(cold,NT0)
            mark = b'-DCBA\xf4\xff'[grade(number-1,mode)]
            assert f'#{number} ('.encode()+bytes([mark])+b')' in card, (number,card[448:480])
            assert f'PB {frames(number-1,mode)/60:06.2f}S'.encode() in card[512:544]
        print('PASS 54 v2 bookmarks with original grade and time',mode)



def cpu_scratch():
    # Both planner pages and the seventh-drop review share space with
    # save storage on other screens. Run both planners on a full v9 file.
    from emu import Rom
    from mmc1_sram import read_sram, verify_slot
    r = Rom("build/medschool.nes","build/medschool.labels")
    image = fixture()
    write_sram(r,0x6000,image)
    r.start_game(12,1,27,37,mode=3,level2=12,speed2=1,boards=0,nocopro=True)
    base = active_slot_base(r)
    verify_slot(r,base,version=9)
    r.step(0,900)
    for i in range(2):
        assert r.r(f'P{i+1}::pidx') >= 3
        page = 0x7d00+i*256
        assert read_sram(r,page+160,96) == image[page-0x6000+160:page-0x6000+256]
        assert read_sram(r,page,160) == image[page-0x6000:page-0x6000+160]
    assert read_sram(r,0x7f00,256) == image[0x1f00:]
    cold = picker(profile(r))
    assert active_slot_base(cold)==base
    verify_slot(cold,base,version=9)
    assert b"684/1062" in nt(cold,NT0)
    print('PASS both review pages untouched by CPU and v9 cold reload')


if __name__ == '__main__':
    cpu_scratch()
    check()
