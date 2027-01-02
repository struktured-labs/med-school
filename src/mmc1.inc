; =====================================================================
;  MMC1 (256 KB PRG = 16 x 16 KB, 8 KB CHR, 8 KB PRG-RAM $6000-$7FFF)
;  PRG mode 3: $8000-$BFFF switchable (Banks 0..14), $C000-$FFFF fixed (Bank 15)
;  NMI-safe atomic 5-write shift-register guard + cross-bank trampolines.
; =====================================================================

; Internal RAM state ($03FA-$03FC and $03FE are unallocated by game/menu/audio)
mmc1_bank      = $03FA     ; currently mapped switchable bank (0..14)
mmc1_busy      = $03FB     ; 1 while main thread is mid-5-write sequence
mmc1_nmi_hit   = $03FC     ; set by NMI if it interrupted an MMC1 write
mmc1_nmi_retries = $03FE   ; diagnostic counter: NMI-interrupted MMC1 retries

.segment "CODE"

; Cold boot only, NMI/IRQ disabled. Return A = X = 0.
mmc1_init:
  lda #$80
  sta $8000                ; reset shift register, lock PRG mode 3
  lda #$0E                 ; vertical mirror, fixed $C000, 8K CHR
  ldx #5
@control:
  sta $8000
  lsr a
  dex
  bne @control
  ldx #5                   ; A is now zero
@chr:
  sta $A000
  dex
  bne @chr
  sta mmc1_busy
  sta mmc1_nmi_hit
  sta mmc1_nmi_retries
  ; Fall through to map bank zero and enable PRG-RAM.

; Caller owns the serial port. Main sets busy before calling. Audio
; only enters from a non-nesting NMI after checking that busy is clear.
mmc1_write_prg:
  sta mmc1_bank
mmc1_shift_prg:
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

; Switch $8000-$BFFF to bank in A (0..14). Preserves X and Y.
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
  jsr mmc1_shift_prg       ; zero after shifting out all four bank bits
  sta mmc1_busy
  lda mmc1_nmi_hit
  beq @done
  inc mmc1_nmi_retries
  lda #$80
  sta $8000                ; clear any partial shifts written after NMI returned
  jmp @retry
@done:
  rts

; New vectors may select any switchable bank in Y. The callee returns
; through the fixed bank so even a nested call restores its caller.
bank_call_y:
  lda mmc1_bank
  pha
  tya
  jmp bank_enter

; These entries take no register arguments. Save the caller's bank
; on the stack so a Training study can call the preset decoder in turn.
call_pc_stop:
  ldx #0
  jsr bank_call
  jmp build_first_frame    ; restore queue headers borrowed by the chart
call_pc_start:
  ldx #2
  bne bank_call
call_pc_tick:
  ldx #4
  bne bank_call
call_case_review:
  ldx #6
  bne bank_call
call_exp_apply_preset:
  ldx #8
  bne bank_call
call_save_training_b2:
  ldx #10
  bne bank_call
call_record_1p_score:
  ldx #12
  bne bank_call
call_msr_tick:
  ldy #4
  ldx #14
  jmp bank_call_y
bank_call:
  lda mmc1_bank
  pha
  cpx #8
  lda #1
  adc #0
bank_enter:
  jsr mmc1_set_bank
  jsr bank_invoke
  pla
  jmp mmc1_set_bank
bank_invoke:
  ; RTS adds one to the popped address. Leave the real return
  ; address underneath it, without borrowing any UI scratch bytes.
  lda bank_targets+1,x
  pha
  lda bank_targets,x
  pha
  rts
bank_targets:
  .word pc_stop-1, pc_start-1, pc_tick-1, trn_study-1
  .word apply_preset_b2-1, exp_save_training_b2-1, exp_record_1p_score-1, msr_tick-1
CASE_DATA_VECTOR = * - bank_targets
  .word puz_fetch-1
FIELD_TIME_VECTOR = * - bank_targets
  .word field_threshold-1
CASE_CHART_VECTOR = * - bank_targets
  .word puz_chart_line-1
CASE_CUE_VECTOR = * - bank_targets
  .word puz_compare_cue-1
