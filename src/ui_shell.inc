; Keep one local copy in each switchable bank. Drawing never changes banks.
.macro ui_shell set_rc, divider, draw_shell
  .local hline, sides
; Set PPUADDR to $2000 + A*32 + X. Preserve X and Y.
set_rc:
  stx exp_tmp0
  pha
  lsr
  lsr
  lsr
  ora #$20
  sta PPUADDR
  pla
  .repeat 5
    asl
  .endrepeat
  ora exp_tmp0
  sta PPUADDR
  clc
  rts

divider:
  ldx #UI_ML
  ldy #UI_MR
hline:
  stx exp_tmp4
  ldx #1
  jsr set_rc
  lda exp_tmp4
  sta PPUDATA
  lda #UI_H
  ldx #28
@fill:
  sta PPUDATA
  dex
  bne @fill
  sty PPUDATA
  rts

draw_shell:
  lda #1
  ldx #UI_TL
  ldy #UI_TR
  jsr hline
  ldy #2
sides:
  tya
  ldx #1
  jsr set_rc
  lda #UI_V
  sta PPUDATA
  tya
  ldx #30
  jsr set_rc
  lda #UI_V
  sta PPUDATA
  iny
  cpy #28
  bne sides
  lda #3
  jsr divider
  lda #28
  ldx #UI_BL
  ldy #UI_BR
  jmp hline
.endmacro
