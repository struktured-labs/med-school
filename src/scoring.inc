; =====================================================================
;  Unified Scoring, Ranking/Grading, SRAM Leaderboards & RECORDS Screen
;  Lives in BANK2 / BANK2_RO.
; =====================================================================
.segment "BANK2"

.macro b2_text row, col, msg
  jsr b2_at
  label_entry row, col, msg
.endmacro

; The two result rows are free until the stage ends. Draw the saved
; mark once with rendering off, before the first throw of a solo stage.
solo_target:
  lda exp_mode
  ora attract
  bne @done
  sta solo_best
  sta solo_peak
  sta solo_clock_hi
  sta solo_tens
  ; The three preset budget and objective bytes are idle in solo.
  ; Take a fresh baseline even if there is no battery or previous PB.
  ldx #2
:
  lda P1::score,x
  sta solo_start,x
  dex
  bpl :-
  lda sram_status
  bpl @done
  ldy #SV_1P_BOARD+7
  jsr b2_profile_byte
  beq @done
  sta solo_best
  b2_text 16, 2, @label
  lda #17
  ldx #1
  jsr ui_set_rc
  lda #SV_1P_BOARD
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  jmp b2_put_score8
@done:
  rts
@label: .byte "BEST",0

; Variable-position record, coaching and result labels all start
; within 256 bytes of the blank leaderboard entry.
b2_short_text:
  jsr b2_short_pointer
  jmp b2_puts
b2_short_pointer:
  clc
  adc #<str_rec_empty
  sta exp_ui_ptr
  lda #>str_rec_empty
  adc #0
  sta exp_ui_ptr+1
  rts
b2_at:
  jsr ui_inline_label
; Compressed labels outside the picker refresh. Bit 7 selects a
; two-symbol phrase. A zero terminator can only be its final child.
b2_puts:
  txa
  pha
  ldy #0
@token:
  lda (exp_ui_ptr),y
  jsr @expand
  bcs @done
  iny
  bne @token
@done:
  pla
  tax
  rts
@expand:
  cmp #0
  beq @end
  bpl b2_emit
  asl
  tax
  lda b2_pairs+1,x
  pha
  lda b2_pairs,x
  jsr @expand
  pla
  jmp @expand
@end:
  rts
b2_emit:
  ldx paused
  bne @chart
  bit exp_arm
  bmi @stage
  sta PPUDATA
  clc
  rts
@stage:
  ldx exp_tmp6
  sta mask1,x
  inc exp_tmp6
  clc
  rts
@chart:
  ldx pc_len
  sta pc_buf,x
  inc pc_len
  clc
  rts

; The picker and Records place these counters on different rows.
; The old expansion uses $FF, the next page uses $FE. Classic
; streak IDs stop at 252. Retain the local one-based number separately.
; Local indices shift down as the catalog grows. Preserve the
; one-based 199..252 IDs of cases 505..558. Later batches use
; successive blocks of 18 IDs counting down from 198.
saved_case:
  lda exp_puz_idx
  clc
  adc #1
  ldx exp_puz_cat
  cpx #PUZ_PLUS
  bcc @done
  beq :+
  cpx #PUZ_SLOT
  bcc @done
  sbc #SLOT_FIRST
  rts
:
  cmp #MORE_FIRST+1
  bcs reverse_files
  adc #PLUS_BIAS-54
@done:
  rts

plus_decode:
  cpx #PUZ_PLUS
  bcc @done
  beq :+
  .assert RELAY_FIRST = 0, error, "full fourth page"
  cpx #PUZ_SLOT
  bcc @done
  cmp #SLOT_COUNT+1
  bcc @offset
  lda #0
  rts
@offset:
  adc #SLOT_FIRST
  rts
:
  cmp #199
  bcc :+
  sbc #PLUS_BIAS-54
  rts
:
  cmp #PLUS_FIRST+1
  bcc @done
  adc #53                ; carry set, skip the three original files
  sec
  jsr reverse_files
  clc
  adc #54
  rts
@done:
  rts

; RAM files 55..252 correspond to stored files 1..198 in reverse
; order. Keep the position inside each 18-case file unchanged.
reverse_files:
  sbc #MORE_FIRST+1
  ldx #11
:
  sbc #FIELD_SET
  dex
  bcs :-
  ; Subtracted one extra file. Carry is clear.
  adc @end,x
  rts
@end: .byte 19,37,55,73,91,109,127,145,163,181,199

streak_page:
  ldy #SV_STREAK_CASE
  lda #$FF
  cpx #PUZ_PLUS
  bcc :+
  lda #$FE
  cpx #PUZ_RELAY
  bcc :+
  lda #$FD
  cpx #PUZ_SLOT
  bcc :+
  ; A failed attempt resets both bytes. A nonzero local case
  ; distinguishes the fifth page from that empty streak.
  lda #0
:
  cmp (exp_ui_ptr),y
  rts

b2_solved_streak:
  bit sram_status
  bmi :+
  lda #0
  jsr ui_put_count
  jmp @total
:
  ldy #SV_PUZ_SOLVED
  jsr b2_puzzle_byte
  ldy #SV_FIELD_SOLVED
  clc
  adc (exp_ui_ptr),y
  ldx #$80
  jsr puz_count_total
@total:
  lda #'/'
  sta PPUDATA
  lda #PUZ_TOTAL-1000
  ldx #':'
  jsr ui_hundreds
  lda #(str_rec_strk-str_rec_empty)
  jsr b2_short_text
b2_put_streak:
  ldy #SV_PUZ_STREAK
  jsr b2_puzzle_byte
  jmp ui_put_count

; Add the new page to A + carry*256. X is the minimum grade
; ($80 for all solves or clocks, $86 for S+). Normalize before
; adding so totals crossing 512 keep their hundreds digit.
puz_count_total:
  php
  pha
  ; Compare the packed nibble directly on this page. A full wrap
  ; must redraw the picker before the very next controller sample.
  txa
  and #7
  bne :+
  lda #1
:
  ldx #7
  ldy puz_page
  beq :+
  asl
  asl
  asl
  asl
  ldx #$70
:
  stx exp_tmp0
  sta exp_tmp1
  lda exp_puz_cat
  pha
  lda #PUZ_PLUS
  sta exp_puz_cat
  ldy #PLUS_FIRST
  ldx #0
  ; Resolve each block once. Mask out shared clock bits in place.
  .macro count_marks stop
    .local scan,skip
    jsr packed_active
scan:
    lda (exp_ui_ptr),y
    and exp_tmp0
    cmp exp_tmp1
    bcc skip
    inx
skip:
    iny
    cpy #stop
    bcc scan
  .endmacro
  count_marks END_FIRST
  count_marks MORE_FIRST
  count_marks THREE_FIRST
  count_marks FLIP_FIRST
  count_marks SPAN_FIRST
  count_marks TURN_FIRST
  count_marks TRIAGE_FIRST
  count_marks SWEEP_FIRST
  count_marks SALVAGE_FIRST
  count_marks COLOR_FIRST
  count_marks AXIS_FIRST
  count_marks GRAVITY_FIRST
  count_marks PLUS_END
  ; X can wrap once across the two newest pages. Keep a high
  ; byte while adding the original 504 cases from the stack.
  txa
  pha
  inc exp_puz_cat
  ldy #RELAY_FIRST
  ldx #0
  ; Each mapped file contains one grade byte per case. Keep
  ; the end offset outside the directory reader's scratch byte.
@file:
  tya
  clc
  adc #FIELD_SET
  sta $780F
  jsr packed_active
@mark:
  lda (exp_ui_ptr),y
  and exp_tmp0
  cmp exp_tmp1
  bcc :+
  inx
:
  iny
  cpy $780F
  bcc @mark
  cpy #FIELD_COUNT
  bcc @file
  lda exp_puz_cat
  cmp #PUZ_SLOT
  beq @totalled
  txa
  pha
  inc exp_puz_cat
  ldy #SLOT_FIRST
  ldx #0
  beq @file               ; scan the last page from its first file
@totalled:
  .delmacro count_marks
  stx exp_tmp0
  pla
  clc
  adc exp_tmp0
  sta exp_tmp0
  lda #0
  rol
  sta exp_tmp1
  pla
  clc
  adc exp_tmp0
  sta exp_tmp0
  bcc :+
  inc exp_tmp1
:
  pla
  sta exp_puz_cat
  pla
  plp
  bcc :+
  inc exp_tmp1
:
  clc
  adc exp_tmp0
  bcc :+
  inc exp_tmp1
:
  ldx #'0'
  ldy exp_tmp1
  beq @narrow
@wide:
  ; Exchange a page for two hundreds plus 56 until A fits.
  inx
  inx
  clc
  adc #56
  bcs @wide
  dey
  bne @wide
  jmp ui_hundreds
@narrow:
  jmp ui_put_count

b2_best_daily:
  ldy #SV_PUZ_BEST_STR
  jsr b2_puzzle_byte
  jsr ui_put_count
  lda #(str_rec_daily-str_rec_empty)
  jsr b2_short_text
  ldy #SV_DAILY_BEST
  jsr b2_puzzle_byte
  jmp ui_fifths

; Convert 24-bit score at (exp_ui_ptr) (3 bytes LE, in units of 100) to 8 display tiles in PPUDATA
b2_put_score8:
  ldy #2
@load:
  lda (exp_ui_ptr),y
  sta tmp0,y
  dey
  bpl @load
  jsr format_score
  ldx #0
@digit:
  lda digits,x
  sta PPUDATA
  inx
  cpx #8
  bcc @digit
  rts

; -------------------------------------------------------------
;  Grade Calculation (S / A / B / C / D)
; -------------------------------------------------------------

; Compute 1P grade from P1::score (units of 100), P1::level, P1::speed -> A (GR_D..GR_S)
exp_calc_1p_grade:
  ; Score thresholds (in units of 100):
  ;   >= 100 (10,000 pts) -> S
  ;   >= 50  ( 5,000 pts) -> A
  ;   >= 20  ( 2,000 pts) -> B
  ;   >= 5   (   500 pts) -> C
  ;   else                -> D
  lda P1::score+2
  bne @s
  lda P1::score+1
  bne @s                   ; >= 256 (25,600 pts) -> S
  lda P1::score
  cmp #100
  bcs @s
  cmp #50
  bcs @a
  cmp #20
  bcs @b
  cmp #5
  bcs @c
  lda #GR_D
  rts
@c: lda #GR_C
  rts
@b: lda #GR_B
  rts
@a: lda #GR_A
  rts
@s: lda #GR_S
  rts

; -------------------------------------------------------------
;  Persistent SRAM Recording (Atomic Dual-Slot CRC-16)
; -------------------------------------------------------------

; The VS counter is already part of each version 1 profile.
record_vs_win:
  lda sram_status
  bpl @done
  ldy #SV_VS_WINS
  jsr b2_profile_byte
  cmp #$FF
  beq @done
  jsr b2_begin_save
  ldy #SV_VS_WINS
  lda (exp_ui_ptr),y
  clc
  adc #1
  jsr v10_store
  jmp sram_commit_save
@done:
  rts

; Record a 1P run into the sorted 6-entry 1P leaderboard in SRAM.
; Skips if score == 0 or SRAM not present.
exp_record_1p_score:
  lda P1::score
  ora P1::score+1
  ora P1::score+2
  bne @has_score
  rts
@has_score:
  jsr exp_calc_1p_grade
  sta exp_grade
  lda sram_status
  bmi @has_sram
  rts
@has_sram:
  lda #0
  sta solo_best
  ; Find the first strictly lower score before copying a slot. Y walks
  ; the three little-endian score bytes. Equal entries stay in order.
  ldy #SV_1P_GAMES
  jsr b2_profile_byte
  ldy #SV_1P_BOARD
@find:
  sty exp_tmp6
  iny
  iny
  ldx #2
@byte:
  lda P1::score,x
  cmp (exp_ui_ptr),y
  bne @different
  dey
  dex
  bpl @byte
  bmi @next
@different:
  bcc @next
  ; Compare against the old leader before replacing a checkpoint.
  ; The result HUD only displays this flag for rank one.
  ldy #SV_1P_BOARD+7
  lda (exp_ui_ptr),y
  sta solo_best
  jmp @save
@next:
  lda exp_tmp6
  ; This run cannot move down. At an unchanged score update its level,
  ; keeping all earlier runs with equal scores ahead of it.
  cmp solo_slot
  beq @save
  clc
  adc #8
  tay
  cpy #SV_1P_BOARD+8*SV_1P_SLOTS
  bcc @find
  sty exp_tmp6
  ; A run below sixth counts once, even if it qualifies later.
  lda solo_slot
  bne @done
  ldy #SV_1P_GAMES
  lda (exp_ui_ptr),y
  cmp #$FF
  bne @save
  lda exp_tmp6
  sta solo_slot
@done:
  rts
@save:
  jsr b2_begin_save
  lda solo_slot
  bne @insert
  ldy #SV_1P_GAMES
  lda (exp_ui_ptr),y
  cmp #$FF
  beq @insert
  adc #1                  ; CMP cleared carry
  jsr v10_store
@insert:
  ldy exp_tmp6
  cpy #SV_1P_BOARD+8*SV_1P_SLOTS
  bcs @commit
  ; Copy backward by one entry inside the inactive slot. Source
  ; and destination overlap except when filling the last rank.
  lda #8
  sta ptr
  lda exp_ui_ptr+1
  sta ptr+1
  ; Stop at the previous checkpoint. Rows below it stay in place.
  ldy solo_slot
  beq @last
  cpy #SV_1P_BOARD+8*SV_1P_SLOTS
  bcc @shift
@last:
  ldy #SV_1P_BOARD+8*(SV_1P_SLOTS-1)
@shift:
  cpy exp_tmp6
  beq @write_new
  dey
  lda (exp_ui_ptr),y
  jsr v10_shift
  jmp @shift
@write_new:
  lda P1::score
  jsr v10_store
  iny
  lda P1::score+1
  jsr v10_store
  iny
  lda P1::score+2
  jsr v10_store
  iny
  lda P1::level
  jsr v10_store
  iny
  lda P1::speed
  jsr v10_store
  iny
  lda exp_grade
  jsr v10_store
  iny
  lda P1::avatar
  jsr v10_store
  iny
  lda #1                   ; valid entry flag
  jsr v10_store
@commit:
  lda exp_tmp6
  sta solo_slot
  jmp sram_commit_save

; Start a transaction with exp_ui_ptr at the inactive slot, A = page.
b2_begin_save:
  jsr sram_begin_save
  lda #0
  sta exp_ui_ptr
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
  rts

; Record Training lesson completion into SRAM.
; Inputs: exp_lesson (0..84), exp_grade (1..5), exp_caps_used, exp_stars (1..3)
exp_save_training_b2:
  lda sram_status
  bmi :+
  rts
:
  jsr b2_begin_save
  ; Commit the new time in the same CRC slot as the grade.
  ldx trn_faster
  beq @grades
  clc
  adc trn_mirror
  jsr trn_time_address
  lda gframe
  jsr v10_store
  iny
  lda gframe+1
  jsr v10_store
@grades:
  ldx exp_lesson
  lda sram_target_ptr+1
  jsr trn_record_address
  ; The high nibble of each byte may hold part of a puzzle time.
  lda (exp_ui_ptr),y
  ora #1
  jsr v10_store
  iny
  ldx #7
  lda exp_grade
  jsr trn_keep_max
  iny
  lda (exp_ui_ptr),y
  and #7
  beq @caps
  cmp exp_caps_used
  bcc @keep
@caps:
  lda exp_caps_used
  jsr trn_put_low
@keep:
  iny
  ldx #3
  lda exp_stars
  jsr trn_keep_max
  ; Recompute SV_RES_CLEARED and SV_RES_STARS across all lessons
  lda #0
  sta exp_tmp0             ; cleared count
  sta exp_tmp1             ; stars sum
  ldx #0
@sum:
  lda sram_target_ptr+1
  jsr trn_record_address
  lda (exp_ui_ptr),y
  and #1
  beq @sn
  inc exp_tmp0
  iny
  iny
  iny
  lda (exp_ui_ptr),y
  and #3
  clc
  adc exp_tmp1
  sta exp_tmp1
@sn:
  inx
  cpx #TRN_LESSONS
  bne @sum
  lda sram_target_ptr+1
  clc
  adc trn_mirror
  sta exp_ui_ptr+1
  ldy #SV_RES_CLEARED
  lda exp_tmp0
  jsr v10_store
  ldy #SV_RES_STARS
  lda exp_tmp1
  jsr v10_store
  jmp sram_commit_save

trn_keep_max:
  stx exp_tmp1
  sta exp_tmp0
  lda (exp_ui_ptr),y
  and exp_tmp1
  cmp exp_tmp0
  bcs :+
  lda exp_tmp0
trn_put_low:
  eor (exp_ui_ptr),y
  and exp_tmp1
  eor (exp_ui_ptr),y
  jsr v10_store
:
  rts

; Record Puzzle solve (A=1) or fail/streak-break (A=0) into SRAM.
; Inputs: exp_puz_idx (0..251), exp_grade (1..5), exp_in_daily, exp_daily_ok
; Return Y=case, exp_ui_ptr at the low-byte base in slot A or B.
; STILL cases 97..252 use +$8C0+Y, starting at +$920.
puz_time_low:
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc @original
  ldy exp_puz_idx
  cpy #FIELD_SET
  bcc @first
  ldx puz_page
  beq @lateNormal
  cpy #PACK_START-4
  bcc @lateStill
  ldx #<LATE_END-(PACK_START-4)
  adc #>LATE_END-1
  bne @set
@lateNormal:
  ldx #<LATE_LOW-FIELD_SET
  clc
  bcc @page
@lateStill:
  ldx #<LATE_LOW
@page:
  adc #>LATE_LOW
  bne @set
@first:
  jsr field_page
  ldx #FIELD_LOW
  cpy #14
  bcc @set
  ldx #FIELD_TAIL-14
  bne @set
@original:
  clc
  adc #>SV_TIME_NORMAL
  ldx #<SV_TIME_NORMAL
  ldy exp_puz_idx
  pha
  lda puz_page
  beq @base
  cpy #TIME_SPLIT
  bcs @late
  ldx #<SV_TIME_STILL
@base:
  pla
  bne @set
@late:
  pla
  adc #(>SV_TIME_LATE)-(>SV_TIME_NORMAL)-1 ; carry set by CPY
@set:
  sta exp_ui_ptr+1
  stx exp_ui_ptr
  rts

puz_read_best:
  lda sram_status
  bpl @blank
  ldy exp_puz_idx
  jsr puz_high
  sec
  sbc #2
  bcc @blank
  sta trn_best+1
  ; puz_high left Y on the second nibble of the split clock.
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc @other
  cmp #PUZ_PLUS
  lda #PAIR_START
  bcs @split
  lda exp_puz_idx
  cmp #SPLIT_START
  bcc @other
  cmp #CROSS_START
  bcc :+
  cmp #CROSS_LAST
  bcs @split
  tay
  jsr cross_low
  jmp @low
:
  cmp #FLAG_START
  bcc @split
  cmp #TAIL_START
  bcs @split
  tay
  jsr flag_low
  jmp @low
@split:
  iny
  cmp #PAIR_START
  bcc :+
  lda (exp_ui_ptr),y
  jmp @low
:
  jsr split_read
  jmp @low
@other:
  ldy exp_puz_idx
  jsr packed_case
  bcc @regular
  ldy exp_puz_idx
  jsr packed_step
  jsr packed_step
  jsr packed_step
  jsr packed_byte
  jmp @low
@regular:
  lda sram_slot_ptr+1
  jsr puz_time_low
  lda (exp_ui_ptr),y
@low:
  sta trn_best
  sec
  rts
@blank:
  clc
  rts

puz_format_best:
  lda trn_best
  ldy trn_best+1
puz_clock:
  ldx #'0'
@hundred:
  cmp #<6000
  pha
  tya
  sbc #>6000
  bcc @rest
  tay
  pla
  sec
  sbc #<6000
  inx
  bne @hundred
@rest:
  stx exp_tmp0
  pla
  ; A late IMPROVE hit can have a 999.98s PB. Strip ten seconds
  ; at a time so the shared formatter sees at most nine seconds.
  ldx #'0'
@ten:
  cmp #<600
  pha
  tya
  sbc #>600
  bcc @last
  tay
  pla
  sec
  sbc #<600
  inx
  bne @ten
@last:
  stx tmp5
  pla
  jsr format_clock
  lda tmp5
  sta digits+1
  lda exp_tmp0
  sta digits
  rts

puz_result_clock:
  jsr puz_read_best
  bcs :+
  ; A suspended save still has a live elapsed time on a solve.
  bit sram_status
  bmi @return
  lda exp_result
  cmp #1
  bne @return
  b2_text 6, 5, @time
  jmp @current
:
  ui_position 6, 4
  lda trn_faster
  beq @old
  ldx #0
@new:
  lda @label,x
  sta PPUDATA
  inx
  cpx #14
  bne @new
  beq @best
@old:
  lda exp_result
  cmp #1
  bne @short
@current:
  lda gframe
  ldy gframe+1
  jsr puz_clock
  jsr @emit
  bit sram_status
  bpl @return
  jsr ui_space
@short:
  ldx #4
  bne @new
@best:
  jsr puz_format_best
@emit:
  ldx #0
:
  lda digits,x
  sta PPUDATA
  inx
  cpx #7
  bne :-
@return:
  rts
@time: .byte "TIME:         ",0
@label: .byte "NEW BEST TIME "

exp_save_puzzle_b2:
  ldx #0
  stx trn_faster
  sta exp_tmp7             ; 1=solved, 0=failed
  lda sram_status
  bmi @sp_ok
  rts
@sp_ok:
  lda exp_tmp7
  beq @skip
  jsr puz_read_best
  bcc @faster
  lda gframe
  cmp trn_best
  lda gframe+1
  sbc trn_best+1
  bcs @skip
@faster:
  inc trn_faster
  bne @save
@skip:
  ; Avoid copying and checksumming a whole slot for an unchanged result.
  ; Keep both copies intact until a grade, streak or Daily best changes.
  ldy #SV_STREAK_CASE
  jsr b2_puzzle_byte
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc :+
  jsr streak_page
  beq @samePage
  lda #0
  beq :+
@samePage:
  ldy #SV_FIELD_STREAK
  lda (exp_ui_ptr),y
  jsr plus_decode
:

  ldx exp_tmp7
  bne @win
  cmp #0
  bne @save
  ldy #SV_PUZ_STREAK
  lda (exp_ui_ptr),y
  beq @unchanged
  bne @save
@win:
  sec
  sbc #1
  cmp exp_puz_idx
  bne @save
  lda exp_in_daily
  beq @grade
  ldy #SV_DAILY_BEST
  lda (exp_ui_ptr),y
  cmp exp_daily_ok
  bcc @save
@grade:
  lda exp_puz_idx
  jsr puz_get_solved_byte
  bpl @save
  and #7
  cmp exp_grade
  bcc @save
@unchanged:
  rts
@save:
  jsr b2_begin_save
  lda exp_ui_ptr+1
  clc
  adc puz_page
  sta exp_ui_ptr+1
  lda exp_tmp7
  bne @solved
  ; Failed: reset current streak to 0
  ldy #SV_PUZ_STREAK
  lda #0
  jsr v10_store
  ldy #SV_STREAK_CASE
  jsr v10_store
  ldy #SV_FIELD_STREAK
  jsr v10_store
  jmp sram_commit_save
@solved:
  lda trn_faster
  beq @streak
  ldy exp_puz_idx
  jsr packed_case
  bcc @regularTime
  jsr split_or_plus
  bcc :+
  jsr split_save_time
  jmp @restore
:
  jsr packed_target
  jsr packed_step
  lda gframe+1
  clc
  adc #2
  jsr packed_store
  jsr packed_step
  lda gframe
  jsr packed_store
  jmp @restore
@regularTime:
  jsr puz_attempt_page
  clc
  adc sram_target_ptr+1
  sta exp_ui_ptr+1
  lda gframe+1
  adc #2
  jsr v10_store
  lda sram_target_ptr+1
  jsr puz_time_low
  lda gframe
  jsr v10_store
@restore:
  lda #0
  sta exp_ui_ptr
  lda sram_target_ptr+1
  clc
  adc puz_page
  sta exp_ui_ptr+1
@streak:
  ldy #SV_FIELD_STREAK
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcs @field
  lda #0
  jsr v10_store
  beq @classic
@field:
  jsr streak_page
  beq @sameFile
  jsr v10_store
  ldy #SV_FIELD_STREAK
  lda #0
  jsr v10_store
@sameFile:
  ldy #SV_FIELD_STREAK
  bne @record
@classic:
  ; Repeating a clear can improve the grade and Daily score. Count it
  ; once even across a return to the picker or a power cycle.
  ldy #SV_STREAK_CASE
@record:
  jsr saved_case
  cmp (exp_ui_ptr),y
  beq @bs_ok
  jsr v10_store
  ; Increment streak and update best streak
  ldy #SV_PUZ_STREAK
  lda (exp_ui_ptr),y
  cmp #$FF
  beq @st_ok
  clc
  adc #1
  jsr v10_store
@st_ok:
  ldy #SV_PUZ_BEST_STR
  cmp (exp_ui_ptr),y
  bcc @bs_ok
  jsr v10_store
@bs_ok:
  ; Update Daily Dose best if in daily
  lda exp_in_daily
  beq @nodaily
  ldy #SV_DAILY_BEST
  lda exp_daily_ok
  cmp (exp_ui_ptr),y
  bcc @nodaily
  jsr v10_store
@nodaily:
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc :+
  ldy exp_puz_idx
  jsr packed_case
  bcc @earlyField
  jsr packed_target
  jsr packed_read_grade
  sta exp_tmp1
  and #7
  cmp exp_grade
  bcs @keepPacked
  lda exp_grade
@keepPacked:
  jsr store_packed_grade
  jmp @count
@earlyField:
  lda sram_target_ptr+1
  jsr field_grade_ptr
  lda sram_target_version
  cmp #SRAM_FLIP
  bcs @compact
  jmp @write
:
  ; Update puzzle byte at slot + $C0 + exp_puz_idx
  ; Slot bases are page aligned. Indexed indirect carries into page 1.
  lda #SV_PUZ_BASE
  sta exp_ui_ptr
  lda sram_target_version
  cmp #SRAM_COMPACT
  bcc @write
@compact:
  ; Preserve the new clock bit and the earlier packed grade.
  ldy exp_puz_idx
  jsr classic_read
  sta exp_tmp1
  and #7
  cmp exp_grade
  bcs @count
  lda (exp_ui_ptr),y
  and #$F8
  ora exp_grade
  jsr v10_store
  jmp @count
@write:
  ldy exp_puz_idx
  lda (exp_ui_ptr),y
  sta exp_tmp1             ; old byte
  and #$07
  cmp exp_grade
  bcs @keep_g
  lda exp_grade
@keep_g:
  eor exp_tmp1
  and #7
  eor exp_tmp1
  ora #$80                 ; bit7 = solved
  jsr v10_store
@count:
  ; If newly solved (old bit7 == 0), increment SV_PUZ_SOLVED
  lda exp_tmp1
  bmi @commit
  lda #0
  sta exp_ui_ptr
  ldy #SV_PUZ_SOLVED
  ldx exp_puz_cat
  cpx #PUZ_PLUS
  bcs @commit              ; count new grades directly
  cpx #PUZ_FIELD
  bcc :+
  lda sram_target_ptr+1
  clc
  adc puz_page
  sta exp_ui_ptr+1
  ldy #SV_FIELD_SOLVED
:
  lda (exp_ui_ptr),y
  cmp #PUZ_COUNT
  bcs @commit
  clc
  adc #1
  jsr v10_store
@commit:
  jmp sram_commit_save

; -------------------------------------------------------------
;  Styled RECORDS / Leaderboards Screen (ESCR_RECORDS, Bank 2)
; -------------------------------------------------------------

record_offline: .byte "SAVING IS DISABLED",0
exp_records_enter:
  ldx #ESCR_RECORDS
  jsr ui_enter_card
  sta trn_mirror
  jsr puz_load_fall

exp_records_draw:
  ldx #<b2_rec_attr
  ldy #>b2_rec_attr
  jsr ui_card

  ; Gold Banner (row 2)
  b2_text 2, 6, str_rec_title
  bit sram_status
  bmi @profile
  b2_text 7, 7, @error
  b2_text 16, 7, record_offline
  b2_text 26, 10, @back
  jsr ui_strip
  .byte $F0, $2A,$0A,$4A,$5A,$1A,$0A,$0A,$8A
  jmp screen_on
@error: .byte "RECORDS UNAVAILABLE",0
@back: .byte "B/START MENU",0
@profile:
  b2_text 3, 8, str_vs_wins
  ldy #SV_VS_WINS
  jsr b2_profile_byte
  jsr ui_put_count
  jsr ui_space

  ; Section 1: 1P HIGH SCORES (rows 4..11)
  b2_text 4, 3, str_rec_1p

  ; Show every saved rank above the row 11 divider
  lda #0
  sta exp_tmp6             ; entry index 0..5
@r1p:
  lda exp_tmp6
  clc
  adc #5                   ; screen row 5..10
  ldx #3
  jsr ui_set_rc
  lda exp_tmp6
  clc
  adc #'1'
  sta PPUDATA
  lda #'.'
  jsr ui_put_spaced
  sta PPUDATA
  ; Point exp_ui_ptr to active slot + SV_1P_BOARD + idx*8
  lda exp_tmp6
  asl a
  asl a
  asl a
  clc
  adc #SV_1P_BOARD
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ; Check valid flag (+7)
  ldy #7
  lda (exp_ui_ptr),y
  beq @empty_1p
  jsr b2_put_score8
  jsr ui_space
  lda #'L'
  sta PPUDATA
  ldy #3
  lda (exp_ui_ptr),y
  jsr ui_put2d
  jsr ui_space
  ; Speed label (LO/MD/HI)
  ldy #4
  lda (exp_ui_ptr),y
  asl a
  tax
  lda b2_spd2,x
  sta PPUDATA
  lda b2_spd2+1,x
  jsr ui_put_spaced
  sta PPUDATA
  ldy #5
  lda (exp_ui_ptr),y
  jsr ui_put_grade
  jmp @next_1p
@empty_1p:
  lda #(str_rec_empty-str_rec_empty)
  jsr b2_short_text
@next_1p:
  inc exp_tmp6
  lda exp_tmp6
  cmp #SV_1P_SLOTS
  beq @r1p_done
  jmp @r1p
@r1p_done:

  lda #11
  jsr ui_divider

  ; Grades occupy eleven rows including the five Finals.
  lda trn_mirror
  beq :+
  b2_text 12, 3, str_rec_flip
  jmp records_totals
:
  b2_text 12, 3, str_rec_clr
records_totals:
  ldy #SV_RES_CLEARED
  jsr b2_training_byte
  ldy #TRN_LESSONS
  jsr ui_total
  lda #(str_rec_stars-str_rec_empty)
  jsr b2_short_text
  ldy #SV_RES_STARS
  jsr b2_training_byte
  ldy #TRN_LESSONS*3
  jsr ui_total

  ; Label each row with its lesson range, then eight grades.
  lda #0
  sta exp_tmp6
@rl:
  lda exp_tmp6
  and #7
  bne @rl_row
  lda exp_tmp6
  lsr
  lsr
  lsr
  clc
  adc #13
  ldx #3
  jsr ui_set_rc
  lda exp_tmp6
  clc
  adc #1
  jsr ui_put2d
  lda #'-'
  sta PPUDATA
  lda exp_tmp6
  clc
  adc #8
  cmp #TRN_LESSONS
  bcc :+
  lda #TRN_LESSONS
:
  jsr ui_put2d
  jsr ui_space
@rl_row:
  ldx exp_tmp6
  lda sram_slot_ptr+1
  jsr trn_record_address
  iny
  lda (exp_ui_ptr),y
  and #7
  jsr ui_put_grade
  jsr ui_space
  inc exp_tmp6
  lda exp_tmp6
  cmp #TRN_LESSONS
  bne @rl

  ; Row 24 fits four-digit counts and a three-digit streak
  b2_text 24, 3, str_rec_solv
  jsr b2_solved_streak

  ; Row 25: BEST STREAK: XXX  DAILY: X/5
  b2_text 25, 3, str_rec_best
  jsr b2_best_daily

  ; Divider row 26 + Footer row 27
  lda #26
  jsr ui_divider

  lda puz_page
  beq @normal
  b2_text 26, 4, str_rec_still
  jmp @footer
@normal:
  b2_text 26, 4, str_rec_normal
@footer:
  ui_position 26, 23
  lda #$FF
  jsr ui_put_spaced
  ldy #0
  jsr puz_classic_grade
  ldx #0
@count:
  jsr classic_read
  and #7
  cmp #6
  bne :+
  inx
:
  iny
  cpy #PUZ_COUNT
  bcc @count
  jsr field_count
  b2_text 27, 4, str_rec_foot
  ui_position 27, 14
  lda #'P'
  sta PPUDATA
  lda #'B'
  jsr ui_put_spaced
  jsr puz_classic_attempt
  ldy #0
  jsr b2_page
@timed:
  lda (exp_ui_ptr),y
  cmp #2
  bcc :+
  inx
:
  iny
  cpy #PUZ_COUNT
  bcc @timed
  jsr field_count
  jsr ui_strip
  .byte $F0, $2A,$5A,$0A,$0A,$0A,$4A,$0A,$8A

  jmp screen_on

; X counts the corresponding classic table. FIELD_SET grades
; start at $D4, immediately followed by the attempted/time bytes.
field_count:
  lda exp_puz_cat
  pha
  lda #PUZ_FIELD
  sta exp_puz_cat
  txa
  pha
  lda sram_slot_ptr+1
  jsr field_page
  sta exp_ui_ptr+1
  lda exp_ui_ptr
  beq @clocks
  lda #FIELD_GRADE
  sta exp_ui_ptr
  ldy #FIELD_SET-1
  ldx #0
@grade:
  lda (exp_ui_ptr),y
  and #7
  cmp #6
  bne :+
  inx
:
  dey
  bpl @grade
  ldy #FIELD_SET
  lda sram_slot_ptr+1
  jsr field_grade_ptr
@lateGrade:
  lda (exp_ui_ptr),y
  and #7
  cmp #6
  bne :+
  inx
:
  iny
  cpy #PACK_START
  bcc @lateGrade
@newGrade:
  jsr packed_active
  jsr packed_read_grade
  cmp #$86
  bne :+
  inx
:
  iny
  cpy #FIELD_COUNT
  bcc @newGrade
  ldy #$86
  bne @sum
@clocks:
  lda #FIELD_HIGH
  sta exp_ui_ptr
  ldy #FIELD_SET-1
  ldx #0
@time:
  lda (exp_ui_ptr),y
  cmp #2
  bcc :+
  inx
:
  dey
  bpl @time
  lda #<LATE_HIGH
  sta exp_ui_ptr
  lda puz_page
  beq :+
  lda #>LATE_STILL_HIGH
  bne @high
:
  lda #>LATE_HIGH
@high:
  clc
  adc sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #FIELD_SET-1
@lateTime:
  lda (exp_ui_ptr),y
  cmp #2
  bcc :+
  inx
:
  dey
  bpl @lateTime
  ; A win in the packed file always has a time. Grade and PB are
  ; committed in one slot and there are no pre-clock packed saves.
  ldy #PACK_START
@newTime:
  jsr packed_active
  jsr packed_read_grade
  bpl :+
  inx
:
  iny
  cpy #FIELD_COUNT
  bcc @newTime
  ldy #$80
@sum:
  stx exp_tmp0
  pla
  sta exp_tmp1
  pla
  sta exp_puz_cat
  tya
  tax
  lda exp_tmp1
  clc
  adc exp_tmp0
  jmp puz_count_total

b2_puzzle_byte:
  lda puz_page
  jmp b2_page
b2_training_byte:
  lda trn_mirror
  jmp b2_page
b2_profile_byte:
  lda #0
b2_page:
  ldx #0
b2_page_keep_x:
  bit sram_status
  bmi :+
  lda #0
  rts
:
  pha
  lda #0
  sta exp_ui_ptr
  pla
  clc
  adc sram_slot_ptr+1
  sta exp_ui_ptr+1
  lda (exp_ui_ptr),y
  rts

exp_records_tick:
  lda lv20_active
  beq @lv20_records
  jmp lv20_tick            ; Level 20 graduation cutscene shares this Bank 2 dispatch
@lv20_records:
  lda padnew
  and #(BTN_B|BTN_START)
  beq @stay
  jmp call_enter_menu
@stay:
  bit sram_status
  bpl @done
  lda padnew
  and #BTN_SELECT
  bne @training
  ; Compare Puzzle records without touching the saved FALL setting.
  lda padnew
  and #(BTN_LEFT|BTN_RIGHT)
  beq @done
  cmp #(BTN_LEFT|BTN_RIGHT)
  beq @done
  lda puz_page
  eor #STILL_PAGE
  sta puz_page
  jmp exp_records_draw
@done:
  rts
@training:
  lda trn_mirror
  eor #TRN_MIRROR_PAGE
  sta trn_mirror
  jmp exp_records_draw

.segment "BANK2_RO"

b2_rec_attr:
  .byte $5A,$00,$00,$FF,$AF,$55,$AA,$AA

b2_spd2:        .byte "LOMDHI"
