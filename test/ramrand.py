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


if __name__ == "__main__":
    rom, lab = sys.argv[1:] or (ROM, LAB)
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
