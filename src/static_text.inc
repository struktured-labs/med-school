; Static text targets nametable 0 and a string in the resident PRG bank.
; Store the two variable nametable page bits beside the six PRG page bits.
.macro label_entry row, col, msg
  .assert row >= 0 .and row < 30 .and col >= 0 .and col < 32, error, "label outside nametable"
  .assert msg >= $8000 .and msg < $C000, lderror, "label outside switchable bank"
  .byte <(32*row + col), ((>msg & $3F) << 2) | (row >> 3), <msg
.endmacro

; Literal nametable addresses need no row math. Rows 30 and 31
; also address the attribute table. Use ui_set_rc for dynamic positions.
.macro ui_position row, col
  .assert row >= 0 .and row < 32 .and col >= 0 .and col < 32, error, "bad PPU position"
  ; The entry point supplies the high byte for each eight-row band.
  jsr ui_position_20 + 4*(row >> 3)
  .byte <(32*row + col)
.endmacro

; A label call is JSR b1_at or b2_at followed by the three bytes
; above. Both bank-local routines call this helper before printing.
; The outer JSR's saved PC is at SP+3 and SP+4. Advance it past the
; arguments, retaining the original PC for indexed reads across pages.
.pushseg
.segment "CODE"
ui_inline_label:
  tsx
  lda $0103,x
  sta exp_ui_ptr
  clc
  adc #3
  sta $0103,x
  lda $0104,x
  sta exp_ui_ptr+1
  adc #0
  sta $0104,x
  ldy #2
  lda (exp_ui_ptr),y
  pha
  and #3
  ora #$20
  sta PPUADDR
  dey
  lda (exp_ui_ptr),y
  sta PPUADDR
  ldy #3
  lda (exp_ui_ptr),y
  sta exp_ui_ptr
  pla
  lsr
  lsr
  ora #$80
  sta exp_ui_ptr+1
  rts

; Only the low byte follows JSR. Preserve the string pointer and Y
; while advancing the saved return PC past that byte.
ui_position_20:
  .repeat 3, page
    lda #$20+page
    bne ui_position_write
  .endrepeat
  .assert *-ui_position_20 = 12, error, "position entry spacing"
  lda #$23
ui_position_write:
  .assert tmp1 = tmp0 + 1, error, "inline address pointer"
  sta PPUADDR
  tya
  tax
  pla
  sta tmp0
  pla
  sta tmp1
  ldy #1
  lda (tmp0),y
  sta PPUADDR
  txa
  tay
  lda tmp0
  clc
  adc #2
  sta tmp0
  bcc :+
  inc tmp1
  clc
:
  jmp (tmp0)
.popseg
