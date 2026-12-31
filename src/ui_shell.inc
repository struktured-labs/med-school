; Load the professor's sprite colors with the rest of the screen palette.
.macro tutor_colors
  .byte $0F, $17, $36, $00  ; hair, skin, glasses
  .byte $0F, $10, $30, $2C  ; shade, coat, scrubs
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

; The fixed bank serves Training, Puzzles, Records and the cutscene.
; Row attributes and strings remain in the calling bank.
.pushseg
.segment "RODATA"
ui_palette:
  ; BG palettes 0..3 (PT1 ASCII uses color 1, frames use color 3)
  .byte $0F, $30, $28, $30   ; pal 0: crisp bright white text & frames
  .byte $0F, $28, $30, $28   ; pal 1: bright gold banner & highlights
  .byte $0F, $2C, $30, $2C   ; pal 2: bright cyan frame & section headers
  .byte $0F, $2A, $30, $2A   ; pal 3: bright green card / solved / stars
  ; Sprite palettes 0..3 (for mascot portraits)
  .byte $0F, $16, $28, $30
  .byte $0F, $12, $2C, $30
  tutor_colors

.segment "CODE"
; X/Y point to eight row attributes in the active UI bank.
ui_card:
  jsr screen_off           ; preserves both halves of the pointer
  stx exp_ui_ptr
  sty exp_ui_ptr+1
  jsr hide_sprites
  jsr ui_load_palette
  jsr ui_blank
  jsr ui_row_palettes
  jmp ui_draw_shell
ui_blank:
  bit PPUSTATUS
  lda #$20
  sta PPUADDR
  lda #0
  sta PPUADDR
  ; Five tiles per iteration keep a full sixteen-title picker redraw
  ; inside the input window even when the compressed text crosses pages.
  ldx #192
  lda #' '
@clear:
.repeat 5
  sta PPUDATA
.endrepeat
  dex
  bne @clear
  ldy #0
  rts
ui_row_palettes:
@at:
  lda (exp_ui_ptr),y
  ldx #8
@fill:
  sta PPUDATA
  dex
  bne @fill
  iny
  cpy #8
  bne @at
  rts

; Set PPUADDR to $2000 + A*32 + X. Preserve X and Y.
ui_set_rc:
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

ui_divider:
  ldx #UI_ML
  ldy #UI_MR
ui_hline:
  stx exp_tmp4
  ldx #1
  jsr ui_set_rc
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

ui_draw_shell:
  lda #1
  ldx #UI_TL
  ldy #UI_TR
  jsr ui_hline
  ldy #2
ui_sides:
  tya
  ldx #1
  jsr ui_set_rc
  lda #UI_V
  sta PPUDATA
  tya
  ldx #30
  jsr ui_set_rc
  lda #UI_V
  sta PPUDATA
  iny
  cpy #28
  bne ui_sides
  lda #3
  jsr ui_divider
  lda #28
  ldx #UI_BL
  ldy #UI_BR
  jmp ui_hline
; Reuse the same decimal conversion as the live HUD. Y is preserved.
ui_put2d:
  jsr two_digits
  stx PPUDATA
  sta PPUDATA
  rts

ui_put_grade:
  cmp #6
  bcc :+
  lda #0
:
  tax
  lda ui_grade_chars,x
  sta PPUDATA
  rts
ui_grade_chars: .byte "-DCBAS"
.popseg
