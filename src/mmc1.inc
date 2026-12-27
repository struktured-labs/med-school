; =====================================================================
;  MMC1 (64 KB PRG = 4 x 16 KB, 8 KB CHR, 8 KB PRG-RAM $6000-$7FFF)
;  PRG mode 3: $8000-$BFFF switchable (Banks 0..2), $C000-$FFFF fixed (Bank 3)
;  NMI-safe atomic 5-write shift-register guard + cross-bank trampolines.
; =====================================================================

; Internal RAM state ($03FA-$03FD are unallocated by game/menu/audio)
mmc1_bank      = $03FA     ; currently mapped switchable bank (0..2)
mmc1_busy      = $03FB     ; 1 while main thread is mid-5-write sequence
mmc1_nmi_hit   = $03FC     ; set by NMI if it interrupted an MMC1 write
mmc1_nmi_saved = $03FD     ; saved bank for optional NMI bank switching
mmc1_nmi_retries = $03FE   ; diagnostic counter: NMI-interrupted MMC1 retries

.segment "CODE"

; Cold-boot MMC1 init (call from reset with NMI/IRQ disabled)
mmc1_init:
  lda #$80
  sta $8000                ; reset shift register, lock PRG mode 3 ($C000 fixed)
  lda #$0E                 ; vertical mirror (2), PRG mode 3 (3<<2), 8K CHR (0<<4)
  sta $8000
  lsr a
  sta $8000
  lsr a
  sta $8000
  lsr a
  sta $8000
  lsr a
  sta $8000
  lda #0
  sta $A000                ; CHR bank 0 = 0
  sta $A000
  sta $A000
  sta $A000
  sta $A000
  sta $E000                ; PRG bank 0 at $8000-$BFFF, bit 4 = 0 (PRG-RAM enabled)
  sta $E000
  sta $E000
  sta $E000
  sta $E000
  sta mmc1_bank
  sta mmc1_busy
  sta mmc1_nmi_hit
  sta mmc1_nmi_saved
  sta mmc1_nmi_retries
  rts

; Switch $8000-$BFFF to bank in A (0..2). Preserves X and Y.
; NMI-safe: if NMI fires during the 5 serial writes, NMI resets $8000 bit 7
; and sets mmc1_nmi_hit=1; we reset $8000 bit 7 again and retry cleanly.
mmc1_set_bank:
  and #$0F                 ; bit 4 = 0 keeps 8 KB PRG-RAM ($6000-$7FFF) enabled
  sta mmc1_bank
@retry:
  lda #0
  sta mmc1_nmi_hit
  lda #1
  sta mmc1_busy
  lda mmc1_bank
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lda #0
  sta mmc1_busy
  lda mmc1_nmi_hit
  beq @done
  inc mmc1_nmi_retries
  lda #$80
  sta $8000                ; clear any partial shifts written after NMI returned
  jmp @retry
@done:
  rts

; Optional NMI-side bank push/pop (for any future NMI handler needing a bank)
mmc1_nmi_push_bank:
  pha
  lda mmc1_bank
  sta mmc1_nmi_saved
  lda #$80
  sta $8000
  pla
  and #$0F
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  rts

mmc1_nmi_pop_bank:
  lda #$80
  sta $8000
  lda mmc1_nmi_saved
  and #$0F
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lsr a
  sta $E000
  lda mmc1_busy
  beq @ok
  lda #1
  sta mmc1_nmi_hit
@ok:
  rts

; ------------------------------------------------------------- Bank 1 trampolines (Pause Commentary & Phase 1 Training/Story)
call_pc_start:
  lda mmc1_bank
  pha
  lda #1
  jsr mmc1_set_bank
  jsr pc_start
  pla
  jmp mmc1_set_bank

call_pc_tick:
  lda mmc1_bank
  pha
  lda #1
  jsr mmc1_set_bank
  jsr pc_tick
  pla
  jmp mmc1_set_bank

call_pc_stop:
  lda mmc1_bank
  pha
  lda #1
  jsr mmc1_set_bank
  jsr pc_stop
  pla
  jsr mmc1_set_bank
  jmp build_frame          ; Bank 0 restored before build_frame runs

; Verified Phase 1 entry-point trampolines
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


; ------------------------------------------------------------- Bank 1 & Bank 2 Phase 1 stubs
.segment "BANK1"
bank1_stub:
  lda #1
  ldx #'T'
  ldy #'R'
  rts

.segment "BANK1_RO"
bank1_sig: .byte "TRN1"

.segment "BANK2"
bank2_stub:
  lda #2
  ldx #'P'
  ldy #'Z'
  rts

.segment "BANK2_RO"
bank2_sig: .byte "PUZ2"

.segment "CODE"
