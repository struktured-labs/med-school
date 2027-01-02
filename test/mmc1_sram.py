#!/usr/bin/env python3
"""Verify 256 KB MMC1 banking (NMI-safe stress) and 8 KB battery-backed SRAM driver."""
import os, sys, struct
sys.path[:0] = ["test", "ref"]
from emu import Rom

VARIANTS = [
    ("build/medschool.nes",        1),
    ("build/medschool_pastel.nes", 1),
    ("build/medschool_silent.nes", 1),
    ("build/medschool_copro.nes",  100),
]
ROM, LAB = "build/medschool.nes", "build/medschool.labels"

SLOT_A = 0x6000
SLOT_B = 0x6C00
SLOT_SIZE = 0x0C00
PAYLOAD_LEN = 0x0BF0

def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc

def read_sram(r, addr, n):
    return bytes(r.nes[addr + i] for i in range(n))

def write_sram(r, addr, data: bytes):
    for i, b in enumerate(data):
        r.nes[addr + i] = b

def slot_crc_python(r, base):
    hdr = read_sram(r, base, 10)
    if hdr[4] == 10:
        from recovery import private, block, EXTRA, META
        image = read_sram(r,SLOT_A,8192)
        side = int(base == SLOT_B)
        if hdr[5] in (1,2):
            from file_pool import directory
            d = directory(side)
            if hdr[5] == 2:
                sweep = 0x1850+side*88
                return crc16_ccitt_false(hdr + image[16:3072]+image[0x1900:]+
                                         image[sweep:sweep+88]+image[d:d+180+META])
            return crc16_ccitt_false(hdr + image[16:3072] + private(image,side)[:984] + image[d:d+180+META])
        start = block(side)+EXTRA
        return crc16_ccitt_false(hdr + image[16:3072] + private(image,side) + image[start:start+META])
    pay = read_sram(r, base + 0x10, PAYLOAD_LEN)
    if hdr[4] in (2,3,4,5,6,7,8,9):
        pay += read_sram(r,0x7900 if base == SLOT_A else 0x7b00,512)
    if hdr[4] in (3,4,5,6,7,8,9):
        pay += read_sram(r,0x7f00 if base==SLOT_A else 0x7f80,128)
    if hdr[4] >= 8:
        pay += read_sram(r,0x7d00 if base==SLOT_A else 0x7e00,256)
    if hdr[4] == 9:
        pay += read_sram(r,0x7850 if base==SLOT_A else 0x78a8,88)
    if hdr[4] == 7:
        pay += read_sram(r,0x7d40 if base==SLOT_A else 0x7e40,192)
    if hdr[4] == 6:
        pay += read_sram(r,0x7da0 if base==SLOT_A else 0x7ea0,96)
    return crc16_ccitt_false(hdr + pay)

def verify_slot(r, base, expect_gen=None, version=1):
    hdr = read_sram(r, base, 16)
    assert hdr[0:4] == b"MSAV", f"bad magic at {base:#x}: {hdr[0:4]!r}"
    assert hdr[4] == version, f"bad version: {hdr[4]}"
    gen = hdr[6] | (hdr[7] << 8)
    plen = hdr[8] | (hdr[9] << 8)
    stored_crc = hdr[10] | (hdr[11] << 8)
    commit = hdr[12:16]
    assert plen == PAYLOAD_LEN + (0,512,640,640,640,736,832,896,984,2284 if hdr[5]==2 else 1388 if hdr[5] else 2288)[version-1], f"bad len: {plen:#x}"
    assert commit == b"OK!\x00", f"bad commit: {commit!r}"
    calc_crc = slot_crc_python(r, base)
    assert stored_crc == calc_crc, f"CRC mismatch at {base:#x}: stored={stored_crc:#06x} calc={calc_crc:#06x}"
    if expect_gen is not None:
        assert gen == expect_gen, f"gen mismatch at {base:#x}: got {gen} expected {expect_gen}"
    return gen, stored_crc

def test_headers():
    for path, want_mapper in VARIANTS:
        assert os.path.exists(path), f"missing {path}"
        data = open(path, "rb").read()
        assert len(data) == 16 + 16*16384 + 8192, f"{path}: bad size {len(data)}"
        h = data[:16]
        assert h[0:4] == b"NES\x1a", f"{path}: bad magic"
        assert h[4] == 16, f"{path}: PRG banks={h[4]} expected 16 (256KB)"
        assert h[5] == 1, f"{path}: CHR banks={h[5]} expected 1 (8KB)"
        assert (h[6] & 0x01) == 0x01, f"{path}: vertical mirroring not set"
        assert (h[6] & 0x02) == 0x02, f"{path}: battery bit not set"
        assert (h[7] & 0x0C) == 0x08, f"{path}: not NES 2.0 header (byte7={h[7]:#x})"
        mapper = (h[6] >> 4) | (h[7] & 0xF0) | ((h[8] & 0x0F) << 8)
        assert mapper == want_mapper, f"{path}: mapper={mapper} expected {want_mapper}"
        nvram_shift = (h[10] >> 4) & 0x0F
        assert nvram_shift == 7, f"{path}: PRG-NVRAM shift={nvram_shift} expected 7 (8KB)"
        assert (64 << nvram_shift) == 8192
    print("OK  NES 2.0 headers (all 4 variants: 256KB PRG, 8KB CHR, 8KB battery PRG-RAM, M1/M100)")

def test_slot_header_boundaries():
    """A correct checksum cannot make a malformed save header valid."""
    r = Rom(ROM, LAB)
    r.step(0, 35)
    clean = read_sram(r, SLOT_A, SLOT_SIZE)
    for target, fallback in ((SLOT_A, SLOT_B), (SLOT_B, SLOT_A)):
        write_sram(r, fallback, clean)
        for offset in (0, 3, 4, 5, 8, 9, 10, 11, 12, 15):
            header = bytearray(clean[:16])
            header[6] = 2
            if offset < 10:
                header[offset] ^= 1
            crc = crc16_ccitt_false(header[:10] + clean[16:])
            header[10:12] = crc.to_bytes(2, "little")
            if offset >= 10:
                header[offset] ^= 1
            write_sram(r, target, header)
            before = read_sram(r, SLOT_A, 2*SLOT_SIZE)
            r.nes.reset()
            r.step(0, 35)
            # The flags byte participates in the CRC but is not part of
            # the version signature. Preserve the existing v1 behavior.
            live = target if offset == 5 else fallback
            status = 0x83 if offset == 5 else (0x81 if live == SLOT_A else 0x82)
            assert r.nes[0x7800] == status, (target, offset)
            assert r.ram(0x780A, 2) == [0, live >> 8], (target, offset)
            assert read_sram(r, SLOT_A, 2*SLOT_SIZE) == before
    print("OK  both save slots distinguish magic, version, flags, length, CRC and commit")


def test_live_rom_sram_and_banking():
    r = Rom(ROM, LAB)
    # 1. Cold boot on blank SRAM -> auto-init both slots with gen=1
    r.step(0, 25)
    st = r.nes[0x7800]
    act = r.nes[0x7801]
    gen = r.nes[0x7802] | (r.nes[0x7803] << 8)
    assert st == 0x84, f"cold boot sram_status={st:#x} expected 0x84"
    assert act == 0, f"cold boot active={act} expected 0"
    assert gen == 1, f"cold boot gen={gen} expected 1"
    verify_slot(r, SLOT_A, expect_gen=1)
    verify_slot(r, SLOT_B, expect_gen=1)
    print("OK  cold boot auto-init (Slot A & Slot B valid, gen=1, CRC-16/CCITT-FALSE verified)")

    # 2. Reset preserves valid SRAM (both slots valid -> status 0x83)
    r.nes.reset()
    r.step(0, 25)
    assert r.nes[0x7800] == 0x83, f"warm reset status={r.nes[0x7800]:#x} expected 0x83"
    assert r.nes[0x7801] == 0
    assert (r.nes[0x7802] | (r.nes[0x7803] << 8)) == 1
    print("OK  reset preserves valid SRAM (status=0x83)")

    # 3. Simulate a committed save in Slot B (gen=2) with custom payload, reset -> selects Slot B
    write_sram(r, SLOT_B + 0x10, b"CARMELO_TEST_SAVE_V2")
    write_sram(r, SLOT_B + 0xBFF, bytes([0x5A]))
    write_sram(r, SLOT_B + 6, bytes([2, 0]))  # gen = 2
    c_b = slot_crc_python(r, SLOT_B)
    write_sram(r, SLOT_B + 10, bytes([c_b & 0xFF, c_b >> 8]))
    r.nes.reset()
    r.step(0, 25)
    assert r.nes[0x7800] == 0x83
    assert r.nes[0x7801] == 1, f"expected Slot B active, got {r.nes[0x7801]}"
    assert (r.nes[0x7802] | (r.nes[0x7803] << 8)) == 2
    assert read_sram(r, SLOT_B + 0x10, 20) == b"CARMELO_TEST_SAVE_V2"
    assert r.nes[SLOT_B + 0xBFF] == 0x5A
    print("OK  dual-slot newest-generation selection across reset (Slot B gen=2)")

    # 4. Corrupt Slot B payload (1-bit flip) -> boot recovers Slot A (gen=1)
    r.nes[SLOT_B + 0x200] ^= 0x01
    r.nes.reset()
    r.step(0, 25)
    assert r.nes[0x7800] == 0x81, f"expected only Slot A valid (0x81), got {r.nes[0x7800]:#x}"
    assert r.nes[0x7801] == 0
    assert (r.nes[0x7802] | (r.nes[0x7803] << 8)) == 1
    print("OK  1-bit payload corruption in Slot B falls back cleanly to Slot A")

    # 5. Restore Slot B, corrupt Slot A commit marker (mid-write power-fail) -> falls back to Slot B
    r.nes[SLOT_B + 0x200] ^= 0x01
    write_sram(r, SLOT_A + 12, b"\x00\x00\x00\x00")
    r.nes.reset()
    r.step(0, 25)
    assert r.nes[0x7800] == 0x82, f"expected only Slot B valid (0x82), got {r.nes[0x7800]:#x}"
    assert r.nes[0x7801] == 1
    assert (r.nes[0x7802] | (r.nes[0x7803] << 8)) == 2
    print("OK  invalid commit marker in Slot A falls back cleanly to Slot B")

    # 6. Wrap-safe 16-bit generation comparison: Slot A = 0xFFFF, Slot B = 0x0000 -> Slot B is newer
    write_sram(r, SLOT_A + 6, bytes([0xFF, 0xFF]))
    c_a = slot_crc_python(r, SLOT_A)
    write_sram(r, SLOT_A + 10, bytes([c_a & 0xFF, c_a >> 8]))
    write_sram(r, SLOT_A + 12, b"OK!\x00")
    write_sram(r, SLOT_B + 6, bytes([0x00, 0x00]))
    c_b = slot_crc_python(r, SLOT_B)
    write_sram(r, SLOT_B + 10, bytes([c_b & 0xFF, c_b >> 8]))
    r.nes.reset()
    r.step(0, 25)
    assert r.nes[0x7800] == 0x83
    assert r.nes[0x7801] == 1, f"wrap-safe gen failed: expected Slot B (0x0000 > 0xFFFF), got {r.nes[0x7801]}"
    assert (r.nes[0x7802] | (r.nes[0x7803] << 8)) == 0
    print("OK  wrap-safe 16-bit generation comparison (0x0000 newer than 0xFFFF)")

    # 7. Corrupt BOTH slots -> auto-reinit both cleanly
    r.nes[SLOT_A + 0] = 0x00
    r.nes[SLOT_B + 10] ^= 0xFF
    r.nes.reset()
    r.step(0, 25)
    assert r.nes[0x7800] == 0x84, f"both corrupt should auto-init (0x84), got {r.nes[0x7800]:#x}"
    verify_slot(r, SLOT_A, expect_gen=1)
    verify_slot(r, SLOT_B, expect_gen=1)
    print("OK  both-slots-corrupt auto-recovery")

    # 8. Working RAM ($7810 and $7FFF) read/write without touching persistent slots
    r.nes[0x7810] = 0xDE
    r.nes[0x7FFF] = 0xAD
    assert r.nes[0x7810] == 0xDE and r.nes[0x7FFF] == 0xAD
    verify_slot(r, SLOT_A, expect_gen=1)
    verify_slot(r, SLOT_B, expect_gen=1)
    print("OK  working RAM ($7810 and $7FFF) isolated from persistent slots")

def test_nmi_stress_and_save_driver_6502():
    """Assemble a standalone 6502 stress ROM that directly includes src/mmc1.inc, src/sram.inc,
    and links with src/mmc1.cfg to test:
      - Tight Bank 0/1/2 switching under active NMI (proving mmc1_nmi_retries > 0 & 0 corruption!)
      - Live 6502 execution of sram_boot, sram_begin_save, payload writes, and sram_commit_save!
    """
    import subprocess, tempfile
    stress_s = """
PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
.segment "HEADER"
  .byte "NES", $1A, 16, 1, $13, $08, $00, $00, $70, $00, $00, $00, $00, $00
.segment "ZEROPAGE"
tmp0: .res 1
tmp1: .res 1
tmp2: .res 1
tmp3: .res 1
tmp4: .res 1
tmp5: .res 1
ptr:  .res 2
nmi_count: .res 1
err_code: .res 1
switches_lo: .res 1
switches_hi: .res 1
save_done: .res 1

.segment "BANK0"
bank0_sig: .byte "BNK0"
.segment "TEXT1"
.segment "TEXT2"
.segment "BANK1"
pc_start:
pc_stop:
  rts
pc_tick:
  ldx #CASE_CHART_VECTOR
  jsr bank_call
  lda tmp1
  cmp #$60
  bne @bad
  lda mmc1_bank
  cmp #1
  bne @bad
  ldx #CASE_CUE_VECTOR
  jsr bank_call
  lda mmc1_bank
  cmp #1
  bne @bad
  inc tmp1
@bad:
  rts
trn_study:
  jsr call_exp_apply_preset
  lda mmc1_bank
  cmp #1
  bne @bad
  inc tmp1
@bad:
  rts
.segment "BANK2"
puz_compare_cue:
  lda mmc1_bank
  cmp #2
  bne @bad
  lda #$70
  sta tmp1
@bad:
  rts
puz_chart_line:
  lda mmc1_bank
  cmp #2
  bne @bad
  lda #$60
  sta tmp1
@bad:
  rts
msr_tick:
exp_save_training_b2:
  rts
apply_preset_b2:
  lda #$50
  sta tmp1
  rts
exp_record_1p_score:
  jsr call_case_review
  lda mmc1_bank
  cmp #2
  bne @bad
  inc tmp1
@bad:
  rts
.segment "CODE"
build_first_frame:
  rts
.include "mmc1.inc"
HIGH_VECTOR = CASE_DATA_VECTOR
puz_fetch = $8000
field_threshold = $8000
.repeat 12, i
.segment .sprintf("BANK%d", i+3)
  lda #i+3
  sta tmp3
  rts
.endrepeat
.segment "CODE"

; Register signatures for the standalone switching stress test.
call_bank1_stub:
  lda mmc1_bank
  pha
  lda #1
  jsr mmc1_set_bank
  jsr bank1_stub
  sta tmp0
  pla
  jsr mmc1_set_bank
  lda tmp0
  rts

call_bank2_stub:
  lda mmc1_bank
  pha
  lda #2
  jsr mmc1_set_bank
  jsr bank2_stub
  sta tmp0
  pla
  jsr mmc1_set_bank
  lda tmp0
  rts

.segment "BANK1"
bank1_stub:
  lda #1
  ldx #'T'
  ldy #'R'
  rts

.segment "BANK2"
bank2_stub:
  lda #2
  ldx #'P'
  ldy #'Z'
  rts

.segment "CODE"
PUZ_COUNT = 252 ; classic case count from puzzle_data.inc
PL_EM = $0100    ; planner overlay in the game, unused by the driver
.include "exp_state.inc"
.include "sram.inc"

.segment "CODE"
reset:
  sei
  cld
  ldx #$FF
  txs
  lda #0
  sta PPUCTRL
  sta PPUMASK
  jsr mmc1_init
  bit PPUSTATUS
@v1: bit PPUSTATUS
  bpl @v1
  lda #0
  tax
@clr:
  sta $00,x
  sta $0300,x
  inx
  bne @clr
  jsr mmc1_init
  jsr sram_boot
  ; Test 6502 atomic save: sram_begin_save -> write signature to target+$10 & target+$BFF -> sram_commit_save
  jsr sram_begin_save
  lda sram_target_ptr
  sta ptr
  lda sram_target_ptr+1
  sta ptr+1
  ldy #$10
  lda #'M'
  sta (ptr),y
  iny
  lda #'S'
  sta (ptr),y
  iny
  lda #'6'
  sta (ptr),y
  iny
  lda #'4'
  sta (ptr),y
  ; Also write last payload byte (+$BFF = page +11, offset $FF)
  lda ptr+1
  clc
  adc #11
  sta ptr+1
  ldy #$FF
  lda #$C3
  sta (ptr),y
  ; Poison the old CRC scratch. Version 1 must leave this page alone.
  ldx #0
  lda #$55
@dirty:
  sta $7900,x
  inx
  bne @dirty
  jsr sram_commit_save
  lda #1
  sta save_done
  ; Enable NMI for bank-switch stress loop!
  lda #$80
  sta PPUCTRL
@stress:
  ; Switch to Bank 1, verify stub + sig
  jsr call_bank1_stub
  cmp #1
  bne @err1
  cpx #'T'
  bne @err1
  cpy #'R'
  bne @err1
  ; Switch to Bank 2, verify stub + sig
  jsr call_bank2_stub
  cmp #2
  bne @err2
  cpx #'P'
  bne @err2
  cpy #'Z'
  bne @err2
  ; Every added bank executes at the same address. A decoder using
  ; just the old two bank bits would return a different signature.
  lda switches_lo
  and #15
  cmp #3
  bcc @low
  cmp #15
  beq @low
  tay
  ldx #HIGH_VECTOR
  jsr bank_call_y
  cpy tmp3
  bne @err3
@low:
  ; Periodically exercise the actual nested trampoline path under NMI.
  ; Each resumed caller contributes one to the decoder signature.
  lda switches_lo
  and #15
  bne @restored
  sta tmp1
  jsr call_record_1p_score
  lda tmp1
  cmp #$52
  bne @err3
  ; Chart and comparison calls both resume Bank 1, then return to Bank 0.
  jsr call_pc_tick
  lda tmp1
  cmp #$71
  bne @err3
@restored:
  ; Verify Bank 0 was restored cleanly
  lda mmc1_bank
  bne @err3
  lda bank0_sig
  cmp #'B'
  bne @err3
  lda bank0_sig+3
  cmp #'0'
  bne @err3
  inc switches_lo
  bne @stress
  inc switches_hi
  jmp @stress
@err1:
  lda #1
  sta err_code
  jmp @halt
@err2:
  lda #2
  sta err_code
  jmp @halt
@err3:
  lda #3
  sta err_code
@halt:
  jmp @halt

nmi:
  pha
  txa
  pha
  tya
  pha
  lda mmc1_busy
  beq @ok
  lda #$80
  sta $8000
  lda #1
  sta mmc1_nmi_hit
@ok:
  inc nmi_count
  pla
  tay
  pla
  tax
  pla
irq:
  rti

.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .res 8192, 0
"""
    with tempfile.TemporaryDirectory() as td:
        s_path = os.path.join(td, "stress.s")
        o_path = os.path.join(td, "stress.o")
        nes_path = os.path.join(td, "stress.nes")
        lab_path = os.path.join(td, "stress.labels")
        open(s_path, "w").write(stress_s)
        subprocess.check_call(["ca65", "-g", "-I", "src", s_path, "-o", o_path])
        subprocess.check_call(["ld65", "-C", "src/mmc1.cfg", o_path, "-o", nes_path, "-Ln", lab_path])
        r = Rom(nes_path, lab_path)
        r.step(0, 190)
        err = r.r("err_code")
        assert err == 0, f"NMI bank-switch stress error code {err}!"
        nmi_c = r.r("nmi_count")
        sw = r.r("switches_lo") | (r.r("switches_hi") << 8)
        retries = r.nes[0x03FE]  # mmc1_nmi_retries
        assert r.r("save_done") == 1, "6502 sram_begin_save/commit did not finish"
        assert nmi_c > 80, f"NMI not running ({nmi_c})"
        assert sw > 5000, f"too few bank switches ({sw})"
        assert retries > 0, f"expected NMI to interrupt >=1 MMC1 write sequence, got {retries}"
        # Verify 6502-committed Slot B save (gen=2) and untouched Slot A (gen=1)
        assert r.nes[0x7801] == 1, f"expected Slot B active after commit, got {r.nes[0x7801]}"
        verify_slot(r, SLOT_A, expect_gen=1)
        verify_slot(r, SLOT_B, expect_gen=2)
        assert read_sram(r, SLOT_B + 0x10, 4) == b"MS64"
        assert r.nes[SLOT_B + 0xBFF] == 0xC3
        # FF cancels the initial high byte, leaving each table index.
        expected_lo = bytes(crc16_ccitt_false(bytes([x ^ 0xff])) & 255 for x in range(256))
        with open(nes_path, "rb") as f:
            f.seek(16 + 4*16384 + (r.L["sram_crc_lo"] & 0x3fff))
            assert f.read(256) == expected_lo
        assert read_sram(r, 0x7900, 256) == bytes([0x55])*256
        # Make every page distinct. A copy that skips a page can still
        # produce a valid CRC on the destination, especially on a blank save.
        pattern = bytes((i*17 + i//256) & 255 for i in range(0x14,0xBFF))
        write_sram(r, SLOT_B+0x14, pattern)
        write_sram(r, SLOT_B+10, slot_crc_python(r,SLOT_B).to_bytes(2,"little"))
        expected = read_sram(r, SLOT_B+0x10, PAYLOAD_LEN)
        # Reset -> runs sram_boot (sees gen=2 in Slot B) -> commits gen=3 into Slot A!
        r.nes.reset()
        r.step(0, 30)
        assert r.r("err_code") == 0
        assert r.nes[0x7801] == 0, f"expected Slot A active (gen=3) after reset+commit, got {r.nes[0x7801]}"
        verify_slot(r, SLOT_A, expect_gen=3)
        verify_slot(r, SLOT_B, expect_gen=2)
        for slot in (SLOT_A, SLOT_B):
            assert read_sram(r, slot+0x10, PAYLOAD_LEN) == expected
        assert read_sram(r, SLOT_A + 0x10, 4) == b"MS64"
        assert r.nes[SLOT_A + 0xBFF] == 0xC3
        print(f"OK  NMI stress + 6502 atomic save (switches={sw}, nmis={nmi_c}, nmi_retries={retries}, gen 1->2->3 verified)")

def test_interrupted_case_save():
    """Cold boot from each frame of a real save in either direction."""
    from puzzle_mode import BTN_START, BTN_A, BTN_LEFT, BTN_RIGHT, BTN_DOWN, to_menu, timed_grade

    for source, target in ((SLOT_A,SLOT_B), (SLOT_B,SLOT_A)):
        r = Rom(ROM, LAB)
        r.step(0,40)
        # Start just before wrap. The unused final byte distinguishes
        # a complete copy from an old or partially copied payload.
        for slot, generation in ((source,65535), (target,65534)):
            write_sram(r,slot+6,generation.to_bytes(2,"little"))
            # Preselect the first case so this exercise isolates the
            # grade commit at wrap from the earlier launch commit.
            r.nes[slot+0x19] = r.nes[slot+0x800] = 1
            r.nes[slot+SLOT_SIZE-1] = slot >> 8
            write_sram(r,slot+10,slot_crc_python(r,slot).to_bytes(2,"little"))
        original = read_sram(r,source,SLOT_SIZE)
        r.nes.reset()
        to_menu(r)
        for key in [BTN_RIGHT]*5 + [BTN_START,BTN_A]:
            r.press(key,gap=14)
        assert r.r("mode") == 2 and r.nes[0x7815] == 0
        for _ in range(80):
            if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
                break
            r.step()
        r.press(BTN_LEFT,hold=1,gap=1)
        r.press(BTN_LEFT,hold=1,gap=1)
        assert r.r("P1::px") == 1
        copying = changed = False
        for _ in range(240):
            r.step(BTN_DOWN)
            complete = read_sram(r,target+12,4) == b"OK!\0"
            if complete and not copying:
                assert not r.nes[target+0xC0] and r.nes[target+SLOT_SIZE-1] == target >> 8
                continue
            image = read_sram(r,SLOT_A,2*SLOT_SIZE)
            # Only the battery bytes survive the interruption.
            booted = Rom(ROM, LAB)
            write_sram(booted,SLOT_A,image)
            booted.step(0,35)
            assert read_sram(booted,source,SLOT_SIZE) == original
            assert read_sram(booted,SLOT_A,len(image)) == image
            live = target if complete else source
            assert booted.ram(0x780A,2) == [0,live >> 8]
            verify_slot(booted,live,0 if complete else 65535)
            if complete:
                assert r.nes[target+0xC0] == 0x80+timed_grade(r)
                from fellowship import frames
                assert booted.nes[target+0x4c0]+256*(booted.nes[target+0x800]-2) == frames(r)
                assert r.nes[target+SLOT_SIZE-1] == source >> 8
                break
            copying = True
            changed |= r.nes[target+0xC0] == 0x80+timed_grade(r)
        else:
            raise AssertionError("no completed save after invalidation")
        assert changed, "never rebooted with new grade but incomplete commit"
    print("OK  interrupted case saves in both directions across generation wrap")


if __name__ == "__main__":
    test_interrupted_case_save()
    test_headers()
    test_slot_header_boundaries()
    test_live_rom_sram_and_banking()
    test_nmi_stress_and_save_driver_6502()
    print("PASS test/mmc1_sram.py")
