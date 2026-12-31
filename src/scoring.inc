; =====================================================================
;  Unified Scoring, Ranking/Grading, SRAM Leaderboards & RECORDS Screen
;  Lives in BANK2 / BANK2_RO.
; =====================================================================
.segment "BANK2"

; -------------------------------------------------------------
;  Shared Pattern Table 1 UI Helpers (Bank 2 copy)
; -------------------------------------------------------------

; Load styled 4-palette set for Expansion screens (matches pause_commentary aesthetic):
;   Pal 0: Cyan frame + white text ($0F, $16 red, $28 gold, $2C cyan) -> wait:
;     In PT1 normal font uses colour 3 (or 1/2/3), frame uses colour 3!
;     Let's match pause_commentary's exact palette so every PT1 glyph looks crisp:
;       Pal 0: $0F, $16, $28, $30  (white text/frames, red/gold accents)
;       Pal 1: $0F, $2C, $3C, $28  (gold banner / highlights)
;       Pal 2: $0F, $1A, $2A, $2C  (cyan headers / frames)
;       Pal 3: $0F, $16, $28, $2A  (green RX / pass / stars, red/gold virus icons)
b2_load_ui_pal:
  bit PPUSTATUS
  lda #$3F
  sta PPUADDR
  lda #0
  sta PPUADDR
  ldx #0
@l:
  lda b2_ui_palette,x
  sta PPUDATA
  inx
  cpx #32
  bne @l
  rts

; Clear $2000 nametable to spaces and fill attributes from exp_ui_ptr (64 bytes)
b2_clear_nt:
  bit PPUSTATUS
  lda #$20
  sta PPUADDR
  lda #0
  sta PPUADDR
  ldx #0
  lda #' '
@c1:
  sta PPUDATA
  sta PPUDATA
  sta PPUDATA
  inx
  bne @c1
@c2:
  sta PPUDATA
  inx
  cpx #192
  bne @c2
  ldy #0
@at:
  lda (exp_ui_ptr),y
  sta PPUDATA
  iny
  cpy #64
  bne @at
  rts

; Set PPUADDR to $2000 + row(A)*32 + col(X). Clobbers A, exp_tmp0, exp_tmp1.
b2_set_rc:
  stx exp_tmp0
  sta exp_tmp1
  lda #0
  sta exp_tmp2
  lda exp_tmp1
  asl a
  asl a
  asl a
  asl a
  rol exp_tmp2
  asl a
  rol exp_tmp2
  ora exp_tmp0
  pha
  lda exp_tmp2
  clc
  adc #$20
  sta PPUADDR
  pla
  sta PPUADDR
  rts

; Write null-terminated string at (exp_ui_ptr) to PPUDATA. Clobbers A, Y.
b2_puts:
  ldy #0
@l:
  lda (exp_ui_ptr),y
  beq @d
  sta PPUDATA
  iny
  bne @l
@d:
  rts

; Draw outer frame top/bottom/divider/sides on cols 1..30 (width 30)
; A = row, X = left tile, Y = right tile, exp_tmp3 = fill tile
b2_hline:
  stx exp_tmp4
  sty exp_tmp5
  ldx #1
  jsr b2_set_rc
  lda exp_tmp4
  sta PPUDATA
  lda exp_tmp3
  ldx #28
@f:
  sta PPUDATA
  dex
  bne @f
  lda exp_tmp5
  sta PPUDATA
  rts

; Draw vertical side borders on rows A..X (inclusive) at cols 1 and 30
b2_vbars:
  sta exp_tmp6
  stx exp_tmp7
@r:
  lda exp_tmp6
  ldx #1
  jsr b2_set_rc
  lda #UI_V
  sta PPUDATA
  lda exp_tmp6
  ldx #30
  jsr b2_set_rc
  lda #UI_V
  sta PPUDATA
  inc exp_tmp6
  lda exp_tmp6
  cmp exp_tmp7
  bcc @r
  beq @r
  rts

; Draw standard outer box (rows 1..28, cols 1..30) with gold banner on row 2
b2_draw_shell:
  ; Row 1: top border
  lda #UI_H
  sta exp_tmp3
  lda #1
  ldx #UI_TL
  ldy #UI_TR
  jsr b2_hline
  ; Rows 2..27: side borders
  lda #2
  ldx #27
  jsr b2_vbars
  ; Row 3: divider under banner
  lda #UI_H
  sta exp_tmp3
  lda #3
  ldx #UI_ML
  ldy #UI_MR
  jsr b2_hline
  ; Row 28: bottom border
  lda #UI_H
  sta exp_tmp3
  lda #28
  ldx #UI_BL
  ldy #UI_BR
  jsr b2_hline
  rts

; Preserve two digits below 100, handle case 216 and streaks to 255.
b2_put_count:
  cmp #100
  bcc b2_put2d
  ldx #'1'
  cmp #200
  bcc :+
  inx
  sbc #100
:
  stx PPUDATA
  sec
  sbc #100
; Write 2 decimal digits (00..99) for value in A to PPUDATA. Clobbers A, X.
b2_put2d:
  ldx #0
@t:
  cmp #10
  bcc @d
  sbc #10
  inx
  jmp @t
@d:
  pha
  txa
  clc
  adc #'0'
  sta PPUDATA
  pla
  clc
  adc #'0'
  sta PPUDATA
  rts

; Write grade char ('-', 'D', 'C', 'B', 'A', 'S') for A=0..5 to PPUDATA
b2_put_grade:
  cmp #6
  bcc @ok
  lda #0
@ok:
  tax
  lda b2_grade_chars,x
  sta PPUDATA
  rts

; Convert 24-bit score at (exp_ui_ptr) (3 bytes LE, in units of 100) to 8 ASCII digits in PPUDATA
b2_put_score8:
  ldy #0
  lda (exp_ui_ptr),y
  sta exp_tmp0
  iny
  lda (exp_ui_ptr),y
  sta exp_tmp1
  iny
  lda (exp_ui_ptr),y
  sta exp_tmp2
  ; Emit 6 decimal digits from 24-bit value, followed by "00"
  ldx #0
@dig:
  lda #0
  sta exp_tmp3
@sub:
  sec
  lda exp_tmp0
  sbc b2_pow10_lo,x
  sta exp_tmp4
  lda exp_tmp1
  sbc b2_pow10_md,x
  sta exp_tmp5
  lda exp_tmp2
  sbc b2_pow10_hi,x
  bcc @done_d
  sta exp_tmp2
  lda exp_tmp4
  sta exp_tmp0
  lda exp_tmp5
  sta exp_tmp1
  inc exp_tmp3
  jmp @sub
@done_d:
  lda exp_tmp3
  clc
  adc #'0'
  sta PPUDATA
  inx
  cpx #6
  bne @dig
  lda #'0'
  sta PPUDATA
  sta PPUDATA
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

; Record a 1P run into the sorted 6-entry 1P leaderboard in SRAM.
; Skips if score == 0 or SRAM not present.
exp_record_1p_score:
  lda sram_status
  bmi @has_sram
  rts
@has_sram:
  lda P1::score
  ora P1::score+1
  ora P1::score+2
  bne @has_score
  rts
@has_score:
  jsr exp_calc_1p_grade
  sta exp_grade
  jsr sram_begin_save
  ; sram_target_ptr points to inactive slot (+$0000); copy active payload already done!
  ; Increment SV_1P_GAMES
  lda sram_target_ptr
  sta exp_ui_ptr
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_1P_GAMES
  lda (exp_ui_ptr),y
  cmp #$FF
  beq @noinc
  clc
  adc #1
  sta (exp_ui_ptr),y
@noinc:
  ; Find insertion slot 0..5 where P1::score > slot.score
  lda #0
  sta exp_tmp6             ; slot index 0..5
@find:
  lda exp_tmp6
  asl a
  asl a
  asl a
  clc
  adc #SV_1P_BOARD
  tay                      ; Y = offset of entry
  ; Compare P1::score (3B LE) vs entry[0..2]
  lda (exp_ui_ptr),y
  sta exp_tmp0
  iny
  lda (exp_ui_ptr),y
  sta exp_tmp1
  iny
  lda (exp_ui_ptr),y
  sta exp_tmp2
  ; Compare high -> mid -> low
  lda P1::score+2
  cmp exp_tmp2
  bcc @next
  bne @insert
  lda P1::score+1
  cmp exp_tmp1
  bcc @next
  bne @insert
  lda P1::score
  cmp exp_tmp0
  bcc @next
  beq @next
  jmp @insert
@next:
  inc exp_tmp6
  lda exp_tmp6
  cmp #SV_1P_SLOTS
  bcc @find
  jmp @commit              ; still commit SV_1P_GAMES increment
@insert:
  ; Shift entries [exp_tmp6 .. 4] down to [exp_tmp6+1 .. 5]
  lda #SV_1P_SLOTS-1
  sta exp_tmp7
@sh_loop:
  lda exp_tmp7
  cmp exp_tmp6
  beq @write_new
  sec
  sbc #1
  asl a
  asl a
  asl a
  clc
  adc #SV_1P_BOARD
  tax                      ; src offset
  lda exp_tmp7
  asl a
  asl a
  asl a
  clc
  adc #SV_1P_BOARD
  sta exp_tmp3             ; dst offset
  lda #8
  sta exp_tmp4
@cp8:
  txa
  tay
  lda (exp_ui_ptr),y
  ldy exp_tmp3
  sta (exp_ui_ptr),y
  inx
  inc exp_tmp3
  dec exp_tmp4
  bne @cp8
  dec exp_tmp7
  jmp @sh_loop
@write_new:
  lda exp_tmp6
  asl a
  asl a
  asl a
  clc
  adc #SV_1P_BOARD
  tay
  lda P1::score
  sta (exp_ui_ptr),y
  iny
  lda P1::score+1
  sta (exp_ui_ptr),y
  iny
  lda P1::score+2
  sta (exp_ui_ptr),y
  iny
  lda P1::level
  sta (exp_ui_ptr),y
  iny
  lda P1::speed
  sta (exp_ui_ptr),y
  iny
  lda exp_grade
  sta (exp_ui_ptr),y
  iny
  lda P1::avatar
  sta (exp_ui_ptr),y
  iny
  lda #1                   ; valid entry flag
  sta (exp_ui_ptr),y
@commit:
  jmp sram_commit_save
@ret:
  rts

; Record Training lesson completion into SRAM.
; Inputs: exp_lesson (0..55), exp_grade (1..5), exp_caps_used, exp_stars (1..3)
exp_save_training_b2:
  lda sram_status
  bmi :+
  rts
:
  jsr sram_begin_save
  lda sram_target_ptr
  sta exp_ui_ptr
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
  ; Commit the new time in the same CRC slot as the grade.
  ldx trn_faster
  beq @grades
  clc
  adc #>SV_TRN_TIME
  sta exp_ui_ptr+1
  lda exp_lesson
  asl
  adc #<SV_TRN_TIME
  tay
  lda gframe
  sta (exp_ui_ptr),y
  iny
  lda gframe+1
  sta (exp_ui_ptr),y
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
@grades:
  ; Older records stay in place. Advance the page for Fellowship.
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc :+
  inc exp_ui_ptr+1
:
  lda exp_lesson
  asl a
  asl a
  clc
  adc #SV_TRN_BASE
  bcc :+
  inc exp_ui_ptr+1
:
  tay
  ; +0: completed = 1
  lda #1
  sta (exp_ui_ptr),y
  iny
  ; +1: best_grade = max(old, exp_grade)
  lda (exp_ui_ptr),y
  cmp exp_grade
  bcs @kg
  lda exp_grade
  sta (exp_ui_ptr),y
@kg:
  iny
  ; +2: best_caps = min(old, exp_caps_used) if old != 0
  lda (exp_ui_ptr),y
  beq @sc
  cmp exp_caps_used
  bcc @kc
@sc:
  lda exp_caps_used
  sta (exp_ui_ptr),y
@kc:
  iny
  ; +3: best_stars = max(old, exp_stars)
  lda (exp_ui_ptr),y
  cmp exp_stars
  bcs @ks
  lda exp_stars
  sta (exp_ui_ptr),y
@ks:
  ; Recompute SV_RES_CLEARED and SV_RES_STARS across all lessons
  lda #0
  sta exp_tmp0             ; cleared count
  sta exp_tmp1             ; stars sum
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
  ldx #0
@sum:
  cpx #($100-SV_TRN_BASE)/4
  beq @page
  cpx #TRN_FIRST_PAGE
  bne :+
@page:
  inc exp_ui_ptr+1
:
  txa
  asl a
  asl a
  clc
  adc #SV_TRN_BASE
  tay
  lda (exp_ui_ptr),y
  beq @sn
  inc exp_tmp0
  iny
  iny
  iny
  lda (exp_ui_ptr),y
  clc
  adc exp_tmp1
  sta exp_tmp1
@sn:
  inx
  cpx #TRN_LESSONS
  bne @sum
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_RES_CLEARED
  lda exp_tmp0
  sta (exp_ui_ptr),y
  ldy #SV_RES_STARS
  lda exp_tmp1
  sta (exp_ui_ptr),y
  jmp sram_commit_save
@ret:
  rts

; Record Puzzle solve (A=1) or fail/streak-break (A=0) into SRAM.
; Inputs: exp_puz_idx (0..215), exp_grade (1..5), exp_in_daily, exp_daily_ok
exp_save_puzzle_b2:
  sta exp_tmp7             ; 1=solved, 0=failed
  lda sram_status
  bmi @sp_ok
  rts
@sp_ok:
  jsr sram_begin_save
  lda sram_target_ptr
  sta exp_ui_ptr
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
  lda exp_tmp7
  bne @solved
  ; Failed: reset current streak to 0
  ldy #SV_PUZ_STREAK
  lda #0
  sta (exp_ui_ptr),y
  ldy #SV_STREAK_CASE
  sta (exp_ui_ptr),y
  jmp sram_commit_save
@solved:
  ; Repeating a clear can improve the grade and Daily score. Count it
  ; once even across a return to the picker or a power cycle.
  ldy #SV_STREAK_CASE
  lda exp_puz_idx
  clc
  adc #1
  cmp (exp_ui_ptr),y
  beq @bs_ok
  sta (exp_ui_ptr),y
  ; Increment streak and update best streak
  ldy #SV_PUZ_STREAK
  lda (exp_ui_ptr),y
  cmp #$FF
  beq @st_ok
  clc
  adc #1
  sta (exp_ui_ptr),y
@st_ok:
  sta exp_tmp0
  ldy #SV_PUZ_BEST_STR
  lda (exp_ui_ptr),y
  cmp exp_tmp0
  bcs @bs_ok
  lda exp_tmp0
  sta (exp_ui_ptr),y
@bs_ok:
  ; Update Daily Dose best if in daily
  lda exp_in_daily
  beq @nodaily
  ldy #SV_DAILY_BEST
  lda (exp_ui_ptr),y
  cmp exp_daily_ok
  bcs @nodaily
  lda exp_daily_ok
  sta (exp_ui_ptr),y
@nodaily:
  ; Update puzzle byte at slot + $C0 + exp_puz_idx
  ; Since $C0 + 215 = $197 (> 255), compute 16-bit address in exp_ui_ptr!
  lda sram_target_ptr
  clc
  adc #SV_PUZ_BASE
  sta exp_tmp4
  lda sram_target_ptr+1
  adc #0
  sta exp_tmp5
  lda exp_tmp4
  clc
  adc exp_puz_idx
  sta exp_tmp4
  lda exp_tmp5
  adc #0
  sta exp_tmp5
  ; Read existing puzzle byte
  lda exp_tmp4
  sta exp_ui_ptr
  lda exp_tmp5
  sta exp_ui_ptr+1
  ldy #0
  lda (exp_ui_ptr),y
  sta exp_tmp1             ; old byte
  and #$07
  cmp exp_grade
  bcs @keep_g
  lda exp_grade
@keep_g:
  ora #$80                 ; bit7 = solved
  sta (exp_ui_ptr),y
  ; If newly solved (old bit7 == 0), increment SV_PUZ_SOLVED
  lda exp_tmp1
  bmi @commit
  lda sram_target_ptr
  sta exp_ui_ptr
  lda sram_target_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_PUZ_SOLVED
  lda (exp_ui_ptr),y
  cmp #PUZ_COUNT
  bcs @commit
  clc
  adc #1
  sta (exp_ui_ptr),y
@commit:
  jmp sram_commit_save
@ret:
  rts

; -------------------------------------------------------------
;  Styled RECORDS / Leaderboards Screen (ESCR_RECORDS, Bank 2)
; -------------------------------------------------------------

exp_records_enter:
  lda #3
  sta mode
  lda #ESCR_RECORDS
  sta exp_screen
  lda #0
  sta exp_arm
  jsr exp_records_draw
  rts

exp_records_draw:
  jsr screen_off
  jsr hide_sprites
  jsr b2_load_ui_pal
  lda #<b2_rec_attr
  sta exp_ui_ptr
  lda #>b2_rec_attr
  sta exp_ui_ptr+1
  jsr b2_clear_nt
  jsr b2_draw_shell

  ; Gold Banner (row 2)
  lda #2
  ldx #6
  jsr b2_set_rc
  lda #<str_rec_title
  sta exp_ui_ptr
  lda #>str_rec_title
  sta exp_ui_ptr+1
  jsr b2_puts

  ; Section 1: 1P HIGH SCORES (rows 4..11)
  lda #4
  ldx #3
  jsr b2_set_rc
  lda #<str_rec_1p
  sta exp_ui_ptr
  lda #>str_rec_1p
  sta exp_ui_ptr+1
  jsr b2_puts

  ; Draw top 5 1P entries from active SRAM slot
  lda #0
  sta exp_tmp6             ; entry index 0..4
@r1p:
  lda exp_tmp6
  clc
  adc #6                   ; screen row 6..10
  ldx #3
  jsr b2_set_rc
  lda exp_tmp6
  clc
  adc #'1'
  sta PPUDATA
  lda #'.'
  sta PPUDATA
  lda #' '
  sta PPUDATA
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
  lda #' '
  sta PPUDATA
  lda #'L'
  sta PPUDATA
  ldy #3
  lda (exp_ui_ptr),y
  jsr b2_put2d
  lda #' '
  sta PPUDATA
  ; Speed label (LO/MD/HI)
  ldy #4
  lda (exp_ui_ptr),y
  asl a
  tax
  lda b2_spd2,x
  sta PPUDATA
  lda b2_spd2+1,x
  sta PPUDATA
  lda #' '
  sta PPUDATA
  lda #' '
  sta PPUDATA
  ldy #5
  lda (exp_ui_ptr),y
  jsr b2_put_grade
  jmp @next_1p
@empty_1p:
  lda #<str_rec_empty
  sta exp_ui_ptr
  lda #>str_rec_empty
  sta exp_ui_ptr+1
  jsr b2_puts
@next_1p:
  inc exp_tmp6
  lda exp_tmp6
  cmp #5
  beq @r1p_done
  jmp @r1p
@r1p_done:

  ; Divider row 12
  lda #UI_H
  sta exp_tmp3
  lda #12
  ldx #UI_ML
  ldy #UI_MR
  jsr b2_hline

  ; Section 2: RESIDENCY PROGRESS (rows 13..18)
  ; Totals followed by five rows of eight grades
  lda #13
  ldx #3
  jsr b2_set_rc
  lda #<str_rec_clr
  sta exp_ui_ptr
  lda #>str_rec_clr
  sta exp_ui_ptr+1
  jsr b2_puts
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_RES_CLEARED
  lda (exp_ui_ptr),y
  jsr b2_put2d
  lda #'/'
  sta PPUDATA
  lda #TRN_LESSONS
  jsr b2_put2d
  lda #<str_rec_stars
  sta exp_ui_ptr
  lda #>str_rec_stars
  sta exp_ui_ptr+1
  jsr b2_puts
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_RES_STARS
  lda (exp_ui_ptr),y
  jsr b2_put_count
  lda #'/'
  sta PPUDATA
  lda #TRN_LESSONS*3
  jsr b2_put_count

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
  adc #14
  ldx #3
  jsr b2_set_rc
  lda exp_tmp6
  clc
  adc #1
  jsr b2_put2d
  lda #'-'
  sta PPUDATA
  lda exp_tmp6
  clc
  adc #8
  jsr b2_put2d
  lda #' '
  sta PPUDATA
@rl_row:
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  lda exp_tmp6
  cmp #TRN_FIRST_PAGE
  bcc :+
  inc exp_ui_ptr+1
:
  asl a
  asl a
  clc
  adc #(SV_TRN_BASE+1)
  bcc :+
  inc exp_ui_ptr+1
:
  tay
  lda (exp_ui_ptr),y
  jsr b2_put_grade
  lda #' '
  sta PPUDATA
  inc exp_tmp6
  lda exp_tmp6
  cmp #TRN_LESSONS
  bne @rl

  ; Row 22: SOLVED: XXX/216 STREAK: XXX
  lda #22
  ldx #3
  jsr b2_set_rc
  lda #<str_rec_solv
  sta exp_ui_ptr
  lda #>str_rec_solv
  sta exp_ui_ptr+1
  jsr b2_puts
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_PUZ_SOLVED
  lda (exp_ui_ptr),y
  jsr b2_put_count
  lda #'/'
  sta PPUDATA
  lda #PUZ_COUNT
  jsr b2_put_count
  lda #<str_rec_strk
  sta exp_ui_ptr
  lda #>str_rec_strk
  sta exp_ui_ptr+1
  jsr b2_puts
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_PUZ_STREAK
  lda (exp_ui_ptr),y
  jsr b2_put_count

  ; Row 23: BEST STREAK: XXX  DAILY: X/5
  lda #23
  ldx #3
  jsr b2_set_rc
  lda #<str_rec_best
  sta exp_ui_ptr
  lda #>str_rec_best
  sta exp_ui_ptr+1
  jsr b2_puts
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_PUZ_BEST_STR
  lda (exp_ui_ptr),y
  jsr b2_put_count
  lda #<str_rec_daily
  sta exp_ui_ptr
  lda #>str_rec_daily
  sta exp_ui_ptr+1
  jsr b2_puts
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_DAILY_BEST
  lda (exp_ui_ptr),y
  clc
  adc #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda #'5'
  sta PPUDATA

  ; Divider row 25 + Footer row 26
  lda #UI_H
  sta exp_tmp3
  lda #25
  ldx #UI_ML
  ldy #UI_MR
  jsr b2_hline

  lda #26
  ldx #4
  jsr b2_set_rc
  lda #<str_rec_foot
  sta exp_ui_ptr
  lda #>str_rec_foot
  sta exp_ui_ptr+1
  jsr b2_puts

  jmp screen_on

exp_records_tick:
  lda lv20_active
  beq @lv20_records
  jmp lv20_tick            ; Level 20 graduation cutscene shares this Bank 2 dispatch
@lv20_records:
  lda exp_arm
  bne @armed
  lda pad1
  ora pad2
  and #(BTN_START|BTN_A|BTN_B)
  bne @wait
  lda #1
  sta exp_arm
@wait:
  rts
@armed:
  lda padnew
  and #(BTN_B|BTN_START)
  beq @stay
  lda #11
  jsr audio_sfx
  lda #ESCR_NONE
  sta exp_screen
  jmp call_enter_menu
@stay:
  rts

.segment "BANK2_RO"

b2_ui_palette:
  ; BG palettes 0..3 (PT1 ASCII uses color 1, frames use color 3)
  .byte $0F, $30, $28, $30   ; pal 0: crisp bright white text & frames
  .byte $0F, $28, $30, $28   ; pal 1: bright gold banner & highlights
  .byte $0F, $2C, $30, $2C   ; pal 2: bright cyan frame & section headers
  .byte $0F, $2A, $30, $2A   ; pal 3: bright green card / solved / stars
  ; Sprite palettes 0..3 (for mascot portraits)
  .byte $0F, $16, $28, $30
  .byte $0F, $12, $2C, $30
  .byte $0F, $1A, $2A, $30
  .byte $0F, $16, $28, $21

b2_rec_attr:
  ; 8x8 attribute blocks (each covers 4x4 tiles = rows 0..3, 4..7, 8..11, 12..15, 16..19, 20..23, 24..27, 28..31)
  ; Row 0..3: top pal2 (cyan), bottom pal1 (gold banner) -> %01011010 = $5A
  .byte $5A,$5A,$5A,$5A,$5A,$5A,$5A,$5A
  ; Row 4..7: pal0 (white) for 1P scores -> $00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  ; Row 8..11: pal0 (white) -> $00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  ; Row 12..15: pal3 (green) for Residency -> $FF
  .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
  ; Row 16..19: top pal3 (green), bottom pal2 (cyan) -> %10101111 = $AF
  .byte $AF,$AF,$AF,$AF,$AF,$AF,$AF,$AF
  ; Row 20..23: pal1 (gold) for Case Files -> $55
  .byte $55,$55,$55,$55,$55,$55,$55,$55
  ; Row 24..27: pal2 (cyan) for footer -> $AA
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  ; Row 28..31: pal2 (cyan) bottom frame -> $AA
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA

b2_grade_chars: .byte '-', 'D', 'C', 'B', 'A', 'S'
b2_spd2:        .byte "LOMDHI"
b2_pow10_lo:    .byte <100000, <10000, <1000, <100, <10, <1
b2_pow10_md:    .byte >100000, >10000, >1000, >100, >10, >1
b2_pow10_hi:    .byte ^100000, ^10000, ^1000, ^100, ^10, ^1

str_rec_title: .byte "MED SCHOOL RECORDS",0
str_rec_1p:    .byte "1P HIGH SCORES",0
str_rec_empty: .byte "--------  ---  --   -",0
str_rec_clr:   .byte "CLEAR: ",0
str_rec_stars: .byte " STARS: ",0   ; one leading space: "  STARS: " pushed the final digit of xx/15 onto col 30, the right border
str_rec_solv:  .byte "SOLVED: ",0
str_rec_strk:  .byte  " STREAK: ",0
str_rec_best:  .byte "BEST: ",0
str_rec_daily: .byte "    DAILY: ",0
str_rec_foot:  .byte "B OR START: MAIN MENU",0
