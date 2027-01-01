; Five nibbles in the reserved bits of five original puzzle records.
; Bits 7 and 0..2 still belong to the original case. The five parallel
; arrays hold solved/grade, attempted+time high and time low. Encodings
; are identical to the two other expansion sets after unpacking.
.segment "BANK2"
.assert PACK_START <= SV_PUZ_BASE, error, "packed grade bias"
.assert (FIELD_COUNT-PACK_START)*5 <= PUZ_COUNT, error, "packed save capacity"

; Test the file before interpreting a local case number in Y.
packed_case:
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bne @original
  cpy #PACK_START
  rts
@original:
  clc
  rts

packed_grade:
  jsr packed_active
packed_read_grade:
  jsr packed_nibble
  cmp #8
  bcc :+
  and #7
  ora #$80
:
  and #$87             ; return the sign of the grade even for zero
  rts

packed_active:
  lda sram_slot_ptr+1
  bne packed_ptr
packed_target:
  lda sram_target_ptr+1
packed_ptr:
  clc
  adc puz_page
  sta exp_ui_ptr+1
  ; Index Y is local to the whole expansion. The second packed set
  ; starts 90 bytes later while its logical index advances only 18.
  cpy #FORK_START
  lda #SV_PUZ_BASE-PACK_START
  bcc :+
  adc #4*FIELD_SET-1
:
  sta exp_ui_ptr
  rts

packed_step:
  tya
  clc
  adc #FIELD_SET
  tay
  rts

packed_byte:
  jsr packed_nibble
  sta exp_tmp2
  jsr packed_step
  jsr packed_nibble
  asl
  asl
  asl
  asl
  ora exp_tmp2
  rts
packed_nibble:
  lda (exp_ui_ptr),y
  and #$78
  lsr
  lsr
  lsr
  rts

packed_store:
  pha
  jsr packed_put
  jsr packed_step
  pla
  lsr
  lsr
  lsr
  lsr
packed_put:
  asl
  asl
  asl
  eor (exp_ui_ptr),y
  and #$78
  eor (exp_ui_ptr),y
  sta (exp_ui_ptr),y
  rts

; All three users either reload Y or continue at the low time byte.
puz_high:
  jsr packed_case
  bcc :+
  jsr packed_active
  jsr packed_step
  jmp packed_byte
:
  jsr puz_attempt_page
  jmp b2_page_keep_x
