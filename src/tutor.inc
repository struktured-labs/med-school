; =====================================================================
;  Cartoon professor tutor avatar (Training Mode + Puzzle Mode)
;  Original art: 16x24 (2x3 tiles), three poses, CHR sprite tiles $F4-$FF.
;    idle/talking  $F4 TL $F5 TR $F6 ML $F7 MR $F8 BL $F9 BR
;    cheering      $FA TL $FB TR $FC ML $FD MR $FE BL $FF BR
;  Head rows use sprite palette 2, body row sprite palette 3. Those two
;  sprite palettes are unused by the game, so the tutor sets its own colours
;  (auburn hair, skin, grey glasses outline; white coat, teal scrubs).
;
;  The cards use a fixed-bank trampoline. Gameplay already runs in Bank 0.
; =====================================================================

.pushseg
.segment "CODE"
; A = saved grade. Y = 0 requests the result layout in Bank 0.
call_result_tutor:
  ldy #0
; A = first tile, X/Y = screen position. mmc1_set_bank preserves X/Y.
call_card_tutor:
  sta exp_tmp4
  lda mmc1_bank
  pha
  lda #0
  jsr mmc1_set_bank
  jsr tutor_card
  pla
  jmp mmc1_set_bank

.segment "BANK0"
TUTOR_HUD = 51             ; hud_1p terminates hudbuf here
tutor_game:
  ; refresh the tutor sprite palettes through the vblank HUD upload list
  ldx #11
@p:
  lda tutor_palette,x
  sta hudbuf+TUTOR_HUD,x
  dex
  bpl @p

  ; One-pixel teaching bob, with an extra bounce during clears and wins.
  ; Keep the high bounce below NEXT and clear of the preview pair.
  ldy #44
  lda nmi_count
  and #16
  beq :+
  dey
:
  ldx #212
  lda P1::state
  cmp #ST_CLEARWAIT
  beq @cheer
  cmp #ST_WIN
  beq @cheer
  lda #$F4
  bne @pose
@cheer:
  lda nmi_count
  and #8
  beq :+
  dey
  dey
  dey
:
  lda #$F4+6
@pose:
  sta exp_tmp4
  stx exp_tmp1
  ldx #16*4                ; NEXT box starts at sprite 16
  bne tutor_emit
; Both result cards share rows 13 and 14. The grade sits two
; columns farther right on the puzzle card. Omit BEST on ties.
tutor_card:
  tya
  bne @place
  jsr tutor_feedback
  lda exp_grade
  pha
  lda #13
  ldy #5
@line:
  ldx #5
  jsr ui_set_rc            ; clears carry
  lda exp_screen
  adc #9
  tax
  .assert ESCR_TRN_RES+9 = 12 .and ESCR_PUZ_RES+9 = 14, error, "grade columns"
@print:
  lda @label,y
  sta PPUDATA
  iny
  dex
  bne @print
  pla
  jsr ui_put_grade         ; preserves Y
  cpy #17                  ; 17/19 after GRADE, 12/14 after BEST GRADE
  bcc @pose
  lda exp_tmp4
  cmp #7
  bcs @pose
  cmp exp_grade
  bcc @pose
  beq @pose
  pha
  lda #14
  ldy #0
  beq @line
@label: .byte "BEST GRADE:        "
@tiles: .byte $FA,$F4
@pose:
  ldx exp_result
  lda @tiles-1,x
  sta exp_tmp4
  ldx #208
  ldy #72
  jsr @place
  lda exp_result
  lsr
  bcs :+                    ; result 1 cheers, 2 looks worried
  ldx #$FA
  stx oam+9
  inx
  stx oam+13
:
  rts
@place:
  stx exp_tmp1
  ldx #0
tutor_emit:
  sty exp_tmp2
  ldy #0
@next:
  lda @rows,y
  clc
  adc exp_tmp2
  sta oam,x
  lda exp_tmp4
  cpy #2
  bcs :+
  cmp #$FA
  bcc :+
  sbc #6                   ; cheering uses the same hair
:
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
tutor_palette:
  .byte 8, $3F, $18
  tutor_colors
  .byte 0

; The shortcut refers to the first failed goal, independent of the
; recommended route. Y starts at zero. Preserve exp_tmp4 for BEST.
tutor_feedback:
  lda first_miss
  beq tutor_neck
  lda #9
  ldx exp_screen
  cpx #ESCR_PUZ_RES
  beq :+
  lda #12                  ; Puzzle uses this row for the germ count
:
  ldx #5
  jsr ui_set_rc
@copy:
  lda @label,y
  sta PPUDATA
  iny
  cpy #18
  bcc @copy
  lda first_miss
  jmp ui_put2d
@label: .byte "DOWN: MISSED DROP "

; Point out the highest obstruction, reading left to right.
tutor_neck:
  lda exp_obj_type
  cmp #OBJ_NECK_CLR
  bne @done
@scan:
  ldx @cells,y
  lda board1,x
  bne @found
  iny
  cpy #8
  bcc @scan
@done:
  rts
@cells:
  .byte 3,4,11,12,19,20,27,28
@found:
  lda #9
  ldx #5
  jsr ui_set_rc
  ldx #0
@print:
  lda @msg,x
  cpx #13
  bne :+
  tya
  and #1
  ora #'4'
:
  sta PPUDATA
  inx
  cpx #19
  bcc @print
  tya
  lsr
  clc
  adc #'1'
  sta PPUDATA
  rts
@msg: .byte "BLOCK AT COL   ROW "
.popseg
