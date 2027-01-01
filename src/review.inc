; In a valid bottle only a left half can precede a right half.
; It cannot wrap a row. The other partner cells must be upper halves.
; This leaves 16 codes including empty and all three colors.
.segment "BANK4"
review_low:
  .repeat 2, half
    .byte 0,1<<(4*half),2<<(4*half),3<<(4*half)
    .byte 0,4<<(4*half),5<<(4*half),6<<(4*half)
    .res 8
    .repeat 4, group
      .byte 0
      .repeat 3, color
        .if group = 0
          .byte (7+color) << (4*half)
        .elseif group = 3
          .byte (10+color) << (4*half)
        .else
          .byte (13+color) << (4*half)
        .endif
      .endrepeat
      .res 12
    .endrepeat
  .endrepeat
review_high = review_low+80

review_lock:
  ldx exp_caps_used
  cpx #6
  bcc review_encode
  ; Drop seven pairs a full lock with the live final board.
  ldx #127
:
  lda board1,x
  sta TRN_LAST,x
  dex
  bpl :-
  rts
review_after:
  ldx exp_caps_used
  cpx #6
  bcs @done
  txa
  ora #$80
  tax
  jsr review_encode
@done:
  ldx exp_caps_used
  rts
review_encode:
  jsr review_address
  ldy #0
  ; Keep the lock within its input frame, including cascade detection.
  .repeat 64,i
    ldx board1+i*2
    lda review_low,x
    ldx board1+i*2+1
    ora review_high,x
    sta (exp_ui_ptr),y
    iny
  .endrepeat
  rts

; X = zero-based drop, bit 7 selects AFTER.
review_address:
  txa
  and #7
  lsr
  clc
  adc #>TRN_HISTORY
  sta exp_ui_ptr+1
  txa
  asl
  txa
  ror
  ror
  and #$C0                 ; bit 7 is drop parity, bit 6 is AFTER
  sta exp_ui_ptr
  rts

review_read_lock:
  ldx trn_step
  dex
  jmp review_decode
review_read_after:
  lda trn_step
  jmp review_previous
review_read_compare:
  lda hint_turn
review_previous:
  sec
  sbc #1
  ora #$80
  tax
review_decode:
  jsr review_address
  ldy #0
  ldx #0
@next:
  lda (exp_ui_ptr),y
  pha
  and #15
  jsr @cell
  pla
  lsr
  lsr
  lsr
  lsr
  jsr @cell
  iny
  cpy #64
  bne @next
  lda #<board2
  sta exp_ui_ptr
  lda #>board2
  sta exp_ui_ptr+1
  rts
@cell:
  sty exp_tmp5
  tay
  lda @tiles,y
  cmp #$20
  bcc @store
  cmp #$40
  bcs @store
  cpx #0
  beq @store
  ldy board2-1,x
  cpy #$40
  bcc @store
  ora #$10
@store:
  sta board2,x
  inx
  ldy exp_tmp5
  rts
@tiles:
  .byte 0,1,2,3,5,6,7,$11,$12,$13,$41,$42,$43,$21,$22,$23
