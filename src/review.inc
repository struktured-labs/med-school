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
; Presets have no CPU player. Use the bottom of the stack page for
; the first lock and AFTER. The sixth lock gets the remaining 56
; unused queue bytes and eight more bytes below the live stack.
REVIEW_SHORT = pills+8
REVIEW_TAIL = TRN_HISTORY+128
.assert REVIEW_SHORT+56 = pills+64, error, "review queue split"
review_tail:
  lda exp_ui_ptr+1
  cmp #>REVIEW_SHORT
  bne @done
  lda exp_ui_ptr
  cmp #<REVIEW_SHORT
  bne @done
  lda #<(REVIEW_TAIL-56)
  sta exp_ui_ptr
  lda #>(REVIEW_TAIL-56)
  sta exp_ui_ptr+1
@done:
  rts

review_encode:
  jsr review_address
  ldy #0
  ; Keep the lock within its input frame, including cascade detection.
  .repeat 64,i
    .if i = 56
      jsr review_tail
    .endif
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
  ; The first three drops need both boards because Training can
  ; deliver junk between locks. The first uses the two volatile
  ; planner buffers. Drop two replaces the uncompressed opening in mask2,
  ; and drop three uses the unused second tile buffer.
  ; A preset never consumes more than eight entries of the queue.
  ; Later locks replace the preceding AFTER. Only Training goes
  ; past five and uses the split buffer for the sixth lock.
  txa
  asl
  adc #0
  ldy exp_mode
  cpy #EXP_PUZZLE
  bne :+
  adc #12                  ; carry set, skip 13 training entries
:
  tay
  lda @pages,y
  sta exp_ui_ptr+1
  lda @offsets,y
  sta exp_ui_ptr
  rts
  .macro review_table
    review_emit TRN_HISTORY,TRN_HISTORY+64,mask2,mask2+64
    review_emit tile2,tile2+64,pills+64,TRN_LAST+64,TRN_LAST+64,REVIEW_SHORT
    review_emit REVIEW_SHORT,TRN_LAST,TRN_LAST
    ; Puzzle movement scoring uses all the planner masks. Keep
    ; the first pair of boards in tile2. There are no junk volleys,
    ; so each lock after the second can replace the previous AFTER.
    review_emit tile2,tile2+64,mask2,mask2+64,mask2+64
    review_emit pills+64,pills+64,TRN_LAST+64,TRN_LAST+64,REVIEW_SHORT
  .endmacro
@pages:
  .define review_emit .hibytes
  review_table
  .undefine review_emit
@offsets:
  .define review_emit .lobytes
  review_table
  .undefine review_emit
  .delmacro review_table

review_read_lock:
  ldx trn_step
  beq review_opening
  dex
  jmp review_decode
review_read_compare:
  lda hint_turn
  bne review_resolved
review_opening:
  ; Until the second lock the raw preset is still present. No
  ; volley precedes lock one, so removing its pair recovers BEFORE.
  lda exp_caps_used
  cmp #2
  bcs :+
  lda #<mask2
  sta exp_ui_ptr
  lda #>mask2
  sta exp_ui_ptr+1
  rts
:
  ldx #0
  jsr review_decode
  ldy #0
  beq review_remove
review_read_after:
  lda trn_step
review_resolved:
  ldx exp_mode
  cpx #EXP_PUZZLE
  bne :+
  cmp #2
  bcs @check
:
  cmp #4
@check:
  bcc review_previous
  cmp exp_caps_used
  bcs review_previous
  ; After volley three the next lock adds just the new pair.
  ; Recover the preceding snapshot by removing that actual link.
  pha
  jsr review_previous
  pla
  tay
review_remove:
  lda trn_row,y
  asl
  asl
  asl
  clc
  adc trn_col,y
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
  cpy #56
  bne :+
  jsr review_tail
:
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
