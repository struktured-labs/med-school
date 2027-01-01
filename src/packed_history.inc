; Five nibbles in the reserved bits of five original puzzle records.
; Bits 7 and 0..2 still belong to the original case. The five parallel
; arrays hold solved/grade, attempted+time high and time low. Encodings
; are identical to the two other expansion sets after unpacking.
.segment "BANK2"
.assert PACK_START <= SV_PUZ_BASE, error, "packed grade bias"
; From case 325 on, one reserved grade nibble per case. Each clock
; occupies four high nibbles of the corresponding Training record.
PACK_USED = (SPLIT_START-PACK_START)*5
SHARED_START = SPLIT_START + PUZ_COUNT - PACK_USED
PAIR_START = SPLIT_START + TRN_LESSONS
.assert FIELD_COUNT <= SHARED_START+FIELD_SET, error, "packed grade capacity"
.assert FIELD_COUNT <= PAIR_START+5, error, "packed time capacity"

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
  ; When the original 252 grade nibbles are full, use the same
  ; reserved bits of the first 18 expansion grades.
  cpy #SHARED_START
  bcc :+
  jsr field_page
  sta exp_ui_ptr+1
  lda #FIELD_GRADE-SHARED_START
  sta exp_ui_ptr
  rts
:
  clc
  adc puz_page
  sta exp_ui_ptr+1
  ; Index Y is local to the whole expansion. The second packed set
  ; starts 90 bytes later while its logical index advances only 18.
  cpy #SPLIT_START
  bcc :+
  inc exp_ui_ptr+1
  lda #<(SV_PUZ_BASE+PACK_USED-SPLIT_START)
  sta exp_ui_ptr
  rts
:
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
  cpy #SPLIT_START
  bcs split_high
  jsr packed_active
  jsr packed_step
  jmp packed_byte
:
  jsr puz_attempt_page
  jmp b2_page_keep_x

; Keep X intact for the six-grade strip. Select the side from FALL,
; independent of the last Training session. Only the inactive slot
; is ever written. The four low nibbles still belong to Training.
split_high:
  lda sram_slot_ptr+1
  jsr split_pointer
  bcc split_read
  lda (exp_ui_ptr),y
  rts

split_target:
  lda sram_target_ptr+1
; Carry set for the last five clocks per side. These use whole
; bytes in zero-filled gaps of the v1 slot, high byte first.
split_pointer:
  sta exp_ui_ptr+1
  cpy #PAIR_START
  bcc @training
  lda puz_page
  beq :+
  tya
  adc #4                 ; carry still set, skip five NORMAL pairs
  tay
:
  lda @lo-PAIR_START,y
  sta exp_ui_ptr
  lda @hi-PAIR_START,y
  clc
  adc exp_ui_ptr+1
  sta exp_ui_ptr+1
  ldy #0
  sec
  rts
@lo: .lobytes $40E,$410,$412,$417,$419, $41B,$41D,$5BC,$5BE,$7FC
@hi: .hibytes $40E,$410,$412,$417,$419, $41B,$41D,$5BC,$5BE,$7FC
@training:
  txa
  pha
  tya
  sec
  sbc #SPLIT_START
  tax
  lda exp_ui_ptr+1
  ldy puz_page
  beq :+
  clc
  adc #TRN_MIRROR_PAGE
:
  cpx #TRN_FIRST_PAGE
  adc #0
  jsr trn_record_page
  pla
  tax
  clc
  rts

; High time byte comes first (0 unseen, 1 tried, 2+ timed).
; Each helper leaves Y on the second nibble.
split_read:
  lda (exp_ui_ptr),y
  and #$F0
  sta exp_tmp2
  iny
  lda (exp_ui_ptr),y
  lsr
  lsr
  lsr
  lsr
  ora exp_tmp2
  rts

split_store:
  pha
  jsr split_put
  iny
  pla
  asl
  asl
  asl
  asl
split_put:
  eor (exp_ui_ptr),y
  and #$F0
  eor (exp_ui_ptr),y
  sta (exp_ui_ptr),y
  rts

split_attempt:
  jsr split_target
  bcc @shared
  lda (exp_ui_ptr),y
  bne :+
  lda #1
  sta (exp_ui_ptr),y
  jmp sram_commit_save
@shared:
  jsr split_read
  bne :+
  dey
  lda #1
  jsr split_store
:
  jmp sram_commit_save

split_save_time:
  jsr split_target
  bcc @shared
  lda gframe+1
  adc #1                 ; carry set, add the two status codes
  sta (exp_ui_ptr),y
  iny
  lda gframe
  sta (exp_ui_ptr),y
  rts
@shared:
  lda gframe+1
  clc
  adc #2
  jsr split_store
  iny
  lda gframe
  jmp split_store
