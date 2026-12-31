; =====================================================================
;  Med School Residency: Training / Story Mode (Phase 2, Lessons 1-64)
;  Lives in BANK1 / BANK1_RO alongside pause commentary.
; =====================================================================
.segment "BANK1"

; -------------------------------------------------------------
;  Bank 1 Pattern Table 1 UI Helpers (compact, mirrors Bank 2)
; -------------------------------------------------------------
; draw_nt leaves ptr just past the compressed stream. Only patch the
; solo playfield, never the menu, title or a versus board. These labels
; live in the static left panel and cost no additional vblank writes.
b1_preset_labels:
  lda ptr
  cmp #<nt_game_end
  bne @return
  lda ptr+1
  cmp #>nt_game_end
  bne @return
  lda exp_mode
  bne :+
@return:
  rts
:
  lda #4
  ldx #2
  jsr b1_set_rc
  ldx #0
  lda exp_mode
  cmp #EXP_TRAINING
  bne @case
  lda trn_race
  beq :+
  ldx #10
  bne :+
@case:
  ldx #5
:
  ldy #5
@title:
  lda @titles,x
  sta PPUDATA
  inx
  dey
  bne @title
  lda P1::level
  cmp #100
  bcc @par
  lda #5
  ldx #2
  jsr b1_set_rc
  lda #'1'
  sta PPUDATA
@par:
  lda #16
  ldx #2
  jsr b1_set_rc
  lda #'P'
  sta PPUDATA
  lda #'A'
  sta PPUDATA
  lda #'R'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  lda exp_caps_par
  clc
  adc #'0'
  sta PPUDATA
  lda exp_mode
  cmp #EXP_TRAINING
  bne :+
  lda trn_race
  beq :+
  lda #18
  ldx #2
  jsr b1_set_rc
  jmp trn_print_best
:
  lda exp_obj_type
  ldy #0
  cmp #OBJ_RELAY
  beq @label
  cmp #OBJ_PULSE
  beq @pulse
  ldy #16
  cmp #OBJ_SEND
  beq @label
  ldy #24
  cmp #OBJ_EMPTY
  bne @other
  beq @label
@pulse:
  ldy #8
@label:
  tya
  pha
  lda #18
  ldx #2
  jsr b1_set_rc
  pla
  clc
  adc #<@relay
  sta exp_ui_ptr
  lda #>@relay
  adc #0
  sta exp_ui_ptr+1
  jmp b1_puts
@relay: .byte "2X/DROP",0,"PULSE  ",0
        .byte "2L/DROP",0,"EMPTY",0
@other:
  cmp #OBJ_CHAIN_2X
  beq @goal
  cmp #OBJ_TIME
  bne @done
@goal:
  lda #18
  ldx #2
  jsr b1_set_rc
  lda exp_obj_param
  clc
  adc #'0'
  sta PPUDATA
  ldx #0
  lda exp_obj_type
  cmp #OBJ_TIME
  bne :+
  ldx #7
:
  ldy #7
@text:
  lda @goals,x
  sta PPUDATA
  inx
  dey
  bne @text
@done:
  rts
@titles: .byte "DRILL","CASE ","RACE "
@goals:  .byte "X CHAIN","S LIMIT"

b1_load_ui_pal:
  bit PPUSTATUS
  lda #$3F
  sta PPUADDR
  lda #0
  sta PPUADDR
  ldx #0
@l:
  lda b1_ui_palette,x
  sta PPUDATA
  inx
  cpx #32
  bne @l
  rts

b1_clear_nt:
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

b1_set_rc:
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

b1_puts:
  txa
  pha
  ldy #0
@l:
  lda (exp_ui_ptr),y
  beq @d
  jsr @expand
  iny
  bne @l
@d:
  pla
  tax
  rts
; High bytes name two earlier symbols. The generator bounds recursion.
@expand:
  bpl @literal
  asl
  tax
  lda trn_pairs+1,x
  pha
  lda trn_pairs,x
  jsr @expand
  pla
  jmp @expand
@literal:
  sta PPUDATA
  rts

b1_hline:
  stx exp_tmp4
  sty exp_tmp5
  ldx #1
  jsr b1_set_rc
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

b1_vbars:
  sta exp_tmp6
  stx exp_tmp7
@r:
  lda exp_tmp6
  ldx #1
  jsr b1_set_rc
  lda #UI_V
  sta PPUDATA
  lda exp_tmp6
  ldx #30
  jsr b1_set_rc
  lda #UI_V
  sta PPUDATA
  inc exp_tmp6
  lda exp_tmp6
  cmp exp_tmp7
  bcc @r
  beq @r
  rts

b1_draw_shell:
  lda #UI_H
  sta exp_tmp3
  lda #1
  ldx #UI_TL
  ldy #UI_TR
  jsr b1_hline
  lda #2
  ldx #27
  jsr b1_vbars
  lda #UI_H
  sta exp_tmp3
  lda #3
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline
  lda #UI_H
  sta exp_tmp3
  lda #28
  ldx #UI_BL
  ldy #UI_BR
  jsr b1_hline
  rts

b1_put_grade:
  cmp #6
  bcc @ok
  lda #0
@ok:
  tax
  lda b1_grade_chars,x
  sta PPUDATA
  rts

; -------------------------------------------------------------
;  Residency Lesson Picker (ESCR_TRN_PICK)
; -------------------------------------------------------------
trn_number:
  clc
  adc #1
  jmp trn_put_number

trn_picker_enter:
  lda #3
  sta mode
  lda #ESCR_TRN_PICK
  sta exp_screen
  lda #0
  sta exp_arm
  jmp trn_picker_draw

trn_picker_draw:
  jsr screen_off
  jsr hide_sprites
  jsr b1_load_ui_pal
  lda #<b1_trn_attr
  sta exp_ui_ptr
  lda #>b1_trn_attr
  sta exp_ui_ptr+1
  jsr b1_clear_nt
  jsr b1_draw_shell

  ; Gold Banner (row 2)
  lda #2
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_title
  sta exp_ui_ptr
  lda #>str_trn_title
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Curriculum header (row 5)
  lda #5
  ldx #3
  jsr b1_set_rc
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc @basic
  cmp #TRN_CHIEF
  bcc @fellow
  cmp #TRN_CALL
  bcc :+
  cmp #TRN_LINK
  bcc @call
  cmp #TRN_LONG
  bcc @link
  cmp #TRN_PULSE
  bcc @long
  lda #<str_pulse
  sta exp_ui_ptr
  lda #>str_pulse
  jmp @subtitle
@long:
  lda #<str_long
  sta exp_ui_ptr
  lda #>str_long
  jmp @subtitle
@link:
  lda #<str_link
  sta exp_ui_ptr
  lda #>str_link
  jmp @subtitle
@call:
  lda #<str_call
  sta exp_ui_ptr
  lda #>str_call
  jmp @subtitle
:
  lda #<str_chief
  sta exp_ui_ptr
  lda #>str_chief
  jmp @subtitle
@fellow:
  lda #<str_fellow
  sta exp_ui_ptr
  lda #>str_fellow
  jmp @subtitle
@basic:
  lda #<str_trn_sub
  sta exp_ui_ptr
  lda #>str_trn_sub
@subtitle:
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Lesson rows (rows 6..21, one per lesson)
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcs :+
  lda #0
:
  and #$F8
  sta exp_tmp7
  sta exp_tmp6
@lrow:
  ; row = 6 + lesson within page
  lda exp_tmp6
  sec
  sbc exp_tmp7
  clc
  adc #6
  ldx #3
  jsr b1_set_rc
  lda exp_tmp6
  cmp exp_lesson
  bne @na
  lda #UI_ARROW
  jmp @pa
@na:
  lda #' '
@pa:
  sta PPUDATA
  lda exp_tmp6
  jsr trn_number
  lda #'.'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  ; Lesson name (up to 17 characters)
  ldx exp_tmp6
  jsr trn_show_name

  ; Advanced records are one page above the linear offset.
  lda exp_tmp6
  sec
  sbc exp_tmp7
  clc
  adc #6
  ldx #25
  jsr b1_set_rc
  lda #'('
  sta PPUDATA
  ldx exp_tmp6
  jsr trn_grade
  jsr b1_put_grade
  lda #')'
  sta PPUDATA


  inc exp_tmp6
  lda exp_tmp6
  cmp #TRN_FIRST_PAGE
  beq @lrow_done
  cmp #TRN_CHIEF
  beq :+
  cmp #TRN_CALL
  beq :+
  cmp #TRN_LINK
  beq :+
  cmp #TRN_LONG
  beq :+
  cmp #TRN_PULSE
  beq :+
  cmp #TRN_LESSONS
  bne @more_rows
:
  ; Show the selected advanced objective below the shorter list.
  lda #16
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_obj
  sta exp_ui_ptr
  lda #>str_coach_obj
  sta exp_ui_ptr+1
  jsr b1_puts
  ldx exp_lesson
  jsr trn_show_obj
  lda #19
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_par
  sta exp_ui_ptr
  lda #>str_coach_par
  sta exp_ui_ptr+1
  jsr b1_puts
  jsr trn_draw_par
  jmp @lrow_done
@more_rows:
  jmp @lrow
@lrow_done:

  ; Selected lesson instructor (row 22)
  lda #22
  ldx #4
  jsr b1_set_rc
  lda #<str_trn_coach
  sta exp_ui_ptr
  lda #>str_trn_coach
  sta exp_ui_ptr+1
  jsr b1_puts
  ldy exp_lesson
  ldx trn_mascot_id,y
  lda trn_inst_lo,x
  sta exp_ui_ptr
  lda trn_inst_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Divider row 23 + Footer
  lda #UI_H
  sta exp_tmp3
  lda #23
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  lda #25
  ldx #3
  jsr b1_set_rc
  lda #<str_trn_f1
  sta exp_ui_ptr
  lda #>str_trn_f1
  sta exp_ui_ptr+1
  jsr b1_puts

  lda #26
  ldx #3
  jsr b1_set_rc
  lda #<str_trn_f2
  sta exp_ui_ptr
  lda #>str_trn_f2
  sta exp_ui_ptr+1
  jsr b1_puts

  jmp screen_on

; X = lesson. Return best grade without disturbing the scan index.
trn_grade:
  lda sram_status
  bmi :+
  lda #0
  rts
:
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  txa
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
  rts

; RIGHT finds the next ungraded lesson. LEFT finds a completed drill
; that can still earn stars. Never leave the current lesson on no match.
trn_find:
  and #BTN_LEFT
  sta exp_tmp4
  ldx exp_lesson
@next:
  inx
  cpx #TRN_LESSONS
  bcc :+
  ldx #0
:
  cpx exp_lesson
  beq @none
  jsr trn_grade
  ldy exp_tmp4
  bne @improve
  cmp #GR_NONE
  bne @next
  beq @found
@improve:
  cmp #GR_NONE
  beq @next
  cmp #GR_S
  bcs @next
@found:
  stx exp_lesson
  lda #9
  jsr audio_sfx
  jmp trn_picker_draw
@none:
  rts

trn_picker_tick:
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
  and #BTN_SELECT
  bne :+
  lda padnew
  and #(BTN_LEFT|BTN_RIGHT)
  beq @vertical
  jmp trn_find
:
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc @fellow
  and #$F8
  clc
  adc #8
  cmp #TRN_LESSONS
  bcc :+
  lda #0
  beq :+
@fellow:
  lda #TRN_FIRST_PAGE
:
  sta exp_lesson
  jmp @rd
@vertical:
  lda padnew
  and #BTN_DOWN
  beq @nup
  inc exp_lesson
  lda exp_lesson
  cmp #TRN_LESSONS
  bcc @rd
  lda #0
  sta exp_lesson
@rd:
  lda #9
  jsr audio_sfx
  jmp trn_picker_draw
@nup:
  lda padnew
  and #BTN_UP
  beq @nb
  lda exp_lesson
  bne @du
  lda #TRN_LESSONS
  sta exp_lesson
@du:
  dec exp_lesson
  lda #9
  jsr audio_sfx
  jmp trn_picker_draw
@nb:
  lda padnew
  and #BTN_B
  beq @ngo
  lda #11
  jsr audio_sfx
  lda #ESCR_NONE
  sta exp_screen
  jmp call_enter_menu
@ngo:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
  lda #11
  jsr audio_sfx
  lda #0
  sta exp_retries
  jmp trn_coach_enter
@ret:
  rts

; -------------------------------------------------------------
;  Mascot Instructor Coach Card (ESCR_TRN_COACH)
; -------------------------------------------------------------
trn_load_best:
  lda #0
  sta trn_faster
  sta trn_best
  sta trn_best+1
  lda sram_status
  bpl @done
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  clc
  adc #>SV_TRN_TIME
  sta exp_ui_ptr+1
  lda exp_lesson
  asl
  adc #<SV_TRN_TIME
  tay
  lda (exp_ui_ptr),y
  sta trn_best
  iny
  lda (exp_ui_ptr),y
  sta trn_best+1
@done:
  rts

trn_print_best:
  lda trn_best+1
  sta exp_tmp1
  lda trn_best
  jmp trn_print_frames

trn_coach_enter:
  lda #0
  sta trn_race
  jsr trn_load_best
  lda #3
  sta mode
  lda #ESCR_TRN_COACH
  sta exp_screen
  lda #0
  sta exp_arm
  jmp trn_coach_draw

trn_coach_draw:
  jsr screen_off
  jsr hide_sprites
  jsr b1_load_ui_pal
  lda #<b1_coach_attr
  sta exp_ui_ptr
  lda #>b1_coach_attr
  sta exp_ui_ptr+1
  jsr b1_clear_nt
  jsr b1_draw_shell

  ; Gold Banner (row 2): LESSON X - BRIEFING
  lda #2
  ldx #5
  jsr b1_set_rc
  lda #<str_coach_hdr
  sta exp_ui_ptr
  lda #>str_coach_hdr
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_lesson
  jsr trn_number
  lda #<str_coach_hdr2
  sta exp_ui_ptr
  lda #>str_coach_hdr2
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Lesson title (row 5)
  lda #5
  ldx #4
  jsr b1_set_rc
  ldx exp_lesson
  jsr trn_show_name

  ; Instructor role line (row 7)
  lda #7
  ldx #4
  jsr b1_set_rc
  ldy exp_lesson
  ldx trn_mascot_id,y
  lda trn_inst_lo,x
  sta exp_ui_ptr
  lda trn_inst_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Divider row 9
  lda #UI_H
  sta exp_tmp3
  lda #9
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  ; Skip the title and advance past each compressed tip terminator.
  ldx exp_lesson
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  ldy #0
@title:
  lda (exp_ui_ptr),y
  beq @first_tip
  iny
  bne @title
@first_tip:
  lda #11
  sta exp_tmp4
@tip:
  tya
  sec
  adc exp_ui_ptr
  sta exp_ui_ptr
  bcc :+
  inc exp_ui_ptr+1
:
  lda exp_tmp4
  ldx #3
  jsr b1_set_rc
  jsr b1_puts              ; Y points at the terminator
  inc exp_tmp4
  inc exp_tmp4
  lda exp_tmp4
  cmp #17
  bcc @tip

  lda trn_best
  ora trn_best+1
  beq :+
  lda #17
  ldx #3
  jsr b1_set_rc
  lda #<st_best
  sta exp_ui_ptr
  lda #>st_best
  sta exp_ui_ptr+1
  jsr b1_puts
  jsr trn_print_best
  lda #<st_race
  sta exp_ui_ptr
  lda #>st_race
  sta exp_ui_ptr+1
  jsr b1_puts
:
  ; Divider row 18
  lda #UI_H
  sta exp_tmp3
  lda #18
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  ; Objective & Par (rows 20, 22)
  lda #20
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_obj
  sta exp_ui_ptr
  lda #>str_coach_obj
  sta exp_ui_ptr+1
  jsr b1_puts
  ldx exp_lesson
  jsr trn_show_obj

  lda #22
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_par
  sta exp_ui_ptr
  lda #>str_coach_par
  sta exp_ui_ptr+1
  jsr b1_puts
  jsr trn_draw_par

  lda #23
  ldx #3
  jsr b1_set_rc
  lda #<str_study
  sta exp_ui_ptr
  lda #>str_study
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Footer (row 26)
  lda #UI_H
  sta exp_tmp3
  lda #24
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  lda #26
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_foot
  sta exp_ui_ptr
  lda #>str_coach_foot
  sta exp_ui_ptr+1
  jsr b1_puts

  ; professor tutor beside the lesson briefing header (idle / talking)
  lda #208
  sta trn_tutor_tutor_ux
  lda #36
  sta trn_tutor_tutor_uy
  lda #0
  jsr trn_tutor_tutor_ui_draw
  jmp screen_on

trn_draw_par:
  ldx exp_lesson
  lda trn_budgets,x
  clc
  adc #'0'
  sta PPUDATA
  lda #<str_coach_caps
  sta exp_ui_ptr
  lda #>str_coach_caps
  sta exp_ui_ptr+1
  jsr b1_puts

  rts

trn_coach_tick:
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
  and #BTN_B
  beq @ngo
  lda #11
  jsr audio_sfx
  jmp trn_picker_enter
@ngo:
  lda exp_arm
  cmp #2
  beq @tips
  lda padnew
  and #BTN_LEFT
  beq :+
  lda trn_best
  ora trn_best+1
  beq :+
  lda #1
  sta trn_race
  bne @launch
:
  lda padnew
  and #BTN_RIGHT
  beq @start
  jmp trn_study
@tips:
  lda padnew
  and #BTN_LEFT
  beq @start
  lda #1
  sta exp_arm
  jmp trn_coach_draw
@start:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
@launch:
  lda #11
  jsr audio_sfx
  jmp trn_launch_play
@ret:
  rts

; Look up the incoming batch after capsule X (one-based). Return its
; offset in Y, or set Z if none. The study card and the game share this.
trn_volley:
  lda exp_lesson
  cmp #55
  bne :+
  lda #40                   ; fifth series follows Night Watch
  bne @series
:
  cmp #TRN_LINK
  bcs @none
  cmp #36
  bcs @series
  cpx #1
  bne @none
  sec
  sbc #27
  cmp #4
  bcs @none
  bcc @batch
@series:
  cpx #4
  bcs @none
  stx exp_tmp2
  sec
  sbc #36
  sta exp_tmp0
  asl
  adc exp_tmp0
  adc exp_tmp2
  adc #3
@batch:
  asl
  asl
  tay
  lda trn_hits,y
  rts
@none:
  lda #0
  rts

; Untimed board study. Read the actual staged board and opening pair
; from the preset loader. No gameplay frames or save writes run here.
trn_study:
  jsr screen_off
  jsr hide_sprites
  lda exp_screen
  cmp #ESCR_TRN_COACH
  bne @display
  lda exp_mode
  pha
  lda #EXP_TRAINING
  sta exp_mode
  jsr call_study_b2
  pla
  sta exp_mode
@display:
  lda #2
  sta exp_arm
  jsr b1_load_ui_pal
  ; Gameplay colors in palette zero, including the Pastel variant.
  bit PPUSTATUS
  lda #$3F
  sta PPUADDR
  lda #0
  sta PPUADDR
  tax
@pal:
  lda palette,x
  sta PPUDATA
  inx
  cpx #4
  bne @pal
  lda #<@attr
  sta exp_ui_ptr
  lda #>@attr
  sta exp_ui_ptr+1
  jsr b1_clear_nt
  jsr b1_draw_shell

  lda #2
  ldx #3
  jsr b1_set_rc
  lda exp_screen
  cmp #ESCR_PUZ_RES
  bne @lesson
  lda #3
  sta exp_arm
  ldx #14
  jsr @text
  lda exp_puz_idx
  clc
  adc #1
  cmp #100
  bcc :+
  sbc #100
  ldx #'1'
  stx PPUDATA
:
  jsr trn_put_number
  jmp @boards
@lesson:
  lda exp_lesson
  jsr trn_number
  lda #'.'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  ldx exp_lesson
  jsr trn_show_name

@boards:
  lda exp_screen
  cmp #ESCR_TRN_COACH
  beq @opening
  lda #4
  ldx #5
  jsr b1_set_rc
  ldx #11
  lda trn_step
  beq :+
  ldx #13
:
  jsr @text
  ; Mirror the left bottle's attributes onto columns 20..27.
  ldx #9
@mirror:
  lda #$23
  sta PPUADDR
  txa
  clc
  adc #$C3
  sta PPUADDR
  lda #$AA
  sta PPUDATA
  lda @attr,x
  sta PPUDATA
  sta PPUDATA
  lda #$AA
  sta PPUDATA
  txa
  adc #8
  tax
  cpx #48
  bcc @mirror
  lda trn_step
  beq @overview
  jsr @show_step
  jmp @foot
@overview:
  lda #<mask2
  sta exp_ui_ptr
  lda #>mask2
  sta exp_ui_ptr+1
  ldx #3
  jsr @bottle
  ldx #19
  jsr @live
  jmp @foot
@opening:
  ldx #3
  jsr @live
  lda #6
  ldx #15
  jsr b1_set_rc
  ldx #0
  jsr @text
  ldy pills+1
  jsr @pill
  lda #9
  ldx #15
  jsr b1_set_rc
  ldx #1
  jsr @text
  ldy pills+2
  jsr @pill
  lda #12
  ldx #15
  jsr b1_set_rc
  ldx #2
  jsr @text
  lda exp_caps_par
  ora #'0'
  sta PPUDATA
  ldx P1::speed
  inx
  inx
  inx
  jsr @text

  ldx #1
  jsr trn_volley
  bne @incoming
  lda #16
  ldx #14
  jsr b1_set_rc
  ldx #6
  jsr @text
  ldx #$F5
  jsr @three
  lda #18
  ldx #14
  jsr b1_set_rc
  ldx #7
  jsr @text
  ldx #$E1
  jsr @three
  lda #20
  ldx #14
  jsr b1_set_rc
  ldx #8
  jsr @text
  ldy #2
  jsr @pill
  jmp @foot

@incoming:
  lda #14
  ldx #15
  jsr b1_set_rc
  ldx #9
  jsr @text
  lda #15
  ldx #18
  jsr b1_set_rc
  jsr @numbers
  lda #1
  sta exp_tmp5
@batch:
  ldx exp_tmp5
  jsr trn_volley
  beq @foot
  sty exp_tmp4
  lda exp_tmp5
  asl
  clc
  adc #15
  ldx #15
  jsr b1_set_rc
  lda exp_tmp5
  ora #'0'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  sta PPUDATA
  ldx #0
@column:
  ldy exp_tmp4
  lda trn_hits,y
  beq @empty
  and #7
  sta exp_tmp0
  cpx exp_tmp0
  bne @empty
  lda trn_hits,y
  lsr
  lsr
  lsr
  ora #$E0
  inc exp_tmp4
  bne @put
@empty:
  lda #$E0
@put:
  sta PPUDATA
  inx
  cpx #8
  bne @column
  inc exp_tmp5
  bne @batch
@foot:
  lda #UI_H
  sta exp_tmp3
  lda #24
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline
  lda #25
  ldx #3
  jsr b1_set_rc
  lda exp_screen
  cmp #ESCR_PUZ_RES
  bne @drill
  ldx #15
  jsr @text
  lda exp_caps_used
  ora #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda exp_caps_par
  ora #'0'
  sta PPUDATA
  jmp @controls_row
@drill:
  ldx exp_lesson
  jsr trn_show_obj
@controls_row:
  lda #27
  ldx #3
  jsr b1_set_rc
  ldx #10
  lda exp_screen
  cmp #ESCR_TRN_COACH
  beq :+
  ldx #12
:
  jsr @text
  jmp screen_on
@show_step:
  ; The six tiles between bottles fit a two-digit counter and label.
  ldx #0
  stx exp_tmp4
@stat:
  lda exp_tmp4
  asl
  clc
  adc exp_tmp4
  adc #6
  ldx #13
  jsr b1_set_rc
  lda exp_tmp4
  asl
  asl
  tax
  ldy #4
@label:
  lda @labels,x
  sta PPUDATA
  inx
  dey
  bne @label
  lda exp_tmp4
  asl
  asl
  asl
  clc
  adc trn_step
  tax
  lda trn_step
  cpx #8
  bcc :+
  ; The four per-drop arrays are spaced eight bytes apart.
  lda trn_waves-9,x
:
  cmp #10
  bcs @double
  ldx #' '
  stx PPUDATA
  ora #'0'
  sta PPUDATA
  jmp @more
@double:
  jsr trn_put_number
@more:
  inc exp_tmp4
  lda exp_tmp4
  cmp #5
  bcc @stat
  ; Mark the row of the left or bottom half of the capsule.
  ldx trn_step
  lda trn_row-1,x
  clc
  adc #5
  ldx #2
  jsr b1_set_rc
  lda #UI_ARROW
  sta PPUDATA
  ldx trn_step
  dex
  cpx #6
  beq @last_drop
  txa
  adc #>TRN_HISTORY
  sta exp_ui_ptr+1
  lda #0
  sta exp_ui_ptr
  ldx #3
  jsr @bottle
  lda #128
  sta exp_ui_ptr
  ldx #19
  jmp @bottle
@last_drop:
  lda #<TRN_LAST
  sta exp_ui_ptr
  lda #>TRN_LAST
  sta exp_ui_ptr+1
  ldx #3
  jsr @bottle
  ldx #19
  jmp @live
@labels: .byte "DROPWAVELINECOL ROW "

@live:
  lda #<board1
  sta exp_ui_ptr
  lda #>board1
  sta exp_ui_ptr+1
@bottle:
  stx exp_tmp6
  lda #5
  ldx exp_tmp6
  jsr b1_set_rc
  lda #UI_TL
  sta PPUDATA
  jsr @rule
  lda #UI_TR
  sta PPUDATA
  lda #0
  sta exp_tmp5
@row:
  lda exp_tmp5
  lsr
  lsr
  lsr
  clc
  adc #6
  ldx exp_tmp6
  jsr b1_set_rc
  lda #UI_V
  sta PPUDATA
  ldy exp_tmp5
@cell:
  lda (exp_ui_ptr),y
  tax
  lda cell_tile,x
  ora #$60
  sta PPUDATA
  iny
  tya
  and #7
  bne @cell
  lda #UI_V
  sta PPUDATA
  sty exp_tmp5
  cpy #128
  bne @row
  lda #22
  ldx exp_tmp6
  jsr b1_set_rc
  lda #UI_BL
  sta PPUDATA
  jsr @rule
  lda #UI_BR
  sta PPUDATA
  lda #23
  ldx exp_tmp6
  inx
  jsr b1_set_rc
  jmp @numbers

@pill:
  lda pill_a,y
  ora #$E4
  sta PPUDATA
  lda pill_b,y
  ora #$E8
  sta PPUDATA
  rts
@rule:
  ldx #8
  lda #UI_H
@dash:
  sta PPUDATA
  dex
  bne @dash
  rts
@three:
  stx PPUDATA
  inx
  stx PPUDATA
  inx
  stx PPUDATA
  rts
@numbers:
  ldx #'1'
@digit:
  stx PPUDATA
  inx
  cpx #'9'
  bne @digit
  rts
@text:
  lda @lo,x
  sta exp_ui_ptr
  lda @hi,x
  sta exp_ui_ptr+1
  jmp b1_puts
@lo: .byte <@first,<@next,<@par,<@low,<@med,<@hi_sp,<@germs,<@junk,<@link,<@after,<@controls,<@compare,<@back,<@locked,<@case,<@caps
@hi: .byte >@first,>@next,>@par,>@low,>@med,>@hi_sp,>@germs,>@junk,>@link,>@after,>@controls,>@compare,>@back,>@locked,>@case,>@caps
@first: .byte "FIRST    ",0
@next: .byte "NEXT     ",0
@par: .byte "PAR ",0
@low: .byte "   LOW",0
@med: .byte "   MED",0
@hi_sp: .byte "   HI",0
@germs: .byte "GERM    ",0
@junk: .byte "LOOSE   ",0
@link: .byte "LINK    ",0
@after: .byte "AFTER DROP",0
@compare: .byte "BEFORE          AFTER",0
@case: .byte "CASE REVIEW   N",0
@caps: .byte "CAPSULES: ",0
@locked: .byte "LOCKED          AFTER",0
@back: .byte "UP/DOWN: STEP  LEFT: SCORE",0
@controls: .byte "LEFT: TIPS  A/START: PLAY",0
@attr:
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $AA,$0A,$0A,$AA,$AA,$AA,$8A,$AA
  .byte $AA,$00,$00,$AA,$AA,$AA,$A8,$AA
  .byte $AA,$00,$00,$AA,$55,$55,$55,$AA
  .byte $AA,$00,$00,$AA,$22,$00,$88,$AA
  .byte $AA,$A0,$A0,$AA,$A2,$A0,$A8,$AA
  .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA

trn_launch_play:
  jsr trn_load_best
  lda #EXP_TRAINING
  sta exp_mode
  lda #ESCR_NONE
  sta exp_screen
  lda #0
  sta game_mode
  sta vs_mode
  sta layout
  sta attract
  sta paused
  sta P1::cpu
  sta P2::cpu
  sta P1::score
  sta P1::score+1
  sta P1::score+2
  ldx exp_lesson
  lda trn_mascot_id,x
  sta P1::avatar
  jmp call_start_round_b0

; -------------------------------------------------------------
;  Live Training Objective Evaluator
; -------------------------------------------------------------
record_drop:
  ldx exp_caps_used
  lda exp_cur_waves
  sta trn_waves,x
  lda exp_cur_lines
  sta trn_lines,x
  lda P1::px
  clc
  adc #1
  sta trn_col,x
  lda P1::py
  clc
  adc #1
  sta trn_row,x
  cpx #6
  bcs @saved
  txa
  adc #>TRN_HISTORY
  sta exp_ui_ptr+1
  lda #128
  sta exp_ui_ptr
  ldy #127
@copy:
  lda board1,y
  sta (exp_ui_ptr),y
  dey
  bpl @copy
@saved:
  rts

trn_eval_lock:
  ; An incoming volley can finish the board without another capsule.
  lda exp_lock_flag
  bne :+
  jmp @germs
:
  ; Count qualifying locks, not lines within a single attack.
  lda exp_obj_type
  cmp #OBJ_PULSE
  bne :+
  lda exp_caps_used
  and #1
  clc
  adc #1
  cmp exp_cur_waves
  beq @credit
  bne @track
:
  cmp #OBJ_RUN
  bne :+
  lda exp_cur_lines
  beq @track
  bne @credit
:
  cmp #OBJ_SEND
  bne @relay
  lda exp_cur_lines
  jmp @qualify
@relay:
  cmp #OBJ_RELAY
  bne @track
  lda exp_cur_waves
@qualify:
  cmp #2
  bcc @track
@credit:
  inc exp_successes
@track:
  lda exp_cur_waves
  cmp exp_max_chain
  bcc @nc
  sta exp_max_chain
@nc:
  lda exp_cur_lines
  cmp exp_max_lines
  bcc @nl
  sta exp_max_lines
@nl:
  lda #0
  sta exp_cur_waves
  sta exp_cur_lines
  sta exp_lock_flag
  inc exp_caps_used

  lda exp_obj_type
  cmp #OBJ_TIME
  bne @germs
  ; Active frame counter resets on launch, freezes on pause.
  ldx exp_obj_param
  lda gframe+1
  cmp trn_limit_hi,x
  bcc @germs
  bne @expired
  lda gframe
  cmp trn_limit_lo,x
  bcc @germs
@expired:
  jmp @failed
@germs:
  lda P1::state
  cmp #ST_LOSE
  beq @expired
  lda P1::vcount
  beq :+
@miss:
  jmp @not_met
:
  lda exp_obj_type
  cmp #OBJ_PULSE
  beq @count
  cmp #OBJ_RUN
  beq @count
  cmp #OBJ_SEND
  beq @count
  cmp #OBJ_RELAY
  bne @empty
@count:
  lda exp_successes
  cmp exp_obj_param
  bcc @miss
  jmp @passed
@empty:
  cmp #OBJ_EMPTY
  bne @chain
  ldx #127
@scan:
  lda board1,x
  bne @miss
  dex
  bpl @scan
  jmp @passed
@chain:
  cmp #OBJ_CHAIN_2X
  bne @chk_neck
  lda exp_max_chain
  cmp exp_obj_param
  bcc @miss
  jmp @passed
@chk_neck:
  cmp #OBJ_NECK_CLR
  bne @passed
  lda board1+3
  ora board1+4
  ora board1+11
  ora board1+12
  ora board1+19
  ora board1+20
  ora board1+27
  ora board1+28
  bne @not_met
@passed:
  ; Resolution is part of the time. Ties keep the old clock.
  lda trn_best
  ora trn_best+1
  beq @best
  lda gframe
  cmp trn_best
  lda gframe+1
  sbc trn_best+1
  bcc @best
  lda trn_race
  beq @success
  lda #$FF                 ; objective met, time to beat missed
  sta trn_faster
  jmp @failed
@best:
  lda #1
  sta trn_faster
@success:
  lda #1
  sta exp_result
  lda exp_retries
  bne @ga
  lda #GR_S
  sta exp_grade
  lda #3
  sta exp_stars
  jmp @save
@ga:
  lda #GR_A
  sta exp_grade
  lda #2
  sta exp_stars
@save:
  jsr call_save_training_b2
  lda #4
  jsr audio_song
  jmp trn_result_enter

@not_met:
  lda P1::state
  cmp #ST_WIN
  beq @failed
  ; A scheduled volley can still win at par (Free Finish, Rain Check).
  cmp #ST_SPAWN
  bne @par
  ldx exp_caps_used
  jsr trn_volley
  beq @par
  ldx #0
@queue:
  lda trn_hits,y
  beq @ready
  pha
  and #7
  sta gq_col,x
  pla
  lsr
  lsr
  lsr
  sta gq_clr,x
  iny
  inx
  cpx #4
  bne @queue
@ready:
  stx gq_n
  rts
@par:
  lda exp_caps_used
  cmp exp_caps_par
  bcc @keep
@failed:
  lda #2
  sta exp_result
  lda #0
  sta exp_grade
  sta exp_stars
  lda #5
  jsr audio_song
  jmp trn_result_enter
@keep:
  rts

; -------------------------------------------------------------
;  Training Result Card (ESCR_TRN_RES)
; -------------------------------------------------------------
trn_result_enter:
  lda #3
  sta mode
  lda #ESCR_TRN_RES
  sta exp_screen
  lda #0
  sta exp_arm
  jmp trn_result_draw

trn_result_draw:
  jsr screen_off
  jsr hide_sprites
  jsr b1_load_ui_pal
  lda #<b1_coach_attr
  sta exp_ui_ptr
  lda #>b1_coach_attr
  sta exp_ui_ptr+1
  jsr b1_clear_nt
  jsr b1_draw_shell

  lda #2
  ldx #6
  jsr b1_set_rc
  lda exp_result
  cmp #1
  bne @ft
  lda #<str_trn_pass
  sta exp_ui_ptr
  lda #>str_trn_pass
  sta exp_ui_ptr+1
  jmp @pt
@ft:
  lda trn_faster
  bpl :+
  lda #<st_late
  sta exp_ui_ptr
  lda #>st_late
  sta exp_ui_ptr+1
  jmp @pt
:
  lda #<str_trn_fail
  sta exp_ui_ptr
  lda #>str_trn_fail
  sta exp_ui_ptr+1
@pt:
  jsr b1_puts

  lda #5
  ldx #5
  jsr b1_set_rc
  lda #<str_review
  sta exp_ui_ptr
  lda #>str_review
  sta exp_ui_ptr+1
  jsr b1_puts
  jsr trn_clock_result
  ; Lesson name (row 7)
  lda #7
  ldx #5
  jsr b1_set_rc
  ldx exp_lesson
  jsr trn_show_name

  ; Capsules used / Par (row 10)
  lda #10
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_rcaps
  sta exp_ui_ptr
  lda #>str_trn_rcaps
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_caps_used
  clc
  adc #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda exp_caps_par
  clc
  adc #'0'
  sta PPUDATA

  ; Grade & Stars (row 13 & 16)
  lda #13
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_rgrade
  sta exp_ui_ptr
  lda #>str_trn_rgrade
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_grade
  jsr b1_put_grade

  lda #16
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_rstars
  sta exp_ui_ptr
  lda #>str_trn_rstars
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_stars
  clc
  adc #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda #'3'
  sta PPUDATA
  jsr trn_feedback

  lda #UI_H
  sta exp_tmp3
  lda #23
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  lda #25
  ldx #4
  jsr b1_set_rc
  lda exp_result
  cmp #1
  bne @ff
  lda #<str_trn_rp1
  sta exp_ui_ptr
  lda #>str_trn_rp1
  sta exp_ui_ptr+1
  jmp @pf
@ff:
  lda #<str_trn_rf1
  sta exp_ui_ptr
  lda #>str_trn_rf1
  sta exp_ui_ptr+1
@pf:
  jsr b1_puts

  lda #26
  ldx #4
  jsr b1_set_rc
  lda #<str_trn_rp2
  sta exp_ui_ptr
  lda #>str_trn_rp2
  sta exp_ui_ptr+1
  jsr b1_puts

  ; professor tutor on the result card: cheering on a pass, thoughtful on a fail
  lda #208
  sta trn_tutor_tutor_ux
  lda #72
  sta trn_tutor_tutor_uy
  lda #0
  ldx exp_result
  cpx #1
  bne @tutor_fail
  lda #1
@tutor_fail:
  jsr trn_tutor_tutor_ui_draw
  jmp screen_on

; Keep the objective visible on the result screen. Report what
; actually happened, including zero-germ failures.
trn_feedback:
  lda #19
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_obj
  sta exp_ui_ptr
  lda #>str_coach_obj
  sta exp_ui_ptr+1
  jsr b1_puts
  ldx exp_lesson
  jsr trn_show_obj
  lda #21
  ldx #3
  jsr b1_set_rc
  lda trn_race
  beq @regular
  lda trn_faster
  beq @regular              ; missed the underlying objective
  lda trn_best
  ldx trn_best+1
  jmp trn_margin
@regular:
  ldx exp_obj_type
  cpx #OBJ_TIME
  bne @stat
  ldy exp_obj_param
  ; The tables hold the first failing frame, not the last legal one.
  lda trn_limit_lo,y
  sec
  sbc #1
  pha
  lda trn_limit_hi,y
  sbc #0
  tax
  pla
  jmp trn_margin
@stat:
  lda trn_stat_lo,x
  sta exp_ui_ptr
  lda trn_stat_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
  cpx #OBJ_EMPTY
  beq @debris
  cpx #OBJ_PULSE
  beq @count
  cpx #OBJ_RUN
  beq @count
  cpx #OBJ_RELAY
  beq @count
  cpx #OBJ_SEND
  beq @count
  cpx #OBJ_CHAIN_2X
  bne @germs
  lda exp_max_chain
  jmp trn_put_number
@germs:
  lda P1::vcount
  jmp trn_put_number
@count:
  lda exp_successes
  jmp trn_put_number
@debris:
  lda #0
  ldx #127
@cell:
  ldy board1,x
  beq :+
  clc
  adc #1
:
  dex
  bpl @cell
  jmp trn_put_number
trn_show_name:
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jmp b1_puts

trn_show_obj:
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jmp b1_puts

; Report the absolute difference in active frames before rounding.
trn_margin:
  sec
  sbc gframe
  sta exp_tmp0
  txa
  sbc gframe+1
  sta exp_tmp1
  bcc @behind
  ora exp_tmp0
  bne @ahead
  lda trn_faster
  bmi @race_tie
  lda #<@exact
  ldx #>@exact
  bne @text
@race_tie:
  lda #<@tie
  ldx #>@tie
@text:
  sta exp_ui_ptr
  stx exp_ui_ptr+1
  jmp b1_puts
@behind:
  lda #0
  sec
  sbc exp_tmp0
  sta exp_tmp0
  lda #0
  sbc exp_tmp1
  sta exp_tmp1
  lda #<@over
  sta exp_ui_ptr
  lda #>@over
  jmp @show
@ahead:
  lda #<@spare
  sta exp_ui_ptr
  lda #>@spare
@show:
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_tmp0
  jmp trn_print_frames
@exact: .byte "ON TIME",0
@tie: .byte "TIED BEST",0
@over: .byte "OVER BY ",0
@spare: .byte "UNDER BY ",0

; Divide active frames by 60, rounding to the nearest hundredth.
trn_print_frames:
  ldx #0
@sec:
  ldy exp_tmp1
  bne @sub
  cmp #60
  bcc @frac
@sub:
  sec
  sbc #60
  bcs :+
  dec exp_tmp1
:
  inx
  jmp @sec
@frac:
  sta exp_tmp0
  txa
  jsr trn_put_number
  lda #'.'
  sta PPUDATA
  ; hundredths = frames + floor((2 * frames + 1) / 3)
  lda exp_tmp0
  asl
  clc
  adc #1
  ldx exp_tmp0
@third:
  cmp #3
  bcc @decimal
  sbc #3
  inx
  jmp @third
@decimal:
  txa
  jsr trn_put_number
  lda #'S'
  sta PPUDATA
  rts

trn_clock_result:
  lda #8
  ldx #3
  jsr b1_set_rc
  lda #<st_elapsed
  sta exp_ui_ptr
  lda #>st_elapsed
  sta exp_ui_ptr+1
  jsr b1_puts
  lda gframe+1
  sta exp_tmp1
  lda gframe
  jsr trn_print_frames
  lda trn_faster
  cmp #1
  bne @old
  lda #<st_new
  sta exp_ui_ptr
  lda #>st_new
  sta exp_ui_ptr+1
  jmp b1_puts
@old:
  lda trn_best
  ora trn_best+1
  beq @done
  lda #' '
  sta PPUDATA
  sta PPUDATA
  lda #<st_best
  sta exp_ui_ptr
  lda #>st_best
  sta exp_ui_ptr+1
  jsr b1_puts
  jmp trn_print_best
@done:
  rts

st_best: .byte "BEST ",0
st_late: .byte "TIME NOT BEATEN",0
st_elapsed: .byte "TIME ",0
st_new: .byte "  NEW BEST",0
st_race: .byte "   LEFT: RACE",0

trn_put_number:
  ldx #'0'
@tens:
  cmp #10
  bcc @units
  sbc #10
  inx
  jmp @tens
@units:
  stx PPUDATA
  clc
  adc #'0'
  sta PPUDATA
  rts

trn_result_tick:
  lda exp_arm
  bne @armed
  lda pad1
  ora pad2
  and #(BTN_START|BTN_A|BTN_B|BTN_SELECT)
  bne @wait
  lda #1
  sta exp_arm
@wait:
  rts
@armed:
  lda exp_arm
  cmp #2
  beq @review
  lda padnew
  and #BTN_RIGHT
  beq @buttons
  lda #0
  sta trn_step
  jmp trn_study
@review:
  lda padnew
  and #BTN_DOWN
  beq @previous
  lda trn_step
  cmp exp_caps_used
  bcc @next
  lda #0
  beq @set
@next:
  inc trn_step
  jmp trn_study
@previous:
  lda padnew
  and #BTN_UP
  beq @leave
  lda trn_step
  bne :+
  lda exp_caps_used
@set:
  sta trn_step
  jmp trn_study
:
  dec trn_step
  jmp trn_study
@leave:
  lda padnew
  and #BTN_LEFT
  beq @buttons
  jmp trn_result_enter
@buttons:
  lda padnew
  and #BTN_B
  beq @nsel
  lda #11
  jsr audio_sfx
  jmp trn_picker_enter
@nsel:
  lda padnew
  and #BTN_SELECT
  beq @ngo
  lda #1
  sta exp_retries
  lda #11
  jsr audio_sfx
  jmp trn_launch_play
@ngo:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
  lda #11
  jsr audio_sfx
  lda exp_result
  cmp #1
  bne @retry
  lda #0
  sta exp_retries
  inc exp_lesson
  lda exp_lesson
  cmp #TRN_LESSONS
  bcc @next_coach
  lda #0
  sta exp_lesson
  jmp trn_picker_enter
@next_coach:
  jmp trn_coach_enter
@retry:
  lda #1
  sta exp_retries
  jmp trn_launch_play
@ret:
  rts

.segment "BANK1"
.include "tutor_b1.inc"

; -------------------------------------------------------------
;  Phase 2 Residency Lessons 1-64 Data (BANK1_RO)
; -------------------------------------------------------------
; The shared loader in Bank 2 points at a packed lesson in Bank 1.
; Copy exactly its header, capsule queue and compressed board before
; returning. The first review snapshot reuses this space after launch.
trn_stage:
  ldy #0
  lda (exp_ui_ptr),y
  and #7
  lsr
  clc
  adc #3                   ; last byte index before board data
  ldy #2
  adc (exp_ui_ptr),y
  tay
@copy:
  lda (exp_ui_ptr),y
  sta TRN_HISTORY,y
  dey
  bpl @copy
  lda #<TRN_HISTORY
  sta exp_ui_ptr
  lda #>TRN_HISTORY
  sta exp_ui_ptr+1
  rts

.segment "BANK1_RO"

b1_ui_palette:
  .byte $0F, $30, $28, $30
  .byte $0F, $28, $30, $28
  .byte $0F, $2C, $30, $2C
  .byte $0F, $2A, $30, $2A
  .byte $0F, $16, $28, $30
  .byte $0F, $12, $2C, $30
  .byte $0F, $1A, $2A, $30
  .byte $0F, $16, $28, $21

b1_trn_attr:
  .byte $5A,$5A,$5A,$5A,$5A,$5A,$5A,$5A
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA

b1_coach_attr:
  .byte $5A,$5A,$5A,$5A,$5A,$5A,$5A,$5A
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
  .byte $55,$55,$55,$55,$55,$55,$55,$55
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA

b1_grade_chars: .byte '-', 'D', 'C', 'B', 'A', 'S'
; First frame past each whole-second limit (NTSC).
trn_limit_lo:
.repeat 7, secno
  .byte <(60*secno+1)
.endrepeat
trn_limit_hi:
.repeat 7, secno
  .byte >(60*secno+1)
.endrepeat
; Same order as char_names. The two cards and the active player
; all use this single roster.
trn_mascot_id:
  .byte 0, 3, 2, 1, 1, 4, 0, 2
  .byte 3, 2, 1, 1, 3, 3, 3, 0
  .byte 0, 4, 3, 1, 1, 2, 3, 0
  .byte 2, 4, 3, 4, 0, 1, 4, 0
  .byte 1, 4, 3, 2, 0, 4, 3, 0
  .byte 2, 1, 1, 3, 4, 1, 4, 0
  .byte 2, 1, 4, 3, 1, 0, 4, 0
  .byte 2, 1, 4, 3, 1, 0, 4, 0
.assert *-trn_mascot_id = TRN_LESSONS, error, "missing instructor"
trn_inst_lo: .byte <trn_grad, <trn_monitr, <trn_pill, <trn_bandge, <trn_petri
trn_inst_hi: .byte >trn_grad, >trn_monitr, >trn_pill, >trn_bandge, >trn_petri
trn_grad:   .byte "GRAD   - DIRECTOR",0
trn_monitr: .byte "MONITR - FLOOR",0
trn_pill:   .byte "PILL   - TRIAGE",0
trn_bandge: .byte "BANDGE - ER SPEC.",0
trn_petri:  .byte "PETRI  - DISPOSAL",0

trn_stat_lo: .byte <st_germs,<st_waves,<st_germs,<st_germs,<st_cells,<st_sends,<st_germs,<st_relay,<st_run,<st_pulse
trn_stat_hi: .byte >st_germs,>st_waves,>st_germs,>st_germs,>st_cells,>st_sends,>st_germs,>st_relay,>st_run,>st_pulse
; VS patterns, packed color * 8 + column, zero padded
trn_hits:
  .byte 2*8+1,3*8+5,0,0
  .byte 1*8+2,3*8+6,0,0
  .byte 2*8+3,3*8+7,0,0
  .byte 1*8+1,3*8+3,1*8+5,2*8+7
  ; Rain Check, Clean Recovery, Counterpunch and Night Watch
  .byte 2*8+2,2*8+6,0,0, 2*8+2,3*8+6,0,0, 0,0,0,0
  .byte 1*8+1,1*8+5,0,0, 1*8+1,3*8+5,0,0, 0,0,0,0
  .byte 3*8+1,1*8+5,0,0, 1*8+2,3*8+6,0,0, 0,0,0,0
  .byte 3*8+2,3*8+6,0,0, 2*8+1,2*8+5,0,0, 1*8+2,3*8+6,0,0
  ; Final Shift rebuilds the two lanes after alternating attacks.
  .byte 3*8+4,1*8+5,0,0, 3*8+6,2*8+7,0,0, 1*8+4,2*8+5,0,0
st_pulse: .byte "ON BEAT: ",0
st_run:   .byte "CLEARING DROPS: ",0
st_germs: .byte "GERMS LEFT: ",0
st_waves: .byte "BEST CHAIN: ",0
st_cells: .byte "CELLS LEFT: ",0
st_sends: .byte "ATTACKS: ",0
st_relay: .byte "CASCADES: ",0

str_trn_title:  .byte "MED SCHOOL RESIDENCY",0
str_trn_sub:    .byte "RESIDENCY     LESSONS 1-16",0
str_pulse:      .byte "PULSE LAB    LESSONS 57-64",0
str_long:       .byte "ENDURANCE    LESSONS 49-56",0
str_link:       .byte "LINK LAB     LESSONS 41-48",0
str_call:       .byte "ON CALL      LESSONS 33-40",0
str_chief:      .byte "CHIEF ROUNDS LESSONS 25-32",0
str_fellow:     .byte "FELLOWSHIP   LESSONS 17-24",0
str_trn_coach:  .byte "COACH: ",0
str_trn_f1:     .byte "A/START: BRIEFING  B: MENU",0
str_trn_f2:     .byte "SEL:PAGE  L:IMPROVE  R:NEW",0
str_coach_hdr:  .byte "LESSON ",0
str_coach_hdr2: .byte " - COACH CARD",0
str_coach_obj:  .byte "GOAL: ",0
str_coach_par:  .byte "PAR:  ",0
str_coach_caps: .byte " CAPSULE(S)",0
str_study: .byte "RIGHT: STUDY BOARD",0
str_coach_foot: .byte "A/START: START   B: BACK",0
str_trn_pass:   .byte "LESSON COMPLETE!",0
str_review:     .byte "RIGHT: REVIEW BOARD",0
str_trn_fail:   .byte "DRILL FAILED",0
str_trn_rcaps:  .byte "CAPSULES:  ",0
str_trn_rgrade: .byte "GRADE:     ",0
str_trn_rstars: .byte "STARS:     ",0
str_trn_rp1:    .byte "A/START: NEXT LESSON",0
str_trn_rf1:    .byte "A/START: RETRY DRILL",0
str_trn_rp2:    .byte "SELECT: RETRY   B: LIST",0

; --- Verified Solvable Lesson Boards & Fixed Capsule Queues ---
trn_budgets:
.repeat TRN_LESSONS, number
  .byte .ident(.sprintf("trn_par_%d",number))
.endrepeat

.include "lesson_boards.inc"
