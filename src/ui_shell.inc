; Load the professor's sprite colors with the rest of the screen palette.
.macro tutor_colors
  .byte $0F, $17, $36, $00  ; hair, skin, glasses
  .byte $0F, $10, $30, $2C  ; shade, coat, scrubs
.endmacro

; The fixed bank serves Training, Puzzles, Records and the cutscene.
; Row attributes and strings remain in the calling bank.
.pushseg
.segment "RODATA"
ui_palette:
  ; PT1 ASCII and keycaps use ink 1, the S badge ink 2, frames ink 3.
  .byte $0F, $30, $38, $2C   ; pal 0: white text, cyan rules
  .byte $0F, $28, $38, $2C   ; pal 1: bright gold banner & highlights
  .byte $0F, $2C, $38, $2C   ; pal 2: bright cyan frame & section headers
  .byte $0F, $2A, $38, $2C   ; pal 3: bright green card / solved / stars
  ; Sprite palettes 0..3 (for mascot portraits)
  .byte $0F, $16, $28, $30
  .byte $0F, $12, $2C, $30
  tutor_colors

.segment "CODE"
; X selects a Training, Puzzle or Records screen. All start with
; the release guard active and use the returned zero for local state.
ui_enter_card:
  lda #3
  sta mode
  stx exp_screen
  lda #0
  sta exp_arm
  rts

; Write a tile and one space, or just a space. Leave A ready for padding.
ui_put_spaced:
  sta PPUDATA
ui_space:
  lda #' '
  sta PPUDATA
  rts

; One attribute row covers four lines of text. The low address byte
; and eight packed palette bytes follow JSR. Each pair of columns
; shares a palette for two lines, with button names in gold.
ui_strip:
  pla
  sta tmp0
  pla
  sta tmp1
  lda #$23
  sta PPUADDR
  ldy #1
  lda (tmp0),y
  sta PPUADDR
@copy:
  iny
  lda (tmp0),y
  sta PPUDATA
  cpy #9
  bne @copy
  clc
  lda tmp0
  adc #10
  sta tmp0
  bcc :+
  inc tmp1
:
  jmp (tmp0)

; X/Y point to eight row attributes in the active UI bank.
ui_card:
  jsr screen_off           ; preserves both halves of the pointer
ui_card_blank:
  stx exp_ui_ptr
  sty exp_ui_ptr+1
  jsr hide_sprites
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

; Number in A, single ASCII denominator in X.
ui_fifths:
  ldx #'5'
ui_ratio:
  ora #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  stx PPUDATA
  rts

; A = earned, Y = available. The first conversion preserves Y
; even across the 99/100 boundary on Records and the Puzzle list.
ui_progress:
  pha
  jsr preset_target
  tay
  pla
ui_total:
  jsr ui_put_count
  lda #'/'
  sta PPUDATA
  tya
  jmp ui_put_count

; Case headers, review cards and list totals all use at least two
; digits. Leave Y intact for callers walking a row of profile values.
ui_case_number:
  lda exp_puz_idx
ui_numbered_case:
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc ui_one_based
  beq :+
  cpx #PUZ_RELAY
  bcc @plusPage
  beq @relay
  adc #<(8-SLOT_FIRST)
  ldx #':'
  jmp ui_hundreds
@relay:
  ; Use the same split at case 901 as the live HUD.
  cmp #MAPPED_FIRST
  bcc @before901
  sbc #MAPPED_FIRST-1
  ldx #'9'
  jmp ui_hundreds
@before901:
  adc #57-RELAY_FIRST
  ldx #'7'
  jmp ui_hundreds
@plusPage:
  ldx #'5'
  clc
  adc #5
  bcc @plus
  ldx #'7'
  lda #56                  ; only case 756 carries
@plus:
  jmp ui_hundreds
:
  ldx #'2'
  clc
  adc #53
  bcc :+
  ldx #'4'
  adc #55                  ; wrap adds 256, write 400 + residual
:
  jmp ui_hundreds
ui_one_based:
  clc
  adc #1
ui_put_count:
  cmp #100
  bcc ui_put2d
  ldx #'0'
ui_hundreds:
  cmp #100
  bcc @put
  inx
  sbc #100
  cmp #100
  bcs ui_hundreds
@put:
  ; The case ID, solved, timed and S+ totals share this path.
  .assert PUZ_TOTAL < 1100, error, "thousands display"
  cpx #'9'+1
  bcc :+
  ldx #'1'
  stx PPUDATA
  dex
:
  stx PPUDATA
; Reuse the same decimal conversion as the live HUD. Y is preserved.
ui_put2d:
  jsr two_digits
  stx PPUDATA
  sta PPUDATA
  rts

; Show the same last lock that UP opens in the review. An earlier
; cascade can have higher totals. Neither a blocked spawn nor incoming
; debris adds a new entry to the drop history. Both UI calls preserve Y.
ui_last_drop:
  ldy exp_caps_used
  beq @done
  lda #11
  ldx #2
  jsr ui_set_rc
  ldx #0
@left:
  lda @lines,x
  sta PPUDATA
  inx
  cpx #@waves-@lines
  bcc @left
  lda trn_lines-1,y
  jsr ui_put2d
  ldx #0
@right:
  lda @waves,x
  sta PPUDATA
  inx
  cpx #@end-@waves
  bcc @right
  lda trn_waves-1,y
  jmp ui_put2d
@done:
  rts
@lines: .byte "LAST LINES: "
@waves: .byte " WAVES: "
@end:
  .assert @end-@lines+4 = 24, error, "last drop must end before the tutor"

ui_put_grade:
  cmp #7
  bcc :+
  lda #0
:
  tax
  lda ui_grade_chars,x
  sta PPUDATA
  rts
ui_grade_chars: .byte "-DCBA",$F4,$FF
.popseg
