; Static text targets nametable 0 and a string in the resident PRG bank.
; Store the two variable nametable page bits beside the six PRG page bits.
.macro label_entry row, col, msg
  .assert row >= 0 .and row < 30 .and col >= 0 .and col < 32, error, "label outside nametable"
  .assert msg >= $8000 .and msg < $C000, lderror, "label outside switchable bank"
  .byte <(32*row + col), ((>msg & $3F) << 2) | (row >> 3), <msg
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
.popseg
