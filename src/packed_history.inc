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
FLAG_START = SHARED_START + FIELD_SET
TAIL_START = FLAG_START + 14
.assert FLAG_START = PAIR_START+5, error, "paired clock boundary"
CROSS_START = TAIL_START+4
CROSS_LAST = CROSS_START+17
EXT_START = CROSS_LAST+1
EXT_CAPACITY = 102
.assert GRAVITY_FIRST + FIELD_SET = PLUS_END, error, "extra case count"
END_FIRST = EXT_START + EXT_CAPACITY - PLUS_BIAS
.assert MORE_FIRST = END_FIRST+END_CASES, error, "last clock outside profile"
.assert SV_END_GRADES+END_CASES = SV_END_CLOCKS, error, "grade overlap"
.assert SV_END_CLOCKS+4*END_CASES = SV_END_TAG, error, "clock overlap"
.assert SV_END_TAG+2 <= SV_TRN_BASE, error, "tag overlaps Training"

; Test the file before interpreting a local case number in Y.
is_extension:
  cpy #EXT_START
  bcs @done
  .assert PLUS_FIRST = 0, error, "extension page base"
  pha
  lda exp_puz_cat
  cmp #PUZ_PLUS
  pla
@done:
  rts

; Extra grade bytes come first, then 18 big-endian times per mode.
; X is live while counting grades and drawing the six-case strip.
; For 10.2 address old extension records in A on both generations.
; Keep physical selection for Sweep and for the mapped directory.
wide_side:
  pha
  lda sram_active_version
  cmp #WIDE_VER
  pla
  bcc :+
  lda #0
:
  rts
more_slot:
  pha
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc @shared
  bne @physical
  cpy #SWEEP_FIRST
  bcs @physical
@shared:
  pla
  jsr wide_side
  jmp @select
@physical:
  pla
@select:
  ; The entire fourth page uses the journal, even at local IDs
  ; that address older clock storage on the preceding page.
  pha
  lda exp_puz_cat
  cmp #PUZ_RELAY
  bcs :+
  cmp #PUZ_PLUS
  bcc :+
  cpy #MORE_FIRST
:
  pla
  bcc @old
  cmp #1
  lda #0
  ror
  sta exp_ui_ptr
  lda #>SRAM_MORE_A
  sta exp_ui_ptr+1
  sec
@old:
  rts

split_or_plus:
  cpy #SPLIT_START
  bcs :+
  lda exp_puz_cat
  cmp #PUZ_PLUS
:
  rts

packed_case:
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc @done
  cmp #PUZ_PLUS
  bcs @done
  cpy #PACK_START
@done:
  rts

packed_grade:
  jsr packed_active
packed_read_grade:
  jsr packed_nibble
  pha
  lda sram_active_version
  cmp #SRAM_FLIP
  pla
  bcc :+
  jmp compact_mark
:
  cmp #8
  bcc :+
  and #7
  ora #$80
:
  and #$87             ; return the sign of the grade even for zero
  rts

; Each journal file holds 18 grade bytes and two sets of clocks.
; Return its base in exp_ui_ptr and the local case in A. X and Y
; stay live for the full-catalog counter and the picker strip.
journal_file:
  lda sram_active_version
  cmp #POOL_VER
  bcc @flat
  txa
  pha
  jsr mapped_file
  tya
  sec
  sbc journal_base,x
  sta $7806
  pla
  tax
  lda $7806
  rts
@flat:
  lda exp_ui_ptr
  bmi :+
  lda #>SV10_FIRST
  sta exp_ui_ptr+1
  lda #<SV10_FIRST
  bne @base
:
  lda #>SV10_SECOND
  sta exp_ui_ptr+1
  lda #<SV10_SECOND
@base:
  sta exp_ui_ptr
  lda exp_puz_cat
  cmp #PUZ_RELAY
  tya
  bcc :+
  sbc #<(RELAY_FIRST-4*FIELD_SET)
  jmp @split
:
  sbc #SALVAGE_FIRST-1
@split:
  cmp #FIELD_SET
  bcc @done
  sbc #FIELD_SET
  pha
  lda exp_ui_ptr
  clc
  adc #5*FIELD_SET
  sta exp_ui_ptr
  bcc :+
  inc exp_ui_ptr+1
:
  pla
  jmp @split
@done:
  rts
; Y is the page-local case. Return X = logical file, pointer to
; the physical file. $7806 is driver scratch outside boot and v10_store.
mapped_file:
  jsr journal_number
  cpx #19
  bcc @mapped
  ; Shared extension files have fixed addresses on both generations.
  lda wide_lo-19,x
  sta exp_ui_ptr
  lda wide_hi-19,x
  sta exp_ui_ptr+1
  rts
@mapped:
  txa
  pha
  bit exp_ui_ptr
  bmi @b
  lda POOL_A,x
  jmp @slot
@b:
  lda POOL_B,x
@slot:
  tax
  lda pool_lo,x
  sta exp_ui_ptr
  lda pool_hi,x
  sta exp_ui_ptr+1
  pla
  tax
  rts
pool_addresses
wide_lo: .lobytes SRAM_EXT_B, SRAM_EXT_B+90, SRAM_EXT_B+180, SRAM_EXT_B+270
wide_hi: .hibytes SRAM_EXT_B, SRAM_EXT_B+90, SRAM_EXT_B+180, SRAM_EXT_B+270
.assert wide_hi-wide_lo = SLOT_COUNT/FIELD_SET-1, error, "shared file addresses"
journal_base:
  .repeat 4,i
    .byte SALVAGE_FIRST+18*i
  .endrepeat
  .repeat RELAY_COUNT/18,i
    .byte RELAY_FIRST+18*i
  .endrepeat

  .repeat SLOT_COUNT/FIELD_SET,i
    .byte SLOT_FIRST+FIELD_SET*i
  .endrepeat
.assert (4*FIELD_SET+RELAY_COUNT+SLOT_COUNT)*5 <= 27*90, error, "case pool full"
ext_active:
  lda sram_active
ext_grade_ptr:
  jsr more_slot
  bcc @old
  ; The fourth picker page is entirely journal-backed. Its low
  ; indices overlap earlier storage on the third page.
  lda exp_puz_cat
  cmp #PUZ_RELAY
  bcs @journal
  cpy #SALVAGE_FIRST
  bcc :+
@journal:
  jsr journal_file
  clc
  adc exp_ui_ptr
  bcc @local
  inc exp_ui_ptr+1
@local:
  sty exp_ui_ptr
  sec
  sbc exp_ui_ptr
  jmp @grade
:
  cpy #SWEEP_FIRST
  bcc :+
  jsr sweep_slot
  sec
  sbc #SWEEP_FIRST
  jmp @grade
:
  cpy #SPAN_FIRST
  bcc @earlier
  jsr span_slot
  bcc @span
  cpy #TRIAGE_FIRST
  bcc :+
  lda #0
  sbc #TRIAGE_FIRST
  jmp @grade
:
  sec
  sbc #TURN_FIRST
  jmp @grade
@span:
  sec
  sbc #SPAN_FIRST
  jmp @grade
@earlier:
  cpy #THREE_FIRST
  lda exp_ui_ptr
  bcs @three
  sbc #MORE_FIRST-1
  jmp @grade
@three:
  adc #90-THREE_FIRST-1
  sec
@grade:
  sta exp_ui_ptr
  bcs :+
  dec exp_ui_ptr+1
:
  rts
@old:
  jsr tail_slot
  bcc @extension
  jsr tail_tag
  bne blank_grades
  .assert SV_END_GRADES >= END_FIRST, error, "tail grade bias"
  lda #<(SV_END_GRADES-END_FIRST)
  sta exp_ui_ptr
  rts
@extension:
  asl
  clc
  adc #>SRAM_EXT_A-1
  sta exp_ui_ptr+1
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc :+
  .assert PLUS_BIAS >= EXT_START, error, "PLUS grade base"
  inc exp_ui_ptr+1
  lda #PLUS_BIAS-EXT_START
  jmp @base
:
  lda #<-EXT_START
@base:
  sta exp_ui_ptr
  rts
packed_active:
  jsr is_extension
  bcc :+
  jsr ext_present
  bcc blank_grades
  jmp ext_active
blank_grades:
  ; Every scanner advances Y from its starting point to the next
  ; record boundary. Point the first read at a shared blank run.
  tya
  eor #$FF
  sec
  adc #<ext_blank
  sta exp_ui_ptr
  lda #>ext_blank-1
  adc #0
  sta exp_ui_ptr+1
  rts
:
  lda sram_slot_ptr+1
  bne packed_ptr
packed_target:
  jsr is_extension
  bcc :+
  lda sram_target
  jmp ext_grade_ptr
:
  lda sram_target_ptr+1
packed_ptr:
  cpy #CROSS_START
  bcc :+
  jmp cross_grade_ptr
:
  ; When the original 252 grade nibbles are full, use the same
  ; reserved bits of the first 36 expansion grades.
  cpy #FLAG_START
  bcc :+
  adc #>LATE_GRADES-1
  sta exp_ui_ptr+1
  lda puz_page
  beq @late
  lda #FIELD_SET
@late:
  clc
  adc #<LATE_GRADES-FLAG_START
  sta exp_ui_ptr
  rts
:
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
  jsr is_extension
  bcc :+
  jmp ext_grade
:
  cpy #CROSS_START
  bcc :+
  cpy #CROSS_LAST
  bcs :+
  jmp cross_get
:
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
  jsr is_extension
  bcc :+
  jmp ext_store_grade
:
  cpy #CROSS_START
  bcc :+
  cpy #CROSS_LAST
  bcs :+
  jmp cross_put
:
  asl
  asl
  asl
  eor (exp_ui_ptr),y
  and #$78
  eor (exp_ui_ptr),y
  jsr v10_store
  rts

; All three users either reload Y or continue at the low time byte.
puz_high:
  bit sram_status
  bmi :+
  lda #0
  rts
:
  jsr packed_case
  bcc :+
  jsr split_or_plus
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
  jsr is_extension
  bcc :+
  jmp ext_high
:
  cpy #CROSS_START
  bcc :+
  cpy #CROSS_LAST
  bcs :+
  jmp cross_high
:
  cpy #FLAG_START
  bcc :+
  cpy #TAIL_START
  bcs :+
  jmp flag_high
:
  lda sram_slot_ptr+1
  jsr split_pointer
  bcs :+
  jmp split_read
:
  lda (exp_ui_ptr),y
  rts

split_target:
  lda sram_target_ptr+1
; Carry set for the full-byte clocks per side. These use whole
; bytes in zero-filled gaps of the v1 slot, high byte first.
split_pointer:
  sta exp_ui_ptr+1
  cpy #PAIR_START
  bcc @training
  cpy #CROSS_LAST
  bcc :+
  ldy #PAIR_START+18
  lda puz_page
  beq @pair
  iny
  bne @pair
:
  cpy #TAIL_START
  bcc @old
  tya
  sbc #TAIL_START-PAIR_START-10
  tay
  lda puz_page
  beq @pair
  tya
  clc
  adc #4
  tay
  bne @pair
@old:
  lda puz_page
  beq @pair
  tya
  clc
  adc #5
  tay
@pair:
  lda @lo-PAIR_START,y
  sta exp_ui_ptr
  lda @hi-PAIR_START,y
  clc
  adc exp_ui_ptr+1
  sta exp_ui_ptr+1
  ldy #0
  sec
  rts
@lo: .lobytes $40E,$410,$412,$417,$419, $41B,$41D,$5BC,$5BE,$7FC, $01E,$7FE,$9BC,$9BE, $90E,$91E,$BFC,$BFE, $915,$919
@hi: .hibytes $40E,$410,$412,$417,$419, $41B,$41D,$5BC,$5BE,$7FC, $01E,$7FE,$9BC,$9BE, $90E,$91E,$BFC,$BFE, $915,$919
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
  jsr v10_store
  rts

split_attempt:
  jsr is_extension
  bcc :+
  jmp ext_attempt
:
  cpy #CROSS_START
  bcc :+
  cpy #CROSS_LAST
  bcs :+
  jmp cross_attempt
:
  cpy #FLAG_START
  bcc :+
  cpy #TAIL_START
  bcs :+
  jmp flag_attempt
:
  jsr split_target
  bcc @shared
  lda (exp_ui_ptr),y
  bne :+
  lda #1
  jsr v10_store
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
  jsr is_extension
  bcc :+
  jmp ext_save
:
  cpy #CROSS_START
  bcc :+
  cpy #CROSS_LAST
  bcs :+
  jmp cross_save_time
:
  cpy #FLAG_START
  bcc :+
  cpy #TAIL_START
  bcs :+
  jmp flag_save_time
:
  jsr split_target
  bcc @shared
  lda gframe+1
  adc #1                 ; carry set, add the two status codes
  jsr v10_store
  iny
  lda gframe
  jsr v10_store
  rts
@shared:
  lda gframe+1
  clc
  adc #2
  jsr split_store
  iny
  lda gframe
  jmp split_store

; Cases 415..428. Each byte spans three Training completion flags
; 14 lessons apart. Bits 1..3, 1..3 and 1..2 are available. Preserve
; bit 0 (Training) and the upper nibble (an earlier puzzle clock).
; Y = case, A = slot page. Only the picker needs X preserved on read.
flag_base:
  ldx puz_page
  beq :+
  clc
  adc #TRN_MIRROR_PAGE
:
  sta exp_tmp2
  tya
  sec
  sbc #FLAG_START
  tax
  rts

flag_next:
  txa
  clc
  adc #14
  tax
flag_address:
  lda exp_tmp2
  cpx #TRN_FIRST_PAGE
  adc #0
  jmp trn_record_page

flag_high:
  txa
  pha
  lda sram_slot_ptr+1
  jsr flag_base
  txa
  clc
  adc #42
  tax
  jmp flag_read
flag_low:
  txa
  pha
  lda sram_slot_ptr+1
  jsr flag_base
flag_read:
  jsr flag_address
  lda (exp_ui_ptr),y
  and #14
  lsr
  pha
  jsr flag_next
  lda (exp_ui_ptr),y
  and #14
  asl
  asl
  pha
  jsr flag_next
  lda (exp_ui_ptr),y
  and #6
  .repeat 5
    asl
  .endrepeat
  sta exp_tmp2
  pla
  ora exp_tmp2
  sta exp_tmp2
  pla
  ora exp_tmp2
  sta exp_tmp2
  pla
  tax
  lda exp_tmp2
  rts

flag_attempt:
  jsr flag_high
  bne :+
  ldy exp_puz_idx
  lda sram_target_ptr+1
  jsr flag_base
  txa
  clc
  adc #42
  tax
  jsr flag_address
  lda (exp_ui_ptr),y
  ora #2
  jsr v10_store
:
  jmp sram_commit_save

flag_save_time:
  lda sram_target_ptr+1
  jsr flag_base
  jsr flag_address
  lda gframe
  jsr flag_write
  jsr flag_next
  lda gframe+1
  clc
  adc #2
flag_write:
  jsr flag_three
  jsr flag_three
  asl
  eor (exp_ui_ptr),y
  and #6
  eor (exp_ui_ptr),y
  jsr v10_store
  rts
flag_three:
  pha
  asl
  eor (exp_ui_ptr),y
  and #14
  eor (exp_ui_ptr),y
  jsr v10_store
  jsr flag_next
  pla
  lsr
  lsr
  lsr
  rts

; Cases 433..449. Five stripes of 17 Training entries hold grade,
; low clock nibbles and high clock nibbles. One bit each in grade and
; budget, plus two in stars. The completion flag is already spoken for.
; Case 450 uses the free bytes following the STILL profile counters.
cross_grade_ptr:
  cpy #CROSS_LAST
  bcc @shared
  adc #7                      ; carry set, page 8 plus indexed carry
  sta exp_ui_ptr+1
  lda puz_page
  beq :+
  lda #4
:
  clc
  adc #<($917-CROSS_LAST)
  sta exp_ui_ptr
  rts
@shared:
  sta exp_ui_ptr+1
  lda puz_page
  beq :+
  lda exp_ui_ptr+1
  clc
  adc #TRN_MIRROR_PAGE
  sta exp_ui_ptr+1
:
  ; Subtract Y from the address so grade loops can keep X and Y.
  cpy #CROSS_START+16
  bcs :+
  dec exp_ui_ptr+1
:
  lda @offset-CROSS_START,y
  sta exp_ui_ptr
  rts
@offset:
  .repeat 17,i
    .byte <(SV_TRN_BASE+1+4*i-CROSS_START-i)
  .endrepeat

cross_get:
  lda (exp_ui_ptr),y
  and #8
  lsr
  lsr
  lsr
  sta exp_tmp3
  iny
  lda (exp_ui_ptr),y
  and #8
  lsr
  lsr
  ora exp_tmp3
  sta exp_tmp3
  iny
  lda (exp_ui_ptr),y
  and #12
  ora exp_tmp3
  dey
  dey
  rts

cross_put:
  sta exp_tmp3
  asl
  asl
  asl
  jsr cross_one
  iny
  lda exp_tmp3
  asl
  asl
  jsr cross_one
  iny
  lda exp_tmp3
  eor (exp_ui_ptr),y
  and #12
  eor (exp_ui_ptr),y
  jsr v10_store
  dey
  dey
  rts
cross_one:
  eor (exp_ui_ptr),y
  and #8
  eor (exp_ui_ptr),y
  jsr v10_store
  rts

cross_base:
  jsr flag_base
  txa
  sec
  sbc #CROSS_START-FLAG_START
  tax
  rts
cross_next:
  txa
  clc
  adc #17
  tax
  jsr flag_address
  iny
  rts
cross_upper:
  jsr cross_base
  txa
  clc
  adc #34
  tax
  rts

cross_high:
  txa
  pha
  lda sram_slot_ptr+1
  jsr cross_upper
  jmp cross_read
cross_low:
  txa
  pha
  lda sram_slot_ptr+1
  jsr cross_base
cross_read:
  jsr cross_next
  jsr cross_get
  pha
  jsr cross_next
  jsr cross_get
  asl
  asl
  asl
  asl
  sta exp_tmp3
  pla
  ora exp_tmp3
  sta exp_tmp3
  pla
  tax
  lda exp_tmp3
  rts

cross_attempt:
  jsr cross_high
  bne :+
  ldy exp_puz_idx
  lda sram_target_ptr+1
  jsr cross_upper
  jsr cross_next
  lda (exp_ui_ptr),y
  ora #8
  jsr v10_store
:
  jmp sram_commit_save

cross_save_time:
  lda sram_target_ptr+1
  jsr cross_base
  lda gframe
  jsr cross_write
  lda gframe+1
  clc
  adc #2
cross_write:
  pha
  jsr cross_next
  pla
  pha
  jsr cross_put
  jsr cross_next
  pla
  lsr
  lsr
  lsr
  lsr
  jmp cross_put

; Version 2. One grade byte per case (low NORMAL, high STILL),
; followed by the two separate arrays of high/low clock pairs.
; All three tables are indexed relative to case 451.
.assert 5*EXT_CAPACITY <= SRAM_EXT_SIZE, error, "extension overflow"
; The 54 records from 451 to 504 form the longest contiguous run.
.assert END_FIRST-PLUS_FIRST <= FIELD_COUNT-EXT_START, error, "blank scan length"
ext_blank: .res FIELD_COUNT-EXT_START,0
ext_grade:
  lda puz_page
  beq @low
  lda (exp_ui_ptr),y
  lsr
  lsr
  lsr
  lsr
  rts
@low:
  lda (exp_ui_ptr),y
  and #15
  rts
ext_store_grade:
  ldx puz_page
  beq @low
  asl
  asl
  asl
  asl
  eor (exp_ui_ptr),y
  and #$F0
  jmp @write
@low:
  eor (exp_ui_ptr),y
  and #15
@write:
  eor (exp_ui_ptr),y
  jsr v10_store
  rts

.segment "CODE"
; Return carry if this slot includes the local case. Versions
; 3 through 9 each append exactly one new file on the PLUS page.
ext_present:
  lda sram_active_version
  cmp #SRAM_EXT_VERSION
  bcc @done
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc @yes
  beq :+
  cmp #PUZ_SLOT
  bcc @relay
  cpy #SLOT_FIRST+FIELD_SET
  bcc @relay
  lda sram_active_version
  cmp #WIDE_VER
  rts
@relay:
  cpy #MAPPED_FIRST
  lda sram_active_version
  bcs @mapped
  cmp #10
  rts
@mapped:
  cmp #POOL_VER
  rts
:
  txa
  pha
  ldx sram_active_version
  tya
  cmp @end-SRAM_EXT_VERSION,x
  pla
  tax
  bcs @no
@yes:
  sec
@done:
  rts
@no:
  clc
  rts
@end:
  .byte MORE_FIRST,THREE_FIRST,FLIP_FIRST,SPAN_FIRST
  .byte TURN_FIRST,TRIAGE_FIRST,SWEEP_FIRST,SALVAGE_FIRST,PLUS_END,PLUS_END,PLUS_END
  .assert *-@end = WIDE_VER-SRAM_EXT_VERSION+1, error, "extension version table"

.segment "BANK2"
ext_high:
  jsr ext_present
  bcs :+
@empty:
  lda #0
  rts
:
  lda sram_active
  jsr ext_clock
  lda (exp_ui_ptr),y
  rts
; A identifies the active or target physical slot. Keep X and Y
; for scans. Overlapping IDs on the older page still use the v2 table.
tail_slot:
  cpy #END_FIRST
  bcc @done
  pha
  lda exp_puz_cat
  cmp #PUZ_PLUS
  pla
  bcc @done
  cmp #0
  beq :+
  lda #>SRAM_SLOT_B
  jsr shared_base
  bne @base
:
  lda #>SRAM_SLOT_A
@base:
  sta exp_ui_ptr+1
  lda #0
  sta exp_ui_ptr
  sec
@done:
  rts

; Zero means the tail belongs to this file. A save from an earlier
; release can contain unrelated bytes in the reserved region.
tail_tag:
  tya
  pha
  ldy #SV_END_TAG
  lda (exp_ui_ptr),y
  cmp #'T'
  bne @missing
  iny
  lda (exp_ui_ptr),y
  cmp #'6'
  bne @missing
  pla
  tay
  lda #0
  rts
@missing:
  pla
  tay
  lda #1
  rts

; more_slot leaves the slot number in bit 7.
span_slot:
  lda exp_ui_ptr
  asl
  lda #>SRAM_SPAN_A
  adc #0
  sta exp_ui_ptr+1
  cpy #TURN_FIRST
  lda #<SRAM_SPAN_A
  bcc :+
  lda #<SRAM_TURN_A
:
  sta exp_ui_ptr
  rts

; The last STILL pair occupies the final two bytes of the v8 page.
sweep_slot:
  lda #>SRAM_SWEEP_A
  sta exp_ui_ptr+1
  lda exp_ui_ptr
  bmi :+
  lda #<SRAM_SWEEP_A
  rts
:
  lda #<SRAM_SWEEP_B
  rts
ext_clock:
  jsr more_slot
  bcs :+
  jmp @old
:
  ; The fourth picker page is entirely journal-backed. Its low
  ; indices overlap earlier storage on the third page.
  lda exp_puz_cat
  cmp #PUZ_RELAY
  bcs @journal
  cpy #SALVAGE_FIRST
  bcc :+
@journal:
  jsr journal_file
  jmp @scale
:
  cpy #SWEEP_FIRST
  bcc @earlier
  cpy #SALVAGE_FIRST-1
  bne @ordinary
  lda puz_page
  beq @ordinary
  jsr span_slot
  lda sram_active_version
  cmp #WIDE_VER
  bcc :+
  lda #>SRAM_TRIAGE_A
  sta exp_ui_ptr+1
:
  lda #0
  sta exp_ui_ptr
  ldy #254
  rts
@ordinary:
  jsr sweep_slot
  sta exp_ui_ptr
  tya
  sec
  sbc #SWEEP_FIRST
  jmp @scale
@earlier:
  cpy #TRIAGE_FIRST
  bcc :+
  jmp triage_clock
:
  cpy #SPAN_FIRST
  bcc :+
  jsr span_slot
  tya
  bcc @span
  sbc #TURN_FIRST
  jmp @scale
@span:
  sec
  sbc #SPAN_FIRST
  jmp @scale
:
  cpy #THREE_FIRST
  bcc @more
  jmp compact_clock
@more:
  tya
  sec
  sbc #MORE_FIRST
@scale:
  asl
  adc #FIELD_SET
  ldy puz_page
  beq :+
  adc #2*FIELD_SET
:
  tay
  rts
@old:
  jsr tail_slot
  bcc @extension
  jsr tail_tag
  beq @time
  lda #<ext_blank
  sta exp_ui_ptr
  lda #>ext_blank
  sta exp_ui_ptr+1
  ldy #0
  rts
@time:
  lda puz_page
  beq :+
  lda #2*END_CASES
:
  clc
  adc #SV_END_CLOCKS
  sta exp_ui_ptr
  tya
  sec
  sbc #END_FIRST
  asl
  tay
  rts
@extension:
  asl
  clc
  adc #>SRAM_EXT_A
  sta exp_ui_ptr+1
  lda puz_page
  beq @normal
  inc exp_ui_ptr+1
  lda #<(3*EXT_CAPACITY)
  bne @index
@normal:
  lda #EXT_CAPACITY
@index:
  sta exp_ui_ptr
  lda exp_puz_cat
  cmp #PUZ_PLUS
  tya
  bcc :+
  adc #PLUS_BIAS-1
:
  sec
  sbc #EXT_START
  asl
  tay
  rts
ext_attempt:
  ldy #4
  ldx #EXTEND_VECTOR
  jsr bank_call_y
  ; Only touch the inactive slot, after copying the entire profile.
  ldy exp_puz_idx
  lda sram_target
  jsr more_slot
  bcs @write
  jsr tail_slot
  bcc @write
  jsr tail_tag
  beq @write
  ldy #SV_END_GRADES
  lda #0
@zero:
  jsr v10_store
  iny
  cpy #SV_END_TAG
  bcc @zero
  lda #'T'
  jsr v10_store
  iny
  lda #'6'
  jsr v10_store
  ldy exp_puz_idx
@write:
  lda sram_target
  jsr ext_clock
  lda (exp_ui_ptr),y
  bne :+
  lda #1
  jsr v10_store
  jsr compact_flush
:
  jmp sram_commit_save
ext_save:
  lda sram_target
  jsr ext_clock
  lda gframe+1
  clc
  adc #2
  jsr v10_store
  iny
  lda gframe
  jsr v10_store
compact_flush:
  lda exp_ui_ptr+1
  cmp #>exp_tmp2
  bne @done
  lda exp_ui_ptr
  cmp #<exp_tmp2
  bne @done
  ldy exp_puz_idx
  lda sram_target
  jsr compact_base
  ldx #16
@bit:
  asl exp_tmp3
  rol exp_tmp2
  lda (exp_ui_ptr),y
  bcc :+
  ora tmp5
  bne @write
:
  ora tmp5
  eor tmp5
@write:
  jsr v10_store
  iny
  dex
  bne @bit
@done:
  rts

; Fourteen frame pairs live in the sign bits of the first 224
; classic grades on each side. The final four fit in the v3 pages.
compact_clock:
  cpy #THREE_FIRST+14
  bcc @bits
  cpy #FLIP_FIRST
  bcs @bits
  lda sram_active_version
  cmp #SRAM_FLIP
  bcs @bits
  tya
  sec
  sbc #THREE_FIRST+14
  asl
  adc #108
  ldy puz_page
  beq :+
  adc #8
:
  tay
  rts
@bits:
  txa
  pha
  lda exp_ui_ptr
  asl
  lda #0
  rol
  jsr compact_base
  lda tmp5
  beq @direct
  ldx #16
@bit:
  lda (exp_ui_ptr),y
  and tmp5
  cmp #1
  rol exp_tmp3
  rol exp_tmp2
  iny
  dex
  bne @bit
  lda #<exp_tmp2
  sta exp_ui_ptr
  lda #>exp_tmp2
  sta exp_ui_ptr+1
  ldy #0
@direct:
  pla
  tax
  rts

; Ten clocks per mode follow the marks. Four more use the
; three gaps at offsets 58, 154 and 250. The last four share
; the spare bit in sixteen grades each, using the v5 bit codec.
triage_clock:
  cpy #TRIAGE_FIRST+14
  bcs compact_clock
  jsr span_slot
  lda #0
  sta exp_ui_ptr
  txa
  pha
  tya
  sec
  sbc #TRIAGE_FIRST
  ldy puz_page
  beq :+
  adc #13
:
  tax
  ldy @offset,x
  pla
  tax
  rts
@offset:
  .byte 18,20,22,24,26,28,30,32,34,36,58,60,62,250
  .byte 38,40,42,44,46,48,50,52,54,56,154,156,158,252

compact_base:
  jsr wide_side
  cpy #TRIAGE_FIRST
  bcc @prior
  asl
  asl
  sta tmp5
  tya
  sec
  sbc #TRIAGE_FIRST+14
  ora tmp5
  tax
  lda @lo,x
  sta exp_ui_ptr
  lda @hi,x
  sta exp_ui_ptr+1
  lda #8
  ldy puz_page
  beq :+
  lda #$80
:
  sta tmp5
  ldy #0
  rts
@lo: .byte 108,160,64,0,236,160,64,0
@hi: .byte $7F,$7D,$7D,$7D,$7F,$7E,$7E,$7E
@prior:
  cpy #THREE_FIRST+14
  bcc :+
  jmp flip_base
:
  tax
  lda #$80
  sta tmp5
  lda @slots,x
  jsr shared_base
  clc
  adc puz_page
  sta exp_ui_ptr+1
  lda #SV_PUZ_BASE
  sta exp_ui_ptr
  tya
  sec
  sbc #THREE_FIRST
  .repeat 4
    asl
  .endrepeat
  tay
  rts
@slots: .hibytes SRAM_SLOT_A,SRAM_SLOT_B

; V5 clocks share one bit per byte across sixteen earlier marks.
; A = slot, Y = local case. The three whole-byte clocks on each
; side return with a zero mask so callers can access them directly.
flip_base:
  tax
  tya
  sec
  sbc #THREE_FIRST+14
  cpx #0
  beq :+
  adc #43
:
  ldx puz_page
  beq :+
  clc
  adc #22
:
  tax
  lda flip_l,x
  sta exp_ui_ptr
  lda flip_h,x
  jsr shared_base
  sta exp_ui_ptr+1
  ldy #0
  lda flip_masks,x
  sta tmp5
  rts

  .macro flip_set base,ext,more,side
    .local early,late,classic
    early = base + $3d4 + side*$400
    late = base + LATE_GRADES + side*FIELD_SET
    classic = base + SV_PUZ_BASE + side*STILL_PAGE*$100
    flip_emit base+$78+4*side,base+$7a+4*side,classic+224
    .if side
      flip_emit more+126
    .else
      flip_emit ext+510
    .endif
    flip_emit early,late,classic,classic+90
    flip_emit classic+180,classic+196,classic+212,classic+228
    flip_emit early,late,ext,ext+16,ext+32,ext+48,ext+64,ext+80,more,more+90
  .endmacro
flip_l:
  .repeat 2,k
    .if k = 0
      .define flip_emit .lobytes
    .else
flip_h:
      .define flip_emit .hibytes
    .endif
    .repeat 2,m
      flip_set SRAM_SLOT_A,SRAM_EXT_A,SRAM_MORE_A,m
    .endrepeat
    .repeat 2,m
      flip_set SRAM_SLOT_B,SRAM_EXT_B,SRAM_MORE_B,m
    .endrepeat
    .undefine flip_emit
  .endrepeat
  .delmacro flip_set
flip_masks:
  .repeat 4,i
    .byte 0,0,$80,0,$80,$80,$40,$40,$40,$40,$40,$40,$40,$40
    .repeat 8
      .byte 8 << (4*(i & 1))
    .endrepeat
  .endrepeat

; Keep clock bits shared with older records. Cross Talk needs its
; original solved marker for its fast picker scan.
store_packed_grade:
  pha
  lda sram_target_version
  cmp #SRAM_FLIP
  bcc @mark
  jsr is_extension
  bcs @shared
  cpy #CROSS_START
  bcs @mark
@shared:
  jsr packed_nibble
  and #8
  bne @mark
  pla
  jmp packed_put
@mark:
  pla
  ora #8
  jmp packed_put

.segment "BANK2"
shared_base:
  cmp #$6c
  bcc @done
  cmp #$78
  bcs @done
  pha
  lda sram_active_version
  cmp #10
  pla
  bcc @done
  sbc #12
@done:
  rts
