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
  jmp review_encode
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
  ; Drops 1-4 use the same two volatile pages as the CPU planner.
  ; Presets have no second player. Reuse that tile buffer for drop
  ; five. Only Training reaches six, so route hints are idle then.
  txa
  and #7
  tay
  lda @page,y
  sta exp_ui_ptr+1
  txa
  bpl :+
  lda @after,y
  bne @store
:
  lda @lock,y
@store:
  sta exp_ui_ptr
  rts
@page:  .hibytes TRN_HISTORY,TRN_HISTORY,TRN_HISTORY+$100,TRN_HISTORY+$100,tile2,TRN_LAST,TRN_LAST
@lock:  .byte $00,$80,$00,$80,<tile2,<TRN_LAST,<(TRN_LAST+64)
@after: .byte $40,$C0,$40,$C0,<(tile2+64),<(TRN_LAST+64)

review_read_lock:
  ldx trn_step
  dex
  jmp review_decode
review_read_after:
  lda trn_step
  cmp #6
  bne review_previous
  jsr review_previous
  lda exp_caps_used
  cmp #7
  bne @done
  ; LOCKED 7 replaces AFTER 6. There are no Training volleys
  ; after drop three. Remove the actual last pair before display.
  lda trn_row+6
  asl
  asl
  asl
  clc
  adc trn_col+6
  sec
  sbc #9
  tax
  lda board2,x
  and #$F0
  pha
  lda #0
  sta board2,x
  pla
  beq @done                 ; clipped above the neck
  cmp #$40
  bne @up
  inx
  bne @erase
@up:
  txa
  sec
  sbc #8
  tax
@erase:
  lda #0
  sta board2,x
@done:
  rts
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
