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

; Load the professor's sprite colors with the rest of the screen palette.
.macro tutor_colors
  .byte $0F, $17, $36, $00  ; hair, skin, glasses
  .byte $0F, $10, $30, $2C  ; shade, coat, scrubs
.endmacro

; Each bank and the gameplay RAM image get a local entry point. X/Y = screen position,
; A = first tile ($F4 idle or $FA cheering). Cards start at sprite 0, NEXT at 16.
.macro draw_tutor draw, first_sprite
draw:
  stx exp_tmp1
  sty exp_tmp2
  sta exp_tmp4
  ldx #(first_sprite * 4)
  ldy #0
@next:
  lda @rows,y
  clc
  adc exp_tmp2
  sta oam,x
  lda exp_tmp4
  sta oam+1,x
  inc exp_tmp4
  cpy #4
  lda #2
  adc #0                  ; palette 3 for the bottom pair
  sta oam+2,x
  tya
  and #1
  asl
  asl
  asl                     ; 0 or 8, carry clear
  adc exp_tmp1
  sta oam+3,x
  inx
  inx
  inx
  inx
  iny
  cpy #6
  bcc @next
  rts
@rows:
  .byte $FF,$FF,7,7,15,15 ; OAM stores screen Y minus one
.endmacro

; Hold Fire ends at the first match. Both maxima therefore describe
; the same finishing lock, including simultaneous and cascading clears.
.macro finish_stats draw, put2, lines_label, waves_label
  draw 11, 5, lines_label
  lda exp_max_lines
  jsr put2
  draw 11, 16, waves_label
  lda exp_max_chain
  jsr put2
.endmacro
