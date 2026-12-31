; Static text targets nametable 0 and a string in the resident PRG bank.
; Store the two variable nametable page bits beside the six PRG page bits.
.macro label_entry row, col, msg
  .assert row >= 0 .and row < 30 .and col >= 0 .and col < 32, error, "label outside nametable"
  .assert msg >= $8000 .and msg < $C000, lderror, "label outside switchable bank"
  .byte <(32*row + col), ((>msg & $3F) << 2) | (row >> 3), <msg
.endmacro

.macro label_address table
  lda table+1,x
  and #3
  ora #$20
  sta PPUADDR
  lda table,x
  sta PPUADDR
  lda table+2,x
  sta exp_ui_ptr
  lda table+1,x
  lsr
  lsr
  ora #$80
  sta exp_ui_ptr+1
.endmacro
