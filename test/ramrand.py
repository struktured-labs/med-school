"""Boot with dirty internal RAM and battery memory. Check START on both pads."""
import random
import sys
from mmc1_sram import (Rom, ROM, LAB, SLOT_A, SLOT_B, SLOT_SIZE, read_sram,
                       write_sram, verify_slot, slot_crc_python)


def boot(rom, lab, trial, pad, reset_frame=30):
    r = Rom(rom, lab)
    rng = random.Random(trial)
    def dirty(size):
        return rng.randbytes(size) if trial else b"\xff"*size

    # Start from a real formatted profile, then simulate a battery with
    # no valid slots, just A or just B. Poison work RAM in all three cases.
    r.step(0, reset_frame)
    survivor = (None, SLOT_A, SLOT_B)[trial % 3]
    if survivor:
        profile = bytearray(read_sram(r, survivor, SLOT_SIZE))
        profile[6:8] = (trial+1).to_bytes(2, "little")
        profile[0x80:0x84] = bytes([1, 5, 2, 3])
        profile[0x15:0x17] = bytes([1, 3])
    write_sram(r, SLOT_A, dirty(8192))
    if survivor:
        write_sram(r, survivor, profile)
        crc = slot_crc_python(r, survivor)
        write_sram(r, survivor+10, crc.to_bytes(2, "little"))
        saved = read_sram(r, SLOT_A, 2*SLOT_SIZE)
    for addr, value in enumerate(dirty(2048)):
        r.w(addr, value)
    r.nes.reset()
    r.step(0, rng.randrange(25, 90))
    assert r.r("mode") == 0
    r.step(0x10 if pad == 1 else 0, 2, btn2=0x10 if pad == 2 else 0)
    r.step(0, 8)
    assert r.r("mode") == 1, "START did not enter setup"
    if survivor:
        assert r.nes[0x7801] == (survivor == SLOT_B)
        assert read_sram(r, SLOT_A, 2*SLOT_SIZE) == saved
        verify_slot(r, survivor, trial+1)
    else:
        for base in (SLOT_A, SLOT_B):
            verify_slot(r, base, 1)
            assert not any(read_sram(r, base+16, SLOT_SIZE-16))


def check_cancelled_reset(rom, lab):
    r = Rom(rom, lab)
    r.step(0, 60)
    title = r.nes.save()
    for pad in (1, 2):
        def press(keys, frames=1, other=0):
            r.step(keys if pad == 1 else other, frames, other if pad == 1 else keys)

        r.nes.load(title)
        press(0xf0, 12)
        press(0x10, 8)  # staggered release must not leak START
        press(0)
        assert r.r("mode") == 0 and r.frame.any(), (pad, "title")
        press(0x10)
        press(0, 18)
        assert r.r("mode") == 1
        menu = r.nes.save()
        press(0xf0, 18)
        press(0, 18, 0xf0)  # neither controller held for 30 frames
        press(0, 12)
        assert r.r("mode") == 1 and r.frame.any(), (pad, "setup")
        press(0x10)
        press(0, 45)
        assert r.r("mode") == 2 and not r.r("paused")
        tick = r.r("gframe")
        press(0xf0, 12)
        press(0, 8)
        assert r.r("mode") == 2 and not r.r("paused")
        assert r.r("gframe") > tick and r.r("P1::po") == 0
        # A genuine press on the other port still reaches the game.
        press(0xf0, 1, 0x80)
        assert r.r("P1::po") == 3
        press(0)
        # The chart samples both pads during its redraw, before the
        # next normal game tick. Releasing a chord in stages across
        # that boundary must not resume play or ask to quit.
        playing = r.nes.save()
        for delay in range(1,5):
            for key in (0x10, 0x40, 0x20):
                r.nes.load(playing)
                press(0x10)
                if delay > 1:
                    press(0,delay-1)
                press(0xf0)
                press(key,12)
                assert r.r("paused") and r.r("pc_view") == 1, (pad,delay,key)
                press(0)
                press(0x80)
                press(0,10)
                assert r.r("mode") == 2 and r.r("paused"), (pad,delay,key)
                press(0)
                press(0x10)
                press(0,12)
                assert not r.r("paused")
        r.nes.load(playing)
        press(0x10)
        press(0, 14)
        assert r.r("paused")
        frozen = r.r("gframe")
        press(0xf0, 10)
        press(0, 8)
        assert r.r("paused") and r.r("gframe") == frozen
        # Brief contact bounce should preserve a single pad's hold.
        r.nes.load(menu)
        press(0xf0, 16)
        press(0xe0, 3)
        press(0xf0, 18)
        assert not r.frame.any()
        press(0, 60)
        assert r.r("mode") == 0 and r.frame.any()
    print("PASS independent reset holds, staggered release and live input on the other pad")


def check_soft_reset(rom, lab, pad):
    r = Rom(rom, lab)

    def hold(button, other, frames):
        one, two = (button, other) if pad == 1 else (other, button)
        r.step(one, frames, two)

    hold(0, 0xff, 42)
    # Distinguish restoring the latest profile from formatting blank slots.
    write_sram(r, SLOT_B+6, (7).to_bytes(2, "little"))
    write_sram(r, SLOT_B+0x15, bytes([1, 3]))
    write_sram(r, SLOT_B+0x80, bytes([1, 5, 2, 3]))
    write_sram(r, SLOT_B+10, slot_crc_python(r, SLOT_B).to_bytes(2, "little"))
    hold(0x10, 0xff, 2)
    hold(0, 0xff, 20)
    assert r.r("mode") == 1
    saved = read_sram(r, SLOT_A, 2*SLOT_SIZE)
    hold(0xf0, 0xff, 60)
    assert not r.frame.any()
    waiting = r.nes.save()
    hold(0x10, 0xff, 60)  # releasing only part of the chord must keep waiting
    assert not r.frame.any()
    # A real button on the other pad still keeps the reset screen blank.
    hold(0, 0x40, 60)
    assert not r.frame.any()
    hold(0, 0, 60)
    assert r.r("mode") == 0 and r.frame.any()

    # A disconnected port stuck high must never trap the release loop.
    r.nes.load(waiting)
    hold(0, 0xff, 60)
    assert r.r("mode") == 0 and r.frame.any(), (pad, "reset stalled")
    assert read_sram(r, SLOT_A, 2*SLOT_SIZE) == saved
    assert r.nes[0x7801] == 1
    verify_slot(r, SLOT_B, 7)
    hold(0x10, 0xff, 2)
    hold(0, 0xff, 18)
    assert r.r("mode") == 1, (pad, "title did not accept START")


if __name__ == "__main__":
    rom, lab = sys.argv[1:] or (ROM, LAB)
    check_cancelled_reset(rom, lab)
    for pad in (1, 2):
        check_soft_reset(rom, lab, pad)
    print("PASS soft reset on either pad with a floating or held second port")
    for trial in range(40):
        for pad in (1, 2):
            try:
                boot(rom, lab, trial, pad)
            except AssertionError as error:
                raise AssertionError(f"boot {trial}, pad {pad}: {error}") from error
    # Some reset phases leave a pending NMI at the first instruction.
    # An all-FF HUD queue has no terminator and hangs an unguarded NMI.
    for frame in range(21, 42):
        try:
            boot(rom, lab, 0, 1, frame)
        except AssertionError as error:
            raise AssertionError(f"pending interrupt at reset frame {frame}") from error
    print("PASS 80 dirty boots, both pads, single-slot recovery and 21 reset phases")
