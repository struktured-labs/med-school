; =====================================================================
;  Med School Residency: Training / Story Mode (Phase 2, Lessons 1-48)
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
  beq :+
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
  lda exp_obj_type
  cmp #OBJ_SEND
  bne :+
  lda #18
  ldx #2
  jsr b1_set_rc
  lda #<@attack
  sta exp_ui_ptr
  lda #>@attack
  sta exp_ui_ptr+1
  jmp b1_puts
@attack: .byte "2L/DROP",0
:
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
@titles: .byte "DRILL","CASE "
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
  ldy #0
@l:
  lda (exp_ui_ptr),y
  beq @d
  sta PPUDATA
  iny
  bne @l
@d:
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
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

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
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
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
  ldx exp_lesson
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
  beq @vertical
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
trn_coach_enter:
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
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Instructor role line (row 7)
  lda #7
  ldx #4
  jsr b1_set_rc
  ldx exp_lesson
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

  ; 3-line Coach Tip (rows 11, 13, 15)
  ldx exp_lesson
  lda trn_tip1_lo,x
  sta exp_ui_ptr
  lda trn_tip1_hi,x
  sta exp_ui_ptr+1
  lda #11
  ldx #3
  jsr b1_set_rc
  jsr b1_puts

  ldx exp_lesson
  lda trn_tip2_lo,x
  sta exp_ui_ptr
  lda trn_tip2_hi,x
  sta exp_ui_ptr+1
  lda #13
  ldx #3
  jsr b1_set_rc
  jsr b1_puts

  ldx exp_lesson
  lda trn_tip3_lo,x
  sta exp_ui_ptr
  lda trn_tip3_hi,x
  sta exp_ui_ptr+1
  lda #15
  ldx #3
  jsr b1_set_rc
  jsr b1_puts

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
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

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
  lda #11
  jsr audio_sfx
  jmp trn_launch_play
@ret:
  rts

; Look up the incoming batch after capsule X (one-based). Return its
; offset in Y, or set Z if none. The study card and the game share this.
trn_volley:
  lda exp_lesson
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
  cmp #ESCR_TRN_RES
  beq @display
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
  lda exp_lesson
  jsr trn_number
  lda #'.'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  ldx exp_lesson
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  lda exp_screen
  cmp #ESCR_TRN_RES
  bne @opening
  lda #4
  ldx #5
  jsr b1_set_rc
  ldx #11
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
  ldx exp_lesson
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
  lda #27
  ldx #3
  jsr b1_set_rc
  ldx #10
  lda exp_screen
  cmp #ESCR_TRN_RES
  bne :+
  ldx #12
:
  jsr @text
  jmp screen_on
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
@lo: .byte <@first,<@next,<@par,<@low,<@med,<@hi_sp,<@germs,<@junk,<@link,<@after,<@controls,<@compare,<@back
@hi: .byte >@first,>@next,>@par,>@low,>@med,>@hi_sp,>@germs,>@junk,>@link,>@after,>@controls,>@compare,>@back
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
@back: .byte "LEFT: SCORE  SELECT: RETRY",0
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
trn_eval_lock:
  ; An incoming volley can finish the board without another capsule.
  lda exp_lock_flag
  bne :+
  jmp @germs
:
  ; Count qualifying locks, not lines within a single attack.
  lda exp_obj_type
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
  jmp @not_met
:
  lda exp_obj_type
  cmp #OBJ_RUN
  beq @count
  cmp #OBJ_SEND
  beq @count
  cmp #OBJ_RELAY
  bne @empty
@count:
  lda exp_successes
  cmp exp_obj_param
  bcc @not_met
  jmp @passed
@empty:
  cmp #OBJ_EMPTY
  bne @chain
  ldx #127
@scan:
  lda board1,x
  bne @not_met
  dex
  bpl @scan
  jmp @passed
@chain:
  cmp #OBJ_CHAIN_2X
  bne @chk_neck
  lda exp_max_chain
  cmp exp_obj_param
  bcc @not_met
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
  lda #<str_trn_fail
  sta exp_ui_ptr
  lda #>str_trn_fail
  sta exp_ui_ptr+1
@pt:
  jsr b1_puts

  lda exp_result
  cmp #2
  bne :+
  lda #5
  ldx #5
  jsr b1_set_rc
  lda #<str_review
  sta exp_ui_ptr
  lda #>str_review
  sta exp_ui_ptr+1
  jsr b1_puts
:
  ; Lesson name (row 7)
  lda #7
  ldx #5
  jsr b1_set_rc
  ldx exp_lesson
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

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
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
  lda #21
  ldx #3
  jsr b1_set_rc
  ldx exp_obj_type
  lda trn_stat_lo,x
  sta exp_ui_ptr
  lda trn_stat_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
  cpx #OBJ_TIME
  beq @time
  cpx #OBJ_EMPTY
  beq @debris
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
@time:
  ; Divide active frames by 60. Round the fractional part to
  ; hundredths so even one frame over the limit is visible.
  lda gframe+1
  sta exp_tmp1
  lda gframe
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
  lda exp_result
  cmp #2
  bne @buttons
  lda exp_arm
  cmp #2
  beq @review
  lda padnew
  and #BTN_RIGHT
  beq @buttons
  jmp trn_study
@review:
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
;  Phase 2 Residency Lessons 1-48 Data (BANK1_RO)
; -------------------------------------------------------------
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
; Mascot avatar IDs: 0=GRAD, 1=PILL, 2=MONITR, 3=BANDGE, 4=PETRI
; First frame past each whole-second limit (NTSC).
trn_limit_lo:
.repeat 7, secno
  .byte <(60*secno+1)
.endrepeat
trn_limit_hi:
.repeat 7, secno
  .byte >(60*secno+1)
.endrepeat
trn_mascot_id:  .byte 0, 3, 1, 2, 2, 4, 0, 1, 3, 1, 2, 2, 3, 3, 3, 0, 0, 4, 3, 2, 2, 1, 3, 0, 1, 4, 3, 4, 0, 2, 4, 0, 2, 4, 3, 1, 0, 4, 3, 0, 1, 2, 2, 3, 4, 2, 4, 0

trn_name_lo: .byte <trn_n0, <trn_n1, <trn_n2, <trn_n3, <trn_n4, <trn_n5, <trn_n6, <trn_n7, <trn_n8, <trn_n9, <trn_n10, <trn_n11, <trn_n12, <trn_n13, <trn_n14, <trn_n15
  .byte <trn_n16, <trn_n17, <trn_n18, <trn_n19, <trn_n20, <trn_n21, <trn_n22, <trn_n23
  .byte <trn_n24, <trn_n25, <trn_n26, <trn_n27, <trn_n28, <trn_n29, <trn_n30, <trn_n31
  .byte <trn_n32, <trn_n33, <trn_n34, <trn_n35, <trn_n36, <trn_n37, <trn_n38, <trn_n39
  .byte <trn_n40, <trn_n41, <trn_n42, <trn_n43, <trn_n44, <trn_n45, <trn_n46, <trn_n47
trn_name_hi: .byte >trn_n0, >trn_n1, >trn_n2, >trn_n3, >trn_n4, >trn_n5, >trn_n6, >trn_n7, >trn_n8, >trn_n9, >trn_n10, >trn_n11, >trn_n12, >trn_n13, >trn_n14, >trn_n15
  .byte >trn_n16, >trn_n17, >trn_n18, >trn_n19, >trn_n20, >trn_n21, >trn_n22, >trn_n23
  .byte >trn_n24, >trn_n25, >trn_n26, >trn_n27, >trn_n28, >trn_n29, >trn_n30, >trn_n31
  .byte >trn_n32, >trn_n33, >trn_n34, >trn_n35, >trn_n36, >trn_n37, >trn_n38, >trn_n39
  .byte >trn_n40, >trn_n41, >trn_n42, >trn_n43, >trn_n44, >trn_n45, >trn_n46, >trn_n47
trn_n0: .byte "ORIENTATION",0
trn_n1: .byte "ROTATION & TUCKS",0
trn_n2: .byte "COLOR PAIRS",0
trn_n3: .byte "HORIZONTAL CLEAR",0
trn_n4: .byte "VERTICAL DRILL",0
trn_n5: .byte "JUNK CAPSULE PARK",0
trn_n6: .byte "2X CHAIN REACTION",0
trn_n7: .byte "BUILD A 3X COMBO",0
trn_n8: .byte "NECK RESCUE",0

trn_inst_lo: .byte <trn_i0, <trn_i1, <trn_i2, <trn_i3, <trn_i4, <trn_i5, <trn_i6, <trn_i7, <trn_i8, <trn_i2, <trn_i4, <trn_i3, <trn_i1, <trn_i1, <trn_i1, <trn_i0
  .byte <trn_i0, <trn_i5, <trn_i1, <trn_i3, <trn_i3, <trn_i2, <trn_i1, <trn_i0
  .byte <trn_i2, <trn_i5, <trn_i1, <trn_i5, <trn_i0, <trn_i3, <trn_i5, <trn_i0
  .byte <trn_i3, <trn_i5, <trn_i1, <trn_i2, <trn_i0, <trn_i5, <trn_i1, <trn_i0
  .byte <trn_i2, <trn_i3, <trn_i3, <trn_i1, <trn_i5, <trn_i3, <trn_i5, <trn_i0
trn_inst_hi: .byte >trn_i0, >trn_i1, >trn_i2, >trn_i3, >trn_i4, >trn_i5, >trn_i6, >trn_i7, >trn_i8, >trn_i2, >trn_i4, >trn_i3, >trn_i1, >trn_i1, >trn_i1, >trn_i0
  .byte >trn_i0, >trn_i5, >trn_i1, >trn_i3, >trn_i3, >trn_i2, >trn_i1, >trn_i0
  .byte >trn_i2, >trn_i5, >trn_i1, >trn_i5, >trn_i0, >trn_i3, >trn_i5, >trn_i0
  .byte >trn_i3, >trn_i5, >trn_i1, >trn_i2, >trn_i0, >trn_i5, >trn_i1, >trn_i0
  .byte >trn_i2, >trn_i3, >trn_i3, >trn_i1, >trn_i5, >trn_i3, >trn_i5, >trn_i0
trn_i0: .byte "GRAD   - DIRECTOR",0
trn_i1: .byte "BANDGE - ER SPEC.",0
trn_i2: .byte "PILL   - TRIAGE",0
trn_i3: .byte "MONITR - FLOOR",0
trn_i4: .byte "MONITR - FLOOR",0
trn_i5: .byte "PETRI  - DISPOSAL",0
trn_i6: .byte "GRAD   - DIRECTOR",0
trn_i7: .byte "PILL   - TRIAGE",0
trn_i8: .byte "BANDGE - ER SPEC.",0

trn_tip1_lo: .byte <t1_0, <t1_1, <t1_2, <t1_3, <t1_4, <t1_5, <t1_6, <t1_7, <t1_8, <t1_9, <t1_10, <t1_11, <t1_12, <t1_13, <t1_14, <t1_15
  .byte <t1_16, <t1_17, <t1_18, <t1_19, <t1_20, <t1_21, <t1_22, <t1_23
  .byte <t1_24, <t1_25, <t1_26, <t1_27, <t1_28, <t1_29, <t1_30, <t1_31
  .byte <t1_32, <t1_33, <t1_34, <t1_35, <t1_36, <t1_37, <t1_38, <t1_39
  .byte <t1_40, <t1_41, <t1_42, <t1_43, <t1_44, <t1_45, <t1_46, <t1_47
trn_tip1_hi: .byte >t1_0, >t1_1, >t1_2, >t1_3, >t1_4, >t1_5, >t1_6, >t1_7, >t1_8, >t1_9, >t1_10, >t1_11, >t1_12, >t1_13, >t1_14, >t1_15
  .byte >t1_16, >t1_17, >t1_18, >t1_19, >t1_20, >t1_21, >t1_22, >t1_23
  .byte >t1_24, >t1_25, >t1_26, >t1_27, >t1_28, >t1_29, >t1_30, >t1_31
  .byte >t1_32, >t1_33, >t1_34, >t1_35, >t1_36, >t1_37, >t1_38, >t1_39
  .byte >t1_40, >t1_41, >t1_42, >t1_43, >t1_44, >t1_45, >t1_46, >t1_47
trn_tip2_lo: .byte <t2_0, <t2_1, <t2_2, <t2_3, <t2_4, <t2_5, <t2_6, <t2_7, <t2_8, <t2_9, <t2_10, <t2_11, <t2_12, <t2_13, <t2_14, <t2_15
  .byte <t2_16, <t2_17, <t2_18, <t2_19, <t2_20, <t2_21, <t2_22, <t2_23
  .byte <t2_24, <t2_25, <t2_26, <t2_27, <t2_28, <t2_29, <t2_30, <t2_31
  .byte <t2_32, <t2_33, <t2_34, <t2_35, <t2_36, <t2_37, <t2_38, <t2_39
  .byte <t2_40, <t2_41, <t2_42, <t2_43, <t2_44, <t2_45, <t2_46, <t2_47
trn_tip2_hi: .byte >t2_0, >t2_1, >t2_2, >t2_3, >t2_4, >t2_5, >t2_6, >t2_7, >t2_8, >t2_9, >t2_10, >t2_11, >t2_12, >t2_13, >t2_14, >t2_15
  .byte >t2_16, >t2_17, >t2_18, >t2_19, >t2_20, >t2_21, >t2_22, >t2_23
  .byte >t2_24, >t2_25, >t2_26, >t2_27, >t2_28, >t2_29, >t2_30, >t2_31
  .byte >t2_32, >t2_33, >t2_34, >t2_35, >t2_36, >t2_37, >t2_38, >t2_39
  .byte >t2_40, >t2_41, >t2_42, >t2_43, >t2_44, >t2_45, >t2_46, >t2_47
trn_tip3_lo: .byte <t3_0, <t3_1, <t3_2, <t3_3, <t3_4, <t3_5, <t3_6, <t3_7, <t3_8, <t3_9, <t3_10, <t3_11, <t3_12, <t3_13, <t3_14, <t3_15
  .byte <t3_16, <t3_17, <t3_18, <t3_19, <t3_20, <t3_21, <t3_22, <t3_23
  .byte <t3_24, <t3_25, <t3_26, <t3_27, <t3_28, <t3_29, <t3_30, <t3_31
  .byte <t3_32, <t3_33, <t3_34, <t3_35, <t3_36, <t3_37, <t3_38, <t3_39
  .byte <t3_40, <t3_41, <t3_42, <t3_43, <t3_44, <t3_45, <t3_46, <t3_47
trn_tip3_hi: .byte >t3_0, >t3_1, >t3_2, >t3_3, >t3_4, >t3_5, >t3_6, >t3_7, >t3_8, >t3_9, >t3_10, >t3_11, >t3_12, >t3_13, >t3_14, >t3_15
  .byte >t3_16, >t3_17, >t3_18, >t3_19, >t3_20, >t3_21, >t3_22, >t3_23
  .byte >t3_24, >t3_25, >t3_26, >t3_27, >t3_28, >t3_29, >t3_30, >t3_31
  .byte >t3_32, >t3_33, >t3_34, >t3_35, >t3_36, >t3_37, >t3_38, >t3_39
  .byte >t3_40, >t3_41, >t3_42, >t3_43, >t3_44, >t3_45, >t3_46, >t3_47

t1_0: .byte "MATCH 4 OF ONE COLOR IN",0
t2_0: .byte "A ROW OR COLUMN TO CLEAR",0
t3_0: .byte "THE RED AND YELLOW GERMS.",0

t1_1: .byte "DROP BESIDE THE OVERHANG",0
t2_1: .byte "AND SLIDE LEFT INTO THE",0
t3_1: .byte "BOTTOM POCKET TO CLEAR!",0

t1_2: .byte "KEEP COLORS SEPARATE SO",0
t2_2: .byte "YOU NEVER BURY A VIRUS.",0
t3_2: .byte "CLEAR BOTH COLUMNS CLEAN.",0

t1_3: .byte "LAY THE CAPSULE FLAT IN",0
t2_3: .byte "THE GAP. ONE FLAT DROP",0
t3_3: .byte "SHAVES BOTH SIDES AT ONCE.",0

t1_4: .byte "STAND THE CAPSULE UP AND",0
t2_4: .byte "DRILL STRAIGHT DOWN ONE",0
t3_4: .byte "COLUMN. NO HALF LEFT OVER.",0

t1_5: .byte "FIRST CAPSULE IS JUNK.",0
t2_5: .byte "PARK IT ON A SIDE WALL,",0
t3_5: .byte "NEVER ON THE VIRUS STACK.",0

t1_6: .byte "CLEAR COL 1 RED TO UNLINK",0
t2_6: .byte "THE YELLOW HALF. IT DROPS",0
t3_6: .byte "INTO A 2X GRAVITY CHAIN!",0

t1_7: .byte "STAGE RED-YELLOW BRIDGE",0
t2_7: .byte "AND THE BLUE OVERHANG.",0
t3_7: .byte "THEN TRIGGER A 3X CASCADE.",0

t1_8: .byte "THE BOTTLE NECK IS CHOKED!",0
t2_8: .byte "CLEAR COL 3 IMMEDIATELY",0
t3_8: .byte "TO REOPEN THE CENTER.",0

trn_obj_lo: .byte <to_0, <to_1, <to_2, <to_3, <to_4, <to_5, <to_6, <to_7, <to_8, <to_9, <to_10, <to_11, <to_12, <to_13, <to_14, <to_15
  .byte <to_16, <to_17, <to_18, <to_19, <to_20, <to_21, <to_22, <to_23
  .byte <to_24, <to_25, <to_26, <to_27, <to_28, <to_29, <to_30, <to_31
  .byte <to_32, <to_33, <to_34, <to_35, <to_36, <to_37, <to_38, <to_39
  .byte <to_40, <to_41, <to_42, <to_43, <to_44, <to_45, <to_46, <to_47
trn_obj_hi: .byte >to_0, >to_1, >to_2, >to_3, >to_4, >to_5, >to_6, >to_7, >to_8, >to_9, >to_10, >to_11, >to_12, >to_13, >to_14, >to_15
  .byte >to_16, >to_17, >to_18, >to_19, >to_20, >to_21, >to_22, >to_23
  .byte >to_24, >to_25, >to_26, >to_27, >to_28, >to_29, >to_30, >to_31
  .byte >to_32, >to_33, >to_34, >to_35, >to_36, >to_37, >to_38, >to_39
  .byte >to_40, >to_41, >to_42, >to_43, >to_44, >to_45, >to_46, >to_47
to_0: .byte "CLEAR BOTH VIRUSES",0
to_1: .byte "TUCK & CLEAR VIRUS",0
to_2: .byte "CLEAR BOTH COLUMNS",0
to_3: .byte "SHAVE THE WIDE ROW",0
to_4: .byte "DRILL ONE COLUMN",0
to_5: .byte "PARK JUNK, CLEAR",0
to_6: .byte "TRIGGER 2X CASCADE",0
to_7: .byte "BUILD A 3X CASCADE",0
to_8: .byte "CLEAR NECK & VIRUS",0

trn_stat_lo: .byte <st_germs,<st_waves,<st_germs,<st_germs,<st_cells,<st_sends,<st_time,<st_relay,<st_run
trn_stat_hi: .byte >st_germs,>st_waves,>st_germs,>st_germs,>st_cells,>st_sends,>st_time,>st_relay,>st_run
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
st_run:   .byte "CLEARING DROPS: ",0
st_germs: .byte "GERMS LEFT: ",0
st_waves: .byte "BEST CHAIN: ",0
st_cells: .byte "CELLS LEFT: ",0
st_sends: .byte "ATTACKS: ",0
st_time:  .byte "TIME: ",0
st_relay: .byte "CASCADES: ",0

str_trn_title:  .byte "MED SCHOOL RESIDENCY",0
str_trn_sub:    .byte "RESIDENCY     LESSONS 1-16",0
str_link:       .byte "LINK LAB     LESSONS 41-48",0
str_call:       .byte "ON CALL      LESSONS 33-40",0
str_chief:      .byte "CHIEF ROUNDS LESSONS 25-32",0
str_fellow:     .byte "FELLOWSHIP   LESSONS 17-24",0
str_trn_coach:  .byte "COACH: ",0
str_trn_f1:     .byte "A/START: BRIEFING  B: MENU",0
str_trn_f2:     .byte "SELECT: SWAP LESSON LISTS",0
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

; Lesson 10 - READ THE NEXT
trn_n9: .byte "READ THE NEXT",0
t1_9: .byte "NEXT IS DOUBLE RED.",0
t2_9: .byte "SAVE THE SHORT RED STACK.",0
t3_9: .byte "PAIR THE TALL TWO FIRST.",0
to_9: .byte "CLEAR ALL GERMS",0

; Lesson 11 - BURIED RED
trn_n10: .byte "BURIED RED",0
t1_10: .byte "YELLOW JUNK COVERS RED.",0
t2_10: .byte "PEEL IT OFF WITH A PAIR.",0
t3_10: .byte "KEEP THE SHAFT OPEN.",0
to_10: .byte "CLEAR ALL GERMS",0

; Lesson 12 - VOLLEY CLEANUP
trn_n11: .byte "VOLLEY CLEANUP",0
t1_11: .byte "TWO COLORS LANDED ON TOP.",0
t2_11: .byte "LEVEL BOTH STACKS AT ONCE.",0
t3_11: .byte "THEN SPLIT THE BLUE PAIR.",0
to_11: .byte "CLEAR ALL GERMS",0

; Lesson 13 - UNDER THE LIP
trn_n12: .byte "UNDER THE LIP",0
t1_12: .byte "THE ROOF BLOCKS A DROP.",0
t2_12: .byte "DESCEND FLAT ON ITS RIGHT.",0
t3_12: .byte "RELEASE DOWN AND TAP LEFT.",0
to_12: .byte "CLEAR ALL GERMS",0

; Lesson 14 - FAST RETURN
trn_n13: .byte "FAST RETURN",0
t1_13: .byte "HI SPEED. DROP LEFT OF",0
t2_13: .byte "THE ROOF. LET GO OF DOWN",0
t3_13: .byte "AND SLIDE RIGHT AT FLOOR.",0
to_13: .byte "CLEAR ALL GERMS",0

; Lesson 15 - CRITICAL NECK
trn_n14: .byte "CRITICAL NECK",0
t1_14: .byte "THE CENTER CAN ONLY TAKE",0
t2_14: .byte "ONE MORE ROW. SHAVE RED",0
t3_14: .byte "BEFORE TREATING THE WALL.",0
to_14: .byte "CLEAR NECK & GERMS",0

; Lesson 16 - NIGHT SHIFT
trn_n15: .byte "NIGHT SHIFT",0
t1_15: .byte "CURE THE WALL FIRST.",0
t2_15: .byte "HANG BLUE OVER BLUE. LEAVE",0
t3_15: .byte "YELLOW ON THE RED FUSE.",0
to_15: .byte "CLEAR ALL WITH 3X",0


; Lesson 17 - CLEAN SWEEP
trn_n16: .byte "CLEAN SWEEP",0
t1_16: .byte "LOOSE BLUE HALVES COUNT.",0
t2_16: .byte "CLEAR RED AND YELLOW AS",0
t3_16: .byte "A PAIR. FINISH FLAT TOO.",0
to_16: .byte "EMPTY THE BOTTLE",0

; Lesson 18 - DOUBLE SEND
trn_n17: .byte "DOUBLE SEND",0
t1_17: .byte "TWO LINES IN ONE DROP",0
t2_17: .byte "MAKE A VS ATTACK. SEND",0
t3_17: .byte "TWO ATTACKS THIS TIME.",0
to_17: .byte "SEND TWO ATTACKS",0

; Lesson 19 - BEAT THE CLOCK
trn_n18: .byte "BEAT THE CLOCK",0
t1_18: .byte "ROTATE EARLY AND USE DOWN.",0
t2_18: .byte "THE THROW AND THE CLEAR",0
t3_18: .byte "BOTH COST TIME.",0
to_18: .byte "CLEAR IN 4 SECONDS",0

; Lesson 20 - WALL KICK
trn_n19: .byte "WALL KICK",0
t1_19: .byte "GO UPRIGHT DOWN THE WALL.",0
t2_19: .byte "AT THE FLOOR ROTATE FLAT.",0
t3_19: .byte "THE WALL SHIFTS YOU LEFT.",0
to_19: .byte "CLEAR UNDER LIP",0

; Lesson 21 - TWIN TUCKS
trn_n20: .byte "TWIN TUCKS",0
t1_20: .byte "DROP FLAT DOWN THE CENTER.",0
t2_20: .byte "WAIT FOR THE FLOOR BEFORE",0
t3_20: .byte "SLIDING UNDER EACH ROOF.",0
to_20: .byte "CLEAR BOTH SIDES",0

; Lesson 22 - CHAIN RELAY
trn_n21: .byte "CHAIN RELAY",0
t1_21: .byte "ONE TOWER IN EACH PAIR",0
t2_21: .byte "IS TALLER. BREAK IT FIRST",0
t3_21: .byte "TO DROP ITS PARTNER.",0
to_21: .byte "TWO 2X CASCADES",0

; Lesson 23 - RAPID RESCUE
trn_n22: .byte "RAPID RESCUE",0
t1_22: .byte "STAND RED AT THE NECK.",0
t2_22: .byte "CLIP OFF THE TOP HALF.",0
t3_22: .byte "RACE TO BOTH WALLS.",0
to_22: .byte "CLEAR IN 6 SECONDS",0

; Lesson 24 - GRAND ROUNDS
trn_n23: .byte "GRAND ROUNDS",0
t1_23: .byte "UNCOVER RED. STACK BLUE",0
t2_23: .byte "ON YELLOW AND RED ON BLUE.",0
t3_23: .byte "SPLIT THE LAST PAIR LEFT.",0
to_23: .byte "BUILD A 4X CASCADE",0


; Lesson 25 - NO DEAD DROPS
trn_n24: .byte "NO DEAD DROPS",0
t1_24: .byte "CLEAR ON EVERY DROP.",0
t2_24: .byte "USE THE SPARE REDS ON",0
t3_24: .byte "JUNK BEFORE THE GERMS.",0
to_24: .byte "3 CLEARING DROPS",0

; Lesson 26 - TRIPLE OFFENSE
trn_n25: .byte "TRIPLE OFFENSE",0
t1_25: .byte "SEND THREE VS ATTACKS.",0
t2_25: .byte "PAIR UP EQUAL HEIGHTS.",0
t3_25: .byte "CHECK BOTH COLORS.",0
to_25: .byte "SEND THREE ATTACKS",0

; Lesson 27 - AFTERSHOCKS
trn_n26: .byte "AFTERSHOCKS",0
t1_26: .byte "CLEAR THE TALLER STACK.",0
t2_26: .byte "LET THE OTHER HALF DROP",0
t3_26: .byte "TO COMPLETE A SECOND LINE.",0
to_26: .byte "THREE 2X CASCADES",0

; Lesson 28 - CATCH THE JUNK
trn_n27: .byte "CATCH THE JUNK",0
t1_27: .byte "AFTER ONE DROP YELLOW AND",0
t2_27: .byte "BLUE HIT THE TWO GERMS.",0
t3_27: .byte "REMOVE THE RED LID FIRST.",0
to_27: .byte "USE THE FALLING JUNK",0

; Lesson 29 - FREE FINISH
trn_n28: .byte "FREE FINISH",0
t1_28: .byte "RED AND BLUE WILL LAND ON",0
t2_28: .byte "THE TWO GERM TOWERS.",0
t3_28: .byte "BUILD THE SHORT ONE NOW.",0
to_28: .byte "WIN ON THEIR ATTACK",0

; Lesson 30 - NECK IMPACT
trn_n29: .byte "NECK IMPACT",0
t1_29: .byte "CLEAR SPACE OR TOP OUT.",0
t2_29: .byte "YELLOW HITS THE NECK AND",0
t3_29: .byte "BLUE HITS THE RIGHT WALL.",0
to_29: .byte "SURVIVE THE IMPACT",0

; Lesson 31 - FOUR CORNERS
trn_n30: .byte "FOUR CORNERS",0
t1_30: .byte "FOUR HITS AFTER ONE DROP.",0
t2_30: .byte "UNSEAL RED. LET THE HITS",0
t3_30: .byte "WORK. SWEEP THE FAR WALL.",0
to_30: .byte "EMPTY THE BOTTLE",0

; Lesson 32 - FINAL CONSULT
trn_n31: .byte "FINAL CONSULT",0
t1_31: .byte "SAVE THE BOTTOM YELLOWS.",0
t2_31: .byte "FEED RED TO THE FAR WALL.",0
t3_31: .byte "TRIGGER FROM THE RIGHT.",0
to_31: .byte "BUILD A 5X CASCADE",0


; Lesson 33 - CROSS CUT
trn_n32: .byte "CROSS CUT",0
t1_32: .byte "FIND THE MISSING CORNER.",0
t2_32: .byte "SLIDE RED UNDER THE GAP.",0
t3_32: .byte "HIT BOTH LINES AT ONCE.",0
to_32: .byte "SEND ONE ATTACK",0

; Lesson 34 - TWIN CROSSES
trn_n33: .byte "TWIN CROSSES",0
t1_33: .byte "ENTER DOWN THE MIDDLE.",0
t2_33: .byte "SLIDE JUST ONCE EACH WAY.",0
t3_33: .byte "TWO CROSSES SEND TWICE.",0
to_33: .byte "SEND TWO ATTACKS",0

; Lesson 35 - FAST ENTRY
trn_n34: .byte "FAST ENTRY",0
t1_34: .byte "CLEAR THE TWO TOWERS.",0
t2_34: .byte "HOLD DOWN INTO THE SHAFT.",0
t3_34: .byte "SLIDE LEFT AT THE FLOOR.",0
to_34: .byte "CLEAR IN 4 SECONDS",0

; Lesson 36 - ZERO WASTE
trn_n35: .byte "ZERO WASTE",0
t1_35: .byte "THREE PAIRS. NO SCRAPS.",0
t2_35: .byte "PEEL TWO CAPS TOGETHER.",0
t3_35: .byte "FINISH WITH TWO CROSSES.",0
to_35: .byte "EMPTY THE BOTTLE",0

; Lesson 37 - RAIN CHECK
trn_n36: .byte "RAIN CHECK",0
t1_36: .byte "TWO VOLLEYS ARE COMING.",0
t2_36: .byte "UNCAP YELLOW THEN BLUE.",0
t3_36: .byte "THE SECOND HIT CAN WIN.",0
to_36: .byte "WIN ON SECOND HIT",0

; Lesson 38 - CLEAN RECOVERY
trn_n37: .byte "CLEAN RECOVERY",0
t1_37: .byte "TWO HITS ON EACH SIDE.",0
t2_37: .byte "UNSEAL RED. CLEAR BLUE IN",0
t3_37: .byte "THE MIDDLE. SAVE YELLOW.",0
to_37: .byte "EMPTY THE BOTTLE",0

; Lesson 39 - COUNTERPUNCH
trn_n38: .byte "COUNTERPUNCH",0
t1_38: .byte "COUNTER WITH A DOUBLE.",0
t2_38: .byte "TAKE THE TALL PAIR FIRST.",0
t3_38: .byte "JUNK WILL EVEN THE REST.",0
to_38: .byte "SEND THREE ATTACKS",0

; Lesson 40 - NIGHT WATCH
trn_n39: .byte "NIGHT WATCH",0
t1_39: .byte "SEND AFTER EVERY HIT.",0
t2_39: .byte "CLEAR HIGH THEN FAR RIGHT.",0
t3_39: .byte "SLIDE UNDER RED TO FINISH.",0
to_39: .byte "SEND FOUR ATTACKS",0

; Lesson 41 BREAK THE LINK
trn_n40: .byte "BREAK THE LINK",0
t1_40: .byte "RED HOLDS YELLOW UP.",0
t2_40: .byte "CUT RED FROM ABOVE.",0
t3_40: .byte "WATCH THE FREE HALF FALL.",0
to_40: .byte "CHAIN TWO WAVES",0

; Lesson 42 BRIDGE DROP
trn_n41: .byte "BRIDGE DROP",0
t1_41: .byte "CLEAR THE RED SUPPORT.",0
t2_41: .byte "BOTH HALVES FALL AS ONE.",0
t3_41: .byte "AIM FOR TWO ROWS AT ONCE.",0
to_41: .byte "CHAIN TWO WAVES",0

; Lesson 43 BUILD A BRIDGE
trn_n42: .byte "BUILD A BRIDGE",0
t1_42: .byte "MAKE THE MISSING BRIDGE.",0
t2_42: .byte "HANG BLUE OVER THE GAP.",0
t3_42: .byte "THEN CUT THE RED ROW.",0
to_42: .byte "CHAIN TWO WAVES",0

; Lesson 44 SPLIT LANDING
trn_n43: .byte "SPLIT LANDING",0
t1_43: .byte "RED STOPS THE LEFT HALF.",0
t2_43: .byte "YELLOW MUST BREAK FIRST.",0
t3_43: .byte "BLUE THEN FALLS AGAIN.",0
to_43: .byte "CHAIN THREE WAVES",0

; Lesson 45 TWIN LEVERS
trn_n44: .byte "TWIN LEVERS",0
t1_44: .byte "READ BOTH HANGING ENDS.",0
t2_44: .byte "CUT THE RED PIN FIRST.",0
t3_44: .byte "FREE BLUE WITH YELLOW.",0
to_44: .byte "START TWO CHAINS",0

; Lesson 46 LOW RELEASE
trn_n45: .byte "LOW RELEASE",0
t1_45: .byte "DROP RIGHT OF THE ROOF.",0
t2_45: .byte "SLIDE RED UNDER RED.",0
t3_45: .byte "SWEEP THE LONG ROW.",0
to_45: .byte "EMPTY THE BOTTLE",0

; Lesson 47 UNDERPASS
trn_n46: .byte "UNDERPASS",0
t1_46: .byte "OPEN THE OUTER LANES.",0
t2_46: .byte "SAVE THE MIDDLE FOR LAST.",0
t3_46: .byte "SLIDE LEFT TO CUT RED.",0
to_46: .byte "EMPTY THE BOTTLE",0

; Lesson 48 LAST LINK
trn_n47: .byte "LAST LINK",0
t1_47: .byte "STACK BLUE OVER YELLOW.",0
t2_47: .byte "CLEAR A LANE UNDER RED.",0
t3_47: .byte "LEAVE NO LOOSE HALVES.",0
to_47: .byte "EMPTY THE BOTTLE",0

.include "lesson_boards.inc"
