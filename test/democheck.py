"""Save progress varies the opening exhibition. A CPU win never writes scores."""
from attract_demo import PLAYERS, wait_mode
from mmc1_sram import (Rom, ROM, LAB, SLOT_A, SLOT_B, SLOT_SIZE,
                       write_sram, slot_crc_python, verify_slot)


def check_title_continuity():
    # Requesting the current song restarts the sequencer. The title
    # clock can pause for blanking or wrap, but must not jump to zero.
    for early_exit in (False, True):
        r = Rom(ROM, LAB)
        r.step(0, 90)
        r.w(r.L["title_idle"], 250)
        r.w(r.L["title_idle"]+1, 3)
        for frame in range(270):
            if frame == 45:
                assert r.r("attract") and r.r("mode") == 2
                if not early_exit:
                    r.w(r.L["P2::state"], 5)
            previous = r.r("bar_timer")
            r.step(0x10 if early_exit and frame == 45 else 0)
            elapsed = (r.r("bar_timer") - previous) & 255
            assert r.r("song_cur") == 3 and elapsed <= 1, (
                early_exit, frame, previous, r.r("bar_timer"), r.r("song_cur"))
            if frame == 75 and not early_exit:
                assert r.r("mstate") == 1
        assert r.r("mode") == 0 and not r.r("attract")
    print("PASS title sequencer through demo entry, START exit and early win")


def exhibition(generation):
    r = Rom(ROM, LAB)
    profile = bytearray(SLOT_SIZE)
    profile[:16] = b"MSAV\x01\x00\x00\x00\xf0\x0b\x00\x00OK!\x00"
    profile[6:8] = generation.to_bytes(2, "little")
    profile[0x80:0x84] = bytes([1, 5, 2, 3])
    profile[0x15:0x17] = bytes([1, 3])
    write_sram(r, SLOT_B, profile)
    write_sram(r, SLOT_B+10, slot_crc_python(r, SLOT_B).to_bytes(2, "little"))
    r.step(0, 50)
    verify_slot(r, SLOT_B, generation)
    save = r.ram(SLOT_A, 2*SLOT_SIZE)
    r.w(r.L["copro_ok"], 0)
    r.w(r.L["title_idle"], 250)
    r.w(r.L["title_idle"]+1, 3)
    wait_mode(r, 2, 100)
    r.step(0, 32)
    assert r.r("attract") and r.r("vs_mode")
    pair = tuple(r.r(side+"avatar") for side in PLAYERS)
    deal = r.ram(0x310, 128)
    # Exercise the short round-over path before the normal preview timeout.
    r.w(r.L["P2::state"], 5)
    r.step(0, 10)
    assert r.r("mstate") == 1 and r.r("P2::wins") == 1
    assert 175 < wait_mode(r, 0, 230) < 220
    r.step(0, 10)
    assert not r.r("attract") and r.ram(SLOT_A, 2*SLOT_SIZE) == save
    return pair, deal


if __name__ == "__main__":
    check_title_continuity()
    first, deal = exhibition(254)
    second, other = exhibition(255)
    assert first != second and deal != other
    print("PASS save-dependent exhibitions and short round recovery")
